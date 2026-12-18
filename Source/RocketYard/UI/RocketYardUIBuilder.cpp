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

		// Prefer sleek condensed Concept 2 font (BarlowCondensed-SemiBold), fallback to RussoOne
		UFontFace* Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Theme/ConceptC/Fonts/FF_RocketYard_Clean.FF_RocketYard_Clean"));
		if (!Face)
		{
			Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Theme/ConceptC/Fonts/FF_RocketYard_Bold.FF_RocketYard_Bold"));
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
	if (UTexture2D* PanelTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_PanelFrame.T_UI_IB_PanelFrame")))
	{
		FSlateBrush B = MakeNineSliceBrush(PanelTex, FMargin(0.18f, 0.24f), FLinearColor::White);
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
	if (UTexture2D* BtnTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/IronBrass/T_UI_IB_HeaderSteel.T_UI_IB_HeaderSteel")))
	{
		FSlateBrush Norm = MakeNineSliceBrush(BtnTex, FMargin(0.12f, 0.22f), FLinearColor::FromSRGBColor(FColor(215, 212, 204, 255)));
		Norm.ImageSize = FVector2D(128.f, 40.f);
		FSlateBrush Hov = MakeNineSliceBrush(BtnTex, FMargin(0.12f, 0.22f), FLinearColor::FromSRGBColor(FColor(255, 224, 152, 255)));
		Hov.ImageSize = FVector2D(128.f, 40.f);
		FSlateBrush Prs = MakeNineSliceBrush(BtnTex, FMargin(0.12f, 0.22f), FLinearColor::FromSRGBColor(FColor(168, 152, 124, 255)));
		Prs.ImageSize = FVector2D(128.f, 40.f);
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
