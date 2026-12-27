// Rocket Yard - G-109: the rules of Okey: the plain game (15 tiles, the whole hand at once) and 101 (22 tiles, opening on the table).
// Plain C++ without actors, so that the server runs them and a test can play whole games. Only the server ever has a FRYOkeyGame:
// it holds every hand and the stock. The static helpers work on one player's own tiles and are used on his machine too (hints,
// arranging the rack); the server never trusts their result, it asks its own game.
#pragma once

#include "CoreMinimal.h"

/** A tile is 0..105: copy * 52 + colour * 13 + (number - 1) for the 104 numbered ones, 104 and 105 are the two false jokers.
 *  Colours: 0 red, 1 black, 2 blue, 3 yellow. A face is what is drawn on it: colour * 13 + (number - 1), 52 the false joker, 53 blank. */
namespace RYOkey
{
	constexpr uint8 NumTiles = 106;
	/** A tile whose face nobody may know */
	constexpr uint8 Closed = 255;
	constexpr uint8 FalseFace = 52;
	constexpr uint8 BlankFace = 53;

	inline uint8 Make(int32 Colour, int32 Number, int32 Copy = 0) { return static_cast<uint8>(Copy * 52 + Colour * 13 + Number - 1); }
	inline bool IsFalseJoker(uint8 Tile) { return Tile == 104 || Tile == 105; }
	inline uint8 FaceOf(uint8 Tile) { return Tile < 104 ? Tile % 52 : Tile < NumTiles ? FalseFace : BlankFace; }
	inline int32 ColourOfFace(uint8 Face) { return Face / 13; }
	inline int32 NumberOfFace(uint8 Face) { return Face % 13 + 1; }
	/** The face of the okey: the indicator's colour, the next number (1 after 13) */
	inline uint8 OkeyFace(uint8 Indicator)
	{
		const uint8 Face = FaceOf(Indicator);
		return Face >= FalseFace ? BlankFace : static_cast<uint8>(Face / 13 * 13 + (Face % 13 + 1) % 13);
	}
	/** The real okey: stands for any tile. The false joker stands for the okey's own number and colour only. */
	inline bool IsOkey(uint8 Tile, uint8 Indicator) { return Tile < 104 && FaceOf(Tile) == OkeyFace(Indicator); }
}

enum class ERYOkeyMode : uint8
{
	Plain,
	Hundred
};

/** Why something is not possible */
enum class ERYOkeyNo : uint8
{
	Yes,
	/** not his turn, or no game */
	NotYourTurn,
	/** a tile has to come in first */
	DrawFirst,
	/** he has his tile already */
	AlreadyDrawn,
	/** he does not hold that tile */
	NotYours,
	/** nothing there to take */
	NothingThere,
	/** Hundred: one of the groups is neither run, set nor pair, or pairs and runs are mixed */
	NotAGroup,
	/** Hundred: less than 101, or fewer than five pairs */
	TooLittle,
	/** Hundred: the tile taken from the left has to be used in this turn, or given back */
	UseTaken,
	/** Hundred: one tile has to stay for the discard */
	KeepOne,
	/** Hundred: only who has opened may do that */
	OpenFirst,
	/** Hundred: the tile does not fit there */
	DoesNotFit,
	/** The other tiles are not all in groups */
	NotFinished
};

/** What everything is worth */
struct FRYOkeyPoints
{
	// ---- plain: what everybody else loses
	int32 Win = 2;
	/** finished with the okey as the last tile, or with seven pairs; both together double again */
	int32 DoubleWin = 4;
	/** the twin of the indicator in the dealt hand */
	int32 ShownIndicator = 1;

	// ---- 101: the lower the better
	int32 OpenSum = 101;
	int32 OpenPairs = 5;
	int32 Finish = -101;
	int32 NotOpened = 202;
	/** an okey still in the hand at the end */
	int32 OkeyLeft = 101;
	/** an okey thrown away without finishing, or a tile that fits on the table */
	int32 Penalty = 101;
};

/** 101: a run, a set or a pair on the table; a run's tiles in order. */
struct FRYOkeyMeld
{
	/** The player who laid it down (0..N-1) */
	uint8 Owner = 0;
	bool bPair = false;
	TArray<uint8> Tiles;
};

/**
 * One hand from the deal to the last tile. Players sit in order 0..N-1 (2 to 4) and play in that order; "left" of a player is the one before him.
 *
 * A turn: one tile comes in (DrawStock or TakeLeft; the one who begins has it already), in 101 then any number of Open / AddTo, then one
 * goes out (Discard, or Finish; Throw is whichever it is). No function changes anything when it does not return Yes.
 *
 * Runs: three or more following numbers of one colour. Plain: 12-13-1 counts, 13-1-2 does not. 101: 1 is only the lowest number.
 * Sets: three or four times the same number, every colour once. Pairs: two equal tiles. An okey may stand for any tile in them,
 * a false joker is the okey's own number and colour.
 */
class ROCKETYARD_API FRYOkeyGame
{
public:
	using FGroup = TArray<uint8>;

	/** Deals 14 (plain) or 21 (101) tiles each and one more to First, and turns the indicator up. Random returns any 32 random bits. */
	bool Start(ERYOkeyMode InMode, int32 InPlayers, int32 First, TFunctionRef<uint32()> Random, const FRYOkeyPoints& InPoints = FRYOkeyPoints());
	/** The same with the tiles in a known order, the next one last (tests): all of First's tiles, all of the next player's ..., the indicator
	 *  (a false joker there goes under the stock and the next tile is turned up), then the stock. */
	bool StartWith(ERYOkeyMode InMode, int32 InPlayers, int32 First, const TArray<uint8>& InTiles, const FRYOkeyPoints& InPoints = FRYOkeyPoints());

	ERYOkeyNo DrawStock(int32 Player);
	/** The last tile the player before him threw away. 101: it has to be laid down in this turn (Open, AddTo) or given back. */
	ERYOkeyNo TakeLeft(int32 Player);
	/** 101: puts that tile back, as long as it is still in his hand and nothing was laid down since; he may draw from the stock then */
	ERYOkeyNo GiveBack(int32 Player);
	/** 101: lays groups down. The first time runs and sets of at least 101 together, or at least five pairs (not both); a player who opened
	 *  with pairs lays down only pairs afterwards, the others only runs and sets. A run's tiles may come in any order, the okeys fill the holes. */
	ERYOkeyNo Open(int32 Player, const TArray<FGroup>& Groups);
	/** 101, after opening: one tile to a run (either end) or a set of three on the table, no matter whose. Not to pairs. */
	ERYOkeyNo AddTo(int32 Player, int32 Meld, uint8 Tile);
	/** Ends the turn. 101: with the last tile that finishes the hand. The stock empty after it: the hand ends without a winner. */
	ERYOkeyNo Discard(int32 Player, uint8 Tile);
	/** Throws Tile away and shows the others. Plain: all fourteen in runs and sets, or seven pairs. G-234, 101: all that is left in his hand, in runs and
	 *  sets or, if he opened with those, in pairs: it is laid down as by Open, so whoever has not opened yet needs his 101 */
	ERYOkeyNo Finish(int32 Player, uint8 Tile);
	/** G-234: a player throws that tile away, no matter where to: when he can finish with it he does, else it is a Discard */
	ERYOkeyNo Throw(int32 Player, uint8 Tile, bool& bOutFinished);

	/** For somebody who stops playing in the middle of his turn, 101: lays the tile he took from the left down somewhere, when it cannot be given
	 *  back any more. That is always possible: Open and AddTo refuse whatever would leave it over. */
	bool UseTaken(int32 Player);

	/** What the server throws away for somebody who does not play: something that helps him least, never an okey while he has something else,
	 *  in 101 never a tile that would cost him the penalty if there is another one */
	uint8 PickDiscard(int32 Player) const;

	bool IsRunning() const { return Players > 0 && !bOver; }
	bool IsOver() const { return bOver; }
	ERYOkeyMode GetMode() const { return Mode; }
	int32 GetPlayers() const { return Players; }
	int32 GetTurn() const { return Turn; }
	/** The player whose turn it is still has to take a tile */
	bool MustDraw() const { return bMustDraw; }
	const TArray<uint8>& GetHand(int32 Player) const { return Hands[Player]; }
	int32 GetStock() const { return Stock.Num(); }
	uint8 GetIndicator() const { return Indicator; }
	/** What a player threw away and nobody took, bottom to top */
	const TArray<uint8>& GetDiscards(int32 Player) const { return Discards[Player]; }
	const TArray<FRYOkeyMeld>& GetMelds() const { return Melds; }
	bool HasOpened(int32 Player) const { return bOpened[Player]; }
	bool OpenedWithPairs(int32 Player) const { return bPairs[Player]; }
	/** 101: the tile taken from the left in this turn and not used yet (Closed: none) */
	uint8 GetTaken() const { return Taken; }
	/** -1: the stock ran out */
	int32 GetWinner() const { return Winner; }
	/** The finish counts double (okey as the last tile, seven pairs; 101 also: all at once without having opened before) */
	bool IsDoubleFinish() const { return bDoubleFinish; }
	/** Plain, after Finish: the groups the winner's tiles make */
	const TArray<FGroup>& GetWinningGroups() const { return WinningGroups; }
	/** Plain: who got the twin of the indicator dealt (-1: nobody) */
	int32 GetIndicatorHolder() const { return IndicatorHolder; }
	/** 101: penalties of this hand so far; plain: what the shown indicator cost him */
	int32 GetPenalty(int32 Player) const { return Penalties[Player]; }
	/** What this hand is worth for a player, when it is over. Plain: 0 for the winner, below 0 for the others. 101: the lower the better.
	 *  With the penalties. While the hand is running: the penalties alone. */
	int32 GetPoints(int32 Player) const;

	// ---- for one player's own tiles, on his machine too

	/** What a run or set is worth (the okey counts as the tile it stands for); 0: it is neither. The tiles in any order. */
	static int32 SumOf(ERYOkeyMode InMode, const FGroup& Group, uint8 InIndicator);
	static bool IsPair(const FGroup& Group, uint8 InIndicator);
	/** The tiles of a run in order with the okeys in their holes, of a set by colour. False: it is neither. */
	static bool Order(ERYOkeyMode InMode, FGroup& Group, uint8 InIndicator);
	/** The best groups in a hand, nothing twice, every group ordered. bWantPairs: as many pairs as possible. Otherwise plain: as many tiles as
	 *  possible in runs and sets; 101: the highest sum. Rest: what is left, by colour and number. Called when a hand changes, so it has to be
	 *  quick (a few milliseconds at most with 22 tiles and two okeys). */
	static void Arrange(ERYOkeyMode InMode, const TArray<uint8>& Hand, uint8 InIndicator, bool bWantPairs, TArray<FGroup>& OutGroups, TArray<uint8>& OutRest);
	/** Plain: the tile to throw into the middle so that the other fourteen finish (Closed: not possible). The okey if that works too: it counts double. */
	static uint8 FindFinish(const TArray<uint8>& Fifteen, uint8 InIndicator);
	/** G-234: whoever throws Tile out of this hand is through (see Finish). bOpened, bWithPairs, MinSum: 101 only */
	static bool CanFinish(ERYOkeyMode InMode, const TArray<uint8>& Hand, uint8 Tile, uint8 InIndicator, bool bOpened, bool bWithPairs, int32 MinSum);
	/** 101: the tile fits on that run or set; bOutFront: at its low end */
	static bool Fits(const FRYOkeyMeld& Meld, uint8 Tile, uint8 InIndicator, bool& bOutFront);

private:
	/** Yes: a hand of that kind runs, it is his turn and he has his tile */
	ERYOkeyNo MayAct(int32 Player, ERYOkeyMode InMode) const;
	ERYOkeyNo FinishHundred(int32 Player, uint8 Tile);
	/** 101: on any run or set on the table */
	bool FitsAnywhere(uint8 Tile) const;
	/** 101: with this hand and this table that tile can be laid down at once: on something on the table, or in a run, set or pair out of the hand */
	bool CanStillUse(const TArray<uint8>& Hand, const TArray<FRYOkeyMeld>& Table, bool bWithPairs, uint8 Tile) const;
	/** 101: he has laid something down */
	void Laid(int32 Player, TArray<uint8>&& Hand, TArray<FRYOkeyMeld>&& Table);

	FRYOkeyPoints Points;
	ERYOkeyMode Mode = ERYOkeyMode::Plain;
	TArray<uint8> Stock;
	TArray<uint8> Hands[4];
	TArray<uint8> Discards[4];
	TArray<FRYOkeyMeld> Melds;
	TArray<FGroup> WinningGroups;
	int32 Penalties[4] = { 0, 0, 0, 0 };
	bool bOpened[4] = { false, false, false, false };
	bool bPairs[4] = { false, false, false, false };
	/** 101: he had opened before this turn began (finishing without that counts double) */
	bool bOpenedBefore = false;
	bool bLaidThisTurn = false;
	int32 Players = 0;
	int32 Turn = 0;
	int32 Winner = -1;
	int32 IndicatorHolder = -1;
	uint8 Indicator = RYOkey::Closed;
	uint8 Taken = RYOkey::Closed;
	bool bMustDraw = false;
	bool bDoubleFinish = false;
	/** Plain: both kinds of double at once */
	bool bTwiceDouble = false;
	bool bOver = false;
};
