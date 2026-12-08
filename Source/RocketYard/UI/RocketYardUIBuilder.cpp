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
#include "Styling/SlateTypes.h"

FSlateBrush FRocketYardUIBuilder::MakeRoundedBrush(const FLinearColor& FillColor, const FLinearColor& OutlineColor, float CornerRadius, float OutlineWidth)
{
	FSlateBrush Brush;
	Brush.DrawAs = ESlateBrushDrawType::RoundedBox;
	Brush.TintColor = FSlateColor(FillColor);
	Brush.OutlineSettings.CornerRadii = FVector4(CornerRadius, CornerRadius, CornerRadius, CornerRadius);
	Brush.OutlineSettings.RoundingType = ESlateBrushRoundingType::FixedRadius;
	Brush.OutlineSettings.Color = FSlateColor(OutlineColor);
	Brush.OutlineSettings.Width = OutlineWidth;
	Brush.OutlineSettings.bUseBrushTransparency = false;
	return Brush;
}

UBorder* FRocketYardUIBuilder::MakeDarkPanel(UWidgetTree* Tree, FName Name, const FLinearColor& Tint, const FLinearColor& BorderColor)
{
	UBorder* Panel = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Panel->SetBrush(MakeRoundedBrush(Tint, BorderColor, 10.f, 2.f));
	Panel->SetPadding(FMargin(18.f, 14.f, 18.f, 14.f));
	return Panel;
}

UTextBlock* FRocketYardUIBuilder::MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Txt->SetText(FText::FromString(InitialText));
	Txt->SetColorAndOpacity(FSlateColor(Color));
	Txt->SetAutoWrapText(true);
	Txt->SetShadowOffset(FVector2D(1.f, 1.5f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.78f));

	FSlateFontInfo FontInfo = Txt->GetFont();
	FontInfo.Size = FontSize;
	Txt->SetFont(FontInfo);
	return Txt;
}

void FRocketYardUIBuilder::StyleButton(UButton* Btn, const FLinearColor& BgColor, const FLinearColor& OutlineColor)
{
	if (!Btn)
	{
		return;
	}

	const FLinearColor HoverColor(
		FMath::Clamp(BgColor.R * 1.20f + 0.05f, 0.f, 1.f),
		FMath::Clamp(BgColor.G * 1.20f + 0.05f, 0.f, 1.f),
		FMath::Clamp(BgColor.B * 1.20f + 0.05f, 0.f, 1.f),
		BgColor.A);
	const FLinearColor PressedColor(
		BgColor.R * 0.78f,
		BgColor.G * 0.78f,
		BgColor.B * 0.78f,
		BgColor.A);
	const FLinearColor DisabledColor(0.18f, 0.21f, 0.25f, 0.72f);

	FButtonStyle Style = Btn->GetStyle();
	Style.Normal = MakeRoundedBrush(BgColor, OutlineColor, 7.f, 1.5f);
	Style.Hovered = MakeRoundedBrush(HoverColor, FLinearColor(1.f, 0.86f, 0.38f, 0.95f), 7.f, 2.f);
	Style.Pressed = MakeRoundedBrush(PressedColor, FLinearColor(1.f, 0.78f, 0.20f, 1.f), 7.f, 2.f);
	Style.Disabled = MakeRoundedBrush(DisabledColor, FLinearColor(0.30f, 0.34f, 0.40f, 0.45f), 7.f, 1.f);
	Style.NormalPadding = FMargin(12.f, 8.f);
	Style.PressedPadding = FMargin(12.f, 10.f, 12.f, 6.f);
	Btn->SetStyle(Style);
	Btn->SetBackgroundColor(FLinearColor::White);
}

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& BgColor)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);
	StyleButton(Btn, BgColor);

	const FName LabelName(*FString::Printf(TEXT("%s_Label"), *Name.ToString()));
	UTextBlock* LabelWidget = MakeText(Tree, LabelName, Label, 16, FLinearColor::White);
	LabelWidget->SetJustification(ETextJustify::Center);

	if (UButtonSlot* BtnSlot = Cast<UButtonSlot>(Btn->AddChild(LabelWidget)))
	{
		BtnSlot->SetPadding(FMargin(10.f, 6.f));
		BtnSlot->SetHorizontalAlignment(HAlign_Center);
		BtnSlot->SetVerticalAlignment(VAlign_Center);
	}
	return Btn;
}

UProgressBar* FRocketYardUIBuilder::MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent)
{
	UProgressBar* Bar = Tree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(), Name);
	FProgressBarStyle Style = Bar->GetWidgetStyle();
	Style.BackgroundImage = MakeRoundedBrush(FLinearColor(0.03f, 0.05f, 0.07f, 0.95f), FLinearColor(0.32f, 0.38f, 0.46f, 0.65f), 5.f, 1.2f);
	Style.FillImage = MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 4.f, 0.f);
	Bar->SetWidgetStyle(Style);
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

	// Fullscreen soft backdrop dimmer to frame the modal cleanly (game-ui-ux focus hierarchy)
	UBorder* Backdrop = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ModalBackdrop"));
	Backdrop->SetBrushColor(FLinearColor(0.01f, 0.02f, 0.04f, 0.54f));
	if (UCanvasPanelSlot* BgSlot = Canvas->AddChildToCanvas(Backdrop))
	{
		BgSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		BgSlot->SetOffsets(FMargin(0.f, 0.f, 0.f, 0.f));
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

	// Top industrial amber accent stripe
	if (InnerVBox)
	{
		UBorder* Accent = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ModalAccentBar"));
		Accent->SetBrush(MakeRoundedBrush(FLinearColor(0.92f, 0.62f, 0.16f, 0.95f), FLinearColor::Transparent, 2.f, 0.f));
		Accent->SetPadding(FMargin(0.f, 2.f));
		AddToVBox(InnerVBox, Accent, 2.f);
	}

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
