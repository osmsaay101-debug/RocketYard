// Rocket Yard - G-342: how angry a hive gets
#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "WorkStations/BeeSwarm.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYHiveMoodTest, "RocketYard.HiveMood", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

bool FRYHiveMoodTest::RunTest(const FString& Parameters)
{
	const FRYBeeRulesRow Rules;
	// a careful one: the first blow is always beside the sparkle (there is none yet), then only on it
	FRYHiveMood Careful;
	Careful.Add(0.0, Rules.BlowAnger, Rules.Calm);
	for (int32 i = 1; i < 5; ++i)
	{
		Careful.Add(i, 0.f, Rules.Calm);
	}
	TestTrue(TEXT("who hits the sparkle leaves them quiet"), Careful.At(5.0, Rules.Calm) <= 0.f);

	// eight blows anywhere, one a second
	FRYHiveMood Hasty;
	int32 Out = 0;
	for (int32 i = 0; i < 7 && Out == 0; ++i)
	{
		Hasty.Add(i, Rules.BlowAnger, Rules.Calm);
		Out = Hasty.Anger >= Rules.Limit ? i + 1 : 0;
	}
	TestTrue(FString::Printf(TEXT("hard blows bring them out before the tree is down (blow %d)"), Out), Out >= 3 && Out <= 6);

	// the saw needs 1.4 s for a tree: in one go they come out, in two goes with a rest they do not
	FRYHiveMood Saw;
	Saw.Add(0.0, 1.35f * Rules.SawAnger, Rules.Calm);
	TestTrue(TEXT("the saw in one go"), Saw.Anger >= Rules.Limit);
	FRYHiveMood Rests;
	Rests.Add(0.0, 0.7f * Rules.SawAnger, Rules.Calm);
	Rests.Add(5.0, 0.7f * Rules.SawAnger, Rules.Calm);
	TestTrue(TEXT("the saw with a rest"), Rests.Anger < Rules.Limit);
	return true;
}
#endif
