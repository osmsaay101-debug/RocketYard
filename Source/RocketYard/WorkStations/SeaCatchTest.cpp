// Rocket Yard - G-196: what a fish has inside goes by its weight, and by the shares of DT_FishGems.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.SeaCatch; Quit" -unattended -nosplash -nullrhi

#include "Misc/AutomationTest.h"
#include "WorkStations/SeaCatch.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSeaCatchGemsTest, "RocketYard.SeaCatch.Gems", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSeaCatchGemsTest::RunTest(const FString& Parameters)
{
	TMap<FName, int32> Found;
	int32 All = 0, HeavyEmpty = 0, LightFull = 0;
	for (int32 t = 0; t < static_cast<int32>(ESeaCatchType::Count); ++t)
	{
		const ESeaCatchType Type = static_cast<ESeaCatchType>(t);
		const FSeaCatchRow& Row = FRYSeaCatch::Get(Type);
		if (Row.AverageKg <= 0.f || Row.LeastGems > 0)
		{
			continue; // junk, and the shark, which always has something
		}
		for (int32 i = 0; i < 1000; ++i)
		{
			TArray<FInventoryItemData> Gems;
			FRYSeaCatch::RollGems(FRYSeaCatch::FishItem(Type, Row.AverageKg * FMath::FRandRange(1.001f, 2.f)), Gems);
			HeavyEmpty += Gems.IsEmpty() ? 1 : 0;
			for (const FInventoryItemData& Gem : Gems)
			{
				++Found.FindOrAdd(Gem.ItemId);
				++All;
			}
			FRYSeaCatch::RollGems(FRYSeaCatch::FishItem(Type, Row.AverageKg * FMath::FRandRange(0.55f, 1.f)), Gems);
			LightFull += Gems.IsEmpty() ? 0 : 1;
		}
	}
	TestTrue(TEXT("fish were opened"), All > 0);
	TestEqual(TEXT("heavy fish with nothing inside"), HeavyEmpty, 0);
	TestEqual(TEXT("average and light fish with something inside"), LightFull, 0);
	const TPair<const TCHAR*, float> Shares[] = { { TEXT("RarePearl"), 0.35f }, { TEXT("GoldNugget"), 0.30f }, { TEXT("MineRuby"), 0.20f }, { TEXT("Emerald"), 0.10f }, { TEXT("Diamond"), 0.05f } };
	TestEqual(TEXT("kinds of gems"), Found.Num(), static_cast<int32>(UE_ARRAY_COUNT(Shares)));
	for (const TPair<const TCHAR*, float>& Share : Shares)
	{
		TestEqual(Share.Key, Found.FindRef(FName(Share.Key)) / static_cast<float>(FMath::Max(1, All)), Share.Value, 0.02f);
	}
	return true;
}

#endif
