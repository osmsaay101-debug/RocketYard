#include "UI/WBP_MainHUDBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "AudioDevice.h"
#include "GameFramework/GameUserSettings.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/ConfigCacheIni.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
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
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/FishingBobber.h"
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
	if (!Mat_RadialProgress)
	{
		Mat_RadialProgress = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_RadialProgress.M_UI_RadialProgress"));
	}
	if (!Mat_FishTensionDial)
	{
		Mat_FishTensionDial = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/ConceptC/M_UI_FishTensionDial.M_UI_FishTensionDial"));
	}
	if (!Tex_RingFrame)         Tex_RingFrame         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_HUD_RingFrame.T_HUD_RingFrame"));
	if (!Tex_RivetedPanel)      Tex_RivetedPanel      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_RivetedPanel.T_UI_RivetedPanel"));
	if (!Tex_HazardStamp)       Tex_HazardStamp       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_HazardStamp.T_UI_HazardStamp"));
	if (!Tex_KeycapE)           Tex_KeycapE           = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_KeycapE.T_UI_KeycapE"));
	if (!Tex_IconBackpack)      Tex_IconBackpack      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Backpack.T_Icon_Backpack"));
	if (!Tex_IconTallow)        Tex_IconTallow        = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Tallow.T_Icon_Tallow"));
	if (!Tex_IconYellowBoot)    Tex_IconYellowBoot    = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_YellowBoot.T_Icon_YellowBoot"));
	if (!Tex_IconGoldNecklace)  Tex_IconGoldNecklace  = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_GoldNecklace.T_Icon_GoldNecklace"));
	if (!Tex_IconFishMeat)      Tex_IconFishMeat      = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_FishMeat.T_Icon_FishMeat"));
	if (!Tex_UI_FishDialFrame)  Tex_UI_FishDialFrame  = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_FishDialFrame.T_UI_FishDialFrame"));
	if (!Tex_UI_FishDialNeedle) Tex_UI_FishDialNeedle = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_FishDialNeedle.T_UI_FishDialNeedle"));
	if (!Tex_UI_PauseCardBg)    Tex_UI_PauseCardBg    = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PauseCardBg.T_UI_PauseCardBg"));
	if (!Tex_UI_PauseDivider)   Tex_UI_PauseDivider   = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PauseDivider.T_UI_PauseDivider"));
	if (!Tex_C2_SteelPanel)     Tex_C2_SteelPanel     = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_C2_SteelPanel.T_UI_C2_SteelPanel"));
	if (!Tex_C2_SubFrame)       Tex_C2_SubFrame       = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_C2_SubFrame.T_UI_C2_SubFrame"));
	if (!Tex_C2_TealHeader)     Tex_C2_TealHeader     = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_C2_TealHeader.T_UI_C2_TealHeader"));
	if (!Tex_C2_CrimsonHeader)  Tex_C2_CrimsonHeader  = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_UI_C2_CrimsonHeader.T_UI_C2_CrimsonHeader"));
	if (!Tex_IconHeart)        Tex_IconHeart        = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Heart.T_Icon_Heart"));
	if (!Tex_IconBolt)         Tex_IconBolt         = LoadUITex(TEXT("/Game/UI/Theme/ConceptC/T_Icon_Bolt.T_Icon_Bolt"));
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
	HotbarSlotBorders.Empty();
	LegalSlots.Empty();
	ContrabandSlots.Empty();

	auto MakeC2TileBrush = [](const FLinearColor& FillCol, const FLinearColor& BorderCol, float Radius = 4.f, float BorderW = 1.f) -> FSlateBrush
	{
		FSlateBrush B;
		B.DrawAs = ESlateBrushDrawType::RoundedBox;
		B.TintColor = FSlateColor(FillCol);
		B.OutlineSettings.CornerRadii = FVector4(Radius, Radius, Radius, Radius);
		B.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
		B.OutlineSettings.Width = BorderW;
		B.OutlineSettings.Color = FSlateColor(BorderCol);
		B.OutlineSettings.bUseBrushTransparency = false;
		return B;
	};
	auto SRGB = [](uint8 R, uint8 G, uint8 B, uint8 A = 255) -> FLinearColor
	{
		return FLinearColor::FromSRGBColor(FColor(R, G, B, A));
	};
	const FLinearColor C2_Cyan           = SRGB(64, 224, 232, 255);
	const FLinearColor C2_Amber          = SRGB(242, 172, 58, 255);
	const FLinearColor C2_Crimson        = SRGB(224, 72, 74, 255);
	const FLinearColor C2_SlotFill       = SRGB(26, 33, 40, 235);
	const FLinearColor C2_SlotRim        = SRGB(62, 74, 86, 235);
	const FLinearColor C2_SlotActiveFill = SRGB(24, 48, 54, 242);
	const FLinearColor C2_SecretSlotFill = SRGB(44, 26, 30, 235);
	const FLinearColor C2_SecretSlotRim  = SRGB(124, 52, 56, 235);
	const FLinearColor C2_TabKeyFill     = SRGB(24, 30, 36, 240);
	const FLinearColor C2_TabKeyRim      = SRGB(98, 114, 128, 240);

	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("HUDCanvas"));
	WidgetTree->RootWidget = Canvas;

	auto MakeNineBoxImage = [this](const FName Name, UTexture2D* Tex, float MarginFrac = 0.16f) -> UImage*
	{
		UImage* Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		if (Tex)
		{
			FSlateBrush Brush;
			Brush.SetResourceObject(Tex);
			Brush.DrawAs = ESlateBrushDrawType::Box;
			Brush.Margin = FMargin(MarginFrac);
			Img->SetBrush(Brush);
		}
		return Img;
	};

	auto WrapInRivetedPanel = [this, &MakeNineBoxImage](const FString& Prefix, UWidget* Content, FMargin ContentPadding, UTexture2D* PanelTex) -> UOverlay*
	{
		UOverlay* Ov = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("%s_Ov"), *Prefix));
		UTexture2D* UseTex = PanelTex ? PanelTex : (Tex_C2_SteelPanel ? Tex_C2_SteelPanel.Get() : Tex_RivetedPanel.Get());
		UImage* Bg = MakeNineBoxImage(*FString::Printf(TEXT("%s_Bg"), *Prefix), UseTex, 0.14f);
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
	};

	// =========================================================================
	// 1. BOTTOM-LEFT: CONCEPT 2 SPLIT DUAL-ARC GAUGE + CONNECTED STEEL HOTBAR DOCK
	//    Built in a Canvas Overlay so the Circular Gauge overlaps cleanly ON TOP of the Dock's left edge!
	// =========================================================================
	UOverlay* BottomLeftCluster = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("BottomLeftCluster"));
	if (UCanvasPanelSlot* BLSlot = Canvas->AddChildToCanvas(BottomLeftCluster))
	{
		BLSlot->SetAnchors(FAnchors(0.f, 1.f, 0.f, 1.f));
		BLSlot->SetAlignment(FVector2D(0.f, 1.f));
		BLSlot->SetPosition(FVector2D(22.f, -20.f));
		BLSlot->SetAutoSize(true);
	}

	// Connected Brushed-Steel Hotbar Dock (added FIRST so Circular Gauge sits cleanly in front of its left edge)
	UHorizontalBox* DockRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HotbarDockRow"));

	// Compact [TAB] Keycap Badge (exact Concept 2 look — clean horizontal keycap, no clutter below)
	UBorder* TabCap = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("DockTabCap"));
	TabCap->SetBrush(MakeC2TileBrush(C2_TabKeyFill, C2_TabKeyRim, 4.f, 1.2f));
	TabCap->SetPadding(FMargin(10.f, 4.f));
	if (UHorizontalBoxSlot* S = DockRow->AddChildToHorizontalBox(TabCap))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(24.f, 0.f, 10.f, 0.f));
	}
	UTextBlock* TabCapTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("TabKeyTxt"), TEXT("TAB"), 12, Col_WarmCream);
	TabCap->AddChild(TabCapTxt);

	Txt_TabBadgeCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_TabBadgeCount"), TEXT(""), 1, FLinearColor::Transparent);
	Txt_TabBadgeCount->SetVisibility(ESlateVisibility::Collapsed);

	UTexture2D* ToolIcons[4] = { Tex_IconPickAxe, Tex_IconHoe, Tex_IconFishingRod, Tex_IconFlashlight };
	const TCHAR* ToolKeys[4] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("4") };

	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		USizeBox* SlotBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("HotbarSlotBox_%d"), Idx + 1));
		SlotBox->SetWidthOverride(64.f);
		SlotBox->SetHeightOverride(64.f);
		if (UHorizontalBoxSlot* HSlot = DockRow->AddChildToHorizontalBox(SlotBox))
		{
			HSlot->SetVerticalAlignment(VAlign_Center);
			HSlot->SetPadding(FMargin(0.f, 0.f, (Idx < 3) ? 7.f : 0.f, 0.f));
		}

		UBorder* SlotTile = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("HotbarSlotTile_%d"), Idx + 1));
		SlotTile->SetBrush(MakeC2TileBrush(Idx == 0 ? C2_SlotActiveFill : C2_SlotFill, Idx == 0 ? C2_Cyan : C2_SlotRim, 4.f, Idx == 0 ? 1.8f : 1.f));
		SlotTile->SetPadding(FMargin(0.f));
		SlotBox->AddChild(SlotTile);
		HotbarSlotBorders.Add(SlotTile);

		UOverlay* SlotOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("HotbarSlotOverlay_%d"), Idx + 1));
		SlotTile->AddChild(SlotOverlay);

		UImage* IconImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotIcon_%d"), Idx + 1), ToolIcons[Idx], FVector2D(42.f, 42.f));
		if (UOverlaySlot* IconSlot = SlotOverlay->AddChildToOverlay(IconImg))
		{
			IconSlot->SetHorizontalAlignment(HAlign_Center);
			IconSlot->SetVerticalAlignment(VAlign_Center);
			IconSlot->SetPadding(FMargin(6.f));
		}

		UTextBlock* KeyNum = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("HotbarKey_%d"), Idx + 1), ToolKeys[Idx], 11, Col_SoftSilver);
		if (UOverlaySlot* KeySlot = SlotOverlay->AddChildToOverlay(KeyNum))
		{
			KeySlot->SetHorizontalAlignment(HAlign_Left);
			KeySlot->SetVerticalAlignment(VAlign_Top);
			KeySlot->SetPadding(FMargin(6.f, 2.f, 0.f, 0.f));
		}

		if (Idx == 0)
		{
			// Keep Slot 1 clean inside like Concept 2 (hidden badge, pointer kept valid for mode updates)
			Txt_Slot1ModeBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Slot1ModeBadge"), TEXT(""), 8, C2_Cyan);
			Txt_Slot1ModeBadge->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	UOverlay* HotbarDockPanel = WrapInRivetedPanel(TEXT("HotbarDock"), DockRow, FMargin(14.f, 11.f), Tex_C2_SteelPanel);
	if (UOverlaySlot* DockSlot = BottomLeftCluster->AddChildToOverlay(HotbarDockPanel))
	{
		DockSlot->SetHorizontalAlignment(HAlign_Left);
		DockSlot->SetVerticalAlignment(VAlign_Bottom);
		DockSlot->SetPadding(FMargin(140.f, 0.f, 0.f, 10.f));
	}

	// Circular Brushed-Steel Dual-Arc Gauge (172x172, layered cleanly ON TOP of the Dock's left edge)
	USizeBox* RingSizeBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DualRingSizeBox"));
	RingSizeBox->SetWidthOverride(172.f);
	RingSizeBox->SetHeightOverride(172.f);
	if (UOverlaySlot* RSlot = BottomLeftCluster->AddChildToOverlay(RingSizeBox))
	{
		RSlot->SetHorizontalAlignment(HAlign_Left);
		RSlot->SetVerticalAlignment(VAlign_Bottom);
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
			RingBrush.ImageSize = FVector2D(172.f, 172.f);
			RingBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_DualRingFill->SetBrush(RingBrush);
		}
	}
	if (UOverlaySlot* FillSlot = RingOverlay->AddChildToOverlay(Img_DualRingFill))
	{
		FillSlot->SetHorizontalAlignment(HAlign_Fill);
		FillSlot->SetVerticalAlignment(VAlign_Fill);
	}

	// Left Cyan Heart & Right Amber Bolt on outer ring bezel (matching Concept 2)
	UImage* Img_HeartIcon = MakeTexImage(WidgetTree, TEXT("Img_HeartIcon"), Tex_IconHeart, FVector2D(13.f, 13.f));
	Img_HeartIcon->SetColorAndOpacity(C2_Cyan);
	if (UOverlaySlot* HeartSlot = RingOverlay->AddChildToOverlay(Img_HeartIcon))
	{
		HeartSlot->SetHorizontalAlignment(HAlign_Left);
		HeartSlot->SetVerticalAlignment(VAlign_Center);
		HeartSlot->SetPadding(FMargin(6.f, 0.f, 0.f, 0.f));
	}
	UImage* Img_BoltIcon = MakeTexImage(WidgetTree, TEXT("Img_BoltIcon"), Tex_IconBolt, FVector2D(13.f, 13.f));
	Img_BoltIcon->SetColorAndOpacity(C2_Amber);
	if (UOverlaySlot* BoltSlot = RingOverlay->AddChildToOverlay(Img_BoltIcon))
	{
		BoltSlot->SetHorizontalAlignment(HAlign_Right);
		BoltSlot->SetVerticalAlignment(VAlign_Center);
		BoltSlot->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}

	// Center Obsidian Circle Live Readouts: CAN (100%) / divider / STAMINA (100%)
	UVerticalBox* RingCenterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("RingCenterVBox"));
	if (UOverlaySlot* CenterSlot = RingOverlay->AddChildToOverlay(RingCenterVBox))
	{
		CenterSlot->SetHorizontalAlignment(HAlign_Center);
		CenterSlot->SetVerticalAlignment(VAlign_Center);
	}

	Txt_RingHealthPct = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RingHealthPct"), TEXT("CAN\n(100%)"), 12, C2_Cyan);
	Txt_RingHealthPct->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(RingCenterVBox, Txt_RingHealthPct, 3.f);

	UBorder* RingMidDiv = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("RingMidDiv"));
	RingMidDiv->SetBrushColor(SRGB(68, 82, 94, 180));
	RingMidDiv->SetPadding(FMargin(30.f, 0.5f));
	FRocketYardUIBuilder::AddToVBox(RingCenterVBox, RingMidDiv, 3.f, HAlign_Center);

	Txt_RingStaminaPct = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RingStaminaPct"), TEXT("STAMINA\n(100%)"), 12, C2_Amber);
	Txt_RingStaminaPct->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(RingCenterVBox, Txt_RingStaminaPct, 1.f);

	Txt_RingCenterAlert = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RingCenterAlert"), TEXT(""), 9, C2_Crimson);
	Txt_RingCenterAlert->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(RingCenterVBox, Txt_RingCenterAlert, 0.f);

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

	// =========================================================================
	// 2. TOP-RIGHT: CONCEPT 2 SINGLE UNIFIED BRUSHED-STEEL TELEMETRY STRIP
	// =========================================================================
	UVerticalBox* TopRightStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TopRightStack"));
	if (UCanvasPanelSlot* TRSlot = Canvas->AddChildToCanvas(TopRightStack))
	{
		TRSlot->SetAnchors(FAnchors(1.f, 0.f, 1.f, 0.f));
		TRSlot->SetAlignment(FVector2D(1.f, 0.f));
		TRSlot->SetPosition(FVector2D(-22.f, 16.f));
		TRSlot->SetAutoSize(true);
	}

	UHorizontalBox* UnifiedTopRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UnifiedTopRow"));

	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 17, Col_WarmCream);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_DayNumber))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep1 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe1"), TEXT("  |  "), 17, Col_SoftSilver);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep1))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 17, Col_WarmCream);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_PhaseTimer))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep2 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe2"), TEXT("   |   "), 17, Col_SoftSilver);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep2))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT(""), 11, C2_Cyan);
	Txt_PhaseName->SetVisibility(ESlateVisibility::Collapsed);

	auto AddQuotaIconCell = [&](const FString& Tag, UTexture2D* IconTex, TObjectPtr<UTextBlock>& OutTxt, float RightPad)
	{
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("QuotaIcon_%s"), *Tag), IconTex, FVector2D(26.f, 26.f));
		if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Ic))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
		}
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("QuotaVal_%s"), *Tag), TEXT("0/0"), 16, Col_WarmCream);
		if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(OutTxt))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, RightPad, 0.f));
		}
	};
	AddQuotaIconCell(TEXT("Wood"),  Tex_IconWood,  Txt_QuotaWood,  18.f);
	AddQuotaIconCell(TEXT("Stone"), Tex_IconStone, Txt_QuotaStone, 18.f);
	AddQuotaIconCell(TEXT("Hay"),   Tex_IconHay,   Txt_QuotaHay,   18.f);
	AddQuotaIconCell(TEXT("Fish"),  Tex_IconFish,  Txt_QuotaFish,   4.f);

	UOverlay* UnifiedTopPill = WrapInRivetedPanel(TEXT("UnifiedTopPill"), UnifiedTopRow, FMargin(22.f, 11.f), Tex_C2_SteelPanel);
	FRocketYardUIBuilder::AddToVBox(TopRightStack, UnifiedTopPill, 4.f);

	Txt_SuspicionLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SuspicionLabel"), TEXT("SUPHE: %0"), 11, Col_FadedRed);
	Txt_SuspicionLabel->SetJustification(ETextJustify::Right);
	Txt_SuspicionLabel->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopRightStack, Txt_SuspicionLabel, 2.f);

	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), Col_FadedRed, 0.f);
	Bar_Suspicion->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopRightStack, Bar_Suspicion, 3.f);

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), Col_RocketTeal, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopRightStack, Bar_Oxygen, 2.f);

	// =========================================================================
	// 3. CENTER: CROSSHAIR DOT + CONCEPT C RADIAL PROGRESS + CONCEPT C HAZARD STAMP
	//    + CONCEPT A RIVETED [E] INTERACTION CARD
	// =========================================================================
	CrosshairDot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CrosshairDot"));
	CrosshairDot->SetBrushColor(FLinearColor(1.f, 1.f, 1.f, 0.90f));
	if (UCanvasPanelSlot* DotSlot = Canvas->AddChildToCanvas(CrosshairDot))
	{
		DotSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		DotSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		DotSlot->SetPosition(FVector2D(0.f, 0.f));
		DotSlot->SetSize(FVector2D(5.f, 5.f));
	}

	// 3A. Concept C Center Crosshair Radial Progress Ring (Shaft % / Ore hits)
	UVerticalBox* RadialRootBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("RadialProgressRoot"));
	RadialRootBox->SetVisibility(ESlateVisibility::Collapsed);
	RadialProgressRoot = RadialRootBox;
	if (UCanvasPanelSlot* RadSlot = Canvas->AddChildToCanvas(RadialRootBox))
	{
		RadSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		RadSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		RadSlot->SetPosition(FVector2D(0.f, 14.f));
		RadSlot->SetAutoSize(true);
		RadSlot->SetZOrder(15);
	}

	USizeBox* RadRingSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("RadRingSize"));
	RadRingSize->SetWidthOverride(112.f);
	RadRingSize->SetHeightOverride(112.f);
	if (UVerticalBoxSlot* S = RadialRootBox->AddChildToVerticalBox(RadRingSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
	}

	Img_RadialProgress = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_RadialProgress"));
	if (Mat_RadialProgress)
	{
		RadialProgressMID = UMaterialInstanceDynamic::Create(Mat_RadialProgress, this);
		if (RadialProgressMID)
		{
			RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), 0.f);
			FSlateBrush RadBrush;
			RadBrush.SetResourceObject(RadialProgressMID);
			RadBrush.ImageSize = FVector2D(112.f, 112.f);
			RadBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_RadialProgress->SetBrush(RadBrush);
		}
	}
	RadRingSize->AddChild(Img_RadialProgress);

	Txt_RadialProgressLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RadialProgressLabel"), TEXT("SAFT %0 / %95"), 12, Col_WarmCream);
	Txt_RadialProgressLabel->SetJustification(ETextJustify::Center);
	UOverlay* RadLabelPill = WrapInRivetedPanel(TEXT("RadLabelPill"), Txt_RadialProgressLabel, FMargin(12.f, 4.f), Tex_RivetedPanel);
	if (UVerticalBoxSlot* S = RadialRootBox->AddChildToVerticalBox(RadLabelPill))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetPadding(FMargin(0.f, -10.f, 0.f, 0.f));
	}

	// 3B. Concept C Hazard-Striped Warning Stamp below Crosshair
	Txt_HazardStamp = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HazardStamp"), TEXT("GIRILMEZ"), 14, Col_WarmCream);
	Txt_HazardStamp->SetJustification(ETextJustify::Center);
	UOverlay* HazardStamp = WrapInRivetedPanel(TEXT("HazardStamp"), Txt_HazardStamp, FMargin(24.f, 14.f), Tex_HazardStamp);
	HazardStamp->SetVisibility(ESlateVisibility::Collapsed);
	HazardStampRoot = HazardStamp;
	if (UCanvasPanelSlot* HazSlot = Canvas->AddChildToCanvas(HazardStamp))
	{
		HazSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		HazSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		HazSlot->SetPosition(FVector2D(0.f, 118.f));
		HazSlot->SetAutoSize(true);
		HazSlot->SetZOrder(25);
	}

	// 3C. Concept A Riveted [E] Interaction Card beside Crosshair
	UVerticalBox* InteractCardVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InteractCardVBox"));

	UHorizontalBox* InteractTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, InteractTitleRow, 2.f);

	// Mustard-Gold [E] Keycap Icon + Dark 'E'
	USizeBox* KeyEBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("KeyEBox"));
	KeyEBox->SetWidthOverride(28.f);
	KeyEBox->SetHeightOverride(28.f);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(KeyEBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 9.f, 0.f));
	}
	UOverlay* KeyEOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("KeyEOv"));
	KeyEBox->AddChild(KeyEOv);
	UImage* KeyEBg = MakeTexImage(WidgetTree, TEXT("Img_KeycapE"), Tex_KeycapE, FVector2D(28.f, 28.f));
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyEBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UTextBlock* KeyELetter = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_KeycapELetter"), TEXT("E"), 14, FLinearColor(0.08f, 0.07f, 0.06f, 1.f));
	KeyELetter->SetJustification(ETextJustify::Center);
	Txt_InteractKeyLabel = KeyELetter;
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyELetter))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 15, Col_WarmCream);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(Txt_InteractPrompt))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Material Cost Row for Shoring Frames (Wood + MetalSupport + Tallow)
	UHorizontalBox* MatRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractMatRow"));
	MatRow->SetVisibility(ESlateVisibility::Collapsed);
	InteractMatRow = MatRow;
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, MatRow, 4.f);

	auto AddMatCostBadge = [&](const FString& Tag, UTexture2D* IconTex, TObjectPtr<UTextBlock>& OutTxt, float RightPad)
	{
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("CardMatIc_%s"), *Tag), IconTex, FVector2D(18.f, 18.f));
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(Ic))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, 4.f, 0.f));
		}
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("CardMatVal_%s"), *Tag), TEXT("0/0"), 12, Col_WarmCream);
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(OutTxt))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, RightPad, 0.f));
		}
	};
	AddMatCostBadge(TEXT("Wood"),   Tex_IconWood,         Txt_InteractWood,   10.f);
	AddMatCostBadge(TEXT("Metal"),  Tex_IconMetalSupport, Txt_InteractMetal,  10.f);
	AddMatCostBadge(TEXT("Tallow"), Tex_IconTallow,       Txt_InteractTallow,  0.f);

	Bar_InteractProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_InteractProgress"), Col_RocketTeal, 0.f);
	Bar_InteractProgress->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Bar_InteractProgress, 3.f);

	UOverlay* InteractCard = WrapInRivetedPanel(TEXT("InteractCard"), InteractCardVBox, FMargin(13.f, 10.f), Tex_RivetedPanel);
	InteractCard->SetVisibility(ESlateVisibility::Collapsed);
	InteractCardRoot = InteractCard;
	if (UCanvasPanelSlot* CardSlot = Canvas->AddChildToCanvas(InteractCard))
	{
		CardSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		CardSlot->SetAlignment(FVector2D(0.f, 0.5f));
		CardSlot->SetPosition(FVector2D(28.f, 0.f));
		CardSlot->SetAutoSize(true);
		CardSlot->SetZOrder(20);
	}

	// 3D. Concept C Modern Speedometer Fishing Tension Dial (below Crosshair during Reeling)
	UVerticalBox* FishVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("FishingGaugeVBox"));
	Txt_FishingGaugeHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishingGaugeHeader"), TEXT("ORTA HIZDA TUT  •  [SOL TIK]"), 13, Col_WarmCream);
	Txt_FishingGaugeHeader->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Txt_FishingGaugeHeader, 4.f);

	USizeBox* DialBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("FishDialBox"));
	DialBox->SetWidthOverride(300.f);
	DialBox->SetHeightOverride(169.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, DialBox, 4.f);

	UOverlay* DialOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("FishDialOv"));
	DialBox->AddChild(DialOv);

	Img_FishDialArc = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_FishDialArc"));
	if (Mat_FishTensionDial)
	{
		FishDialMID = UMaterialInstanceDynamic::Create(Mat_FishTensionDial, this);
		if (FishDialMID)
		{
			FishDialMID->SetScalarParameterValue(TEXT("NeedleVal"), 0.5f);
			FishDialMID->SetScalarParameterValue(TEXT("DangerPct"), 0.f);
			FSlateBrush DialBrush;
			DialBrush.SetResourceObject(FishDialMID);
			DialBrush.ImageSize = FVector2D(300.f, 169.f);
			DialBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_FishDialArc->SetBrush(DialBrush);
		}
	}
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialArc))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	Img_FishDialFrame = MakeTexImage(WidgetTree, TEXT("Img_FishDialFrame"), Tex_UI_FishDialFrame, FVector2D(300.f, 169.f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialFrame))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	Img_FishCatchBadge = MakeTexImage(WidgetTree, TEXT("Img_FishCatchBadge"), Tex_IconFish, FVector2D(34.f, 34.f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishCatchBadge))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 52.f));
	}

	Img_FishDialNeedle = MakeTexImage(WidgetTree, TEXT("Img_FishDialNeedle"), Tex_UI_FishDialNeedle, FVector2D(36.f, 144.f));
	Img_FishDialNeedle->SetRenderTransformPivot(FVector2D(0.5f, 0.8515f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialNeedle))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 4.5f));
	}

	Txt_FishZoneBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishZoneBadge"), TEXT("DENGE"), 11, Col_MustardGold);
	Txt_FishZoneBadge->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Txt_FishZoneBadge))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 2.f));
	}

	Bar_FishingProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingProgress"), Col_RocketTeal, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingProgress, 3.f);

	Bar_FishingDanger = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingDanger"), Col_FadedRed, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingDanger, 0.f);

	UOverlay* FishGaugePanel = WrapInRivetedPanel(TEXT("FishingGauge"), FishVBox, FMargin(14.f, 10.f), Tex_RivetedPanel);
	FishGaugePanel->SetVisibility(ESlateVisibility::Collapsed);
	FishingGaugeRoot = FishGaugePanel;
	if (UCanvasPanelSlot* FishSlot = Canvas->AddChildToCanvas(FishGaugePanel))
	{
		FishSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		FishSlot->SetAlignment(FVector2D(0.5f, 0.f));
		FishSlot->SetPosition(FVector2D(0.f, 54.f));
		FishSlot->SetAutoSize(true);
		FishSlot->SetZOrder(22);
	}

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

	UVerticalBox* InvMainVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvMainVBox"));
	UOverlay* InvPaintedCard = WrapInRivetedPanel(TEXT("InvPaintedCard"), InvMainVBox, FMargin(20.f, 16.f), Tex_C2_SteelPanel);
	InvCardRoot = InvPaintedCard;
	if (UOverlaySlot* RimSlot = InvCenterAlign->AddChildToOverlay(InvPaintedCard))
	{
		RimSlot->SetHorizontalAlignment(HAlign_Center);
		RimSlot->SetVerticalAlignment(VAlign_Center);
	}

	// Top Header Row:  ----  [TAB]  ENVANTER  ----
	UHorizontalBox* InvTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvTitleRow, 8.f);

	auto AddCyanLine = [&](const TCHAR* Name)
	{
		UBorder* Line = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Line->SetBrushColor(C2_Cyan);
		Line->SetPadding(FMargin(0.f, 0.75f));
		if (UHorizontalBoxSlot* S = InvTitleRow->AddChildToHorizontalBox(Line))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(8.f, 0.f));
		}
	};
	AddCyanLine(TEXT("InvHdrLineL"));

	UBorder* InvTabBadge = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("InvTabBadge"));
	InvTabBadge->SetBrush(MakeC2TileBrush(C2_TabKeyFill, C2_TabKeyRim, 4.f, 1.2f));
	InvTabBadge->SetPadding(FMargin(8.f, 2.f));
	if (UHorizontalBoxSlot* S = InvTitleRow->AddChildToHorizontalBox(InvTabBadge))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
	}
	InvTabBadge->AddChild(FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("InvTabBadgeTxt"), TEXT("TAB"), 11, Col_WarmCream));

	UTextBlock* InvTitleTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("InvTitleTxt"), TEXT("ENVANTER"), 18, Col_WarmCream);
	if (UHorizontalBoxSlot* TitleSlot = InvTitleRow->AddChildToHorizontalBox(InvTitleTxt))
	{
		TitleSlot->SetVerticalAlignment(VAlign_Center);
	}

	AddCyanLine(TEXT("InvHdrLineR"));

	// Two-Column Body: Left = SEPET / LEGAL (4x3), Right = GIZLI ZULA (3x3)
	UHorizontalBox* InvColumns = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvColumns"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvColumns, 10.f);

	// --- LEFT COLUMN: LEGAL BASKET (inside C2 SubFrame) ---
	UVerticalBox* LegalCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LegalCol"));
	UOverlay* LegalSubPanel = WrapInRivetedPanel(TEXT("LegalSub"), LegalCol, FMargin(12.f, 10.f), Tex_C2_SubFrame);
	if (UHorizontalBoxSlot* LColSlot = InvColumns->AddChildToHorizontalBox(LegalSubPanel))
	{
		LColSlot->SetPadding(FMargin(0.f, 0.f, 14.f, 0.f));
		LColSlot->SetVerticalAlignment(VAlign_Top);
	}

	UOverlay* LegalHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("LegalHdrOv"));
	FRocketYardUIBuilder::AddToVBox(LegalCol, LegalHdrOv, 8.f);
	UImage* LegalHdrBg = MakeTexImage(WidgetTree, TEXT("LegalHdrBg"), Tex_C2_TealHeader, FVector2D(360.f, 34.f));
	if (UOverlaySlot* S = LegalHdrOv->AddChildToOverlay(LegalHdrBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Txt_LegalHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LegalHeaderCount"), TEXT("SEPET / LEGAL  (0)"), 14, Col_WarmCream);
	Txt_LegalHeaderCount->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = LegalHdrOv->AddChildToOverlay(Txt_LegalHeaderCount))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 6.f));
	}

	UUniformGridPanel* LegalGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("LegalGrid"));
	LegalGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(LegalCol, LegalGrid, 2.f);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxLegalSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("LegalCellSize_%d"), i));
		CellSize->SetWidthOverride(84.f);
		CellSize->SetHeightOverride(84.f);
		LegalGrid->AddChildToUniformGrid(CellSize, i / 4, i % 4);

		UBorder* CellTile = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("LegalCellTile_%d"), i));
		CellTile->SetBrush(MakeC2TileBrush(C2_SlotFill, C2_SlotRim, 4.f, 1.f));
		CellTile->SetPadding(FMargin(0.f));
		CellSize->AddChild(CellTile);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("LegalCellOv_%d"), i));
		CellTile->AddChild(CellOverlay);

		UImage* CellIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("LegalCellIcon_%d"), i));
		CellIcon->SetVisibility(ESlateVisibility::Collapsed);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellIcon))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(10.f, 10.f, 10.f, 14.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellName_%d"), i), TEXT(""), 8, Col_SoftSilver);
		CellName->SetJustification(ETextJustify::Left);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellName))
		{
			S->SetHorizontalAlignment(HAlign_Left);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(5.f, 3.f, 4.f, 0.f));
		}

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("LegalCellQty_%d"), i), TEXT(""), 13, Col_WarmCream);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 6.f, 3.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		LegalSlots.Add(SlotW);
	}

	// --- RIGHT COLUMN: SECRET STASH / CONTRABAND (inside C2 SubFrame) ---
	UVerticalBox* ContrabandCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ContrabandCol"));
	UOverlay* SecretSubPanel = WrapInRivetedPanel(TEXT("SecretSub"), ContrabandCol, FMargin(12.f, 10.f), Tex_C2_SubFrame);
	if (UHorizontalBoxSlot* RColSlot = InvColumns->AddChildToHorizontalBox(SecretSubPanel))
	{
		RColSlot->SetVerticalAlignment(VAlign_Top);
	}

	UOverlay* SecretHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("SecretHdrOv"));
	FRocketYardUIBuilder::AddToVBox(ContrabandCol, SecretHdrOv, 8.f);
	UImage* SecretHdrBg = MakeTexImage(WidgetTree, TEXT("SecretHdrBg"), Tex_C2_CrimsonHeader, FVector2D(272.f, 34.f));
	if (UOverlaySlot* S = SecretHdrOv->AddChildToOverlay(SecretHdrBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	Txt_ContrabandHeaderCount = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ContrabandHeaderCount"), TEXT("!  GIZLI ZULA  (0)"), 14, Col_WarmCream);
	Txt_ContrabandHeaderCount->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = SecretHdrOv->AddChildToOverlay(Txt_ContrabandHeaderCount))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 6.f));
	}

	UUniformGridPanel* ContrabandGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("ContrabandGrid"));
	ContrabandGrid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(ContrabandCol, ContrabandGrid, 2.f);

	for (int32 i = 0; i < UCOMP_PrisonerStash::MaxContrabandSlots; ++i)
	{
		USizeBox* CellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SecretCellSize_%d"), i));
		CellSize->SetWidthOverride(84.f);
		CellSize->SetHeightOverride(84.f);
		ContrabandGrid->AddChildToUniformGrid(CellSize, i / 3, i % 3);

		UBorder* CellTile = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("SecretCellTile_%d"), i));
		CellTile->SetBrush(MakeC2TileBrush(C2_SecretSlotFill, C2_SecretSlotRim, 4.f, 1.f));
		CellTile->SetPadding(FMargin(0.f));
		CellSize->AddChild(CellTile);

		UOverlay* CellOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("SecretCellOv_%d"), i));
		CellTile->AddChild(CellOverlay);

		UImage* CellIcon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), *FString::Printf(TEXT("SecretCellIcon_%d"), i));
		CellIcon->SetVisibility(ESlateVisibility::Collapsed);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellIcon))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(10.f, 10.f, 10.f, 14.f));
		}

		UTextBlock* CellName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellName_%d"), i), TEXT(""), 8, Col_SoftSilver);
		CellName->SetJustification(ETextJustify::Left);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellName))
		{
			S->SetHorizontalAlignment(HAlign_Left);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(5.f, 3.f, 4.f, 0.f));
		}

		UTextBlock* CellQty = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("SecretCellQty_%d"), i), TEXT(""), 13, Col_WarmCream);
		if (UOverlaySlot* S = CellOverlay->AddChildToOverlay(CellQty))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 6.f, 3.f));
		}

		FInventorySlotWidgets SlotW;
		SlotW.RootWidget = CellSize;
		SlotW.IconImage = CellIcon;
		SlotW.NameText = CellName;
		SlotW.QtyText = CellQty;
		ContrabandSlots.Add(SlotW);
	}

	// Subtle Controls Hint Strip
	UTextBlock* InvHintTxt = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("InvHintTxt"),
		TEXT("Surukle: Tasi  •  Disari Birak: Firlat  •  Ctrl+Sol Tik: Bol  •  Baliga Sol Tik: Icini Cikar / Kacak Gizle"),
		10, Col_SoftSilver);
	InvHintTxt->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, InvHintTxt, 4.f);

	// --- BOTTOM FOOTER BAR: SHARED VAULT | PERSONAL CASH (matching Concept 2!) ---
	UBorder* FooterDivider = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("FooterDivider"));
	FooterDivider->SetBrushColor(FLinearColor(0.28f, 0.34f, 0.40f, 0.85f));
	FooterDivider->SetPadding(FMargin(0.f, 0.75f));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, FooterDivider, 6.f);

	UHorizontalBox* FooterRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InvFooterRow"));
	FRocketYardUIBuilder::AddToVBox(InvMainVBox, FooterRow, 2.f);

	UVerticalBox* FooterLeft = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InvFooterLeft"));
	if (UHorizontalBoxSlot* FLSlot = FooterRow->AddChildToHorizontalBox(FooterLeft))
	{
		FLSlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		FLSlot->SetVerticalAlignment(VAlign_Center);
	}

	Txt_SharedVault = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SharedVault"), TEXT("ORTAK KASA: $0"), 15, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Txt_SharedVault, 1.f);

	Txt_ActiveNightBoat = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ActiveNightBoat"), TEXT("Gece Teknesi: Bekleniyor"), 10, Col_SoftSilver);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Txt_ActiveNightBoat, 1.f);

	Bar_RocketProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_RocketProgress"), C2_Cyan, 0.f);
	FRocketYardUIBuilder::AddToVBox(FooterLeft, Bar_RocketProgress, 2.f);

	UBorder* CoinBadge = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CoinBadge"));
	CoinBadge->SetBrush(MakeC2TileBrush(FLinearColor(0.11f, 0.14f, 0.17f, 0.90f), C2_SlotRim, 4.f, 1.f));
	CoinBadge->SetPadding(FMargin(14.f, 6.f));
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

	// =========================================================================
	// 8. MODERN 2-COLUMN ROCKET YARD PAUSE & SETTINGS CONTROL PANEL [ESC / P]
	// =========================================================================
	UBorder* PauseBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PauseBackdrop"));
	PauseBackdrop->SetBrushColor(FLinearColor(0.01f, 0.015f, 0.02f, 0.78f));
	PauseBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	PauseOverlayRoot = PauseBackdrop;
	if (UCanvasPanelSlot* PSlot = Canvas->AddChildToCanvas(PauseBackdrop))
	{
		PSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		PSlot->SetOffsets(FMargin(0.f));
		PSlot->SetZOrder(45);
	}

	UBackgroundBlur* PauseBlur = WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass(), TEXT("PauseBlur"));
	PauseBlur->SetBlurStrength(8.5f);
	PauseBackdrop->AddChild(PauseBlur);

	UOverlay* PauseCenterOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseCenterOv"));
	PauseBlur->AddChild(PauseCenterOv);

	USizeBox* PauseShellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PauseShellSize"));
	PauseShellSize->SetWidthOverride(760.f);
	PauseShellSize->SetHeightOverride(520.f);
	if (UOverlaySlot* S = PauseCenterOv->AddChildToOverlay(PauseShellSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* PauseCardOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseCardOv"));
	PauseShellSize->AddChild(PauseCardOv);

	UImage* PauseBgImg = MakeTexImage(WidgetTree, TEXT("Img_PauseCardBg"), Tex_UI_PauseCardBg, FVector2D(760.f, 520.f));
	if (UOverlaySlot* S = PauseCardOv->AddChildToOverlay(PauseBgImg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UVerticalBox* PauseMasterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseMasterVBox"));
	if (UOverlaySlot* S = PauseCardOv->AddChildToOverlay(PauseMasterVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(22.f, 16.f, 22.f, 18.f));
	}

	// --- TOP HEADER BAR (aligns over top 64px steel header band) ---
	UHorizontalBox* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PauseHeaderRow"));
	if (UVerticalBoxSlot* HS = PauseMasterVBox->AddChildToVerticalBox(HeaderRow))
	{
		HS->SetPadding(FMargin(14.f, 0.f, 14.f, 22.f));
	}

	UTextBlock* BrandTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PauseTitle"), TEXT("ROCKET YARD"), 22, Col_MustardGold);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(BrandTitle))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 12.f, 0.f));
	}

	UTextBlock* BrandSub = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PauseSub"), TEXT("// KACIS PROTOKOLU"), 12, Col_RocketTeal);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(BrandSub))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	UBorder* PhaseBadgeBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PausePhaseBadgeBox"));
	PhaseBadgeBox->SetBrushColor(FLinearColor(0.08f, 0.12f, 0.15f, 0.95f));
	PhaseBadgeBox->SetPadding(FMargin(12.f, 5.f));
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(PhaseBadgeBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PausePhaseBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PausePhaseBadge"), TEXT("GUN 1  •  GUNDUZ"), 12, Col_WarmCream);
	PhaseBadgeBox->AddChild(Txt_PausePhaseBadge);

	// --- 2-COLUMN BODY: LEFT NAV RAIL + RIGHT DYNAMIC PANE ---
	UHorizontalBox* BodyRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PauseBodyRow"));
	if (UVerticalBoxSlot* BS = PauseMasterVBox->AddChildToVerticalBox(BodyRow))
	{
		BS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// LEFT NAV RAIL (216px)
	USizeBox* NavRailSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PauseNavRailSize"));
	NavRailSize->SetWidthOverride(212.f);
	if (UHorizontalBoxSlot* S = BodyRow->AddChildToHorizontalBox(NavRailSize))
	{
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(0.f, 4.f, 22.f, 4.f));
	}

	UVerticalBox* NavVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseNavVBox"));
	NavRailSize->AddChild(NavVBox);

	UButton* BtnResume = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseResume"), TEXT(">  DEVAM ET"), Col_RocketTeal);
	BtnResume->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseResumeClicked);
	FRocketYardUIBuilder::AddToVBox(NavVBox, BtnResume, 6.f);

	UButton* BtnDossier = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseDossier"), TEXT("*  DURUM & TUSLAR"), Col_SteelRim);
	BtnDossier->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseShowDossierClicked);
	FRocketYardUIBuilder::AddToVBox(NavVBox, BtnDossier, 6.f);

	UButton* BtnSettings = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseSettings"), TEXT("#  AYARLAR"), Col_ScrapOrange);
	BtnSettings->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenSettingsClicked);
	FRocketYardUIBuilder::AddToVBox(NavVBox, BtnSettings, 6.f);

	UButton* BtnLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseLobby"), TEXT("+  CO-OP LOBI"), Col_SteelRim);
	BtnLobby->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenLobbyClicked);
	FRocketYardUIBuilder::AddToVBox(NavVBox, BtnLobby, 6.f);

	USpacer* NavSpacer = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("PauseNavSpacer"));
	if (UVerticalBoxSlot* SS = NavVBox->AddChildToVerticalBox(NavSpacer))
	{
		SS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UButton* BtnQuit = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseQuit"), TEXT("X  OYUNDAN CIK"), Col_FadedRed);
	BtnQuit->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseQuitClicked);
	FRocketYardUIBuilder::AddToVBox(NavVBox, BtnQuit, 2.f);

	// RIGHT CONTENT PANE
	UOverlay* RightPaneOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseRightPaneOv"));
	if (UHorizontalBoxSlot* S = BodyRow->AddChildToHorizontalBox(RightPaneOv))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(6.f, 4.f, 4.f, 4.f));
	}

	// --- RIGHT PANE A: PRISONER DOSSIER & CONTROLS (DEFAULT) ---
	UVerticalBox* DossierVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseDossierVBox"));
	PauseMainVBox = DossierVBox;
	if (UOverlaySlot* S = RightPaneOv->AddChildToOverlay(DossierVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* DossierHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DossierHdr"), TEXT("MAHKUM DOSYASI & CANLI DURUM"), 14, Col_MustardGold);
	FRocketYardUIBuilder::AddToVBox(DossierVBox, DossierHdr, 3.f);

	UImage* Div1 = MakeTexImage(WidgetTree, TEXT("Img_PauseDiv1"), Tex_UI_PauseDivider, FVector2D(460.f, 10.f));
	FRocketYardUIBuilder::AddToVBox(DossierVBox, Div1, 6.f);

	UHorizontalBox* StatCardsRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PauseStatCardsRow"));
	FRocketYardUIBuilder::AddToVBox(DossierVBox, StatCardsRow, 10.f);

	auto AddStatMiniCard = [&](const TCHAR* Name, const TCHAR* Title, const FLinearColor& ValCol, TObjectPtr<UTextBlock>& OutVal)
	{
		UBorder* Card = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Card->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.92f));
		Card->SetPadding(FMargin(10.f, 8.f));
		if (UHorizontalBoxSlot* S = StatCardsRow->AddChildToHorizontalBox(Card))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
		}
		UVerticalBox* CV = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("%s_V"), Name));
		Card->AddChild(CV);
		UTextBlock* T = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_T"), Name), Title, 10, Col_SoftSilver);
		T->SetJustification(ETextJustify::Center);
		FRocketYardUIBuilder::AddToVBox(CV, T, 2.f);
		OutVal = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), Name), TEXT("-"), 16, ValCol);
		OutVal->SetJustification(ETextJustify::Center);
		FRocketYardUIBuilder::AddToVBox(CV, OutVal, 0.f);
	};
	AddStatMiniCard(TEXT("StatCardVault"), TEXT("ORTAK KASA"), Col_CashGreen, Txt_PauseStatVault);
	AddStatMiniCard(TEXT("StatCardSusp"), TEXT("SUPHE SEVIYESI"), Col_FadedRed, Txt_PauseStatSuspicion);
	AddStatMiniCard(TEXT("StatCardStash"), TEXT("CANTA / ZULA"), Col_RocketTeal, Txt_PauseStatStash);

	UTextBlock* KeysHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_KeysHdr"), TEXT("HIZLI KONTROL REHBERI"), 14, Col_MustardGold);
	FRocketYardUIBuilder::AddToVBox(DossierVBox, KeysHdr, 3.f);

	UImage* Div2 = MakeTexImage(WidgetTree, TEXT("Img_PauseDiv2"), Tex_UI_PauseDivider, FVector2D(460.f, 10.f));
	FRocketYardUIBuilder::AddToVBox(DossierVBox, Div2, 6.f);

	UUniformGridPanel* KeyGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("PauseKeyGrid"));
	KeyGrid->SetSlotPadding(FMargin(4.f, 3.f));
	FRocketYardUIBuilder::AddToVBox(DossierVBox, KeyGrid, 4.f);

	const TPair<const TCHAR*, const TCHAR*> KeyList[8] = {
		{ TEXT("[1 - 4]"),  TEXT("Alet Secimi") },
		{ TEXT("[R]"),      TEXT("Balta / Kazma Cevir") },
		{ TEXT("[TAB]"),    TEXT("Canta & Balik Isle") },
		{ TEXT("[E]"),      TEXT("Etkilesim / Teslim") },
		{ TEXT("[SOL TIK]"),TEXT("Vur / Olta Cek") },
		{ TEXT("[SHIFT]"),  TEXT("Hizli Kosu") },
		{ TEXT("[F]"),      TEXT("El Feneri") },
		{ TEXT("[ESC / P]"),TEXT("Duraklatma Menusu") },
	};
	for (int32 i = 0; i < 8; ++i)
	{
		UBorder* KB = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("KeyPill_%d"), i));
		KB->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.86f));
		KB->SetPadding(FMargin(8.f, 5.f));
		KeyGrid->AddChildToUniformGrid(KB, i / 2, i % 2);

		UHorizontalBox* KRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("KeyRow_%d"), i));
		KB->AddChild(KRow);

		UTextBlock* KT = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("KeyK_%d"), i), KeyList[i].Key, 11, Col_MustardGold);
		if (UHorizontalBoxSlot* S = KRow->AddChildToHorizontalBox(KT))
		{
			S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
			S->SetVerticalAlignment(VAlign_Center);
		}
		UTextBlock* DT = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("KeyD_%d"), i), KeyList[i].Value, 11, Col_WarmCream);
		if (UHorizontalBoxSlot* S = KRow->AddChildToHorizontalBox(DT))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
	}

	// --- RIGHT PANE B: GRAPHICS / AUDIO / MOUSE SETTINGS ---
	UVerticalBox* SetVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseSettingsVBox"));
	SetVBox->SetVisibility(ESlateVisibility::Collapsed);
	PauseSettingsVBox = SetVBox;
	if (UOverlaySlot* S = RightPaneOv->AddChildToOverlay(SetVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* SetTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetTitle"), TEXT("SISTEM & GRAFIK AYARLARI"), 14, Col_MustardGold);
	FRocketYardUIBuilder::AddToVBox(SetVBox, SetTitle, 3.f);

	UImage* Div3 = MakeTexImage(WidgetTree, TEXT("Img_PauseDiv3"), Tex_UI_PauseDivider, FVector2D(460.f, 10.f));
	FRocketYardUIBuilder::AddToVBox(SetVBox, Div3, 6.f);

	auto AddSettingCycleRow = [&](const TCHAR* RowName, const TCHAR* Label, TObjectPtr<UTextBlock>& OutValText, const TCHAR* BtnName) -> UButton*
	{
		UBorder* RowBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("%s_Bg"), RowName));
		RowBg->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.88f));
		RowBg->SetPadding(FMargin(10.f, 5.f));
		FRocketYardUIBuilder::AddToVBox(SetVBox, RowBg, 4.f);

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
		RowBg->AddChild(Row);

		UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), RowName), Label, 12, Col_WarmCream);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Lbl))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
		}

		OutValText = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), RowName), TEXT("-"), 12, Col_MustardGold);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(OutValText))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(8.f, 0.f, 10.f, 0.f));
		}

		UButton* CycleBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, TEXT("< >"), Col_SteelRim);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(CycleBtn))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
		return CycleBtn;
	};

	AddSettingCycleRow(TEXT("Row_Quality"), TEXT("Grafik Kalitesi"), Txt_SettingsQuality, TEXT("Btn_SetQuality"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleQualityClicked);
	AddSettingCycleRow(TEXT("Row_WinMode"), TEXT("Ekran Modu"), Txt_SettingsWindowMode, TEXT("Btn_SetWinMode"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleWindowModeClicked);
	AddSettingCycleRow(TEXT("Row_Res"), TEXT("Cozunurluk"), Txt_SettingsResolution, TEXT("Btn_SetRes"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleResolutionClicked);
	AddSettingCycleRow(TEXT("Row_VSync"), TEXT("VSync"), Txt_SettingsVSync, TEXT("Btn_SetVSync"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsToggleVSyncClicked);

	Txt_SettingsSensitivity = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetSens"), TEXT("Fare Hassasiyeti: 1.00x"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsSensitivity, 3.f);

	Slider_SettingsSensitivity = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetSens"));
	Slider_SettingsSensitivity->SetMinValue(0.2f);
	Slider_SettingsSensitivity->SetMaxValue(2.5f);
	Slider_SettingsSensitivity->SetStepSize(0.05f);
	Slider_SettingsSensitivity->SetValue(1.0f);
	Slider_SettingsSensitivity->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsSensitivityChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsSensitivity, 6.f);

	Txt_SettingsVolume = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetVol"), TEXT("Ana Ses Seviyesi: %100"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsVolume, 3.f);

	Slider_SettingsVolume = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetVol"));
	Slider_SettingsVolume->SetMinValue(0.0f);
	Slider_SettingsVolume->SetMaxValue(1.0f);
	Slider_SettingsVolume->SetStepSize(0.05f);
	Slider_SettingsVolume->SetValue(1.0f);
	Slider_SettingsVolume->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsVolumeChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsVolume, 8.f);

	UButton* BtnApply = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SetApply"), TEXT("UYGULA & KAYDET"), Col_CashGreen);
	BtnApply->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsApplyClicked);
	FRocketYardUIBuilder::AddToVBox(SetVBox, BtnApply, 2.f);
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
	if (bIsInventoryOpen && bIsDraggingItem && !bDragIsClickHoldMode && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton)
	{
		CompleteDragAtScreenPos(InMouseEvent.GetScreenSpacePosition());
		return FReply::Handled().ReleaseMouseCapture();
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

FReply UWBP_MainHUDBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = InKeyEvent.GetKey();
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

void UWBP_MainHUDBase::TogglePauseOverlay()
{
	SetPauseOpen(!bIsPauseOpen);
}

void UWBP_MainHUDBase::SetPauseOpen(bool bOpen)
{
	if (bOpen && bIsInventoryOpen)
	{
		SetInventoryOpen(false);
	}

	bIsPauseOpen = bOpen;
	bShowingSettingsPanel = false;

	if (PauseMainVBox)     PauseMainVBox->SetVisibility(ESlateVisibility::Visible);
	if (PauseSettingsVBox) PauseSettingsVBox->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseOverlayRoot)  PauseOverlayRoot->SetVisibility(bIsPauseOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	if (CrosshairDot)      CrosshairDot->SetVisibility((bIsPauseOpen || bIsInventoryOpen) ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);

	if (bIsPauseOpen)
	{
		// Populate live Prisoner Dossier snapshot when opening pause panel
		if (AGS_IslandState* GS = CachedIslandState.Get())
		{
			if (Txt_PausePhaseBadge)
			{
				const TCHAR* PhaseStr = (GS->CurrentPhase == EDayPhase::Day)
					? TEXT("GUNDUZ")
					: (GS->CurrentPhase == EDayPhase::EveningBridgeCheck ? TEXT("AKSAM GECISI") : TEXT("GECE"));
				Txt_PausePhaseBadge->SetText(FText::FromString(FString::Printf(TEXT("GUN %d  •  %s"), GS->CurrentDay, PhaseStr)));
			}
			if (Txt_PauseStatVault)
			{
				Txt_PauseStatVault->SetText(FText::FromString(FString::Printf(TEXT("$%d"), GS->SharedVaultCoins)));
			}
		}
		if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
		{
			if (Txt_PauseStatSuspicion)
			{
				Txt_PauseStatSuspicion->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(Stash->SuspicionLevel))));
			}
			if (Txt_PauseStatStash)
			{
				int32 LegalCnt = 0, SecretCnt = 0;
				for (const FInventoryItemData& It : Stash->LegalBasket) LegalCnt += FMath::Max(1, It.Quantity);
				for (const FInventoryItemData& It : Stash->SecretStash) SecretCnt += FMath::Max(1, It.Quantity);
				Txt_PauseStatStash->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), LegalCnt, SecretCnt)));
			}
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (bIsPauseOpen)
		{
			FInputModeGameAndUI Mode;
			Mode.SetWidgetToFocus(TakeWidget());
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			PC->SetInputMode(Mode);
			PC->SetShowMouseCursor(true);
		}
		else if (!bIsInventoryOpen)
		{
			PC->SetInputMode(FInputModeGameOnly());
			PC->SetShowMouseCursor(false);
		}
	}
}

void UWBP_MainHUDBase::HandlePauseResumeClicked()
{
	SetPauseOpen(false);
}

void UWBP_MainHUDBase::HandlePauseShowDossierClicked()
{
	HandleSettingsBackClicked();
}

void UWBP_MainHUDBase::HandlePauseOpenSettingsClicked()
{
	bShowingSettingsPanel = true;

	if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		PendingQualityLevel = FMath::Clamp(Settings->GetOverallScalabilityLevel(), 0, 3);
		const EWindowMode::Type WM = Settings->GetFullscreenMode();
		PendingWindowModeIdx = (WM == EWindowMode::Fullscreen) ? 0 : (WM == EWindowMode::Windowed ? 2 : 1);
		const FIntPoint Res = Settings->GetScreenResolution();
		if (Res.X <= 1366) PendingResolutionIdx = 0;
		else if (Res.X <= 1680) PendingResolutionIdx = 1;
		else if (Res.X <= 2048) PendingResolutionIdx = 2;
		else PendingResolutionIdx = 3;
		bPendingVSync = Settings->IsVSyncEnabled();
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			PendingSensitivity = Prisoner->GetMouseSensitivity();
		}
	}
	if (GConfig)
	{
		float SavedVol = 1.0f;
		if (GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), SavedVol, GGameUserSettingsIni))
		{
			PendingMasterVolume = FMath::Clamp(SavedVol, 0.f, 1.f);
		}
	}

	if (Slider_SettingsSensitivity) Slider_SettingsSensitivity->SetValue(PendingSensitivity);
	if (Slider_SettingsVolume)      Slider_SettingsVolume->SetValue(PendingMasterVolume);
	RefreshSettingsMenuLabels();

	if (PauseMainVBox)     PauseMainVBox->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseSettingsVBox) PauseSettingsVBox->SetVisibility(ESlateVisibility::Visible);
}

void UWBP_MainHUDBase::HandlePauseOpenLobbyClicked()
{
	SetPauseOpen(false);
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer()))
	{
		PC->OpenMainMenu();
	}
}

void UWBP_MainHUDBase::HandlePauseQuitClicked()
{
	UKismetSystemLibrary::QuitGame(this, GetOwningPlayer(), EQuitPreference::Quit, false);
}

void UWBP_MainHUDBase::RefreshSettingsMenuLabels()
{
	static const TCHAR* QualNames[4] = { TEXT("DUSUK"), TEXT("ORTA"), TEXT("YUKSEK"), TEXT("EPIK") };
	static const TCHAR* WinNames[3]  = { TEXT("TAM EKRAN"), TEXT("CERCEVESIZ"), TEXT("PENCERELI") };
	static const TCHAR* ResNames[4]  = { TEXT("1280x720"), TEXT("1600x900"), TEXT("1920x1080"), TEXT("2560x1440") };

	if (Txt_SettingsQuality)     Txt_SettingsQuality->SetText(FText::FromString(QualNames[FMath::Clamp(PendingQualityLevel, 0, 3)]));
	if (Txt_SettingsWindowMode)  Txt_SettingsWindowMode->SetText(FText::FromString(WinNames[FMath::Clamp(PendingWindowModeIdx, 0, 2)]));
	if (Txt_SettingsResolution)  Txt_SettingsResolution->SetText(FText::FromString(ResNames[FMath::Clamp(PendingResolutionIdx, 0, 3)]));
	if (Txt_SettingsVSync)       Txt_SettingsVSync->SetText(FText::FromString(bPendingVSync ? TEXT("ACIK") : TEXT("KAPALI")));
	if (Txt_SettingsSensitivity) Txt_SettingsSensitivity->SetText(FText::FromString(FString::Printf(TEXT("Fare Hassasiyeti: %.2fx"), PendingSensitivity)));
	if (Txt_SettingsVolume)      Txt_SettingsVolume->SetText(FText::FromString(FString::Printf(TEXT("Ana Ses Seviyesi: %%%d"), FMath::RoundToInt(PendingMasterVolume * 100.f))));
}

void UWBP_MainHUDBase::HandleSettingsCycleQualityClicked()
{
	PendingQualityLevel = (PendingQualityLevel + 1) % 4;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsCycleWindowModeClicked()
{
	PendingWindowModeIdx = (PendingWindowModeIdx + 1) % 3;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsCycleResolutionClicked()
{
	PendingResolutionIdx = (PendingResolutionIdx + 1) % 4;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsToggleVSyncClicked()
{
	bPendingVSync = !bPendingVSync;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsSensitivityChanged(float NewValue)
{
	PendingSensitivity = FMath::Clamp(NewValue, 0.2f, 2.5f);
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			Prisoner->SetMouseSensitivity(PendingSensitivity);
		}
	}
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsVolumeChanged(float NewValue)
{
	PendingMasterVolume = FMath::Clamp(NewValue, 0.f, 1.f);
	if (UWorld* World = GetWorld())
	{
		if (FAudioDeviceHandle AudioDev = World->GetAudioDevice())
		{
			AudioDev->SetTransientPrimaryVolume(PendingMasterVolume);
		}
	}
	if (GConfig)
	{
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), PendingMasterVolume, GGameUserSettingsIni);
	}
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsApplyClicked()
{
	static const FIntPoint ResList[4] = { FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080), FIntPoint(2560, 1440) };
	static const EWindowMode::Type ModeList[3] = { EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed };

	if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		Settings->SetOverallScalabilityLevel(FMath::Clamp(PendingQualityLevel, 0, 3));
		Settings->SetFullscreenMode(ModeList[FMath::Clamp(PendingWindowModeIdx, 0, 2)]);
		Settings->SetScreenResolution(ResList[FMath::Clamp(PendingResolutionIdx, 0, 3)]);
		Settings->SetVSyncEnabled(bPendingVSync);
		Settings->ApplySettings(false);
		Settings->SaveSettings();
	}
	if (GConfig)
	{
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MouseSensitivity"), PendingSensitivity, GGameUserSettingsIni);
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), PendingMasterVolume, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	ShowStatusToast(FText::FromString(TEXT("Ayarlar uygulandi ve kaydedildi!")), 2.5f);
	HandleSettingsBackClicked();
}

void UWBP_MainHUDBase::HandleSettingsBackClicked()
{
	bShowingSettingsPanel = false;
	if (PauseSettingsVBox) PauseSettingsVBox->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseMainVBox)     PauseMainVBox->SetVisibility(ESlateVisibility::Visible);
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
	if (IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman")) || NameLower.Contains(TEXT("bugday")))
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
		// Concept A Riveted [E] Interact Card Trace (or Held Flopping Fish double-slap prompt!)
		if (InteractCardRoot && Txt_InteractPrompt)
		{
			bool bShowPrompt = false;
			bool bShowMatRow = false;
			bool bForceBarOnly = false;
			float MatProgress = 0.f;
			FText RawPrompt;

			if (ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (ACaughtSeaActor* HeldFish = MyPrisoner->GetHeldFloppingFish())
				{
					const int32 DoneSlaps = 2 - HeldFish->GetSlapsRemaining();
					RawPrompt = FText::FromString(FString::Printf(TEXT("BALIGI TOKATLA (%d/2)"), DoneSlaps));
					bShowPrompt = true;
					bForceBarOnly = true;
					MatProgress = static_cast<float>(DoneSlaps) / 2.f;
				}
			}

			if (!bShowPrompt && !bIsInventoryOpen)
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
									RawPrompt = Elevator->GetDynamicInteractPrompt(Hit.GetComponent());
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (!MineGrid)
								{
									RawPrompt = IInteractableInterface::Execute_GetInteractPrompt(HitActor);
									bShowPrompt = !RawPrompt.IsEmpty();
								}
								else if (MineGrid->IsGhostSupportComponent(Hit.GetComponent()))
								{
									RawPrompt = FText::FromString(TEXT("ISKELET KUR"));
									bShowPrompt = true;

									int32 WoodDone = 0, MetalDone = 0, TallowDone = 0;
									if (MineGrid->GetClosestGhostCellProgress(CamLoc, WoodDone, MetalDone, TallowDone))
									{
										bShowMatRow = true;
										if (Txt_InteractWood)
										{
											Txt_InteractWood->SetText(FText::FromString(FString::Printf(TEXT("%d/8"), WoodDone)));
											Txt_InteractWood->SetColorAndOpacity(FSlateColor(WoodDone >= 8 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractMetal)
										{
											Txt_InteractMetal->SetText(FText::FromString(FString::Printf(TEXT("%d/4"), MetalDone)));
											Txt_InteractMetal->SetColorAndOpacity(FSlateColor(MetalDone >= 4 ? Col_CashGreen : Col_WarmCream));
										}
										if (Txt_InteractTallow)
										{
											Txt_InteractTallow->SetText(FText::FromString(FString::Printf(TEXT("%d/1"), TallowDone)));
											Txt_InteractTallow->SetColorAndOpacity(FSlateColor(TallowDone >= 1 ? Col_CashGreen : Col_WarmCream));
										}
										MatProgress = static_cast<float>(WoodDone + MetalDone + TallowDone) / 13.f;
									}
								}
							}
						}
					}
				}
			}

			if (bShowPrompt)
			{
				FString TitleStr = RawPrompt.ToString().TrimStartAndEnd();
				if (TitleStr.StartsWith(TEXT("[E] ")))
				{
					TitleStr = TitleStr.Mid(4);
				}
				Txt_InteractPrompt->SetText(FText::FromString(TitleStr.ToUpper()));
			}
			if (InteractMatRow)
			{
				InteractMatRow->SetVisibility(bShowMatRow ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
			}
			if (Bar_InteractProgress)
			{
				Bar_InteractProgress->SetPercent(MatProgress);
				Bar_InteractProgress->SetVisibility((bShowMatRow || bForceBarOnly) ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
			}
			InteractCardRoot->SetVisibility(bShowPrompt ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
		}

		// Concept C Modern Speedometer Fishing Tension Dial while pulling a catch
		if (FishingGaugeRoot)
		{
			bool bShowFishing = false;
			if (ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				if (AFishingBobber* Bobber = MyPrisoner->GetActiveFishingBobber())
				{
					if (Bobber->BobberState == EFishingBobberState::Reeling && !bIsInventoryOpen)
					{
						bShowFishing = true;
						const float Spd = FMath::Clamp(Bobber->ReelSpeed, 0.f, 1.f);
						const float Danger = FMath::Clamp(Bobber->EscapeDanger, 0.f, 1.f);

						if (FishDialMID)
						{
							FishDialMID->SetScalarParameterValue(TEXT("NeedleVal"), Spd);
							FishDialMID->SetScalarParameterValue(TEXT("DangerPct"), Danger);
						}
						if (Img_FishDialNeedle)
						{
							Img_FishDialNeedle->SetRenderTransformAngle((Spd - 0.5f) * 168.f);
						}
						if (Img_FishCatchBadge)
						{
							UTexture2D* CatchTex = Tex_IconFish;
							if (Bobber->RolledCatchType == ESeaCatchType::YellowBoot && Tex_IconYellowBoot)
							{
								CatchTex = Tex_IconYellowBoot;
							}
							else if (Bobber->RolledCatchType == ESeaCatchType::GoldNecklace && Tex_IconGoldNecklace)
							{
								CatchTex = Tex_IconGoldNecklace;
							}
							if (CatchTex)
							{
								FSlateBrush CB;
								CB.SetResourceObject(CatchTex);
								CB.ImageSize = FVector2D(34.f, 34.f);
								CB.DrawAs = ESlateBrushDrawType::Image;
								Img_FishCatchBadge->SetBrush(CB);
							}
						}
						if (Txt_FishingGaugeHeader && Txt_FishZoneBadge)
						{
							if (Spd < 0.32f)
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("COK YAVAS! [SOL TIK] BAS!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("YAVAS!")));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else if (Spd > 0.68f)
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("COK HIZLI! [SOL TIK] BIRAK!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_FadedRed));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("GERGIN!")));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_FadedRed));
							}
							else
							{
								Txt_FishingGaugeHeader->SetText(FText::FromString(TEXT("ORTA HIZ • DENGEYI KORU!")));
								Txt_FishingGaugeHeader->SetColorAndOpacity(FSlateColor(Col_CashGreen));
								Txt_FishZoneBadge->SetText(FText::FromString(TEXT("DENGE")));
								Txt_FishZoneBadge->SetColorAndOpacity(FSlateColor(Col_CashGreen));
							}
						}
						if (Bar_FishingProgress) { Bar_FishingProgress->SetPercent(Bobber->ReelProgress); }
						if (Bar_FishingDanger)   { Bar_FishingDanger->SetPercent(Danger); }
					}
				}
			}
			FishingGaugeRoot->SetVisibility(bShowFishing ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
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

				if (Txt_RingHealthPct)
				{
					const bool bOxy = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->bIsUnderwater;
					Txt_RingHealthPct->SetText(FText::FromString(FString::Printf(
						TEXT("%s\n(%d%%)"), bOxy ? TEXT("OKSIJEN") : TEXT("CAN"), FMath::RoundToInt(LeftPct * 100.f))));
				}
				if (Txt_RingStaminaPct)
				{
					Txt_RingStaminaPct->SetText(FText::FromString(FString::Printf(
						TEXT("STAMINA\n(%d%%)"), FMath::RoundToInt(StaminaPct * 100.f))));
				}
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

				for (int32 Idx = 0; Idx < HotbarSlotBorders.Num(); ++Idx)
				{
					if (UBorder* Tile = HotbarSlotBorders[Idx])
					{
						const bool bActive = (ToolSlot == (Idx + 1));
						FSlateBrush B;
						B.DrawAs = ESlateBrushDrawType::RoundedBox;
						B.TintColor = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(24, 48, 54, 242))
							: FLinearColor::FromSRGBColor(FColor(26, 33, 40, 235)));
						B.OutlineSettings.CornerRadii = FVector4(4.f, 4.f, 4.f, 4.f);
						B.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
						B.OutlineSettings.Width = bActive ? 1.8f : 1.0f;
						B.OutlineSettings.Color = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(64, 224, 232, 255))
							: FLinearColor::FromSRGBColor(FColor(62, 74, 86, 235)));
						B.OutlineSettings.bUseBrushTransparency = false;
						Tile->SetBrush(B);
					}
				}

				if (Txt_Slot1ModeBadge)
				{
					Txt_Slot1ModeBadge->SetVisibility(ESlateVisibility::Collapsed);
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
					Txt_TabBadgeCount->SetText(FText::FromString(FString::Printf(TEXT("%d"), TotalItems)));
				}

				TrackInventoryChangesForLootPop(Stash);

				if (Bar_Suspicion)
				{
					const float SuspPct = FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f);
					const bool bShowSusp = SuspPct > 0.01f;
					Bar_Suspicion->SetPercent(SuspPct);
					Bar_Suspicion->SetVisibility(bShowSusp ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
					if (Txt_SuspicionLabel)
					{
						Txt_SuspicionLabel->SetVisibility(bShowSusp ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
						if (bShowSusp)
						{
							const int32 SuspInt = FMath::RoundToInt(Stash->SuspicionLevel);
							Txt_SuspicionLabel->SetText(FText::FromString(SuspInt >= 50
								? FString::Printf(TEXT("YUKSEK SUPHE: %%%d!"), SuspInt)
								: FString::Printf(TEXT("SUPHE: %%%d"), SuspInt)));
							Txt_SuspicionLabel->SetColorAndOpacity(FSlateColor(SuspInt >= 50 ? Col_FadedRed : Col_MustardGold));
						}
					}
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

	if (RadialTimeRemaining > 0.f)
	{
		RadialTimeRemaining -= InDeltaTime;
		if (RadialTimeRemaining <= 0.f && RadialProgressRoot)
		{
			RadialProgressRoot->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	if (HazardTimeRemaining > 0.f)
	{
		HazardTimeRemaining -= InDeltaTime;
		if (HazardTimeRemaining <= 0.f && HazardStampRoot)
		{
			HazardStampRoot->SetVisibility(ESlateVisibility::Collapsed);
		}
	}

	if (LootPopTimeRemaining > 0.f)
	{
		LootPopTimeRemaining -= InDeltaTime;
		if (LootPopRoot)
		{
			const float Alpha = FMath::Clamp(LootPopTimeRemaining / 2.2f, 0.f, 1.f);
			if (UCanvasPanelSlot* LSlot = Cast<UCanvasPanelSlot>(LootPopRoot->Slot))
			{
				const float RiseY = -110.f - ((1.f - Alpha) * 18.f);
				LSlot->SetPosition(FVector2D(528.f, RiseY));
			}
			LootPopRoot->SetRenderOpacity(FMath::Min(1.f, Alpha * 2.5f));
			if (LootPopTimeRemaining <= 0.f)
			{
				LootPopRoot->SetVisibility(ESlateVisibility::Collapsed);
			}
		}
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

void UWBP_MainHUDBase::ShowStatusToast(const FText& Message, float Duration)
{
	const FString Raw = Message.ToString();
	if (Raw.IsEmpty())
	{
		return;
	}

	// 1) Concept C Radial Progress Ring (Shaft Excavation % / Ore Hit 1..5)
	if (Raw.Contains(TEXT("Asansor alti kaziliyor")))
	{
		int32 PctIdx = Raw.Find(TEXT("%"));
		if (PctIdx != INDEX_NONE)
		{
			const int32 CurPct = FMath::Clamp(FCString::Atoi(*Raw.Mid(PctIdx + 1)), 0, 95);
			if (RadialProgressMID)
			{
				RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), static_cast<float>(CurPct) / 95.f);
			}
			if (Txt_RadialProgressLabel)
			{
				Txt_RadialProgressLabel->SetText(FText::FromString(FString::Printf(TEXT("SAFT %%%d / %%95"), CurPct)));
			}
			if (RadialProgressRoot)
			{
				RadialProgressRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
				RadialTimeRemaining = 1.9f;
			}
		}
		return;
	}

	if (Raw.Contains(TEXT("Cevher kaziliyor")))
	{
		int32 ParenIdx = Raw.Find(TEXT("("));
		if (ParenIdx != INDEX_NONE)
		{
			const int32 CurHit = FMath::Clamp(FCString::Atoi(*Raw.Mid(ParenIdx + 1)), 1, 5);
			if (RadialProgressMID)
			{
				RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), static_cast<float>(CurHit) / 5.f);
			}
			if (Txt_RadialProgressLabel)
			{
				Txt_RadialProgressLabel->SetText(FText::FromString(FString::Printf(TEXT("CEVHER %d / 5"), CurHit)));
			}
			if (RadialProgressRoot)
			{
				RadialProgressRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
				RadialTimeRemaining = 1.9f;
			}
		}
		return;
	}

	// 2) Concept C Hazard-Striped Warning Stamp (Danger / Blocked / Missing Items / Tool Warning)
	const bool bIsCritical =
		Raw.Contains(TEXT("GIRILMEZ")) ||
		Raw.Contains(TEXT("GOCUK"))    ||
		Raw.Contains(TEXT("SOK"))      ||
		Raw.Contains(TEXT("GARDIYAN")) ||
		Raw.Contains(TEXT("BALIK KACTI")) ||
		Raw.Contains(TEXT("BALIK DENIZE KACTI")) ||
		Raw.Contains(TEXT("LAZIM"), ESearchCase::IgnoreCase)  ||
		Raw.Contains(TEXT("CEVIR"), ESearchCase::IgnoreCase)  ||
		Raw.Contains(TEXT("KAPAGINI AC"), ESearchCase::IgnoreCase) ||
		Raw.Contains(TEXT("SERT"), ESearchCase::IgnoreCase)   ||
		Raw.Contains(TEXT("SINIR"), ESearchCase::IgnoreCase);

	if (bIsCritical && HazardStampRoot && Txt_HazardStamp)
	{
		FString Compact = Raw.ToUpper();
		if (Compact.Contains(TEXT("GIRILMEZ")))
		{
			int32 OpenP = Compact.Find(TEXT("("));
			FString ProgressTail = (OpenP != INDEX_NONE) ? Compact.Mid(OpenP) : TEXT("");
			int32 LayerNum = Compact.Contains(TEXT("-2.")) ? 2 : 1;
			Compact = ProgressTail.IsEmpty()
				? FString::Printf(TEXT("GIRILMEZ • -%d. KAT"), LayerNum)
				: FString::Printf(TEXT("GIRILMEZ • -%d. KAT %s"), LayerNum, *ProgressTail);
		}
		else if (Compact.Contains(TEXT("GOCUK")))
		{
			Compact = TEXT("GOCUK! -25 CAN");
		}
		else if (Compact.Contains(TEXT("ELEKTROSOK")))
		{
			Compact = TEXT("ELEKTROSOK! YERDESIN");
		}
		else if (Compact.Len() > 42)
		{
			Compact = Compact.Left(40) + TEXT("..");
		}

		Txt_HazardStamp->SetText(FText::FromString(Compact));
		HazardStampRoot->SetVisibility(ESlateVisibility::HitTestInvisible);
		HazardTimeRemaining = FMath::Max(2.2f, Duration);
	}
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
	for (const FResourceQuotaEntry& Entry : Quotas)
	{
		const FString IdLower = Entry.ResourceId.ToString().ToLower();
		const FString NameLower = Entry.DisplayName.ToString().ToLower();
		const FText ValTxt = FText::FromString(FString::Printf(TEXT("%d/%d"), Entry.CurrentAmount, Entry.TargetAmount));

		if ((IdLower.Contains(TEXT("wood")) || IdLower.Contains(TEXT("log")) || NameLower.Contains(TEXT("odun"))) && Txt_QuotaWood)
		{
			Txt_QuotaWood->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("stone")) || IdLower.Contains(TEXT("rock")) || NameLower.Contains(TEXT("tas"))) && Txt_QuotaStone)
		{
			Txt_QuotaStone->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman"))) && Txt_QuotaHay)
		{
			Txt_QuotaHay->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("fish")) || NameLower.Contains(TEXT("balik"))) && Txt_QuotaFish)
		{
			Txt_QuotaFish->SetText(ValTxt);
		}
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
