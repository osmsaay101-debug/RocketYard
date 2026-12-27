// G-216..G-219 without starting the game: the twelve fitting games (the player's and the server's copy of the rules), the helicopter's plan
// and the way of a part from the order to the rocket.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.RocketFit; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Escape/RocketDelivery.h"
#include "Escape/RocketFitRules.h"
#include "Escape/RocketFitView.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRocketFitTest, "RocketYard.RocketFit", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RocketFitTest
{
	struct FRun
	{
		std::unique_ptr<RYFit::FGame> Mine, Theirs;
		bool bSame = true;
		int32 Slips = 0;

		FRun(int32 Number, const std::vector<float>& Params) : Mine(RYFit::MakeGame(Number)), Theirs(RYFit::MakeGame(Number))
		{
			Mine->Start(5, Params);
			Theirs->Start(5, Params);
		}
		/** The bot's hand moves Mine; every input goes to Theirs at the same step */
		void Play(double Seconds)
		{
			for (int32 i = 0; i < Seconds * 60.0 && Mine->Outcome == 0; ++i)
			{
				Mine->Step();
				Theirs->Step();
				std::vector<FRYTaskInput> Moves;
				Mine->Bot(Moves);
				for (FRYTaskInput& In : Moves)
				{
					In.Step = Mine->StepIndex;
					Mine->Input(In);
					Theirs->Input(In);
				}
				for (const FRYTaskEvent& E : Mine->Events)
				{
					Slips += E.Id == RYFit::EvSlip ? 1 : 0;
				}
				Mine->Events.clear();
				Theirs->Events.clear();
				bSame = bSame && Kept(*Mine) == Kept(*Theirs) && Mine->Outcome == Theirs->Outcome;
			}
		}
		static std::vector<uint8_t> Kept(const RYFit::FGame& Game)
		{
			std::vector<uint8_t> Out;
			Game.Keep(Out);
			return Out;
		}
	};
}

bool FRYRocketFitTest::RunTest(const FString& Parameters)
{
	using namespace RocketFitTest;
	for (int32 Number = 1; Number <= RYFit::NumGames; ++Number)
	{
		double Longest = 0.0;
		for (int32 Look = 0; Look < 5; ++Look)
		{
			FRun Whole(Number, { static_cast<float>(Look) });
			Whole.Play(90.0);
			Longest = FMath::Max(Longest, Whole.Mine->Time());
			TestTrue(FString::Printf(TEXT("game %d, look %d: done on both sides, no slip"), Number, Look), Whole.bSame && Whole.Mine->Outcome == 1 && Whole.Theirs->Outcome == 1 && Whole.Slips == 0);

			// left half way: the next one goes on from what the server kept
			FRun First(Number, { static_cast<float>(Look) });
			First.Play(Whole.Mine->Time() * 0.6);
			const std::vector<uint8_t> Kept = FRun::Kept(*First.Theirs);
			std::vector<float> Params = { static_cast<float>(Look) };
			for (const uint8_t V : Kept)
			{
				Params.push_back(V);
			}
			FRun Next(Number, Params);
			Next.Play(90.0);
			TestTrue(FString::Printf(TEXT("game %d, look %d: taken over"), Number, Look), Next.bSame && Next.Mine->Outcome == 1);
		}
		// a job that was saved before the games were changed (G-232): so many pieces each had then
		static constexpr int32 Were[] = { 3, 4, 3, 4, 3, 3, 16, 3, 3, 3, 3, 5 };
		std::vector<float> Old(1 + Were[Number - 1], 0.f);
		Old[1] = 240.f;
		FRun Resumed(Number, Old);
		TestTrue(FString::Printf(TEXT("game %d: an old save begins anew or keeps its first piece"), Number), (Resumed.Mine->Done[0] >= 1) == (Resumed.Mine->Num == Were[Number - 1]));
		Resumed.Play(90.0);
		TestTrue(FString::Printf(TEXT("game %d: an old save can be finished"), Number), Resumed.bSame && Resumed.Mine->Outcome == 1);
		AddInfo(FString::Printf(TEXT("fitting game %d: %.1f s at most"), Number, Longest));
	}

	// The helicopter: no jumps, the load comes down all the time and lands on the ground
	double Before = FRocketDropPlan::LoadHeight(0.0);
	FVector Heli = FRocketDropPlan::HeliAt(0.0);
	bool bSmooth = true, bDown = true;
	for (double T = 0.0; T < FRocketDropPlan::Gone; T += 0.05)
	{
		const FVector Now = FRocketDropPlan::HeliAt(T);
		const double Height = FRocketDropPlan::LoadHeight(T);
		bSmooth = bSmooth && FVector::Dist(Now, Heli) < 260.0 && FMath::Abs(Height - Before) < 90.0;
		bDown = bDown && (T < FRocketDropPlan::Releases + 0.1 || Height <= Before);
		Heli = Now;
		Before = Height;
	}
	TestTrue(TEXT("The helicopter and its load never jump"), bSmooth);
	TestTrue(TEXT("The load only goes down"), bDown);
	TestTrue(TEXT("It comes from far away and leaves again"), FRocketDropPlan::HeliAt(0.0).Size2D() > 20000.0 && FRocketDropPlan::HeliAt(FRocketDropPlan::Gone).Size2D() > 20000.0);
	TestTrue(TEXT("It hovers over the crater"), FRocketDropPlan::HeliAt(FRocketDropPlan::Releases).Size2D() < 60.0);
	TestTrue(TEXT("It lands softly"), FRocketDropPlan::LoadHeight(FRocketDropPlan::Lands - 0.05) < 30.0);

	// The board is seen whole on every screen
	for (const float Aspect : { 4.f / 3.f, 16.f / 10.f, 16.f / 9.f, 21.f / 9.f })
	{
		const FVector2D Seen = FRocketFraming::HalfView(64.f, Aspect, true);
		const double Far = FRocketFraming::Distance(FVector2D(33.5, 21.0), Seen, 56.0);
		TestTrue(TEXT("The board fits the screen"), Seen.X * Far >= 33.5 && Seen.Y * Far >= 21.0);
	}
	return true;
}

#endif
