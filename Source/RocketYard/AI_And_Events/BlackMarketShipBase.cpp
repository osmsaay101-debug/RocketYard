#include "AI_And_Events/BlackMarketShipBase.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Net/UnrealNetwork.h"

ABlackMarketShipBase::ABlackMarketShipBase()
{
	bReplicates = true;
}

void ABlackMarketShipBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ABlackMarketShipBase, bIsDocked);
	DOREPLIFETIME(ABlackMarketShipBase, MarketCatalog);
}

void ABlackMarketShipBase::Interact_Implementation(AController* Interactor)
{
	if (!bIsDocked)
	{
		return;
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_OpenBlackMarketUI(this);
	}
}

FText ABlackMarketShipBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Gemi Altı Kara Borsa"));
}

bool ABlackMarketShipBase::ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId)
{
	if (!HasAuthority() || !bIsDocked || !Buyer)
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Buyer->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return false;
	}

	for (const FInventoryItemData& Item : MarketCatalog)
	{
		if (Item.ItemId == ItemId)
		{
			UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
			if (!Stash->SpendPersonalCoins(Item.BaseValue))
			{
				return false;
			}

			if (Item.ItemId == FName(TEXT("XRayProofBag")))
			{
				Stash->bHasXRayProofBag = true;
			}
			else
			{
				Stash->AddContrabandItem(Item);
			}
			return true;
		}
	}

	return false;
}
