#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GuardShipBase.generated.h"

class UCOMP_BoatVoyage;
class USkeletalMeshComponent;

/**
 * F5-01: the navy-blue guard ship on the mainland side (the map actor tagged "GuardShip", decision K4 / F0-12).
 * It brings the day shift: it sails in at the start of the day and leaves when the night begins.
 * The game mode spawns one; it moves the map's ship model through its voyage component.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AGuardShipBase : public AActor
{
	GENERATED_BODY()

public:
	AGuardShipBase();

	virtual void BeginPlay() override;

	static const FName GuardShipTag;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** G-50: the quartermaster behind the stores counter (he does not trade) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> QuartermasterMesh;
};
