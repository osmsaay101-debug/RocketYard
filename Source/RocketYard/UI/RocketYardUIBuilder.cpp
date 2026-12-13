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
		Panel->SetBrush(MakeNineSliceBrush(PanelTex, FMargin(0.18f, 0.24f), FLinearColor::White));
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

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);

	const FLinearColor NormalFill(BgColor.R * 0.82f, BgColor.G * 0.82f, BgColor.B * 0.82f, 0.92f);
	const FLinearColor HoverFill(
		FMath::Min(1.f, BgColor.R * 1.15f + 0.06f),
		FMath::Min(1.f, BgColor.G * 1.15f + 0.06f),
		FMath::Min(1.f, BgColor.B * 1.15f + 0.06f),
		0.98f);
	const FLinearColor PressFill(BgColor.R * 0.62f, BgColor.G * 0.62f, BgColor.B * 0.62f, 0.95f);
	const FLinearColor RimNormal(0.45f, 0.52f, 0.58f, 0.85f);
	const FLinearColor RimHover(0.24f, 0.84f, 0.88f, 1.0f);

	FButtonStyle Style = Btn->GetStyle();
	Style.SetNormal(MakeSleekRoundedBrush(NormalFill, RimNormal, 4.f, 1.2f));
	Style.SetHovered(MakeSleekRoundedBrush(HoverFill, RimHover, 4.f, 1.5f));
	Style.SetPressed(MakeSleekRoundedBrush(PressFill, RimNormal, 4.f, 1.2f));
	Style.SetNormalPadding(FMargin(14.f, 8.f));
	Style.SetPressedPadding(FMargin(14.f, 9.f, 14.f, 7.f));
	Btn->SetStyle(Style);
	Btn->SetBackgroundColor(FLinearColor::White);

	const FName LabelName(*FString::Printf(TEXT("%s_Label"), *Name.ToString()));
	UTextBlock* LabelWidget = MakeText(Tree, LabelName, Label, 16, FLinearColor::White);
	LabelWidget->SetJustification(ETextJustify::Center);

	if (UButtonSlot* BtnSlot = Cast<UButtonSlot>(Btn->AddChild(LabelWidget)))
	{
		BtnSlot->SetPadding(FMargin(18.f, 10.f));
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
