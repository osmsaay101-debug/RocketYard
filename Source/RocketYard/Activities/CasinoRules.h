// Rocket Yard - G-09: the rules of the games on the casino ship: roulette (one zero), the slot machines, blackjack.
// Plain C++ without actors: the server runs them and the tests can play thousands of rounds.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "CasinoRules.generated.h"

/** The pictures on a slot machine's reels */
UENUM(BlueprintType)
enum class ESlotSymbol : uint8
{
	Seven,
	Bar,
	Bell,
	Clover,
	Lemon,
	Cherry
};

/** DT_SlotPays: one way to win. Chance is the share of all spins (0..1); what is left over wins nothing. */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FSlotPayRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Slot") ESlotSymbol Symbol = ESlotSymbol::Cherry;
	/** So many of them on the line: 3, or exactly 2 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Slot") int32 Count = 3;
	/** Times the stake, the stake itself included */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Slot") int32 Pays = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Slot") float Chance = 0.f;
};

namespace RYCasino
{
	// ---- roulette. Fields: 0..36 the numbers, then the three rows "2:1", the three dozens and the six even chances
	constexpr int32 NumPockets = 37;
	constexpr int32 FirstRow = 37;
	constexpr int32 FirstDozen = 40;
	constexpr int32 FirstEven = 43; // 1-18, even, red, black, odd, 19-36
	// G-168: the chips on a line. Between two numbers (24 inside a street of three, 33 from street to street, 3 with the zero), where four
	// numbers meet, and at the outer edge of a street
	constexpr int32 FirstSplit = 49;
	constexpr int32 FirstCorner = 109;
	constexpr int32 FirstStreet = 131;
	constexpr int32 NumFields = 143;

	/** The number in each pocket, round the wheel */
	ROCKETYARD_API int32 NumberInPocket(int32 Pocket);
	ROCKETYARD_API int32 PocketOf(int32 Number);
	ROCKETYARD_API bool IsRed(int32 Number);
	/** G-168: whether a chip on Field plays for Number */
	ROCKETYARD_API bool FieldCovers(int32 Field, int32 Number);
	/** G-168: what a win on Field brings: times the stake, the stake itself included (one number 36, two 18, three 12, four 9, twelve 3, eighteen 2) */
	ROCKETYARD_API int32 FieldTimes(int32 Field);
	/** What a chip on Field brings when the ball lies in Number: times the stake, the stake itself included; 0 = lost */
	ROCKETYARD_API int32 FieldPays(int32 Field, int32 Number);
	/** The printed cloth, in the croupier's space (cm): SM_Boat_Casino_Games is drawn with the same numbers. The box round a printed field (below FirstSplit) */
	ROCKETYARD_API FBox2D FieldBox(int32 Field);
	/** Where its chips lie */
	ROCKETYARD_API FVector2D FieldMiddle(int32 Field);
	/** The field a chip put down here belongs to; near a line between numbers it is the line's */
	ROCKETYARD_API int32 FieldAt(const FVector2D& Spot);
	ROCKETYARD_API FString FieldName(int32 Field);

	// ---- slot machines: eight pictures round each reel
	constexpr int32 NumStops = 8;
	ROCKETYARD_API ESlotSymbol SymbolAt(int32 Stop);
	/** Draws one spin: which stop each reel shows. Unit returns numbers in [0, 1). */
	ROCKETYARD_API void DrawSlot(const TArray<const FSlotPayRow*>& Table, TFunctionRef<float()> Unit, uint8 (&OutStops)[3]);
	/** Times the stake for what the reels show */
	ROCKETYARD_API int32 SlotPays(const TArray<const FSlotPayRow*>& Table, const uint8 (&Stops)[3]);

	// ---- blackjack (cards as in RYPisti: suit * 13 + rank, rank 0 = ace)
	/** The best value up to 21; bSoft: an ace counts 11 in it */
	ROCKETYARD_API int32 HandValue(const TArray<uint8>& Cards, bool* bSoft = nullptr);
}

/** How a blackjack hand stands */
enum class ERYBlackjackHand : uint8
{
	/** no stake, no cards */
	Out,
	Playing,
	Stands,
	Bust,
	/** 21 with the first two cards */
	Blackjack
};

/** One round against the house, dealt from a shoe of four decks that lasts for several rounds; the house draws to 16 and stands on
 *  every 17. */
class ROCKETYARD_API FRYBlackjack
{
public:
	static constexpr int32 NumHands = 8;
	static constexpr int32 NumDecks = 4;
	/** With fewer cards than this the shoe is shuffled before the round. Nine hands cannot use more than 76 cards: all but the last
	 *  card of a hand add up to 20 at most (16 for the house), an ace counted as 1. */
	static constexpr int32 MinShoe = 104;

	enum class EStage : uint8 { Idle, Dealing, Players, House, Done };

	/** Bets: 0 = this place does not play. Random returns any 32 random bits; it is only asked when the shoe is shuffled. */
	bool Start(const int32 (&InBets)[NumHands], TFunctionRef<uint32()> Random);
	/** The same with a shoe in a known order, the next card last (tests) */
	bool StartWith(const int32 (&InBets)[NumHands], const TArray<uint8>& InShoe);
	/** This round began with a fresh shoe */
	bool WasShuffled() const { return bShuffled; }
	int32 GetLeftInShoe() const { return Shoe.Num(); }

	/** The croupier's next move (a card dealt, his closed card turned, a card drawn). False: a player's turn, or nothing left to do. */
	bool Step();

	bool Hit(int32 Hand);
	bool Stand(int32 Hand);
	/** Twice the stake for exactly one more card; only with two cards */
	bool Double(int32 Hand);
	bool CanDouble(int32 Hand) const { return Stage == EStage::Players && Turn == Hand && Hands[Hand].Num() == 2; }

	EStage GetStage() const { return Stage; }
	int32 GetTurn() const { return Turn; }
	int32 GetBet(int32 Hand) const { return Bets[Hand]; }
	ERYBlackjackHand GetState(int32 Hand) const { return States[Hand]; }
	const TArray<uint8>& GetCards(int32 Hand) const { return Hands[Hand]; }
	const TArray<uint8>& GetHouse() const { return House; }
	/** The house's second card is still closed */
	bool IsHoleClosed() const { return bHoleClosed; }

	/** When the round is over: what comes back to this place, the stake included */
	int32 GetReturn(int32 Hand) const;

private:
	uint8 Draw() { return Shoe.Pop(EAllowShrinking::No); }
	void NextTurn(int32 From);
	void Settle(int32 Hand);

	TArray<uint8> Shoe;
	bool bShuffled = false;
	TArray<uint8> Hands[NumHands];
	TArray<uint8> House;
	ERYBlackjackHand States[NumHands] = {};
	int32 Bets[NumHands] = {};
	EStage Stage = EStage::Idle;
	int32 Turn = INDEX_NONE;
	int32 Dealt = 0;
	bool bHoleClosed = true;
};
