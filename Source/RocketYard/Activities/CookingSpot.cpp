#include "Activities/CookingSpot.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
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

void ACookingSpot::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!CanPlay(Player))
	{
		return;
	}
	if (GetPrisoner(Player)->GetStashComponent()->CountItem(false, FishMeatId) == 0)
	{
		Tell(Player, TEXT("Pisirecek balik eti yok. Envanterde baligin icini cikar."));
		return;
	}
	Player->Client_OpenMiniGame(this);
}

void ACookingSpot::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (Prisoner->GetStashComponent()->TakeItem(false, FishMeatId, 1) == 0)
	{
		Player->Client_MiniGameFeedback(TEXT("Balik eti kalmamis."), false, true);
		return;
	}

	const float Healing = Value >= 2 ? 45.f : (Value == 1 ? 25.f : 5.f);
	Prisoner->Heal(Healing);
	Player->Client_MiniGameFeedback(Value >= 2 ? TEXT("Nefis oldu! +45 Can") : (Value == 1 ? TEXT("Yenir. +25 Can") : TEXT("Komur oldu... +5 Can")), Value > 0, true);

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
