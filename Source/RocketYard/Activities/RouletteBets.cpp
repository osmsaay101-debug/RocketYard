#include "Activities/RouletteBets.h"

#include "Activities/CasinoRules.h"

namespace RYRouletteBets
{
	int32 Worth(const FRYRoulettePile& Pile, const FLaw& Law)
	{
		int32 Sum = 0;
		for (const uint8 Chip : Pile.Chips)
		{
			Sum += Law.Chips.IsValidIndex(Chip) ? Law.Chips[Chip] : 0;
		}
		return Sum;
	}

	int32 Total(const FPiles& Piles, const FLaw& Law)
	{
		int32 Sum = 0;
		for (const FRYRoulettePile& Pile : Piles)
		{
			Sum += Worth(Pile, Law);
		}
		return Sum;
	}

	int32 Back(const FPiles& Piles, const FLaw& Law, int32 Number)
	{
		int32 Sum = 0;
		for (const FRYRoulettePile& Pile : Piles)
		{
			Sum += Worth(Pile, Law) * RYCasino::FieldPays(Pile.Field, Number);
		}
		return Sum;
	}

	const FRYRoulettePile* On(const FPiles& Piles, int32 Field)
	{
		return Piles.FindByPredicate([Field](const FRYRoulettePile& Pile) { return Pile.Field == Field; });
	}

	EAnswer Apply(int32 Choice, FPiles& Piles, const FLaw& Law, const FPiles& Last, int32 Coins, int32& OutCost)
	{
		OutCost = 0;
		FPiles Then = Piles;
		if (Choice >= 0 && Choice < TakeFrom)
		{
			const int32 Field = Choice % ChipStep, Chip = Choice / ChipStep;
			if (Field >= RYCasino::NumFields || !Law.Chips.IsValidIndex(Chip) || Law.Chips[Chip] <= 0)
			{
				return EAnswer::Nothing;
			}
			int32 Index = Then.IndexOfByPredicate([Field](const FRYRoulettePile& Pile) { return Pile.Field == Field; });
			if (Index == INDEX_NONE)
			{
				if (Then.Num() >= Law.MaxFields)
				{
					return EAnswer::TooManyFields;
				}
				Index = Then.AddDefaulted();
				Then[Index].Field = static_cast<uint8>(Field);
			}
			if (Law.MaxPerField > 0 && Worth(Then[Index], Law) + Law.Chips[Chip] > Law.MaxPerField)
			{
				return EAnswer::FieldFull;
			}
			Then[Index].Chips.Add(static_cast<uint8>(Chip));
		}
		else if (Choice >= TakeFrom && Choice < TakeFrom + RYCasino::NumFields)
		{
			const int32 Index = Then.IndexOfByPredicate([Choice](const FRYRoulettePile& Pile) { return Pile.Field == Choice - TakeFrom; });
			if (Index == INDEX_NONE)
			{
				return EAnswer::Nothing;
			}
			Then[Index].Chips.Pop();
			if (Then[Index].Chips.Num() == 0)
			{
				Then.RemoveAt(Index);
			}
		}
		else if (Choice == Repeat)
		{
			if (Last.Num() == 0 || Last == Piles)
			{
				return EAnswer::Nothing;
			}
			Then = Last;
		}
		else if (Choice == Double)
		{
			bool bRoom = false;
			for (FRYRoulettePile& Pile : Then)
			{
				int32 Lies = Worth(Pile, Law);
				for (int32 i = 0, Num = Pile.Chips.Num(); i < Num; ++i)
				{
					const uint8 Chip = Pile.Chips[i];
					const int32 Value = Law.Chips.IsValidIndex(Chip) ? Law.Chips[Chip] : 0;
					if (Value > 0 && (Law.MaxPerField <= 0 || Lies + Value <= Law.MaxPerField))
					{
						Lies += Value;
						Pile.Chips.Add(Chip);
						bRoom = true;
					}
				}
			}
			if (!bRoom)
			{
				return Piles.Num() > 0 ? EAnswer::FieldFull : EAnswer::Nothing;
			}
		}
		else if (Choice == Clear)
		{
			if (Then.Num() == 0)
			{
				return EAnswer::Nothing;
			}
			Then.Reset();
		}
		else
		{
			return EAnswer::Nothing;
		}
		const int32 Cost = Total(Then, Law) - Total(Piles, Law);
		if (Cost > Coins && Cost > 0)
		{
			return EAnswer::NoMoney;
		}
		OutCost = Cost;
		Piles = MoveTemp(Then);
		return EAnswer::Done;
	}
}
