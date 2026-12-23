// Rocket Yard - G-08: the rules of Pisti (52 cards, 2 players or 2 against 2). Plain C++ without actors, so that the server
// runs them and a test can play whole games. Only the server ever has one of these: it holds every hand and the deck.
#pragma once

#include "CoreMinimal.h"

/** A card is 0..51: suit * 13 + rank. Suits: 0 spades, 1 hearts, 2 diamonds, 3 clubs. Ranks: 0 ace, 1 two ... 9 ten, 10 jack, 11 queen, 12 king. */
namespace RYPisti
{
	constexpr uint8 NumCards = 52;
	/** A card whose face nobody may know (the three closed ones on the table, the others' hands) */
	constexpr uint8 Closed = 255;
	constexpr int32 HandSize = 4;

	inline int32 SuitOf(uint8 Card) { return Card / 13; }
	inline int32 RankOf(uint8 Card) { return Card % 13; }
	inline uint8 Make(int32 Suit, int32 Rank) { return static_cast<uint8>(Suit * 13 + Rank); }
	inline bool IsJack(uint8 Card) { return Card < NumCards && RankOf(Card) == 10; }
}

/** What a played card did */
enum class ERYPistiTake : uint8
{
	/** it lies on the pile */
	None,
	/** it took the pile */
	Take,
	/** it took the only card on the table with one of the same rank */
	Pisti,
	/** a jack took a single jack */
	JackPisti
};

/** What everything is worth */
struct FRYPistiPoints
{
	int32 Jack = 1;
	int32 Ace = 1;
	int32 TenOfDiamonds = 3;
	int32 TwoOfClubs = 2;
	/** the side with more cards; nobody at 26 : 26 */
	int32 MostCards = 3;
	int32 Pisti = 10;
	int32 JackPisti = 20;

	int32 Of(uint8 Card) const;
};

/** One deck from the first deal to the last card. Players sit in order 0..N-1 and play in that order; side = player % 2. */
class ROCKETYARD_API FRYPistiGame
{
public:
	/** Deals the first four cards each and four on the table. Random returns any 32 random bits; First plays first. */
	bool Start(int32 InPlayers, int32 First, TFunctionRef<uint32()> Random, const FRYPistiPoints& InPoints = FRYPistiPoints());
	/** The same with a deck in a known order, the next card last (tests) */
	bool StartWith(int32 InPlayers, int32 First, const TArray<uint8>& InDeck, const FRYPistiPoints& InPoints = FRYPistiPoints());

	/** Player plays Card. False (and nothing changes): not his turn, not in his hand, the deck is over. */
	bool Play(int32 Player, uint8 Card, ERYPistiTake& OutTake);

	/** Empty hands and cards left: deals four each and returns true. Play never deals by itself, so that the table can wait for the last card to land. */
	bool DealIfNeeded();

	bool IsRunning() const { return Players > 0 && !bOver; }
	/** Every card played; the last cards on the table went to the side that took last */
	bool IsOver() const { return bOver; }

	/** What the server plays for somebody who does not: takes when he can, never throws a jack away while he has something else */
	uint8 PickFor(int32 Player) const;

	int32 GetPlayers() const { return Players; }
	int32 GetTurn() const { return Turn; }
	int32 GetStock() const { return Deck.Num(); }
	int32 GetDeals() const { return Deals; }
	const TArray<uint8>& GetHand(int32 Player) const { return Hands[Player]; }
	/** Bottom to top */
	const TArray<uint8>& GetPile() const { return Pile; }
	/** The lowest this many cards of the pile lie face down */
	int32 GetClosed() const { return NumClosed; }
	const TArray<uint8>& GetTaken(int32 Side) const { return Taken[Side]; }
	int32 GetPistis(int32 Side) const { return Pistis[Side]; }
	int32 GetJackPistis(int32 Side) const { return JackPistis[Side]; }
	/** -1: nobody has taken yet */
	int32 GetLastTaker() const { return LastTaker; }
	/** The points of a side; without the ones for the most cards while the deck is still running */
	int32 GetPoints(int32 Side) const;

private:
	void DealHands();

	FRYPistiPoints Points;
	TArray<uint8> Deck;
	TArray<uint8> Hands[4];
	TArray<uint8> Pile;
	TArray<uint8> Taken[2];
	int32 Pistis[2] = { 0, 0 };
	int32 JackPistis[2] = { 0, 0 };
	int32 Players = 0;
	int32 Turn = 0;
	int32 NumClosed = 0;
	int32 LastTaker = -1;
	int32 Deals = 0;
	bool bOver = false;
};
