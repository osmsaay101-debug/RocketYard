#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
#include "SolitaryCell.generated.h"

class UBoxComponent;
class USoundBase;
class UStaticMeshComponent;

/** The last cell of the dorm. Caught prisoners sit here until the time is up or somebody picks the lock. */
UCLASS()
class ROCKETYARD_API ASolitaryCell : public APrisonMiniGameActor, public IRYTactileStation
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

	// ---- G-15: the lock in your hands ----
	// [E] at the lock: a lock, a pick and a tension wrench come up in front of the camera. Hold RMB for tension, turn
	// your view to swing the pick, LMB to set the pin. The server keeps a hidden angle per pin and judges with its own
	// view of the player; forcing a pin at a wrong angle risks breaking the pick (3 strikes: start over).
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual FText TactileHint() const override;
	/** G-18: the lock for the HUD (pins set, tension, the pick's feel, the pick's strength left) */
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Server, tests only: the view yaw that sets the next pin of Controller's attempt (0 when none) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Solitary")
	float Debug_GetPinTargetYaw(AController* Controller) const;

	/** Server: picks broken by forcing (tests) */
	UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 PicksBroken = 0;

	/** Server: wrong-angle pushes (tests) */
	UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 PinStrikes = 0;

	/** How close (degrees of view yaw) the pick must be to a pin's hidden angle */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	float PinToleranceDeg = 7.f;

	/** The hidden angles lie within this many degrees left / right of where the player looked at the start */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	float PinYawRange = 40.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 StrikesToBreakPick = 3;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> LockBodyMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> PickMesh;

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
		// G-15
		bool bTactile = false;
		float BaseYaw = 0.f;
		float PinYaw[4] = {0.f, 0.f, 0.f, 0.f};
		int32 Strikes = 0;
		double LastHintTime = -10.0;
	};
	/** Server: accepts one pin (the F5 / G-04 rules: pace, the shortest unlock time, the click for everyone) */
	void AcceptPin(APC_PrisonerController* Player, FLockPickAttempt& Attempt, double Now);
	float ViewYawOffset(const APC_PrisonerController* Player, const FLockPickAttempt& Attempt) const;
	float FeelTimer = 0.f;

	/** Picks broken, for the snap everyone near hears */
	UPROPERTY(ReplicatedUsing = OnRep_PickBreaks)
	uint8 PickBreaks = 0;
	UFUNCTION()
	void OnRep_PickBreaks();
	uint8 SeenPickBreaks = 0;
	bool bPickBreaksKnown = false;

	// owning client: the lock in front of the camera
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> HandLock;
	float LocalBaseYaw = 0.f;
	float LocalTremble = 0.f;
	uint8 LocalLastProgress = 0;
	uint8 LocalLastFeel = 0;

	// G-18, the picker's machine: the HUD's memory of the local picker's own attempt (cosmetic only). Strikes and pick
	// breaks are not replicated per player (PickBreaks counts every picker's), so the HUD estimates them only from this
	// player's own pushes and own replicated pins: a push under tension that sets no pin within HudPushWait is a strike,
	// unless the pick was on the pin then (feel 3: on angle, the server only held it back for pace, which clears the
	// strikes); the StrikesToBreakPick-th strike, or the own pins dropping, is a break.
	struct FHudPush
	{
		double Time = 0.0;
		bool bOnAngle = false;
	};
	mutable TWeakObjectPtr<const ACH_Prisoner> HudPicker;
	mutable uint8 HudProgress = 0;
	mutable int32 HudStrikes = 0;
	mutable double HudPinTime = -100.0;
	mutable double HudBreakTime = -100.0;
	mutable double HudStrikeTime = -100.0;
	mutable TArray<FHudPush, TInlineAllocator<8>> HudPushes;
	static constexpr double HudPushWait = 0.6;
	/** Forgets the HUD's memory and starts it from Picker's attempt as it is now */
	void ResetHudMemory(const ACH_Prisoner* Picker) const;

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
