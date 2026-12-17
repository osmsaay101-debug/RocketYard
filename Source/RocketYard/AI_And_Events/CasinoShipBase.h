#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CasinoShipBase.generated.h"

class UCOMP_BoatVoyage;

/**
 * G-02: the map's casino ship (SM_Boat_Casino with its games and gangplank) is no longer a boat that stands at the
 * pier day and night with nobody aboard. It sails like the other boats (UCOMP_BoatVoyage), but it does not come yet:
 * its gambling stations arrive with G-09, which turns bComesAtNight on and adds it to the night's boats.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACasinoShipBase : public AActor
{
	GENERATED_BODY()

public:
	ACasinoShipBase();

	virtual void BeginPlay() override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** G-09: the casino comes to the pier at night (off until it has stations to play at) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Casino")
	bool bComesAtNight = false;

	/** Where the actor stands (on the pier, the land side of the ship); the sea side points from here to the ship */
	static const FVector PierSpot;
};
