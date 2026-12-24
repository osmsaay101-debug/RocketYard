// G-120 without starting the game: the cell lock and the rocket's assembly, the player's and the server's copy of the rules. The
// server's copy gets only the inputs, as over the network, and must come to the same end.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.HandGames; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/LockPickRules.h"
#include "Escape/RocketAssemblyRules.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYHandGamesTest, "RocketYard.HandGames", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace HandGames
{
	struct FRun
	{
		int32 TasksDone = 0;
		int32 Sets = 0;
		int32 BothButtons = 0;
	};

	/** The bot plays Mine; every input goes to Theirs too, at the same step. Returns the seconds it took (-1: no end) */
	template <typename LogicType, typename WatchType>
	double Play(LogicType& Mine, LogicType& Theirs, uint32 Seed, const std::vector<float>& Params, WatchType&& Watch)
	{
		Mine.Start(Seed, Params);
		Theirs.Start(Seed, Params);
		while (Mine.StepIndex < 60 * 180 && Mine.Outcome == 0)
		{
			Mine.Step();
			Theirs.Step();
			std::vector<FRYTaskInput> Moves;
			Mine.Bot(Moves);
			for (FRYTaskInput& In : Moves)
			{
				In.Step = Mine.StepIndex;
				Mine.Input(In);
				Theirs.Input(In);
			}
			Watch(Mine);
			Mine.Events.clear();
		}
		return Mine.Outcome != 0 ? Mine.Time() : -1.0;
	}
}

bool FRYHandGamesTest::RunTest(const FString& Parameters)
{
	// the lock: opened with the tension held all the way
	for (uint32 Seed = 1; Seed <= 5; ++Seed)
	{
		RYLockPick::FLogic Mine, Theirs;
		HandGames::FRun Run;
		const double Seconds = HandGames::Play(Mine, Theirs, Seed, {}, [&Run](const RYLockPick::FLogic& Lock)
		{
			Run.BothButtons += Lock.bTension && Lock.bHold ? 1 : 0;
			for (const FRYTaskEvent& E : Lock.Events)
			{
				Run.Sets += E.Id == RYLockPick::EvSet ? 1 : 0;
			}
		});
		AddInfo(FString::Printf(TEXT("lock %u: %.1f s"), Seed, Seconds));
		TestTrue(TEXT("The lock opens on both sides"), Mine.Outcome == 1 && Theirs.Outcome == 1);
		TestTrue(TEXT("Five pins, both buttons down at once, no force"), Run.Sets == RYLockPick::NumPins && Run.BothButtons > 0 && Theirs.Miss == 0);
	}
	// pushing without tension breaks the pick at the third force
	{
		RYLockPick::FLogic Lock;
		Lock.Start(7, {});
		for (int32 i = 0; i < 600 && Lock.Outcome == 0; ++i)
		{
			Lock.Step();
			FRYTaskInput In;
			In.Id = i % 60 == 0 ? RYLockPick::InPress : i % 60 == 50 ? RYLockPick::InRelease : 0;
			Lock.Input(In);
		}
		TestTrue(TEXT("Three forces break the pick"), Lock.Outcome == 2 && Lock.Miss == RYLockPick::MaxMiss);
	}
	// the rocket: every stage, then only the last task of one
	for (int32 Stage = 0; Stage < RYRocket::Stages; ++Stage)
	{
		RYRocket::FLogic Mine, Theirs;
		HandGames::FRun Run;
		const double Seconds = HandGames::Play(Mine, Theirs, 11 + Stage, { static_cast<float>(Stage), 0.f, 3.f }, [&Run](const RYRocket::FLogic& Work)
		{
			for (const FRYTaskEvent& E : Work.Events)
			{
				Run.TasksDone += E.Id == RYRocket::EvTaskDone ? 1 : 0;
			}
		});
		AddInfo(FString::Printf(TEXT("rocket stage %d: %.1f s, %d mistakes"), Stage + 1, Seconds, Mine.Misses));
		TestTrue(TEXT("Bolts, seam and gauge are done on both sides"), Mine.Outcome == 1 && Theirs.Outcome == 1 && Run.TasksDone == 3);
	}
	{
		RYRocket::FLogic Mine, Theirs;
		HandGames::FRun Run;
		HandGames::Play(Mine, Theirs, 3, { 1.f, 2.f, 3.f }, [&Run](const RYRocket::FLogic& Work) { Run.TasksDone += Work.Cur == RYRocket::TaskGauge ? 1 : 0; });
		TestTrue(TEXT("The next player goes on at the gauge, bolts and seam are there"),
			Mine.Outcome == 1 && Run.TasksDone > 0 && Mine.Bolts[0].bDone && Mine.Seam[0].Fill >= 1);
	}
	return true;
}

#endif
