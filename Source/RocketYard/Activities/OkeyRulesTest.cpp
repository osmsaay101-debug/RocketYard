// G-109 without a world: the rules of Okey and 101. Whole games by a simple player, the search for the best groups against one that tries
// everything, and every rule and line of the score on hands made for it.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Okey.Rules; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/OkeyRules.h"
#include "Algo/Reverse.h"
#include "HAL/PlatformTime.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYOkeyRulesTest, "RocketYard.Okey.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RYOkeyTestLocal
{
	using FTiles = TArray<uint8>;
	using FGroups = TArray<TArray<uint8>>;

	uint8 Red(int32 Number, int32 Copy = 0) { return RYOkey::Make(0, Number, Copy); }
	uint8 Black(int32 Number, int32 Copy = 0) { return RYOkey::Make(1, Number, Copy); }
	uint8 Blue(int32 Number, int32 Copy = 0) { return RYOkey::Make(2, Number, Copy); }
	uint8 Yellow(int32 Number, int32 Copy = 0) { return RYOkey::Make(3, Number, Copy); }
	constexpr uint8 False1 = 104;
	constexpr uint8 False2 = 105;

	/** From..To of one colour */
	FTiles Span(int32 Colour, int32 From, int32 To, int32 Copy = 0)
	{
		FTiles Tiles;
		for (int32 n = From; n <= To; ++n)
		{
			Tiles.Add(RYOkey::Make(Colour, n, Copy));
		}
		return Tiles;
	}

	FTiles Join(const FGroups& Groups)
	{
		FTiles Tiles;
		for (const FTiles& Group : Groups)
		{
			Tiles.Append(Group);
		}
		return Tiles;
	}

	/** Tiles that deal these hands (First's first), this indicator and then Next from the stock. What a hand lacks comes from far apart tiles
	 *  that are neither named here nor okeys, false jokers or the twin of the indicator; those are the last ones of the stock. */
	FTiles DeckOf(ERYOkeyMode Mode, int32 Players, const FGroups& Hands, uint8 Indicator, const FTiles& Next = FTiles())
	{
		FTiles Named = Join(Hands);
		Named.Append(Next);
		Named.Add(Indicator);
		FTiles Free, Late;
		for (int32 i = 0; i < RYOkey::NumTiles; ++i)
		{
			const uint8 Tile = static_cast<uint8>(i * 37 % RYOkey::NumTiles);
			if (!Named.Contains(Tile))
			{
				(Tile >= 104 || RYOkey::IsOkey(Tile, Indicator) || RYOkey::FaceOf(Tile) == RYOkey::FaceOf(Indicator) ? Late : Free).Add(Tile);
			}
		}
		FTiles Deck;
		for (int32 p = 0; p < Players; ++p)
		{
			const int32 Size = (Mode == ERYOkeyMode::Plain ? 14 : 21) + (p == 0 ? 1 : 0);
			FTiles Hand = p < Hands.Num() ? Hands[p] : FTiles();
			while (Hand.Num() < Size)
			{
				Hand.Add(Free.Pop());
			}
			Deck.Append(Hand);
		}
		Deck.Add(Indicator);
		Deck.Append(Next);
		Deck.Append(Free);
		Deck.Append(Late);
		Algo::Reverse(Deck); // the next tile is the last one
		return Deck;
	}

	/** What a group is worth straight from the definition, 0: it is none. Goes through all runs and sets of that size and looks whether the tiles
	 *  that are no okeys are in it. */
	int32 WorthOf(ERYOkeyMode Mode, const FTiles& Group, uint8 Indicator)
	{
		const int32 Num = Group.Num();
		FTiles Real;
		for (const uint8 Tile : Group)
		{
			if (!RYOkey::IsOkey(Tile, Indicator))
			{
				Real.Add(RYOkey::IsFalseJoker(Tile) ? RYOkey::OkeyFace(Indicator) : RYOkey::FaceOf(Tile));
			}
		}
		int32 Best = 0;
		auto Try = [&](FTiles Faces, int32 Sum)
		{
			for (const uint8 Face : Real)
			{
				if (Faces.RemoveSingle(Face) == 0)
				{
					return;
				}
			}
			Best = FMath::Max(Best, Sum);
		};
		for (int32 Colour = 0; Colour < 4 && Num >= 3; ++Colour)
		{
			for (int32 Low = 1; Low + Num - 1 <= (Mode == ERYOkeyMode::Plain ? 14 : 13); ++Low)
			{
				FTiles Faces;
				int32 Sum = 0;
				for (int32 n = Low; n < Low + Num; ++n)
				{
					Faces.Add(RYOkey::Make(Colour, n == 14 ? 1 : n));
					Sum += n == 14 ? 1 : n;
				}
				Try(Faces, Sum);
			}
		}
		for (int32 Number = 1; Number <= 13 && (Num == 3 || Num == 4); ++Number)
		{
			for (int32 Without = 0; Without < 4; ++Without)
			{
				FTiles Faces;
				for (int32 Colour = 0; Colour < 4; ++Colour)
				{
					if (Num == 4 || Colour != Without)
					{
						Faces.Add(RYOkey::Make(Colour, Number));
					}
				}
				Try(Faces, Number * Num);
			}
		}
		return Best;
	}

	/** The best that can be made of a small hand, by trying every way to divide it. Plain: tiles in groups, 101: the sum. */
	int32 BestByForce(ERYOkeyMode Mode, const FTiles& Hand, uint8 Indicator)
	{
		const int32 Ways = 1 << Hand.Num();
		TArray<int32> Worth, Best;
		Worth.Init(0, Ways);
		Best.Init(0, Ways);
		for (int32 Set = 1; Set < Ways; ++Set)
		{
			FTiles Group;
			for (int32 i = 0; i < Hand.Num(); ++i)
			{
				if (Set >> i & 1)
				{
					Group.Add(Hand[i]);
				}
			}
			const int32 Sum = WorthOf(Mode, Group, Indicator);
			Worth[Set] = Mode == ERYOkeyMode::Plain && Sum > 0 ? Group.Num() : Sum;
			for (int32 Part = Set; Part > 0; Part = (Part - 1) & Set)
			{
				Best[Set] = FMath::Max(Best[Set], Worth[Part] + Best[Set ^ Part]);
			}
		}
		return Best[Ways - 1];
	}

	/** Every tile of the hand is in one group or in the rest, once, and every group is one and in order. OutBest: as in BestByForce */
	bool IsProper(ERYOkeyMode Mode, const FTiles& Hand, uint8 Indicator, const FGroups& Groups, const FTiles& Rest, int32& OutBest)
	{
		bool bProper = true;
		OutBest = 0;
		FTiles All = Rest;
		for (const FTiles& Group : Groups)
		{
			const int32 Sum = WorthOf(Mode, Group, Indicator);
			FTiles Ordered = Group;
			bProper &= Sum > 0 && FRYOkeyGame::Order(Mode, Ordered, Indicator) && Ordered == Group;
			OutBest += Mode == ERYOkeyMode::Plain ? Group.Num() : Sum;
			All.Append(Group);
		}
		FTiles Sorted = Hand;
		Sorted.Sort();
		All.Sort();
		return bProper && All == Sorted;
	}

	/** Everything one can see of a game */
	TArray<int32> Look(const FRYOkeyGame& Game)
	{
		TArray<int32> Seen = { Game.IsRunning(), Game.IsOver(), Game.GetTurn(), Game.MustDraw(), Game.GetStock(), Game.GetIndicator(), Game.GetTaken(), Game.GetWinner(), Game.IsDoubleFinish() };
		auto Put = [&Seen](const FTiles& Tiles)
		{
			Seen.Add(-1);
			for (const uint8 Tile : Tiles)
			{
				Seen.Add(Tile);
			}
		};
		for (int32 p = 0; p < Game.GetPlayers(); ++p)
		{
			Put(Game.GetHand(p));
			Put(Game.GetDiscards(p));
			Seen.Append({ Game.HasOpened(p), Game.OpenedWithPairs(p), Game.GetPenalty(p), Game.GetPoints(p) });
		}
		for (const FRYOkeyMeld& Meld : Game.GetMelds())
		{
			Seen.Append({ Meld.Owner, Meld.bPair });
			Put(Meld.Tiles);
		}
		return Seen;
	}

	/** No tile is lost and none is there twice; the stock is closed, so of that only the number counts */
	bool IsAllThere(const FRYOkeyGame& Game)
	{
		FTiles Seen = { Game.GetIndicator() };
		for (int32 p = 0; p < Game.GetPlayers(); ++p)
		{
			Seen.Append(Game.GetHand(p));
			Seen.Append(Game.GetDiscards(p));
		}
		for (const FRYOkeyMeld& Meld : Game.GetMelds())
		{
			Seen.Append(Meld.Tiles);
		}
		FTiles Different;
		for (const uint8 Tile : Seen)
		{
			Different.AddUnique(Tile);
		}
		return Different.Num() == Seen.Num() && Seen.Num() + Game.GetStock() == RYOkey::NumTiles;
	}

	/** What does not work must not change anything */
	bool Refuses(FRYOkeyGame& Game, TFunctionRef<ERYOkeyNo(FRYOkeyGame&)> Act, ERYOkeyNo Why)
	{
		const TArray<int32> Before = Look(Game);
		return Act(Game) == Why && Look(Game) == Before;
	}

	struct FPlayed
	{
		int32 Games = 0;
		int32 Won = 0;
		int32 Double = 0;
		int32 Opened = 0;
		int32 Turns = 0;
		bool bAllThere = true;
		bool bInOrder = true;
		bool bEnds = true;
		bool bRefuses = true;
		bool bFollowed = true;
		bool bPoints = true;
		bool bNeverStuck = true;
	};

	/** Lays down whatever can be laid down, the taken tile first */
	void LayDown(FRYOkeyGame& Game, int32 Me)
	{
		for (bool bMore = true; bMore; )
		{
			bMore = false;
			FGroups Groups;
			FTiles Rest;
			const bool bPairs = Game.HasOpened(Me) ? Game.OpenedWithPairs(Me) : false;
			FRYOkeyGame::Arrange(ERYOkeyMode::Hundred, Game.GetHand(Me), Game.GetIndicator(), bPairs, Groups, Rest);
			if (Rest.Num() == 0 && Groups.Num() > 0)
			{
				Groups.Pop(); // one tile has to stay
			}
			if (Groups.Num() > 0 && Game.Open(Me, Groups) == ERYOkeyNo::Yes)
			{
				bMore = true;
			}
			else if (!Game.HasOpened(Me))
			{
				FRYOkeyGame::Arrange(ERYOkeyMode::Hundred, Game.GetHand(Me), Game.GetIndicator(), true, Groups, Rest);
				bMore = Game.Open(Me, Groups) == ERYOkeyNo::Yes;
			}
			if (!Game.HasOpened(Me))
			{
				return;
			}
			FTiles Hand = Game.GetHand(Me);
			if (Game.GetTaken() != RYOkey::Closed)
			{
				Hand.Insert(Game.GetTaken(), 0);
			}
			for (const uint8 Tile : Hand)
			{
				for (int32 m = 0; m < Game.GetMelds().Num(); ++m)
				{
					if (!RYOkey::IsOkey(Tile, Game.GetIndicator()) && Game.AddTo(Me, m, Tile) == ERYOkeyNo::Yes)
					{
						bMore = true;
						break;
					}
				}
			}
		}
	}

	void PlayGame(ERYOkeyMode Mode, int32 Players, FRandomStream& Stream, FPlayed& Out)
	{
		FRYOkeyGame Game;
		const int32 First = Stream.RandHelper(Players);
		if (!Game.Start(Mode, Players, First, [&Stream]() { return Stream.GetUnsignedInt(); }))
		{
			Out.bEnds = false;
			return;
		}
		const bool bPlain = Mode == ERYOkeyMode::Plain;
		const int32 Each = bPlain ? 14 : 21;
		Out.bAllThere &= IsAllThere(Game) && !Game.MustDraw() && Game.GetStock() == RYOkey::NumTiles - 2 - Players * Each && !RYOkey::IsFalseJoker(Game.GetIndicator());
		int32 Turns = 0;
		for (; Game.IsRunning() && Turns < 3000; ++Turns)
		{
			const int32 Me = Game.GetTurn();
			const int32 Other = (Me + 1) % Players, Left = (Me + Players - 1) % Players;
			Out.bInOrder &= Me == (First + Turns) % Players && Game.MustDraw() == (Turns > 0);
			Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.DrawStock(Other); }, ERYOkeyNo::NotYourTurn)
				&& Refuses(Game, [&](FRYOkeyGame& G) { return G.TakeLeft(Other); }, ERYOkeyNo::NotYourTurn)
				&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(Other, G.GetHand(Other)[0]); }, ERYOkeyNo::NotYourTurn);
			if (Game.MustDraw())
			{
				Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(Me, G.GetHand(Me)[0]); }, ERYOkeyNo::DrawFirst);
				const FTiles& Thrown = Game.GetDiscards(Left);
				bool bTake = Thrown.Num() > 0 && Stream.RandHelper(3) == 0;
				if (bTake && bPlain)
				{
					// only what helps, or two of them would hand the same tile round for ever
					FGroups Groups;
					FTiles Rest, With = Game.GetHand(Me);
					FRYOkeyGame::Arrange(Mode, With, Game.GetIndicator(), false, Groups, Rest);
					const int32 Before = With.Num() - Rest.Num();
					With.Add(Thrown.Last());
					FRYOkeyGame::Arrange(Mode, With, Game.GetIndicator(), false, Groups, Rest);
					bTake = With.Num() - Rest.Num() > Before;
				}
				if (bTake)
				{
					const uint8 Tile = Thrown.Last();
					const TArray<int32> Before = Look(Game);
					Out.bFollowed &= Game.TakeLeft(Me) == ERYOkeyNo::Yes && Game.GetHand(Me).Contains(Tile) && Game.GetTaken() == (bPlain ? RYOkey::Closed : Tile);
					if (!bPlain)
					{
						LayDown(Game, Me);
						if (Game.GetTaken() != RYOkey::Closed)
						{
							Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(Me, G.GetHand(Me)[0]); }, ERYOkeyNo::UseTaken);
							if (Game.GiveBack(Me) == ERYOkeyNo::Yes)
							{
								Out.bFollowed &= Look(Game) == Before && Game.DrawStock(Me) == ERYOkeyNo::Yes;
							}
							else
							{
								Out.bNeverStuck &= Game.UseTaken(Me);
							}
						}
					}
				}
				else
				{
					Out.bFollowed &= Game.DrawStock(Me) == ERYOkeyNo::Yes;
				}
				Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.DrawStock(Me); }, ERYOkeyNo::AlreadyDrawn)
					&& Refuses(Game, [&](FRYOkeyGame& G) { return G.TakeLeft(Me); }, ERYOkeyNo::AlreadyDrawn);
			}
			Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(Me, G.GetHand(Other)[0]); }, ERYOkeyNo::NotYours);
			if (bPlain)
			{
				const uint8 Last = FRYOkeyGame::FindFinish(Game.GetHand(Me), Game.GetIndicator());
				if (Last != RYOkey::Closed)
				{
					Out.bFollowed &= Game.Finish(Me, Last) == ERYOkeyNo::Yes && Game.IsOver() && Join(Game.GetWinningGroups()).Num() == 14;
				}
				else
				{
					Out.bRefuses &= Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(Me, G.GetHand(Me)[0]); }, ERYOkeyNo::NotFinished);
				}
			}
			else
			{
				LayDown(Game, Me);
			}
			if (Game.IsRunning())
			{
				const uint8 Pick = Game.PickDiscard(Me);
				const FTiles& Hand = Game.GetHand(Me);
				const bool bOnlyOkeys = !Hand.ContainsByPredicate([&](uint8 Tile) { return !RYOkey::IsOkey(Tile, Game.GetIndicator()); });
				Out.bFollowed &= Hand.Contains(Pick) && (bOnlyOkeys || !RYOkey::IsOkey(Pick, Game.GetIndicator()));
				const uint8 Tile = Stream.RandHelper(8) ? Pick : Hand[Stream.RandHelper(Hand.Num())];
				Out.bFollowed &= Game.Discard(Me, Tile) == ERYOkeyNo::Yes && Game.GetDiscards(Me).Last() == Tile;
			}
			Out.bAllThere &= IsAllThere(Game);
		}
		Out.bEnds &= Game.IsOver() && !Game.IsRunning() && (Game.GetWinner() >= 0 || Game.GetStock() == 0);
		for (int32 p = 0; p < Players; ++p)
		{
			const int32 Clean = Game.GetPoints(p) + (bPlain ? Game.GetPenalty(p) : -Game.GetPenalty(p));
			const bool bWon = Game.GetWinner() == p;
			const int32 Twice = Game.IsDoubleFinish() ? 2 : 1;
			Out.bPoints &= bPlain ? (Clean == 0) == (bWon || Game.GetWinner() < 0) && Clean <= 0
				: bWon ? Clean == -101 * Twice : Game.HasOpened(p) ? Clean > 0 : Clean == 202 * Twice;
			Out.Opened += Game.HasOpened(p);
		}
		++Out.Games;
		Out.Turns += Turns;
		Out.Won += Game.GetWinner() >= 0;
		Out.Double += Game.IsDoubleFinish();
	}

	/** Runs out the stock: everybody throws away what he draws */
	void PlayOut(FRYOkeyGame& Game)
	{
		while (Game.IsRunning())
		{
			const int32 Me = Game.GetTurn();
			if (Game.MustDraw())
			{
				Game.DrawStock(Me);
			}
			Game.Discard(Me, Game.GetHand(Me).Last());
		}
	}
}

bool FRYOkeyRulesTest::RunTest(const FString& Parameters)
{
	using namespace RYOkeyTestLocal;
	using EMode = ERYOkeyMode;
	using ENo = ERYOkeyNo;
	const EMode Plain = EMode::Plain, Hundred = EMode::Hundred;
	const uint8 Shown = Yellow(5); // the okeys are the two yellow sixes, the false jokers count as yellow six
	const uint8 Okey1 = Yellow(6), Okey2 = Yellow(6, 1);

	// ---- whole games
	FRandomStream Stream(109);
	for (const EMode Mode : { Plain, Hundred })
	{
		FPlayed Played;
		for (int32 Players = 2; Players <= 4; ++Players)
		{
			for (int32 n = 0; n < 60; ++n)
			{
				PlayGame(Mode, Players, Stream, Played);
			}
		}
		AddInfo(FString::Printf(TEXT("%s: %d games, %.1f turns each, %d won, %d of them double, %d times opened"), Mode == Plain ? TEXT("plain") : TEXT("101"),
			Played.Games, static_cast<float>(Played.Turns) / Played.Games, Played.Won, Played.Double, Played.Opened));
		TestTrue(TEXT("no tile is lost or doubled"), Played.bAllThere);
		TestTrue(TEXT("the turns go round"), Played.bInOrder);
		TestTrue(TEXT("every game ends"), Played.bEnds);
		TestTrue(TEXT("what is not allowed changes nothing"), Played.bRefuses);
		TestTrue(TEXT("what is allowed works"), Played.bFollowed);
		TestTrue(TEXT("the points of whole games"), Played.bPoints);
		TestTrue(TEXT("a taken tile that cannot go back can be used"), Played.bNeverStuck);
		TestTrue(TEXT("some games are won"), Played.Won > 0);
	}

	// ---- the deal
	{
		FRYOkeyGame Game;
		auto Zero = []() { return 0u; };
		TestTrue(TEXT("two to four players"), !Game.Start(Plain, 1, 0, Zero) && !Game.Start(Plain, 5, 0, Zero) && !Game.Start(Plain, 4, 4, Zero) && !Game.IsRunning() && Game.Start(Plain, 4, 3, Zero));
		FTiles Deck = DeckOf(Hundred, 3, {}, Shown);
		Deck[0] = Deck[1];
		TestFalse(TEXT("a tile twice is no deck"), Game.StartWith(Hundred, 3, 0, Deck));
		TestTrue(TEXT("and the hand that runs stays"), Game.GetMode() == Plain && Game.GetTurn() == 3 && Game.IsRunning());
		TestTrue(TEXT("nobody yet"), FRYOkeyGame().DrawStock(0) == ENo::NotYourTurn && FRYOkeyGame().Discard(0, 0) == ENo::NotYourTurn);

		// both false jokers where the indicator should be
		Deck = DeckOf(Plain, 2, {}, Shown, { Red(2) });
		const int32 At = RYOkey::NumTiles - 1 - 29; // the indicator comes after 15 + 14 tiles
		Deck.RemoveSingle(False1);
		Deck.RemoveSingle(False2);
		Deck.Insert(False1, At - 1);
		Deck.Insert(False2, At - 1);
		TestTrue(TEXT("a false joker is never the indicator"), Game.StartWith(Plain, 2, 1, Deck) && Game.GetIndicator() == Shown && Game.GetHand(1).Num() == 15 && Game.GetHand(0).Num() == 14 && Game.GetStock() == 76);
		Game.Discard(1, Game.GetHand(1)[0]);
		Game.DrawStock(0);
		TestTrue(TEXT("then the stock follows"), Game.GetHand(0).Last() == Red(2));
	}

	// ---- groups
	{
		auto Sum = [&](EMode Mode, const FTiles& Tiles) { return FRYOkeyGame::SumOf(Mode, Tiles, Shown); };
		TestTrue(TEXT("12-13-1 in the plain game only"), Sum(Plain, { Red(12), Red(13), Red(1) }) > 0 && Sum(Hundred, { Red(12), Red(13), Red(1) }) == 0);
		TestTrue(TEXT("11-12-13-1 as well, with an okey for the 13 too"), Sum(Plain, { Red(11), Red(12), Red(1), Red(13) }) > 0 && Sum(Plain, { Red(12), Okey1, Red(1) }) > 0 && Sum(Hundred, { Red(12), Okey1, Red(1) }) == 0);
		TestTrue(TEXT("13-1-2 never"), Sum(Plain, { Red(13), Red(1), Red(2) }) == 0 && Sum(Hundred, { Red(13), Red(1), Red(2) }) == 0 && Sum(Plain, { Red(12), Red(13), Red(1), Red(2) }) == 0 && Sum(Plain, { Red(13), Okey1, Red(2) }) == 0);
		TestTrue(TEXT("1-2-3 in both"), Sum(Plain, { Red(3), Red(1), Red(2) }) == 6 && Sum(Hundred, { Red(3), Red(1), Red(2) }) == 6);
		TestTrue(TEXT("runs: one colour, no number twice, no hole"), Sum(Hundred, { Red(3), Red(4), Black(5) }) == 0 && Sum(Hundred, { Red(3), Red(4), Red(4, 1) }) == 0 && Sum(Hundred, { Red(3), Red(4), Red(6) }) == 0 && Sum(Hundred, { Red(3), Red(4) }) == 0);
		TestTrue(TEXT("sets: every colour once"), Sum(Hundred, { Red(9), Black(9), Blue(9) }) == 27 && Sum(Hundred, { Red(9), Black(9), Blue(9), Yellow(9) }) == 36 && Sum(Hundred, { Red(9), Red(9, 1), Blue(9) }) == 0
			&& Sum(Hundred, { Red(9), Black(9), Blue(9), Yellow(9), Okey1 }) == 0);
		TestTrue(TEXT("an okey counts what it stands for"), Sum(Hundred, { Red(9), Okey1, Blue(9) }) == 27 && Sum(Hundred, { Red(3), Okey1, Red(5) }) == 12 && Sum(Hundred, { Red(3), Red(4), Okey1 }) == 12 && Sum(Hundred, { Red(12), Red(13), Okey1 }) == 36);
		TestTrue(TEXT("a tile with two okeys: the higher of run and set"), Sum(Hundred, { Red(5), Okey1, Okey2 }) == 18 && Sum(Hundred, { Okey1, Okey2, Red(13) }) == 39 && Sum(Hundred, { Okey1, Red(12), Okey2 }) == 36);
		TestTrue(TEXT("the false joker is the okey's own tile"), Sum(Hundred, { Yellow(7), False1, Yellow(5, 1) }) == 18 && Sum(Hundred, { Red(6), False1, Blue(6) }) == 18 && Sum(Hundred, { Red(4), Red(5), False1 }) == 0
			&& Sum(Hundred, { Red(6), False1, False2 }) == 0 && Sum(Hundred, { Red(6), False1, Okey1 }) == 18);
		TestTrue(TEXT("nothing without tiles"), Sum(Hundred, {}) == 0 && Sum(Hundred, { Red(3), Red(4), RYOkey::Closed }) == 0 && Sum(Hundred, { Red(3), Red(4), Okey1, Okey1 }) == 0);

		auto InOrder = [&](FTiles Tiles, const FTiles& Wanted) { return FRYOkeyGame::Order(Hundred, Tiles, Shown) && Tiles == Wanted; };
		TestTrue(TEXT("a run in order, the okey in its hole"), InOrder({ Red(7), Okey1, Red(4), Red(6) }, { Red(4), Okey1, Red(6), Red(7) }));
		TestTrue(TEXT("an okey without a hole at the high end"), InOrder({ Okey1, Red(5), Red(4) }, { Red(4), Red(5), Okey1 }) && InOrder({ Okey2, Red(5), Okey1 }, { Red(5), Okey1, Okey2 }));
		TestTrue(TEXT("and at the low end when there is no room"), InOrder({ Red(13), Okey1, Red(12) }, { Okey1, Red(12), Red(13) }) && InOrder({ Okey2, Red(11), Red(12), Okey1 }, { Okey1, Red(11), Red(12), Okey2 }));
		TestTrue(TEXT("a set by colour"), InOrder({ Yellow(9), Okey1, Red(9), Blue(9) }, { Red(9), Blue(9), Yellow(9), Okey1 }));
		FTiles None = { Red(7), Red(2), Red(4) };
		TestTrue(TEXT("no group stays as it is"), !FRYOkeyGame::Order(Hundred, None, Shown) && None == FTiles({ Red(7), Red(2), Red(4) }));

		auto Pair = [&](const FTiles& Tiles) { return FRYOkeyGame::IsPair(Tiles, Shown); };
		TestTrue(TEXT("pairs"), Pair({ Red(4), Red(4, 1) }) && Pair({ Okey1, Red(4) }) && Pair({ Okey1, Okey2 }) && Pair({ False1, False2 }) && Pair({ False1, Okey2 }));
		TestTrue(TEXT("no pairs"), !Pair({ Red(4), Black(4) }) && !Pair({ Red(4), Red(4) }) && !Pair({ Red(4), Red(4, 1), Okey1 }) && !Pair({ Red(6), False1 }) && !Pair({}));
	}

	// ---- what fits on the table
	{
		auto Fit = [&](const FTiles& Tiles, uint8 Tile, bool bAtFront = false)
		{
			FRYOkeyMeld Meld;
			Meld.Tiles = Tiles;
			bool bFront = false;
			return FRYOkeyGame::Fits(Meld, Tile, Shown, bFront) && bFront == bAtFront;
		};
		auto FitsNot = [&](const FTiles& Tiles, uint8 Tile) { return !Fit(Tiles, Tile, false) && !Fit(Tiles, Tile, true); };
		TestTrue(TEXT("both ends of a run"), Fit(Span(0, 4, 6), Red(7)) && Fit(Span(0, 4, 6), Red(3), true) && FitsNot(Span(0, 4, 6), Red(8)) && FitsNot(Span(0, 4, 6), Black(7)) && FitsNot(Span(0, 4, 6), Red(5, 1)));
		TestTrue(TEXT("nothing beyond 1 and 13"), FitsNot(Span(0, 11, 13), Red(1)) && FitsNot(Span(0, 1, 3), Red(13)) && FitsNot(Span(0, 1, 13), Okey1));
		TestTrue(TEXT("an okey: the high end first"), Fit(Span(0, 4, 6), Okey1) && Fit(Span(0, 11, 13), Okey1, true));
		TestTrue(TEXT("a run with okeys at its ends"), Fit({ Red(4), Red(5), Okey1 }, Red(7)) && FitsNot({ Red(4), Red(5), Okey1 }, Red(6)) && Fit({ Okey1, Red(12), Okey2 }, Red(10), true) && Fit({ Red(5), Okey1, Okey2 }, Red(8)));
		TestTrue(TEXT("the fourth colour of a set"), Fit({ Red(9), Black(9), Blue(9) }, Yellow(9)) && FitsNot({ Red(9), Black(9), Blue(9) }, Red(9, 1)) && Fit({ Red(9), Black(9), Okey1 }, Blue(9)) && Fit({ Red(9), Black(9), Blue(9) }, Okey1)
			&& FitsNot({ Red(9), Black(9), Blue(9), Yellow(9) }, Okey1) && Fit({ Red(13), Okey1, Okey2 }, Blue(13)));
		TestTrue(TEXT("the false joker as yellow six"), Fit(Span(3, 7, 9), False1, true) && Fit({ Red(6), Black(6), Blue(6) }, False1) && FitsNot(Span(0, 7, 9), False1));
		FRYOkeyMeld Pair;
		Pair.bPair = true;
		Pair.Tiles = { Red(4), Red(4, 1) };
		bool bFront = false;
		TestFalse(TEXT("nothing on a pair"), FRYOkeyGame::Fits(Pair, Okey1, Shown, bFront));
	}

	// ---- the best groups, against trying everything
	{
		int32 Hands = 0, WithGroups = 0;
		bool bBest = true, bProper = true, bSums = true, bPairs = true;
		for (int32 n = 0; n < 1200; ++n)
		{
			const uint8 Indicator = static_cast<uint8>(Stream.RandHelper(104));
			// out of a corner of the tiles, so that there is something to find
			const int32 Colours = 1 + Stream.RandHelper(4), Low = Stream.RandHelper(13), Wide = 3 + Stream.RandHelper(4);
			FTiles From, Hand;
			for (uint8 Tile = 0; Tile < RYOkey::NumTiles; ++Tile)
			{
				const uint8 Face = RYOkey::IsFalseJoker(Tile) ? RYOkey::OkeyFace(Indicator) : RYOkey::FaceOf(Tile);
				if (Tile != Indicator && !RYOkey::IsOkey(Tile, Indicator) && RYOkey::ColourOfFace(Face) < Colours && (RYOkey::NumberOfFace(Face) + 12 - Low) % 13 < Wide)
				{
					From.Add(Tile);
				}
			}
			const int32 Okeys = n % 3, Size = 3 + Stream.RandHelper(n % 8 ? 5 : 7); // most of them small: every tile more takes three times as long
			for (int32 i = 0; i < Okeys; ++i)
			{
				Hand.Add(static_cast<uint8>(RYOkey::OkeyFace(Indicator) + 52 * i));
			}
			while (Hand.Num() < Size && From.Num() > 0)
			{
				const int32 At = Stream.RandHelper(From.Num());
				Hand.Add(From[At]);
				From.RemoveAt(At);
			}
			for (const EMode Mode : { Plain, Hundred })
			{
				FGroups Groups;
				FTiles Rest;
				int32 Found = 0;
				FRYOkeyGame::Arrange(Mode, Hand, Indicator, false, Groups, Rest);
				bProper &= IsProper(Mode, Hand, Indicator, Groups, Rest, Found);
				bBest &= Found == BestByForce(Mode, Hand, Indicator);
				WithGroups += Groups.Num() > 0;
				++Hands;
				const int32 Known = WorthOf(Mode, Hand, Indicator), Sum = FRYOkeyGame::SumOf(Mode, Hand, Indicator);
				bSums &= Mode == Plain ? (Known > 0) == (Sum > 0) : Known == Sum;
			}
			// pairs: the equal ones and an okey for every single one
			FGroups Groups;
			FTiles Rest, Single;
			int32 Equal = 0;
			for (const uint8 Tile : Hand)
			{
				const uint8 Face = RYOkey::IsFalseJoker(Tile) ? RYOkey::OkeyFace(Indicator) : RYOkey::FaceOf(Tile);
				if (!RYOkey::IsOkey(Tile, Indicator))
				{
					if (Single.RemoveSingle(Face) > 0)
					{
						++Equal;
					}
					else
					{
						Single.Add(Face);
					}
				}
			}
			const int32 OkeysHeld = Hand.Num() - Equal * 2 - Single.Num();
			const int32 WithOkey = FMath::Min(OkeysHeld, Single.Num());
			FRYOkeyGame::Arrange(Hundred, Hand, Indicator, true, Groups, Rest);
			bPairs &= Groups.Num() == Equal + WithOkey + (OkeysHeld - WithOkey) / 2 && Groups.Num() * 2 + Rest.Num() == Hand.Num();
			for (const FTiles& Group : Groups)
			{
				bPairs &= FRYOkeyGame::IsPair(Group, Indicator);
			}
		}
		AddInfo(FString::Printf(TEXT("%d small hands compared with trying everything, %d of them with groups"), Hands, WithGroups));
		TestTrue(TEXT("nothing better can be made of a hand"), bBest);
		TestTrue(TEXT("every tile once, every group in order"), bProper);
		TestTrue(TEXT("the sum of a group"), bSums);
		TestTrue(TEXT("as many pairs as there are"), bPairs);

		FGroups Groups;
		FTiles Rest;
		FRYOkeyGame::Arrange(Hundred, { Red(3), Red(4), Black(12), Blue(12), Okey1 }, Shown, false, Groups, Rest);
		TestTrue(TEXT("the okey goes where it is worth most"), Groups == FGroups({ { Black(12), Blue(12), Okey1 } }) && Rest == FTiles({ Red(3), Red(4) }));
		FRYOkeyGame::Arrange(Hundred, {}, Shown, false, Groups, Rest);
		TestTrue(TEXT("an empty hand"), Groups.Num() == 0 && Rest.Num() == 0);
	}

	// ---- finishing the plain game: 14 tiles in groups and the one for the middle
	const FGroups Fourteen = { Span(0, 1, 5), Span(1, 11, 13), { Red(9), Blue(9), Yellow(9) }, { Black(2), Black(3), Okey1 } };
	const FGroups Pairs7 = { { Red(1), Red(1, 1) }, { Red(4), Red(4, 1) }, { Black(7), Black(7, 1) }, { Blue(2), Blue(2, 1) }, { Yellow(9), Yellow(9, 1) }, { Yellow(12), Yellow(12, 1) }, { Black(10), Okey1 } };
	auto With = [](const FGroups& Groups, const FTiles& More)
	{
		FTiles Tiles = Join(Groups);
		Tiles.Append(More);
		return Tiles;
	};
	{
		auto Throws = [&](const FTiles& Fifteen, uint8 Wanted) { return FRYOkeyGame::FindFinish(Fifteen, Shown) == Wanted; };
		const FTiles NoOkey = Join({ Span(0, 1, 5), Span(1, 11, 13), { Red(9), Blue(9), Yellow(9) }, Span(1, 2, 4) });
		TestTrue(TEXT("the tile that is left over"), Throws(With(Fourteen, { Blue(5) }), Blue(5)));
		TestTrue(TEXT("the okey if it is not needed"), Throws(With({ NoOkey }, { Okey1 }), Okey1));
		TestTrue(TEXT("seven pairs, one of the two single ones goes"), Throws(With(Pairs7, { Blue(5) }), Blue(5)) || Throws(With(Pairs7, { Blue(5) }), Black(10)));
		TestTrue(TEXT("seven pairs and the other okey"), RYOkey::IsOkey(FRYOkeyGame::FindFinish(With(Pairs7, { Okey2 }), Shown), Shown));
		TestTrue(TEXT("not finished"), Throws(Join({ Span(0, 1, 5), Span(1, 11, 13), { Red(9), Blue(9), Yellow(9) }, { Black(2), Black(3), Blue(4), Blue(6) } }), RYOkey::Closed));
		TestTrue(TEXT("not with fourteen tiles"), Throws(Join(Fourteen), RYOkey::Closed));

		FRYOkeyGame Game;
		// Player 1 begins with those tiles and finishes with Last
		auto Ends = [&](const FGroups& Hand, uint8 Last, const FGroups& Others = FGroups())
		{
			FGroups All = { With(Hand, { Last }) };
			All.Append(Others);
			return Game.StartWith(Plain, 3, 1, DeckOf(Plain, 3, All, Shown)) && Game.Finish(1, Last) == ENo::Yes && Game.IsOver() && Game.GetWinner() == 1 && Game.GetHand(1).Num() == 14
				&& Game.GetDiscards(1).Last() == Last && IsAllThere(Game);
		};
		auto Points = [&Game](int32 P0, int32 P1, int32 P2) { return Game.GetPoints(0) == P0 && Game.GetPoints(1) == P1 && Game.GetPoints(2) == P2; };
		TestTrue(TEXT("not with the wrong tile"), Game.StartWith(Plain, 3, 1, DeckOf(Plain, 3, { With(Fourteen, { Blue(5) }) }, Shown)) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(1, Red(1)); }, ENo::NotFinished)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(1, Blue(13)); }, ENo::NotYours) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(0, Blue(5)); }, ENo::NotYourTurn)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(1, Fourteen); }, ENo::NotYourTurn));
		bool bThrough = false;
		TestTrue(TEXT("G-234: thrown away anywhere it finishes, another tile does not"), Game.StartWith(Plain, 3, 1, DeckOf(Plain, 3, { With(Fourteen, { Blue(5) }) }, Shown)) && Game.Throw(1, Blue(5), bThrough) == ENo::Yes && bThrough
			&& Game.GetWinner() == 1 && Points(-2, 0, -2) && Game.StartWith(Plain, 3, 1, DeckOf(Plain, 3, { With(Fourteen, { Blue(5) }) }, Shown)) && Game.Throw(1, Red(1), bThrough) == ENo::Yes && !bThrough && Game.IsRunning());
		TestTrue(TEXT("an ordinary finish"), Ends(Fourteen, Blue(5)) && !Game.IsDoubleFinish() && Game.GetWinningGroups().Num() == 4 && Points(-2, 0, -2) && Game.GetIndicatorHolder() == -1);
		TestTrue(TEXT("with the okey: double"), Ends(Fourteen, Okey2) && Game.IsDoubleFinish() && Points(-4, 0, -4));
		TestTrue(TEXT("with seven pairs: double"), Ends(Pairs7, Blue(5)) && Game.IsDoubleFinish() && Game.GetWinningGroups().Num() == 7 && Points(-4, 0, -4));
		TestTrue(TEXT("with both: twice double"), Ends(Pairs7, Okey2) && Game.IsDoubleFinish() && Points(-8, 0, -8));
		// player 2 (the next one) got the twin of the indicator
		TestTrue(TEXT("the shown indicator"), Ends(Fourteen, Blue(5), { { Yellow(5, 1) } }) && Game.GetIndicatorHolder() == 2 && Points(-3, -1, -2) && Game.GetPenalty(0) == 1 && Game.GetPenalty(2) == 0);

		TestTrue(TEXT("a hand to nobody"), Game.StartWith(Plain, 3, 0, DeckOf(Plain, 3, { { Yellow(5, 1) } }, Shown)) && Points(0, -1, -1));
		PlayOut(Game);
		TestTrue(TEXT("the stock runs out"), Game.IsOver() && Game.GetWinner() == -1 && Game.GetStock() == 0 && Points(0, -1, -1) && Game.GetHand(0).Num() == 14 && Game.DrawStock(Game.GetTurn()) == ENo::NotYourTurn);

		FRYOkeyPoints Dear;
		Dear.Win = 5;
		Dear.ShownIndicator = 3;
		TestTrue(TEXT("other points"), Game.StartWith(Plain, 2, 0, DeckOf(Plain, 2, { With(Fourteen, { Blue(5) }), { Yellow(5, 1) } }, Shown), Dear) && Game.Finish(0, Blue(5)) == ENo::Yes && Game.GetPoints(0) == -3 && Game.GetPoints(1) == -5);
	}

	// ---- 101: opening
	{
		FRYOkeyGame Game;
		const FTiles High = Span(0, 10, 12), Tens = { Red(10, 1), Black(10), Yellow(10) }, Twelves = { Red(12, 1), Black(12), Yellow(12) }; // 33 + 30 + 36 = 99
		TestTrue(TEXT("a hand of 101"), Game.StartWith(Hundred, 2, 0, DeckOf(Hundred, 2, { With({ High, Tens, Twelves, Span(1, 1, 3) }, { Red(4), Blue(11), Blue(12), Okey1 }) }, Shown, { Red(13) })));
		TestTrue(TEXT("99 is too little"), Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { High, Tens, Twelves }); }, ENo::TooLittle));
		TestTrue(TEXT("a group that is none"), Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { High, Tens, Twelves, { Black(1), Black(2), Red(4) } }); }, ENo::NotAGroup)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, {}); }, ENo::NotAGroup) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { High, Tens, Twelves, {} }); }, ENo::NotAGroup));
		TestTrue(TEXT("a tile twice or not his"), Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { High, Tens, Twelves, Tens }); }, ENo::NotYours)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { High, Tens, Twelves, { Red(13), Black(13), Blue(13) } }); }, ENo::NotYours));
		TestTrue(TEXT("nothing on the table before"), Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 0, Okey1); }, ENo::OpenFirst));
		TestTrue(TEXT("105 is enough, in any order"), Game.Open(0, { { Red(12), Red(10), Red(11) }, Tens, Twelves, Span(1, 1, 3) }) == ENo::Yes && Game.HasOpened(0) && !Game.OpenedWithPairs(0) && Game.GetMelds().Num() == 4
			&& Game.GetMelds()[0].Tiles == High && Game.GetHand(0).Num() == 10 && IsAllThere(Game));
		TestTrue(TEXT("no pairs after that"), Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(0, { { Okey1, Red(4) } }); }, ENo::NotAGroup));
		TestTrue(TEXT("more groups need no 101"), Game.Open(0, { { Blue(11), Okey1, Blue(12) } }) == ENo::Yes && Game.GetMelds()[4].Tiles == FTiles({ Blue(11), Blue(12), Okey1 }));
		TestTrue(TEXT("a tile to a run and one that does not fit"), Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 0, Red(4)); }, ENo::DoesNotFit) && Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 9, Red(4)); }, ENo::DoesNotFit)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 0, Red(13)); }, ENo::NotYours));

		auto OpensWith = [&](const FGroups& Groups, ENo Wanted)
		{
			FRYOkeyGame G;
			return G.StartWith(Hundred, 2, 0, DeckOf(Hundred, 2, { Join(Groups) }, Shown)) && (Wanted == ENo::Yes ? G.Open(0, Groups) == ENo::Yes : Refuses(G, [&](FRYOkeyGame& Same) { return Same.Open(0, Groups); }, Wanted));
		};
		const FTiles To13 = Span(0, 10, 13), To12 = Span(1, 10, 12); // 46 + 33
		TestTrue(TEXT("100 is too little"), OpensWith({ To13, To12, { Red(7), Black(7), Blue(7) } }, ENo::TooLittle));
		TestTrue(TEXT("101 is enough"), OpensWith({ To13, To12, Span(2, 4, 7) }, ENo::Yes));
		TestTrue(TEXT("with an okey as well"), OpensWith({ To13, To12, { Blue(7), Okey1, Blue(5), Blue(4) } }, ENo::Yes));
		TestTrue(TEXT("five pairs, not four, not mixed"), OpensWith({ Pairs7[0], Pairs7[1], Pairs7[2], Pairs7[3], Pairs7[6] }, ENo::Yes) && OpensWith({ Pairs7[0], Pairs7[1], Pairs7[2], Pairs7[3] }, ENo::TooLittle)
			&& OpensWith({ Pairs7[0], Pairs7[1], Pairs7[2], Pairs7[3], Pairs7[4], Span(1, 11, 13) }, ENo::NotAGroup));

		// all twenty-two tiles
		TestTrue(TEXT("one tile has to stay"), OpensWith({ Span(0, 1, 13), Span(1, 7, 9), Span(2, 1, 3), { Red(10, 1), Black(10), Yellow(10) } }, ENo::KeepOne));
	}

	// ---- 101: the tile from the left
	{
		const FTiles Nines = { Red(9), Black(9), Blue(9) }, Run = Span(0, 10, 13), Run2 = Span(1, 10, 12), Low = { Yellow(1), Yellow(2) };
		FRYOkeyGame Game;
		auto Begin = [&](uint8 Thrown, const FTiles& More) // player 0 throws that away, player 1 has 27 + 46 + 33 = 106 and More
		{
			return Game.StartWith(Hundred, 2, 0, DeckOf(Hundred, 2, { { Thrown }, With({ Nines, Run, Run2 }, More) }, Shown, { Blue(13) })) && Game.Discard(0, Thrown) == ENo::Yes && Game.TakeLeft(1) == ENo::Yes && Game.GetTaken() == Thrown
				&& Game.GetDiscards(0).Num() == 0;
		};
		TestTrue(TEXT("nothing there to take or to give back"), Game.StartWith(Hundred, 2, 0, DeckOf(Hundred, 2, {}, Shown)) && Refuses(Game, [&](FRYOkeyGame& G) { return G.GiveBack(0); }, ENo::NothingThere)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.TakeLeft(0); }, ENo::AlreadyDrawn) && Game.Discard(0, Game.GetHand(0)[0]) == ENo::Yes && Game.DrawStock(1) == ENo::Yes && Game.Discard(1, Game.GetHand(1)[0]) == ENo::Yes);

		TestTrue(TEXT("taken"), Begin(Yellow(3), Low));
		TestTrue(TEXT("not without using it"), Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(1, Yellow(1)); }, ENo::UseTaken) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(1, Yellow(3)); }, ENo::UseTaken));
		TestTrue(TEXT("given back"), Game.GiveBack(1) == ENo::Yes && Game.GetTaken() == RYOkey::Closed && Game.MustDraw() && Game.GetDiscards(0).Last() == Yellow(3) && Game.GetHand(1).Num() == 21 && IsAllThere(Game));
		TestTrue(TEXT("and drawn from the stock"), Game.DrawStock(1) == ENo::Yes && Game.GetHand(1).Last() == Blue(13) && Game.Discard(1, Blue(13)) == ENo::Yes);

		TestTrue(TEXT("used in the opening"), Begin(Yellow(3), Low) && Game.Open(1, { Nines, Run, Run2, { Yellow(1), Yellow(2), Yellow(3) } }) == ENo::Yes && Game.GetTaken() == RYOkey::Closed
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.GiveBack(1); }, ENo::NothingThere) && Game.Discard(1, Game.GetHand(1).Last()) == ENo::Yes);
		TestTrue(TEXT("opened without it, then it has to be used"), Begin(Yellow(3), Low) && Game.Open(1, { Nines, Run, Run2 }) == ENo::Yes && Game.GetTaken() == Yellow(3)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.GiveBack(1); }, ENo::UseTaken) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Discard(1, Yellow(1)); }, ENo::UseTaken)
			&& Game.UseTaken(1) && Game.GetTaken() == RYOkey::Closed && Game.Discard(1, Game.GetHand(1).Last()) == ENo::Yes);
		TestTrue(TEXT("added to what lies there"), Begin(Yellow(9), {}) && Game.Open(1, { Nines, Run, Run2 }) == ENo::Yes && Game.AddTo(1, 0, Yellow(9)) == ENo::Yes && Game.GetTaken() == RYOkey::Closed && Game.GetMelds()[0].Tiles.Num() == 4);
		TestTrue(TEXT("nothing laid down that would leave him with a tile he can neither use nor give back"), Begin(Yellow(3), { Blue(2), Blue(6), Blue(12), Black(7), Red(6), Yellow(8), Yellow(11), Black(4), Red(7), Black(5), Black(1) })
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(1, { Nines, Run, Run2 }); }, ENo::UseTaken) && Game.GiveBack(1) == ENo::Yes);
	}

	// ---- 101: the end of a hand and what it costs
	{
		const FGroups Opening = { Span(0, 1, 12), Span(1, 7, 9), { Black(10), Blue(10), Yellow(10) } }; // 78 + 24 + 30
		const FTiles Later = Span(2, 1, 3);
		const FGroups Others = { { Black(13), Blue(13), Yellow(13) }, { Black(12), Blue(12), Yellow(12) }, { Black(11), Blue(11), Yellow(11) } }; // 39 + 36 + 33
		const FTiles Left = { Okey1, False1, Red(2, 1), Black(2), Black(2, 1), Blue(4), Blue(4, 1), Yellow(2), Yellow(2, 1), Yellow(4), Red(4, 1), Black(4) }; // 101 + 6 and 30
		const FGroups FivePairs = { { Black(5), Black(5, 1) }, { Blue(8), Blue(8, 1) }, { Yellow(8), Yellow(8, 1) }, { Blue(7), Blue(7, 1) }, { Yellow(7), Yellow(7, 1) } };
		const FTiles LeftPairs = { False1, Red(2, 1), Black(2), Yellow(1), Blue(4), Yellow(3), Yellow(4), Red(4, 1), Black(4), Black(12), Blue(12) }; // 6 + 2 + 2 + 1 + 4 + 3 + 4 + 4 + 4 + 12 + 12 = 54
		FRYOkeyGame Game;
		auto Points = [&Game](int32 P0, int32 P1, int32 P2) { return Game.GetPoints(0) == P0 && Game.GetPoints(1) == P1 && Game.GetPoints(2) == P2; };

		// player 0 is through in his first turn: he had not opened before
		TestTrue(TEXT("all at once"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With({ Join(Opening), Later }, { Black(1) }) }, Shown)) && Game.Open(0, Opening) == ENo::Yes && Game.Open(0, { Later }) == ENo::Yes
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 0, Black(1)); }, ENo::DoesNotFit) && Points(0, 0, 0) && Game.Discard(0, Black(1)) == ENo::Yes);
		TestTrue(TEXT("counts double"), Game.IsOver() && Game.GetWinner() == 0 && Game.IsDoubleFinish() && Points(-202, 404, 404) && Game.GetMelds().Num() == 4 && Game.GetDiscards(0).Last() == Black(1) && IsAllThere(Game));
		TestTrue(TEXT("the last tile cannot be laid down"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With({ Join(Opening), Later }, { Red(13) }) }, Shown)) && Game.Open(0, Opening) == ENo::Yes && Game.Open(0, { Later }) == ENo::Yes
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(0, 0, Red(13)); }, ENo::KeepOne) && Game.Discard(0, Red(13)) == ENo::Yes && Points(-202, 404, 404)); // it fits, but it is the last one: no penalty

		// he opens, player 1 opens, player 2 does not, player 0 is through in his second turn with Last
		auto Second = [&](const FGroups& First, const FTiles& FirstLeft, const FGroups& Theirs, const FTiles& TheirLeft, uint8 Last)
		{
			return Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With(First, With({ FirstLeft }, { Black(1) })), With(Theirs, TheirLeft) }, Shown, { Yellow(8), Blue(6), Last }))
				&& Game.Open(0, First) == ENo::Yes && Game.Discard(0, Black(1)) == ENo::Yes
				&& Game.DrawStock(1) == ENo::Yes && Game.Open(1, Theirs) == ENo::Yes && Game.Discard(1, Game.GetHand(1).Last()) == ENo::Yes
				&& Game.DrawStock(2) == ENo::Yes && Game.Discard(2, Blue(6)) == ENo::Yes && Points(0, 0, 0)
				&& Game.DrawStock(0) == ENo::Yes && Game.Open(0, { FirstLeft }) == ENo::Yes && Game.Discard(0, Last) == ENo::Yes && Game.GetWinner() == 0 && IsAllThere(Game);
		};
		TestTrue(TEXT("a finish after opening before: what is left counts, an okey 101, the false joker as the okey's number"), Second(Opening, Later, Others, Left, Yellow(7)) && !Game.IsDoubleFinish() && Points(-101, 101 + 6 + 30, 202));
		TestTrue(TEXT("with the okey: everything double"), Second(Opening, Later, Others, Left, Okey2) && Game.IsDoubleFinish() && Points(-202, 2 * 137, 404));
		TestTrue(TEXT("who opened with pairs counts twice"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With(Opening, With({ Later }, { Black(1) })), With(FivePairs, LeftPairs) }, Shown, { Red(13), Blue(6), Yellow(9) }))
			&& Game.Open(0, Opening) == ENo::Yes && Game.Discard(0, Black(1)) == ENo::Yes && Game.DrawStock(1) == ENo::Yes && Game.Open(1, FivePairs) == ENo::Yes && Game.OpenedWithPairs(1)
			&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Open(1, { { Red(4, 1), Blue(4), Yellow(4) } }); }, ENo::NotAGroup) && Refuses(Game, [&](FRYOkeyGame& G) { return G.AddTo(1, 3, Red(2, 1)); }, ENo::DoesNotFit)
			&& Game.AddTo(1, 0, Red(13)) == ENo::Yes && Game.Discard(1, Blue(12)) == ENo::Yes && Game.GetPoints(1) == 0 // pairs may add to runs as well
			&& Game.DrawStock(2) == ENo::Yes && Game.Discard(2, Blue(6)) == ENo::Yes && Game.DrawStock(0) == ENo::Yes && Game.Open(0, { Later }) == ENo::Yes && Game.Discard(0, Yellow(9)) == ENo::Yes);
		TestTrue(TEXT("their sum"), !Game.IsDoubleFinish() && Points(-101, 2 * (54 - 12), 202));

		// The finisher opened with pairs. With the last two tiles he adds one to a set of player 1 and throws the other away.
		const FGroups MorePairs = { { Red(1), Red(1, 1) }, { Red(3), Red(3, 1) }, { Red(5), Red(5, 1) }, { Red(9), Red(9, 1) }, { Red(11), Red(11, 1) } };
		TestTrue(TEXT("a finish with pairs"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With({ Join(FivePairs), Join(MorePairs) }, { Blue(1), Black(1) }), With(Others, Left) }, Shown, { Yellow(9), Blue(6), Red(13) }))
			&& Game.Open(0, FivePairs) == ENo::Yes && Game.Open(0, MorePairs) == ENo::Yes && Game.Discard(0, Black(1)) == ENo::Yes
			&& Game.DrawStock(1) == ENo::Yes && Game.Open(1, Others) == ENo::Yes && Game.Discard(1, Yellow(9)) == ENo::Yes && Game.DrawStock(2) == ENo::Yes && Game.Discard(2, Blue(6)) == ENo::Yes
			&& Game.DrawStock(0) == ENo::Yes && Game.AddTo(0, 10, Red(13)) == ENo::Yes && Game.Discard(0, Blue(1)) == ENo::Yes);
		TestTrue(TEXT("counts double too"), Game.GetWinner() == 0 && Game.IsDoubleFinish() && Points(-202, 2 * 137, 404));

		// ---- G-234: thrown away anywhere, the last tile finishes when the rest is in groups
		{
			const FTiles Ready = With({ Join(Opening), Later }, { Black(1) }); // opened from the hand
			bool bEnds = false;
			const auto Start = [&](const FTiles& First, const FTiles& Next = FTiles()) { return Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { First }, Shown, Next)); };
			TestTrue(TEXT("all from the hand: double"), Start(Ready) && FRYOkeyGame::CanFinish(Hundred, Ready, Black(1), Shown, false, false, 101) && Game.Throw(0, Black(1), bEnds) == ENo::Yes && bEnds
				&& Game.GetWinner() == 0 && Game.IsDoubleFinish() && Points(-202, 404, 404) && Game.GetDiscards(0).Last() == Black(1) && IsAllThere(Game));
			TestTrue(TEXT("Finish does the same"), Start(Ready) && Game.Finish(0, Black(1)) == ENo::Yes && Game.IsOver() && Points(-202, 404, 404));
			TestTrue(TEXT("another tile is only thrown away"), Start(Ready) && !FRYOkeyGame::CanFinish(Hundred, Ready, Red(12), Shown, false, false, 101)
				&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(0, Red(12)); }, ENo::NotFinished) && Game.Throw(0, Red(12), bEnds) == ENo::Yes && !bEnds && Game.IsRunning() && !Game.HasOpened(0));
			TestTrue(TEXT("nor one that is not his, or out of turn"), Start(Ready) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Throw(0, Red(13), bEnds); }, ENo::NotYours)
				&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Throw(1, G.GetHand(1)[0], bEnds); }, ENo::NotYourTurn));
			// 21 tiles in groups that are worth less than 101
			const FTiles Cheap = With({ Span(0, 1, 5), Span(1, 1, 5), Span(2, 1, 5), Span(3, 1, 3), { Red(6, 1), Black(6), Blue(6) } }, { Yellow(9) });
			TestTrue(TEXT("less than 101 is no finish"), Start(Cheap) && Refuses(Game, [&](FRYOkeyGame& G) { return G.Finish(0, Yellow(9)); }, ENo::TooLittle)
				&& !FRYOkeyGame::CanFinish(Hundred, Cheap, Yellow(9), Shown, false, false, 101) && Game.Throw(0, Yellow(9), bEnds) == ENo::Yes && !bEnds && Game.IsRunning());
			// Opened in his first turn, the rest in the second one
			TestTrue(TEXT("a finish after opening before"), Start(With(Opening, With({ Later }, { Black(1) })), { Yellow(8), Blue(6), Yellow(7) }) && Game.Open(0, Opening) == ENo::Yes && Game.Discard(0, Black(1)) == ENo::Yes
				&& Game.DrawStock(1) == ENo::Yes && Game.Discard(1, Yellow(8)) == ENo::Yes && Game.DrawStock(2) == ENo::Yes && Game.Discard(2, Blue(6)) == ENo::Yes
				&& Refuses(Game, [&](FRYOkeyGame& G) { return G.Throw(0, Later[0], bEnds); }, ENo::DrawFirst) && Game.DrawStock(0) == ENo::Yes && Game.Throw(0, Yellow(7), bEnds) == ENo::Yes && bEnds
				&& Game.GetWinner() == 0 && !Game.IsDoubleFinish() && Points(-101, 202, 202));
			TestTrue(TEXT("who opened with pairs needs pairs"), FRYOkeyGame::CanFinish(Hundred, { Red(1), Red(1, 1), Blue(9) }, Blue(9), Shown, true, true, 101)
				&& !FRYOkeyGame::CanFinish(Hundred, With({ Later }, { Blue(9) }), Blue(9), Shown, true, true, 101) && FRYOkeyGame::CanFinish(Hundred, With({ Later }, { Blue(9) }), Blue(9), Shown, true, false, 101));
		}

		// ---- penalties
		const FTiles Loose = { Blue(1), Black(4), Blue(7) }; // nothing with each other
		auto Penalty = [&](uint8 Thrown, const FTiles& More) // player 0 has opened and throws that away
		{
			return Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With(Opening, With({ More }, { Thrown })) }, Shown, { Black(6), Red(2, 1), Black(13) })) && Game.Open(0, Opening) == ENo::Yes && Game.Discard(0, Thrown) == ENo::Yes ? Game.GetPenalty(0) : -1;
		};
		TestEqual(TEXT("a tile that fits nowhere"), Penalty(Black(1), Loose), 0);
		TestEqual(TEXT("an okey thrown away"), Penalty(Okey1, Loose), 101);
		TestEqual(TEXT("a tile that fits on a run"), Penalty(Red(13), Loose), 101);
		TestEqual(TEXT("a tile that fits on a set"), Penalty(Red(10, 1), Loose), 101);
		TestTrue(TEXT("it shows at once"), Points(101, 0, 0));
		TestTrue(TEXT("for somebody who has not opened too"), Game.DrawStock(1) == ENo::Yes && Game.Discard(1, Black(6)) == ENo::Yes && Points(101, 101, 0));
		PlayOut(Game);
		int32 Sum = 0;
		for (const uint8 Tile : Game.GetHand(0))
		{
			Sum += RYOkey::IsOkey(Tile, Shown) ? 101 : RYOkey::IsFalseJoker(Tile) ? 6 : RYOkey::NumberOfFace(RYOkey::FaceOf(Tile));
		}
		TestTrue(TEXT("the stock runs out: no winner, nothing double, the penalties on top"), Game.GetStock() == 0 && Game.GetWinner() == -1 && !Game.IsDoubleFinish()
			&& Points(Sum + Game.GetPenalty(0), 202 + Game.GetPenalty(1), 202 + Game.GetPenalty(2)) && Game.GetPenalty(1) >= 101 && Game.GetHand(0).Num() == 3);

		// a penalty is not doubled by a double finish
		TestTrue(TEXT("penalties never double"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { { Okey2 }, With({ Join(Opening), Later }, {}) }, Shown, { Black(1) })) && Game.Discard(0, Okey2) == ENo::Yes && Game.DrawStock(1) == ENo::Yes
			&& Game.Open(1, Opening) == ENo::Yes && Game.Open(1, { Later }) == ENo::Yes && Game.Discard(1, Black(1)) == ENo::Yes && Points(404 + 101, -202, 404));

		// what the server throws away for somebody
		TestTrue(TEXT("no okey and nothing that fits while there is something else"), Game.StartWith(Hundred, 3, 0, DeckOf(Hundred, 3, { With(Opening, { Okey1, Red(13), Blue(1) }) }, Shown)) && Game.Open(0, Opening) == ENo::Yes
			&& !RYOkey::IsOkey(Game.PickDiscard(0), Shown) && Game.PickDiscard(0) != Red(13));
	}

	// ---- quick enough while somebody plays: crowded hands with both okeys have the most ways
	{
		double Slowest[2] = { 0.0, 0.0 };
		auto Time = [&](EMode Mode, const FTiles& Hand, uint8 Indicator)
		{
			double Best = 1.0;
			for (int32 i = 0; i < 3; ++i) // the machine may be busy with something else
			{
				FGroups Groups;
				FTiles Rest;
				const double From = FPlatformTime::Seconds();
				FRYOkeyGame::Arrange(Mode, Hand, Indicator, false, Groups, Rest);
				Best = FMath::Min(Best, FPlatformTime::Seconds() - From);
			}
			double& Worst = Slowest[Mode == EMode::Plain ? 0 : 1];
			Worst = FMath::Max(Worst, Best);
		};
		for (int32 n = 0; n < 600; ++n)
		{
			const int32 Colours = 1 + Stream.RandHelper(4), Low = Stream.RandHelper(13), Wide = 3 + Stream.RandHelper(6);
			FTiles From, Hand = { Okey1, Okey2 };
			for (uint8 Tile = 0; Tile < 104; ++Tile)
			{
				if (RYOkey::ColourOfFace(RYOkey::FaceOf(Tile)) < Colours && (Tile % 13 + 13 - Low) % 13 < Wide && !RYOkey::IsOkey(Tile, Shown) && Tile != Shown)
				{
					From.Add(Tile);
				}
			}
			while (Hand.Num() < 22 && From.Num() > 0)
			{
				const int32 At = Stream.RandHelper(From.Num());
				Hand.Add(From[At]);
				From.RemoveAt(At);
			}
			Time(Hundred, Hand, Shown);
			Time(Plain, Hand, Shown);
		}
		AddInfo(FString::Printf(TEXT("the slowest hand of 22 with two okeys: %.3f ms plain (where nobody has more than 15), %.3f ms 101"), Slowest[0] * 1000.0, Slowest[1] * 1000.0));
		TestTrue(TEXT("arranged in less than 25 ms"), Slowest[0] < 0.025 && Slowest[1] < 0.025);
	}
	return true;
}

#endif
