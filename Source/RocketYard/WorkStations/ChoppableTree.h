#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "ChoppableTree.generated.h"

class UStaticMeshComponent;
class UCapsuleComponent;
class USphereComponent;
class USoundBase;
class UMaterialInterface;
class ACH_Prisoner;

/** Physical fallen log spawned when a tree crashes down — auto-collects on touch OR [E] interact! */
UCLASS(Blueprintable)
class ROCKETYARD_API AFallenLogPickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFallenLogPickup();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> LogMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USphereComponent> PickupSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 WoodAmount = 1;

	virtual void BeginPlay() override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

private:
	UFUNCTION()
	void OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	void CollectByPrisoner(ACH_Prisoner* Prisoner);
	bool bCollected = false;
};

/** Interactive choppable forest tree: weak-spot 2x crits, hit wobble, physical falling (knocks players!), spawns logs & regrows! */
UCLASS(Blueprintable)
class ROCKETYARD_API AChoppableTree : public AActor
{
	GENERATED_BODY()

public:
	AChoppableTree();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<USceneComponent> RootPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> TreeMesh;

	/** Remaining tree stump visible while felled and during early regrowth */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> StumpMesh;

	/** Freshly cut wood ring cap on top of the stump */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> StumpTopMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UCapsuleComponent> TrunkCollider;

	/** Painted Hurda-Pop bullseye target flush on the trunk bark — hitting near it deals 2x CRITICAL damage! */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> WeakSpotMarker;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	TObjectPtr<UStaticMeshComponent> WeakSpotInner;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 MaxHealth = 12;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Woodcutting")
	int32 CurrentHealth = 12;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	int32 LogsToSpawn = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float RespawnDelaySeconds = 95.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Woodcutting")
	float WeakSpotRadius = 54.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> ChopHitSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> TreeFallSound;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Woodcutting")
	void ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_OnTreeHit(const FVector& ImpactPoint, bool bWasCritical, const FVector& NewWeakSpotRelLoc, const FRotator& NewWeakSpotRelRot);

	/** F3-10: world time (on this machine) the last chop sound played */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Tree")
	float LastHitFXTime = -1.f;

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_StartTreeFall(const FVector& FallDirection);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_RespawnTree();

private:
	void RandomizeWeakSpot(const FVector& PreferredWorldDir = FVector::ZeroVector);
	void ApplyWeakSpotTransform();
	void SpawnFallenLogs();
	void CheckFallingTreeKnockback();

	bool bIsFalling = false;
	bool bIsDown = false;
	bool bKnockbackApplied = false;
	float FallElapsed = 0.f;
	float RespawnTimer = 0.f;
	float HitWobbleTimer = 0.f;
	float RegrowScaleAlpha = 1.f;
	float TrunkSurfaceRadius = 30.f;

	FVector SavedInitialScale = FVector::OneVector;
	FRotator SavedInitialRot = FRotator::ZeroRotator;
	FVector FallDirWorld = FVector(1.f, 0.f, 0.f);
	FVector WeakSpotRelLoc = FVector(30.f, 0.f, 115.f);
	FRotator WeakSpotRelRot = FRotator(90.f, 0.f, 0.f);
};
