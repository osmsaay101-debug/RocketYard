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
	constexpr float CardStep = 0.055f;      // from one card of a pile to the next
	constexpr float CardThick = 0.05f;
	constexpr float TrickOut = 9.4f;        // Batak: from the middle to a card of the trick

	// The own hand, seen from the seated eye: the pile stays free above it
	constexpr float OwnFanPitch = -59.f;
	constexpr float OwnFanDistance = 40.f;
	constexpr float OwnFanRadius4 = 26.f;
	constexpr float OwnFanStep4 = 12.f;
	constexpr float OwnFanRadius17 = 40.f;
	constexpr float OwnFanWide17 = 58.f;    // all of them together, degrees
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
	constexpr double TrickLookTime = 0.95;  // four cards to look at
	constexpr double TakeTime = 0.36;

	constexpr float BidStep = 0.055f;       // moving the pointer this much further to the right says one more
	constexpr float BidWide = 0.6f;         // the highest number is never further away

	const TCHAR* SuitName(int32 Suit)
	{
		static const TCHAR* Names[] = { TEXT("Maça"), TEXT("Kupa"), TEXT("Karo"), TEXT("Sinek") };
		return Suit >= 0 && Suit < 4 ? Names[Suit] : TEXT("");
	}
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
	for (int16& Sum : Shown.Total)
	{
		Sum = 0;
	}
}

void APistiTable::SeatTaken(int32 Seat)
{
	// Other players round the table: their count starts again, and the last result goes away
	ClearTotals();
	if (Shown.Phase == EPistiPhase::Result)
	{
		EndDeck();
	}
}

void APistiTable::SeatLeft(int32 Seat, const FString& Name)
{
	const bool bPlayed = Shown.Phase == EPistiPhase::Play && (Shown.Seats & (1 << Seat));
	ClearTotals();
	if (bPlayed || Shown.Phase == EPistiPhase::Result)
	{
		EndDeck();
	}
	if (bPlayed)
	{
		TellAll(FString::Printf(TEXT("%s masadan kalktı, el bozuldu."), *Name));
	}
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
		// Whoever sits here may deal or change the game; between two decks nobody loses anything by it
		if (Choice == DealChoice)
		{
			Deal(Seat);
		}
		else if (Choice >= KindChoice && Choice < KindChoice + NumKinds && Choice != KindChoice + static_cast<int32>(Shown.Kind))
		{
			Shown.Kind = static_cast<ERYCardGame>(Choice - KindChoice);
			ClearTotals();
			EndDeck();
		}
	}
	else if (Seat == Shown.Turn)
	{
		if (Choice >= 0 && Choice < RYPisti::NumCards)
		{
			PlayCard(Seat, static_cast<uint8>(Choice), false);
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
	if (Num < 2 || (Num == 3 && Shown.Kind != ERYCardGame::Batak) || (Num != 4 && Shown.Kind == ERYCardGame::BatakPairs))
	{
		return false;
	}
	// The dealer goes round with every deck; whoever sits to his right begins
	int32 Dealer = Now.IndexOfByKey(Seat);
	if (Shown.Phase == EPistiPhase::Result && Shown.Seats == Mask && Now.Contains(Shown.Dealer))
	{
		Dealer = (Now.IndexOfByKey(static_cast<int32>(Shown.Dealer)) + 1) % Num;
	}
	Rules = FRYPistiGame();
	Batak = FRYBatakGame();
	FRYBatakOptions Options;
	Options.MinBid[0] = MinBidTwo;
	Options.MinBid[1] = MinBidThree;
	Options.MinBid[2] = MinBidFour;
	Options.ForcedLess = ForcedLess;
	if (!(Shown.IsBatak() ? Batak.Start(Num, (Dealer + 1) % Num, Shown.Kind == ERYCardGame::BatakPairs, &ASeatedGameTable::RandomBits, Options)
		: Rules.Start(Num, (Dealer + 1) % Num, &ASeatedGameTable::RandomBits)))
	{
		return false;
	}
	Order = Now;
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
	bAway[Seat] = bByServer;
	++Shown.Move;
	Shown.MoveSeat = static_cast<uint8>(Seat);
	Shown.MoveCard = Card;
	Shown.MoveTake = Did;
	if (Shown.IsBatak() ? Batak.IsOver() : Rules.IsOver())
	{
		Shown.Phase = EPistiPhase::Result;
		for (int32 Side = 0; Side < NumSides(); ++Side)
		{
			Shown.Points[Side] = static_cast<int16>(Shown.IsBatak() ? Batak.GetPoints(Side) : Rules.GetPoints(Side));
			Shown.Total[Side] += Shown.Points[Side];
		}
	}
	Publish();
}

void APistiTable::Speak(int32 Seat, int32 Number, bool bByServer)
{
	const int32 Player = PlayerOfSeat(Seat);
	if (Batak.GetStage() == ERYBatakStage::Bid ? Batak.Bid(Player, Number) : Batak.NameTrump(Player, Number))
	{
		bAway[Seat] = bByServer;
		Publish();
	}
}

void APistiTable::OnTurnTimeout()
{
	// Nobody can hold the table up: the server plays for whoever does not
	VacateLost();
	if (Shown.Phase != EPistiPhase::Play || !Order.IsValidIndex(PlayerOfSeat(Shown.Turn)))
	{
		return;
	}
	if (!Shown.IsBatak())
	{
		PlayCard(Shown.Turn, Rules.PickFor(Rules.GetTurn()), true);
	}
	else if (Batak.GetStage() == ERYBatakStage::Cards)
	{
		PlayCard(Shown.Turn, Batak.PickCard(Batak.GetTurn()), true);
	}
	else
	{
		Speak(Shown.Turn, Batak.GetStage() == ERYBatakStage::Bid ? 0 : Batak.PickTrump(Batak.GetTurn()), true);
	}
}

void APistiTable::EndDeck()
{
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

void APistiTable::Publish()
{
	FTimerManager& Timers = GetWorldTimerManager();
	Timers.ClearTimer(TurnTimer);
	const bool bBatak = Batak.GetPlayers() > 0;
	const bool bDeck = bBatak || Rules.GetPlayers() > 0;
	Shown.Stock = static_cast<uint8>(bBatak ? Batak.GetOut() : bDeck ? Rules.GetStock() : RYPisti::NumCards);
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
		Shown.Taken[Side] = static_cast<uint8>(bBatak ? Tricks * Batak.GetPlayers() : Side < 2 ? Rules.GetTaken(Side).Num() : 0);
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
	Shown.ReadyAt = ServerNow() + Busy;
	Shown.TurnEnd = 0.f;
	if (Shown.Phase == EPistiPhase::Play)
	{
		const float Time = bAway[Shown.Turn] ? AwayTurnSeconds : TurnSeconds;
		Shown.TurnEnd = Shown.ReadyAt + Time;
		Timers.SetTimer(TurnTimer, this, &APistiTable::OnTurnTimeout, Busy + Time + 0.4f, false);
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
		if (Shown.Move != Old.Move || Shown.Pile.Num() != (Shown.IsBatak() ? 0 : RYPisti::HandSize))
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
	}
	else
	{
		if (Shown.Move == static_cast<uint8>(Old.Move + 1))
		{
			const ERYPistiTake Take = Shown.IsBatak() ? ERYPistiTake::None : static_cast<ERYPistiTake>(Shown.MoveTake);
			Add(EStep::Play, Shown.MoveSeat, Shown.MoveCard, Take);
			At += Take >= ERYPistiTake::Pisti ? PistiCardTime : CardTime;
			Add(EStep::Land, Shown.MoveSeat, Shown.MoveCard, Take);
			if (Shown.MoveTake != 0)
			{
				At += Shown.IsBatak() ? TrickLookTime : Take >= ERYPistiTake::Pisti ? LookTime * 1.8 : LookTime;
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
			At += LookTime;
			Add(EStep::Sweep);
			At += TakeTime;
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
			PistiTime = GetWorld()->GetTimeSeconds();
			PistiSide = SideOf(Step.Whose);
			if (ACH_Prisoner* Me = LocalPlayer())
			{
				URYTactileFX::CameraKick(Me, FVector(0.f, 0.f, -0.8f), FRotator(-0.7f, 0.f, 0.f));
			}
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
	case EStep::Done:
		if (!CardsMatch())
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
	const TArray<int32>& Lying = HandZone[LocalSeat];
	if (Lying.Num() > Hand.Num() || Lying.Num() == 0)
	{
		return; // the server's list is ahead of the cards: the card he played has not left yet
	}
	for (const int32 Index : Lying)
	{
		if (Cards[Index].Id != RYPisti::Closed && !Hand.Contains(Cards[Index].Id))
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
	return Shown.Kind == ERYCardGame::BatakPairs || (Shown.Kind == ERYCardGame::Pisti && Shown.Seats == 15);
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
		Step = bOwn ? FMath::Clamp(OwnFanWide17 / FMath::Max(1, Count), 3.4f, 6.5f) : FMath::Min(BodyFanStep, BodyFanWide / FMath::Max(1, Count));
	}
	const float Angle = (Place - (Count - 1) * 0.5f) * Step;
	const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Angle));
	const FVector Out = Turn.RotateVector(FVector((bOwn ? OwnFanRadius() : BodyFanRadius) + Lift * 2.4f, 0.f, 0.f));
	// The next card to the right lies in front, so that every corner with the number stays free
	return FTransform(Turn, Out + FVector(0.f, 0.f, Place * 0.09f + FMath::Max(0.f, Lift) * 0.5f)) * Fan;
}

FTransform APistiTable::HomeOf(const FCard& Card, int32 Place, int32 Count) const
{
	FTransform Home = PlaceOf(Card, Place, Count);
	if (Card.Zone != EZone::Hand)
	{
		Home.SetScale3D(OnTable);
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
		const bool bPointed = bOwn && Pointed != INDEX_NONE && &Card == &Cards[Pointed];
		// Batak, his turn: the cards he may not play go down a little
		const bool bNot = bOwn && Playable.Num() > 0 && Card.Id != RYPisti::Closed && !Playable.Contains(Card.Id);
		return FanCard(FanOf(Card.Whose), Place, Count, bOwn, bPointed ? 1.f : bNot ? -0.6f : 0.f);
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
		const FVector At(Messy(Seed, 1) * 0.9f, Messy(Seed, 2) * 0.9f + (bClosed ? (Place - 3) * 2.75f : 0.f), TableTop + 0.03f + Place * CardStep);
		return FTransform(FRotator(0.f, Messy(Seed, 3) * (bClosed ? 6.f : 14.f), 0.f), At) * SeatFrame(View);
	}
	case EZone::Taken:
	{
		const int32 Seed = Card.Whose * 64 + Place;
		const FQuat Turn(FVector::UpVector, FMath::DegreesToRadians(Messy(Seed, 4) * 7.f));
		FVector At(Messy(Seed, 5) * 0.4f, Messy(Seed, 6) * 0.4f, Place * CardStep + CardThick);
		if (Shown.IsBatak())
		{
			// One trick beside the other, so that they can be counted
			const int32 Trick = Place / FMath::Max(1, static_cast<int32>(FMath::CountBits64(Shown.Seats)));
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
			const float Glow = FMath::Lerp(Card.Glow, Index == Pointed && Card.Zone == EZone::Hand && IsMyTurn() ? 1.f : 0.f, Follow);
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
	if (Steps.Num() > 0)
	{
		SettledAt = Now + 1.0; // the hands close their gaps after the last step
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
		const FVector Shoulder = SeatPoints[LocalSeat]->GetComponentTransform().TransformPosition(SeatEye + FVector(-8.f, -20.f, -34.f));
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
	if (!Tactile || (Action != ERYTactileAction::Press && Action != ERYTactileAction::AltPress))
	{
		return;
	}
	const bool bAlt = Action == ERYTactileAction::AltPress;
	if (Shown.Phase != EPistiPhase::Play)
	{
		Tactile->LocalSendChoice(this, bAlt ? KindChoice + (static_cast<int32>(Shown.Kind) + 1) % NumKinds : DealChoice);
	}
	else if (IsStage(ERYBatakStage::Bid))
	{
		if (IsMyTurn())
		{
			Tactile->LocalSendChoice(this, BidChoice + (bAlt || BidPick < Shown.LowestBid ? 0 : BidPick));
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
void APistiTable::LayOutForPicture(bool bBatak, int32 Players, int32 Moves, int32 Seat, int32 Seed)
{
	FRandomStream Stream(Seed);
	const auto Random = [&Stream]() { return Stream.GetUnsignedInt(); };
	Shown = FPistiShown();
	Shown.Kind = bBatak ? ERYCardGame::Batak : ERYCardGame::Pisti;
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
		Batak.Start(Players, 0, false, Random, FRYBatakOptions());
		while (Batak.GetStage() == ERYBatakStage::Bid && Batak.Bid(Batak.GetTurn(), 0)) {}
		Batak.NameTrump(Batak.GetTurn(), Batak.PickTrump(Batak.GetTurn()));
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

void APistiTable::BatakHud(int32 Me, FRYTactileHudState& Out) const
{
	const bool bTeams = IsInTeams();
	const int32 Mine = SideOf(Me);
	const float Now = ServerNow();
	const bool bResult = Shown.Phase == EPistiPhase::Result && Now >= Shown.ReadyAt;
	const auto SideName = [&](int32 Side) -> FString
	{
		if (bTeams)
		{
			return Side == Mine ? TEXT("Siz") : TEXT("Rakip");
		}
		return NameFor(TakenCorner(Side), Me);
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
		Lines.Add(FString::Printf(TEXT("İhale: %s %d%s%s"), *NameFor(Shown.Bidder, Me), Shown.Bid, Shown.Trump < 4 ? TEXT(", Koz: ") : TEXT(""), SuitName(Shown.Trump)));
		FString Counts;
		for (int32 Side = 0; Side < NumSides(); ++Side)
		{
			const int32 S = (Mine + Side) % NumSides();
			if (bResult)
			{
				Lines.Add(FString::Printf(TEXT("%s: %d el, %+d puan, toplam %d"), *SideName(S), Shown.Tricks[S], Shown.Points[S], Shown.Total[S]));
			}
			else
			{
				Counts += FString::Printf(TEXT("%s%s %d"), Side > 0 ? TEXT(", ") : TEXT(""), *SideName(S), Shown.Tricks[S]);
			}
		}
		if (!bResult)
		{
			Lines.Add(TEXT("El: ") + Counts);
		}
	}
	Out.Subtitle = FText::FromString(FString::Join(Lines, TEXT("\n")));

	if (bResult)
	{
		const int32 Side = SideOf(Shown.Bidder & 3);
		const bool bMade = Shown.Tricks[Side] >= Shown.Bid;
		Out.Status = FText::FromString(Side == Mine ? (bMade ? (bTeams ? TEXT("İhaleyi çıkardınız!") : TEXT("İhaleyi çıkardın!")) : (bTeams ? TEXT("Battınız") : TEXT("Battın")))
			: FString::Printf(TEXT("%s %s"), *SideName(Side), bMade ? TEXT("ihaleyi çıkardı") : TEXT("battı")));
		Out.StatusTone = Shown.Points[Mine] > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
	}
	else if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
	{
		const bool bMine = Shown.Turn == Me;
		const FString Name = SitterName(Sitters[Shown.Turn & 3]);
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
		else
		{
			Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *Name));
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
	static const FText Titles[NumKinds] = { INVTEXT("PİŞTİ"), INVTEXT("BATAK"), INVTEXT("EŞLİ BATAK") };
	const int32 Kind = FMath::Clamp(static_cast<int32>(Shown.Kind), 0, NumKinds - 1);
	Out.Title = Titles[Kind];
	Out.bPanelAside = true;
	Out.AsideHeight = PanelHeight;
	const int32 Seated = NumSeated();
	const bool bPair = Shown.Phase == EPistiPhase::Open ? Seated == 4 : Shown.Seats == 15;
	const TCHAR* Us = bPair ? TEXT("Siz") : TEXT("Sen");
	const int32 Mine = SideOf(Me);
	const float Now = ServerNow();
	const bool bCanDeal = Seated == 4 || (Seated == 2 && Shown.Kind != ERYCardGame::BatakPairs) || (Seated == 3 && Shown.Kind == ERYCardGame::Batak);

	if (Shown.Phase == EPistiPhase::Open)
	{
		static const FText Who[NumKinds] = { INVTEXT("2 ya da 4 kişi oynanır"), INVTEXT("2, 3 ya da 4 kişi, herkes tek"), INVTEXT("4 kişi, karşındaki eşin") };
		Out.Subtitle = Who[Kind];
		Out.Status = !bCanDeal ? (Seated >= 2 ? FText::FromString(FString::Printf(TEXT("%d kişi daha gerekiyor"), 4 - Seated)) : INVTEXT("Rakip bekleniyor"))
			: Seated == 4 && Shown.Kind != ERYCardGame::Batak ? INVTEXT("4 kişi hazır, karşındaki eşin") : FText::FromString(FString::Printf(TEXT("%d kişi hazır"), Seated));
		Out.StatusTone = bCanDeal ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
	}
	else if (Shown.IsBatak())
	{
		BatakHud(Me, Out);
	}
	else
	{
		const bool bResult = Shown.Phase == EPistiPhase::Result && Now >= Shown.ReadyAt;
		Out.Subtitle = FText::FromString(bResult
			? FString::Printf(TEXT("Toplam: %s %d, Rakip %d"), Us, Shown.Total[Mine], Shown.Total[1 - Mine])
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
			Out.Status = bMine ? INVTEXT("Sıra sende") : FText::FromString(FString::Printf(TEXT("Sıra: %s"), *SitterName(Sitters[Shown.Turn & 3])));
			Out.StatusTone = bMine ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		}
	}
	if (Shown.Phase == EPistiPhase::Play && Now >= Shown.ReadyAt)
	{
		const float Left = FMath::Max(0.f, Shown.TurnEnd - Now);
		if (Left < 10.f || Shown.Turn == Me)
		{
			Out.Meters.Add(ClockMeter(Left, Shown.TurnEnd - Shown.ReadyAt));
		}
	}

	if (Shown.Phase != EPistiPhase::Play)
	{
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), INVTEXT("Kartları Dağıt"), bCanDeal && Now >= Shown.ReadyAt));
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("RMB"), FText::Format(INVTEXT("Oyunu Değiştir: {0}"), Titles[(Kind + 1) % NumKinds])));
	}
	else if (IsStage(ERYBatakStage::Bid))
	{
		const bool bCan = BidPick >= Shown.LowestBid;
		if (Shown.Turn == Me)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("Mouse"), INVTEXT("Sağa Götür: Artır")));
		}
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), Shown.Turn == Me && bCan ? FText::FromString(FString::Printf(TEXT("%d De"), BidPick)) : INVTEXT("İhaleye Gir"), IsMyTurn() && bCan));
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("RMB"), INVTEXT("Pas"), IsMyTurn()));
	}
	else
	{
		Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), IsStage(ERYBatakStage::Trump) ? INVTEXT("Seçtiğin Kartın Rengi Koz Olsun") : INVTEXT("Seçtiğin Kartı Oyna"), IsMyTurn()));
	}
	Out.Controls.Add(FRYTactileHudControl(FText::FromString(RYUseKeys::KeyOf(ERYUse::Ride).GetFName().ToString()), INVTEXT("Kalk")));
	return true;
}
