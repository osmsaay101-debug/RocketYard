// G-153 without a world: the rules of arm wrestling, played by bots a few hundred times. Reading the other (bursts, bracing against his surge,
// striking as it ends) has to beat hammering clearly, hammering must not pay against bursts either, and two equal players have equal chances.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.ArmWrestle.Rules; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/ArmWrestleRules.h"
#include "Math/RandomStream.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYArmWrestleRulesTest, "RocketYard.ArmWrestle.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RYArmWrestleTestLocal
{
	enum class EStyle : uint8
	{
		Hammer,  // presses and presses
		Burst,   // pushes and rests by the clock, never looks at the other
		Read,    // bursts too, braces when it sees a surge and strikes when that ends
		Hide     // braces all the time, lets go only for a counter-move
	};

	struct FBot
	{
		EStyle Style = EStyle::Hammer;
		float Rate = 7.f;    // presses a second
		float React = 0.3f;  // seconds until it has seen something
		float Phase = 0.f;
		float NextPress = 0.f;
		float Rested = 0.f;
		float SurgeSeen = 0.f; // for how long the other has surged (+) or not (-)
		float MySurge = 0.f;
		bool bBrace = false;

		void Act(FRYArmWrestleMatch& M, int32 Me, float T, float Dt, FRandomStream& Rng)
		{
			const uint8 Mine = 1 << Me;
			const uint8 His = 1 << (1 - Me);
			const bool bHisSurge = (M.SurgeMask & His) != 0;
			SurgeSeen = bHisSurge ? FMath::Max(SurgeSeen, 0.f) + Dt : FMath::Min(SurgeSeen, 0.f) - Dt;
			MySurge = (M.SurgeMask & Mine) ? MySurge + Dt : 0.f;
			bool bPush = true;
			if (Style == EStyle::Burst)
			{
				bPush = FMath::Fmod(T + Phase, 1.75f) < 1.3f;
			}
			else if (Style == EStyle::Read)
			{
				bBrace = bBrace ? SurgeSeen > -React : SurgeSeen > React;
				if (MySurge > 1.15f && !(M.SpentMask & His))
				{
					Rested = T + 0.45f; // lets go before the arm is spent
				}
				bPush = !bBrace && T >= Rested;
			}
			else if (Style == EStyle::Hide)
			{
				bBrace = !((M.CounterMask & Mine) && SurgeSeen < -React);
				bPush = !bBrace;
			}
			if (bPush && T >= NextPress)
			{
				M.Press(Me, bBrace);
				NextPress = T + Rng.FRandRange(0.75f, 1.25f) / Rate;
			}
		}
	};

	/** The share of the matches A wins, a draw counts half */
	float Play(const FBot& A, const FBot& B, int32 Matches, float Dt = 1.f / 60.f)
	{
		const FRYArmWrestleNumbers Numbers;
		FRandomStream Rng(153);
		float Won = 0.f;
		for (int32 k = 0; k < Matches; ++k)
		{
			// the sides change, so does who comes first in a frame
			const int32 SideA = k % 2;
			FBot Bots[2] = { SideA == 0 ? A : B, SideA == 0 ? B : A };
			Bots[0].Phase = Rng.FRandRange(0.f, 1.f);
			Bots[1].Phase = Rng.FRandRange(0.f, 1.f);
			FRYArmWrestleMatch M;
			M.Start(Numbers);
			for (float T = 0.f; T < Numbers.FightSeconds && !M.IsPinned(); T += Dt)
			{
				const int32 First = Rng.RandRange(0, 1);
				Bots[First].Act(M, First, T, Dt, Rng);
				Bots[1 - First].Act(M, 1 - First, T, Dt, Rng);
				M.Step(Dt, (Bots[0].bBrace ? 1 : 0) | (Bots[1].bBrace ? 2 : 0));
			}
			const int32 Winner = M.Leader();
			Won += Winner < 0 ? 0.5f : (Winner == SideA ? 1.f : 0.f);
		}
		return Won / Matches;
	}

	FBot Make(EStyle Style, float Rate, float React = 0.3f)
	{
		FBot Bot;
		Bot.Style = Style;
		Bot.Rate = Rate;
		Bot.React = React;
		return Bot;
	}
}

bool FRYArmWrestleRulesTest::RunTest(const FString& Parameters)
{
	using namespace RYArmWrestleTestLocal;
	constexpr int32 Many = 300;
	auto Share = [this](const TCHAR* What, const FBot& A, const FBot& B, float Dt = 1.f / 60.f)
	{
		const float Won = Play(A, B, Many, Dt);
		AddInfo(FString::Printf(TEXT("%s: %.0f%%"), What, Won * 100.f));
		return Won;
	};

	// ---- what pays
	TestTrue(TEXT("reading beats hammering at the same pace"), Share(TEXT("read 6 against hammer 6"), Make(EStyle::Read, 6.f), Make(EStyle::Hammer, 6.f)) > 0.8f);
	TestTrue(TEXT("reading beats faster hammering"), Share(TEXT("read 6 against hammer 7"), Make(EStyle::Read, 6.f), Make(EStyle::Hammer, 7.f)) > 0.8f);
	TestTrue(TEXT("a slower hand with slower eyes still beats hammering"), Share(TEXT("read 5, 0.45 s, against hammer 7"), Make(EStyle::Read, 5.f, 0.45f), Make(EStyle::Hammer, 7.f)) > 0.7f);
	TestTrue(TEXT("bursts beat hammering"), Share(TEXT("burst 7 against hammer 7"), Make(EStyle::Burst, 7.f), Make(EStyle::Hammer, 7.f)) > 0.7f);
	TestTrue(TEXT("reading beats bursts by the clock"), Share(TEXT("read 7 against burst 7"), Make(EStyle::Read, 7.f), Make(EStyle::Burst, 7.f)) > 0.6f);
	TestTrue(TEXT("a macro loses to a hand"), Share(TEXT("hammer 6.7 against macro 20"), Make(EStyle::Hammer, 6.7f), Make(EStyle::Hammer, 20.f)) > 0.8f);
	TestTrue(TEXT("hiding behind the brace loses"), Share(TEXT("hide against hammer 7"), Make(EStyle::Hide, 6.f), Make(EStyle::Hammer, 7.f)) < 0.2f);

	// ---- equal players
	const float Hammers = Share(TEXT("hammer 7 against hammer 7"), Make(EStyle::Hammer, 7.f), Make(EStyle::Hammer, 7.f));
	const float Readers = Share(TEXT("read 6 against read 6"), Make(EStyle::Read, 6.f), Make(EStyle::Read, 6.f));
	TestTrue(TEXT("two equal hammerers have about equal chances"), FMath::Abs(Hammers - 0.5f) < 0.12f);
	TestTrue(TEXT("two equal readers have about equal chances"), FMath::Abs(Readers - 0.5f) < 0.12f);
	TestTrue(TEXT("a server at 15 frames a second plays the same game"), Share(TEXT("read 6 against hammer 7 at 15 fps"), Make(EStyle::Read, 6.f), Make(EStyle::Hammer, 7.f), 1.f / 15.f) > 0.8f);

	// ---- the single rules
	const FRYArmWrestleNumbers N;
	FRYArmWrestleMatch M;
	auto Hold = [&M](float Seconds, float PressesPerSecond, uint8 Braces)
	{
		// side 0 presses, Braces hold
		float Due = 0.f;
		for (float T = 0.f; T < Seconds; T += 0.02f)
		{
			for (Due += PressesPerSecond * 0.02f; Due >= 1.f; Due -= 1.f)
			{
				M.Press(0, (Braces & 1) != 0);
			}
			M.Step(0.02f, Braces);
		}
	};
	M.Start(N);
	Hold(1.f, 7.f, 0);
	TestTrue(TEXT("a fast pace is a surge"), M.SurgeMask == 1 && M.SpentMask == 0 && M.Balance > 0.2f);
	Hold(1.4f, 7.f, 0);
	TestTrue(TEXT("a surge that goes on spends the arm"), M.SurgeMask == 0 && M.SpentMask == 1);
	TestEqual(TEXT("nobody braced: no counter-move"), static_cast<int32>(M.CounterMask), 0);
	TestFalse(TEXT("so a press is a press"), M.Press(1, false));

	const float Open = M.Balance;
	M.Start(N);
	Hold(2.4f, 7.f, 2);
	TestTrue(TEXT("a brace takes most of the push"), M.Balance < Open * 0.4f);
	TestEqual(TEXT("he held through the surge: his counter-move is ready"), static_cast<int32>(M.CounterMask), 2);
	TestFalse(TEXT("not while he still holds"), M.Press(1, true));
	const float Before = M.Balance;
	TestTrue(TEXT("the first press after letting go strikes"), M.Press(1, false) && FMath::IsNearlyEqual(Before - M.Balance, N.CounterPush, 0.001f));
	TestFalse(TEXT("only once"), M.Press(1, false));
	M.Start(N);
	Hold(2.4f, 7.f, 2);
	Hold(1.f, 0.f, 0);
	TestEqual(TEXT("too late: it is gone"), static_cast<int32>(M.CounterMask), 0);

	M.Start(N);
	Hold(2.6f, 20.f, 2);
	TestTrue(TEXT("hammering against a brace cramps the arm"), M.Cramp[0] > 0.f && M.Grip[0] < 0.3f);
	TestTrue(TEXT("a cramped arm does nothing"), !M.Press(0, false) && M.SurgeMask == 0);
	return true;
}

#endif
