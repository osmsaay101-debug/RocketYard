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

		if (UFontFace* Face = LoadObject<UFontFace>(nullptr, TEXT("/Game/UI/Theme/ConceptC/Fonts/FF_RocketYard_Bold.FF_RocketYard_Bold")))
		{
			UFont* RuntimeFont = NewObject<UFont>(GetTransientPackage(), TEXT("RocketYardRuntimeBoldFont"));
			if (RuntimeFont)
			{
				RuntimeFont->FontCacheType = EFontCacheType::Runtime;
				RuntimeFont->CompositeFont.DefaultTypeface.Fonts.Empty();
				FTypefaceEntry Entry(FName(TEXT("Regular")));
				Entry.Font = FFontData(Face);
				RuntimeFont->CompositeFont.DefaultTypeface.Fonts.Add(Entry);
				RuntimeFont->AddToRoot();
				CachedFont = RuntimeFont;
				return RuntimeFont;
			}
		}
		return nullptr;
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
	if (UTexture2D* PanelTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/ConceptC/T_UI_RivetedPanel.T_UI_RivetedPanel")))
	{
		Panel->SetBrush(MakeNineSliceBrush(PanelTex, FMargin(0.18f), FLinearColor::White));
		Panel->SetBrushColor(FLinearColor::White);
	}
	else
	{
		Panel->SetBrushColor(Tint);
	}
	Panel->SetPadding(FMargin(24.f, 22.f, 24.f, 20.f));
	return Panel;
}

UTextBlock* FRocketYardUIBuilder::MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Txt->SetText(FText::FromString(InitialText));
	Txt->SetColorAndOpacity(FSlateColor(Color));
	Txt->SetAutoWrapText(true);
	Txt->SetShadowOffset(FVector2D(1.5f, 2.0f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.02f, 0.01f, 0.01f, 0.90f));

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
	FontInfo.OutlineSettings.OutlineSize = (FontSize >= 14) ? 2 : 1;
	FontInfo.OutlineSettings.OutlineColor = FLinearColor(0.06f, 0.04f, 0.03f, 0.95f);
	Txt->SetFont(FontInfo);
	return Txt;
}

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);

	UTexture2D* BtnTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/ConceptC/T_UI_PaintedButton.T_UI_PaintedButton"));
	if (!BtnTex)
	{
		BtnTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/T_UI_ScrapButton.T_UI_ScrapButton"));
	}

	if (BtnTex)
	{
		FButtonStyle Style = Btn->GetStyle();
		const FLinearColor HoverTint = FLinearColor(
			FMath::Min(1.f, BgColor.R * 1.28f + 0.08f),
			FMath::Min(1.f, BgColor.G * 1.28f + 0.08f),
			FMath::Min(1.f, BgColor.B * 1.28f + 0.06f),
			1.f);
		const FLinearColor PressTint = FLinearColor(BgColor.R * 0.72f, BgColor.G * 0.72f, BgColor.B * 0.72f, 1.f);

		Style.SetNormal(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), BgColor));
		Style.SetHovered(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), HoverTint));
		Style.SetPressed(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), PressTint));
		Style.SetNormalPadding(FMargin(16.f, 9.f));
		Style.SetPressedPadding(FMargin(16.f, 11.f, 16.f, 7.f));
		Btn->SetStyle(Style);
		Btn->SetBackgroundColor(FLinearColor::White);
	}
	else
	{
		Btn->SetBackgroundColor(BgColor);
	}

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
