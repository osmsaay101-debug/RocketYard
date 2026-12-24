// G-110: what the server makes of a guest who sits for a minute and gets up. The moves of the guest are made here by hand, and the
// question that the engine asks for a guest who sends none (APlayerController::TickActor) is asked here in his place, without its limit
// of one second in a row; there is no second machine in it.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.SeatNet; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementReplication.h"
#include "GameFramework/WorldSettings.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYPrisonerMovementComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSeatNetTest, "RocketYard.SeatNet", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace SeatNetTest
{
	constexpr float Frame = 1.f / 60.f;

	struct FGuest
	{
		UWorld* World = nullptr;
		ACH_Prisoner* Body = nullptr;
		URYPrisonerMovementComponent* Move = nullptr;
		FNetworkPredictionData_Server_Character* Data = nullptr;
		float Clock = 1.f; // of his machine: stands still while he sits
		/** true = as the engine does it, without what G-110 put in between */
		bool bAsBefore = false;

		/** One frame of the server with one move of the guest in it: he stands still, his body is where the server has it */
		void Walk(bool bWithMove)
		{
			if (bWithMove)
			{
				Clock += Frame;
				FCharacterNetworkMoveData One;
				One.TimeStamp = Clock;
				One.Location = Body->GetActorLocation();
				One.MovementMode = Move->PackNetworkMovementMode();
				Move->ServerMove_PerformMovement(One);
			}
			World->Tick(LEVELTICK_All, Frame);
			++GFrameCounter;
			const float Silent = static_cast<float>(World->GetTimeSeconds()) - Data->ServerTimeStamp;
			if (Silent > 0.25f)
			{
				bAsBefore ? Move->UCharacterMovementComponent::ForcePositionUpdate(Silent) : Move->ForcePositionUpdate(Silent);
				if (!Body->IsSeated())
				{
					Data->ServerTimeStamp = static_cast<float>(World->GetTimeSeconds());
				}
			}
		}
	};
}

bool FRYSeatNetTest::RunTest(const FString& Parameters)
{
	using namespace SeatNetTest;
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYSeatNetTestWorld"));
	GEngine->CreateNewWorldContext(EWorldType::Game).SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(200.0, 200.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	AActor* Chair = World->SpawnActor<AActor>(FVector(500.0, 0.0, 0.0), FRotator::ZeroRotator, Always);
	USceneComponent* Seat = NewObject<USceneComponent>(Chair, TEXT("Seat"));
	Chair->SetRootComponent(Seat);
	Seat->RegisterComponent();
	Seat->SetWorldLocation(FVector(500.0, 0.0, 0.0));

	for (const bool bAsBefore : { true, false })
	{
		const TCHAR* How = bAsBefore ? TEXT("the engine alone") : TEXT("now");
		FGuest Guest;
		Guest.World = World;
		Guest.bAsBefore = bAsBefore;
		Guest.Body = World->SpawnActor<ACH_Prisoner>(FVector(0.0, bAsBefore ? -400.0 : 400.0, 100.0), FRotator::ZeroRotator, Always);
		if (!TestNotNull(TEXT("The guest is there"), Guest.Body))
		{
			break;
		}
		Guest.Body->SetAutonomousProxy(true);
		Guest.Move = CastChecked<URYPrisonerMovementComponent>(Guest.Body->GetCharacterMovement());
		Guest.Data = Guest.Move->GetPredictionData_Server_Character();
		for (int32 i = 0; i < 60; ++i)
		{
			Guest.Walk(true);
		}
		TestEqual(FString::Printf(TEXT("%s: a walking guest's last move counts"), How), Guest.Data->CurrentClientTimeStamp, Guest.Clock, 0.001f);

		Guest.Body->SitInSeat(Seat, ERYSeatPose::Stool);
		TestTrue(TEXT("He sits"), Guest.Body->IsSeated());
		for (int32 i = 0; i < 6; ++i)
		{
			Guest.Walk(true); // on their way when he sat down
		}
		TestTrue(FString::Printf(TEXT("%s: late moves do not take him off the seat"), How), Guest.Body->GetActorLocation().Equals(FVector(500.0, 0.0, Guest.Body->GetDefaultHalfHeight()), 1.5));
		for (int32 i = 0; i < 60 * 60; ++i)
		{
			Guest.Walk(false);
		}

		const float Before = Guest.Data->CurrentClientTimeStamp, LastHeard = Guest.Data->ServerTimeStamp;
		Guest.Body->LeaveSeat();
		if (bAsBefore)
		{
			Guest.Data->ServerTimeStamp = LastHeard;
		}
		const FVector Beside(500.0, 120.0, Guest.Body->GetDefaultHalfHeight() + 3.0);
		Guest.Body->SetActorLocation(Beside, false, nullptr, ETeleportType::TeleportPhysics);
		for (int32 i = 0; i < 9; ++i)
		{
			Guest.Walk(false); // 150 ms until his first step is here
		}
		const float Lost = Guest.Data->CurrentClientTimeStamp - Before;
		int32 Refused = 0;
		while (Refused < 60 * 90)
		{
			Guest.Walk(true);
			if (FMath::IsNearlyEqual(Guest.Data->CurrentClientTimeStamp, Guest.Clock, 0.001f))
			{
				break;
			}
			++Refused;
		}
		AddInfo(FString::Printf(TEXT("%s: after 60 s in a seat his time is put on by %.2f s, and %d of his moves (%.2f s) are refused"), How, Lost, Refused, Refused * Frame));
		if (!bAsBefore)
		{
			TestEqual(TEXT("now: no time is lost"), Lost, 0.f, 0.001f);
			TestEqual(TEXT("now: his first move counts"), Refused, 0);
		}
		Guest.Body->Destroy();
	}
	World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought a later test down
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
