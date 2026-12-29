#include "UI/WBP_Letter.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Core/RYKeys.h"
#include "Engine/Texture2D.h"
#include "InputCoreTypes.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"

TSharedRef<SWidget> UWBP_Letter::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
		WidgetTree->RootWidget = Root;
		const FAnchors Middle(0.5f, 0.5f);
		const auto Put = [Root](UWidget* Thing, const FAnchors& At, const FVector2D& Align, const FVector2D& Place, const FVector2D& Size)
		{
			UCanvasPanelSlot* S = Root->AddChildToCanvas(Thing);
			S->SetAnchors(At);
			S->SetAlignment(Align);
			S->SetPosition(Place);
			S->SetSize(Size);
		};
		UImage* Dim = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Dim"));
		Dim->SetColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.55f));
		Put(Dim, FAnchors(0.f, 0.f, 1.f, 1.f), FVector2D::ZeroVector, FVector2D::ZeroVector, FVector2D::ZeroVector);

		const float Turn = Kind == ERYLetter::Cell ? -1.4f : 1.1f; // held in a hand
		UImage* Page = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Page"));
		if (UTexture2D* Paper = LoadObject<UTexture2D>(nullptr, TEXT("/Game/Art/Props/Letter/T_Letter_Page.T_Letter_Page")))
		{
			Page->SetBrushFromTexture(Paper);
		}
		Page->SetRenderTransformAngle(Turn);
		Put(Page, Middle, FVector2D(0.5f, 0.5f), FVector2D(0.f, -36.f), FVector2D(640.f, 850.f));

		UTextBlock* Text = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Letter"), ACellLetter::TextOf(Kind), 21, FLinearColor::FromSRGBColor(FColor(38, 42, 78)));
		FSlateFontInfo Hand = Text->GetFont();
		Hand.SkewAmount = 0.22f; // written by hand
		Text->SetFont(Hand);
		Text->SetShadowOffset(FVector2D::ZeroVector);
		Text->SetLineHeightPercentage(1.12f);
		Text->SetAutoWrapText(true);
		Text->SetRenderTransformAngle(Turn);
		Put(Text, Middle, FVector2D(0.5f, 0.5f), FVector2D(6.f, -22.f), FVector2D(480.f, 690.f));

		if (bLearnt)
		{
			UTextBlock* News = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_News"), TEXT("Mektubun yanından bir maymuncuk çıktı. Artık kilit açmayı biliyorsun."), 18, RYStyle::Warn);
			News->SetJustification(ETextJustify::Center);
			Put(News, Middle, FVector2D(0.5f, 0.f), FVector2D(0.f, 398.f), FVector2D(1000.f, 34.f));
		}
		UTextBlock* Hint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Hint"), RYKeys::InText(TEXT("[E] Kapat")), 15, RYStyle::TextDim);
		Hint->SetJustification(ETextJustify::Center);
		Put(Hint, Middle, FVector2D(0.5f, 0.f), FVector2D(0.f, 438.f), FVector2D(400.f, 30.f));
	}
	return Super::RebuildWidget();
}

void UWBP_Letter::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
}

FReply UWBP_Letter::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey Key = RYKeys::Meant(InKeyEvent.GetKey());
	if ((Key == EKeys::E || Key == EKeys::Enter || Key == EKeys::SpaceBar || Key == EKeys::Escape) && !InKeyEvent.IsRepeat())
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_Letter::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	CloseWindow(ERYWindowCloseReason::Escape);
	return FReply::Handled();
}

void UWBP_Letter::CloseWindow(ERYWindowCloseReason Reason)
{
	if (!bClosed)
	{
		bClosed = true;
		RemoveFromParent();
		APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer<APC_PrisonerController>(), this);
	}
}
