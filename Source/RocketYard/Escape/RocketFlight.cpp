// Rocket Yard - G-173: the flight of the scrap rocket
#include "Escape/RocketFlight.h"

const UDataTable* FRocketFlightRow::Table()
{
	static TWeakObjectPtr<const UDataTable> Kept;
	static double AskAgain = 0.0;
	if (!Kept.IsValid() && FPlatformTime::Seconds() >= AskAgain)
	{
		// asked for in every tick of the flight: a table that is not there is looked for now and then only
		AskAgain = FPlatformTime::Seconds() + 10.0;
		Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RocketFlight.DT_RocketFlight"));
	}
	return Kept.Get();
}

const FRocketFlightRow& FRocketFlightRow::Get()
{
	const UDataTable* Rows = Table();
	const FRocketFlightRow* Row = Rows && Rows->GetRowStruct() == StaticStruct() ? Rows->FindRow<FRocketFlightRow>(TEXT("Default"), TEXT("RocketFlight"), false) : nullptr;
	static const FRocketFlightRow Built;
	return Row ? *Row : Built;
}

FRYFlightState RYFlight::At(double Seconds, const FRocketFlightRow& Set)
{
	// How much of the climb is flown when the motors begin to die down
	constexpr double BurnOut = 0.86;

	FRYFlightState Out;
	if (Seconds <= 0.0)
	{
		return Out;
	}
	const double Ignition = FMath::Max(0.1, static_cast<double>(Set.IgnitionSeconds));
	const double Climb = FMath::Max(1.0, static_cast<double>(Set.ClimbSeconds));
	const double Top = FMath::Max(1000.0, static_cast<double>(Set.TopHeight));
	const double Growth = FMath::Max(1.0, static_cast<double>(Set.ClimbPower));

	if (Seconds < Ignition)
	{
		// The motors come up; the rocket trembles on its feet
		const double Ramp = Seconds / Ignition;
		Out.Power = static_cast<float>(FMath::Lerp(0.15, 1.0, FMath::SmoothStep(0.0, 0.85, Ramp)));
		Out.Place = FVector(FMath::Sin(Seconds * 49.0) * 1.5, FMath::Cos(Seconds * 43.0) * 1.5, 0.0) * Ramp;
		return Out;
	}

	const double Flown = Seconds - Ignition;
	const double Share = FMath::Min(1.0, Flown / Climb);
	Out.Climbed = static_cast<float>(Share);
	Out.Height = Top * FMath::Pow(Share, Growth);
	Out.Speed = Share < 1.0 ? Top * Growth / Climb * FMath::Pow(Share, Growth - 1.0) : 0.0;
	Out.Power = static_cast<float>(1.0 - FMath::SmoothStep(BurnOut, 1.0, Share));
	Out.Space = static_cast<float>(FMath::SmoothStep(static_cast<double>(Set.SpaceFromHeight), FMath::Max(static_cast<double>(Set.SpaceFullHeight), Set.SpaceFromHeight + 1.0), Out.Height));

	// Its way is a parabola on its side: straight up at first. The nose points where it goes
	const double Up = Out.Height / Top;
	Out.Place = FVector(0.0, -Set.DriftDistance * Up * Up, Out.Height);
	const double Lean = FMath::Atan(2.0 * Set.DriftDistance / Top * Up);

	// The trembling of the pad goes over into a slow sway that dies away
	const double Trembles = 1.5 * FMath::Max(0.0, 1.0 - Flown / 0.8);
	Out.Place += FVector(FMath::Sin(Seconds * 49.0), FMath::Cos(Seconds * 43.0), 0.0) * Trembles;
	const double Sways = FMath::DegreesToRadians(static_cast<double>(Set.WobbleDegrees)) * FMath::Min(1.0, Flown / 0.8) * FMath::Clamp(1.0 - Flown * 0.12, 0.0, 1.0);
	Out.Tilt = FQuat(FVector::XAxisVector, Lean + FMath::Sin(Flown * 2.6) * Sways) * FQuat(FVector::YAxisVector, FMath::Sin(Flown * 2.1) * Sways);
	return Out;
}
