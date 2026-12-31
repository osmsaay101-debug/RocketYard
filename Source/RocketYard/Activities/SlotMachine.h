// Rocket Yard - G-09: one slot machine on the casino ship. [E] sits down on its stool (G-365), the left button pulls the lever, the right one
// changes the stake, [E] again gets up. The server takes the stake and draws the reels; the money comes when they stand still.
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "Tactile/RYTactileFX.h"
#include "SlotMachine.generated.h"

struct FSlotPayRow;

USTRUCT()
struct FSlotSpin
{
	GENERATED_BODY()

	UPROPERTY() uint8 Count = 0;
	/** Which picture of each reel is in front (RYCasino::SymbolAt) */
	UPROPERTY() uint8 Stops[3] = { 0, 3, 5 };
	UPROPERTY() int32 Stake = 0;
	/** What comes back, 0 = nothing */
	UPROPERTY() int32 Won = 0;
	/** Server time: an old spin is not turned again for a late joiner */
	UPROPERTY() double At = -100.0;
};

UCLASS()
class ROCKETYARD_API ASlotMachine : public ACasinoGame
{
	GENERATED_BODY()

public:
	ASlotMachine();

	// ---- G-365: he plays sitting (ACH_Prisoner::SitInSeat), everybody sees him on the stool
	/** The machine on whose stool he sits (null: none) */
	static ASlotMachine* SatOn(const ACH_Prisoner* Prisoner);
	/** His eyes from the seat point (X the way he faces) and how far they look down at first (degrees) */
	static FVector GetSeatEye();
	static float GetSeatViewPitch();
	/** Every machine: the ball of the lever, in the world, and which way the thumb of the right hand on it points; false: he does not pull */
	bool GetPull(FVector& OutAt, FVector& OutThumb) const;

	/** DT_SlotPays */
	static TArray<const FSlotPayRow*> Pays();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp

	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: "count stop0 stop1 stop2 stake won turning" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;

protected:
	friend class FRYSlotSeatTest;
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) override;
	virtual bool TickGame(float DeltaSeconds) override;
	virtual void ServerCutShort() override;
	virtual bool ServerWatch() override;

	UPROPERTY(ReplicatedUsing = OnRep_Spin)
	FSlotSpin Spin;
	UPROPERTY(Replicated)
	TObjectPtr<ACH_Prisoner> Player;

	UFUNCTION() void OnRep_Spin();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TArray<TObjectPtr<UStaticMeshComponent>> Reels;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Lever;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Siren;
	/** On the stool, the way he faces. Made in the constructor: a seat is replicated by name */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> SeatPoint;
	/** Only at the machine in the cash room: the others have theirs in SM_Boat_Casino_Games */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> OwnStool;

	UPROPERTY() TObjectPtr<USoundBase> LeverSound;
	UPROPERTY() TObjectPtr<USoundBase> TickSound;
	UPROPERTY() TObjectPtr<USoundBase> StopSound;
	UPROPERTY() TObjectPtr<USoundBase> WinSound;
	UPROPERTY() TObjectPtr<USoundBase> JackpotSound;

private:
	/** Seconds after the pull at which a reel stands still; the last one takes its time when the first two promise something */
	static double StopTime(const FSlotSpin& Of, int32 Reel);
	/** Server: the machine is free again, he stands beside the stool */
	void Release();
	/** Server: settles the spin that is still going on, once */
	void ServerPay();
	void SetReel(int32 Reel, float Pitch);

	/** Server: Spin is not settled yet, and whose it is */
	bool bOpenSpin = false;
	FCasinoPayee Payee;
	/** Server: when the player last did something */
	double LastAct = 0.0;

	// ---- every machine
	uint8 SeenCount = 0;
	float ReelFrom[3] = { 0.f, 0.f, 0.f };
	float ReelNow[3] = { 0.f, 0.f, 0.f };
	int32 Stopped = 3;
	bool bCheered = true;
	FRYSoundThrottle Ticks;

	// ---- the local player
	int32 StakeChoice = 1;
	double SentTime = -10.0;
};
