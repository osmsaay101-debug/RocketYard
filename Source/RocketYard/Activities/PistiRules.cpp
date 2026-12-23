#include "Activities/PistiRules.h"

int32 FRYPistiPoints::Of(uint8 Card) const
{
	if (Card >= RYPisti::NumCards)
	{
		return 0;
	}
	switch (RYPisti::RankOf(Card))
	{
	case 0:  return Ace;
	case 10: return Jack;
	case 9:  return RYPisti::SuitOf(Card) == 2 ? TenOfDiamonds : 0;
	case 1:  return RYPisti::SuitOf(Card) == 3 ? TwoOfClubs : 0;
	default: return 0;
	}
}

bool FRYPistiGame::Start(int32 InPlayers, int32 First, TFunctionRef<uint32()> Random, const FRYPistiPoints& InPoints)
{
	TArray<uint8> Cards;
	Cards.Reserve(RYPisti::NumCards);
	for (uint8 c = 0; c < RYPisti::NumCards; ++c)
	{
		Cards.Add(c);
	}
	for (int32 i = Cards.Num() - 1; i > 0; --i)
	{
		Cards.Swap(i, static_cast<int32>(Random() % static_cast<uint32>(i + 1)));
	}
	return StartWith(InPlayers, First, Cards, InPoints);
}

bool FRYPistiGame::StartWith(int32 InPlayers, int32 First, const TArray<uint8>& InDeck, const FRYPistiPoints& InPoints)
{
	if ((InPlayers != 2 && InPlayers != 4) || First < 0 || First >= InPlayers || InDeck.Num() != RYPisti::NumCards)
	{
		return false;
	}
	*this = FRYPistiGame();
	Points = InPoints;
	Players = InPlayers;
	Turn = First;
	Deck = InDeck;
	DealHands();
	for (int32 i = 0; i < RYPisti::HandSize; ++i)
	{
		Pile.Add(Deck.Pop());
	}
	NumClosed = Pile.Num() - 1;
	// An open jack would give the first player the table for nothing: it goes under the deck and the next card opens
	for (int32 Tries = 0; RYPisti::IsJack(Pile.Last()) && Tries < 4; ++Tries)
	{
		Deck.Insert(Pile.Pop(), 0);
		Pile.Add(Deck.Pop());
	}
	return true;
}

void FRYPistiGame::DealHands()
{
	for (int32 i = 0; i < RYPisti::HandSize; ++i)
	{
		for (int32 p = 0; p < Players; ++p)
		{
			Hands[(Turn + p) % Players].Add(Deck.Pop());
		}
	}
	++Deals;
}

bool FRYPistiGame::Play(int32 Player, uint8 Card, ERYPistiTake& OutTake)
{
	OutTake = ERYPistiTake::None;
	if (!IsRunning() || Player != Turn || Player < 0 || Player >= Players || !Hands[Player].Contains(Card))
	{
		return false;
	}
	Hands[Player].RemoveSingle(Card);
	const int32 Before = Pile.Num();
	const bool bSame = Before > 0 && RYPisti::RankOf(Pile.Last()) == RYPisti::RankOf(Card);
	Pile.Add(Card);
	if (Before > 0 && (bSame || RYPisti::IsJack(Card)))
	{
		const int32 Side = Player % 2;
		if (Before == 1 && bSame)
		{
			const bool bJacks = RYPisti::IsJack(Card);
			OutTake = bJacks ? ERYPistiTake::JackPisti : ERYPistiTake::Pisti;
			++(bJacks ? JackPistis : Pistis)[Side];
		}
		else
		{
			OutTake = ERYPistiTake::Take;
		}
		Taken[Side].Append(Pile);
		Pile.Reset();
		NumClosed = 0;
		LastTaker = Side;
	}
	Turn = (Turn + 1) % Players;

	bool bCardsLeft = Deck.Num() > 0;
	for (int32 p = 0; p < Players; ++p)
	{
		bCardsLeft |= Hands[p].Num() > 0;
	}
	if (!bCardsLeft)
	{
		bOver = true;
		if (LastTaker >= 0)
		{
			Taken[LastTaker].Append(Pile);
			Pile.Reset();
			NumClosed = 0;
		}
	}
	return true;
}

bool FRYPistiGame::DealIfNeeded()
{
	if (!IsRunning() || Deck.Num() < Players * RYPisti::HandSize)
	{
		return false;
	}
	for (int32 p = 0; p < Players; ++p)
	{
		if (Hands[p].Num() > 0)
		{
			return false;
		}
	}
	DealHands();
	return true;
}

uint8 FRYPistiGame::PickFor(int32 Player) const
{
	if (Player < 0 || Player >= Players || Hands[Player].Num() == 0)
	{
		return RYPisti::Closed;
	}
	const TArray<uint8>& Hand = Hands[Player];
	uint8 Best = Hand[0];
	int32 BestWorth = MIN_int32;
	for (const uint8 Card : Hand)
	{
		const bool bTakes = Pile.Num() > 0 && RYPisti::RankOf(Pile.Last()) == RYPisti::RankOf(Card);
		const int32 Worth = bTakes ? 100 : RYPisti::IsJack(Card) ? -100 : -Points.Of(Card);
		if (Worth > BestWorth)
		{
			BestWorth = Worth;
			Best = Card;
		}
	}
	return Best;
}

int32 FRYPistiGame::GetPoints(int32 Side) const
{
	int32 Sum = Pistis[Side] * Points.Pisti + JackPistis[Side] * Points.JackPisti;
	for (const uint8 Card : Taken[Side])
	{
		Sum += Points.Of(Card);
	}
	if (bOver && Taken[Side].Num() > Taken[1 - Side].Num())
	{
		Sum += Points.MostCards;
	}
	return Sum;
}
