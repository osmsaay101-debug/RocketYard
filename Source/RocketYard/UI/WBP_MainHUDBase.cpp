#include "UI/WBP_MainHUDBase.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Components/ButtonSlot.h"
#include "Engine/TextureRenderTarget2D.h"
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
	if (!Tex_SlotNormal)        Tex_SlotNormal        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotNormal.T_UI_IB_SlotNormal"));
	if (!Tex_SlotActive)        Tex_SlotActive        = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotActive.T_UI_IB_SlotActive"));
	if (!Tex_SlotLegal)         Tex_SlotLegal         = Tex_SlotNormal;
	if (!Tex_PocketContraband)  Tex_PocketContraband  = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_SlotSecret.T_UI_IB_SlotSecret"));
	if (!Tex_IconPickAxe)       Tex_IconPickAxe       = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_PickAxe.T_Icon_IB_PickAxe"));
	if (!Tex_IconHoe)           Tex_IconHoe           = LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Axe.T_Icon_IB_Axe"));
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

	auto WrapInRivetedPanel = [this](const FString& Prefix, UWidget* Content, FMargin ContentPadding, UTexture2D* PanelTex) -> UOverlay*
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
	};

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

	// 1A. Dual-arc ring hidden (replaced by centered Yard Run Schedule-1 stamina bar + centered hotbar)
	USizeBox* RingSizeBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("DualRingSizeBox"));
	RingSizeBox->SetVisibility(ESlateVisibility::Collapsed);
	Img_DualRingFill = nullptr;
	DualRingMID = nullptr;
	Txt_RingCenterAlert = nullptr;
	Txt_RingHealthPct = nullptr;
	Txt_RingStaminaPct = nullptr;

	// 1B. Bottom-Center Schedule-1 Style Stamina Bar (x:40%, y:79%, w:22%, h:4%)
	UBorder* StaminaBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudStaminaBorder"));
	StaminaBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	StaminaBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* SS = Canvas->AddChildToCanvas(StaminaBorder))
	{
		SS->SetAnchors(FAnchors(0.40f, 0.79f, 0.62f, 0.825f));
		SS->SetOffsets(FMargin(0.f));
	}
	UBorder* StaminaBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudStaminaBg"));
	StaminaBg->SetBrushColor(FLinearColor(0.149f, 0.188f, 0.239f, 0.95f));
	StaminaBg->SetPadding(FMargin(3.f));
	StaminaBorder->AddChild(StaminaBg);
	Bar_HudStamina = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_HudStamina"), FLinearColor(0.918f, 0.702f, 0.031f, 1.f), 1.f);
	StaminaBg->AddChild(Bar_HudStamina);

	// 1C. Bottom-Center Individual Schedule-1 Hotbar Slots (1-4 + divider + TAB Backpack)
	UHorizontalBox* HotbarRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HotbarDockRow"));
	if (UCanvasPanelSlot* DockSlot = Canvas->AddChildToCanvas(HotbarRow))
	{
		DockSlot->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		DockSlot->SetAlignment(FVector2D(0.5f, 1.f));
		DockSlot->SetPosition(FVector2D(0.f, -24.f));
		DockSlot->SetAutoSize(true);
	}

	UTexture2D* ToolIcons[4] = { Tex_IconPickAxe, Tex_IconHoe, Tex_IconFishingRod, Tex_IconFlashlight };
	const TCHAR* ToolKeys[4] = { TEXT("1"), TEXT("2"), TEXT("3"), TEXT("4") };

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

	for (int32 Idx = 0; Idx < 4; ++Idx)
	{
		UVerticalBox* SlotCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("HotbarCol_%d"), Idx + 1));
		if (UHorizontalBoxSlot* HSlot = HotbarRow->AddChildToHorizontalBox(SlotCol))
		{
			HSlot->SetVerticalAlignment(VAlign_Bottom);
			HSlot->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
		}

		USizeBox* SlotBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("HotbarSlotBox_%d"), Idx + 1));
		SlotBox->SetWidthOverride(68.f);
		SlotBox->SetHeightOverride(68.f);
		FRocketYardUIBuilder::AddToVBox(SlotCol, SlotBox, 0.f, HAlign_Center);

		UOverlay* SlotOverlay = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("HotbarSlotOverlay_%d"), Idx + 1));
		SlotBox->AddChild(SlotOverlay);

		// Real painted Iron-Brass Slot PNG (switches between T_UI_IB_SlotActive and T_UI_IB_SlotNormal!)
		UImage* SlotBgImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotBg_%d"), Idx + 1), (Idx == 0) ? Tex_SlotActive : Tex_SlotNormal, FVector2D(68.f, 68.f));
		if (UOverlaySlot* BgS = SlotOverlay->AddChildToOverlay(SlotBgImg))
		{
			BgS->SetHorizontalAlignment(HAlign_Fill);
			BgS->SetVerticalAlignment(VAlign_Fill);
		}
		HotbarSlotBgs.Add(SlotBgImg);

		UImage* IconImg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("HotbarSlotIcon_%d"), Idx + 1), ToolIcons[Idx], FVector2D(46.f, 46.f));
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
	TabSlotBox->SetWidthOverride(68.f);
	TabSlotBox->SetHeightOverride(68.f);
	FRocketYardUIBuilder::AddToVBox(TabSlotCol, TabSlotBox, 0.f, HAlign_Center);

	UOverlay* TabSlotOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HotbarTabSlotOv"));
	TabSlotBox->AddChild(TabSlotOv);
	UImage* TabSlotBg = MakeTexImage(WidgetTree, TEXT("HotbarTabSlotBg"), Tex_SlotNormal, FVector2D(68.f, 68.f));
	if (UOverlaySlot* S = TabSlotOv->AddChildToOverlay(TabSlotBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UImage* TabBpIcon = MakeTexImage(WidgetTree, TEXT("HotbarTabBpIcon"), Tex_IconBackpack, FVector2D(46.f, 46.f));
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

	// =========================================================================
	// 2A. TOP-LEFT: CASH PILL (x:1%, y:3%) + SUSPICION BAR (x:2%, y:10%)
	// =========================================================================
	UBorder* TopLeftCashBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudCashBorder"));
	TopLeftCashBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	TopLeftCashBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* CS = Canvas->AddChildToCanvas(TopLeftCashBorder))
	{
		CS->SetAnchors(FAnchors(0.01f, 0.03f, 0.24f, 0.085f));
		CS->SetOffsets(FMargin(0.f));
	}
	UBorder* TopLeftCashBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudCashBg"));
	TopLeftCashBg->SetBrushColor(FLinearColor(0.149f, 0.188f, 0.239f, 0.95f));
	TopLeftCashBg->SetPadding(FMargin(12.f, 4.f));
	TopLeftCashBorder->AddChild(TopLeftCashBg);
	Txt_HudCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HudCash"), TEXT("CEP: $0   |   KASA: $0"), 12, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	Txt_HudCash->SetJustification(ETextJustify::Center);
	TopLeftCashBg->AddChild(Txt_HudCash);

	UVerticalBox* TopLeftSuspBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TopLeftSuspBox"));
	if (UCanvasPanelSlot* SS = Canvas->AddChildToCanvas(TopLeftSuspBox))
	{
		SS->SetAnchors(FAnchors(0.02f, 0.10f, 0.22f, 0.15f));
		SS->SetOffsets(FMargin(0.f));
	}
	Txt_SuspicionLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SuspicionLabel"), TEXT("SUPHE: %0"), 11, FLinearColor(0.976f, 0.451f, 0.086f, 1.f));
	Txt_SuspicionLabel->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Txt_SuspicionLabel, 2.f);

	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), FLinearColor(0.976f, 0.451f, 0.086f, 1.f), 0.f);
	Bar_Suspicion->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Bar_Suspicion, 3.f);

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), Col_RocketTeal, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Bar_Oxygen, 2.f);

	// =========================================================================
	// 2B. TOP-CENTER: CLEAN TEXT-ONLY DAY & TIME (hasBg=false, borderWidth=0)
	// =========================================================================
	UHorizontalBox* UnifiedTopRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UnifiedTopRow"));
	if (UCanvasPanelSlot* TCS = Canvas->AddChildToCanvas(UnifiedTopRow))
	{
		TCS->SetAnchors(FAnchors(0.50f, 0.03f, 0.50f, 0.03f));
		TCS->SetAlignment(FVector2D(0.5f, 0.f));
		TCS->SetAutoSize(true);
	}
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 16, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_DayNumber))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep1 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe1"), TEXT("  |  "), 16, FLinearColor(0.75f, 0.80f, 0.86f, 1.f));
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep1))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 16, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_PhaseTimer))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseName = nullptr;

	// =========================================================================
	// 2C. TOP-RIGHT: DAILY QUOTA PANEL (x:76%, y:3%, w:22%, h:14%)
	// =========================================================================
	UBorder* QuotaBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBorder"));
	QuotaBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	QuotaBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* QS = Canvas->AddChildToCanvas(QuotaBorder))
	{
		QS->SetAnchors(FAnchors(0.76f, 0.03f, 0.98f, 0.17f));
		QS->SetOffsets(FMargin(0.f));
	}
	UBorder* QuotaBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBg"));
	QuotaBg->SetBrushColor(FLinearColor(0.118f, 0.161f, 0.231f, 0.92f));
	QuotaBg->SetPadding(FMargin(10.f, 8.f));
	QuotaBorder->AddChild(QuotaBg);

	UVerticalBox* QuotaVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HudQuotaVBox"));
	QuotaBg->AddChild(QuotaVBox);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaHdr"), TEXT("GUNLUK KOTA"), 11, FLinearColor(0.945f, 0.961f, 0.976f, 1.f)), 3.f);
	Txt_QuotaWood  = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaWood"),  TEXT("Odun: 0 / 50"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaStone = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaStone"), TEXT("Tas: 0 / 20"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaHay   = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaHay"),   TEXT("Saman: 0 / 30"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaFish  = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaFish"),  TEXT("Balik: 0 / 10"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaWood, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaStone, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaHay, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaFish, 0.f);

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

	// Mustard-Gold [E] Keycap Icon + Dark 'E' (real painted antique-brass bevel PNG!)
	USizeBox* KeyEBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("KeyEBox"));
	KeyEBox->SetWidthOverride(34.f);
	KeyEBox->SetHeightOverride(34.f);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(KeyEBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 11.f, 0.f));
	}
	UOverlay* KeyEOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("KeyEOv"));
	KeyEBox->AddChild(KeyEOv);
	UImage* KeyEBg = MakeTexImage(WidgetTree, TEXT("Img_KeycapE"), Tex_KeycapE, FVector2D(34.f, 34.f));
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyEBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UTextBlock* KeyELetter = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_KeycapELetter"), TEXT("E"), 17, FLinearColor(0.05f, 0.04f, 0.03f, 1.f));
	KeyELetter->SetJustification(ETextJustify::Center);
	Txt_InteractKeyLabel = KeyELetter;
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyELetter))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 18, Col_WarmCream);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(Txt_InteractPrompt))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Material Cost Row for Shoring Frames (Wood + MetalSupport + Tallow — 3D-shaded icons!)
	UHorizontalBox* MatRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractMatRow"));
	MatRow->SetVisibility(ESlateVisibility::Collapsed);
	InteractMatRow = MatRow;
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, MatRow, 6.f, HAlign_Center);

	auto AddMatCostBadge = [&](const FString& Tag, UTexture2D* IconTex, TObjectPtr<UTextBlock>& OutTxt, float RightPad)
	{
		UVerticalBox* CellV = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("CardMatV_%s"), *Tag));
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(CellV))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, RightPad, 0.f));
		}
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("CardMatIc_%s"), *Tag), IconTex, FVector2D(34.f, 34.f));
		FRocketYardUIBuilder::AddToVBox(CellV, Ic, 2.f, HAlign_Center);
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("CardMatVal_%s"), *Tag), TEXT("0/0"), 14, Col_WarmCream);
		OutTxt->SetJustification(ETextJustify::Center);
		FRocketYardUIBuilder::AddToVBox(CellV, OutTxt, 0.f, HAlign_Center);
	};
	AddMatCostBadge(TEXT("Wood"),   Tex_IconWood,         Txt_InteractWood,   18.f);
	AddMatCostBadge(TEXT("Metal"),  Tex_IconMetalSupport, Txt_InteractMetal,  18.f);
	AddMatCostBadge(TEXT("Tallow"), Tex_IconTallow,       Txt_InteractTallow,  0.f);

	Bar_InteractProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_InteractProgress"), Col_CashGreen, 0.f);
	Bar_InteractProgress->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Bar_InteractProgress, 4.f);

	UOverlay* InteractCard = WrapInRivetedPanel(TEXT("InteractCard"), InteractCardVBox, FMargin(24.f, 18.f), Tex_IB_PanelFrame);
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
	auto MakeBrassActionBtn = [&](const FName BtnName, const TCHAR* LabelStr, int32 FontSz, float MinH, TObjectPtr<UTextBlock>* OutLblPtr = nullptr) -> UButton*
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
	};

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
	// 8. CLEAN, MINIMAL IRON-BRASS PAUSE & SETTINGS MENU [ESC / P]
	// =========================================================================
	UBorder* PauseBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PauseBackdrop"));
	PauseBackdrop->SetBrushColor(FLinearColor(0.01f, 0.012f, 0.015f, 0.72f));
	PauseBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	PauseOverlayRoot = PauseBackdrop;
	if (UCanvasPanelSlot* PSlot = Canvas->AddChildToCanvas(PauseBackdrop))
	{
		PSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		PSlot->SetOffsets(FMargin(0.f));
		PSlot->SetZOrder(45);
	}

	UBackgroundBlur* PauseBlur = WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass(), TEXT("PauseBlur"));
	PauseBlur->SetBlurStrength(7.0f);
	PauseBackdrop->AddChild(PauseBlur);

	UOverlay* PauseCenterOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseCenterOv"));
	PauseBlur->AddChild(PauseCenterOv);

	USizeBox* PauseShellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PauseShellSize"));
	PauseShellSize->SetWidthOverride(380.f);
	if (UOverlaySlot* S = PauseCenterOv->AddChildToOverlay(PauseShellSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* PauseContentSwitch = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseRightPaneOv"));
	UOverlay* PauseFramedCard = WrapInRivetedPanel(TEXT("PauseCard"), PauseContentSwitch, FMargin(28.f, 24.f), Tex_IB_PanelFrame);
	PauseShellSize->AddChild(PauseFramedCard);

	// --- VIEW A: ULTRA-CLEAN MINIMAL PAUSE MENU (DEFAULT) ---
	UVerticalBox* MinimalPauseVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseDossierVBox"));
	PauseMainVBox = MinimalPauseVBox;
	if (UOverlaySlot* S = PauseContentSwitch->AddChildToOverlay(MinimalPauseVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* PauseHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PauseTitle"), TEXT("DURAKLATILDI"), 22, Col_WarmCream);
	PauseHdr->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, PauseHdr, 12.f, HAlign_Center);

	UButton* BtnResume = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseResume"), TEXT("DEVAM ET"), Col_SteelRim);
	BtnResume->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseResumeClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnResume, 8.f);

	UButton* BtnSettings = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseSettings"), TEXT("AYARLAR"), Col_SteelRim);
	BtnSettings->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenSettingsClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnSettings, 8.f);

	UButton* BtnLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseLobby"), TEXT("CO-OP LOBI"), Col_SteelRim);
	BtnLobby->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenLobbyClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnLobby, 8.f);

	UButton* BtnQuit = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseQuit"), TEXT("OYUNDAN CIK"), Col_FadedRed);
	BtnQuit->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseQuitClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnQuit, 2.f);

	// Unused legacy stat pointers kept null cleanly
	Txt_PausePhaseBadge = nullptr;
	Txt_PauseStatVault = nullptr;
	Txt_PauseStatSuspicion = nullptr;
	Txt_PauseStatStash = nullptr;

	// --- VIEW B: COMPACT SETTINGS ---
	UVerticalBox* SetVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseSettingsVBox"));
	SetVBox->SetVisibility(ESlateVisibility::Collapsed);
	PauseSettingsVBox = SetVBox;
	if (UOverlaySlot* S = PauseContentSwitch->AddChildToOverlay(SetVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* SetTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetTitle"), TEXT("AYARLAR"), 20, Col_WarmCream);
	SetTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(SetVBox, SetTitle, 10.f, HAlign_Center);

	auto AddSettingCycleRow = [&](const TCHAR* RowName, const TCHAR* Label, TObjectPtr<UTextBlock>& OutValText, const TCHAR* BtnName) -> UButton*
	{
		UBorder* RowBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("%s_Bg"), RowName));
		RowBg->SetBrushColor(SRGB(28, 32, 36, 220));
		RowBg->SetPadding(FMargin(10.f, 5.f));
		FRocketYardUIBuilder::AddToVBox(SetVBox, RowBg, 5.f);

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
		RowBg->AddChild(Row);

		UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), RowName), Label, 13, Col_WarmCream);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Lbl))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
		}

		OutValText = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), RowName), TEXT("-"), 13, Col_MustardGold);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(OutValText))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(6.f, 0.f, 8.f, 0.f));
		}

		UButton* CycleBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, TEXT("< >"), Col_SteelRim);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(CycleBtn))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
		return CycleBtn;
	};

	AddSettingCycleRow(TEXT("Row_Quality"), TEXT("Grafik"), Txt_SettingsQuality, TEXT("Btn_SetQuality"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleQualityClicked);
	AddSettingCycleRow(TEXT("Row_WinMode"), TEXT("Ekran"), Txt_SettingsWindowMode, TEXT("Btn_SetWinMode"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleWindowModeClicked);
	AddSettingCycleRow(TEXT("Row_Res"), TEXT("Cozunurluk"), Txt_SettingsResolution, TEXT("Btn_SetRes"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleResolutionClicked);
	AddSettingCycleRow(TEXT("Row_VSync"), TEXT("VSync"), Txt_SettingsVSync, TEXT("Btn_SetVSync"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsToggleVSyncClicked);

	Txt_SettingsSensitivity = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetSens"), TEXT("Hassasiyet: 1.00x"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsSensitivity, 3.f);

	Slider_SettingsSensitivity = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetSens"));
	Slider_SettingsSensitivity->SetMinValue(0.2f);
	Slider_SettingsSensitivity->SetMaxValue(2.5f);
	Slider_SettingsSensitivity->SetStepSize(0.05f);
	Slider_SettingsSensitivity->SetValue(1.0f);
	Slider_SettingsSensitivity->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsSensitivityChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsSensitivity, 6.f);

	Txt_SettingsVolume = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetVol"), TEXT("Ses: %100"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsVolume, 3.f);

	Slider_SettingsVolume = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetVol"));
	Slider_SettingsVolume->SetMinValue(0.0f);
	Slider_SettingsVolume->SetMaxValue(1.0f);
	Slider_SettingsVolume->SetStepSize(0.05f);
	Slider_SettingsVolume->SetValue(1.0f);
	Slider_SettingsVolume->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsVolumeChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsVolume, 8.f);

	UButton* BtnApply = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SetApply"), TEXT("UYGULA"), Col_CashGreen);
	BtnApply->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsApplyClicked);
	FRocketYardUIBuilder::AddToVBox(SetVBox, BtnApply, 6.f);

	UButton* BtnSetBack = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SetBack"), TEXT("GERI"), Col_SteelRim);
	BtnSetBack->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsBackClicked);
	FRocketYardUIBuilder::AddToVBox(SetVBox, BtnSetBack, 2.f);

	// =========================================================================
	// 9. FULL-SCREEN 1:1 360-DEGREE INTERACTIVE 3D UPGRADE WORKBENCH
	// =========================================================================
	UOverlay* UpgRootOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgradeWorkbenchRoot"));
	UpgRootOv->SetVisibility(ESlateVisibility::Collapsed);
	UpgradeOverlayRoot = UpgRootOv;
	if (UCanvasPanelSlot* USlot = Canvas->AddChildToCanvas(UpgRootOv))
	{
		USlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		USlot->SetOffsets(FMargin(0.f));
		USlot->SetZOrder(48);
	}

	// Layer 0: Full-bleed Painted Forge Workshop + Glowing Circular Turntable Pedestal
	UImage* UpgBackdropImg = MakeTexImage(WidgetTree, TEXT("Img_UpgradeBackdrop"), Tex_IB_UpgradeBackdrop, FVector2D(1920.f, 1080.f));
	if (UOverlaySlot* S = UpgRootOv->AddChildToOverlay(UpgBackdropImg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	// Master Vertical Layout: Top Tab Bar + Main 3-Column Body
	UVerticalBox* UpgMasterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgMasterVBox"));
	if (UOverlaySlot* S = UpgRootOv->AddChildToOverlay(UpgMasterVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(28.f, 18.f, 28.f, 24.f));
	}

	// --- TOP BAR: BRAND (LEFT) | [ESYA YUKSELTMELERI] [KARAKTER YUKSELTMELERI] (CENTER) | [X GERI] (RIGHT) ---
	UHorizontalBox* UpgTopBar = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgTopBar"));
	FRocketYardUIBuilder::AddToVBox(UpgMasterVBox, UpgTopBar, 14.f);

	UTextBlock* UpgBrand = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgBrand"), TEXT("ROCKET YARD  •  YUKSELTME TEZGAHI"), 13, Col_SoftSilver);
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgBrand))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	UHorizontalBox* UpgTabsCenter = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgTabsCenter"));
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgTabsCenter))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UButton* BtnTabItems = MakeBrassActionBtn(TEXT("Btn_UpgTabItems"), TEXT("ESYA YUKSELTMELERI"), 15, 44.f);
	BtnTabItems->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeTabItemsClicked);
	if (UHorizontalBoxSlot* S = UpgTabsCenter->AddChildToHorizontalBox(BtnTabItems))
	{
		S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}

	UButton* BtnTabChar = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_UpgTabChar"), TEXT("KARAKTER YUKSELTMELERI"), Col_SteelRim);
	BtnTabChar->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeTabCharClicked);
	UpgTabsCenter->AddChildToHorizontalBox(BtnTabChar);

	USpacer* UpgTopRightSp = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("UpgTopRightSp"));
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgTopRightSp))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UButton* BtnUpgBack = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_UpgClose"), TEXT("X   GERI"), Col_SteelRim);
	BtnUpgBack->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeCloseClicked);
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(BtnUpgBack))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// --- BODY OVERLAY: ITEM UPGRADES (3-COLUMN) vs CHARACTER UPGRADES (PLACEHOLDER) ---
	UOverlay* UpgBodyOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgBodyOv"));
	if (UVerticalBoxSlot* S = UpgMasterVBox->AddChildToVerticalBox(UpgBodyOv))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UHorizontalBox* Upg3Col = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Upg3Col"));
	UpgradeItemColumnsRoot = Upg3Col;
	if (UOverlaySlot* S = UpgBodyOv->AddChildToOverlay(Upg3Col))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	// === LEFT COLUMN: 4 TOOL SELECTORS + CURRENT (OLD) LEVEL STATS ===
	UVerticalBox* UpgLeftVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgLeftVBox"));
	UOverlay* UpgLeftCard = WrapInRivetedPanel(TEXT("UpgLeftCard"), UpgLeftVBox, FMargin(22.f, 20.f), Tex_IB_PanelFrame);
	USizeBox* UpgLeftSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgLeftSize"));
	UpgLeftSize->SetWidthOverride(356.f);
	UpgLeftSize->AddChild(UpgLeftCard);
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgLeftSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UUniformGridPanel* UpgToolGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("UpgToolGrid"));
	UpgToolGrid->SetSlotPadding(FMargin(5.f));
	FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, UpgToolGrid, 12.f, HAlign_Center);

	UpgToolSlotBgs.Empty();
	UpgToolLvTexts.Empty();
	const TCHAR* UpgToolNames[4] = { TEXT("KAZMA / BALTA"), TEXT("CAPA"), TEXT("OLTA"), TEXT("EL FENERI") };
	for (int32 t = 0; t < 4; ++t)
	{
		UButton* ToolBtn = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), *FString::Printf(TEXT("Btn_UpgTool_%d"), t));
		FButtonStyle TransStyle;
		FSlateBrush EmptyB; EmptyB.DrawAs = ESlateBrushDrawType::NoDrawType;
		TransStyle.SetNormal(EmptyB); TransStyle.SetHovered(EmptyB); TransStyle.SetPressed(EmptyB);
		ToolBtn->SetStyle(TransStyle);
		if (t == 0) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool0);
		if (t == 1) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool1);
		if (t == 2) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool2);
		if (t == 3) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool3);

		USizeBox* TSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("UpgToolSize_%d"), t));
		TSize->SetWidthOverride(138.f);
		TSize->SetHeightOverride(124.f);
		TSize->AddChild(ToolBtn);
		UpgToolGrid->AddChildToUniformGrid(TSize, t / 2, t % 2);

		UOverlay* TOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("UpgToolOv_%d"), t));
		if (UButtonSlot* BS = Cast<UButtonSlot>(ToolBtn->AddChild(TOv)))
		{
			BS->SetHorizontalAlignment(HAlign_Fill);
			BS->SetVerticalAlignment(VAlign_Fill);
			BS->SetPadding(FMargin(0.f));
		}

		UImage* TBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgToolBg_%d"), t), (t == 0) ? Tex_SlotActive : Tex_SlotNormal, FVector2D(138.f, 124.f));
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TBg))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}
		UpgToolSlotBgs.Add(TBg);

		UImage* TIc = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgToolIc_%d"), t), ToolIcons[t], FVector2D(64.f, 64.f));
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TIc))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 14.f, 0.f, 0.f));
		}

		UTextBlock* TLv = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("UpgToolLv_%d"), t), TEXT("LV. 1"), 11, Col_MustardGold);
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TLv))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 10.f, 12.f, 0.f));
		}
		UpgToolLvTexts.Add(TLv);

		UTextBlock* TName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("UpgToolName_%d"), t), UpgToolNames[t], 12, Col_WarmCream);
		TName->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TName))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 10.f));
		}
	}

	// Left Header Strip: MEVCUT SEVIYE • LV. 1
	UOverlay* CurHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgCurHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, CurHdrOv, 10.f);
	UImage* CurHdrBg = MakeTexImage(WidgetTree, TEXT("UpgCurHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 36.f));
	if (UOverlaySlot* S = CurHdrOv->AddChildToOverlay(CurHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	Txt_UpgCurHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCurHeader"), TEXT("MEVCUT SEVIYE  •  LV. 1"), 14, Col_WarmCream);
	Txt_UpgCurHeader->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = CurHdrOv->AddChildToOverlay(Txt_UpgCurHeader)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	Txt_UpgCurLabels.Empty(); Txt_UpgCurVals.Empty(); Bar_UpgCurStats.Empty();
	for (int32 s = 0; s < 3; ++s)
	{
		UHorizontalBox* R = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("UpgCurStatRow_%d"), s));
		FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, R, 3.f);
		UTextBlock* L = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCurLbl_%d"), s), TEXT("Ozellik"), 13, Col_SoftSilver);
		if (UHorizontalBoxSlot* HS = R->AddChildToHorizontalBox(L)) { HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); }
		UTextBlock* V = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCurVal_%d"), s), TEXT("%100"), 13, Col_WarmCream);
		R->AddChildToHorizontalBox(V);
		UProgressBar* PB = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("Bar_UpgCur_%d"), s), SRGB(118, 162, 184, 255), 0.4f);
		FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, PB, 9.f);
		Txt_UpgCurLabels.Add(L); Txt_UpgCurVals.Add(V); Bar_UpgCurStats.Add(PB);
	}

	// === CENTER COLUMN: LIVE 360-DEGREE 3D TOOL STAGE OVER GLOWING FORGE PEDESTAL ===
	UVerticalBox* UpgCenterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgCenterVBox"));
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgCenterVBox))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* Preview3DSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgPreview3DSize"));
	Preview3DSize->SetWidthOverride(520.f);
	Preview3DSize->SetHeightOverride(520.f);
	FRocketYardUIBuilder::AddToVBox(UpgCenterVBox, Preview3DSize, 0.f, HAlign_Center);

	Img_UpgradePreview3D = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_UpgradePreview3D"));
	Preview3DSize->AddChild(Img_UpgradePreview3D);

	UTextBlock* Rotate360Txt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Rotate360Hint"), TEXT("<   360° SURUKLE   >"), 14, Col_MustardGold);
	Rotate360Txt->SetJustification(ETextJustify::Center);
	if (UVerticalBoxSlot* RS = UpgCenterVBox->AddChildToVerticalBox(Rotate360Txt))
	{
		RS->SetHorizontalAlignment(HAlign_Center);
		RS->SetPadding(FMargin(0.f, -24.f, 0.f, 0.f));
	}

	// === RIGHT COLUMN: NEW LEVEL (+DELTAS) + MATERIAL COSTS + ANTIQUE-BRASS [YUKSELT] BUTTON ===
	UVerticalBox* UpgRightVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgRightVBox"));
	UOverlay* UpgRightCard = WrapInRivetedPanel(TEXT("UpgRightCard"), UpgRightVBox, FMargin(22.f, 20.f), Tex_IB_PanelFrame);
	USizeBox* UpgRightSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgRightSize"));
	UpgRightSize->SetWidthOverride(356.f);
	UpgRightSize->AddChild(UpgRightCard);
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgRightSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* NewHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgNewHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, NewHdrOv, 10.f);
	UImage* NewHdrBg = MakeTexImage(WidgetTree, TEXT("UpgNewHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 36.f));
	if (UOverlaySlot* S = NewHdrOv->AddChildToOverlay(NewHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	Txt_UpgNewHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgNewHeader"), TEXT("YENI SEVIYE  •  LV. 2"), 15, Col_MustardGold);
	Txt_UpgNewHeader->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = NewHdrOv->AddChildToOverlay(Txt_UpgNewHeader)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	Txt_UpgNewLabels.Empty(); Txt_UpgNewVals.Empty(); Bar_UpgNewStats.Empty();
	for (int32 s = 0; s < 3; ++s)
	{
		UHorizontalBox* R = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("UpgNewStatRow_%d"), s));
		FRocketYardUIBuilder::AddToVBox(UpgRightVBox, R, 3.f);
		UTextBlock* L = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgNewLbl_%d"), s), TEXT("Ozellik"), 13, Col_SoftSilver);
		if (UHorizontalBoxSlot* HS = R->AddChildToHorizontalBox(L)) { HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); }
		UTextBlock* V = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgNewVal_%d"), s), TEXT("%130 (+30%)"), 13, Col_CashGreen);
		R->AddChildToHorizontalBox(V);
		UProgressBar* PB = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("Bar_UpgNew_%d"), s), Col_CashGreen, 0.55f);
		FRocketYardUIBuilder::AddToVBox(UpgRightVBox, PB, 9.f);
		Txt_UpgNewLabels.Add(L); Txt_UpgNewVals.Add(V); Bar_UpgNewStats.Add(PB);
	}

	// Required Materials Header
	UOverlay* CostHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgCostHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, CostHdrOv, 10.f);
	UImage* CostHdrBg = MakeTexImage(WidgetTree, TEXT("UpgCostHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 34.f));
	if (UOverlaySlot* S = CostHdrOv->AddChildToOverlay(CostHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	UTextBlock* CostHdrTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCostHdr"), TEXT("GEREKEN MALZEME"), 13, Col_WarmCream);
	CostHdrTxt->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = CostHdrOv->AddChildToOverlay(CostHdrTxt)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	// 3 Real Painted Slot Cost Tiles: Wood | Metal | Cash
	UHorizontalBox* CostRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgCostRow"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, CostRow, 14.f, HAlign_Center);

	auto AddCostTile = [&](const TCHAR* Tag, UTexture2D* IcTex, TObjectPtr<UTextBlock>& OutTxt, float RPad)
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("UpgCostBox_%s"), Tag));
		SB->SetWidthOverride(92.f);
		SB->SetHeightOverride(96.f);
		if (UHorizontalBoxSlot* S = CostRow->AddChildToHorizontalBox(SB))
		{
			S->SetPadding(FMargin(0.f, 0.f, RPad, 0.f));
		}
		UOverlay* Ov = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("UpgCostOv_%s"), Tag));
		SB->AddChild(Ov);
		UImage* Bg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgCostBg_%s"), Tag), Tex_SlotNormal, FVector2D(92.f, 96.f));
		if (UOverlaySlot* S = Ov->AddChildToOverlay(Bg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgCostIc_%s"), Tag), IcTex, FVector2D(46.f, 46.f));
		if (UOverlaySlot* S = Ov->AddChildToOverlay(Ic)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Top); S->SetPadding(FMargin(0.f, 12.f, 0.f, 0.f)); }
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCost_%s"), Tag), TEXT("0/0"), 13, Col_CashGreen);
		OutTxt->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = Ov->AddChildToOverlay(OutTxt)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Bottom); S->SetPadding(FMargin(0.f, 0.f, 0.f, 9.f)); }
	};
	AddCostTile(TEXT("Wood"),  Tex_IconWood,         Txt_UpgCostWood,  8.f);
	AddCostTile(TEXT("Metal"), Tex_IconMetalSupport, Txt_UpgCostMetal, 8.f);
	AddCostTile(TEXT("Cash"),  Tex_IconCoin,         Txt_UpgCostCash,  0.f);

	// Antique-Brass Riveted [YUKSELT] Button
	Btn_UpgAction = MakeBrassActionBtn(TEXT("Btn_UpgAction"), TEXT("YUKSELT"), 18, 52.f, &Txt_UpgActionLabel);
	Btn_UpgAction->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeActionClicked);
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, Btn_UpgAction, 2.f);

	// === CHARACTER UPGRADES PLACEHOLDER VIEW ===
	UVerticalBox* CharPhVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgCharPhVBox"));
	UTextBlock* CharPhTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCharPhTitle"), TEXT("KARAKTER YUKSELTMELERI"), 22, Col_MustardGold);
	CharPhTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(CharPhVBox, CharPhTitle, 10.f, HAlign_Center);
	UTextBlock* CharPhSub = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCharPhSub"), TEXT("YAKINDA EKLENECEK"), 15, Col_SoftSilver);
	CharPhSub->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(CharPhVBox, CharPhSub, 4.f, HAlign_Center);
	UOverlay* CharPhCard = WrapInRivetedPanel(TEXT("UpgCharPhCard"), CharPhVBox, FMargin(48.f, 36.f), Tex_IB_PanelFrame);
	CharPhCard->SetVisibility(ESlateVisibility::Collapsed);
	UpgradeCharPlaceholderRoot = CharPhCard;
	if (UOverlaySlot* S = UpgBodyOv->AddChildToOverlay(CharPhCard))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}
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
					FVector TraceEnd = FVector::ZeroVector;
					if (const ACH_Prisoner* PrisonerPawn = Cast<ACH_Prisoner>(PC->GetPawn()))
					{
						PrisonerPawn->GetInteractionTrace(CamLoc, TraceEnd);
					}
					else
					{
						FRotator CamRot = FRotator::ZeroRotator;
						PC->GetPlayerViewPoint(CamLoc, CamRot);
						TraceEnd = CamLoc + (CamRot.Vector() * 250.f);
					}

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
			if (Bar_HudStamina)
			{
				Bar_HudStamina->SetPercent(Prisoner->GetStaminaPercent());
			}
			if (Txt_HudCash)
			{
				const int32 Pocket = Prisoner->GetStashComponent() ? Prisoner->GetStashComponent()->PersonalBlackMarketCoins : 0;
				const AGS_IslandState* GS = CachedIslandState.Get();
				const int32 Shared = GS ? GS->SharedVaultCoins : 0;
				Txt_HudCash->SetText(FText::FromString(FString::Printf(TEXT("CEP: $%d   |   KASA: $%d"), Pocket, Shared)));
			}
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

				for (int32 Idx = 0; Idx < HotbarSlotBgs.Num(); ++Idx)
				{
					const bool bActive = (ToolSlot == (Idx + 1));
					if (UImage* BgImg = HotbarSlotBgs[Idx])
					{
						if (UTexture2D* SlotTex = bActive ? Tex_SlotActive.Get() : Tex_SlotNormal.Get())
						{
							FSlateBrush Brush;
							Brush.SetResourceObject(SlotTex);
							Brush.ImageSize = FVector2D(68.f, 68.f);
							Brush.DrawAs = ESlateBrushDrawType::Image;
							BgImg->SetBrush(Brush);
						}
					}
					if (HotbarSlotBorders.IsValidIndex(Idx) && HotbarSlotBorders[Idx])
					{
						FSlateBrush KB;
						KB.DrawAs = ESlateBrushDrawType::RoundedBox;
						KB.TintColor = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(218, 170, 56, 255))
							: FLinearColor::FromSRGBColor(FColor(36, 40, 44, 245)));
						KB.OutlineSettings.CornerRadii = FVector4(3.f, 3.f, 3.f, 3.f);
						KB.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
						KB.OutlineSettings.Width = 1.f;
						KB.OutlineSettings.Color = FSlateColor(bActive
							? FLinearColor::FromSRGBColor(FColor(110, 80, 24, 255))
							: FLinearColor::FromSRGBColor(FColor(92, 96, 102, 245)));
						KB.OutlineSettings.bUseBrushTransparency = false;
						HotbarSlotBorders[Idx]->SetBrush(KB);
						if (UTextBlock* Kt = Cast<UTextBlock>(HotbarSlotBorders[Idx]->GetContent()))
						{
							Kt->SetColorAndOpacity(FSlateColor(bActive
								? FLinearColor::FromSRGBColor(FColor(24, 20, 14, 255))
								: Col_WarmCream));
						}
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
					Txt_PersonalCash->SetText(FText::FromString(FString::Printf(TEXT("KISISEL: $%d"), Stash->PersonalBlackMarketCoins)));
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
		else if ((IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("corn")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman")) || NameLower.Contains(TEXT("misir"))) && Txt_QuotaHay)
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

// ============================================================================
// 360-DEGREE INTERACTIVE 3D UPGRADE WORKBENCH IMPLEMENTATION
// ============================================================================

void UWBP_MainHUDBase::EnsureUpgradePreviewStage()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!UpgradePreviewStage || !UpgradePreviewStage->IsValidLowLevel())
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		UpgradePreviewStage = World->SpawnActor<AItemUpgradePreviewStage>(
			AItemUpgradePreviewStage::StaticClass(),
			FVector(0.f, 0.f, -2500.f),
			FRotator::ZeroRotator,
			Params);
	}
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->SetStageActive(true);
		if (Mat_ItemPreview3D && Img_UpgradePreview3D)
		{
			if (!UpgradePreviewMID)
			{
				UpgradePreviewMID = UMaterialInstanceDynamic::Create(Mat_ItemPreview3D, this);
			}
			if (UpgradePreviewMID && UpgradePreviewStage->GetRenderTarget())
			{
				UpgradePreviewMID->SetTextureParameterValue(TEXT("PreviewRT"), UpgradePreviewStage->GetRenderTarget());
				FSlateBrush B;
				B.SetResourceObject(UpgradePreviewMID);
				B.ImageSize = FVector2D(520.f, 520.f);
				B.DrawAs = ESlateBrushDrawType::Image;
				Img_UpgradePreview3D->SetBrush(B);
			}
		}
	}
}

void UWBP_MainHUDBase::OpenUpgradeMenu()
{
	if (bIsInventoryOpen)
	{
		SetInventoryOpen(false);
	}
	if (bIsPauseOpen)
	{
		SetPauseOpen(false);
	}

	bIsUpgradeOpen = true;
	bUpgradeShowingCharTab = false;
	bIsRotatingUpgrade3D = false;

	if (UpgradeOverlayRoot)
	{
		UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Visible);
	}
	if (UpgradeItemColumnsRoot)
	{
		UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Visible);
	}
	if (UpgradeCharPlaceholderRoot)
	{
		UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Collapsed);
	}

	EnsureUpgradePreviewStage();
	SelectUpgradeTool(SelectedUpgradeTool);

	if (APlayerController* PC = GetOwningPlayer())
	{
		FInputModeGameAndUI Mode;
		Mode.SetWidgetToFocus(TakeWidget());
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(Mode);
		PC->SetShowMouseCursor(true);
	}
}

void UWBP_MainHUDBase::CloseUpgradeMenu()
{
	bIsUpgradeOpen = false;
	bIsRotatingUpgrade3D = false;

	if (UpgradeOverlayRoot)
	{
		UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->SetStageActive(false);
	}
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
}

void UWBP_MainHUDBase::SelectUpgradeTool(int32 ToolIdx)
{
	SelectedUpgradeTool = FMath::Clamp(ToolIdx, 0, 3);

	if (UpgradePreviewStage)
	{
		if (APlayerController* PC = GetOwningPlayer())
		{
			if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
			{
				UStaticMesh* OptionalReel = nullptr;
				UStaticMesh* MainMesh = Prisoner->GetToolPreviewMesh(SelectedUpgradeTool, OptionalReel);
				UpgradePreviewStage->ShowToolMesh(SelectedUpgradeTool, Prisoner->GetToolLevel(SelectedUpgradeTool), MainMesh, OptionalReel);
			}
		}
	}

	RefreshUpgradeWorkbenchUI();
}

void UWBP_MainHUDBase::RefreshUpgradeWorkbenchUI()
{
	APlayerController* PC = GetOwningPlayer();
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;

	// 1. Update 4 Tool Selector Slot Frames (Active Gold vs Normal Iron) & LV badges
	for (int32 t = 0; t < UpgToolSlotBgs.Num(); ++t)
	{
		const bool bSel = (t == SelectedUpgradeTool);
		if (UpgToolSlotBgs[t])
		{
			if (UTexture2D* Tex = bSel ? Tex_SlotActive.Get() : Tex_SlotNormal.Get())
			{
				FSlateBrush B;
				B.SetResourceObject(Tex);
				B.ImageSize = FVector2D(138.f, 124.f);
				B.DrawAs = ESlateBrushDrawType::Image;
				UpgToolSlotBgs[t]->SetBrush(B);
			}
		}
		if (UpgToolLvTexts.IsValidIndex(t) && UpgToolLvTexts[t])
		{
			const int32 Lv = Prisoner ? Prisoner->GetToolLevel(t) : 1;
			UpgToolLvTexts[t]->SetText(FText::FromString(FString::Printf(TEXT("LV. %d"), Lv)));
		}
	}

	const int32 CurLv = Prisoner ? Prisoner->GetToolLevel(SelectedUpgradeTool) : 1;
	const bool bIsMax = (CurLv >= ACH_Prisoner::MaxToolLevel);
	const int32 NextLv = FMath::Min(CurLv + 1, ACH_Prisoner::MaxToolLevel);

	if (Txt_UpgCurHeader)
	{
		Txt_UpgCurHeader->SetText(FText::FromString(FString::Printf(TEXT("MEVCUT SEVIYE  •  LV. %d"), CurLv)));
	}
	if (Txt_UpgNewHeader)
	{
		Txt_UpgNewHeader->SetText(FText::FromString(bIsMax
			? TEXT("MAKSIMUM SEVIYE  •  LV. 5")
			: FString::Printf(TEXT("YENI SEVIYE  •  LV. %d"), NextLv)));
	}

	// 2. Populate 3 Stat Comparison Rows per Tool
	struct FStatRowData
	{
		FString Label;
		FString CurText;
		float CurPct;
		FString NewText;
		float NewPct;
	};
	FStatRowData Rows[3];

	if (SelectedUpgradeTool == 0) // Kazma / Balta
	{
		const int32 CurPow = 100 + (CurLv - 1) * 30;
		const int32 NewPow = 100 + (NextLv - 1) * 30;
		const int32 CurHits = FMath::Max(2, 6 - CurLv);
		const int32 NewHits = FMath::Max(2, 6 - NextLv);
		const int32 CurStam = 100 - (CurLv - 1) * 10;
		const int32 NewStam = 100 - (NextLv - 1) * 10;
		Rows[0] = { TEXT("Kazma Gucu"),    FString::Printf(TEXT("%%%d"), CurPow),  CurPow / 220.f,  bIsMax ? FString::Printf(TEXT("%%%d"), CurPow) : FString::Printf(TEXT("%%%d (+30%%)"), NewPow), NewPow / 220.f };
		Rows[1] = { TEXT("Cevher Vurusu"), FString::Printf(TEXT("%d"), CurHits),   (6 - CurHits) / 4.f, bIsMax ? FString::Printf(TEXT("%d"), CurHits) : FString::Printf(TEXT("%d (-1)"), NewHits), (6 - NewHits) / 4.f };
		Rows[2] = { TEXT("Stamina"),       FString::Printf(TEXT("%%%d"), CurStam), CurStam / 100.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurStam) : FString::Printf(TEXT("%%%d (-10%%)"), NewStam), NewStam / 100.f };
	}
	else if (SelectedUpgradeTool == 1) // Capa
	{
		const int32 CurBonus = (CurLv - 1) * 15;
		const int32 NewBonus = (NextLv - 1) * 15;
		const int32 CurSpd = 100 + (CurLv - 1) * 20;
		const int32 NewSpd = 100 + (NextLv - 1) * 20;
		const int32 CurStam = 100 - (CurLv - 1) * 10;
		const int32 NewStam = 100 - (NextLv - 1) * 10;
		Rows[0] = { TEXT("Ek Urun Sansi"), FString::Printf(TEXT("%%%d"), CurBonus), CurBonus / 60.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurBonus) : FString::Printf(TEXT("%%%d (+15%%)"), NewBonus), NewBonus / 60.f };
		Rows[1] = { TEXT("Hasat Hizi"),    FString::Printf(TEXT("%%%d"), CurSpd),   CurSpd / 180.f,  bIsMax ? FString::Printf(TEXT("%%%d"), CurSpd)   : FString::Printf(TEXT("%%%d (+20%%)"), NewSpd),   NewSpd / 180.f };
		Rows[2] = { TEXT("Stamina"),       FString::Printf(TEXT("%%%d"), CurStam),  CurStam / 100.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurStam)  : FString::Printf(TEXT("%%%d (-10%%)"), NewStam),  NewStam / 100.f };
	}
	else if (SelectedUpgradeTool == 2) // Olta
	{
		const int32 CurBand = 18 + (CurLv - 1) * 4;
		const int32 NewBand = 18 + (NextLv - 1) * 4;
		const int32 CurRare = 10 + (CurLv - 1) * 9;
		const int32 NewRare = 10 + (NextLv - 1) * 9;
		const int32 CurReel = 100 + (CurLv - 1) * 18;
		const int32 NewReel = 100 + (NextLv - 1) * 18;
		Rows[0] = { TEXT("Yesil Bant"),   FString::Printf(TEXT("+/-%d%%"), CurBand), CurBand / 34.f, bIsMax ? FString::Printf(TEXT("+/-%d%%"), CurBand) : FString::Printf(TEXT("+/-%d%% (+4%%)"), NewBand), NewBand / 34.f };
		Rows[1] = { TEXT("Nadir Sans"),   FString::Printf(TEXT("%%%d"), CurRare),    CurRare / 46.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurRare)    : FString::Printf(TEXT("%%%d (+9%%)"), NewRare),    NewRare / 46.f };
		Rows[2] = { TEXT("Cekme Hizi"),   FString::Printf(TEXT("%%%d"), CurReel),    CurReel / 172.f,bIsMax ? FString::Printf(TEXT("%%%d"), CurReel)    : FString::Printf(TEXT("%%%d (+18%%)"), NewReel),   NewReel / 172.f };
	}
	else // El Feneri
	{
		const int32 CurRange = 12 + (CurLv - 1) * 4;
		const int32 NewRange = 12 + (NextLv - 1) * 4;
		const int32 CurBri = 100 + (CurLv - 1) * 35;
		const int32 NewBri = 100 + (NextLv - 1) * 35;
		const int32 CurCone = 36 + (CurLv - 1) * 5;
		const int32 NewCone = 36 + (NextLv - 1) * 5;
		Rows[0] = { TEXT("Isik Menzili"), FString::Printf(TEXT("%dm"), CurRange),  CurRange / 28.f, bIsMax ? FString::Printf(TEXT("%dm"), CurRange)  : FString::Printf(TEXT("%dm (+4m)"), NewRange),    NewRange / 28.f };
		Rows[1] = { TEXT("Parlaklik"),    FString::Printf(TEXT("%%%d"), CurBri),   CurBri / 240.f,  bIsMax ? FString::Printf(TEXT("%%%d"), CurBri)   : FString::Printf(TEXT("%%%d (+35%%)"), NewBri),   NewBri / 240.f };
		Rows[2] = { TEXT("Koni Acisi"),   FString::Printf(TEXT("%d°"), CurCone),   CurCone / 58.f,  bIsMax ? FString::Printf(TEXT("%d°"), CurCone)   : FString::Printf(TEXT("%d° (+5°)"), NewCone),     NewCone / 58.f };
	}

	for (int32 s = 0; s < 3; ++s)
	{
		if (Txt_UpgCurLabels.IsValidIndex(s) && Txt_UpgCurLabels[s]) Txt_UpgCurLabels[s]->SetText(FText::FromString(Rows[s].Label));
		if (Txt_UpgCurVals.IsValidIndex(s)   && Txt_UpgCurVals[s])   Txt_UpgCurVals[s]->SetText(FText::FromString(Rows[s].CurText));
		if (Bar_UpgCurStats.IsValidIndex(s)  && Bar_UpgCurStats[s])  Bar_UpgCurStats[s]->SetPercent(FMath::Clamp(Rows[s].CurPct, 0.05f, 1.f));

		if (Txt_UpgNewLabels.IsValidIndex(s) && Txt_UpgNewLabels[s]) Txt_UpgNewLabels[s]->SetText(FText::FromString(Rows[s].Label));
		if (Txt_UpgNewVals.IsValidIndex(s)   && Txt_UpgNewVals[s])   Txt_UpgNewVals[s]->SetText(FText::FromString(Rows[s].NewText));
		if (Bar_UpgNewStats.IsValidIndex(s)  && Bar_UpgNewStats[s])  Bar_UpgNewStats[s]->SetPercent(FMath::Clamp(Rows[s].NewPct, 0.05f, 1.f));
	}

	// 3. Update Required Materials & [YUKSELT] Button State
	int32 HaveWood = 0, HaveMetal = 0, HaveCash = 0;
	const bool bCanAfford = Prisoner ? Prisoner->CanAffordToolUpgrade(SelectedUpgradeTool, HaveWood, HaveMetal, HaveCash) : false;
	int32 ReqWood = 0, ReqMetal = 0, ReqCash = 0;
	ACH_Prisoner::GetUpgradeCostForNextLevel(CurLv, ReqWood, ReqMetal, ReqCash);

	if (Txt_UpgCostWood)
	{
		Txt_UpgCostWood->SetText(bIsMax ? FText::FromString(TEXT("MAX")) : FText::FromString(FString::Printf(TEXT("%d / %d"), ReqWood, HaveWood)));
		Txt_UpgCostWood->SetColorAndOpacity(FSlateColor((bIsMax || HaveWood >= ReqWood) ? Col_CashGreen : Col_FadedRed));
	}
	if (Txt_UpgCostMetal)
	{
		Txt_UpgCostMetal->SetText(bIsMax ? FText::FromString(TEXT("MAX")) : FText::FromString(FString::Printf(TEXT("%d / %d"), ReqMetal, HaveMetal)));
		Txt_UpgCostMetal->SetColorAndOpacity(FSlateColor((bIsMax || HaveMetal >= ReqMetal) ? Col_CashGreen : Col_FadedRed));
	}
	if (Txt_UpgCostCash)
	{
		Txt_UpgCostCash->SetText(bIsMax ? FText::FromString(TEXT("MAX")) : FText::FromString(FString::Printf(TEXT("$%d"), ReqCash)));
		Txt_UpgCostCash->SetColorAndOpacity(FSlateColor((bIsMax || HaveCash >= ReqCash) ? Col_MustardGold : Col_FadedRed));
	}

	if (Btn_UpgAction)
	{
		Btn_UpgAction->SetIsEnabled(!bIsMax && bCanAfford);
	}
	if (Txt_UpgActionLabel)
	{
		Txt_UpgActionLabel->SetText(FText::FromString(bIsMax ? TEXT("MAKSIMUM SEVIYE") : (bCanAfford ? TEXT("YUKSELT") : TEXT("MALZEME EKSIK"))));
	}
}

void UWBP_MainHUDBase::HandleOpenUpgradesFromInvClicked()
{
	OpenUpgradeMenu();
}

void UWBP_MainHUDBase::HandleUpgradeCloseClicked()
{
	CloseUpgradeMenu();
}

void UWBP_MainHUDBase::HandleUpgradeTabItemsClicked()
{
	bUpgradeShowingCharTab = false;
	if (UpgradeItemColumnsRoot)     UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Visible);
	if (UpgradeCharPlaceholderRoot) UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UpgradePreviewStage)        UpgradePreviewStage->SetStageActive(true);
	RefreshUpgradeWorkbenchUI();
}

void UWBP_MainHUDBase::HandleUpgradeTabCharClicked()
{
	bUpgradeShowingCharTab = true;
	if (UpgradeItemColumnsRoot)     UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UpgradeCharPlaceholderRoot) UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Visible);
	if (UpgradePreviewStage)        UpgradePreviewStage->SetStageActive(false);
}

void UWBP_MainHUDBase::HandleUpgradeSelectTool0() { SelectUpgradeTool(0); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool1() { SelectUpgradeTool(1); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool2() { SelectUpgradeTool(2); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool3() { SelectUpgradeTool(3); }

void UWBP_MainHUDBase::HandleUpgradeActionClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			int32 HW = 0, HM = 0, HC = 0;
			if (Prisoner->CanAffordToolUpgrade(SelectedUpgradeTool, HW, HM, HC))
			{
				Prisoner->Server_UpgradeTool(SelectedUpgradeTool);
				if (UpgradePreviewStage)
				{
					// Immediately snap on the new tier's 3D attachment + trigger golden flash!
					const int32 PreviewNextLv = FMath::Min(Prisoner->GetToolLevel(SelectedUpgradeTool) + (Prisoner->HasAuthority() ? 0 : 1), ACH_Prisoner::MaxToolLevel);
					UpgradePreviewStage->UpdateToolUpgradeAttachments(SelectedUpgradeTool, PreviewNextLv);
					UpgradePreviewStage->TriggerUpgradeFlash();
				}
				RefreshUpgradeWorkbenchUI();
			}
		}
	}
}
