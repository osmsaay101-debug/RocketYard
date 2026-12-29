#pragma once

#include "CoreMinimal.h"
#include "Activities/ArmWrestleRules.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
#include "Tactile/RYTactileFX.h"
#include "ArmWrestleTable.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class UTextRenderComponent;
class UMaterialInterface;
class UMaterialInstanceDynamic;
class USkeletalMeshComponent;
class USoundBase;
class APlayerState;
class APawn;
class UCameraComponent;
class UPoseableMeshComponent;
class AAI_GuardPatrol;
class USkeletalMesh;

UENUM()
enum class EArmWrestleState : uint8
{
	Idle,
	Waiting,  // One side is taken, the stake is on the table; waits for an opponent on the other side
	Fight,
	Over,     // G-17: the hands are pinned, the result shows; G-153: then both may ask for another round
};

class AArmWrestleTable;

/** G-19: the table's cosmetic tick (arms, leaning bodies, moments), late in the frame after the characters have moved
 *  and animated; the gameplay tick stays in its own (default) group. Registered only on machines that draw. */
USTRUCT()
struct FArmWrestleVisualTick : public FTickFunction
{
	GENERATED_BODY()

	AArmWrestleTable* Table = nullptr;

	virtual void ExecuteTick(float DeltaTime, ELevelTick TickType, ENamedThreads::Type CurrentThread, const FGraphEventRef& MyCompletionGraphEvent) override;
	virtual FString DiagnosticMessage() override { return TEXT("FArmWrestleVisualTick"); }
};

template <>
struct TStructOpsTypeTraits<FArmWrestleVisualTick> : public TStructOpsTypeTraitsBase2<FArmWrestleVisualTick>
{
	enum { WithCopy = false };
};

/**
 * G-17 / G-20: an arm wrestling table in the dorm yard. Two players only, face to face: a sit-down table with a stool
 * on each side (A at -X, B at +X, a blue / orange cushion marks the side). [E] takes the nearest free side: the server
 * sits the pawn on the side's stool facing the other side (the character's replicated seat: everyone sees the sitting
 * pose) and the tactile session runs. The first player waits until someone takes the other side; then both stakes are
 * in and the winner takes both. G-153: both stay seated for a few seconds and may wrestle again for the same stake.
 * When the side is freed the player stands up behind the stool.
 */
UCLASS()
class ROCKETYARD_API AArmWrestleTable : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	AArmWrestleTable();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::ArmWrestle; }
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Ride; } // G-293: he sits down there
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

	EArmWrestleState GetState() const { return State; }
	float GetSecondsLeft() const { return SecondsLeft; }

	/** -1 = the given prisoner is pinned, +1 = the opponent is */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	float GetBalanceFor(const ACH_Prisoner* Prisoner) const;

	/** F5-09: the given prisoner's grip, 0..1 (1 when not at the table) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	float GetGripFor(const ACH_Prisoner* Prisoner) const;

	/** F5-09: the given prisoner's arm has cramped up (presses do nothing for a moment) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsCrampedFor(const ACH_Prisoner* Prisoner) const;

	/** G-17: 0 = side A, 1 = side B, -1 = not at the table (replicated, every machine) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	int32 GetSideOf(const ACH_Prisoner* Prisoner) const;

	/** G-17: who stands on side 0 (A) / 1 (B); null if free (or not relevant on this machine) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	ACH_Prisoner* GetSidePrisoner(int32 Side) const;

	/** G-20: where the side's player stands up when the side is freed (behind the stool, on the ground), world space */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	FVector GetSideStandLocation(int32 Side) const;

	/** G-20: the side's seat (the seated body's capsule bottom sits on it, facing the opponent); null if none */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	USceneComponent* GetSideSeat(int32 Side) const;

	/** G-20: the side's stool centre on the ground, world space */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	FVector GetSideStoolLocation(int32 Side) const;

	/** G-17: the yaw a player on Side faces (towards the other side) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	float GetSideFacingYaw(int32 Side) const;

	/** G-17: one side is taken and waits for an opponent (replicated) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsWaitingForOpponent() const { return State == EArmWrestleState::Waiting; }

	/** G-17: a match is being wrestled (replicated) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsFightOn() const { return State == EArmWrestleState::Fight; }

	/** G-153: the hands are locked and it counts 3, 2, 1: nothing pressed counts yet (replicated) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsCounting() const { return State == EArmWrestleState::Fight && SecondsLeft > MatchNumbers.FightSeconds; }

	/** G-17: nobody at the table (replicated) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsTableFree() const { return State == EArmWrestleState::Idle; }

	/** G-17: -1 draw, 0 / 1 the winning side of the last match (shown while Over) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	int32 GetLastWinnerSide() const { return LastWinner; }

	/** G-153: every number of the match (ArmWrestleRules.h) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	FRYArmWrestleNumbers MatchNumbers;

	static constexpr int32 Stake = 50;

	/** Server, for the save: the stake of his that lies on a table now. A match that is not over when the game is closed costs nothing */
	static int32 StakeHeldFor(const ACH_Prisoner* Prisoner);

	// ---- G-15: the arms on the table ----
	// [E] takes a side with your hand in the other's. LMB pushes: fast pressing is a surge, strong for a moment, then the
	// arm is spent. Hold RMB to brace: you stop pushing and spend grip, but a push against you hardly lands. Brace through
	// the opponent's surge and press right after it ends for a counter-move. The rules: FRYArmWrestleMatch.
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual bool TactileDarkensLamp() const override { return true; }
	virtual FText TactileHint() const override;
	virtual ERYStationScreen TactileScreen() const override { return ERYStationScreen::Money; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** G-32: how high the clasped hands sit above the table top, cm (where SK_ArmW_Clasp was modelled) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float ClaspHeight = 29.5f;

	/** G-32: how far the arms turn down at a pin, degrees: the knuckles lie on the table */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float PinDegrees = 90.f;

	// ---- G-32: the prisoner's own arms, cut from the character (Tools/Blender/build_arm_wrestle_arms_g32.py). Bones Arm,
	// ForeArm, Hand; the rest pose is side A of an even match with the table's origin as the mesh's origin, so side B is
	// the same mesh turned by 180 degrees

	/** The right arm with the hand in the other's hand */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Arms")
	TObjectPtr<USkeletalMesh> ClaspArmMesh;

	/** The right arm with the open hand, waiting for an opponent */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Arms")
	TObjectPtr<USkeletalMesh> OpenArmMesh;

	/** The left arm, the fist round the grip peg */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Arms")
	TObjectPtr<USkeletalMesh> GripArmMesh;

	/** G-32 (scene pictures in the editor): shows the arms of both sides at this tilt, or only side A's waiting arm */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Arms")
	void PreviewArms(float Tilt, bool bWaitingOnly, FVector RightShoulderA, FVector LeftShoulderA);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> StrainSound;

	/** The winner slams the loser's hand on the table (G-19 default: a hard slap) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SlamSound;

	// ---- G-19: feel (every slot may be empty: a procedural sound plays instead) ----

	/** The body thud under the slam */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SlamThudSound;

	/** Each push of the local player: a creak of the table, pitch rising with the streak */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> PressSound;

	/** "3", "2", "1" when the hands lock */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> CountdownSound;

	/** The hands clap together at the start */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> LockSound;

	/** The "go" thump after the count */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> GoSound;

	/** A counter-move cracks through */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> CounterSound;

	/** A cramped arm: the gasp */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> CrampSound;

	/** The yard celebrates a pin (heard around the platform) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> WinSound;

	/** How far the contestants' bodies lean into the table during a match (degrees, cosmetic) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Feel")
	float LeanForwardDegrees = 2.5f;

	/** How far both bodies lean with the arms towards the pinning side (degrees at a full tilt; G-20: seated, from the hips) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Feel")
	float LeanSideDegrees = 7.f;

	/** G-19 (tests): the lean drawn on this machine for the side's body, degrees from upright (0 = untouched) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	float GetLocalLeanDegrees(int32 Side) const { return Side >= 0 && Side < 2 ? LocalLeanDegrees[Side] : 0.f; }

	/** G-19 (tests): this machine has changed the side's body mesh (lean / hidden arm) and will restore it */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsBodyPosed(int32 Side) const { return Side >= 0 && Side < 2 && LeanPawn[Side].IsValid(); }

	/** G-19 (tests): the countdown text shown on this machine right now (empty when none) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	FString GetLocalCountdown() const;

	// ---- G-20 / G-32: a wooden cable drum lying on its side face as the table, and two small drums as stools

	/** The table top's height above the ground (the actor's origin), cm: a sit-down table */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float TableHeight = 58.f;

	/** The cushion top of each stool above the ground, cm: where the sitting pose (Sit_ArmWrestle, feet on the ground) rests
	 *  its thighs: a low stool */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float SeatHeight = 32.f;

	/** How far from the table's centre each stool stands, cm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float StoolDistance = 68.f;

	/** The sitting pose's hips sit this far behind the body's origin: the seat is this much nearer the table than the
	 *  stool's centre so the hips land on the cushion */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float SeatHipsBack = 18.f;

	/** Where a player gets up to when the side is freed: this far from the table's centre (behind the stool), cm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float StandUpDistance = 125.f;

	/** The first-person eye of a seated player above the ground, cm, and forward of the body's origin (a little above
	 *  the sitting head: the view looks down past the clasp onto the table) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float SeatedEyeHeight = 118.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float SeatedEyeForward = -12.f;

	/** Where a player at the table looks: degrees below the horizon */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	float SideViewPitch = -34.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TObjectPtr<UStaticMesh> SpoolMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TObjectPtr<UStaticMesh> StoolMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TObjectPtr<UStaticMesh> ElbowPadMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TObjectPtr<UStaticMesh> GripPegMesh;

	/** The bet of a side: lies on the table while the side is taken */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TObjectPtr<UStaticMesh> StakeMesh;

	/** Side A (blue) and side B (orange): the stool and the elbow pad */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TArray<TObjectPtr<UMaterialInterface>> StoolMaterials;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Table")
	TArray<TObjectPtr<UMaterialInterface>> PadMaterials;

	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsBracing(const ACH_Prisoner* Prisoner) const;

	/** G-17: the given prisoner is pushing hard right now (a surge the opponent can brace against) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsSurging(const ACH_Prisoner* Prisoner) const;

	/** The hands' tilt drawn on this machine, degrees (+ = side A winning) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float LocalArmTilt = 0.f;

	/** Counter-moves seen on this machine (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalCountersSeen = 0;

	/** G-19 (tests): slams (a pinned hand hitting the table) shown on this machine */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalSlamsSeen = 0;

	/** G-19 (tests): presses the local player felt (camera kick + creak) on this machine */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalPressesFelt = 0;

	/** G-19 (tests): cramps shown on this machine */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalCrampsSeen = 0;

	/** G-19 (tests): first-person meshes put away for the local player at this table */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalStowedViewMeshes = 0;

protected:
	/** Server: the side's player has the stake in his pocket */
	bool CanPay(int32 Idx) const;
	/** Server: both sides are taken: takes both stakes (each checked) and starts; false if a side could not pay */
	bool TryStartFight();
	void StartFight();
	/** Server: what everybody sees of the match */
	void CopyMatch();
	/** Server: once a match, when the guard really stands there and watches: the prisoners around hear that his back is turned */
	void TellGuardWatches();
	/** 0, 1, 2: "3", "2", "1"; 3: "push!" (shown for a moment); INDEX_NONE: neither. From the replicated clock */
	int32 CountStep() const;
	/** Server: pays out and shows the result (Over); a forfeit (got up / walked off / left) clears the table at once */
	void Finish(int32 WinnerIdx, bool bForfeit = false);
	void ClearTable();
	bool IsStillSitting(int32 Idx) const;
	/** Server: the side's player is still there, in range, awake, connected and in the session at this table */
	bool IsSideReady(int32 Idx) const;
	/** Server: the free side nearest to Prisoner (by the server's own positions); INDEX_NONE if both are taken */
	int32 PickSide(const ACH_Prisoner* Prisoner) const;
	/** Server: sits Prisoner on Side's stool facing the opponent (pawn and view); false if someone stands there */
	bool PlaceAtSide(ACH_Prisoner* Prisoner, int32 Side) const;
	/** Server: Prisoner gets up from this table's stool (if he sits on it) and stands behind it, clear of the table */
	void StandUpFromSide(ACH_Prisoner* Prisoner, int32 Side) const;
	/** Prisoner sits on this table's stool of Side (replicated seat state: true on every machine) */
	bool IsSeatedAt(const ACH_Prisoner* Prisoner, int32 Side) const;
	/** Server: the side's player left (got up, walked off, tased, unpossessed, logged out): forfeit in a match,
	 *  otherwise only the side is freed (no stake is taken before the match starts). Why: what he is told, may be null */
	void LeaveSide(int32 Idx, const TCHAR* Why);
	/** Server: frees the side's slot (unbinds, ends its session) without any money */
	void ReleaseSide(int32 Idx);
	/** Server: pays Amount to the side's player: the live pawn's stash; if the pawn is gone (unpossess, respawn,
	 *  logout) the player's record on the player state, which the next pawn or the logout snapshot takes */
	void PayOut(int32 Idx, int32 Amount);
	/** Server: the side of the controller (or its player state), also when its pawn is already gone */
	int32 SideOfController(const AController* Controller) const;
	void TellSide(int32 Idx, const FString& Message, bool bGood);

	/** Server: a contestant's pawn lost its controller (logout, respawn, unpossess): settle before anything else */
	UFUNCTION()
	void OnContestantControllerChanged(APawn* Pawn, AController* OldController, AController* NewController);
	void ApplyPlatformLayout();
	FVector SideStandLocal(int32 Side) const;
	/** The seat (the seated capsule's bottom), table space */
	FVector SideSeatLocal(int32 Side) const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	/** Per side: the stool and the seat the body is attached to */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> StoolSeats;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<USceneComponent>> SeatAnchors;

	/** Per side: the elbow pad on the table, the grip peg */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> ElbowPads;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> GripPegs;

	/** Per side: the bet on the table */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> StakePiles;

	UPROPERTY(Replicated)
	EArmWrestleState State = EArmWrestleState::Idle;

	/** The clock of the state: a match starts at CountSeconds + FightSeconds */
	UPROPERTY(Replicated)
	float SecondsLeft = 0.f;

	/** Positive = side A (0) is winning */
	UPROPERTY(Replicated)
	float Balance = 0.f;

	/** Always two entries: [0] side A, [1] side B (null = free) */
	UPROPERTY(Replicated)
	TArray<TObjectPtr<ACH_Prisoner>> Contestants;

	/** G-17: bit i = side i is taken (the pawn pointer may not resolve on far machines) */
	UPROPERTY(Replicated)
	uint8 OccupiedMask = 0;

	/** F5-09: grip of each contestant, 0..1 */
	UPROPERTY(Replicated)
	float Grip[2] = { 1.f, 1.f };

	/** F5-09: seconds of cramp left for each contestant */
	UPROPERTY(Replicated)
	float CrampLeft[2] = { 0.f, 0.f };

	int32 IndexOf(const ACH_Prisoner* Prisoner) const;

	/** G-15: bit i = contestant i braces (RMB held) */
	UPROPERTY(Replicated)
	uint8 BraceMask = 0;

	/** G-17: bit i = side i is surging (pushing hard) */
	UPROPERTY(Replicated)
	uint8 SurgeMask = 0;

	/** G-153: bit i = side i's arm is spent after a surge that was too long */
	UPROPERTY(Replicated)
	uint8 SpentMask = 0;

	/** G-153: bit i = side i has braced through a surge: its next press is a counter-move */
	UPROPERTY(Replicated)
	uint8 CounterMask = 0;

	/** G-153, after the end: bit i = side i wants another round, RematchOpen = both could pay, it may be asked for */
	static constexpr uint8 RematchOpen = 4;

	UPROPERTY(Replicated)
	uint8 RematchMask = 0;

	UPROPERTY(Replicated)
	int8 LastWinner = -1;

	/** The side that made the latest counter-move */
	UPROPERTY(Replicated)
	uint8 LastCounterSide = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Counters)
	uint8 Counters = 0;

	UFUNCTION()
	void OnRep_Counters();
	void EndTactileSessions();
	void UpdateArmVisuals(float DeltaSeconds);
	FVector TableTopLocal() const;

	/** G-32: per side three arms (right clasped, right open, left on the peg); side B is turned by 180 degrees */
	enum EArmRig { ClaspRig, OpenRig, GripRig, RigsPerSide };

	UPROPERTY(Transient)
	TArray<TObjectPtr<UPoseableMeshComponent>> ArmRigs;

	/** G-167: per rig its skin (slots 0 and 2: the bare upper arm) and its sleeve (slot 1), both M_Avatar */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ArmSkins;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ArmSleeves;

	/** Shoulder, elbow, wrist of one arm's rest pose (component space, side A's view of the table) */
	struct FArmRest
	{
		FTransform Arm, Fore, Hand;
	};
	static bool GetArmRest(const UPoseableMeshComponent* Rig, FArmRest& Out);
	/** Moves one arm: the forearm and hand turn by Turn about TurnAt and move by Shift, the upper arm follows from Shoulder */
	static void PoseArm(UPoseableMeshComponent* Rig, const FVector& Shoulder, const FQuat& Turn, const FVector& TurnAt, const FVector& Shift, float Bounce);

	/** What one frame of the arms needs, in table space (index: side) */
	struct FArmsFrame
	{
		float Tilt = 0.f;                 // degrees, + = side A winning
		FVector Shift = FVector::ZeroVector; // the clasp's tremble
		float Bounce = 0.f;
		float Squeeze[2] = { 0.f, 0.f };  // the free hand on the peg
		FVector RightShoulder[2] = { FVector::ZeroVector, FVector::ZeroVector };
		FVector LeftShoulder[2] = { FVector::ZeroVector, FVector::ZeroVector };
	};
	void PoseArms(const FArmsFrame& Frame);
	/** Side A's and side B's own view of the table: B's is turned by 180 degrees (its own inverse) */
	static FVector ToSide(int32 Side, const FVector& V) { return Side == 0 ? V : FVector(-V.X, -V.Y, V.Z); }
	void ShowArm(int32 Side, EArmRig Kind, bool bShow);
	float ArmFlush[2] = { 0.f, 0.f };

	/** G-19: the drawn table top (no collision) that bounces on a slam; the real top (BlockAll) never moves */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMeshComponent> TableTopVisual;

	/** G-19: what rides on the drawn table top (elbow pads, grip pegs) and where it sits at rest */
	TArray<TWeakObjectPtr<USceneComponent>> BounceParts;
	TArray<FVector> BounceRest;

	friend struct FArmWrestleVisualTick;
	FArmWrestleVisualTick VisualTick;

	// G-19 cosmetics, this machine (they never decide anything)
	ACH_Prisoner* FindLocalPrisoner() const;
	void BuildArmParts();
	/** G-167: his skin on one side's drawn arms, with a sleeve in the colour of his top or a bare upper arm */
	void DressArms(int32 Side, const ACH_Prisoner* Body, const FLinearColor& Flush);
	/** The edges of the replicated state seen on this machine: start, countdown, surge, cramp, end */
	void UpdateMoments(ACH_Prisoner* Local, int32 Me, double Now);
	void PlaySlamImpact(ACH_Prisoner* Local, int32 Me);
	/** Leans the side's third-person body (mesh offset on top of the character's own base offset) and hides its
	 *  animated right arm (the table draws that arm); restores both exactly when the side leaves the table */
	void UpdateBodyPose(int32 Side, ACH_Prisoner* P, float DeltaSeconds, float TiltNorm, float Strain);
	void RestoreBodyPose(int32 Side);
	/** The side's right shoulder (table space): the local first-person camera, the body's bone, or a guess;
	 *  bLeft: the left shoulder instead (the free arm) */
	FVector ShoulderLocal(int32 Side, ACH_Prisoner* P, bool bLeft = false) const;

	/** The body is seated here on this machine: its shoulder is close enough for the table's arms to start there */
	bool IsAtTable(int32 Side, const ACH_Prisoner* P) const;
	/** Hides one animated arm bone of the posed body and what hangs on it (each primitive on its own, no
	 *  propagation; lights stay), remembering exactly what it hid */
	void HideArmBone(int32 Side, USkeletalMeshComponent* M, FName Bone);
	/** The clasp in world space (the middle of the table before the first visual frame) */
	FVector ClaspWorld() const;
	/** Owning client: undoes what this table did to the local player's view (stowed tools, the feel layer) */
	void ReleaseLocalView(ACH_Prisoner* Prisoner, bool bImmediately);
	/** Moves the drawn table top and what rides on it by the bounce (cm) */
	void ApplyBounce(float Bounce);
	/** +1: side A's win direction for the drawn tilt, -1: side B's */
	static float WinSign(int32 Side) { return Side == 0 ? 1.f : -1.f; }

	// server
	FRYArmWrestleMatch Match;
	double OverSince = -10.0;
	double LastPressTime[2] = { -10.0, -10.0 };
	/** The guard called to this match, where he is to stand; whether the others have been told */
	TWeakObjectPtr<AAI_GuardPatrol> WatchingGuard;
	FVector GuardSpot = FVector::ZeroVector;
	bool bGuardTold = false;
	TMap<TWeakObjectPtr<AController>, double> LastJoinTime;
	/** Who took each side, as a player (the pawn may go away first) */
	TWeakObjectPtr<AController> SideController[2];
	TWeakObjectPtr<APlayerState> SidePlayerState[2];
	/** Both stakes were taken when the match started (Finish pays only then) */
	bool bStakesIn = false;

	// cosmetics, this machine
	float StrainTimer = 0.f;
	float PrevVisBalance = 0.f;
	EArmWrestleState PrevVisState = EArmWrestleState::Idle;
	uint8 SeenCounters = 0;
	double LocalCounterTime = -10.0;
	EArmWrestleState PrevSeenState = EArmWrestleState::Idle;

	FRYSpring TiltSpring;           // the replicated balance, followed smoothly (degrees)
	FRYSpring NudgeSpring;          // local pushes / surges / counters on top of it (degrees)
	FRYSpring TableShake;           // the table top's bounce (cm)
	FRYSpring LeanFwd[2];
	FRYSpring LeanSide[2];
	TWeakObjectPtr<ACH_Prisoner> LeanPawn[2];
	/** The arm bones this machine hid on each side's body, and exactly the components it hid with them */
	TArray<FName> HiddenBones[2];
	TArray<TWeakObjectPtr<USceneComponent>> HiddenAttachments[2];
	/** The posed body's own mesh offset before the lean (given back exactly), and the base this machine last wrote */
	bool bBaseSaved[2] = { false, false };
	FVector TrueBaseLoc[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FQuat TrueBaseRot[2] = { FQuat::Identity, FQuat::Identity };
	FVector WrittenBaseLoc[2] = { FVector::ZeroVector, FVector::ZeroVector };
	float LocalLeanDegrees[2] = { 0.f, 0.f };
	float CrampJudder[2] = { 0.f, 0.f };
	bool bPrevCramp[2] = { false, false };
	uint8 PrevSurgeMask = 0;
	int32 CountdownStep = -1;
	double OverStartTime = -10.0;
	bool bSlamPending = false;
	float FreezeTimer = 0.f;
	float PendingNudge = 0.f;
	FRYSoundThrottle PressThrottle;
	TArray<double> LocalPressTimes;
	int32 LocalStreak = 0;
	double LastLocalPressTime = -10.0;
	float LocalPressRate = 0.f;
	FVector LastClaspLocal = FVector::ZeroVector;
	/** The first visual frame only notes the state (a late joiner / newly relevant table plays no old moments) */
	bool bVisInit = false;
	/** This machine saw the current fight start live (counters / countdown feel only then) */
	bool bSawFightStart = false;
	double LastFovPunchTime = -10.0;
	FRYSoundThrottle StrainThrottle;
	/** The local player whose view this table changed (stowed tools, feel layer): undone on end / EndPlay */
	TWeakObjectPtr<ACH_Prisoner> LocalViewPrisoner;
	/** G-20: the local player's first-person camera lowered to the seated eye, and where it was (given back exactly) */
	void UpdateSeatedView(ACH_Prisoner* Local, int32 Me);
	void RestoreSeatedView();
	TWeakObjectPtr<UCameraComponent> SeatedCamera;
	FVector SeatedCameraRest = FVector::ZeroVector;
	/** G-20: the local player sat down at this table this frame (the view turns to the hands once) */
	bool bLocalWasSeated = false;
};
