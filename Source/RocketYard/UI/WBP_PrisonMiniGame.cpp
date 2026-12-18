#include "UI/WBP_PrisonMiniGame.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Activities/ArmWrestleTable.h"
#include "Activities/CookingSpot.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_AdminPanel.h"

namespace
{
	constexpr float TrackWidth = 460.f;
	constexpr float TrackHeight = 30.f;
	constexpr float NeedleWidth = 8.f;
	constexpr int32 NumPins = 3;
	constexpr float DiceRollSeconds = 1.1f;

	// G-18 glass look: colours by meaning
	const FLinearColor TextGood = RYStyle::Good;
	const FLinearColor TextBad = RYStyle::Bad;

	/** The window's accent colour per mini-game (lock pick, cooking, dice, arm wrestle) */
	FLinearColor ModeAccent(EPrisonMiniGame InMode)
	{
		switch (InMode)
		{
		case EPrisonMiniGame::LockPick:   return RYStyle::Accent;
		case EPrisonMiniGame::Cooking:    return RYStyle::Warn;
		case EPrisonMiniGame::Dice:       return RYStyle::Warn;
		case EPrisonMiniGame::ArmWrestle: return RYStyle::Bad;
		default:                          return RYStyle::Accent;
		}
	}
}

void UWBP_PrisonMiniGame::StartMiniGame(APrisonMiniGameActor* InSource)
{
	Source = InSource;
	Mode = InSource ? InSource->GetMiniGame() : EPrisonMiniGame::LockPick;
	SetIsFocusable(true);
}

TSharedRef<SWidget> UWBP_PrisonMiniGame::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_PrisonMiniGame::BuildDefaultLayout()
{
	const bool bDice = Mode == EPrisonMiniGame::Dice;
	const FLinearColor Accent = ModeAccent(Mode);
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredGlassModal(WidgetTree, FVector2D(560.f, bDice ? 440.f : 370.f), Accent);
	if (!Box)
	{
		return;
	}

	const TCHAR* Titles[] = { TEXT("HUCRE KILIDI"), TEXT("VARIL IZGARA"), TEXT("ZAR MASASI"), TEXT("BILEK GURESI") };
	const TCHAR* Hints[] = {
		TEXT("Igne yesildeyken [SPACE] bas. 3 pimi ust uste dusur."),
		TEXT("Isi yukseliyor: yesildeyken [SPACE] ile atesten al."),
		TEXT("Iki zar at, kasayi gec. Duses 3 kat oder."),
		TEXT("[SPACE] tusuna durmadan bas, bilegi bukulen kaybeder!"),
	};
	const int32 ModeIdx = static_cast<int32>(Mode);

	const auto AddCenteredText = [this, Box](const TCHAR* Name, const FString& Text, int32 Size, const FLinearColor& Color)
	{
		UTextBlock* Block = FRocketYardUIBuilder::MakeText(WidgetTree, Name, Text, Size, Color);
		Block->SetJustification(ETextJustify::Center);
		FRocketYardUIBuilder::AddToVBox(Box, Block, 5.f);
		return Block;
	};

	UTextBlock* Header = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_Header"), Titles[ModeIdx], 20, RYStyle::TextMain);
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 3.f);
	AddCenteredText(TEXT("Txt_Hint"), Hints[ModeIdx], 13, RYStyle::TextDim);
	Txt_Info = AddCenteredText(TEXT("Txt_Info"), TEXT(" "), 16, RYStyle::TextMain);

	if (bDice)
	{
		for (const int32 Bet : { 25, 50, 100 })
		{
			AddClickButton(Box, FString::Printf(TEXT("Btn_Bet%d"), Bet), FString::Printf(TEXT("$%d BAHIS"), Bet), RYStyle::Warn, [this, Bet]() { PlaceBet(Bet); });
		}
	}
	else
	{
		AddTrack(Box);
		AddClickButton(Box, TEXT("Btn_Action"), Mode == EPrisonMiniGame::ArmWrestle ? TEXT("[SPACE] BASTIR!") : TEXT("[SPACE] DUR"), Mode == EPrisonMiniGame::ArmWrestle ? RYStyle::Warn : RYStyle::Good, [this]() { PressAction(); });
	}

	Txt_Feedback = AddCenteredText(TEXT("Txt_Feedback"), TEXT(" "), 15, RYStyle::TextMain);
	AddClickButton(Box, TEXT("Btn_Close"), TEXT("[ESC] BIRAK"), RYStyle::TextDim, [this]() { GiveUp(); });

	switch (Mode)
	{
	case EPrisonMiniGame::LockPick:
		StartPin(0);
		break;
	case EPrisonMiniGame::Cooking:
		if (const ACookingSpot* Spot = Cast<ACookingSpot>(Source.Get()))
		{
			NeedleSpeed = Spot->GetCurrentNeedleSpeed();
			PlaceZone(Spot->GetCurrentZoneStart(), Spot->GetCurrentZoneWidth());
		}
		else
		{
			NeedleSpeed = FMath::FRandRange(0.28f, 0.42f);
			PlaceZone(FMath::FRandRange(0.55f, 0.78f), 0.14f);
		}
		break;
	case EPrisonMiniGame::ArmWrestle:
		// Green half = my side, red half = the opponent's
		NeedlePosition = 0.5f;
		PlaceZone(0.5f, 0.5f);
		PlaceNeedle(NeedlePosition);
		break;
	default:
		break;
	}
}

void UWBP_PrisonMiniGame::AddTrack(UVerticalBox* Box)
{
	// Slim rounded track: a subtle rim around a dark groove
	UBorder* Frame = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TrackFrame"));
	Frame->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::WithAlpha(RYStyle::TextMain, 0.16f), 8.f, 1.f));
	Frame->SetBrushColor(FLinearColor::White);
	Frame->SetPadding(FMargin(3.f));
	FRocketYardUIBuilder::AddToVBox(Box, Frame, 10.f, HAlign_Center);

	// Arm wrestle: the red groove is the opponent's half
	UBorder* Background = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TrackBg"));
	Background->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(
		Mode == EPrisonMiniGame::ArmWrestle ? RYStyle::WithAlpha(RYStyle::Bad, 0.45f) : FLinearColor(0.f, 0.f, 0.f, 0.35f),
		FLinearColor::Transparent, 5.f, 0.f));
	Background->SetBrushColor(FLinearColor::White);
	Background->SetPadding(FMargin(0.f));
	Frame->AddChild(Background);

	USizeBox* TrackBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TrackSize"));
	TrackBox->SetWidthOverride(TrackWidth);
	TrackBox->SetHeightOverride(TrackHeight);
	Background->AddChild(TrackBox);

	UOverlay* Layers = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("TrackLayers"));
	TrackBox->AddChild(Layers);

	const auto AddLayer = [this, Layers](const TCHAR* Name, const FSlateBrush& Brush, USizeBox*& OutSizer)
	{
		UBorder* Layer = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), Name);
		Layer->SetBrush(Brush);
		Layer->SetBrushColor(FLinearColor::White);
		Layer->SetPadding(FMargin(0.f));
		if (UOverlaySlot* LayerSlot = Layers->AddChildToOverlay(Layer))
		{
			LayerSlot->SetHorizontalAlignment(HAlign_Left);
			LayerSlot->SetVerticalAlignment(VAlign_Fill);
		}
		OutSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), Name));
		OutSizer->SetHeightOverride(TrackHeight);
		Layer->AddChild(OutSizer);
		return Layer;
	};

	USizeBox* Sizer = nullptr;
	// Green zone band; off-white needle with a thin dark outline
	ZoneWidget = AddLayer(TEXT("Zone"), FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::Good, 0.55f), RYStyle::WithAlpha(RYStyle::Good, 0.90f), 5.f, 1.f), Sizer);
	ZoneSizer = Sizer;
	NeedleWidget = AddLayer(TEXT("Needle"), FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor(0.97f, 0.95f, 0.90f, 1.f), FLinearColor(0.f, 0.f, 0.f, 0.80f), 3.f, 1.5f), Sizer);
	Sizer->SetWidthOverride(NeedleWidth);
}

void UWBP_PrisonMiniGame::AddClickButton(UVerticalBox* Box, const FString& Name, const FString& Label, const FLinearColor& Color, TFunction<void()> OnClick)
{
	// Color is the button's accent rim (G-18 glass button)
	UButton* Button = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, FName(*Name), Label, Color);
	UAdminPanelClick* Handler = NewObject<UAdminPanelClick>(this);
	Handler->Callback = [this, Action = MoveTemp(OnClick)]()
	{
		// The clicked button took the keyboard, and SPACE would press it again
		SetKeyboardFocus();
		Action();
	};
	ClickHandlers.Add(Handler);
	Button->OnClicked.AddDynamic(Handler, &UAdminPanelClick::HandleClicked);
	FRocketYardUIBuilder::AddToVBox(Box, Button, 4.f);
}

void UWBP_PrisonMiniGame::PlaceZone(float Start, float Width)
{
	ZoneStart = Start;
	ZoneWidth = Width;
	if (ZoneSizer && ZoneWidget)
	{
		ZoneSizer->SetWidthOverride(Width * TrackWidth);
		ZoneWidget->SetRenderTranslation(FVector2D(Start * TrackWidth, 0.f));
	}
}

void UWBP_PrisonMiniGame::PlaceNeedle(float Position)
{
	if (NeedleWidget)
	{
		NeedleWidget->SetRenderTranslation(FVector2D(FMath::Clamp(Position, 0.f, 1.f) * (TrackWidth - NeedleWidth), 0.f));
	}
}

void UWBP_PrisonMiniGame::SetInfo(const FString& Text)
{
	if (Txt_Info)
	{
		Txt_Info->SetText(FText::FromString(Text));
	}
}

void UWBP_PrisonMiniGame::StartPin(int32 NewPin)
{
	Pin = NewPin;
	const float Width = 0.20f - 0.045f * Pin;
	PlaceZone(FMath::FRandRange(0.10f, 0.90f - Width), Width);
	NeedleSpeed = (0.75f + 0.20f * Pin) * (NeedleSpeed < 0.f ? -1.f : 1.f);
	SetInfo(FString::Printf(TEXT("Pim %d / %d"), Pin + 1, NumPins));
}

void UWBP_PrisonMiniGame::SendInput(int32 Value) const
{
	APC_PrisonerController* Player = GetOwningPlayer<APC_PrisonerController>();
	if (Player && Source.IsValid())
	{
		Player->Server_MiniGameInput(Source.Get(), Value);
	}
}

void UWBP_PrisonMiniGame::PressAction()
{
	if (!bRunning)
	{
		return;
	}

	const bool bInZone = NeedlePosition >= ZoneStart && NeedlePosition <= ZoneStart + ZoneWidth;
	switch (Mode)
	{
	case EPrisonMiniGame::LockPick:
		if (!bInZone)
		{
			ShowFeedback(TEXT("Tel kaydi, pimler geri dustu!"), false, false);
			SendInput(0);
			StartPin(0);
		}
		else if (Pin + 1 < NumPins)
		{
			ShowFeedback(TEXT("Tik! Pim oturdu."), true, false);
			SendInput(1);
			StartPin(Pin + 1);
		}
		else
		{
			bRunning = false;
			SendInput(1);
		}
		break;

	case EPrisonMiniGame::Cooking:
	{
		bRunning = false;
		// Client only signals "take off fire now"; server computes quality from elapsed time
		SendInput(1);
		break;
	}

	case EPrisonMiniGame::ArmWrestle:
		++UnsentPresses;
		break;

	default:
		break;
	}
}

void UWBP_PrisonMiniGame::PlaceBet(int32 Bet)
{
	if (bRunning && RollTimer <= 0.f)
	{
		RollTimer = DiceRollSeconds;
		SendInput(Bet);
	}
}

void UWBP_PrisonMiniGame::ShowFeedback(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed)
{
	if (Mode == EPrisonMiniGame::Dice && !bRoundPlayed)
	{
		// Rejection (insufficient coins, invalid bet, cooldown, closed): show immediately without fake dice roll
		RollTimer = 0.f;
	}
	if (Txt_Feedback)
	{
		Txt_Feedback->SetText(FText::FromString(Message));
		Txt_Feedback->SetColorAndOpacity(FSlateColor(bGood ? TextGood : TextBad));
		if (RollTimer <= 0.f)
		{
			Txt_Feedback->SetVisibility(ESlateVisibility::HitTestInvisible);
		}
	}
	if (bClose)
	{
		bRunning = false;
		CloseTimer = 1.6f;
	}
}

void UWBP_PrisonMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (CloseTimer > 0.f)
	{
		CloseTimer -= InDeltaTime;
		if (CloseTimer <= 0.f)
		{
			CloseMiniGame();
		}
		return;
	}

	// Tased, walked off or the game is over: leave the screen
	const APC_PrisonerController* Player = GetOwningPlayer<APC_PrisonerController>();
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!Prisoner || !Source.IsValid() || !Source->CanPlay(Player))
	{
		CloseMiniGame();
		return;
	}

	switch (Mode)
	{
	case EPrisonMiniGame::LockPick:
		if (bRunning)
		{
			NeedlePosition += NeedleSpeed * InDeltaTime;
			if (NeedlePosition <= 0.f || NeedlePosition >= 1.f)
			{
				NeedlePosition = FMath::Clamp(NeedlePosition, 0.f, 1.f);
				NeedleSpeed = -NeedleSpeed;
			}
			PlaceNeedle(NeedlePosition);
		}
		break;

	case EPrisonMiniGame::Cooking:
		if (bRunning)
		{
			NeedlePosition += NeedleSpeed * InDeltaTime;
			PlaceNeedle(NeedlePosition);
			SetInfo(NeedlePosition < ZoneStart ? TEXT("Cig...") : (NeedlePosition <= ZoneStart + ZoneWidth ? TEXT("TAM KIVAMINDA!") : TEXT("YANIYOR!")));
			if (NeedlePosition >= 1.f)
			{
				PressAction();
			}
		}
		break;

	case EPrisonMiniGame::Dice:
		RollTimer -= InDeltaTime;
		SetInfo(RollTimer > 0.f
			? FString::Printf(TEXT("Zarlar donuyor...  %d  %d"), FMath::RandRange(1, 6), FMath::RandRange(1, 6))
			: FString::Printf(TEXT("Cebin: $%d"), Prisoner->GetStashComponent()->PersonalBlackMarketCoins));
		if (Txt_Feedback)
		{
			Txt_Feedback->SetVisibility(RollTimer > 0.f ? ESlateVisibility::Hidden : ESlateVisibility::HitTestInvisible);
		}
		break;

	case EPrisonMiniGame::ArmWrestle:
		if (const AArmWrestleTable* Table = Cast<AArmWrestleTable>(Source.Get()))
		{
			const bool bFight = Table->GetState() == EArmWrestleState::Fight;
			const int32 Seconds = FMath::CeilToInt(Table->GetSecondsLeft());
			// F5-09: the grip shows how hard you can still push; hammering the key cramps the arm
			const int32 GripPct = FMath::RoundToInt(Table->GetGripFor(Prisoner) * 100.f);
			SetInfo(!bFight
				? FString::Printf(TEXT("Rakip bekleniyor... %d sn sonra Iri Kemal oturur"), Seconds)
				: Table->IsCrampedFor(Prisoner)
					? FString::Printf(TEXT("KRAMP! Kolun kaydi, bekle...  %d sn"), Seconds)
					: FString::Printf(TEXT("BASTIR! %d sn   Kavrama %%%d%s"), Seconds, GripPct, GripPct < 35 ? TEXT(" - YAVASLA!") : TEXT("")));

			const float Target = bFight ? 0.5f + 0.5f * Table->GetBalanceFor(Prisoner) : 0.5f;
			NeedlePosition = FMath::FInterpTo(NeedlePosition, Target, InDeltaTime, 10.f);
			PlaceNeedle(NeedlePosition);

			SendTimer -= InDeltaTime;
			if (!bFight)
			{
				UnsentPresses = 0;
			}
			else if (SendTimer <= 0.f && UnsentPresses > 0)
			{
				SendInput(UnsentPresses);
				UnsentPresses = 0;
				SendTimer = 0.15f;
			}
		}
		break;
	}
}

FReply UWBP_PrisonMiniGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		GiveUp();
		return FReply::Handled();
	}
	if (InKeyEvent.GetKey() == EKeys::SpaceBar)
	{
		if (!InKeyEvent.IsRepeat())
		{
			PressAction();
		}
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_PrisonMiniGame::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	// A click beside the buttons must not take the keyboard away from the game
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

void UWBP_PrisonMiniGame::GiveUp()
{
	if ((Mode == EPrisonMiniGame::ArmWrestle || Mode == EPrisonMiniGame::LockPick || Mode == EPrisonMiniGame::Cooking) && bRunning)
	{
		SendInput(-1);
	}
	CloseMiniGame();
}

void UWBP_PrisonMiniGame::CloseMiniGame()
{
	if (APlayerController* Player = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(Player, this);
	}
	RemoveFromParent();
}

void UWBP_PrisonMiniGame::CloseWindow(ERYWindowCloseReason Reason)
{
	// Gives up a running round (the server is told) and closes
	GiveUp();
}
