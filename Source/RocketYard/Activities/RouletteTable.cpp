#include "Activities/RouletteTable.h"

#include "Activities/CasinoRules.h"
#include "Activities/RouletteLayout.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

void ARouletteTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARouletteTable, Shown);
}

FText ARouletteTable::GetInteractPrompt_Implementation() const
{
	return FText::FromString(IsOpen() ? TEXT("[E] Rulet oyna") : TEXT("Rulet (gece açılır)"));
}

// ------------------------------------------------------------------------------------------------------------- server

RYRouletteBets::FLaw ARouletteTable::HouseLaw()
{
	const FCasinoRulesRow& Row = Rules();
	RYRouletteBets::FLaw Law;
	Law.Chips = Row.RouletteChips;
	Law.MaxPerField = Row.RouletteMaxPerField;
	Law.MaxFields = Row.RouletteMaxFields;
	return Law;
}

FRoulettePlayer& ARouletteTable::PlayerOf(ACH_Prisoner* Prisoner)
{
	const FCasinoPayee Payee(Prisoner);
	if (FRoulettePlayer* Known = Shown.Players.FindByPredicate([&Payee](const FRoulettePlayer& P) { return P.Payee.IsSame(Payee); }))
	{
		Known->Who = Prisoner; // he may have a new body
		Known->Payee = Payee;
		return *Known;
	}
	if (Shown.Players.Num() >= NumPaints)
	{
		const int32 Gone = Shown.Players.IndexOfByPredicate([this](const FRoulettePlayer& P) { return P.Piles.Num() == 0 && !IsAt(P.Who); });
		if (Gone != INDEX_NONE)
		{
			Shown.Players.RemoveAt(Gone); // his colour is somebody else's now
		}
	}
	int32 Paint = 0;
	while (Paint < NumPaints - 1 && Shown.Players.ContainsByPredicate([Paint](const FRoulettePlayer& P) { return P.Paint == Paint; }))
	{
		++Paint;
	}
	FRoulettePlayer& New = Shown.Players.AddDefaulted_GetRef();
	New.Who = Prisoner;
	New.Payee = Payee;
	New.Paint = static_cast<uint8>(Paint);
	return New;
}

void ARouletteTable::ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner)
{
	if (Prisoner->GetTactileComponent()->ServerBeginSession(this)) // as many as find room round the table
	{
		FRoulettePlayer& Entry = PlayerOf(Prisoner);
		Entry.bHere = true;
		Entry.bReady = false;
		Publish();
	}
}

void ARouletteTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// His chips stay in the game; nobody waits for him any more
	for (FRoulettePlayer& Player : Shown.Players)
	{
		Player.bHere = IsAt(Player.Who);
		Player.bReady = Player.bReady && Player.bHere;
	}
	Publish();
}

void ARouletteTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	using RYRouletteBets::EAnswer;
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	if (!Prisoner || !IsBetting())
	{
		return;
	}
	if (!IsOpen())
	{
		Tell(PC, TEXT("Gemi kalkıyor, masa kapandı."));
		return;
	}
	FRoulettePlayer& Player = PlayerOf(Prisoner);
	if (Choice == RYRouletteBets::Ready)
	{
		// Without a chip of his own he may say it too: he sits this round out and nobody waits for him
		if (Shown.Phase == ERoulettePhase::Open)
		{
			Tell(PC, TEXT("Önce bir yere fiş koy."));
		}
		else if (!Player.bReady)
		{
			Player.bReady = true;
			Publish();
		}
		return;
	}
	const RYRouletteBets::FLaw Law = HouseLaw();
	RYRouletteBets::FPiles Piles = Player.Piles;
	int32 Cost = 0;
	EAnswer Answer = RYRouletteBets::Apply(Choice, Piles, Law, Player.Before, CoinsOf(Prisoner), Cost);
	if (Answer == EAnswer::Done && Cost > 0 && !TakeCoins(Prisoner, Cost))
	{
		Answer = EAnswer::NoMoney;
	}
	switch (Answer)
	{
	case EAnswer::NoMoney:
		Tell(PC, TEXT("Paran yetmiyor."));
		return;
	case EAnswer::FieldFull:
		Tell(PC, FString::Printf(TEXT("Krupiye: bir yere en çok $%d."), Law.MaxPerField));
		return;
	case EAnswer::TooManyFields:
		Tell(PC, TEXT("Krupiye: bu kadar yer yeter."));
		return;
	case EAnswer::Nothing:
		return;
	default:
		break;
	}
	Player.Piles = MoveTemp(Piles);
	Player.bReady = false;
	if (Cost < 0)
	{
		PayPlayer(GetWorld(), Player.Payee, -Cost);
	}
	const bool bChips = Shown.Players.ContainsByPredicate([](const FRoulettePlayer& P) { return P.Piles.Num() > 0; });
	if (!bChips)
	{
		Shown.Phase = ERoulettePhase::Open;
		ServerSweep();
	}
	else if (Shown.Phase == ERoulettePhase::Open)
	{
		Shown.Phase = ERoulettePhase::Bets;
		Shown.PhaseEnd = ServerNow() + Rules().RouletteBetSeconds;
	}
	Publish();
}

void ARouletteTable::Publish()
{
	OnRep_Shown();
	ForceNetUpdate();
	WakeUp();
}

void ARouletteTable::ServerSweep()
{
	for (FRoulettePlayer& Player : Shown.Players)
	{
		Player.Piles.Reset();
		Player.bReady = false;
	}
}

void ARouletteTable::ServerSpin()
{
	Shown.Number = static_cast<uint8>(FMath::RandRange(0, RYCasino::NumPockets - 1));
	Shown.Phase = ERoulettePhase::Spin;
	Shown.SpinAt = ServerNow() + RYRoulette::PushTime;
	Shown.PhaseEnd = Shown.SpinAt + RYRoulette::BallTime + RYRoulette::SettleTime;
	Shown.Round = FMath::Max<uint8>(1, Shown.Round + 1); // 0 = no ball yet
	const RYRouletteBets::FLaw Law = HouseLaw();
	for (FRoulettePlayer& Player : Shown.Players)
	{
		Player.bReady = false;
		if (Player.Piles.Num() > 0)
		{
			Player.Before = Player.Piles;
			Player.LastStake = RYRouletteBets::Total(Player.Piles, Law);
		}
	}
	Publish();
}

void ARouletteTable::ServerSettle()
{
	const RYRouletteBets::FLaw Law = HouseLaw();
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		const int32 Staked = RYRouletteBets::Total(Player.Piles, Law), Back = RYRouletteBets::Back(Player.Piles, Law, Shown.Number);
		if (Staked <= 0)
		{
			continue;
		}
		EndRound(GetWorld(), TEXT("rulet"), Player.Payee, Staked, Back);
		const ACH_Prisoner* Body = Player.Payee.Body();
		if (!IsAt(Body)) // the others see it
		{
			TellPrisoner(Body, FString::Printf(TEXT("Rulet: %s. %s"), *RYRoulette::NumberText(Shown.Number),
				*(Back > 0 ? FString::Printf(TEXT("Toplam $%d kazandın."), Back) : FString::Printf(TEXT("-$%d"), Staked))));
		}
	}
	Shown.Last.Insert(Shown.Number, 0);
	Shown.Last.SetNum(FMath::Min(Shown.Last.Num(), NumTags));
	Shown.Phase = ERoulettePhase::Result;
	Shown.PhaseEnd = ServerNow() + RYRoulette::ResultTime;
	Publish();
}

void ARouletteTable::ServerClose(const TCHAR* Why)
{
	const RYRouletteBets::FLaw Law = HouseLaw();
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		GiveBack(GetWorld(), TEXT("rulet"), Player.Payee, RYRouletteBets::Total(Player.Piles, Law), Why);
	}
	ServerSweep();
	Shown.Phase = ERoulettePhase::Open;
	Publish();
}

void ARouletteTable::ServerCutShort()
{
	if (Shown.Phase == ERoulettePhase::Bets)
	{
		ServerClose(TEXT("Masa kapandı,"));
	}
	else if (Shown.Phase == ERoulettePhase::Spin)
	{
		const RYRouletteBets::FLaw Law = HouseLaw();
		for (const FRoulettePlayer& Player : Shown.Players)
		{
			CutRound(GetWorld(), TEXT("rulet"), Player.Payee, RYRouletteBets::Total(Player.Piles, Law), RYRouletteBets::Back(Player.Piles, Law, Shown.Number));
		}
		ServerSweep();
		Shown.Phase = ERoulettePhase::Open;
		Publish();
	}
}

void ARouletteTable::ServerTick()
{
	const double Now = ServerNow();
	switch (Shown.Phase)
	{
	case ERoulettePhase::Bets:
	{
		if (!IsOpen())
		{
			ServerClose(TEXT("Gemi kalkıyor,"));
			break;
		}
		// G-168: everybody who stands at the table is ready
		int32 Here = 0, Ready = 0;
		for (const FRoulettePlayer& Player : Shown.Players)
		{
			const bool bHere = IsAt(Player.Who);
			Here += bHere ? 1 : 0;
			Ready += bHere && Player.bReady ? 1 : 0;
		}
		if ((Here > 0 && Ready == Here) || Now >= Shown.PhaseEnd)
		{
			ServerSpin();
		}
		break;
	}
	case ERoulettePhase::Spin:
		if (Now >= Shown.PhaseEnd)
		{
			ServerSettle();
		}
		break;
	case ERoulettePhase::Result:
		if (Now >= Shown.PhaseEnd)
		{
			ServerSweep();
			Shown.Phase = ERoulettePhase::Open;
			Publish();
		}
		break;
	default:
		break;
	}
}

// ---------------------------------------------------------------------------------------------- the wheel, every machine

void ARouletteTable::OnRep_Shown()
{
	if (!HasActorBegunPlay())
	{
		return;
	}
	NoteChips(!IsBetting() || SeenPhase > ERoulettePhase::Bets); // after a round the croupier has cleared the cloth already
	if (Shown.Round != SeenRound)
	{
		SeenRound = Shown.Round;
		BallHits = 0;
		if (ServerNow() < Shown.SpinAt + 1.5)
		{
			PlayAt(RollSound, ERYProcSfx::None, RYRoulette::WheelPlace, 0.9f);
		}
	}
	if (Shown.Phase != SeenPhase)
	{
		SeenPhase = Shown.Phase;
		SoundStep = 0;
	}
	WakeUp();
}

float ARouletteTable::WheelStart(int32 Round)
{
	return 360.f * FMath::Frac(static_cast<float>(Round & 255) * 0.618034f);
}

bool ARouletteTable::BallLies(double Now) const
{
	return Shown.Phase == ERoulettePhase::Result || (Shown.Phase == ERoulettePhase::Spin && Now > Shown.SpinAt + RYRoulette::BallTime + 0.15);
}

void ARouletteTable::PlaceWheel(double Now)
{
	// It turns while the ball runs and comes to rest during the result: where, the next round knows too
	constexpr double Whole = RYRoulette::BallTime + RYRoulette::SettleTime + RYRoulette::ResultTime;
	constexpr double Free = (RYRoulette::BallTime + RYRoulette::SettleTime) / Whole;
	const double Age = Now - Shown.SpinAt;
	const float First = WheelStart(Shown.Round), Next = WheelStart(Shown.Round + 1);
	const float Way = 360.f * RYRoulette::WheelTurns + FMath::Fmod(Next - First + 360.f, 360.f);
	const auto YawAt = [&](double T)
	{
		const double U = FMath::Clamp(T / Whole, 0.0, 1.0);
		const double Speed = 2.0 / (1.0 + Free);
		const double Left = FMath::Max(0.0, U - Free);
		return First + Way * static_cast<float>(Speed * (U - 0.5 * Left * Left / (1.0 - Free)));
	};
	const float Yaw = YawAt(Age);
	Rotor->SetRelativeRotation(FRotator(0.f, Yaw, 0.f));

	const bool bBall = Shown.Round > 0;
	Ball->SetVisibility(bBall);
	if (!bBall)
	{
		return;
	}
	const float Pocket = RYCasino::PocketOf(Shown.Number) * 360.f / RYCasino::NumPockets;
	float Angle = Yaw + Pocket, Radius = RYRoulette::PocketRadius, Height = RYRoulette::PocketHeight;
	if (Age < RYRoulette::BallTime)
	{
		const float U = FMath::Clamp(static_cast<float>(Age / RYRoulette::BallTime), 0.f, 1.f);
		Angle = YawAt(RYRoulette::BallTime) + Pocket + 360.f * 8.f * FMath::Pow(1.f - U, 1.8f); // against the wheel
		if (U < 0.74f)
		{
			Radius = RYRoulette::TrackRadius;
			Height = RYRoulette::TrackHeight;
		}
		else if (U < 0.87f)
		{
			const float V = (U - 0.74f) / 0.13f; // it loses its hold and comes down the slope
			Radius = FMath::Lerp(RYRoulette::TrackRadius, 24.5f, V * V);
			Height = FMath::Lerp(RYRoulette::TrackHeight, 4.2f, V * V) + 1.6f * FMath::Abs(FMath::Sin(V * 6.5f)) * V;
		}
		else
		{
			const float V = (U - 0.87f) / 0.13f; // and hops over the pockets until one keeps it
			Radius = FMath::Lerp(24.5f, RYRoulette::PocketRadius, FMath::Min(1.f, V * 1.2f));
			Height = FMath::Lerp(4.2f, RYRoulette::PocketHeight, V) + 5.f * (1.f - V) * FMath::Abs(FMath::Cos(V * 3.f * UE_PI));
		}
		const int32 Hits = U < 0.80f ? 0 : U < 0.87f ? 1 : 2 + FMath::FloorToInt32((U - 0.87f) / 0.13f * 3.f + 0.5f);
		if (Hits > BallHits)
		{
			BallHits = Hits;
			PlayAt(DropSound, ERYProcSfx::Click, RYRoulette::WheelPlace, 1.f - 0.13f * Hits, FMath::FRandRange(0.94f, 1.08f));
		}
	}
	const float Rad = FMath::DegreesToRadians(Angle);
	Ball->SetRelativeLocation(RYRoulette::WheelPlace + FVector(FMath::Cos(Rad) * Radius, FMath::Sin(Rad) * Radius, Height));
}

bool ARouletteTable::TickGame(float DeltaSeconds)
{
	if (HasAuthority())
	{
		ServerTick();
	}
	bool bMoving = false;
	if (GetNetMode() != NM_DedicatedServer)
	{
		const double Now = ServerNow();
		PlaceWheel(Now);
		bMoving = DrawTable(Now);
		DrawBoard(Now);
	}
	return bMoving || Shown.Phase != ERoulettePhase::Open || LocalPlayer.IsValid();
}

FVector ARouletteTable::GetFieldSpot(int32 Field) const
{
	return GetActorTransform().TransformPosition(FVector(RYCasino::FieldMiddle(Field), RYRoulette::Felt));
}

void ARouletteTable::SetLastNumbersForTest(const TArray<uint8>& Numbers)
{
#if !UE_BUILD_SHIPPING
	if (HasAuthority())
	{
		Shown.Last = Numbers;
		Shown.Last.SetNum(FMath::Min(Shown.Last.Num(), NumTags));
		Publish();
	}
#endif
}

FString ARouletteTable::GetTestState() const
{
	const RYRouletteBets::FLaw Law = HouseLaw();
	int32 Piles = 0, Total = 0;
	for (const FRoulettePlayer& Player : Shown.Players)
	{
		Piles += Player.Piles.Num();
		Total += RYRouletteBets::Total(Player.Piles, Law);
	}
	return FString::Printf(TEXT("%d %d %d %d %d %d"), static_cast<int32>(Shown.Phase), Shown.Round, Shown.Number, Piles, Total, Pointed);
}
