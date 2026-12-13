#include "WorkStations/WorkNodeBase.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

AWorkNodeBase::AWorkNodeBase()
{
	bReplicates = true;
}

void AWorkNodeBase::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		BP_StartWorkMiniGame(PC);
	}
}

FText AWorkNodeBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Çalış"));
}

void AWorkNodeBase::CompleteWorkMiniGame(APC_PrisonerController* Worker, bool bIsCoopAssisted)
{
	if (!HasAuthority() || !Worker)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Worker->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}

	const float TotalChance = BaseContrabandChance + (bIsCoopAssisted ? CoopBonusChance : 0.f);
	if (ContrabandDrops.Num() > 0 && FMath::FRand() <= TotalChance)
	{
		const int32 Index = FMath::RandRange(0, ContrabandDrops.Num() - 1);
		Worker->Client_OpenContrabandChoiceUI(ContrabandDrops[Index]);
		return;
	}

	FInventoryItemData Drop = NormalDrop;
	if (Drop.ItemId.IsNone())
	{
		switch (JobType)
		{
		case EWorkJobType::Woodcutting:
			Drop.ItemId = FName(TEXT("Wood"));
			Drop.DisplayName = FText::FromString(TEXT("Odun"));
			break;
		case EWorkJobType::Mining:
			Drop.ItemId = FName(TEXT("IronOre"));
			Drop.DisplayName = FText::FromString(TEXT("Maden Cevheri"));
			break;
		case EWorkJobType::Farming:
			Drop.ItemId = FName(TEXT("Crop"));
			Drop.DisplayName = FText::FromString(TEXT("Tarla Mahsulu"));
			break;
		case EWorkJobType::Fishing:
		default:
			Drop.ItemId = FName(TEXT("Fish"));
			Drop.DisplayName = FText::FromString(TEXT("Balik"));
			break;
		}
		Drop.Quantity = 1;
		Drop.QuotaValue = 1;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	Stash->AddLegalItem(Drop);

	int32 TotalLegal = 0;
	for (const FInventoryItemData& Entry : Stash->LegalBasket)
	{
		TotalLegal += FMath::Max(1, Entry.Quantity);
	}
	const FString ItemLabel = Drop.DisplayName.IsEmpty() ? Drop.ItemId.ToString() : Drop.DisplayName.ToString();
	Worker->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d %s toplandi! (Sepet: %d)"), FMath::Max(1, Drop.Quantity), *ItemLabel, TotalLegal)));
}
