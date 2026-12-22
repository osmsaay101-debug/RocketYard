#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CaveRocketSiloPortal.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

/**
 * Bi-directional passage linking the deep end of our underground mine cave (CrystalChamber)
 * to K3's Secret Rocket Mine Silo (+X timber tunnel mouth at (5050, 11050, 120) in Map_Island_Main)
 * or to a linked staging portal in Map_Test_Cave.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACaveRocketSiloPortal : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveRocketSiloPortal();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> PortalMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> DarknessVeilMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UBoxComponent> InteractBox;

	/** Optional direct actor reference (used in Map_Test_Cave or when both portals live in the same world). */
	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TObjectPtr<AActor> TargetPortalActor;

	/** Fallback world destination when TargetPortalActor is null (defaults to K3's Rocket Silo +X tunnel mouth in Map_Island_Main). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	FVector TargetWorldLocation = FVector(5050.f, 11050.f, 180.f);

	/** Facing direction after teleporting (defaults to -X looking straight into K3's Rocket Silo cavern). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	FRotator TargetWorldRotation = FRotator(0.f, 180.f, 0.f);

	/** Forward offset from TargetPortalActor so the player spawns cleanly in front of the destination mouth. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float ArrivalForwardOffset = 220.f;

	/** True on the Rocket Silo side returning back into CrystalChamber; false on the Cave end entering the Rocket Silo. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bIsReturnToCavePortal = false;

	/** Sublevel name to stream in when returning from Map_Island_Main into the underground cave. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	FName CaveInteriorLevelName = FName(TEXT("Map_Cave_Interior"));

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bStreamCaveOnReturn = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float MaxInteractDistance = 450.f;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

private:
	struct FLatentActionInfo MakeLatentInfo();
	int32 LatentUUID = 2200;
};
