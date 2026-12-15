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
	float GetBalanceFor(const ACH_Prisoner* Prisoner) const;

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

	/** Presses of each contestant not used yet */
	float PendingPresses[2] = { 0.f, 0.f };
	float KemalRate = 6.f;
	float KemalMoodTimer = 0.f;
};
