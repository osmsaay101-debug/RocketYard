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

/** G-18: the shared look of the mini-game HUD and the mini-game windows: dark glass, a thin rim, one accent colour.
 *  Derived from the main HUD (warm cream text, rocket teal, mustard, cash green, faded red). */
namespace RYStyle
{
	inline const FLinearColor GlassFill   (0.018f, 0.024f, 0.032f, 0.90f);
	inline const FLinearColor GlassFillHi (0.040f, 0.050f, 0.064f, 0.92f);
	inline const FLinearColor GlassRim    (1.000f, 1.000f, 1.000f, 0.10f);
	inline const FLinearColor TrackFill   (0.000f, 0.000f, 0.000f, 0.45f);
	inline const FLinearColor TextMain    (0.95f, 0.93f, 0.87f, 1.f);
	inline const FLinearColor TextDim     (0.56f, 0.60f, 0.64f, 1.f);
	inline const FLinearColor Accent      (0.30f, 0.78f, 0.80f, 1.f);
	inline const FLinearColor Good        (0.35f, 0.86f, 0.48f, 1.f);
	inline const FLinearColor Warn        (0.95f, 0.66f, 0.16f, 1.f);
	inline const FLinearColor Bad         (0.92f, 0.30f, 0.24f, 1.f);
	inline const FLinearColor KeyCapFill  (0.085f, 0.095f, 0.11f, 0.95f);
	inline const FLinearColor KeyCapRim   (1.f, 1.f, 1.f, 0.28f);

	/** Same colour with another alpha */
	inline FLinearColor WithAlpha(const FLinearColor& C, float A) { return FLinearColor(C.R, C.G, C.B, A); }
}

struct FRocketYardUIBuilder
{
	static FSlateBrush MakeRoundedBrush(const FLinearColor& FillColor, const FLinearColor& OutlineColor, float CornerRadius = 8.f, float OutlineWidth = 1.5f);
	static UBorder* MakeDarkPanel(UWidgetTree* Tree, FName Name, const FLinearColor& Tint = FLinearColor(0.06f, 0.08f, 0.11f, 0.90f));
	static UTextBlock* MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize = 18, const FLinearColor& Color = FLinearColor::White);
	static UButton* MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor = FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	static void StyleButton(UButton* Btn, const FLinearColor& BgColor, const FLinearColor& OutlineColor = FLinearColor(1.f, 1.f, 1.f, 0.22f));
	static void ApplyCustomButtonTheme(UButton* Btn);
	static void ApplyCustomPanelTheme(UBorder* Panel);
	static UProgressBar* MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent = 0.f);
	static UCheckBox* MakeCheckBox(UWidgetTree* Tree, FName Name, bool bDefaultChecked = false);
	static UVerticalBox* AddCenteredModal(UWidgetTree* Tree, const FVector2D& Size, UCanvasPanel** OutCanvas = nullptr);
	static void AddToVBox(UVerticalBox* Box, class UWidget* Child, float TopBottomPad = 6.f, EHorizontalAlignment HAlign = HAlign_Fill);
	/** Gives every TextBlock in Tree whose font object is missing the game's font (keeps size and outline).
	 *  The game font is created at run time, so a widget asset saved from MakeText loses it on save (G-13). */
	static int32 RepairMissingFonts(UWidgetTree* Tree);
	// ---- G-18 glass style (new helpers; the ones above keep their look) ----

	/** Rounded dark glass with a thin rim */
	static UBorder* MakeGlassPanel(UWidgetTree* Tree, FName Name, const FLinearColor& RimColor = RYStyle::GlassRim, float CornerRadius = 10.f);
	/** A thin rounded strip in Color (the accent line at the top of a glass panel) */
	static UBorder* MakeAccentStrip(UWidgetTree* Tree, FName Name, const FLinearColor& Color, float Height = 3.f);
	/** Text in the game font with wider letter spacing, for titles in caps */
	static UTextBlock* MakeHeading(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize = 20, const FLinearColor& Color = RYStyle::TextMain);
	/** A key cap ("LMB", "E", "ESC") as a small rounded box; its text is "<Name>_Txt" */
	static UBorder* MakeKeyCap(UWidgetTree* Tree, FName Name, const FString& Key, bool bLit = false, const FLinearColor& Accent = RYStyle::Warn);
	/** Re-colours a key cap made by MakeKeyCap (Glow 0..1 brightens a lit cap) */
	static void SetKeyCapLit(UBorder* Cap, bool bLit, float Glow = 0.f, const FLinearColor& Accent = RYStyle::Warn);
	/** A flat rounded glass button with an accent rim; same widget names as MakeButton (label "<Name>_Label") */
	static UButton* MakeGlassButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& Accent = RYStyle::Accent);
	static void StyleGlassButton(UButton* Btn, const FLinearColor& Accent = RYStyle::Accent);
	/** Rounded track and fill for a progress bar */
	static void StyleGlassProgressBar(UProgressBar* Bar, const FLinearColor& FillColor);
	/** Like AddCenteredModal (same "RootCanvas" / "ModalPanel" names), but a glass panel with an accent strip on top;
	 *  returns the content box */
	static UVerticalBox* AddCenteredGlassModal(UWidgetTree* Tree, const FVector2D& Size, const FLinearColor& Accent = RYStyle::Accent, UCanvasPanel** OutCanvas = nullptr);

	static UBorder* AddAnchoredPanel(UCanvasPanel* Canvas, UWidgetTree* Tree, FName Name, const FVector2D& AnchorMin, const FVector2D& AnchorMax, const FVector2D& Alignment, const FVector2D& Position, const FVector2D& Size, UVerticalBox** OutInnerVBox);
};
