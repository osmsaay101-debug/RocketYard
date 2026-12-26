// Rocket Yard - G-173: the numbers of the end screen: who counts, the titles, the way through a rejoin and the save
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "Core/RY_PersistTypes.h"
#include "Core/TestIsland.h"
#include "Player/CH_Prisoner.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYMatchStatsTest, "RocketYard.MatchStats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace
{
	FString Numbers(const FRYMatchStats& Of)
	{
		FString Out = Of.bEscaped ? TEXT("away") : TEXT("here");
		for (int32 What = 0; What < static_cast<int32>(ERYStat::Num); ++What)
		{
			Out += FString::Printf(TEXT(" %d"), Of.Get(static_cast<ERYStat>(What)));
		}
		return Out;
	}
}

bool FRYMatchStatsTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYMatchStatsTest");
	FRYTestIsland::Clean(Prefix);
	const FString Counted(TEXT("away 3 0 7 0 2 1 900 -250 1 1"));
	{
		FRYTestIsland Island(Prefix, false);
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		APC_PrisonerController* PC = Island.World->SpawnActor<APC_PrisonerController>(Params);
		ACH_Prisoner* Me = Island.World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FVector(0.0, 0.0, 200.0), FRotator::ZeroRotator, Params);
		if (!TestNotNull(TEXT("a controller"), PC) || !TestNotNull(TEXT("a prisoner"), Me))
		{
			return false;
		}
		PC->Possess(Me);
		APS_Prisoner* PS = PC->GetPlayerState<APS_Prisoner>();
		if (!TestNotNull(TEXT("his player state"), PS))
		{
			return false;
		}
		RYStats::Add(Me, ERYStat::Fish, 3);
		RYStats::Add(PC, ERYStat::Wood, 7);
		RYStats::Add(PS, ERYStat::RocketParts);
		RYStats::Add(Me, ERYStat::Caught);
		RYStats::Add(Me, ERYStat::Gambled, 50);
		RYStats::Add(Me, ERYStat::Gambled, -300);
		RYStats::AddSale(Me, TEXT("Diamond"), 1, 600);
		RYStats::AddSale(Me, TEXT("Wood"), 2, 300);
		RYStats::Add(nullptr, ERYStat::Fish, 100);
		PS->Stats.bEscaped = true;
		TestEqual(TEXT("all of it is counted once, for him"), Numbers(PS->Stats), Counted);

		TestTrue(TEXT("the island is saved"), Island.GM->SaveIslandNow());
		Island.GM->Logout(PC);
		const TArray<FRYPrisonerRecord> Left = Island.GM->GetOfflineRecords();
		TestTrue(TEXT("he leaves and his numbers wait for him"), Left.Num() == 1 && Numbers(Left[0].Stats) == Counted);
	}
	{
		FRYTestIsland Again(Prefix, true);
		const TArray<FRYPrisonerRecord> Loaded = Again.GM ? Again.GM->GetOfflineRecords() : TArray<FRYPrisonerRecord>();
		TestEqual(TEXT("one prisoner in the save"), Loaded.Num(), 1);
		TestEqual(TEXT("the numbers come back, but nobody has escaped yet"), Loaded.Num() > 0 ? Numbers(Loaded[0].Stats) : FString(), Counted.Replace(TEXT("away"), TEXT("here")));
	}
	FRYTestIsland::Clean(Prefix);

	// Titles: one for each, the best of a thing gets it, no title twice but the two for those who stand out in nothing
	TArray<FRYMatchStats> Players;
	Players.SetNum(8);
	Players[0].Add(ERYStat::Fish, 60);
	Players[0].Add(ERYStat::Wood, 10);
	Players[1].Add(ERYStat::Fish, 40); // second best at everything he does
	Players[1].Add(ERYStat::Stone, 26);
	Players[2].Add(ERYStat::Stone, 25);
	Players[3].Add(ERYStat::Gambled, -900);
	Players[4].Add(ERYStat::Caught, 3);
	Players[5].Add(ERYStat::RocketParts, 4);
	Players[6].Add(ERYStat::Corn, 1);
	const TArray<FText> Titles = RYStats::Titles(Players);
	TestEqual(TEXT("everybody has a title"), Titles.Num(), Players.Num());
	TSet<FString> Seen;
	for (int32 i = 0; i < Titles.Num(); ++i)
	{
		AddInfo(FString::Printf(TEXT("%s -> %s"), *Numbers(Players[i]), *Titles[i].ToString()));
		TestFalse(TEXT("no title is empty"), Titles[i].IsEmpty());
		bool bTwice = false;
		Seen.Add(Titles[i].ToString(), &bTwice);
		TestTrue(TEXT("no title is given twice"), !bTwice || Titles[i].ToString() == TEXT("Eli Boş Durmaz") || Titles[i].ToString() == TEXT("Güneşlenmeye Gelmiş"));
	}
	TestEqual(TEXT("the best fisher"), Titles[0].ToString(), FString(TEXT("Balıkların Kâbusu")));
	TestEqual(TEXT("the great loser"), Titles[3].ToString(), FString(TEXT("Kumarhanenin Sponsoru")));
	TestEqual(TEXT("he who did nothing"), Titles[7].ToString(), FString(TEXT("Güneşlenmeye Gelmiş")));
	TestEqual(TEXT("nobody there"), RYStats::Titles({}).Num(), 0);
	return true;
}

#endif
