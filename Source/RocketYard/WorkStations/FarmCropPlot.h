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
class UPointLightComponent;
class UNiagaraSystem;
class UMaterialInstanceDynamic;

/** G-15: the plots are scenery now and always show ReadyToHarvest; the other values stay for old data */
UENUM(BlueprintType)
enum class EFarmPlotState : uint8
{
	ReadyToHarvest,
	NeedsTilling,
	Growing
};

/** G-15: the thief mole's chase, decided on the server and replicated */
UENUM(BlueprintType)
enum class EFarmMoleState : uint8
{
	/** runs away through the corn (slower than a running prisoner), leaving a dirt trail */
	Sprinting,
	/** stops, lifts its head and the glowing loot and looks around: the moment to hit it */
	PausedPeek,
	/** end of its life: digs in place (dirt fountain, loud), still hittable: the last chance */
	Burrowing,
	/** dived in with the loot: the hole closes, then the actor goes */
	Gone,
	/** hit: the stolen item lies on the ground, the mole is gone */
	Whacked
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

/**
 * Thief Farm Mole: bursts out at your feet, steals 1 harvested item and flees through the corn; hit it to recover ONLY
 * what it stole (no bonus). G-15: a fair chase the players can follow, all decided on the server:
 * Sprinting (2-3 s, slower than a running prisoner) -> PausedPeek (1.2-1.8 s, head and the glowing loot up) -> ...;
 * at the end of its life Burrowing (2.5-3 s, still hittable) -> Gone (dives in with the loot). A hit in any of the
 * three live states drops the exact stolen item. Every machine shows a dirt trail, dust, the corn parting along its
 * path (MPC_Farm Mole0/1 + MoleTrail0..5) and plays squeaks / rustle / dig sounds from the replicated state.
 */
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

	/** G-15: everything that is seen hangs here; clients smooth it between the server's position updates */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> BodyRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> DirtMoundMesh;

	/** G-15: the furry back that ploughs through the soil */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleBodyMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleHeadMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleNoseMesh;

	/** Visual mesh of the stolen weed/corn carried on the mole's back as it flees (big and bobbing) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> CarriedLootMesh;

	/** G-15: a glowing orb over the loot (colour of the item), brighter while the mole peeks */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> LootBeaconMesh;

	/** G-15: the loot's light on the corn around it (no shadows) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UPointLightComponent> LootLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> PopSound;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> WhackSound;

	/** G-15 art slots (all may stay empty: the code plays procedural sounds and fallback bursts) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SqueakSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> RustleSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> DigSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> DustNiagara;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> DigFountainNiagara;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> WhackNiagara;

	/** G-15 tuning. The prisoner walks at 340 and runs at 640 cm/s: a sprinting mole is faster than a walk, slower than a run */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "50"))
	float SprintSpeed = 400.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float SprintSecondsMin = 2.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float SprintSecondsMax = 3.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float PeekSecondsMin = 1.2f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float PeekSecondsMax = 1.8f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.5"))
	float BurrowSecondsMin = 2.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.5"))
	float BurrowSecondsMax = 3.0f;

	/** After this long (server) the next state change is the burrow */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	float ChaseLifeSeconds = 16.f;

	/** How long the hole takes to close after the dive */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.1"))
	float DiveSeconds = 0.9f;

	/** Most it turns per second while running (a smooth, followable path, no jumps) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "30"))
	float TurnRateDegrees = 220.f;

	/** A dirt mound is left every this many cm while it runs */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "20"))
	float TrailSpacing = 75.f;

	/** Farthest a hit may come from (server, from the hitter's own position) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "100"))
	float MaxWhackDistance = 520.f;

	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	bool bHasStolenLoot = false;

	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	FInventoryItemData StolenItem;

	/** G-15 replicated chase state: what, since when (server clock) and for how long */
	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	EFarmMoleState MoleState = EFarmMoleState::Sprinting;

	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	float StateStartServerTime = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	float StateDuration = 0.f;

	/** +1 on every state change (two changes in one server frame are still two) */
	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	uint8 StateSeq = 0;

	/** Who hit it (the hitter's machine plays the hit-stop) */
	UPROPERTY(ReplicatedUsing = OnRep_WhackedBy, BlueprintReadOnly, Category = "RocketYard|Mole")
	TObjectPtr<ACH_Prisoner> WhackedBy;

	/** Called on Server right after spawn to steal 1 item from Victim and start fleeing through the cornfield. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void InitializeThiefTarget(ACH_Prisoner* Victim);

	/** Server: a tool swing hit it. Works while Sprinting, PausedPeek and Burrowing, once per mole. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void ApplyHoeWhack(ACH_Prisoner* Whacker);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayMoleSFX(bool bInWhacked, const FVector& Location);

	/** Static helper to spawn a Thief Mole near a prisoner's feet (capped at 2 live moles). */
	static AFarmMole* TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance);

	/** G-15 (server): the mole whose hit sphere a swing along the view ray reaches (server's own view), or null */
	static AFarmMole* FindMoleOnSwingRay(UWorld* World, const FVector& Start, const FVector& Dir, float Range, const AActor* Ignore);

	/** G-15 (tests): the ambush path with a 100% chance; returns the mole (null if nothing to steal / 2 moles out) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tests")
	static AFarmMole* Debug_ForceAmbush(ACH_Prisoner* Victim);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	EFarmMoleState GetMoleState() const { return MoleState; }

	/** Seconds in the current state (server clock, the same on every machine) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	float GetStateElapsed() const;

	/** Sprinting, PausedPeek or Burrowing */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	bool IsLive() const;

	/** Where it is seen on this machine (the smoothed body) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	FVector GetVisualLocation() const;

	/** How hard it parts the corn now (0..1), for MPC_Farm */
	float GetPartStrength() const;

	/** Its last 3 places on this machine (xyz) with how strongly they still part the corn (w) */
	void GetWakePoints(FVector4f OutPoints[3]) const;

private:
	UFUNCTION()
	void OnRep_StolenLoot();

	UFUNCTION()
	void OnRep_MoleState();

	UFUNCTION()
	void OnRep_WhackedBy();

	void PlayHitStopOnce();

	void RefreshCarriedLootVisual();
	float GetServerNow() const;

	// server
	void EnterState(EFarmMoleState NewState, float Duration);
	void ServerTickChase(float DeltaTime);
	void PickRunDirection();

	// every machine (cosmetic)
	void OnStateEnteredLocal(bool bFreshChange);
	void TickCosmetics(float DeltaTime);
	FLinearColor LootColor() const;

	TWeakObjectPtr<ACH_Prisoner> VictimPrisoner;
	float LifeTimer = 0.f;
	float TurnTimer = 0.f;
	float DesiredYaw = 0.f;
	FVector MoveDir = FVector(1.f, 0.f, 0.f);
	float BaseZ = 0.f;
	float GroundZ = 0.f;
	float GroundSampleTimer = 0.f;

	ADenseCornfieldManager* GetField() const;
	mutable TWeakObjectPtr<ADenseCornfieldManager> CachedField;

	// cosmetic, local
	int32 ShownStateSeq = -1;
	bool bHitStopPlayed = false;
	bool bHasMound = false;
	bool bShownAny = false;
	FVector LootRestLoc = FVector(-12.f, 0.f, 34.f);
	FVector SmoothLoc = FVector::ZeroVector;
	FRotator SmoothRot = FRotator::ZeroRotator;
	bool bSmoothInit = false;
	float SqueakTimer = 0.6f;
	float RustleTimer = 0.f;
	float DustTimer = 0.f;
	float DigTimer = 0.f;
	float WakeTimer = 0.f;
	float AnimTime = 0.f;
	FVector LastMoundLoc = FVector(0.f, 0.f, -1.e9f);
	FVector WakeLoc[3];
	float WakeTime[3] = { -100.f, -100.f, -100.f };
	int32 WakeNext = 0;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> BeaconMID;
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

/**
 * Farm crop plot. G-15: scenery only - always in its ready look; no hoe work, no tilling, no [E] watering, no tick.
 * The farm's work is picking corn (ACornStalkHarvestActor) and weed. The old properties and functions stay so old
 * data and Blueprints still load; ApplyHoeHit and Interact do nothing.
 */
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

	/** G-15: the most moles the corn material makes room for (MPC_Farm Mole0..1, MoleTrail0..5: 3 per mole) */
	static constexpr int32 MaxMolePushers = 2;

	/** G-06/G-15: the ground under (X, Y): static things only, on the farm plateau; false if none */
	bool SampleGroundZ(float WorldX, float WorldY, float& OutZ) const;

	/** G-06/G-15: inside one of the spots where nothing grows (and no mole runs) */
	bool IsInsideAvoidZone(float WorldX, float WorldY) const;

	/** G-15: the dirt mounds the moles leave (pooled, cosmetic, on every machine with a screen) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UInstancedStaticMeshComponent> MoleTrailISM;

	/** G-15: a trail mound lives this long: it pops up, stays, then sinks away */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "0.5"))
	float TrailMoundLifeSeconds = 5.f;

	/** G-15: pool size (the oldest is reused when all are out) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming", meta = (ClampMin = "4", ClampMax = "256"))
	int32 TrailMoundPool = 64;

	/** G-15 (cosmetic, local): a mole left a mound here */
	void AddMoleTrailMound(const FVector& Location, float Yaw);

	/** G-15 (tests): mounds still showing on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	int32 GetLiveTrailMoundCount() const;

	/** G-15 (tests): mounds left on this machine since the start */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	int32 GetTrailMoundsMade() const { return TrailMoundsMade; }

	/** G-15 (tests): the shown size (0..1) of every live mound on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	TArray<float> GetTrailMoundScales() const;

private:
	UFUNCTION()
	void OnRep_FieldSeed();

	void BuildCornfieldInstances();
	void SpawnInteractiveFieldActorsServer();

	/** G-15: the moles' places for the corn material, and the trail mounds' sizes */
	void UpdateMoleParams(class UMaterialParameterCollectionInstance* Params);
	void UpdateTrailMounds();
	float TrailMoundScale(int32 Index, float Now) const;

	bool bBuiltInstances = false;

	/** G-06 (client): the server's FieldSeed has arrived */
	bool bSeedReceived = false;

	struct FTrailMound
	{
		FVector Loc = FVector::ZeroVector;
		float Yaw = 0.f;
		float Born = -1000.f;
		float Size = 1.f;
	};
	TArray<FTrailMound> TrailMounds;
	int32 NextTrailMound = 0;
	int32 TrailMoundsMade = 0;
	bool bTrailDirty = false;
};
