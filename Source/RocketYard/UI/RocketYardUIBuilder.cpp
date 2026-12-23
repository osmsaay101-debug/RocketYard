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
#include "Fonts/CompositeFont.h"
#include "Styling/CoreStyle.h"

namespace
{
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
}

UBorder* FRocketYardUIBuilder::MakeDarkPanel(UWidgetTree* Tree, FName Name)
{
	UBorder* Panel = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	StylePanel(Panel);
	Panel->SetPadding(FMargin(26.f, 22.f, 26.f, 20.f));
	return Panel;
}

void FRocketYardUIBuilder::StylePanel(UBorder* Panel)
{
	if (Panel)
	{
		Panel->SetBrush(MakeRoundedBrush(RYStyle::PanelFill, RYStyle::GlassRim, 16.f, 1.5f));
		Panel->SetBrushColor(FLinearColor::White);
	}
}

UBorder* FRocketYardUIBuilder::MakeCard(UWidgetTree* Tree, FName Name)
{
	UBorder* Card = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Card->SetBrush(MakeRoundedBrush(RYStyle::GlassFillHi, FLinearColor::Transparent, 10.f, 0.f));
	Card->SetBrushColor(FLinearColor::White);
	Card->SetPadding(FMargin(18.f, 8.f, 12.f, 8.f));
	return Card;
}

UTextBlock* FRocketYardUIBuilder::MakeText(UWidgetTree* Tree, FName Name, const FString& InitialText, int32 FontSize, const FLinearColor& Color)
{
	UTextBlock* Txt = Tree->ConstructWidget<UTextBlock>(UTextBlock::StaticClass(), Name);
	Txt->SetText(FText::FromString(InitialText));
	Txt->SetColorAndOpacity(FSlateColor(Color));
	Txt->SetAutoWrapText(true);
	Txt->SetShadowOffset(FVector2D(1.0f, 1.2f));
	Txt->SetShadowColorAndOpacity(FLinearColor(0.0f, 0.0f, 0.0f, 0.72f));

	Txt->SetFont(GameFont(FontSize));
	return Txt;
}

FSlateFontInfo FRocketYardUIBuilder::GameFont(int32 Size)
{
	UFont* CustomFont = GetRocketYardBoldFont();
	return CustomFont ? FSlateFontInfo(CustomFont, Size, FName(TEXT("Regular"))) : FCoreStyle::GetDefaultFontStyle("Bold", Size);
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

UButton* FRocketYardUIBuilder::MakeButton(UWidgetTree* Tree, FName Name, const FString& Label, const FLinearColor& Fill, int32 FontSize)
{
	UButton* Btn = Tree->ConstructWidget<UButton>(UButton::StaticClass(), Name);
	StyleButton(Btn, Fill);

	const FName LabelName(*FString::Printf(TEXT("%s_Label"), *Name.ToString()));
	UTextBlock* LabelWidget = MakeText(Tree, LabelName, Label, FontSize, RYStyle::TextMain);
	LabelWidget->SetJustification(ETextJustify::Center);
	LabelWidget->SetShadowOffset(FVector2D::ZeroVector);

	if (UButtonSlot* BtnSlot = Cast<UButtonSlot>(Btn->AddChild(LabelWidget)))
	{
		BtnSlot->SetPadding(FMargin(14.f, 7.f));
		BtnSlot->SetHorizontalAlignment(HAlign_Center);
		BtnSlot->SetVerticalAlignment(VAlign_Center);
	}
	return Btn;
}

void FRocketYardUIBuilder::StyleButton(UButton* Btn, const FLinearColor& Fill, float Radius)
{
	if (!Btn)
	{
		return;
	}
	FButtonStyle Style;
	const FLinearColor Hover(FMath::Min(Fill.R * 1.25f, 1.f), FMath::Min(Fill.G * 1.25f, 1.f), FMath::Min(Fill.B * 1.25f, 1.f), Fill.A);
	const FLinearColor Press(Fill.R * 0.8f, Fill.G * 0.8f, Fill.B * 0.8f, Fill.A);
	Style.SetNormal(MakeRoundedBrush(Fill, FLinearColor::Transparent, Radius, 0.f));
	Style.SetHovered(MakeRoundedBrush(Hover, FLinearColor(1.f, 1.f, 1.f, 0.18f), Radius, 1.f));
	Style.SetPressed(MakeRoundedBrush(Press, FLinearColor::Transparent, Radius, 0.f));
	Style.SetDisabled(MakeRoundedBrush(RYStyle::GlassFillHi, FLinearColor::Transparent, Radius, 0.f));
	Style.SetNormalPadding(FMargin(12.f, 6.f));
	Style.SetPressedPadding(FMargin(12.f, 7.f, 12.f, 5.f));
	Btn->SetStyle(Style);
	Btn->SetBackgroundColor(FLinearColor::White);
}

UProgressBar* FRocketYardUIBuilder::MakeProgressBar(UWidgetTree* Tree, FName Name, const FLinearColor& FillColor, float InitialPercent)
{
	UProgressBar* Bar = Tree->ConstructWidget<UProgressBar>(UProgressBar::StaticClass(), Name);
	FProgressBarStyle Style = Bar->GetWidgetStyle();
	Style.BackgroundImage = MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 4.f, 1.f);
	Style.BackgroundImage.ImageSize = FVector2D(32.f, 12.f); // as high as a bar is where nothing says otherwise
	Style.FillImage = MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 4.f, 0.f);
	Style.FillImage.ImageSize = Style.BackgroundImage.ImageSize;
	Style.MarqueeImage = Style.FillImage;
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

	UBorder* DimBorder = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ModalDim"));
	DimBorder->SetBrushColor(RYStyle::Dim);
	DimBorder->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (UCanvasPanelSlot* DimSlot = Canvas->AddChildToCanvas(DimBorder))
	{
		DimSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		DimSlot->SetOffsets(FMargin(0.f));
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
	return Txt;
}

UBorder* FRocketYardUIBuilder::MakeKeyCap(UWidgetTree* Tree, FName Name, const FString& Key, bool bLit, const FLinearColor& Accent)
{
	UBorder* Cap = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Cap->SetPadding(FMargin(7.f, 1.f, 7.f, 2.f));
	Cap->SetHorizontalAlignment(HAlign_Center);
	Cap->SetVerticalAlignment(VAlign_Center);
	UTextBlock* Txt = MakeText(Tree, *FString::Printf(TEXT("%s_Txt"), *Name.ToString()), Key, 12, RYStyle::Warn);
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
	FSlateBrush B = MakeRoundedBrush(RYStyle::WithAlpha(Fill, 1.f), Rim, 6.f, bLit ? 1.5f : 1.f);
	Cap->SetBrush(B);
	Cap->SetBrushColor(FLinearColor::White);
	if (UTextBlock* Txt = Cast<UTextBlock>(Cap->GetContent()))
	{
		Txt->SetColorAndOpacity(FSlateColor(bLit ? RYStyle::WithAlpha(RYStyle::PanelFill, 1.f) : RYStyle::Warn));
	}
}
