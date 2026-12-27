// Rocket Yard - G-109: the okey table of the dorm, just for fun: plain okey (Düz Okey) and 101, for two to four.
//
// Played at the table itself: [F] sits down, the right button changes the game before the deal, the left button deals. Then the own tiles stand
// on the real rack: the left button takes the tile under the pointer and lets it go somewhere else on the rack, on the own discard corner
// (throws it away), in the middle or on a group on the table (101: lays it off). A click on the stock or on the
// neighbour's last tile takes one, a click on the middle of the table opens (101), the right button arranges the rack.
// G-234: the last tile finishes the hand wherever he throws it, into the middle or aside, and a click opens however his tiles stand on the rack.
//
// The rules (FRYOkeyGame) run on the server only. What everybody may see is replicated here (FOkeyShown); a hand goes to its owner alone, through
// his URYTactileComponent (COND_OwnerOnly). How he arranges his rack stays on his machine: the others see only how many tiles stand there.
//
// G-174: every machine draws the open tiles for its own player: upright, large and leaning towards him, wherever he sits. A finished hand takes the
// whole middle of the table. How full his own hand is stands right above his rack.
//
// G-208: nothing lies on anything else. What a player throws away lies flat and large in the corner on his right; all the groups of 101 lie row by row in one
// place in the middle, and the stock and the indicator beyond it. A group under the pointer rises and says what it is.
// G-209: the own tiles are larger and lie further back on the rack. Above them stand how full his hand is and whose turn it is, and three strips of tape:
// a click arranges the rack by colours, by runs and sets or by pairs.
#pragma once

#include "CoreMinimal.h"
#include "Activities/OkeyRules.h"
#include "Activities/SeatedGameTable.h"
#include "OkeyTable.generated.h"

class UInstancedStaticMeshComponent;
class UMaterialInterface;

UENUM()
enum class EOkeyPhase : uint8
{
	/** nobody has dealt: the tiles lie in the middle */
	Open,
	Play,
	/** a hand is over; its points stand until somebody deals again */
	Result
};

/** What somebody did last */
UENUM()
enum class EOkeyMove : uint8
{
	None,
	Draw,
	Take,
	GiveBack,
	Open,
	Add,
	Discard,
	Finish
};

USTRUCT()
struct FOkeyTiles
{
	GENERATED_BODY()

	UPROPERTY() TArray<uint8> Tiles;
};

/** A run, a set or a pair on the table */
USTRUCT()
struct FOkeyMeldShown
{
	GENERATED_BODY()

	/** The stool */
	UPROPERTY() uint8 Owner = 0;
	UPROPERTY() bool bPair = false;
	UPROPERTY() TArray<uint8> Tiles;
};

/** What everybody round the table may see. No hand and nothing of the stock's order is in here. */
USTRUCT()
struct FOkeyShown
{
	GENERATED_BODY()

	/** 101 instead of plain okey */
	UPROPERTY() bool bHundred = false;
	UPROPERTY() EOkeyPhase Phase = EOkeyPhase::Open;
	/** Bit per stool: who plays this hand */
	UPROPERTY() uint8 Seats = 0;
	UPROPERTY() uint8 Dealer = 0;
	/** The stool whose turn it is, and whether he still has to take a tile */
	UPROPERTY() uint8 Turn = 0;
	UPROPERTY() bool bMustDraw = false;

	/** Counters: another hand, another move */
	UPROPERTY() uint8 Game = 0;
	UPROPERTY() uint8 Move = 0;
	UPROPERTY() EOkeyMove MoveKind = EOkeyMove::None;
	UPROPERTY() uint8 MoveSeat = 0;
	/** The tile of the last move, if everybody saw it */
	UPROPERTY() uint8 MoveTile = RYOkey::Closed;

	UPROPERTY() uint8 Stock = 0;
	UPROPERTY() uint8 Indicator = RYOkey::Closed;
	UPROPERTY() uint8 InHand[4] = { 0, 0, 0, 0 };
	/** Per stool: what he threw away and nobody took, bottom to top */
	UPROPERTY() FOkeyTiles Thrown[4];
	/** 101: what lies on the table. Plain okey: the winner's hand */
	UPROPERTY() TArray<FOkeyMeldShown> Melds;
	/** 101, bit per stool: has opened, and with pairs */
	UPROPERTY() uint8 Opened = 0;
	UPROPERTY() uint8 Pairs = 0;
	/** 101: the tile from the left that has to be used in this turn */
	UPROPERTY() uint8 Taken = RYOkey::Closed;

	/** The stool that finished (255: nobody, the stock ran out) */
	UPROPERTY() uint8 Winner = 255;
	UPROPERTY() bool bDouble = false;
	/** Per stool: 101's penalties of this hand, the points of a finished hand, and what stands so far (plain okey counts down) */
	UPROPERTY() int16 Penalty[4] = { 0, 0, 0, 0 };
	UPROPERTY() int16 Points[4] = { 0, 0, 0, 0 };
	UPROPERTY() int16 Total[4] = { 0, 0, 0, 0 };
	/** The match is over (plain okey: somebody has no points left; 101: the last hand is played). The next hand starts a new one */
	UPROPERTY() bool bCountOver = false;
	/** G-153: hands finished in this match */
	UPROPERTY() uint8 Hands = 0;
	/** Bit per stool: somebody else sits there than the one who played the hand whose result is shown */
	UPROPERTY() uint8 Joined = 0;
	/** Bit per stool: who has won the match */
	UPROPERTY() uint8 Champion = 0;

	/** Server time: from when the next move counts (the tiles have landed), and when the server plays itself */
	UPROPERTY() float ReadyAt = 0.f;
	UPROPERTY() float TurnEnd = 0.f;
	UPROPERTY() float TurnWhole = 0.f;
};

UCLASS()
class ROCKETYARD_API AOkeyTable : public ASeatedGameTable
{
	GENERATED_BODY()

	friend class FRYOkeyTableTest;
	friend class FRYOkeyOpenedTest;

public:
	AOkeyTable();

	// TactileServerChoice
	/** + tile: throw it away; G-234: if he can finish with it he does */
	static constexpr int32 DiscardChoice = 0;
	/** + tile: finish with it */
	static constexpr int32 FinishChoice = 200;
	static constexpr int32 DealChoice = 1000;
	static constexpr int32 DrawChoice = 1001;
	static constexpr int32 TakeChoice = 1002;
	static constexpr int32 GiveBackChoice = 1003;
	/** + group * 200 + tile: 101, lay a tile off */
	static constexpr int32 AddChoice = 10000;
	/** In the cellblock's own space: in the yard before it, beside the card table */
	static const FVector YardSpot;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	// IRYTactileStation
	virtual void TactileServerChoice(APC_PrisonerController* PC, int32 Choice) override;
	/** 101: the groups he lays down: how many tiles, the tiles, how many tiles ... */
	virtual void TactileServerLayout(APC_PrisonerController* PC, const TArray<uint8>& Layout) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual bool TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up) override;
	virtual bool TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const override;

	const FOkeyShown& GetShown() const { return Shown; }

#if WITH_EDITOR
	/** For pictures in the editor (Tools/UE5/picture_yard_tables_g128.py), no game runs: a hand after so many turns, seen from a stool */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void LayOutForPicture(bool bHundred, int32 Players, int32 Turns, int32 Seat, int32 Seed);

	/** For tests in the editor, server, between two hands: deals one that whoever sits on this stool can lay on the table at once, and it is his turn.
	 *  Returns the tile he finishes with (101: the one he throws away after opening); -1: no hand */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	int32 DealForTest(bool bHundred, int32 Seat);

	/** This machine: how many open tiles lie on the table, how large the smallest of them is, and the face of the first one ("4 1.50 9"), for tests */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	FString GetOpenState() const;
#endif

protected:
	/** 101: a whole hand of tiles to think about; plain okey uses TurnSeconds */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey", meta = (ClampMin = "3.0")) float HundredTurnSeconds = 60.f;
	/** A hand is over: so long nobody can deal or change the game. G-174: long enough to read all that lies open (it was 4) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey", meta = (ClampMin = "0.0")) float ResultSeconds = 8.f;
	/** Plain okey: everybody starts with this many and loses some with every hand he does not win */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 StartPoints = 20;
	/** G-153, 101: a match is so many hands, the fewest points win it */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey", meta = (ClampMin = "1")) int32 HundredHands = 5;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 WinPoints = 2;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 DoubleWinPoints = 4;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 IndicatorPoints = 1;
	/** 101: to open, runs and sets of this sum or this many pairs */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 OpenSum = 101;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 OpenPairs = 5;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Okey") int32 PenaltyPoints = 101;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Okey")
	TArray<TObjectPtr<UStaticMeshComponent>> Racks;

	/** All 106 tiles, one draw call */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Okey")
	TObjectPtr<UInstancedStaticMeshComponent> TileMesh;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> TileSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TArray<TObjectPtr<USoundBase>> DrawSounds;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> ShuffleSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> OpenSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<USoundBase> WinSound;

	/** What the others see of a player who puts a tile down */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|FX") TObjectPtr<UAnimSequence> PlayAnim;

	UPROPERTY(ReplicatedUsing = OnRep_Shown)
	FOkeyShown Shown;

	UFUNCTION() void OnRep_Shown();

	// ASeatedGameTable
	virtual bool IsGameOn() const override { return Shown.Phase == EOkeyPhase::Play; }
	virtual bool IsInHand(int32 Seat) const override { return Shown.Phase == EOkeyPhase::Play && (Shown.Seats & (1 << Seat)) != 0; }
	virtual void SeatTaken(int32 Seat) override;
	virtual void SeatLeft(int32 Seat, const FString& Name) override;
	/** 0 plain okey, 1 101 */
	virtual int32 NumGameKinds() const override { return 2; }
	virtual int32 GetGameKind() const override { return Shown.bHundred ? 1 : 0; }
	virtual const TCHAR* GameKindName(int32 Kind) const override { return Kind == 1 ? TEXT("101") : TEXT("Düz okey"); }
	virtual void ChangeGameKind(int32 Kind) override;
	virtual FString ScoreLine() const override { return ScoresOf(Shown.Total, FirstTotal(), INDEX_NONE); }
	virtual FString RulesText() const override;

private:
	// ---- server
	bool Deal(int32 Seat);
#if WITH_EDITOR
	/** For tests, right after Deal: whoever sits there has these tiles and the turn. Returns the last one of them */
	int32 DealKnown(int32 Seat, const TArray<uint8>& Hand);
#endif
	/** After a move of the rules: tells him why not, or everybody what happened */
	void Moved(int32 Seat, EOkeyMove Kind, uint8 Tile, ERYOkeyNo Result, bool bByServer = false);
	void OnTurnTimeout();
	void EndHand();
	/** The last tile is thrown: the points, and whether that was the match */
	void FinishHand();
	/** A new match: everybody starts again */
	void ClearTotals();
	/** What everybody starts a match with, and what somebody has who sits down in one: whoever missed a hand is not better off than those who played */
	int32 FirstTotal() const { return Shown.bHundred ? 0 : StartPoints; }
	int32 TotalOnJoining(int32 Seat) { return JoinCount(Seat, FirstTotal(), Shown.bHundred ? 1 : -1); }
	/** Whoever sits there now played the hand that is shown */
	bool HasPlayed(int32 Seat) const { return (Shown.Seats & ~Shown.Joined & (1 << Seat)) != 0; }
	FString ChampionNames(int32 Me) const;
	/** Copies what may be seen out of the rules and sends each hand to its owner alone */
	void Publish(bool bNewTurn);
	/** The clock of whoever's turn it is, from in so many seconds on */
	void StartClock(float Busy);
	int32 PlayerOfSeat(int32 Seat) const { return Order.IndexOfByKey(Seat); }

	FRYOkeyGame Rules;
	/** The stools that play, in the order they play */
	TArray<int32> Order;

	// ---- every machine: the tiles as they lie
	enum class EZone : uint8
	{
		/** face down in the middle */
		Stock,
		/** on a rack: the place is the slot */
		Rack,
		/** thrown away by a stool */
		Thrown,
		/** Whose: the group */
		Meld,
		/** 0 the indicator, 1 the tile somebody finished with */
		Middle
	};
	struct FTile
	{
		uint8 Id = RYOkey::Closed;
		EZone Zone = EZone::Stock;
		uint8 Whose = 0;
		uint8 Place = 0;
		FTransform Now;
		FTransform From;
		double Start = 0.0;
		float Seconds = 0.f;
		float Arc = 0.f;
		float Glow = 0.f;
		/** When it was laid open on the table */
		double Laid = -100.0;
		// what the instance has
		uint8 DrawnFace = 254;
		float DrawnGlow = -1.f;
		float DrawnRead = -1.f;
	};
	struct FWant
	{
		EZone Zone = EZone::Stock;
		uint8 Whose = 0;
		uint8 Place = 0;
		uint8 Id = RYOkey::Closed;
	};

	/** Where every tile belongs by the replicated state and the own rack */
	void WantedTiles(TArray<FWant>& Out) const;
	/** Sends every tile that is not where it belongs on its way. bDealing: one after the other */
	void Settle(bool bDealing, bool bAtOnce);
	void UpdateTiles(float DeltaSeconds, bool bAtOnce);
	/** All 106, where the state wants them */
	void MakeTiles();
	FTransform HomeOf(const FTile& Tile) const;
	/** Flat on the table, upright for whoever sits at this machine */
	FTransform Flat(const FVector& At, float ExtraYaw = 0.f, bool bFaceDown = false) const;
	/** G-174: larger, and leaning towards him so that he reads it from where he sits. At: under the middle of the tile, as high as its lower edge */
	FTransform Raised(const FVector& At, float Scale, float Tilt, float ExtraYaw = 0.f) const;
	/** G-208: thrown away: flat, large and not thicker than the others, so that the pile stays low */
	FTransform Dropped(const FVector& At, float ExtraYaw = 0.f) const;
	int32 ViewSeat() const { return LocalSeat != INDEX_NONE ? LocalSeat : 0; }
	/** G-174: the rack of a stool in the table's space. His own is larger on the machine of whoever sits there, and lies further back (G-209); for the
	 *  others it is as it is */
	FTransform RackFrame(int32 Seat) const;
	void PlaceRacks();
	/** Plain okey is over and the winner's hand lies open in the middle */
	bool IsLaidOpen() const { return Shown.Phase == EOkeyPhase::Result && !Shown.bHundred && Shown.Winner != 255 && Shown.Melds.Num() > 0; }
	/** G-208: the groups of 101 and a finished hand need the middle: the stock and the indicator lie beyond it */
	bool IsStockFar() const { return IsLaidOpen() || (Shown.bHundred && Shown.Phase != EOkeyPhase::Open); }
	/** Both in the table's space: the lower edge of a tile's back on a rack, and how a tile stands there */
	static FVector SlotEdge(int32 Row, int32 Column);
	static FTransform SlotSpot(int32 Slot);
	/** G-208: the place in the middle where all that is laid down lies, in the space of the local player's stool: x away from him, y to his right */
	static FBox2D MeldField();
	/** Recomputes where the groups lie (the middle of each one's first tile, in the same space) */
	void LayOutMelds();
	/** Thrown away, one on top of the other: where the tile lies that so many lie under */
	FVector ThrownSpot(int32 Seat, int32 Place, int32 Count) const;
	int32 NumThrown(int32 Seat) const { return Shown.Thrown[Seat & 3].Tiles.Num(); }
	/** He looks at the thrown tiles of a stool, however high they are */
	bool IsAtThrown(int32 Seat, const FVector& Eye, const FVector& Dir) const;
	/** Or at the stock, as it is seen: its stacks stand up from the cloth */
	bool IsAtStock(const FVector& Eye, const FVector& Dir) const;
	int32 LeftOf(int32 Seat) const;

	TArray<FTile> Tiles;
	/** G-174: a group, or the part of a long one that lies in one row, as the player of this machine sees it */
	struct FMeldPiece
	{
		int32 Meld = 0;
		/** Its tiles From to From + Num - 1 */
		int32 From = 0;
		int32 Num = 0;
		/** The middle of the lower edge of its first tile: x away from him, y to his right */
		FVector2D First = FVector2D::ZeroVector;
		/** How large the tiles are, and how far they lean towards him (degrees) */
		float Scale = 1.f;
		float Tilt = 0.f;
	};
	TArray<FMeldPiece> MeldPieces;
	/** Lays groups of so many tiles into a part of the table, as large and as upright as they fit there: from left to right and from the far side to the
	 *  near one, as one reads, and no row hides another one from Eye (x: where he sits, y: how high above the cloth). A long group goes on in the next
	 *  row. bMiddle: in the middle of the area; otherwise from its far left corner on. FMeldPiece::Meld is the place in Sizes. */
	static TArray<FMeldPiece> LayOpen(const TArray<int32>& Sizes, const FBox2D& Area, const FVector2D& Eye, float MaxScale, float MaxTilt, bool bMiddle);
	/** When the dealt tiles leave the stock (0: nothing waits) */
	double DealAt = 0.0;
	double ShuffleStart = -10.0;
	double SettledAt = 0.0;
	FOkeyShown Seen;
	bool bSeenAny = false;

	// ---- the local player's own view
	/** G-209: 22 tiles and six holes; a run of thirteen fits (it was 15, too long for the larger tiles between the tea and the neighbour's ashtray) */
	static constexpr int32 RowSlots = 14;
	static constexpr int32 NumSlots = RowSlots * 2;
	enum class EAim : uint8 { Nothing, Slot, Stock, Left, OwnThrown, Meld, OwnArea, Middle };
	/** How the rack can be arranged. G-214: the right button does one after the other */
	enum class ESort : uint8 { Colours, Runs, Pairs };

	/** Brings the rack in line with the hand the server sent. True: something changed */
	bool SyncRack();
	void ArrangeRack(ESort How);
	/** Puts a tile that is on the rack to another slot; the ones there move over */
	void MoveOnRack(uint8 Tile, int32 Slot);
	/** The groups that stand together on the rack (neighbours without a hole), and what they are worth */
	void ReadRack();
	EAim FindAim(const FRYTactileAim& Aim, int32& OutIndex, FVector& OutSpot) const;
	bool IsMyTurn() const;
	bool CanOpen() const;
	/** G-234, 101: what a click on the middle lays down now: the groups as he has arranged them, or else the best ones there are in his hand. One tile
	 *  stays for the throw. False: nothing he may lay down */
	bool FindOpening(TArray<FRYOkeyGame::FGroup>& Out) const;
	/** Takes one tile, or one group, out of groups that use up the whole hand; Need = what they have to be worth after that */
	bool KeepOneTile(TArray<FRYOkeyGame::FGroup>& Groups, bool bPairs, int32 Need) const;
	/** Without anything to lay down: what he has, so that the server tells him why not */
	void SendOpen();
	TArray<uint8> TilesOnRack() const;
	/** G-234: he holds a tile over the middle of the table */
	bool IsOverMiddle() const { return AimAt == EAim::Middle || AimAt == EAim::OwnArea || AimAt == EAim::Meld; }
	void DropHeld();
	static FString TileName(uint8 Face);

	/** Slot 0..13 the front row from the left, 14..27 the back row */
	uint8 Rack[NumSlots];
	ESort NextSort = ESort::Runs;
	TArray<FRYOkeyGame::FGroup> RackRuns;
	TArray<FRYOkeyGame::FGroup> RackPairs;
	int32 RackSum = 0;
	/** G-234, 101: the best groups in his hand, however it stands on the rack */
	TArray<FRYOkeyGame::FGroup> BestRuns;
	TArray<FRYOkeyGame::FGroup> BestPairs;
	int32 BestSum = 0;
	/** G-174: how full his hand is and whose turn it is, for the note above his rack; or what the group under the pointer is (G-208) */
	void HandNote(int32 Me, FRYTactileHudState& Out) const;
	/** "Mavi 7-8-9", "7 Kırmızı-Mavi-Sarı", "Mavi 7 çifti" */
	static FString MeldName(const FOkeyMeldShown& Meld, uint8 Indicator);
	/** The tile in the hand, and where it would go */
	uint8 Held = RYOkey::Closed;
	/** G-234: he is through when he throws that one */
	bool bHeldEnds = false;
	EAim AimAt = EAim::Nothing;
	int32 AimIndex = INDEX_NONE;
	/** Table space */
	FVector AimSpot = FVector::ZeroVector;
	/** Sent, the server has not answered yet */
	uint8 SentTile = RYOkey::Closed;
	double SentTime = -10.0;
};
