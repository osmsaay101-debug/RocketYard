#include "Escape/RocketSiteBase.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"

ARocketSiteBase::ARocketSiteBase()
{
	bReplicates = true;
}

void ARocketSiteBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ARocketSiteBase, CurrentStage);
	DOREPLIFETIME(ARocketSiteBase, MaxSeatCapacity);
	DOREPLIFETIME(ARocketSiteBase, SeatedPrisoners);
	DOREPLIFETIME(ARocketSiteBase, bLaunchCountdownActive);
	DOREPLIFETIME(ARocketSiteBase, LaunchCountdownRemaining);
}

void ARocketSiteBase::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		if (CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
		{
			BoardRocket(PC);
		}
	}
}

FText ARocketSiteBase::GetInteractPrompt_Implementation() const
{
	return (CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
		? FText::FromString(TEXT("[E] Rokete Bin"))
		: FText::FromString(TEXT("[E] Roket Parçası Monte Et"));
}

bool ARocketSiteBase::DeliverRocketPart(APC_PrisonerController* Player, FName PartId)
{
	if (!HasAuthority() || !Player || PartId.IsNone())
	{
		return false;
	}

	const uint8 NextStageIndex = static_cast<uint8>(CurrentStage) + 1;
	if (NextStageIndex > static_cast<uint8>(ERocketStage::Stage5_ReadyToLaunch))
	{
		return false;
	}

	CurrentStage = static_cast<ERocketStage>(NextStageIndex);

	if (CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
	{
		bLaunchCountdownActive = true;
	}

	if (AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>())
	{
		IslandState->RocketStage = CurrentStage;
		IslandState->RocketProgressPercent = (static_cast<float>(NextStageIndex) / 5.f) * 100.f;
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketStage, IslandState->RocketProgressPercent);
	}

	return true;
}

void ARocketSiteBase::UpgradeSeatCapacity(int32 NewCapacity)
{
	if (HasAuthority())
	{
		MaxSeatCapacity = FMath::Clamp(NewCapacity, MaxSeatCapacity, 10);
	}
}

bool ARocketSiteBase::BoardRocket(APC_PrisonerController* Player)
{
	if (!HasAuthority() || !Player || !Player->PlayerState)
	{
		return false;
	}

	if (SeatedPrisoners.Num() >= MaxSeatCapacity || SeatedPrisoners.Contains(Player->PlayerState))
	{
		return false;
	}

	SeatedPrisoners.Add(Player->PlayerState);
	return true;
}
