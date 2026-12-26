#include "UI/WBP_FindChoice.h"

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
#include "Core/RYUseKeys.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RYScrapStyle.h"
#include "UI/WBP_MainHUDBase.h"

void FRYFindOffers::Add(int32 Id, const FInventoryItemData& Item, double Now)
{
	if (Offers.ContainsByPredicate([Id](const FOffer& O) { return O.Id == Id; }))
	{
		return;
	}
	if (Offers.Num() == 0)
	{
		bHandIn = false;
		SentUntil = 0.0;
	}
	FOffer& New = Offers.AddDefaulted_GetRef();
	New.Id = Id;
	New.Item = Item;
	New.Since = Now;
}

void FRYFindOffers::Remove(int32 Id, double Now)
{
	const bool bFirst = Offers.Num() > 0 && Offers[0].Id == Id;
	Offers.RemoveAll([Id](const FOffer& O) { return O.Id == Id; });
	if (bFirst)
	{
		bHandIn = false; // the next one is a question of its own
		SentUntil = Now + Settle;
	}
}

bool FRYFindOffers::Scroll(int32 Step)
{
	if (Offers.Num() == 0)
	{
		return false;
	}
	if (Step != 0)
	{
		bHandIn = Step < 0; // down = to the right on the strip; at the end it stays
	}
	return true;
}

bool FRYFindOffers::Confirm(double Now, int32& OutId, bool& bOutHandIn)
{
	if (Offers.Num() == 0 || Now - Offers[0].Since < Settle || Now < SentUntil)
	{
		return false;
	}
	SentUntil = Now + Resend;
	OutId = Offers[0].Id;
	bOutHandIn = bHandIn;
	return true;
}

TSharedRef<SWidget> UWBP_FindChoice::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible);
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("FindRoot"));
		WidgetTree->RootWidget = Root;

		Strip = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("FindStrip"));
		Strip->SetBrush(RYScrap::CardStrip());
		Strip->SetPadding(FMargin(22.f, 9.f, 24.f, 10.f));
		if (UCanvasPanelSlot* S = Root->AddChildToCanvas(Strip))
		{
			S->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
			S->SetAlignment(FVector2D(0.5f, 1.f));
			S->SetPosition(FVector2D(0.f, -170.f)); // the place of the HUD's prompt card, which is away meanwhile
			S->SetAutoSize(true);
		}
		UVerticalBox* Lines = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("FindLines"));
		Strip->SetContent(Lines);

		const auto AddTo = [](UHorizontalBox* Row, UWidget* What, float Right)
		{
			if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(What))
			{
				S->SetVerticalAlignment(VAlign_Center);
				S->SetPadding(FMargin(0.f, 0.f, Right, 0.f));
			}
		};
		const auto AddRow = [this, Lines](const TCHAR* Name, float Above)
		{
			UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Name);
			if (UVerticalBoxSlot* S = Lines->AddChildToVerticalBox(Row))
			{
				S->SetHorizontalAlignment(HAlign_Center);
				S->SetPadding(FMargin(0.f, Above, 0.f, 0.f));
			}
			return Row;
		};

		UHorizontalBox* Top = AddRow(TEXT("FindTop"), 0.f);
		Icon = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("FindIcon"));
		AddTo(Top, Icon, 8.f);
		Title = RYScrap::Text(WidgetTree, TEXT("FindTitle"), 20, RYScrap::Ink, true);
		AddTo(Top, Title, 0.f);

		UHorizontalBox* Answers = AddRow(TEXT("FindAnswers"), 5.f);
		AddTo(Answers, RYScrap::KeyTag(WidgetTree, TEXT("FindWheel"), TEXT("TEKERLEK")), 12.f);
		UTextBlock* Txt = nullptr;
		KeepLine = RYScrap::PaintedLine(WidgetTree, TEXT("FindKeep"), 20, &Txt);
		Txt->SetText(FText::FromString(TEXT("ÇANTAYA SAKLA")));
		AddTo(Answers, KeepLine, 6.f);
		HandInLine = RYScrap::PaintedLine(WidgetTree, TEXT("FindHandIn"), 20, &Txt);
		Txt->SetText(FText::FromString(TEXT("TESLİM ET")));
		AddTo(Answers, HandInLine, 12.f);
		AddTo(Answers, RYScrap::KeyTag(WidgetTree, TEXT("FindYes"), RYUseKeys::KeyOf(ERYUse::Use).ToString()), 0.f);
		Refresh();
	}
	return Super::RebuildWidget();
}

void UWBP_FindChoice::AddOffer(int32 OfferId, const FInventoryItemData& Item)
{
	State.Add(OfferId, Item, GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
	Refresh();
}

void UWBP_FindChoice::RemoveOffer(int32 OfferId)
{
	State.Remove(OfferId, GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
	Refresh();
}

bool UWBP_FindChoice::Scroll(int32 Step)
{
	const bool bTook = State.Scroll(Step);
	if (bTook)
	{
		Refresh();
	}
	return bTook;
}

bool UWBP_FindChoice::Confirm()
{
	if (!IsOpen())
	{
		return false;
	}
	int32 Id = 0;
	bool bHandIn = false;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetOwningPlayer());
	if (PC && GetWorld() && State.Confirm(GetWorld()->GetTimeSeconds(), Id, bHandIn))
	{
		PC->Server_SubmitContrabandChoice(Id, bHandIn); // the strip goes when the server says so
	}
	return true;
}

void UWBP_FindChoice::Refresh()
{
	if (!Strip)
	{
		return;
	}
	Strip->SetVisibility(IsOpen() ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	ShownSeconds = -1;
	if (!IsOpen())
	{
		return;
	}
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	const UWBP_MainHUDBase* HUD = PC ? PC->GetActiveHUD() : nullptr;
	UTexture2D* Picture = HUD ? HUD->GetItemIcon(State.Offers[0].Item) : nullptr;
	Icon->SetVisibility(Picture ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	if (Picture)
	{
		Icon->SetBrushFromTexture(Picture);
		Icon->SetDesiredSizeOverride(FVector2D(34.f, 34.f));
	}
	RYScrap::PaintLine(KeepLine, State.bHandIn ? ERYTactileHudTone::Neutral : ERYTactileHudTone::Warn);
	RYScrap::PaintLine(HandInLine, State.bHandIn ? ERYTactileHudTone::Good : ERYTactileHudTone::Neutral);
	KeepLine->SetRenderOpacity(State.bHandIn ? 0.45f : 1.f);
	HandInLine->SetRenderOpacity(State.bHandIn ? 1.f : 0.45f);
}

void UWBP_FindChoice::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!IsOpen() || !Title || !GetWorld())
	{
		return;
	}
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	const UWBP_MainHUDBase* HUD = PC ? PC->GetActiveHUD() : nullptr;
	SetRenderOpacity(PC && (PC->IsWindowOpen() || (HUD && HUD->IsAnyPanelOpen())) ? 0.f : 1.f);

	const FRYFindOffers::FOffer& First = State.Offers[0];
	const int32 Left = FMath::Max(0, FMath::CeilToInt(APC_PrisonerController::FindOfferSeconds - (GetWorld()->GetTimeSeconds() - First.Since)));
	if (Left != ShownSeconds)
	{
		ShownSeconds = Left;
		const FString Name = First.Item.DisplayName.IsEmpty() ? First.Item.ItemId.ToString() : First.Item.DisplayName.ToString();
		Title->SetText(FText::FromString(FString::Printf(TEXT("%s  •  %d"), *RYScrap::Upper(Name), Left)));
	}
}
