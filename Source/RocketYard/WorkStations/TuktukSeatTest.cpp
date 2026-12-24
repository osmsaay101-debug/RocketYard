// G-112 without starting the game: whoever sits in the tuktuk gets out of it: walled in, below a ceiling, on its side, in and out in a hurry.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TuktukSeat; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/TestIsland.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "WorkStations/Tuktuk.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTuktukSeatTest, "RocketYard.TuktukSeat", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

struct FRYTuktukSeatProbe
{
	static void Sit(ATuktuk* Tuktuk, int32 Seat, ACH_Prisoner* Who) { Who->SitInSeat(Tuktuk->Seats[Seat], ERYSeatPose::RideFront); }
	static void LayDown(ATuktuk* Tuktuk)
	{
		Tuktuk->Now_.Stand = ETuktukStand::Down;
		Tuktuk->Now_.Tip = 60.f;
		Tuktuk->StillFor = 0.f;
	}
};

bool FRYTuktukSeatTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYTuktukSeatTest");
	{
		FRYTestIsland Island(Prefix, false);
		UWorld* World = Island.World;
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector At(50000.0, 50000.0, 5000.0); // away from everything that the game mode puts on the island, above its sea
		TArray<AActor*> Walls;
		const auto Box = [&](const FVector& Middle, const FVector& Size)
		{
			AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(At + Middle, FRotator::ZeroRotator, Always);
			A->SetMobility(EComponentMobility::Movable);
			A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			A->SetActorScale3D(Size / 100.0);
			A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			return A;
		};
		const auto Wait = [World](float Seconds)
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		};
		Box(FVector(0.0, 0.0, -50.0), FVector(6000.0, 6000.0, 100.0));
		ATuktuk* Tuktuk = World->SpawnActor<ATuktuk>(At, FRotator::ZeroRotator, Always);
		APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(At, FRotator::ZeroRotator, Always);
		ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(At + FVector(0.0, 500.0, 100.0), FRotator::ZeroRotator, Always);
		PC->SetAsLocalPlayerController(); // else nobody moves his body
		PC->Possess(P);
		Tuktuk->DebugPut(At, 0.f);
		Wait(0.5f);

		const auto IsFree = [&](const FString& Where)
		{
			TestFalse(Where + TEXT(": he is out"), P->IsSeated());
			TestNull(Where + TEXT(": nothing holds him"), P->GetRootComponent()->GetAttachParent());
			TestTrue(Where + TEXT(": he can be touched again"), P->GetCapsuleComponent()->GetCollisionEnabled() == ECollisionEnabled::QueryAndPhysics);
			TestFalse(Where + TEXT(": he stands in nothing"), World->OverlapBlockingTestByChannel(P->GetActorLocation(), FQuat::Identity, ECC_Pawn,
				FCollisionShape::MakeCapsule(30.f, 80.f), FCollisionQueryParams(SCENE_QUERY_STAT(TuktukSeatTest), false, P)));
			Wait(1.5f);
			TestTrue(Where + TEXT(": he stands on his feet"), P->GetCharacterMovement()->MovementMode == MOVE_Walking);
			const FVector Before = P->GetActorLocation();
			for (int32 i = 0; i < 4; ++i) // one of the four ways is open
			{
				for (int32 Step = 0; Step < 10; ++Step)
				{
					P->AddMovementInput(FRotator(0.0, 90.0 * i, 0.0).Vector(), 1.f);
					Wait(0.02f);
				}
				if (FVector::Dist2D(Before, P->GetActorLocation()) > 15.0)
				{
					break;
				}
			}
			TestTrue(Where + TEXT(": he can walk"), FVector::Dist2D(Before, P->GetActorLocation()) > 15.0);
		};
		const auto TakeDown = [&Walls]()
		{
			for (AActor* Wall : Walls)
			{
				Wall->Destroy();
			}
			Walls.Reset();
		};

		for (int32 Seat = 0; Seat < ATuktuk::NumSeats; ++Seat)
		{
			// 1. in the open, 2. walls against both sides, 3. a roof on them too, 4. shut in on all six sides
			for (int32 Case = 0; Case < 4; ++Case)
			{
				Tuktuk->DebugPut(At, 0.f);
				if (Case > 0)
				{
					Walls = { Box(FVector(0.0, 115.0, 200.0), FVector(900.0, 40.0, 400.0)), Box(FVector(0.0, -115.0, 200.0), FVector(900.0, 40.0, 400.0)) };
				}
				if (Case > 1)
				{
					Walls.Add(Box(FVector(0.0, 0.0, 260.0), FVector(900.0, 260.0, 40.0)));
				}
				if (Case > 2)
				{
					Walls.Append({ Box(FVector(260.0, 0.0, 200.0), FVector(200.0, 260.0, 400.0)), Box(FVector(-340.0, 0.0, 200.0), FVector(200.0, 260.0, 400.0)) });
				}
				FRYTuktukSeatProbe::Sit(Tuktuk, Seat, P);
				Wait(0.5f);
				P->GetInteractionComponent()->HandleHoldKey();
				IsFree(FString::Printf(TEXT("seat %d, case %d"), Seat, Case + 1));
				TakeDown();
			}
		}

		FRYTuktukSeatProbe::Sit(Tuktuk, 1, P);
		Wait(0.5f);
		FRYTuktukSeatProbe::LayDown(Tuktuk);
		Wait(0.2f);
		IsFree(TEXT("on its side"));

		Tuktuk->DebugPut(At, 0.f);
		for (int32 i = 0; i < 10; ++i)
		{
			FRYTuktukSeatProbe::Sit(Tuktuk, i % ATuktuk::NumSeats, P);
			Wait(0.05f);
			P->GetInteractionComponent()->HandleHoldKey();
		}
		IsFree(TEXT("in and out ten times"));
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
