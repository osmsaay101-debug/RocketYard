#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileStation.h"
#include "SolitaryCell.generated.h"

class ASolitaryLockView;
class UBoxComponent;
class USoundBase;
class UStaticMeshComponent;

/** G-153: one who sits here, with his own time */
USTRUCT()
struct FRYInmate
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<ACH_Prisoner> Who;

	/** Whole seconds left, for his own prompt and display */
	UPROPERTY()
	int32 Seconds = 0;

	/** Server */
	UPROPERTY(NotReplicated)
	float Left = 0.f;
};

/** G-286: the barred door of one of the eight cells of the dorm. A caught prisoner sits in his own cell until the time is up or he picks the lock. */
UCLASS()
class ROCKETYARD_API ASolitaryCell : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ASolitaryCell();

	static constexpr int32 NumCells = 8;

	/** Where the door of cell 1..8 belongs: the jamb it hangs on, X out of the cell */
	static FTransform GetDoorPlace(int32 InNumber);

	/** Server: puts the door of every cell into the island, in the order of their numbers */
	static void SpawnAll(UWorld* World, TArray<TObjectPtr<ASolitaryCell>>& Out);

	/** The number on the cell's sign, 1..8 */
	int32 GetNumber() const { return Number; }

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** Server: searches the prisoner, puts them in the cell and starts their clock (nobody else's) */
	void LockUp(ACH_Prisoner* Prisoner);
	/** G-309, server: he has just come off the ship: shut in with the letter on his bed. No punishment: nothing is taken or counted */
	void WelcomeIn(ACH_Prisoner* Prisoner);
	/** G-175, server: he left the game while he sat (or was about to) and is back: the rest of his time, nothing is searched or counted again */
	void LockUpAgain(ACH_Prisoner* Prisoner, float Seconds);
	/** Server: seconds he still has to sit; 0: he is not locked up */
	float GetTimeLeft(const ACH_Prisoner* Prisoner) const;
	static float GetSentence();

	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::LockPick; }
	virtual bool CanPlay(const APC_PrisonerController* Player) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return bLocked ? ERYHandGesture::Turn : ERYHandGesture::None; }

	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	// ---- G-22 / G-120: the lock is picked on the door itself ----
	// [E] at the lock brings the view up to it, cut open (ASolitaryLockView): five pins, tension on the right button, a pin
	// pushed up with the left one and let go while it trembles (LockPickRules). The server replays the hand on its own copy
	// of the rules; three forces break the pick (start over with [E]).
	virtual float TactileRange() const override { return PlayRange; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual TSharedPtr<FRYTaskLogic> MakeHandGame() const override;
	virtual void HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual float HandGameEnding(int32 Outcome) const override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;
	virtual void TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic) override;
	virtual void TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward) override;

	/** Server: picks broken by forcing (tests) */
	UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 PicksBroken = 0;

	/** Server: pins forced (tests) */
	UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly, Category = "RocketYard|Solitary")
	int32 PinStrikes = 0;

	// G-07: door and lock sounds this machine played (read by tests)
	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 LockUpSoundsPlayed = 0;

	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 DoorOpenSoundsPlayed = 0;

	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 PinClickSoundsPlayed = 0;

	/** G-22: the snap of a breaking pick */
	UPROPERTY(Transient, VisibleInstanceOnly, Category = "RocketYard|Solitary")
	int32 PickBreakSoundsPlayed = 0;

	/** Test only: whoever sits here is let out now */
	void OpenForTest() { OpenDoor(FString()); }

protected:
	/** Server. Everybody at the lock lets go at once, except Opener (the one who picked it watches it turn) */
	void OpenDoor(const FString& MessageToInmates, ENotifySeverity Severity = ENotifySeverity::Success, const APC_PrisonerController* Opener = nullptr);

	/** Server: whoever does not sit here but is behind the shut door (a visitor) is put in front of it */
	void SendVisitorsOut();

	/** Cells 1 to 4 lie on the other side of the corridor: their door hangs on the other jamb */
	bool IsMirrored() const { return Number <= 4; }
	FVector GetInsideSpot() const;

	/** G-153, server: his time is up while others still sit: he is put in front of the closed door */
	void LetOut(int32 Index);

	/** G-310: he has read the letter on the bed, or nobody asks for that (every machine) */
	static bool KnowsLocks(const ACH_Prisoner* Prisoner);

	/** G-153: Prisoner's place in Sitting; INDEX_NONE: he is not locked up here (every machine) */
	int32 FindInmate(const ACH_Prisoner* Prisoner) const;

	/** Server: behind the door, for so long */
	void PutInside(ACH_Prisoner* Prisoner, float Seconds);

	/** Server: he lets go of the lock */
	void EndLockSession(const ACH_Prisoner* Prisoner);

	/** G-04: the lock can be looked at and used only while the door is locked (every machine, from bLocked) */
	void UpdateDoorInteraction();

	/** G-04 (client): the local prisoner is the one locked in */
	bool IsLocalPlayerInside() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DoorMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> DoorInteractBox;

	/** The closed lock on the inside of the door, as everybody sees it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LockCase;

	/** G-120, only on the machine of whoever picks the lock: the same lock cut open */
	UPROPERTY(Transient)
	TObjectPtr<ASolitaryLockView> LockView;

	bool bInteractionOn = true;

	UPROPERTY(Replicated)
	uint8 Number = NumCells;

	/** G-310: whoever sits here has not been punished, he is new */
	UPROPERTY(Replicated)
	bool bWelcome = false;

	/** Server: seconds until the next look for visitors */
	float VisitorTimer = 0.f;

	UPROPERTY(Replicated)
	bool bLocked = false;

	/** Whole seconds until the door opens: the longest time of all */
	UPROPERTY(Replicated)
	int32 SecondsLeft = 0;

	UPROPERTY(Transient, Replicated)
	TArray<FRYInmate> Sitting;

	/** Picks broken, for the snap everyone near hears */
	UPROPERTY(ReplicatedUsing = OnRep_PickBreaks)
	uint8 PickBreaks = 0;
	UFUNCTION()
	void OnRep_PickBreaks();

	/** Who set the last pin or broke the last pick: their own view of the lock already played that sound */
	UPROPERTY(Replicated)
	TObjectPtr<ACH_Prisoner> LastPicker;
	/** This machine should play a sound of the lock: not the picker's own, and not for what happened before it joined */
	bool HearsLock() const;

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

	/** G-329, every machine: the leaf rolls along its rail towards where bLocked wants it; 0 = shut */
	void MoveDoor(float DeltaSeconds);
	float DoorSlide = 130.f;
	float DoorSpeed = 0.f;
	bool bDoorPlaced = false;

	/** The rail over the doorway and the guide on the floor */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> RailMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> Wheels;

	/** Stops bodies in the doorway from the moment the door is locked */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> ShutBox;
};
