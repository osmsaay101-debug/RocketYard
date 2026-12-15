#include "Activities/CookingSpot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

namespace
{
	const FName FishMeatId(TEXT("FishMeat"));
}

ACookingSpot::ACookingSpot()
{
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(0.f, 0.f, 75.f), FVector(48.f, 48.f, 78.f));
}

void ACookingSpot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACookingSpot, CurrentNeedleSpeed);
	DOREPLIFETIME(ACookingSpot, CurrentZoneStart);
	DOREPLIFETIME(ACookingSpot, CurrentZoneWidth);
}

void ACookingSpot::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority())
	{
		return;
	}
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, TEXT("Mangala yaklasmalisin veya sok halindesin."));
		}
		return;
	}
	if (GetPrisoner(Player)->GetStashComponent()->CountItem(false, FishMeatId) == 0)
	{
		Tell(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	FCookingAttempt Attempt;
	Attempt.StartTime = Now;
	Attempt.NeedleSpeed = FMath::FRandRange(0.28f, 0.42f);
	Attempt.ZoneStart = FMath::FRandRange(0.55f, 0.78f);
	Attempt.ZoneWidth = 0.14f;

	CurrentNeedleSpeed = Attempt.NeedleSpeed;
	CurrentZoneStart = Attempt.ZoneStart;
	CurrentZoneWidth = Attempt.ZoneWidth;
	ActiveAttempts.Add(Player, Attempt);

	Player->Client_OpenMiniGame(this);
}

void ACookingSpot::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!HasAuthority() || !Player || !GetWorld())
	{
		return;
	}

	if (Value < 0)
	{
		ActiveAttempts.Remove(Player);
		return;
	}

	FCookingAttempt Attempt;
	if (!ActiveAttempts.RemoveAndCopyValue(Player, Attempt))
	{
		Player->Client_MiniGameFeedback(TEXT("Pisirme oturumu bulunamadi."), false, true);
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!Prisoner || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->TakeItem(false, FishMeatId, 1) == 0)
	{
		Player->Client_MiniGameFeedback(TEXT("Balik eti kalmamis."), false, true);
		return;
	}

	// Server computes cooking quality purely from elapsed time since session start (client Value is ignored)
	const double Elapsed = FMath::Max(0.0, GetWorld()->GetTimeSeconds() - Attempt.StartTime);
	const float ServerNeedlePos = FMath::Clamp(static_cast<float>(Elapsed) * Attempt.NeedleSpeed, 0.f, 1.f);
	const float ZoneCenter = Attempt.ZoneStart + Attempt.ZoneWidth * 0.5f;
	const bool bPerfect = FMath::Abs(ServerNeedlePos - ZoneCenter) <= Attempt.ZoneWidth * 0.30f;
	const bool bEdible = ServerNeedlePos <= (Attempt.ZoneStart + Attempt.ZoneWidth);

	const float Healing = bPerfect ? 45.f : (bEdible ? 25.f : 5.f);
	const bool bGood = bPerfect || bEdible;
	Prisoner->Heal(Healing);
	Player->Client_MiniGameFeedback(
		bPerfect ? TEXT("Nefis oldu! +45 Can") : (bEdible ? TEXT("Yenir. +25 Can") : TEXT("Komur oldu... +5 Can")),
		bGood, true);

	// After curfew the smell gives the cook away
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	AAI_GuardPatrol* Guard = Island && Island->CurrentPhase == EDayPhase::Night ? AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 3000.f) : nullptr;
	if (Guard)
	{
		Guard->DirectToLocation(GetActorLocation() + (Guard->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 150.f, 5.f, GetActorLocation());
		Tell(Player, TEXT("Koku yayildi, gardiyan mangala bakmaya geliyor. Uzaklas!"));
	}
}

FText ACookingSpot::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Balik Eti Pisir"));
}
