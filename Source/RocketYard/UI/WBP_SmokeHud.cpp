#include "UI/WBP_SmokeHud.h"
#include "Core/RYKeys.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Engine/Texture2D.h"
#include "Misc/PackageName.h"
#include "UI/RYScrapStyle.h"

TSharedRef<SWidget> UWBP_SmokeHud::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_SmokeHud::BuildLayout()
{
	SetVisibility(ESlateVisibility::Collapsed);
	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SmokeHud_Canvas"));
	WidgetTree->RootWidget = Canvas;
	Card = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SmokeHud_Card"));
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Card))
	{
		S->SetAutoSize(true);
	}
	UVerticalBox* All = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SmokeHud_Rows"));
	Card->SetContent(All);

	const auto Beside = [](UHorizontalBox* Row, UWidget* What, float After)
	{
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(What))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, After, 0.f));
		}
	};
	CountRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SmokeHud_Count"));
	const TCHAR* Icon = TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Cigarette");
	if (UTexture2D* Picture = FPackageName::DoesPackageExist(Icon) ? LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Cigarette.T_Icon_IB_Cigarette")) : nullptr)
	{
		UImage* Img = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("SmokeHud_Icon"));
		Img->SetBrushFromTexture(Picture);
		Img->SetDesiredSizeOverride(FVector2D(26.0, 26.0));
		Beside(CountRow, Img, 7.f);
	}
	CountText = RYScrap::Text(WidgetTree, TEXT("SmokeHud_Left"), 17, RYScrap::Pen, true);
	Beside(CountRow, CountText, 8.f);
	MoreText = RYScrap::Text(WidgetTree, TEXT("SmokeHud_More"), 15, RYScrap::PenDim);
	Beside(CountRow, MoreText, 0.f);
	All->AddChildToVerticalBox(CountRow);

	for (int32 i = 0; i < MaxLines; ++i)
	{
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("SmokeHud_Row%d"), i));
		UBorder* Tag = RYScrap::KeyTag(WidgetTree, *FString::Printf(TEXT("SmokeHud_Key%d"), i), FString(), 12);
		UTextBlock* Line = RYScrap::Text(WidgetTree, *FString::Printf(TEXT("SmokeHud_Line%d"), i), 16);
		Beside(Row, Tag, 7.f);
		Beside(Row, Line, 0.f);
		if (UVerticalBoxSlot* S = All->AddChildToVerticalBox(Row))
		{
			S->SetPadding(FMargin(0.f, 3.f, 0.f, 0.f));
		}
		Rows.Add(Row);
		Tags.Add(Tag);
		Words.Add(Line);
	}
}

void UWBP_SmokeHud::Show(const FRYSmokeHud* What)
{
	const auto Set = [](UWidget* Widget, bool bShown)
	{
		const ESlateVisibility Want = bShown ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed;
		if (Widget && Widget->GetVisibility() != Want)
		{
			Widget->SetVisibility(Want);
		}
	};
	Set(this, What != nullptr);
	Said.Reset();
	if (!What || !Card)
	{
		return;
	}
	Set(CountRow, What->bCounts);
	if (What->bCounts)
	{
		Said = FString::Printf(TEXT("%d/%d"), What->Left, What->Size);
		if (Texts.Set(CountText, Said))
		{
			CountText->SetColorAndOpacity(FSlateColor(What->Left <= 3 ? RYStyle::Bad : RYScrap::Pen)); // time for a new pack
		}
		Texts.Set(MoreText, FString::Printf(TEXT("+%d paket"), What->More));
		Set(MoreText, What->More > 0);
	}
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		const bool bThere = What->Lines.IsValidIndex(i);
		Set(Rows[i], bThere);
		if (bThere)
		{
			const FRYSmokeHud::FLine& Line = What->Lines[i];
			Set(Tags[i], !Line.Key.IsEmpty());
			Texts.Set(Cast<UTextBlock>(Tags[i]->GetContent()), RYKeys::Shown(Line.Key));
			Texts.Set(Words[i], Line.Words);
			Said += FString::Printf(TEXT("%s%s %s"), Said.IsEmpty() ? TEXT("") : TEXT(" | "), *Line.Key, *Line.Words);
		}
	}
	const int32 WantedLook = What->Lines.Num() + (What->bCounts ? 1 : 0) > 1 ? 1 : 0;
	if (Look != WantedLook)
	{
		Look = WantedLook;
		Card->SetBrush(Look ? RYScrap::Card() : RYScrap::CardStrip());
		Card->SetPadding(Look ? FMargin(20.f, 16.f, 22.f, 15.f) : FMargin(20.f, 9.f, 22.f, 8.f));
	}
	const int32 WantedSide = What->bAtTable ? 1 : 0;
	if (Side != WantedSide)
	{
		Side = WantedSide;
		if (UCanvasPanelSlot* S = Cast<UCanvasPanelSlot>(Card->Slot))
		{
			const float Right = Side ? 0.f : 1.f;
			S->SetAnchors(FAnchors(Right, 1.f, Right, 1.f));
			S->SetAlignment(FVector2D(Right, 1.0));
			S->SetPosition(Side ? FVector2D(26.0, -66.0) : FVector2D(-26.0, -112.0)); // the line of the table is below it, or the quota of the day
		}
	}
}
