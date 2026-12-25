// Inventory pop-up: split quantity
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::BuildLayout_SplitPopup(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 6. CTRL + CLICK SPLIT QUANTITY POPUP
	// =========================================================================
	SplitPopupRoot = FRocketYardUIBuilder::MakeDarkPanel(WidgetTree, TEXT("SplitPopupRoot"));
	SplitPopupRoot->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::PanelFill, 1.f), RYStyle::GlassRim, 16.f, 1.5f)); // lies on the bag: nothing shows through
	SplitPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* SplitSlot = Canvas->AddChildToCanvas(SplitPopupRoot))
	{
		SplitSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		SplitSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		SplitSlot->SetPosition(FVector2D(0.f, 0.f));
		SplitSlot->SetAutoSize(true);
		SplitSlot->SetZOrder(25);
	}

	UVerticalBox* SplitVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SplitPopupVBox"));
	SplitPopupRoot->AddChild(SplitVBox);

	Txt_SplitTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SplitTitle"), TEXT("ADET SEÇ"), 15, Col_WarmCream);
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
	Slider_SplitAmount->SetSliderBarColor(RYStyle::GlassRim);
	Slider_SplitAmount->SetSliderHandleColor(RYStyle::Accent);
	SliderBox->AddChild(Slider_SplitAmount);

	UButton* PlusBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitPlus"), TEXT(" + "), Col_SteelRim);
	PlusBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitPlusClicked);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(PlusBtn))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(8.f, 0.f, 8.f, 0.f));
	}

	UButton* HalfBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitHalf"), TEXT("YARISI"));
	HalfBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitHalfClicked);
	if (UHorizontalBoxSlot* S = SliderRow->AddChildToHorizontalBox(HalfBtn))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Action Buttons Row
	UHorizontalBox* ActionRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SplitActionRow"));
	FRocketYardUIBuilder::AddToVBox(SplitVBox, ActionRow, 8.f);

	UButton* PickBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitPickUp"), TEXT("YUVAYA KOY"), RYStyle::Accent);
	PickBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitPickUpClicked);
	if (UHorizontalBoxSlot* S = ActionRow->AddChildToHorizontalBox(PickBtn))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	UButton* DropBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitDrop"), TEXT("YERE BIRAK"), RYStyle::BadFill);
	DropBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitDropClicked);
	if (UHorizontalBoxSlot* S = ActionRow->AddChildToHorizontalBox(DropBtn))
	{
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}

	UButton* CancelBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SplitCancel"), TEXT("İPTAL"), Col_SteelRim);
	CancelBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSplitCancelClicked);
	ActionRow->AddChildToHorizontalBox(CancelBtn);
}

void UWBP_MainHUDBase::OpenSplitPopup(int32 SlotIndex, const FInventoryItemData& Item)
{
	CancelActiveDrag();

	bIsSplitPopupOpen = true;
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
		Txt_SplitTitle->SetText(FText::FromString(FString::Printf(TEXT("ADET SEÇ: %s"), *Label)));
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
	const int32 SourceSlot = SplitSourceSlot;
	const int32 Qty = SplitSelectedQuantity;
	const FInventoryItemData ItemCopy = SplitSourceItemData;
	CloseSplitPopup();

	const FVector2D CursorPos = FSlateApplication::IsInitialized()
		? FSlateApplication::Get().GetCursorPos()
		: FVector2D::ZeroVector;
	StartDraggingStack(SourceSlot, Qty, ItemCopy, true, CursorPos);
}

void UWBP_MainHUDBase::HandleSplitDropClicked()
{
	if (!bIsSplitPopupOpen || SplitSourceSlot < 0)
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
	{
		Stash->Server_DropItemFromSlot(SplitSourceSlot, SplitSelectedQuantity);
		RefreshInventoryGrid(Stash);
	}
	CloseSplitPopup();
}

void UWBP_MainHUDBase::HandleSplitCancelClicked()
{
	CloseSplitPopup();
}
