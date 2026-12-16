#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CaveEntrancePortalActor.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class USphereComponent;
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

	/** F4-05: how many prisoners the server counts inside the cave (by where they really are) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	int32 GetInsidePrisonerCount() const { return InsidePrisoners.Num(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsInteriorLoadedOnServer() const { return bInteriorLoaded; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsInteriorLoadedOnThisClient() const { return bClientInteriorLoaded; }

	/** F6-06: True once the streamed cave sublevel is actually loaded & visible (async). */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsInteriorStreamingReady() const;

	/** F6-06: Number of local camera transition fades triggered on this machine. */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	int32 GetLocalFadeCount() const { return LocalFadeCount; }

	/** Async-loads cave interior when a prisoner spawns/enters inside the cave (F6-06: no blocking FlushLevelStreaming). */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void EnsureInteriorLoadedForPrisoner(ACH_Prisoner* Prisoner);

	/** True for a point inside the cave behind this portal (the tunnel, the mine and the crystal chambers). */
	bool IsInsideCaveZone(const FVector& Location) const;

	/** F6-06: True while a prisoner is approaching the entrance (keeps async preload warm until they enter or walk away). */
	bool IsNearCaveEntrance(const FVector& Location) const;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> PortalMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> DarknessVeilMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UBoxComponent> EntranceTrigger;

	/** F6-06: C++ approach sphere that preloads the cave sublevel asynchronously before the player reaches the portal. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<USphereComponent> ApproachPreloadSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float ApproachPreloadRadius = 1800.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	FName CaveInteriorLevelName = FName(TEXT("Map_Cave_Interior"));

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bEnableLevelStreaming = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	bool bHideVeilWhenInside = true;

protected:
	UFUNCTION()
	void HandleApproachBeginOverlap(
		UPrimitiveComponent* OverlappedComp,
		AActor* OtherActor,
		UPrimitiveComponent* OtherComp,
		int32 OtherBodyIndex,
		bool bFromSweep,
		const FHitResult& SweepResult);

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
	/** F4-05 (server): recount who is inside from real positions (covers knockouts, teleports and respawns) and
	 *  unload the interior once nobody is left */
	void RefreshInsideByLocation();
	/** F4-05 (client): the same check for this machine's own prisoner (load the interior it stands in, drop it once out) */
	void RefreshLocalInteriorByLocation();
	FTimerHandle InsideRefreshTimer;
	/** F4-16: how often the positions are checked. The tunnel floor is only in the interior level, so a prisoner
	 *  teleported or spawned inside must get it before falling through (a 1 s check let them fall to the dorm). */
	static constexpr float InsideRefreshInterval = 0.1f;
	/** F4-16: the interior is dropped only after nobody has been inside this long (no reload for someone on the edge) */
	static constexpr float UnloadAfterEmptySeconds = 1.5f;
	float EmptyTime = 0.f;

	void RequestAsyncInteriorLoad(bool bForServer);
	void TriggerLocalTransitionFade(ACH_Prisoner* Prisoner);

	TSet<TWeakObjectPtr<ACH_Prisoner>> InsidePrisoners;
	bool bInteriorLoaded = false;
	bool bClientInteriorLoaded = false;
	int32 LatentUUID = 1000;
	int32 LocalFadeCount = 0;
	double LastFadeWorldTime = -10.0;
};
