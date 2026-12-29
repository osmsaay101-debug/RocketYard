// Rocket Yard - G-312: how the flight ends. Everybody was in the rocket: it glides among the stars, then it gets faster and faster and crashes on the
// moon. Somebody was left behind: it blows up over the island. The server decides at the ignition (ARocketSiteBase::GetEnding); every machine computes
// the rest from the time, as the flight itself (RocketFlight.h). All places are the pad's own, as FRYFlightState::Place.
#pragma once

#include "CoreMinimal.h"
#include "Escape/RocketFlight.h"
#include "RocketEnding.generated.h"

UENUM(BlueprintType)
enum class ERYRocketEnding : uint8
{
	/** It is lost in the sky and that is all (G-173) */
	None,
	Moon,
	Explosion
};

namespace RYEnding
{
	// ---- the moon, seconds since the flight's own end
	constexpr double GlideSeconds = 10.0, RushSeconds = 7.0, FallSeconds = 1.7, StandSeconds = 6.0;
	constexpr double RushAt = GlideSeconds, FallAt = RushAt + RushSeconds, CrashAt = FallAt + FallSeconds;
	/** Where the gliding begins; it goes along +X from there. The moon and the place on its top where the rocket comes down */
	const FVector SpaceAt(0.0, -30000.0, 3.0e6);
	constexpr double MoonRadius = 9000.0;
	const FVector MoonAt = SpaceAt + FVector(300000.0, 0.0, 0.0);
	const FVector CrashSpot = MoonAt + FVector(0.0, 0.0, MoonRadius);

	/** The middle of the rocket's hull over its origin, and its length (cm) */
	constexpr double HullMiddle = 475.0, HullLength = 950.0;

	/** Explosion: seconds since the ignition */
	ROCKETYARD_API double BlastAt(const FRocketFlightRow& Set);
	/** From here on ARocketEndingScene has the picture; None: never */
	ROCKETYARD_API double SceneFrom(ERYRocketEnding Ending, const FRocketFlightRow& Set);
	/** Until the end screen may come */
	ROCKETYARD_API double Total(ERYRocketEnding Ending, const FRocketFlightRow& Set);
	/** The flight with its end */
	ROCKETYARD_API FRYFlightState At(ERYRocketEnding Ending, double Seconds, const FRocketFlightRow& Set);
	/** How often the alarm has beeped by then: it beeps when this goes up by one */
	ROCKETYARD_API int32 BeepsBy(ERYRocketEnding Ending, double Seconds, const FRocketFlightRow& Set);
}
