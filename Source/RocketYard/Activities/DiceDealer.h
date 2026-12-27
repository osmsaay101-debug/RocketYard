#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Tactile/RYTactileFX.h"
#include "Tactile/RYTactileStation.h"
#include "DiceDealer.generated.h"

class UBoxComponent;
class UCameraComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class USoundBase;

/** G-15: one roll of the table, replicated so everybody near sees the same dice tumble and land */
USTRUCT(BlueprintType)
struct FRYDiceRoll
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly) int32 RollId = 0;
	/** Player die A, player die B, house die A, house die B (1..6) */
	UPROPERTY(BlueprintReadOnly) TArray<uint8> Faces;
	UPROPERTY(BlueprintReadOnly) TObjectPtr<APawn> Roller;
	UPROPERTY(BlueprintReadOnly) bool bWon = false;
	/** What lay on the table, and what the house gives back for it (0: lost) */
	UPROPERTY(BlueprintReadOnly) int32 Bet = 0;
	UPROPERTY(BlueprintReadOnly) int32 Payout = 0;
	/** When it was rolled (server clock): an old roll is not thrown again for a late joiner */
	UPROPERTY(BlueprintReadOnly) double ServerTime = 0.0;
};

/** G-120: who plays, for everybody who looks on */
USTRUCT()
struct FRYDiceSeat
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<ACH_Prisoner> Player;
	/** Index into Stakes */
	UPROPERTY() uint8 Stake = 0;
	/** The dice are in his hand */
	UPROPERTY() bool bShaking = false;
};

/** Night-time dice against the house on the casino ship (G-09), for in-game cash; one player at a time.
 *  G-120: played at the table itself. The right button changes the chip on the cloth, the left one is held to shake the dice
 *  and let go to throw them. The client only sends the stake and the throw; the server takes the stake, rolls and pays when
 *  the dice lie still. Every machine lets the same four dice land on the server's faces. */
UCLASS()
class ROCKETYARD_API ADiceDealer : public APrisonMiniGameActor, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ADiceDealer();

	/** TactileServerChoice: an index into Stakes = the chip on the cloth; ThrowChoice + index = thrown for that stake */
	static constexpr int32 ThrowChoice = 100;

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Dice; }
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	// IRYTactileStation
	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual ERYStationScreen TactileScreen() const override { return ERYStationScreen::Money; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;
	virtual float TactileRange() const override { return PlayRange; }
	virtual bool TactilePutsToolAway() const override { return true; }
	virtual bool TactileDarkensLamp() const override { return true; }

	/** G-09: which of the casino ship's dice tables this is (set when it is spawned) */
	UPROPERTY(ReplicatedUsing = OnRep_TableIndex, BlueprintReadOnly, Category = "RocketYard|Dice")
	int32 TableIndex = 0;

	/** G-153, server: a throw that is still rolling is settled, so that no money stays on the table (ACasinoGame::ServerRefundAll) */
	void ServerCutShort();

	/** Every machine: the dealer stands at a table of the casino ship, so this actor's own table goes */
	void UseShipTable();

	/** G-50: the croupier's own body and idle */
	void DressDealer(const struct FRYShipFitRow& Fit);

	/** G-15: the last roll on the table (the dice land on these faces on every machine) */
	UPROPERTY(ReplicatedUsing = OnRep_LastRoll, BlueprintReadOnly, Category = "RocketYard|Dice")
	FRYDiceRoll LastRoll;

	/** Client: the face each die shows once it has landed (0 while in the air), for tests */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Dice")
	int32 GetShownFace(int32 DieIndex) const;

	/** Client: rolls animated here (tests) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Dice")
	int32 LocalRollsShown = 0;

	/** What can be put down: one chip each, so SM_Casino_Chip_<value> has to exist */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Dice")
	TArray<int32> Stakes = { 25, 50, 100 };

	/** Whoever does nothing for this long makes room for the others */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Dice")
	float IdleSeconds = 90.f;

	/** The player's dice and the house's */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> DieMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> HouseDieMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> DiceClackSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> DiceShakeSound;

	/** Die edge, cm (big enough to read the pips from the table side) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Dice")
	float DieSize = 4.6f;

	/** How far the player's eyes come over the table while he plays, and how much lower, cm */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Dice")
	FVector2D EyeLean = FVector2D(30.0, 12.0);

protected:
	UFUNCTION()
	void OnRep_LastRoll();

	/** Every machine: the casino ship (if it is there already) takes this table aboard */
	UFUNCTION()
	void OnRep_TableIndex();

	UPROPERTY(ReplicatedUsing = OnRep_Seat)
	FRYDiceSeat Seat;
	UFUNCTION()
	void OnRep_Seat();

	/** The dice roll on one of the casino ship's own tables, in front of the dealer (UseShipTable) */
	bool bShipTable = false;

	/** The casino ship, or null on a map without its model */
	const class ACasinoShipBase* FindShip() const;
	bool IsOpen() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> DealerMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> TableLight;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> Dice;

	/** The stake, and what the house adds to it (at most twice as much) */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> ChipParts;

	/** One per stake */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> ChipKinds;

private:
	// ---- server
	/** Takes the stake and rolls; LastRoll is settled when the dice lie still */
	void ServerRoll(APC_PrisonerController* PC, ACH_Prisoner* Prisoner, int32 StakeIndex);
	void ServerPay();
	/** While somebody plays or is owed something */
	bool ServerTick();
	bool IsAt(const ACH_Prisoner* Prisoner) const;
	static int32 CoinsOf(const ACH_Prisoner* Prisoner);
	void SeatChanged();
	/** LastRoll is not settled yet, and whose it is */
	bool bOpenRoll = false;
	FCasinoPayee Payee;
	double PayAt = 0.0;
	/** One throw at a time: no second bet while the dice are in the air */
	double BusyUntil = 0.0;
	double LastActTime = 0.0;
	double NextWatchTime = 0.0;
	/** What to tell a player who leaves before the dice lie still */
	FString LastRollText;

	// ---- every machine, looks only. All places are in this actor's space: the croupier at 0, the player on +X.
	struct FDieFlight
	{
		FVector From = FVector::ZeroVector;
		FVector To = FVector::ZeroVector;
		FQuat StartRot = FQuat::Identity;
		FQuat EndRot = FQuat::Identity;
		FVector SpinAxis = FVector::UpVector;
		/** Where the croupier picks it up */
		FVector Lay = FVector::ZeroVector;
		float StartSize = 1.f;
		float Delay = 0.f;
		float Spins = 2.f;
		int32 Face = 1;
		int32 BouncesHeard = 0;
	};
	TArray<FDieFlight> Flights;
	/** Seconds since the last throw; < 0: nothing rolls */
	float RollClock = -1.f;
	bool bLanded = false;
	bool bChipsMoved = false;
	bool bDiceInHand = false;
	int32 SeenRollId = 0;

	/** A point on the cloth: from its middle towards the player, to his left (the croupier's right), above it */
	FVector Spot(float Forward, float Side, float Up = 0.f) const;
	static FQuat FaceUpQuat(int32 Face, float Yaw);
	void BuildParts();
	void PlaceDie(int32 Index, const FVector& At, const FQuat& Turn, float Size = 1.f);
	void LayDiceDown();
	void AnimateDice(float T);
	void ShakeDice(const ACH_Prisoner* Who);
	void DrawChips(float T);
	/** Everything that moves here; false: nothing left to do */
	bool DrawTable(float DeltaSeconds);
	const ACH_Prisoner* WhoShakes() const;
	void PlayAt(USoundBase* Sound, ERYProcSfx Fallback, const FVector& At, float Volume, float Pitch) const;
	FRYSoundThrottle Rattle;

	// ---- the local player
	void UpdateLean(float DeltaSeconds);
	/** Takes the lean out of his camera again, if it is still in there */
	void GiveCameraBack();
	TWeakObjectPtr<ACH_Prisoner> LocalPlayer;
	/** His camera, as long as any lean is left in it */
	TWeakObjectPtr<UCameraComponent> LeaningEye;
	FVector LeanNow = FVector::ZeroVector;
	FVector LeanWritten = FVector::ZeroVector;
	float LeanAlpha = 0.f;
	/** Seconds left in which his eyes turn to the cloth by themselves */
	float TurnLeft = 0.f;
	int32 StakeChoice = 0;
	/** The button is down / let go before the dice were shaken long enough / thrown, the answer is on its way */
	bool bShakingHere = false;
	bool bLetGo = false;
	bool bThrown = false;
	/** He has thrown in this session, so the last result is his */
	bool bHasResult = false;
	double ShakeStart = 0.0;
	double ThrownTime = 0.0;
};
