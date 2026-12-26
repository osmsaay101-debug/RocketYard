// Rocket Yard - G-08, G-109: the card table of the dorm, just for fun (no stake, no suspicion): Pisti for two or two against two,
// Batak with bidding for two to four, Batak two against two, and both with four cards to take up and bury (G-141).
//
// Played at the table itself: [F] sits down on a free stool, the right button changes the game before the deal, the left button deals
// and plays the card looked at, [F] / [E] / [Esc] gets up. The rules (FRYPistiGame, FRYBatakGame) run on the server only. What everybody
// may see is replicated here (FPistiShown: the cards on the table without the closed ones, how many cards each one holds, the turn); a hand
// goes to its owner alone, through his URYTactileComponent (COND_OwnerOnly), so no other client ever has it in memory.
#pragma once

#include "CoreMinimal.h"
#include "Activities/BatakRules.h"
#include "Activities/PistiRules.h"
#include "Activities/SeatedGameTable.h"
#include "PistiTable.generated.h"

class UInstancedStaticMeshComponent;

UENUM()
enum class EPistiPhase : uint8
{
	/** nobody has dealt: the deck lies in the middle */
	Open,
	Play,
	/** a deck is played out; the points stand until somebody deals again */
	Result
};

/** G-109: what is played at the card table */
UENUM()
enum class ERYCardGame : uint8
{
	Pisti,
	Batak,
	/** two against two */
	BatakPairs,
	/** G-141: three or four, with burying; the same two against two */
	BatakBury,
	BatakBuryPairs
};

/** What everybody round the table may see. No hand, no closed card and nothing of the deck's order is in here.
 *  A "side" counts together: two against two the seats opposite each other, otherwise everybody is a side of his own. */
USTRUCT()
struct FPistiShown
{
	GENERATED_BODY()

	UPROPERTY() ERYCardGame Kind = ERYCardGame::Pisti;
	UPROPERTY() EPistiPhase Phase = EPistiPhase::Open;
	/** Bit per stool: who plays this deck */
	UPROPERTY() uint8 Seats = 0;
	UPROPERTY() uint8 Dealer = 0;
	/** The stool whose turn it is */
	UPROPERTY() uint8 Turn = 0;

	/** Counters: another deck, another deal, another card played */
	UPROPERTY() uint8 Game = 0;
	UPROPERTY() uint8 Deals = 0;
	UPROPERTY() uint8 Move = 0;
	/** The last card played: from which stool, which card, what it did (Pisti: ERYPistiTake; Batak: 0, or 1 + the stool that takes the trick) */
	UPROPERTY() uint8 MoveSeat = 0;
	UPROPERTY() uint8 MoveCard = RYPisti::Closed;
	UPROPERTY() uint8 MoveTake = 0;

	UPROPERTY() uint8 Stock = RYPisti::NumCards;
	UPROPERTY() uint8 InHand[4] = { 0, 0, 0, 0 };
	/** Bottom to top; closed cards are RYPisti::Closed. Batak: the trick, in the order it was played from the stool Lead on */
	UPROPERTY() TArray<uint8> Pile;
	/** Per side: cards taken, pistis made */
	UPROPERTY() uint8 Taken[4] = { 0, 0, 0, 0 };
	UPROPERTY() uint8 Pistis[2] = { 0, 0 };
	/** Per side: the points of the finished deck */
	UPROPERTY() int16 Points[4] = { 0, 0, 0, 0 };
	/** G-153, per STOOL: what whoever sits there has collected in this match. It is his own: two partners may have different ones, the higher one counts */
	UPROPERTY() int16 Total[4] = { 0, 0, 0, 0 };
	/** Bit per stool: who has won the match with the last deck (0: it goes on) */
	UPROPERTY() uint8 Champion = 0;
	/** Bit per stool: somebody else sits there than the one who played the deck whose result is shown */
	UPROPERTY() uint8 Joined = 0;

	// ---- Batak
	/** ERYBatakStage */
	UPROPERTY() uint8 Stage = 0;
	/** The suit, 255: not named yet */
	UPROPERTY() uint8 Trump = 255;
	UPROPERTY() bool bBroken = false;
	/** The highest bid and the stool that made it (0 / 255: nobody yet), the lowest one possible now */
	UPROPERTY() uint8 Bid = 0;
	UPROPERTY() uint8 Bidder = 255;
	UPROPERTY() uint8 LowestBid = 0;
	/** Per stool: 255 nothing said yet, 0 passed */
	UPROPERTY() uint8 Said[4] = { 255, 255, 255, 255 };
	UPROPERTY() uint8 Lead = 0;
	/** G-141: how many the bidder has put away. Which ones: only the server knows, and he himself while he does it */
	UPROPERTY() uint8 Buried = 0;
	/** Tricks per side */
	UPROPERTY() uint8 Tricks[4] = { 0, 0, 0, 0 };

	/** Server time: from when the last cards lie, from when the next one may be played (or the next deck dealt), and when the server plays it itself */
	UPROPERTY() float LandedAt = 0.f;
	UPROPERTY() float ReadyAt = 0.f;
	UPROPERTY() float TurnEnd = 0.f;

	bool IsBatak() const { return Kind != ERYCardGame::Pisti; }
	bool IsBury() const { return Kind == ERYCardGame::BatakBury || Kind == ERYCardGame::BatakBuryPairs; }
};

UCLASS()
class ROCKETYARD_API APistiTable : public ASeatedGameTable
{
	GENERATED_BODY()

	friend class FRYPistiTableTest;

public:
	APistiTable();

	/** TactileServerChoice, instead of a card (0..51) */
	static constexpr int32 DealChoice = 1000;
	/** ERYCardGame (KindChoice + one of them: ASeatedGameTable) */
	static constexpr int32 NumKinds = 5;
	/** + tricks, 0: pass */
	static constexpr int32 BidChoice = 1100;
	/** + suit */
	static constexpr int32 TrumpChoice = 1200;
	/** The last buried card back into the hand */
	static constexpr int32 TakeBackChoice = 1300;
	/** In the cellblock's own space: in the yard before it */
	static const FVector YardSpot;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// IRYTactileStation
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	const FPistiShown& GetShown() const { return Shown; }

	/** Tools/Tests/test_g08_pisti.py: "phase seat turn move ready own strange": own = cards of the own hand with a face on this machine,
	 *  strange = cards of the other players this machine knows (0 on a client) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;

#if WITH_EDITOR
	/** For pictures in the editor (Tools/UE5/picture_yard_tables_g128.py), no game runs: a deck after so many moves, seen from a stool.
	 *  Buried 0..4: Batak with burying, so many are put away already (the last player buries) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void LayOutForPicture(bool bBatak, int32 Players, int32 Moves, int32 Seat, int32 Seed, int32 Buried = -1);
#endif

protected:
	/** Batak: the lowest bid with two, three and four players; how much less the dealer has to take when everybody passes */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 MinBidTwo = 7;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 MinBidThree = 7;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 MinBidFour = 5;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 ForcedLess = 1;
	/** G-141, three players with burying (16 cards each): the lowest bid, and who takes fewer tricks than this loses the bid too */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 MinBidBury = 8;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak") int32 LeastTricksBury = 2;
	/** For all four together, however often he takes one back */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak", meta = (ClampMin = "5.0")) float BurySeconds = 45.f;

	/** G-153: whoever has so many points first wins the match, and how long a result stands before anybody can deal it away */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Pisti", meta = (ClampMin = "1")) int32 PistiTarget = 51;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Batak", meta = (ClampMin = "1")) int32 BatakTarget = 51;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Pisti", meta = (ClampMin = "0.0")) float ResultSeconds = 4.f;

	/** All 52 cards, one draw call */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TObjectPtr<UInstancedStaticMeshComponent> CardMesh;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> PlaySounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> DealSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> ShuffleSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> TakeSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> PistiSound;
	/** G-140: the arm coming down, over the way of the card */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> PistiSwishSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> BurySounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> BuryDoneSound;
	/** The end of a match */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> MatchWonSound;

	/** What the others see of a player who puts a card down */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<UAnimSequence> PlayAnim;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FPistiShown Shown;

	UFUNCTION() void OnRep_Shown();

	// ASeatedGameTable
	virtual bool IsGameOn() const override { return Shown.Phase == EPistiPhase::Play; }
	virtual bool IsInHand(int32 Seat) const override { return Shown.Phase == EPistiPhase::Play && (Shown.Seats & (1 << Seat)) != 0; }
	virtual void SeatTaken(int32 Seat) override;
	virtual void SeatLeft(int32 Seat, const FString& Name) override;
	virtual int32 NumGameKinds() const override { return NumKinds; }
	virtual int32 GetGameKind() const override { return static_cast<int32>(Shown.Kind); }
	virtual const TCHAR* GameKindName(int32 Kind) const override;
	virtual void ChangeGameKind(int32 Kind) override;
	virtual FString ScoreLine() const override { return ScoresOf(Shown.Total, 0, INDEX_NONE); }
	virtual FString RulesText() const override;

private:
	// ---- server
	bool Deal(int32 Seat);
	void PlayCard(int32 Seat, uint8 Card, bool bByServer);
	/** Batak: a bid (0: pass) or the trump suit */
	void Speak(int32 Seat, int32 Number, bool bByServer);
	/** With burying: one card away, or the last one back */
	void BuryCard(int32 Seat, uint8 Card);
	void TakeBack(int32 Seat);
	static bool CanPlay(ERYCardGame Kind, int32 Players);
	void OnTurnTimeout();
	void EndDeck();
	/** The last card is played: the points, and whether that was the match */
	void FinishDeck();
	/** A new match: everybody has nothing */
	void ClearTotals();
	int32 Target() const { return Shown.IsBatak() ? BatakTarget : PistiTarget; }
	/** Copies what may be seen out of the rules, sends each hand to its owner alone and starts the clock of the next turn.
	 *  bSameClock: nobody has moved, somebody else came or went; whoever has the turn gets no new time for it */
	void Publish(bool bSameClock = false);
	int32 PlayerOfSeat(int32 Seat) const { return Order.IndexOfByKey(Seat); }

	FRYPistiGame Rules;
	FRYBatakGame Batak;
	/** The stools that play, in the order they play */
	TArray<int32> Order;

	// ---- every machine: the cards as they lie
	enum class EZone : uint8 { Stock, Hand, Pile, Taken };
	struct FCard
	{
		uint8 Id = RYPisti::Closed;
		EZone Zone = EZone::Stock;
		uint8 Whose = 0;
		/** Batak, on the table: which stool it came from */
		uint8 By = 0;
		FTransform Now;
		FTransform From;
		double Start = 0.0;
		float Seconds = 0.f;
		float Arc = 0.f;
		float Glow = 0.f;
		// what the instance has
		uint8 DrawnId = 254;
		float DrawnGlow = -1.f;
	};
	enum class EStep : uint8 { Gather, Shuffle, Deal, DealTable, Play, Land, Take, Sweep, LayOut, Bury, Press, Stow, MatchWon, Done };
	struct FStep
	{
		double At = 0.0;
		EStep What = EStep::Done;
		uint8 Whose = 0;
		uint8 Card = RYPisti::Closed;
		ERYPistiTake Take = ERYPistiTake::None;
	};

	/** Turns the difference between two replicated states into steps */
	void QueueSteps(const FPistiShown& Old);
	void DoStep(const FStep& Step);
	/** The cards at once where the state says they are (joining late, something was missed) */
	void SnapCards();
	bool CardsMatch() const;
	TArray<int32>& Zone(EZone Which, int32 Whose);
	const TArray<int32>& Zone(EZone Which, int32 Whose) const { return const_cast<APistiTable*>(this)->Zone(Which, Whose); }
	void MoveCard(int32 Index, EZone To, int32 Whose, float Seconds, float Arc);
	/** Gives the cards of the local player's hand their faces, as far as the server has sent them */
	void SyncOwnHand();
	void UpdateCards(float DeltaSeconds, bool bAtOnce);
	/** All 52, before they are put anywhere */
	void MakeCards();
	/** This stool's cards lie open before the eyes of whoever sits at this machine */
	bool SeesOwnFan(int32 Seat) const;
	bool bForPicture = false;
	FTransform HomeOf(const FCard& Card, int32 Place, int32 Count) const;
	/** The same without its size */
	FTransform PlaceOf(const FCard& Card, int32 Place, int32 Count) const;
	/** Four cards of Pisti or up to seventeen of Batak: how wide the own hand opens */
	float OwnFanRadius() const;
	FTransform FanCard(const FTransform& Fan, int32 Place, int32 Count, bool bOwn, float Lift) const;
	/** The fan of a hand in the table's space: the pivot under the cards, x up along the middle card, z towards the player */
	FTransform FanOf(int32 Seat) const;
	/** Which corner of the felt the deck / a side's cards lie on (corner k is to the right in front of stool k) */
	int32 TakenCorner(int32 Side) const;
	int32 StockCorner() const;
	FTransform CornerSpot(int32 Corner) const;
	bool IsInTeams() const;
	int32 NumSides() const;
	int32 SideOf(int32 Seat) const;
	/** What a side has collected: the most that anybody of it has. Nobody of it sits here any more: MIN_int16 */
	int32 SideTotal(int32 Side) const;
	/** Whoever sits there now played the deck that is shown */
	bool HasPlayed(int32 Seat) const { return (Shown.Seats & ~Shown.Joined & (1 << Seat)) != 0; }
	/** "Ali ve Can": who won the match */
	FString ChampionNames(int32 Me) const;
	/** The stool that plays Steps places after Seat */
	int32 SeatAfter(int32 Seat, int32 Steps) const;

	TArray<FCard> Cards;
	TArray<int32> StockZone;
	TArray<int32> HandZone[NumSeats];
	TArray<int32> PileZone;
	TArray<int32> TakenZone[NumSeats];
	TArray<FStep> Steps;
	double StepsEnd = 0.0;
	double SettledAt = 0.0;
	double ShuffleStart = -10.0;
	FPistiShown Seen;
	bool bSeenAny = false;

	// ---- the local player's own view
	/** The card under the pointer (index into Cards) */
	int32 Pointed = INDEX_NONE;
	/** Fan: his own, in the world. Before: the one pointed at until now */
	int32 CardUnder(const FRYTactileAim& At, const FTransform& Fan, int32 Before) const;
	/** Batak: the cards of the own hand he may play now */
	TArray<uint8> Playable;
	/** Batak: the number he would say now */
	int32 BidPick = 0;
	uint8 SentCard = RYPisti::Closed;
	double SentTime = -10.0;
	double PistiTime = -10.0;
	int32 PistiSide = 0;
	/** The four closed cards lie in the middle (or what is buried so far), not on the deck's corner */
	bool bMiddleOut = false;
	/** The hand as it came last, and the four he has just taken up: he sees which ones they are */
	TArray<uint8> Known;
	TArray<uint8> Fresh;
	bool IsFresh(const FCard& Card) const { return Card.Id != RYPisti::Closed && IsStage(ERYBatakStage::Bury) && Fresh.Contains(Card.Id); }
	bool IsMyTurn() const;
	bool IsStage(ERYBatakStage Stage) const { return Shown.IsBatak() && Shown.Phase == EPistiPhase::Play && Shown.Stage == static_cast<uint8>(Stage); }
	void BatakHud(int32 Me, FRYTactileHudState& Out) const;
};
