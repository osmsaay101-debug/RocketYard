// Inventory pop-ups: split quantity, fish gutting
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::BuildLayout_SplitPopup(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 6. CTRL + CLICK SPLIT QUANTITY POPUP
	// =========================================================================
	SplitPopupRoot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SplitPopupRoot"));
	SplitPopupRoot->SetBrushColor(Col_MustardGold);
	SplitPopupRoot->SetPadding(FMargin(3.f));
	SplitPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* SplitSlot = Canvas->AddChildToCanvas(SplitPopupRoot))
	{
		SplitSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		SplitSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		SplitSlot->SetPosition(FVector2D(0.f, 0.f));
		SplitSlot->SetAutoSize(true);
		SplitSlot->SetZOrder(25);
	}

	UBorder* SplitInner = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SplitPopupInner"));
	SplitInner->SetBrushColor(Col_ScrapCard);
	SplitInner->SetPadding(FMargin(18.f, 14.f));
	SplitPopupRoot->AddChild(SplitInner);

	UVerticalBox* SplitVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SplitPopupVBox"));
	SplitInner->AddChild(SplitVBox);

	Txt_SplitTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SplitTitle"), TEXT("ADET SEC"), 15, Col_WarmCream);
	Txt_SplitTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(SplitVBox, Txt_SplitTitle, 4.f);

	Txt_SplitAmount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SplitAmount"), TEXT("1 / 1"), 22, Col_MustardGold);
	Txt_SplitAmount->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(SplitVBox, Txt_SplitAmount, 4.f);

	// Slider + Quick Step Buttons
	UHorizontalBox* SliderRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SplitSliderRow"));
	FRocketYardUIBuilder::AddToVBox(SplitVBox, SliderRow, 6.f);

	UButton* MinusBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitMinus"), TEXT(" - "), Col_SteelRim);
	MinusBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitMinusClicked);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(MinusBtn))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	USizeBox* SliderBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("SplitSliderBox"));
	SliderBox->SetWidthOverride(200.f);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(SliderBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	Slider_SplitAmount = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SplitAmount"));
	Slider_SplitAmount->SetMinValue(1.f);
	Slider_SplitAmount->SetMaxValue(10.f);
	Slider_SplitAmount->SetStepSize(1.f);
	Slider_SplitAmount->SetValue(1.f);
	Slider_SplitAmount->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitSliderChanged);
	SliderBox->AddChild(Slider_SplitAmount);

	UButton* PlusBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitPlus"), TEXT(" + "), Col_SteelRim);
	PlusBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitPlusClicked);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(PlusBtn))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(8.f, 0.f, 8.f, 0.f));
	}

	UButton* HalfBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitHalf"), TEXT("YARISI"), Col_ScrapOrange);
	HalfBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitHalfClicked);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(HalfBtn))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Action Buttons Row
	UHorizontalBox* ActionRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SplitActionRow"));
	FRocketYardUIBuilder::AddToVBox(SplitVBox, ActionRow, 8.f);

	UButton* PickBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitPickUp"), TEXT("YUVAYA KOY"), Col_RocketTeal);
	PickBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitPickUpClicked);
	if (UHorizontalBoxSlot* S = ActionRow->AddChildToHorizontalBox(PickBtn))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	UButton* DropBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitDrop"), TEXT("YERE BIRAK"), Col_FadedRed);
	DropBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitDropClicked);
	if (UHorizontalBoxSlot* S = ActionRow->AddChildToHorizontalBox(DropBtn))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	UButton* CancelBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitCancel"), TEXT("IPTAL"), Col_SteelRim);
	CancelBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitCancelClicked);
	ActionRow->AddChildToHorizontalBox(CancelBtn);
}

void UWBP_MainHUDBase::BuildLayout_FishPopup(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 6B. FISH GUTTING POPUP (LEFT-CLICK ON FISH IN INVENTORY)
	// =========================================================================
	FishPopupRoot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("FishPopupRoot"));
	FishPopupRoot->SetBrushColor(Col_MustardGold);
	FishPopupRoot->SetPadding(FMargin(3.f));
	FishPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* FishPopSlot = Canvas->AddChildToCanvas(FishPopupRoot))
	{
		FishPopSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		FishPopSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		FishPopSlot->SetPosition(FVector2D(0.f, 0.f));
		FishPopSlot->SetAutoSize(true);
		FishPopSlot->SetZOrder(26);
	}

	UBorder* FishPopInner = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("FishPopupInner"));
	FishPopInner->SetBrushColor(Col_ScrapCard);
	FishPopInner->SetPadding(FMargin(20.f, 16.f));
	FishPopupRoot->AddChild(FishPopInner);

	UVerticalBox* FishPopVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("FishPopupVBox"));
	FishPopInner->AddChild(FishPopVBox);

	Txt_FishPopupTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishPopupTitle"), TEXT("BALIK ISLEME"), 15, Col_WarmCream);
	Txt_FishPopupTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(FishPopVBox, Txt_FishPopupTitle, 4.f);

	Txt_FishPopupHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishPopupHint"), TEXT("Kazanim: +1 Ic Yagi  &  +1 Balik Eti"), 12, Col_MustardGold);
	Txt_FishPopupHint->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(FishPopVBox, Txt_FishPopupHint, 10.f);

	UHorizontalBox* FishBtnRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("FishPopupBtnRow"));
	FRocketYardUIBuilder::AddToVBox(FishPopVBox, FishBtnRow, 2.f);

	Btn_FishGut = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_FishGut"), TEXT("ICINI CIKAR"), Col_RocketTeal);
	Btn_FishGut->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleFishGutClicked);
	if (UHorizontalBoxSlot* S = FishBtnRow->AddChildToHorizontalBox(Btn_FishGut))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	Btn_FishHideContraband = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_FishHideContraband"), TEXT("KACAK GIZLE"), Col_ScrapOrange);
	Btn_FishHideContraband->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleFishHideContrabandClicked);
	Btn_FishHideContraband->SetVisibility(ESlateVisibility::Collapsed);
	if (UHorizontalBoxSlot* S = FishBtnRow->AddChildToHorizontalBox(Btn_FishHideContraband))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	Btn_FishExtractContraband = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_FishExtractContraband"), TEXT("BALIKTAN CIKAR"), Col_CashGreen);
	Btn_FishExtractContraband->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleFishExtractContrabandClicked);
	Btn_FishExtractContraband->SetVisibility(ESlateVisibility::Collapsed);
	if (UHorizontalBoxSlot* S = FishBtnRow->AddChildToHorizontalBox(Btn_FishExtractContraband))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	UButton* FishCancelBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_FishCancel"), TEXT("IPTAL"), Col_SteelRim);
	FishCancelBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleFishCancelClicked);
	FishBtnRow->AddChildToHorizontalBox(FishCancelBtn);
}

void UWBP_MainHUDBase::OpenFishActionPopup(int32 SlotIndex, const FInventoryItemData& Item)
{
	CancelActiveDrag();
	CloseSplitPopup();

	bIsFishPopupOpen = true;
	FishActionSlot = SlotIndex;
	FishActionItemData = Item;

	const bool bIsStuffed = (Item.HiddenContrabandId != NAME_None || Item.ItemId == FName(TEXT("StuffedFish")));
	UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash();
	const bool bHasContraband = (Stash && Stash->HasContraband());

	if (Txt_FishPopupTitle)
	{
		const FString Label = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
		Txt_FishPopupTitle->SetText(FText::FromString(bIsStuffed
			? FString::Printf(TEXT("DOLU BALIK: %s"), *Label)
			: FString::Printf(TEXT("BALIK ISLEME: %s"), *Label)));
	}
	if (Txt_FishPopupHint)
	{
		if (bIsStuffed)
		{
			const FString HiddenName = Item.HiddenContrabandName.IsEmpty()
				? Item.HiddenContrabandId.ToString()
				: Item.HiddenContrabandName.ToString();
			Txt_FishPopupHint->SetText(FText::FromString(FString::Printf(
				TEXT("Icinde gizli: %s (X-Ray'den temiz gecer!)"), *HiddenName)));
		}
		else if (bHasContraband)
		{
			Txt_FishPopupHint->SetText(FText::FromString(
				TEXT("Icini cikar (+1 Ic Yagi, +1 Balik Eti) veya Kacak Esyayi Baliga Gizle!")));
		}
		else
		{
			Txt_FishPopupHint->SetText(FText::FromString(TEXT("Kazanim: +1 Ic Yagi  &  +1 Balik Eti")));
		}
	}

	if (Btn_FishGut)
	{
		Btn_FishGut->SetVisibility(bIsStuffed ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
	}
	if (Btn_FishHideContraband)
	{
		Btn_FishHideContraband->SetVisibility((!bIsStuffed && bHasContraband) ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
	if (Btn_FishExtractContraband)
	{
		Btn_FishExtractContraband->SetVisibility(bIsStuffed ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}

	if (FishPopupRoot)
	{
		FishPopupRoot->SetVisibility(ESlateVisibility::Visible);
	}
}

void UWBP_MainHUDBase::CloseFishActionPopup()
{
	bIsFishPopupOpen = false;
	FishActionSlot = -1;
	if (FishPopupRoot)
	{
		FishPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UWBP_MainHUDBase::HandleFishGutClicked()
{
	if (!bIsFishPopupOpen || FishActionSlot < 0)
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
	{
		Stash->Server_GutFishFromSlot(FishActionSlot);
		RefreshInventoryGrid(Stash);
	}
	CloseFishActionPopup();
}

void UWBP_MainHUDBase::HandleFishHideContrabandClicked()
{
	if (!bIsFishPopupOpen || FishActionSlot < 0)
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
	{
		Stash->Server_HideContrabandInFish(FishActionSlot);
		RefreshInventoryGrid(Stash);
	}
	CloseFishActionPopup();
}

void UWBP_MainHUDBase::HandleFishExtractContrabandClicked()
{
	if (!bIsFishPopupOpen || FishActionSlot < 0)
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
	{
		Stash->Server_ExtractContrabandFromFish(FishActionSlot);
		RefreshInventoryGrid(Stash);
	}
	CloseFishActionPopup();
}

void UWBP_MainHUDBase::HandleFishCancelClicked()
{
	CloseFishActionPopup();
}

void UWBP_MainHUDBase::OpenSplitPopup(bool bIsContraband, int32 SlotIndex, const FInventoryItemData& Item)
{
	CancelActiveDrag();

	bIsSplitPopupOpen = true;
	bSplitSourceContraband = bIsContraband;
	SplitSourceSlot = SlotIndex;
	SplitSourceItemData = Item;
	SplitMaxQuantity = FMath::Max(1, Item.Quantity);
	SplitSelectedQuantity = FMath::Max(1, SplitMaxQuantity / 2);

	if (Slider_SplitAmount)
	{
		Slider_SplitAmount->SetMinValue(1.f);
		Slider_SplitAmount->SetMaxValue(static_cast<float>(FMath::Max(1, SplitMaxQuantity)));
		Slider_SplitAmount->SetStepSize(1.f);
		Slider_SplitAmount->SetValue(static_cast<float>(SplitSelectedQuantity));
	}

	UpdateSplitPopupLabels();

	if (SplitPopupRoot)
	{
		SplitPopupRoot->SetVisibility(ESlateVisibility::Visible);
	}
}

void UWBP_MainHUDBase::CloseSplitPopup()
{
	bIsSplitPopupOpen = false;
	SplitSourceSlot = -1;
	if (SplitPopupRoot)
	{
		SplitPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UWBP_MainHUDBase::UpdateSplitPopupLabels()
{
	if (Txt_SplitTitle)
	{
		const FString Label = SplitSourceItemData.DisplayName.IsEmpty()
			? SplitSourceItemData.ItemId.ToString()
			: SplitSourceItemData.DisplayName.ToString();
		Txt_SplitTitle->SetText(FText::FromString(FString::Printf(TEXT("ADET SEC: %s"), *Label)));
	}
	if (Txt_SplitAmount)
	{
		Txt_SplitAmount->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), SplitSelectedQuantity, SplitMaxQuantity)));
	}
}

void UWBP_MainHUDBase::HandleSplitSliderChanged(float NewValue)
{
	SplitSelectedQuantity = FMath::Clamp(FMath::RoundToInt(NewValue), 1, SplitMaxQuantity);
	UpdateSplitPopupLabels();
}

void UWBP_MainHUDBase::HandleSplitMinusClicked()
{
	SplitSelectedQuantity = FMath::Clamp(SplitSelectedQuantity - 1, 1, SplitMaxQuantity);
	if (Slider_SplitAmount) Slider_SplitAmount->SetValue(static_cast<float>(SplitSelectedQuantity));
	UpdateSplitPopupLabels();
}

void UWBP_MainHUDBase::HandleSplitPlusClicked()
{
	SplitSelectedQuantity = FMath::Clamp(SplitSelectedQuantity + 1, 1, SplitMaxQuantity);
	if (Slider_SplitAmount) Slider_SplitAmount->SetValue(static_cast<float>(SplitSelectedQuantity));
	UpdateSplitPopupLabels();
}

void UWBP_MainHUDBase::HandleSplitHalfClicked()
{
	SplitSelectedQuantity = FMath::Clamp(FMath::Max(1, SplitMaxQuantity / 2), 1, SplitMaxQuantity);
	if (Slider_SplitAmount) Slider_SplitAmount->SetValue(static_cast<float>(SplitSelectedQuantity));
	UpdateSplitPopupLabels();
}

void UWBP_MainHUDBase::HandleSplitPickUpClicked()
{
	if (!bIsSplitPopupOpen || SplitSourceSlot < 0)
	{
		return;
	}
	const bool bContraband = bSplitSourceContraband;
	const int32 SourceSlot = SplitSourceSlot;
	const int32 Qty = SplitSelectedQuantity;
	const FInventoryItemData ItemCopy = SplitSourceItemData;
	CloseSplitPopup();

	const FVector2D CursorPos = FSlateApplication::IsInitialized()
		? FSlateApplication::Get().GetCursorPos()
		: FVector2D::ZeroVector;
	StartDraggingStack(bContraband, SourceSlot, Qty, ItemCopy, true, CursorPos);
}

void UWBP_MainHUDBase::HandleSplitDropClicked()
{
	if (!bIsSplitPopupOpen || SplitSourceSlot < 0)
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
	{
		Stash->Server_DropItemFromSlot(bSplitSourceContraband, SplitSourceSlot, SplitSelectedQuantity);
		RefreshInventoryGrid(Stash);
	}
	CloseSplitPopup();
}

void UWBP_MainHUDBase::HandleSplitCancelClicked()
{
	CloseSplitPopup();
}
