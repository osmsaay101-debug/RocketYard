#include "UI/WBP_SportsHUD.h"

#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "GameFramework/PlayerState.h"
#include "UI/RYScrapStyle.h"

TSharedRef<SWidget> UWBP_SportsHUD::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible);
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SportsRoot"));
		WidgetTree->RootWidget = Root;
		UVerticalBox* Column = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SportsColumn"));
		if (UCanvasPanelSlot* S = Root->AddChildToCanvas(Column))
		{
			S->SetAnchors(FAnchors(0.5f, 0.03f, 0.5f, 0.03f)); // under the HUD's clock
			S->SetAlignment(FVector2D(0.5f, 0.f));
			S->SetPosition(FVector2D(0.f, 44.f));
			S->SetAutoSize(true);
		}

		UBorder* Card = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SportsCard"));
		Card->SetBrush(RYScrap::Card());
		Card->SetPadding(FMargin(26.f, 10.f, 26.f, 12.f));
		if (UVerticalBoxSlot* S = Column->AddChildToVerticalBox(Card))
		{
			S->SetHorizontalAlignment(HAlign_Center);
		}
		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SportsRow"));
		Card->SetContent(Row);
		auto Number = [&](const TCHAR* Name, const FLinearColor& Color)
		{
			UTextBlock* T = RYScrap::Text(WidgetTree, Name, 32, Color, true);
			T->SetJustification(ETextJustify::Center);
			USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), Name));
			Size->SetMinDesiredWidth(54.f);
			Size->AddChild(T);
			if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Size))
			{
				S->SetVerticalAlignment(VAlign_Center);
			}
			return T;
		};
		Txt_Red = Number(TEXT("Txt_SportsRed"), RYScrap::FromHex(0xFF8A78));
		UVerticalBox* Middle = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SportsMiddle"));
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Middle))
		{
			S->SetPadding(FMargin(16.f, 0.f, 16.f, 0.f));
			S->SetVerticalAlignment(VAlign_Center);
		}
		Txt_Clock = RYScrap::Text(WidgetTree, TEXT("Txt_SportsClock"), 19, RYScrap::Pen, true);
		Txt_Clock->SetJustification(ETextJustify::Center);
		Middle->AddChildToVerticalBox(Txt_Clock);
		Txt_Under = RYScrap::Text(WidgetTree, TEXT("Txt_SportsUnder"), 15, RYScrap::PenDim);
		Txt_Under->SetJustification(ETextJustify::Center);
		Middle->AddChildToVerticalBox(Txt_Under);
		Txt_Blue = Number(TEXT("Txt_SportsBlue"), RYScrap::FromHex(0x8FC0FF));

		UTextBlock* News = nullptr;
		NewsLine = RYScrap::PaintedLine(WidgetTree, TEXT("SportsNews"), 20, &News);
		Txt_News = News;
		if (UVerticalBoxSlot* S = Column->AddChildToVerticalBox(NewsLine))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetPadding(FMargin(0.f, 4.f, 0.f, 0.f));
		}
		NewsLine->SetVisibility(ESlateVisibility::Collapsed);

		Txt_Big = RYScrap::Text(WidgetTree, TEXT("Txt_SportsBig"), 92, RYScrap::Cream, true);
		Txt_Big->SetShadowOffset(FVector2D(3.f, 4.f));
		Txt_Big->SetShadowColorAndOpacity(FLinearColor(0.f, 0.f, 0.f, 0.7f));
		if (UCanvasPanelSlot* S = Root->AddChildToCanvas(Txt_Big))
		{
			S->SetAnchors(FAnchors(0.5f, 0.36f, 0.5f, 0.36f));
			S->SetAlignment(FVector2D(0.5f, 0.5f));
			S->SetAutoSize(true);
		}
	}
	return Super::RebuildWidget();
}

void UWBP_SportsHUD::Say(const FString& InLine, ERYTactileHudTone Tone, float Seconds)
{
	Line = InLine;
	LineTone = Tone;
	LineFor = Seconds;
	RYScrap::PaintLine(NewsLine, Tone);
}

void UWBP_SportsHUD::Add(ERYMatchNews News, int32 Team, const APlayerState* Who, int32 Number)
{
	using Tone = ERYTactileHudTone;
	const FString Name = Who ? Who->GetPlayerName() : FString(TEXT("Biri"));
	const TCHAR* Of = Team == 0 ? TEXT("kırmızının") : TEXT("mavinin");
	const bool bAlone = Board && Board->GetMatch().Setup.Size[1] == 0;
	const FRYMatchPlayer* P = Board && Who ? Board->FindPlayer(Who) : nullptr;
	switch (News)
	{
	case ERYMatchNews::Called:    Say(TEXT("Gardiyan hakemlik için geliyor."), Tone::Neutral, 4.f); break;
	case ERYMatchNews::Begins:    Say(TEXT("Maç başladı!"), Tone::Good, 2.5f); break;
	case ERYMatchNews::GoesOn:    Say(Team < 0 ? FString(TEXT("Oyna!")) : FString::Printf(TEXT("Oyna! Top %s."), Of), Tone::Neutral, 2.f); break;
	case ERYMatchNews::Basket:    Say(FString::Printf(TEXT("%s: %d sayı!"), *Name, Number), Tone::Good, 2.5f); break;
	case ERYMatchNews::Dunk:      Say(FString::Printf(TEXT("SMAÇ! %s"), *Name), Tone::Good, 3.f); break;
	case ERYMatchNews::Goal:
		Say(!Who ? FString(TEXT("GOL!")) : P && P->Team != Team ? FString::Printf(TEXT("%s kendi kalesine attı!"), *Name) : FString::Printf(TEXT("GOL! %s"), *Name), Tone::Good, 3.f);
		break;
	case ERYMatchNews::NotCleared:    Say(TEXT("Sayılmadı: topu önce üçlük çizgisinin dışına çıkar."), Tone::Warn, 3.5f); break;
	case ERYMatchNews::NotAtRing:     Say(TEXT("Sayılmadı: yalnızca smaç ve turnike."), Tone::Warn, 3.f); break;
	case ERYMatchNews::Out:           Say(Team < 0 ? FString(TEXT("Top dışarıda.")) : FString::Printf(TEXT("Top dışarıda, sıra %s."), Of), Tone::Warn, 2.5f); break;
	case ERYMatchNews::Foul:          Say(FString::Printf(TEXT("Faul! %s sarı kart gördü."), *Name), Tone::Bad, 3.f); break;
	case ERYMatchNews::Penalty:       Say(FString::Printf(TEXT("PENALTI! %s sarı kart gördü."), *Name), Tone::Bad, 3.f); break;
	case ERYMatchNews::RedCard:       Say(FString::Printf(TEXT("Kırmızı kart! %s bir süre topa dokunamaz."), *Name), Tone::Bad, 3.5f); break;
	case ERYMatchNews::KeeperTooLong: Say(FString::Printf(TEXT("%s topu elinde çok tuttu."), *Name), Tone::Warn, 2.5f); break;
	case ERYMatchNews::Steal:         Say(FString::Printf(TEXT("%s topu kaptı!"), *Name), Tone::Neutral, 2.f); break;
	case ERYMatchNews::Block:         Say(FString::Printf(TEXT("BLOK! %s"), *Name), Tone::Neutral, 2.5f); break;
	case ERYMatchNews::Assist:        Say(FString::Printf(TEXT("%s   Asist: %s"), *Line, *Name), Tone::Good, 3.5f); break;
	case ERYMatchNews::Travel:        Say(FString::Printf(TEXT("Hatalı yürüme! %s topu sektirmedi."), *Name), Tone::Warn, 3.f); break;
	case ERYMatchNews::GoldenNext:    Say(TEXT("Süre bitti, berabere. Sonraki sayı kazandırır!"), Tone::Warn, 4.f); break;
	case ERYMatchNews::Ends:
		Say(bAlone ? FString(TEXT("Antrenman bitti.")) : Team == 2 ? FString(TEXT("Berabere bitti.")) : FString(Team == 0 ? TEXT("KIRMIZI KAZANDI!") : TEXT("MAVİ KAZANDI!")), Tone::Good, 9.f);
		break;
	case ERYMatchNews::Cancelled:     Say(TEXT("Maç yarıda kaldı."), Tone::Warn, 2.5f); break;
	}
}

void UWBP_SportsHUD::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	if (!IsValid(Board) || !Txt_Clock)
	{
		return;
	}
	const FRYMatchState& Match = Board->GetMatch();
	TextCache.Set(Txt_Red, FString::FromInt(Board->GetScore(0)));
	TextCache.Set(Txt_Blue, FString::FromInt(Board->GetScore(1)));
	const int32 Left = FMath::CeilToInt(Board->GetClock());
	TextCache.Set(Txt_Clock, FString::Printf(TEXT("%d:%02d"), Left / 60, Left % 60));

	// What to do now, always there; the news come and go under it
	const FRYMatchPlayer* Me = Board->FindPlayer(GetOwningPlayerState());
	FString Under;
	if (Match.Phase == ERYMatchPhase::Calling)
	{
		Under = TEXT("hakem geliyor");
	}
	else if (Match.Phase == ERYMatchPhase::Over)
	{
		Under = TEXT("sonuç");
	}
	else if (Me && Me->BackAt > Board->ServerNow())
	{
		Under = FString::Printf(TEXT("ceza %d sn"), FMath::CeilToInt(Me->BackAt - Board->ServerNow()));
	}
	else if (Match.bTakeOut)
	{
		Under = TEXT("önce çizgi dışına");
	}
	else if (Match.Turn >= 0)
	{
		Under = Match.Turn == 0 ? TEXT("top kırmızının") : TEXT("top mavinin");
	}
	else if (Match.Setup.Style == ERYMatchStyle::ToTime)
	{
		Under = TEXT("süreye");
	}
	else if (Match.Setup.Style == ERYMatchStyle::Golden)
	{
		Under = Board->GetSport() == ERYSport::Football ? TEXT("ilk gol kazanır") : TEXT("ilk sayı kazanır");
	}
	else if (Board->GetRow().Targets.IsValidIndex(Match.Setup.Target))
	{
		Under = FString::Printf(TEXT("hedef %d"), Board->GetRow().Targets[Match.Setup.Target]);
	}
	TextCache.Set(Txt_Under, Under);

	const float Wait = static_cast<float>(Match.StartsAt - Board->ServerNow());
	TextCache.Set(Txt_Big, Match.Phase == ERYMatchPhase::Countdown && Wait > 0.f ? FString::FromInt(FMath::CeilToInt(Wait)) : FString(TEXT(" ")));

	LineFor = FMath::Max(0.f, LineFor - InDeltaTime);
	TextCache.Set(Txt_News, Line);
	NewsLine->SetVisibility(LineFor > 0.f ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
	NewsLine->SetRenderOpacity(FMath::Min(1.f, LineFor * 4.f));
}
