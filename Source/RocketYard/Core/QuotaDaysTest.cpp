// G-119 without starting the game: what the quota asks for on each day, with yesterday's missing amounts, and after loading.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.QuotaDays; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/RocketYardScaling.h"
#include "Core/TestIsland.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYQuotaDaysTest, "RocketYard.QuotaDays", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYQuotaDaysTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYQuotaDaysTest");
	const TMap<FName, int32> Base = { { TEXT("Wood"), 20 }, { TEXT("Stone"), 10 }, { TEXT("Hay"), 16 }, { TEXT("Fish"), 7 } };
	FRYTestIsland::Clean(Prefix);
	TArray<FResourceQuotaEntry> Saved;
	{
		FRYTestIsland Island(Prefix, false);
		if (!TestNotNull(TEXT("the game mode"), Island.GM) || !TestNotNull(TEXT("the island state"), Island.State))
		{
			return false;
		}
		const float Players = URocketYardScalingLibrary::GetQuotaMultiplier(URocketYardScalingLibrary::GetTeamSize(Island.World));
		const auto Own = [&Base, Players](FName Id, float Day) { return FMath::Max(1, FMath::RoundToInt(static_cast<float>(Base.FindRef(Id)) * (Players * Day))); };

		const TPair<int32, float> Days[] = { { 1, 1.f }, { 2, 1.2f }, { 3, 1.45f }, { 4, 1.75f }, { 5, 2.05f }, { 6, 2.3f }, { 10, 3.3f }, { 11, 3.5f }, { 20, 3.5f } };
		for (const TPair<int32, float>& Day : Days)
		{
			Island.State->CurrentDay = Day.Key;
			Island.GM->InitializeDailyQuotas();
			TestEqual(TEXT("four things to bring"), Island.State->DailyQuotas.Num(), 4);
			for (const FResourceQuotaEntry& Entry : Island.State->DailyQuotas)
			{
				TestEqual(FString::Printf(TEXT("%s on day %d"), *Entry.ResourceId.ToString(), Day.Key), Entry.TargetAmount, Own(Entry.ResourceId, Day.Value));
			}
		}

		const FQuotaDayScalingRow Scaling = Island.GM->GetQuotaDayScaling();
		TestEqual(TEXT("tools below level 2 ask for nothing more"), URocketYardScalingLibrary::GetToolQuotaMultiplier(Scaling, 1.9f), 1.f);
		TestEqual(TEXT("level 2: 5% more"), URocketYardScalingLibrary::GetToolQuotaMultiplier(Scaling, 2.f), 1.05f);
		TestEqual(TEXT("level 4, the best: 15% more"), URocketYardScalingLibrary::GetToolQuotaMultiplier(Scaling, 4.f), 1.15f);

		// day 1 brings nothing: its amounts come on top of day 2's own, at most as much again (F6-02)
		Island.State->CurrentDay = 1;
		Island.GM->InitializeDailyQuotas();
		for (int32 i = 0; i < 3; ++i)
		{
			Island.GM->AdvancePhase();
		}
		TestEqual(TEXT("the second day"), Island.State->CurrentDay, 2);
		for (const FResourceQuotaEntry& Entry : Island.State->DailyQuotas)
		{
			TestEqual(FString::Printf(TEXT("%s with yesterday's"), *Entry.ResourceId.ToString()), Entry.TargetAmount, Own(Entry.ResourceId, 1.2f) + Own(Entry.ResourceId, 1.f));
		}
		Saved = Island.State->DailyQuotas;
		TestTrue(TEXT("the island is saved"), Island.GM->SaveIslandNow());
	}
	{
		FRYTestIsland Again(Prefix, true);
		for (const FResourceQuotaEntry& Entry : Saved)
		{
			const FResourceQuotaEntry* Loaded = Again.State ? Again.State->DailyQuotas.FindByPredicate([&Entry](const FResourceQuotaEntry& E) { return E.ResourceId == Entry.ResourceId; }) : nullptr;
			TestEqual(FString::Printf(TEXT("%s after loading"), *Entry.ResourceId.ToString()), Loaded ? Loaded->TargetAmount : 0, Entry.TargetAmount);
		}
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif // WITH_DEV_AUTOMATION_TESTS
