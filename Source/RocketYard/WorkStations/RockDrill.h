// Rocket Yard - G-354: the runaway drill. A hard stone the pick cannot break stands in a bay of the mine; the old rock drill is held against its
// crack by one or two prisoners. It kicks to the sides (the mouse pushes back), and now and then it rages: gas away and hold on, like giving line
// to a fish. Whoever loses hold of it sees it hop off through the tunnel on its own and runs after it.
// The server runs the fight, the machine's way and what comes out of the stone; everybody else only sees it.
#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "WorkStations/CaveOddity.h"
#include "RockDrill.generated.h"

class ADailyCave;
class AHardStone;
class APC_PrisonerController;
class UAudioComponent;
class UMaterialInstanceDynamic;

/** The one row ("Default") of DT_RockDrill */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYDrillRules : public FTableRowBase
{
	GENERATED_BODY()

	/** So many pulls at the cord start it */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stone") int32 PullsToStart = 3;
	/** So many seconds of good drilling split the stone */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stone") float CrackSeconds = 22.f;
	/** This part of the crack is left when it tears itself loose */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stone") float LossKeeps = 0.5f;
	/** What falls out of it: stone, and finds by the odds of that part of the mine */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stone") int32 StoneInside = 6;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Stone") int32 FindsInside = 2;

	/** The bit slips aside so fast (1 = out of the crack, per second) and changes its mind so often (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickSpeed = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickEveryLeast = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickEveryMost = 1.3f;
	/** ... times this with the gas on in a rage, and without gas in a rage and without gas while it is calm */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickInRage = 2.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickHeldRage = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float KickIdle = 0.3f;
	/** Up to here beside the middle of the crack it drills at full speed; at 1 not at all */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Kick") float GoodSlip = 0.45f;

	/** It rages after so many seconds of gas, warns for so long and rages for so long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rage") float CalmLeast = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rage") float CalmMost = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rage") float WarnSeconds = 0.75f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rage") float RageLeast = 1.8f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Rage") float RageMost = 2.8f;

	/** Part of the hold lost every second: gas in a rage, the bit beside the crack, two who push against each other; and won back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float DrainRage = 1.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float DrainSlip = 0.7f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float DrainAgainst = 0.6f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float Recover = 0.09f;
	/** Two of them lose their hold so much slower, and each one's push counts so much */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float DrainOfTwo = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float PushOfTwo = 0.75f;
	/** Degrees the mouse would have turned the view for a push of 1, and the most one can push in a second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float MouseDegrees = 14.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hold") float MostPush = 4.f;

	/** On its own: cm/s, one hop (seconds, cm), and it runs dry after so long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float RunSpeed = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float HopSeconds = 0.42f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float HopHeight = 45.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float RunSeconds = 25.f;
	/** It keeps so far from the middle of the track (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float KeepOffTrack = 105.f;
	/** Caught from this near (cm); who stands in its way flies so fast (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float CatchReach = 210.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float ShoveSide = 520.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Runaway") float ShoveUp = 260.f;

	static const FRYDrillRules& Get();
};

enum class ERYDrillPhase : uint8 { Calm, Warn, Rage };
enum class ERYDrillEnd : uint8 { None, Split, Torn };

/** The fight itself, only arithmetic */
struct ROCKETYARD_API FRYDrillFight
{
	float Crack = 0.f;
	/** -1 .. 1 = left .. right of the crack, as the one behind it sees it */
	float Slip = 0.f;
	float Grip = 1.f;
	ERYDrillPhase Phase = ERYDrillPhase::Calm;

	void Begin(const FRYDrillRules& Rules, float CrackSoFar, int32 Seed);
	/** Push of each prisoner since the last step (0 = that handle is free: Crew says how many hold it) */
	ERYDrillEnd Step(const FRYDrillRules& Rules, float Seconds, bool bGas, float PushA, float PushB, int32 Crew);
	/** How fast it eats into the stone now, 0..1 */
	float Bite(const FRYDrillRules& Rules) const { return 1.f - FMath::Clamp((FMath::Abs(Slip) - Rules.GoodSlip) / FMath::Max(0.05f, 1.f - Rules.GoodSlip), 0.f, 1.f); }

private:
	FRandomStream Rand;
	float Kick = 0.f;
	float KickLeft = 0.f;
	float PhaseLeft = 0.f;
	/** Pushes of the last moments: opposite ones cost hold */
	float Lately[2] = { 0.f, 0.f };
};

/** A stone only the drill can split; one for a day, in a bay of the mine */
UCLASS()
class ROCKETYARD_API AHardStone : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AHardStone();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** Server: the pick only strikes sparks from it */
	void HandlePickaxeHit(ACH_Prisoner* Miner, const FVector& At);
	/** Server */
	void SetCrack(float Part);
	void Split();
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") float GetCrack() const { return Crack / 255.f; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") bool IsSplit() const { return bSplit; }
	/** The hole at its front, where the bit goes in; the front is +X */
	FVector GetHole() const;
	/** Somebody drills here: the tip of the crack is white hot */
	void SetHeat(float InHeat) { Heat = InHeat; }

	/** The nearest one that is still whole, so near that the drill can be set against it */
	static AHardStone* InReach(const ACH_Prisoner* Prisoner);
	static constexpr float HoleHeight = 75.f;
	static constexpr float HoleOut = 62.f;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<USceneComponent> Foot;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UStaticMeshComponent> HalfLeft;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UStaticMeshComponent> HalfRight;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UStaticMeshComponent> CrackLine;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> CrackLook;

	UPROPERTY(ReplicatedUsing = OnRep_State) uint8 Crack = 0;
	UPROPERTY(ReplicatedUsing = OnRep_State) bool bSplit = false;
	UFUNCTION() void OnRep_State();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Sparks(FVector_NetQuantize At);

private:
	void PlaceHalves();
	float ShownCrack = 0.f;
	float Heat = 0.f;
	/** 0 = whole, 1 = both halves lie apart */
	float Apart = 0.f;
	bool bShownSplit = false;
	double NextTell = 0.0;
};

UENUM(BlueprintType)
enum class ERYDrillMode : uint8
{
	/** Lies there or is carried, like any other thing */
	Idle,
	/** Its bit is in the crack, somebody is at the handles */
	Set,
	/** It hops away on its own */
	Wild
};

/** The machine: carried like the other finds of the mine (row RockDrill of DT_CaveOddities), worked like a station */
UCLASS()
class ROCKETYARD_API ARockDrill : public ACaveOddity, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARockDrill(const FObjectInitializer& ObjectInitializer);
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	// ---- the hands on it ----
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual float TactileRange() const override { return 260.f; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") ERYDrillMode GetMode() const { return Mode; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") bool IsMotorOn() const { return bMotor; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") float GetSlip() const { return Slip / 80.f; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") int32 GetPhase() const { return Phase; }
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mine") ACH_Prisoner* GetCrew(int32 Side) const { return Side == 0 ? CrewLeft : CrewRight; }

	/** Server: the one drill of this mine, made when it is missing, lies in its bay again; whoever holds it lets it go */
	static ARockDrill* PutInBay(ADailyCave* Cave, const FTransform& Bay);
	static ARockDrill* Find(const UWorld* World);
	/** The machine that runs away, near enough before him to be caught */
	static ARockDrill* WildInReach(const ACH_Prisoner* Prisoner);

	/** For tests, server: against this stone now, by whoever carries it; and it tears itself loose */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") bool Debug_Set();
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_TearLoose();
	/** For tests: how far it is from the middle of the mine's track */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") float Debug_TrackDistance() const;
	/** For tests: the mouse of who works here */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_Look(ACH_Prisoner* Who, float Right);

protected:
	virtual bool TickOwn(float DeltaSeconds, ACH_Prisoner* Holder) override;
	virtual void UseOwn(ACH_Prisoner* Prisoner) override;
	virtual const TCHAR* UseWords(const ACH_Prisoner* Prisoner) const override;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UStaticMeshComponent> Bit;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UStaticMeshComponent> Cord;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UAudioComponent> Motor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Mine") TObjectPtr<UAudioComponent> Grind;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Mine") TObjectPtr<USoundBase> StartSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Mine") TObjectPtr<USoundBase> StopSound;

	UPROPERTY(ReplicatedUsing = OnRep_Mode) ERYDrillMode Mode = ERYDrillMode::Idle;
	UPROPERTY(Replicated) TObjectPtr<AHardStone> Stone;
	UPROPERTY(ReplicatedUsing = OnRep_Mode) TObjectPtr<ACH_Prisoner> CrewLeft;
	UPROPERTY(ReplicatedUsing = OnRep_Mode) TObjectPtr<ACH_Prisoner> CrewRight;
	UPROPERTY(ReplicatedUsing = OnRep_Mode) bool bMotor = false;
	UPROPERTY(Replicated) bool bGas = false;
	UPROPERTY(ReplicatedUsing = OnRep_Pulls) uint8 Pulls = 0;
	/** 80 = 1, out of the crack */
	UPROPERTY(Replicated) int8 Slip = 0;
	UPROPERTY(Replicated) uint8 Phase = 0;

	UFUNCTION() void OnRep_Mode();
	UFUNCTION() void OnRep_Pulls();

private:
	// ---- server ----
	bool SetAgainst(ACH_Prisoner* Who, AHardStone* To);
	bool TakeHandle(ACH_Prisoner* Who, int32 Side);
	void TickFight(float DeltaSeconds);
	void TickWild(float DeltaSeconds);
	void ShoveAway();
	void BeginHop();
	void GoWild(bool bThrowCrew);
	/** Off, out of the hole and onto the floor before the stone */
	void LayDown();
	void StopMotor();
	void EndSessions(ERYTactileEndReason Reason);
	void BackToBay();
	int32 SideOf(const ACH_Prisoner* Who) const { return !Who ? INDEX_NONE : (Who == CrewLeft ? 0 : (Who == CrewRight ? 1 : INDEX_NONE)); }
	int32 NumCrew() const;
	/** Where he stands at that handle; alone he has both of them */
	FVector StandAt(int32 Side) const;
	/** Server: who works it goes along as the bit eats its way in */
	void FollowIn();
	/** The point between the feet of the model, in the body's space */
	FVector Underside() const { return FVector(16.7, 0.0, -GetHalfSize().Z); }

	FRYDrillFight Fight;
	bool bHolds[2] = { false, false };
	float Pushed[2] = { 0.f, 0.f };
	float PushLeft[2] = { 0.f, 0.f };
	double NextPull = 0.0;
	FTransform Bay;
	double StoodAt = 0.0;
	FVector HopFrom = FVector::ZeroVector, HopTo = FVector::ZeroVector;
	float HopTime = 0.f;
	float HopYaw = 0.f;
	double WildUntil = 0.0;
	double WildSince = 0.0;
	TMap<TWeakObjectPtr<ACH_Prisoner>, double> ShovedAt;

	// ---- every machine ----
	/** The model where it is seen now: aside, tilted, shaking */
	void ShowMachine(float DeltaSeconds);
	void ShowSound(float DeltaSeconds);
	void ShowHands();
	FTransform MachineAt() const;
	/** The part of its swing that the hole still allows */
	float SwingLeft() const { return 1.f - 0.6f * FMath::Clamp(ShownDeep / 18.f, 0.f, 1.f); }
	float ShownSlip = 0.f;
	float Turning = 0.f;
	float BitAngle = 0.f;
	/** The blows of the bit (part of one there and back), how far it strikes and how deep it sits in the hole (cm) */
	float Blow = 0.f;
	float Stroke = 0.f;
	float ShownDeep = 0.f;
	float CordOut = 0.f;
	float Rev = 0.f;
	uint8 ShownPulls = 0;
	double NextSmoke = 0.0;
	double NextChips = 0.0;
	bool bMoved = false;
	bool bWasMotor = false;
	FRYSoundThrottle StepSound;

	// ---- the one who works it ----
	float Pending = 0.f;
	float Unsent = 0.f;
	double NextSend = 0.0;
	double LocalSince = 0.0;
	float CrossView = 0.f;
};
