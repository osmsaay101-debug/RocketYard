// Rocket Yard - G-109: the rules of Batak with bidding (ihaleli) for two to four players, each for himself or two against two.
// Plain C++ without actors, so that the server runs them and a test can play whole games. Only the server ever has a FRYBatakGame:
// it holds every hand. The static helpers work on what one player sees himself and are used on his machine too (which cards he may play).
#pragma once

#include "CoreMinimal.h"
#include "Activities/PistiRules.h"

enum class ERYBatakStage : uint8
{
	/** everybody says once how many tricks he takes, or passes */
	Bid,
	/** the highest bidder names the trump suit */
	Trump,
	/** G-141: he has taken up the four closed cards and puts four of his away */
	Bury,
	Cards
};

struct FRYBatakOptions
{
	/** The lowest bid with two, three and four players */
	int32 MinBid[3] = { 7, 7, 5 };
	/** Everybody passed: the dealer has to take this many less than the lowest bid */
	int32 ForcedLess = 1;
	/** G-141, "gömmeli": four cards stay closed in the middle, for whoever wins the bidding (three players get 16 each, four 12) */
	bool bBury = false;
	/** Who did not bid and takes fewer tricks than this loses the bid as well */
	int32 LeastTricks = 1;
};

/**
 * One hand from the deal to the last trick. The deck and its cards are the ones of RYPisti; the ace is the highest card.
 * Players sit in order 0..N-1 and play in that order. Four players get 13 cards each, three 17 (the two of clubs stays out),
 * two 13 (the other half of the deck stays closed).
 * With burying nobody ever sees the four cards but the highest bidder: he names the trump before he takes them up, may put away any four
 * of his cards, and plays the first one. What is buried counts for nobody.
 *
 * The first card of a trick: no trump before one was played on another suit, unless he has nothing else. The others follow suit, with a
 * higher card if they can and the trick is not trumped yet; without that suit they play trump, a higher one than lies there if they can.
 */
class ROCKETYARD_API FRYBatakGame
{
public:
	/** First bids first; the last one to bid is the dealer. bInTeams (four players): player p and p + 2 count together. Random returns any 32 random bits. */
	bool Start(int32 InPlayers, int32 First, bool bInTeams, TFunctionRef<uint32()> Random, const FRYBatakOptions& InOptions = FRYBatakOptions());
	/** The same with the hands in a known order (tests): all cards of player 0, all of player 1 ... */
	bool StartWith(int32 InPlayers, int32 First, bool bInTeams, const TArray<uint8>& Cards, const FRYBatakOptions& InOptions = FRYBatakOptions());

	/** Tricks 0: he passes. False (and nothing changes): not his turn, not more than the highest bid so far, below the lowest one. */
	bool Bid(int32 Player, int32 Tricks);
	bool NameTrump(int32 Player, int32 Suit);
	static constexpr int32 NumBuried = 4;
	/** One card at a time; with the fourth one the cards begin. Until then he may take the last one back. */
	bool Bury(int32 Player, uint8 Card);
	bool TakeBack(int32 Player);
	/** OutWinner: who takes the trick if this was its last card, otherwise -1 */
	bool Play(int32 Player, uint8 Card, int32& OutWinner);

	// What the server does for somebody who does not
	int32 PickTrump(int32 Player) const;
	uint8 PickCard(int32 Player) const;
	uint8 PickBury(int32 Player) const;

	bool IsRunning() const { return Players > 0 && !bOver; }
	bool IsOver() const { return bOver; }
	ERYBatakStage GetStage() const { return Stage; }
	int32 GetPlayers() const { return Players; }
	int32 GetTurn() const { return Turn; }
	bool IsInTeams() const { return bTeams; }
	/** Sorted by suit, the high cards first */
	const TArray<uint8>& GetHand(int32 Player) const { return Hands[Player]; }
	/** How many he has put away (their faces are nobody's business) */
	int32 GetBuried() const { return Buried.Num(); }
	/** The cards nobody has: the closed ones in the middle until they are taken up */
	int32 GetOut() const { return NumOut; }
	/** The cards of the trick on the table in the order they were played; GetLead played the first one */
	const TArray<uint8>& GetTrick() const { return Trick; }
	int32 GetLead() const { return Lead; }
	/** -1: not named yet */
	int32 GetTrump() const { return Trump; }
	bool IsBroken() const { return bBroken; }
	/** The highest bid and who made it (-1: nobody yet) */
	int32 GetBid() const { return HighBid; }
	int32 GetBidder() const { return Bidder; }
	/** What a player said: -1 nothing yet, 0 passed */
	int32 GetSaid(int32 Player) const { return Said[Player]; }
	/** The lowest number he may say now */
	int32 GetLowestBid() const;
	int32 GetHandSize() const { return HandSize; }
	/** Tricks of one player; of a team with two against two (Party = player % 2) */
	int32 GetTricks(int32 Player) const { return Tricks[Player]; }
	int32 GetPartyTricks(int32 Party) const;
	int32 NumParties() const { return bTeams ? 2 : Players; }
	int32 PartyOf(int32 Player) const { return bTeams ? Player % 2 : Player; }
	/** When it is over: the bidder's side its tricks, or minus the bid if they are fewer; the others their tricks, or minus the bid with too few */
	int32 GetPoints(int32 Party) const;

	/** 1..13, the ace is the highest */
	static int32 Strength(uint8 Card) { return RYPisti::RankOf(Card) == 0 ? 13 : RYPisti::RankOf(Card); }
	/** The cards of a hand that may be played on this trick */
	static void Legal(const TArray<uint8>& Hand, const TArray<uint8>& OnTable, int32 InTrump, bool bInBroken, TArray<uint8>& Out);
	/** Which card of the trick wins (index) */
	static int32 BestOf(const TArray<uint8>& OnTable, int32 InTrump);
	static void SortHand(TArray<uint8>& Hand);

private:
	FRYBatakOptions Options;
	TArray<uint8> Hands[4];
	TArray<uint8> Trick;
	/** The four in the middle, until he takes them up; what he put away */
	TArray<uint8> Middle;
	TArray<uint8> Buried;
	int32 Tricks[4] = { 0, 0, 0, 0 };
	int32 Said[4] = { -1, -1, -1, -1 };
	int32 Players = 0;
	int32 HandSize = 0;
	int32 NumOut = 0;
	int32 Turn = 0;
	int32 Lead = 0;
	int32 Trump = -1;
	int32 HighBid = 0;
	int32 Bidder = -1;
	ERYBatakStage Stage = ERYBatakStage::Bid;
	bool bTeams = false;
	bool bBroken = false;
	bool bOver = false;
};
