#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Tactile/RYTactileFX.h"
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

/** The thief mole above and below the soil, decided on the server and replicated (G-22: it stays near the robbed prisoner) */
UENUM(BlueprintType)
enum class EFarmMoleState : uint8
{
	/** out of a mound, head and the glowing loot up, looking around */
	Peeking,
	/** ducked: a quick dash through the soil to the next mound, leaving a dirt trail */
	Sneaking,
	/** caught: squashed and dizzy, the loot flies out of its mouth; then it dives */
	Dazed,
	/** the last seconds: digs in place (dirt fountain, loud); it can still be caught */
	Burrowing,
	/** dived in: the hole closes, then the actor goes */
	Gone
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
 * Thief Farm Mole: bursts out at your feet with up to 3 of your harvested things and dares you. G-25: no screen and no
 * skill, one [E] on it gives everything back to the prisoner it robbed, whoever catches it. It shows off the loot, changes
 * its mound now and then, and when nobody catches it in CatchSeconds it digs away with the loot.
 * The server decides everything; every machine sees and hears it: dirt trail, dust, the corn parting along its way
 * (MPC_Farm Mole0/1 + MoleTrail0..5) and squeaks.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AFarmMole : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFarmMole();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** G-25: [E] catches it (server) */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> MoleRoot;

	/** G-15: everything that is seen hangs here; clients smooth it between the server's position updates */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> BodyRoot;

	/** G-25: what the [E] trace hits while it is up and can be caught (prisoners walk through it) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USphereComponent> CatchSphere;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> DirtMoundMesh;

	/** G-81: the whole mole (at its hips); the body, the head and the arms hang on it */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> MolePivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleBodyMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleHeadMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleNoseMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleArmLeftMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> MoleArmRightMesh;

	/** G-81: the hill round it while it stands, and the ridge it pushes along while it dashes */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMesh> OpenHillMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMesh> PloughedHillMesh;

	/** G-81: the middle of the loot: in the paws on its chest, or across its teeth */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<USceneComponent> LootPivot;

	/** Visual mesh of the stolen weed/corn the mole shows off */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UStaticMeshComponent> CarriedLootMesh;

	/** G-15: a glowing orb over the loot (colour of the item) */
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

	/** G-22: most things one mole takes */
	static constexpr int32 MaxStolenItems = 3;

	/** G-25: from the burst at the victim's feet until it can be caught; the clock of CatchSeconds starts then */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	float AmbushSeconds = 0.7f;

	/** G-25: how long it can be caught; then it is gone with the loot. The last BurrowSeconds of it digs loudly */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "1"))
	float CatchSeconds = 25.f;

	/** G-25: farthest the catcher may stand (cm, measured on the server) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "100"))
	float CatchDistance = 340.f;

	/** G-22: the mounds it uses lie within this distance (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "60"))
	float MoundRadius = 150.f;

	/** Speed of the dash from mound to mound */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "50"))
	float SprintSpeed = 400.f;

	/** G-25: it stays up this long in one mound, so that it can be reached */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float PeekSecondsMin = 5.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.2"))
	float PeekSecondsMax = 8.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.1"))
	float DazedSeconds = 0.8f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.5"))
	float BurrowSeconds = 3.f;

	/** How long the hole takes to close after the dive */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "0.1"))
	float DiveSeconds = 0.9f;

	/** G-81: it runs from a prisoner who has been this near (cm) for FleeReactSeconds, at most MaxFlees times (0: never) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	float FleeDistance = 260.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	float FleeReactSeconds = 0.8f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	int32 MaxFlees = 3;

	/** How far it runs (cm) and how fast: quicker than a walk, slower than a sprint */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "100"))
	float FleeStepMin = 350.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "100"))
	float FleeStepMax = 500.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "50"))
	float FleeSpeed = 520.f;

	/** Out of breath after a run: it stays up this long, whoever comes */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mole", meta = (ClampMin = "0"))
	float FleeRestSeconds = 1.6f;

	/** A dirt mound is left every this many cm while it dashes */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mole", meta = (ClampMin = "20"))
	float TrailSpacing = 75.f;

	/** G-25: it can be caught now (from AmbushSeconds on, until it is caught or leaves) */
	UPROPERTY(ReplicatedUsing = OnRep_Catchable, BlueprintReadOnly, Category = "RocketYard|Mole")
	bool bCatchable = false;

	/** It still has the loot, and what it shows off (the most valuable thing) */
	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	bool bHasStolenLoot = false;

	UPROPERTY(ReplicatedUsing = OnRep_StolenLoot, BlueprintReadOnly, Category = "RocketYard|Farming")
	FInventoryItemData StolenItem;

	/** G-22 (server only): everything it took, one unit each */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Mole")
	TArray<FInventoryItemData> StolenItems;

	/** Replicated state: what, since when (server clock) and for how long */
	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	EFarmMoleState MoleState = EFarmMoleState::Peeking;

	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	float StateStartServerTime = 0.f;

	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	float StateDuration = 0.f;

	/** +1 on every state change (two changes in one server frame are still two) */
	UPROPERTY(ReplicatedUsing = OnRep_MoleState, BlueprintReadOnly, Category = "RocketYard|Mole")
	uint8 StateSeq = 0;

	/** Server, right after the spawn: takes up to 3 things from Victim and starts popping up and down near them */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Farming")
	void InitializeThiefTarget(ACH_Prisoner* Victim);

	/** Static helper to spawn a Thief Mole near a prisoner's feet (at most 2 live moles, one per prisoner). */
	static AFarmMole* TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance);

	/** G-15 (tests): the ambush path with a 100% chance; returns the mole (null if nothing to steal / 2 moles out) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Tests")
	static AFarmMole* Debug_ForceAmbush(ACH_Prisoner* Victim);

	/** G-81 (pictures): puts this machine's mole into the pose it has Seconds after entering State */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Tests")
	void Debug_Pose(EFarmMoleState State, float Seconds, FName Loot);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	EFarmMoleState GetMoleState() const { return MoleState; }

	/** Seconds in the current state (server clock, the same on every machine) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	float GetStateElapsed() const;

	/** Not gone yet */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	bool IsLive() const { return MoleState != EFarmMoleState::Gone; }

	/** G-25: up and not caught yet: [E] works on it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mole")
	bool CanBeCaught() const { return bCatchable && (MoleState == EFarmMoleState::Peeking || MoleState == EFarmMoleState::Burrowing); }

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
	void OnRep_Catchable();

	void RefreshCarriedLootVisual();
	/** The catch sphere blocks the [E] trace only while it can be caught */
	void RefreshCatchSphere();
	float GetServerNow() const;

	// ---- server
	void EnterState(EFarmMoleState NewState, float Duration);
	void EnterPeek();
	void ServerTickMole();
	void ServerSetCatchable(bool bNow);
	/** G-81: runs from a prisoner who stands too near; true when it does */
	bool ServerTryFlee();
	void ServerDashTo(const FVector& Spot, float Speed);
	/** Dives in; with the loot still in its mouth the victim hears about it */
	void ServerDive();
	/** The mounds around Spot */
	void ServerSettleAt(const FVector& Spot);
	/** "2 Misir, 1 Mor Tomurcuk": what it has */
	FString ServerLootText() const;
	/** The prisoner it robbed, while they are in the game (with a player) */
	ACH_Prisoner* GetVictimInGame() const;
	static void Tell(const ACH_Prisoner* Prisoner, const FString& Message, ENotifySeverity Severity);

	TWeakObjectPtr<ACH_Prisoner> VictimPrisoner;
	/** For each of StolenItems: taken out of the secret stash (else the basket) */
	TArray<bool> StolenFromSecret;
	TArray<FVector> Mounds;
	int32 MoundIndex = 0;
	FVector DashFrom = FVector::ZeroVector;
	FVector DashTo = FVector::ZeroVector;
	/** Server clock: when it can be caught, and when it is gone with the loot (0: not set yet) */
	float CatchFromTime = 0.f;
	float LeaveTime = 0.f;
	/** G-81: runs left; since when somebody stands too near (-1: nobody); out of breath until then */
	int32 FleesLeft = 0;
	float ThreatSince = -1.f;
	float RestUntil = 0.f;

	ADenseCornfieldManager* GetField() const;
	mutable TWeakObjectPtr<ADenseCornfieldManager> CachedField;

	// ---- every machine (cosmetic)
	void OnStateEnteredLocal(bool bFreshChange);
	void TickCosmetics(float DeltaTime);
	/** G-81: moves the parts of the model; E: seconds in the state */
	void PoseMole(float E, float DeltaTime);
	FLinearColor LootColor() const;

	int32 ShownStateSeq = -1;
	bool bHasMound = false;
	bool bShownAny = false;
	FName ShownLootId = NAME_None;
	FLinearColor ShownLootColor = FLinearColor::White;
	FVector SmoothLoc = FVector::ZeroVector;
	FRotator SmoothRot = FRotator::ZeroRotator;
	bool bSmoothInit = false;
	/** How far out of the soil (0 under, 1 up) and the squash of being caught, with overshoot */
	FRYSpring UpSpring;
	FRYSpring SquashSpring;
	/** G-81: 0 under the ground .. 1 hips level with it */
	FRYSpring LiftSpring;
	float LeanNow = 0.f;
	float ArmSwingNow = 0.f;
	float ArmSweepNow = 0.f;
	/** 1: the loot is in its paws, 0: in its teeth */
	float HugNow = 1.f;
	FRotator HeadNow = FRotator::ZeroRotator;
	FRotator ArmNow = FRotator(60.f, 10.f, 0.f);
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

/** G-85: how big corn is (0.06 .. 1) so many seconds after it began to grow again, and its shape then */
float CornGrowth(float Seconds);
FVector CornShape(float Size);

/** Dense tall corn stalk cluster with a ripe drooping golden corn cob. G-23: one [E] picks it, no mini-game (+1 Misir for the corn quota). */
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

	/** F5-06 (tests): corn the last harvest gave (co-op adds one) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Farming")
	int32 LastHarvestYield = 0;

	/** Server: so many cobs for him, and CoopExtra more when another prisoner works these rows with him (Partner: who).
	 *  Into the basket he has, else to the ground. Gives how many it was */
	static int32 GiveCorn(ACH_Prisoner* To, int32 Cobs, int32 CoopExtra, const FVector& Where, AController** Partner = nullptr);

	/** G-85, server: the sickle takes the whole stalk. True when it had a ripe cob */
	bool MowDown();
	bool IsMown() const { return bMown; }

private:
	UFUNCTION()
	void OnRep_RipeState();

	void RefreshCobVisual();
	/** G-85: only the stubble stands, until the next cob is ripe */
	UPROPERTY(ReplicatedUsing = OnRep_RipeState)
	bool bMown = false;
	bool bShownMown = false;
	/** Seconds since it began to grow again; below 0 = stands as it is */
	float Growing = -1.f;
	UPROPERTY() TObjectPtr<UStaticMesh> StalkMesh;
	UPROPERTY() TObjectPtr<UStaticMesh> StubbleMesh;
	float RegrowTimer = 0.f;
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
 * Farm crop plot. G-15: scenery only - always in its ready look; no tilling, no [E] watering, no tick.
 * The farm's work is picking corn (ACornStalkHarvestActor) and weed. The old properties stay so old
 * data and Blueprints still load; Interact does nothing.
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
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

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

	/** G-06: the corn material reads the players' places and the last picked cob from here (MPC_Farm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UMaterialParameterCollection> FarmParams;

	/** G-06: the corn's bounds are this much bigger, so swaying stalks at the screen edge are not culled */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming", meta = (ClampMin = "1.0"))
	float CornBoundsScale = 1.3f;

	virtual void Tick(float DeltaSeconds) override;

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

	/** G-06/G-15: inside one of the spots where nothing grows (and no mole comes up) */
	bool IsInsideAvoidZone(float WorldX, float WorldY) const;

	/** G-81: within the rectangle the corn stands in */
	bool IsInsideField(float WorldX, float WorldY) const;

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

	// ---- G-85: the sickle. The field is the same grid of places on every machine; CutCorn says for each whether its corn is down.
	// Each machine shows for itself what changes in it: the corn falls over, the stubble stays, later it grows again.

	/** Server: the corn before him (cm; degrees to either side) comes down. Gives how many clusters, the ripe stalks among them
	 *  (Ripe) and the middle of it all */
	int32 CutCorn(ACH_Prisoner* Who, float Reach, float HalfAngle, int32& Ripe, FVector& Middle);
	/** Every machine: something stands there */
	bool IsCornAhead(const ACH_Prisoner* Who, float Reach, float HalfAngle) const;
	/** Every machine, looks only: what stood here falls away from the nearest sickle */
	void Topple(const FTransform& Stood);
	/** Looks only: so many cobs fly from the cut corn into the basket on his back */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_CobsFly(ACH_Prisoner* To, FVector_NetQuantize From, uint8 Cobs);

	/** Pictures and measurements in the editor (never in a game): the field as this seed grows it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Grow(int32 Seed);
	/** ... so many seconds pass for the corn that falls, lies and grows */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_Pass(float Seconds);
	/** ... by hand: from ripe cob to the nearest ripe cob, so many. Aim: seconds for each to look at it and press the key */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString Debug_PickByHand(int32 Cobs, float WalkSpeed, float Aim) const;

	/** Mown corn stands again after so many seconds, as long as nobody is next to it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Farming", meta = (ClampMin = "5.0"))
	float MownRegrowSeconds = 60.f;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UInstancedStaticMeshComponent> StubbleISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UInstancedStaticMeshComponent> ToppledISM;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Farming")
	TObjectPtr<UInstancedStaticMeshComponent> FlyingCobISM;

	/** G-15 (tests): the shown size (0..1) of every live mound on this machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Farming")
	TArray<float> GetTrailMoundScales() const;

private:
	UFUNCTION()
	void OnRep_FieldSeed();

	void BuildCornfieldInstances();

	/** G-85: one place of the grid */
	struct FCornPlace
	{
		FTransform Stands;
		int32 Corn = INDEX_NONE;    // its instance in DenseCornISM; none = nothing grows here
		int32 Stubble = INDEX_NONE; // in StubbleISM while it is cut
		float Growing = -1.f;       // seconds since it began to grow again
		bool bShownCut = false;
	};
	/** Cut corn on its way down, on the ground, and sinking away */
	struct FToppled
	{
		FTransform Stood;
		FVector Way = FVector::ForwardVector;
		float Age = 0.f;
		float Lies = 0.f; // 0 = free
	};
	struct FFlyingCob
	{
		TWeakObjectPtr<ACH_Prisoner> To;
		FVector From = FVector::ZeroVector;
		float Age = 0.f;
		float Turn = 0.f;
		bool bFlies = false;
	};
	UFUNCTION()
	void OnRep_CutCorn();
	/** Shows on this machine what CutCorn says; bAtOnce: without the falling (he has just joined) */
	void ShowCutCorn(bool bAtOnce);
	void TickMowing(float DeltaSeconds);
	void RegrowServer(double Now);
	void PlayCut(const FVector& At, const FVector& Way);
	/** What will fall and fly later is there from the start, hidden: the first cut waits for nothing */
	void MakeMowingPools();
	/** The sickle next to this place: the way the corn falls, and seconds until its blade is there. False: none */
	bool FindSickle(const FVector& At, FVector& Way, float& After) const;
	template <typename F> void EachPlaceNear(const FVector& At, float Reach, F Do) const;
	bool IsCut(int32 Place) const { return CornIsCut.IsValidIndex(Place / 32) && (CornIsCut[Place / 32] >> (Place % 32)) & 1u; }

	/** One bit for each place */
	UPROPERTY(ReplicatedUsing = OnRep_CutCorn)
	TArray<uint32> CornIsCut;
	TArray<FCornPlace> Places;
	int32 PlacesAcross = 0;
	/** Server: place and the time it grows again */
	TArray<TPair<int32, double>> Mown;
	double NextRegrowLook = 0.0;
	TArray<int32> FreeStubble;
	TArray<int32> GrowingPlaces;
	TArray<FToppled> Toppled;
	int32 NextToppled = 0;
	TArray<FFlyingCob> FlyingCobs;
	bool bMowingMoves = false;
	double NextCutSound = 0.0;
	UPROPERTY() TArray<TObjectPtr<class USoundBase>> CutSounds;
	UPROPERTY() TArray<TObjectPtr<class USoundBase>> CobSounds;
	UPROPERTY() TObjectPtr<class USoundAttenuation> CutHearing;
	UPROPERTY() TObjectPtr<class UNiagaraSystem> CutEffect;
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
