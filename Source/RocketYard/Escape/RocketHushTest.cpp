// G-160 without starting the game: the noise in the silo, the guard who listens, and the lever beside the rig.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.RocketHush; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Escape/RocketHush.h"
#include "Escape/RocketRigHelper.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRocketHushTest, "RocketYard.RocketHush", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RocketHushTest
{
	constexpr float Tick = 0.05f;

	struct FSilo
	{
		FRYHushLogic Hush;
		FRocketCrewRow Set;
		double Now = 100.0;
		bool bAnyone = true;
		bool bAllowed = true;

		/** One moment on; the news of it */
		ERYHushNews Step()
		{
			Now += Tick;
			return Hush.Step(Now, Tick, bAnyone, bAllowed, Set);
		}
		/** On until there is news or Seconds are over; Took: how long it was */
		ERYHushNews Wait(double Seconds, double* Took = nullptr)
		{
			const double From = Now;
			ERYHushNews News = ERYHushNews::None;
			while (News == ERYHushNews::None && Now - From < Seconds)
			{
				News = Step();
			}
			if (Took)
			{
				*Took = Now - From;
			}
			return News;
		}
	};
}

bool FRYRocketHushTest::RunTest(const FString& Parameters)
{
	using namespace RocketHushTest;
	{
		FSilo Silo;
		Silo.Hush.Make(Silo.Now, Silo.Set.NoiseFull * 0.9f);
		TestTrue(TEXT("Nearly too loud is not too loud"), Silo.Wait(1.0) == ERYHushNews::None && Silo.Hush.Noise > Silo.Set.NoiseFull * 0.85f);
		Silo.Wait(Silo.Set.FadeAfter + Silo.Set.NoiseFull / Silo.Set.NoiseFade + 1.0);
		TestEqual(TEXT("A quiet silo is forgotten"), Silo.Hush.Noise, 0.f);

		// too loud, and everybody keeps still
		double Took = 0.0;
		Silo.Hush.Make(Silo.Now, Silo.Set.NoiseFull);
		TestTrue(TEXT("Too loud brings the guard"), Silo.Step() == ERYHushNews::Steps && Silo.Hush.IsHush());
		TestTrue(TEXT("A noise while he comes is not heard"), Silo.Hush.Hear(Silo.Now, Silo.Set) == ERYHushNews::None);
		TestTrue(TEXT("There is time to stop"), Silo.Wait(10.0, &Took) == ERYHushNews::Listen && FMath::IsNearlyEqual(Took, static_cast<double>(Silo.Set.StepsTime), 0.11));
		TestFalse(TEXT("The first moment does not count"), Silo.Hush.Listens(Silo.Now, Silo.Set));
		TestTrue(TEXT("He listens and goes"), Silo.Wait(20.0, &Took) == ERYHushNews::Quiet && FMath::IsNearlyEqual(Took, static_cast<double>(Silo.Set.ListenTime), 0.11));
		TestTrue(TEXT("Nobody was heard, the noise is gone"), !Silo.Hush.bHeard && Silo.Hush.Noise == 0.f && Silo.Hush.Phase == ERYHush::Rest);
		Silo.Hush.Make(Silo.Now, 500.f);
		TestTrue(TEXT("While he is gone no noise counts"), Silo.Wait(Silo.Set.RestTime + 1.0) == ERYHushNews::None && Silo.Hush.Phase == ERYHush::Calm && Silo.Hush.Noise == 0.f);
	}
	{
		// heard whenever it can be heard: it ends all the same
		FSilo Silo;
		Silo.Hush.Make(Silo.Now, Silo.Set.NoiseFull);
		int32 Heard = 0;
		const double From = Silo.Now;
		do
		{
			Silo.Step();
			Heard += Silo.Hush.Hear(Silo.Now, Silo.Set) == ERYHushNews::Heard ? 1 : 0;
		}
		while (Silo.Hush.Phase != ERYHush::Rest && Silo.Now - From < 60.0);
		TestEqual(TEXT("He hears somebody twice at most"), Heard, 2);
		TestTrue(TEXT("Then he gives up"), Silo.Hush.Phase == ERYHush::Rest && Silo.Hush.bHeard && Silo.Hush.Noise == 0.f);
	}
	{
		FSilo Silo;
		Silo.bAnyone = false;
		Silo.Hush.Make(Silo.Now, Silo.Set.NoiseFull);
		TestTrue(TEXT("Nobody comes to an empty silo"), Silo.Wait(1.0) == ERYHushNews::None && Silo.Hush.Phase == ERYHush::Calm);
		Silo.bAnyone = true;
		TestTrue(TEXT("Somebody is there again"), Silo.Wait(1.0) == ERYHushNews::Steps);
		Silo.bAnyone = false;
		TestTrue(TEXT("Everybody leaves: it is called off"), Silo.Step() == ERYHushNews::CalledOff && Silo.Hush.Phase == ERYHush::Calm && Silo.Hush.Noise == 0.f);
		Silo.bAnyone = true;
		Silo.Hush.Make(Silo.Now, Silo.Set.NoiseFull);
		Silo.Step();
		Silo.bAllowed = false;
		TestTrue(TEXT("The rocket leaves: no hush now"), Silo.Step() == ERYHushNews::CalledOff && Silo.Step() == ERYHushNews::None);
		Silo.Hush.Make(Silo.Now, 500.f);
		TestTrue(TEXT("And none begins"), Silo.Wait(2.0) == ERYHushNews::None && Silo.Hush.Phase == ERYHush::Calm);
	}
	{
		// the lever
		const FRocketCrewRow Set;
		FRYLeverLogic Lever;
		double Now = 10.0;
		auto Wait = [&](double Seconds, bool bLoaded)
		{
			for (const double End = Now + Seconds; Now < End;)
			{
				Now += Tick;
				if (Lever.Step(Now, bLoaded, 0.7f, Set))
				{
					return true;
				}
			}
			return false;
		};
		TestFalse(TEXT("Nobody holds it, nobody helps"), Lever.Helps());
		Lever.Take(Now, 0.5f, Set);
		TestTrue(TEXT("Taken, it helps"), Lever.Helps());
		TestFalse(TEXT("Nothing pulls while nobody works"), Wait(60.0, false));
		const double From = Now;
		TestTrue(TEXT("The load shifts while somebody works"), Wait(Set.ShiftMax + 1.0, true) && Lever.Lean == 1 && Lever.Helps());
		TestTrue(TEXT("Not at once, not too late"), Now - From > Set.ShiftMin * 0.4 && Now - From < Set.ShiftMax + 0.2);
		TestFalse(TEXT("An answer to an older shift counts for nothing"), Lever.Pull(Now, static_cast<uint8>(Lever.Serial - 1), -1, 0.5f, Set));
		TestTrue(TEXT("Pulled back the other way it is steady"), Lever.Pull(Now, Lever.Serial, -1, 0.5f, Set) && Lever.Lean == 0 && Lever.Helps());
		TestTrue(TEXT("It shifts again"), Wait(Set.ShiftMax + 1.0, true));
		TestTrue(TEXT("Pulled along with the load it slips"), Lever.Pull(Now, Lever.Serial, 1, 0.5f, Set) && !Lever.Helps());
		TestFalse(TEXT("It stays down until he has it"), Wait(10.0, true));
		TestTrue(TEXT("He has it again"), Lever.Pull(Now, Lever.Serial, -1, 0.5f, Set) && Lever.Helps());
		TestTrue(TEXT("And once more"), Wait(Set.ShiftMax + 1.0, true) && Lever.Helps());
		TestTrue(TEXT("Nobody pulls: it slips"), Wait(Set.ShiftTime + 0.2, true) && !Lever.Helps());
		Lever.Let();
		TestTrue(TEXT("Let go"), !Lever.Helps() && Lever.Lean == 0 && !Wait(20.0, true));

		uint8 Serial = 0;
		int32 Way = 0;
		TestTrue(TEXT("What he sends arrives"), FRYLeverLogic::Unpack(FRYLeverLogic::Pack(200, 1), Serial, Way) && Serial == 200 && Way == 1
			&& FRYLeverLogic::Unpack(FRYLeverLogic::Pack(255, -1), Serial, Way) && Serial == 255 && Way == -1);
		TestTrue(TEXT("Nonsense does not"), !FRYLeverLogic::Unpack(-1, Serial, Way) && !FRYLeverLogic::Unpack(512, Serial, Way));
	}
	return true;
}

#endif
