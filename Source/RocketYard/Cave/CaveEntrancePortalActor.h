#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CaveEntrancePortalActor.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class UPrimitiveComponent;
class UStaticMeshComponent;

/**
 * Exterior cave entrance portal that shows pitch-black darkness from outside and
 * streams in the underground cave sublevel when a prisoner steps inside.
 */
UCLASS()
class ROCKETYARD_API ACaveEntrancePortalActor : public AActor
{
	GENERATED_BODY()

public:
	ACaveEntrancePortalActor();

	virtual void BeginPlay() override;

	/** Synchronously loads cave interior if a prisoner spawns inside the cave (e.g. PIE Alt+P Play From Here). */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void EnsureInteriorLoadedForPrisoner(ACH_Prisoner* Prisoner);

	/** True for a point inside the cave behind this portal (the tunnel, the mine and the crystal chambers). */
	bool IsInsideCaveZone(const FVector& Location) const;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> PortalMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> DarknessVeilMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UBoxComponent> EntranceTrigger;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	FName CaveInteriorLevelName = FName(TEXT("Map_Cave_Interior"));

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bEnableLevelStreaming = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bHideVeilWhenInside = true;

protected:
	UFUNCTION()
	void HandleTriggerBeginOverlap(
		UPrimitiveComponent* OverlappedComp,
		AActor* OtherActor,
		UPrimitiveComponent* OtherComp,
		int32 OtherBodyIndex,
		bool bFromSweep,
		const FHitResult& SweepResult);

	UFUNCTION()
	void HandleTriggerEndOverlap(
		UPrimitiveComponent* OverlappedComp,
		AActor* OtherActor,
		UPrimitiveComponent* OtherComp,
		int32 OtherBodyIndex);

private:
	struct FLatentActionInfo MakeLatentInfo();
	void PruneInvalidPrisoners();

	TSet<TWeakObjectPtr<ACH_Prisoner>> InsidePrisoners;
	bool bInteriorLoaded = false;
	bool bClientInteriorLoaded = false;
	int32 LatentUUID = 1000;
};
