// Rocket Yard - G-08: the card table of the dorm: Pisti for two, or two against two, just for fun (no stake, no suspicion).
//
// Played at the table itself: [F] sits down on a free stool, the left button deals and plays the card looked at, [F] / [E] / [Esc]
// gets up. The rules (FRYPistiGame) run on the server only. What everybody may see is replicated here (FPistiShown: the pile
// without its closed cards, how many cards each one holds, the turn); a hand goes to its owner alone, through his
// URYTactileComponent (COND_OwnerOnly), so no other client ever has it in memory.
#pragma once

#include "CoreMinimal.h"
#include "Activities/PistiRules.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "Tactile/RYTactileStation.h"
#include "PistiTable.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;
class UAnimSequence;
class USoundBase;

UENUM()
enum class EPistiPhase : uint8
{
	/** nobody has dealt: the deck lies in the middle */
	Open,
	Play,
	/** a deck is played out; the points stand until somebody deals again */
	Result
};

/** What everybody round the table may see. No hand, no closed card and nothing of the deck's order is in here. */
USTRUCT()
struct FPistiShown
{
	GENERATED_BODY()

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
	/** The last card played: from which stool, which card, what it did (ERYPistiTake) */
	UPROPERTY() uint8 MoveSeat = 0;
	UPROPERTY() uint8 MoveCard = RYPisti::Closed;
	UPROPERTY() uint8 MoveTake = 0;

	UPROPERTY() uint8 Stock = RYPisti::NumCards;
	UPROPERTY() uint8 InHand[4] = { 0, 0, 0, 0 };
	/** Bottom to top; closed cards are RYPisti::Closed */
	UPROPERTY() TArray<uint8> Pile;
	/** Per side: cards taken, pistis made */
	UPROPERTY() uint8 Taken[2] = { 0, 0 };
	UPROPERTY() uint8 Pistis[2] = { 0, 0 };
	/** Per side: the points of the finished deck, and of all decks since these players sat down together */
	UPROPERTY() int16 Points[2] = { 0, 0 };
	UPROPERTY() int16 Total[2] = { 0, 0 };

	/** Server time: from when the next card may be played (the last ones have landed), and when the server plays it itself */
	UPROPERTY() float ReadyAt = 0.f;
	UPROPERTY() float TurnEnd = 0.f;
};

UCLASS()
class ROCKETYARD_API APistiTable : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

	friend class FRYPistiTableTest;

public:
	APistiTable();

	static constexpr int32 NumSeats = 4;
	/** TactileServerChoice: deal, instead of a card */
	static constexpr int32 DealChoice = 1000;
	/** In the cellblock's own space: cell 3 */
	static const FVector HouseSpot;

	/** The table whose stool the prisoner sits on (null: none) */
	static APistiTable* SatOn(const ACH_Prisoner* Prisoner);
	/** Seated: where the eyes are, from the stool's place on the floor, and how far down the view looks at first */
	static FVector GetSeatEye();
	static float GetSeatViewPitch() { return -38.f; }

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;

	// IInteractableInterface
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Ride; }

	// IRYTactileStation
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return 260.f; }
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	int32 SeatOf(const ACH_Prisoner* Prisoner) const;
	const FPistiShown& GetShown() const { return Shown; }

	/** Tools/Tests/test_g08_pisti.py: "phase seat turn move ready own strange": own = cards of the own hand with a face on this machine,
	 *  strange = cards of the other players this machine knows (0 on a client) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	FString GetTestState() const;

protected:
	/** Time for one card; who let it run out gets the short one until he plays himself again */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Pisti", meta = (ClampMin = "3.0"))
	float TurnSeconds = 25.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Pisti", meta = (ClampMin = "1.0"))
	float AwayTurnSeconds = 5.f;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TArray<TObjectPtr<UStaticMeshComponent>> Stools;

	/** Only for looking at a stool: nothing bumps into it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TArray<TObjectPtr<UBoxComponent>> StoolBoxes;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TArray<TObjectPtr<USceneComponent>> SeatPoints;

	/** All 52 cards, one draw call */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Pisti")
	TObjectPtr<UInstancedStaticMeshComponent> CardMesh;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> PlaySounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> DealSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> ShuffleSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> TakeSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> PistiSound;

	/** What the others see of a player who puts a card down */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<UAnimSequence> PlayAnim;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FPistiShown Shown;

	UPROPERTY(ReplicatedUsing = OnRep_Sitters)
	TObjectPtr<ACH_Prisoner> Sitters[4]; // NumSeats: the header tool wants the number

	UFUNCTION() void OnRep_Shown();
	UFUNCTION() void OnRep_Sitters();

private:
	// ---- server
	bool SitDown(ACH_Prisoner* Prisoner, APC_PrisonerController* Player);
	/** Frees the stool. In the middle of a deck that ends the deck for everybody. */
	void Leave(int32 Seat);
	void StandUp(ACH_Prisoner* Prisoner, int32 Seat) const;
	/** Whoever is no longer really there (gone, knocked out, carried off) is taken off his stool */
	void VacateLost();
	bool Deal(int32 Seat);
	void PlayCard(int32 Seat, uint8 Card, bool bByServer);
	void OnTurnTimeout();
	void EndDeck();
	/** Copies what may be seen out of the rules, sends each hand to its owner alone and starts the clock of the next turn */
	void Publish();
	void SendHands();
	float ServerNow() const;
	int32 NumSeated() const;
	int32 PlayerOfSeat(int32 Seat) const { return Order.IndexOfByKey(Seat); }
	void Tell(int32 Seat, const FString& Message) const;

	FRYPistiGame Rules;
	/** The stools that play, in the order they play */
	TArray<int32> Order;
	TWeakObjectPtr<APC_PrisonerController> SeatPlayer[NumSeats];
	bool bAway[NumSeats] = { false, false, false, false };
	FTimerHandle TurnTimer;
	FTimerHandle WatchTimer;

	// ---- every machine: the cards as they lie
	enum class EZone : uint8 { Stock, Hand, Pile, Taken };
	struct FCard
	{
		uint8 Id = RYPisti::Closed;
		EZone Zone = EZone::Stock;
		uint8 Whose = 0;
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
	enum class EStep : uint8 { Gather, Shuffle, Deal, DealTable, Play, Land, Take, Sweep, Done };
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
	/** True while one still moves */
	bool UpdateStools(float DeltaSeconds, bool bAtOnce);
	FTransform HomeOf(const FCard& Card, int32 Place, int32 Count) const;
	FTransform FanCard(const FTransform& Fan, int32 Place, int32 Count, bool bOwn, float Lift) const;
	/** The fan of a hand in the table's space: the pivot under the cards, x up along the middle card, z towards the player */
	FTransform FanOf(int32 Seat) const;
	/** The table seen from a stool: x away from the player, y to his right */
	static FTransform SeatFrame(int32 Seat);
	/** Which corner of the felt the deck / a side's cards lie on (corner k is to the right in front of stool k) */
	int32 TakenCorner(int32 Side) const;
	int32 StockCorner() const;
	FTransform CornerSpot(int32 Corner) const;
	int32 SideOf(int32 Seat) const;
	void WakeUp();
	void PlaySoundAt(USoundBase* Sound, const FVector& Local, float Volume) const;
	ACH_Prisoner* LocalPlayer() const { return LocalSitter.Get(); }

	TArray<FCard> Cards;
	TArray<int32> StockZone;
	TArray<int32> HandZone[NumSeats];
	TArray<int32> PileZone;
	TArray<int32> TakenZone[2];
	TArray<FStep> Steps;
	double StepsEnd = 0.0;
	double SettledAt = 0.0;
	double ShuffleStart = -10.0;
	FPistiShown Seen;
	bool bSeenAny = false;

	// ---- the local player's own view
	TWeakObjectPtr<ACH_Prisoner> LocalSitter;
	int32 LocalSeat = INDEX_NONE;
	/** The card looked at (index into Cards) */
	int32 Pointed = INDEX_NONE;
	uint8 SentCard = RYPisti::Closed;
	double SentTime = -10.0;
	double PistiTime = -10.0;
	int32 PistiSide = 0;
	bool IsMyTurn() const;
};
