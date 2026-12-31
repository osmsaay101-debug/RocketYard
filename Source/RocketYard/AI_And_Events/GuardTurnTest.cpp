// G-171 without starting the game: how long a guard stays and how long he is away, how a friend keeps him busy,
// and the same measured with a real guard in a mine and on a flat island. All with the real tables.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Guard; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "UI/WBP_GuardEye.h"
#include "WorkStations/FishSlap.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/GuardTurn.h"
#include "AI_And_Events/GuardWays.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Components/StaticMeshComponent.h"
#include "Core/DormLayout.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/TestIsland.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "HAL/PlatformProcess.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerWatch.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"

namespace GuardTurnTestLocal
{
	constexpr float Step = 1.f / 30.f;
	using EStep = FGuardTurn::EStep;

	/** What one guard did, and how the prisoner had it meanwhile */
	struct FSeen
	{
		TArray<float> Visits, Breaks, Aways; // seconds: looking round; resting; from the end of a visit to the end of the break
		float Nearest = 1.0e6f;   // to the prisoner while looking round (cm)
		float LeastRest = 1.0e6f; // ... while resting
		float Free = 0.f;         // seconds the HUD's eye was shut
		float LongestFree = 0.f;
		float Total = 0.f;
		int32 Facing = 0;         // moments of a break with him in his view
		FString Line, NearestAt;

		static FString List(const TArray<float>& Of)
		{
			FString Out;
			for (const float F : Of)
			{
				Out += FString::Printf(TEXT("%s%.1f"), Out.IsEmpty() ? TEXT("") : TEXT(", "), F);
			}
			return Out.IsEmpty() ? TEXT("-") : Out;
		}
	};

	bool Within(const TArray<float>& Of, float Least, float Most)
	{
		for (const float F : Of)
		{
			if (F < Least - 0.1f || F > Most + 0.1f)
			{
				return false;
			}
		}
		return true;
	}

	void Tick(UWorld* World, float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += Step)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, Step);
		}
	}

	/** Watches them for so long */
	FSeen Look(UWorld* World, const AAI_GuardPatrol* Guard, ACH_Prisoner* Prisoner, float Seconds)
	{
		FSeen Out;
		EStep Last = Guard->GetTurn().Step;
		bool bWhole = false; // the first one was already going on
		float Since = 0.f, Away = 0.f, FreeNow = 0.f;
		for (; Out.Total < Seconds; Out.Total += Step)
		{
			Tick(World, Step * 0.5f);
			const EStep Now = Guard->GetTurn().Step;
			Since += Step;
			if (Now != Last)
			{
				if (bWhole && Last == EStep::Looking)
				{
					Out.Visits.Add(Since);
					Away = 0.f;
				}
				if (bWhole && Last == EStep::Resting)
				{
					Out.Breaks.Add(Since);
					Away > 0.f ? Out.Aways.Add(Away) : 0;
				}
				Last = Now;
				Since = 0.f;
				bWhole = true;
			}
			Away += Now == EStep::Leaving || Now == EStep::Resting ? Step : 0.f;
			const float Off = FVector::Dist(Guard->GetActorLocation(), Prisoner->GetActorLocation());
			if (Now == EStep::Looking && Off < Out.Nearest)
			{
				Out.Nearest = Off;
				Out.NearestAt = FString::Printf(TEXT("after %.0f s: he at %s, the prisoner at %s"), Out.Total, *Guard->GetActorLocation().ToCompactString(), *Prisoner->GetActorLocation().ToCompactString());
			}
			Out.LeastRest = Now == EStep::Resting ? FMath::Min(Out.LeastRest, Off) : Out.LeastRest;
			Out.Facing += Now == EStep::Resting && Since > 2.f && Guard->CanSeePrisoner(Prisoner) ? 1 : 0;
			const ERYWatched Eye = Prisoner->GetWatchComponent()->GetWatched();
			const bool bShut = Eye == ERYWatched::Unseen || Eye == ERYWatched::Hidden;
			Out.Free += bShut ? Step : 0.f;
			FreeNow = bShut ? FreeNow + Step : 0.f;
			Out.LongestFree = FMath::Max(Out.LongestFree, FreeNow);
		}
		Out.Line = FString::Printf(TEXT("%.0f s: visits %s s; breaks %s s; away with the way there %s s; nearest on a visit %.0f cm (%s), on a break %.0f cm; nobody near for %.0f s in all, %.0f s at a stretch"),
			Out.Total, *FSeen::List(Out.Visits), *FSeen::List(Out.Breaks), *FSeen::List(Out.Aways), Out.Nearest, *Out.NearestAt, Out.LeastRest, Out.Free, Out.LongestFree);
		return Out;
	}

	/** 400 m of flat ground, its top at Height */
	void LayFloor(UWorld* World, const FVector& Middle, double Height)
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AStaticMeshActor* Floor = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FVector(Middle.X, Middle.Y, Height - 50.0), FRotator::ZeroRotator, Always);
		Floor->SetMobility(EComponentMobility::Movable);
		Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		Floor->SetActorScale3D(FVector(400.0, 400.0, 1.0));
	}

	ACH_Prisoner* Put(UWorld* World, const FVector& At)
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		return World->SpawnActor<ACH_Prisoner>(At, FRotator::ZeroRotator, Always);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardTurnTest, "RocketYard.Guard.Turn", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardTurnTest::RunTest(const FString& Parameters)
{
	using namespace GuardTurnTestLocal;
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	TestTrue(TEXT("a visit takes 15 to 25 s"), Rules.VisitSeconds.X >= 15.0 && Rules.VisitSeconds.Y <= 25.0 && Rules.VisitSeconds.X < Rules.VisitSeconds.Y);
	TestTrue(TEXT("a break takes 30 to 50 s"), Rules.BreakSeconds.X >= 30.0 && Rules.BreakSeconds.Y <= 50.0 && Rules.BreakSeconds.X < Rules.BreakSeconds.Y);

	// An hour of visits, one straight after the other: 12 s to get there, 9 s to the break
	FRandomStream Dice(171);
	{
		FGuardTurn Turn;
		TArray<float> Visits, Breaks;
		float Away = 0.f, LeastAway = 1.0e6f;
		for (float t = 0.f; t < 3600.f; t += Step)
		{
			if (Turn.Step == EStep::Duty)
			{
				LeastAway = Away > 0.f ? FMath::Min(LeastAway, Away) : LeastAway;
				Away = 0.f;
				Turn.Begin(EStep::Going, 60.f);
			}
			Away += Turn.IsAway() ? Step : 0.f;
			const EStep Was = Turn.Step;
			const bool bThere = (Was == EStep::Going && Turn.Spent > 12.f) || (Was == EStep::Leaving && Turn.Spent > 9.f);
			if (Turn.Advance(Step, bThere, Rules, Dice.FRand()))
			{
				TestTrue(TEXT("one step leads to the next"), static_cast<int32>(Turn.Step) == (static_cast<int32>(Was) + 1) % 5);
				Was == EStep::Looking ? Visits.Add(Turn.LastSpent) : 0;
				Was == EStep::Resting ? Breaks.Add(Turn.LastSpent) : 0;
			}
		}
		const FVector2D& Long = Rules.VisitSeconds;
		TestTrue(TEXT("many visits in an hour"), Visits.Num() > 30);
		TestTrue(TEXT("each visit is as long as the table says"), Within(Visits, Long.X, Long.Y));
		TestTrue(TEXT("each break is as long as the table says"), Within(Breaks, Rules.BreakSeconds.X, Rules.BreakSeconds.Y));
		TestTrue(TEXT("after each visit nobody comes for at least that long"), LeastAway >= Rules.BreakSeconds.X);
		AddInfo(FString::Printf(TEXT("%d visits of %.1f to %.1f s, breaks of %.1f to %.1f s, at least %.1f s away"), Visits.Num(),
			FMath::Min(Visits), FMath::Max(Visits), FMath::Min(Breaks), FMath::Max(Breaks), LeastAway));
	}

	FGuardTurn Lost;
	Lost.Begin(EStep::Going, 5.f);
	for (float t = 0.f; t < 5.2f; t += Step)
	{
		Lost.Advance(Step, false, Rules, 0.5f);
	}
	TestTrue(TEXT("who cannot get there leaves"), Lost.Step == EStep::Leaving);
	Lost.Left = 3.f;
	for (float t = 0.f; t < 3.2f; t += Step)
	{
		Lost.Advance(Step, false, Rules, 0.5f);
	}
	TestTrue(TEXT("and has his break even where he got stuck"), Lost.Step == EStep::Resting);
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardBandsTest, "RocketYard.Guard.Bands", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardBandsTest::RunTest(const FString& Parameters)
{
	// Where he stands on a visit: a row of places every 2 m, the prisoner at the fourth
	TArray<FVector> Row;
	for (int32 i = 0; i <= 20; ++i)
	{
		Row.Add(FVector(200.0 * i, 0.0, 0.0));
	}
	const TArray<FVector> Nobody;
	TestEqual(TEXT("about as far away as wanted"), RYGuardTurn::PickStand(Row, Row[20], Row[4], Nobody, 1000.0, INDEX_NONE), 9);
	TestTrue(TEXT("the next time a little farther along"), RYGuardTurn::PickStand(Row, Row[9], Row[4], Nobody, 1000.0, 9) == 10);
	TestEqual(TEXT("never past him, even when the other side fits better"), RYGuardTurn::PickStand(Row, Row[0], Row[4], Nobody, 1000.0, INDEX_NONE), 0);
	const TArray<FVector> Friend = { Row[9] };
	TestTrue(TEXT("not on top of somebody else"), FVector::Dist2D(Row[RYGuardTurn::PickStand(Row, Row[20], Row[4], Friend, 1000.0, INDEX_NONE)], Row[9]) >= 600.0);
	TestEqual(TEXT("no place, no stand"), RYGuardTurn::PickStand(Nobody, FVector::ZeroVector, FVector::ZeroVector, Nobody, 1000.0, INDEX_NONE), static_cast<int32>(INDEX_NONE));

	// Where he has his break
	TestEqual(TEXT("the nearest place far enough away"), RYGuardTurn::PickRest(Row, Row[0], Nobody, 1500.0), 8);
	const TArray<FVector> People = { Row[8] };
	TestEqual(TEXT("and far enough from everybody else"), RYGuardTurn::PickRest(Row, Row[0], People, 1500.0), 16);
	TestEqual(TEXT("else the loneliest"), RYGuardTurn::PickRest(Row, Row[0], People, 1.0e6), 20);

	// Who gets the next visit: four places, somebody in the first two, nobody in the others
	const bool People4[] = { true, true, false, false };
	float Since[] = { 1000.f, 1000.f, 1000.f, 1000.f };
	int32 Times[] = { 0, 0, 0, 0 };
	for (int32 n = 0; n < 40; ++n)
	{
		bool Closed[] = { false, false, false, false };
		const int32 At = RYGuardTurn::PickArea(People4, Since, Closed);
		if (!TestTrue(TEXT("there is always one"), At != INDEX_NONE))
		{
			return true;
		}
		for (float& S : Since)
		{
			S += 120.f;
		}
		Since[At] = 0.f;
		++Times[At];
	}
	AddInfo(FString::Printf(TEXT("40 visits: %d and %d to those with somebody in them, %d and %d where nobody is"), Times[0], Times[1], Times[2], Times[3]));
	TestTrue(TEXT("both the same, and nobody looks at trees"), FMath::Abs(Times[1] - Times[0]) <= 1 && Times[2] + Times[3] == 0);
	const bool AllClosed[] = { true, true, true, true };
	TestEqual(TEXT("none while a guard is there or has just been"), RYGuardTurn::PickArea(People4, Since, AllClosed), static_cast<int32>(INDEX_NONE));
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYFishInHandsTest, "RocketYard.FishSlap.Flap", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

/** G-235: the tail beats softly, and a slap takes over without a jump */
bool FRYFishInHandsTest::RunTest(const FString& Parameters)
{
	float Most = 0.f, Jump = 0.f, FreeJump = 0.f;
	constexpr float Step = 1.f / 60.f;
	for (float T = 0.f; T < 60.f; T += Step)
	{
		Most = FMath::Max(Most, FMath::Abs(FRYFishSlap::Flap(T)));
		Jump = FMath::Max(Jump, FMath::Abs(FRYFishSlap::Flap(T + Step) - FRYFishSlap::Flap(T)));
	}
	for (float T = 0.f; T < 1.5f; T += Step)
	{
		FreeJump = FMath::Max(FreeJump, FMath::Abs(FRYFishSlap::Free(T + Step) - FRYFishSlap::Free(T)));
	}
	AddInfo(FString::Printf(TEXT("beats up to %.2f, %.3f a frame at most; handed to a slap within %.2f a frame"), Most, Jump, FreeJump));
	TestTrue(TEXT("it beats, and never further than all the way"), Most > 0.8f && Most <= 1.f);
	TestTrue(TEXT("no frame jumps"), Jump < 0.15f && FreeJump < 0.3f);
	TestTrue(TEXT("free before and after a slap, still when it hits"), FRYFishSlap::Free(0.f) == 1.f && FRYFishSlap::Free(1.5f) == 1.f && FRYFishSlap::Free(FRYFishSlap::Contact) == 0.f);
	return true;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardTricksTest, "RocketYard.Guard.Tricks", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardTricksTest::RunTest(const FString& Parameters)
{
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	for (const float Chance : { 0.f, 0.5f, 1.f })
	{
		FGuardTricks Tricks;
		double Now = 100.0;
		TArray<float> Took;
		for (int32 n = 0; n < 12; ++n)
		{
			const float Seconds = Tricks.Take(EGuardTrick::Throw, Now, Rules, Chance);
			Took.Add(Seconds);
			Now += Seconds + 4.0;
		}
		AddInfo(TEXT("the same trick again and again: ") + GuardTurnTestLocal::FSeen::List(Took) + TEXT(" s"));
		TestTrue(TEXT("the first time 10 to 15 s"), Took[0] >= 10.f && Took[0] <= 15.f);
		TestTrue(TEXT("then shorter and shorter"), Took[1] < Took[0] && Took[2] < Took[1]);
		TestTrue(TEXT("then not at all"), Took.Contains(0.f) && Took.Last() == 0.f);
		float Sum = 0.f;
		for (const float T : Took)
		{
			Sum += T;
		}
		TestTrue(TEXT("no more than half a minute of it in a row"), Sum < 36.f);
		TestTrue(TEXT("another trick still works"), Tricks.Take(EGuardTrick::Talk, Now, Rules, Chance) >= 10.f);
		TestTrue(TEXT("after ten minutes he has forgotten it"), Tricks.Take(EGuardTrick::Throw, Now + 600.0, Rules, Chance) >= 10.f);
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardWaysTest, "RocketYard.Guard.Ways", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardWaysTest::RunTest(const FString& Parameters)
{
	const TConstArrayView<FVector> Places = RYGuardWays::Places();
	const TConstArrayView<RYGuardWays::FArea> Areas = RYGuardWays::Areas();
	if (!TestTrue(TEXT("DT_GuardWays has places, breaks and the four work places"), Places.Num() > 20 && RYGuardWays::Breaks().Num() >= 3 && Areas.Num() == 4))
	{
		return true;
	}
	TArray<int32> Todo = { 0 };
	TSet<int32> Seen = { 0 };
	while (Todo.Num() > 0)
	{
		for (const int32 Next : RYGuardWays::WaysFrom(Todo.Pop()))
		{
			if (!Seen.Contains(Next))
			{
				Seen.Add(Next);
				Todo.Add(Next);
			}
		}
	}
	TestEqual(TEXT("one can get from every place to every other"), Seen.Num(), Places.Num());
	TestEqual(TEXT("who works down in the mine is not at its entrance"), RYGuardWays::AreaAt(FVector(-1800.0, 3700.0, -450.0)), static_cast<int32>(INDEX_NONE));
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	for (const RYGuardWays::FArea& Area : Areas)
	{
		const FString Name = Area.Name.ToString() + TEXT(": ");
		TestEqual(*(Name + TEXT("its middle is in it")), RYGuardWays::AreaAt(Area.Middle), static_cast<int32>(&Area - Areas.GetData()));
		int32 Stands = 0;
		for (const FVector& P : Places)
		{
			Stands += FVector::Dist2D(P, Area.Middle) < Area.Radius ? 1 : 0;
		}
		TestTrue(Name + TEXT("several places to stand at"), Stands >= 4);
		double Best = 0.0;
		for (const int32 i : RYGuardWays::Breaks())
		{
			Best = FMath::Max(Best, FVector::Dist2D(Places[i], Area.Middle));
			TArray<FVector> Way;
			RYGuardWays::FindWay(Area.Middle, Places[i], Way);
			double Long = 0.0;
			for (int32 k = 1; k < Way.Num(); ++k)
			{
				Long += FVector::Dist2D(Way[k - 1], Way[k]);
			}
			TestTrue(Name + TEXT("there is a way to each break"), Way.Num() > 0 && Way.Last().Equals(Places[i]));
			TestTrue(Name + TEXT("and it does not begin across unknown ground"), Way.Num() > 0 && FVector::Dist2D(Area.Middle, Way[0]) < 800.0);
			TestTrue(Name + TEXT("and it is no odyssey"), Long < 3.0 * FVector::Dist2D(Area.Middle, Places[i]) + 3000.0);
		}
		TestTrue(Name + TEXT("a break is far enough away"), Best >= Rules.BreakAway);
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardAwningTest, "RocketYard.Guard.Awning", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardAwningTest::RunTest(const FString& Parameters)
{
	// From the building's middle as it was measured (Tools/UE5/check_dorm_inside_g138.py): the end walls are at 880, the awning reaches to 1050
	const FTransform Dorm = RYDormLayout::Dorm();
	const FVector Middle(12150.0, -17500.0, 445.0);
	const auto Inside = [&](double Across, double Along, double Up) { return AGM_PrisonIsland::IsInsideCellblock(Dorm.TransformPosition(Middle + FVector(Across, Along, Up))); };
	for (const double End : { -1.0, 1.0 })
	{
		for (const double Along : { 890.0, 950.0, 1040.0 })
		{
			for (const double Across : { -200.0, 0.0, 200.0 })
			{
				TestFalse(FString::Printf(TEXT("under the awning, %.0f along and %.0f across, is outside"), End * Along, Across), Inside(Across, End * Along, 96.0));
			}
		}
		TestTrue(TEXT("the corridor is inside up to its end"), Inside(0.0, End * 800.0, 96.0));
		TestTrue(TEXT("the cells are inside"), Inside(End * 450.0, 0.0, 96.0) && Inside(End * 450.0, 700.0, 96.0));
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The three tricks with real people: a stone thrown out of the hand, a chat, somebody running past behind his back
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardThrowTest, "RocketYard.Guard.Throw", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardThrowTest::RunTest(const FString& Parameters)
{
	using namespace GuardTurnTestLocal;
	FRYTestIsland::Clean(TEXT("RYGuardThrow"));
	{
		FRYTestIsland Island(TEXT("RYGuardThrow"), false);
		UWorld* World = Island.World;
		LayFloor(World, FVector::ZeroVector, 0.0);
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FVector::ZeroVector, FRotator::ZeroRotator, Always);
		ACH_Prisoner* P = Put(World, FVector(0.0, 0.0, 100.0));
		ACH_Prisoner* Friend = Put(World, FVector(500.0, -650.0, 100.0));
		// He looks away from both: the thrower is behind him, his friend beside him
		AAI_GuardPatrol* Guard = World->SpawnActor<AAI_GuardPatrol>(AAI_GuardPatrol::StaticClass(), FVector(0.0, -650.0, 96.0), FRotator(0.0, -90.0, 0.0), Always);
		if (!TestTrue(TEXT("two prisoners and a guard on the road"), PC && P && Friend && Guard && Guard->GetPost() == EGuardPost::Road && Island.State))
		{
			return true;
		}
		Island.State->SetPhaseTimerFrozen(true);
		PC->Possess(P);
		P->SetActorRotation(FRotator(0.0, 90.0, 0.0));
		PC->SetControlRotation(FRotator(0.0, 90.0, 0.0));
		Tick(World, 0.5f);

		FInventoryItemData Stone;
		Stone.ItemId = TEXT("Stone");
		Stone.DisplayName = FText::FromString(TEXT("Taş"));
		Stone.Category = EItemCategory::LegalQuota;
		Stone.Quantity = 1;
		ACaveOddity* Thrown = ACaveOddity::PopGoods(World, Stone, P->GetActorLocation() + FVector(0.0, 90.0, -60.0), FVector::ZeroVector);
		Tick(World, 1.f);
		if (Thrown)
		{
			IInteractableInterface::Execute_Interact(Thrown, PC);
		}
		Tick(World, 1.f);
		if (!TestTrue(TEXT("he has a stone in his hands"), Thrown && ACaveOddity::CarriedBy(P) == Thrown))
		{
			return true;
		}
		TestTrue(TEXT("until then nothing keeps the guard busy"), Guard->GetTrickSeconds() == 0.f);
		P->GetCarryComponent()->Server_ThrowHeld(0.8f);
		float Flew = 0.f;
		while (Guard->GetTrickSeconds() <= 0.f && Flew < 4.f)
		{
			Tick(World, Step * 0.5f);
			Flew += Step;
		}
		const FVector Landed = Thrown->GetActorLocation();
		const URYGuardDirectorSubsystem* Director = World->GetSubsystem<URYGuardDirectorSubsystem>();
		TestTrue(TEXT("one throw is one noise"), Director && Director->GetNoiseAt(Landed) > 0.05f && Director->GetNoiseAt(Landed) < 0.2f);
		const float Busy = Guard->GetTrickSeconds();
		const double From = FVector::Dist2D(Guard->GetActorLocation(), Landed);
		Tick(World, 1.5f);
		const double Turned = FVector::DotProduct(Guard->GetActorForwardVector(), (Landed - Guard->GetActorLocation()).GetSafeNormal2D());
		AddInfo(FString::Printf(TEXT("the stone came down after %.1f s, %.0f cm from the thrower and %.0f cm from the guard: busy for %.1f s, after 1.5 s he looks that way (%.2f)"),
			Flew, FVector::Dist2D(P->GetActorLocation(), Landed), From, Busy, Turned));
		TestTrue(TEXT("a stone keeps him busy for 10 to 15 s"), Busy >= 9.9f && Busy <= 15.f);
		TestTrue(TEXT("he has turned to it"), Turned > 0.8);
		const FInventoryItemData Goods;
		TestTrue(TEXT("his friend pockets something unnoticed"), URYGuardDirectorSubsystem::EvaluateContrabandPocket(World, Friend, Goods) == EContrabandPocketResult::Clean);
		Tick(World, 4.f);
		TestTrue(TEXT("he walks towards it"), FVector::Dist2D(Guard->GetActorLocation(), Landed) < From - 300.0);
		TestTrue(TEXT("and it is soon forgotten"), Director && Director->GetNoiseAt(Landed) < 0.01f);
		Tick(World, 16.f);
		TestTrue(TEXT("then it is over"), Guard->GetTrickSeconds() == 0.f);

		// A chat: he looks at whoever talks to him, as long as he stays
		const FVector Here = Guard->GetActorLocation();
		P->SetActorLocation(Here + FVector(0.0, 150.0, 4.0), false, nullptr, ETeleportType::TeleportPhysics);
		Friend->SetActorLocation(Here + FVector(0.0, -500.0, 4.0), false, nullptr, ETeleportType::TeleportPhysics);
		IInteractableInterface::Execute_Interact(Guard, PC);
		const float Chat = Guard->GetTrickSeconds();
		TestTrue(TEXT("a chat keeps him busy for 10 to 15 s"), Chat >= 10.f && Chat <= 15.f);
		Tick(World, 2.f);
		TestTrue(TEXT("he looks at him"), FVector::DotProduct(Guard->GetActorForwardVector(), FVector(0.0, 1.0, 0.0)) > 0.9);
		TestTrue(TEXT("behind his back something disappears"), URYGuardDirectorSubsystem::EvaluateContrabandPocket(World, Friend, Goods) == EContrabandPocketResult::Clean);
		P->SetActorLocation(Here + FVector(0.0, 900.0, 4.0), false, nullptr, ETeleportType::TeleportPhysics);
		Tick(World, 0.1f);
		TestTrue(TEXT("left standing he minds his business again"), Guard->GetTrickSeconds() == 0.f);
		TestTrue(TEXT("and then he hears again"), URYGuardDirectorSubsystem::EvaluateContrabandPocket(World, Friend, Goods) != EContrabandPocketResult::Clean);

		// Somebody runs past behind him (a pawn without a controller: it moves without a player's machine)
		Tick(World, 25.f); // he has looked at what he heard, and goes back to his post
		const FVector Back = -Guard->GetActorForwardVector();
		P->SetActorLocation(Guard->GetActorLocation() + Back * 1500.0, false, nullptr, ETeleportType::TeleportPhysics);
		Friend->SetActorLocation(Guard->GetActorLocation() + Back * 700.0, false, nullptr, ETeleportType::TeleportPhysics);
		Friend->GetCharacterMovement()->bRunPhysicsWithNoController = true;
		Friend->GetCharacterMovement()->SetDefaultMovementMode(); // the engine gives a pawn that nobody has ever controlled none
		const FVector Across = FVector::CrossProduct(FVector::UpVector, Back);
		float Fast = 0.f, Ran = 0.f;
		while (Guard->GetTrickSeconds() <= 0.f && Ran < 1.2f)
		{
			Friend->SetMoveSpeed(true);
			Friend->AddMovementInput(Across, 1.f);
			Tick(World, Step * 0.5f);
			Ran += Step;
			Fast = FMath::Max(Fast, static_cast<float>(Friend->GetVelocity().Size2D()));
		}
		AddInfo(FString::Printf(TEXT("a chat: %.1f s; somebody running past at up to %.0f cm/s: %.1f s"), Chat, Fast, Guard->GetTrickSeconds()));
		TestTrue(TEXT("he runs"), Fast > 420.f);
		TestTrue(TEXT("a runner behind him keeps him busy for 10 to 15 s"), Guard->GetTrickSeconds() >= 9.9f && Guard->GetTrickSeconds() <= 15.f);

		// G-233: how far he hears feet. Crouched: never, not even right beside him
		Tick(World, 25.f);
		UCharacterMovementComponent* Feet = Friend->GetCharacterMovement();
		const auto Heard = [&](double Away, float Speed, bool bCrouched)
		{
			Friend->SetActorLocation(Guard->GetActorLocation() + Back * Away, false, nullptr, ETeleportType::TeleportPhysics);
			Feet->SetMovementMode(MOVE_Walking);
			Feet->Velocity = Across * Speed;
			Friend->bIsCrouched = bCrouched;
			const ERYSteps Steps = Guard->HearStepsOf(Friend);
			Friend->bIsCrouched = false;
			return Steps;
		};
		TestTrue(TEXT("nothing keeps him busy now"), Guard->GetTrickSeconds() == 0.f);
		TestTrue(TEXT("walking is heard at 4.5 m"), Heard(450.0, 340.f, false) == ERYSteps::Walk);
		TestTrue(TEXT("walking is not heard at 5.5 m"), Heard(550.0, 340.f, false) == ERYSteps::None);
		for (float Rests = 0.f; Guard->GetTurn().IsAway() && Rests < 90.f; Rests += 1.f)
		{
			Tick(World, 1.f); // on his break he hears only what is close
		}
		TestTrue(TEXT("running is heard at 11 m"), Heard(1100.0, 640.f, false) == ERYSteps::Run);
		TestTrue(TEXT("running is not heard at 13.5 m"), Heard(1350.0, 640.f, false) == ERYSteps::None);
		TestTrue(TEXT("crouched he is not heard at 1 m"), Heard(100.0, 340.f, true) == ERYSteps::None);
		TestTrue(TEXT("crouched he is not heard at any speed"), Heard(100.0, 640.f, true) == ERYSteps::None);
		TestTrue(TEXT("standing is no sound"), Heard(300.0, 0.f, false) == ERYSteps::None);
		TestTrue(TEXT("the ear says it, even beside a guard who is near"), UWBP_GuardEye::WordFor(ERYWatched::Near, 0.5f, true) == UWBP_GuardEye::EWord::Heard);

		// Somebody walks behind him: he turns to him. Crouched: he does not
		bool bListened = false;
		const auto TurnsTo = [&](bool bCrouched)
		{
			const FVector Behind = -Guard->GetActorForwardVector();
			Friend->SetActorLocation(Guard->GetActorLocation() + Behind * 400.0, false, nullptr, ETeleportType::TeleportPhysics);
			double Best = -1.0;
			bListened = false;
			for (int32 i = 0; i < 30; ++i)
			{
				Feet->Velocity = FVector::CrossProduct(FVector::UpVector, Behind) * (i % 2 ? 300.0 : -300.0);
				Friend->bIsCrouched = bCrouched;
				Tick(World, 0.05f);
				Best = FMath::Max(Best, FVector::DotProduct(Guard->GetActorForwardVector(), Behind));
				bListened |= Guard->IsListening();
			}
			Friend->bIsCrouched = false;
			return Best;
		};
		Feet->DisableMovement(); // only the speed counts here, he stays where he is
		Feet->SetComponentTickEnabled(false);
		const double Sneaks = TurnsTo(true);
		const bool bHeardSneaking = bListened;
		Feet->Velocity = FVector::ZeroVector; // else he hears him meanwhile, looks, and then rests from looking
		Tick(World, 4.f);
		const double Walks = TurnsTo(false);
		AddInfo(FString::Printf(TEXT("he turns to feet behind him: sneaking %.2f, walking %.2f (listened %d, head %.0f, turn step %d, trick %.1f, line %d, heard %d, moves %.0f)"), Sneaks, Walks,
			bListened, Guard->GetHeadYaw(), Guard->GetTurnStep(), Guard->GetTrickSeconds(), Guard->HasClearLine(Friend), static_cast<int32>(Guard->HearStepsOf(Friend)), Guard->GetVelocity().Size2D()));
		TestTrue(TEXT("walking behind him makes him turn round"), Walks > 0.6 && bListened);
		TestTrue(TEXT("sneaking does not"), !bHeardSneaking);
	}
	FRYTestIsland::Clean(TEXT("RYGuardThrow"));
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// A real guard in a real mine, with somebody working in the tunnel
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardMineTest, "RocketYard.Guard.Mine", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardMineTest::RunTest(const FString& Parameters)
{
	using namespace GuardTurnTestLocal;
	FRYTestIsland::Clean(TEXT("RYGuardMine"));
	{
		FRYTestIsland Island(TEXT("RYGuardMine"), false);
		UWorld* World = Island.World;
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ADailyCave* Cave = World->SpawnActor<ADailyCave>(ADailyCave::StaticClass(), FVector(0.0, 40000.0, 0.0), FRotator::ZeroRotator, Always);
		// The rock is worked out on other threads: real time has to pass too
		for (int32 i = 0; i < 60; ++i)
		{
			FPlatformProcess::Sleep(0.05f);
			Tick(World, 0.05f);
		}
		AAI_GuardPatrol* Guard = nullptr;
		for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
		{
			Guard = It->GetPost() == EGuardPost::Mine ? *It : Guard;
		}
		if (!TestTrue(TEXT("a mine with a plan and its guard"), Cave && Cave->GetPlan() && Guard && Island.State))
		{
			return true;
		}
		Island.State->SetPhaseTimerFrozen(true);
		// Half way down the tunnel, as near to the wall as a miner stands
		const FDailyCaveLayout& Plan = *Cave->GetPlan();
		const float Along = FMath::Min(2600.f, Plan.TrackLength * 0.55f);
		FVector Dir;
		const FVector Track = Plan.OnTrack(Along, &Dir);
		const FVector Side = FVector::CrossProduct(FVector::UpVector, Dir.GetSafeNormal2D());
		double Off = 0.0;
		while (Off < 300.0 && Plan.OpenDistance(FVector2D(Track + Side * (Off + 10.0)), false) < -65.f)
		{
			Off += 10.0;
		}
		ACH_Prisoner* Miner = Put(World, Cave->GetActorTransform().TransformPosition(Track + Side * Off + FVector(0.0, 0.0, 100.0)));
		if (!TestNotNull(TEXT("a miner"), Miner))
		{
			return true;
		}
		AddInfo(FString::Printf(TEXT("the miner stands %.0f cm down a tunnel of %.0f cm, %.0f cm beside the track"), Along, Plan.TrackLength, Off));
		const FGuardRulesRow& Rules = FGuardRulesRow::Get();
		const FVector Hall = Cave->GetActorLocation();

		const FSeen Seen = Look(World, Guard, Miner, 420.f);
		AddInfo(Seen.Line);
		TestTrue(TEXT("he comes and goes several times"), Seen.Visits.Num() >= 2 && Seen.Breaks.Num() >= 2);
		TestTrue(TEXT("his visits are as long as the table says"), Within(Seen.Visits, Rules.VisitSeconds.X, Rules.VisitSeconds.Y + 2.f));
		TestTrue(TEXT("his breaks are as long as the table says"), Within(Seen.Breaks, Rules.BreakSeconds.X, Rules.BreakSeconds.Y));
		TestTrue(TEXT("nobody near for half a minute and more"), Seen.LongestFree >= 30.f);
		TestTrue(TEXT("on his break he is far away"), Seen.LeastRest > 1500.f);
		TestEqual(TEXT("and does not look at the tunnel"), Seen.Facing, 0);
		TestTrue(TEXT("he keeps his distance"), Seen.Nearest > 900.f);

		// Two of them: he stands before the miner, a friend throws something behind his back
		ACH_Prisoner* Friend = Put(World, Cave->GetActorTransform().TransformPosition(Plan.OnTrack(FMath::Max(700.f, Along - 1300.f)) + FVector(0.0, 0.0, 100.0)));
		const FVector Before = Cave->GetActorTransform().TransformPosition(Plan.OnTrack(Along - 500.f) + FVector(0.0, 0.0, 96.0));
		Guard->GiveMineTour(TArray<FVector>(Guard->PatrolWaypoints), Hall + FVector(-40.0, -395.0, 96.0), Hall + FVector(-40.0, -900.0, 96.0));
		Guard->TeleportTo(Before, (Miner->GetActorLocation() - Before).Rotation(), false, true);
		TestTrue(TEXT("he sees the miner"), Guard->CanSeePrisoner(Miner)); // at once: his tour begins with the next tick, and he turns to walk off
		Tick(World, 0.1f);
		const FInventoryItemData Goods;
		const FVector Noise = Cave->GetActorTransform().TransformPosition(Plan.OnTrack(Along - 1100.f));
		UCOMP_PrisonerWatch::MakeNoise(World, Friend, Noise, ERYNoise::Throw);
		const float Busy = Guard->GetTrickSeconds();
		TestTrue(TEXT("a thing that lands behind him keeps him busy for 10 to 15 s"), Busy >= 10.f && Busy <= 15.f);
		Tick(World, 1.5f);
		const double Turned = FVector::DotProduct(Guard->GetActorForwardVector(), (Noise - Guard->GetActorLocation()).GetSafeNormal2D());
		const EContrabandPocketResult Pocket = URYGuardDirectorSubsystem::EvaluateContrabandPocket(World, Miner, Goods);
		AddInfo(FString::Printf(TEXT("busy for %.1f s; after 1.5 s he looks that way (%.2f), %.0f cm from the miner, who pockets something: result %d"), Busy, Turned,
			FVector::Dist(Guard->GetActorLocation(), Miner->GetActorLocation()), static_cast<int32>(Pocket)));
		TestTrue(TEXT("he has turned to it"), Turned > 0.8);
		TestTrue(TEXT("meanwhile the other one pockets something unnoticed"), Pocket == EContrabandPocketResult::Clean);
		float Lasted = 1.5f;
		while (Guard->GetTrickSeconds() > 0.f && Lasted < 30.f)
		{
			Tick(World, Step * 0.5f);
			Lasted += Step;
		}
		AddInfo(FString::Printf(TEXT("he was busy for %.1f s"), Lasted));
		TestTrue(TEXT("it lasted 10 to 15 s"), Lasted >= 9.8f && Lasted <= 15.3f);

		// Again and again: less each time, then no more
		TArray<float> Took;
		for (int32 n = 0; n < 6; ++n)
		{
			Tick(World, 4.5f);
			UCOMP_PrisonerWatch::MakeNoise(World, Friend, Noise, ERYNoise::Throw);
			Took.Add(Guard->GetTrickSeconds());
			Tick(World, Took.Last());
		}
		AddInfo(TEXT("the same again: ") + FSeen::List(Took) + TEXT(" s"));
		TestTrue(TEXT("in the end he does not fall for it"), Took.Last() == 0.f);
	}
	FRYTestIsland::Clean(TEXT("RYGuardMine"));
	return true;
}

// ---------------------------------------------------------------------------------------------------------------------
// The road's guard and the director on a flat floor: who gets a visit, how long nobody comes then
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYGuardRoadTest, "RocketYard.Guard.Road", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYGuardRoadTest::RunTest(const FString& Parameters)
{
	using namespace GuardTurnTestLocal;
	const TConstArrayView<RYGuardWays::FArea> Areas = RYGuardWays::Areas();
	if (!TestTrue(TEXT("DT_GuardWays has the work places"), Areas.Num() == 4))
	{
		return true;
	}
	FRYTestIsland::Clean(TEXT("RYGuardRoad"));
	{
		FRYTestIsland Island(TEXT("RYGuardRoad"), false);
		UWorld* World = Island.World;
		LayFloor(World, FVector(-4000.0, -6000.0, 0.0), 450.0);
		AAI_GuardPatrol* Guard = World->SpawnActorDeferred<AAI_GuardPatrol>(AAI_GuardPatrol::StaticClass(), FTransform(FVector(-1800.0, -6800.0, 560.0)), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
		Guard->PatrolWaypoints = { FVector(-1800.0, -8400.0, 560.0), FVector(-1800.0, -3800.0, 575.0), FVector(-4200.0, -6400.0, 560.0) }; // as in the map
		Guard->FinishSpawning(FTransform(FVector(-1800.0, -6800.0, 560.0)));
		const auto AreaOf = [&Areas](const TCHAR* Name) { return Areas.IndexOfByPredicate([Name](const RYGuardWays::FArea& A) { return A.Name == FName(Name); }); };
		const int32 FarmAt = AreaOf(TEXT("Farm")), WoodAt = AreaOf(TEXT("Logging"));
		if (!TestTrue(TEXT("a road guard, a farm and a logging camp"), Guard->GetPost() == EGuardPost::Road && FarmAt != INDEX_NONE && WoodAt != INDEX_NONE && Island.State))
		{
			return true;
		}
		Island.State->SetPhaseTimerFrozen(true);
		const auto OnFloor = [](const FVector& At) { return FVector(At.X, At.Y, 450.0 + 96.0); };
		ACH_Prisoner* Farmer = Put(World, OnFloor(Areas[FarmAt].Middle));
		ACH_Prisoner* Woodman = Put(World, OnFloor(Areas[WoodAt].Middle));

		// Twenty minutes of a day
		TArray<float> Visits, Breaks;
		int32 Times[4] = { 0, 0, 0, 0 };
		float With[2] = { 0.f, 0.f }, Free[2] = { 0.f, 0.f }, Longest[2] = { 0.f, 0.f }, Now[2] = { 0.f, 0.f };
		float LeastRest = 1.0e6f, Since = 0.f, Total = 0.f;
		EStep Last = Guard->GetTurn().Step;
		for (; Total < 1200.f; Total += Step)
		{
			Tick(World, Step * 0.5f);
			Since += Step;
			const EStep Is = Guard->GetTurn().Step;
			if (Is != Last)
			{
				if (Last == EStep::Looking)
				{
					Visits.Add(Since);
				}
				if (Last == EStep::Resting)
				{
					Breaks.Add(Since);
				}
				if (Is == EStep::Looking)
				{
					const int32 At = RYGuardWays::AreaAt(Guard->GetActorLocation());
					TestTrue(TEXT("a visit is in a work place"), At != INDEX_NONE);
					Times[FMath::Clamp(At, 0, 3)] += At != INDEX_NONE ? 1 : 0;
				}
				Last = Is;
				Since = 0.f;
			}
			for (int32 i = 0; i < 2; ++i)
			{
				const ACH_Prisoner* P = i == 0 ? Farmer : Woodman;
				const float Off = FVector::Dist(P->GetActorLocation(), Guard->GetActorLocation());
				const bool bFree = P->GetWatchComponent()->GetWatched() == ERYWatched::Unseen;
				With[i] += Off < 2500.f ? Step : 0.f;
				Free[i] += bFree ? Step : 0.f;
				Now[i] = bFree ? Now[i] + Step : 0.f;
				Longest[i] = FMath::Max(Longest[i], Now[i]);
				LeastRest = Is == EStep::Resting ? FMath::Min(LeastRest, Off) : LeastRest;
			}
		}
		const FGuardRulesRow& Rules = FGuardRulesRow::Get();
		AddInfo(FString::Printf(TEXT("%.0f s: visits %s s; breaks %s s"), Total, *FSeen::List(Visits), *FSeen::List(Breaks)));
		AddInfo(FString::Printf(TEXT("visits to the farm %d, to the logging camp %d, elsewhere %d; nearest on a break %.0f cm"), Times[FarmAt], Times[WoodAt],
			Times[0] + Times[1] + Times[2] + Times[3] - Times[FarmAt] - Times[WoodAt], LeastRest));
		AddInfo(FString::Printf(TEXT("farmer: a guard within 25 m for %.0f s, eye shut for %.0f s, %.0f s at a stretch; woodman: %.0f s, %.0f s, %.0f s"), With[0], Free[0], Longest[0], With[1], Free[1], Longest[1]));
		TestTrue(TEXT("several visits"), Visits.Num() >= 5 && Breaks.Num() >= 4);
		TestTrue(TEXT("each visit is 15 to 25 s"), Within(Visits, Rules.VisitSeconds.X, Rules.VisitSeconds.Y));
		TestTrue(TEXT("each break is 30 to 50 s"), Within(Breaks, Rules.BreakSeconds.X, Rules.BreakSeconds.Y));
		TestTrue(TEXT("both get their visits"), Times[FarmAt] >= 2 && Times[WoodAt] >= 2);
		TestTrue(TEXT("on his break he is far from both"), LeastRest > 0.9f * Rules.BreakAway);
		TestTrue(TEXT("nobody has him around half the time"), With[0] < 0.5f * Total && With[1] < 0.5f * Total);
	}
	FRYTestIsland::Clean(TEXT("RYGuardRoad"));
	return true;
}

#endif
