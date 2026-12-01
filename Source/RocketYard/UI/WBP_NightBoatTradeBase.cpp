#include "UI/WBP_NightBoatTradeBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Engine/DataTable.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

TSharedRef<SWidget> UWBP_NightBoatTradeBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_NightBoatTradeBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(580.f, 440.f));
	if (!Box)
	{
		return;
	}

	Txt_BoatName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_BoatName"), TEXT("Gece Teknesi"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_BoatName, 6.f);

	Txt_PriceComparison = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PriceComparison"), TEXT("Fiyatlar yukleniyor..."), 14);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PriceComparison, 6.f);

	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("Cep: $0"), 16, FLinearColor(1.f, 0.9f, 0.4f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PersonalCash, 4.f);

	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 16, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SharedVault, 6.f);

	Btn_DepositHalfToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositHalfToVault"), TEXT("Yarisini Ortak Kasaya At"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositHalfToVault, 4.f);

	Btn_DepositAllToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositAllToVault"), TEXT("Hepsini Ortak Kasaya At"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositAllToVault, 4.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 6.f);
}

void UWBP_NightBoatTradeBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_DepositHalfToVault)
	{
		Btn_DepositHalfToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	}
	if (Btn_DepositAllToVault)
	{
		Btn_DepositAllToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	}
	if (Btn_Close)
	{
		Btn_Close->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);
	}

	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::NativeDestruct()
{
	if (Btn_DepositHalfToVault)
	{
		Btn_DepositHalfToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	}
	if (Btn_DepositAllToVault)
	{
		Btn_DepositAllToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	}
	if (Btn_Close)
	{
		Btn_Close->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);
	}

	Super::NativeDestruct();
}

void UWBP_NightBoatTradeBase::InitWithBoat(AActor* PirateBoatActor, int32 InBaseOffer)
{
	ActiveBoatActor = PirateBoatActor;
	BaseOfferAmount = InBaseOffer;
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::DepositToSharedVault(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				Stash->Server_DepositToSharedVault(Amount);
			}
		}
	}

	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::RefreshTradeDisplay()
{
	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;

	if (Txt_BoatName)
	{
		if (IslandState && !IslandState->ActiveNightBoatId.IsNone())
		{
			Txt_BoatName->SetText(FText::FromString(FString::Printf(TEXT("Aktif Tekne: %s (Teklif: $%d)"), *IslandState->ActiveNightBoatName.ToString(), BaseOfferAmount)));
		}
		else
		{
			Txt_BoatName->SetText(FText::FromString(FString::Printf(TEXT("Gece Teknesi (Temel Teklif: $%d)"), BaseOfferAmount)));
		}
	}

	if (Txt_SharedVault)
	{
		const int32 VaultCoins = IslandState ? IslandState->SharedVaultCoins : 0;
		Txt_SharedVault->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d"), VaultCoins)));
	}

	if (Txt_PersonalCash)
	{
		int32 PersonalCoins = 0;
		if (APlayerController* PC = GetOwningPlayer())
		{
			if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
				{
					PersonalCoins = Stash->PersonalBlackMarketCoins;
				}
			}
		}
		Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("Cep: $%d"), PersonalCoins)));
	}

	if (Txt_PriceComparison)
	{
		if (NightBoatsDataTable)
		{
			TArray<FNightBoatRow*> Rows;
			NightBoatsDataTable->GetAllRows<FNightBoatRow>(TEXT("UWBP_NightBoatTradeBase"), Rows);
			TArray<FString> BoatLines;
			for (const FNightBoatRow* Row : Rows)
			{
				if (!Row)
				{
					continue;
				}
				TArray<FString> PricePairs;
				for (const TPair<FName, int32>& Pair : Row->ItemBuyPrices)
				{
					PricePairs.Add(FString::Printf(TEXT("%s: $%d"), *Pair.Key.ToString(), Pair.Value));
				}
				const FString BoatLabel = Row->BoatDisplayName.IsEmpty() ? Row->BoatId.ToString() : Row->BoatDisplayName.ToString();
				BoatLines.Add(FString::Printf(TEXT("%s -> %s"), *BoatLabel, *FString::Join(PricePairs, TEXT(", "))));
			}
			Txt_PriceComparison->SetText(FText::FromString(BoatLines.Num() > 0 ? FString::Join(BoatLines, TEXT("\n")) : TEXT("Fiyat tablosu bos.")));
		}
		else
		{
			Txt_PriceComparison->SetText(FText::FromString(TEXT("DT_NightBoats bagli degil.")));
		}
	}
}

void UWBP_NightBoatTradeBase::CloseTradeUI()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}

void UWBP_NightBoatTradeBase::HandleDepositHalfClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				const int32 HalfAmount = Stash->PersonalBlackMarketCoins / 2;
				DepositToSharedVault(HalfAmount);
			}
		}
	}
}

void UWBP_NightBoatTradeBase::HandleDepositAllClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				DepositToSharedVault(Stash->PersonalBlackMarketCoins);
			}
		}
	}
}

void UWBP_NightBoatTradeBase::HandleCloseClicked()
{
	CloseTradeUI();
}
