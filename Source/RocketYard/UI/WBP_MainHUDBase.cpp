#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::LoadConceptCAssets()
{
	if (!Mat_DualRing)
	{
		Mat_DualRing = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_DualRing.M_UI_DualRing"));
	}
	if (!Mat_RadialProgress)
	{
		Mat_RadialProgress = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_RadialProgress.M_UI_RadialProgress"));
	}
	if (!Mat_FishTensionDial)
	{
		Mat_FishTensionDial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_FishTensionDial.M_UI_FishTensionDial"));
	}
	if (!Mat_ItemPreview3D)
	{
		Mat_ItemPreview3D = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/IronBrass/M_UI_ItemPreview3D.M_UI_ItemPreview3D"));
	}
	if (!Tex_IB_UpgradeBackdrop) Tex_IB_UpgradeBackdrop = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_UpgradeBackdrop.T_UI_IB_UpgradeBackdrop"));
	if (!Tex_IB_PanelFrame)     Tex_IB_PanelFrame     = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_PanelFrame.T_UI_IB_PanelFrame"));
	if (!Tex_IB_HeaderSteel)    Tex_IB_HeaderSteel    = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_HeaderSteel.T_UI_IB_HeaderSteel"));
	if (!Tex_IB_HeaderCrimson)  Tex_IB_HeaderCrimson  = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_HeaderCrimson.T_UI_IB_HeaderCrimson"));
	if (!Tex_IB_TabPlate)       Tex_IB_TabPlate       = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_TabPlate.T_UI_IB_TabPlate"));
	if (!Tex_IconSafe)          Tex_IconSafe          = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Safe.T_Icon_IB_Safe"));
	if (!Tex_RingFrame)         Tex_RingFrame         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_HUD_RingFrame.T_HUD_RingFrame"));
	if (!Tex_RivetedPanel)      Tex_RivetedPanel      = Tex_IB_PanelFrame ? Tex_IB_PanelFrame.Get() : LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_RivetedPanel.T_UI_RivetedPanel"));
	if (!Tex_HazardStamp)       Tex_HazardStamp       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_HazardStamp.T_UI_HazardStamp"));
	if (!Tex_KeycapE)           Tex_KeycapE           = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_KeycapE.T_UI_IB_KeycapE"));
	if (!Tex_IconBackpack)      Tex_IconBackpack      = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Backpack.T_Icon_IB_Backpack"));
	if (!Tex_IconTallow)        Tex_IconTallow        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Tallow.T_Icon_IB_Tallow"));
	if (!Tex_IconYellowBoot)    Tex_IconYellowBoot    = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_YellowBoot.T_Icon_IB_YellowBoot"));
	if (!Tex_IconGoldNecklace)  Tex_IconGoldNecklace  = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_GoldNecklace.T_Icon_IB_GoldNecklace"));
	if (!Tex_IconFishMeat)      Tex_IconFishMeat      = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Fish.T_Icon_IB_Fish"));
	if (!Tex_UI_FishDialFrame)  Tex_UI_FishDialFrame  = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_FishDialFrame.T_UI_FishDialFrame"));
	if (!Tex_UI_FishDialNeedle) Tex_UI_FishDialNeedle = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_FishDialNeedle.T_UI_FishDialNeedle"));
	if (!Tex_UI_PauseCardBg)    Tex_UI_PauseCardBg    = Tex_IB_PanelFrame ? Tex_IB_PanelFrame.Get() : LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PauseCardBg.T_UI_PauseCardBg"));
	if (!Tex_UI_PauseDivider)   Tex_UI_PauseDivider   = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PauseDivider.T_UI_PauseDivider"));
	if (!Tex_C2_SteelPanel)     Tex_C2_SteelPanel     = Tex_IB_PanelFrame;
	if (!Tex_C2_SubFrame)       Tex_C2_SubFrame       = Tex_IB_PanelFrame;
	if (!Tex_C2_TealHeader)     Tex_C2_TealHeader     = Tex_IB_HeaderSteel;
	if (!Tex_C2_CrimsonHeader)  Tex_C2_CrimsonHeader  = Tex_IB_HeaderCrimson;
	if (!Tex_IconHeart)         Tex_IconHeart         = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Heart.T_Icon_IB_Heart"));
	if (!Tex_IconBolt)          Tex_IconBolt          = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Bolt.T_Icon_IB_Bolt"));
	if (!Tex_SlotIdle)        Tex_SlotIdle        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotIdle.T_UI_IB_SlotIdle"));
	if (!Tex_SlotActive)        Tex_SlotActive        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotActive.T_UI_IB_SlotActive"));
	if (!Tex_SlotLegal)         Tex_SlotLegal         = Tex_SlotIdle;
	if (!Tex_PocketContraband)  Tex_PocketContraband  = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotSecret.T_UI_IB_SlotSecret"));
	if (!Tex_IconPickAxe)       Tex_IconPickAxe       = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_PickAxe.T_Icon_IB_PickAxe"));
	if (!Tex_IconHoe)           Tex_IconHoe           = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Hoe.T_Icon_IB_Hoe"));
	if (!Tex_IconAxe)           Tex_IconAxe           = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Axe.T_Icon_IB_Axe"));
	if (!Tex_IconBasket)        Tex_IconBasket        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_CornBasket.T_Icon_IB_CornBasket"));
	if (!Tex_IconFishingRod)    Tex_IconFishingRod    = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_FishingRod.T_Icon_IB_FishingRod"));
	if (!Tex_IconFlashlight)    Tex_IconFlashlight    = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Flashlight.T_Icon_IB_Flashlight"));
	if (!Tex_IconWood)          Tex_IconWood          = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Wood.T_Icon_IB_Wood"));
	if (!Tex_IconStone)         Tex_IconStone         = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Stone.T_Icon_IB_Stone"));
	if (!Tex_IconHay)           Tex_IconHay           = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Hay.T_Icon_IB_Hay"));
	if (!Tex_IconFish)          Tex_IconFish          = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Fish.T_Icon_IB_Fish"));
	if (!Tex_IconGoldWatch)     Tex_IconGoldWatch     = Tex_IconGoldNecklace;
	if (!Tex_IconRuby)          Tex_IconRuby          = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Ruby.T_Icon_Ruby"));
	if (!Tex_IconDiamond)       Tex_IconDiamond       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Diamond.T_Icon_Diamond"));
	if (!Tex_IconCoin)          Tex_IconCoin          = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Coins.T_Icon_IB_Coins"));
	if (!Tex_IconIronOre)       Tex_IconIronOre       = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_IronOre.T_Icon_IB_IronOre"));
	if (!Tex_IconMetalSupport)  Tex_IconMetalSupport  = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_MetalIngot.T_Icon_IB_MetalIngot"));
}

TSharedRef<SWidget> UWBP_MainHUDBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	if (WidgetTree)
	{
		WidgetTree->ForEachWidget([](UWidget* W)
		{
			if (UTextBlock* Txt = Cast<UTextBlock>(W))
			{
				const FString S = Txt->GetText().ToString();
				if (S.Contains(TEXT("/100")) || S.Contains(TEXT("25/")) || Txt->GetName().Contains(TEXT("Susp")) || Txt->GetName().Contains(TEXT("Stam")))
				{
					Txt->SetVisibility(ESlateVisibility::Collapsed);
				}
			}
		});
	}
	return Super::RebuildWidget();
}

void UWBP_MainHUDBase::BuildDefaultLayout()
{
	if (!WidgetTree)
	{
		return;
	}

	LoadConceptCAssets();
	SetIsFocusable(true);

	HotbarSlotBgs.Empty();
	HotbarSlotBorders.Empty();
	LegalSlots.Empty();
	ContrabandSlots.Empty();

	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("HUDCanvas"));
	WidgetTree->RootWidget = Canvas;

	// Each part builds its widgets in the same order as before (canvas z-order = add order).
	BuildLayout_HotbarAndStamina(Canvas);   // WBP_MainHUD_Hotbar.cpp
	BuildLayout_StatusTop(Canvas);          // WBP_MainHUD_Status.cpp
	BuildLayout_CenterPrompts(Canvas);      // WBP_MainHUD_Status.cpp
	BuildLayout_InventoryWindow(Canvas);    // WBP_MainHUD_Inventory.cpp
	BuildLayout_SplitPopup(Canvas);         // WBP_MainHUD_ItemPopups.cpp
	BuildLayout_FishPopup(Canvas);          // WBP_MainHUD_ItemPopups.cpp
	BuildLayout_DragGhost(Canvas);          // WBP_MainHUD_Inventory.cpp
	BuildLayout_Notifications(Canvas);      // WBP_MainHUD_Notifications.cpp
	BuildLayout_PauseAndSettings(Canvas);   // WBP_MainHUD_Pause.cpp
	BuildLayout_UpgradeWindow(Canvas);      // WBP_MainHUD_Upgrade.cpp
	BuildLayout_Feedback(Canvas);           // WBP_MainHUD_Feedback.cpp (drawn under the rest by z-order)
}

UOverlay* UWBP_MainHUDBase::WrapInRivetedPanel(const FString& Prefix, UWidget* Content, FMargin ContentPadding, UTexture2D* PanelTex)
{
	UOverlay* Ov = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("%s_Ov"), *Prefix));
	UTexture2D* UseTex = PanelTex ? PanelTex : (Tex_IB_PanelFrame ? Tex_IB_PanelFrame.Get() : Tex_RivetedPanel.Get());
	UImage* Bg = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("%s_Bg"), *Prefix));
	if (UseTex)
	{
		FSlateBrush Brush;
		Brush.SetResourceObject(UseTex);
		Brush.DrawAs = ESlateBrushDrawType::Box;
		Brush.Margin = FMargin(0.18f, 0.24f);
		// Compact 9-slice reference size so panels hug their content tightly while keeping crisp brass corners!
		Brush.ImageSize = FVector2D(104.f, 54.f);
		Bg->SetBrush(Brush);
	}
	if (UOverlaySlot* S = Ov->AddChildToOverlay(Bg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	if (UOverlaySlot* C = Ov->AddChildToOverlay(Content))
	{
		C->SetHorizontalAlignment(HAlign_Fill);
		C->SetVerticalAlignment(VAlign_Fill);
		C->SetPadding(ContentPadding);
	}
	return Ov;
}

UButton* UWBP_MainHUDBase::MakeBrassActionBtn(const FName BtnName, const TCHAR* LabelStr, int32 FontSz, float MinH, TObjectPtr<UTextBlock>* OutLblPtr)
{
	UButton* B = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), BtnName);
	FButtonStyle St = B->GetStyle();
	if (Tex_KeycapE)
	{
		auto MakeBrassBrush = [&](FColor Tint)
		{
			FSlateBrush Br;
			Br.SetResourceObject(Tex_KeycapE);
			Br.DrawAs = ESlateBrushDrawType::Box;
			Br.Margin = FMargin(0.24f);
			Br.ImageSize = FVector2D(128.f, MinH);
			Br.TintColor = FSlateColor(FLinearColor::FromSRGBColor(Tint));
			return Br;
		};
		St.SetNormal(MakeBrassBrush(FColor(232, 212, 168, 255)));
		St.SetHovered(MakeBrassBrush(FColor(255, 240, 196, 255)));
		St.SetPressed(MakeBrassBrush(FColor(186, 162, 118, 255)));
	}
	B->SetStyle(St);
	B->SetBackgroundColor(FLinearColor::White);
	UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), *BtnName.ToString()), LabelStr, FontSz, SRGB(24, 18, 10, 255));
	Lbl->SetJustification(ETextJustify::Center);
	Lbl->SetShadowOffset(FVector2D(0.f, 0.f));
	if (OutLblPtr) { *OutLblPtr = Lbl; }
	if (UButtonSlot* BS = Cast<UButtonSlot>(B->AddChild(Lbl)))
	{
		BS->SetHorizontalAlignment(HAlign_Center);
		BS->SetVerticalAlignment(VAlign_Center);
		BS->SetPadding(FMargin(22.f, 8.f));
	}
	return B;
}

void UWBP_MainHUDBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (RadialProgressRoot) RadialProgressRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (HazardStampRoot)    HazardStampRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (LootPopRoot)        LootPopRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (InteractCardRoot)   InteractCardRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (FishingGaugeRoot)   FishingGaugeRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (FishPopupRoot)      FishPopupRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseOverlayRoot)   PauseOverlayRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UpgradeOverlayRoot) UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Collapsed);

	// Hide any legacy hardcoded "25/100" / "100/100" bar value labels baked in the Blueprint asset
	if (WidgetTree)
	{
		WidgetTree->ForEachWidget([](UWidget* W)
		{
			if (UTextBlock* Txt = Cast<UTextBlock>(W))
			{
				const FString S = Txt->GetText().ToString();
				if (S.Contains(TEXT("/100")) || S.Contains(TEXT("25/")) || Txt->GetName().Contains(TEXT("Susp")) || Txt->GetName().Contains(TEXT("Stam")))
				{
					Txt->SetVisibility(ESlateVisibility::Collapsed);
				}
			}
		});
	}

	if (!TryBindIslandState())
	{
		// The GameState has not replicated to this client yet: keep looking until it arrives
		if (UWorld* World = GetWorld())
		{
			World->GetTimerManager().SetTimer(IslandStateRetryTimer, FTimerDelegate::CreateWeakLambda(this, [this]()
			{
				++IslandStateBindRetries;
				TryBindIslandState();
			}), IslandStateRetrySeconds, true);
		}
	}
}

bool UWBP_MainHUDBase::TryBindIslandState()
{
	if (CachedIslandState.IsValid())
	{
		return true;
	}

	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	if (!IslandState)
	{
		return false;
	}

	CachedIslandState = IslandState;
	World->GetTimerManager().ClearTimer(IslandStateRetryTimer);

	IslandState->OnPhaseChanged.AddDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
	IslandState->OnDailyQuotasUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
	IslandState->OnVaultUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
	IslandState->OnNightBoatChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
	IslandState->OnRocketProgressUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);

	RefreshAllFromIslandState();

	if (IslandStateBindRetries > 0)
	{
		UE_LOG(LogTemp, Log, TEXT("HUD: GameState arrived late, bound after %d retries"), IslandStateBindRetries);
	}
	return true;
}

void UWBP_MainHUDBase::NativeDestruct()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(IslandStateRetryTimer);
	}

	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		IslandState->OnPhaseChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
		IslandState->OnDailyQuotasUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
		IslandState->OnVaultUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
		IslandState->OnNightBoatChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
		IslandState->OnRocketProgressUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);
	}
	CachedIslandState = nullptr; // so a later NativeConstruct (HUD added back) binds again
	IslandStateBindRetries = 0;

	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->Destroy();
		UpgradePreviewStage = nullptr;
	}

	Super::NativeDestruct();
}

UCOMP_PrisonerStash* UWBP_MainHUDBase::GetOwningPrisonerStash() const
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			return Prisoner->GetStashComponent();
		}
	}
	return nullptr;
}

FReply UWBP_MainHUDBase::NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bIsUpgradeOpen)
	{
		if (!bUpgradeShowingCharTab && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
		{
			const FVector2D ScreenPos = InMouseEvent.GetScreenSpacePosition();
			if (Img_UpgradePreview3D && Img_UpgradePreview3D->GetCachedGeometry().IsUnderLocation(ScreenPos))
			{
				bIsRotatingUpgrade3D = true;
				UpgradeDragLastPos = ScreenPos;
				return FReply::Handled().CaptureMouse(TakeWidget());
			}
		}
		return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
	}

	if (!bIsInventoryOpen)
	{
		return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
	}

	const FVector2D ScreenPos = InMouseEvent.GetScreenSpacePosition();

	// Right click cancels any active drag/split-hold
	if (InMouseEvent.GetEffectingButton() == EKeys::RightMouseButton)
	{
		if (bIsDraggingItem)
		{
			CancelActiveDrag();
			return FReply::Handled();
		}
		if (bIsSplitPopupOpen)
		{
			CloseSplitPopup();
			return FReply::Handled();
		}
		if (bIsFishPopupOpen)
		{
			CloseFishActionPopup();
			return FReply::Handled();
		}
		return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
	}

	if (InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		if (bIsFishPopupOpen)
		{
			if (FishPopupRoot && FishPopupRoot->GetCachedGeometry().IsUnderLocation(ScreenPos))
			{
				return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
			}
			CloseFishActionPopup();
			return FReply::Handled();
		}

		// If split popup is open, let buttons/slider inside SplitPopupRoot handle clicks normally
		if (bIsSplitPopupOpen)
		{
			if (SplitPopupRoot && SplitPopupRoot->GetCachedGeometry().IsUnderLocation(ScreenPos))
			{
				return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
			}
			CloseSplitPopup();
			return FReply::Handled();
		}

		// If currently holding a split stack (after "YUVAYA KOY"), clicking places or drops it!
		if (bIsDraggingItem && bDragIsClickHoldMode)
		{
			CompleteDragAtScreenPos(ScreenPos);
			return FReply::Handled();
		}

		// Check if user clicked on a populated inventory slot
		bool bSlotContraband = false;
		int32 SlotIdx = -1;
		if (FindSlotUnderScreenPos(ScreenPos, bSlotContraband, SlotIdx))
		{
			if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
			{
				if (const FInventoryItemData* Item = Stash->FindItemAtSlot(bSlotContraband, SlotIdx))
				{
					if (InMouseEvent.IsControlDown())
					{
						OpenSplitPopup(bSlotContraband, SlotIdx, *Item);
						return FReply::Handled();
					}

					StartDraggingStack(bSlotContraband, SlotIdx, FMath::Max(1, Item->Quantity), *Item, false, ScreenPos);
					return FReply::Handled().CaptureMouse(TakeWidget());
				}
			}
		}
	}

	return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bIsUpgradeOpen && bIsRotatingUpgrade3D && UpgradePreviewStage)
	{
		const FVector2D CurPos = InMouseEvent.GetScreenSpacePosition();
		const FVector2D Delta = CurPos - UpgradeDragLastPos;
		UpgradeDragLastPos = CurPos;
		UpgradePreviewStage->AddDragRotation(-Delta.X * 0.55f, -Delta.Y * 0.35f);
		return FReply::Handled();
	}

	if (bIsInventoryOpen && bIsDraggingItem)
	{
		const FVector2D ScreenPos = InMouseEvent.GetScreenSpacePosition();
		if (!bHasMovedBeyondClickThreshold && FVector2D::Distance(ScreenPos, DragStartScreenPos) > 8.f)
		{
			bHasMovedBeyondClickThreshold = true;
			if (DragGhostRoot)
			{
				DragGhostRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
			}
		}
		if (bHasMovedBeyondClickThreshold)
		{
			UpdateDragGhostPosition(ScreenPos);
		}
		return FReply::Handled();
	}
	return Super::NativeOnMouseMove(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bIsUpgradeOpen && bIsRotatingUpgrade3D && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		bIsRotatingUpgrade3D = false;
		return FReply::Handled().ReleaseMouseCapture();
	}

	if (bIsInventoryOpen && bIsDraggingItem && !bDragIsClickHoldMode && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		CompleteDragAtScreenPos(InMouseEvent.GetScreenSpacePosition());
		return FReply::Handled().ReleaseMouseCapture();
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bIsUpgradeOpen && !bUpgradeShowingCharTab && UpgradePreviewStage)
	{
		UpgradePreviewStage->AddZoomDelta(InMouseEvent.GetWheelDelta());
		return FReply::Handled();
	}
	return Super::NativeOnMouseWheel(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
	if (bIsUpgradeOpen)
	{
		if (Key == EKeys::Escape || Key == EKeys::Tab)
		{
			CloseUpgradeMenu();
			return FReply::Handled();
		}
		return FReply::Handled();
	}
	if (bIsPauseOpen)
	{
		if (Key == EKeys::Escape || Key == EKeys::P)
		{
			if (bShowingSettingsPanel)
			{
				HandleSettingsBackClicked();
			}
			else
			{
				SetPauseOpen(false);
			}
			return FReply::Handled();
		}
		return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
	}

	if (bIsInventoryOpen)
	{
		if (Key == EKeys::Escape)
		{
			if (bIsFishPopupOpen)
			{
				CloseFishActionPopup();
				return FReply::Handled();
			}
			if (bIsSplitPopupOpen)
			{
				CloseSplitPopup();
				return FReply::Handled();
			}
			if (bIsDraggingItem)
			{
				CancelActiveDrag();
				return FReply::Handled();
			}
			SetInventoryOpen(false);
			return FReply::Handled();
		}
		if (Key == EKeys::Tab)
		{
			SetInventoryOpen(false);
			return FReply::Handled();
		}
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}
