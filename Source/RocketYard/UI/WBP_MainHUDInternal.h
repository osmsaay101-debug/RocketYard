#pragma once

// Shared by the WBP_MainHUD*.cpp files (F2-01). Everything here used to sit at the top of WBP_MainHUDBase.cpp.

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
#include "WorkStations/TunnelMine.h"

namespace RYMainHUD
{
	// G-93: the HUD's names for the shared colours (RYStyle)
	inline const FLinearColor Col_SteelRim     = RYStyle::BtnFill;
	inline const FLinearColor Col_MustardGold  = RYStyle::Warn;
	inline const FLinearColor Col_FadedRed     = RYStyle::Bad;
	inline const FLinearColor Col_ScrapOrange  = RYStyle::Accent;
	inline const FLinearColor Col_WarmCream    = RYStyle::TextMain;
	inline const FLinearColor Col_SoftSilver   = RYStyle::TextDim;
	inline const FLinearColor Col_CashGreen    = RYStyle::Good;

	inline UTexture2D* LoadUITex(const TCHAR* AssetPath)
	{
		return LoadObject<UTexture2D>(nullptr, AssetPath);
	}

	inline UImage* MakeTexImage(UWidgetTree* Tree, const FName Name, UTexture2D* Tex, FVector2D Size = FVector2D(64.f, 64.f))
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

	/** The background of a HUD panel */
	inline UImage* MakePanelBg(UWidgetTree* Tree, const FName Name, const FLinearColor& Rim = RYStyle::GlassRim)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		Img->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::GlassFill, Rim, 12.f, 1.5f));
		return Img;
	}

	/** A square for an item or a tool; the chosen one has the accent rim */
	inline FSlateBrush MakeSlotBrush(bool bActive = false)
	{
		return FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::GlassFill, bActive ? RYStyle::Accent : RYStyle::GlassRim, 10.f, bActive ? 2.5f : 1.5f);
	}
	inline UImage* MakeSlotBg(UWidgetTree* Tree, const FName Name, bool bActive = false)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		Img->SetBrush(MakeSlotBrush(bActive));
		return Img;
	}
}

using namespace RYMainHUD;
