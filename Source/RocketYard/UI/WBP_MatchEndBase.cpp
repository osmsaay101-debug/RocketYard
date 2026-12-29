#include "UI/WBP_MatchEndBase.h"
#include "Core/PS_Prisoner.h"
#include "Core/RY_SaveSubsystem.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/RYKit.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/ScaleBox.h"
#include "Components/ScaleBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/SteamLobbySubsystem.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "TimerManager.h"

namespace
{
	/** A column of the table: its title and its width. The first one has the name and under it the funny title */
	struct FEndColumn
	{
		const TCHAR* Title;
		float Width;
	};
	const FEndColumn EndColumns[] = {
		{ TEXT("MAHKÛM"), 430.f }, { TEXT("DURUM"), 110.f },
		{ TEXT("BALIK"), 84.f }, { TEXT("MISIR"), 84.f }, { TEXT("ODUN"), 84.f }, { TEXT("TAŞ"), 84.f },
		{ TEXT("KAÇAK MAL"), 118.f }, { TEXT("MÜCEVHER"), 118.f }, { TEXT("KAZANÇ"), 118.f }, { TEXT("KUMAR"), 118.f },
		{ TEXT("HÜCRE"), 84.f }, { TEXT("ROKET"), 84.f } };
	/** What the columns from the third one on show */
	constexpr ERYStat EndStats[] = { ERYStat::Fish, ERYStat::Corn, ERYStat::Wood, ERYStat::Stone, ERYStat::Goods, ERYStat::Gems, ERYStat::Earned,
		ERYStat::Gambled, ERYStat::Caught, ERYStat::RocketParts };
	static_assert(UE_ARRAY_COUNT(EndColumns) == UE_ARRAY_COUNT(EndStats) + 2, "every column but the name and the state shows a number");

	constexpr int32 EndRows = 8; // the most players there can be
	constexpr int32 TextsPerRow = UE_ARRAY_COUNT(EndColumns) + 1;
	constexpr float EndWindowWidth = 1612.f;
	constexpr float EndRowHeight = 54.f;

	USizeBox* AddEndCell(UWidgetTree* Tree, UHorizontalBox* Row, FName Name, float Width, UWidget* Content)
	{
		USizeBox* Cell = Tree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Name);
		Cell->SetWidthOverride(Width);
		Cell->AddChild(Content);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Cell))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
		return Cell;
	}
}

TSharedRef<SWidget> UWBP_MatchEndBase::RebuildWidget()
{
	if (WidgetTree && (!WidgetTree->RootWidget || !WidgetTree->FindWidget(TEXT("ResultTable"))))
	{
		WidgetTree->RootWidget = nullptr;
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MatchEndBase::BuildDefaultLayout()
{
	// G-173: a menu window like the others (FRocketYardUIBuilder::AddWindow), but without an X, and as high as there are players
	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("RootCanvas"));
	WidgetTree->RootWidget = Canvas;
	UBorder* Dim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("ResultDim"));
	Dim->SetBrushColor(RYStyle::Dim);
	Dim->SetVisibility(ESlateVisibility::HitTestInvisible);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Dim))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
	}
	USizeBox* Frame = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("ResultPanelSize"));
	Frame->SetWidthOverride(EndWindowWidth + 20.f); // the plate's own shadow
	// In the middle; smaller where the screen is narrow (4:3), never larger
	UScaleBox* Fit = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), TEXT("ResultFit"));
	Fit->SetStretch(EStretch::ScaleToFit);
	Fit->SetStretchDirection(EStretchDirection::DownOnly);
	Fit->AddChild(Frame);
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Fit))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(24.f));
	}
	UBorder* Panel = FRocketYardUIBuilder::MakeDarkPanel(WidgetTree, TEXT("ResultPanel"));
	Panel->SetPadding(FMargin(42.f, 32.f, 42.f, 38.f));
	Frame->AddChild(Panel);
	UVerticalBox* Main = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ResultMain"));
	Panel->SetContent(Main);

	UBorder* TitleTape = RYKit::TapeLine(WidgetTree, TEXT("ResultTitleTape"), TEXT("MAÇ SONUCU"), 24, -1.f, TEXT("Txt_ResultTitle"));
	Txt_ResultTitle = Cast<UTextBlock>(TitleTape->GetContent());
	FRocketYardUIBuilder::AddToVBox(Main, TitleTape, 6.f, HAlign_Center);

	Txt_ResultReason = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ResultReason"), TEXT(""), 17, RYStyle::TextDim);
	Txt_ResultReason->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Main, Txt_ResultReason, 4.f);

	AddTable(Main);

	UHorizontalBox* Footer = FRocketYardUIBuilder::AddFooter(WidgetTree, Main, TEXT("ResultFooter"));
	Btn_ReturnToMenu = FRocketYardUIBuilder::AddFooterButton(WidgetTree, Footer, TEXT("Btn_ReturnToMenu"), TEXT("Menüye Dön"), RYStyle::BtnFill, true);
	Btn_PlayAgain = FRocketYardUIBuilder::AddFooterButton(WidgetTree, Footer, TEXT("Btn_PlayAgain"), TEXT("Tekrar Oyna"), RYStyle::GoodFill);
}

void UWBP_MatchEndBase::AddTable(UVerticalBox* Main)
{
	RowCards.Reset();
	RowTexts.Reset();
	UVerticalBox* Table = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("ResultTable"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Table))
	{
		S->SetPadding(FMargin(0.f, 14.f, 0.f, 0.f));
	}

	UHorizontalBox* Head = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("ResultHead"));
	if (UVerticalBoxSlot* S = Table->AddChildToVerticalBox(Head))
	{
		S->SetPadding(FMargin(18.f, 0.f, 12.f, 6.f)); // as the cards have it
	}
	for (int32 Column = 0; Column < UE_ARRAY_COUNT(EndColumns); ++Column)
	{
		UTextBlock* Title = FRocketYardUIBuilder::MakeHeading(WidgetTree, *FString::Printf(TEXT("Head_%d"), Column), EndColumns[Column].Title, 13, RYStyle::TextDim);
		Title->SetJustification(Column == 0 ? ETextJustify::Left : ETextJustify::Center);
		AddEndCell(WidgetTree, Head, *FString::Printf(TEXT("Head_%d_Size"), Column), EndColumns[Column].Width, Title);
	}

	for (int32 Row = 0; Row < EndRows; ++Row)
	{
		auto Named = [Row](const TCHAR* What) { return FName(*FString::Printf(TEXT("Row%d_%s"), Row, What)); };
		UBorder* Card = FRocketYardUIBuilder::MakeCard(WidgetTree, Named(TEXT("Card")));
		Card->SetPadding(FMargin(18.f, 3.f, 12.f, 6.f));
		Card->SetVisibility(ESlateVisibility::Collapsed);
		if (UVerticalBoxSlot* S = Table->AddChildToVerticalBox(Card))
		{
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 1.f));
		}
		USizeBox* Height = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("Size")));
		Height->SetHeightOverride(EndRowHeight);
		Card->SetContent(Height);
		UHorizontalBox* Cells = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT("Cells")));
		Height->AddChild(Cells);

		UVerticalBox* Who = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Named(TEXT("Who")));
		UTextBlock* Name = FRocketYardUIBuilder::MakeHeading(WidgetTree, Named(TEXT("Name")), TEXT(""), 17);
		UTextBlock* Title = FRocketYardUIBuilder::MakeHeading(WidgetTree, Named(TEXT("Title")), TEXT(""), 13, RYStyle::Warn);
		for (UTextBlock* Text : { Name, Title })
		{
			// G-294: a Steam name can be long; what the column cannot hold gets smaller, never cut
			Text->SetAutoWrapText(false);
			UScaleBox* Fit = WidgetTree->ConstructWidget<UScaleBox>(UScaleBox::StaticClass(), Named(Text == Name ? TEXT("NameFit") : TEXT("TitleFit")));
			Fit->SetStretch(EStretch::ScaleToFit);
			Fit->SetStretchDirection(EStretchDirection::DownOnly);
			if (UScaleBoxSlot* S = Cast<UScaleBoxSlot>(Fit->AddChild(Text)))
			{
				S->SetHorizontalAlignment(HAlign_Left);
			}
			Who->AddChildToVerticalBox(Fit);
			RowTexts.Add(Text);
		}
		AddEndCell(WidgetTree, Cells, Named(TEXT("Who_Size")), EndColumns[0].Width, Who);
		for (int32 Column = 1; Column < UE_ARRAY_COUNT(EndColumns); ++Column)
		{
			UTextBlock* Text = FRocketYardUIBuilder::MakeHeading(WidgetTree, Named(*FString::Printf(TEXT("%d"), Column)), TEXT(""), 17);
			Text->SetJustification(ETextJustify::Center);
			AddEndCell(WidgetTree, Cells, Named(*FString::Printf(TEXT("%d_Size"), Column)), EndColumns[Column].Width, Text);
			RowTexts.Add(Text);
		}
		RowCards.Add(Card);
	}
}

void UWBP_MatchEndBase::ShowLines(TArray<FRYMatchEndLine> Lines)
{
	Lines.StableSort([](const FRYMatchEndLine& A, const FRYMatchEndLine& B)
	{
		return A.Stats.bEscaped != B.Stats.bEscaped ? A.Stats.bEscaped : A.Stats.Earned > B.Stats.Earned;
	});
	TArray<FRYMatchStats> Stats;
	for (const FRYMatchEndLine& Line : Lines)
	{
		Stats.Add(Line.Stats);
	}
	const TArray<FText> Titles = RYStats::Titles(Stats);

	for (int32 Row = 0; Row < RowCards.Num() && RowTexts.Num() >= (Row + 1) * TextsPerRow; ++Row)
	{
		const bool bUsed = Lines.IsValidIndex(Row);
		RowCards[Row]->SetVisibility(bUsed ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (!bUsed)
		{
			continue;
		}
		const FRYMatchEndLine& Line = Lines[Row];
		FSlateBrush Own = RYKit::Card();
		if (Line.bOwn)
		{
			RYKit::Button(RYStyle::BtnFill, Own);
		}
		RowCards[Row]->SetBrush(Own);

		const TObjectPtr<UTextBlock>* Texts = &RowTexts[Row * TextsPerRow];
		auto Write = [](UTextBlock* Text, const FString& What, const FLinearColor& Colour)
		{
			Text->SetText(FText::FromString(What));
			Text->SetColorAndOpacity(FSlateColor(Colour));
		};
		Write(Texts[0], Line.Name, Line.bOwn ? RYStyle::Warn : RYStyle::TextMain);
		Texts[1]->SetText(Titles[Row]);
		Write(Texts[2], Line.Stats.bEscaped ? TEXT("KAÇTI") : TEXT("KALDI"), Line.Stats.bEscaped ? RYStyle::Good : RYStyle::TextDim);
		for (int32 i = 0; i < UE_ARRAY_COUNT(EndStats); ++i)
		{
			const int32 Count = Line.Stats.Get(EndStats[i]);
			const bool bMoney = EndStats[i] == ERYStat::Earned || EndStats[i] == ERYStat::Gambled;
			FString Shown = (bMoney ? TEXT("$") : TEXT("")) + FString::FromInt(FMath::Abs(Count));
			FLinearColor Colour = Count != 0 ? RYStyle::TextMain : RYStyle::WithAlpha(RYStyle::TextDim, 0.55f);
			if (EndStats[i] == ERYStat::Gambled && Count != 0)
			{
				Shown = (Count > 0 ? TEXT("+") : TEXT("-")) + Shown;
				Colour = Count > 0 ? RYStyle::Good : RYStyle::Bad;
			}
			Write(Texts[3 + i], Shown, Colour);
		}
	}
}

void UWBP_MatchEndBase::RefreshTable()
{
	const UWorld* World = GetWorld();
	const AGameStateBase* State = World ? World->GetGameState() : nullptr;
	if (!State)
	{
		return;
	}
	TArray<const APS_Prisoner*> Players;
	for (const APlayerState* PS : State->PlayerArray)
	{
		const APS_Prisoner* Player = Cast<APS_Prisoner>(PS);
		if (Player && !Player->IsInactive())
		{
			Players.Add(Player);
		}
	}
	// The same order on every machine, whoever joined it when
	Players.Sort([](const APS_Prisoner& A, const APS_Prisoner& B) { return A.GetPlayerId() < B.GetPlayerId(); });

	const APlayerState* Mine = GetOwningPlayer() ? GetOwningPlayer()->PlayerState.Get() : nullptr;
	TArray<FRYMatchEndLine> Lines;
	for (const APS_Prisoner* Player : Players)
	{
		Lines.Add({ Player->GetPlayerName(), Player->Stats, Player == Mine });
	}
	ShowLines(MoveTemp(Lines));
}

bool UWBP_MatchEndBase::IsHostOrSolo() const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	const ENetMode NetMode = World->GetNetMode();
	return NetMode == NM_ListenServer || NetMode == NM_Standalone;
}

void UWBP_MatchEndBase::NativeConstruct()
{
	Super::NativeConstruct();

	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->OnClicked.AddDynamic(this, &UWBP_MatchEndBase::HandlePlayAgainClicked);
		Btn_PlayAgain->SetVisibility(IsHostOrSolo() ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
	if (Btn_ReturnToMenu)
	{
		Btn_ReturnToMenu->OnClicked.AddDynamic(this, &UWBP_MatchEndBase::HandleReturnClicked);
		if (UTextBlock* ReturnLbl = Cast<UTextBlock>(Btn_ReturnToMenu->GetChildAt(0)))
		{
			ReturnLbl->SetText(FText::FromString(TEXT("Menüye Dön")));
		}
	}

	RefreshTable();
	if (UWorld* World = GetWorld(); World && World->IsGameWorld())
	{
		// The last numbers can come in after the screen has opened, and somebody can leave
		World->GetTimerManager().SetTimer(RefreshTimer, this, &UWBP_MatchEndBase::RefreshTable, 0.5f, true);
	}
}

void UWBP_MatchEndBase::NativeDestruct()
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(RefreshTimer);
	}
	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->OnClicked.RemoveDynamic(this, &UWBP_MatchEndBase::HandlePlayAgainClicked);
	}
	if (Btn_ReturnToMenu)
	{
		Btn_ReturnToMenu->OnClicked.RemoveDynamic(this, &UWBP_MatchEndBase::HandleReturnClicked);
	}

	Super::NativeDestruct();
}

void UWBP_MatchEndBase::InitMatchResult(bool bEscaped, const FText& Reason)
{
	if (Txt_ResultTitle)
	{
		Txt_ResultTitle->SetText(bEscaped
			? FText::FromString(TEXT("ADADAN KAÇTIN!"))
			: FText::FromString(TEXT("KAYBETTİNİZ")));
		Txt_ResultTitle->SetColorAndOpacity(FSlateColor(bEscaped ? RYKit::InkGood : RYKit::InkBad)); // on tape
	}

	if (Txt_ResultReason)
	{
		Txt_ResultReason->SetText(Reason);
	}

	if (Btn_PlayAgain)
	{
		Btn_PlayAgain->SetVisibility(IsHostOrSolo() ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	}
}

void UWBP_MatchEndBase::PlayAgain()
{
	UWorld* World = GetWorld();
	if (!World || !IsHostOrSolo())
	{
		return;
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();

	if (URY_SaveSubsystem* Saves = URY_SaveSubsystem::GetSaveSubsystem(World))
	{
		Saves->StartNewGame(); // G-96: the save of the island they got away from stays
	}
	const FString MapName = UWorld::RemovePIEPrefix(World->GetOutermost()->GetName());
	if (World->GetNetMode() == NM_ListenServer)
	{
		World->ServerTravel(MapName + TEXT("?listen"));
	}
	else
	{
		UGameplayStatics::OpenLevel(World, FName(*MapName));
	}
}

void UWBP_MatchEndBase::ReturnToMenu()
{
	UWorld* World = GetWorld();
	APlayerController* PC = GetOwningPlayer();

	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();

	if (!World)
	{
		return;
	}

	if (UGameInstance* GI = World->GetGameInstance())
	{
		if (USteamLobbySubsystem* LobbySub = GI->GetSubsystem<USteamLobbySubsystem>())
		{
			LobbySub->DestroyCurrentLobby();
		}
	}

	const FString TargetMap = MainMenuMapPath.IsEmpty()
		? FString(TEXT("/Game/Maps/TestMaps/Map_MainMenu"))
		: MainMenuMapPath;

	// Joined client disconnects ONLY itself and loads the main menu locally; host stays in game.
	if (World->GetNetMode() == NM_Client && PC)
	{
		PC->ClientTravel(TargetMap, TRAVEL_Absolute);
		return;
	}

	UGameplayStatics::OpenLevel(World, FName(*TargetMap));
}

void UWBP_MatchEndBase::HandlePlayAgainClicked()
{
	PlayAgain();
}

void UWBP_MatchEndBase::HandleReturnClicked()
{
	ReturnToMenu();
}

void UWBP_MatchEndBase::CloseWindow(ERYWindowCloseReason Reason)
{
	// The end screen stays until the player picks "Tekrar oyna" or "Ana menu"
}
