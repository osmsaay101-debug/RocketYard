// G-212 without starting the game: which way a tree falls after blows from several sides, whom the trunk meets on its way down, and a prisoner
// under a real falling tree beside a wall.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.TreeFall; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/ChoppableTree.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYTreeFallTest, "RocketYard.TreeFall", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYTreeFallTest::RunTest(const FString& Parameters)
{
	const FVector X(1.0, 0.0, 0.0), Y(0.0, 1.0, 0.0);

	// ---- the direction
	TestTrue(TEXT("one side only: straight on"), FRYTrunkFall::Weigh(X * 8.0, X, 3.0).Equals(X, 0.001));
	const FVector Mixed = FRYTrunkFall::Weigh(X * 4.0 + Y * 4.0, Y, 3.0);
	TestTrue(TEXT("half and half: between them, nearer to the last blow"), Mixed.Y > Mixed.X && Mixed.X > 0.3 && FMath::IsNearlyEqual(Mixed.Size(), 1.0, 0.001));
	TestTrue(TEXT("seven blows weigh more than the last one"), FRYTrunkFall::Weigh(X * 7.0 + Y, Y, 3.0).X > 0.8);
	TestTrue(TEXT("blows that cancel out: the last one decides"), FRYTrunkFall::Weigh(X * -3.0, X, 3.0).Equals(X, 0.001));
	TestTrue(TEXT("a blow straight down, still a direction"), FRYTrunkFall::Weigh(FVector::ZeroVector, FVector(0.0, 0.0, -1.0), 3.0).IsNormalized());

	// ---- the way of the trunk; a standing body is 88 high to its middle and 34 thick
	FRYTrunkFall Trunk;
	Trunk.Hinge = FVector(25.0, 0.0, 90.0);
	Trunk.Back = 25.0;
	auto Hits = [&Trunk](double Ahead, double Aside) { return Trunk.Meets(0.0, 95.0, FVector(Ahead, Aside, 88.0), 88.0, 34.0); };
	TestTrue(TEXT("under it"), Hits(300.0, 0.0) && Hits(300.0, -40.0) && Hits(110.0, 0.0));
	TestFalse(TEXT("beside it"), Hits(300.0, 75.0) || Hits(300.0, -75.0));
	TestFalse(TEXT("behind it, where the feller stands"), Hits(-70.0, 0.0) || Hits(-60.0, 50.0));
	TestFalse(TEXT("beyond its end"), Hits(560.0, 0.0));
	TestFalse(TEXT("it has not come down so far yet"), Trunk.Meets(0.0, 30.0, FVector(300.0, 0.0, 88.0), 88.0, 34.0));
	TestTrue(TEXT("aside is the side he stands on"), Trunk.SideOf(FVector(300.0, 20.0, 88.0)).Equals(Y, 0.001) && Trunk.SideOf(FVector(300.0, -20.0, 88.0)).Equals(-Y, 0.001));

	// ---- a real one, on a server
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYTreeFallTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};
	auto Block = [World, &Always](const FVector& At, const FVector& Size)
	{
		AStaticMeshActor* Cube = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator, Always);
		Cube->SetMobility(EComponentMobility::Movable);
		Cube->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Cube->SetActorScale3D(Size);
		Cube->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	};
	Block(FVector(0.0, 0.0, -50.0), FVector(60.0, 60.0, 1.0));
	Block(FVector(300.0, 110.0, 100.0), FVector(3.0, 0.2, 2.0)); // a wall on the side he would be thrown to

	AChoppableTree* Tree = World->SpawnActor<AChoppableTree>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	ACH_Prisoner* Under = World->SpawnActor<ACH_Prisoner>(FVector(300.0, 15.0, 100.0), FRotator::ZeroRotator, Always);
	ACH_Prisoner* Beside = World->SpawnActor<ACH_Prisoner>(FVector(120.0, -120.0, 100.0), FRotator::ZeroRotator, Always);
	ACH_Prisoner* Feller = World->SpawnActor<ACH_Prisoner>(FVector(-90.0, 0.0, 100.0), FRotator::ZeroRotator, Always);
	if (TestTrue(TEXT("a tree, three prisoners and a controller"), Tree && PC && Under && Beside && Feller))
	{
		PC->Possess(Under);
		PC->SetAsLocalPlayerController(); // or his body does not move
		Wait(0.5f);
		Tree->NoteBlow(X, 8.f);
		Tree->Fell(X);
		TestTrue(TEXT("it falls the way it was hit"), Tree->TreeState == ETreeState::Falling && FVector(Tree->FallDirWorld).Equals(X, 0.01));
		Wait(AChoppableTree::FallDuration * 0.8f + 0.1f);
		TestTrue(TEXT("the one under it lies there"), Under->IsTased() && Under->IsFlung());
		TestFalse(TEXT("the one beside it and the feller stand"), Beside->IsTased() || Feller->IsTased());
		TestEqual(TEXT("one was hit, once"), Tree->Struck.Num(), 1);
		Wait(0.8f);
		const FVector Lies = Under->GetActorLocation();
		AddInfo(FString::Printf(TEXT("he lies at %s"), *Lies.ToString()));
		TestTrue(TEXT("on the side without the wall, out from under the trunk"), Lies.Y < -50.0 && Lies.Z > 50.0);
		TestTrue(TEXT("still down"), Under->IsTased() && !Under->IsGettingUp());
		Wait(3.f);
		TestFalse(TEXT("on his feet again"), Under->IsTased());
	}

	World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
