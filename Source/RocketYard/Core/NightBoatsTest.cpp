// G-287 without starting the game: which boats the real game mode picks for the night. None on the first one, then two different ones, never the same as
// the night before, the black market on every second night, and it all goes on after loading.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.NightBoats; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/TestIsland.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYNightBoatsTest, "RocketYard.NightBoats", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYNightBoatsTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYNightBoatsTest");
	const FName Casino = AGS_IslandState::CasinoBoatId(), Market = AGS_IslandState::BlackMarketBoatId(), Club(TEXT("Dancer")), Hippie(TEXT("Stoner")), Mafia(TEXT("Mafia"));
	FRYTestIsland::Clean(Prefix);
	TArray<FName> SavedNight;
	{
		FRYTestIsland Island(Prefix, false);
		if (!TestNotNull(TEXT("the game mode"), Island.GM) || !TestNotNull(TEXT("the island state"), Island.State))
		{
			return false;
		}

		// many new islands, their first twenty nights each
		constexpr int32 Islands = 200, Nights = 20;
		int32 First = 0, NotTwo = 0, Again = 0, WrongMarket = 0, Clash = 0, Missing = 0;
		TMap<FName, int32> Came;
		FString Example;
		for (int32 i = 0; i < Islands; ++i)
		{
			Island.State->CurrentDay = 1;
			const TArray<FName> All = Island.GM->Debug_SimulateNightBoats(Nights);
			TSet<FName> Seen;
			for (int32 Night = 1; Night <= Nights; ++Night)
			{
				const FName A = All[2 * Night - 2], B = All[2 * Night - 1];
				if (Night == 1)
				{
					First += A.IsNone() && B.IsNone() ? 0 : 1;
					continue;
				}
				const auto Is = [A, B](FName Id) { return A == Id || B == Id; };
				NotTwo += A.IsNone() || B.IsNone() || A == B ? 1 : 0;
				Again += Is(All[2 * Night - 4]) && !All[2 * Night - 4].IsNone() ? 1 : 0;
				Again += Is(All[2 * Night - 3]) && !All[2 * Night - 3].IsNone() ? 1 : 0;
				WrongMarket += Is(Market) != (Night % 2 == 0) ? 1 : 0;
				Clash += Is(Casino) && (Is(Market) || Is(Club)) ? 1 : 0;
				Came.FindOrAdd(A)++;
				Came.FindOrAdd(B)++;
				Seen.Add(A);
				Seen.Add(B);
				Example += i == 0 ? FString::Printf(TEXT("%d: %s + %s, "), Night, *A.ToString(), *B.ToString()) : FString();
			}
			for (const FName Id : { Casino, Market, Club, Hippie, Mafia })
			{
				Missing += Seen.Contains(Id) ? 0 : 1;
			}
		}
		AddInfo(FString::Printf(TEXT("one island: %s"), *Example));
		AddInfo(FString::Printf(TEXT("of 19 nights: casino %.1f, club %.1f, hippie %.1f, mafia %.1f"), 1.f * Came.FindRef(Casino) / Islands, 1.f * Came.FindRef(Club) / Islands,
			1.f * Came.FindRef(Hippie) / Islands, 1.f * Came.FindRef(Mafia) / Islands));
		TestEqual(TEXT("nobody on the first night"), First, 0);
		TestEqual(TEXT("two different boats on every other night"), NotTwo, 0);
		TestEqual(TEXT("no boat two nights in a row"), Again, 0);
		TestEqual(TEXT("the black market on every second night"), WrongMarket, 0);
		TestEqual(TEXT("the casino never comes with the black market or the club"), Clash, 0);
		TestEqual(TEXT("in twenty nights every boat comes"), Missing, 0);

		// the real nights, and what the players read
		Island.State->CurrentDay = 1;
		Island.GM->SelectNightBoat();
		TestTrue(TEXT("the first night has no name either"), Island.State->ActiveNightBoatIds.Num() == 0 && Island.State->ActiveNightBoatName.IsEmpty());
		for (int32 Night = 2; Night <= 5; ++Night)
		{
			Island.State->CurrentDay = Night;
			Island.GM->SelectNightBoat();
			TestTrue(TEXT("G-108: the hippie comes by his new name"), Island.State->IsBoatTonight(Hippie) == Island.State->ActiveNightBoatName.ToString().Contains(TEXT("Hippi Teknesi")));
		}
		SavedNight = Island.State->ActiveNightBoatIds;
		Island.State->CurrentDay = 6;
		TestTrue(TEXT("the island is saved"), Island.GM->SaveIslandNow());
	}
	for (int32 Try = 0; Try < 5; ++Try)
	{
		FRYTestIsland Again(Prefix, true);
		if (TestNotNull(TEXT("the loaded island"), Again.State))
		{
			TestEqual(TEXT("the sixth day"), Again.State->CurrentDay, 6);
			Again.GM->SelectNightBoat();
			TestTrue(TEXT("the black market on the sixth night"), Again.State->IsBoatTonight(Market));
			TestFalse(TEXT("nobody from the night before the save"), Again.State->ActiveNightBoatIds.ContainsByPredicate([&SavedNight](FName Id) { return SavedNight.Contains(Id); }));
		}
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
