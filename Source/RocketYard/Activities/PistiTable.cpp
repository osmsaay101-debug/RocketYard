#include "Activities/PistiTable.h"

#include "Animation/AnimSequence.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"

// Before the front of the house, in the light of the mast: clear of the guard's round, the way to the bridge and the gym
const FVector APistiTable::YardSpot(1900.f, 530.f, 1.6f);

namespace RYCardTable
{
	constexpr float TableTop = 58.f;        // the cloth of SM_Yard_Table
	const FVector OnTable(1.25f, 1.25f, 1.f); // the cards on the table are larger than the ones in the hands: they are read from further away
	const FVector OpenOnTable(1.6f, 1.6f, 1.f); // G-174: the open ones in the middle, which everybody has to read
	constexpr float CardStep = 0.055f;      // from one card of a pile to the next
	constexpr float CardThick = 0.05f;
	constexpr float TrickOut = 11.5f;       // Batak: from the middle to a card of the trick
	constexpr float ClosedOut = 3.5f;       // Pisti: so much of every closed card looks out from under the open one

	// The own hand, seen from the seated eye: the pile stays free above it (G-207: for the eye that looks at the others as well). It stays there while
	// he looks from above
	constexpr float OwnFanPitch = -53.5f;
	constexpr float OwnFanDistance = 57.f;
	constexpr float OwnFanRadius4 = 26.f;
	constexpr float OwnFanStep4 = 12.f;
	constexpr float OwnFanRadius17 = 40.f;
	constexpr float OwnFanWide17 = 58.f;    // all of them together, degrees
	// G-209: the card he points at comes so far up (cm) and leans towards him (degrees)
	constexpr float PointedCardUp = 1.5f;
	constexpr float PointedCardLean = 9.f;
	constexpr float HalfCardLong = 5.35f;
	// The others' hands: in the left hand of Anim_Prisoner_V3_Sit_Cards (from the stool's place on the floor)
	const FVector BodyFanCentre(23.5f, -5.f, 84.5f);
	constexpr float BodyFanPitch = -40.f;
	constexpr float BodyFanRadius = 11.f;
	constexpr float BodyFanStep = 14.f;
	constexpr float BodyFanWide = 84.f;

	constexpr double GatherTime = 0.45;
	constexpr double ShuffleTime = 1.25;
	constexpr double DealGap = 0.065;
	constexpr double BatakDealGap = 0.042;
	constexpr double CardTime = 0.30;
	constexpr double PistiCardTime = 0.24;
	constexpr double LookTime = 0.45;       // a card that takes lies there for a moment first
	constexpr double TrickLookTime = 1.4;   // four cards to look at (G-174: it was 0.95)
	constexpr double LastLookTime = 2.6;    // G-174: the last cards of a hand lie open for everybody before they are taken away
	constexpr double TakeTime = 0.36;
	constexpr double BuryTime = 0.24;
	constexpr double BuryPress = 0.115;    // SFX_Card_Bury: the hand comes down this much after its start
	constexpr float MiddleStep = 6.2f;      // the four closed cards in the middle, side by side

	constexpr uint8 SentTakeBack = 254;    // SentCard: no card, he asked for the last buried one
	constexpr float BidStep = 0.055f;       // moving the pointer this much further to the right says one more
	constexpr float BidWide = 0.6f;         // the highest number is never further away

	const TCHAR* SuitName(int32 Suit)
	{
		static const TCHAR* Names[] = { TEXT("Maça"), TEXT("Kupa"), TEXT("Karo"), TEXT("Sinek") };
		return Suit >= 0 && Suit < 4 ? Names[Suit] : TEXT("");
	}

	/** In a sentence; the panel's titles are written in capitals */
	const TCHAR* const KindNames[APistiTable::NumKinds] = { TEXT("Pişti"), TEXT("Batak"), TEXT("Eşli batak"), TEXT("Gömmeli batak"), TEXT("Eşli gömmeli batak") };
}
using namespace RYCardTable;

APistiTable::APistiTable()
{
	SitWords = TEXT("Kart Masasına Otur");
	CreateTable();

	CardMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Cards"));
	CardMesh->SetupAttachment(RootComponent);
	CardMesh->SetStaticMesh(LoadQuiet<UStaticMesh>(TEXT("/Game/Art/Props/Cards/SM_PlayingCard.SM_PlayingCard")));
	CardMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CardMesh->SetCanEverAffectNavigation(false);
	CardMesh->SetNumCustomDataFloats(2);
	CardMesh->SetCullDistances(1500, 2000);
	CardMesh->bDisableCollision = true;

	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_01.SFX_Card_Play_01"));
	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_02.SFX_Card_Play_02"));
	AddSound(PlaySounds, TEXT("/Game/Audio/Cards/SFX_Card_Play_03.SFX_Card_Play_03"));
	AddSound(DealSounds, TEXT("/Game/Audio/Cards/SFX_Card_Deal_01.SFX_Card_Deal_01"));
	AddSound(DealSounds, TEXT("/Game/Audio/Cards/SFX_Card_Deal_02.SFX_Card_Deal_02"));
	ShuffleSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Shuffle.SFX_Card_Shuffle"));
	TakeSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Take.SFX_Card_Take"));
	PistiSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Pisti.SFX_Card_Pisti"));
	PistiSwishSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Pisti_Swish.SFX_Card_Pisti_Swish"));
	AddSound(BurySounds, TEXT("/Game/Audio/Cards/SFX_Card_Bury_01.SFX_Card_Bury_01"));
	AddSound(BurySounds, TEXT("/Game/Audio/Cards/SFX_Card_Bury_02.SFX_Card_Bury_02"));
	BuryDoneSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Bury_Done.SFX_Card_Bury_Done"));
	MatchWonSound = LoadQuiet<USoundBase>(TEXT("/Game/Audio/Okey/SFX_Okey_Win.SFX_Okey_Win"));
	PlayAnim = LoadQuiet<UAnimSequence>(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Sit_Cards_Play.Anim_Prisoner_V3_Sit_Cards_Play"));
}

void APistiTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(APistiTable, Shown);
}

void APistiTable::BeginPlay()
{
	Super::BeginPlay();
	MakeCards();
	SnapCards();
	Seen = Shown;
	bSeenAny = true;
}

void APistiTable::MakeCards()
{
	Cards.SetNum(RYPisti::NumCards);
	TArray<FTransform> Start;
	Start.Init(FTransform::Identity, RYPisti::NumCards);
	CardMesh->ClearInstances();
	CardMesh->AddInstances(Start, false);
}

bool APistiTable::SeesOwnFan(int32 Seat) const
{
	return Seat == LocalSeat && (bForPicture || (LocalPlayer() && !LocalPlayer()->IsThirdPerson()));
}

// ---------------------------------------------------------------------------------------------------------------------
// Server: the game

void APistiTable::ClearTotals()
{
	Counts.Reset();
	HandsPlayed = 0;
	Shown.Champion = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Shown.Total[i] = static_cast<int16>(Sitters[i] ? JoinCount(i, 0, 0) : 0);
	}
}

void APistiTable::SeatTaken(int32 Seat)
{
	// G-153: the others keep what they have, and he has what he had when he got up
	Shown.Total[Seat] = static_cast<int16>(JoinCount(Seat, 0, 0));
	if (IsInHand(Seat))
	{
		// He is back in the same deck: his hand, and the whole time if it is his turn
		Shown.TurnEnd = Shown.Turn == Seat ? 0.f : Shown.TurnEnd;
		Publish(Shown.Turn != Seat);
	}
	else if (Shown.Phase == EPistiPhase::Result)
	{
		Shown.Joined |= 1 << Seat;
	}
}

void APistiTable::SeatLeft(int32 Seat, const FString& Name)
{
	Shown.Total[Seat] = 0;
	if (IsInHand(Seat))
	{
		int32 Left = 0;
		for (const int32 Other : Order)
		{
			Left += Sitters[Other] != nullptr;
		}
		if (Left >= 2)
		{
			TellAll(FString::Printf(TEXT("%s masadan kalktı, elini masa oynuyor."), *Name));
			Publish(Shown.Turn != Seat);
		}
		else
		{
			TellAll(FString::Printf(TEXT("%s masadan kalktı, el puansız bitti."), *Name));
			EndDeck();
		}
	}
	else if (Shown.Phase == EPistiPhase::Result && NumSeated() == 0)
	{
		EndDeck(); // nobody reads it any more
	}
}

const TCHAR* APistiTable::GameKindName(int32 Kind) const
{
	return KindNames[FMath::Clamp(Kind, 0, NumKinds - 1)];
}

void APistiTable::ChangeGameKind(int32 Kind)
{
	Shown.Kind = static_cast<ERYCardGame>(FMath::Clamp(Kind, 0, NumKinds - 1));
	ClearTotals();
	EndDeck();
}

void APistiTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	// Who, how far and how often: checked by the tactile component before this. Here: is it his turn, and may he do that
	const int32 Seat = SeatOfPlayer(PC);
	if (Seat == INDEX_NONE || ServerNow() < Shown.ReadyAt - 0.1f)
	{
		return;
	}
	if (Shown.Phase != EPistiPhase::Play)
	{
		// Whoever sits here may deal; another game takes everybody's count away, so the others are asked (G-153)
		if (Choice != DealChoice)
		{
			HandleAsk(Seat, Choice);
		}
		else if (!Ask.IsOpen())
		{
			Deal(Seat);
		}
	}
	else if (Seat == Shown.Turn)
	{
		if (Choice >= 0 && Choice < RYPisti::NumCards)
		{
			if (IsStage(ERYBatakStage::Bury))
			{
				BuryCard(Seat, static_cast<uint8>(Choice));
			}
			else
			{
				PlayCard(Seat, static_cast<uint8>(Choice), false);
			}
		}
		else if (Choice == TakeBackChoice)
		{
			TakeBack(Seat);
		}
		else if (IsStage(ERYBatakStage::Bid) && Choice >= BidChoice && Choice <= BidChoice + 17)
		{
			Speak(Seat, Choice - BidChoice, false);
		}
		else if (IsStage(ERYBatakStage::Trump) && Choice >= TrumpChoice && Choice < TrumpChoice + 4)
		{
			Speak(Seat, Choice - TrumpChoice, false);
		}
	}
}

bool APistiTable::CanPlay(ERYCardGame Kind, int32 Players)
{
	switch (Kind)
	{
	case ERYCardGame::Pisti:          return Players == 2 || Players == 4;
	case ERYCardGame::Batak:          return Players >= 2;
	case ERYCardGame::BatakBury:      return Players >= 3;
	default:                          return Players == 4;
	}
}

bool APistiTable::Deal(int32 Seat)
{
	VacateLost();
	TArray<int32> Now;
	uint8 Mask = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (Sitters[i])
		{
			Now.Add(i);
			Mask |= 1 << i;
		}
	}
	const int32 Num = Now.Num();
	if (!CanPlay(Shown.Kind, Num))
	{
		return false;
	}
	// The dealer goes round with every deck; whoever sits to his right begins
	int32 Dealer = Now.IndexOfByKey(Seat);
	if (Shown.Phase == EPistiPhase::Result && Shown.Seats == Mask && Now.Contains(Shown.Dealer))
	{
		Dealer = (Now.IndexOfByKey(static_cast<int32>(Shown.Dealer)) + 1) % Num;
	}
	if (Dealer == INDEX_NONE)
	{
		return false; // G-176: whoever asked for it does not sit here any more
	}
	Rules = FRYPistiGame();
	Batak = FRYBatakGame();
	FRYBatakOptions Options;
	Options.MinBid[0] = MinBidTwo;
	Options.MinBid[1] = MinBidThree;
	Options.MinBid[2] = MinBidFour;
	Options.ForcedLess = ForcedLess;
	Options.bBury = Shown.IsBury();
	if (Options.bBury && Num == 3)
	{
		Options.MinBid[1] = MinBidBury;
		Options.LeastTricks = LeastTricksBury;
	}
	const bool bPairs = Shown.Kind == ERYCardGame::BatakPairs || Shown.Kind == ERYCardGame::BatakBuryPairs;
	if (!(Shown.IsBatak() ? Batak.Start(Num, (Dealer + 1) % Num, bPairs, &ASeatedGameTable::RandomBits, Options)
		: Rules.Start(Num, (Dealer + 1) % Num, &ASeatedGameTable::RandomBits)))
	{
		return false;
	}
	if (Shown.Champion != 0)
	{
		ClearTotals(); // that match is won
	}
	Order = Now;
	Shown.Joined = 0;
	Shown.Phase = EPistiPhase::Play;
	Shown.Seats = Mask;
	Shown.Dealer = static_cast<uint8>(Now[Dealer]);
	++Shown.Game;
	for (int16& Sum : Shown.Points)
	{
		Sum = 0;
	}
	Shown.MoveCard = RYPisti::Closed;
	Shown.MoveTake = 0;
	Publish();
	return true;
}

void APistiTable::PlayCard(int32 Seat, uint8 Card, bool bByServer)
{
	uint8 Did = 0;
	if (Shown.IsBatak())
	{
		int32 Winner = -1;
		if (!Batak.Play(PlayerOfSeat(Seat), Card, Winner))
		{
			return;
		}
		Did = static_cast<uint8>(Winner < 0 ? 0 : 1 + Order[Winner]);
	}
	else
	{
		ERYPistiTake Take = ERYPistiTake::None;
		if (!Rules.Play(PlayerOfSeat(Seat), Card, Take))
		{
			return;
		}
		Did = static_cast<uint8>(Take);
		Rules.DealIfNeeded();
	}
	MarkMove(Seat, bByServer);
	++Shown.Move;
	Shown.MoveSeat = static_cast<uint8>(Seat);
	Shown.MoveCard = Card;
	Shown.MoveTake = Did;
	if (Shown.IsBatak() ? Batak.IsOver() : Rules.IsOver())
	{
		FinishDeck();
	}
	Publish();
	if (Shown.Champion != 0)
	{
		Announce(FString::Printf(TEXT("%s: %s maçı kazandı, %d puan."), GameKindName(GetGameKind()), *ChampionNames(INDEX_NONE), SideTotal(SideOf(FMath::CountTrailingZeros(static_cast<uint32>(Shown.Champion))))),
			Shown.LandedAt - ServerNow());
	}
}

void APistiTable::FinishDeck()
{
	Shown.Phase = EPistiPhase::Result;
	Shown.Joined = 0;
	++HandsPlayed;
	for (int32 Side = 0; Side < NumSides(); ++Side)
	{
		Shown.Points[Side] = static_cast<int16>(Shown.IsBatak() ? Batak.GetPoints(Side) : Rules.GetPoints(Side));
	}
	for (const int32 Seat : Order)
	{
		Shown.Total[Seat] = static_cast<int16>(AddToCount(Seat, Shown.Points[SideOf(Seat)]));
	}
	// The match is won by whoever has the most, once that is enough; with the same number at the top another deck decides
	int32 Best = INDEX_NONE;
	bool bAlone = false;
	for (int32 Side = 0; Side < NumSides(); ++Side)
	{
		const int32 Sum = SideTotal(Side), Most = Best == INDEX_NONE ? MIN_int32 : SideTotal(Best);
		bAlone = Sum > Most || (bAlone && Sum < Most);
		Best = Sum > Most ? Side : Best;
	}
	if (bAlone && SideTotal(Best) >= Target())
	{
		for (const int32 Seat : Order)
		{
			Shown.Champion |= Sitters[Seat] && SideOf(Seat) == Best ? 1 << Seat : 0;
		}
	}
}

void APistiTable::Speak(int32 Seat, int32 Number, bool bByServer)
{
	const int32 Player = PlayerOfSeat(Seat);
	if (Batak.GetStage() == ERYBatakStage::Bid ? Batak.Bid(Player, Number) : Batak.NameTrump(Player, Number))
	{
		MarkMove(Seat, bByServer);
		Publish();
	}
}

void APistiTable::BuryCard(int32 Seat, uint8 Card)
{
	if (Batak.Bury(PlayerOfSeat(Seat), Card))
	{
		Shown.TurnEnd = bAway[Seat] ? 0.f : Shown.TurnEnd; // he is back: the whole time for him, once
		MarkMove(Seat, false);
		Publish();
	}
}

void APistiTable::TakeBack(int32 Seat)
{
	if (Batak.TakeBack(PlayerOfSeat(Seat)))
	{
		MarkMove(Seat, false);
		Publish();
	}
}

void APistiTable::OnTurnTimeout()
{
	// Nobody can hold the table up: the server plays for whoever does not
	VacateLost();
	const int32 Seat = Shown.Turn;
	if (Shown.Phase != EPistiPhase::Play || !Order.IsValidIndex(PlayerOfSeat(Seat)))
	{
		return;
	}
	if (!Shown.IsBatak())
	{
		PlayCard(Seat, Rules.PickFor(Rules.GetTurn()), true);
	}
	else if (Batak.GetStage() == ERYBatakStage::Cards)
	{
		PlayCard(Seat, Batak.PickCard(Batak.GetTurn()), true);
	}
	else if (Batak.GetStage() == ERYBatakStage::Bury)
	{
		const int32 Player = Batak.GetTurn();
		while (Batak.GetStage() == ERYBatakStage::Bury && Batak.Bury(Player, Batak.PickBury(Player))) {}
		MarkMove(Seat, true);
		Publish();
	}
	else
	{
		Speak(Seat, Batak.GetStage() == ERYBatakStage::Bid ? 0 : Batak.PickTrump(Batak.GetTurn()), true);
	}
	CountAutoMove(Seat); // last: it may take him off his stool, and end the deck with him
}

void APistiTable::EndDeck()
{
	if (Shown.Champion != 0)
	{
		ClearTotals();
	}
	Shown.Joined = 0;
	Rules = FRYPistiGame();
	Batak = FRYBatakGame();
	Order.Reset();
	Shown.Phase = EPistiPhase::Open;
	Shown.Seats = 0;
	for (int16& Sum : Shown.Points)
	{
		Sum = 0;
	}
	Shown.MoveCard = RYPisti::Closed;
	Publish();
}

void APistiTable::Publish(bool bSameClock)
{
	FTimerManager& Timers = GetWorldTimerManager();
	Timers.ClearTimer(TurnTimer);
	const bool bBatak = Batak.GetPlayers() > 0;
	const bool bDeck = bBatak || Rules.GetPlayers() > 0;
	const bool bBuries = bBatak && Batak.GetStage() == ERYBatakStage::Bury;
	const bool bStillBuries = bBuries && IsStage(ERYBatakStage::Bury) && Shown.TurnEnd > 0.f; // what was shown until now
	const float OldEnd = Shown.TurnEnd;
	Shown.Buried = static_cast<uint8>(Batak.GetBuried());
	Shown.Stock = static_cast<uint8>(bBatak ? Batak.GetOut() + (bBuries ? Batak.GetBuried() : 0) : bDeck ? Rules.GetStock() : RYPisti::NumCards);
	Shown.Deals = static_cast<uint8>(bBatak ? 1 : Rules.GetDeals());
	Shown.Turn = static_cast<uint8>(bBatak ? Order[Batak.GetTurn()] : bDeck ? Order[Rules.GetTurn()] : 0);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const int32 Player = PlayerOfSeat(i);
		const TArray<uint8> Hand = Player == INDEX_NONE ? TArray<uint8>() : bBatak ? Batak.GetHand(Player) : Rules.GetHand(Player);
		Shown.InHand[i] = static_cast<uint8>(Hand.Num());
		Shown.Said[i] = static_cast<uint8>(bBatak && Player != INDEX_NONE && Batak.GetSaid(Player) >= 0 ? Batak.GetSaid(Player) : 255);
		SendPrivate(i, Hand);
	}
	Shown.Pile = bBatak ? Batak.GetTrick() : Rules.GetPile();
	for (int32 i = 0; !bBatak && i < Rules.GetClosed(); ++i)
	{
		Shown.Pile[i] = RYPisti::Closed;
	}
	for (int32 Side = 0; Side < NumSeats; ++Side)
	{
		const int32 Tricks = bBatak && Side < Batak.NumParties() ? Batak.GetPartyTricks(Side) : 0;
		Shown.Tricks[Side] = static_cast<uint8>(Tricks);
		const int32 Away = bBatak && !bBuries && Batak.GetBuried() > 0 && Batak.PartyOf(Batak.GetBidder()) == Side ? Batak.GetBuried() : 0; // under his tricks
		Shown.Taken[Side] = static_cast<uint8>(bBatak ? Tricks * Batak.GetPlayers() + Away : Side < 2 ? Rules.GetTaken(Side).Num() : 0);
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Shown.Pistis[Side] = static_cast<uint8>(Rules.GetPistis(Side) + Rules.GetJackPistis(Side));
	}
	Shown.Stage = static_cast<uint8>(Batak.GetStage());
	Shown.Trump = static_cast<uint8>(Batak.GetTrump() >= 0 ? Batak.GetTrump() : 255);
	Shown.bBroken = Batak.IsBroken();
	Shown.Bid = static_cast<uint8>(Batak.GetBid());
	Shown.Bidder = static_cast<uint8>(bBatak && Batak.GetBidder() >= 0 ? Order[Batak.GetBidder()] : 255);
	Shown.LowestBid = static_cast<uint8>(bBatak ? Batak.GetLowestBid() : 0);
	Shown.Lead = static_cast<uint8>(bBatak ? Order[Batak.GetLead()] : 0);

	// The steps the cards take on the screens also say how long the table is busy with them
	OnRep_Shown();
	const float Busy = static_cast<float>(FMath::Max(0.0, StepsEnd - GetWorld()->GetTimeSeconds()));
	Shown.LandedAt = ServerNow() + Busy;
	Shown.ReadyAt = Shown.LandedAt + (Shown.Phase == EPistiPhase::Result ? ResultSeconds : 0.f); // everybody still has his finger on the button
	Shown.TurnEnd = 0.f;
	if (Shown.Phase == EPistiPhase::Play)
	{
		const float Time = TurnTimeOf(Shown.Turn, bBuries ? BurySeconds : TurnSeconds);
		// One clock for all four cards: burying and taking back must not hold the table up for ever
		Shown.TurnEnd = OldEnd > 0.f && (bSameClock || (bStillBuries && Sitters[Shown.Turn])) ? OldEnd : Shown.ReadyAt + Time;
		Timers.SetTimer(TurnTimer, this, &APistiTable::OnTurnTimeout, FMath::Max(0.05f, Shown.TurnEnd - ServerNow() + 0.4f), false);
	}
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: from one state to the next

void APistiTable::OnRep_Shown()
{
	if (Cards.Num() != RYPisti::NumCards)
	{
		return; // BeginPlay lays the cards out
	}
	if (bSeenAny)
	{
		QueueSteps(Seen);
	}
	Seen = Shown;
	WakeUp();
}

void APistiTable::QueueSteps(const FPistiShown& Old)
{
	const double Now = GetWorld()->GetTimeSeconds();
	double At = FMath::Max(Now, Steps.Num() > 0 ? StepsEnd : Now);
	const auto Add = [this, &At](EStep What, uint8 Whose = 0, uint8 Card = RYPisti::Closed, ERYPistiTake Take = ERYPistiTake::None)
	{
		Steps.Add({ At, What, Whose, Card, Take });
	};
	const auto DealHands = [&](int32 First)
	{
		const int32 Rounds = Shown.IsBatak() ? Shown.InHand[First & 3] : RYPisti::HandSize;
		for (int32 Round = 0; Round < Rounds; ++Round)
		{
			for (int32 i = 0; i < NumSeats; ++i)
			{
				const int32 Seat = (First + i) % NumSeats;
				if (Shown.Seats & (1 << Seat))
				{
					Add(EStep::Deal, static_cast<uint8>(Seat));
					At += Shown.IsBatak() ? BatakDealGap : DealGap;
				}
			}
		}
	};

	const bool bNewDeck = Shown.Game != Old.Game;
	if (Shown.Phase == EPistiPhase::Open)
	{
		if (Old.Phase == EPistiPhase::Open && !bNewDeck)
		{
			return;
		}
		Steps.Reset();
		At = Now;
		Add(EStep::Gather);
		At += GatherTime;
	}
	else if (bNewDeck)
	{
		if (Shown.Move != Old.Move || Shown.Pile.Num() != (Shown.IsBatak() ? 0 : RYPisti::HandSize) || (Shown.IsBury() && Shown.Stage >= static_cast<uint8>(ERYBatakStage::Bury)))
		{
			SnapCards(); // the first cards are played already
			return;
		}
		Steps.Reset();
		At = Now;
		Add(EStep::Gather);
		At += GatherTime;
		Add(EStep::Shuffle);
		At += ShuffleTime;
		DealHands(Shown.Turn);
		for (const uint8 Card : Shown.Pile)
		{
			Add(EStep::DealTable, 0, Card);
			At += DealGap * 1.5;
		}
		At += CardTime;
		if (Shown.IsBury())
		{
			Add(EStep::LayOut);
			At += CardTime;
		}
	}
	else
	{
		if (Shown.IsBury() && Shown.Bidder < NumSeats)
		{
			// He takes up the four in the middle, puts four away (or one back), and they go under his tricks
			constexpr uint8 Burying = static_cast<uint8>(ERYBatakStage::Bury);
			const bool bHad = Old.Stage >= Burying;
			const int32 Taken = Shown.Stage >= Burying && !bHad ? FRYBatakGame::NumBuried : 0;
			const int32 Away = Shown.Stage >= Burying ? Shown.Buried - (bHad ? Old.Buried : 0) : 0;
			for (int32 i = 0; i < FMath::Max(Taken, -Away); ++i)
			{
				Add(EStep::Deal, Shown.Bidder);
				At += i + 1 < Taken ? DealGap * 1.5 : CardTime;
			}
			for (int32 i = 0; i < Away; ++i)
			{
				Add(EStep::Bury, Shown.Bidder);
				At += BuryTime - BuryPress;
				Add(EStep::Press);
				At += BuryPress;
			}
			if (Shown.Stage > Burying && Old.Stage <= Burying)
			{
				At += LookTime * 0.6;
				Add(EStep::Stow, static_cast<uint8>(SideOf(Shown.Bidder)));
				At += TakeTime;
			}
		}
		if (Shown.Move == static_cast<uint8>(Old.Move + 1))
		{
			const ERYPistiTake Take = Shown.IsBatak() ? ERYPistiTake::None : static_cast<ERYPistiTake>(Shown.MoveTake);
			Add(EStep::Play, Shown.MoveSeat, Shown.MoveCard, Take);
			At += Take >= ERYPistiTake::Pisti ? PistiCardTime : CardTime;
			Add(EStep::Land, Shown.MoveSeat, Shown.MoveCard, Take);
			if (Shown.MoveTake != 0)
			{
				const bool bLast = Shown.Phase == EPistiPhase::Result && Old.Phase != EPistiPhase::Result;
				At += bLast ? LastLookTime : Shown.IsBatak() ? TrickLookTime : Take >= ERYPistiTake::Pisti ? LookTime * 1.8 : LookTime;
				Add(EStep::Take, static_cast<uint8>(SideOf(Shown.IsBatak() ? Shown.MoveTake - 1 : Shown.MoveSeat)));
				At += TakeTime;
			}
		}
		else if (Shown.Move != Old.Move)
		{
			SnapCards();
			return;
		}
		if (Shown.Deals != Old.Deals)
		{
			DealHands(Shown.Turn);
			At += CardTime;
		}
		if (Shown.Phase == EPistiPhase::Result && Old.Phase != EPistiPhase::Result && !Shown.IsBatak())
		{
			At += Shown.MoveTake != 0 ? LookTime : LastLookTime;
			Add(EStep::Sweep);
			At += TakeTime;
		}
		if (Shown.Champion != 0 && Old.Champion == 0)
		{
			Add(EStep::MatchWon);
		}
	}
	Add(EStep::Done);
	StepsEnd = At;
}

TArray<int32>& APistiTable::Zone(EZone Which, int32 Whose)
{
	switch (Which)
	{
	case EZone::Hand:  return HandZone[Whose & 3];
	case EZone::Pile:  return PileZone;
	case EZone::Taken: return TakenZone[Whose & 3];
	default:           return StockZone;
	}
}

void APistiTable::MoveCard(int32 Index, EZone To, int32 Whose, float Seconds, float Arc)
{
	FCard& Card = Cards[Index];
	Zone(Card.Zone, Card.Whose).RemoveSingle(Index);
	Card.Zone = To;
	Card.Whose = static_cast<uint8>(Whose);
	Zone(To, Whose).Add(Index);
	Card.From = Card.Now;
	Card.Start = GetWorld()->GetTimeSeconds();
	Card.Seconds = Seconds;
	Card.Arc = Arc;
}

void APistiTable::DoStep(const FStep& Step)
{
	const FVector Middle(0.f, 0.f, TableTop + 1.f);
	switch (Step.What)
	{
	case EStep::Gather:
	{
		for (int32 i = 0; i < Cards.Num(); ++i)
		{
			if (Cards[i].Zone != EZone::Stock)
			{
				MoveCard(i, EZone::Stock, 0, static_cast<float>(GatherTime) * 0.8f, 4.f);
			}
			else
			{
				MoveCard(i, EZone::Stock, 0, static_cast<float>(GatherTime) * 0.8f, 1.f); // the deck goes to its new corner
			}
			Cards[i].Id = RYPisti::Closed;
		}
		SentCard = RYPisti::Closed;
		PistiTime = -10.0;
		bMiddleOut = false;
		PlaySoundAt(TakeSound, Middle, 0.6f);
		break;
	}
	case EStep::Shuffle:
		ShuffleStart = GetWorld()->GetTimeSeconds();
		PlaySoundAt(ShuffleSound, CornerSpot(StockCorner()).GetLocation(), 0.8f);
		break;
	case EStep::Deal:
	case EStep::DealTable:
		if (StockZone.Num() > 0)
		{
			const int32 Index = StockZone.Last();
			const bool bTable = Step.What == EStep::DealTable;
			Cards[Index].Id = Step.Card;
			SentCard = SentCard == SentTakeBack && !bTable && Step.Whose == LocalSeat ? RYPisti::Closed : SentCard;
			PlaySoundAt(OneOf(DealSounds), Cards[Index].Now.GetLocation(), 0.45f);
			MoveCard(Index, bTable ? EZone::Pile : EZone::Hand, Step.Whose, static_cast<float>(CardTime), bTable ? 4.f : 8.f);
		}
		break;
	case EStep::Play:
	{
		TArray<int32>& Hand = HandZone[Step.Whose & 3];
		if (Hand.Num() == 0)
		{
			break; // CardsMatch puts it right
		}
		int32 Index = Hand[Hand.Num() / 2];
		if (const int32* Own = Hand.FindByPredicate([this, &Step](int32 i) { return Cards[i].Id == Step.Card; }))
		{
			Index = *Own;
		}
		const bool bPisti = Step.Take >= ERYPistiTake::Pisti;
		Cards[Index].Id = Step.Card;
		Cards[Index].Glow = 0.f;
		Cards[Index].By = Step.Whose & 3;
		if (Pointed == Index)
		{
			Pointed = INDEX_NONE;
		}
		MoveCard(Index, EZone::Pile, 0, static_cast<float>(bPisti ? PistiCardTime : CardTime), bPisti ? 20.f : 7.f);
		if (bPisti)
		{
			PlaySoundAt(PistiSwishSound, Middle, 1.f);
		}
		if (Step.Whose == LocalSeat && LocalPlayer())
		{
			SentCard = RYPisti::Closed;
			if (URYFirstPersonHands* Hands = LocalPlayer()->GetFirstPersonHands())
			{
				Hands->PlayGesture(ERYHandGesture::Push, GetActorTransform().TransformPosition(Middle));
			}
		}
		else if (ACH_Prisoner* Who = Sitters[Step.Whose & 3])
		{
			PlayClip(Who, PlayAnim);
		}
		break;
	}
	case EStep::Land:
	{
		const bool bPisti = Step.Take >= ERYPistiTake::Pisti;
		PlaySoundAt(bPisti && PistiSound ? PistiSound.Get() : OneOf(PlaySounds), Middle, bPisti ? 1.f : 0.7f);
		if (bPisti)
		{
			PistiTime = GetWorld()->GetTimeSeconds(); // G-174: the cards shine, the view stands still
			PistiSide = SideOf(Step.Whose);
		}
		break;
	}
	case EStep::Take:
	case EStep::Sweep:
	{
		// The last cards go to whoever took last: the side that has more in the state than on the table
		int32 Side = Step.Whose & 3;
		if (Step.What == EStep::Sweep)
		{
			Side = Shown.Taken[0] > TakenZone[0].Num() ? 0 : 1;
			if (Shown.Taken[Side] <= TakenZone[Side].Num())
			{
				break; // nobody ever took
			}
		}
		if (PileZone.Num() > 0)
		{
			PlaySoundAt(TakeSound, Middle, 0.8f);
			const TArray<int32> All = PileZone;
			for (const int32 Index : All)
			{
				MoveCard(Index, EZone::Taken, Side, static_cast<float>(TakeTime), 5.f);
			}
		}
		break;
	}
	case EStep::LayOut:
	{
		bMiddleOut = true;
		const TArray<int32> All = StockZone;
		for (const int32 Index : All)
		{
			MoveCard(Index, EZone::Stock, 0, static_cast<float>(CardTime), 3.f);
		}
		PlaySoundAt(TakeSound, Middle, 0.5f);
		break;
	}
	case EStep::Bury:
	{
		TArray<int32>& Hand = HandZone[Step.Whose & 3];
		if (Hand.Num() == 0)
		{
			break;
		}
		int32 Index = Hand[Hand.Num() / 2];
		const bool bMine = Step.Whose == LocalSeat && LocalPlayer();
		if (bMine)
		{
			// The one he sent; what the server put away for him is no longer in the hand it sent
			const TArray<uint8> Left = LocalPlayer()->GetTactileComponent() ? LocalPlayer()->GetTactileComponent()->GetStationPrivate() : TArray<uint8>();
			const int32* Own = Hand.FindByPredicate([this](int32 i) { return SentCard != RYPisti::Closed && Cards[i].Id == SentCard; });
			Own = Own ? Own : Hand.FindByPredicate([this, &Left](int32 i) { return Cards[i].Id != RYPisti::Closed && !Left.Contains(Cards[i].Id); });
			Index = Own ? *Own : Index;
			SentCard = RYPisti::Closed;
			if (URYFirstPersonHands* Hands = LocalPlayer()->GetFirstPersonHands())
			{
				Hands->PlayGesture(ERYHandGesture::Push, GetActorTransform().TransformPosition(Middle));
			}
		}
		else if (ACH_Prisoner* Who = Sitters[Step.Whose & 3])
		{
			PlayClip(Who, PlayAnim);
		}
		Cards[Index].Id = RYPisti::Closed; // from now on nobody sees it, he neither
		Cards[Index].Glow = 0.f;
		Pointed = Pointed == Index ? INDEX_NONE : Pointed;
		MoveCard(Index, EZone::Stock, 0, static_cast<float>(BuryTime), 6.f);
		break;
	}
	case EStep::Press:
		PlaySoundAt(OneOf(BurySounds), Middle, 1.f);
		break;
	case EStep::Stow:
	{
		const TArray<int32> All = StockZone;
		for (const int32 Index : All)
		{
			MoveCard(Index, EZone::Taken, Step.Whose & 3, static_cast<float>(TakeTime), 4.f);
		}
		PlaySoundAt(BuryDoneSound ? BuryDoneSound.Get() : TakeSound.Get(), Middle, 0.9f);
		break;
	}
	case EStep::MatchWon:
		PlaySoundAt(MatchWonSound, Middle, 1.f);
		break;
	case EStep::Done:
		if (Steps.Num() == 0 && !CardsMatch()) // the state may be further already, and its own steps still to come
		{
			SnapCards();
		}
		break;
	}
}

bool APistiTable::CardsMatch() const
{
	bool bMatch = StockZone.Num() == Shown.Stock && PileZone.Num() == Shown.Pile.Num();
	for (int32 i = 0; i < NumSeats; ++i)
	{
		bMatch &= HandZone[i].Num() == Shown.InHand[i] && TakenZone[i].Num() == Shown.Taken[i];
	}
	for (int32 i = 0; bMatch && i < PileZone.Num(); ++i)
	{
		bMatch = Cards[PileZone[i]].Id == Shown.Pile[i];
	}
	return bMatch;
}

void APistiTable::SnapCards()
{
	Steps.Reset();
	StepsEnd = GetWorld()->GetTimeSeconds();
	bMiddleOut = Shown.IsBury() && Shown.Phase == EPistiPhase::Play;
	StockZone.Reset();
	PileZone.Reset();
	for (TArray<int32>& Z : HandZone) { Z.Reset(); }
	for (TArray<int32>& Z : TakenZone) { Z.Reset(); }
	int32 Next = 0;
	auto Put = [this, &Next](EZone To, int32 Whose, int32 Num, const TArray<uint8>* Ids)
	{
		for (int32 i = 0; i < Num && Next < Cards.Num(); ++i, ++Next)
		{
			FCard& Card = Cards[Next];
			Card.Zone = To;
			Card.Whose = static_cast<uint8>(Whose);
			Card.By = static_cast<uint8>(To == EZone::Pile ? SeatAfter(Shown.Lead, i) : 0);
			Card.Id = Ids ? (*Ids)[i] : RYPisti::Closed;
			Card.Seconds = 0.f;
			Zone(To, Whose).Add(Next);
		}
	};
	Put(EZone::Pile, 0, Shown.Pile.Num(), &Shown.Pile);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Put(EZone::Hand, i, Shown.InHand[i], nullptr);
	}
	for (int32 i = 0; i < NumSeats; ++i)
	{
		Put(EZone::Taken, i, Shown.Taken[i], nullptr);
	}
	Put(EZone::Stock, 0, Cards.Num() - Next, nullptr);
	Pointed = INDEX_NONE;
	SyncOwnHand();
	UpdateCards(0.f, true);
	WakeUp();
}

void APistiTable::SyncOwnHand()
{
	const ACH_Prisoner* Me = LocalPlayer();
	const URYTactileComponent* Tactile = Me ? Me->GetTactileComponent() : nullptr;
	if (!Tactile || LocalSeat == INDEX_NONE)
	{
		return;
	}
	const TArray<uint8>& Hand = Tactile->GetStationPrivate();
	if (Known != Hand)
	{
		const bool bTookUp = Known.Num() > 0 && Hand.Num() == Known.Num() + FRYBatakGame::NumBuried && !Known.ContainsByPredicate([&Hand](uint8 Card) { return !Hand.Contains(Card); });
		if (bTookUp || Hand.Num() == 0)
		{
			Fresh = Hand.FilterByPredicate([this](uint8 Card) { return !Known.Contains(Card); });
		}
		Known = Hand;
	}
	const TArray<int32>& Lying = HandZone[LocalSeat];
	if (Lying.Num() > Hand.Num() || Lying.Num() == 0)
	{
		return; // the server's list is ahead of the cards: the card he played has not left yet
	}
	if (Lying.Num() < Hand.Num() && IsStage(ERYBatakStage::Bury))
	{
		return; // the four from the middle are still on their way: he sees them when all are there
	}
	for (const int32 Index : Lying)
	{
		if (Cards[Index].Id != RYPisti::Closed && !Hand.Contains(Cards[Index].Id) && (Steps.Num() > 0 || Lying.Num() != Hand.Num()))
		{
			return; // that one is on its way out
		}
	}
	for (int32 i = 0; i < Lying.Num(); ++i)
	{
		Cards[Lying[i]].Id = Hand[i];
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: where the cards lie

bool APistiTable::IsInTeams() const
{
	return Shown.Kind == ERYCardGame::BatakPairs || Shown.Kind == ERYCardGame::BatakBuryPairs || (Shown.Kind == ERYCardGame::Pisti && Shown.Seats == 15);
}

int32 APistiTable::NumSides() const
{
	return IsInTeams() ? 2 : static_cast<int32>(FMath::CountBits64(Shown.Seats));
}

int32 APistiTable::SideOf(int32 Seat) const
{
	int32 Player = 0;
	for (int32 i = 0; i < Seat; ++i)
	{
		Player += (Shown.Seats >> i) & 1;
	}
	return IsInTeams() ? Player % 2 : Player;
}

int32 APistiTable::SideTotal(int32 Side) const
{
	int32 Most = MIN_int16;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (HasPlayed(i) && Sitters[i] && SideOf(i) == Side)
		{
			Most = FMath::Max<int32>(Most, Shown.Total[i]);
		}
	}
	return Most;
}

FString APistiTable::ChampionNames(int32 Me) const
{
	TArray<FString> Names;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (Shown.Champion & (1 << i))
		{
			Names.Add(HasPlayed(i) ? NameFor(i, Me) : FString(TEXT("Kalkan oyuncu")));
		}
	}
	return FString::Join(Names, TEXT(" ve "));
}

int32 APistiTable::SeatAfter(int32 Seat, int32 Places) const
{
	for (int32 i = 0; Places > 0 && i < NumSeats * NumSeats; ++i)
	{
		Seat = (Seat + 1) % NumSeats;
		Places -= (Shown.Seats >> Seat) & 1;
	}
	return Seat;
}

int32 APistiTable::TakenCorner(int32 Side) const
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if ((Shown.Seats & (1 << i)) && SideOf(i) == Side)
		{
			return i;
		}
	}
	return Side;
}

int32 APistiTable::StockCorner() const
{
	// On the dealer's left, or the next corner without a side's cards
	for (int32 i = 0; i < NumSeats; ++i)
	{
		const int32 Corner = (Shown.Dealer + 3 + NumSeats - i) % NumSeats;
		bool bFree = true;
		for (int32 Side = 0; Side < FMath::Max(2, NumSides()); ++Side)
		{
			bFree &= Corner != TakenCorner(Side);
		}
		if (bFree)
		{
			return Corner;
		}
	}
	return 3;
}

FTransform APistiTable::CornerSpot(int32 Corner) const
{
	return FTransform(FRotator::ZeroRotator, FVector(-26.5f, 26.5f, TableTop + 0.03f)) * SeatFrame(Corner);
}

float APistiTable::OwnFanRadius() const
{
	return Shown.IsBatak() ? OwnFanRadius17 : OwnFanRadius4;
}

FTransform APistiTable::FanOf(int32 Seat) const
{
	const bool bOwn = SeesOwnFan(Seat);
	const float Pitch = FMath::DegreesToRadians(bOwn ? OwnFanPitch : BodyFanPitch);
	const FVector Dir(FMath::Cos(Pitch), 0.f, FMath::Sin(Pitch));
	const FVector Up(-Dir.Z, 0.f, Dir.X);
	const FVector Centre = FVector(-StoolOut, 0.f, 0.f) + (bOwn ? SeatEye + Dir * OwnFanDistance : BodyFanCentre);
	return FTransform(FRotationMatrix::MakeFromXZ(Up, -Dir).ToQuat(), Centre - Up * (bOwn ? OwnFanRadius() : BodyFanRadius)) * SeatFrame(Seat);
}

FTransform APistiTable::FanCard(const FTransform& Fan, int32 Place, int32 Count, bool bOwn, float Lift) const
{
	float Step = bOwn ? OwnFanStep4 : BodyFanStep;
	if (Shown.IsBatak())
	{
		Step = bOwn ? FMath::Clamp(OwnFanWide17 / FMath::Max(1, Count), 2.9f, 6.5f) : FMath::Min(BodyFanStep, BodyFanWide / FMath::Max(1, Count));
	}
	const float Angle = (Place - (Count - 1) * 0.5f) * Step;
	const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Angle));
	const bool bPointed = Lift > 0.99f;
	const FVector Out = Turn.RotateVector(FVector((bOwn ? OwnFanRadius() : BodyFanRadius) + (bPointed ? PointedCardUp : Lift * 2.4f), 0.f, 0.f));
	// The next card to the right lies in front, so that every corner with the number stays free: only the one he points at comes before the others, and
	// its upper end further than the lower one
	const float Lean = bPointed ? PointedCardLean : 0.f;
	const float Before = bPointed ? 0.5f + HalfCardLong * FMath::Sin(FMath::DegreesToRadians(Lean)) : 0.f;
	return FTransform(Turn * FRotator(Lean, 0.f, 0.f).Quaternion(), Out + FVector(0.f, 0.f, Place * 0.09f + Before)) * Fan;
}

FTransform APistiTable::HomeOf(const FCard& Card, int32 Place, int32 Count) const
{
	FTransform Home = PlaceOf(Card, Place, Count);
	if (Card.Zone != EZone::Hand)
	{
		Home.SetScale3D(Card.Zone == EZone::Pile && Card.Id != RYPisti::Closed ? OpenOnTable : OnTable);
	}
	return Home;
}

FTransform APistiTable::PlaceOf(const FCard& Card, int32 Place, int32 Count) const
{
	const FQuat FaceDown(FVector::ForwardVector, UE_PI);
	switch (Card.Zone)
	{
	case EZone::Hand:
	{
		const bool bOwn = SeesOwnFan(Card.Whose);
		if (!Sitters[Card.Whose & 3] && !bForPicture)
		{
			// He got up: his cards lie before his stool, closed, and the server plays them
			const FVector Before(-30.f, (Place - (Count - 1) * 0.5f) * FMath::Min(2.4f, 18.f / FMath::Max(1, Count)), TableTop + 0.03f + CardThick + Place * CardStep);
			return FTransform(FaceDown, Before) * SeatFrame(Card.Whose);
		}
		const bool bPointed = bOwn && Pointed != INDEX_NONE && &Card == &Cards[Pointed];
		// Batak, his turn: the cards he may not play go down a little
		const bool bNot = bOwn && Playable.Num() > 0 && Card.Id != RYPisti::Closed && !Playable.Contains(Card.Id);
		return FanCard(FanOf(Card.Whose), Place, Count, bOwn, bPointed ? 1.f : bNot ? -0.6f : bOwn && IsFresh(Card) ? 0.45f : 0.f);
	}
	case EZone::Pile:
	{
		// Upright for whoever sits here; the three closed ones look out from under the open one
		const int32 View = LocalSeat != INDEX_NONE ? LocalSeat : 0;
		if (Shown.IsBatak())
		{
			// Before whoever played it, so that one sees whose card it is
			const FVector From = SeatFrame(Card.By).TransformPosition(FVector(-TrickOut, 0.f, TableTop + 0.03f + Place * CardStep));
			return FTransform(FRotator(0.f, SeatFrame(View).Rotator().Yaw + Messy(Shown.Game * 64 + Card.Id, 3) * 7.f, 0.f), From);
		}
		const bool bClosed = Card.Id == RYPisti::Closed;
		const int32 Seed = Shown.Game * 64 + Place;
		const FVector At(Messy(Seed, 1) * 0.9f, Messy(Seed, 2) * 0.9f + (bClosed ? (Place - 3) * ClosedOut : 0.f), TableTop + 0.03f + Place * CardStep);
		return FTransform(FRotator(0.f, Messy(Seed, 3) * (bClosed ? 6.f : 14.f), 0.f), At) * SeatFrame(View);
	}
	case EZone::Taken:
	{
		const int32 Seed = Card.Whose * 64 + Place;
		// G-141: what the bidder buried lies crosswise under his tricks
		const int32 Away = Shown.IsBury() && Shown.Bidder < NumSeats && Card.Whose == SideOf(Shown.Bidder) ? Shown.Buried : 0;
		const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Messy(Seed, 4) * 7.f + (Place < Away ? 90.f : 0.f)));
		FVector At(Messy(Seed, 5) * 0.4f, Messy(Seed, 6) * 0.4f, Place * CardStep + CardThick);
		if (Shown.IsBatak() && Place >= Away)
		{
			// One trick beside the other, so that they can be counted
			const int32 Trick = (Place - Away) / FMath::Max(1, static_cast<int32>(FMath::CountBits64(Shown.Seats)));
			At.X += (Trick % 7 - 3) * 1.4f;
			At.Y += Trick / 7 * 2.4f;
		}
		return FTransform(Turn * FaceDown, At) * CornerSpot(TakenCorner(Card.Whose));
	}
	default:
		break;
	}
	FVector At(0.f, 0.f, Place * CardStep + CardThick);
	if (Shown.Phase == EPistiPhase::Open)
	{
		return FTransform(FQuat(FVector::UpVector, 0.22f) * FaceDown, At + FVector(0.f, 0.f, TableTop + 0.03f));
	}
	if (bMiddleOut)
	{
		// Four places side by side: the closed ones until he takes them up, then what he has put away
		const int32 View = LocalSeat != INDEX_NONE ? LocalSeat : 0;
		const FVector In(Messy(Shown.Game * 64 + Place, 7) * 0.4f, (Place - 1.5f) * MiddleStep, TableTop + 0.03f + CardThick + Place * CardStep);
		return FTransform(FQuat(FVector::UpVector, Messy(Shown.Game * 64 + Place, 8) * 0.07f) * FaceDown, In) * SeatFrame(View);
	}
	// Shuffling: twice the deck falls into two halves and back into each other
	const double Shuffling = (GetWorld()->GetTimeSeconds() - ShuffleStart) / (ShuffleTime * 0.85);
	if (Shuffling >= 0.0 && Shuffling < 1.0)
	{
		const float Apart = static_cast<float>(FMath::Abs(FMath::Sin(Shuffling * UE_TWO_PI)));
		const bool bUpper = Place >= Count / 2;
		At.Y += (bUpper ? 5.7f : -5.7f) * Apart;
		At.Z -= bUpper ? Count / 2 * CardStep * Apart : 0.f;
		At.Z += Apart * 1.2f * (static_cast<float>(Place % (Count / 2 + 1)) / FMath::Max(1, Count / 2));
	}
	return FTransform(FaceDown, At) * CornerSpot(StockCorner());
}

void APistiTable::UpdateCards(float DeltaSeconds, bool bAtOnce)
{
	if (GetNetMode() == NM_DedicatedServer || CardMesh->GetInstanceCount() != Cards.Num())
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	const float Follow = bAtOnce ? 1.f : 1.f - FMath::Exp(-16.f * DeltaSeconds);
	bool bDirty = false;
	auto Update = [&](const TArray<int32>& In)
	{
		for (int32 Place = 0; Place < In.Num(); ++Place)
		{
			const int32 Index = In[Place];
			FCard& Card = Cards[Index];
			const FTransform Home = HomeOf(Card, Place, In.Num());
			FTransform Next = Home;
			const float Way = Card.Seconds > 0.f ? static_cast<float>((Time - Card.Start) / Card.Seconds) : 1.f;
			if (!bAtOnce && Way < 1.f)
			{
				const float Ease = 1.f - FMath::Square(1.f - FMath::Max(0.f, Way));
				Next.SetLocation(FMath::Lerp(Card.From.GetLocation(), Home.GetLocation(), Ease) + FVector(0.f, 0.f, FMath::Sin(Ease * UE_PI) * Card.Arc));
				Next.SetRotation(FQuat::Slerp(Card.From.GetRotation(), Home.GetRotation(), Ease));
				Next.SetScale3D(FMath::Lerp(Card.From.GetScale3D(), Home.GetScale3D(), Ease));
			}
			else
			{
				Card.Seconds = 0.f;
				if (Card.Zone == EZone::Hand && !bAtOnce) // the hand closes the gap, a card looked at comes out
				{
					Next.SetLocation(FMath::Lerp(Card.Now.GetLocation(), Home.GetLocation(), Follow));
					Next.SetRotation(FQuat::Slerp(Card.Now.GetRotation(), Home.GetRotation(), Follow));
				}
			}
			const float Glow = FMath::Lerp(Card.Glow, Card.Zone == EZone::Pile && Time - PistiTime < 1.2 ? 0.7f : Card.Zone != EZone::Hand ? 0.f : Index == Pointed && IsMyTurn() ? 1.f : Card.Whose == LocalSeat && IsFresh(Card) ? 0.3f : 0.f, Follow);
			Card.Glow = Glow < 0.004f ? 0.f : Glow;
			if (bAtOnce || !Next.Equals(Card.Now, 0.0005f))
			{
				Card.Now = Next;
				CardMesh->UpdateInstanceTransform(Index, Next, false, false, bAtOnce);
				bDirty = true;
			}
			if (Card.DrawnId != Card.Id)
			{
				Card.DrawnId = Card.Id;
				CardMesh->SetCustomDataValue(Index, 0, static_cast<float>(FMath::Min<int32>(Card.Id, RYPisti::NumCards)), false);
				bDirty = true;
			}
			if (FMath::Abs(Card.DrawnGlow - Card.Glow) > 0.003f)
			{
				Card.DrawnGlow = Card.Glow;
				CardMesh->SetCustomDataValue(Index, 1, Card.Glow, false);
				bDirty = true;
			}
		}
	};
	Update(StockZone);
	Update(PileZone);
	for (const TArray<int32>& Z : HandZone) { Update(Z); }
	for (const TArray<int32>& Z : TakenZone) { Update(Z); }
	if (bDirty)
	{
		CardMesh->MarkRenderStateDirty();
	}
}

void APistiTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const double Now = GetWorld()->GetTimeSeconds();
	while (Steps.Num() > 0 && Steps[0].At <= Now)
	{
		const FStep Step = Steps[0];
		Steps.RemoveAt(0);
		DoStep(Step);
	}
	SyncOwnHand();
	UpdateCards(DeltaSeconds, false);
	const bool bStools = UpdateStools(DeltaSeconds, false);

	// Still: nothing on its way and nobody of this machine sits here
	const bool bBusy = bStools || Steps.Num() > 0 || LocalPlayer() || Now < SettledAt;
	if (Steps.Num() > 0 || bStools)
	{
		SettledAt = Now + 1.0; // the hands close their gaps after the last step; whoever got up has put his cards down
	}
	SetActorTickEnabled(bBusy);
}

// ---------------------------------------------------------------------------------------------------------------------
// The local player at the table

bool APistiTable::IsMyTurn() const
{
	return LocalSeat != INDEX_NONE && Shown.Phase == EPistiPhase::Play && Shown.Turn == LocalSeat && Steps.Num() == 0 && ServerNow() >= Shown.ReadyAt - 0.05f
		&& (SentCard == RYPisti::Closed || GetWorld()->GetTimeSeconds() - SentTime > 1.5);
}

void APistiTable::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	Super::TactileLocalBegin(Prisoner);
	Pointed = INDEX_NONE;
	Playable.Reset();
	SentCard = RYPisti::Closed;
}

void APistiTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	Super::TactileLocalEnd(Prisoner);
	Pointed = INDEX_NONE;
	Playable.Reset();
}

void APistiTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	Super::TactileLocalTick(Prisoner, DeltaSeconds, Aim);
	const int32 Before = Pointed;
	Pointed = INDEX_NONE;
	Playable.Reset();
	if (LocalSeat == INDEX_NONE)
	{
		return;
	}
	if (IsStage(ERYBatakStage::Bid))
	{
		// In the middle the lowest number, further to the right one more at a time
		const int32 More = FMath::Max(0, Shown.InHand[LocalSeat] - Shown.LowestBid);
		const float Step = FMath::Min(BidStep, BidWide / FMath::Max(1, More));
		BidPick = FMath::Min<int32>(Shown.LowestBid + FMath::Clamp(FMath::RoundToInt(static_cast<float>(Pointer.X) / Step), 0, More), Shown.InHand[LocalSeat]);
	}
	if (HandZone[LocalSeat].Num() == 0)
	{
		return;
	}
	const FTransform Fan = FanOf(LocalSeat) * GetActorTransform();
	if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands())
	{
		const FTransform Eye(Aim.ViewRot, Aim.ViewLoc);
		const FVector Shoulder = SeatPoints[LocalSeat]->GetComponentTransform().TransformPosition(SeatEye + FVector(-0.1f, -20.f, -49.1f)); // the arm as long as ever behind the fan
		Hands->HoldCards(Fan.GetRelativeTransform(Eye), OwnFanRadius() - 5.35f + 2.f, Eye.InverseTransformPosition(Shoulder));
	}
	if (IsStage(ERYBatakStage::Cards) && IsMyTurn())
	{
		TArray<uint8> Hand = Prisoner->GetTactileComponent() ? Prisoner->GetTactileComponent()->GetStationPrivate() : TArray<uint8>();
		FRYBatakGame::Legal(Hand, Shown.Pile, Shown.Trump, Shown.bBroken, Playable);
	}
	if (!IsStage(ERYBatakStage::Bid))
	{
		Pointed = CardUnder(PointerAim(), Fan, Before);
	}
}

bool APistiTable::TactileLocalScroll(ACH_Prisoner* Prisoner, int32 Up)
{
	if (LocalSeat == INDEX_NONE)
	{
		return false;
	}
	if (IsStage(ERYBatakStage::Bid))
	{
		// As the mouse does: the pointer says how many
		const int32 More = FMath::Max(0, Shown.InHand[LocalSeat] - Shown.LowestBid);
		const int32 Pick = FMath::Clamp(BidPick - Shown.LowestBid + Up, 0, More);
		Pointer.X = Pick * FMath::Min(BidStep, BidWide / FMath::Max(1, More));
		BidPick = Shown.LowestBid + Pick;
		return true;
	}
	// Down: the next card to the right that he may play. The pointer goes there, so the mouse goes on from it.
	const TArray<int32>& Hand = HandZone[LocalSeat];
	const int32 Step = Up > 0 ? -1 : 1;
	int32 Place = Hand.IndexOfByKey(Pointed);
	Place = Place == INDEX_NONE ? (Step > 0 ? -1 : Hand.Num()) : Place;
	for (int32 i = 0; i < Hand.Num(); ++i)
	{
		Place = (Place + Step + Hand.Num()) % Hand.Num();
		const FCard& Card = Cards[Hand[Place]];
		if (Card.Id != RYPisti::Closed && (Playable.Num() == 0 || Playable.Contains(Card.Id)))
		{
			// The strip on the left that the next card leaves free
			const FTransform Fan = FanOf(LocalSeat) * GetActorTransform();
			PointAt(FanCard(Fan, Place, Hand.Num(), true, 1.f).TransformPosition(FVector(1.5, Place + 1 < Hand.Num() ? -2.9 : 0.0, 0.0)));
			Pointed = Hand[Place];
			break;
		}
	}
	return true;
}

int32 APistiTable::CardUnder(const FRYTactileAim& At, const FTransform& Fan, int32 Before) const
{
	const UStaticMesh* Mesh = CardMesh->GetStaticMesh();
	const FVector Half = Mesh ? Mesh->GetBounds().BoxExtent : FVector(5.35, 3.75, 0.0);
	const TArray<int32>& Hand = HandZone[LocalSeat];
	// The cards further to the right lie in front. The one that came up for him is his as well where it stood before, or it would not hold still.
	for (int32 i = Hand.Num() - 1; i >= 0; --i)
	{
		const FCard& Card = Cards[Hand[i]];
		if (Card.Id == RYPisti::Closed || Card.Seconds > 0.f)
		{
			continue;
		}
		for (int32 Up = 0; Up <= (Hand[i] == Before ? 1 : 0); ++Up)
		{
			const FTransform Place = FanCard(Fan, i, Hand.Num(), true, static_cast<float>(Up));
			const FVector Eye = Place.InverseTransformPosition(At.ViewLoc);
			const FVector Dir = Place.InverseTransformVectorNoScale(At.ViewDir);
			if (FMath::Abs(Dir.Z) < 0.01)
			{
				continue;
			}
			const FVector On = Eye - Dir * (Eye.Z / Dir.Z);
			if (FMath::Abs(On.X) < Half.X + 0.25 && FMath::Abs(On.Y) < Half.Y + 0.25)
			{
				return Playable.Num() == 0 || Playable.Contains(Card.Id) ? Hand[i] : INDEX_NONE;
			}
		}
	}
	return INDEX_NONE;
}

void APistiTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!Tactile || !TakeTurnButton(Action) || (Action != ERYTactileAction::Press && Action != ERYTactileAction::AltPress))
	{
		return;
	}
	const bool bAlt = Action == ERYTactileAction::AltPress;
	if (Shown.Phase != EPistiPhase::Play)
	{
		if (ServerNow() < Shown.ReadyAt)
		{
			return; // that click was still meant for a card
		}
		const int32 Asked = AskChoice(LocalSeat, bAlt);
		Tactile->LocalSendChoice(this, Asked != INDEX_NONE ? Asked : DealChoice);
	}
	else if (IsStage(ERYBatakStage::Bid))
	{
		if (IsMyTurn())
		{
			Tactile->LocalSendChoice(this, BidChoice + (bAlt || BidPick < Shown.LowestBid ? 0 : BidPick));
		}
	}
	else if (bAlt && IsStage(ERYBatakStage::Bury))
	{
		if (IsMyTurn() && Shown.Buried > 0)
		{
			SentCard = SentTakeBack;
			SentTime = GetWorld()->GetTimeSeconds();
			Tactile->LocalSendChoice(this, TakeBackChoice);
		}
	}
	else if (!bAlt && IsMyTurn() && Cards.IsValidIndex(Pointed) && Cards[Pointed].Id < RYPisti::NumCards)
	{
		if (IsStage(ERYBatakStage::Trump))
		{
			Tactile->LocalSendChoice(this, TrumpChoice + RYPisti::SuitOf(Cards[Pointed].Id));
			return;
		}
		SentCard = Cards[Pointed].Id;
		SentTime = GetWorld()->GetTimeSeconds();
		Tactile->LocalSendChoice(this, SentCard);
	}
}

#if WITH_EDITOR
void APistiTable::LayOutForPicture(bool bBatak, int32 Players, int32 Moves, int32 Seat, int32 Seed, int32 Buried)
{
	FRandomStream Stream(Seed);
	const auto Random = [&Stream]() { return Stream.GetUnsignedInt(); };
	Shown = FPistiShown();
	Shown.Kind = !bBatak ? ERYCardGame::Pisti : Buried >= 0 ? ERYCardGame::BatakBury : ERYCardGame::Batak;
	Shown.Phase = EPistiPhase::Play;
	Shown.Dealer = 3;
	Order.Reset();
	for (int32 i = 0; i < Players; ++i)
	{
		Order.Add(Players == 2 ? i * 2 : i);
		Shown.Seats |= 1 << Order[i];
	}
	Rules = FRYPistiGame();
	Batak = FRYBatakGame();
	if (bBatak)
	{
		FRYBatakOptions Options;
		Options.bBury = Buried >= 0;
		Batak.Start(Players, 0, false, Random, Options);
		while (Batak.GetStage() == ERYBatakStage::Bid && Batak.Bid(Batak.GetTurn(), 0)) {}
		const TArray<uint8> Before = Batak.GetHand(Batak.GetTurn());
		Batak.NameTrump(Batak.GetTurn(), Batak.PickTrump(Batak.GetTurn()));
		Fresh = Batak.GetHand(Batak.GetTurn()).FilterByPredicate([&Before](uint8 Card) { return !Before.Contains(Card); });
		for (int32 i = 0; i < Buried; ++i)
		{
			Batak.Bury(Batak.GetTurn(), Batak.PickBury(Batak.GetTurn()));
		}
	}
	else
	{
		Rules.Start(Players, 0, Random);
	}
	for (int32 n = 0; n < Moves; ++n)
	{
		int32 Winner = -1;
		ERYPistiTake Take = ERYPistiTake::None;
		if (!(bBatak ? Batak.Play(Batak.GetTurn(), Batak.PickCard(Batak.GetTurn()), Winner) : Rules.Play(Rules.GetTurn(), Rules.PickFor(Rules.GetTurn()), Take)))
		{
			break;
		}
		if (!bBatak)
		{
			Rules.DealIfNeeded();
		}
	}
	bForPicture = true;
	LocalSeat = Seat;
	Cards.Reset(); // nothing moves
	Publish();
	GetWorldTimerManager().ClearTimer(TurnTimer);
	MakeCards();
	LayTheTable();
	SnapCards();
	const int32 Player = PlayerOfSeat(Seat);
	const TArray<uint8> Hand = Player == INDEX_NONE ? TArray<uint8>() : bBatak ? Batak.GetHand(Player) : Rules.GetHand(Player);
	for (int32 i = 0; i < HandZone[Seat & 3].Num() && i < Hand.Num(); ++i)
	{
		Cards[HandZone[Seat & 3][i]].Id = Hand[i];
	}
	UpdateCards(0.f, true);
}
#endif

FString APistiTable::GetTestState() const
{
	int32 Own = 0, Strange = 0;
	for (int32 i = 0; i < NumSeats; ++i)
	{
		for (const int32 Index : HandZone[i])
		{
			(i == LocalSeat ? Own : Strange) += Cards[Index].Id != RYPisti::Closed;
		}
		if (i != LocalSeat && IsValid(Sitters[i]) && Sitters[i]->GetTactileComponent())
		{
			Strange += Sitters[i]->GetTactileComponent()->GetStationPrivate().Num();
		}
	}
	return FString::Printf(TEXT("%d %d %d %d %d %d %d"), static_cast<int32>(Shown.Phase), LocalSeat, Shown.Turn, Shown.Move, IsMyTurn() ? 1 : 0, Own, Strange);
}

FString APistiTable::RulesText() const
{
	if (!Shown.IsBatak())
	{
		const FRYPistiPoints Worth;
		return FString::Printf(TEXT("Üstteki kartla aynı sayı ya da vale ortadakileri alır.\nTek kartı aynısıyla almak pişti: %d puan, valeyi valeyle %d.\nVale ve as %d, sinek ikili %d, karo onlu %d puan.\nEn çok kartı alana %d puan daha."),
			Worth.Pisti, Worth.JackPisti, Worth.Jack, Worth.TwoOfClubs, Worth.TenOfDiamonds, Worth.MostCards);
	}
	FString Text = TEXT("En çok el almayı söyleyen kozu seçer ve ilk kartı atar.\nYerdeki renge uyulur, elde varsa büyüğü atılır; o renk yoksa koz atılır.\nİhaleyi alan sözünü tutamazsa o kadar puan kaybeder.");
	if (Shown.IsBury())
	{
		Text += TEXT("\nKozu seçen ortadaki 4 kartı alır, elinden 4 kart gömer.");
	}
	return Text;
}

void APistiTable::BatakHud(int32 Me, FRYTactileHudState& Out) const
{
	const bool bTeams = IsInTeams();
	const int32 Mine = SideOf(Me);
	const float Now = ServerNow();
	const bool bResult = Shown.Phase == EPistiPhase::Result && Now >= Shown.LandedAt;
	const auto SideName = [&](int32 Side) -> FString
	{
		if (bTeams)
		{
			return Side == Mine ? TEXT("Siz") : TEXT("Rakip");
		}
		const int32 Seat = TakenCorner(Side);
		return Shown.Joined & (1 << Seat) ? FString(TEXT("Kalkan oyuncu")) : NameFor(Seat, Me);
	};

	// What was said, the trump and who has how many tricks
	TArray<FString> Lines;
	if (Shown.Phase == EPistiPhase::Play && Shown.Stage == static_cast<uint8>(ERYBatakStage::Bid))
	{
		for (int32 i = 0; i < NumSeats; ++i)
		{
			const int32 Seat = (Shown.Lead + i) % NumSeats;
			if ((Shown.Seats & (1 << Seat)) && Shown.Said[Seat] != 255)
			{
				Lines.Add(FString::Printf(TEXT("%s: %s"), *NameFor(Seat, Me), Shown.Said[Seat] == 0 ? TEXT("Pas") : *FString::FromInt(Shown.Said[Seat])));
			}
		}
	}
	else
	{
		Lines.Add(FString::Printf(TEXT("İhale: %s %d%s%s"), Shown.Joined & (1 << Shown.Bidder) ? TEXT("Kalkan oyuncu") : *NameFor(Shown.Bidder, Me), Shown.Bid, Shown.Trump < 4 ? TEXT(", Koz: ") : TEXT(""), SuitName(Shown.Trump)));
		FString Tricks;
		for (int32 Side = 0; Side < NumSides(); ++Side)
		{
			const int32 S = (Mine + Side) % NumSides();
			if (bResult)
			{
				Lines.Add(FString::Printf(TEXT("%s: %d el, %+d puan, toplam %d"), *SideName(S), Shown.Tricks[S], Shown.Points[S], SideTotal(S) == MIN_int16 ? 0 : SideTotal(S)));
			}
			else
			{
				Tricks += FString::Printf(TEXT("%s%s %d"), Side > 0 ? TEXT(", ") : TEXT(""), *SideName(S), Shown.Tricks[S]);
			}
		}
		Lines.Add(bResult ? FString::Printf(TEXT("Hedef %d"), BatakTarget) : TEXT("El: ") + Tricks);
	}
	Out.Subtitle = FText::FromString(FString::Join(Lines, TEXT("\n")));

	if (bResult)
	{
		const int32 Side = SideOf(Shown.Bidder & 3);
		const bool bMade = Shown.Tricks[Side] >= Shown.Bid;
		Out.Status = FText::FromString(Side == Mine ? (bMade ? (bTeams ? TEXT("İhaleyi çıkardınız!") : TEXT("İhaleyi çıkardın!")) : (bTeams ? TEXT("Battınız") : TEXT("Battın")))
			: FString::Printf(TEXT("%s %s"), *SideName(Side), bMade ? TEXT("ihaleyi çıkardı") : TEXT("battı")));
		Out.StatusTone = Shown.Points[Mine] > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		Out.StatusTail = FText::FromString(FString::Printf(TEXT("%+d puan"), Shown.Points[Mine]));
	}
	else if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
	{
		const bool bMine = Shown.Turn == Me;
		const FString Name = NameFor(Shown.Turn & 3, Me);
		if (Shown.Stage == static_cast<uint8>(ERYBatakStage::Bid))
		{
			Out.Status = FText::FromString(!bMine ? FString::Printf(TEXT("İhale: %s konuşuyor"), *Name)
				: BidPick >= Shown.LowestBid ? FString::Printf(TEXT("Kaç el alırsın? %d"), BidPick) : FString(TEXT("Daha fazlası yok, pas geç")));
		}
		else if (Shown.Stage == static_cast<uint8>(ERYBatakStage::Trump))
		{
			const bool bCard = Cards.IsValidIndex(Pointed) && Cards[Pointed].Id < RYPisti::NumCards;
			Out.Status = FText::FromString(!bMine ? FString::Printf(TEXT("%s koz seçiyor"), *Name)
				: FString::Printf(TEXT("Koz seç: %s"), bCard ? SuitName(RYPisti::SuitOf(Cards[Pointed].Id)) : TEXT("bir kart göster")));
		}
		else if (Shown.Stage == static_cast<uint8>(ERYBatakStage::Bury))
		{
			Out.Status = bMine ? INVTEXT("Gömeceğin kartı seç") : FText::FromString(FString::Printf(TEXT("%s kart gömüyor"), *Name));
			Out.TallyDone = Shown.Buried;
			Out.TallyOf = FRYBatakGame::NumBuried;
			Out.StatusTail = FText::FromString(FString::Printf(TEXT("%d/%d"), Shown.Buried, FRYBatakGame::NumBuried));
		}
		else
		{
			Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *Name));
			Out.StatusTail = Shown.Trump < 4 ? FText::FromString(FString::Printf(TEXT("Koz %s"), SuitName(Shown.Trump))) : FText::GetEmpty();
		}
		Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
	}
}

bool APistiTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const int32 Me = SeatOf(Local);
	if (Me == INDEX_NONE)
	{
		return false;
	}
	static const FText Titles[NumKinds] = { INVTEXT("PİŞTİ"), INVTEXT("BATAK"), INVTEXT("EŞLİ BATAK"), INVTEXT("GÖMMELİ BATAK"), INVTEXT("EŞLİ GÖMMELİ BATAK") };
	const int32 Kind = FMath::Clamp(static_cast<int32>(Shown.Kind), 0, NumKinds - 1);
	Out.Title = Titles[Kind];
	Out.bPanelAside = true;
	Out.AsideHeight = PanelHeight;
	const int32 Seated = NumSeated();
	const bool bPair = Shown.Phase == EPistiPhase::Open ? Seated == 4 : Shown.Seats == 15;
	const TCHAR* Us = bPair ? TEXT("Siz") : TEXT("Sen");
	const int32 Mine = SideOf(Me);
	const float Now = ServerNow();
	const bool bCanDeal = CanPlay(Shown.Kind, Seated);
	const bool bEach = Shown.Kind == ERYCardGame::Batak || Shown.Kind == ERYCardGame::BatakBury;

	// Whoever sat down after the deck has nothing to do with its result: he sees what he waits for
	if (Shown.Phase == EPistiPhase::Open || (Shown.Phase == EPistiPhase::Result && !HasPlayed(Me)))
	{
		static const FText Who[NumKinds] = { INVTEXT("2 ya da 4 kişi oynanır"), INVTEXT("2, 3 ya da 4 kişi, herkes tek"), INVTEXT("4 kişi, karşındaki eşin"),
			INVTEXT("3 ya da 4 kişi, herkes tek\nİhaleyi alan ortadaki 4 kartı alır, 4 kart gömer"), INVTEXT("4 kişi, karşındaki eşin\nİhaleyi alan ortadaki 4 kartı alır, 4 kart gömer") };
		const FString Scores = ScoresOf(Shown.Total, 0, Me);
		Out.Subtitle = Scores.IsEmpty() ? Who[Kind] : FText::FromString(FString::Printf(TEXT("%s\nHedef %d"), *Scores, Target()));
		Out.Status = !bCanDeal ? (Seated >= 2 ? FText::FromString(FString::Printf(TEXT("%d kişi daha gerekiyor"), (bEach ? 3 : 4) - Seated)) : INVTEXT("Rakip bekleniyor"))
			: Seated == 4 && !bEach ? INVTEXT("4 kişi hazır, karşındaki eşin") : FText::FromString(FString::Printf(TEXT("%d kişi hazır"), Seated));
		Out.StatusTone = bCanDeal ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
	}
	else if (Shown.IsBatak())
	{
		BatakHud(Me, Out);
	}
	else
	{
		const bool bResult = Shown.Phase == EPistiPhase::Result && Now >= Shown.LandedAt;
		Out.Subtitle = FText::FromString(bResult
			? FString::Printf(TEXT("Toplam: %s %d, Rakip %d\nHedef %d"), Us, FMath::Max(0, SideTotal(Mine)), FMath::Max(0, SideTotal(1 - Mine)), PistiTarget)
			: FString::Printf(TEXT("%s: %d kart, %d pişti\nRakip: %d kart, %d pişti"), Us, Shown.Taken[Mine], Shown.Pistis[Mine], Shown.Taken[1 - Mine], Shown.Pistis[1 - Mine]));
		if (bResult)
		{
			const int32 A = Shown.Points[Mine], B = Shown.Points[1 - Mine];
			Out.Status = FText::FromString(FString::Printf(TEXT("%s  %d - %d"), A == B ? TEXT("Berabere") : A > B ? (bPair ? TEXT("Kazandınız!") : TEXT("Kazandın!"))
				: (bPair ? TEXT("Kaybettiniz") : TEXT("Kaybettin")), A, B));
			Out.StatusTone = A == B ? ERYTactileHudTone::Neutral : A > B ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
		else if (GetWorld()->GetTimeSeconds() - PistiTime < 2.2)
		{
			Out.Status = INVTEXT("PİŞTİ!");
			Out.StatusTone = PistiSide == Mine ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		}
		else if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
		{
			const bool bMine = Shown.Turn == Me;
			Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *NameFor(Shown.Turn & 3, Me)));
			Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		}
	}
	if (Shown.Phase == EPistiPhase::Result && Shown.Champion != 0 && HasPlayed(Me) && Now >= Shown.LandedAt)
	{
		const bool bWon = (Shown.Champion & (1 << Me)) != 0;
		Out.Status = bWon ? (IsInTeams() ? INVTEXT("Maçı kazandınız!") : INVTEXT("Maçı kazandın!")) : FText::FromString(FString::Printf(TEXT("Maçı %s kazandı"), *ChampionNames(Me)));
		Out.StatusTone = bWon ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
	}
	if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
	{
		const float Left = FMath::Max(0.f, Shown.TurnEnd - Now);
		if (Left < 10.f || Shown.Turn == Me)
		{
			Out.Meters.Add(ClockMeter(Left, IsStage(ERYBatakStage::Bury) ? BurySeconds : Shown.TurnEnd - Shown.ReadyAt));
			const FString Before = Out.StatusTail.ToString();
			Out.StatusTail = FText::FromString(Before + (Before.IsEmpty() ? TEXT("") : TEXT("   ")) + Out.Meters.Last().ValueText.ToString());
		}
	}

	// Never more than three: what the hand can do now, and how he gets up as long as there is room for it
	if (Shown.Phase != EPistiPhase::Play)
	{
		if (AskHud(Me, Out))
		{
			TrimHud(Out);
			return true;
		}
		Out.Controls.Add(FRYTactileHudControl(KeyLeft(), Shown.Champion != 0 ? INVTEXT("Yeni maç") : INVTEXT("Kartları dağıt"), bCanDeal && Now >= Shown.ReadyAt));
		Out.Controls.Add(FRYTactileHudControl(KeyRight(), FText::FromString(FString::Printf(TEXT("Oyunu değiştir: %s"), GameKindName((Kind + 1) % NumKinds)))));
	}
	else if (IsStage(ERYBatakStage::Bid))
	{
		if (Shown.Turn == Me)
		{
			const bool bCan = BidPick >= Shown.LowestBid;
			if (bCan)
			{
				Out.Controls.Add(FRYTactileHudControl(KeyLeft(), FText::FromString(FString::Printf(TEXT("%d de"), BidPick)), IsMyTurn()));
				Out.Controls.Add(FRYTactileHudControl(KeyWheel(), INVTEXT("Artır, azalt")));
			}
			Out.Controls.Add(FRYTactileHudControl(KeyRight(), INVTEXT("Pas"), IsMyTurn()));
		}
	}
	else if (IsStage(ERYBatakStage::Bury) && Shown.Turn == Me)
	{
		Out.Controls.Add(FRYTactileHudControl(KeyLeft(), INVTEXT("Seçtiğin kartı göm"), IsMyTurn()));
		if (Shown.Buried > 0)
		{
			Out.Controls.Add(FRYTactileHudControl(KeyRight(), INVTEXT("Son gömdüğünü geri al"), IsMyTurn()));
		}
	}
	else if (Shown.Turn == Me)
	{
		Out.Controls.Add(FRYTactileHudControl(KeyLeft(), IsStage(ERYBatakStage::Trump) ? INVTEXT("Seçtiğin kartın rengi koz olsun") : INVTEXT("Seçtiğin kartı oyna"), IsMyTurn()));
	}
	if (Shown.Phase == EPistiPhase::Play && !IsStage(ERYBatakStage::Bid) && Shown.InHand[Me] > 1 && Out.Controls.Num() < 2)
	{
		Out.Controls.Add(FRYTactileHudControl(KeyWheel(), INVTEXT("Kart seç")));
	}
	if (Out.Controls.Num() < 3)
	{
		Out.Controls.Add(UpControl());
	}
	TrimHud(Out);
	return true;
}
