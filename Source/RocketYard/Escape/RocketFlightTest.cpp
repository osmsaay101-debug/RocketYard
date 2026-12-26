// Rocket Yard - G-173: the way of the rocket (never down, never back, away at the right time)
#include "CoreMinimal.h"
#include "Escape/RocketFlight.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRocketFlightTest, "RocketYard.Rocket.Flight", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYRocketFlightTest::RunTest(const FString& Parameters)
{
	TestNotNull(TEXT("DT_RocketFlight exists"), FRocketFlightRow::Table());
	for (const FRocketFlightRow& Set : { FRocketFlightRow(), FRocketFlightRow::Get() })
	{
		const double Total = Set.Total();
		TestTrue(FString::Printf(TEXT("the flight takes 25-35 s (%.1f)"), Total), Total >= 25.0 && Total <= 35.0);

		const FRYFlightState Rest = RYFlight::At(-1.0, Set), Burns = RYFlight::At(Set.IgnitionSeconds * 0.9, Set), End = RYFlight::At(Total, Set), Later = RYFlight::At(Total + 60.0, Set);
		TestTrue(TEXT("it stands still before the ignition"), Rest.Place.IsZero() && Rest.Tilt.IsIdentity() && Rest.Power == 0.f);
		TestTrue(TEXT("on the pad the motors burn and it does not climb"), Burns.Power > 0.5f && FMath::Abs(Burns.Place.Z) < 5.0);
		TestTrue(FString::Printf(TEXT("it ends at the height from the table (%.0f)"), End.Height), FMath::IsNearlyEqual(End.Height, static_cast<double>(Set.TopHeight), 1.0));
		TestTrue(TEXT("then the motors are out and it is in space"), End.Power <= 0.f && End.Space >= 1.f && End.Climbed >= 1.f);
		TestTrue(TEXT("and it stays there"), Later.Place.Equals(End.Place, 1.0));

		// 100 pictures a second. 1.5 cm: the trembling on the pad
		FRYFlightState Before = Rest;
		double WorstDown = 0.0, WorstSlower = 0.0, WorstTurn = 0.0;
		for (double Seconds = 0.0; Seconds <= Total; Seconds += 0.01)
		{
			const FRYFlightState Now = RYFlight::At(Seconds, Set);
			WorstDown = FMath::Max(WorstDown, Before.Height - Now.Height);
			WorstSlower = FMath::Max(WorstSlower, Before.Speed - Now.Speed);
			WorstTurn = FMath::Max(WorstTurn, FMath::RadiansToDegrees(static_cast<double>(Now.Tilt.AngularDistance(Before.Tilt))));
			if (Now.Place.ContainsNaN() || Now.Tilt.ContainsNaN())
			{
				AddError(FString::Printf(TEXT("no number at %.2f s"), Seconds));
				return false;
			}
			Before = Now;
		}
		TestTrue(FString::Printf(TEXT("it never goes down (%.3f cm)"), WorstDown), WorstDown <= 0.001);
		TestTrue(FString::Printf(TEXT("it never gets slower (%.3f cm/s)"), WorstSlower), WorstSlower <= 0.01);
		TestTrue(FString::Printf(TEXT("it never jerks round (%.3f degrees in 0.01 s)"), WorstTurn), WorstTurn < 0.5);
	}
	return true;
}

#endif
