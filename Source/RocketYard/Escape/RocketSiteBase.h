#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "Escape/RocketFlight.h"
#include "Escape/RocketHush.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "RocketSiteBase.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class APlayerState;
class ARocketChair;
class ARocketLaunchButton;
class ARocketPrelaunchFX;
class ARocketRigHelper;
class ARocketTaskView;
class UBoxComponent;
class UDataTable;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class USpotLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
namespace RYRocket { class FLogic; }
struct FRocketPartRow;
struct FRYSavedChair;

/** G-24: the latest bit of work at the rig, for the others near it: what it was (RYRocket::EWork) and a count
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

/** G-160: the task at hand as far as it is (RYRocket::FLogic::Keep), so that the next one goes on where the last one stopped and the
 *  others see how far it is. Empty: nothing is begun */
USTRUCT()
struct FRocketKeptWork
{
	GENERATED_BODY()

	/** PartsBuilt when it was made: it belongs to the next part */
	UPROPERTY() uint8 Part = 0;
	UPROPERTY() TArray<uint8> Data;
};

/** G-120: the worker's hand at the rig and what the picture adds to the rules. Only on his own machine, never replicated */
struct FRocketRigHand
{
	FVector2D At = FVector2D::ZeroVector; // on the board: cm to the right and up from its middle
	FRYSpring Needle;
	static constexpr int32 NumBeads = 26; // on the seam
	float Heat[NumBeads] = {};            // their glow
	int32 Gaps = 0;                       // G-160: places on the seam that are still open behind the torch
	float Pump = 0.f;                     // 0 up .. 1 down
	float Spanner = -130.f;
	FVector ToolAt = FVector::ZeroVector;
	bool bToolOut = false;
	float SparkTimer = 0.f;
	float ArcTimer = 0.f;
	FString Note;
	ERYTactileHudTone NoteTone = ERYTactileHudTone::Neutral;
	float NoteSeconds = 0.f;
};

/**
 * G-53: the scrap rocket on its pad, the console with the assembly rig in front of it, the chairs and the launch.
 * - From the first day a skeleton stands here: frame, floor, ladder. Twelve parts of DT_RocketParts go on in a fixed order;
 *   each is bought from the smuggler (the team's RocketPartsOwned) and fitted by one task by hand at the rig (G-120:
 *   4 stages x 3 tasks, one player at a time). A task that is done puts its part on the rocket at once.
 * - [E] at the console or the rig with the next part at hand begins that work, without it the rocket panel.
 * - The room in the rocket is real: up the ladder, through the door. Up to eight chairs (ARocketChair) are carried in and tied
 *   down there; nothing is teleported.
 * - G-160: a second player can hold the lever beside the rig (ARocketRigHelper). The work is loud; too loud and a guard listens behind the
 *   hidden door (RocketHush.h).
 * - With all parts on: the red button at the helm asks, counts down, the door shuts and whoever sits in a chair flies.
 * Everything that flies hangs on RocketRoot; every machine moves it by itself, from the server's time of the ignition (G-173, RocketFlight.h).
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

	static constexpr int32 PartCount = 12;
	/** One task fits one part */
	static constexpr int32 TasksPerStage = 3;
	/** The places on the rocket's floor, and the most chairs a team can own */
	static constexpr int32 MaxSeats = 8;

	/** Parts fitted so far, 0..PartCount: always the first ones of the list */
	UPROPERTY(ReplicatedUsing = OnRep_PartsBuilt, BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 PartsBuilt = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsFinished() const { return PartsBuilt >= PartCount; }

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

	/** Server: fits the next part and takes it from the team's parts. False if the team does not have it */
	bool BuildNextPart(APC_PrisonerController* Player);

	// ---- G-24 / G-120: the assembly by hand at the rig (RocketAssemblyRules) ----
	// The server runs the same rules as the player's machine and only believes its own copy. A task done is a part fitted:
	// whoever comes next goes on after it. Mistakes only cost time, this game cannot be lost.

	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const override;
	virtual void HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override { return 0.7f; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;
	virtual void TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	/** From TactileAnchor: covers everywhere [E] reaches the console or the rig from */
	virtual float TactileRange() const override { return 480.f; }
	virtual FVector TactileAnchor() const override;

	// ---- G-160: two at the rig, and the noise they make (RocketCrew.cpp)

	/** Every machine: somebody works at the rig */
	bool IsRigWorkedAt() const { return WorkerAtRig != nullptr; }
	/** Every machine: a guard is behind the door, nobody may make a noise */
	bool IsHushed() const { return FRYHushLogic::IsHush(Hush.Phase); }
	/** Server: something was Loud loud in the silo (0..100 of DT_RocketCrew NoiseFull) */
	void ServerNoise(float Loud);
	/** So near to the rocket's pad that the guard would hear him */
	bool IsInSilo(const AActor* Actor) const;
	const ARocketRigHelper* GetRigHelper() const { return RigHelper; }

	/** The stage worked at now, 0..3 */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetWorkStage() const { return FMath::Min(PartsBuilt / TasksPerStage, PartCount / TasksPerStage - 1); }

	/** Tasks done in that stage; all of them once the rocket is finished */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetStageTasksDone() const { return IsFinished() ? TasksPerStage : PartsBuilt % TasksPerStage; }

	/** How many of the stage's next parts, in a row, Player can fit now */
	int32 CountPartsAtHand(const APC_PrisonerController* Player) const;

	/** Rig placement next to the console (actor space) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	FVector RigOffset = FVector(20.f, -175.f, 0.f);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig")
	float RigYaw = 25.f;

	// ---- effects of the rig: all optional, code FX when they are empty ----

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

	// ---- the chairs ----

	/** Server: a chair for the team, beside the rocket. False if it has all eight */
	bool ServerAddChair();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 CountChairs(bool bOnlyTied) const;

	/** Place Slot (0..7) on the rocket's floor, relative to RocketRoot */
	static FTransform GetChairSlot(int32 Slot);

	/** The free place nearest to Near (world), INDEX_NONE if all are taken */
	int32 FindFreeSlot(const FVector& Near) const;

	/** Where a loose chair can stand beside the rocket (world) */
	FTransform FindDeliverySpot(const AActor* Ignored) const;

	/** Everything of the rocket that flies */
	USceneComponent* GetRocketRoot() const { return RocketRoot; }
	/** What stays: where the rocket stood */
	USceneComponent* GetPadRoot() const { return PadRoot; }

	/** G-173: seconds since the motors were lit, as this machine shows it; below 0 before that */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetFlightSeconds() const { return static_cast<float>(FlightSeconds); }
	/** How high it is above its pad (cm), as this machine shows it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	float GetFlightHeight() const { return static_cast<float>(Flight.Height); }
	/** It is out of sight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsFlightOver() const { return FlightSeconds >= FRocketFlightRow::Get().Total(); }
	const FRYFlightState& GetFlight() const { return Flight; }

	/** On the rocket's floor or in the air right above it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsInRocket(const AActor* Actor) const;

	/** Server: sits the player in this tied-down chair and counts him as a passenger */
	bool BoardRocket(APC_PrisonerController* Player, ARocketChair* Chair);

	/** Server: "yes" from the launch question. The player must be in the rocket at its helm, the rocket finished
	 *  and no countdown running; someone must sit in a chair. Starts the short countdown to lift-off */
	bool ConfirmLaunch(APC_PrisonerController* Player);

	/** Server: starts the countdown to lift-off (tests and ConfirmLaunch); false if it runs already or the rocket is not ready */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool StartLaunchCountdown(float Seconds);

	/** Server: the passenger stands up from his chair and is no longer counted as boarded */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	bool LeaveRocketSeat(APC_PrisonerController* Player);

	/** Server: [E] on the red button at the helm */
	void UseLaunchButton(APC_PrisonerController* Player);

	/** Server: true if Player used a chair or the button less than UseInterval ago; else notes the time */
	bool WasUsedJustNow(const APC_PrisonerController* Player);

	/** G-14: seconds between "yes" on the console and lift-off */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float LaunchConfirmDelay = 5.f;

	/** How far (cm) from the button and the chairs the server still takes an [E] */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float UseDistance = 320.f;

	/** Seconds between two of them by one player */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float UseInterval = 0.4f;

	/** A chair carried farther than this (cm) from the rocket goes back beside it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Escape")
	float ChairLeash = 2200.f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Escape")
	void ExecuteRocketLaunch();


	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	/** The part the next task needs; NAME_None once the rocket is complete */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	FName GetNextPartId() const { return GetPartAt(PartsBuilt + 1); }

	/** F5-04: the part is bought (in the team's rocket parts) or already on the rocket */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsPartOwnedOrInstalled(FName PartId) const;

	/** F5-04: the team has the part waiting to be fitted */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool HasPartReady(FName PartId) const;

	/** F6-02: server; the rocket and the chairs as the save left them */
	void ApplyLoadedRocket(int32 InPartsBuilt, const TArray<FRYSavedChair>& InChairs);
	TArray<FRYSavedChair> SaveChairs() const;
	/** G-175: the work kept at the rig (KeptWork), and TaskLook; after ApplyLoadedRocket */
	void SaveWork(TArray<uint8>& OutWork, int32& OutLook) const;
	void ApplyLoadedWork(const TArray<uint8>& InWork, int32 InLook);

	/** G-16 server (admin panel): the rocket is finished at once, with a chair for everyone tied down.
	 *  False if the rocket is already finished or has launched */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Admin")
	bool AdminCompleteRocket();

	// ---- DT_RocketParts; the numbers run from 1 to PartCount ----

	/** The row of a part; null if it is not a rocket part */
	static const FRocketPartRow* FindPart(FName PartId);
	/** 0 if it is not a rocket part */
	static int32 GetPartNumber(FName PartId);
	static FName GetPartAt(int32 Number);
	static FString GetPartLabel(FName PartId);
	/** The table's price, and what this team pays for it (G-172: by its size) */
	static int32 GetPartCost(FName PartId);
	static int32 GetPartPrice(const UObject* WorldContextObject, FName PartId);
	/** G-173: how the part of this number is fitted (RYRocket::ETask): column Task, without it bolts, seam and gauge in turn */
	static int32 GetPartTask(int32 Number);

	/** G-173, every machine: lamps, steam and hissing valves before the rocket goes. Off: the steam ends; the lamps go out unless it has left.
	 *  Cheap to call again and again with the same value */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void SwitchPrelaunch(bool bOn);

	/** G-173, pictures without a game (Tools/UE5/view_rocket_g53.py): the rig as its worker sees it, after a good hand has done this task for
	 *  so many seconds. Returns where the view stands on a screen of this shape (width / height) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	FTransform Debug_PoseTask(FName Task, int32 Stage, float Seconds, float ScreenAspect);

protected:
	UFUNCTION()
	void OnRep_PartsBuilt(int32 OldValue);

	/** Every machine: shows the parts that are on, with their collision */
	void ShowParts();
	/** Server: PartsBuilt and everything that follows from it, here and in the island state */
	void SetPartsBuilt(int32 Count);

	void ShowMatchResults();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ConsoleMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> ConsoleLight;

	// ---- the rocket (the models stand in its own coordinates: z 0 = top of the pad, the door looks along +Y)

	/** What flies */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<USceneComponent> RocketRoot;
	/** What stays: the same place, but it never moves */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<USceneComponent> PadRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> PadMesh;
	/** Frame and floor, there from the first day */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> SkeletonMeshes;
	/** Part 1..12 at index 0..11 */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> PartMeshes;
	/** G-173: the small things on each part (pumps, pipes, rivets, the cabin's instruments), index like PartMeshes, no collision */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> PartDetails;
	/** Comes with part 6; shuts for the launch */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> DoorLeaf;
	/** Come with part 11: the helm's lamps and screen, a bulb for the room */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> HelmGlow;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UPointLightComponent> CabinLight;
	/** Comes with part 12, stays on the pad */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TObjectPtr<UStaticMeshComponent> Igniter;
	/** The ladder to walk up: a steep plank the prisoner's movement knows by its tag, and the step over the sill */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UBoxComponent>> LadderBoxes;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> WorkLamps;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<USpotLightComponent>> WorkLights;
	/** Bought parts that wait to be fitted: one crate each, as many as fit */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rocket") TArray<TObjectPtr<UStaticMeshComponent>> PartCrates;

	void BuildRocket();
	void UpdateDoor(float DeltaSeconds);
	void UpdateCrates();
	float DoorYaw = 0.f;
	float NextCrateCheck = 0.f;

	// ---- G-173: the flight

	/** The server's clock (AGameStateBase::GetServerWorldTimeSeconds) when the motors were lit; below 0: not yet */
	UPROPERTY(Replicated)
	double LaunchedAt = -1.0;
	/** This machine's own: it runs on smoothly and is drawn towards the server's */
	double FlightSeconds = -1.0;
	FRYFlightState Flight;
	bool bRocketGone = false;
	void TickFlight(float DeltaSeconds);
	void BeginFlight();
	/** DT_RocketFlight stays loaded while there is a site */
	UPROPERTY(Transient)
	TObjectPtr<const UObject> FlightTable;
	/** Server: who has seen the end screen */
	TSet<TWeakObjectPtr<const APC_PrisonerController>> ToldResults;

	/** The [E] spot of the red button; every machine has its own */
	UPROPERTY(Transient)
	TObjectPtr<ARocketLaunchButton> LaunchButton;

	FVector GetOutsideSpot() const;

	/** Server: spawns a chair; Slot -1 = loose, beside the rocket */
	ARocketChair* SpawnChair(int32 Look, int32 Slot);

	/** Server: when each player last used a chair or the button */
	TMap<TWeakObjectPtr<const APlayerState>, double> LastUse;

	FTimerHandle ResultTimerHandle;

	// ---- the rig next to the console: a prop that shows the team's tasks done
	// The map keeps the parts of the rig of before under their names (RigFrame, WeldPlates, GaugeMarks, GaugeNeedle, BoltHeads ..):
	// a property with one of those names is loaded as null

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<USceneComponent> RigRoot;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> RigBench;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UBoxComponent> RigInteractBox;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BoltSeats;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> RigBolts;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> SeamPlates;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> WeldBeads;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> BandMarks;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> DialNeedle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> PumpHandle;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> WorkSpanner;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> WorkTorch;

	/** Only while this machine's player works here */
	FRocketRigHand RigHand;
	bool bWorksHere = false;

	void BuildRig();
	void PlaceRig();
	/** Every machine: the boards as the tasks done leave them (the worker sees his own copy of the work instead) */
	void UpdateRig();
	/** The bolts, the seam and the gauge as these rules have them */
	void DrawRig(const RYRocket::FLogic& Work);
	void ShowBeadHeat(int32 Index, float Heat, bool bGap = false);

	/** The worker's clanks, sparks and hisses for the others; the server sends at most about 4 a second */
	UPROPERTY(ReplicatedUsing = OnRep_WorkPulse)
	FRocketWorkPulse WorkPulse;
	UFUNCTION()
	void OnRep_WorkPulse();
	/** This machine's player is near the rig and not the one who works at it */
	bool ShowsWorkHere() const;

	// ---- server: the player at the rig

	bool PlayerHasPart(const APC_PrisonerController* Player, FName PartId) const;
	bool CanUseRig(const APC_PrisonerController* Player) const;
	/** Player begins to work */
	void ServerBeginWork(APC_PrisonerController* Player);
	/** Frees the rig if the worker is gone, ends his session if the rocket went on without him */
	void ServerCheckWorker();
	/** Ends the worker's session (if any) */
	void ServerEndRigSession(ERYTactileEndReason Reason);
	void SetRigWorker(APC_PrisonerController* Player);

	TWeakObjectPtr<APC_PrisonerController> RigWorker;
	/** PartsBuilt as the worker brings it up */
	int32 WorkBuilt = 0;
	double LastPulseTime = -100.0;

	// ---- G-160 (RocketCrew.cpp)

	/** The lever; the server spawns it */
	UPROPERTY(Transient, Replicated)
	TObjectPtr<ARocketRigHelper> RigHelper;

	UPROPERTY(Transient, Replicated)
	TObjectPtr<ACH_Prisoner> WorkerAtRig;

	UPROPERTY(Transient, ReplicatedUsing = OnRep_KeptWork)
	FRocketKeptWork KeptWork;
	UFUNCTION()
	void OnRep_KeptWork();

	UPROPERTY(Transient, ReplicatedUsing = OnRep_Hush)
	FRocketHushState Hush;
	UFUNCTION()
	void OnRep_Hush(const FRocketHushState& Old);

	double ServerNow() const;
	/** What RYRocket::FLogic starts with: the stage, the tasks done, the lever's worth and what is kept */
	void WorkParams(int32 Last, TArray<float>& Out) const;

	// server
	void SpawnRigHelper();
	/** Notes how far the worker is; bLast: he leaves, or is gone already */
	void ServerKeepWork(bool bLast);
	void ServerForgetWork();
	void ServerTickHush(float DeltaSeconds);
	/** The one who makes a noise right now, or null */
	ACH_Prisoner* FindLoudest(const TArray<ACH_Prisoner*>& InSilo, const FRocketCrewRow& Set) const;
	void PublishHush();
	/** The server's own copy of the work, taken when the session makes it; it stays until the work is noted down */
	mutable TSharedPtr<RYRocket::FLogic> ServerWork;
	mutable bool bTakeNextGame = false;
	/** By this machine's clock (FPlatformTime), like the steps of the work: when it began and when the listening did */
	double WorkStart = 0.0;
	double ListenStart = 0.0;
	double LastKept = -100.0;
	double SetbackDue = 0.0;
	FRYHushLogic HushLogic;

	// every machine: the cans that hang from the rig and tell how loud it is
	void BuildCans();
	void UpdateCans(float DeltaSeconds);
	void UpdateHushView(float DeltaSeconds);
	/** The others see the bolts turn on between two words from the server */
	void TurnShownBolts(float DeltaSeconds);
	void DrawBolt(int32 Index, int32 Stage, double Rot, double Share);

	static constexpr int32 NumCans = 5;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TObjectPtr<UStaticMeshComponent> CanLine;
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Rig") TArray<TObjectPtr<UStaticMeshComponent>> NoiseCans;
	FRYSpring CanSwing[NumCans];
	FRYSpring CanSway[NumCans];
	FRYSoundThrottle CanSound;
	float CanTimer = 0.f;
	bool bCansStill = true;

	/** G-173: how this rocket's boards are laid out (RYRocket::PaLook): the server throws it once, all see the same rivets and cables */
	UPROPERTY(Transient, ReplicatedUsing = OnRep_TaskLook)
	uint8 TaskLook = 0;
	/** G-175, server: it came with the save */
	bool bLookLoaded = false;
	UFUNCTION()
	void OnRep_TaskLook();
	/** What lies on the middle board, and the show before the launch: each machine has its own */
	UPROPERTY(Transient)
	TObjectPtr<ARocketTaskView> TaskView;
	UPROPERTY(Transient)
	TObjectPtr<ARocketPrelaunchFX> PrelaunchFX;
	void MakeTaskView();

	TSharedPtr<RYRocket::FLogic> ShownWork;
	/** How far the bolts are turned in on the picture (radians); the stage -1: they are there at once */
	double ShownTurn[4] = {};
	int32 ShownStage = -1;
	bool bBoltsTurn = false;

	UPROPERTY(Transient)
	TObjectPtr<ARocketHushShow> HushShow;
	/** DT_RocketCrew stays loaded while there is a site (FRocketCrewRow::Get) */
	UPROPERTY(Transient)
	TObjectPtr<const UObject> CrewTable;
	float DimTimer = 0.f;
};
