#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "SolitaryCell.generated.h"

class UBoxComponent;
class USoundBase;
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

	// G-07: door and lock sounds this machine played (read by tests)
	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 LockUpSoundsPlayed = 0;

	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 DoorOpenSoundsPlayed = 0;

	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 PinClickSoundsPlayed = 0;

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

	// G-07: door and lock sounds, played on every machine from the replicated state
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	TObjectPtr<USoundBase> LockUpSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	TObjectPtr<USoundBase> DoorOpenSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	TObjectPtr<USoundBase> LockPickSound;

	/** Counts the pins the server accepted, so everyone near the door hears each click */
	UPROPERTY(ReplicatedUsing = OnRep_PinClicks)
	uint8 PinClicks = 0;

	UFUNCTION()
	void OnRep_PinClicks();

	bool PlayDoorSound(USoundBase* Sound, float Volume = 1.f) const;
	void UpdateDoorSounds();

	bool bDoorSoundStateKnown = false;
	bool bDoorSoundLocked = false;

	float TimeLeft = 0.f;
	float DoorYaw = -90.f;
};
