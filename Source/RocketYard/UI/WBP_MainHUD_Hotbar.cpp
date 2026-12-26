// HUD_Hotbar + HUD_Stamina: bottom stamina bar, tool hotbar, loot pop-up
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "UI/WBP_GuardEye.h"

void UWBP_MainHUDBase::BuildLayout_HotbarAndStamina(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 1. BOTTOM-LEFT: FLOATING 270-DEG DUAL-ARC GAUGE (NO BACKING PLATE!)
	//    + HEART & BOLT AT 6 O'CLOCK START POINTS + FLOATING HOTBAR TUCKED INTO OPEN BOTTOM-RIGHT QUADRANT
	// =========================================================================
	UOverlay* BottomLeftCluster = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("BottomLeftCluster"));
	if (UCanvasPanelSlot* BLSlot = Canvas->AddChildToCanvas(BottomLeftCluster))
	{
		BLSlot->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		BLSlot->SetAlignment(FVector2D(0.f, 1.f));
		BLSlot->SetPosition(FVector2D(20.f, -16.f));
		BLSlot->SetAutoSize(true);
	}

	// 1A. Dual-arc ring hidden (replaced by custom HUD bars & hotbar)
	USizeBox* RingSizeBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DualRingSizeBox"));
	RingSizeBox->SetVisibility(ESlateVisibility::Collapsed);
	Img_DualRingFill = nullptr;
	DualRingMID = nullptr;
	Txt_RingCenterAlert = nullptr;
	Txt_RingHealthPct = nullptr;
	Txt_RingStaminaPct = nullptr;

	// Helper to load custom HUD textures
	auto LoadCHUD = [](const TCHAR* Name) -> UTexture2D*
	{
		return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/UI/CustomHUD/%s.%s"), Name, Name));
	};
	UTexture2D* Tex_Bolt        = LoadCHUD(TEXT("T_CHUD_IconBolt"));
	UTexture2D* Tex_Backpack    = LoadCHUD(TEXT("T_CHUD_IconBackpack"));

	// 1B. BOTTOM-LEFT: THE GUARD'S EYE (SUSPICION) OVER THE ENERGY BAR (YELLOW)
	UVerticalBox* BarsStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("BottomLeftBarsStack"));
	TableHidden.Add(BarsStack);
	if (UCanvasPanelSlot* BS = Canvas->AddChildToCanvas(BarsStack))
	{
		BS->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		BS->SetAlignment(FVector2D(0.f, 1.f));
		BS->SetPosition(FVector2D(28.f, -38.f));
		BS->SetAutoSize(true);
	}

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), RYStyle::Air, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(BarsStack, Bar_Oxygen, 4.f);

	auto MakeTrackedBarRow = [&](const TCHAR* RowName, UTexture2D* IconTex, FVector2D IconSize, const FLinearColor& Fill, UProgressBar*& OutBar)
	{
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
		FRocketYardUIBuilder::AddToVBox(BarsStack, Row, 6.f);

		USizeBox* IconWrap = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_IcBox"), RowName));
		IconWrap->SetWidthOverride(28.f);
		IconWrap->SetHeightOverride(34.f);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(IconWrap))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
		}
		if (IconTex)
		{
			IconWrap->AddChild(MakeTexImage(WidgetTree, *FString::Printf(TEXT("%s_Ic"), RowName), IconTex, IconSize));
		}

		USizeBox* TrackSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_TrackSize"), RowName));
		TrackSize->SetWidthOverride(290.f);
		TrackSize->SetHeightOverride(16.f);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(TrackSize))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}

		OutBar = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("%s_Bar"), RowName), Fill, 0.f);
		TrackSize->AddChild(OutBar);
	};

	FRocketYardUIBuilder::AddToVBox(BarsStack, WidgetTree->ConstructWidget<UWBP_GuardEye>(UWBP_GuardEye::StaticClass(), TEXT("GuardEye")), 6.f, HAlign_Left); // G-155

	UProgressBar* StamBarPtr = nullptr;
	MakeTrackedBarRow(TEXT("RowStamina"), Tex_Bolt, FVector2D(22.f, 34.f), RYStyle::Warn, StamBarPtr);
	Bar_HudStamina = StamBarPtr;
	if (Bar_HudStamina)
	{
		Bar_HudStamina->SetPercent(1.f);
	}

	// 1C. BOTTOM-CENTER: HOTBAR SLOTS (1-3, T, 5 once the soil vacuum is bought + TAB BACKPACK)
	UHorizontalBox* HotbarRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HotbarDockRow"));
	ToolDockRow = HotbarRow; // G-174: only there when it is needed (TickToolDock), so not in TableHidden
	HotbarRow->SetVisibility(ESlateVisibility::Hidden);
	if (UCanvasPanelSlot* DockSlot = Canvas->AddChildToCanvas(HotbarRow))
	{
		DockSlot->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		DockSlot->SetAlignment(FVector2D(0.5f, 1.f));
		DockSlot->SetPosition(FVector2D(0.f, -36.f));
		DockSlot->SetAutoSize(true);
		DockSlot->SetZOrder(11); // before the bag's dim glass: with [Tab] he sees the tools and their keys too
	}

	constexpr int32 NumTools = 8;
	UTexture2D* ToolIcons[NumTools] = {
		Tex_IconPickAxe.Get(),
		Tex_IconAxe.Get(),
		Tex_IconFishingRod.Get(),
		Tex_IconFlashlight.Get(),
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_SoilVacuum.T_Icon_IB_SoilVacuum")),
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_ChainSaw.T_Icon_IB_ChainSaw")),
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Cigarette.T_Icon_IB_Cigarette")), // G-126: not a tool; the pack in his pocket
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Net.T_Icon_IB_Net"))
	};
	const TCHAR* ToolKeys[NumTools] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("T"), TEXT("5"), TEXT("6"), TEXT("7"), TEXT("8") };

	for (int32 Idx = 0; Idx < NumTools; ++Idx)
	{
		UVerticalBox* SlotCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("HotbarCol_%d"), Idx + 1));
		SlotCol->SetVisibility(ESlateVisibility::Collapsed); // G-83, G-84, G-87, G-150: the tick shows them to who has the tool
		if (UHorizontalBoxSlot* HSlot = HotbarRow->AddChildToHorizontalBox(SlotCol))
		{
			HSlot->SetVerticalAlignment(VAlign_Bottom);
			HSlot->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
		}

		USizeBox* SlotBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("HotbarSlotBox_%d"), Idx + 1));
		SlotBox->SetWidthOverride(79.f);
		SlotBox->SetHeightOverride(79.f);
		FRocketYardUIBuilder::AddToVBox(SlotCol, SlotBox, 0.f, HAlign_Center);

		UOverlay* SlotOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("HotbarSlotOverlay_%d"), Idx + 1));
		SlotBox->AddChild(SlotOverlay);

		UImage* SlotBgImg = MakeSlotBg(WidgetTree, *FString::Printf(TEXT("HotbarSlotBg_%d"), Idx + 1));
		if (UOverlaySlot* BgS = SlotOverlay->AddChildToOverlay(SlotBgImg))
		{
			BgS->SetHorizontalAlignment(HAlign_Fill);
			BgS->SetVerticalAlignment(VAlign_Fill);
		}
		HotbarSlotBgs.Add(SlotBgImg);

		// Keep hotbar slots clean until populated dynamically from the player's actual tools
		UImage* IconImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotIcon_%d"), Idx + 1), ToolIcons[Idx], FVector2D(50.f, 50.f));
		IconImg->SetVisibility(ESlateVisibility::Collapsed);
		IconImg->SetRenderOpacity(ToolIcons[Idx] ? 1.f : 0.f); // an image without a texture is a white square
		if (UOverlaySlot* IconSlot = SlotOverlay->AddChildToOverlay(IconImg))
		{
			IconSlot->SetHorizontalAlignment(HAlign_Center);
			IconSlot->SetVerticalAlignment(VAlign_Center);
			IconSlot->SetPadding(FMargin(9.f));
		}

		UBorder* KeyPill = FRocketYardUIBuilder::MakeKeyCap(WidgetTree, *FString::Printf(TEXT("HotbarKeyPill_%d"), Idx + 1), ToolKeys[Idx]);
		if (UVerticalBoxSlot* KP = SlotCol->AddChildToVerticalBox(KeyPill))
		{
			KP->SetHorizontalAlignment(HAlign_Center);
			KP->SetPadding(FMargin(0.f, -8.f, 0.f, 0.f));
		}
		HotbarSlotBorders.Add(KeyPill);
	}

	// Subtle vertical iron divider between Tool Slots and [TAB] Backpack Slot
	UBorder* TabDiv = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HotbarTabDiv"));
	TabDiv->SetBrushColor(RYStyle::GlassRim);
	TabDiv->SetPadding(FMargin(1.f, 24.f));
	if (UHorizontalBoxSlot* S = HotbarRow->AddChildToHorizontalBox(TabDiv))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(3.f, 0.f, 10.f, 8.f));
	}

	// 5th Floating Slot: [TAB] Backpack
	UVerticalBox* TabSlotCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HotbarTabSlotCol"));
	if (UHorizontalBoxSlot* HSlot = HotbarRow->AddChildToHorizontalBox(TabSlotCol))
	{
		HSlot->SetVerticalAlignment(VAlign_Bottom);
	}
	USizeBox* TabSlotBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HotbarTabSlotBox"));
	TabSlotBox->SetWidthOverride(79.f);
	TabSlotBox->SetHeightOverride(79.f);
	FRocketYardUIBuilder::AddToVBox(TabSlotCol, TabSlotBox, 0.f, HAlign_Center);

	UOverlay* TabSlotOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HotbarTabSlotOv"));
	TabSlotBox->AddChild(TabSlotOv);
	UImage* TabSlotBg = MakeSlotBg(WidgetTree, TEXT("HotbarTabSlotBg"));
	if (UOverlaySlot* S = TabSlotOv->AddChildToOverlay(TabSlotBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UImage* TabBpIcon = MakeTexImage(WidgetTree, TEXT("HotbarTabBpIcon"), Tex_Backpack ? Tex_Backpack : Tex_IconBackpack.Get(), FVector2D(50.f, 50.f));
	if (UOverlaySlot* S = TabSlotOv->AddChildToOverlay(TabBpIcon))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(9.f));
	}
	UBorder* TabKeyPill = FRocketYardUIBuilder::MakeKeyCap(WidgetTree, TEXT("HotbarKeyPill_TAB"), TEXT("TAB"));
	if (UVerticalBoxSlot* KP = TabSlotCol->AddChildToVerticalBox(TabKeyPill))
	{
		KP->SetHorizontalAlignment(HAlign_Center);
		KP->SetPadding(FMargin(0.f, -8.f, 0.f, 0.f));
	}

	Txt_TabBadgeCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_TabBadgeCount"), TEXT(""), 1, FLinearColor::Transparent);
	Txt_TabBadgeCount->SetVisibility(ESlateVisibility::Collapsed);

	// Rising Loot Pop-up above Hotbar
	UHorizontalBox* LootContent = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("LootPopContent"));
	Txt_LootPopQty = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LootPopQty"), TEXT("+2"), 15, Col_WarmCream);
	Txt_LootPopQty->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = LootContent->AddChildToHorizontalBox(Txt_LootPopQty))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}
	Img_LootPopIcon = MakeTexImage(WidgetTree, TEXT("Img_LootPopIcon"), Tex_IconStone, FVector2D(22.f, 22.f));
	if (UHorizontalBoxSlot* S = LootContent->AddChildToHorizontalBox(Img_LootPopIcon))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UOverlay* LootPanel = WrapInPanel(TEXT("LootPop"), LootContent, FMargin(12.f, 6.f));
	LootPanel->SetVisibility(ESlateVisibility::Collapsed);
	LootPopRoot = LootPanel;
	if (UCanvasPanelSlot* LootSlot = Canvas->AddChildToCanvas(LootPanel))
	{
		LootSlot->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		LootSlot->SetAlignment(FVector2D(0.5f, 1.f));
		LootSlot->SetPosition(FVector2D(360.f, -104.f));
		LootSlot->SetAutoSize(true);
		LootSlot->SetZOrder(20);
	}
}

void UWBP_MainHUDBase::TrackInventoryChangesForLootPop(UCOMP_PrisonerStash* Stash)
{
	if (!Stash)
	{
		return;
	}

	TMap<FName, int32> CurrentCounts;
	TMap<FName, FInventoryItemData> SampleItems;

	for (const FInventoryItemData& It : Stash->SecretStash)
	{
		CurrentCounts.FindOrAdd(It.ItemId) += FMath::Max(1, It.Quantity);
		if (!SampleItems.Contains(It.ItemId))
		{
			SampleItems.Add(It.ItemId, It);
		}
	}

	if (!bItemTotalsInitialized)
	{
		CachedItemTotals = CurrentCounts;
		bItemTotalsInitialized = true;
		return;
	}

	for (const TPair<FName, int32>& Pair : CurrentCounts)
	{
		const int32 Prev = CachedItemTotals.FindRef(Pair.Key);
		if (Pair.Value > Prev)
		{
			if (const FInventoryItemData* Sample = SampleItems.Find(Pair.Key))
			{
				TriggerLootPopup(*Sample, Pair.Value - Prev);
			}
		}
	}
	CachedItemTotals = CurrentCounts;
}

void UWBP_MainHUDBase::TriggerLootPopup(const FInventoryItemData& Item, int32 AddedQty)
{
	if (!LootPopRoot || AddedQty <= 0)
	{
		return;
	}

	if (Txt_LootPopQty)
	{
		// G-174: with its name, for the bag itself is not on the screen
		const FString Name = Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
		Txt_LootPopQty->SetText(FText::FromString(FString::Printf(TEXT("+%d  %s"), AddedQty, *Name)));
	}
	if (Img_LootPopIcon)
	{
		if (UTexture2D* IconTex = ResolveItemIcon(Item))
		{
			FSlateBrush Brush;
			Brush.SetResourceObject(IconTex);
			Brush.ImageSize = FVector2D(22.f, 22.f);
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Img_LootPopIcon->SetBrush(Brush);
		}
	}
	LootPopRoot->SetRenderOpacity(1.f);
	LootPopRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
	LootPopTimeRemaining = 2.2f;
}
