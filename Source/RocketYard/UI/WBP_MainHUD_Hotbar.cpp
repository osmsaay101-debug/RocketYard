// HUD_Hotbar + HUD_Stamina: bottom stamina bar, tool hotbar, loot pop-up
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::BuildLayout_HotbarAndStamina(UCanvasPanel* Canvas)
{
	const FLinearColor C2_Amber = SRGB(242, 172, 58, 255);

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
	UTexture2D* Tex_Track       = LoadCHUD(TEXT("T_CHUD_BarTrack"));
	UTexture2D* Tex_FillRed     = LoadCHUD(TEXT("T_CHUD_FillRed"));
	UTexture2D* Tex_FillYellow  = LoadCHUD(TEXT("T_CHUD_FillYellow"));
	UTexture2D* Tex_Exclam      = LoadCHUD(TEXT("T_CHUD_IconExclam"));
	UTexture2D* Tex_Bolt        = LoadCHUD(TEXT("T_CHUD_IconBolt"));
	UTexture2D* Tex_SlotBox     = LoadCHUD(TEXT("T_CHUD_HotbarSlot"));
	UTexture2D* Tex_Pickaxe     = LoadCHUD(TEXT("T_CHUD_IconPickaxe"));
	UTexture2D* Tex_Hoe         = LoadCHUD(TEXT("T_CHUD_IconHoe"));
	UTexture2D* Tex_Rod         = LoadCHUD(TEXT("T_CHUD_IconRod"));
	UTexture2D* Tex_Backpack    = LoadCHUD(TEXT("T_CHUD_IconBackpack"));

	// 1B. BOTTOM-LEFT: SUSPICION (RED) & ENERGY (YELLOW) ON GREY TRACK BARS
	UVerticalBox* BarsStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("BottomLeftBarsStack"));
	if (UCanvasPanelSlot* BS = Canvas->AddChildToCanvas(BarsStack))
	{
		BS->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		BS->SetAlignment(FVector2D(0.f, 1.f));
		BS->SetPosition(FVector2D(28.f, -38.f));
		BS->SetAutoSize(true);
	}

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), Col_RocketTeal, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(BarsStack, Bar_Oxygen, 4.f);

	auto MakeTrackedBarRow = [&](const TCHAR* RowName, UTexture2D* IconTex, FVector2D IconSize, UTexture2D* FillTex, FLinearColor FallbackCol, UProgressBar*& OutBar)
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
		TrackSize->SetHeightOverride(20.f);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(TrackSize))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}

		UOverlay* TrackOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("%s_Ov"), RowName));
		TrackSize->AddChild(TrackOv);

		if (Tex_Track)
		{
			UImage* TrackBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("%s_Bg"), RowName), Tex_Track, FVector2D(290.f, 20.f));
			if (UOverlaySlot* OS = TrackOv->AddChildToOverlay(TrackBg))
			{
				OS->SetHorizontalAlignment(HAlign_Fill);
				OS->SetVerticalAlignment(VAlign_Fill);
			}
		}

		OutBar = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("%s_Bar"), RowName), FLinearColor::White, 0.f);
		FProgressBarStyle PStyle = OutBar->GetWidgetStyle();
		FSlateBrush EmptyBg;
		EmptyBg.DrawAs = ESlateBrushDrawType::NoDrawType;
		PStyle.SetBackgroundImage(EmptyBg);
		// Use pure color code fill (no stretched PNG fill image) so the bar fills/empties cleanly inside the track
		FSlateBrush FillBr = FRocketYardUIBuilder::MakeRoundedBrush(FallbackCol, FLinearColor::Transparent, 7.f, 0.f);
		FillBr.ImageSize = FVector2D(290.f, 18.f);
		PStyle.SetFillImage(FillBr);
		OutBar->SetWidgetStyle(PStyle);
		OutBar->SetBarFillType(EProgressBarFillType::LeftToRight);
		OutBar->SetFillColorAndOpacity(FLinearColor::White);
		if (UOverlaySlot* OS = TrackOv->AddChildToOverlay(OutBar))
		{
			OS->SetHorizontalAlignment(HAlign_Fill);
			OS->SetVerticalAlignment(VAlign_Fill);
			OS->SetPadding(FMargin(2.f));
		}
	};

	UProgressBar* SuspBarPtr = nullptr;
	MakeTrackedBarRow(TEXT("RowSuspicion"), Tex_Exclam, FVector2D(13.f, 32.f), nullptr, FLinearColor::FromSRGBColor(FColor(0xE0, 0x50, 0x3E, 255)), SuspBarPtr);
	Bar_Suspicion = SuspBarPtr;

	UProgressBar* StamBarPtr = nullptr;
	MakeTrackedBarRow(TEXT("RowStamina"), Tex_Bolt, FVector2D(22.f, 34.f), nullptr, FLinearColor::FromSRGBColor(FColor(0xE8, 0xBD, 0x54, 255)), StamBarPtr);
	Bar_HudStamina = StamBarPtr;
	if (Bar_HudStamina)
	{
		Bar_HudStamina->SetPercent(1.f);
	}

	// 1C. BOTTOM-CENTER: GREY ROUNDED HOTBAR SLOTS (1-3, T, 5 once the soil vacuum is bought + TAB BACKPACK)
	UHorizontalBox* HotbarRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HotbarDockRow"));
	if (UCanvasPanelSlot* DockSlot = Canvas->AddChildToCanvas(HotbarRow))
	{
		DockSlot->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		DockSlot->SetAlignment(FVector2D(0.5f, 1.f));
		DockSlot->SetPosition(FVector2D(0.f, -36.f));
		DockSlot->SetAutoSize(true);
	}

	constexpr int32 NumTools = 6;
	UTexture2D* ToolIcons[NumTools] = {
		Tex_Pickaxe ? Tex_Pickaxe : Tex_IconPickAxe.Get(),
		Tex_Hoe ? Tex_Hoe : Tex_IconHoe.Get(),
		Tex_Rod ? Tex_Rod : Tex_IconFishingRod.Get(),
		Tex_IconFlashlight.Get(),
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_SoilVacuum.T_Icon_IB_SoilVacuum")),
		LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_ChainSaw.T_Icon_IB_ChainSaw"))
	};
	const TCHAR* ToolKeys[NumTools] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("T"), TEXT("5"), TEXT("6") };

	auto MakeKeyPillBadge = [&](const FName BadgeName, const TCHAR* KeyStr, bool bGold) -> UBorder*
	{
		UBorder* Badge = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), BadgeName);
		Badge->SetBrush(MakeC2TileBrush(
			bGold ? SRGB(218, 170, 56, 255) : SRGB(36, 40, 44, 245),
			bGold ? SRGB(110, 80, 24, 255) : SRGB(92, 96, 102, 245),
			3.f, 1.f));
		Badge->SetPadding(FMargin(6.f, 0.5f));
		UTextBlock* Kt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Txt"), *BadgeName.ToString()), KeyStr, 10, bGold ? SRGB(24, 20, 14, 255) : Col_WarmCream);
		Kt->SetJustification(ETextJustify::Center);
		Badge->AddChild(Kt);
		return Badge;
	};

	for (int32 Idx = 0; Idx < NumTools; ++Idx)
	{
		UVerticalBox* SlotCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("HotbarCol_%d"), Idx + 1));
		if (Idx >= 4)
		{
			SlotCol->SetVisibility(ESlateVisibility::Collapsed); // G-83, G-84: the tick shows them to who has bought them
		}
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

		UImage* SlotBgImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotBg_%d"), Idx + 1), Tex_SlotBox ? Tex_SlotBox : Tex_SlotIdle.Get(), FVector2D(79.f, 79.f));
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

		UBorder* KeyPill = MakeKeyPillBadge(*FString::Printf(TEXT("HotbarKeyPill_%d"), Idx + 1), ToolKeys[Idx], Idx == 0);
		if (UVerticalBoxSlot* KP = SlotCol->AddChildToVerticalBox(KeyPill))
		{
			KP->SetHorizontalAlignment(HAlign_Center);
			KP->SetPadding(FMargin(0.f, -8.f, 0.f, 0.f));
		}
		HotbarSlotBorders.Add(KeyPill);

		if (Idx == 0)
		{
			Txt_Slot1ModeBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Slot1ModeBadge"), TEXT(""), 8, C2_Amber);
			Txt_Slot1ModeBadge->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	// Subtle vertical iron divider between Tool Slots and [TAB] Backpack Slot
	UBorder* TabDiv = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HotbarTabDiv"));
	TabDiv->SetBrushColor(SRGB(110, 104, 92, 175));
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
	UImage* TabSlotBg = MakeTexImage(WidgetTree, TEXT("HotbarTabSlotBg"), Tex_SlotBox ? Tex_SlotBox : Tex_SlotIdle.Get(), FVector2D(79.f, 79.f));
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
	UBorder* TabKeyPill = MakeKeyPillBadge(TEXT("HotbarKeyPill_TAB"), TEXT("TAB"), false);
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
	UOverlay* LootPanel = WrapInRivetedPanel(TEXT("LootPop"), LootContent, FMargin(12.f, 6.f), Tex_C2_SteelPanel);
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

	auto Accumulate = [&](const TArray<FInventoryItemData>& Arr)
	{
		for (const FInventoryItemData& It : Arr)
		{
			const int32 Qty = FMath::Max(1, It.Quantity);
			CurrentCounts.FindOrAdd(It.ItemId) += Qty;
			if (!SampleItems.Contains(It.ItemId))
			{
				SampleItems.Add(It.ItemId, It);
			}
		}
	};
	Accumulate(Stash->LegalBasket);
	Accumulate(Stash->SecretStash);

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
		Txt_LootPopQty->SetText(FText::FromString(FString::Printf(TEXT("+%d"), AddedQty)));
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
