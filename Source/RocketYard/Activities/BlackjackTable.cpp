#include "Activities/BlackjackTable.h"

#include "Activities/PistiRules.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Misc/Guid.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

namespace RYBlackjack
{
	// In the croupier's space (SM_Boat_Casino_Games is built with the same numbers: blackjack_table in build_ship_casino_g50.py)
	constexpr float Felt = 95.f;
	/** The eight places on their arc, in degrees: the players stand 72 to 75 cm apart, 38 cm off the rim */
	constexpr float PlaceDegrees[] = { -79.f, -53.f, -31.f, -10.f, 10.f, 31.f, 53.f, 79.f };
	static_assert(UE_ARRAY_COUNT(PlaceDegrees) == ABlackjackTable::NumPlaces);
	/** G-185: larger cards so every player at the table can read theirs and the house's easily */
	constexpr float CardScale = 1.8f;
	const FVector ShoePlace(42.f, -62.f, Felt + 6.f);
	const FVector DiscardPlace(42.f, 62.f, Felt + 2.f);
	const FVector BankPlace(33.f, 0.f, Felt + 1.f);

	constexpr float CardThick = 0.05f;
	constexpr double DealGap = 0.42, HouseGap = 0.85, MoveGap = 0.40;
	/** Once round a full table, the house included */
	constexpr double DealRound = 2.5;
	constexpr float CardSeconds = 0.34f;
	constexpr double ResultTime = 4.8;
	constexpr double PayStart = 0.9, PayEnd = 1.3, HomeStart = 2.8, HomeEnd = 3.3;

	float Ease(double T, double From, double To)
	{
		return FMath::SmoothStep(0.f, 1.f, static_cast<float>((T - From) / (To - From)));
	}

	float PlaceAngle(int32 Place)
	{
		return FMath::DegreesToRadians(PlaceDegrees[Place]);
	}

	FString ValueText(const TArray<uint8>& Cards)
	{
		bool bSoft = false;
		const int32 Value = RYCasino::HandValue(Cards, &bSoft);
		return bSoft && Value < 21 ? FString::Printf(TEXT("%d/%d"), Value - 10, Value) : FString::FromInt(Value);
	}
}

ABlackjackTable::ABlackjackTable()
{
	PlayRange = 330.f;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(76.f, 0.f, 56.f), FVector(60.f, 178.f, 54.f));
	TableLight->SetRelativeLocation(FVector(80.f, 0.f, 205.f));

	CardMesh = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("Cards"));
	CardMesh->SetupAttachment(RootComponent);
	CardMesh->SetStaticMesh(LoadCasinoAsset<UStaticMesh>(TEXT("/Game/Art/Props/Cards/SM_PlayingCard.SM_PlayingCard")));
	CardMesh->SetMaterial(0, LoadCasinoAsset<UMaterialInterface>(TEXT("/Game/Art/Props/Cards/MI_PlayingCard_Casino.MI_PlayingCard_Casino"))); // for the ship's strong lamps
	CardMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CardMesh->SetCanEverAffectNavigation(false);
	CardMesh->SetNumCustomDataFloats(2);
	CardMesh->SetCullDistances(1500, 2000);
	CardMesh->bDisableCollision = true;

	for (const TCHAR* Path : { TEXT("/Game/Audio/Cards/SFX_Card_Deal_01.SFX_Card_Deal_01"), TEXT("/Game/Audio/Cards/SFX_Card_Deal_02.SFX_Card_Deal_02") })
	{
		if (USoundBase* Sound = LoadCasinoAsset<USoundBase>(Path))
		{
			DealSounds.Add(Sound);
		}
	}
	TurnSound = LoadCasinoAsset<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Play_02.SFX_Card_Play_02"));
	ShuffleSound = LoadCasinoAsset<USoundBase>(TEXT("/Game/Audio/Cards/SFX_Card_Shuffle.SFX_Card_Shuffle"));
	Shown.Places.SetNum(NumPlaces);
}

void ABlackjackTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABlackjackTable, Shown);
}

void ABlackjackTable::BeginPlay()
{
	Super::BeginPlay();
	TArray<FTransform> Start;
	Start.Init(FTransform(FQuat::Identity, FVector(0.f, 0.f, 50.f), FVector(0.001f)), MaxCards);
	CardMesh->ClearInstances();
	CardMesh->AddInstances(Start, false);
	SeenRound = Shown.Round;
	SeenPhase = Shown.Phase;
	SyncCards();
	WakeUp();
}

int32 ABlackjackTable::PlaceOf(const ACH_Prisoner* Prisoner) const
{
	return Prisoner ? Shown.Places.IndexOfByPredicate([Prisoner](const FBlackjackPlace& P) { return P.Who == Prisoner; }) : INDEX_NONE;
}

int32 ABlackjackTable::NumStakes() const
{
	int32 Num = 0;
	for (const FBlackjackPlace& Place : Shown.Places)
	{
		Num += Place.Bet > 0 ? 1 : 0;
	}
	return Num;
}

float ABlackjackTable::TurnSeconds() const
{
	const FCasinoRulesRow& Law = Rules();
	return FMath::Min(Law.BlackjackTurnSeconds, Law.BlackjackRoundSeconds / FMath::Max(1, NumStakes()));
}

float ABlackjackTable::RoundSeconds(int32 Hands)
{
	const FCasinoRulesRow& Law = Rules();
	return FMath::Min(Law.BlackjackTurnSeconds * FMath::Max(1, Hands), Law.BlackjackRoundSeconds) + 10.f; // and the croupier's own cards
}

FText ABlackjackTable::GetInteractPrompt_Implementation() const
{
	const bool bFree = Shown.Places.ContainsByPredicate([](const FBlackjackPlace& P) { return P.IsFree(); });
	return FText::FromString(!IsOpen() ? TEXT("Blackjack (gece açılır)") : bFree ? TEXT("[E] Blackjack oyna") : TEXT("Masa dolu"));
}

// ------------------------------------------------------------------------------------------------------------- server

void ABlackjackTable::ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner)
{
	ServerFreePlaces(false);
	const FCasinoPayee Payee(Prisoner);
	int32 Place = PlaceOf(Prisoner); // came back while his hand is still played
	if (Place == INDEX_NONE && !Payee.Key.IsEmpty())
	{
		// G-153: the same with a new body
		Place = Shown.Places.IndexOfByPredicate([&Payee](const FBlackjackPlace& P) { return P.Bet > 0 && !IsValid(P.Who) && P.Payee.Key == Payee.Key; });
	}
	if (Place == INDEX_NONE)
	{
		const FVector At = GetActorTransform().InverseTransformPosition(Prisoner->GetActorLocation());
		double Nearest = TNumericLimits<double>::Max();
		for (int32 i = 0; i < NumPlaces; ++i)
		{
			const double Away = FVector::DistSquared2D(At, StakePlace(i));
			if (Shown.Places[i].IsFree() && Away < Nearest)
			{
				Nearest = Away;
				Place = i;
			}
		}
	}
	if (Place == INDEX_NONE)
	{
		Tell(Player, TEXT("Masa dolu."));
		return;
	}
	const bool bNew = Shown.Places[Place].Who != Prisoner;
	Shown.Places[Place].Who = Prisoner;
	Shown.Places[Place].Payee = Payee;
	Shown.Places[Place].Idle = 0.f;
	if (!Prisoner->GetTactileComponent()->ServerBeginSession(this))
	{
		if (bNew)
		{
			Shown.Places[Place].Who = nullptr;
		}
		return;
	}
	if (Shown.Phase == EBlackjackPhase::Bets)
	{
		Shown.PhaseEnd = FMath::Min(LatestDeal, FMath::Max(Shown.PhaseEnd, ServerNow() + 6.0)); // he may want to join in
	}
	StartWatch();
	Publish();
}

bool ABlackjackTable::ServerWatch()
{
	ServerFreePlaces(false);
	bool bAnybody = false;
	for (FBlackjackPlace& Place : Shown.Places)
	{
		if (IsAt(Place.Who))
		{
			bAnybody = true;
			Place.Idle = Place.Bet > 0 ? 0.f : Place.Idle + 1.f;
			if (Shown.Phase <= EBlackjackPhase::Bets && Place.Idle > Rules().IdleSeconds)
			{
				SendIdlerAway(Place.Who);
			}
		}
	}
	return bAnybody;
}

void ABlackjackTable::ServerFreePlaces(bool bAll, const TCHAR* Why)
{
	if (Shown.Phase > EBlackjackPhase::Bets)
	{
		return;
	}
	bool bChanged = false, bStake = false;
	for (FBlackjackPlace& Place : Shown.Places)
	{
		if ((bAll || !IsAt(Place.Who)) && (Place.Who || Place.Bet > 0))
		{
			GiveBack(GetWorld(), TEXT("blackjack"), Place.Payee, Place.Bet, Why);
			ACH_Prisoner* Stays = bAll && IsAt(Place.Who) ? Place.Who.Get() : nullptr;
			Place = FBlackjackPlace();
			Place.Who = Stays;
			bChanged = true;
		}
		bStake |= Place.Bet > 0;
	}
	if (bChanged)
	{
		Shown.Phase = bStake ? EBlackjackPhase::Bets : EBlackjackPhase::Open;
		Publish();
	}
}

void ABlackjackTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	ServerFreePlaces(false);
	WakeUp();
}

void ABlackjackTable::ServerStakesChanged(bool bFirst)
{
	bool bAll = true, bAny = false;
	for (const FBlackjackPlace& Place : Shown.Places)
	{
		bAll &= !Place.Who || Place.Bet > 0;
		bAny |= Place.Bet > 0;
	}
	const double Now = ServerNow();
	if (bFirst)
	{
		LatestDeal = Now + Rules().BlackjackMaxWaitSeconds;
	}
	Shown.Phase = bAny ? EBlackjackPhase::Bets : EBlackjackPhase::Open;
	Shown.PhaseEnd = FMath::Min(LatestDeal, bAll ? Now + 3.0 : bFirst ? Now + Rules().BlackjackBetSeconds : FMath::Max(Shown.PhaseEnd, Now + 3.0));
	Publish();
}

void ABlackjackTable::ServerSetClock(int32 TurnBefore)
{
	// Another card in the same turn gives only a little more time: seven others are waiting
	const bool bSameTurn = TurnBefore != INDEX_NONE && Game.GetStage() == FRYBlackjack::EStage::Players && Game.GetTurn() == TurnBefore;
	Shown.PhaseEnd = bSameTurn ? FMath::Max(Shown.PhaseEnd, NextStep + 0.5 * TurnSeconds()) : NextStep + TurnSeconds();
}

void ABlackjackTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const int32 Mine = PlaceOf(Prisoner);
	const FCasinoRulesRow& Law = Rules();
	const double Now = ServerNow();
	if (Mine == INDEX_NONE)
	{
		return;
	}
	FBlackjackPlace& Place = Shown.Places[Mine];
	Place.Idle = 0.f;
	if (Shown.Phase <= EBlackjackPhase::Bets)
	{
		if (Choice < 0 || Choice > Law.BlackjackChips.Num())
		{
			return;
		}
		if (Choice == Law.BlackjackChips.Num())
		{
			if (Place.Bet > 0)
			{
				PayPlayer(GetWorld(), Place.Payee, Place.Bet);
				Place.Bet = 0;
				ServerStakesChanged(false);
			}
			return;
		}
		if (!IsOpen())
		{
			Tell(PC, TEXT("Gemi kalkıyor, masa kapandı."));
			return;
		}
		if (SecondsToCastOff() < RoundSeconds(NumStakes() + (Place.Bet > 0 ? 0 : 1)))
		{
			Tell(PC, TEXT("Krupiye: gemi kalkmadan yeni el yetişmez."));
			return;
		}
		const int32 Value = Law.BlackjackChips[Choice];
		if (Law.BlackjackMaxStake > 0 && Place.Bet + Value > Law.BlackjackMaxStake)
		{
			Tell(PC, FString::Printf(TEXT("Krupiye: en çok $%d."), Law.BlackjackMaxStake));
		}
		else if (!TakeCoins(Prisoner, Value))
		{
			Tell(PC, TEXT("Paran yetmiyor."));
		}
		else
		{
			Place.Bet += Value;
			Place.Payee = FCasinoPayee(Prisoner);
			ServerStakesChanged(Shown.Phase == EBlackjackPhase::Open);
		}
		return;
	}
	// A move: only in his turn, and not before the last card lies there
	if (Shown.Phase != EBlackjackPhase::Play || Game.GetStage() != FRYBlackjack::EStage::Players || Game.GetTurn() != Mine || Now < NextStep)
	{
		return;
	}
	bool bDone = false;
	if (Choice == HitChoice)
	{
		bDone = Game.Hit(Mine);
	}
	else if (Choice == StandChoice)
	{
		bDone = Game.Stand(Mine);
	}
	else if (Choice == DoubleChoice && Game.CanDouble(Mine))
	{
		if (!TakeCoins(Prisoner, Game.GetBet(Mine)))
		{
			Tell(PC, TEXT("Katlamaya paran yetmiyor."));
			return;
		}
		bDone = Game.Double(Mine);
	}
	if (bDone)
	{
		NextStep = Now + RYBlackjack::MoveGap;
		ServerSetClock(Mine);
		Publish();
	}
}

void ABlackjackTable::ServerStart()
{
	if (SecondsToCastOff() < RoundSeconds(NumStakes()))
	{
		ServerFreePlaces(true, TEXT("Gemi kalkmadan bu el yetişmez,"));
		return;
	}
	int32 Bets[NumPlaces];
	for (int32 i = 0; i < NumPlaces; ++i)
	{
		Bets[i] = Shown.Places[i].Bet;
	}
	if (!Game.Start(Bets, [] { return GetTypeHash(FGuid::NewGuid()); }))
	{
		Shown.Phase = EBlackjackPhase::Open;
		Publish();
		return;
	}
	++Shown.Round;
	Shown.Phase = EBlackjackPhase::Play;
	Shown.PhaseEnd = 0.0;
	Shown.bShuffled = Game.WasShuffled();
	NextStep = ServerNow() + (Shown.bShuffled ? 0.9 : 0.2);
	Publish();
}

void ABlackjackTable::ServerCutShort()
{
	using EStage = FRYBlackjack::EStage;
	if (Shown.Phase <= EBlackjackPhase::Bets)
	{
		ServerFreePlaces(true, TEXT("Masa kapandı,"));
		return;
	}
	if (Shown.Phase != EBlackjackPhase::Play)
	{
		return; // everybody has his money
	}
	// Whoever could still have played on gets his stake back; for the others the croupier plays the round to its end at once
	uint32 CutHands = 0;
	for (int32 i = 0; i < NumPlaces; ++i)
	{
		const bool bOpen = Game.GetStage() == EStage::Dealing || (Game.GetStage() == EStage::Players && Game.GetState(i) == ERYBlackjackHand::Playing);
		CutHands |= bOpen && Game.GetBet(i) > 0 ? 1u << i : 0u;
	}
	for (int32 Guard = 0; Guard < 200 && Game.GetStage() != EStage::Done; ++Guard)
	{
		if (Game.GetStage() == EStage::Players)
		{
			Game.Stand(Game.GetTurn());
		}
		else
		{
			Game.Step();
		}
	}
	ServerSettle(CutHands);
}

void ABlackjackTable::ServerSettle(uint32 CutHands)
{
	Shown.Phase = EBlackjackPhase::Result;
	Shown.PhaseEnd = ServerNow() + RYBlackjack::ResultTime;
	for (int32 i = 0; i < NumPlaces; ++i)
	{
		FBlackjackPlace& Place = Shown.Places[i];
		const int32 Bet = Game.GetBet(i);
		if (Bet > 0 && (CutHands & (1u << i)) != 0)
		{
			Place.Back = Bet;
			GiveBack(GetWorld(), TEXT("blackjack"), Place.Payee, Bet, TEXT("Oyun yarıda kaldı,"));
		}
		else if (Bet > 0)
		{
			Place.Back = Game.GetReturn(i);
			EndRound(GetWorld(), TEXT("blackjack"), Place.Payee, Bet, Place.Back);
			if (!IsAt(Place.Who)) // the others read it on the panel
			{
				TellPrisoner(Place.Payee.Body(), Place.Back > 0 ? FString::Printf(TEXT("Blackjack: Toplam $%d kazandın."), Place.Back) : FString::Printf(TEXT("Blackjack: -$%d"), Bet));
			}
		}
	}
	Publish();
}

void ABlackjackTable::Publish()
{
	const bool bGame = Shown.Phase >= EBlackjackPhase::Play;
	Shown.Turn = static_cast<int8>(bGame && Game.GetStage() == FRYBlackjack::EStage::Players ? Game.GetTurn() : -1);
	Shown.House = bGame ? Game.GetHouse() : TArray<uint8>();
	if (Shown.House.Num() > 1 && Game.IsHoleClosed())
	{
		Shown.House[1] = RYPisti::Closed;
	}
	for (int32 i = 0; bGame && i < NumPlaces; ++i)
	{
		FBlackjackPlace& Place = Shown.Places[i];
		Place.Cards = Game.GetCards(i);
		Place.State = static_cast<uint8>(Game.GetState(i));
		Place.Bet = Game.GetBet(i);
	}
	OnRep_Shown();
	ForceNetUpdate();
	WakeUp();
}

void ABlackjackTable::ServerTick()
{
	using EStage = FRYBlackjack::EStage;
	const double Now = ServerNow();
	switch (Shown.Phase)
	{
	case EBlackjackPhase::Bets:
		if (!IsOpen())
		{
			ServerFreePlaces(true, TEXT("Gemi kalkıyor,"));
		}
		else if (Now >= Shown.PhaseEnd)
		{
			ServerStart();
		}
		break;
	case EBlackjackPhase::Play:
	{
		if (!IsOpen() && Game.GetStage() < EStage::House)
		{
			ServerCutShort(); // the ship leaves: nobody can decide any more
			break;
		}
		if (Now < NextStep)
		{
			break;
		}
		if (Game.GetStage() == EStage::Players)
		{
			const int32 Turn = Game.GetTurn();
			if (Now >= Shown.PhaseEnd || !IsAt(Shown.Places[Turn].Who))
			{
				Game.Stand(Turn);
				NextStep = Now + RYBlackjack::MoveGap;
				ServerSetClock(Turn);
				Publish();
			}
			break;
		}
		if (Game.Step())
		{
			NextStep = Now + (Game.GetStage() == EStage::House ? RYBlackjack::HouseGap : FMath::Min(RYBlackjack::DealGap, RYBlackjack::DealRound / (NumStakes() + 1)));
			ServerSetClock(INDEX_NONE);
			Publish();
		}
		else if (Game.GetStage() == EStage::Done)
		{
			ServerSettle();
		}
		break;
	}
	case EBlackjackPhase::Result:
		if (Now >= Shown.PhaseEnd)
		{
			Shown.Phase = EBlackjackPhase::Open;
			for (FBlackjackPlace& Place : Shown.Places)
			{
				ACH_Prisoner* Who = IsAt(Place.Who) ? Place.Who.Get() : nullptr;
				const float Idle = Place.Bet > 0 ? 0.f : FMath::Clamp(Place.Idle, 0.f, FMath::Max(0.f, Rules().IdleSeconds - 20.f)); // the round took his time
				Place = FBlackjackPlace();
				Place.Who = Who;
				Place.Idle = Idle;
			}
			Publish();
		}
		break;
	default:
		break;
	}
}

// ------------------------------------------------------------------------------------------------------- every machine

FVector ABlackjackTable::StakePlace(int32 Place)
{
	const float A = RYBlackjack::PlaceAngle(Place);
	return FVector(26.f + 87.f * FMath::Cos(A), 154.f * FMath::Sin(A), RYBlackjack::Felt + 0.1f);
}

FTransform ABlackjackTable::PlaceFrame(int32 Place)
{
	// The place as its player sees it: x away from him, y to his right
	if (Place == HousePlace)
	{
		return FTransform(FRotator(0.f, 180.f, 0.f), FVector(49.f, 0.f, RYBlackjack::Felt));
	}
	const float A = RYBlackjack::PlaceAngle(Place);
	const FVector Out(FMath::Cos(A), FMath::Sin(A), 0.f);
	return FTransform((-Out).Rotation(), FVector(32.f + 57.f * FMath::Cos(A), 130.f * FMath::Sin(A), RYBlackjack::Felt));
}

FVector ABlackjackTable::GetStakeSpot(int32 Place) const
{
	return GetActorTransform().TransformPosition(StakePlace(FMath::Clamp(Place, 0, NumPlaces - 1)));
}

FTransform ABlackjackTable::HomeOf(int32 Place, int32 Index, int32 Num, bool bClosed) const
{
	// The next card lies on the last one, a little to the right: every corner with its number stays free
	const float Step = Place == HousePlace ? FMath::Min(13.8f, 54.f / FMath::Max(1, Num)) : FMath::Min(4.6f, 23.f / FMath::Max(1, Num));
	const FVector At(0.f, (Index - 0.5f * (Num - 1)) * Step, 0.05f + Index * 0.07f + (bClosed ? RYBlackjack::CardThick * RYBlackjack::CardScale : 0.f));
	return FTransform(bClosed ? FQuat(FVector::ForwardVector, UE_PI) : FQuat::Identity, At, FVector(RYBlackjack::CardScale)) * PlaceFrame(Place);
}

void ABlackjackTable::OnRep_Shown()
{
	if (!HasActorBegunPlay() || Shown.Places.Num() != NumPlaces)
	{
		return;
	}
	int32 Stakes = 0;
	for (const FBlackjackPlace& Place : Shown.Places)
	{
		Stakes += Place.Bet;
	}
	if (Shown.Phase <= EBlackjackPhase::Play && Stakes != SeenStakes && Stakes > 0)
	{
		ChipSound(FVector(80.f, 0.f, RYBlackjack::Felt));
	}
	SeenStakes = Stakes;
	if (Shown.Phase != SeenPhase)
	{
		SeenPhase = Shown.Phase;
		SoundStep = 0;
		if (Shown.Phase == EBlackjackPhase::Play && Shown.bShuffled)
		{
			PlayAt(ShuffleSound, ERYProcSfx::Rustle, RYBlackjack::ShoePlace, 0.7f, 1.15f);
		}
	}
	SyncCards();
	WakeUp();
}

void ABlackjackTable::SyncCards()
{
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bNewRound = Shown.Round != SeenRound;
	SeenRound = Shown.Round;
	int32 New = 0;
	for (int32 p = 0; p <= NumPlaces; ++p)
	{
		const TArray<uint8>& Should = p == HousePlace ? Shown.House : Shown.Places[p].Cards;
		TArray<FLyingCard>& Has = Lying[p];
		if (bNewRound || Should.Num() < Has.Num())
		{
			for (FLyingCard& Card : Has)
			{
				Card.From = Card.Now;
				Card.Start = Now;
				Card.Seconds = 0.4f;
				Card.Arc = 5.f;
				Leaving.Add(Card);
			}
			Has.Reset();
		}
		for (int32 i = 0; i < Should.Num(); ++i)
		{
			if (!Has.IsValidIndex(i))
			{
				FLyingCard& Card = Has.AddDefaulted_GetRef();
				Card.Id = Should[i];
				Card.From = Card.Now = FTransform(FQuat(FVector::ForwardVector, UE_PI), RYBlackjack::ShoePlace);
				Card.Start = Now + 0.12 * New++;
				Card.Seconds = RYBlackjack::CardSeconds;
				Card.Arc = 5.f;
			}
			else if (Has[i].Id != Should[i]) // the croupier turns his closed card
			{
				Has[i].Id = Should[i];
				Has[i].From = Has[i].Now;
				Has[i].Start = Now;
				Has[i].Seconds = 0.38f;
				Has[i].Arc = 8.f;
				Has[i].bHeard = true;
				PlayAt(TurnSound, ERYProcSfx::Rustle, PlaceFrame(HousePlace).GetLocation(), 0.8f);
			}
		}
	}
}

bool ABlackjackTable::DrawCards()
{
	if (CardMesh->GetInstanceCount() != MaxCards)
	{
		return false;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	TArray<FTransform> At;
	At.Reserve(MaxCards);
	bool bMoving = false;
	const auto Put = [&](FLyingCard& Card, const FTransform& Home, float Glow)
	{
		const float Way = Card.Seconds > 0.f ? static_cast<float>((Now - Card.Start) / Card.Seconds) : 1.f;
		Card.Now = Home;
		if (Way < 1.f)
		{
			bMoving = true;
			const float Eased = 1.f - FMath::Square(1.f - FMath::Max(0.f, Way));
			Card.Now.SetLocation(FMath::Lerp(Card.From.GetLocation(), Home.GetLocation(), Eased) + FVector(0.f, 0.f, FMath::Sin(Eased * UE_PI) * Card.Arc));
			Card.Now.SetRotation(FQuat::Slerp(Card.From.GetRotation(), Home.GetRotation(), Eased));
			if (Way >= 0.f && !Card.bHeard)
			{
				Card.bHeard = true;
				PlayAt(DealSounds.Num() > 0 ? DealSounds[FMath::RandRange(0, DealSounds.Num() - 1)].Get() : nullptr, ERYProcSfx::Rustle, Card.From.GetLocation(), 0.7f, FMath::FRandRange(0.95f, 1.05f));
			}
		}
		if (At.Num() < MaxCards && Way >= 0.f)
		{
			CardMesh->SetCustomDataValue(At.Num(), 0, static_cast<float>(FMath::Min(Card.Id, RYPisti::NumCards)), false);
			CardMesh->SetCustomDataValue(At.Num(), 1, Glow, false);
			At.Add(Card.Now);
		}
	};
	for (int32 p = 0; p <= NumPlaces; ++p)
	{
		const float Glow = p == Shown.Turn ? 0.7f + 0.3f * FMath::Sin(Now * 4.0) : 0.f;
		for (int32 i = 0; i < Lying[p].Num(); ++i)
		{
			Put(Lying[p][i], HomeOf(p, i, Lying[p].Num(), Lying[p][i].Id == RYPisti::Closed), Glow);
		}
	}
	Leaving.RemoveAll([Now](const FLyingCard& Card) { return Now > Card.Start + Card.Seconds; });
	for (FLyingCard& Card : Leaving)
	{
		Card.bHeard = true;
		Put(Card, FTransform(FQuat(FVector::ForwardVector, UE_PI), RYBlackjack::DiscardPlace, FVector(RYBlackjack::CardScale)), 0.f);
	}
	while (At.Num() < MaxCards)
	{
		At.Emplace(FQuat::Identity, FVector(0.f, 0.f, 50.f), FVector(0.001f));
	}
	CardMesh->BatchUpdateInstancesTransforms(0, At, false, true, true);
	return bMoving;
}

void ABlackjackTable::DrawChips(double Now)
{
	const bool bResult = Shown.Phase == EBlackjackPhase::Result;
	const double Age = bResult ? Now - (Shown.PhaseEnd - RYBlackjack::ResultTime) : 0.0;
	const bool bPaysNow = bResult && SoundStep == 0 && Age > RYBlackjack::PayStart;
	bool bWon = false;
	for (int32 i = 0; i < NumPlaces; ++i)
	{
		const FBlackjackPlace& Place = Shown.Places[i];
		if (Place.Bet <= 0)
		{
			continue;
		}
		const FVector At = StakePlace(i);
		if (!bResult)
		{
			AddStack(At, Place.Bet);
			continue;
		}
		const FTransform Frame = PlaceFrame(i);
		const FVector Right = Frame.GetUnitAxis(EAxis::Y);
		const FVector Home = At - Frame.GetUnitAxis(EAxis::X) * 11.f;
		if (Place.Back <= 0)
		{
			if (Age < RYBlackjack::PayEnd)
			{
				AddStack(FMath::Lerp(At, RYBlackjack::BankPlace, RYBlackjack::Ease(Age, RYBlackjack::PayStart, RYBlackjack::PayEnd)), Place.Bet);
			}
			continue;
		}
		bWon |= Place.Back > Place.Bet;
		if (bPaysNow && Place.Back > Place.Bet)
		{
			WinBurst(At + FVector(0.f, 0.f, 2.f), static_cast<ERYBlackjackHand>(Place.State) == ERYBlackjackHand::Blackjack ? 16 : 8);
		}
		const float Way = RYBlackjack::Ease(Age, RYBlackjack::HomeStart, RYBlackjack::HomeEnd);
		if (Way < 1.f)
		{
			AddStack(FMath::Lerp(At, Home, Way), Place.Bet);
			if (Place.Back > Place.Bet && Age > RYBlackjack::PayStart)
			{
				AddStack(FMath::Lerp(FMath::Lerp(RYBlackjack::BankPlace, At + Right * 4.4f, RYBlackjack::Ease(Age, RYBlackjack::PayStart, RYBlackjack::PayEnd)), Home + Right * 4.4f, Way), Place.Back - Place.Bet);
			}
		}
	}
	if (bPaysNow || (bResult && SoundStep == 1 && Age > RYBlackjack::HomeStart))
	{
		if (SoundStep == 0 || bWon)
		{
			PlayAt(SweepSound, ERYProcSfx::Rustle, RYBlackjack::BankPlace, 0.7f, 1.f + 0.1f * SoundStep);
		}
		const int32 Mine = PlaceOf(LocalPlayer.Get());
		if (SoundStep == 0 && Mine != INDEX_NONE && Shown.Places[Mine].Back > Shown.Places[Mine].Bet)
		{
			PlayAt(WinSound, ERYProcSfx::Ratchet, StakePlace(Mine), 0.6f);
		}
		++SoundStep;
	}
	ShowChips();
}

bool ABlackjackTable::TickGame(float DeltaSeconds)
{
	if (HasAuthority())
	{
		ServerTick();
	}
	bool bMoving = false;
	if (GetNetMode() != NM_DedicatedServer && Shown.Places.Num() == NumPlaces)
	{
		bMoving = DrawCards();
		DrawChips(ServerNow());
	}
	return bMoving || Leaving.Num() > 0 || Shown.Phase != EBlackjackPhase::Open || LocalPlayer.IsValid();
}

// ---------------------------------------------------------------------------------------------------- the local player

void ABlackjackTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	const int32 Mine = PlaceOf(Prisoner);
	bOnStake = Mine != INDEX_NONE && Aim.DistanceToRay(GetStakeSpot(Mine) + FVector(0.f, 0.f, 1.f)) < 6.f;
}

void ABlackjackTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	const int32 Mine = PlaceOf(Prisoner);
	const int32 NumChips = Rules().BlackjackChips.Num();
	const double Now = GetWorld()->GetTimeSeconds();
	if (Mine == INDEX_NONE || (Action != ERYTactileAction::Press && Action != ERYTactileAction::AltPress))
	{
		return;
	}
	URYTactileComponent* Tactile = Prisoner->GetTactileComponent();
	URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands();
	if (Shown.Phase <= EBlackjackPhase::Bets)
	{
		if (Action == ERYTactileAction::AltPress)
		{
			ChipChoice = (ChipChoice + 1) % (NumChips + 1);
			ChipSound(StakePlace(Mine), 0.5f);
		}
		else if (Now - SentTime > 0.15)
		{
			SentTime = Now;
			Tactile->LocalSendChoice(this, FMath::Clamp(ChipChoice, 0, NumChips));
			if (Hands)
			{
				Hands->PlayGesture(ERYHandGesture::Give, GetStakeSpot(Mine));
			}
		}
		return;
	}
	if (Shown.Phase != EBlackjackPhase::Play || Shown.Turn != Mine || Now - SentTime < 0.35)
	{
		return;
	}
	SentTime = Now;
	const FBlackjackPlace& Place = Shown.Places[Mine];
	const bool bDouble = bOnStake && Place.Cards.Num() == 2;
	Tactile->LocalSendChoice(this, Action == ERYTactileAction::AltPress ? StandChoice : bDouble ? DoubleChoice : HitChoice);
	if (Hands)
	{
		// a tap on the cloth for a card, the flat hand for "enough", chips for the double
		Hands->PlayGesture(Action == ERYTactileAction::AltPress ? ERYHandGesture::Push : bDouble ? ERYHandGesture::Give : ERYHandGesture::Press,
			bDouble ? GetStakeSpot(Mine) : GetActorTransform().TransformPosition(PlaceFrame(Mine).TransformPosition(FVector(-8.f, 0.f, 1.f))));
	}
}

bool ABlackjackTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const int32 Mine = PlaceOf(Local);
	if (Mine == INDEX_NONE)
	{
		return false;
	}
	const FBlackjackPlace& Place = Shown.Places[Mine];
	const TArray<int32>& Values = Rules().BlackjackChips;
	const double Now = ServerNow();
	const ERYBlackjackHand State = static_cast<ERYBlackjackHand>(Place.State);
	const bool bIn = Place.Cards.Num() > 0;
	const auto AddClock = [&Out, this, Now](float Whole)
	{
		const float Left = FMath::Max(0.f, static_cast<float>(Shown.PhaseEnd - Now));
		FRYTactileHudMeter Clock;
		Clock.Label = INVTEXT("Süre");
		Clock.Value = FMath::Clamp(Left / FMath::Max(1.f, Whole), 0.f, 1.f);
		Clock.ValueText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(Left)));
		Clock.Tone = Left < 4.f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral;
		Out.Meters.Add(Clock);
	};
	Out.Title = INVTEXT("BLACKJACK");
	Out.bPanelAside = true;
	FString Line = Place.Bet > 0 ? FString::Printf(TEXT("Bahsin: $%d"), Place.Bet) : FString(TEXT("Blackjack 3'e 2 öder"));
	if (Shown.House.Num() > 0)
	{
		Line += FString::Printf(TEXT("\nKasa: %s"), *RYBlackjack::ValueText(Shown.House));
		if (bIn)
		{
			Line += FString::Printf(TEXT("   Sen: %s"), *RYBlackjack::ValueText(Place.Cards));
		}
	}
	Out.Subtitle = FText::FromString(Line);

	const bool bBetting = Shown.Phase <= EBlackjackPhase::Bets;
	const bool bMyTurn = Shown.Phase == EBlackjackPhase::Play && Shown.Turn == Mine;
	if (bBetting)
	{
		Out.Status = FText::FromString(!IsOpen() ? TEXT("Gemi kalkıyor, masa kapandı") : Place.Bet > 0 ? TEXT("Kartlar geliyor")
			: SecondsToCastOff() < RoundSeconds(NumStakes() + 1) ? TEXT("Gemi kalkmadan yeni el yetişmez") : TEXT("Bahsini koy"));
		if (Shown.Phase == EBlackjackPhase::Bets)
		{
			AddClock(Rules().BlackjackBetSeconds);
		}
	}
	else if (Shown.Phase == EBlackjackPhase::Play)
	{
		Out.Status = !bIn && Place.Bet == 0 ? INVTEXT("Sonraki eli bekle") : bMyTurn ? INVTEXT("Sıra sende")
			: State == ERYBlackjackHand::Blackjack ? INVTEXT("BLACKJACK!") : State == ERYBlackjackHand::Bust ? INVTEXT("Battın")
			: Shown.Turn >= 0 ? FText::FromString(FString::Printf(TEXT("Sıra: %s"), *NameOf(Shown.Places[Shown.Turn].Who))) : INVTEXT("Krupiye oynuyor");
		Out.StatusTone = bMyTurn || State == ERYBlackjackHand::Blackjack ? ERYTactileHudTone::Good : State == ERYBlackjackHand::Bust ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral;
		if (bMyTurn)
		{
			AddClock(TurnSeconds());
		}
	}
	else if (Place.Bet > 0)
	{
		const int32 Gain = Place.Back - Place.Bet;
		Out.Status = FText::FromString(Gain > 0 ? FString::Printf(TEXT("%s Toplam $%d"), State == ERYBlackjackHand::Blackjack ? TEXT("BLACKJACK!") : TEXT("Kazandın!"), Place.Back)
			: Gain == 0 ? FString(TEXT("Berabere, bahsin geri")) : FString::Printf(TEXT("%s -$%d"), State == ERYBlackjackHand::Bust ? TEXT("Battın") : TEXT("Kasa aldı"), Place.Bet));
		Out.StatusTone = Gain > 0 ? ERYTactileHudTone::Good : Gain < 0 ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral;
	}

	if (bBetting)
	{
		const bool bTake = !Values.IsValidIndex(ChipChoice);
		Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), FText::FromString(bTake ? FString(TEXT("Bahsini geri al")) : FString::Printf(TEXT("%s koy"), *ChipText(Values, ChipChoice))), Place.Bet == 0));
		Out.Controls.Add(FRYTactileHudControl(RYMouse::Right(), FText::FromString(FString::Printf(TEXT("Fiş: %s"), *ChipText(Values, ChipChoice)))));
	}
	else if (bMyTurn)
	{
		// G-153: the same question as in TactileLocalInput: a click on his chips never draws a card, also when he cannot pay the double
		const bool bPair = Place.Cards.Num() == 2, bCanPay = CoinsOf(Local) >= Place.Bet;
		Out.Controls.Add(FRYTactileHudControl(RYMouse::Left(), !bPair || !bOnStake ? INVTEXT("Kart çek") : bCanPay ? FText::FromString(FString::Printf(TEXT("Katla (+$%d)"), Place.Bet))
			: INVTEXT("Katlamaya paran yetmiyor"), !bPair || !bOnStake || bCanPay));
		Out.Controls.Add(FRYTactileHudControl(RYMouse::Right(), INVTEXT("Kal"), true));
		if (bPair && bCanPay && !bOnStake)
		{
			Out.Controls.Add(FRYTactileHudControl(INVTEXT("Fişine bak"), INVTEXT("Katla")));
		}
	}
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}

FString ABlackjackTable::GetTestState() const
{
	const int32 Mine = PlaceOf(LocalPlayer.Get());
	const FBlackjackPlace Mock;
	const FBlackjackPlace& Place = Mine != INDEX_NONE ? Shown.Places[Mine] : Mock;
	return FString::Printf(TEXT("%d %d %d %d %d %d %d %d %d"), static_cast<int32>(Shown.Phase), Shown.Round, Shown.Turn, Mine, RYCasino::HandValue(Place.Cards),
		RYCasino::HandValue(Shown.House), Place.Bet, Place.Back, Shown.House.Contains(RYPisti::Closed) ? 1 : 0);
}
