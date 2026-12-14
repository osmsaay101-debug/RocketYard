#include "Escape/RocketSiteBase.h"
#include "Environment/RocketLaunchFXController.h"
#include "EngineUtils.h"
#include "Engine/DataTable.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "GameFramework/PlayerState.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

ARocketSiteBase::ARocketSiteBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	static ConstructorHelpers::FObjectFinder<UDataTable> PartsFinder(TEXT("/Game/Data/DT_RocketParts.DT_RocketParts"));
	if (PartsFinder.Succeeded())
	{
		RocketPartsTable = PartsFinder.Object;
	}
}

void ARocketSiteBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!HasAuthority() || !bLaunchCountdownActive || bHasLaunched)
	{
		return;
	}

	LaunchCountdownRemaining = FMath::Max(0.f, LaunchCountdownRemaining - DeltaSeconds);
	if (LaunchCountdownRemaining <= 0.f)
	{
		ExecuteRocketLaunch();
	}
}

void ARocketSiteBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ARocketSiteBase, CurrentStage);
	DOREPLIFETIME(ARocketSiteBase, MaxSeatCapacity);
	DOREPLIFETIME(ARocketSiteBase, SeatedPrisoners);
	DOREPLIFETIME(ARocketSiteBase, bLaunchCountdownActive);
	DOREPLIFETIME(ARocketSiteBase, LaunchCountdownRemaining);
	DOREPLIFETIME(ARocketSiteBase, bHasLaunched);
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

bool ARocketSiteBase::CompleteAssemblyStep(APC_PrisonerController* Player, FName PartId)
{
	if (!HasAuthority() || !Player || PartId.IsNone())
	{
		return false;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			for (int32 i = 0; i < Stash->SecretStash.Num(); ++i)
			{
				if (Stash->SecretStash[i].ItemId == PartId)
				{
					Stash->SecretStash[i].Quantity -= 1;
					if (Stash->SecretStash[i].Quantity <= 0)
					{
						Stash->SecretStash.RemoveAt(i);
					}
					break;
				}
			}
		}
	}

	return DeliverRocketPart(Player, PartId);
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

bool ARocketSiteBase::InstallExtraSeat(APC_PrisonerController* Player, int32 SeatCost)
{
	if (!HasAuthority() || !Player || MaxSeatCapacity >= 10)
	{
		return false;
	}

	AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	if (IslandState && IslandState->SharedVaultCoins >= SeatCost)
	{
		IslandState->SharedVaultCoins -= SeatCost;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
		MaxSeatCapacity += 1;
		return true;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			if (Stash->SpendPersonalCoins(SeatCost))
			{
				MaxSeatCapacity += 1;
				return true;
			}
		}
	}

	return false;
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
	if (!HasAuthority() || !Player || !Player->PlayerState || bHasLaunched)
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

void ARocketSiteBase::ExecuteRocketLaunch()
{
	if (!HasAuthority() || bHasLaunched || !GetWorld())
	{
		return;
	}

	bHasLaunched = true;
	bLaunchCountdownActive = false;

	Multicast_TriggerLaunchFX();

	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			const bool bEscaped = PC->PlayerState && SeatedPrisoners.Contains(PC->PlayerState);
			const FText Reason = bEscaped
				? FText::FromString(TEXT("Rokete bindin ve adadan kaçtın!"))
				: FText::FromString(TEXT("Koltuk doldu veya yetişemedin — adada mahsur kaldın!"));
			PC->Client_OnMatchEnded(bEscaped, Reason);
		}
	}
}

void ARocketSiteBase::Multicast_TriggerLaunchFX_Implementation()
{
	if (!GetWorld())
	{
		return;
	}
	for (TActorIterator<ARocketLaunchFXController> It(GetWorld()); It; ++It)
	{
		It->TriggerRocketLaunch();
	}
}
