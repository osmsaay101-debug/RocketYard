#include "UI/WBP_SportsMatch.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Sports/COMP_Sports.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_SettingsPanel.h"

namespace SportsMatchUI
{
	const FLinearColor Team[2] = { RYStyle::FromSRGB(255, 138, 120), RYStyle::FromSRGB(143, 192, 255) };
	const TCHAR* const TeamName[2] = { TEXT("KIRMIZI"), TEXT("MAVİ") };

	/** What decides, in one sentence */
	FString Explain(ERYSport Sport, ERYMatchStyle Style)
	{
		const bool bBall = Sport == ERYSport::Football;
		switch (Style)
		{
		case ERYMatchStyle::ToTime: return TEXT("Süre bitince önde olan kazanır. Beraberlikte sonraki sayı kazandırır.");
		case ERYMatchStyle::Golden: return bBall ? TEXT("İlk golü atan maçı alır.") : TEXT("İlk basketi atan maçı alır.");
		case ERYMatchStyle::Dunks:  return TEXT("Yalnızca smaç (2) ve turnike (1) sayılır.");
		default: return bBall ? TEXT("Hedef gole ilk ulaşan kazanır.") : TEXT("Hedef sayıya ilk ulaşan kazanır. Üçlük çizgisinin arkası 3 sayı.");
		}
	}

	void Fill(UHorizontalBox* Row, UWidget* Part, float Weight, float Right, EVerticalAlignment V = VAlign_Center)
	{
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Part))
		{
			if (Weight > 0.f)
			{
				FSlateChildSize Size(ESlateSizeRule::Fill);
				Size.Value = Weight;
				S->SetSize(Size);
			}
			S->SetPadding(FMargin(0.f, 0.f, Right, 0.f));
			S->SetVerticalAlignment(V);
		}
	}
}

TSharedRef<SWidget> UWBP_SportsMatch::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_SportsMatch::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	Refresh();
}

void UWBP_SportsMatch::Bind(UButton* Btn, TFunction<void()> Fn)
{
	USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
	Click->Callback = MoveTemp(Fn);
	ClickHandlers.Add(Click);
	Btn->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
}

void UWBP_SportsMatch::Ask(ERYMatchAsk What, int32 Value)
{
	if (const ACH_Prisoner* Me = Cast<ACH_Prisoner>(GetOwningPlayerPawn()))
	{
		Me->GetSports()->Ask(Board, What, static_cast<uint8>(FMath::Clamp(Value, 0, 255)));
	}
	RefreshIn = 0.05f;
}

void UWBP_SportsMatch::BuildSide(UHorizontalBox* Row, int32 Team)
{
	using B = FRocketYardUIBuilder;
	auto Named = [Team](const TCHAR* Part) { return FName(*FString::Printf(TEXT("Match%d_%s"), Team, Part)); };
	FRYMatchSide& Side = Sides[Team];
	UBorder* Card = B::MakeCard(WidgetTree, Named(TEXT("Card")));
	Card->SetPadding(FMargin(16.f, 12.f, 16.f, 14.f));
	SportsMatchUI::Fill(Row, Card, 1.f, 0.f, VAlign_Fill);
	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Named(TEXT("Box")));
	Card->SetContent(Box);

	UHorizontalBox* Head = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT("Head")));
	Box->AddChildToVerticalBox(Head);
	SportsMatchUI::Fill(Head, B::MakeHeading(WidgetTree, Named(TEXT("Title")), SportsMatchUI::TeamName[Team], 18, SportsMatchUI::Team[Team]), 1.f, 0.f);
	auto Step = [&](const TCHAR* Part, const TCHAR* Sign, int32 By)
	{
		UButton* Btn = B::MakeFlatButton(WidgetTree, Named(Part), Sign, 18, RYStyle::BtnFill);
		USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(*FString::Printf(TEXT("%sSize"), Part)));
		Size->SetWidthOverride(36.f);
		Size->SetHeightOverride(34.f);
		Size->AddChild(Btn);
		SportsMatchUI::Fill(Head, Size, 0.f, 0.f);
		Bind(Btn, [this, Team, By]()
		{
			if (Board)
			{
				const int32 Now = Board->GetMatch().Setup.Size[Team];
				Ask(Team ? ERYMatchAsk::SizeBlue : ERYMatchAsk::SizeRed, FMath::Clamp(Now + By, Team ? 0 : 1, Board->GetRow().MostPerTeam));
			}
		});
		return Btn;
	};
	Side.Less = Step(TEXT("Less"), TEXT("-"), -1);
	USizeBox* Number = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("NumberSize")));
	Number->SetWidthOverride(40.f);
	Side.Size = B::MakeHeading(WidgetTree, Named(TEXT("Size")), TEXT("1"), 22, RYStyle::Warn);
	Side.Size->SetJustification(ETextJustify::Center);
	Number->AddChild(Side.Size);
	SportsMatchUI::Fill(Head, Number, 0.f, 0.f);
	Side.More = Step(TEXT("More"), TEXT("+"), 1);

	for (int32 i = 0; i < 4; ++i)
	{
		UTextBlock* Line = B::MakeHeading(WidgetTree, Named(*FString::Printf(TEXT("Name%d"), i)), FString(), 15, RYStyle::TextMain);
		if (UVerticalBoxSlot* S = Box->AddChildToVerticalBox(Line))
		{
			S->SetPadding(FMargin(2.f, i ? 3.f : 10.f, 0.f, 0.f));
		}
		Side.Names.Add(Line);
	}
	Side.Join = B::MakeFlatButton(WidgetTree, Named(TEXT("Join")), TEXT("KATIL"), 14, RYStyle::BtnFill);
	USizeBox* JoinSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("JoinSize")));
	JoinSize->SetHeightOverride(36.f);
	JoinSize->AddChild(Side.Join);
	if (UVerticalBoxSlot* S = Box->AddChildToVerticalBox(JoinSize))
	{
		S->SetPadding(FMargin(0.f, 10.f, 0.f, 0.f));
	}
	Bind(Side.Join, [this, Team]() { Ask(ERYMatchAsk::Join, Team); });
}

void UWBP_SportsMatch::BuildChoice(UVerticalBox* Page, const TCHAR* Name, const FString& Label, const TArray<FString>& Texts, ERYMatchAsk Asks, FRYMatchChoice& Out)
{
	using B = FRocketYardUIBuilder;
	UHorizontalBox* Row = B::AddRow(WidgetTree, Page, Name, Label, 520.f);
	for (int32 i = 0; i < Texts.Num(); ++i)
	{
		UButton* Btn = B::MakeFlatButton(WidgetTree, *FString::Printf(TEXT("%s_%d"), Name, i), Texts[i], 14, RYStyle::BtnFill);
		SportsMatchUI::Fill(Row, Btn, 1.f, i + 1 < Texts.Num() ? 6.f : 0.f, VAlign_Fill);
		Bind(Btn, [this, Asks, i]() { Ask(Asks, i); });
		Out.Buttons.Add(Btn);
	}
}

void UWBP_SportsMatch::BuildLayout()
{
	using B = FRocketYardUIBuilder;
	const bool bBasket = Board && Board->GetSport() == ERYSport::Basketball;
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("MatchRoot"));
	WidgetTree->RootWidget = Root;
	const FRYWindow Window = B::AddWindow(WidgetTree, Root, TEXT("Match"), bBasket ? TEXT("BASKETBOL MAÇI") : TEXT("FUTBOL MAÇI"), FVector2D(760.f, 420.f));
	Window.Frame->ClearHeightOverride();
	Window.Frame->SetMinDesiredHeight(420.f);
	Bind(Window.CloseX, [this]() { CloseWindow(ERYWindowCloseReason::Escape); });

	UHorizontalBox* Teams = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("MatchTeams"));
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Teams))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 12.f));
	}
	BuildSide(Teams, 0);
	USizeBox* Middle = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("MatchMiddle"));
	Middle->SetWidthOverride(96.f);
	Txt_Score = B::MakeHeading(WidgetTree, TEXT("Txt_MatchScore"), TEXT("VS"), 22, RYStyle::TextDim);
	Txt_Score->SetJustification(ETextJustify::Center);
	Middle->AddChild(Txt_Score);
	SportsMatchUI::Fill(Teams, Middle, 0.f, 0.f);
	BuildSide(Teams, 1);

	TArray<FString> Names = { bBasket ? TEXT("SAYIYA") : TEXT("GOLE"), TEXT("SÜREYE"), bBasket ? TEXT("ALTIN SAYI") : TEXT("ALTIN GOL") };
	if (bBasket)
	{
		Names.Add(TEXT("SMAÇ"));
	}
	BuildChoice(Window.Main, TEXT("MatchStyle"), TEXT("Oyun tarzı"), Names, ERYMatchAsk::Style, Styles);
	TArray<FString> Goals, Times;
	if (Board)
	{
		for (const int32 N : Board->GetRow().Targets)
		{
			Goals.Add(FString::Printf(TEXT("%d %s"), N, bBasket ? TEXT("sayı") : TEXT("gol")));
		}
		for (const int32 N : Board->GetRow().Minutes)
		{
			Times.Add(FString::Printf(TEXT("%d dakika"), N));
		}
	}
	BuildChoice(Window.Main, TEXT("MatchTarget"), TEXT("Hedef"), Goals, ERYMatchAsk::Target, Targets);
	BuildChoice(Window.Main, TEXT("MatchMinutes"), TEXT("Süre"), Times, ERYMatchAsk::Minutes, Minutes);

	Txt_Style = B::MakeHeading(WidgetTree, TEXT("Txt_MatchStyle"), FString(), 14, RYStyle::TextDim);
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Txt_Style))
	{
		S->SetPadding(FMargin(4.f, 4.f, 0.f, 0.f));
	}
	Txt_Status = B::MakeHeading(WidgetTree, TEXT("Txt_MatchStatus"), FString(), 15, RYStyle::Warn);
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Txt_Status))
	{
		S->SetPadding(FMargin(4.f, 6.f, 0.f, 12.f));
	}

	UHorizontalBox* Footer = B::AddFooter(WidgetTree, Window.Main, TEXT("MatchFooter"));
	Btn_Reset = B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_MatchReset"), TEXT("SKORU SIFIRLA"), RYStyle::BtnFill, true);
	Bind(Btn_Reset, [this]() { Ask(ERYMatchAsk::ResetScore); });
	Btn_Leave = B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_MatchLeave"), TEXT("AYRIL"), RYStyle::BtnFill);
	Bind(Btn_Leave, [this]() { Ask(ERYMatchAsk::Leave); });
	Btn_Main = B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_MatchStart"), TEXT("MAÇI BAŞLAT [Enter]"), RYStyle::Accent);
	Bind(Btn_Main, [this]() { PressMain(); });
}

void UWBP_SportsMatch::Choose(FRYMatchChoice& Choice, int32 Index, bool bEnabled)
{
	for (int32 i = 0; i < Choice.Buttons.Num(); ++i)
	{
		if (Choice.Shown != Index && (Choice.Shown == INDEX_NONE || i == Choice.Shown || i == Index))
		{
			FRocketYardUIBuilder::StyleButton(Choice.Buttons[i], i == Index ? RYStyle::Accent : RYStyle::BtnFill);
		}
		Choice.Buttons[i]->SetIsEnabled(bEnabled);
	}
	Choice.Shown = Index;
}

void UWBP_SportsMatch::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	RefreshIn -= InDeltaTime;
	if (RefreshIn <= 0.f)
	{
		RefreshIn = 0.1f;
		Refresh();
	}
}

void UWBP_SportsMatch::Refresh()
{
	if (!IsValid(Board) || !Txt_Status)
	{
		return;
	}
	const FRYMatchState& Match = Board->GetMatch();
	const APlayerState* Me = GetOwningPlayerState();
	const FRYMatchPlayer* Mine = Board->FindPlayer(Me);
	const bool bOpen = Match.Phase == ERYMatchPhase::Gathering;
	const bool bRunning = Board->IsRunning();

	for (int32 Team = 0; Team < 2; ++Team)
	{
		FRYMatchSide& Side = Sides[Team];
		const int32 Size = Match.Setup.Size[Team];
		TextCache.Set(Side.Size, FString::FromInt(Size));
		int32 Row = 0;
		for (const FRYMatchPlayer& P : Match.Players)
		{
			if (P.Who && P.Team == Team && Side.Names.IsValidIndex(Row))
			{
				const FString Name = P.Who->GetPlayerName();
				TextCache.Set(Side.Names[Row], Name.Len() > 22 ? Name.Left(21) + TEXT("…") : Name);
				Side.Names[Row]->SetColorAndOpacity(FSlateColor(P.Who == Me ? RYStyle::Warn : RYStyle::TextMain));
				++Row;
			}
		}
		const bool bFull = Row >= Size;
		for (; Row < Side.Names.Num(); ++Row)
		{
			TextCache.Set(Side.Names[Row], Row < Size ? TEXT("boş yer") : Row == 0 ? TEXT("rakip yok, tek başına antrenman") : TEXT(" "));
			Side.Names[Row]->SetColorAndOpacity(FSlateColor(RYStyle::WithAlpha(RYStyle::TextDim, 0.7f)));
		}
		Side.Less->SetIsEnabled(bOpen && Size > (Team ? 0 : 1));
		Side.More->SetIsEnabled(bOpen && Size < Board->GetRow().MostPerTeam);
		const bool bHere = Mine && Mine->Team == Team;
		Side.Join->SetIsEnabled(bOpen && !bHere && !bFull);
		TextCache.Set(Cast<UTextBlock>(Side.Join->GetContent()), bHere ? TEXT("BURADASIN") : bFull && bOpen ? TEXT("DOLU") : TEXT("KATIL"));
	}

	TextCache.Set(Txt_Score, bOpen ? FString(TEXT("VS")) : FString::Printf(TEXT("%d - %d"), Board->GetScore(0), Board->GetScore(1)));
	Choose(Styles, static_cast<int32>(Match.Setup.Style), bOpen);
	const bool bToScore = Match.Setup.Style == ERYMatchStyle::ToScore || Match.Setup.Style == ERYMatchStyle::Dunks;
	const bool bToTime = Match.Setup.Style == ERYMatchStyle::ToTime;
	Choose(Targets, Match.Setup.Target, bOpen && bToScore);
	Choose(Minutes, Match.Setup.Minutes, bOpen && bToTime);
	TextCache.Set(Txt_Style, SportsMatchUI::Explain(Board->GetSport(), Match.Setup.Style));

	const FString Why = Board->WhyNotStart();
	TextCache.Set(Txt_Status, bRunning ? FString(TEXT("Maç sürüyor.")) : !Mine ? FString(TEXT("Bir takıma katıl.")) : !Why.IsEmpty() ? Why : FString(TEXT("Hazır. Hakemliği gardiyan yapacak.")));
	Txt_Status->SetColorAndOpacity(FSlateColor(!bRunning && Mine && Why.IsEmpty() ? RYStyle::Good : RYStyle::Warn));

	Btn_Reset->SetIsEnabled(bOpen);
	Btn_Leave->SetIsEnabled(Mine != nullptr);
	Btn_Main->SetIsEnabled(bRunning ? Mine != nullptr : bOpen && Mine && Why.IsEmpty());
	if (MainShown != (bRunning ? 1 : 0))
	{
		MainShown = bRunning ? 1 : 0;
		FRocketYardUIBuilder::StyleButton(Btn_Main, bRunning ? RYStyle::BadFill : RYStyle::Accent);
	}
	TextCache.Set(Cast<UTextBlock>(Btn_Main->GetContent()), bRunning ? TEXT("MAÇI BİTİR") : TEXT("MAÇI BAŞLAT [Enter]"));
}

void UWBP_SportsMatch::PressMain()
{
	if (!IsValid(Board) || !Btn_Main->GetIsEnabled())
	{
		return;
	}
	Ask(Board->IsRunning() ? ERYMatchAsk::Stop : ERYMatchAsk::Start);
	CloseWindow(ERYWindowCloseReason::Escape);
}

FReply UWBP_SportsMatch::NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return FReply::Handled();
	}
	if (InKeyEvent.GetKey() == EKeys::Enter)
	{
		if (!InKeyEvent.IsRepeat() && Board && !Board->IsRunning())
		{
			PressMain();
		}
		return FReply::Handled();
	}
	return Super::NativeOnPreviewKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_SportsMatch::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse); // a click beside the buttons must not take the keyboard away
}

void UWBP_SportsMatch::CloseWindow(ERYWindowCloseReason Reason)
{
	APlayerController* PC = GetOwningPlayer();
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(PC, this);
}
