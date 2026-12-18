#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Tactile/RYTactileStation.h"
#include "RocketSiteBase.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class APlayerState;
class ARocketCabinDoor;
class UBoxComponent;
class UDataTable;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
class USplineComponent;

/** G-15: what the welding torch is doing at the seam (replicated in the worker's progress) */
UENUM(BlueprintType)
enum class ERocketWeldState : uint8
{
	Idle,        // torch off
	Arc,         // the arc burns on the seam
	Overheated,  // held on one spot too long: stalls until released and cooled
	Cut          // the aim left the seam: the arc broke off
};

/** F5-08: one prisoner's progress on fitting the next rocket part */
USTRUCT(BlueprintType)
struct FRocketAssemblyProgress
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	TObjectPtr<APlayerState> Player = nullptr;

	/** The part this progress is for (stale once the part is fitted by anyone) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	FName PartId = NAME_None;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 StepIndex = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 BoltsDone = 0;

	/** 0..1 */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	float Fuel = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bHolding = false;

	// ---- G-15: the in-world rig (bolts, seam, nozzle); every machine draws the rig from these ----

	/** Weld beads laid on the seam so far */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 WeldBead = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	ERocketWeldState WeldState = ERocketWeldState::Idle;

	/** The nozzle is in the tank and the pump runs (held on the nozzle) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bPumping = false;

	/** Counters that only go up: each machine plays the one-off FX (stripped thread, spilled tank...) when they do */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 StripCount = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 OverflowCount = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 OverheatCount = 0;

	/** Presses that did not hit the bolt / the nozzle */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 MissCount = 0;

	// Server only
	double PressStart = 0.0;
	double LastBoltTime = -100.0;
	double LastInputTime = -100.0;
	double LastBeadTime = 0.0;
	/** Heat of the seam under the torch: climbs while the arc stays without a new bead, sinks while it is off; 1 = overheated */
	float WeldHeat = 0.f;
	/** A step was just done with the button down: the hold does not count for the next step until it is released */
	bool bWaitForRelease = false;
};

UCLASS(Blueprintable)
class ROCKETYARD_API ARocketSiteBase : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARocketSiteBase();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_CurrentStage, BlueprintReadOnly, Category = "RocketYard|Escape")
	ERocketStage CurrentStage = ERocketStage::Stage0_Empty;

	UPROPERTY(ReplicatedUsing = OnRep_CurrentStage, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	int32 MaxSeatCapacity = 4;

	/** F5-05 / G-14: one chair per possible seat, in the cabin room (it rises with the rocket) */
	static constexpr int32 MaxSeats = 10;

	/** F5-05: the seat a boarded prisoner sits in (index into SeatedPrisoners); null if there is none */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	USceneComponent* GetSeatComponent(int32 SeatIndex) const;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	TArray<TObjectPtr<APlayerState>> SeatedPrisoners;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bLaunchCountdownActive = false;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchCountdownRemaining = 30.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	bool bHasLaunched = false;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> RocketPartsTable;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool CompleteAssemblyStep(APC_PrisonerController* Player, FName PartId);

	// ---- F5-08: fitting a part is a few real steps (bolts, welding, fuel), judged on the server ----
	// The client only sends key presses and releases. The server times holds and gaps on its own clock and fits the
	// part when the last step is done.

	/** The steps that fit this part (DT_RocketParts AssemblySteps) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	static TArray<ERocketAssemblyStep> GetAssemblySteps(FName PartId);

	/** Server: a press (true) or release (false) of the assembly key by this prisoner */
	void HandleAssemblyInput(APC_PrisonerController* Player, bool bPressed);

	/** This prisoner's progress on the current part; false when it has none */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool GetAssemblyProgressFor(const APlayerState* Player, FRocketAssemblyProgress& OutProgress) const;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	int32 BoltsPerStep = 4;

	/** Bolts tightened faster than this apart strip and start over */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float BoltMinInterval = 0.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float WeldMinHold = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float WeldMaxHold = 1.8f;

	/** Share of the tank filled per second of holding */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelPerSecond = 0.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelMin = 0.8f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float FuelMax = 0.95f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Escape")
	TArray<FRocketAssemblyProgress> AssemblyProgress;

	// ---- G-15: the assembly is worked with the hands at the rig next to the console (a tactile session) ----
	// [E] at the site with the part ready begins a session. LMB works the current step: a press on the glowing bolt
	// turns it (too fast strips the thread), holding on the seam lays weld beads one by one while the aim moves along
	// it, holding on the tank's filler neck pumps fuel. The server judges with its own view of the player and its clock.

	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return 450.f; }
	/** The reach is measured from the rig, not from the console */
	virtual FVector TactileAnchor() const override;
	virtual FText TactileHint() const override;
	/** G-18: the rig's step for the HUD (bolts, seam + torch heat, fuel gauge) from the replicated progress */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Where bolt Index sits in the world (its head; the aim is measured to it) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetBoltLocation(int32 Index) const;

	/** Where weld bead Index of the seam sits in the world (0 = the start of the seam) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetWeldBeadLocation(int32 Index) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetWeldBeadCount() const;

	/** Length (cm) of the weld seam the beads are laid along: WeldSeamSpline, or the straight fallback seam */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetWeldSeamLength() const;

	/** Where the seam is Distance cm from its start (world; clamped to the seam) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetWeldSeamPointAtDistance(float Distance) const;

	/** The weld seam on the hull plate (rig space, on the plate's face). The designer moves its points in the editor;
	 *  the beads, the server's "how close to the seam" and the torch follow it. Under 2 points or no length: the
	 *  straight seam across the plate */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	TObjectPtr<USplineComponent> WeldSeamSpline;

	/** The tank's filler neck the fuel hose goes into */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetFuelNozzleLocation() const;

	/** Who works at the rig now, or worked there last (the rig shows this player's progress) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	APlayerState* GetRigPlayer() const { return RigPlayer; }

	/** This machine's drawing of the rig (tests read it on the client): how far bolt Index is screwed in (0 out .. 1 in) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetBoltSinkVisual(int32 Index) const;

	/** This machine's drawing: weld beads shown on the seam */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetWeldBeadsVisual() const { return VisBeadsShown; }

	/** This machine's drawing: the fuel gauge needle (degrees from straight up; -120 empty, +120 full) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetFuelNeedleVisual() const { return VisNeedleAngle; }

	/** This machine's drawing: the torch's arc light is on at the seam */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsWeldArcVisual() const;

	/** Rig placement next to the console (actor space) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	FVector RigOffset = FVector(20.f, -175.f, 0.f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	float RigYaw = 25.f;

	/** The server takes a bolt press only this close (cm) to the bolt's head on the aim ray */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float BoltAimTolerance = 11.f;

	/** The torch must be this close (cm) to the next bead for it to be laid */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float WeldAimTolerance = 6.f;

	/** A bead needs at least this long under the arc */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float WeldBeadMinTime = 0.12f;

	/** The arc on one spot (no new bead) this long overheats the seam */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float WeldOverheatTime = 1.2f;

	/** The seam's heat sinks from overheated to cold in this many seconds with the torch off (the arc strikes again then) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float WeldCoolTime = 1.0f;

	/** Nobody at the rig does anything this long (s): the session ends so the rig is free for the others */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float RigIdleTimeout = 25.f;

	/** A fresh bead glows and cools to dark metal over this many seconds (every machine) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float WeldGlowSeconds = 3.f;

	/** Beads on the seam (at most MaxWeldBeads) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	int32 WeldBeads = 12;

	static constexpr int32 MaxWeldBeads = 14;
	static constexpr int32 RigBolts = 4;

	/** The hose must be aimed this close (cm) to the filler neck for the pump to run */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Rig")
	float NozzleAimTolerance = 16.f;

	// ---- G-15 art slots: all optional; the rig is built from engine shapes and code FX when they are empty ----

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> RigFrameMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> BoltPanelMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> BoltHeadMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> WeldPlateMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> WeldBeadMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> FuelTankMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> GaugeDialMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> GaugeNeedleMesh;
	/** Props in the hand in front of the camera while working */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> WrenchPropMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> TorchPropMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> HosePropMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> BoltStripFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> WeldSparksFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> WeldSmokeFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> FuelSteamFX;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> RatchetSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> BoltStripSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> MissClankSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> WeldArcSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> WeldOverheatSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> FuelPumpSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> FuelOverflowSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> StepDoneSound;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool DeliverRocketPart(APC_PrisonerController* Player, FName PartId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool InstallExtraSeat(APC_PrisonerController* Player, int32 SeatCost = 150);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void UpgradeSeatCapacity(int32 NewCapacity);

	/** Server: sits the player in a free chair of the cabin (PreferredSeat if it is free) and counts him as a passenger */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool BoardRocket(APC_PrisonerController* Player, int32 PreferredSeat = -1);

	/** G-14 server: [E] on a cabin spot (rocket door, cabin door, chair). Checks the distance the server measures and the rate */
	void UseCabinSpot(APC_PrisonerController* Player, ARocketCabinDoor* Spot);

	/** G-14 server: teleports the player into the cabin room (the rocket must be finished and on the pad) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool EnterCabin(APC_PrisonerController* Player);

	/** G-14 server: teleports the player out of the cabin, next to the rocket; a seated passenger stays */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool ExitCabin(APC_PrisonerController* Player);

	/** G-14: the actor is inside the cabin room */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsInCabin(const AActor* Actor) const;

	/** G-14: where the cabin room is in the world (it follows the rocket up at launch) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FVector GetCabinLocation() const;

	/** G-14 server: "yes" from the launch question. The player must be in the cabin at its console, the rocket ready
	 *  and no countdown running; someone must sit in a chair. Starts the short countdown to lift-off */
	bool ConfirmLaunch(APC_PrisonerController* Player);

	/** G-14 server: starts the countdown to lift-off (tests and ConfirmLaunch); false if it runs already or the rocket is not ready */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool StartLaunchCountdown(float Seconds);

	/** G-14 server: the passenger stands up from his chair and is no longer counted as boarded */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool LeaveRocketSeat(APC_PrisonerController* Player);

	/** G-14: seconds between "yes" on the console and lift-off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchConfirmDelay = 5.f;

	/** G-14: the [E] spots: 0 rocket door, 1 cabin door, 2 the console's launch button, 3.. the chairs (seat index i-3) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	ARocketCabinDoor* GetCabinSpot(int32 Index) const;

	/** G-14: how far (cm) from a cabin spot the server still takes its [E] */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float CabinUseDistance = 400.f;

	/** G-14: seconds between two cabin [E]s of one player */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float CabinUseInterval = 0.75f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void ExecuteRocketLaunch();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_TriggerLaunchFX();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** The part the next assembly step needs; NAME_None once the rocket is complete (F5-04: from DT_RocketParts) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FName GetNextPartId() const;
	/** The steps of the next part (GetAssemblySteps(GetNextPartId()), looked up once per stage); empty once the rocket is complete */
	const TArray<ERocketAssemblyStep>& GetCurrentSteps() const;
	static FString GetPartLabel(FName PartId);

	/** F5-04: the part is bought (in the team's rocket parts) or already built into the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOwnedOrInstalled(FName PartId) const;

	/** F5-04: the team has the part waiting to be installed */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPartReady(FName PartId) const;

	/** F6-02: server; the rocket as the save left it */
	void ApplyLoadedStage(ERocketStage Stage, int32 SeatCapacity);

	/** G-16 server (admin panel): the rocket is finished at once, like after its last part; the island state shows
	 *  100 %. False if the rocket is already finished or has launched */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	bool AdminCompleteRocket();

	/** F5-04: true for an item id that is a rocket part in DT_RocketParts */
	static bool IsRocketPartId(FName PartId);
	/** F5-04: the stage a part opens, from DT_RocketParts; false if it is not a rocket part */
	static bool GetStageForPart(FName PartId, ERocketStage& OutStage);

protected:
	UFUNCTION()
	void OnRep_CurrentStage();

	void ShowMatchResults();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ConsoleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> ConsoleLight;

	/** The half-built rocket on the pad; the finished one is the rocket placed in the map */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> StageMesh;

	/** F5-05: rocket seats; attached to the finished rocket at BeginPlay on every machine */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> SeatMeshes;

	void AttachSeatsToRocket();

	/** G-14: spawns the [E] spots on this machine and turns them on/off with the rocket's state */
	void SpawnCabinSpots();
	void UpdateCabinSpots();
	/** G-14 server: the free chair to sit in, INDEX_NONE if all are taken */
	int32 FindFreeSeat(int32 PreferredSeat) const;
	FVector GetOutsideSpot() const;

	/** G-14: the cabin room, far from the island; the chairs are inside it */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> CabinRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> CabinMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> CabinConsole;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> CabinWindowBlock;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TArray<TObjectPtr<UPointLightComponent>> CabinLights;

	UPROPERTY(Transient)
	TArray<TObjectPtr<ARocketCabinDoor>> CabinSpots;

	/** Server: when each player last used a cabin spot */
	TMap<TWeakObjectPtr<APlayerState>, double> LastCabinUse;

	FVector RocketRestLocation = FVector::ZeroVector;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> FrameMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> HullMesh;

	UPROPERTY(Transient)
	TObjectPtr<AActor> FinishedRocket;

	FTimerHandle ResultTimerHandle;

	/** The next part and its steps for CachedPartStage (the DataTable is scanned only when the stage changes) */
	void RefreshPartCache() const;
	mutable bool bPartCacheValid = false;
	mutable ERocketStage CachedPartStage = ERocketStage::Stage0_Empty;
	mutable FName CachedPartId = NAME_None;
	mutable TArray<ERocketAssemblyStep> CachedSteps;

	// ---- G-15: the rig ----

	/** Who works at the rig (or worked there last); the rig on every machine shows this player's progress */
	UPROPERTY(Replicated)
	TObjectPtr<APlayerState> RigPlayer;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<USceneComponent> RigRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> RigFrame;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> RigLegs;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UBoxComponent> RigInteractBox;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> BoltPanel;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BoltHeads;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BoltShafts;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldPlates;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> WeldSeam;
	/** The seam's groove drawn along WeldSeamSpline (short dark pieces; WeldSeam is the straight fallback) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldSeamPieces;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldBeadMeshes;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UPointLightComponent> WeldLight;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> FuelTank;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> FuelNozzle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> FuelHose;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> GaugeDial;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> GaugeMarks;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<USceneComponent> GaugeNeedlePivot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> GaugeNeedle;

	void BuildRig();
	void ApplyRigArt();
	void PaintRig();

	/** Server: the progress entry of this player for the current part (made if missing); null without a part */
	FRocketAssemblyProgress* ServerEntryFor(APC_PrisonerController* Player);
	/** Server: the step of Entry is done; the next step, or the part is fitted. Entry is invalid afterwards. */
	void ServerFinishStep(APC_PrisonerController* Player, FRocketAssemblyProgress& Entry);
	/** Server: the hold-to-weld / hold-to-pump work of the rig's worker, sampled every tick */
	void ServerTickRig(float DeltaSeconds);
	void ServerBoltPress(APC_PrisonerController* Player, FRocketAssemblyProgress& Entry, const FRYTactileAim& Aim);
	bool CanUseRig(APC_PrisonerController* Player) const;
	bool PlayerHasPart(APC_PrisonerController* Player, FName PartId) const;
	static FString StepHint(ERocketAssemblyStep Kind);

	/** Server: the player at the rig now */
	TWeakObjectPtr<APC_PrisonerController> RigWorker;
	/** Server: the worker's PlayerState from the session's start (the controller may be gone when the session ends) */
	TWeakObjectPtr<APlayerState> RigWorkerPS;
	/** Server: the last time the worker did something at the rig (a press, a bead, fuel going in) */
	double LastRigActivityTime = 0.0;
	/** Server: ends the worker's session at the rig (if he is still at it) and forgets him */
	void ServerEndRigSession(ERYTactileEndReason Reason);
	/** Server: is this a front view of the rig's boards (not from behind or the side)? */
	bool IsFrontView(const FRYTactileAim& Aim) const;

	/** Every machine: draws the rig from the replicated progress and plays the FX when it changes */
	void TickRigVisuals(float DeltaSeconds);
	/** The step the rig shows and how far it is: -1 = done for this part, 0 = current, 1 = later / not in this part */
	int32 RigStepPhase(ERocketAssemblyStep Kind, const TArray<ERocketAssemblyStep>& Steps, int32 StepIndex) const;
	void SetBeadLook(int32 Index, int32 Look, float Heat);
	ERocketAssemblyStep LocalStepKind(const APlayerState* PS) const;
	void LocalShowPropFor(ACH_Prisoner* Prisoner, ERocketAssemblyStep Kind);

	/** The seam follows the spline (it has two points or more and a length) */
	bool HasSeamSpline() const;
	/** Server: where along the seam (cm from its start) a point on the plate is, and how far off the seam line */
	void ProjectOntoSeam(const FVector& WorldPoint, float& OutAlong, float& OutOff) const;
	/** Places the groove pieces along the seam (construction and BeginPlay; the designer may have moved the points) */
	void LayoutWeldSeam();

	// Local drawing state (every machine)
	bool bRigVisInit = false;
	FName VisPart = NAME_None;
	TWeakObjectPtr<APlayerState> VisPlayer;
	bool bVisHas = false;
	int32 VisStep = -1;
	int32 VisBolts = 0;
	int32 VisStrip = 0;
	int32 VisOverflow = 0;
	int32 VisOverheat = 0;
	int32 VisMiss = 0;
	int32 VisBeadsShown = 0;
	float VisNeedleAngle = -120.f;
	float VisBoltSink[RigBolts] = {};
	float VisBoltTurn[RigBolts] = {};
	float VisBoltTurnTarget[RigBolts] = {};
	double VisBeadLitAt[MaxWeldBeads] = {};
	int32 VisBeadLook[MaxWeldBeads] = {};
	bool bVisArc = false;
	bool bVisPumping = false;
	bool bHoseAtRest = true;
	int32 VisBoltGlowIndex = -2;
	float WeldFxTimer = 0.f;
	float WeldSoundTimer = 0.f;
	float PumpSoundTimer = 0.f;
	float SmokeTimer = 0.f;
	FVector HoseBaseLoc = FVector::ZeroVector;

	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BoltPaintMIDs;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BoltGlowMIDs;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BeadGlowMIDs;
	UPROPERTY(Transient) TArray<TObjectPtr<UMaterialInstanceDynamic>> BeadPaintMIDs;

	// Owning client of the worker
	bool bLocalHeld = false;
	ERocketAssemblyStep LocalPropKind = ERocketAssemblyStep::Bolt;
	bool bLocalPropShown = false;

	// G-18, owning client of the worker: what the HUD remembers between frames (cosmetic only). The seam's heat is not
	// replicated, so the HUD follows it from the replicated weld state with the server's own rates (an estimate).
	struct FRigHudMemory
	{
		bool bInit = false;
		/** Whose progress this is (the local worker) and the part's label, looked up once per part */
		TWeakObjectPtr<const APlayerState> Player;
		FName PartId = NAME_None;
		FText PartLabel;
		double LastTime = 0.0;
		float WeldHeat = 0.f;
		int32 Step = -1;
		int32 Bolts = 0;
		int32 Beads = 0;
		int32 Strips = 0;
		int32 Overflows = 0;
		int32 Overheats = 0;
		int32 Misses = 0;
		double StepTime = -100.0;
		double BoltTime = -100.0;
		double StripTime = -100.0;
		double OverflowTime = -100.0;
		double OverheatTime = -100.0;
		double MissTime = -100.0;
	};
	mutable FRigHudMemory HudMemory;
};
