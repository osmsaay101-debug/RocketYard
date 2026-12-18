#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
#include "ArmWrestleTable.generated.h"

class UBoxComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class USoundBase;

UENUM()
enum class EArmWrestleState : uint8
{
	Idle,
	Waiting,  // One player sits down; a friend may join, otherwise Iri Kemal plays
	Fight,
};

/** Arm wrestling for cash in the dorm yard: against a friend, or against the house champion */
UCLASS()
class ROCKETYARD_API AArmWrestleTable : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	AArmWrestleTable();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::ArmWrestle; }
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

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

	/** F5-09: grip spent per press. Pressing faster than GripRecoverPerSecond / GripCostPerPress (about 7/s) wears it out */
	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float GripCostPerPress = 0.05f;

	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float GripRecoverPerSecond = 0.36f;

	/** A tired arm still pushes, but weaker: press strength = MinGripStrength .. 1 by grip */
	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float MinGripStrength = 0.25f;

	/** When the grip runs out the arm cramps: no push for this long, and the arm slips back */
	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float CrampSeconds = 2.5f;

	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float CrampSlip = 0.2f;

	/** Iri Kemal's push is scaled by this */
	UPROPERTY(EditAnywhere, Category = "RocketYard|ArmWrestle")
	float KemalStrength = 1.1f;

	static constexpr int32 Stake = 50;

	// ---- G-15: the arms on the table ----
	// [E] sits you down with your hand in the other's (no 2D screen). LMB pushes (a steady pace beats hammering, as
	// before: grip and cramp). Hold RMB to brace: you stop pushing and spend grip, but a push against you lands at
	// BraceFactor. Brace through Iri Kemal's surge and press right after it ends for a counter-move.
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual FText TactileHint() const override;

	/** A push against a braced arm lands at this much */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float BraceFactor = 0.55f;

	/** Grip a brace costs per second */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float BraceGripPerSecond = 0.16f;

	/** A press this soon after a surge you braced through is a counter-move */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float CounterWindowSeconds = 0.6f;

	/** How many presses a counter-move is worth */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float CounterPresses = 3.f;

	/** Where the clasped hands sit, relative to the table top's centre; elbows this far apart */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float ForearmLength = 30.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> ForearmMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> StrainSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> SlamSound;

	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsBracing(const ACH_Prisoner* Prisoner) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|ArmWrestle")
	bool IsKemalSurging() const { return bSurge; }

	/** The hands' tilt drawn on this machine, degrees (+ = contestant 0 winning) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	float LocalArmTilt = 0.f;

	/** Counter-moves seen on this machine (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|ArmWrestle")
	int32 LocalCountersSeen = 0;

protected:
	void StartFight();
	void Finish(int32 WinnerIdx);
	void ClearTable();
	bool IsStillSitting(int32 Idx) const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> KemalMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Replicated)
	EArmWrestleState State = EArmWrestleState::Idle;

	UPROPERTY(Replicated)
	float SecondsLeft = 0.f;

	/** Positive = contestant 0 is winning */
	UPROPERTY(Replicated)
	float Balance = 0.f;

	/** The second entry stays empty while Iri Kemal plays */
	UPROPERTY(Replicated)
	TArray<TObjectPtr<ACH_Prisoner>> Contestants;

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

	/** G-15: Iri Kemal is pushing a fresh wave */
	UPROPERTY(Replicated)
	bool bSurge = false;

	UPROPERTY(ReplicatedUsing = OnRep_Counters)
	uint8 Counters = 0;

	UFUNCTION()
	void OnRep_Counters();
	void EndTactileSessions();
	void UpdateArmVisuals(float DeltaSeconds);
	FVector TableTopLocal() const;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ArmParts;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> ArmMids;

	double SurgeEndTime = -10.0;
	bool bBracedThroughSurge[2] = { false, false };
	float StrainTimer = 0.f;
	float PrevVisBalance = 0.f;
	EArmWrestleState PrevVisState = EArmWrestleState::Idle;
	uint8 SeenCounters = 0;

	/** Presses of each contestant not used yet */
	float PendingPresses[2] = { 0.f, 0.f };
	float KemalRate = 6.f;
	float KemalMoodTimer = 0.f;
};
