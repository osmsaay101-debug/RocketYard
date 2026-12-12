#include "UI/WBP_MainHUDBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/GS_IslandState.h"
#include "Core/InteractableInterface.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/MineElevator.h"
#include "WorkStations/VoxelMineGrid.h"

namespace
{
	const FLinearColor Col_ScrapBg      (0.09f, 0.08f, 0.07f, 0.94f);
	const FLinearColor Col_ScrapCard    (0.13f, 0.11f, 0.09f, 0.96f);
	const FLinearColor Col_SteelRim     (0.43f, 0.46f, 0.48f, 1.00f);
	const FLinearColor Col_RocketTeal   (0.24f, 0.61f, 0.58f, 1.00f);
	const FLinearColor Col_MustardGold  (0.89f, 0.72f, 0.18f, 1.00f);
	const FLinearColor Col_FadedRed     (0.78f, 0.20f, 0.16f, 1.00f);
	const FLinearColor Col_ScrapOrange  (0.85f, 0.42f, 0.15f, 1.00f);
	const FLinearColor Col_WarmCream    (0.95f, 0.93f, 0.87f, 1.00f);
	const FLinearColor Col_SoftSilver   (0.76f, 0.80f, 0.82f, 1.00f);
	const FLinearColor Col_CashGreen    (0.35f, 0.86f, 0.48f, 1.00f);

	UTexture2D* LoadUITex(const TCHAR* AssetPath)
	{
		return LoadObject<UTexture2D>(nullptr, AssetPath);
	}

	UImage* MakeTexImage(UWidgetTree* Tree, const FName Name, UTexture2D* Tex, FVector2D Size = FVector2D(64.f, 64.f))
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		if (Tex)
		{
			FSlateBrush Brush;
			Brush.SetResourceObject(Tex);
			Brush.ImageSize = Size;
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Img->SetBrush(Brush);
		}
		return Img;
	}
}

void UWBP_MainHUDBase::LoadConceptCAssets()
{
	if (!Mat_DualRing)
	{
		Mat_DualRing = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_DualRing.M_UI_DualRing"));
	}
	if (!Tex_RingFrame)        Tex_RingFrame        = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_HUD_RingFrame.T_HUD_RingFrame"));
	if (!Tex_SlotNormal)       Tex_SlotNormal       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_SlotNormal.T_UI_SlotNormal"));
	if (!Tex_SlotActive)       Tex_SlotActive       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_SlotActive.T_UI_SlotActive"));
	if (!Tex_SlotLegal)        Tex_SlotLegal        = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_SlotLegal.T_UI_SlotLegal"));
	if (!Tex_PocketContraband) Tex_PocketContraband = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PocketContraband.T_UI_PocketContraband"));
	if (!Tex_IconPickAxe)      Tex_IconPickAxe      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_PickAxe.T_Icon_PickAxe"));
	if (!Tex_IconHoe)          Tex_IconHoe          = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Hoe.T_Icon_Hoe"));
	if (!Tex_IconFishingRod)   Tex_IconFishingRod   = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_FishingRod.T_Icon_FishingRod"));
	if (!Tex_IconFlashlight)   Tex_IconFlashlight   = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Flashlight.T_Icon_Flashlight"));
	if (!Tex_IconWood)         Tex_IconWood         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Wood.T_Icon_Wood"));
	if (!Tex_IconStone)        Tex_IconStone        = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Stone.T_Icon_Stone"));
	if (!Tex_IconHay)          Tex_IconHay          = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Hay.T_Icon_Hay"));
	if (!Tex_IconFish)         Tex_IconFish         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Fish.T_Icon_Fish"));
	if (!Tex_IconGoldWatch)    Tex_IconGoldWatch    = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_GoldWatch.T_Icon_GoldWatch"));
	if (!Tex_IconRuby)         Tex_IconRuby         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Ruby.T_Icon_Ruby"));
	if (!Tex_IconDiamond)      Tex_IconDiamond      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Diamond.T_Icon_Diamond"));
	if (!Tex_IconCoin)         Tex_IconCoin         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Coin.T_Icon_Coin"));
	if (!Tex_IconIronOre)      Tex_IconIronOre      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_IronOre.T_Icon_IronOre"));
	if (!Tex_IconMetalSupport) Tex_IconMetalSupport = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_MetalSupport.T_Icon_MetalSupport"));
}

TSharedRef<SWidget> UWBP_MainHUDBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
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
	LegalSlots.Empty();
	ContrabandSlots.Empty();

	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("HUDCanvas"));
	WidgetTree->RootWidget = Canvas;

	// =========================================================================
	// 1. BOTTOM-LEFT: CONCEPT C DUAL-RING (HEALTH + STAMINA) + 4 HOTBAR SLOTS + [TAB]
	// =========================================================================
	UHorizontalBox* BottomLeftRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("BottomLeftRow"));
	if (UCanvasPanelSlot* BLSlot = Canvas->AddChildToCanvas(BottomLeftRow))
	{
		BLSlot->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		BLSlot->SetAlignment(FVector2D(0.f, 1.f));
		BLSlot->SetPosition(FVector2D(26.f, -24.f));
		BLSlot->SetAutoSize(true);
	}

	USizeBox* RingSizeBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DualRingSizeBox"));
	RingSizeBox->SetWidthOverride(124.f);
	RingSizeBox->SetHeightOverride(124.f);
	if (UHorizontalBoxSlot* RSlot = BottomLeftRow->AddChildToHorizontalBox(RingSizeBox))
	{
		RSlot->SetVerticalAlignment(VAlign_Bottom);
		RSlot->SetPadding(FMargin(0.f, 0.f, 14.f, 0.f));
	}

	UOverlay* RingOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("DualRingOverlay"));
	RingSizeBox->AddChild(RingOverlay);

	Img_DualRingFill = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_DualRingFill"));
	if (Mat_DualRing)
	{
		DualRingMID = UMaterialInstanceDynamic::Create(Mat_DualRing, this);
		if (DualRingMID)
		{
			DualRingMID->SetScalarParameterValue(TEXT("HealthPct"), 1.0f);
			DualRingMID->SetScalarParameterValue(TEXT("StaminaPct"), 1.0f);
			FSlateBrush RingBrush;
			RingBrush.SetResourceObject(DualRingMID);
			RingBrush.ImageSize = FVector2D(124.f, 124.f);
			RingBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_DualRingFill->SetBrush(RingBrush);
		}
	}
	if (UOverlaySlot* FillSlot = RingOverlay->AddChildToOverlay(Img_DualRingFill))
	{
		FillSlot->SetHorizontalAlignment(HAlign_Fill);
		FillSlot->SetVerticalAlignment(VAlign_Fill);
	}

	Img_DualRingFrame = MakeTexImage(WidgetTree, TEXT("Img_DualRingFrame"), Tex_RingFrame, FVector2D(124.f, 124.f));
	if (UOverlaySlot* FrameSlot = RingOverlay->AddChildToOverlay(Img_DualRingFrame))
	{
		FrameSlot->SetHorizontalAlignment(HAlign_Fill);
		FrameSlot->SetVerticalAlignment(VAlign_Fill);
	}

	Txt_RingCenterAlert = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RingCenterAlert"), TEXT(""), 10, Col_MustardGold);
	Txt_RingCenterAlert->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* CenterSlot = RingOverlay->AddChildToOverlay(Txt_RingCenterAlert))
	{
		CenterSlot->SetHorizontalAlignment(HAlign_Center);
		CenterSlot->SetVerticalAlignment(VAlign_Center);
	}

	// 4 Square Hurda-Pop Tool Slots
	UTexture2D* ToolIcons[4] = { Tex_IconPickAxe, Tex_IconHoe, Tex_IconFishingRod, Tex_IconFlashlight };
	const TCHAR* ToolKeys[4] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("4") };

	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		USizeBox* SlotBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("HotbarSlotBox_%d"), Idx + 1));
		SlotBox->SetWidthOverride(74.f);
		SlotBox->SetHeightOverride(74.f);
		if (UHorizontalBoxSlot* HSlot = BottomLeftRow->AddChildToHorizontalBox(SlotBox))
		{
			HSlot->SetVerticalAlignment(VAlign_Bottom);
			HSlot->SetPadding(FMargin(0.f, 0.f, 8.f, 12.f));
		}

		UOverlay* SlotOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("HotbarSlotOverlay_%d"), Idx + 1));
		SlotBox->AddChild(SlotOverlay);

		UImage* BgImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotBg_%d"), Idx + 1), Tex_SlotNormal, FVector2D(74.f, 74.f));
		if (UOverlaySlot* BgSlot = SlotOverlay->AddChildToOverlay(BgImg))
		{
			BgSlot->SetHorizontalAlignment(HAlign_Fill);
			BgSlot->SetVerticalAlignment(VAlign_Fill);
		}
		HotbarSlotBgs.Add(BgImg);

		UImage* IconImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotIcon_%d"), Idx + 1), ToolIcons[Idx], FVector2D(54.f, 54.f));
		if (UOverlaySlot* IconSlot = SlotOverlay->AddChildToOverlay(IconImg))
		{
			IconSlot->SetHorizontalAlignment(HAlign_Center);
			IconSlot->SetVerticalAlignment(VAlign_Center);
			IconSlot->SetPadding(FMargin(10.f));
		}

		UTextBlock* KeyNum = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("HotbarKey_%d"), Idx + 1), ToolKeys[Idx], 11, Col_WarmCream);
		if (UOverlaySlot* KeySlot = SlotOverlay->AddChildToOverlay(KeyNum))
		{
			KeySlot->SetHorizontalAlignment(HAlign_Left);
			KeySlot->SetVerticalAlignment(VAlign_Top);
			KeySlot->SetPadding(FMargin(7.f, 5.f, 0.f, 0.f));
		}

		if (Idx == 0)
		{
			Txt_Slot1ModeBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Slot1ModeBadge"), TEXT("BALTA [R]"), 9, Col_MustardGold);
			Txt_Slot1ModeBadge->SetJustification(ETextJustify::Center);
			if (UOverlaySlot* ModeSlot = SlotOverlay->AddChildToOverlay(Txt_Slot1ModeBadge))
			{
				ModeSlot->SetHorizontalAlignment(HAlign_Center);
				ModeSlot->SetVerticalAlignment(VAlign_Bottom);
				ModeSlot->SetPadding(FMargin(0.f, 0.f, 0.f, 4.f));
			}
		}
	}

	// Compact [TAB] Backpack Pill next to Slot 4
	UBorder* TabBadgeRim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TabBadgeRim"));
	TabBadgeRim->SetBrushColor(Col_SteelRim);
	TabBadgeRim->SetPadding(FMargin(2.f));
	if (UHorizontalBoxSlot* TabSlot = BottomLeftRow->AddChildToHorizontalBox(TabBadgeRim))
	{
		TabSlot->SetVerticalAlignment(VAlign_Bottom);
		TabSlot->SetPadding(FMargin(6.f, 0.f, 0.f, 12.f));
	}

	UBorder* TabBadgeInner = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TabBadgeInner"));
	TabBadgeInner->SetBrushColor(Col_ScrapBg);
	TabBadgeInner->SetPadding(FMargin(10.f, 8.f));
	TabBadgeRim->AddChild(TabBadgeInner);

	UVerticalBox* TabVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TabBadgeVBox"));
	TabBadgeInner->AddChild(TabVBox);

	UTextBlock* TabKeyTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("TabKeyTxt"), TEXT("[TAB]"), 12, Col_MustardGold);
	TabKeyTxt->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(TabVBox, TabKeyTxt, 1.f);

	Txt_TabBadgeCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_TabBadgeCount"), TEXT("CANTA: 0"), 10, Col_WarmCream);
	Txt_TabBadgeCount->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(TabVBox, Txt_TabBadgeCount, 2.f);

	// =========================================================================
	// 2. TOP-RIGHT: MINIMAL DAY / PHASE / TIMER / QUOTA PILL
	// =========================================================================
	UBorder* TopRightRim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TopRightRim"));
	TopRightRim->SetBrushColor(Col_SteelRim);
	TopRightRim->SetPadding(FMargin(2.f));
	if (UCanvasPanelSlot* TRSlot = Canvas->AddChildToCanvas(TopRightRim))
	{
		TRSlot->SetAnchors(FAnchors(1.f, 0.f, 1.f, 0.f));
		TRSlot->SetAlignment(FVector2D(1.f, 0.f));
		TRSlot->SetPosition(FVector2D(-20.f, 18.f));
		TRSlot->SetAutoSize(true);
	}

	UBorder* TopRightBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TopRightBg"));
	TopRightBg->SetBrushColor(Col_ScrapBg);
	TopRightBg->SetPadding(FMargin(12.f, 8.f));
	TopRightRim->AddChild(TopRightBg);

	UVerticalBox* TopRightVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TopRightVBox"));
	TopRightBg->AddChild(TopRightVBox);

	UHorizontalBox* TopRightHeader = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("TopRightHeader"));
	FRocketYardUIBuilder::AddToVBox(TopRightVBox, TopRightHeader, 2.f);

	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 13, Col_RocketTeal);
	if (UHorizontalBoxSlot* DaySlot = TopRightHeader->AddChildToHorizontalBox(Txt_DayNumber))
	{
		DaySlot->SetVerticalAlignment(VAlign_Center);
		DaySlot->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
	}

	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT("Gunduz"), 13, Col_WarmCream);
	if (UHorizontalBoxSlot* PhaseSlot = TopRightHeader->AddChildToHorizontalBox(Txt_PhaseName))
	{
		PhaseSlot->SetVerticalAlignment(VAlign_Center);
		PhaseSlot->SetPadding(FMargin(0.f, 0.f, 14.f, 0.f));
	}

	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 17, Col_MustardGold);
	if (UHorizontalBoxSlot* TimerSlot = TopRightHeader->AddChildToHorizontalBox(Txt_PhaseTimer))
	{
		TimerSlot->SetVerticalAlignment(VAlign_Center);
	}

	Txt_QuotaSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaSummary"), TEXT("Kota yukleniyor..."), 11, Col_SoftSilver);
	FRocketYardUIBuilder::AddToVBox(TopRightVBox, Txt_QuotaSummary, 2.f);

	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), Col_FadedRed, 0.f);
	Bar_Suspicion->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopRightVBox, Bar_Suspicion, 3.f);

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), Col_RocketTeal, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopRightVBox, Bar_Oxygen, 2.f);

	// =========================================================================
	// 3. TOP-CENTER: STATUS TOAST PILL
	// =========================================================================
	ToastContainer = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ToastContainer"));
	ToastContainer->SetBrushColor(FLinearColor(0.08f, 0.07f, 0.06f, 0.88f));
	ToastContainer->SetPadding(FMargin(18.f, 8.f));
	ToastContainer->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* ToastSlot = Canvas->AddChildToCanvas(ToastContainer))
	{
		ToastSlot->SetAnchors(FAnchors(0.5f, 0.f, 0.5f, 0.f));
		ToastSlot->SetAlignment(FVector2D(0.5f, 0.f));
		ToastSlot->SetPosition(FVector2D(0.f, 22.f));
		ToastSlot->SetAutoSize(true);
		ToastSlot->SetZOrder(30);
	}

	Txt_StatusToast = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_StatusToast"), TEXT(""), 14, Col_MustardGold);
	Txt_StatusToast->SetJustification(ETextJustify::Center);
	ToastContainer->AddChild(Txt_StatusToast);

	// =========================================================================
	// 4. CENTER: CROSSHAIR DOT & [E] INTERACT PROMPT
	// =========================================================================
	CrosshairDot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CrosshairDot"));
	CrosshairDot->SetBrushColor(FLinearColor(1.f, 1.f, 1.f, 0.85f));
	if (UCanvasPanelSlot* DotSlot = Canvas->AddChildToCanvas(CrosshairDot))
	{
		DotSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		DotSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		DotSlot->SetPosition(FVector2D(0.f, 0.f));
		DotSlot->SetSize(FVector2D(5.f, 5.f));
	}

	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 17, Col_MustardGold);
	Txt_InteractPrompt->SetJustification(ETextJustify::Center);
	Txt_InteractPrompt->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PromptSlot = Canvas->AddChildToCanvas(Txt_InteractPrompt))
	{
		PromptSlot->SetAnchors(FAnchors(0.5f, 0.58f, 0.5f, 0.58f));
		PromptSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		PromptSlot->SetPosition(FVector2D(0.f, 0.f));
		PromptSlot->SetSize(FVector2D(460.f, 36.f));
	}

	// =========================================================================
	// 5. CENTER [TAB] INVENTORY OVERLAY (CONCEPT C: LEGAL BASKET + SECRET STASH)
	// =========================================================================
	UBorder* InvBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InventoryBackdrop"));
	InvBackdrop->SetBrushColor(FLinearColor(0.02f, 0.02f, 0.03f, 0.58f));
	InvBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	InventoryOverlayRoot = InvBackdrop;
	if (UCanvasPanelSlot* BackSlot = Canvas->AddChildToCanvas(InvBackdrop))
	{
		BackSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		BackSlot->SetOffsets(FMargin(0.f));
		BackSlot->SetZOrder(10);
	}

	UOverlay* InvCenterAlign = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("InvCenterAlign"));
	InvBackdrop->AddChild(InvCenterAlign);

	UBorder* InvOuterRim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InvOuterRim"));
	InvOuterRim->SetBrushColor(Col_SteelRim);
	InvOuterRim->SetPadding(FMargin(3.f));
	InvCardRoot = InvOuterRim;
	if (UOverlaySlot* RimSlot = InvCenterAlign->AddChildToOverlay(InvOuterRim))
	{
		RimSlot->SetHorizontalAlignment(HAlign_Center);
		RimSlot->SetVerticalAlignment(VAlign_Center);
	}

	UBorder* InvCard = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InvCard"));
	InvCard->SetBrushColor(Col_ScrapCard);
	InvCard->SetPadding(FMargin(18.f, 14.f));
	InvOuterRim->AddChild(InvCard);

	UVerticalBox* InvMainVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvMainVBox"));
	InvCard->AddChild(InvMainVBox);

	// Top Title Row
	UHorizontalBox* InvTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvTitleRow, 4.f);

	UTextBlock* InvTitleTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("InvTitleTxt"), TEXT("ENVANTER  |  MAHKUM CANTASI"), 18, Col_WarmCream);
	if (UHorizontalBoxSlot* TitleSlot = InvTitleRow->AddChildToHorizontalBox(InvTitleTxt))
	{
		TitleSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		TitleSlot->SetVerticalAlignment(VAlign_Center);
	}

	UButton* CloseInvBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_CloseInventory"), TEXT("[TAB] KAPAT"), Col_FadedRed);
	CloseInvBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleCloseInventoryClicked);
	if (UHorizontalBoxSlot* CloseSlot = InvTitleRow->AddChildToHorizontalBox(CloseInvBtn))
	{
		CloseSlot->SetVerticalAlignment(VAlign_Center);
	}

	// Two-Column Body: Left = SEPET / LEGAL (4x3), Right = GIZLI ZULA / KACAK (3x3)
	UHorizontalBox* InvColumns = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvColumns"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvColumns, 10.f);

	// --- LEFT COLUMN: LEGAL BASKET ---
	UVerticalBox* LegalCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LegalCol"));
	if (UHorizontalBoxSlot* LColSlot = InvColumns->AddChildToHorizontalBox(LegalCol))
	{
		LColSlot->SetPadding(FMargin(0.f, 0.f, 18.f, 0.f));
		LColSlot->SetVerticalAlignment(VAlign_Top);
	}

	UBorder* LegalHeaderBar = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LegalHeaderBar"));
	LegalHeaderBar->SetBrushColor(Col_RocketTeal);
	LegalHeaderBar->SetPadding(FMargin(10.f, 6.f));
	FRocketYardUIBuilder::AddToVBox(LegalCol, LegalHeaderBar, 4.f);

	Txt_LegalHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LegalHeaderCount"), TEXT("SEPET / LEGAL  (0)"), 14, Col_WarmCream);
	LegalHeaderBar->AddChild(Txt_LegalHeaderCount);

	UUniformGridPanel* LegalGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("LegalGrid"));
	LegalGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(LegalCol, LegalGrid, 4.f);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxLegalSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("LegalCellSize_%d"), i));
		CellSize->SetWidthOverride(88.f);
		CellSize->SetHeightOverride(88.f);
		LegalGrid->AddChildToUniformGrid(CellSize, i / 4, i % 4);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("LegalCellOv_%d"), i));
		CellSize->AddChild(CellOverlay);

		UImage* CellBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("LegalCellBg_%d"), i), Tex_SlotLegal, FVector2D(88.f, 88.f));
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
			S->SetPadding(FMargin(14.f, 10.f, 14.f, 18.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellName_%d"), i), TEXT(""), 9, Col_SoftSilver);
		CellName->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellName))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(4.f, 0.f, 4.f, 4.f));
		}

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellQty_%d"), i), TEXT(""), 13, Col_MustardGold);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 5.f, 7.f, 0.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		LegalSlots.Add(SlotW);
	}

	// --- RIGHT COLUMN: SECRET STASH / CONTRABAND ---
	UVerticalBox* ContrabandCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ContrabandCol"));
	if (UHorizontalBoxSlot* RColSlot = InvColumns->AddChildToHorizontalBox(ContrabandCol))
	{
		RColSlot->SetVerticalAlignment(VAlign_Top);
	}

	UBorder* ContrabandHeaderBar = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ContrabandHeaderBar"));
	ContrabandHeaderBar->SetBrushColor(Col_FadedRed);
	ContrabandHeaderBar->SetPadding(FMargin(10.f, 6.f));
	FRocketYardUIBuilder::AddToVBox(ContrabandCol, ContrabandHeaderBar, 4.f);

	Txt_ContrabandHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ContrabandHeaderCount"), TEXT("GIZLI ZULA / KACAK  (0)"), 14, Col_WarmCream);
	ContrabandHeaderBar->AddChild(Txt_ContrabandHeaderCount);

	UUniformGridPanel* ContrabandGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("ContrabandGrid"));
	ContrabandGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(ContrabandCol, ContrabandGrid, 4.f);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxContrabandSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SecretCellSize_%d"), i));
		CellSize->SetWidthOverride(88.f);
		CellSize->SetHeightOverride(88.f);
		ContrabandGrid->AddChildToUniformGrid(CellSize, i / 3, i % 3);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("SecretCellOv_%d"), i));
		CellSize->AddChild(CellOverlay);

		UImage* CellBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("SecretCellBg_%d"), i), Tex_PocketContraband, FVector2D(88.f, 88.f));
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
			S->SetPadding(FMargin(14.f, 16.f, 14.f, 16.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellName_%d"), i), TEXT(""), 9, Col_WarmCream);
		CellName->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellName))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(4.f, 0.f, 4.f, 4.f));
		}

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellQty_%d"), i), TEXT(""), 12, Col_MustardGold);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 12.f, 7.f, 0.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		ContrabandSlots.Add(SlotW);
	}

	// Controls Hint Strip
	UTextBlock* InvHintTxt = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("InvHintTxt"),
		TEXT("Surukle & Birak: Yuvaya Tasi  |  Kenara Birak: Yere Dusur  |  Ctrl + Sol Tik: Adet Sec & Bol"),
		10, Col_SoftSilver);
	InvHintTxt->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvHintTxt, 4.f);

	// --- BOTTOM FOOTER BAR: SHARED VAULT, NIGHT BOAT, ROCKET PROGRESS & PERSONAL COINS ---
	UBorder* FooterDivider = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("FooterDivider"));
	FooterDivider->SetBrushColor(FLinearColor(0.28f, 0.30f, 0.32f, 0.8f));
	FooterDivider->SetPadding(FMargin(0.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, FooterDivider, 4.f);

	UHorizontalBox* FooterRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvFooterRow"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, FooterRow, 4.f);

	UVerticalBox* FooterLeft = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvFooterLeft"));
	if (UHorizontalBoxSlot* FLSlot = FooterRow->AddChildToHorizontalBox(FooterLeft))
	{
		FLSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		FLSlot->SetVerticalAlignment(VAlign_Center);
	}

	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("Ortak Kasa: $0"), 14, Col_CashGreen);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Txt_SharedVault, 1.f);

	Txt_ActiveNightBoat = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ActiveNightBoat"), TEXT("Gece Teknesi: Bekleniyor"), 11, Col_SoftSilver);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Txt_ActiveNightBoat, 1.f);

	Bar_RocketProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_RocketProgress"), Col_RocketTeal, 0.f);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Bar_RocketProgress, 3.f);

	UBorder* CoinBadge = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CoinBadge"));
	CoinBadge->SetBrushColor(FLinearColor(0.10f, 0.08f, 0.06f, 1.f));
	CoinBadge->SetPadding(FMargin(14.f, 8.f));
	if (UHorizontalBoxSlot* CSlot = FooterRow->AddChildToHorizontalBox(CoinBadge))
	{
		CSlot->SetVerticalAlignment(VAlign_Center);
		CSlot->SetPadding(FMargin(16.f, 0.f, 0.f, 0.f));
	}

	UHorizontalBox* CoinRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("CoinRow"));
	CoinBadge->AddChild(CoinRow);

	USizeBox* CoinIconBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("CoinIconBox"));
	CoinIconBox->SetWidthOverride(30.f);
	CoinIconBox->SetHeightOverride(30.f);
	if (UHorizontalBoxSlot* CISlot = CoinRow->AddChildToHorizontalBox(CoinIconBox))
	{
		CISlot->SetVerticalAlignment(VAlign_Center);
		CISlot->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}
	CoinIconBox->AddChild(MakeTexImage(WidgetTree, TEXT("Img_CoinIcon"), Tex_IconCoin, FVector2D(30.f, 30.f)));

	Txt_PersonalCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PersonalCash"), TEXT("$0"), 20, Col_MustardGold);
	if (UHorizontalBoxSlot* CashSlot = CoinRow->AddChildToHorizontalBox(Txt_PersonalCash))
	{
		CashSlot->SetVerticalAlignment(VAlign_Center);
	}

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

void UWBP_MainHUDBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (ToastContainer)
	{
		ToastContainer->SetVisibility(ESlateVisibility::Collapsed);
	}
	else if (Txt_StatusToast)
	{
		Txt_StatusToast->SetVisibility(ESlateVisibility::Collapsed);
	}

	UWorld* World = GetWorld();
	AGS_IslandState* IslandState = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	CachedIslandState = IslandState;

	if (IslandState)
	{
		IslandState->OnPhaseChanged.AddDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
		IslandState->OnDailyQuotasUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
		IslandState->OnVaultUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
		IslandState->OnNightBoatChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
		IslandState->OnRocketProgressUpdated.AddDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);

		RefreshAllFromIslandState();
	}
}

void UWBP_MainHUDBase::NativeDestruct()
{
	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		IslandState->OnPhaseChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePhaseChanged);
		IslandState->OnDailyQuotasUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleDailyQuotasUpdated);
		IslandState->OnVaultUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleSharedVaultUpdated);
		IslandState->OnNightBoatChanged.RemoveDynamic(this, &UWBP_MainHUDBase::HandleNightBoatChanged);
		IslandState->OnRocketProgressUpdated.RemoveDynamic(this, &UWBP_MainHUDBase::HandleRocketProgressUpdated);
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
		DragGhostRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
	}
	UpdateDragGhostPosition(ScreenPos);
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

	if (Stash)
	{
		if (FindSlotUnderScreenPos(ScreenPos, bTargetContraband, TargetSlot))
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
	DragSourceSlot = -1;
	DragQuantity = 0;
	if (DragGhostRoot)
	{
		DragGhostRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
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

FReply UWBP_MainHUDBase::NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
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
		return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
	}

	if (InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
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
	if (bIsInventoryOpen && bIsDraggingItem)
	{
		UpdateDragGhostPosition(InMouseEvent.GetScreenSpacePosition());
		return FReply::Handled();
	}
	return Super::NativeOnMouseMove(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bIsInventoryOpen && bIsDraggingItem && !bDragIsClickHoldMode && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		CompleteDragAtScreenPos(InMouseEvent.GetScreenSpacePosition());
		return FReply::Handled().ReleaseMouseCapture();
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (bIsInventoryOpen)
	{
		const FKey Key = InKeyEvent.GetKey();
		if (Key == EKeys::Escape)
		{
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
	if (IdLower.Contains(TEXT("ironore")) || IdLower.Contains(TEXT("iron")) || NameLower.Contains(TEXT("demir")))
	{
		return Tex_IconIronOre;
	}
	if (IdLower.Contains(TEXT("stone")) || IdLower.Contains(TEXT("rock")) || IdLower.Contains(TEXT("ore")) || NameLower.Contains(TEXT("tas")))
	{
		return Tex_IconStone;
	}
	if (IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman")) || NameLower.Contains(TEXT("bugday")))
	{
		return Tex_IconHay;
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

void UWBP_MainHUDBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (bIsInventoryOpen && bIsDraggingItem && bDragIsClickHoldMode && FSlateApplication::IsInitialized())
	{
		UpdateDragGhostPosition(FSlateApplication::Get().GetCursorPos());
	}

	if (AGS_IslandState* IslandState = CachedIslandState.Get())
	{
		if (Txt_PhaseTimer)
		{
			const int32 TotalSeconds = FMath::Max(0, FMath::FloorToInt(IslandState->PhaseTimeRemaining));
			const int32 Minutes = TotalSeconds / 60;
			const int32 Seconds = TotalSeconds % 60;
			Txt_PhaseTimer->SetText(FText::FromString(FString::Printf(TEXT("%02d:%02d"), Minutes, Seconds)));
		}

		if (Txt_DayNumber)
		{
			Txt_DayNumber->SetText(FText::FromString(FString::Printf(TEXT("GUN %d"), IslandState->CurrentDay)));
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		// Interact Prompt Trace (hidden while inventory is open)
		if (Txt_InteractPrompt)
		{
			bool bShowPrompt = false;
			if (!bIsInventoryOpen)
			{
				if (UWorld* World = GetWorld())
				{
					FVector CamLoc = FVector::ZeroVector;
					FRotator CamRot = FRotator::ZeroRotator;
					PC->GetPlayerViewPoint(CamLoc, CamRot);
					const FVector TraceEnd = CamLoc + (CamRot.Vector() * 260.f);

					FHitResult Hit;
					FCollisionQueryParams Params(SCENE_QUERY_STAT(HUDInteractTrace), false);
					if (APawn* MyPawn = PC->GetPawn())
					{
						Params.AddIgnoredActor(MyPawn);
					}

					if (World->LineTraceSingleByChannel(Hit, CamLoc, TraceEnd, ECC_Visibility, Params))
					{
						if (AActor* HitActor = Hit.GetActor())
						{
							if (HitActor->GetClass()->ImplementsInterface(UInteractableInterface::StaticClass()))
							{
								const AVoxelMineGrid* MineGrid = Cast<AVoxelMineGrid>(HitActor);
								const AMineElevator* Elevator = Cast<AMineElevator>(HitActor);
								if (Elevator)
								{
									const FText PromptText = Elevator->GetDynamicInteractPrompt(Hit.GetComponent());
									Txt_InteractPrompt->SetText(PromptText);
									bShowPrompt = !PromptText.IsEmpty();
								}
								else if (!MineGrid)
								{
									const FText PromptText = IInteractableInterface::Execute_GetInteractPrompt(HitActor);
									Txt_InteractPrompt->SetText(PromptText);
									bShowPrompt = !PromptText.IsEmpty();
								}
								else if (MineGrid->IsGhostSupportComponent(Hit.GetComponent()))
								{
									const FText PromptText = MineGrid->GetGhostInteractPromptForLocation(CamLoc);
									Txt_InteractPrompt->SetText(PromptText);
									bShowPrompt = !PromptText.IsEmpty();
								}
							}
						}
					}
				}
			}
			Txt_InteractPrompt->SetVisibility(bShowPrompt ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}

		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			// 1. Update Dual-Ring Material (Left = Health/Oxygen, Right = Stamina)
			if (DualRingMID)
			{
				float LeftPct = Prisoner->GetHealthPercent();
				if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
				{
					if (Stash->bIsUnderwater && Stash->MaxOxygen > 0.f)
					{
						LeftPct = FMath::Clamp(Stash->CurrentOxygen / Stash->MaxOxygen, 0.f, 1.f);
					}
				}
				const float StaminaPct = Prisoner->GetStaminaPercent();
				DualRingMID->SetScalarParameterValue(TEXT("HealthPct"), LeftPct);
				DualRingMID->SetScalarParameterValue(TEXT("StaminaPct"), StaminaPct);
			}

			if (Txt_RingCenterAlert)
			{
				if (Prisoner->IsTased())
				{
					Txt_RingCenterAlert->SetText(FText::FromString(TEXT("SOK!")));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_FadedRed));
				}
				else if (Prisoner->IsStaminaExhausted())
				{
					Txt_RingCenterAlert->SetText(FText::FromString(TEXT("YORGUN")));
					Txt_RingCenterAlert->SetColorAndOpacity(FSlateColor(Col_MustardGold));
				}
				else
				{
					Txt_RingCenterAlert->SetText(FText::GetEmpty());
				}
			}

			// 2. Update 4 Square Hotbar Slots Active Frame
			const int32 ToolSlot = Prisoner->GetEquippedToolSlot();
			const bool bAxeMode = Prisoner->IsPickAxeInAxeMode();
			if (ToolSlot != CachedEquippedSlot || bAxeMode != CachedAxeMode)
			{
				CachedEquippedSlot = ToolSlot;
				CachedAxeMode = bAxeMode;

				for (int32 Idx = 0; Idx < HotbarSlotBgs.Num(); ++Idx)
				{
					if (UImage* Bg = HotbarSlotBgs[Idx])
					{
						const bool bActive = (ToolSlot == (Idx + 1));
						UTexture2D* TargetTex = bActive ? Tex_SlotActive : Tex_SlotNormal;
						if (TargetTex)
						{
							FSlateBrush Brush;
							Brush.SetResourceObject(TargetTex);
							Brush.ImageSize = FVector2D(74.f, 74.f);
							Brush.DrawAs = ESlateBrushDrawType::Image;
							Bg->SetBrush(Brush);
						}
					}
				}

				if (Txt_Slot1ModeBadge)
				{
					Txt_Slot1ModeBadge->SetText(FText::FromString(bAxeMode ? TEXT("BALTA [R]") : TEXT("KAZMA [R]")));
					Txt_Slot1ModeBadge->SetVisibility(ToolSlot == 1 ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
				}
			}

			// 3. Stash, Coins, Suspicion & Live Inventory Refresh
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				if (Txt_PersonalCash)
				{
					Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("$%d"), Stash->PersonalBlackMarketCoins)));
				}

				int32 TotalItems = 0;
				for (const FInventoryItemData& It : Stash->LegalBasket) { TotalItems += FMath::Max(1, It.Quantity); }
				for (const FInventoryItemData& It : Stash->SecretStash) { TotalItems += FMath::Max(1, It.Quantity); }

				if (Txt_TabBadgeCount)
				{
					Txt_TabBadgeCount->SetText(FText::FromString(FString::Printf(TEXT("CANTA: %d"), TotalItems)));
				}

				if (Bar_Suspicion)
				{
					const float SuspPct = FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f);
					Bar_Suspicion->SetPercent(SuspPct);
					Bar_Suspicion->SetVisibility(SuspPct > 0.01f ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
				}

				if (Bar_Oxygen)
				{
					const bool bShowOxygen = Stash->bIsUnderwater || Stash->CurrentOxygen < Stash->MaxOxygen;
					Bar_Oxygen->SetVisibility(bShowOxygen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					const float OxyPercent = Stash->MaxOxygen > 0.f ? (Stash->CurrentOxygen / Stash->MaxOxygen) : 1.f;
					Bar_Oxygen->SetPercent(FMath::Clamp(OxyPercent, 0.f, 1.f));
				}

				if (bIsInventoryOpen)
				{
					InventoryRefreshTimer -= InDeltaTime;
					if (InventoryRefreshTimer <= 0.f)
					{
						InventoryRefreshTimer = 0.20f;
						RefreshInventoryGrid(Stash);
					}
				}
			}
		}
	}

	if (ToastTimeRemaining > 0.f)
	{
		ToastTimeRemaining -= InDeltaTime;
		if (ToastTimeRemaining <= 0.f)
		{
			if (ToastContainer)
			{
				ToastContainer->SetVisibility(ESlateVisibility::Collapsed);
			}
			else if (Txt_StatusToast)
			{
				Txt_StatusToast->SetVisibility(ESlateVisibility::Collapsed);
			}
		}
	}
}

void UWBP_MainHUDBase::ShowStatusToast(const FText& Message, float Duration)
{
	if (!Txt_StatusToast)
	{
		return;
	}

	Txt_StatusToast->SetText(Message);
	Txt_StatusToast->SetVisibility(ESlateVisibility::Visible);
	if (ToastContainer)
	{
		ToastContainer->SetVisibility(ESlateVisibility::Visible);
	}
	ToastTimeRemaining = FMath::Max(0.1f, Duration);
}

void UWBP_MainHUDBase::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (!Txt_PhaseName)
	{
		return;
	}

	FString PhaseLabel;
	switch (NewPhase)
	{
	case EDayPhase::Day:
		PhaseLabel = TEXT("Gunduz");
		break;
	case EDayPhase::EveningBridgeCheck:
		PhaseLabel = TEXT("Aksam Kontrol");
		break;
	case EDayPhase::Night:
		PhaseLabel = TEXT("Gece");
		break;
	default:
		PhaseLabel = TEXT("Faz");
		break;
	}
	Txt_PhaseName->SetText(FText::FromString(PhaseLabel));
}

void UWBP_MainHUDBase::HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas)
{
	if (Txt_QuotaSummary)
	{
		TArray<FString> Parts;
		for (const FResourceQuotaEntry& Entry : Quotas)
		{
			const FString Label = Entry.DisplayName.IsEmpty() ? Entry.ResourceId.ToString() : Entry.DisplayName.ToString();
			Parts.Add(FString::Printf(TEXT("%s %d/%d"), *Label, Entry.CurrentAmount, Entry.TargetAmount));
		}
		Txt_QuotaSummary->SetText(FText::FromString(Parts.Num() > 0 ? FString::Join(Parts, TEXT(" · ")) : TEXT("Kota bekleniyor")));
	}

	BP_OnQuotasRefreshed(Quotas);
}

void UWBP_MainHUDBase::HandleSharedVaultUpdated(int32 NewVaultCoins)
{
	if (Txt_SharedVault)
	{
		Txt_SharedVault->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d"), NewVaultCoins)));
	}
}

void UWBP_MainHUDBase::HandleNightBoatChanged(FName BoatId, const FText& BoatDisplayName)
{
	if (Txt_ActiveNightBoat)
	{
		const FText Display = BoatId.IsNone()
			? FText::FromString(TEXT("Gece Teknesi: Yok"))
			: FText::FromString(FString::Printf(TEXT("Gece Teknesi: %s"), *BoatDisplayName.ToString()));
		Txt_ActiveNightBoat->SetText(Display);
	}
}

void UWBP_MainHUDBase::HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent)
{
	if (Bar_RocketProgress)
	{
		Bar_RocketProgress->SetPercent(FMath::Clamp(NewPercent / 100.f, 0.f, 1.f));
	}
}

void UWBP_MainHUDBase::RefreshAllFromIslandState()
{
	AGS_IslandState* IslandState = CachedIslandState.Get();
	if (!IslandState)
	{
		return;
	}

	HandlePhaseChanged(IslandState->CurrentPhase);
	HandleDailyQuotasUpdated(IslandState->DailyQuotas);
	HandleSharedVaultUpdated(IslandState->SharedVaultCoins);
	HandleNightBoatChanged(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
	HandleRocketProgressUpdated(IslandState->RocketStage, IslandState->RocketProgressPercent);
}
