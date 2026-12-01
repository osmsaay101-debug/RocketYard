#include "AI_And_Events/PirateBoatBase.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Net/UnrealNetwork.h"

APirateBoatBase::APirateBoatBase()
{
	bReplicates = true;
}

void APirateBoatBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(APirateBoatBase, bIsPresent);
}

void APirateBoatBase::Interact_Implementation(AController* Interactor)
{
	if (!bIsPresent)
	{
		return;
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		int32 BaseOffer = 0;
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				for (const FInventoryItemData& Item : Stash->SecretStash)
				{
					BaseOffer += Item.BaseValue * FMath::Max(1, Item.Quantity);
				}
			}
		}

		PC->Client_OpenPirateHaggleUI(this, BaseOffer);
	}
}

FText APirateBoatBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Korsanla Pazarlık Yap"));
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
