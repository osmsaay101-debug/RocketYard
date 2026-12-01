#include "UI/WBP_BlackMarketBase.h"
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

TSharedRef<SWidget> UWBP_BlackMarketBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_BlackMarketBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(560.f, 420.f));
	if (!Box)
	{
		return;
	}

	Txt_MarketHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_MarketHeader"), TEXT("Su Alti Gizli Kara Borsa"), 22, FLinearColor(0.8f, 0.4f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_MarketHeader, 6.f);

	Txt_Balances = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Balances"), TEXT("Ortak Kasa: $0 | Cep: $0"), 16, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Balances, 6.f);

	Txt_CatalogSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_CatalogSummary"), TEXT("Katalog yukleniyor..."), 15);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_CatalogSummary, 8.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 8.f);
}

void UWBP_BlackMarketBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_Close)
	{
		Btn_Close->OnClicked.AddDynamic(this, &UWBP_BlackMarketBase::HandleCloseClicked);
	}

	RefreshMarketDisplay();
}

void UWBP_BlackMarketBase::NativeDestruct()
{
	if (Btn_Close)
	{
		Btn_Close->OnClicked.RemoveDynamic(this, &UWBP_BlackMarketBase::HandleCloseClicked);
	}

	Super::NativeDestruct();
}

void UWBP_BlackMarketBase::InitWithMarketShip(AActor* InMarketShipActor)
{
	MarketShipActor = InMarketShipActor;
	RefreshMarketDisplay();
}

TArray<FBlackMarketItemRow> UWBP_BlackMarketBase::GetAvailableItems() const
{
	TArray<FBlackMarketItemRow> Result;
	if (!BlackMarketDataTable)
	{
		return Result;
	}

	TArray<FBlackMarketItemRow*> Rows;
	BlackMarketDataTable->GetAllRows<FBlackMarketItemRow>(TEXT("UWBP_BlackMarketBase"), Rows);
	for (const FBlackMarketItemRow* Row : Rows)
	{
		if (Row)
		{
			Result.Add(*Row);
		}
	}

	return Result;
}

void UWBP_BlackMarketBase::CloseMarketUI()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}

void UWBP_BlackMarketBase::HandleCloseClicked()
{
	CloseMarketUI();
}

void UWBP_BlackMarketBase::RefreshMarketDisplay()
{
	if (Txt_MarketHeader)
	{
		Txt_MarketHeader->SetText(FText::FromString(TEXT("Su Alti Gizli Kara Borsa")));
	}

	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	const int32 VaultCoins = IslandState ? IslandState->SharedVaultCoins : 0;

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

	if (Txt_Balances)
	{
		Txt_Balances->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d | Cep: $%d"), VaultCoins, PersonalCoins)));
	}

	const TArray<FBlackMarketItemRow> Items = GetAvailableItems();
	if (Txt_CatalogSummary)
	{
		TArray<FString> Lines;
		for (const FBlackMarketItemRow& Item : Items)
		{
			const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
			const FString PayType = Item.bRequiresSharedVault ? TEXT("Ortak Kasa") : TEXT("Cep");
			Lines.Add(FString::Printf(TEXT("%s - $%d (%s)"), *Label, Item.CoinPrice, *PayType));
		}
		Txt_CatalogSummary->SetText(FText::FromString(Lines.Num() > 0 ? FString::Join(Lines, TEXT("\n")) : TEXT("DT_BlackMarket bagli degil.")));
	}

	BP_OnCatalogLoaded(Items);
}
