#include "WorkStations/QuotaDropoffActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Components/StaticMeshComponent.h"

AQuotaDropoffActor::AQuotaDropoffActor()
{
	bReplicates = true;

	DropoffMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DropoffMesh"));
	RootComponent = DropoffMesh;
}

void AQuotaDropoffActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!Prisoner || !PC || !Prisoner->GetStashComponent())
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (Stash->LegalBasket.Num() == 0)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Teslim edilecek yasal kaynak yok.")));
		return;
	}

	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	int32 TotalDelivered = 0;

	for (const FInventoryItemData& Item : Stash->LegalBasket)
	{
		const int32 Qty = FMath::Max(1, Item.Quantity);
		TotalDelivered += Qty;
		if (GM)
		{
			GM->AddResourceToQuota(Item.ItemId, Qty);
		}
	}

	Stash->LegalBasket.Empty();
	PC->Client_ShowStatusMessage(FText::Format(FText::FromString(TEXT("{0} adet kaynak günlük kotaya teslim edildi!")), FText::AsNumber(TotalDelivered)));
}

FText AQuotaDropoffActor::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Günlük Kota Kaynaklarını Teslim Et"));
}
