// Rocket Yard - G-09: the roulette table on the casino ship (one zero), for everybody who stands round it at once. The first chip
// starts the clock; then the ball rolls. Look at a field and click = a chip on it; click on the wheel = ready, no more waiting.
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "RouletteTable.generated.h"

UENUM()
enum class ERoulettePhase : uint8
{
	/** no chip on the table */
	Open,
	Bets,
	Spin,
	/** the number is known, the croupier sweeps and pays */
	Result
};

USTRUCT()
struct FRouletteBet
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<ACH_Prisoner> Who;
	/** RYCasino: 0..36 the numbers, then rows, dozens and even chances */
	UPROPERTY() uint8 Field = 0;
	UPROPERTY() int32 Amount = 0;

	/** G-153, server only: whose chips these are, also when his body is gone */
	FCasinoPayee Payee;
};

USTRUCT()
struct FRouletteShown
{
	GENERATED_BODY()

	UPROPERTY() ERoulettePhase Phase = ERoulettePhase::Open;
	UPROPERTY() uint8 Round = 0;
	/** Where the ball lies or will lie. Known to the clients from the start of the spin, when no chip can move any more. */
	UPROPERTY() uint8 Number = 0;
	UPROPERTY() double SpinAt = -100.0;
	/** Server time: the bets close, the result is known, the table is free again */
	UPROPERTY() double PhaseEnd = 0.0;
	UPROPERTY() TArray<FRouletteBet> Bets;
};

UCLASS()
class ROCKETYARD_API ARouletteTable : public ACasinoTable
{
	GENERATED_BODY()

public:
	ARouletteTable();

	/** TactileServerChoice: Field + 100 * (index of the chip, or number of chips = take mine back), or ReadyChoice */
	static constexpr int32 ReadyChoice = 9000;
	static constexpr int32 MaxFieldsEach = 12;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual FText GetInteractPrompt_Implementation() const override;

	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: "phase round number bets total pointed" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;
	/** Tests: the middle of a field in the world */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FVector GetFieldSpot(int32 Field) const;

protected:
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) override;
	virtual bool TickGame(float DeltaSeconds) override;
	virtual void ServerCutShort() override;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FRouletteShown Shown;
	UFUNCTION() void OnRep_Shown();

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Rotor;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Ball;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Dolly;
	UPROPERTY() TObjectPtr<USoundBase> RollSound;
	UPROPERTY() TObjectPtr<USoundBase> DropSound;

private:
	// ---- server
	void ServerTick();
	void ServerSpin();
	void ServerSettle();
	/** The ship casts off or the night is over: chips that still lie there go back. Why: the first words of what is told */
	void ServerClose(const TCHAR* Why);
	struct FAccount
	{
		FCasinoPayee Payee;
		int32 Staked = 0;
		/** With Shown.Number */
		int32 Back = 0;
	};
	/** All chips of one player together */
	TArray<FAccount> Accounts() const;
	void Publish();
	int32 StakeOf(const ACH_Prisoner* Prisoner, int32 Field) const;
	TArray<TWeakObjectPtr<ACH_Prisoner>> Ready;

	// ---- every machine
	void PlaceWheel(double Now);
	void DrawTable(double Now);
	/** The croupier pays: chips jump up at the number, and whoever has won hears it */
	void Cheer() const;
	/** How the wheel stood when this round began */
	static float WheelStart(int32 Round);
	FVector OwnerSide(const ACH_Prisoner* Who) const;
	uint8 SeenRound = 0;
	ERoulettePhase SeenPhase = ERoulettePhase::Open;
	int32 SeenTotal = 0;
	int32 BallHits = 0;
	int32 SoundStep = 0;

	// ---- the local player
	/** The field looked at, OnWheel, or none */
	static constexpr int32 OnWheel = 1000;
	int32 Pointed = INDEX_NONE;
	bool bSaidReady = false;
	double SentTime = -10.0;
};
