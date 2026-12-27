#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Font.h"
#include "Engine/FontFace.h"
#include "Fonts/CompositeFont.h"
#include "Styling/CoreStyle.h"
#include "UI/RYKit.h"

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
	Panel->SetPadding(FMargin(36.f, 32.f, 36.f, 32.f)); // the plate's own shadow lies in it too
	return Panel;
}

void FRocketYardUIBuilder::StylePanel(UBorder* Panel)
{
	if (Panel)
	{
		Panel->SetBrush(RYKit::Panel()); // G-215
		Panel->SetBrushColor(FLinearColor::White);
	}
}

UBorder* FRocketYardUIBuilder::MakeCard(UWidgetTree* Tree, FName Name)
{
	UBorder* Card = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
	Card->SetBrush(RYKit::Card());
	Card->SetBrushColor(FLinearColor::White);
	Card->SetPadding(FMargin(20.f, 10.f, 16.f, 11.f));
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

	if (Fill.Equals(RYStyle::Warn))
	{
		LabelWidget->SetColorAndOpacity(FSlateColor(RYKit::Ink));
	}
	if (UButtonSlot* BtnSlot = Cast<UButtonSlot>(Btn->AddChild(LabelWidget)))
	{
		BtnSlot->SetPadding(FMargin(14.f, 9.f));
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
	if (FSlateBrush Tin; RYKit::Button(Fill, Tin)) // G-215
	{
		auto Lit = [&Tin](float Light, float Alpha = 1.f)
		{
			FSlateBrush B = Tin;
			B.TintColor = FSlateColor(FLinearColor(Light, Light, Light, Alpha));
			return B;
		};
		Style.SetNormal(Lit(0.84f));
		Style.SetHovered(Lit(1.f));
		Style.SetPressed(Lit(0.62f));
		RYKit::Button(RYStyle::BtnFill, Tin);
		Style.SetDisabled(Lit(0.5f, 0.6f));
		Style.SetNormalPadding(FMargin(12.f, 6.f));
		Style.SetPressedPadding(FMargin(12.f, 8.f, 12.f, 4.f));
		Btn->SetStyle(Style);
		Btn->SetBackgroundColor(FLinearColor::White);
		if (UTextBlock* Lbl = Cast<UTextBlock>(Btn->GetContent())) // dark letters on yellow tin
		{
			const FLinearColor Now = Lbl->GetColorAndOpacity().GetSpecifiedColor();
			if (Fill.Equals(RYStyle::Warn) || Now.Equals(RYKit::Ink))
			{
				Lbl->SetColorAndOpacity(FSlateColor(Fill.Equals(RYStyle::Warn) ? RYKit::Ink : RYStyle::TextMain));
			}
		}
		return;
	}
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
	auto Box = [](const FLinearColor& Fill, const FLinearColor& Rim)
	{
		FSlateBrush B = MakeRoundedBrush(Fill, Rim, 6.f, 1.5f);
		B.ImageSize = FVector2D(26.f, 26.f);
		return B;
	};
	auto Key = [](const TCHAR* Name, float Light)
	{
		FSlateBrush B = RYKit::Picture(Name, FVector2D(42.f, 40.f));
		B.TintColor = FSlateColor(FLinearColor(Light, Light, Light));
		return B;
	};
	const bool bTin = RYKit::Texture(TEXT("Key")) != nullptr; // G-215
	const FLinearColor Lit = RYStyle::WithAlpha(RYStyle::TextMain, 0.6f);
	FCheckBoxStyle Style = Chk->GetWidgetStyle();
	Style.SetCheckBoxType(ESlateCheckBoxType::CheckBox);
	Style.SetUncheckedImage(Box(RYStyle::TrackFill, RYStyle::GlassRim));
	Style.SetUncheckedHoveredImage(Box(RYStyle::TrackFill, Lit));
	Style.SetUncheckedPressedImage(Box(RYStyle::BtnFill, Lit));
	Style.SetCheckedImage(Box(RYStyle::Accent, RYStyle::GlassRim));
	Style.SetCheckedHoveredImage(Box(RYStyle::Accent, Lit));
	Style.SetCheckedPressedImage(Box(RYStyle::Accent * 0.8f, Lit));
	if (bTin)
	{
		Style.SetUncheckedImage(Key(TEXT("Key"), 0.7f));
		Style.SetUncheckedHoveredImage(Key(TEXT("Key"), 1.f));
		Style.SetUncheckedPressedImage(Key(TEXT("Key"), 0.5f));
		Style.SetCheckedImage(Key(TEXT("KeyLit"), 0.88f));
		Style.SetCheckedHoveredImage(Key(TEXT("KeyLit"), 1.f));
		Style.SetCheckedPressedImage(Key(TEXT("KeyLit"), 0.7f));
	}
	Chk->SetWidgetStyle(Style);
	Chk->SetIsChecked(bDefaultChecked);
	return Chk;
}

UButton* FRocketYardUIBuilder::MakeFlatButton(UWidgetTree* Tree, FName Name, const FString& Label, int32 FontSize, const FLinearColor& Fill)
{
	UButton* Btn = MakeButton(Tree, Name, Label, Fill, FontSize);
	if (UTextBlock* Lbl = Cast<UTextBlock>(Btn->GetContent()))
	{
		Lbl->SetAutoWrapText(false);
	}
	if (UButtonSlot* S = Cast<UButtonSlot>(Btn->GetContentSlot()))
	{
		S->SetPadding(FMargin(4.f, 2.f)); // the rows give these buttons their size
	}
	return Btn;
}

UEditableTextBox* FRocketYardUIBuilder::MakeEditBox(UWidgetTree* Tree, FName Name, const FString& Hint, int32 FontSize)
{
	UEditableTextBox* Edit = Tree->ConstructWidget<UEditableTextBox>(UEditableTextBox::StaticClass(), Name);
	const FSlateBrush Idle = MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 8.f, 1.f);
	const FSlateBrush Lit = MakeRoundedBrush(RYStyle::TrackFill, RYStyle::Accent, 8.f, 1.5f);
	FEditableTextBoxStyle Style = Edit->GetWidgetStyle();
	Style.SetBackgroundImageNormal(Idle);
	Style.SetBackgroundImageHovered(Lit);
	Style.SetBackgroundImageFocused(Lit);
	Style.SetBackgroundImageReadOnly(Idle);
	Style.SetBackgroundColor(FLinearColor::White);
	Style.SetForegroundColor(RYStyle::TextMain);
	Style.SetFocusedForegroundColor(RYStyle::TextMain);
	Style.SetPadding(FMargin(12.f, 8.f));
	Style.TextStyle.SetFont(GameFont(FontSize));
	Style.TextStyle.SetColorAndOpacity(RYStyle::TextMain);
	Edit->SetWidgetStyle(Style);
	Edit->SetHintText(FText::FromString(Hint));
	return Edit;
}

FRYWindow FRocketYardUIBuilder::AddWindow(UWidgetTree* Tree, UCanvasPanel* Canvas, const FString& Prefix, const FString& Title, const FVector2D& Size, int32 ZOrder)
{
	auto Named = [&Prefix](const TCHAR* Before, const TCHAR* After) { return FName(*(Before + Prefix + After)); };
	FRYWindow W;
	W.Dim = Tree->ConstructWidget<UBorder>(UBorder::StaticClass(), Named(TEXT(""), TEXT("Dim")));
	W.Dim->SetBrushColor(RYStyle::Dim);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(W.Dim))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
		S->SetZOrder(ZOrder);
	}

	W.Frame = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT(""), TEXT("PanelSize")));
	W.Frame->SetWidthOverride(Size.X + 16.f); // the plate's own shadow
	W.Frame->SetHeightOverride(Size.Y + 16.f);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(W.Frame))
	{
		S->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetAutoSize(true);
		S->SetZOrder(ZOrder + 5);
	}
	UBorder* Panel = MakeDarkPanel(Tree, Named(TEXT(""), TEXT("Panel")));
	Panel->SetPadding(FMargin(42.f, 24.f, 42.f, 34.f));
	W.Frame->AddChild(Panel);
	W.Main = Tree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Named(TEXT(""), TEXT("Main")));
	Panel->SetContent(W.Main);

	UHorizontalBox* Header = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT(""), TEXT("Header")));
	if (UVerticalBoxSlot* S = W.Main->AddChildToVerticalBox(Header))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 18.f));
	}
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(RYKit::TapeLine(Tree, Named(TEXT(""), TEXT("TitleTape")), Title, 21, -1.f, Named(TEXT("Txt_"), TEXT("Title")))))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetHorizontalAlignment(HAlign_Left);
		S->SetVerticalAlignment(VAlign_Center);
	}
	USizeBox* CloseSize = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT(""), TEXT("CloseSize")));
	CloseSize->SetWidthOverride(56.f);
	CloseSize->SetHeightOverride(54.f);
	W.CloseX = MakeFlatButton(Tree, Named(TEXT("Btn_"), TEXT("CloseX")), TEXT("X"), 18, RYStyle::BadFill);
	CloseSize->AddChild(W.CloseX);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(CloseSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	return W;
}

UHorizontalBox* FRocketYardUIBuilder::AddFooter(UWidgetTree* Tree, UVerticalBox* Main, FName Name)
{
	UHorizontalBox* Footer = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Footer))
	{
		S->SetPadding(FMargin(0.f, 16.f, 0.f, 0.f));
	}
	return Footer;
}

UButton* FRocketYardUIBuilder::AddFooterButton(UWidgetTree* Tree, UHorizontalBox* Footer, FName Name, const FString& Label, const FLinearColor& Fill, bool bFillSpace)
{
	USizeBox* Size = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), *Name.ToString()));
	Size->SetHeightOverride(56.f);
	Size->SetMinDesiredWidth(180.f);
	UButton* Btn = MakeFlatButton(Tree, Name, Label, 16, Fill);
	Size->AddChild(Btn);
	if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(Size))
	{
		S->SetPadding(FMargin(bFillSpace ? 0.f : 10.f, 0.f, 0.f, 0.f));
		S->SetVerticalAlignment(VAlign_Center);
	}
	if (bFillSpace)
	{
		USpacer* Space = Tree->ConstructWidget<USpacer>(USpacer::StaticClass(), *FString::Printf(TEXT("%s_Spacer"), *Name.ToString()));
		if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(Space))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
	}
	return Btn;
}

UHorizontalBox* FRocketYardUIBuilder::AddRow(UWidgetTree* Tree, UVerticalBox* Page, FName Name, const FString& Label, float ControlWidth)
{
	UBorder* Card = MakeCard(Tree, *FString::Printf(TEXT("%s_Bg"), *Name.ToString()));
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(Card))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
	}
	UHorizontalBox* Row = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
	Card->SetContent(Row);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(MakeHeading(Tree, *FString::Printf(TEXT("%s_Lbl"), *Name.ToString()), Label, 16)))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	USizeBox* Size = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_CtrlSize"), *Name.ToString()));
	Size->SetWidthOverride(ControlWidth);
	Size->SetHeightOverride(42.f);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Size))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UHorizontalBox* Controls = Tree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("%s_Ctrl"), *Name.ToString()));
	Size->AddChild(Controls);
	return Controls;
}

UTextBlock* FRocketYardUIBuilder::AddSectionTitle(UWidgetTree* Tree, UVerticalBox* Page, FName Name, const FString& Title)
{
	UTextBlock* T = MakeHeading(Tree, Name, Title, 14, RYStyle::TextDim);
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(T))
	{
		S->SetPadding(FMargin(4.f, 10.f, 0.f, 6.f));
	}
	return T;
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
		CSlot->SetSize(Size + FVector2D(20.f, 24.f)); // G-215: the plate's own shadow and rim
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
