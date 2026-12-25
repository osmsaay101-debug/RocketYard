// G-159 without starting the game: a slow pull is quiet, a jerk is loud, only holding on works too, letting go early leaves the cob on.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.CornPull; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "WorkStations/CornPull.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCornPullTest, "RocketYard.CornPull", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace CornPullTest
{
	constexpr float Frame = 1.f / 60.f;

	struct FEnd
	{
		ERYCobPull How = ERYCobPull::Holding;
		float After = 0.f;
	};

	/** The hand pulls evenly and is there after FullAfter (below 0: it only holds), and lets go after LetGoAfter (below 0: never) */
	FEnd Play(const FCornPullRow& Rules, float FullAfter, float LetGoAfter, float Slack = 0.f)
	{
		FRYCobPull Pull;
		Pull.Begin(Slack);
		FEnd End;
		while (End.How == ERYCobPull::Holding && End.After < 5.f)
		{
			if (LetGoAfter >= 0.f && End.After >= LetGoAfter)
			{
				Pull.LetGo();
			}
			else if (FullAfter >= 0.f)
			{
				Pull.Tug(FullAfter > 0.f ? End.After / FullAfter : 1.f);
			}
			End.How = Pull.Step(Rules, Frame);
			End.After += Frame;
		}
		return End;
	}
}

bool FRYCornPullTest::RunTest(const FString& Parameters)
{
	using namespace CornPullTest;
	const FCornPullRow Rules; // the built-in numbers: the test is about the rules, not about the table

	const FEnd Slow = Play(Rules, 0.6f, -1.f);
	TestTrue(TEXT("a slow pull takes it quietly"), Slow.How == ERYCobPull::Quiet);
	TestTrue(TEXT("... as soon as it is pulled all the way"), Slow.After >= 0.6f && Slow.After < 0.6f + 3.f * Frame);

	const FEnd Jerk = Play(Rules, 0.2f, -1.f);
	TestTrue(TEXT("a jerk tears it off"), Jerk.How == ERYCobPull::Yanked && Jerk.After < 0.2f + 3.f * Frame);

	const FEnd Cheat = Play(Rules, 0.f, -1.f);
	TestTrue(TEXT("pulled all the way at once: loud, and not before the shortest time"), Cheat.How == ERYCobPull::Yanked && Cheat.After >= Rules.MinSeconds);
	const FEnd Flick = Play(Rules, 0.f, Frame);
	TestTrue(TEXT("a flick that lets go at once still has it"), Flick.How == ERYCobPull::Yanked && Flick.After >= Rules.MinSeconds);

	const FEnd Still = Play(Rules, -1.f, -1.f);
	TestTrue(TEXT("only held on to, it comes off quietly"), Still.How == ERYCobPull::Quiet);
	TestTrue(TEXT("... after its time"), Still.After >= Rules.StillSeconds && Still.After < Rules.StillSeconds + 3.f * Frame);
	const FEnd Lazy = Play(Rules, 4.f, -1.f);
	TestTrue(TEXT("a very slow pull is no worse than none"), Lazy.How == ERYCobPull::Quiet && Lazy.After < Rules.StillSeconds + 3.f * Frame);

	TestTrue(TEXT("let go early: nothing"), Play(Rules, 0.6f, 0.3f).How == ERYCobPull::LetGo);
	TestTrue(TEXT("let go at once: nothing"), Play(Rules, -1.f, 0.f).How == ERYCobPull::LetGo);

	TestTrue(TEXT("just too fast is loud on the host"), Play(Rules, Rules.QuietSeconds - 0.03f, -1.f).How == ERYCobPull::Yanked);
	TestTrue(TEXT("... and forgiven a guest, whose words are late"), Play(Rules, Rules.QuietSeconds - 0.03f, -1.f, 0.05f).How == ERYCobPull::Quiet);

	TestTrue(TEXT("towards him counts in full"), FMath::IsNearlyEqual(FRYCobPull::Effort(Rules, Rules.PullDegrees, 0.f), 1.f, 0.001f));
	TestTrue(TEXT("away from him counts nothing"), FRYCobPull::Effort(Rules, -30.f, 0.f) == 0.f);
	TestTrue(TEXT("to the side counts less, both ways the same"), FRYCobPull::Effort(Rules, 0.f, 10.f) > 0.f
		&& FRYCobPull::Effort(Rules, 0.f, 10.f) < FRYCobPull::Effort(Rules, 10.f, 0.f) && FRYCobPull::Effort(Rules, 0.f, -10.f) == FRYCobPull::Effort(Rules, 0.f, 10.f));

	FRYCobPull Hand;
	Hand.Begin();
	float Last = 0.f;
	bool bOnlyOver = true;
	for (int32 i = 0; i < 40; ++i)
	{
		Hand.Tug(i < 20 ? i / 40.f : 0.f); // his machine takes something back: nobody believes it
		Hand.Step(Rules, Frame);
		bOnlyOver &= Hand.GetLean(Rules) >= Last && Hand.GetLean(Rules) <= 1.f;
		Last = Hand.GetLean(Rules);
	}
	TestTrue(TEXT("the stalk leans further and further while he holds it"), bOnlyOver && Last > 0.4f);
	return true;
}

#endif
