#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "FarmCropPlot.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class USphereComponent;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class USoundBase;
class ACH_Prisoner;
class UMaterialParameterCollection;
class ADenseCornfieldManager;

UENUM(BlueprintType)
enum class EFarmPlotState : uint8
{
	ReadyToHarvest,
	NeedsTilling,
	Growing
};

UENUM(BlueprintType)
enum class EWeedStrainType : uint8
{
	GreenBud  UMETA(DisplayName = "Yesil Tomurcuk ($35)"),
	PurpleBud UMETA(DisplayName = "Mor Tomurcuk ($110)"),
	GoldenBud UMETA(DisplayName = "Sari Tomurcuk ($240)")
};

/** G-06: a round spot in the cornfield where no corn grows (a building, a clearing) */
USTRUCT(BlueprintType)
struct FFarmAvoidZone
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	FVector2D Center = FVector2D::ZeroVector;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "0"))
	float Radius = 300.f;
};

/** Physical pickup dropped when harvesting corn or recovering stolen loot from a killed Thief Mole. */
UCLASS(Blueprintable)
class ROCKETYARD_API AHarvestBundlePickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AHarvestBundlePickup();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> BundleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> PickupSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 HayAmount = 1;

	/** If true, this pickup restores an exact stolen item dropped by a killed Thief Mole. */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	bool bUseCustomDroppedItem = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	FInventoryItemData CustomDroppedItem;

	void ConfigureCustomItem(const FInventoryItemData& InItem);

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	void LaunchPopVelocity(const FVector& InVel);

private:
	UFUNCTION()
	void OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);

	void CollectByPrisoner(ACH_Prisoner* Prisoner);
	bool bCollected = false;
	FVector PopVel = FVector::ZeroVector;
	float GroundZ = 0.f;
	bool bIsPopping = false;
};

/** Thief Farm Mole: bursts out at your feet, steals 1 harvested item, flees through the dense corn; kill it to recover ONLY what it stole (no bonus!). */
UCLASS(Blueprintable)
class ROCKETYARD_API AFarmMole : public AActor
{
	GENERATED_BODY()

public:
	AFarmMole();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> MoleRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> HitSphere;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> DirtMoundMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleHeadMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleNoseMesh;

	/** Visual mesh of the stolen weed/corn carried in front of the mole as it flees! */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> CarriedLootMesh;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> PopSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> WhackSound;

	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	bool bHasStolenLoot = false;

	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	FInventoryItemData StolenItem;

	/** Called on Server right after spawn to steal 1 item from Victim and start fleeing through the cornfield. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void InitializeThiefTarget(ACH_Prisoner* Victim);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void ApplyHoeWhack(ACH_Prisoner* Whacker);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayMoleSFX(bool bInWhacked, const FVector& Location);

	/** Static helper to spawn a Thief Mole near a prisoner's feet (capped at 2 active moles). */
	static void TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance);

private:
	UFUNCTION()
	void OnRep_StolenLoot();

	void RefreshCarriedLootVisual();

	TWeakObjectPtr<ACH_Prisoner> VictimPrisoner;
	bool bWhacked = false;
	float LifeTimer = 0.f;
	float MaxLifeSeconds = 14.5f;
	float TurnTimer = 0.f;
	float SqueakTimer = 2.0f;
	FVector MoveDir = FVector(1.f, 0.f, 0.f);
	float BaseZ = 0.f;
};

/** Dense tall corn stalk cluster with a ripe drooping golden corn cob ([E] pick -> +1 Misir for Corn Quota). */
UCLASS(Blueprintable)
class ROCKETYARD_API ACornStalkHarvestActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACornStalkHarvestActor();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> RootComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> StalkClusterMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> DroopingCobMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> CobInteractSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_RipeState, Category = "RocketYard|Farming")
	bool bHasRipeCob = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float RegrowSeconds = 52.f;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** F5-06 co-op: corn picked while another prisoner picks the same rows gives this much more */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 CoopExtraCorn = 1;

	/** F5-06 (server, from the harvester's order): success gives the corn, failure ruins the cob (it regrows) */
	void FinishHarvest(ACH_Prisoner* Harvester, bool bSuccess, const FString& FailReason);

	/** F5-06 (tests): corn the last good harvest gave (co-op adds one); -1 after a ruined cob */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 LastHarvestYield = 0;

private:
	UFUNCTION()
	void OnRep_RipeState();

	void RefreshCobVisual();
	float RegrowTimer = 0.f;
	/** F5-06: who is following this cob's click order now (server) */
	TWeakObjectPtr<ACH_Prisoner> CurrentHarvester;

	/** G-06: the cob state last shown, so a picked cob shakes the corn around it once */
	bool bShownRipe = true;
};

/** Low-lying contraband weed plant hidden between dense corn stalks (4 strains with different models & cash values). */
UCLASS(Blueprintable)
class ROCKETYARD_API AContrabandWeedPickup : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AContrabandWeedPickup();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> RootComp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> WeedMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> InteractSphere;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_WeedState, Category = "RocketYard|Farming")
	EWeedStrainType StrainType = EWeedStrainType::GreenBud;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, ReplicatedUsing = OnRep_WeedState, Category = "RocketYard|Farming")
	bool bIsHarvested = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float RespawnSeconds = 85.f;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	static FInventoryItemData MakeWeedItemData(EWeedStrainType Strain);
	static EWeedStrainType RollRandomStrain();

private:
	UFUNCTION()
	void OnRep_WeedState();

	void RefreshWeedVisual();
	float RespawnTimer = 0.f;

	/** G-06: the three strain models, loaded with the class (no LoadObject when a weed respawns) */
	UPROPERTY()
	TObjectPtr<UStaticMesh> StrainMeshes[3];

	/** G-06: the strain whose model is on WeedMesh (255 = none yet) */
	uint8 AppliedStrain = 255;
};

/** Interactive farm crop plot: Harvest with [2] Hoe, till bare soil, water with [E] for normal speed (unwatered grows 1.8x slower; unharvested rots after 120s). */
UCLASS(Blueprintable)
class ROCKETYARD_API AFarmCropPlot : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFarmCropPlot();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> PlotRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UBoxComponent> HitBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> SoilMoundMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> CropMesh;

	UPROPERTY(ReplicatedUsing = OnRep_PlotState, BlueprintReadOnly, Category = "RocketYard|Farming")
	EFarmPlotState PlotState = EFarmPlotState::ReadyToHarvest;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 HitsToHarvest = 3;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 RemainingHits = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float GrowthDurationSeconds = 48.f;

	/** F4-13: Unwatered crops grow slower by this multiplier (e.g. 1.8x = ~86s instead of 48s). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float UnwateredGrowthMultiplier = 1.8f;

	/** F4-13: Ready crops that are not harvested within this window rot back to bare soil. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float RotAfterReadySeconds = 120.f;

	UPROPERTY(ReplicatedUsing = OnRep_PlotState, BlueprintReadOnly, Category = "RocketYard|Farming")
	bool bIsWatered = false;

	UPROPERTY(ReplicatedUsing = OnRep_PlotState, BlueprintReadOnly, Category = "RocketYard|Farming")
	float GrowthStartServerTime = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Farming")
	float ReadyStartServerTime = 0.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	float GetCurrentGrowthAlpha() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	float GetEffectiveGrowthDuration() const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> HoeSound;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void ApplyHoeHit(ACH_Prisoner* Farmer, const FVector& ImpactPoint);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_OnHoeHit(const FVector& ImpactPoint);

private:
	UFUNCTION()
	void OnRep_PlotState();

	void RefreshVisualState();
	void SpawnHarvestBundles(int32 Count);
	void TrySpawnFarmMole();
	float GetServerNow() const;

	float WobbleTimer = 0.f;
	FVector SavedCropScale = FVector::OneVector;
};

/**
 * Single-draw-call InstancedStaticMesh manager for the enlarged ~70m x 70m dense cornfield!
 * Automatically snaps 1,400+ tall corn clusters, ~85 ripe drooping corn cobs, and ~42 completely randomized
 * 3-strain contraband weed plants flush onto the real terrain at BeginPlay().
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ADenseCornfieldManager : public AActor
{
	GENERATED_BODY()

public:
	ADenseCornfieldManager();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> FieldRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UInstancedStaticMeshComponent> DenseCornISM;

	/** Half-extents of the dense cornfield in cm. G-06: 23 x 25 m, inside the farm's ring fence (48 x 52 m). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float HalfExtentX = 2300.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float HalfExtentY = 2500.f;

	/** G-06: corn height scale (the cluster model is 2.85 m): low enough that a prisoner sees over the parted corn
	 *  around his feet, high enough that the field still hides what is between the rows */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "0.3"))
	float CornHeightScaleMin = 0.72f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "0.3"))
	float CornHeightScaleMax = 0.86f;

	/** Tight spacing between corn clusters (cm) — 135cm gives a dense impenetrable eye-level wall! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	float StalkSpacing = 138.f;

	/** Number of interactive ripe drooping corn stalks spawned for Corn Quota. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 RipeCornCount = 85;

	/** Number of hidden 3-strain contraband weed plants scattered completely randomly across the ENTIRE field. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	int32 ContrabandWeedCount = 42;

	UPROPERTY(ReplicatedUsing = OnRep_FieldSeed, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 FieldSeed = 20261215;

	/** G-06: spots inside the field where no corn, cob or weed is placed (the farm buildings, the secret clearing) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming")
	TArray<FFarmAvoidZone> AvoidZones;

	/** G-06: a fleeing mole turns back once it is this share of the field's smaller half-size from the centre */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "0.1", ClampMax = "1.0"))
	float MoleLeashFraction = 0.74f;

	/** G-06: the corn material reads the players' places and the last picked cob from here (MPC_Farm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UMaterialParameterCollection> FarmParams;

	/** G-06: the corn's bounds are this much bigger, so swaying stalks at the screen edge are not culled */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming", meta = (ClampMin = "1.0"))
	float CornBoundsScale = 1.3f;

	virtual void Tick(float DeltaSeconds) override;

	/** G-06: the field's centre and half-size (the mole's leash) */
	FVector GetFieldCenter() const { return GetActorLocation(); }
	float GetMoleLeashRadius() const { return FMath::Min(HalfExtentX, HalfExtentY) * MoleLeashFraction; }

	/** G-06 (every machine, cosmetic): the corn around Location shakes for a moment (a cob was picked) */
	void NotifyHarvestPulse(const FVector& Location);

	/** G-06: the cornfield of this world (there is one), or null */
	static ADenseCornfieldManager* Find(const UWorld* World);

	/** G-06: the most players the corn material makes room for (MPC_Farm Player0..7) */
	static constexpr int32 MaxPushers = 8;

private:
	UFUNCTION()
	void OnRep_FieldSeed();

	void BuildCornfieldInstances();
	void SpawnInteractiveFieldActorsServer();
	bool SampleGroundZ(float WorldX, float WorldY, float& OutZ) const;
	bool IsInsideAvoidZone(float WorldX, float WorldY) const;

	bool bBuiltInstances = false;

	/** G-06 (client): the server's FieldSeed has arrived */
	bool bSeedReceived = false;
};
