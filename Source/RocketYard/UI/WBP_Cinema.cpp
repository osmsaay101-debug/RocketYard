// Rocket Yard - G-309: the bars, the subtitle and the fade of a film scene
#include "UI/WBP_Cinema.h"

#include "Blueprint/WidgetTree.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_NameTags.h"
#include "UI/WBP_TactileHud.h"

namespace
{
	/** Share of the screen's height each bar takes */
	constexpr float BarShare = 0.105f;

	/** The outline of a rounded frame ignores the opacity (G-174): what is hidden goes out of the picture too */
	void ShowOnScreen(UWidget* Widget, bool bShown)
	{
		if (Widget)
		{
			Widget->SetRenderOpacity(bShown ? 1.f : 0.f);
			Widget->SetRenderTranslation(FVector2D(0.f, bShown ? 0.f : 9000.f));
		}
	}
}

UWBP_Cinema* UWBP_Cinema::Show(APlayerController* PC)
{
	UWBP_Cinema* Widget = PC && PC->IsLocalController() ? CreateWidget<UWBP_Cinema>(PC, StaticClass()) : nullptr;
	if (Widget)
	{
		Widget->SetVisibility(ESlateVisibility::HitTestInvisible);
		Widget->AddToViewport(60);
	}
	return Widget;
}

void UWBP_Cinema::ShowGameScreen(APlayerController* PC, bool bShown)
{
	if (APC_PrisonerController_K2* K2 = Cast<APC_PrisonerController_K2>(PC))
	{
		ShowOnScreen(K2->GetActiveHUD(), bShown);
		ShowOnScreen(K2->GetTactileHud(), bShown);
		ShowOnScreen(K2->GetNameTags(), bShown);
	}
}

TSharedRef<SWidget> UWBP_Cinema::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Root"));
		WidgetTree->RootWidget = Root;
		const auto Sheet = [this, Root](FName Name, const FAnchors& Where)
		{
			UImage* Image = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
			Image->SetColorAndOpacity(FLinearColor::Black);
			UCanvasPanelSlot* At = Root->AddChildToCanvas(Image);
			At->SetAnchors(Where);
			At->SetOffsets(FMargin(0.f));
			return Image;
		};
		Black = Sheet(TEXT("Black"), FAnchors(0.f, 0.f, 1.f, 1.f));
		Sheet(TEXT("BarTop"), FAnchors(0.f, 0.f, 1.f, BarShare));
		Sheet(TEXT("BarBottom"), FAnchors(0.f, 1.f - BarShare, 1.f, 1.f));

		UVerticalBox* Words = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("Words"));
		UCanvasPanelSlot* At = Root->AddChildToCanvas(Words);
		At->SetAnchors(FAnchors(0.16f, 1.f - BarShare - 0.02f, 0.84f, 1.f - BarShare - 0.02f));
		At->SetAlignment(FVector2D(0.f, 1.f)); // it grows upwards, over the bar
		At->SetAutoSize(true);
		SpeakerText = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Speaker"), FString(), 15, RYStyle::Warn);
		LineText = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Line"), FString(), 24, FLinearColor::White);
		for (UTextBlock* Text : { SpeakerText.Get(), LineText.Get() })
		{
			Text->SetJustification(ETextJustify::Center);
			Text->SetShadowOffset(FVector2D(2.f, 2.f));
			Words->AddChildToVerticalBox(Text)->SetHorizontalAlignment(HAlign_Fill);
		}

		HintText = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Hint"), FString(), 14, FLinearColor(0.75f, 0.75f, 0.72f));
		HintText->SetAutoWrapText(false);
		UCanvasPanelSlot* HintAt = Root->AddChildToCanvas(HintText);
		HintAt->SetAnchors(FAnchors(1.f, 1.f, 1.f, 1.f));
		HintAt->SetAlignment(FVector2D(1.f, 1.f));
		HintAt->SetPosition(FVector2D(-36.f, -26.f));
		HintAt->SetAutoSize(true);
	}
	return Super::RebuildWidget();
}

void UWBP_Cinema::SetLine(const FString& Speaker, const FString& InLine)
{
	if (Line == InLine || !LineText)
	{
		return;
	}
	Line = InLine;
	SpeakerText->SetText(FText::FromString(InLine.IsEmpty() ? FString() : Speaker));
	LineText->SetText(FText::FromString(InLine));
}

void UWBP_Cinema::SetHint(const FString& InHint)
{
	if (Hint != InHint && HintText)
	{
		Hint = InHint;
		HintText->SetText(FText::FromString(InHint));
	}
}

void UWBP_Cinema::SetBlack(float Share)
{
	if (Black)
	{
		Black->SetRenderOpacity(FMath::Clamp(Share, 0.f, 1.f));
	}
}
