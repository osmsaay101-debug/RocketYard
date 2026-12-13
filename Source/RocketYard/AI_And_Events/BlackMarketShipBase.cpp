#include "AI_And_Events/BlackMarketShipBase.h"
#include "Engine/DataTable.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

ABlackMarketShipBase::ABlackMarketShipBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;

	static ConstructorHelpers::FObjectFinder<UDataTable> BMTableFinder(TEXT("/Game/Data/DT_BlackMarket.DT_BlackMarket"));
	if (BMTableFinder.Succeeded())
	{
		BlackMarketTable = BMTableFinder.Object;
	}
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

bool ABlackMarketShipBase::PurchaseFromBlackMarket(APC_PrisonerController* Buyer, FName ItemId, bool bUseSharedVault)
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

	FInventoryItemData FoundItem;
	bool bFound = false;
	bool bMustUseSharedVault = bUseSharedVault;

	if (BlackMarketTable)
	{
		TArray<FBlackMarketItemRow*> Rows;
		BlackMarketTable->GetAllRows<FBlackMarketItemRow>(TEXT("PurchaseFromBlackMarket"), Rows);
		for (const FBlackMarketItemRow* Row : Rows)
		{
			if (Row && Row->ItemId == ItemId)
			{
				FoundItem.ItemId = Row->ItemId;
				FoundItem.DisplayName = Row->DisplayName;
				FoundItem.Category = Row->Category;
				FoundItem.BaseValue = Row->CoinPrice;
				FoundItem.Quantity = 1;
				bMustUseSharedVault = bUseSharedVault || Row->bRequiresSharedVault;
				bFound = true;
				break;
			}
		}
	}

	if (!bFound)
	{
		for (const FInventoryItemData& Item : MarketCatalog)
		{
			if (Item.ItemId == ItemId)
			{
				FoundItem = Item;
				bFound = true;
				break;
			}
		}
	}

	if (!bFound)
	{
		return false;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (bMustUseSharedVault)
	{
		AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		if (!IslandState || IslandState->SharedVaultCoins < FoundItem.BaseValue)
		{
			return false;
		}
		IslandState->SharedVaultCoins -= FoundItem.BaseValue;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
	}
	else if (!Stash->SpendPersonalCoins(FoundItem.BaseValue))
	{
		return false;
	}

	if (FoundItem.ItemId == FName(TEXT("XRayProofBag")))
	{
		Stash->bHasXRayProofBag = true;
	}
	else
	{
		Stash->AddContrabandItem(FoundItem);
	}

	return true;
}

bool ABlackMarketShipBase::ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId)
{
	return PurchaseFromBlackMarket(Buyer, ItemId, false);
}
