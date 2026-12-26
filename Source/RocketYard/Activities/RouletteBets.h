// Rocket Yard - G-168: what one player has on the roulette cloth, chip by chip and in the order he laid them. Only so can a chip be taken back alone,
// the last round's bet be laid again or everything be doubled. Rules without actors: the server runs them, the tests play them.
#pragma once

#include "CoreMinimal.h"
#include "RouletteBets.generated.h"

/** The chips of one player on one field */
USTRUCT()
struct ROCKETYARD_API FRYRoulettePile
{
	GENERATED_BODY()

	/** RYCasino: 0..36 the numbers, then rows, dozens, even chances, splits, corners and streets */
	UPROPERTY() uint8 Field = 0;
	/** What kind each chip is (an index into FCasinoRulesRow::RouletteChips), the last one laid on top */
	UPROPERTY() TArray<uint8> Chips;

	bool operator==(const FRYRoulettePile& Other) const { return Field == Other.Field && Chips == Other.Chips; }
};

namespace RYRouletteBets
{
	using FPiles = TArray<FRYRoulettePile>;

	/** What the house allows (DT_CasinoRules) */
	struct FLaw
	{
		/** What the kinds of chips are worth */
		TArray<int32> Chips;
		int32 MaxPerField = 200;
		int32 MaxFields = 12;
	};

	enum class EAnswer : uint8
	{
		Done,
		/** There is nothing to do, or what was sent means nothing */
		Nothing,
		NoMoney,
		FieldFull,
		TooManyFields
	};

	// ---- what a player sends, one number (URYTactileComponent::LocalSendChoice)
	constexpr int32 ChipStep = 1000;
	/** Lays one chip */
	constexpr int32 Lay(int32 Field, int32 Chip) { return Field + ChipStep * Chip; }
	/** Takes the last chip off a field */
	constexpr int32 TakeFrom = 90000;
	constexpr int32 Take(int32 Field) { return TakeFrom + Field; }
	/** Waits for nothing more */
	constexpr int32 Ready = 100000;
	/** The last round's bet instead of what lies there */
	constexpr int32 Repeat = 100001;
	/** Every chip once more, as far as the fields have room */
	constexpr int32 Double = 100002;
	/** Everything back */
	constexpr int32 Clear = 100003;

	ROCKETYARD_API int32 Worth(const FRYRoulettePile& Pile, const FLaw& Law);
	ROCKETYARD_API int32 Total(const FPiles& Piles, const FLaw& Law);
	/** What comes back when the ball lies in Number, the winning stakes included */
	ROCKETYARD_API int32 Back(const FPiles& Piles, const FLaw& Law, int32 Number);
	ROCKETYARD_API const FRYRoulettePile* On(const FPiles& Piles, int32 Field);

	/** Does what Choice says to the chips of one player who has Coins left in his pocket. Piles only change when the answer is Done;
	 *  OutCost is what he pays for it then, below zero: what he gets back. Any number may come in: a client chose it. */
	ROCKETYARD_API EAnswer Apply(int32 Choice, FPiles& Piles, const FLaw& Law, const FPiles& Last, int32 Coins, int32& OutCost);
}
