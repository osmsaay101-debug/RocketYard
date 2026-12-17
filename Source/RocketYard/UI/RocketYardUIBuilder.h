#pragma once

#include "CoreMinimal.h"
#include "Styling/SlateBrush.h"

class UBorder;
class UButton;
class UCanvasPanel;
class UCheckBox;
class UHorizontalBox;
class UProgressBar;
class UTextBlock;
class UVerticalBox;
class UWidgetTree;

struct FRocketYardUIBuilder
{
	static FSlateBrush MakeRoundedBrush(const FLinearColor& FillColor, const FLinearColor& OutlineColor, float CornerRadius = 8.f, float OutlineWidth = 1.5f);
	static UBorder* MakeDarkPanel(UWidgetTree* Tree, FName Name, const FLinearColor& Tint = FLinearColor(0.06f, 0.08f, 0.11f, 0.90f));
	static UTextBlock* MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize = 18, const FLinearColor& Color = FLinearColor::White);
	static UButton* MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor = FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	static void StyleButton(UButton* Btn, const FLinearColor& BgColor, const FLinearColor& OutlineColor = FLinearColor(1.f, 1.f, 1.f, 0.22f));
	static UProgressBar* MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent = 0.f);
	static UCheckBox* MakeCheckBox(UWidgetTree* Tree, FName Name, bool bDefaultChecked = false);
	static UVerticalBox* AddCenteredModal(UWidgetTree* Tree, const FVector2D& Size, UCanvasPanel** OutCanvas = nullptr);
	static void AddToVBox(UVerticalBox* Box, class UWidget* Child, float TopBottomPad = 6.f, EHorizontalAlignment HAlign = HAlign_Fill);
	/** Gives every TextBlock in Tree whose font object is missing the game's font (keeps size and outline).
	 *  The game font is created at run time, so a widget asset saved from MakeText loses it on save (G-13). */
	static int32 RepairMissingFonts(UWidgetTree* Tree);
	static UBorder* AddAnchoredPanel(UCanvasPanel* Canvas, UWidgetTree* Tree, FName Name, const FVector2D& AnchorMin, const FVector2D& AnchorMax, const FVector2D& Alignment, const FVector2D& Position, const FVector2D& Size, UVerticalBox** OutInnerVBox);
};
