#include "Activities/PrizeWheel.h"

#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileFX.h"

namespace RYPrizeWheel
{
	const FVector HubPlace(24.f, 0.f, 142.f);
	const FVector FlapPlace(35.f, 0.f, 230.f);
	constexpr float SegmentAngle = 360.f / APrizeWheel::NumSegments;
	constexpr double TurnTime = 5.6;
	constexpr double AfterTime = 1.5;
}

APrizeWheel::APrizeWheel()
{
	PlayRange = 260.f;
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(20.f, 0.f, 115.f), FVector(22.f, 85.f, 115.f));
	Rotor = AddPart(TEXT("Rotor"), TEXT("SM_Casino_WheelRotor"), RYPrizeWheel::HubPlace);
	Flap = AddPart(TEXT("Flap"), TEXT("SM_Casino_WheelFlap"), RYPrizeWheel::FlapPlace);
	TickSound = CasinoSound(TEXT("SFX_Casino_WheelTick"));
	WinSound = CasinoSound(TEXT("SFX_Casino_Win"));
	JackpotSound = CasinoSound(TEXT("SFX_Casino_Jackpot"));
}

void APrizeWheel::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(APrizeWheel, Spin);
}

void APrizeWheel::BeginPlay()
{
	Super::BeginPlay();
	SeenCount = Spin.Count;
	SetRoll(RestRoll());
}

bool APrizeWheel::IsTurning() const
{
	return ServerNow() < Spin.At + RYPrizeWheel::TurnTime + 0.3;
}

FText APrizeWheel::GetInteractPrompt_Implementation() const
{
	return FText::FromString(!IsOpen() ? FString(TEXT("Çarkıfelek (gece açılır)")) : IsTurning() ? FString(TEXT("Çark dönüyor"))
		: FString::Printf(TEXT("[E] Çarkı çevir ($%d)"), Rules().WheelPrice));
}

void APrizeWheel::ServerUse(APC_PrisonerController* Player, ACH_Prisoner* Prisoner)
{
	// How often: one turn at a time
	if (bOwes || IsTurning())
	{
		Tell(Player, TEXT("Çark dönüyor, bekle."));
		return;
	}
	const FCasinoRulesRow& Law = Rules();
	if (!TakeCoins(Prisoner, Law.WheelPrice))
	{
		Tell(Player, FString::Printf(TEXT("Çarkı çevirmek $%d, paran yetmiyor."), Law.WheelPrice));
		return;
	}
	++Spin.Count;
	Spin.Segment = static_cast<uint8>(FMath::RandRange(0, NumSegments - 1));
	Spin.Rest = static_cast<int8>(FMath::RandRange(-70, 70));
	Spin.Prize = Law.WheelPrizes[Spin.Segment % Law.WheelPrizes.Num()];
	Spin.At = ServerNow();
	Spin.Who = Prisoner;
	Payee = FCasinoPayee(Prisoner);
	Paid = Law.WheelPrice;
	bOwes = true;
	Prisoner->GetToolsComponent()->ServerDarkenLampFor(static_cast<float>(RYPrizeWheel::TurnTime + RYPrizeWheel::AfterTime)); // G-168: there is no session here
	OnRep_Spin();
	ForceNetUpdate();
	WakeUp();
}

void APrizeWheel::ServerCutShort()
{
	if (bOwes)
	{
		bOwes = false;
		CutRound(GetWorld(), TEXT("çarkıfelek"), Payee, Paid, Spin.Prize);
	}
}

float APrizeWheel::RestRoll() const
{
	return -RYPrizeWheel::SegmentAngle * (Spin.Segment + 0.5f * Spin.Rest / 100.f);
}

void APrizeWheel::SetRoll(float Roll)
{
	RollNow = Roll;
	Rotor->SetRelativeRotation(FRotator(0.f, 0.f, FRotator::NormalizeAxis(Roll)));
}

void APrizeWheel::OnRep_Spin()
{
	if (!HasActorBegunPlay() || Spin.Count == SeenCount)
	{
		return;
	}
	SeenCount = Spin.Count;
	const bool bLate = ServerNow() - Spin.At > 2.0;
	FromRoll = FMath::Fmod(RollNow, 360.f);
	bCheered = bLate;
	if (bLate)
	{
		SetRoll(RestRoll());
	}
	WakeUp();
}

bool APrizeWheel::TickGame(float DeltaSeconds)
{
	const double Age = ServerNow() - Spin.At;
	if (HasAuthority() && IsValid(Spin.Who) && FVector::Dist(Spin.Who->GetActorLocation(), GetActorLocation()) > PlayRange)
	{
		Spin.Who->GetToolsComponent()->ServerDarkenLampFor(0.f); // G-168: he walks off while it turns
	}
	if (HasAuthority() && bOwes && Age >= RYPrizeWheel::TurnTime)
	{
		bOwes = false;
		EndRound(GetWorld(), TEXT("çarkıfelek"), Payee, Paid, Spin.Prize);
		TellPrisoner(Payee.Body(), Spin.Prize > 0 ? FString::Printf(TEXT("Çarkıfelek: $%d aldın."), Spin.Prize) : FString::Printf(TEXT("Çarkıfelek: boş, -$%d"), Paid),
			Spin.Prize > Paid ? ENotifySeverity::Success : ENotifySeverity::Info);
	}
	if (GetNetMode() == NM_DedicatedServer)
	{
		return bOwes;
	}

	if (!bCheered)
	{
		const float Way = FMath::Clamp(static_cast<float>(Age / RYPrizeWheel::TurnTime), 0.f, 1.f);
		float Total = FMath::Fmod(RestRoll() - FromRoll, 360.f);
		Total = (Total > 0.f ? Total - 360.f : Total) - 360.f * 5.f;
		const float Before = RollNow;
		// a push at the start, then only friction
		SetRoll(FromRoll + Total * (1.f - FMath::Pow(1.f - Way, 2.6f)));
		// the pegs stand on the borders, half a segment off
		const auto Peg = [](float Roll) { return FMath::FloorToInt32(Roll / RYPrizeWheel::SegmentAngle + 0.5f); };
		if (Peg(Before) != Peg(RollNow))
		{
			const float Speed = FMath::Abs(RollNow - Before) / FMath::Max(DeltaSeconds, 0.001f);
			FlapNow = FMath::Min(34.f, 14.f + Speed * 0.03f);
			PlayAt(TickSound, ERYProcSfx::Click, RYPrizeWheel::FlapPlace, 0.55f, FMath::FRandRange(0.96f, 1.04f));
		}
		if (Way >= 1.f)
		{
			bCheered = true;
			if (Spin.Prize > Rules().WheelPrice)
			{
				const FTransform Here = GetActorTransform();
				PlayAt(Spin.Prize >= 100 ? JackpotSound : WinSound, ERYProcSfx::Ratchet, RYPrizeWheel::HubPlace, 0.9f);
				URYTactileFX::Burst(this, Here.TransformPosition(RYPrizeWheel::FlapPlace), Here.GetUnitAxis(EAxis::X), FRYBurstParams::Chips(FLinearColor(0.95f, 0.68f, 0.18f), Spin.Prize >= 100 ? 22 : 10));
			}
		}
	}
	FlapNow = FMath::FInterpTo(FlapNow, 0.f, DeltaSeconds, 16.f);
	Flap->SetRelativeRotation(FRotator(0.f, 0.f, FlapNow)); // pushed the way the pegs go
	return bOwes || Age < RYPrizeWheel::TurnTime + RYPrizeWheel::AfterTime;
}

FString APrizeWheel::GetTestState() const
{
	return FString::Printf(TEXT("%d %d %d %d"), Spin.Count, Spin.Segment, Spin.Prize, IsTurning() ? 1 : 0);
}
