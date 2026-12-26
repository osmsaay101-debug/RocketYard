// Rocket Yard - G-173: the flight of the scrap rocket, from the ignition until it is lost in the sky. Nothing of it is replicated but the
// server's time of the ignition (ARocketSiteBase::LaunchedAt): every machine computes the same place from it, so it is smooth everywhere and
// right for somebody who joins in the middle of it. The numbers are DT_RocketFlight.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "RocketFlight.generated.h"

/** The one row ("Default") of DT_RocketFlight */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRocketFlightRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Seconds with the motors running on the pad, then from the lift-off until it is out of sight */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float IgnitionSeconds = 3.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float ClimbSeconds = 26.f;
	/** So high (cm) at the end of it: TopHeight * (share of the climb) ^ ClimbPower. More power: slower at first, faster at the end */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float TopHeight = 800000.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float ClimbPower = 3.f;
	/** At the end it is so far (cm) out over the sea, away from the island; it leans over just as its way does. Much more than the way from a
	 *  watcher to the crater, and it seems to come down again at the end */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float DriftDistance = 30000.f;
	/** How far it sways right after the lift-off (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Flight") float WobbleDegrees = 1.6f;

	/** Times how much the view shakes; 0 = not at all */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float ShakeScale = 1.f;
	/** Between these heights (cm) the sky of the passengers goes from the island's to black */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float SpaceFromHeight = 100000.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float SpaceFullHeight = 550000.f;
	/** A passenger sits and looks about so long after the lift-off (s), then his view goes out through the door in so many seconds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float PassengerSeatSeconds = 3.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float PassengerMoveSeconds = 2.8f;
	/** Who stays behind sees the sky over the crater when the rocket is so high (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float WatchFromHeight = 1400.f;
	/** Seconds between the end of the flight and the end screen */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|View") float ResultDelay = 1.2f;

	/** Ignition and climb */
	float Total() const { return IgnitionSeconds + ClimbSeconds; }

	static const FRocketFlightRow& Get();
	/** The site keeps hold of it, so that it is loaded once */
	static const UDataTable* Table();
};

/** Where the rocket is and what its motors do at one moment */
struct FRYFlightState
{
	/** Against its pad, in the pad's own directions (z up, the door looks along +Y) */
	FVector Place = FVector::ZeroVector;
	FQuat Tilt = FQuat::Identity;
	/** cm, and cm/s */
	double Height = 0.0;
	double Speed = 0.0;
	/** Share of the climb 0..1 */
	float Climbed = 0.f;
	/** The motors: 0 cold, 1 full thrust; back to 0 at the very end, that is when it is lost */
	float Power = 0.f;
	/** 0 the island's sky .. 1 black */
	float Space = 0.f;
};

namespace RYFlight
{
	/** Seconds since the ignition; before it the rocket stands on its pad */
	ROCKETYARD_API FRYFlightState At(double Seconds, const FRocketFlightRow& Set);
}
