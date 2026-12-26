// G-09: the rules of the casino ship's games without starting the game.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Casino; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/CasinoGame.h"
#include "Activities/CasinoRules.h"
#include "Activities/RouletteBets.h"
#include "Activities/PistiRules.h"
#include "Activities/SlotMachine.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/TestIsland.h"
#include "Math/RandomStream.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCasinoRouletteTest, "RocketYard.Casino.Roulette", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCasinoRouletteBetsTest, "RocketYard.Casino.RouletteBets", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCasinoSlotTest, "RocketYard.Casino.Slot", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCasinoBlackjackTest, "RocketYard.Casino.Blackjack", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCasinoMoneyTest, "RocketYard.Casino.Money", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYCasinoRouletteTest::RunTest(const FString& Parameters)
{
	using namespace RYCasino;
	TSet<int32> Numbers;
	int32 Reds = 0;
	for (int32 i = 0; i < NumPockets; ++i)
	{
		Numbers.Add(NumberInPocket(i));
		TestEqual(TEXT("pocket and number belong together"), PocketOf(NumberInPocket(i)), i);
		Reds += IsRed(i) ? 1 : 0;
		if (i > 1)
		{
			TestTrue(TEXT("red and black take turns round the wheel"), IsRed(NumberInPocket(i)) != IsRed(NumberInPocket(i - 1)));
		}
	}
	TestTrue(TEXT("37 numbers, 18 of them red"), Numbers.Num() == 37 && Reds == 18);
	for (int32 Field = 0; Field < NumFields; ++Field)
	{
		int32 Back = 0;
		for (int32 Number = 0; Number < NumPockets; ++Number)
		{
			Back += FieldPays(Field, Number);
		}
		TestEqual(FString::Printf(TEXT("%s: 36 come back for 37 stakes"), *FieldName(Field)), Back, 36);
		TestEqual(FString::Printf(TEXT("%s: its place on the cloth"), *FieldName(Field)), FieldAt(FieldMiddle(Field)), Field);
	}
	TestTrue(TEXT("beside the cloth is no field"), FieldAt(FVector2D(100, 0)) == INDEX_NONE && FieldAt(FVector2D(290, 0)) == INDEX_NONE && FieldAt(FVector2D(110, 15)) == INDEX_NONE && FieldAt(FVector2D(150, 40)) == INDEX_NONE);

	// G-168: a chip on a line plays for exactly the numbers that touch it, a chip at the edge of a street for the three of the street
	TestTrue(TEXT("the old fields have kept their numbers"), FirstRow == 37 && FirstDozen == 40 && FirstEven == 43 && FirstSplit == 49
		&& FieldPays(17, 17) == 36 && FieldPays(FirstRow, 1) == 3 && FieldPays(FirstDozen + 2, 36) == 3 && FieldPays(FirstEven + 2, 1) == 2 && FieldPays(FirstEven + 3, 1) == 0);
	TSet<FString> Names;
	for (int32 Field = FirstSplit; Field < NumFields; ++Field)
	{
		const FVector2D Spot = FieldMiddle(Field);
		const bool bStreet = Field >= FirstStreet;
		int32 Covers = 0;
		bool bRight = true;
		for (int32 Number = 0; Number < NumPockets; ++Number)
		{
			const FBox2D Box = FieldBox(Number);
			const bool bTouches = bStreet ? Spot.X > Box.Min.X + 0.1 && Spot.X < Box.Max.X - 0.1 : Box.ExpandBy(0.1).IsInside(Spot);
			bRight &= bTouches == FieldCovers(Field, Number);
			Covers += FieldCovers(Field, Number) ? 1 : 0;
		}
		TestTrue(FString::Printf(TEXT("%s covers its neighbours and nothing else"), *FieldName(Field)), bRight && Covers == (bStreet ? 3 : Field >= FirstCorner ? 4 : 2) && Covers * FieldTimes(Field) == 36);
		Names.Add(FieldName(Field));
	}
	TestTrue(TEXT("60 splits, 22 corners, 12 streets, all different"), FirstCorner - FirstSplit == 60 && FirstStreet - FirstCorner == 22 && NumFields - FirstStreet == 12 && Names.Num() == 94);
	int32 Wrong = 0;
	TSet<int32> Reached;
	for (double X = 100.0; X < 292.0; X += 0.37)
	{
		for (double Y = -36.0; Y < 34.0; Y += 0.37)
		{
			const int32 Field = FieldAt(FVector2D(X, Y));
			if (Field == INDEX_NONE)
			{
				continue;
			}
			Reached.Add(Field);
			if (Field < FirstSplit)
			{
				Wrong += FieldBox(Field).ExpandBy(0.01).IsInside(FVector2D(X, Y)) ? 0 : 1;
				continue;
			}
			for (int32 Number = 0; Number < NumPockets && Field < FirstStreet; ++Number)
			{
				Wrong += FieldCovers(Field, Number) && !FieldBox(Number).ExpandBy(2.7).IsInside(FVector2D(X, Y)) ? 1 : 0;
			}
			Wrong += Field >= FirstStreet && FMath::Abs(Y - FieldMiddle(Field).Y) > 3.1 ? 1 : 0;
		}
	}
	TestTrue(FString::Printf(TEXT("the pointer gets what it touches (%d wrong), and it gets to every field (%d)"), Wrong, Reached.Num()), Wrong == 0 && Reached.Num() == NumFields);
	return true;
}

// G-168: what a player may do with his chips. The server runs the same rules
bool FRYCasinoRouletteBetsTest::RunTest(const FString& Parameters)
{
	using namespace RYRouletteBets;
	FLaw Law;
	Law.Chips = { 5, 10, 25, 50 };
	Law.MaxPerField = 200;
	Law.MaxFields = 12;
	FPiles Mine, Last;
	int32 Cost = 0;
	TestTrue(TEXT("a chip costs what it is worth"), Apply(Lay(17, 1), Mine, Law, Last, 1000, Cost) == EAnswer::Done && Cost == 10 && Total(Mine, Law) == 10);
	TestTrue(TEXT("nobody lays more than he has"), Apply(Lay(17, 3), Mine, Law, Last, 49, Cost) == EAnswer::NoMoney && Cost == 0 && Total(Mine, Law) == 10);
	for (int32 i = 0; i < 3; ++i)
	{
		Apply(Lay(17, 3), Mine, Law, Last, 1000, Cost);
	}
	TestTrue(TEXT("the field's maximum holds"), Total(Mine, Law) == 160 && Apply(Lay(17, 3), Mine, Law, Last, 1000, Cost) == EAnswer::FieldFull && Total(Mine, Law) == 160);
	TestTrue(TEXT("the last chip comes back first"), Apply(Take(17), Mine, Law, Last, 0, Cost) == EAnswer::Done && Cost == -50 && Total(Mine, Law) == 110);
	TestTrue(TEXT("no chip comes from an empty field"), Apply(Take(18), Mine, Law, Last, 0, Cost) == EAnswer::Nothing && Cost == 0);

	const int32 Split = RYCasino::FieldAt(FVector2D(0.5 * (RYCasino::FieldMiddle(17).X + RYCasino::FieldMiddle(20).X), RYCasino::FieldMiddle(17).Y));
	Apply(Lay(Split, 2), Mine, Law, Last, 1000, Cost);
	TestTrue(TEXT("17 pays the number and the split 17/20"), RYCasino::FieldName(Split) == TEXT("17/20") && Back(Mine, Law, 17) == 110 * 36 + 25 * 18 && Back(Mine, Law, 20) == 25 * 18 && Back(Mine, Law, 0) == 0);

	TestTrue(TEXT("double lays every chip once more, as far as the field has room"), Apply(Double, Mine, Law, Last, 1000, Cost) == EAnswer::Done && Cost == 85 && Worth(*On(Mine, 17), Law) == 170 && Worth(*On(Mine, Split), Law) == 50);
	TestTrue(TEXT("double needs the money for all of it"), Apply(Double, Mine, Law, Last, 5, Cost) == EAnswer::NoMoney && Total(Mine, Law) == 220);

	Last = Mine;
	TestTrue(TEXT("the same bet twice is no bet"), Apply(Repeat, Mine, Law, Last, 1000, Cost) == EAnswer::Nothing);
	TestTrue(TEXT("clear gives everything back"), Apply(Clear, Mine, Law, Last, 0, Cost) == EAnswer::Done && Cost == -220 && Mine.Num() == 0);
	TestTrue(TEXT("nothing to clear, nothing to double"), Apply(Clear, Mine, Law, Last, 0, Cost) == EAnswer::Nothing && Apply(Double, Mine, Law, Last, 1000, Cost) == EAnswer::Nothing);
	Apply(Lay(3, 0), Mine, Law, Last, 1000, Cost);
	TestTrue(TEXT("repeat is all or nothing"), Apply(Repeat, Mine, Law, Last, 214, Cost) == EAnswer::NoMoney && Total(Mine, Law) == 5);
	TestTrue(TEXT("repeat lays the last bet instead of what lies there"), Apply(Repeat, Mine, Law, Last, 215, Cost) == EAnswer::Done && Cost == 215 && Mine == Last);

	Mine.Reset();
	for (int32 Field = 0; Field < Law.MaxFields; ++Field)
	{
		Apply(Lay(Field, 0), Mine, Law, Last, 1000, Cost);
	}
	TestTrue(TEXT("so many fields and no more"), Mine.Num() == 12 && Apply(Lay(40, 0), Mine, Law, Last, 1000, Cost) == EAnswer::TooManyFields && Apply(Lay(0, 0), Mine, Law, Last, 1000, Cost) == EAnswer::Done);

	const int32 Before = Total(Mine, Law);
	for (const int32 Nonsense : { -1, MIN_int32, MAX_int32, Lay(RYCasino::NumFields, 0), Lay(999, 0), Lay(0, 4), Lay(0, 89), Take(RYCasino::NumFields), Take(-1), Ready, Clear + 1 })
	{
		TestTrue(FString::Printf(TEXT("%d means nothing"), Nonsense), Apply(Nonsense, Mine, Law, Last, 1000, Cost) == EAnswer::Nothing && Cost == 0 && Total(Mine, Law) == Before);
	}

	// Whatever a player does, no coin is made and none is lost
	FRandomStream Random(168);
	constexpr int32 Coins = 700;
	int32 Purse = Coins, Bad = 0;
	Mine.Reset();
	Last.Reset();
	for (int32 i = 0; i < 20000; ++i)
	{
		const int32 What = Random.RandRange(0, 99);
		const int32 Field = Random.RandRange(0, What % 2 ? 15 : RYCasino::NumFields);
		const int32 Choice = What < 60 ? Lay(Field, Random.RandRange(0, 4)) : What < 85 ? Take(Field) : What < 91 ? Double : What < 97 ? Repeat : Clear;
		if (Apply(Choice, Mine, Law, Last, Purse, Cost) == EAnswer::Done)
		{
			Purse -= Cost;
		}
		TSet<uint8> Fields;
		for (const FRYRoulettePile& Pile : Mine)
		{
			Fields.Add(Pile.Field);
			Bad += Pile.Chips.Num() == 0 || Worth(Pile, Law) > Law.MaxPerField ? 1 : 0;
		}
		Bad += Purse < 0 || Purse + Total(Mine, Law) != Coins || Mine.Num() > Law.MaxFields || Fields.Num() != Mine.Num() ? 1 : 0;
		if (What == 50)
		{
			Last = Mine; // as after a round
		}
	}
	TestEqual(TEXT("20000 random choices: money and limits hold"), Bad, 0);
	return true;
}

bool FRYCasinoSlotTest::RunTest(const FString& Parameters)
{
	const TArray<const FSlotPayRow*> Table = ASlotMachine::Pays();
	if (!TestTrue(TEXT("DT_SlotPays has rows"), Table.Num() >= 5))
	{
		return false;
	}
	float Chance = 0.f, Back = 0.f;
	for (const FSlotPayRow* Row : Table)
	{
		Chance += Row->Chance;
		Back += Row->Chance * Row->Pays;
	}
	AddInfo(FString::Printf(TEXT("a win in %.1f %% of the spins, %.1f %% of the stakes come back"), Chance * 100.f, Back * 100.f));
	TestTrue(TEXT("the house keeps a little, not too much"), Back > 0.85f && Back < 0.98f && Chance < 0.5f);
	FRandomStream Random(4711);
	constexpr int32 Spins = 200000;
	int64 Won = 0;
	int32 Wins = 0;
	for (int32 i = 0; i < Spins; ++i)
	{
		uint8 Stops[3];
		RYCasino::DrawSlot(Table, [&Random] { return Random.FRand(); }, Stops);
		const int32 Pays = RYCasino::SlotPays(Table, Stops);
		Won += Pays;
		Wins += Pays > 0 ? 1 : 0;
	}
	const float Real = static_cast<float>(Won) / Spins, RealWins = static_cast<float>(Wins) / Spins;
	TestTrue(FString::Printf(TEXT("drawn: %.3f back, %.3f wins"), Real, RealWins), FMath::Abs(Real - Back) < 0.04f && FMath::Abs(RealWins - Chance) < 0.01f);
	return true;
}

bool FRYCasinoBlackjackTest::RunTest(const FString& Parameters)
{
	using RYPisti::Make;
	using EStage = FRYBlackjack::EStage;
	const auto DeckOf = [](std::initializer_list<uint8> First)
	{
		TArray<uint8> Order(First);
		for (uint8 Card = 0; Card < RYPisti::NumCards; ++Card)
		{
			Order.AddUnique(Card);
		}
		Algo::Reverse(Order);
		return Order;
	};
	const auto Run = [](FRYBlackjack& G) { while (G.Step()) {} };
	bool bSoft = false;
	TestTrue(TEXT("aces"), RYCasino::HandValue({ Make(0, 0), Make(1, 0) }, &bSoft) == 12 && bSoft && RYCasino::HandValue({ Make(0, 0), Make(1, 12), Make(2, 5) }, &bSoft) == 17 && !bSoft);

	constexpr int32 NumHands = FRYBlackjack::NumHands;
	const int32 One[NumHands] = { 0, 20 };
	FRYBlackjack G;
	// player ace king, house nine seven
	TestTrue(TEXT("starts"), G.StartWith(One, DeckOf({ Make(0, 0), Make(1, 8), Make(0, 12), Make(1, 6) })));
	Run(G);
	TestTrue(TEXT("blackjack pays three to two"), G.GetStage() == EStage::Done && G.GetState(1) == ERYBlackjackHand::Blackjack && G.GetReturn(1) == 50);
	// both have it
	G.StartWith(One, DeckOf({ Make(0, 0), Make(1, 0), Make(0, 12), Make(1, 12) }));
	Run(G);
	TestTrue(TEXT("against a blackjack of the house the stake comes back"), G.GetStage() == EStage::Done && G.GetReturn(1) == 20);
	// ten six against ten six: hits a five = 21, house draws a king
	G.StartWith(One, DeckOf({ Make(0, 9), Make(1, 9), Make(0, 5), Make(1, 5), Make(2, 4), Make(3, 12) }));
	Run(G);
	TestTrue(TEXT("the player's turn; the hole card is closed"), G.GetStage() == EStage::Players && G.GetTurn() == 1 && G.IsHoleClosed() && !G.Hit(0));
	TestTrue(TEXT("21 stands by itself"), G.Hit(1) && G.GetState(1) == ERYBlackjackHand::Stands && !G.Hit(1));
	Run(G);
	TestTrue(TEXT("the house draws to 16 and goes bust"), G.GetHouse().Num() == 3 && RYCasino::HandValue(G.GetHouse()) == 26 && G.GetReturn(1) == 40);
	// double: five six + ten = 21 against 17
	G.StartWith(One, DeckOf({ Make(0, 4), Make(1, 9), Make(0, 5), Make(1, 6), Make(2, 9) }));
	Run(G);
	TestTrue(TEXT("twice the stake for one card"), G.Double(1) && G.GetBet(1) == 40 && G.GetStage() == EStage::House);
	Run(G);
	TestEqual(TEXT("and twice the win"), G.GetReturn(1), 80);
	// everybody bust: the house shows its card and draws nothing
	const int32 Two[NumHands] = { 10, 0, 0, 0, 0, 0, 0, 10 };
	G.StartWith(Two, DeckOf({ Make(0, 9), Make(1, 9), Make(2, 9), Make(0, 5), Make(1, 5), Make(2, 1), Make(3, 9), Make(3, 12) }));
	Run(G);
	TestTrue(TEXT("one after the other"), G.GetTurn() == 0 && G.Hit(0) && G.GetState(0) == ERYBlackjackHand::Bust && G.GetTurn() == 7 && G.Hit(7) && G.GetStage() == EStage::House);
	Run(G);
	TestTrue(TEXT("no card for a won round"), G.GetHouse().Num() == 2 && !G.IsHoleClosed() && G.GetReturn(0) == 0 && G.GetReturn(7) == 0);

	// Many rounds at a full table: seven plain players (stand on 17 like the house) and one who asks for cards until he has 21 or more
	FRandomStream Random(99);
	int64 In = 0, Out = 0;
	int32 Shuffles = 0, MostCards = 0, FewestLeft = MAX_int32;
	G = FRYBlackjack();
	for (int32 i = 0; i < 20000; ++i)
	{
		const int32 All[NumHands] = { 10, 10, 10, 10, 10, 10, 10, 10 };
		const int32 LeftBefore = G.GetLeftInShoe();
		G.Start(All, [&Random] { return Random.GetUnsignedInt(); });
		Shuffles += G.WasShuffled() ? 1 : 0;
		if (G.GetLeftInShoe() != (G.WasShuffled() ? FRYBlackjack::NumDecks * RYPisti::NumCards : LeftBefore) || G.WasShuffled() != (LeftBefore < FRYBlackjack::MinShoe))
		{
			AddError(FString::Printf(TEXT("round %d: the shoe had %d cards, now %d"), i, LeftBefore, G.GetLeftInShoe()));
			return false;
		}
		const int32 LeftAtStart = G.GetLeftInShoe();
		Run(G);
		int32 Guard = 0;
		while (G.GetStage() == EStage::Players && ++Guard < 200)
		{
			const int32 Me = G.GetTurn();
			Me == NumHands - 1 || RYCasino::HandValue(G.GetCards(Me)) < 17 ? G.Hit(Me) : G.Stand(Me);
		}
		Run(G);
		int32 OnTable = G.GetHouse().Num();
		for (int32 h = 0; h < NumHands; ++h)
		{
			OnTable += G.GetCards(h).Num();
		}
		MostCards = FMath::Max(MostCards, OnTable);
		FewestLeft = FMath::Min(FewestLeft, G.GetLeftInShoe());
		if (OnTable != LeftAtStart - G.GetLeftInShoe())
		{
			AddError(FString::Printf(TEXT("round %d: %d cards on the table, %d taken out of the shoe"), i, OnTable, LeftAtStart - G.GetLeftInShoe()));
			return false;
		}
		if (!TestTrue(TEXT("every round comes to its end"), G.GetStage() == EStage::Done))
		{
			return false;
		}
		for (int32 h = 0; h < NumHands - 1; ++h)
		{
			In += 10;
			Out += G.GetReturn(h);
		}
	}
	TestTrue(FString::Printf(TEXT("the shoe never runs dry: %d cards at least, at most %d on the table, %d shuffles"), FewestLeft, MostCards, Shuffles),
		FewestLeft >= FRYBlackjack::MinShoe - 76 && MostCards <= 76 && Shuffles > 2000 && Shuffles < 20000);
	const float Back = static_cast<float>(Out) / In;
	TestTrue(FString::Printf(TEXT("%.1f %% of the stakes come back to a plain player"), Back * 100.f), Back > 0.90f && Back < 0.98f);
	return true;
}

// G-153: a payout finds its player with a body, without one, and after he has left; and it is paid once
bool FRYCasinoMoneyTest::RunTest(const FString& Parameters)
{
	const FCasinoRulesRow Law;
	TestTrue(TEXT("told to everybody: ten times the stake, or a thousand more"), ACasinoGame::IsBigWin(Law, 10, 100) && ACasinoGame::IsBigWin(Law, 500, 1500));
	TestFalse(TEXT("not told: a plain win"), ACasinoGame::IsBigWin(Law, 10, 90) || ACasinoGame::IsBigWin(Law, 500, 1490));
	TestFalse(TEXT("not told: a loss, a stake that came back"), ACasinoGame::IsBigWin(Law, 2000, 0) || ACasinoGame::IsBigWin(Law, 2000, 2000));
	TestTrue(TEXT("the deal waits at least as long as the first stake promises"), Law.BlackjackMaxWaitSeconds >= Law.BlackjackBetSeconds);

	const TCHAR* const Prefix = TEXT("RYCasinoMoneyTest");
	{
		FRYTestIsland Island(Prefix, false);
		UWorld* World = Island.World;
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		const FVector At(50000.0, 50000.0, 5000.0);
		APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(At, FRotator::ZeroRotator, Always);
		ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(At, FRotator::ZeroRotator, Always);
		if (TestTrue(TEXT("prisoner and controller"), PC && P))
		{
			PC->Possess(P);
			const FCasinoPayee Payee(P);
			APS_Prisoner* State = Payee.State.Get();
			UCOMP_PrisonerStash* Stash = P->GetStashComponent();
			if (TestTrue(TEXT("a player with a stash"), State && Stash && !Payee.Key.IsEmpty()))
			{
				TestTrue(TEXT("the same man"), Payee.IsSame(FCasinoPayee(P)) && !Payee.IsSame(FCasinoPayee()));
				const int32 Before = Stash->PersonalBlackMarketCoins;
				ACasinoGame::PayPlayer(World, Payee, 100);
				TestEqual(TEXT("with a body: into his stash"), Stash->PersonalBlackMarketCoins, Before + 100);
				PC->UnPossess();
				ACasinoGame::PayPlayer(World, Payee, 50);
				TestTrue(TEXT("without a body: into his record"), State->IsRecordPending() && State->GetRecord().Coins == Before + 150);
				TestEqual(TEXT("and only there"), Stash->PersonalBlackMarketCoins, Before + 100);
			}
		}

		FCasinoPayee Gone;
		Gone.Key = TEXT("TEST:Gone");
		TMap<FString, FRYPrisonerRecord> Records;
		Records.Add(Gone.Key).Coins = 5;
		ACasinoGame::PayPlayer(World, Gone, 70);
		ACasinoGame::ServerRefundAll(World, Records);
		TestEqual(TEXT("who has left finds it in the save"), Records[Gone.Key].Coins, 75);
		ACasinoGame::ServerRefundAll(World, Records);
		TestEqual(TEXT("once"), Records[Gone.Key].Coins, 75);
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
