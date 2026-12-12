#include "AI_And_Events/PirateBoatBase.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/GM_PrisonIsland.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

APirateBoatBase::APirateBoatBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
}

void APirateBoatBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(APirateBoatBase, bIsPresent);
	DOREPLIFETIME(APirateBoatBase, CurrentPatience);
}

int32 APirateBoatBase::GetBuyPriceForItem(FName BoatId, const FInventoryItemData& Item) const
{
	if (NightBoatsTable)
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("GetBuyPriceForItem"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			if (Row && Row->BoatId == BoatId)
			{
				if (const int32* FoundPrice = Row->ItemBuyPrices.Find(Item.ItemId))
				{
					return *FoundPrice;
				}
			}
		}
	}

	if (BoatId == FName(TEXT("MafiaBoat")))
	{
		if (Item.ItemId == FName(TEXT("Diamond"))) return 300;
		if (Item.ItemId == FName(TEXT("GoldPouch"))) return 250;
	}
	else if (BoatId == FName(TEXT("DancerBoat")))
	{
		if (Item.ItemId == FName(TEXT("Diamond"))) return 500;
		if (Item.ItemId == FName(TEXT("GoldPouch"))) return 350;
	}
	else if (BoatId == FName(TEXT("StonerBoat")))
	{
		if (Item.ItemId == FName(TEXT("ExoticPlant"))) return 450;
	}
	else if (BoatId == FName(TEXT("AlcoholicBoat")))
	{
		if (Item.ItemId == FName(TEXT("FermentedBrew"))) return 400;
	}

	return Item.BaseValue;
}

int32 APirateBoatBase::CalculateTotalStashOffer(ACH_Prisoner* Prisoner) const
{
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return 0;
	}

	FName ActiveBoatId = NAME_None;
	if (const UWorld* World = GetWorld())
	{
		if (const AGS_IslandState* IslandState = World->GetGameState<AGS_IslandState>())
		{
			ActiveBoatId = IslandState->ActiveNightBoatId;
		}
	}

	int32 TotalOffer = 0;
	for (const FInventoryItemData& Item : Prisoner->GetStashComponent()->SecretStash)
	{
		TotalOffer += GetBuyPriceForItem(ActiveBoatId, Item) * FMath::Max(1, Item.Quantity);
	}
	return TotalOffer;
}

void APirateBoatBase::Interact_Implementation(AController* Interactor)
{
	if (!bIsPresent)
	{
		return;
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		const int32 BaseOffer = CalculateTotalStashOffer(Cast<ACH_Prisoner>(PC->GetPawn()));
		PC->Client_OpenPirateHaggleUI(this, BaseOffer);
	}
}

FText APirateBoatBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Gece Teknesiyle Pazarlık Yap"));
}

bool APirateBoatBase::SellStashToBoat(APC_PrisonerController* Seller, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	if (!HasAuthority() || !bIsPresent || !Seller)
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Seller->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return false;
	}

	const int32 BaseOffer = CalculateTotalStashOffer(Prisoner);
	if (BaseOffer <= 0)
	{
		return false;
	}

	const float ClampedMarkup = FMath::Clamp(RequestedMarkupPercent, 0.f, 25.f);
	CurrentPatience = FMath::Max(0.f, CurrentPatience - (ClampedMarkup * 2.f));

	if (CurrentPatience <= 0.f)
	{
		OutFinalPrice = FMath::RoundToInt(BaseOffer * 0.75f);
		return false;
	}

	OutFinalPrice = FMath::RoundToInt(BaseOffer * (1.f + ClampedMarkup / 100.f));
	Prisoner->GetStashComponent()->SecretStash.Empty();

	if (bSendToSharedVault)
	{
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->ContributeToSharedVault(OutFinalPrice);
		}
	}
	else
	{
		Prisoner->GetStashComponent()->AddPersonalCoins(OutFinalPrice);
	}

	return true;
}

bool APirateBoatBase::EvaluateHaggleOffer(APC_PrisonerController* Seller, int32 BaseOffer, float RequestedMarkupPercent, float& InOutPatience, int32& OutFinalPrice)
{
	if (!HasAuthority() || !Seller || BaseOffer <= 0)
	{
		OutFinalPrice = 0;
		return false;
	}

	const float ClampedMarkup = FMath::Clamp(RequestedMarkupPercent, 0.f, 25.f);
	const float PatienceCost = ClampedMarkup * 2.f;
	InOutPatience = FMath::Max(0.f, InOutPatience - PatienceCost);

	if (InOutPatience <= 0.f)
	{
		OutFinalPrice = FMath::RoundToInt(BaseOffer * 0.75f);
		return false;
	}

	OutFinalPrice = FMath::RoundToInt(BaseOffer * (1.f + ClampedMarkup / 100.f));

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Seller->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SecretStash.Empty();
			Stash->AddPersonalCoins(OutFinalPrice);
		}
	}

	return true;
}
