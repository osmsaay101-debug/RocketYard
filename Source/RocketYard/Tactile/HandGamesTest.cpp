// G-120 without starting the game: the cell lock and the rocket's assembly, the player's and the server's copy of the rules. The
// server's copy gets only the inputs, as over the network, and must come to the same end.
// G-160: the same for two at the rig: with the lever held, slipping, work taken over and work shaken loose.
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

	/** G-160: the rocket's work with what the worker's machine adds to his hand (the lever, what a hush cost) */
	struct FRocketRun
	{
		RYRocket::FLogic Mine, Theirs;
		std::vector<uint8_t> MyKept, TheirKept;
		bool bSame = true;

		void Start(uint32 Seed, const std::vector<float>& Params)
		{
			Mine.Start(Seed, Params);
			Theirs.Start(Seed, Params);
			Compare();
		}
		void Both(int32 Id, int32 A)
		{
			FRYTaskInput In;
			In.Step = Mine.StepIndex;
			In.Id = static_cast<uint8>(Id);
			In.A = static_cast<int16>(A);
			Mine.Input(In);
			Theirs.Input(In);
			Compare();
		}
		void Compare()
		{
			Mine.Keep(MyKept);
			Theirs.Keep(TheirKept);
			bSame = bSame && MyKept == TheirKept && Mine.Cur == Theirs.Cur && Mine.bHelp == Theirs.bHelp && Mine.Misses == Theirs.Misses && Mine.Outcome == Theirs.Outcome;
		}
		/** Plays on until Stop says so or the work is done. EachStep: before the bot's hand. False: it never came to an end */
		template <typename EachStepType, typename StopType>
		bool Play(EachStepType&& EachStep, StopType&& Stop)
		{
			for (int32 Steps = 0; Steps < 60 * 180; ++Steps)
			{
				if (Mine.Outcome != 0 || Stop(Mine))
				{
					return true;
				}
				Mine.Step();
				Theirs.Step();
				EachStep(Mine.StepIndex);
				std::vector<FRYTaskInput> Moves;
				Mine.Bot(Moves);
				for (FRYTaskInput& In : Moves)
				{
					In.Step = Mine.StepIndex;
					Mine.Input(In);
					Theirs.Input(In);
				}
				Compare();
				Mine.Events.clear();
				Theirs.Events.clear();
			}
			return false;
		}
		bool Done() const { return bSame && Mine.Outcome == 1 && Theirs.Outcome == 1; }
		/** The task at hand is about half done */
		static bool IsHalf(const RYRocket::FLogic& Work)
		{
			return Work.DoneT <= 0 && (Work.Cur == RYRocket::TaskBolts ? Work.Bolts[1].Prog > RYRocket::BoltAngle * 0.5
				: Work.Cur == RYRocket::TaskSeam ? Work.Seam[RYRocket::NumSeam / 2].Fill >= 1 : Work.Round == 1 && Work.InGreen > RYRocket::GaugeHold * 0.3);
		}
		/** 0..: how much of the task at hand is done, in bolts, points of the seam or rounds */
		static double Share(const RYRocket::FLogic& Work)
		{
			double Sum = Work.Cur == RYRocket::TaskGauge ? Work.Round + Work.InGreen / RYRocket::GaugeHold : 0;
			for (const RYRocket::FBolt& Bolt : Work.Bolts) { Sum += Work.Cur == RYRocket::TaskBolts ? Bolt.Share() : 0; }
			for (const RYRocket::FSeamPoint& Point : Work.Seam) { Sum += Work.Cur == RYRocket::TaskSeam ? Point.Fill : 0; }
			return Sum;
		}
	};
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

	// G-160: two at the rig
	const auto Nothing = [](int32) {};
	const auto ToTheEnd = [](const RYRocket::FLogic&) { return false; };
	for (int32 Stage = 0; Stage < RYRocket::Stages; ++Stage)
	{
		const std::vector<float> Whole = { static_cast<float>(Stage), 0.f, 3.f };
		HandGames::FRocketRun Alone, Helped, Flicker;
		Alone.Start(40 + Stage, Whole);
		TestTrue(TEXT("Alone it still works"), Alone.Play(Nothing, ToTheEnd) && Alone.Done());

		// the bot turns faster than a bare hand may as soon as the lever is held
		Helped.Start(40 + Stage, Whole);
		Helped.Both(RYRocket::InHelp, 1);
		TestTrue(TEXT("With the lever held both sides come to the same end"), Helped.Play(Nothing, ToTheEnd) && Helped.Done());
		TestTrue(TEXT("Help saves time"), Helped.Mine.Time() < Alone.Mine.Time());
		TestEqual(TEXT("With help the fast hand strips nothing"), Helped.Mine.Misses, Alone.Mine.Misses);

		Flicker.Start(40 + Stage, Whole);
		const auto OnAndOff = [&Flicker](int32 Step)
		{
			if (Step % 41 == 0 || Step % 97 == 0)
			{
				Flicker.Both(RYRocket::InHelp, Flicker.Mine.bHelp ? 0 : 1);
			}
		};
		TestTrue(TEXT("A lever that slips again and again does not split the copies"), Flicker.Play(OnAndOff, ToTheEnd) && Flicker.Done());
		AddInfo(FString::Printf(TEXT("rocket stage %d: alone %.1f s, helped %.1f s, on and off %.1f s with %d mistakes"), Stage + 1, Alone.Mine.Time(), Helped.Mine.Time(), Flicker.Mine.Time(), Flicker.Mine.Misses));
	}
	{
		// a client that claims a helper nobody sees
		RYRocket::FLogic Server;
		Server.Start(5, { 0.f, 0.f, 3.f });
		Server.MayHelp = [] { return false; };
		FRYTaskInput In;
		In.Id = RYRocket::InHelp;
		In.A = 1;
		Server.Input(In);
		TestFalse(TEXT("The server's copy believes in no helper that is not there"), Server.bHelp);
	}
	for (int32 Task = 0; Task < RYRocket::TasksInStage; ++Task)
	{
		// one begins, another one goes on: from what the server kept
		HandGames::FRocketRun First, Next;
		First.Start(60 + Task, { 1.f, static_cast<float>(Task), static_cast<float>(Task + 1) });
		TestTrue(TEXT("The first one gets half way"), First.Play(Nothing, &HandGames::FRocketRun::IsHalf) && First.bSame && First.Mine.Outcome == 0);
		std::vector<float> Params = { 1.f, static_cast<float>(Task), static_cast<float>(Task + 1), 0.f, 0.f, 0.f, 2.f, 0.f, 0.f, 0.f, 0.f }; // G-173: no task of its own for any part
		TestEqual(TEXT("The kept work has the size of its task"), static_cast<int32>(First.TheirKept.size()), RYRocket::KeptSize(Task));
		for (const uint8_t V : First.TheirKept)
		{
			Params.push_back(V);
		}
		Next.Start(80 + Task, Params);
		TestTrue(TEXT("The next one finds it as it was left"), Next.bSame && Next.MyKept == First.TheirKept);
		const bool bEnds = Next.Play(Nothing, ToTheEnd) && Next.Done();
		HandGames::FRocketRun Fresh;
		Fresh.Start(80 + Task, { 1.f, static_cast<float>(Task), static_cast<float>(Task + 1) });
		TestTrue(TEXT("He ends it on both sides, sooner than from the beginning"), bEnds && Fresh.Play(Nothing, ToTheEnd) && Next.Mine.Time() < Fresh.Mine.Time());

		// the guard heard it: half of the task comes loose, once for each time
		const double Before = HandGames::FRocketRun::Share(First.Mine);
		First.Both(RYRocket::InSetback, 1);
		const double After = HandGames::FRocketRun::Share(First.Mine);
		TestTrue(TEXT("Half of it is gone on both sides"), First.bSame && FMath::IsNearlyEqual(After, Before * 0.5, 0.001));
		First.Both(RYRocket::InSetback, 1);
		TestTrue(TEXT("The same one does not count twice"), FMath::IsNearlyEqual(HandGames::FRocketRun::Share(First.Mine), After, 0.0001));
		TestTrue(TEXT("The work goes on to its end"), First.Play(Nothing, ToTheEnd) && First.Done());
	}
	return true;
}

#endif
