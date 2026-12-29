#include "Escape/RocketEnding.h"

namespace
{
	/** Seconds of the climb until it blows up, and how long before it the alarm and the picture from outside begin */
	constexpr double BlastClimb = 7.6, BlastWarning = 2.7, BlastWatch = 6.5;
	/** The picture is dark for a moment where the scene takes over */
	constexpr double Dip = 0.35;
	constexpr double GlideSpeed = 500.0;
	/** The rush ends so far (cm) before the middle of the moon */
	constexpr double RushEnds = 25000.0;
	constexpr double FallSpeed = 4600.0;
	/** The nose is so deep in the ground */
	constexpr double Buried = 210.0;

	/** The hull's own +Z along Way, turned round itself by Roll */
	FQuat NoseAlong(const FVector& Way, double Roll)
	{
		return FQuat::FindBetweenNormals(FVector::UpVector, Way) * FQuat(FVector::UpVector, Roll);
	}

	FRYFlightState InSpace(double T)
	{
		using namespace RYEnding;
		FRYFlightState Out;
		Out.Climbed = 1.f;
		Out.Space = 1.f;
		if (T < FallAt)
		{
			const double U = FMath::Max(0.0, T - RushAt);
			const double Reach = MoonAt.X - SpaceAt.X - RushEnds - GlideSpeed * FallAt;
			const double X = GlideSpeed * T + Reach * FMath::Pow(U / RushSeconds, 2.2);
			const double Rush = U / RushSeconds;
			// It tumbles lazily; when the motors come on it points where it goes and trembles
			const double Lazy = 1.0 - FMath::SmoothStep(0.0, 0.18, Rush);
			const FVector Way = FVector(1.0, 0.16 * FMath::Sin(T * 0.35) * Lazy, 0.20 * FMath::Sin(T * 0.27 + 0.6) * Lazy).GetSafeNormal();
			Out.Tilt = NoseAlong(Way, 0.22 * T + 0.5);
			const double Trembles = 5.0 * Rush;
			Out.Place = SpaceAt + FVector(X, FMath::Sin(T * 47.0) * Trembles, 60.0 * FMath::Sin(T * 0.5) * Lazy + FMath::Cos(T * 41.0) * Trembles)
				- Out.Tilt.GetUpVector() * HullMiddle;
			Out.Speed = GlideSpeed + 2.2 * Reach * FMath::Pow(Rush, 1.2) / RushSeconds;
			Out.Power = static_cast<float>(FMath::SmoothStep(0.0, 0.9, U));
			Out.Space = FMath::Lerp(1.f, 0.35f, Out.Power); // the roar is heard again
		}
		else
		{
			const FVector Way = FVector(0.52, 0.10, -0.85).GetSafeNormal();
			const double Left = CrashAt - T;
			const double After = FMath::Max(0.0, -Left);
			// It sticks in the ground and swings out
			const double Swing = After > 0.0 ? 0.10 * FMath::Exp(-After * 2.4) * FMath::Sin(After * 13.0) - 0.05 * FMath::SmoothStep(0.0, 1.2, After) : 0.0;
			Out.Tilt = FQuat(FVector::YAxisVector, Swing) * NoseAlong(Way, 2.4);
			const FVector Nose = CrashSpot + Way * (Buried - FallSpeed * FMath::Max(0.0, Left));
			Out.Place = Nose - Out.Tilt.GetUpVector() * HullLength;
			Out.Speed = Left > 0.0 ? FallSpeed : 0.0;
			Out.Power = Left > 0.0 ? 1.f : 0.f;
			Out.Space = 0.35f;
		}
		Out.Height = Out.Place.Z;
		return Out;
	}
}

double RYEnding::BlastAt(const FRocketFlightRow& Set)
{
	return Set.IgnitionSeconds + BlastClimb;
}

double RYEnding::SceneFrom(ERYRocketEnding Ending, const FRocketFlightRow& Set)
{
	return Ending == ERYRocketEnding::Moon ? Set.Total() - Dip
		: Ending == ERYRocketEnding::Explosion ? BlastAt(Set) - BlastWarning
		: TNumericLimits<double>::Max();
}

double RYEnding::Total(ERYRocketEnding Ending, const FRocketFlightRow& Set)
{
	return Ending == ERYRocketEnding::Moon ? Set.Total() + CrashAt + StandSeconds
		: Ending == ERYRocketEnding::Explosion ? BlastAt(Set) + BlastWatch
		: Set.Total();
}

FRYFlightState RYEnding::At(ERYRocketEnding Ending, double Seconds, const FRocketFlightRow& Set)
{
	if (Ending == ERYRocketEnding::Moon && Seconds >= Set.Total())
	{
		return InSpace(Seconds - Set.Total());
	}
	if (Ending == ERYRocketEnding::Explosion && Seconds >= BlastAt(Set))
	{
		FRYFlightState Out = RYFlight::At(BlastAt(Set), Set);
		Out.Power = 0.f;
		Out.Speed = 0.0;
		return Out;
	}
	return RYFlight::At(Seconds, Set);
}

int32 RYEnding::BeepsBy(ERYRocketEnding Ending, double Seconds, const FRocketFlightRow& Set)
{
	if (Ending == ERYRocketEnding::Moon)
	{
		const double U = FMath::Clamp(Seconds - Set.Total() - RushAt, 0.0, RushSeconds + FallSeconds);
		return FMath::FloorToInt32(1.4 * U + 0.035 * U * U * U);
	}
	if (Ending == ERYRocketEnding::Explosion)
	{
		const double U = FMath::Clamp(Seconds - SceneFrom(Ending, Set), 0.0, BlastWarning - 0.1);
		return FMath::FloorToInt32(2.2 * U + 0.4 * U * U * U);
	}
	return 0;
}
