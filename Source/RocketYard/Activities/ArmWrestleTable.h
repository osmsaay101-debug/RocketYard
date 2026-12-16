#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "ArmWrestleTable.generated.h"

class UBoxComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

UENUM()
enum class EArmWrestleState : uint8
{
	Idle,
	Waiting,  // One player sits down; a friend may join, otherwise Iri Kemal plays
	Fight,
};

/** Arm wrestling for cash in the dorm yard: against a friend, or against the house champion */
UCLASS()
class ROCKETYARD_API AArmWrestleTable : public APrisonMiniGameActor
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

	/** Presses of each contestant not used yet */
	float PendingPresses[2] = { 0.f, 0.f };
	float KemalRate = 6.f;
	float KemalMoodTimer = 0.f;
};
