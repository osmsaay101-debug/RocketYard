#include "UI/WBP_NightBoatTradeBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/DataTable.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

namespace
{
	constexpr float MaxMarkup = 25.f; // The captain never pays more than this

	FString GetGoodsLabel(FName ItemId)
	{
		static const TMap<FName, FString> Labels = {
			{ FName(TEXT("Diamond")),         TEXT("Elmas/yakut") },
			{ FName(TEXT("GoldPouch")),       TEXT("Altin") },
			{ FName(TEXT("ContrabandRum")),   TEXT("Kacak rom") },
			{ FName(TEXT("ContrabandHerb")),  TEXT("Kacak ot") },
			{ FName(TEXT("RarePearl")),       TEXT("Nadir inci") },
		};
		const FString* Label = Labels.Find(ItemId);
		return Label ? *Label : ItemId.ToString();
	}
}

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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(621.f, 856.f));
	if (!Box)
	{
		return;
	}

	Txt_BoatName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_BoatName"), TEXT("Gece Teknesi"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_BoatName, 4.f);

	Bar_Patience = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Patience"), FLinearColor(0.25f, 0.90f, 0.35f, 1.f), 1.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Patience, 4.f);

	Txt_PriceComparison = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PriceComparison"), TEXT("Fiyatlar yukleniyor..."), 13);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PriceComparison, 4.f);

	Txt_MarkupInfo = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_MarkupInfo"), TEXT("Pazarlik Zammi: +%0"), 15, FLinearColor(0.8f, 0.9f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_MarkupInfo, 4.f);

	UHorizontalBox* MarkupRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_Markup"));
	Btn_Markup0 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup0"), TEXT("+%0"), FLinearColor(0.25f, 0.45f, 0.65f, 1.f));
	Btn_Markup15 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup15"), TEXT("+%15"), FLinearColor(0.65f, 0.50f, 0.15f, 1.f));
	Btn_Markup30 = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Markup30"), TEXT("+%25 (Riskli)"), FLinearColor(0.75f, 0.25f, 0.20f, 1.f));
	for (UButton* B : { Btn_Markup0.Get(), Btn_Markup15.Get(), Btn_Markup30.Get() })
	{
		if (UHorizontalBoxSlot* HSlot = MarkupRow->AddChildToHorizontalBox(B))
		{
			HSlot->SetPadding(FMargin(4.f, 0.f));
			HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	FRocketYardUIBuilder::AddToVBox(Box, MarkupRow, 4.f);

	UHorizontalBox* SellRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_Sell"));
	Btn_SellToPersonal = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellToPersonal"), TEXT("Cebe Sat"), FLinearColor(0.70f, 0.45f, 0.15f, 1.f));
	Btn_SellToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellToVault"), TEXT("Ortak Kasaya Sat"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	for (UButton* B : { Btn_SellToPersonal.Get(), Btn_SellToVault.Get() })
	{
		if (UHorizontalBoxSlot* HSlot = SellRow->AddChildToHorizontalBox(B))
		{
			HSlot->SetPadding(FMargin(4.f, 0.f));
			HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	FRocketYardUIBuilder::AddToVBox(Box, SellRow, 4.f);

	// F5-03: pick one stash item and sell just one of it
	UHorizontalBox* ItemRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_Item"));
	Btn_PrevItem = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PrevItem"), TEXT("<"), FLinearColor(0.25f, 0.30f, 0.40f, 1.f));
	Txt_SelectedItem = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SelectedItem"), TEXT("Secili: -"), 14, FLinearColor(1.f, 0.95f, 0.8f, 1.f));
	Btn_NextItem = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_NextItem"), TEXT(">"), FLinearColor(0.25f, 0.30f, 0.40f, 1.f));
	if (UHorizontalBoxSlot* HSlot = ItemRow->AddChildToHorizontalBox(Btn_PrevItem)) { HSlot->SetPadding(FMargin(4.f, 0.f)); }
	if (UHorizontalBoxSlot* HSlot = ItemRow->AddChildToHorizontalBox(Txt_SelectedItem))
	{
		HSlot->SetPadding(FMargin(8.f, 0.f));
		HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		HSlot->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* HSlot = ItemRow->AddChildToHorizontalBox(Btn_NextItem)) { HSlot->SetPadding(FMargin(4.f, 0.f)); }
	FRocketYardUIBuilder::AddToVBox(Box, ItemRow, 4.f);

	UHorizontalBox* SellOneRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_SellOne"));
	Btn_SellOneToPersonal = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellOneToPersonal"), TEXT("Seciliden 1 Cebe Sat"), FLinearColor(0.55f, 0.38f, 0.15f, 1.f));
	Btn_SellOneToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SellOneToVault"), TEXT("Seciliden 1 Kasaya Sat"), FLinearColor(0.14f, 0.45f, 0.26f, 1.f));
	for (UButton* B : { Btn_SellOneToPersonal.Get(), Btn_SellOneToVault.Get() })
	{
		if (UHorizontalBoxSlot* HSlot = SellOneRow->AddChildToHorizontalBox(B))
		{
			HSlot->SetPadding(FMargin(4.f, 0.f));
			HSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	FRocketYardUIBuilder::AddToVBox(Box, SellOneRow, 4.f);

	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("Cep: $0"), 15, FLinearColor(1.f, 0.9f, 0.4f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_PersonalCash, 2.f);

	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 15, FLinearColor(0.4f, 1.f, 0.6f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SharedVault, 4.f);

	Btn_DepositHalfToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositHalfToVault"), TEXT("Ceptekinin Yarisini Kasaya At"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositHalfToVault, 3.f);

	Btn_DepositAllToVault = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_DepositAllToVault"), TEXT("Ceptekinin Hepsini Kasaya At"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_DepositAllToVault, 3.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 4.f);
}

void UWBP_NightBoatTradeBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_Markup0) Btn_Markup0->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup0Clicked);
	if (Btn_Markup15) Btn_Markup15->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup15Clicked);
	if (Btn_Markup30) Btn_Markup30->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup30Clicked);
	if (Btn_SellToPersonal) Btn_SellToPersonal->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToPersonalClicked);
	if (Btn_SellToVault) Btn_SellToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToVaultClicked);
	if (Btn_DepositHalfToVault) Btn_DepositHalfToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	if (Btn_DepositAllToVault) Btn_DepositAllToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	if (Btn_Close) Btn_Close->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);
	if (Btn_PrevItem) Btn_PrevItem->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandlePrevItemClicked);
	if (Btn_NextItem) Btn_NextItem->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleNextItemClicked);
	if (Btn_SellOneToPersonal) Btn_SellOneToPersonal->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellOneToPersonalClicked);
	if (Btn_SellOneToVault) Btn_SellOneToVault->OnClicked.AddDynamic(this, &UWBP_NightBoatTradeBase::HandleSellOneToVaultClicked);

	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(RY_TradeWindowTick); // F7-10
	Super::NativeTick(MyGeometry, InDeltaTime);

	// The sale happens on the server; show its effect as soon as it replicates
	RefreshTradeDisplay();

	const APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get());
	if (Boat && !Boat->bIsPresent)
	{
		CloseTradeUI();
	}
}

FReply UWBP_NightBoatTradeBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CloseTradeUI();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_NightBoatTradeBase::NativeDestruct()
{
	if (Btn_Markup0) Btn_Markup0->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup0Clicked);
	if (Btn_Markup15) Btn_Markup15->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup15Clicked);
	if (Btn_Markup30) Btn_Markup30->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleMarkup30Clicked);
	if (Btn_SellToPersonal) Btn_SellToPersonal->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToPersonalClicked);
	if (Btn_SellToVault) Btn_SellToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellToVaultClicked);
	if (Btn_DepositHalfToVault) Btn_DepositHalfToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositHalfClicked);
	if (Btn_DepositAllToVault) Btn_DepositAllToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleDepositAllClicked);
	if (Btn_Close) Btn_Close->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleCloseClicked);
	if (Btn_PrevItem) Btn_PrevItem->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandlePrevItemClicked);
	if (Btn_NextItem) Btn_NextItem->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleNextItemClicked);
	if (Btn_SellOneToPersonal) Btn_SellOneToPersonal->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellOneToPersonalClicked);
	if (Btn_SellOneToVault) Btn_SellOneToVault->OnClicked.RemoveDynamic(this, &UWBP_NightBoatTradeBase::HandleSellOneToVaultClicked);

	Super::NativeDestruct();
}

void UWBP_NightBoatTradeBase::InitWithBoat(AActor* PirateBoatActor, int32 InBaseOffer)
{
	ActiveBoatActor = PirateBoatActor;
	BaseOfferAmount = InBaseOffer;
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::SellStash(bool bSendToSharedVault)
{
	if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
	{
		if (APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
		{
			PC->Server_SellToNightBoat(Boat, bSendToSharedVault, SelectedMarkupPercent);
		}
	}
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::SellSelectedItem(bool bSendToSharedVault)
{
	APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>();
	APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get());
	if (PC && Boat && !SelectedItemId.IsNone())
	{
		FBoatSaleLine Line;
		Line.ItemId = SelectedItemId;
		Line.Quantity = 1;
		PC->Server_SellItemsToNightBoat(Boat, { Line }, bSendToSharedVault, SelectedMarkupPercent);
	}
	RefreshTradeDisplay();
}

TArray<FName> UWBP_NightBoatTradeBase::GetSellableItemIds() const
{
	TArray<FName> Ids;
	const APlayerController* PC = GetOwningPlayer();
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr)
	{
		for (const FInventoryItemData& Item : Stash->SecretStash)
		{
			if (APirateBoatBase::CanSellItemToBoat(Item))
			{
				Ids.AddUnique(Item.ItemId);
			}
		}
	}
	return Ids;
}

void UWBP_NightBoatTradeBase::StepSelectedItem(int32 Dir)
{
	const TArray<FName> Ids = GetSellableItemIds();
	if (Ids.Num() == 0)
	{
		SelectedItemId = NAME_None;
	}
	else
	{
		const int32 Cur = Ids.IndexOfByKey(SelectedItemId);
		SelectedItemId = Ids[((Cur == INDEX_NONE ? 0 : Cur + Dir) % Ids.Num() + Ids.Num()) % Ids.Num()];
	}
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::HandlePrevItemClicked() { StepSelectedItem(-1); }
void UWBP_NightBoatTradeBase::HandleNextItemClicked() { StepSelectedItem(1); }
void UWBP_NightBoatTradeBase::HandleSellOneToPersonalClicked() { SellSelectedItem(false); }
void UWBP_NightBoatTradeBase::HandleSellOneToVaultClicked() { SellSelectedItem(true); }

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

	if (const APirateBoatBase* OpenBoat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
	{
		const APlayerController* Seller = GetOwningPlayer();
		BaseOfferAmount = OpenBoat->CalculateTotalStashOffer(Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr);
	}

	if (Txt_BoatName)
	{
		// G-02: two boats can be at the pier: the window names the one it was opened at
		const APirateBoatBase* NamedBoat = Cast<APirateBoatBase>(ActiveBoatActor.Get());
		const FText BoatName = NamedBoat ? NamedBoat->GetBoatDisplayName() : FText::GetEmpty();
		if (!BoatName.IsEmpty())
		{
			TradeTexts.Set(Txt_BoatName, FString::Printf(TEXT("Aktif Tekne: %s (Teklif: $%d)"), *BoatName.ToString(), BaseOfferAmount));
		}
		else if (IslandState && !IslandState->ActiveNightBoatId.IsNone())
		{
			TradeTexts.Set(Txt_BoatName, FString::Printf(TEXT("Aktif Tekne: %s (Teklif: $%d)"), *IslandState->ActiveNightBoatName.ToString(), BaseOfferAmount));
		}
		else
		{
			TradeTexts.Set(Txt_BoatName, FString::Printf(TEXT("Gece Teknesi (Temel Teklif: $%d)"), BaseOfferAmount));
		}
	}

	if (Bar_Patience)
	{
		float PatiencePct = 1.f;
		if (APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get()))
		{
			const APlayerController* Owner = GetOwningPlayer();
			PatiencePct = Boat->MaxPatience > 0.f ? (Boat->GetPatienceFor(Owner ? Owner->PlayerState : nullptr) / Boat->MaxPatience) : 0.f; // F5-03: own patience
		}
		Bar_Patience->SetPercent(FMath::Clamp(PatiencePct, 0.f, 1.f));
	}

	if (Txt_SelectedItem)
	{
		// Keep the pick on an item the stash still holds
		const TArray<FName> Ids = GetSellableItemIds();
		if (!Ids.Contains(SelectedItemId))
		{
			SelectedItemId = Ids.Num() > 0 ? Ids[0] : NAME_None;
		}
		FString Line = TEXT("Secili: zulada satilacak mal yok");
		const APirateBoatBase* Boat = Cast<APirateBoatBase>(ActiveBoatActor.Get());
		const APlayerController* PC = GetOwningPlayer();
		const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		if (Boat && Stash && !SelectedItemId.IsNone())
		{
			const FInventoryItemData* Sample = Stash->SecretStash.FindByPredicate([this](const FInventoryItemData& Item) { return Item.ItemId == SelectedItemId; });
			const FString Name = (Sample && !Sample->DisplayName.IsEmpty()) ? Sample->DisplayName.ToString() : GetGoodsLabel(SelectedItemId);
			Line = FString::Printf(TEXT("Secili: %s x%d  ($%d / adet)"), *Name, Stash->CountItem(true, SelectedItemId),
				Sample ? Boat->GetBuyPriceForItem(Boat->GetBoatId(), *Sample) : 0);
		}
		TradeTexts.Set(Txt_SelectedItem, Line);
	}

	if (Txt_MarkupInfo)
	{
		TradeTexts.Set(Txt_MarkupInfo, FString::Printf(TEXT("Pazarlik Zammi: +%%%d"), FMath::RoundToInt(SelectedMarkupPercent)));
	}

	if (Txt_SharedVault)
	{
		const int32 VaultCoins = IslandState ? IslandState->SharedVaultCoins : 0;
		TradeTexts.Set(Txt_SharedVault, FString::Printf(TEXT("Ortak Kasa: $%d"), VaultCoins));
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
		TradeTexts.Set(Txt_PersonalCash, FString::Printf(TEXT("Cep: $%d"), PersonalCoins));
	}

	if (!bPriceComparisonBuilt)
	{
		BuildPriceComparison();
	}
}

void UWBP_NightBoatTradeBase::BuildPriceComparison()
{
	bPriceComparisonBuilt = true;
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
					PricePairs.Add(FString::Printf(TEXT("%s: $%d"), *GetGoodsLabel(Pair.Key), Pair.Value));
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
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_NightBoatTradeBase::SetMarkup(float NewMarkup)
{
	SelectedMarkupPercent = NewMarkup;
	RefreshTradeDisplay();
}

void UWBP_NightBoatTradeBase::HandleMarkup0Clicked() { SetMarkup(0.f); }
void UWBP_NightBoatTradeBase::HandleMarkup15Clicked() { SetMarkup(15.f); }
void UWBP_NightBoatTradeBase::HandleMarkup30Clicked() { SetMarkup(MaxMarkup); }
void UWBP_NightBoatTradeBase::HandleSellToPersonalClicked() { SellStash(false); }
void UWBP_NightBoatTradeBase::HandleSellToVaultClicked() { SellStash(true); }

void UWBP_NightBoatTradeBase::HandleDepositHalfClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				DepositToSharedVault(Stash->PersonalBlackMarketCoins / 2);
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

void UWBP_NightBoatTradeBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseTradeUI();
}
