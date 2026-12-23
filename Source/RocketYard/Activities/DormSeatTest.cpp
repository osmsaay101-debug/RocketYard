// G-99: a bed and a toilet hold one prisoner, and he sits straight on them on the other players' screens too.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.DormSeats; Quit" -unattended -nullrhi
#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormFixture.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/WorldSettings.h"
#include "Player/CH_Prisoner.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDormSeatTest, "RocketYard.DormSeats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYDormSeatTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYDormSeatTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	// As the host has it: only there (and on a client) the walk of the other players is smoothed
	FURL Url;
	Url.Port = 17893;
	Url.AddOption(TEXT("listen"));
	World->InitializeActorsForPlay(Url);
	TestTrue(TEXT("the world listens"), World->Listen(Url) && World->GetNetMode() == NM_ListenServer);
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it: actors begin when they are spawned
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 60.f);
		}
	};

	// Cell 3 as it stands on the map; the server finds the furniture and makes it usable
	const FTransform House(FRotator(0.f, 90.f, 0.f), FVector(12150.f, -17500.f, 445.f));
	auto Put = [&](const TCHAR* Path, const FTransform& At)
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), At, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		A->SetActorTransform(At);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	};
	Put(TEXT("/Game/Art/DormIsland/SM_Dorm_Cellblock.SM_Dorm_Cellblock"), House);
	Put(TEXT("/Game/Art/DormIsland/SM_PrisonBed.SM_PrisonBed"), FTransform(FRotator(0.f, 90.f, 0.f), FVector(12616.f, -17428.f, 445.f)));
	Put(TEXT("/Game/Art/Props/SM_Toilet_Chair.SM_Toilet_Chair"), FTransform(FRotator(0.f, -135.f, 0.f), FVector(12612.f, -17216.f, 445.f)));
	Put(TEXT("/Engine/BasicShapes/Cube.Cube"), FTransform(FRotator::ZeroRotator, House.TransformPosition(FVector(0.f, 0.f, -50.f)), FVector(60.f, 60.f, 1.f)));
	ADormFixture::SpawnForCellblock(World);

	APC_PrisonerController* PC[2] = {};
	ACH_Prisoner* P[2] = {};
	const FVector Free[] = { FVector(12480.f, -17330.f, 540.f), FVector(12480.f, -17420.f, 540.f) };
	for (int32 i = 0; i < 2; ++i)
	{
		PC[i] = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(Free[i]), Always);
		if (!TestTrue(TEXT("prisoner and controller"), PC[i] && P[i]))
		{
			return false;
		}
		PC[i]->Possess(P[i]);
		P[i]->SetAutonomousProxy(true); // a guest: his moves arrive over the network
	}
	Wait(0.5f);

	auto Use = [&](ADormFixture* What, int32 Who)
	{
		IInteractableInterface::Execute_Interact(What, PC[Who]);
	};
	/** A move of the guest that arrives in one piece; the picture glides after it */
	auto Glide = [&](ACH_Prisoner* Who, const FVector& By, float Turn)
	{
		const FVector Old = Who->GetActorLocation();
		const FQuat OldTurn = Who->GetActorQuat();
		const FQuat NewTurn = FQuat(FVector::UpVector, FMath::DegreesToRadians(Turn)) * OldTurn;
		Who->SetActorLocationAndRotation(Old + By, NewTurn);
		Who->GetCharacterMovement()->bNetworkSmoothingComplete = false;
		Who->GetCharacterMovement()->SmoothCorrection(Old, OldTurn, Old + By, NewTurn);
	};
	/** How far the drawn body is from where it belongs, seen from its capsule: cm and degrees */
	auto Askew = [](const ACH_Prisoner* Who, float& Turned)
	{
		const USkeletalMeshComponent* Body = Who->GetMesh();
		Turned = FMath::RadiansToDegrees(Body->GetRelativeRotation().Quaternion().AngularDistance(Who->GetBaseRotationOffset()));
		return static_cast<float>(FVector::Dist(Body->GetRelativeLocation(), Who->GetBaseTranslationOffset()));
	};

	int32 Seats = 0;
	for (TActorIterator<ADormFixture> It(World); It; ++It)
	{
		ADormFixture* Seat = *It;
		if (Seat->GetType() != EDormFixture::Bed && Seat->GetType() != EDormFixture::Toilet)
		{
			continue;
		}
		++Seats;
		const FString Name = Seat->GetType() == EDormFixture::Bed ? TEXT("bed") : TEXT("toilet");
		float Turned = 0.f;

		// The guest is still walking and turning on the host's screen when he sits down
		Glide(P[0], FVector(20.f, 40.f, 0.f), 70.f);
		Wait(0.01f); // one picture
		const float Before = Askew(P[0], Turned);
		AddInfo(FString::Printf(TEXT("%s, on the way: drawn %.1f cm and %.0f degrees off"), *Name, Before, Turned));
		Use(Seat, 0);
		TestTrue(Name + TEXT(": the first one gets it"), P[0]->GetSeat() && P[0]->GetSeat()->GetOwner() == Seat);
		Wait(1.f);
		float Off = Askew(P[0], Turned);
		AddInfo(FString::Printf(TEXT("%s, seated: drawn %.1f cm and %.0f degrees off"), *Name, Off, Turned));
		TestTrue(Name + TEXT(": he sits straight on it"), Off < 0.5f && Turned < 0.5f);
		Glide(P[0], FVector(-60.f, 20.f, 0.f), -50.f); // a move that was still under way
		Wait(0.1f);
		Off = Askew(P[0], Turned);
		AddInfo(FString::Printf(TEXT("%s, after a late move: drawn %.1f cm and %.0f degrees off"), *Name, Off, Turned));
		TestTrue(Name + TEXT(": a late move does not shift him"), Off < 0.5f && Turned < 0.5f && P[0]->GetRootComponent()->GetRelativeRotation().IsNearlyZero(0.6f)
			&& P[0]->GetRootComponent()->GetRelativeLocation().Size2D() < 1.5);

		Use(Seat, 1);
		Wait(0.6f);
		TestTrue(Name + TEXT(": taken, the second one stays on his feet"), !P[1]->IsSeated() && P[0]->IsSeated());
		P[1]->SitInSeat(P[0]->GetSeat(), P[0]->GetSeatPose());
		TestTrue(Name + TEXT(": not past the furniture's own check either"), !P[1]->IsSeated() && P[0]->IsSeated());

		Use(Seat, 0);
		Wait(0.6f);
		TestTrue(Name + TEXT(": he gets up"), !P[0]->IsSeated());
		Use(Seat, 1);
		TestTrue(Name + TEXT(": then it is the second one's turn"), P[1]->IsSeated());
		Wait(0.6f);
		Use(Seat, 1);
		Wait(0.6f);
		TestTrue(Name + TEXT(": free again"), !P[1]->IsSeated());
		for (int32 i = 0; i < 2; ++i) { P[i]->TeleportTo(Free[i], FRotator::ZeroRotator, false, true); }
		Wait(0.5f);
	}
	TestEqual(TEXT("one bed and one toilet"), Seats, 2);

	World->EndPlay(EEndPlayReason::Quit); // this world has begun play: without it the water plugin falls over at the next garbage collection
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
