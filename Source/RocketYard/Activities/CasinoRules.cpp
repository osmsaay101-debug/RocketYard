#include "Activities/CasinoRules.h"

#include "Activities/PistiRules.h"

namespace RYCasino
{
	namespace
	{
		constexpr uint8 Wheel[NumPockets] = { 0, 32, 15, 19, 4, 21, 2, 25, 17, 34, 6, 27, 13, 36, 11, 30, 8, 23, 10, 5, 24, 16, 33, 1, 20, 14, 31, 9, 22, 18, 29, 7, 28, 12, 35, 3, 26 };
		constexpr ESlotSymbol Reel[NumStops] = { ESlotSymbol::Seven, ESlotSymbol::Lemon, ESlotSymbol::Cherry, ESlotSymbol::Bar,
			ESlotSymbol::Lemon, ESlotSymbol::Bell, ESlotSymbol::Cherry, ESlotSymbol::Clover };

		// The cloth (cm)
		constexpr double CellX = 118.0, CellY = -30.5, Cell = 13.0;
		constexpr double DozenY = 8.5, EvenY = 19.5, ClothEnd = 30.5;
		constexpr double ZeroX = 106.0, RowEnd = 287.0;
		// G-168: so near to a line a chip lies on it; the outer edge of a street is reached from outside the cloth as well
		constexpr double NearLine = 2.6, OutsideEdge = 3.0;
		constexpr int32 SplitsInStreet = 24, SplitsWithoutZero = 57;

		/** G-168: the numbers of a split, a corner or a street, the smallest first; how many */
		int32 InnerNumbers(int32 Field, int32 (&Out)[4])
		{
			if (Field >= FirstStreet)
			{
				for (int32 i = 0; i < 3; ++i)
				{
					Out[i] = (Field - FirstStreet) * 3 + 1 + i;
				}
				return 3;
			}
			if (Field >= FirstCorner)
			{
				const int32 i = Field - FirstCorner;
				Out[0] = i / 2 * 3 + i % 2 + 1;
				Out[1] = Out[0] + 1;
				Out[2] = Out[0] + 3;
				Out[3] = Out[0] + 4;
				return 4;
			}
			const int32 i = Field - FirstSplit;
			Out[0] = i < SplitsInStreet ? i / 2 * 3 + i % 2 + 1 : i < SplitsWithoutZero ? i - SplitsInStreet + 1 : 0;
			Out[1] = i < SplitsInStreet ? Out[0] + 1 : i < SplitsWithoutZero ? Out[0] + 3 : i - SplitsWithoutZero + 1;
			return 2;
		}
	}

	int32 NumberInPocket(int32 Pocket)
	{
		return Wheel[((Pocket % NumPockets) + NumPockets) % NumPockets];
	}

	int32 PocketOf(int32 Number)
	{
		for (int32 i = 0; i < NumPockets; ++i)
		{
			if (Wheel[i] == Number)
			{
				return i;
			}
		}
		return 0;
	}

	bool IsRed(int32 Number)
	{
		// In 1-10 and 19-28 the odd ones are red, in the other two blocks the even ones
		const bool bOdd = (Number & 1) != 0;
		return Number > 0 && ((Number <= 10 || (Number >= 19 && Number <= 28)) ? bOdd : !bOdd);
	}

	bool FieldCovers(int32 Field, int32 Number)
	{
		if (Field < 0 || Field >= NumFields || Number < 0 || Number >= NumPockets)
		{
			return false;
		}
		if (Field < NumPockets)
		{
			return Field == Number;
		}
		if (Field >= FirstSplit)
		{
			int32 On[4];
			for (int32 i = InnerNumbers(Field, On) - 1; i >= 0; --i)
			{
				if (On[i] == Number)
				{
					return true;
				}
			}
			return false;
		}
		if (Number == 0)
		{
			return false;
		}
		if (Field < FirstDozen)
		{
			return (Number - 1) % 3 == Field - FirstRow;
		}
		if (Field < FirstEven)
		{
			return (Number - 1) / 12 == Field - FirstDozen;
		}
		const bool bWins[6] = { Number <= 18, Number % 2 == 0, IsRed(Number), !IsRed(Number), Number % 2 == 1, Number >= 19 };
		return bWins[Field - FirstEven];
	}

	int32 FieldTimes(int32 Field)
	{
		return Field < 0 || Field >= NumFields ? 0
			: Field < NumPockets ? 36
			: Field < FirstEven ? 3
			: Field < FirstSplit ? 2
			: Field < FirstCorner ? 18
			: Field < FirstStreet ? 9
			: 12;
	}

	int32 FieldPays(int32 Field, int32 Number)
	{
		return FieldCovers(Field, Number) ? FieldTimes(Field) : 0;
	}

	FBox2D FieldBox(int32 Field)
	{
		const auto Box = [](double X, double Y, double Long, double Wide) { return FBox2D(FVector2D(X, Y), FVector2D(X + Long, Y + Wide)); };
		if (Field <= 0 || Field >= FirstSplit)
		{
			return Box(ZeroX, CellY, CellX - ZeroX, 3.0 * Cell);
		}
		if (Field < NumPockets)
		{
			return Box(CellX + Cell * ((Field - 1) / 3), CellY + Cell * ((Field - 1) % 3), Cell, Cell);
		}
		if (Field < FirstDozen)
		{
			return Box(CellX + Cell * 12.0, CellY + Cell * (Field - FirstRow), Cell, Cell);
		}
		if (Field < FirstEven)
		{
			return Box(CellX + Cell * 4.0 * (Field - FirstDozen), DozenY, Cell * 4.0, EvenY - DozenY);
		}
		return Box(CellX + Cell * 2.0 * (Field - FirstEven), EvenY, Cell * 2.0, ClothEnd - EvenY);
	}

	FVector2D FieldMiddle(int32 Field)
	{
		if (Field < FirstSplit || Field >= NumFields)
		{
			return FieldBox(Field).GetCenter();
		}
		int32 On[4];
		const int32 Num = InnerNumbers(Field, On);
		const FVector2D First = FieldBox(On[0]).GetCenter(), Last = FieldBox(On[Num - 1]).GetCenter();
		return Num == 3 ? FVector2D(First.X, CellY)      // the outer edge of the street
			: On[0] == 0 ? FVector2D(CellX, Last.Y)      // the zero's box is not as long as a number's
			: 0.5 * (First + Last);                      // the line between the two; the corner lies between its first and its fourth
	}

	int32 FieldAt(const FVector2D& Spot)
	{
		if (Spot.X < ZeroX || Spot.X > RowEnd || Spot.Y < CellY - OutsideEdge || Spot.Y > ClothEnd)
		{
			return INDEX_NONE;
		}
		const int32 Column = FMath::FloorToInt32((Spot.X - CellX) / Cell);
		if (Spot.Y >= DozenY)
		{
			return Column < 0 || Column >= 12 ? INDEX_NONE : Spot.Y < EvenY ? FirstDozen + Column / 4 : FirstEven + Column / 2;
		}
		if (Column >= 0 && Column < 12 && Spot.Y < CellY + NearLine)
		{
			return FirstStreet + Column;
		}
		if (Spot.Y < CellY)
		{
			return INDEX_NONE;
		}
		const int32 Row = FMath::Clamp(FMath::FloorToInt32((Spot.Y - CellY) / Cell), 0, 2);
		if (Column >= 12)
		{
			return FirstRow + Row;
		}
		// Line: between two streets (0: between the zero and the first). Seam: between two rows
		const int32 Line = FMath::RoundToInt32((Spot.X - CellX) / Cell), Seam = FMath::RoundToInt32((Spot.Y - CellY) / Cell);
		const bool bLine = Line >= 0 && Line < 12 && FMath::Abs(Spot.X - CellX - Line * Cell) < NearLine;
		const bool bSeam = (Seam == 1 || Seam == 2) && FMath::Abs(Spot.Y - CellY - Seam * Cell) < NearLine;
		if (bLine && Line == 0)
		{
			return FirstSplit + SplitsWithoutZero + Row;
		}
		if (Column < 0)
		{
			return 0;
		}
		if (bLine)
		{
			return bSeam ? FirstCorner + (Line - 1) * 2 + Seam - 1 : FirstSplit + SplitsInStreet + (Line - 1) * 3 + Row;
		}
		return bSeam ? FirstSplit + Column * 2 + Seam - 1 : Column * 3 + Row + 1;
	}

	FString FieldName(int32 Field)
	{
		if (Field >= FirstSplit && Field < NumFields)
		{
			int32 On[4];
			const int32 Num = InnerNumbers(Field, On);
			FString Name = FString::FromInt(On[0]);
			for (int32 i = 1; i < Num; ++i)
			{
				Name += FString::Printf(TEXT("/%d"), On[i]);
			}
			return Name;
		}
		static const TCHAR* Even[] = { TEXT("1-18"), TEXT("Çift"), TEXT("Kırmızı"), TEXT("Siyah"), TEXT("Tek"), TEXT("19-36") };
		return Field < 0 || Field >= NumFields ? FString()
			: Field < NumPockets ? FString::FromInt(Field)
			: Field < FirstDozen ? FString::Printf(TEXT("%d. sıra"), Field - FirstRow + 1)
			: Field < FirstEven ? FString::Printf(TEXT("%d-%d"), (Field - FirstDozen) * 12 + 1, (Field - FirstDozen + 1) * 12)
			: FString(Even[Field - FirstEven]);
	}

	ESlotSymbol SymbolAt(int32 Stop)
	{
		return Reel[((Stop % NumStops) + NumStops) % NumStops];
	}

	int32 SlotPays(const TArray<const FSlotPayRow*>& Table, const uint8 (&Stops)[3])
	{
		int32 Best = 0;
		for (const FSlotPayRow* Row : Table)
		{
			int32 Shown = 0;
			for (const uint8 Stop : Stops)
			{
				Shown += SymbolAt(Stop) == Row->Symbol ? 1 : 0;
			}
			if (Shown == Row->Count)
			{
				Best = FMath::Max(Best, Row->Pays);
			}
		}
		return Best;
	}

	void DrawSlot(const TArray<const FSlotPayRow*>& Table, TFunctionRef<float()> Unit, uint8 (&OutStops)[3])
	{
		const auto Pick = [&Unit](int32 Num) { return FMath::Min(Num - 1, FMath::FloorToInt32(Unit() * Num)); };
		const auto StopWith = [&Pick](ESlotSymbol Symbol, bool bIs)
		{
			uint8 Fits[NumStops];
			int32 Num = 0;
			for (int32 i = 0; i < NumStops; ++i)
			{
				if ((Reel[i] == Symbol) == bIs)
				{
					Fits[Num++] = static_cast<uint8>(i);
				}
			}
			return Fits[Pick(Num)];
		};
		float Left = Unit();
		for (const FSlotPayRow* Row : Table)
		{
			Left -= Row->Chance;
			if (Left < 0.f)
			{
				const int32 Odd = Row->Count >= 3 ? INDEX_NONE : Pick(3); // the reel that shows something else
				for (int32 i = 0; i < 3; ++i)
				{
					OutStops[i] = StopWith(Row->Symbol, i != Odd);
				}
				return;
			}
		}
		for (int32 Try = 0; Try < 64; ++Try)
		{
			for (uint8& Stop : OutStops)
			{
				Stop = static_cast<uint8>(Pick(NumStops));
			}
			if (SlotPays(Table, OutStops) == 0)
			{
				return;
			}
		}
		OutStops[0] = 0; OutStops[1] = 3; OutStops[2] = 5; // seven, bar, bell: never a win
	}

	int32 HandValue(const TArray<uint8>& Cards, bool* bSoft)
	{
		int32 Sum = 0;
		bool bAce = false;
		for (const uint8 Card : Cards)
		{
			if (Card < RYPisti::NumCards)
			{
				Sum += FMath::Min(10, RYPisti::RankOf(Card) + 1);
				bAce |= RYPisti::RankOf(Card) == 0;
			}
		}
		const bool bEleven = bAce && Sum <= 11;
		if (bSoft)
		{
			*bSoft = bEleven;
		}
		return Sum + (bEleven ? 10 : 0);
	}
}

// =====================================================================================================================

bool FRYBlackjack::Start(const int32 (&InBets)[NumHands], TFunctionRef<uint32()> Random)
{
	TArray<uint8> Cards = MoveTemp(Shoe);
	const bool bNew = Cards.Num() < MinShoe;
	if (bNew)
	{
		Cards.Reset(NumDecks * RYPisti::NumCards);
		for (int32 i = 0; i < NumDecks * RYPisti::NumCards; ++i)
		{
			Cards.Add(static_cast<uint8>(i % RYPisti::NumCards));
		}
	}
	for (int32 i = bNew ? Cards.Num() - 1 : 0; i > 0; --i)
	{
		// Without the small lean towards the low cards that a plain % would have
		const uint32 Range = static_cast<uint32>(i + 1), Limit = MAX_uint32 - MAX_uint32 % Range;
		uint32 Bits = Random();
		for (int32 Try = 0; Bits >= Limit && Try < 16; ++Try)
		{
			Bits = Random();
		}
		Cards.Swap(i, static_cast<int32>(Bits % Range));
	}
	const bool bStarted = StartWith(InBets, Cards);
	bShuffled = bNew;
	return bStarted;
}

bool FRYBlackjack::StartWith(const int32 (&InBets)[NumHands], const TArray<uint8>& InShoe)
{
	*this = FRYBlackjack();
	Shoe = InShoe;
	bool bAny = false;
	for (int32 i = 0; i < NumHands; ++i)
	{
		Bets[i] = FMath::Max(0, InBets[i]);
		States[i] = Bets[i] > 0 ? ERYBlackjackHand::Playing : ERYBlackjackHand::Out;
		bAny |= Bets[i] > 0;
	}
	if (!bAny || Shoe.Num() < RYPisti::NumCards)
	{
		return false; // Idle: nobody can move
	}
	Stage = EStage::Dealing;
	return true;
}

bool FRYBlackjack::Step()
{
	if (Stage == EStage::Dealing)
	{
		// Twice round the table, the house last each time
		int32 Place = 0, Round = 0;
		for (int32 i = 0, Left = Dealt; ; )
		{
			const bool bHouse = i == NumHands;
			if (bHouse || States[i] != ERYBlackjackHand::Out)
			{
				if (Left-- == 0)
				{
					Place = i;
					break;
				}
			}
			i = bHouse ? 0 : i + 1;
			Round += bHouse ? 1 : 0;
		}
		(Place == NumHands ? House : Hands[Place]).Add(Draw());
		++Dealt;
		if (Place == NumHands && Round == 1)
		{
			for (int32 i = 0; i < NumHands; ++i)
			{
				if (States[i] == ERYBlackjackHand::Playing && RYCasino::HandValue(Hands[i]) == 21)
				{
					States[i] = ERYBlackjackHand::Blackjack;
				}
			}
			Stage = EStage::Players;
			if (RYCasino::HandValue(House) == 21)
			{
				Turn = INDEX_NONE; // he has looked: nobody plays against a hand that is already lost
				Stage = EStage::House;
			}
			else
			{
				NextTurn(0);
			}
		}
		return true;
	}
	if (Stage != EStage::House)
	{
		return false;
	}
	if (bHoleClosed)
	{
		bHoleClosed = false;
		return true;
	}
	bool bAgainst = false;
	for (const ERYBlackjackHand State : States)
	{
		bAgainst |= State == ERYBlackjackHand::Stands || State == ERYBlackjackHand::Playing;
	}
	if (bAgainst && RYCasino::HandValue(House) < 17)
	{
		House.Add(Draw());
		return true;
	}
	Stage = EStage::Done;
	return false;
}

void FRYBlackjack::NextTurn(int32 From)
{
	for (int32 i = From; i < NumHands; ++i)
	{
		if (States[i] == ERYBlackjackHand::Playing)
		{
			Turn = i;
			return;
		}
	}
	Turn = INDEX_NONE;
	Stage = EStage::House;
}

void FRYBlackjack::Settle(int32 Hand)
{
	const int32 Value = RYCasino::HandValue(Hands[Hand]);
	if (Value >= 21)
	{
		States[Hand] = Value > 21 ? ERYBlackjackHand::Bust : ERYBlackjackHand::Stands;
		NextTurn(Hand + 1);
	}
}

bool FRYBlackjack::Hit(int32 Hand)
{
	if (Stage != EStage::Players || Turn != Hand)
	{
		return false;
	}
	Hands[Hand].Add(Draw());
	Settle(Hand);
	return true;
}

bool FRYBlackjack::Stand(int32 Hand)
{
	if (Stage != EStage::Players || Turn != Hand)
	{
		return false;
	}
	States[Hand] = ERYBlackjackHand::Stands;
	NextTurn(Hand + 1);
	return true;
}

bool FRYBlackjack::Double(int32 Hand)
{
	if (Hand < 0 || Hand >= NumHands || !CanDouble(Hand))
	{
		return false;
	}
	Bets[Hand] *= 2;
	Hands[Hand].Add(Draw());
	Settle(Hand);
	return Turn != Hand || Stand(Hand);
}

int32 FRYBlackjack::GetReturn(int32 Hand) const
{
	const int32 Bet = Bets[Hand];
	const int32 Mine = RYCasino::HandValue(Hands[Hand]), Theirs = RYCasino::HandValue(House);
	const bool bHouseBlackjack = House.Num() == 2 && Theirs == 21;
	switch (States[Hand])
	{
	case ERYBlackjackHand::Blackjack:
		return bHouseBlackjack ? Bet : Bet * 5 / 2;
	case ERYBlackjackHand::Stands:
	case ERYBlackjackHand::Playing:
		return bHouseBlackjack ? 0 : Theirs > 21 || Mine > Theirs ? Bet * 2 : Mine == Theirs ? Bet : 0;
	default:
		return 0;
	}
}
