#include "Cave/CaveWorkNode.h"
#include "UI/PC_PrisonerController_K2.h"

ACaveWorkNode::ACaveWorkNode()
{
	JobType = EWorkJobType::Mining;
	NormalDrop.ItemId = FName(TEXT("Stone"));
	NormalDrop.DisplayName = FText::FromString(TEXT("Tas"));
	NormalDrop.Category = EItemCategory::LegalQuota;
	NormalDrop.QuotaValue = 2;
	NormalDrop.Quantity = 1;

	FInventoryItemData Diamond;
	Diamond.ItemId = FName(TEXT("Diamond"));
	Diamond.DisplayName = FText::FromString(TEXT("Kacak Elmas"));
	Diamond.Category = EItemCategory::Contraband;
	Diamond.BaseValue = 500;
	Diamond.QuotaValue = 5;
	Diamond.Quantity = 1;
	ContrabandDrops.Add(Diamond);
}

void ACaveWorkNode::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Interactor))
	{
		PC->Client_OpenCaveMiniGame(this);
	}
}

FText ACaveWorkNode::GetInteractPrompt_Implementation() const
{
	return VeinMode == ECaveVeinMode::PrecisionDiamond
		? FText::FromString(TEXT("[E] Hassas Elmas Damarini Sok"))
		: FText::FromString(TEXT("[E] Catlak Damari Kaz"));
}
