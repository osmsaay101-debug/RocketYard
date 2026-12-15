// Window_Inventory: [TAB] inventory, drag & drop, drag ghost
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::BuildLayout_InventoryWindow(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 5. CENTER [TAB] INVENTORY OVERLAY (1:1 CONCEPT 2 BRUSHED STEEL & GLASS)
	// =========================================================================
	UBorder* InvBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InventoryBackdrop"));
	InvBackdrop->SetBrushColor(FLinearColor(0.02f, 0.03f, 0.04f, 0.28f));
	InvBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	InventoryOverlayRoot = InvBackdrop;
	if (UCanvasPanelSlot* BackSlot = Canvas->AddChildToCanvas(InvBackdrop))
	{
		BackSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		BackSlot->SetOffsets(FMargin(0.f));
		BackSlot->SetZOrder(10);
	}

	UBackgroundBlur* InvBlur = WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass(), TEXT("InventoryBlur"));
	InvBlur->SetBlurStrength(5.0f);
	InvBackdrop->AddChild(InvBlur);

	UOverlay* InvCenterAlign = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("InvCenterAlign"));
	InvBlur->AddChild(InvCenterAlign);

	// Outer Vertical Wrapper: Main Iron-Brass Inventory Frame + Attached Bottom Trapezoid Tabs (ORTAK KASA / KISISEL)
	UVerticalBox* InvOuterStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvOuterStack"));
	if (UOverlaySlot* RimSlot = InvCenterAlign->AddChildToOverlay(InvOuterStack))
	{
		RimSlot->SetHorizontalAlignment(HAlign_Center);
		RimSlot->SetVerticalAlignment(VAlign_Center);
	}

	UVerticalBox* InvMainVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvMainVBox"));
	UOverlay* InvPaintedCard = WrapInRivetedPanel(TEXT("InvPaintedCard"), InvMainVBox, FMargin(26.f, 22.f), Tex_IB_PanelFrame);
	InvCardRoot = InvOuterStack;
	FRocketYardUIBuilder::AddToVBox(InvOuterStack, InvPaintedCard, 0.f, HAlign_Center);

	// Top Header: ENVANTER (centered, matching Concept C-2!)
	UTextBlock* InvTitleTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("InvTitleTxt"), TEXT("ENVANTER"), 22, Col_WarmCream);
	InvTitleTxt->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvTitleTxt, 8.f, HAlign_Center);

	// --- UPPER SECTION: SEPET / LEGAL (4x3 real painted T_UI_IB_SlotNormal tiles) ---
	UOverlay* LegalHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("LegalHdrOv"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, LegalHdrOv, 6.f);
	UImage* LegalHdrBg = MakeTexImage(WidgetTree, TEXT("LegalHdrBg"), Tex_IB_HeaderSteel, FVector2D(348.f, 36.f));
	if (UOverlaySlot* S = LegalHdrOv->AddChildToOverlay(LegalHdrBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Txt_LegalHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LegalHeaderCount"), TEXT("SEPET / LEGAL"), 15, Col_WarmCream);
	Txt_LegalHeaderCount->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = LegalHdrOv->AddChildToOverlay(Txt_LegalHeaderCount))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 6.f));
	}

	UUniformGridPanel* LegalGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("LegalGrid"));
	LegalGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, LegalGrid, 8.f, HAlign_Center);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxLegalSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("LegalCellSize_%d"), i));
		CellSize->SetWidthOverride(78.f);
		CellSize->SetHeightOverride(78.f);
		LegalGrid->AddChildToUniformGrid(CellSize, i / 4, i % 4);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("LegalCellOv_%d"), i));
		CellSize->AddChild(CellOverlay);

		UImage* CellBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("LegalCellBg_%d"), i), Tex_SlotNormal, FVector2D(78.f, 78.f));
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellBg))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}

		UImage* CellIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("LegalCellIcon_%d"), i));
		CellIcon->SetVisibility(ESlateVisibility::Collapsed);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellIcon))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(11.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellName_%d"), i), TEXT(""), 1, FLinearColor::Transparent);
		CellName->SetVisibility(ESlateVisibility::Collapsed);

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellQty_%d"), i), TEXT(""), 14, Col_WarmCream);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 8.f, 5.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		LegalSlots.Add(SlotW);
	}

	// --- LOWER SECTION: GIZLI ZULA (Crimson Diagonal-Striped Header + 4-col Recessed Maroon Slots) ---
	UOverlay* SecretHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("SecretHdrOv"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, SecretHdrOv, 6.f);
	UImage* SecretHdrBg = MakeTexImage(WidgetTree, TEXT("SecretHdrBg"), Tex_IB_HeaderCrimson, FVector2D(348.f, 36.f));
	if (UOverlaySlot* S = SecretHdrOv->AddChildToOverlay(SecretHdrBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Txt_ContrabandHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ContrabandHeaderCount"), TEXT("GIZLI ZULA"), 15, Col_WarmCream);
	Txt_ContrabandHeaderCount->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = SecretHdrOv->AddChildToOverlay(Txt_ContrabandHeaderCount))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 6.f));
	}

	UUniformGridPanel* ContrabandGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("ContrabandGrid"));
	ContrabandGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, ContrabandGrid, 4.f, HAlign_Center);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxContrabandSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SecretCellSize_%d"), i));
		CellSize->SetWidthOverride(78.f);
		CellSize->SetHeightOverride(78.f);
		ContrabandGrid->AddChildToUniformGrid(CellSize, i / 4, i % 4);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("SecretCellOv_%d"), i));
		CellSize->AddChild(CellOverlay);

		UImage* CellBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("SecretCellBg_%d"), i), Tex_PocketContraband, FVector2D(78.f, 78.f));
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellBg))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}

		UImage* CellIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("SecretCellIcon_%d"), i));
		CellIcon->SetVisibility(ESlateVisibility::Collapsed);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellIcon))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(11.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellName_%d"), i), TEXT(""), 1, FLinearColor::Transparent);
		CellName->SetVisibility(ESlateVisibility::Collapsed);

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellQty_%d"), i), TEXT(""), 14, Col_WarmCream);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 8.f, 5.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		ContrabandSlots.Add(SlotW);
	}

	// (Clean concept look — no verbose control hint text inside inventory)

	// --- ATTACHED BOTTOM TRAPEZOID TABS: ORTAK KASA | KISISEL (matching Concept C-2!) ---
	UHorizontalBox* BottomTabsRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvBottomTabsRow"));
	if (UVerticalBoxSlot* TS = InvOuterStack->AddChildToVerticalBox(BottomTabsRow))
	{
		TS->SetHorizontalAlignment(HAlign_Center);
		TS->SetPadding(FMargin(0.f, -5.f, 0.f, 0.f));
	}

	// Left Trapezoid Tab: ORTAK KASA
	UOverlay* VaultTabOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("VaultTabOv"));
	if (UHorizontalBoxSlot* S = BottomTabsRow->AddChildToHorizontalBox(VaultTabOv))
	{
		S->SetPadding(FMargin(0.f, 0.f, 4.f, 0.f));
	}
	UImage* VaultTabBg = MakeTexImage(WidgetTree, TEXT("VaultTabBg"), Tex_IB_TabPlate, FVector2D(188.f, 44.f));
	if (UOverlaySlot* S = VaultTabOv->AddChildToOverlay(VaultTabBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UHorizontalBox* VaultContent = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("VaultContent"));
	if (UOverlaySlot* S = VaultTabOv->AddChildToOverlay(VaultContent))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(16.f, 4.f));
	}
	UImage* SafeIc = MakeTexImage(WidgetTree, TEXT("Img_SafeIcon"), Tex_IconSafe, FVector2D(22.f, 22.f));
	if (UHorizontalBoxSlot* S = VaultContent->AddChildToHorizontalBox(SafeIc))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}
	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("ORTAK KASA: $0"), 13, Col_WarmCream);
	if (UHorizontalBoxSlot* S = VaultContent->AddChildToHorizontalBox(Txt_SharedVault))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Right Trapezoid Tab: KISISEL PARA
	UOverlay* CashTabOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("CashTabOv"));
	BottomTabsRow->AddChildToHorizontalBox(CashTabOv);
	UImage* CashTabBg = MakeTexImage(WidgetTree, TEXT("CashTabBg"), Tex_IB_TabPlate, FVector2D(168.f, 44.f));
	if (UOverlaySlot* S = CashTabOv->AddChildToOverlay(CashTabBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UHorizontalBox* CashContent = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("CashContent"));
	if (UOverlaySlot* S = CashTabOv->AddChildToOverlay(CashContent))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(16.f, 4.f));
	}
	UImage* CoinIc = MakeTexImage(WidgetTree, TEXT("Img_CoinIcon"), Tex_IconCoin, FVector2D(22.f, 22.f));
	if (UHorizontalBoxSlot* S = CashContent->AddChildToHorizontalBox(CoinIc))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}
	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("KISISEL: $0"), 13, Col_MustardGold);
	if (UHorizontalBoxSlot* S = CashContent->AddChildToHorizontalBox(Txt_PersonalCash))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Antique-Brass Riveted [YUKSELTMELER] Button right below Inventory tabs

	UButton* BtnOpenUpgrades = MakeBrassActionBtn(TEXT("Btn_InvOpenUpgrades"), TEXT("YUKSELTMELER"), 15, 42.f);
	BtnOpenUpgrades->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleOpenUpgradesFromInvClicked);
	if (UVerticalBoxSlot* US = InvOuterStack->AddChildToVerticalBox(BtnOpenUpgrades))
	{
		US->SetHorizontalAlignment(HAlign_Center);
		US->SetPadding(FMargin(0.f, 8.f, 0.f, 0.f));
	}

	// Keep hidden pointers valid for IslandState updates
	Txt_ActiveNightBoat = nullptr;
	Bar_RocketProgress = nullptr;
}

void UWBP_MainHUDBase::BuildLayout_DragGhost(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 7. FLOATING DRAG / SPLIT-HOLD GHOST ICON
	// =========================================================================
	DragGhostRoot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("DragGhostRoot"));
	DragGhostRoot->SetBrushColor(FLinearColor(0.12f, 0.10f, 0.08f, 0.88f));
	DragGhostRoot->SetPadding(FMargin(6.f));
	DragGhostRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* GhostSlot = Canvas->AddChildToCanvas(DragGhostRoot))
	{
		GhostSlot->SetAnchors(FAnchors(0.f, 0.f, 0.f, 0.f));
		GhostSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		GhostSlot->SetAutoSize(true);
		GhostSlot->SetZOrder(40);
	}

	UVerticalBox* GhostVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("DragGhostVBox"));
	DragGhostRoot->AddChild(GhostVBox);

	UOverlay* GhostIconOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("DragGhostIconOv"));
	FRocketYardUIBuilder::AddToVBox(GhostVBox, GhostIconOv, 0.f);

	DragGhostIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("DragGhostIcon"));
	if (UOverlaySlot* S = GhostIconOv->AddChildToOverlay(DragGhostIcon))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	DragGhostQty = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("DragGhostQty"), TEXT("x1"), 13, Col_MustardGold);
	if (UOverlaySlot* S = GhostIconOv->AddChildToOverlay(DragGhostQty))
	{
		S->SetHorizontalAlignment(HAlign_Right);
		S->SetVerticalAlignment(VAlign_Bottom);
	}

	DragGhostHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("DragGhostHint"), TEXT(""), 10, Col_FadedRed);
	DragGhostHint->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(GhostVBox, DragGhostHint, 2.f);
}

bool UWBP_MainHUDBase::FindSlotUnderScreenPos(const FVector2D& ScreenPos, bool& OutIsContraband, int32& OutSlotIndex) const
{
	for (int32 i = 0; i < LegalSlots.Num(); ++i)
	{
		if (LegalSlots[i].RootWidget && LegalSlots[i].RootWidget->GetCachedGeometry().IsUnderLocation(ScreenPos))
		{
			OutIsContraband = false;
			OutSlotIndex = i;
			return true;
		}
	}
	for (int32 i = 0; i < ContrabandSlots.Num(); ++i)
	{
		if (ContrabandSlots[i].RootWidget && ContrabandSlots[i].RootWidget->GetCachedGeometry().IsUnderLocation(ScreenPos))
		{
			OutIsContraband = true;
			OutSlotIndex = i;
			return true;
		}
	}
	return false;
}

bool UWBP_MainHUDBase::IsScreenPosInsideInventoryCard(const FVector2D& ScreenPos) const
{
	return InvCardRoot && InvCardRoot->GetCachedGeometry().IsUnderLocation(ScreenPos);
}

void UWBP_MainHUDBase::StartDraggingStack(bool bIsContraband, int32 SlotIndex, int32 Quantity, const FInventoryItemData& Item, bool bHoldMode, const FVector2D& ScreenPos)
{
	bIsDraggingItem = true;
	bDragIsClickHoldMode = bHoldMode;
	bHasMovedBeyondClickThreshold = bHoldMode;
	DragStartScreenPos = ScreenPos;
	DraggedItemSnapshot = Item;
	bDragSourceContraband = bIsContraband;
	DragSourceSlot = SlotIndex;
	DragQuantity = FMath::Max(1, Quantity);

	if (DragGhostIcon)
	{
		if (UTexture2D* IconTex = ResolveItemIcon(Item))
		{
			FSlateBrush Brush;
			Brush.SetResourceObject(IconTex);
			Brush.ImageSize = FVector2D(52.f, 52.f);
			Brush.DrawAs = ESlateBrushDrawType::Image;
			DragGhostIcon->SetBrush(Brush);
		}
	}
	if (DragGhostQty)
	{
		DragGhostQty->SetText(FText::FromString(FString::Printf(TEXT("x%d"), DragQuantity)));
	}
	if (DragGhostRoot)
	{
		DragGhostRoot->SetVisibility(bHoldMode ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}
	if (bHoldMode)
	{
		UpdateDragGhostPosition(ScreenPos);
	}
}

void UWBP_MainHUDBase::UpdateDragGhostPosition(const FVector2D& ScreenPos)
{
	if (!DragGhostRoot || !bIsDraggingItem)
	{
		return;
	}

	const FVector2D LocalPos = GetCachedGeometry().AbsoluteToLocal(ScreenPos);
	if (UCanvasPanelSlot* GhostSlot = Cast<UCanvasPanelSlot>(DragGhostRoot->Slot))
	{
		GhostSlot->SetPosition(LocalPos);
	}

	if (DragGhostHint)
	{
		const bool bOutside = !IsScreenPosInsideInventoryCard(ScreenPos);
		DragGhostHint->SetText(bOutside
			? FText::FromString(TEXT("YERE BIRAK"))
			: (bDragIsClickHoldMode ? FText::FromString(TEXT("YUVAYA TIKLA")) : FText::GetEmpty()));
		DragGhostHint->SetColorAndOpacity(FSlateColor(bOutside ? Col_FadedRed : Col_RocketTeal));
	}
}

void UWBP_MainHUDBase::CompleteDragAtScreenPos(const FVector2D& ScreenPos)
{
	if (!bIsDraggingItem)
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash();
	bool bTargetContraband = false;
	int32 TargetSlot = -1;
	const bool bHitSlot = FindSlotUnderScreenPos(ScreenPos, bTargetContraband, TargetSlot);

	// Detect quick Left-Click (without drag) on a Fish in LegalBasket -> open Gut Fish menu!
	const bool bIsQuickClickSameSlot = !bDragIsClickHoldMode && !bHasMovedBeyondClickThreshold
		&& FVector2D::Distance(ScreenPos, DragStartScreenPos) <= 10.f
		&& bHitSlot && !bDragSourceContraband && !bTargetContraband && TargetSlot == DragSourceSlot;

	if (bIsQuickClickSameSlot)
	{
		const FString IdLow = DraggedItemSnapshot.ItemId.ToString().ToLower();
		const FString NameLow = DraggedItemSnapshot.DisplayName.ToString().ToLower();
		const bool bIsStuffedFish = (IdLow == TEXT("stuffedfish") || DraggedItemSnapshot.HiddenContrabandId != NAME_None);
		const bool bIsWholeFish = (IdLow == TEXT("fish") || NameLow.Contains(TEXT("uskumru")) || NameLow.Contains(TEXT("mercan")))
			&& !IdLow.Contains(TEXT("fishmeat"));
		if (bIsWholeFish || bIsStuffedFish)
		{
			const int32 ClickedSlot = DragSourceSlot;
			const FInventoryItemData ClickedItem = DraggedItemSnapshot;
			CancelActiveDrag();
			OpenFishActionPopup(ClickedSlot, ClickedItem);
			return;
		}
	}

	if (Stash)
	{
		if (bHitSlot)
		{
			if (bTargetContraband == bDragSourceContraband && TargetSlot != DragSourceSlot)
			{
				Stash->Server_MoveOrSplitItem(bDragSourceContraband, DragSourceSlot, TargetSlot, DragQuantity);
			}
		}
		else if (!IsScreenPosInsideInventoryCard(ScreenPos))
		{
			Stash->Server_DropItemFromSlot(bDragSourceContraband, DragSourceSlot, DragQuantity);
		}
	}

	CancelActiveDrag();
	if (Stash)
	{
		RefreshInventoryGrid(Stash);
	}
}

void UWBP_MainHUDBase::CancelActiveDrag()
{
	bIsDraggingItem = false;
	bDragIsClickHoldMode = false;
	bHasMovedBeyondClickThreshold = false;
	DragSourceSlot = -1;
	DragQuantity = 0;
	if (DragGhostRoot)
	{
		DragGhostRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UWBP_MainHUDBase::ToggleInventoryOverlay()
{
	SetInventoryOpen(!bIsInventoryOpen);
}

void UWBP_MainHUDBase::SetInventoryOpen(bool bOpen)
{
	bIsInventoryOpen = bOpen;

	if (!bIsInventoryOpen)
	{
		CancelActiveDrag();
		CloseSplitPopup();
		CloseFishActionPopup();
	}

	if (InventoryOverlayRoot)
	{
		InventoryOverlayRoot->SetVisibility(bIsInventoryOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
	if (CrosshairDot)
	{
		CrosshairDot->SetVisibility(bIsInventoryOpen ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (bIsInventoryOpen)
		{
			if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
			{
				RefreshInventoryGrid(Stash);
			}
			FInputModeGameAndUI Mode;
			Mode.SetWidgetToFocus(TakeWidget());
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			PC->SetInputMode(Mode);
			PC->SetShowMouseCursor(true);
		}
		else
		{
			PC->SetInputMode(FInputModeGameOnly());
			PC->SetShowMouseCursor(false);
		}
	}
}

void UWBP_MainHUDBase::HandleCloseInventoryClicked()
{
	SetInventoryOpen(false);
}

UTexture2D* UWBP_MainHUDBase::ResolveItemIcon(const FInventoryItemData& Item) const
{
	const FString IdLower = Item.ItemId.ToString().ToLower();
	const FString NameLower = Item.DisplayName.ToString().ToLower();

	if (IdLower.Contains(TEXT("wood")) || IdLower.Contains(TEXT("log")) || NameLower.Contains(TEXT("odun")))
	{
		return Tex_IconWood;
	}
	if (IdLower.Contains(TEXT("metalsupport")) || NameLower.Contains(TEXT("metal destek")))
	{
		return Tex_IconMetalSupport;
	}
	if (IdLower.Contains(TEXT("tallow")) || NameLower.Contains(TEXT("ic yagi")))
	{
		return Tex_IconTallow;
	}
	if (IdLower.Contains(TEXT("boot")) || NameLower.Contains(TEXT("cizme")))
	{
		return Tex_IconYellowBoot;
	}
	if (IdLower.Contains(TEXT("necklace")) || NameLower.Contains(TEXT("kolye")))
	{
		return Tex_IconGoldNecklace;
	}
	if (IdLower.Contains(TEXT("ironore")) || IdLower.Contains(TEXT("iron")) || NameLower.Contains(TEXT("demir")))
	{
		return Tex_IconIronOre;
	}
	if (IdLower.Contains(TEXT("stone")) || IdLower.Contains(TEXT("rock")) || IdLower.Contains(TEXT("ore")) || NameLower.Contains(TEXT("tas")))
	{
		return Tex_IconStone;
	}
	if (IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("corn")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman")) || NameLower.Contains(TEXT("misir")) || NameLower.Contains(TEXT("bugday")))
	{
		return Tex_IconHay;
	}
	if (IdLower.Contains(TEXT("fishmeat")) || NameLower.Contains(TEXT("balik eti")))
	{
		return Tex_IconFishMeat;
	}
	if (IdLower.Contains(TEXT("fish")) || NameLower.Contains(TEXT("balik")))
	{
		return Tex_IconFish;
	}
	if (IdLower.Contains(TEXT("diamond")) || NameLower.Contains(TEXT("elmas")))
	{
		return Tex_IconDiamond;
	}
	if (IdLower.Contains(TEXT("ruby")) || NameLower.Contains(TEXT("yakut")))
	{
		return Tex_IconRuby;
	}
	if (IdLower.Contains(TEXT("watch")) || IdLower.Contains(TEXT("gold")) || IdLower.Contains(TEXT("smuggl")) || Item.Category == EItemCategory::Contraband)
	{
		return Tex_IconGoldWatch;
	}
	return Tex_IconStone;
}

void UWBP_MainHUDBase::RefreshInventoryGrid(UCOMP_PrisonerStash* Stash)
{
	if (!Stash)
	{
		return;
	}

	auto PopulateSlots = [this, Stash](bool bIsContraband, TArray<FInventorySlotWidgets>& Slots, bool bShowValue) -> int32
	{
		const TArray<FInventoryItemData>& Items = bIsContraband ? Stash->SecretStash : Stash->LegalBasket;
		int32 TotalCount = 0;
		for (const FInventoryItemData& It : Items)
		{
			TotalCount += FMath::Max(1, It.Quantity);
		}

		for (int32 i = 0; i < Slots.Num(); ++i)
		{
			FInventorySlotWidgets& W = Slots[i];
			const FInventoryItemData* Item = Stash->FindItemAtSlot(bIsContraband, i);
			if (Item)
			{
				if (W.IconImage)
				{
					if (UTexture2D* IconTex = ResolveItemIcon(*Item))
					{
						FSlateBrush Brush;
						Brush.SetResourceObject(IconTex);
						Brush.ImageSize = FVector2D(52.f, 52.f);
						Brush.DrawAs = ESlateBrushDrawType::Image;
						W.IconImage->SetBrush(Brush);
					}
					W.IconImage->SetVisibility(ESlateVisibility::Visible);
				}
				if (W.NameText)
				{
					FString Label = Item->DisplayName.IsEmpty() ? Item->ItemId.ToString() : Item->DisplayName.ToString();
					if (Label.Len() > 11)
					{
						Label = Label.Left(10) + TEXT(".");
					}
					W.NameText->SetText(FText::FromString(Label));
				}
				if (W.QtyText)
				{
					const int32 Qty = FMath::Max(1, Item->Quantity);
					const FString QtyStr = (bShowValue && Item->BaseValue > 0 && Qty == 1)
						? FString::Printf(TEXT("$%d"), Item->BaseValue)
						: FString::Printf(TEXT("x%d"), Qty);
					W.QtyText->SetText(FText::FromString(QtyStr));
				}
			}
			else
			{
				if (W.IconImage) W.IconImage->SetVisibility(ESlateVisibility::Collapsed);
				if (W.NameText)  W.NameText->SetText(FText::GetEmpty());
				if (W.QtyText)   W.QtyText->SetText(FText::GetEmpty());
			}
		}
		return TotalCount;
	};

	const int32 LegalTotal = PopulateSlots(false, LegalSlots, false);
	const int32 SecretTotal = PopulateSlots(true, ContrabandSlots, true);

	if (Txt_LegalHeaderCount)
	{
		Txt_LegalHeaderCount->SetText(FText::FromString(FString::Printf(TEXT("SEPET / LEGAL  (%d)"), LegalTotal)));
	}
	if (Txt_ContrabandHeaderCount)
	{
		Txt_ContrabandHeaderCount->SetText(FText::FromString(FString::Printf(TEXT("GIZLI ZULA / KACAK  (%d)"), SecretTotal)));
	}
}
