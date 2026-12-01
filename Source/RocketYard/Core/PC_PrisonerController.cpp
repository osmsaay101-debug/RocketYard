#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "GameFramework/PlayerState.h"

void APC_PrisonerController::Client_OpenContrabandChoiceUI_Implementation(const FInventoryItemData& FoundItem)
{
	BP_OnOpenContrabandChoiceUI(FoundItem);
}

void APC_PrisonerController::Client_OpenPirateHaggleUI_Implementation(AActor* PirateBoatActor, int32 BaseOffer)
{
	BP_OnOpenPirateHaggleUI(PirateBoatActor, BaseOffer);
}

void APC_PrisonerController::Client_OpenBlackMarketUI_Implementation(AActor* MarketShipActor)
{
	BP_OnOpenBlackMarketUI(MarketShipActor);
}

void APC_PrisonerController::Client_ShowStatusMessage_Implementation(const FText& Message)
{
	BP_OnShowStatusMessage(Message);
}

void APC_PrisonerController::Server_SubmitContrabandChoice_Implementation(const FInventoryItemData& Item, bool bHandOverToGuard)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}

	if (bHandOverToGuard)
	{
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddDailyQuotaProgress(FMath::Max(1, Item.QuotaValue));
		}
		Client_ShowStatusMessage(FText::FromString(TEXT("Buluntu gardiyana teslim edildi (+Kota).")));
	}
	else
	{
		Prisoner->GetStashComponent()->AddContrabandItem(Item);
		Prisoner->GetStashComponent()->AddSuspicion(10.f);
		Client_ShowStatusMessage(FText::FromString(TEXT("Kaçak mal gizli zulaya eklendi!")));
	}
}

void APC_PrisonerController::Server_SnitchOnPlayer_Implementation(APlayerState* TargetPlayer)
{
	if (!TargetPlayer || TargetPlayer == PlayerState)
	{
		return;
	}

	ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(GetPawn());
	ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(TargetPlayer->GetPawn());
	if (!MyPrisoner || !TargetPrisoner || !MyPrisoner->GetStashComponent() || !TargetPrisoner->GetStashComponent())
	{
		return;
	}

	if (TargetPrisoner->GetStashComponent()->HasContraband())
	{
		MyPrisoner->GetStashComponent()->ResetSuspicion();
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddDailyQuotaProgress(5);
		}
		TargetPrisoner->GetStashComponent()->AddSuspicion(40.f);
		Client_ShowStatusMessage(FText::FromString(TEXT("İhbar başarılı: Şüphen sıfırlandı, +5 Kota!")));
	}
}
