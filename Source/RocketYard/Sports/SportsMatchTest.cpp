// G-179 without starting the game: what the rules make of baskets, goals and the clock, then a dunk and a lay-up of a real prisoner on a small court.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.SportsMatch; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_Stamina.h"
#include "Props/SportsBall.h"
#include "Sports/BasketballScoreboard.h"
#include "Sports/HoopFlight.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSportsMatchTest, "RocketYard.SportsMatch", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSportsMatchTest::RunTest(const FString& Parameters)
{
	// ---- the rules ----
	using EBasket = FRYMatchCore::EBasket;
	const FSportsMatchRow Row;
	int32 Points = 0, Winner = 2;
	FRYMatchCore Core;
	FRYMatchSetup Setup;
	Setup.Target = 0; // 3
	Core.Begin(ERYSport::Basketball, Setup, Row);
	Core.Holds(0, false);
	TestTrue(TEXT("the first ball needs no taking out"), Core.Basket(0, ERYShot::Throw, false, Points) == EBasket::Counts && Points == 2);
	TestFalse(TEXT("2 of 3 decide nothing"), Core.IsDecided(false, Winner));
	Core.Holds(1, false);
	TestTrue(TEXT("a ball won under the ring does not count"), Core.Basket(1, ERYShot::Layup, false, Points) == EBasket::NotCleared && Core.Score[1] == 0);
	Core.Holds(1, true);
	Core.Holds(1, false);
	TestTrue(TEXT("taken out behind the arc it does, from there for 3"), Core.Basket(1, ERYShot::Throw, true, Points) == EBasket::Counts && Points == 3);
	TestTrue(TEXT("and blue has won"), Core.IsDecided(false, Winner) && Winner == 1);

	Setup.Style = ERYMatchStyle::Dunks;
	Core.Begin(ERYSport::Basketball, Setup, Row);
	Core.Holds(0, true);
	TestTrue(TEXT("a dunk match knows no throws"), Core.Basket(0, ERYShot::Throw, true, Points) == EBasket::NotAtRing && Core.Score[0] == 0);
	Core.Basket(0, ERYShot::Dunk, false, Points);
	TestEqual(TEXT("a dunk is worth 2"), Points, 2);
	Core.Basket(0, ERYShot::Layup, false, Points);
	TestEqual(TEXT("a lay-up 1"), Points, 1);

	Setup.Style = ERYMatchStyle::ToTime;
	Setup.Minutes = 0;
	Core.Begin(ERYSport::Football, Setup, Row);
	TestEqual(TEXT("two minutes"), Core.Length, 120.f);
	TestFalse(TEXT("level at the end: it goes on"), Core.IsDecided(true, Winner));
	TestEqual(TEXT("a ball in the red goal is blue's"), Core.Goal(0), 1);
	TestFalse(TEXT("before the end nothing is decided"), Core.IsDecided(false, Winner));
	TestTrue(TEXT("then blue has won"), Core.IsDecided(true, Winner) && Winner == 1);
	Setup.Style = ERYMatchStyle::Golden;
	Core.Begin(ERYSport::Football, Setup, Row);
	Core.Goal(1);
	TestTrue(TEXT("the golden goal"), Core.IsDecided(false, Winner) && Winner == 0);
	Setup.Style = ERYMatchStyle::Dunks;
	Setup.Size[0] = 9;
	Setup.Target = 200;
	const FRYMatchSetup Clean = FRYMatchCore::Clean(ERYSport::Football, Setup, Row);
	TestTrue(TEXT("nonsense from a client becomes a match"), Clean.Style == ERYMatchStyle::ToScore && Clean.Size[0] == Row.MostPerTeam && Row.Targets.IsValidIndex(Clean.Target));

	// ---- a court ----
	UGameInstance* Game = NewObject<UGameInstance>(GEngine);
	Game->AddToRoot();
	Game->InitializeStandalone(TEXT("RYSportsMatchWorld"));
	UWorld* World = Game->GetWorld();
	const FURL Url;
	World->SetGameMode(Url);
	World->InitializeActorsForPlay(Url);
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Mesh = [&](const TCHAR* Path, const FVector& At, const FVector& Scale)
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(At, FRotator::ZeroRotator, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		A->SetActorScale3D(Scale);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		return A;
	};
	Mesh(TEXT("/Engine/BasicShapes/Cube.Cube"), FVector(540.0, 0.0, -50.0), FVector(13.3, 15.3, 1.0));
	Mesh(TEXT("/Game/Art/DormIsland/SM_Dorm_Hoop.SM_Dorm_Hoop"), FVector::ZeroVector, FVector::OneVector)->Tags.Add(RYBasketHoop::Tag);
	World->BeginPlay();
	auto Wait = [&](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};
	ABasketballScoreboard* Board = World->SpawnActor<ABasketballScoreboard>(FVector(540.0, 850.0, 0.0), FRotator(0.0, -90.0, 0.0), Always);
	ASportsBall* Ball = World->SpawnActorDeferred<ASportsBall>(ASportsBall::StaticClass(), FTransform(FVector(600.0, 0.0, 20.0)), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	Ball->BallType = ESportsBallType::Basketball;
	Ball->FinishSpawning(FTransform(FVector(600.0, 0.0, 20.0)));
	ACH_Prisoner* P[2];
	for (int32 i = 0; i < 2; ++i)
	{
		APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(FVector(700.0, -200.0 + 400.0 * i, 100.0), FRotator(0.0, 180.0, 0.0), Always);
		PC->Possess(P[i]);
	}
	Wait(0.5f);
	const FSportsMatchRow& Real = Board->GetRow();

	Board->ServerAsk(P[0], ERYMatchAsk::Join, 0);
	TestFalse(TEXT("one of two is missing"), Board->WhyNotStart().IsEmpty());
	Board->ServerAsk(P[1], ERYMatchAsk::Join, 0);
	TestEqual(TEXT("red is full"), Board->CountTeam(0), 1);
	Board->ServerAsk(P[1], ERYMatchAsk::Join, 1);
	Board->ServerAsk(P[0], ERYMatchAsk::Target, 0);
	Board->ServerAsk(P[0], ERYMatchAsk::Start, 0);
	TestTrue(TEXT("the match is called"), Board->IsRunning());
	FString Why;
	Wait(0.3f);
	TestFalse(TEXT("nobody touches the ball during the countdown"), ASportsScoreboard::MayPlay(P[0], Ball, true, &Why));
	Wait(Real.CountdownSeconds + 0.5f); // no guard in this world: it begins without him
	TestTrue(TEXT("and it runs"), Board->GetMatch().Phase == ERYMatchPhase::Playing);
	TestTrue(TEXT("the field is known"), Board->GetField().bKnown);
	TestTrue(TEXT("both may play"), ASportsScoreboard::MayPlay(P[0], Ball, true, &Why) && ASportsScoreboard::MayPlay(P[1], Ball, true, &Why));

	auto Fly = [&](ACH_Prisoner* Who, ERYShot Kind, double From, double Speed) -> AHoopFlight*
	{
		if (Ball->GetHolder())
		{
			Ball->DropFrom(Ball->GetHolder());
		}
		Who->GetStaminaComponent()->RefillFull();
		Who->GetCarryComponent()->AttachCheckedActor(Ball);
		Who->TeleportTo(FVector(From, 0.0, Who->GetActorLocation().Z), FRotator(0.0, 180.0, 0.0), false, true);
		Who->GetController()->SetControlRotation(FRotator(0.0, 180.0, 0.0));
		Wait(0.1f);
		Who->GetCharacterMovement()->Velocity = FVector(-Speed, 0.0, 0.0);
		return AHoopFlight::Start(Who, Kind);
	};
	TestNull(TEXT("too slow for a dunk"), Fly(P[0], ERYShot::Dunk, 300.0, 250.0));
	TestNull(TEXT("too far for one"), Fly(P[0], ERYShot::Dunk, 700.0, 600.0));
	TestNotNull(TEXT("he jumps"), Fly(P[0], ERYShot::Dunk, 300.0, 600.0));
	Wait(1.05f);
	TestTrue(TEXT("he hangs under the ring"), P[0]->IsSeated() && P[0]->GetActorLocation().Z > 180.0);
	Wait(0.4f);
	TestEqual(TEXT("a dunk: 2"), Board->GetScore(0), 2);
	Wait(3.0f);
	TestFalse(TEXT("and he is down again"), P[0]->IsSeated());
	AddInfo(FString::Printf(TEXT("landed at %s"), *P[0]->GetActorLocation().ToCompactString()));
	TestTrue(TEXT("on the ground of the court"), P[0]->GetActorLocation().Z < 130.0 && P[0]->GetActorLocation().Size2D() < 260.0);
	TestTrue(TEXT("the ball is blue's now"), Board->GetMatch().Turn == 1 || Board->GetMatch().Phase == ERYMatchPhase::Stopped);
	TestFalse(TEXT("so red has to wait"), ASportsScoreboard::MayPlay(P[0], Ball, true, &Why));
	Wait(Real.ScoreStop);
	TestNotNull(TEXT("blue's lay-up"), Fly(P[1], ERYShot::Layup, 280.0, 340.0));
	FString Path;
	for (int32 i = 0; i < 20; ++i)
	{
		Wait(0.09f);
		Path += Ball->GetActorLocation().ToCompactString() + TEXT(" ");
	}
	AddInfo(FString::Printf(TEXT("the ball of the lay-up, landed at: %s"), *Path));
	TestEqual(TEXT("2 for it"), Board->GetScore(1), 2);
	Wait(Real.ScoreStop + 1.f);

	ASportsScoreboard::NoteShove(P[1], P[0]);
	TestTrue(TEXT("a shove stops the play"), Board->GetMatch().Phase == ERYMatchPhase::Stopped);
	TestEqual(TEXT("yellow"), static_cast<int32>(Board->FindPlayer(P[1]->GetPlayerState())->Yellow), 1);
	Wait(Real.FoulStop + 0.5f);
	ASportsScoreboard::NoteShove(P[1], P[0]);
	TestTrue(TEXT("the second one is red"), Board->FindPlayer(P[1]->GetPlayerState())->BackAt > Board->ServerNow());
	Wait(Real.FoulStop + 0.5f);
	TestFalse(TEXT("he may not play for a while"), ASportsScoreboard::MayPlay(P[1], Ball, true, &Why));
	Board->ServerAsk(P[1], ERYMatchAsk::Leave, 0);
	Wait(0.2f);
	TestTrue(TEXT("blue has gone: red has won"), Board->GetMatch().Phase == ERYMatchPhase::Over && Board->GetMatch().Winner == 0);
	Wait(Real.ResultSeconds + 0.5f);
	TestTrue(TEXT("and the next match can be made"), Board->GetMatch().Phase == ERYMatchPhase::Gathering && Board->GetMatch().Players.Num() == 0);

	World->EndPlay(EEndPlayReason::Quit);
	Game->Shutdown();
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	Game->RemoveFromRoot();
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
