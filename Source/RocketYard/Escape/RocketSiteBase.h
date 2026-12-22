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
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** G-24: the latest bit of work on the 2D screen, for the others near the rig: what it was (RYRocket::EWork) and a count
 *  that goes up with each one */
USTRUCT()
struct FRocketWorkPulse
{
	GENERATED_BODY()

	UPROPERTY()
	uint8 Kind = 0;

	UPROPERTY()
	uint8 Count = 0;
};

/**
 * The rocket on its pad: the console with the assembly rig, the five parts of DT_RocketParts, the cabin and the launch.
 * - [E] at the console or the rig with the part ready opens the 2D assembly screen (G-24: 4 stages x 3 tasks, one player
 *   at a time). The server keeps the tasks done for the whole team and builds the part in after the third. The last stage
 *   builds in the last two parts together.
 * - [E] without the part, or with the rocket finished: the rocket panel (what is missing, extra seats).
 * - The others see the tasks done on the rig, with the sparks and sounds of the work.
 * - Finished: the cabin door, the seats and the launch (G-14).
 */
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

	/** Server: builds in the next part (PartId must be it) and uses it up, from the team's parts or Player's stash */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool CompleteAssemblyStep(APC_PrisonerController* Player, FName PartId);

	// ---- G-24: the assembly on the 2D task screen ----
	// The server runs the same rules as the player's screen and only believes its own copy. A task done counts for the
	// team: whoever comes next goes on after it. Mistakes only cost time, this game cannot be lost.

	virtual ERYTask TaskGame() const override { return ERYTask::Rocket; }
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	/** From TactileAnchor: covers everywhere [E] reaches the console or the rig from */
	virtual float TactileRange() const override { return 480.f; }
	virtual FVector TactileAnchor() const override;

	static constexpr int32 TasksPerStage = 3;

	/** Tasks of this screen stage the team has done, 0..TasksPerStage; back to 0 when the stage's parts are built in */
	UPROPERTY(ReplicatedUsing = OnRep_StageTasksDone, BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 StageTasksDone = 0;

	/** The stage the screen plays now, 0..3 */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetScreenStage() const { return FMath::Min(static_cast<int32>(CurrentStage), 3); }

	/** The parts this screen stage builds in: the next one, in the last stage all that are left; empty once the rocket is complete */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	TArray<FName> GetStageParts() const;

	/** Those of them neither the team nor Player's own stash has */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	TArray<FName> GetMissingParts(const APC_PrisonerController* Player) const;

	/** "Motor & Iticiler + Navigasyon Cipi & Atesleme": the labels without their numbers */
	static FString GetPartNames(const TArray<FName>& Parts);

	/** Rig placement next to the console (actor space) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	FVector RigOffset = FVector(20.f, -175.f, 0.f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	float RigYaw = 25.f;

	// ---- art slots of the rig: all optional; engine shapes and code FX when they are empty ----

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> RigFrameMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> BoltPanelMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> BoltHeadMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> WeldPlateMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> WeldBeadMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> FuelTankMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> GaugeDialMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UStaticMesh> GaugeNeedleMesh;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> BoltStripFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> WeldSparksFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> WeldSmokeFX;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<UNiagaraSystem> FuelSteamFX;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> RatchetSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> BoltStripSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> MissClankSound;
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> WeldArcSound;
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
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	/** The part the next assembly step needs; NAME_None once the rocket is complete (F5-04: from DT_RocketParts) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FName GetNextPartId() const;
	static FString GetPartLabel(FName PartId);

	/** F5-04: the part is bought (in the team's rocket parts) or already built into the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOwnedOrInstalled(FName PartId) const;

	/** F5-04: the team has the part waiting to be installed */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPartReady(FName PartId) const;

	/** F6-02: server; the rocket as the save left it, with the tasks done in its stage (G-24) */
	void ApplyLoadedStage(ERocketStage Stage, int32 SeatCapacity, int32 TasksDone);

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

	/** The stage's parts for CachedPartStage (the DataTable is scanned only when the stage changes) */
	void RefreshPartCache() const;
	mutable bool bPartCacheValid = false;
	mutable ERocketStage CachedPartStage = ERocketStage::Stage0_Empty;
	mutable TArray<FName> CachedParts;

	// ---- the rig next to the console: a prop that shows the team's tasks done

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<USceneComponent> RigRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> RigFrame;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> RigLegs;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UBoxComponent> RigInteractBox;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> BoltPanel;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BoltHeads;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BoltShafts;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldPlates;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> WeldSeam;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldBeadMeshes;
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
	/** Every machine: bolts in after the first task, the seam welded after the second, the gauge counts all three */
	void UpdateRig();

	/** The worker's clanks, sparks and hisses for the others; the server sends at most about 4 a second */
	UPROPERTY(ReplicatedUsing = OnRep_WorkPulse)
	FRocketWorkPulse WorkPulse;
	UFUNCTION()
	void OnRep_WorkPulse();
	UFUNCTION()
	void OnRep_StageTasksDone(int32 OldValue);
	/** This machine's player is near the rig and not the one at its screen */
	bool ShowsWorkHere() const;

	// ---- server: the player at the screen

	bool PlayerHasPart(const APC_PrisonerController* Player, FName PartId) const;
	bool CanUseRig(const APC_PrisonerController* Player) const;
	/** Opens the screen for Player, or builds the parts in at once if the stage's work is already done */
	void ServerBeginWork(APC_PrisonerController* Player);
	/** The stage's work is done: builds its parts in one after the other and tells Player. False if one is missing
	 *  (the tasks stay done) */
	bool ServerBuildInStage(APC_PrisonerController* Player, FString& OutReward);
	void SetStageTasksDone(int32 Count);
	/** Frees the rig if the worker is gone, ends his session if the stage is no longer the one he works on */
	void ServerCheckWorker();
	/** Ends the worker's session (if any) without building anything in */
	void ServerEndRigSession(ERYTactileEndReason Reason);

	TWeakObjectPtr<APC_PrisonerController> RigWorker;
	/** CurrentStage when the worker began */
	ERocketStage WorkStage = ERocketStage::Stage0_Empty;
	double LastPulseTime = -100.0;
};
