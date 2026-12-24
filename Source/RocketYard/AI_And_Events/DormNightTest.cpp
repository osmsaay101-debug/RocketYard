// G-60: the locked front door and the way out at night without starting the game: who gets through where, measured with the
// prisoner's own capsule against the real building, and a guard who walks up and locks.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.DormNight; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DormEscapePoster.h"
#include "AI_And_Events/DormMainDoor.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDormNightTest, "RocketYard.DormNight", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYDormNightTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYDormNightTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	const FTransform House(FRotator(0.f, 90.f, 0.f), FVector(12150.f, -17500.f, 445.f)); // as in the map
	auto Put = [&](const TCHAR* Path, const FTransform& At)
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), At, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		A->SetActorTransform(At);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	};
	Put(TEXT("/Game/Art/DormIsland/SM_Dorm_Cellblock.SM_Dorm_Cellblock"), House);
	Put(TEXT("/Engine/BasicShapes/Cube.Cube"), FTransform(FRotator::ZeroRotator, House.TransformPosition(FVector(0.f, 0.f, -50.f)), FVector(60.f, 60.f, 1.f)));
	ADormMainDoor* Door = World->SpawnActor<ADormMainDoor>(ADormMainDoor::StaticClass(), House, Always);
	ADormEscapePoster* Poster = World->SpawnActor<ADormEscapePoster>(ADormEscapePoster::StaticClass(), FTransform(House.GetRotation(), House.TransformPosition(ADormEscapePoster::HouseSpot)), Always);
	for (AActor* A : { static_cast<AActor*>(Door), static_cast<AActor*>(Poster) })
	{
		if (!A->HasActorBegunPlay()) { A->DispatchBeginPlay(); }
	}
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};

	const ACH_Prisoner* Body = GetDefault<ACH_Prisoner>();
	const float Radius = Body->GetCapsuleComponent()->GetUnscaledCapsuleRadius();
	const float Tall = Body->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight(), Low = FindFProperty<FFloatProperty>(ACH_Prisoner::StaticClass(), TEXT("CrouchedHalfHeight"))->GetPropertyValue_InContainer(Body);
	AddInfo(FString::Printf(TEXT("radius %.0f, standing %.0f, crouched %.0f"), Radius, Tall * 2.f, Low * 2.f));
	// a walk in a straight line from X0 to X1 at Y, feet a little over the floor
	auto Passes = [&](float X0, float X1, float Y, float Half)
	{
		FHitResult Hit;
		const FVector A = House.TransformPosition(FVector(X0, Y, 5.f + Half)), B = House.TransformPosition(FVector(X1, Y, 5.f + Half));
		const bool bHit = World->SweepSingleByChannel(Hit, A, B, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, Half));
		if (bHit)
		{
			AddInfo(FString::Printf(TEXT("  y %.0f half %.0f: stopped at %s by %s"), Y, Half, *House.InverseTransformPosition(Hit.ImpactPoint).ToCompactString(), *GetNameSafe(Hit.GetActor())));
		}
		return !bHit;
	};
	const float In = -700.f, Out = -960.f;

	TestTrue(TEXT("the poster hangs at first"), Poster->IsCovered());
	TestFalse(TEXT("nobody gets through while it hangs"), Passes(In, Out, 0.f, Low));
	TestTrue(TEXT("it can be lifted"), Poster->SetCovered(false));
	Wait(1.2f);
	TestTrue(TEXT("crouched through the hole, out"), Passes(In, Out, 0.f, Low));
	TestTrue(TEXT("and back in"), Passes(Out, In, 0.f, Low));
	TestTrue(TEXT("also a little to the left"), Passes(In, Out, -15.f, Low));
	TestTrue(TEXT("and to the right"), Passes(In, Out, 15.f, Low));
	TestFalse(TEXT("not standing up"), Passes(In, Out, 0.f, Tall));
	TestTrue(TEXT("the poster comes down again"), Poster->SetCovered(true));
	TestFalse(TEXT("and shuts the hole"), Passes(Out, In, 0.f, Low));

	TestTrue(TEXT("by day the front door is open"), !Door->IsLocked() && Passes(700.f, 1000.f, 0.f, Tall));
	AAI_GuardPatrol* Guard = World->SpawnActor<AAI_GuardPatrol>(AAI_GuardPatrol::StaticClass(), FTransform(House.TransformPosition(FVector(1700.f, 350.f, 105.f))), Always);
	if (!Guard->HasActorBegunPlay()) { Guard->DispatchBeginPlay(); }
	Wait(0.5f);
	Door->SendGuard();
	float Took = 0.f;
	while (!Door->IsLocked() && Took < 40.f)
	{
		Wait(0.25f);
		Took += 0.25f;
	}
	const FVector At = House.InverseTransformPosition(Guard->GetActorLocation());
	AddInfo(FString::Printf(TEXT("locked after %.1f s, the guard at %s"), Took, *At.ToCompactString()));
	TestTrue(TEXT("the guard locks it on arrival"), Door->IsLocked() && Took < 20.f && At.X < 1300.f);
	TestFalse(TEXT("shut for those inside"), Passes(700.f, 1000.f, 0.f, Tall));
	Wait(2.f);
	TestFalse(TEXT("shut for those outside"), Passes(1060.f, 700.f, 60.f, Tall));
	TestFalse(TEXT("the door rests"), Door->IsActorTickEnabled());
	Door->SetLocked(false);
	Wait(2.f);
	TestTrue(TEXT("open in the morning"), Passes(700.f, 1000.f, 0.f, Tall));

	World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought a later test down
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
