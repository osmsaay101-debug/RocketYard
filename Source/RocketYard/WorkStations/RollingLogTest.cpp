// G-361: the balance on a rolling log, played without the game: a steady walker, one who does nothing, one who holds a key, and a hill.
#include "Misc/AutomationTest.h"
#include "WorkStations/RollingLog.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRollingLogTest, "RocketYard.RollingLog", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYRollingLogTest::RunTest(const FString& Parameters)
{
	const FRYLogRules& Rules = FRYLogRules::Get();
	constexpr float Dt = 0.02f;
	enum class EMan { Steady, Slow, Idle, Holds };
	struct FRide { float Seconds = 0.f, Way = 0.f, Speed = 0.f; };
	// Seconds he stays up, at most a minute; React = how late he answers his lean
	auto Ride = [&](EMan Man, float React, float Slope, bool bBrakes, float Seed)
	{
		FRide Out;
		FRYLogBalance B;
		float Side = 0.f, NextLook = 0.f, Speed = 0.f;
		while (Out.Seconds < 60.f)
		{
			if (Man == EMan::Holds)
			{
				Side = 1.f;
			}
			else if (Man != EMan::Idle && Out.Seconds >= NextLook)
			{
				NextLook = Out.Seconds + React;
				const float See = B.Lean + 0.35f * B.LeanSpeed;
				Side = FMath::Abs(See) > 0.14f ? -FMath::Sign(See) : 0.f;
			}
			const float Walk = bBrakes && Speed > Rules.TopSpeed * 0.75f ? -1.f : 1.f;
			Speed = FRYLogBalance::NextSpeed(Rules, Speed, 1, Walk, true, Slope, Dt);
			Out.Way += Speed * Dt;
			Out.Speed = FMath::Max(Out.Speed, Speed);
			Out.Seconds += Dt;
			if (B.Step(Rules, Speed, Rules.FeetSpeed, Side, FRYLogBalance::WobbleAt(Out.Seconds, Seed), Dt))
			{
				break;
			}
		}
		return Out;
	};
	auto Mean = [&](EMan Man, float React, float Slope, bool bBrakes)
	{
		FRide Sum;
		for (int32 i = 0; i < 20; ++i)
		{
			const FRide One = Ride(Man, React, Slope, bBrakes, i / 20.f);
			Sum.Seconds += One.Seconds / 20.f;
			Sum.Way += One.Way / 20.f;
			Sum.Speed = FMath::Max(Sum.Speed, One.Speed);
		}
		return Sum;
	};
	const FRide Steady = Mean(EMan::Steady, 0.2f, 0.f, false), Slow = Mean(EMan::Slow, 0.45f, 0.f, false), Idle = Mean(EMan::Idle, 1.f, 0.f, false), Holds = Mean(EMan::Holds, 1.f, 0.f, false);
	const FRide Hill = Mean(EMan::Steady, 0.2f, -0.25f, false), Brakes = Mean(EMan::Steady, 0.2f, -0.25f, true), Up = Mean(EMan::Steady, 0.2f, 0.25f, false);
	AddInfo(FString::Printf(TEXT("steady %.1f s %.0f m | slow %.1f s %.0f m | idle %.1f s | holds %.1f s | hill %.1f s %.0f cm/s, braking %.1f s | uphill %.0f cm/s"),
		Steady.Seconds, Steady.Way / 100.f, Slow.Seconds, Slow.Way / 100.f, Idle.Seconds, Holds.Seconds, Hill.Seconds, Hill.Speed, Brakes.Seconds, Up.Speed));
	TestTrue(TEXT("a quick player crosses the island on it"), Steady.Seconds > 50.f);
	TestTrue(TEXT("a slow one gets a good part of the way"), Slow.Seconds > 12.f);
	TestTrue(TEXT("nobody stays up without doing anything"), Idle.Seconds > 3.f && Idle.Seconds < 30.f);
	TestTrue(TEXT("who holds one key falls soon, but not at once"), Holds.Seconds > 0.5f && Holds.Seconds < 2.5f);
	TestTrue(TEXT("downhill it runs away from under him, unless he brakes"), Hill.Seconds < 20.f && Brakes.Seconds > 40.f);
	TestTrue(TEXT("it gets up a hill"), Up.Speed > 120.f);
	// Two in step are faster; a log alone comes to rest
	float Two = 0.f, Alone = 330.f, Rolled = 0.f;
	for (int32 i = 0; i < 500; ++i)
	{
		Two = FRYLogBalance::NextSpeed(Rules, Two, 2, 1.f, true, 0.f, Dt);
		Alone = FRYLogBalance::NextSpeed(Rules, Alone, 0, 0.f, true, 0.f, Dt);
		Rolled += Alone * Dt;
	}
	TestTrue(TEXT("two in step are much faster"), Two > Rules.TopSpeed * 1.4f);
	TestTrue(TEXT("alone it rolls on and stops"), Alone == 0.f && Rolled > 400.f && Rolled < 1600.f);
	return true;
}

#endif
