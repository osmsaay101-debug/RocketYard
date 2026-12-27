#pragma once

#include "CoreMinimal.h"
#include "Fonts/SlateFontInfo.h"
#include "Styling/SlateBrush.h"

class UBorder;
class UButton;
class UCanvasPanel;
class UCheckBox;
class UEditableTextBox;
class UHorizontalBox;
class UProgressBar;
class USizeBox;
class UTextBlock;
class UVerticalBox;
class UWidgetTree;

/** G-215: the panels, rows and buttons are painted tin now (RYKit); the colours below still say which. */
/** G-93: the one look of every screen, taken from the settings window: dark slate panels with a thin rim, flat rounded
 *  buttons, an orange accent. A screen names its colours from here and never writes its own. */
namespace RYStyle
{
	inline FLinearColor FromSRGB(uint8 R, uint8 G, uint8 B, uint8 A = 255) { return FLinearColor::FromSRGBColor(FColor(R, G, B, A)); }

	// surfaces
	inline const FLinearColor PanelFill   = FromSRGB(22, 27, 34, 248);   // a window
	inline const FLinearColor GlassFill   = FromSRGB(22, 27, 34, 222);   // a panel over the running game
	inline const FLinearColor GlassFillHi = FromSRGB(34, 41, 51, 235);   // a card or a row on a panel
	inline const FLinearColor GlassRim    = FromSRGB(70, 82, 98);
	inline const FLinearColor TrackFill   = FromSRGB(12, 15, 20, 215);   // the empty part of a bar
	inline const FLinearColor Dim         (0.f, 0.f, 0.f, 0.62f);        // over the game behind a window
	// buttons
	inline const FLinearColor BtnFill     = FromSRGB(48, 58, 72);
	inline const FLinearColor Accent      = FromSRGB(255, 106, 26);      // the main button, the chosen tab
	inline const FLinearColor GoodFill    = FromSRGB(52, 140, 86);
	inline const FLinearColor BadFill     = FromSRGB(150, 52, 52);
	// texts, bars and signs
	inline const FLinearColor TextMain    = FromSRGB(241, 245, 249);
	inline const FLinearColor TextDim     = FromSRGB(160, 172, 188);
	inline const FLinearColor Good        = FromSRGB(92, 200, 130);
	inline const FLinearColor Warn        = FromSRGB(255, 196, 92);      // also numbers and values
	inline const FLinearColor Bad         = FromSRGB(232, 92, 80);
	inline const FLinearColor Air         = FromSRGB(104, 178, 224);     // the air under water
	inline const FLinearColor KeyCapFill  = BtnFill;
	inline const FLinearColor KeyCapRim   (1.f, 1.f, 1.f, 0.15f);

	/** Same colour with another alpha */
	inline FLinearColor WithAlpha(const FLinearColor& C, float A) { return FLinearColor(C.R, C.G, C.B, A); }
}

/** G-97: the parts of a menu window (settings, lobby, saved games) made by FRocketYardUIBuilder::AddWindow */
struct FRYWindow
{
	UBorder* Dim = nullptr;       // the screen behind it
	USizeBox* Frame = nullptr;
	UVerticalBox* Main = nullptr; // under the title
	UButton* CloseX = nullptr;
};

struct FRocketYardUIBuilder
{
	/** A menu window as the settings have it: the screen behind it dimmed, the title and an X at the top. Its widgets are
	 *  "<Prefix>Dim", "<Prefix>PanelSize", "<Prefix>Panel", "<Prefix>Main", "Txt_<Prefix>Title" and "Btn_<Prefix>CloseX" */
	static FRYWindow AddWindow(UWidgetTree* Tree, UCanvasPanel* Canvas, const FString& Prefix, const FString& Title, const FVector2D& Size, int32 ZOrder = 0);
	/** The row of buttons at the bottom of a window; the first button added with bFillSpace pushes the others to the right */
	static UHorizontalBox* AddFooter(UWidgetTree* Tree, UVerticalBox* Main, FName Name);
	static UButton* AddFooterButton(UWidgetTree* Tree, UHorizontalBox* Footer, FName Name, const FString& Label, const FLinearColor& Fill, bool bFillSpace = false);
	/** A card with a label on the left; the controls go into the returned box, 40 high */
	static UHorizontalBox* AddRow(UWidgetTree* Tree, UVerticalBox* Page, FName Name, const FString& Label, float ControlWidth);
	/** A small dim title over some rows */
	static UTextBlock* AddSectionTitle(UWidgetTree* Tree, UVerticalBox* Page, FName Name, const FString& Title);
	/** A button with one line of text that takes its size from its row */
	static UButton* MakeFlatButton(UWidgetTree* Tree, FName Name, const FString& Label, int32 FontSize, const FLinearColor& Fill);
	/** A box to type in */
	static UEditableTextBox* MakeEditBox(UWidgetTree* Tree, FName Name, const FString& Hint, int32 FontSize = 14);

	static FSlateBrush MakeRoundedBrush(const FLinearColor& FillColor, const FLinearColor& OutlineColor, float CornerRadius = 8.f, float OutlineWidth = 1.5f);
	/** A window: solid slate, thin rim, round corners */
	static UBorder* MakeDarkPanel(UWidgetTree* Tree, FName Name);
	/** A card or a row on a window */
	static UBorder* MakeCard(UWidgetTree* Tree, FName Name);
	static UTextBlock* MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize = 18, const FLinearColor& Color = FLinearColor::White);
	/** The font of every text on the screens */
	static FSlateFontInfo GameFont(int32 Size);
	/** A flat rounded button; Fill is one of the button colours of RYStyle. Its label is "<Name>_Label" */
	static UButton* MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& Fill = RYStyle::BtnFill, int32 FontSize = 15);
	static void StyleButton(UButton* Btn, const FLinearColor& Fill = RYStyle::BtnFill, float Radius = 8.f);
	static void StylePanel(UBorder* Panel);
	static UProgressBar* MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent = 0.f);
	static UCheckBox* MakeCheckBox(UWidgetTree* Tree, FName Name, bool bDefaultChecked = false);
	/** A window in the middle of the screen ("RootCanvas" / "ModalPanel"), the game behind it dimmed; returns its content box */
	static UVerticalBox* AddCenteredModal(UWidgetTree* Tree, const FVector2D& Size, UCanvasPanel** OutCanvas = nullptr);
	static void AddToVBox(UVerticalBox* Box, class UWidget* Child, float TopBottomPad = 6.f, EHorizontalAlignment HAlign = HAlign_Fill);
	/** Gives every TextBlock in Tree whose font object is missing the game's font (keeps size and outline).
	 *  The game font is created at run time, so a widget asset saved from MakeText loses it on save (G-13). */
	static int32 RepairMissingFonts(UWidgetTree* Tree);
	/** Rounded dark glass with a thin rim */
	static UBorder* MakeGlassPanel(UWidgetTree* Tree, FName Name, const FLinearColor& RimColor = RYStyle::GlassRim, float CornerRadius = 10.f);
	/** A thin rounded strip in Color (the accent line at the top of a glass panel) */
	static UBorder* MakeAccentStrip(UWidgetTree* Tree, FName Name, const FLinearColor& Color, float Height = 3.f);
	/** A title on one line */
	static UTextBlock* MakeHeading(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize = 20, const FLinearColor& Color = RYStyle::TextMain);
	/** A key cap ("LMB", "E", "ESC") as a small rounded box; its text is "<Name>_Txt" */
	static UBorder* MakeKeyCap(UWidgetTree* Tree, FName Name, const FString& Key, bool bLit = false, const FLinearColor& Accent = RYStyle::Warn);
	/** Re-colours a key cap made by MakeKeyCap (Glow 0..1 brightens a lit cap) */
	static void SetKeyCapLit(UBorder* Cap, bool bLit, float Glow = 0.f, const FLinearColor& Accent = RYStyle::Warn);

	static UBorder* AddAnchoredPanel(UCanvasPanel* Canvas, UWidgetTree* Tree, FName Name, const FVector2D& AnchorMin, const FVector2D& AnchorMax, const FVector2D& Alignment, const FVector2D& Position, const FVector2D& Size, UVerticalBox** OutInnerVBox);
};
