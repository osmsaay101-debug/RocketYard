#include "Activities/RouletteTable.h"

#include "Activities/CasinoRules.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYFirstPersonHands.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

namespace RYRoulette
{
	// In the croupier's space (SM_Boat_Casino_Games is built with the same numbers)
	constexpr float Felt = 92.f;
	const FVector WheelPlace(72.f, 0.f, Felt);
	constexpr float WheelRadius = 40.f;
	constexpr float TrackRadius = 34.f, TrackHeight = 7.03f;
	constexpr float PocketRadius = 19.2f, PocketHeight = 2.3f;
	const FVector BankPlace(98.f, -46.f, Felt + 0.1f);

	constexpr double BallTime = 6.0;           // from the croupier's push until it lies still
	constexpr double SettleTime = 0.7;         // and a look at it
	constexpr double ResultTime = 4.2;
	constexpr double SweepStart = 0.5, SweepEnd = 1.0, PayStart = 1.2, PayEnd = 1.6, HomeStart = 2.7, HomeEnd = 3.3;
	constexpr float WheelTurns = 2.f;

	float Ease(double T, double From, double To)
	{
		return FMath::SmoothStep(0.f, 1.f, static_cast<float>((T - From) / (To - From)));
	}

	FString NumberText(int32 Number)
	{
		return FString::Printf(TEXT("%d %s"), Number, Number == 0 ? TEXT("yeşil") : RYCasino::IsRed(Number) ? TEXT("kırmızı") : TEXT("siyah"));
	}
}

ARouletteTable::ARouletteTable()
{
	PlayRange = 450.f;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(166.f, 0.f, 56.f), FVector(143.f, 68.f, 54.f));
	Rotor = AddPart(TEXT("Rotor"), TEXT("SM_Casino_RouletteRotor"), RYRoulette::WheelPlace);
	Ball = AddPart(TEXT("Ball"), TEXT("SM_Casino_Ball"), RYRoulette::WheelPlace);
	Ball->SetCullDistance(1200.f);
	Ball->SetVisibility(false);
	Dolly = AddPart(TEXT("Dolly"), TEXT("SM_Casino_Dolly"), RYRoulette::WheelPlace);
	Dolly->SetCullDistance(1200.f);
	Dolly->SetVisibility(false);
	RollSound = CasinoSound(TEXT("SFX_Casino_BallRoll"));
	DropSound = CasinoSound(TEXT("SFX_Casino_BallDrop"));
}

void ARouletteTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARouletteTable, Shown);
}

void ARouletteTable::BeginPlay()
{
	Super::BeginPlay();
	SeenRound = Shown.Round;
	SeenPhase = Shown.Phase;
	WakeUp();
}

FText ARouletteTable::GetInteractPrompt_Implementation() const
{
	return FText::FromString(IsOpen() ? TEXT("[E] Rulet oyna") : TEXT("Rulet (gece açılır)"));
}

// ------------------------------------------------------------------------------------------------------------- server

void ARouletteTable::ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner)
{
	Prisoner->GetTactileComponent()->ServerBeginSession(this); // as many as find room round the table
}

int32 ARouletteTable::StakeOf(const ACH_Prisoner* Prisoner, int32 Field) const
{
	const FRouletteBet* Bet = Shown.Bets.FindByPredicate([&](const FRouletteBet& B) { return B.Who == Prisoner && B.Field == Field; });
	return Bet ? Bet->Amount : 0;
}

void ARouletteTable::TactileServerChoice(APC_PrisonerController* PC, int32 Choice)
{
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	const FCasinoRulesRow& Law = Rules();
	if (!Prisoner || Shown.Phase > ERoulettePhase::Bets)
	{
		return;
	}
	if (!IsOpen())
	{
		Tell(PC, TEXT("Gemi kalkıyor, masa kapandı."));
		return;
	}
	if (Choice == ReadyChoice)
	{
		if (Shown.Bets.ContainsByPredicate([Prisoner](const FRouletteBet& B) { return B.Who == Prisoner; }))
		{
			Ready.AddUnique(Prisoner);
		}
		return;
	}
	const int32 Field = Choice % 100, Chip = Choice / 100;
	if (Choice < 0 || Field >= RYCasino::NumFields || Chip > Law.RouletteChips.Num())
	{
		return;
	}
	const int32 Index = Shown.Bets.IndexOfByPredicate([&](const FRouletteBet& B) { return B.Who == Prisoner && B.Field == Field; });
	if (Chip == Law.RouletteChips.Num())
	{
		if (Index != INDEX_NONE)
		{
			PayPlayer(GetWorld(), Shown.Bets[Index].Payee, Shown.Bets[Index].Amount);
			Shown.Bets.RemoveAt(Index);
			Ready.Remove(Prisoner);
			if (Shown.Bets.Num() == 0)
			{
				Shown.Phase = ERoulettePhase::Open;
			}
			Publish();
		}
		return;
	}
	const int32 Value = Law.RouletteChips[Chip];
	int32 Fields = 0;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		Fields += Bet.Who == Prisoner ? 1 : 0;
	}
	if (StakeOf(Prisoner, Field) + Value > Law.RouletteMaxPerField || (Index == INDEX_NONE && Fields >= MaxFieldsEach))
	{
		Tell(PC, Index == INDEX_NONE ? FString(TEXT("Krupiye: bu kadar yer yeter.")) : FString::Printf(TEXT("Krupiye: bir yere en çok $%d."), Law.RouletteMaxPerField));
		return;
	}
	if (!TakeCoins(Prisoner, Value))
	{
		Tell(PC, TEXT("Paran yetmiyor."));
		return;
	}
	if (Index == INDEX_NONE)
	{
		FRouletteBet& Bet = Shown.Bets.AddDefaulted_GetRef();
		Bet.Who = Prisoner;
		Bet.Field = static_cast<uint8>(Field);
		Bet.Amount = Value;
		Bet.Payee = FCasinoPayee(Prisoner);
	}
	else
	{
		Shown.Bets[Index].Amount += Value;
	}
	Ready.Remove(Prisoner);
	if (Shown.Phase == ERoulettePhase::Open)
	{
		Shown.Phase = ERoulettePhase::Bets;
		Shown.PhaseEnd = ServerNow() + Law.RouletteBetSeconds;
	}
	Publish();
}

void ARouletteTable::Publish()
{
	OnRep_Shown();
	ForceNetUpdate();
	WakeUp();
}

void ARouletteTable::ServerSpin()
{
	Shown.Number = static_cast<uint8>(FMath::RandRange(0, RYCasino::NumPockets - 1));
	Shown.Phase = ERoulettePhase::Spin;
	Shown.SpinAt = ServerNow() + 0.2;
	Shown.PhaseEnd = Shown.SpinAt + RYRoulette::BallTime + RYRoulette::SettleTime;
	++Shown.Round;
	Ready.Reset();
	Publish();
}

TArray<ARouletteTable::FAccount> ARouletteTable::Accounts() const
{
	TArray<FAccount> All;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		FAccount* His = All.FindByPredicate([&Bet](const FAccount& A) { return A.Payee.IsSame(Bet.Payee); });
		if (!His)
		{
			His = &All.AddDefaulted_GetRef();
			His->Payee = Bet.Payee;
		}
		His->Staked += Bet.Amount;
		His->Back += Bet.Amount * RYCasino::FieldPays(Bet.Field, Shown.Number);
	}
	return All;
}

void ARouletteTable::ServerSettle()
{
	for (const FAccount& His : Accounts())
	{
		EndRound(GetWorld(), TEXT("rulet"), His.Payee, His.Staked, His.Back);
		const ACH_Prisoner* Body = His.Payee.Body();
		if (!IsAt(Body)) // the others read it on the panel
		{
			TellPrisoner(Body, FString::Printf(TEXT("Rulet: %s. %s"), *RYRoulette::NumberText(Shown.Number),
				*(His.Back > 0 ? FString::Printf(TEXT("$%d aldın."), His.Back) : FString::Printf(TEXT("-$%d"), His.Staked))));
		}
	}
	Shown.Phase = ERoulettePhase::Result;
	Shown.PhaseEnd = ServerNow() + RYRoulette::ResultTime;
	Publish();
}

void ARouletteTable::ServerClose(const TCHAR* Why)
{
	for (const FAccount& His : Accounts())
	{
		GiveBack(GetWorld(), TEXT("rulet"), His.Payee, His.Staked, Why);
	}
	Shown.Bets.Reset();
	Shown.Phase = ERoulettePhase::Open;
	Ready.Reset();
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
		for (const FAccount& His : Accounts())
		{
			CutRound(GetWorld(), TEXT("rulet"), His.Payee, His.Staked, His.Back);
		}
		Shown.Bets.Reset();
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
		// Everybody who has a chip down and still stands here is ready
		bool bAll = Ready.Num() > 0;
		for (const FRouletteBet& Bet : Shown.Bets)
		{
			bAll &= !IsAt(Bet.Who) || Ready.Contains(Bet.Who);
		}
		if (bAll || Now >= Shown.PhaseEnd)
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
			Shown.Bets.Reset();
			Shown.Phase = ERoulettePhase::Open;
			Publish();
		}
		break;
	default:
		break;
	}
}

// ------------------------------------------------------------------------------------------------------- every machine

void ARouletteTable::OnRep_Shown()
{
	if (!HasActorBegunPlay())
	{
		return;
	}
	int32 Total = 0;
	FVector Last = RYRoulette::BankPlace;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		Total += Bet.Amount;
		Last = FVector(RYCasino::FieldMiddle(Bet.Field), RYRoulette::Felt);
	}
	if (Shown.Phase <= ERoulettePhase::Bets && Total != SeenTotal && Total > 0)
	{
		ChipSound(Last);
	}
	SeenTotal = Total;
	if (Shown.Round != SeenRound)
	{
		SeenRound = Shown.Round;
		BallHits = 0;
		bSaidReady = false;
		if (ServerNow() < Shown.SpinAt + 1.5)
		{
			PlayAt(RollSound, ERYProcSfx::None, RYRoulette::WheelPlace, 0.9f);
		}
	}
	if (Shown.Phase != SeenPhase)
	{
		SeenPhase = Shown.Phase;
		SoundStep = 0;
		bSaidReady = false;
	}
	WakeUp();
}

float ARouletteTable::WheelStart(int32 Round)
{
	return 360.f * FMath::Frac(static_cast<float>(Round & 255) * 0.618034f);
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

FVector ARouletteTable::OwnerSide(const ACH_Prisoner* Who) const
{
	const FVector At = IsValid(Who) ? GetActorTransform().InverseTransformPosition(Who->GetActorLocation()) : FVector(180.f, 90.f, 0.f);
	return FVector(FMath::Clamp(At.X, 40.0, 290.0), FMath::Clamp(At.Y, -52.0, 52.0), RYRoulette::Felt + 0.1f);
}

FVector ARouletteTable::GetFieldSpot(int32 Field) const
{
	return GetActorTransform().TransformPosition(FVector(RYCasino::FieldMiddle(Field), RYRoulette::Felt));
}

void ARouletteTable::Cheer() const
{
	TMap<const ACH_Prisoner*, FIntPoint> Sums; // staked, comes back
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		FIntPoint& Sum = Sums.FindOrAdd(Bet.Who.Get(), FIntPoint::ZeroValue);
		Sum.X += Bet.Amount;
		Sum.Y += Bet.Amount * RYCasino::FieldPays(Bet.Field, Shown.Number);
	}
	bool bAny = false, bBig = false;
	for (const TPair<const ACH_Prisoner*, FIntPoint>& Sum : Sums)
	{
		bAny |= Sum.Value.Y > Sum.Value.X;
		bBig |= IsBigWin(Rules(), Sum.Value.X, Sum.Value.Y);
	}
	if (!bAny)
	{
		return;
	}
	WinBurst(FVector(RYCasino::FieldMiddle(Shown.Number), RYRoulette::Felt + 2.f), bBig ? 22 : 10);
	const FIntPoint* Mine = LocalPlayer.IsValid() ? Sums.Find(LocalPlayer.Get()) : nullptr;
	if (bBig || (Mine && Mine->Y > Mine->X))
	{
		PlayAt(bBig ? JackpotSound : WinSound, ERYProcSfx::Ratchet, RYRoulette::BankPlace, bBig ? 0.9f : 0.6f);
	}
}

void ARouletteTable::DrawTable(double Now)
{
	const bool bResult = Shown.Phase == ERoulettePhase::Result;
	const double Age = bResult ? Now - (Shown.PhaseEnd - RYRoulette::ResultTime) : 0.0;
	TArray<const ACH_Prisoner*, TInlineAllocator<8>> Owners;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		// Chips of several players on one field stand beside each other
		const int32 Whose = Owners.AddUnique(Bet.Who.Get());
		static const FVector2D Beside[4] = { FVector2D(-2.6, -2.6), FVector2D(2.6, 2.6), FVector2D(2.6, -2.6), FVector2D(-2.6, 2.6) };
		FVector At(RYCasino::FieldMiddle(Bet.Field) + (Owners.Num() > 1 ? Beside[Whose % 4] : FVector2D::ZeroVector), RYRoulette::Felt + 0.1f);
		if (!bResult)
		{
			AddStack(At, Bet.Amount);
			continue;
		}
		const int32 Pays = RYCasino::FieldPays(Bet.Field, Shown.Number);
		if (Pays == 0)
		{
			if (Age < RYRoulette::SweepEnd)
			{
				AddStack(FMath::Lerp(At, RYRoulette::BankPlace, RYRoulette::Ease(Age, RYRoulette::SweepStart, RYRoulette::SweepEnd)), Bet.Amount);
			}
			continue;
		}
		const FVector Home = OwnerSide(Bet.Who);
		const float Way = RYRoulette::Ease(Age, RYRoulette::HomeStart, RYRoulette::HomeEnd);
		if (Way < 1.f)
		{
			AddStack(FMath::Lerp(At, Home, Way), Bet.Amount);
			if (Age > RYRoulette::PayStart)
			{
				const FVector Won = FMath::Lerp(RYRoulette::BankPlace, At + FVector(0.f, At.Y > 0.f ? 4.4f : -4.4f, 0.f), RYRoulette::Ease(Age, RYRoulette::PayStart, RYRoulette::PayEnd));
				AddStack(FMath::Lerp(Won, Home + FVector(4.4f, 0.f, 0.f), Way), Bet.Amount * (Pays - 1));
			}
		}
	}
	if (bResult)
	{
		const double Moments[3] = { RYRoulette::SweepStart, RYRoulette::PayStart, RYRoulette::HomeStart };
		while (SoundStep < 3 && Age > Moments[SoundStep])
		{
			if (SoundStep == 1)
			{
				Cheer();
			}
			if (Shown.Bets.Num() > 0)
			{
				PlayAt(SweepSound, ERYProcSfx::Rustle, RYRoulette::BankPlace, SoundStep == 0 ? 0.8f : 0.55f, 1.f + 0.08f * SoundStep);
			}
			++SoundStep;
		}
	}
	// The next chip hovers over the field it would go to
	const TArray<int32>& Values = Rules().RouletteChips;
	if (LocalPlayer.IsValid() && Shown.Phase <= ERoulettePhase::Bets && Pointed >= 0 && Pointed < RYCasino::NumFields && Values.IsValidIndex(ChipChoice))
	{
		AddStack(FVector(RYCasino::FieldMiddle(Pointed), RYRoulette::Felt + 5.f + 0.6f * FMath::Sin(GetWorld()->GetTimeSeconds() * 5.0)), Values[ChipChoice]);
	}
	ShowChips();

	Dolly->SetVisibility(bResult);
	if (bResult)
	{
		const FVector2D Spot = RYCasino::FieldMiddle(Shown.Number);
		Dolly->SetRelativeLocation(FVector(Spot.X, Spot.Y - 3.6, RYRoulette::Felt + 0.1 + 14.0 * (1.0 - RYRoulette::Ease(Age, 0.0, 0.25))));
	}
}

bool ARouletteTable::TickGame(float DeltaSeconds)
{
	if (HasAuthority())
	{
		ServerTick();
	}
	const double Now = ServerNow();
	if (GetNetMode() != NM_DedicatedServer)
	{
		PlaceWheel(Now);
		DrawTable(Now);
	}
	return Shown.Phase != ERoulettePhase::Open || LocalPlayer.IsValid();
}

// ---------------------------------------------------------------------------------------------------- the local player

void ARouletteTable::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	Pointed = INDEX_NONE;
	FVector Hit;
	if (Aim.HitPlane(GetActorTransform().TransformPosition(FVector(0.f, 0.f, RYRoulette::Felt)), GetActorUpVector(), Hit))
	{
		const FVector Local = GetActorTransform().InverseTransformPosition(Hit);
		Pointed = FVector::Dist2D(Local, RYRoulette::WheelPlace) < RYRoulette::WheelRadius ? OnWheel : RYCasino::FieldAt(FVector2D(Local));
	}
}

void ARouletteTable::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	Pointed = INDEX_NONE;
	bSaidReady = false;
	Super::TactileLocalEnd(Prisoner);
}

void ARouletteTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	const int32 NumChips = Rules().RouletteChips.Num();
	if (Action == ERYTactileAction::AltPress)
	{
		ChipChoice = (ChipChoice + 1) % (NumChips + 1);
		ChipSound(OwnerSide(Prisoner), 0.5f);
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Action != ERYTactileAction::Press || Pointed == INDEX_NONE || Shown.Phase > ERoulettePhase::Bets || Now - SentTime < 0.12)
	{
		return;
	}
	SentTime = Now;
	if (Pointed == OnWheel)
	{
		bSaidReady = true;
		Prisoner->GetTactileComponent()->LocalSendChoice(this, ReadyChoice);
		return;
	}
	bSaidReady = false;
	Prisoner->GetTactileComponent()->LocalSendChoice(this, Pointed + 100 * FMath::Clamp(ChipChoice, 0, NumChips));
	if (URYFirstPersonHands* Hands = Prisoner->GetFirstPersonHands())
	{
		Hands->PlayGesture(ERYHandGesture::Give, GetFieldSpot(Pointed));
	}
}

bool ARouletteTable::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const TArray<int32>& Values = Rules().RouletteChips;
	const double Now = ServerNow();
	int32 Staked = 0, Back = 0;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		if (Bet.Who == Local)
		{
			Staked += Bet.Amount;
			Back += Bet.Amount * RYCasino::FieldPays(Bet.Field, Shown.Number);
		}
	}
	const bool bBetting = Shown.Phase <= ERoulettePhase::Bets;
	const bool bField = Pointed >= 0 && Pointed < RYCasino::NumFields;
	Out.Title = INVTEXT("RULET");
	Out.bPanelAside = true;
	if (bBetting && bField)
	{
		const int32 Mine = StakeOf(Local, Pointed);
		const int32 Pays = Pointed < RYCasino::NumPockets ? 36 : Pointed < RYCasino::FirstEven ? 3 : 2;
		Out.Subtitle = FText::FromString(FString::Printf(TEXT("%s: %d katı%s"), *RYCasino::FieldName(Pointed), Pays, *(Mine > 0 ? FString::Printf(TEXT("\nBurada: $%d"), Mine) : FString())));
	}
	else
	{
		Out.Subtitle = FText::FromString(Staked > 0 ? FString::Printf(TEXT("Masada: $%d"), Staked) : FString(TEXT("Bir yere bak, fişini koy")));
	}
	switch (Shown.Phase)
	{
	case ERoulettePhase::Open:
		Out.Status = IsOpen() ? INVTEXT("Bahisler açık") : INVTEXT("Gemi kalkıyor, masa kapandı");
		break;
	case ERoulettePhase::Bets:
	{
		Out.Status = FText::FromString(bSaidReady && Staked > 0 ? TEXT("Hazırsın") : TEXT("Bahisler açık"));
		Out.StatusTone = bSaidReady && Staked > 0 ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral;
		const float Left = FMath::Max(0.f, static_cast<float>(Shown.PhaseEnd - Now));
		FRYTactileHudMeter Clock;
		Clock.Label = INVTEXT("Süre");
		Clock.Value = FMath::Clamp(Left / FMath::Max(1.f, Rules().RouletteBetSeconds), 0.f, 1.f);
		Clock.ValueText = FText::FromString(FString::Printf(TEXT("%d sn"), FMath::CeilToInt(Left)));
		Clock.Tone = Left < 4.f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral;
		Out.Meters.Add(Clock);
		break;
	}
	case ERoulettePhase::Spin:
		Out.Status = INVTEXT("Bahisler kapandı");
		break;
	case ERoulettePhase::Result:
		Out.Status = FText::FromString(RYRoulette::NumberText(Shown.Number) + (Staked == 0 ? FString() : Back > 0 ? FString::Printf(TEXT("\n$%d aldın"), Back) : FString::Printf(TEXT("\n-$%d"), Staked)));
		Out.StatusTone = Staked == 0 || Back == Staked ? ERYTactileHudTone::Neutral : Back > Staked ? ERYTactileHudTone::Good : ERYTactileHudTone::Bad;
		break;
	}
	const bool bTake = !Values.IsValidIndex(ChipChoice);
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("LMB"), FText::FromString(Pointed == OnWheel ? FString(TEXT("Beklemeden çevir")) : bTake ? FString(TEXT("Fişini geri al")) : FString::Printf(TEXT("%s koy"), *ChipText(Values, ChipChoice))),
		bBetting && (Pointed == OnWheel ? Staked > 0 && !bSaidReady : bField)));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("RMB"), FText::FromString(FString::Printf(TEXT("Fiş: %s"), *ChipText(Values, ChipChoice)))));
	Out.Controls.Add(FRYTactileHudControl(INVTEXT("E"), INVTEXT("Bırak")));
	return true;
}

FString ARouletteTable::GetTestState() const
{
	int32 Total = 0;
	for (const FRouletteBet& Bet : Shown.Bets)
	{
		Total += Bet.Amount;
	}
	return FString::Printf(TEXT("%d %d %d %d %d %d"), static_cast<int32>(Shown.Phase), Shown.Round, Shown.Number, Shown.Bets.Num(), Total, Pointed);
}
