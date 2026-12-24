#include "Activities/BatakRules.h"

bool FRYBatakGame::Start(int32 InPlayers, int32 First, bool bInTeams, TFunctionRef<uint32()> Random, const FRYBatakOptions& InOptions)
{
	if (InPlayers < 2 || InPlayers > 4)
	{
		return false;
	}
	TArray<uint8> Cards;
	Cards.Reserve(RYPisti::NumCards);
	for (uint8 c = 0; c < RYPisti::NumCards; ++c)
	{
		if (InPlayers != 3 || InOptions.bBury || c != RYPisti::Make(3, 1)) // 52 cards do not go into three hands: the two of clubs stays out
		{
			Cards.Add(c);
		}
	}
	for (int32 i = Cards.Num() - 1; i > 0; --i)
	{
		Cards.Swap(i, static_cast<int32>(Random() % static_cast<uint32>(i + 1)));
	}
	return StartWith(InPlayers, First, bInTeams, Cards, InOptions);
}

bool FRYBatakGame::StartWith(int32 InPlayers, int32 First, bool bInTeams, const TArray<uint8>& Cards, const FRYBatakOptions& InOptions)
{
	const int32 Each = InOptions.bBury ? (RYPisti::NumCards - NumBuried) / FMath::Max(1, InPlayers) : InPlayers == 3 ? 17 : 13;
	if (InPlayers < (InOptions.bBury ? 3 : 2) || InPlayers > 4 || First < 0 || First >= InPlayers || (bInTeams && InPlayers != 4) || Cards.Num() < Each * InPlayers + (InOptions.bBury ? NumBuried : 0))
	{
		return false;
	}
	*this = FRYBatakGame();
	Options = InOptions;
	Players = InPlayers;
	HandSize = Each;
	NumOut = RYPisti::NumCards - Each * InPlayers;
	bTeams = bInTeams;
	Turn = Lead = First;
	for (int32 p = 0; p < Players; ++p)
	{
		Hands[p].Append(&Cards[p * Each], Each);
		SortHand(Hands[p]);
	}
	if (Options.bBury)
	{
		Middle.Append(&Cards[Players * Each], NumBuried);
	}
	return true;
}

int32 FRYBatakGame::GetLowestBid() const
{
	return HighBid > 0 ? HighBid + 1 : FMath::Clamp(Options.MinBid[FMath::Clamp(Players - 2, 0, 2)], 1, FMath::Max(1, HandSize));
}

bool FRYBatakGame::Bid(int32 Player, int32 Number)
{
	if (!IsRunning() || Stage != ERYBatakStage::Bid || Player != Turn || (Number != 0 && (Number < GetLowestBid() || Number > HandSize)))
	{
		return false;
	}
	Said[Player] = Number;
	if (Number > 0)
	{
		HighBid = Number;
		Bidder = Player;
	}
	Turn = (Turn + 1) % Players;
	if (Said[Turn] >= 0 || HighBid == HandSize) // all have spoken, or nobody can say more
	{
		if (Bidder < 0)
		{
			// The dealer spoke last
			Bidder = Player;
			HighBid = FMath::Max(1, GetLowestBid() - Options.ForcedLess);
			Said[Player] = HighBid;
		}
		Stage = ERYBatakStage::Trump;
		Turn = Lead = Bidder;
	}
	return true;
}

bool FRYBatakGame::NameTrump(int32 Player, int32 Suit)
{
	if (!IsRunning() || Stage != ERYBatakStage::Trump || Player != Turn || Suit < 0 || Suit > 3)
	{
		return false;
	}
	Trump = Suit;
	Stage = ERYBatakStage::Cards;
	if (Middle.Num() > 0)
	{
		Hands[Player].Append(Middle);
		SortHand(Hands[Player]);
		Middle.Reset();
		NumOut = 0;
		Stage = ERYBatakStage::Bury;
	}
	return true;
}

bool FRYBatakGame::Bury(int32 Player, uint8 Card)
{
	if (!IsRunning() || Stage != ERYBatakStage::Bury || Player != Turn || Hands[Player].RemoveSingle(Card) == 0)
	{
		return false;
	}
	Buried.Add(Card);
	if (Buried.Num() == NumBuried)
	{
		Stage = ERYBatakStage::Cards; // Turn and Lead are his already
	}
	return true;
}

bool FRYBatakGame::TakeBack(int32 Player)
{
	if (!IsRunning() || Stage != ERYBatakStage::Bury || Player != Turn || Buried.Num() == 0)
	{
		return false;
	}
	Hands[Player].Add(Buried.Pop());
	SortHand(Hands[Player]);
	return true;
}

bool FRYBatakGame::Play(int32 Player, uint8 Card, int32& OutWinner)
{
	OutWinner = -1;
	if (!IsRunning() || Stage != ERYBatakStage::Cards || Player != Turn || !Hands[Player].Contains(Card))
	{
		return false;
	}
	TArray<uint8> May;
	Legal(Hands[Player], Trick, Trump, bBroken, May);
	if (!May.Contains(Card))
	{
		return false;
	}
	Hands[Player].RemoveSingle(Card);
	bBroken |= RYPisti::SuitOf(Card) == Trump;
	Trick.Add(Card);
	Turn = (Turn + 1) % Players;
	if (Trick.Num() == Players)
	{
		OutWinner = (Lead + BestOf(Trick, Trump)) % Players;
		++Tricks[OutWinner];
		Trick.Reset();
		Turn = Lead = OutWinner;
		bOver = Hands[Player].Num() == 0;
	}
	return true;
}

void FRYBatakGame::Legal(const TArray<uint8>& Hand, const TArray<uint8>& OnTable, int32 InTrump, bool bInBroken, TArray<uint8>& Out)
{
	Out.Reset();
	const auto Take = [&Hand, &Out](TFunctionRef<bool(uint8)> Fits)
	{
		for (const uint8 Card : Hand)
		{
			if (Fits(Card))
			{
				Out.Add(Card);
			}
		}
		return Out.Num() > 0;
	};
	if (OnTable.Num() == 0)
	{
		if (bInBroken || !Take([InTrump](uint8 Card) { return RYPisti::SuitOf(Card) != InTrump; }))
		{
			Out = Hand;
		}
		return;
	}
	const uint8 Best = OnTable[BestOf(OnTable, InTrump)];
	const int32 Led = RYPisti::SuitOf(OnTable[0]);
	const int32 BestSuit = RYPisti::SuitOf(Best);
	const auto Beats = [Best, BestSuit](uint8 Card) { return RYPisti::SuitOf(Card) == BestSuit && Strength(Card) > Strength(Best); };
	if (Hand.ContainsByPredicate([Led](uint8 Card) { return RYPisti::SuitOf(Card) == Led; }))
	{
		// Trumped already: a card of the suit cannot win any more, so any will do
		if (BestSuit != Led || !Take(Beats))
		{
			Take([Led](uint8 Card) { return RYPisti::SuitOf(Card) == Led; });
		}
		return;
	}
	if (BestSuit == InTrump && Take(Beats))
	{
		return;
	}
	if (!Take([InTrump](uint8 Card) { return RYPisti::SuitOf(Card) == InTrump; }))
	{
		Out = Hand;
	}
}

int32 FRYBatakGame::BestOf(const TArray<uint8>& OnTable, int32 InTrump)
{
	int32 Best = 0;
	for (int32 i = 1; i < OnTable.Num(); ++i)
	{
		const int32 Suit = RYPisti::SuitOf(OnTable[i]);
		const int32 BestSuit = RYPisti::SuitOf(OnTable[Best]);
		if (Suit == BestSuit ? Strength(OnTable[i]) > Strength(OnTable[Best]) : Suit == InTrump)
		{
			Best = i;
		}
	}
	return Best;
}

void FRYBatakGame::SortHand(TArray<uint8>& Hand)
{
	// Spades, hearts, clubs, diamonds: black and red in turn
	static const int32 Place[4] = { 0, 1, 3, 2 };
	Hand.Sort([](const uint8 A, const uint8 B)
	{
		const int32 SuitA = Place[RYPisti::SuitOf(A)], SuitB = Place[RYPisti::SuitOf(B)];
		return SuitA != SuitB ? SuitA < SuitB : Strength(A) > Strength(B);
	});
}

int32 FRYBatakGame::PickTrump(int32 Player) const
{
	// The longest suit; among equals the stronger one
	int32 Worth[4] = { 0, 0, 0, 0 };
	for (const uint8 Card : Hands[Player])
	{
		Worth[RYPisti::SuitOf(Card)] += 100 + Strength(Card);
	}
	int32 Best = 0;
	for (int32 s = 1; s < 4; ++s)
	{
		Best = Worth[s] > Worth[Best] ? s : Best;
	}
	return Best;
}

uint8 FRYBatakGame::PickCard(int32 Player) const
{
	// The lowest card he may play, trumps last; he opens with an ace if he has one
	TArray<uint8> May;
	Legal(Hands[Player], Trick, Trump, bBroken, May);
	uint8 Best = RYPisti::Closed;
	int32 BestWorth = MAX_int32;
	for (const uint8 Card : May)
	{
		const bool bTrump = RYPisti::SuitOf(Card) == Trump;
		const int32 Worth = Trick.Num() == 0 && !bTrump && Strength(Card) == 13 ? -1 : Strength(Card) + (bTrump ? 20 : 0);
		if (Worth < BestWorth)
		{
			BestWorth = Worth;
			Best = Card;
		}
	}
	return Best;
}

uint8 FRYBatakGame::PickBury(int32 Player) const
{
	// The lowest one that is no trump, from the shortest suit among equals: without a suit he can play trump on it
	int32 Num[4] = { 0, 0, 0, 0 };
	for (const uint8 Card : Hands[Player])
	{
		++Num[RYPisti::SuitOf(Card)];
	}
	uint8 Best = RYPisti::Closed;
	int32 BestWorth = MAX_int32;
	for (const uint8 Card : Hands[Player])
	{
		const int32 Suit = RYPisti::SuitOf(Card);
		const int32 Worth = Strength(Card) * 20 + Num[Suit] + (Suit == Trump ? 1000 : 0);
		if (Worth < BestWorth)
		{
			BestWorth = Worth;
			Best = Card;
		}
	}
	return Best;
}

int32 FRYBatakGame::GetPartyTricks(int32 Party) const
{
	return bTeams ? Tricks[Party] + Tricks[Party + 2] : Tricks[Party];
}

int32 FRYBatakGame::GetPoints(int32 Party) const
{
	if (Bidder < 0)
	{
		return 0;
	}
	const int32 Mine = GetPartyTricks(Party);
	const bool bBid = PartyOf(Bidder) == Party;
	return bBid ? (Mine >= HighBid ? Mine : -HighBid) : Mine >= Options.LeastTricks ? Mine : -HighBid;
}
