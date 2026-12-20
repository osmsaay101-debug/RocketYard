#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Font.h"
#include "Engine/FontFace.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"

namespace
{
	UTexture2D* LoadUIThemeTex(const TCHAR* AssetPath)
	{
		return LoadObject<UTexture2D>(nullptr, AssetPath);
	}

	UFont* GetRocketYardBoldFont()
	{
		static TWeakObjectPtr<UFont> CachedFont;
		if (CachedFont.IsValid())
		{
			return CachedFont.Get();
		}

		// Custom game font: Montserrat SemiBold (fallback Bold / Regular)
		UFontFace* Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Fonts/Montserrat-SemiBold.Montserrat-SemiBold"));
		if (!Face)
		{
			Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Fonts/Montserrat-Bold.Montserrat-Bold"));
		}
		if (!Face)
		{
			Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Fonts/Montserrat-Regular.Montserrat-Regular"));
		}
		if (Face)
		{
			UFont* RuntimeFont = NewObject<UFont>(GetTransientPackage(), TEXT("RocketYardRuntimeCleanFont"));
			if (RuntimeFont)
			{
				RuntimeFont->FontCacheType = EFontCacheType::Runtime;
				FCompositeFont& CompFont = RuntimeFont->GetMutableInternalCompositeFont();
				CompFont.DefaultTypeface.Fonts.Empty();
				FTypefaceEntry Entry(FName(TEXT("Regular")));
				Entry.Font = FFontData(Face);
				CompFont.DefaultTypeface.Fonts.Add(Entry);
				RuntimeFont->AddToRoot();
				CachedFont = RuntimeFont;
				return RuntimeFont;
			}
		}
		return nullptr;
	}

	FSlateBrush MakeSleekRoundedBrush(const FLinearColor& FillCol, const FLinearColor& BorderCol, float CornerRad = 4.f, float BorderWidth = 1.f)
	{
		FSlateBrush Brush;
		Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
		Brush.TintColor = FSlateColor(FillCol);
		Brush.OutlineSettings.CornerRadii = FVector4(CornerRad, CornerRad, CornerRad, CornerRad);
		Brush.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
		Brush.OutlineSettings.Width = BorderWidth;
		Brush.OutlineSettings.Color = FSlateColor(BorderCol);
		Brush.OutlineSettings.bUseBrushTransparency = false;
		return Brush;
	}

	FSlateBrush MakeNineSliceBrush(UTexture2D* Tex, const FMargin& Margin, const FLinearColor& Tint = FLinearColor::White)
	{
		FSlateBrush Brush;
		if (Tex)
		{
			Brush.SetResourceObject(Tex);
			Brush.DrawAs = ESlateBrushDrawType::Box;
			Brush.Margin = Margin;
			Brush.ImageSize = FVector2D(Tex->GetSizeX(), Tex->GetSizeY());
			Brush.TintColor = FSlateColor(Tint);
		}
		else
		{
			Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
			Brush.TintColor = FSlateColor(Tint);
		}
		return Brush;
	}
}

UBorder* FRocketYardUIBuilder::MakeDarkPanel(UWidgetTree* Tree, FName Name, const FLinearColor& Tint)
{
	UBorder* Panel = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	if (UTexture2D* PanelTex = LoadUIThemeTex(TEXT("/Game/UI/CustomButtons/T_Btn_PanelLarge.T_Btn_PanelLarge")))
	{
		FSlateBrush B = MakeNineSliceBrush(PanelTex, FMargin(0.06f, 0.08f), FLinearColor::White);
		B.ImageSize = FVector2D(120.f, 75.f);
		Panel->SetBrush(B);
		Panel->SetBrushColor(FLinearColor::White);
	}
	else
	{
		Panel->SetBrushColor(Tint);
	}
	Panel->SetPadding(FMargin(22.f, 20.f, 22.f, 18.f));
	return Panel;
}

UTextBlock* FRocketYardUIBuilder::MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Txt->SetText(FText::FromString(InitialText));
	Txt->SetColorAndOpacity(FSlateColor(Color));
	Txt->SetAutoWrapText(true);
	Txt->SetShadowOffset(FVector2D(1.0f, 1.2f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.0f, 0.0f, 0.0f, 0.72f));

	FSlateFontInfo FontInfo = Txt->GetFont();
	if (UFont* CustomFont = GetRocketYardBoldFont())
	{
		FontInfo.FontObject = CustomFont;
		FontInfo.TypefaceFontName = FName(TEXT("Regular"));
	}
	else
	{
		FontInfo.TypefaceFontName = FName(TEXT("Bold"));
	}
	FontInfo.Size = FontSize;
	FontInfo.OutlineSettings.OutlineSize = 0;
	Txt->SetFont(FontInfo);
	return Txt;
}

int32 FRocketYardUIBuilder::RepairMissingFonts(UWidgetTree* Tree)
{
	UFont* GameFont = GetRocketYardBoldFont();
	if (!Tree || !GameFont)
	{
		return 0;
	}
	int32 Repaired = 0;
	Tree->ForEachWidget([&](UWidget* W)
	{
		UTextBlock* Txt = Cast<UTextBlock>(W);
		if (Txt && !Txt->GetFont().FontObject)
		{
			FSlateFontInfo FontInfo = Txt->GetFont();
			FontInfo.FontObject = GameFont;
			FontInfo.TypefaceFontName = FName(TEXT("Regular"));
			Txt->SetFont(FontInfo);
			++Repaired;
		}
	});
	return Repaired;
}

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);

	FButtonStyle Style = Btn->GetStyle();
	if (UTexture2D* BtnTex = LoadUIThemeTex(TEXT("/Game/UI/CustomButtons/T_Btn_Wide.T_Btn_Wide")))
	{
		FSlateBrush Norm = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor::White);
		Norm.ImageSize = FVector2D(128.f, 44.f);
		FSlateBrush Hov = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor(1.18f, 1.18f, 1.18f, 1.f));
		Hov.ImageSize = FVector2D(128.f, 44.f);
		FSlateBrush Prs = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor(0.82f, 0.82f, 0.82f, 1.f));
		Prs.ImageSize = FVector2D(128.f, 44.f);
		Style.SetNormal(Norm);
		Style.SetHovered(Hov);
		Style.SetPressed(Prs);
	}
	else
	{
		const FLinearColor NormalFill = FLinearColor::FromSRGBColor(FColor(38, 42, 46, 240));
		const FLinearColor HoverFill  = FLinearColor::FromSRGBColor(FColor(58, 54, 46, 250));
		const FLinearColor PressFill  = FLinearColor::FromSRGBColor(FColor(28, 30, 34, 245));
		const FLinearColor RimNormal  = FLinearColor::FromSRGBColor(FColor(110, 102, 86, 220));
		const FLinearColor RimHover   = FLinearColor::FromSRGBColor(FColor(218, 172, 68, 255));
		Style.SetNormal(MakeSleekRoundedBrush(NormalFill, RimNormal, 4.f, 1.2f));
		Style.SetHovered(MakeSleekRoundedBrush(HoverFill, RimHover, 4.f, 1.5f));
		Style.SetPressed(MakeSleekRoundedBrush(PressFill, RimNormal, 4.f, 1.2f));
	}
	Style.SetNormalPadding(FMargin(14.f, 7.f));
	Style.SetPressedPadding(FMargin(14.f, 8.f, 14.f, 6.f));
	Btn->SetStyle(Style);
	Btn->SetBackgroundColor(FLinearColor::White);

	const FName LabelName(*FString::Printf(TEXT("%s_Label"), *Name.ToString()));
	UTextBlock* LabelWidget = MakeText(Tree, LabelName, Label, 15, FLinearColor::FromSRGBColor(FColor(242, 236, 222, 255)));
	LabelWidget->SetJustification(ETextJustify::Center);

	if (UButtonSlot* BtnSlot = Cast<UButtonSlot>(Btn->AddChild(LabelWidget)))
	{
		BtnSlot->SetPadding(FMargin(16.f, 9.f));
		BtnSlot->SetHorizontalAlignment(HAlign_Center);
		BtnSlot->SetVerticalAlignment(VAlign_Center);
	}
	return Btn;
}

UProgressBar* FRocketYardUIBuilder::MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent)
{
	UProgressBar* Bar = Tree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(), Name);
	if (UTexture2D* BarTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/T_UI_ScrapBarBg.T_UI_ScrapBarBg")))
	{
		FProgressBarStyle BarStyle = Bar->GetWidgetStyle();
		BarStyle.BackgroundImage = MakeNineSliceBrush(BarTex, FMargin(0.10f, 0.25f), FLinearColor::White);
		Bar->SetWidgetStyle(BarStyle);
	}
	Bar->SetFillColorAndOpacity(FillColor);
	Bar->SetPercent(InitialPercent);
	return Bar;
}

UCheckBox* FRocketYardUIBuilder::MakeCheckBox(UWidgetTree* Tree, FName Name, bool bDefaultChecked)
{
	UCheckBox* Chk = Tree->ConstructWidget<UCheckBox>(UCheckBox::StaticClass(), Name);
	Chk->SetIsChecked(bDefaultChecked);
	return Chk;
}

UVerticalBox* FRocketYardUIBuilder::AddCenteredModal(UWidgetTree* Tree, const FVector2D& Size, UCanvasPanel** OutCanvas)
{
	if (!Tree)
	{
		return nullptr;
	}

	UCanvasPanel* Canvas = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
	Tree->RootWidget = Canvas;
	if (OutCanvas)
	{
		*OutCanvas = Canvas;
	}

	UVerticalBox* InnerVBox = nullptr;
	AddAnchoredPanel(
		Canvas,
		Tree,
		TEXT("ModalPanel"),
		FVector2D(0.5f, 0.5f),
		FVector2D(0.5f, 0.5f),
		FVector2D(0.5f, 0.5f),
		FVector2D(0.f, 0.f),
		Size,
		&InnerVBox);
	return InnerVBox;
}

void FRocketYardUIBuilder::AddToVBox(UVerticalBox* Box, UWidget* Child, float TopBottomPad, EHorizontalAlignment HAlign)
{
	if (!Box || !Child)
	{
		return;
	}

	if (UVerticalBoxSlot* VSlot = Box->AddChildToVerticalBox(Child))
	{
		VSlot->SetPadding(FMargin(0.f, TopBottomPad));
		VSlot->SetHorizontalAlignment(HAlign);
	}
}

UBorder* FRocketYardUIBuilder::AddAnchoredPanel(
	UCanvasPanel* Canvas,
	UWidgetTree* Tree,
	FName Name,
	const FVector2D& AnchorMin,
	const FVector2D& AnchorMax,
	const FVector2D& Alignment,
	const FVector2D& Position,
	const FVector2D& Size,
	UVerticalBox** OutInnerVBox)
{
	UBorder* Panel = MakeDarkPanel(Tree, Name);
	const FName BoxName(*FString::Printf(TEXT("%s_VBox"), *Name.ToString()));
	UVerticalBox* VBox = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), BoxName);
	Panel->SetContent(VBox);

	if (UCanvasPanelSlot* CSlot = Canvas->AddChildToCanvas(Panel))
	{
		CSlot->SetAnchors(FAnchors(AnchorMin.X, AnchorMin.Y, AnchorMax.X, AnchorMax.Y));
		CSlot->SetAlignment(Alignment);
		CSlot->SetPosition(Position);
		CSlot->SetSize(Size);
	}

	if (OutInnerVBox)
	{
		*OutInnerVBox = VBox;
	}
	return Panel;
}

FSlateBrush FRocketYardUIBuilder::MakeRoundedBrush(const FLinearColor& FillColor, const FLinearColor& OutlineColor, float CornerRadius, float OutlineWidth)
{
	FSlateBrush Brush;
	Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
	Brush.TintColor = FSlateColor(FillColor);
	Brush.OutlineSettings.CornerRadii = FVector4(CornerRadius, CornerRadius, CornerRadius, CornerRadius);
	Brush.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
	Brush.OutlineSettings.Color = FSlateColor(OutlineColor);
	Brush.OutlineSettings.Width = OutlineWidth;
	return Brush;
}

void FRocketYardUIBuilder::StyleButton(UButton* Btn, const FLinearColor& BgColor, const FLinearColor& OutlineColor)
{
	if (!Btn)
	{
		return;
	}
	FButtonStyle Style = Btn->GetStyle();
	const FLinearColor HoverCol(
		FMath::Clamp(BgColor.R * 1.18f, 0.f, 1.f),
		FMath::Clamp(BgColor.G * 1.18f, 0.f, 1.f),
		FMath::Clamp(BgColor.B * 1.18f, 0.f, 1.f),
		BgColor.A);
	const FLinearColor PressCol(BgColor.R * 0.80f, BgColor.G * 0.80f, BgColor.B * 0.80f, BgColor.A);
	Style.Normal = MakeRoundedBrush(BgColor, OutlineColor, 7.f, 1.5f);
	Style.Hovered = MakeRoundedBrush(HoverCol, FLinearColor(1.f, 0.85f, 0.45f, 0.9f), 7.f, 2.f);
	Style.Pressed = MakeRoundedBrush(PressCol, FLinearColor(1.f, 0.72f, 0.25f, 1.f), 7.f, 1.5f);
	Btn->SetStyle(Style);
}

// ---------------------------------------------------------------- G-18 glass style

UBorder* FRocketYardUIBuilder::MakeGlassPanel(UWidgetTree* Tree, FName Name, const FLinearColor& RimColor, float CornerRadius)
{
	UBorder* Panel = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Panel->SetBrush(MakeRoundedBrush(RYStyle::GlassFill, RimColor, CornerRadius, 1.f));
	Panel->SetBrushColor(FLinearColor::White);
	Panel->SetPadding(FMargin(0.f));
	return Panel;
}

UBorder* FRocketYardUIBuilder::MakeAccentStrip(UWidgetTree* Tree, FName Name, const FLinearColor& Color, float Height)
{
	UBorder* Strip = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	FSlateBrush B = MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, Height * 0.5f, 0.f);
	B.ImageSize = FVector2D(8.f, Height);
	Strip->SetBrush(B);
	Strip->SetBrushColor(Color);
	Strip->SetPadding(FMargin(0.f, Height * 0.5f));
	return Strip;
}

UTextBlock* FRocketYardUIBuilder::MakeHeading(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = MakeText(Tree, Name, InitialText, FontSize, Color);
	Txt->SetAutoWrapText(false);
	FSlateFontInfo Font = Txt->GetFont();
	Font.LetterSpacing = 90;
	Txt->SetFont(Font);
	Txt->SetShadowOffset(FVector2D(0.f, 1.5f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.55f));
	return Txt;
}

UBorder* FRocketYardUIBuilder::MakeKeyCap(UWidgetTree* Tree, FName Name, const FString& Key, bool bLit, const FLinearColor& Accent)
{
	UBorder* Cap = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Cap->SetPadding(FMargin(7.f, 1.f, 7.f, 2.f));
	Cap->SetHorizontalAlignment(HAlign_Center);
	Cap->SetVerticalAlignment(VAlign_Center);
	UTextBlock* Txt = MakeText(Tree, *FString::Printf(TEXT("%s_Txt"), *Name.ToString()), Key, 12, RYStyle::TextMain);
	Txt->SetAutoWrapText(false);
	Txt->SetJustification(ETextJustify::Center);
	Txt->SetShadowOffset(FVector2D::ZeroVector);
	Cap->SetContent(Txt);
	SetKeyCapLit(Cap, bLit, 0.f, Accent);
	return Cap;
}

void FRocketYardUIBuilder::SetKeyCapLit(UBorder* Cap, bool bLit, float Glow, const FLinearColor& Accent)
{
	if (!Cap)
	{
		return;
	}
	const float G = FMath::Clamp(Glow, 0.f, 1.f);
	const FLinearColor Fill = bLit ? FMath::Lerp(Accent * 0.80f, Accent, G) : RYStyle::KeyCapFill;
	const FLinearColor Rim = bLit ? FLinearColor(1.f, 0.95f, 0.80f, 0.45f + 0.5f * G) : RYStyle::KeyCapRim;
	FSlateBrush B = MakeRoundedBrush(RYStyle::WithAlpha(Fill, 1.f), Rim, 5.f, 1.f);
	// a key cap has a darker bottom lip: the outline is thicker at the bottom by drawing it 1.5 px wide
	B.OutlineSettings.Width = bLit ? 1.5f : 1.f;
	Cap->SetBrush(B);
	Cap->SetBrushColor(FLinearColor::White);
	if (UTextBlock* Txt = Cast<UTextBlock>(Cap->GetContent()))
	{
		Txt->SetColorAndOpacity(FSlateColor(bLit ? FLinearColor(0.07f, 0.06f, 0.04f, 1.f) : RYStyle::TextMain));
	}
}

void FRocketYardUIBuilder::StyleGlassButton(UButton* Btn, const FLinearColor& Accent)
=======
void FRocketYardUIBuilder::ApplyCustomButtonTheme(UButton* Btn)
>>>>>>> 89ae928 (UI: unify AdminPanel buttons with custom theme, resize BlackMarket modal, narrow HUD bar tracks)
{
	if (!Btn)
	{
		return;
	}
<<<<<<< HEAD
	FButtonStyle Style = Btn->GetStyle();
	const FLinearColor Base = RYStyle::GlassFillHi;
	const FLinearColor Hover(
		FMath::Lerp(Base.R, Accent.R, 0.22f),
		FMath::Lerp(Base.G, Accent.G, 0.22f),
		FMath::Lerp(Base.B, Accent.B, 0.22f),
		0.95f);
	const FLinearColor Press(
		FMath::Lerp(Base.R, Accent.R, 0.35f),
		FMath::Lerp(Base.G, Accent.G, 0.35f),
		FMath::Lerp(Base.B, Accent.B, 0.35f),
		0.98f);
	Style.SetNormal(MakeRoundedBrush(Base, RYStyle::WithAlpha(Accent, 0.55f), 6.f, 1.f));
	Style.SetHovered(MakeRoundedBrush(Hover, RYStyle::WithAlpha(Accent, 0.95f), 6.f, 1.5f));
	Style.SetPressed(MakeRoundedBrush(Press, Accent, 6.f, 1.5f));
	Style.SetDisabled(MakeRoundedBrush(RYStyle::WithAlpha(Base, 0.6f), RYStyle::GlassRim, 6.f, 1.f));
	Style.SetNormalPadding(FMargin(14.f, 6.f));
	Style.SetPressedPadding(FMargin(14.f, 7.f, 14.f, 5.f));
	Btn->SetStyle(Style);
	Btn->SetBackgroundColor(FLinearColor::White);
}

UButton* FRocketYardUIBuilder::MakeGlassButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& Accent)
{
	UButton* Btn = MakeButton(Tree, Name, Label);
	StyleGlassButton(Btn, Accent);
	if (UTextBlock* Txt = Cast<UTextBlock>(Btn->GetContent()))
	{
		Txt->SetColorAndOpacity(FSlateColor(RYStyle::TextMain));
		Txt->SetShadowOffset(FVector2D(0.f, 1.f));
		FSlateFontInfo Font = Txt->GetFont();
		Font.LetterSpacing = 40;
		Txt->SetFont(Font);
	}
	return Btn;
}

void FRocketYardUIBuilder::StyleGlassProgressBar(UProgressBar* Bar, const FLinearColor& FillColor)
{
	if (!Bar)
	{
		return;
	}
	FProgressBarStyle S = Bar->GetWidgetStyle();
	S.BackgroundImage = MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 4.f, 1.f);
	S.FillImage = MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 4.f, 0.f);
	S.MarqueeImage = S.FillImage;
	Bar->SetWidgetStyle(S);
	Bar->SetFillColorAndOpacity(FillColor);
}

UVerticalBox* FRocketYardUIBuilder::AddCenteredGlassModal(UWidgetTree* Tree, const FVector2D& Size, const FLinearColor& Accent, UCanvasPanel** OutCanvas)
{
	if (!Tree)
	{
		return nullptr;
	}
	UCanvasPanel* Canvas = Tree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
	Tree->RootWidget = Canvas;
	if (OutCanvas)
	{
		*OutCanvas = Canvas;
	}

	UBorder* Panel = MakeGlassPanel(Tree, TEXT("ModalPanel"), RYStyle::WithAlpha(Accent, 0.30f), 12.f);
	UVerticalBox* Outer = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ModalPanel_Outer"));
	Panel->SetContent(Outer);
	if (UVerticalBoxSlot* StripSlot = Outer->AddChildToVerticalBox(MakeAccentStrip(Tree, TEXT("ModalPanel_Strip"), Accent, 3.f)))
	{
		StripSlot->SetPadding(FMargin(18.f, 0.f, 18.f, 0.f));
		StripSlot->SetHorizontalAlignment(HAlign_Fill);
	}
	UVerticalBox* VBox = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ModalPanel_VBox"));
	if (UVerticalBoxSlot* BodySlot = Outer->AddChildToVerticalBox(VBox))
	{
		BodySlot->SetPadding(FMargin(26.f, 18.f, 26.f, 20.f));
		BodySlot->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	if (UCanvasPanelSlot* CSlot = Canvas->AddChildToCanvas(Panel))
	{
		CSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		CSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		CSlot->SetPosition(FVector2D::ZeroVector);
		CSlot->SetSize(Size);
	}
	return VBox;
}

void FRocketYardUIBuilder::ApplyCustomButtonTheme(UButton* Btn)
{
	if (!Btn)
	{
		return;
	}
	if (UTexture2D* BtnTex = LoadUIThemeTex(TEXT("/Game/UI/CustomButtons/T_Btn_Wide.T_Btn_Wide")))
	{
		FButtonStyle Style = Btn->GetStyle();
		FSlateBrush Norm = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor::White);
		Norm.ImageSize = FVector2D(128.f, 44.f);
		FSlateBrush Hov = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor(1.18f, 1.18f, 1.18f, 1.f));
		Hov.ImageSize = FVector2D(128.f, 44.f);
		FSlateBrush Prs = MakeNineSliceBrush(BtnTex, FMargin(0.04f, 0.25f), FLinearColor(0.82f, 0.82f, 0.82f, 1.f));
		Prs.ImageSize = FVector2D(128.f, 44.f);
		Style.SetNormal(Norm);
		Style.SetHovered(Hov);
		Style.SetPressed(Prs);
		Style.SetNormalPadding(FMargin(14.f, 7.f));
		Style.SetPressedPadding(FMargin(14.f, 8.f, 14.f, 6.f));
		Btn->SetStyle(Style);
		Btn->SetBackgroundColor(FLinearColor::White);
	}
}

void FRocketYardUIBuilder::ApplyCustomPanelTheme(UBorder* Panel)
{
	if (!Panel)
	{
		return;
	}
	if (UTexture2D* PanelTex = LoadUIThemeTex(TEXT("/Game/UI/CustomButtons/T_Btn_PanelLarge.T_Btn_PanelLarge")))
	{
		FSlateBrush B = MakeNineSliceBrush(PanelTex, FMargin(0.06f, 0.08f), FLinearColor::White);
		B.ImageSize = FVector2D(120.f, 75.f);
		Panel->SetBrush(B);
		Panel->SetBrushColor(FLinearColor::White);
	}
}
