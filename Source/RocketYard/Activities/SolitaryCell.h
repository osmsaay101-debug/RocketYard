#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "SolitaryCell.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

/** The last cell of the dorm. Caught prisoners sit here until the time is up or somebody picks the lock. */
UCLASS()
class ROCKETYARD_API ASolitaryCell : public APrisonMiniGameActor
{
	GENERATED_BODY()

public:
	ASolitaryCell();

	/** Where the actor belongs in the map: the hinge of the cell's doorway */
	static const FVector DoorHinge;

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: searches the prisoner, puts them in the cell and starts the clock */
	void LockUp(ACH_Prisoner* Prisoner);

	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::LockPick; }
	virtual bool CanPlay(const APC_PrisonerController* Player) const override;
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	/** Server. Every open lock pick screen closes at once, except KeepScreenOf's (the one who picked it reads the result) */
	void OpenDoor(const FString& MessageToInmates, ENotifySeverity Severity = ENotifySeverity::Success, const APC_PrisonerController* KeepScreenOf = nullptr);

	/** G-04: the lock can be looked at and used only while the door is locked (every machine, from bLocked) */
	void UpdateDoorInteraction();

	/** G-04 (client): the local prisoner is the one locked in */
	bool IsLocalPlayerInside() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DoorMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> DoorInteractBox;

	bool bInteractionOn = true;

	UPROPERTY(Replicated)
	bool bLocked = false;

	/** Whole seconds left, for the prompt */
	UPROPERTY(Replicated)
	int32 SecondsLeft = 0;

	UPROPERTY(Transient)
	TArray<TObjectPtr<ACH_Prisoner>> Inmates;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 RequiredLockPins = 3;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	float MinPinIntervalSeconds = 0.22f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	float MinUnlockSeconds = 0.75f;

	struct FLockPickAttempt
	{
		double StartTime = 0.0;
		double LastStepTime = 0.0;
		int32 PinsCleared = 0;
	};

	TMap<TWeakObjectPtr<const APC_PrisonerController>, FLockPickAttempt> ActiveAttempts;

	float TimeLeft = 0.f;
	float DoorYaw = -90.f;
};
