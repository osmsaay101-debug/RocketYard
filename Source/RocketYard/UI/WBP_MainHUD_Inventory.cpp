// Window_Inventory: [TAB] inventory, drag & drop, drag ghost
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Components/ScaleBox.h"
#include "Core/RYTrade.h"
#include "Player/COMP_PrisonerTools.h"
#include "UI/RYKit.h"
#include "UI/TradeGoodsStage.h"

namespace
{
	// G-215: places in the bag, measured from the middle of the screen (Saved concept FINAL_2, 1920 x 1080). G-238: the whole bag is this
	// much smaller than the concept and sits lower, so that he still sees where he is; its letters are not made as small as that
	constexpr double BagSize = 0.62;
	const FVector2D BagMiddle(0.0, 130.0);
	/** From the bag's middle, in the concept's size */
	FVector2D InBag(double X, double Y) { return BagMiddle + FVector2D(X, Y) * BagSize; }
	constexpr double PocketAcross = 280.0;
	constexpr double PocketDown = -59.0;
	const FVector2D ToolSize(260.0, 420.0);
	constexpr double ToolDown = 410.0;  // of the tool's picture: where the pocket's upper edge crosses it
	const FVector2D BagLining(1068.0 * BagSize, 206.0 * BagSize); // make_ui_kit_g215.py, 'Bag': inside the seams of the lining. G-305: its slots share it

	/** How large the tool is drawn and how deep it is in its pocket */
	const FVector2D PocketFit[] = { FVector2D(1.0, 85.0), FVector2D(0.68, 78.0), FVector2D(1.0, 60.0), FVector2D(1.0, 12.0) };
	const TCHAR* const PocketTools[] = { TEXT("Pick"), TEXT("Axe"), TEXT("Rod"), TEXT("Lamp") }; // UCOMP_PrisonerTools::Pick ... Lamp
	const TCHAR* const PocketKeys[] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("T") };
}

void UWBP_MainHUDBase::BuildLayout_InventoryWindow(UCanvasPanel* Canvas)
{
	// 5. The belt bag [TAB]: the tools in its pockets, what he smuggles in its lining (G-215)
	UBorder* InvBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InventoryBackdrop"));
	InvBackdrop->SetBrushColor(RYStyle::WithAlpha(RYStyle::Dim, 0.18f)); // much lighter than a window's: the game goes on
	InvBackdrop->SetPadding(FMargin(0.f));
	InvBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	InventoryOverlayRoot = InvBackdrop;
	if (UCanvasPanelSlot* BackSlot = Canvas->AddChildToCanvas(InvBackdrop))
	{
		BackSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		BackSlot->SetOffsets(FMargin(0.f));
		BackSlot->SetZOrder(10);
	}
	UCanvasPanel* Page = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("InvPage"));
	InvBackdrop->AddChild(Page);

	// Size zero: as large as it is
	auto Put = [Page](UWidget* Child, const FVector2D& Middle, const FVector2D& Size = FVector2D::ZeroVector)
	{
		UCanvasPanelSlot* S = Page->AddChildToCanvas(Child);
		S->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetPosition(Middle);
		S->SetSize(Size);
		S->SetAutoSize(Size.IsZero());
	};
	auto PutPicture = [&](const FString& Name, const TCHAR* Kit, const FVector2D& Middle, const FVector2D& Size)
	{
		UImage* Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *Name);
		Img->SetBrush(RYKit::Picture(Kit, Size));
		Put(Img, Middle, Size);
		return Img;
	};

	UImage* Bag = PutPicture(TEXT("InvBag"), TEXT("Bag"), BagMiddle, FVector2D(1220.0, 690.0) * BagSize);
	InvCardRoot = Bag;
	BagPockets.Reset();
	for (int32 i = 0; i < UE_ARRAY_COUNT(PocketTools); ++i)
	{
		FBagPocket& Pocket = BagPockets.AddDefaulted_GetRef();
		const FVector2D At((i - 1.5) * PocketAcross, PocketDown);
		// the tool first, then the pocket over its lower end
		const double Edge = At.Y - 65.0;
		Pocket.Tool = PutPicture(FString::Printf(TEXT("InvTool_%d"), i), *FString::Printf(TEXT("Tool_%s1"), PocketTools[i]), InBag(At.X, Edge + PocketFit[i].Y + (ToolSize.Y * 0.5 - ToolDown) * PocketFit[i].X), ToolSize * PocketFit[i].X * BagSize);
		PutPicture(FString::Printf(TEXT("InvPocket_%d"), i), TEXT("Pocket"), InBag(At.X, At.Y), FVector2D(256.0, 154.0) * BagSize);
		Pocket.Key = RYKit::Key(WidgetTree, *FString::Printf(TEXT("InvKey_%d"), i), PocketKeys[i], 14);
		Put(Pocket.Key, InBag(At.X, At.Y + 30.0), FVector2D(45.0, 43.0));
		if (UCanvasPanelSlot* KeySlot = Cast<UCanvasPanelSlot>(Pocket.Key->Slot))
		{
			KeySlot->SetAutoSize(true); // G-246: his key can have a long name
		}
	}

	Put(RYKit::TapeLine(WidgetTree, TEXT("InvTitleTape"), TEXT("BEL ÇANTASI"), 17, -1.5f, TEXT("InvTitleTxt")), InBag(-330.0, -330.0), FVector2D(282.0, 53.0));
	UBorder* StashTape = RYKit::TapeLine(WidgetTree, TEXT("StashTitleTape"), TEXT("KAÇAK ZULA"), 13, 1.f, TEXT("Txt_ContrabandHeaderCount"));
	Put(StashTape, InBag(-420.0, 52.0), FVector2D(196.0, 41.0));

	UButton* Close = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, TEXT("Btn_InvCloseX"), TEXT("X"), 15, RYStyle::BadFill);
	Close->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleCloseInventoryClicked);
	Put(Close, InBag(595.0, -330.0), FVector2D(52.0, 48.0));

	// The more slots, the narrower they are
	UScaleBox* Fit = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), TEXT("ContrabandFit"));
	Fit->SetStretch(EStretch::ScaleToFit);
	Fit->SetStretchDirection(EStretchDirection::DownOnly);
	Put(Fit, InBag(0.0, 164.0), BagLining);
	BagGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("ContrabandGrid"));
	Fit->AddChild(BagGrid);
}

void UWBP_MainHUDBase::AddBagCell()
{
	const int32 i = ContrabandSlots.Num();
	USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SecretCellSize_%d"), i));
	CellSize->SetHeightOverride(BagLining.Y);
	BagGrid->AddChildToUniformGrid(CellSize, 0, i);

	UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("SecretCellOv_%d"), i));
	CellSize->AddChild(CellOverlay);

	if (i > 0)
	{
		// the seam between this slot and the one before
		const FVector2D SeamSize = FVector2D(24.0, 206.0) * BagSize;
		UImage* Seam = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("SecretCellSeam_%d"), i));
		Seam->SetBrush(RYKit::Picture(TEXT("Seam"), SeamSize));
		Seam->SetVisibility(ESlateVisibility::HitTestInvisible);
		Seam->SetRenderTranslation(FVector2D(-0.5 * SeamSize.X, 0.0));
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(Seam))
		{
			S->SetHorizontalAlignment(HAlign_Left);
			S->SetVerticalAlignment(VAlign_Center);
		}
	}

	UImage* CellIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("SecretCellIcon_%d"), i));
	CellIcon->SetVisibility(ESlateVisibility::Collapsed);
	if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellIcon))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	// G-237: what it is called, on the lower edge of the cell
	UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellName_%d"), i), FString(), 12, RYStyle::TextMain);
	CellName->SetAutoWrapText(false);
	CellName->SetJustification(ETextJustify::Center);
	CellName->SetVisibility(ESlateVisibility::Collapsed);
	UScaleBox* NameFit = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), *FString::Printf(TEXT("SecretCellNameFit_%d"), i));
	NameFit->SetStretch(EStretch::ScaleToFit);
	NameFit->SetStretchDirection(EStretchDirection::DownOnly); // a long name gets smaller
	NameFit->SetVisibility(ESlateVisibility::HitTestInvisible);
	NameFit->AddChild(CellName);
	if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(NameFit))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(6.f, 0.f, 6.f, 3.f));
	}

	UBorder* QtyTag = RYKit::PaperTag(WidgetTree, *FString::Printf(TEXT("SecretCellTag_%d"), i), FString(), 13, false, i % 2 ? 3.f : -3.f);
	QtyTag->SetVisibility(ESlateVisibility::Collapsed);
	if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(QtyTag))
	{
		S->SetHorizontalAlignment(HAlign_Right);
		S->SetVerticalAlignment(VAlign_Top);
		S->SetPadding(FMargin(0.f, 6.f, 4.f, 0.f));
	}

	FInventorySlotWidgets SlotW;
	SlotW.RootWidget = CellSize;
	SlotW.IconImage = CellIcon;
	SlotW.QtyText = Cast<UTextBlock>(QtyTag->GetContent());
	SlotW.NameText = CellName;
	ContrabandSlots.Add(SlotW);
}

void UWBP_MainHUDBase::ShowBagGoods(bool bShow)
{
	if (bShow && !BagStage)
	{
		BagStage = ATradeGoodsStage::SpawnFor(GetWorld());
	}
	else if (!bShow && BagStage)
	{
		BagStage->Destroy();
		BagStage = nullptr;
		for (FInventorySlotWidgets& W : ContrabandSlots)
		{
			W.IconImage->SetBrush(FSlateBrush()); // it showed the picture of this stage
		}
	}
}

void UWBP_MainHUDBase::RefreshBagPockets()
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	if (!Prisoner)
	{
		return;
	}
	for (int32 i = 0; i < BagPockets.Num(); ++i)
	{
		const bool bHas = Prisoner->GetToolsComponent()->HasTool(i);
		const bool bUsed = bHas && (i == UCOMP_PrisonerTools::Lamp ? Prisoner->IsFlashlightOn() : Prisoner->GetEquippedToolSlot() == i + 1);
		const FString Kit = FString::Printf(TEXT("Tool_%s%d"), PocketTools[i], UCOMP_PrisonerTools::GetModelNumber(Prisoner->GetToolLevel(i)));
		BagPockets[i].Tool->SetBrush(RYKit::Picture(*Kit, ToolSize * PocketFit[i].X * BagSize));
		BagPockets[i].Tool->SetVisibility(bHas ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		RYKit::SetKey(BagPockets[i].Key, bUsed ? ERYKitKey::Lit : ERYKitKey::Plain);
		BagPockets[i].Key->SetRenderOpacity(bHas ? 1.f : 0.45f);
	}
}

void UWBP_MainHUDBase::BuildLayout_DragGhost(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 7. FLOATING DRAG / SPLIT-HOLD GHOST ICON
	// =========================================================================
	DragGhostRoot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("DragGhostRoot"));
	DragGhostRoot->SetBrush(MakeSlotBrush());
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

bool UWBP_MainHUDBase::FindSlotUnderScreenPos(const FVector2D& ScreenPos, int32& OutSlotIndex) const
{
	for (int32 i = 0; i < ContrabandSlots.Num(); ++i)
	{
		if (ContrabandSlots[i].RootWidget && ContrabandSlots[i].RootWidget->IsVisible() && ContrabandSlots[i].RootWidget->GetCachedGeometry().IsUnderLocation(ScreenPos))
		{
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

void UWBP_MainHUDBase::StartDraggingStack(int32 SlotIndex, int32 Quantity, const FInventoryItemData& Item, bool bHoldMode, const FVector2D& ScreenPos)
{
	bIsDraggingItem = true;
	bDragIsClickHoldMode = bHoldMode;
	bHasMovedBeyondClickThreshold = bHoldMode;
	DragStartScreenPos = ScreenPos;
	DraggedItemSnapshot = Item;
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
		DragGhostHint->SetColorAndOpacity(FSlateColor(bOutside ? Col_FadedRed : RYStyle::Good));
	}
}

void UWBP_MainHUDBase::CompleteDragAtScreenPos(const FVector2D& ScreenPos)
{
	if (!bIsDraggingItem)
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash();
	int32 TargetSlot = -1;
	const bool bHitSlot = FindSlotUnderScreenPos(ScreenPos, TargetSlot);

	if (Stash)
	{
		if (bHitSlot)
		{
			if (TargetSlot != DragSourceSlot)
			{
				Stash->Server_MoveOrSplitItem(DragSourceSlot, TargetSlot, DragQuantity);
			}
		}
		else if (!IsScreenPosInsideInventoryCard(ScreenPos))
		{
			Stash->Server_DropItemFromSlot(DragSourceSlot, DragQuantity);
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
	BagIdle = 0.f; // G-174

	if (!bIsInventoryOpen)
	{
		CancelActiveDrag();
		CloseSplitPopup();
	}

	ShowBagGoods(bIsInventoryOpen);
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
			APC_PrisonerController_K2::ReleaseWindow(PC, nullptr);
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

	// Extra cells only while an older save still fills them; they go one by one as he empties them
	const int32 BagSlots = Stash->GetBagSlots();
	const double CellWidth = BagLining.X / FMath::Max(1, BagSlots);
	while (BagGrid && ContrabandSlots.Num() < BagSlots)
	{
		AddBagCell();
	}

	UMaterialInterface* Glass = BagStage ? LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/IronBrass/M_UI_TradeGoods.M_UI_TradeGoods")) : nullptr;
	TArray<FName> Models;
	for (int32 i = 0; i < ContrabandSlots.Num(); ++i)
	{
		FInventorySlotWidgets& W = ContrabandSlots[i];
		if (W.RootWidget)
		{
			if (USizeBox* Cell = Cast<USizeBox>(W.RootWidget))
			{
				Cell->SetWidthOverride(CellWidth);
			}
			W.RootWidget->SetVisibility(i < BagSlots ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}
		const FInventoryItemData* Item = Stash->FindItemAtSlot(i);
		// The thing itself, as on a trader's table; its flat picture where it has no model
		const bool bModel = Item && Glass && i < ATradeGoodsStage::Places && FRYTrade::FindGoods(Item->ItemId);
		if (i < ATradeGoodsStage::Places)
		{
			Models.Add(bModel ? Item->ItemId : FName(NAME_None));
		}
		if (Item && W.IconImage)
		{
			if (bModel)
			{
				if (!Cast<UMaterialInstanceDynamic>(W.IconImage->GetBrush().GetResourceObject()))
				{
					UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Glass, this);
					Mat->SetTextureParameterValue(TEXT("PreviewRT"), BagStage->GetPicture());
					Mat->SetVectorParameterValue(TEXT("Part"), ATradeGoodsStage::GetPart(i));
					FSlateBrush Brush;
					Brush.SetResourceObject(Mat);
					Brush.ImageSize = FVector2D(124.f, 124.f);
					W.IconImage->SetBrush(Brush);
				}
			}
			else if (UTexture2D* IconTex = ResolveItemIcon(*Item))
			{
				FSlateBrush Brush;
				Brush.SetResourceObject(IconTex);
				Brush.ImageSize = FVector2D(80.f, 80.f);
				Brush.DrawAs = ESlateBrushDrawType::Image;
				W.IconImage->SetBrush(Brush);
			}
		}
		if (W.IconImage)
		{
			W.IconImage->SetDesiredSizeOverride(FVector2D(FMath::Min(CellWidth, bModel ? 124.0 : 80.0)));
			W.IconImage->SetVisibility(Item ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}
		if (W.QtyText)
		{
			// G-305: only what an older save has brought lies on each other
			const int32 Pieces = Item ? FMath::Max(1, Item->Quantity) : 0;
			const FString Count = Pieces > 1 ? FString::Printf(TEXT("x%d"), Pieces) : FString();
			W.QtyText->SetText(FText::FromString(Count));
			W.QtyText->GetParent()->SetVisibility(Count.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		}
		if (W.NameText)
		{
			FString Name = !Item ? FString() : Item->DisplayName.IsEmpty() ? Item->ItemId.ToString() : Item->DisplayName.ToString();
			if (int32 Gap = INDEX_NONE; CellWidth < 140.0 && Name.FindLastChar(TEXT(' '), Gap))
			{
				Name[Gap] = TEXT('\n'); // in a narrow slot two lines are larger than one
			}
			W.NameText->SetText(FText::FromString(Name));
			W.NameText->SetVisibility(Item ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		}
	}
	if (BagStage)
	{
		BagStage->ShowGoods(Models);
	}
	RefreshBagPockets();
}
