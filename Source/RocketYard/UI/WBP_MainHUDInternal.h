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
	inline const FLinearColor Col_ScrapBg      (0.09f, 0.08f, 0.07f, 0.94f);
	inline const FLinearColor Col_ScrapCard    (0.13f, 0.11f, 0.09f, 0.96f);
	inline const FLinearColor Col_SteelRim     (0.43f, 0.46f, 0.48f, 1.00f);
	inline const FLinearColor Col_RocketTeal   (0.24f, 0.61f, 0.58f, 1.00f);
	inline const FLinearColor Col_MustardGold  (0.89f, 0.72f, 0.18f, 1.00f);
	inline const FLinearColor Col_FadedRed     (0.78f, 0.20f, 0.16f, 1.00f);
	inline const FLinearColor Col_ScrapOrange  (0.85f, 0.42f, 0.15f, 1.00f);
	inline const FLinearColor Col_WarmCream    (0.95f, 0.93f, 0.87f, 1.00f);
	inline const FLinearColor Col_SoftSilver   (0.76f, 0.80f, 0.82f, 1.00f);
	inline const FLinearColor Col_CashGreen    (0.35f, 0.86f, 0.48f, 1.00f);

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

	inline FLinearColor SRGB(uint8 R, uint8 G, uint8 B, uint8 A = 255)
	{
		return FLinearColor::FromSRGBColor(FColor(R, G, B, A));
	}

	inline FSlateBrush MakeC2TileBrush(const FLinearColor& FillCol, const FLinearColor& BorderCol, float Radius = 4.f, float BorderW = 1.f)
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
	}
}

using namespace RYMainHUD;
