#include "UI/WBP_BlackMarketBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Escape/RocketSiteBase.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

void UBlackMarketBuyHandler::HandleClick()
{
	if (UWBP_BlackMarketBase* Widget = OwnerWidget.Get())
	{
		Widget->PurchaseItem(ItemId, bUseSharedVault);
	}
}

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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(600.f, 680.f));
	if (!Box)
	{
		return;
	}

	Txt_MarketHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_MarketHeader"), TEXT("Su Alti Gizli Kara Borsa"), 22, FLinearColor(0.8f, 0.4f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_MarketHeader, 4.f);

	Txt_Balances = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Balances"), TEXT("Ortak Kasa: $0 | Cep: $0"), 16, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Balances, 4.f);

	Txt_CatalogSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_CatalogSummary"), TEXT("Satin almak icin urune tikla:"), 14);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_CatalogSummary, 4.f);

	Box_ItemButtons = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("Box_ItemButtons"));
	FRocketYardUIBuilder::AddToVBox(Box, Box_ItemButtons, 6.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 6.f);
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
	BuyHandlers.Empty();

	Super::NativeDestruct();
}

void UWBP_BlackMarketBase::InitWithMarketShip(AActor* InMarketShipActor)
{
	MarketShipActor = InMarketShipActor;
	RefreshMarketDisplay();
}

void UWBP_BlackMarketBase::PurchaseItem(FName ItemId, bool bUseSharedVault)
{
	if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
	{
		if (ABlackMarketShipBase* Ship = Cast<ABlackMarketShipBase>(MarketShipActor.Get()))
		{
			PC->Server_BuyBlackMarketItem(Ship, ItemId, bUseSharedVault);
		}
	}
	// The buttons must survive this call: one of them is in the middle of its own click
}

void UWBP_BlackMarketBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	RefreshBalances();

	const ABlackMarketShipBase* Ship = Cast<ABlackMarketShipBase>(MarketShipActor.Get());
	if (Ship && !Ship->bIsDocked)
	{
		CloseMarketUI();
		return;
	}
	// Bought by us or by a friend: the list is built again here, never inside a button's own click
	NextGoodsCheck -= InDeltaTime;
	if (NextGoodsCheck <= 0.f)
	{
		NextGoodsCheck = 0.2f;
		if (DescribeGoods() != ShownGoods)
		{
			RefreshMarketDisplay();
		}
	}
}

FReply UWBP_BlackMarketBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CloseMarketUI();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

TArray<FBlackMarketItemRow> UWBP_BlackMarketBase::GetAvailableItems() const
{
	const ABlackMarketShipBase* Ship = Cast<ABlackMarketShipBase>(MarketShipActor.Get());
	return Ship ? Ship->GetOffers() : TArray<FBlackMarketItemRow>();
}

bool UWBP_BlackMarketBase::IsTaken(FName ItemId) const
{
	const ABlackMarketShipBase* Ship = Cast<ABlackMarketShipBase>(MarketShipActor.Get());
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	return (Ship && Ship->IsSoldOut(ItemId)) || (Prisoner && ABlackMarketShipBase::IsAlreadyOwned(Prisoner->GetStashComponent(), ItemId));
}

FString UWBP_BlackMarketBase::DescribeGoods() const
{
	FString Text;
	for (const FBlackMarketItemRow& Item : GetAvailableItems())
	{
		Text += Item.ItemId.ToString() + (IsTaken(Item.ItemId) ? TEXT("-") : TEXT("+"));
	}
	return Text;
}

void UWBP_BlackMarketBase::CloseMarketUI()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_BlackMarketBase::HandleCloseClicked()
{
	CloseMarketUI();
}

void UWBP_BlackMarketBase::RefreshBalances()
{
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

}

void UWBP_BlackMarketBase::RefreshMarketDisplay()
{
	if (Txt_MarketHeader)
	{
		Txt_MarketHeader->SetText(FText::FromString(TEXT("Su Alti Gizli Kara Borsa")));
	}
	RefreshBalances();

	const ABlackMarketShipBase* Ship = Cast<ABlackMarketShipBase>(MarketShipActor.Get());
	const TArray<FBlackMarketItemRow> Items = GetAvailableItems();
	ShownGoods = DescribeGoods();

	if (Box_ItemButtons && WidgetTree)
	{
		Box_ItemButtons->ClearChildren();
		BuyHandlers.Empty();

		int32 Index = 0;
		for (const FBlackMarketItemRow& Item : Items)
		{
			const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
			// Removed per UI editor selection (Btn_Item7_Oksijen)
			if (Label.Contains(TEXT("Oksijen"), ESearchCase::IgnoreCase) || Item.ItemId.ToString().Contains(TEXT("Oxygen"), ESearchCase::IgnoreCase))
			{
				continue;
			}
			const FString PayType = Item.bRequiresSharedVault ? TEXT("Ortak Kasa") : TEXT("Cep");
			const bool bSoldOut = IsTaken(Item.ItemId);
			const bool bChair = Item.ItemId == ABlackMarketShipBase::RocketChairId;
			const FString BtnLabel = !bSoldOut ? FString::Printf(TEXT("%s - $%d (%s)"), *Label, Item.CoinPrice, *PayType)
				: FString::Printf(TEXT("%s - %s"), *Label, bChair ? TEXT("YER KALMADI (8/8)") : TEXT("ALINDI"));
			const FName BtnName(*FString::Printf(TEXT("Btn_Buy_%d_%s"), Index++, *Item.ItemId.ToString()));
			const FLinearColor BtnColor = Item.bRequiresSharedVault
				? FLinearColor(0.18f, 0.45f, 0.78f, 1.f)
				: FLinearColor(0.55f, 0.30f, 0.75f, 1.f);

			UButton* ItemBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, BtnLabel, BtnColor);
			ItemBtn->SetIsEnabled(!bSoldOut);
			FRocketYardUIBuilder::AddToVBox(Box_ItemButtons, ItemBtn, 3.f);

			UBlackMarketBuyHandler* Handler = NewObject<UBlackMarketBuyHandler>(this);
			Handler->ItemId = Item.ItemId;
			Handler->bUseSharedVault = Item.bRequiresSharedVault;
			Handler->OwnerWidget = this;
			BuyHandlers.Add(Handler);
			ItemBtn->OnClicked.AddDynamic(Handler, &UBlackMarketBuyHandler::HandleClick);
		}
	}

	if (Txt_CatalogSummary)
	{
		Txt_CatalogSummary->SetText(Items.Num() > 0
			? FText::FromString(Ship && Ship->OfferStage != INDEX_NONE ? TEXT("Roketin siradaki parcalarini getirdi. Almak icin tikla:") : TEXT("Satin almak icin asagidaki urunlere tikla:"))
			: FText::FromString(TEXT("Bugun satacak bir seyi yok.")));
	}

	BP_OnCatalogLoaded(Items);
}

void UWBP_BlackMarketBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseMarketUI();
}
