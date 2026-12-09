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
#include "Engine/Texture2D.h"

namespace
{
	UTexture2D* LoadUIThemeTex(const TCHAR* AssetPath)
	{
		return LoadObject<UTexture2D>(nullptr, AssetPath);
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
	if (UTexture2D* PanelTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/T_UI_ScrapPanel.T_UI_ScrapPanel")))
	{
		Panel->SetBrush(MakeNineSliceBrush(PanelTex, FMargin(0.14f), FLinearColor::White));
		Panel->SetBrushColor(FLinearColor::White);
	}
	else
	{
		Panel->SetBrushColor(Tint);
	}
	Panel->SetPadding(FMargin(22.f, 22.f, 22.f, 18.f));
	return Panel;
}

UTextBlock* FRocketYardUIBuilder::MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Txt->SetText(FText::FromString(InitialText));
	Txt->SetColorAndOpacity(FSlateColor(Color));
	Txt->SetAutoWrapText(true);
	Txt->SetShadowOffset(FVector2D(1.5f, 1.5f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.85f));

	FSlateFontInfo FontInfo = Txt->GetFont();
	FontInfo.Size = FontSize;
	FontInfo.TypefaceFontName = FName(TEXT("Bold"));
	Txt->SetFont(FontInfo);
	return Txt;
}

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);

	if (UTexture2D* BtnTex = LoadUIThemeTex(TEXT("/Game/UI/Theme/T_UI_ScrapButton.T_UI_ScrapButton")))
	{
		FButtonStyle Style = Btn->GetStyle();
		const FLinearColor HoverTint = FLinearColor(
			FMath::Min(1.f, BgColor.R * 1.22f + 0.06f),
			FMath::Min(1.f, BgColor.G * 1.22f + 0.06f),
			FMath::Min(1.f, BgColor.B * 1.22f + 0.06f),
			1.f);
		const FLinearColor PressTint = FLinearColor(BgColor.R * 0.78f, BgColor.G * 0.78f, BgColor.B * 0.78f, 1.f);

		Style.SetNormal(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), BgColor));
		Style.SetHovered(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), HoverTint));
		Style.SetPressed(MakeNineSliceBrush(BtnTex, FMargin(0.16f, 0.25f), PressTint));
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
