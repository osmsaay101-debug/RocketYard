#include "UI/WBP_SavedGames.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ScrollBox.h"
#include "Components/ScrollBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/RY_SaveSubsystem.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_SettingsPanel.h"

UWBP_SavedGames* UWBP_SavedGames::OpenFor(APlayerController* Owner, const TArray<FRYSaveSummary>& InSaves, int32 ZOrder)
{
	UWBP_SavedGames* Window = Owner ? CreateWidget<UWBP_SavedGames>(Owner, StaticClass()) : nullptr;
	if (Window)
	{
		Window->Saves = InSaves;
		Window->AddToViewport(ZOrder);
		Window->SetKeyboardFocus();
	}
	return Window;
}

FString UWBP_SavedGames::Describe(const FRYSaveSummary& Save)
{
	return FString::Printf(TEXT("Kasa: $%d  •  Roket: %d/%d"), Save.SharedVaultCoins, Save.RocketPartsBuilt, ARocketSiteBase::PartCount);
}

TSharedRef<SWidget> UWBP_SavedGames::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
#if WITH_EDITOR
		if (!GetOwningPlayer())
		{
			Saves = URY_SaveSubsystem::ListSaves(); // a picture of the window, without a game (view_ui_g93.py)
		}
#endif
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_SavedGames::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
}

FReply UWBP_SavedGames::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		Close();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_SavedGames::Close()
{
	RemoveFromParent();
	if (OnClosed)
	{
		OnClosed();
	}
}

void UWBP_SavedGames::Bind(UButton* Btn, TFunction<void()> Fn)
{
	USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
	Click->Callback = MoveTemp(Fn);
	ClickHandlers.Add(Click);
	Btn->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
}

void UWBP_SavedGames::Ask(UButton* Btn)
{
	const auto Label = [](UButton* Of, const TCHAR* Text)
	{
		if (UTextBlock* T = Of ? Cast<UTextBlock>(Of->GetContent()) : nullptr)
		{
			T->SetText(FText::FromString(Text));
		}
	};
	Label(Asking, TEXT("SİL"));
	Label(Btn, TEXT("EMİN MİSİN?"));
	Asking = Btn;
	AskedAt = FPlatformTime::Seconds();
}

void UWBP_SavedGames::PressDelete(UButton* Btn, UWidget* Card, const FString& SaveSlot)
{
	if (Asking != Btn)
	{
		Ask(Btn);
		return;
	}
	if (FPlatformTime::Seconds() - AskedAt < 0.35)
	{
		return;
	}
	Ask(nullptr);
	if (OnDelete && OnDelete(SaveSlot))
	{
		const FString Gone = SaveSlot;
		Saves.RemoveAll([&Gone](const FRYSaveSummary& S) { return S.Slot == Gone; });
		Card->SetVisibility(ESlateVisibility::Collapsed); // not removed: this very click still runs in it
		NoSaves->SetVisibility(Saves.Num() == 0 ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	}
}

void UWBP_SavedGames::BuildLayout()
{
	using B = FRocketYardUIBuilder;
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SavesRoot"));
	WidgetTree->RootWidget = Root;
	const FRYWindow Window = B::AddWindow(WidgetTree, Root, TEXT("Saves"), TEXT("KAYITLI OYUNLAR"), FVector2D(940.f, 640.f));
	Bind(Window.CloseX, [this]() { Close(); });

	UScrollBox* List = WidgetTree->ConstructWidget<UScrollBox>(UScrollBox::StaticClass(), TEXT("SavesList"));
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(List))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}
	NoSaves = B::MakeText(WidgetTree, TEXT("Txt_NoSaves"), TEXT("Kayıtlı oyun yok."), 16, RYStyle::TextDim);
	NoSaves->SetVisibility(Saves.Num() == 0 ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	List->AddChild(NoSaves);
	for (int32 i = 0; i < Saves.Num(); ++i)
	{
		const FRYSaveSummary& Save = Saves[i];
		auto Named = [i](const TCHAR* Part) { return FName(*FString::Printf(TEXT("Save%d_%s"), i, Part)); };
		UBorder* Card = B::MakeCard(WidgetTree, Named(TEXT("Card")));
		Card->SetPadding(FMargin(18.f, 12.f, 12.f, 12.f));
		if (UScrollBoxSlot* S = Cast<UScrollBoxSlot>(List->AddChild(Card)))
		{
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
		}
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT("Row")));
		Card->SetContent(Row);

		UVerticalBox* Texts = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Named(TEXT("Texts")));
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Texts))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
		}
		Texts->AddChildToVerticalBox(B::MakeHeading(WidgetTree, Named(TEXT("Day")), FString::Printf(TEXT("Gün %d"), Save.Day), 18));
		B::AddToVBox(Texts, B::MakeHeading(WidgetTree, Named(TEXT("Info")), FString::Printf(TEXT("%s  •  %d mahkûm"), *Describe(Save), Save.PlayerCount), 13, RYStyle::Warn), 2.f);

		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(B::MakeHeading(WidgetTree, Named(TEXT("Date")), Save.SavedAtText, 13, RYStyle::TextDim)))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(12.f, 0.f, 18.f, 0.f));
		}
		USizeBox* PlaySize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("PlaySize")));
		PlaySize->SetWidthOverride(130.f);
		PlaySize->SetHeightOverride(44.f);
		UButton* Play = B::MakeFlatButton(WidgetTree, Named(TEXT("Play")), TEXT("OYNA"), 16, RYStyle::Accent);
		PlaySize->AddChild(Play);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(PlaySize))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
		USizeBox* DeleteSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("DeleteSize")));
		DeleteSize->SetWidthOverride(150.f); // wide enough for the question
		DeleteSize->SetHeightOverride(44.f);
		UButton* Delete = B::MakeFlatButton(WidgetTree, Named(TEXT("Delete")), TEXT("SİL"), 16, RYStyle::BadFill);
		DeleteSize->AddChild(Delete);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(DeleteSize))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(8.f, 0.f, 0.f, 0.f));
		}
		Bind(Delete, [this, Delete, Card, SaveSlot = Save.Slot]() { PressDelete(Delete, Card, SaveSlot); });
		Bind(Play, [this, SaveSlot = Save.Slot]()
		{
			const FString Chosen = SaveSlot; // closing lets go of this very click
			const TFunction<void(const FString&)> Tell = OnPlay;
			Close();
			if (Tell)
			{
				Tell(Chosen);
			}
		});
	}

	UHorizontalBox* Footer = B::AddFooter(WidgetTree, Window.Main, TEXT("SavesFooter"));
	if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("SavesFooterSpace"))))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}
	Bind(B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_SavesBack"), TEXT("GERİ"), RYStyle::BadFill), [this]() { Close(); });
}
