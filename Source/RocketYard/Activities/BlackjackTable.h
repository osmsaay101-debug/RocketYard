// Rocket Yard - G-09: the blackjack table on the casino ship: up to eight players stand at their places and play against the croupier.
// The rules and the shoe (FRYBlackjack) are the server's alone; what lies open on the table is replicated, the croupier's closed
// card only as "closed".
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoGame.h"
#include "Activities/CasinoRules.h"
#include "BlackjackTable.generated.h"

UENUM()
enum class EBlackjackPhase : uint8
{
	Open,
	/** at least one stake lies there: the croupier waits a little for the others */
	Bets,
	Play,
	Result
};

/** One place, as everybody sees it */
USTRUCT()
struct FBlackjackPlace
{
	GENERATED_BODY()

	UPROPERTY() TObjectPtr<ACH_Prisoner> Who;
	UPROPERTY() int32 Bet = 0;
	/** ERYBlackjackHand */
	UPROPERTY() uint8 State = 0;
	/** Result: what comes back, the stake included */
	UPROPERTY() int32 Back = 0;
	UPROPERTY() TArray<uint8> Cards;

	/** G-153, server only: whose stake this is, also when his body is gone; and for how many seconds he has sat here without one */
	FCasinoPayee Payee;
	float Idle = 0.f;

	/** Somebody can sit down: a stake without a body belongs to a player who left in the middle of his hand */
	bool IsFree() const { return !Who && Bet <= 0; }
};

USTRUCT()
struct FBlackjackShown
{
	GENERATED_BODY()

	UPROPERTY() EBlackjackPhase Phase = EBlackjackPhase::Open;
	UPROPERTY() uint8 Round = 0;
	/** The shoe was shuffled before this round */
	UPROPERTY() bool bShuffled = false;
	/** The place whose turn it is, or -1 */
	UPROPERTY() int8 Turn = -1;
	/** Server time: the stakes close / the turn ends / the table is free again */
	UPROPERTY() double PhaseEnd = 0.0;
	/** FRYBlackjack::NumHands of them */
	UPROPERTY() TArray<FBlackjackPlace> Places;
	/** RYPisti::Closed for the closed one */
	UPROPERTY() TArray<uint8> House;
};

UCLASS()
class ROCKETYARD_API ABlackjackTable : public ACasinoTable
{
	GENERATED_BODY()

public:
	ABlackjackTable();

	static constexpr int32 NumPlaces = FRYBlackjack::NumHands;
	/** TactileServerChoice: 0.. = a chip of this kind, number of chips = take the stake back, or one of these */
	static constexpr int32 HitChoice = 100;
	static constexpr int32 StandChoice = 101;
	static constexpr int32 DoubleChoice = 102;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual FText GetInteractPrompt_Implementation() const override;

	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	/** Tests: "phase round turn place mine house bet back closed" for this machine's own player */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;
	/** Tests: a place's stake in the world */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FVector GetStakeSpot(int32 Place) const;

protected:
	virtual void ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner) override;
	virtual bool TickGame(float DeltaSeconds) override;
	virtual void ServerCutShort() override;
	virtual bool ServerWatch() override;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FBlackjackShown Shown;
	UFUNCTION() void OnRep_Shown();

	/** All cards of a round, one draw call (custom data: face, glow) */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UInstancedStaticMeshComponent> CardMesh;

	UPROPERTY() TArray<TObjectPtr<USoundBase>> DealSounds;
	UPROPERTY() TObjectPtr<USoundBase> TurnSound;
	UPROPERTY() TObjectPtr<USoundBase> ShuffleSound;

private:
	// ---- server
	void ServerTick();
	void ServerStart();
	/** CutHands: a bit for every hand that could not be played to its end; its stake goes back */
	void ServerSettle(uint32 CutHands = 0);
	/** Places nobody stands at any more are free again; a stake that was not played goes back. Why: the first words of what is told */
	void ServerFreePlaces(bool bAll, const TCHAR* Why = TEXT("Masadan kalktın,"));
	/** After a stake: when to deal */
	void ServerStakesChanged(bool bFirst);
	/** After a move or a card at NextStep: until when the turn runs. TurnBefore: whose it was. */
	void ServerSetClock(int32 TurnBefore);
	void Publish();
	FRYBlackjack Game;
	/** The last card has landed: from here on the next move counts */
	double NextStep = 0.0;
	/** G-153: whoever sits down or changes his chips puts the deal off, but not beyond this */
	double LatestDeal = 0.0;

	// ---- every machine
	int32 PlaceOf(const ACH_Prisoner* Prisoner) const;
	/** How many have a stake on the table */
	int32 NumStakes() const;
	/** The time for one turn: shorter the more hands are played */
	float TurnSeconds() const;
	/** G-153: how long a round with so many hands can take; none is begun that the ship would not wait for */
	static float RoundSeconds(int32 Hands);
	static FTransform PlaceFrame(int32 Place);
	static FVector StakePlace(int32 Place);

	static constexpr int32 HousePlace = NumPlaces;
	/** Lying and leaving ones together; nine hands lie with 30 to 50 cards */
	static constexpr int32 MaxCards = 96;
	struct FLyingCard
	{
		uint8 Id = 255;
		FTransform From;
		FTransform Now;
		double Start = 0.0;
		float Seconds = 0.f;
		float Arc = 0.f;
		bool bHeard = false;
	};
	FTransform HomeOf(int32 Place, int32 Index, int32 Num, bool bClosed) const;
	void SyncCards();
	/** True while one still moves */
	bool DrawCards();
	void DrawChips(double Now);
	TArray<FLyingCard> Lying[NumPlaces + 1];
	TArray<FLyingCard> Leaving;
	uint8 SeenRound = 0;
	EBlackjackPhase SeenPhase = EBlackjackPhase::Open;
	int32 SeenStakes = 0;
	int32 SoundStep = 0;

	// ---- the local player
	bool bOnStake = false;
	double SentTime = -10.0;
};
