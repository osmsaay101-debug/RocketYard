#include "UI/WBP_CaveWeakSpotMiniGame.h"
#include "Cave/CaveWorkNode.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Framework/Application/SlateApplication.h"
#include "Components/SizeBox.h"

namespace
{
	/** G-18: the crack is a bright rounded plate; its colour comes from SetBackgroundColor (a white brush tinted per hit) */
	void StyleCrackButton(UButton* Btn)
	{
		if (!Btn)
		{
			return;
		}
		FButtonStyle Style = Btn->GetStyle();
		Style.SetNormal(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor(1.f, 1.f, 1.f, 0.92f), FLinearColor(1.f, 0.95f, 0.80f, 0.70f), 8.f, 1.5f));
		Style.SetHovered(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor(1.f, 1.f, 1.f, 1.f), FLinearColor(1.f, 0.97f, 0.88f, 1.f), 8.f, 2.5f));
		Style.SetPressed(FRocketYardUIBuilder::MakeRoundedBrush(FLinearColor(0.85f, 0.85f, 0.85f, 1.f), FLinearColor(1.f, 0.97f, 0.88f, 1.f), 8.f, 2.f));
		Btn->SetStyle(Style);
		if (UTextBlock* Label = Cast<UTextBlock>(Btn->GetContent()))
		{
			Label->SetColorAndOpacity(FSlateColor(FLinearColor(0.07f, 0.05f, 0.03f, 1.f)));
			Label->SetShadowOffset(FVector2D::ZeroVector);
		}
	}
}

TSharedRef<SWidget> UWBP_CaveWeakSpotMiniGame::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_CaveWeakSpotMiniGame::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredGlassModal(WidgetTree, FVector2D(564.f, 513.f), RYStyle::Warn);
	if (!Box)
	{
		return;
	}

	Txt_Title = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_Title"), TEXT("CATLAK VURUSU - ZAYIF NOKTAYI KIR!"), 17, RYStyle::TextMain);
	Txt_Title->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Title, 3.f);

	Txt_Status = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Status"), TEXT("Catlak: 0 / 4 | Gurultu Hata: 0 / 3"), 13, RYStyle::TextDim);
	Txt_Status->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Status, 3.f);

	// Slim rounded timer bar (the sizer only sets its height)
	USizeBox* TimerSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("Bar_Timer_Size"));
	TimerSizer->SetHeightOverride(10.f);
	Bar_Timer = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Timer"), RYStyle::Warn, 1.f);
	FRocketYardUIBuilder::StyleGlassProgressBar(Bar_Timer, RYStyle::Warn);
	TimerSizer->AddChild(Bar_Timer);
	FRocketYardUIBuilder::AddToVBox(Box, TimerSizer, 7.f);

	Canvas_RockArea = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("Canvas_RockArea"));
	FRocketYardUIBuilder::AddToVBox(Box, Canvas_RockArea, 6.f);

	// The rock face: a dark glass slab with a dim rim
	Btn_RockMiss = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_RockMiss"), TEXT("KAYA YUZEYI (ISKA = +15 GURULTU)"), RYStyle::TextDim);
	if (UTextBlock* RockLabel = Cast<UTextBlock>(Btn_RockMiss->GetContent()))
	{
		RockLabel->SetColorAndOpacity(FSlateColor(RYStyle::WithAlpha(RYStyle::TextDim, 0.75f)));
	}
	if (UCanvasPanelSlot* RockSlot = Canvas_RockArea->AddChildToCanvas(Btn_RockMiss))
	{
		RockSlot->SetPosition(FVector2D(0.f, 0.f));
		RockSlot->SetSize(FVector2D(ACaveWorkNode::RockAreaWidth, ACaveWorkNode::RockAreaHeight));
	}

	Btn_WeakSpot = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_WeakSpot"), TEXT("CATLAK!"), FLinearColor(0.95f, 0.55f, 0.10f, 1.f));
	StyleCrackButton(Btn_WeakSpot);
	if (UCanvasPanelSlot* SpotSlot = Canvas_RockArea->AddChildToCanvas(Btn_WeakSpot))
	{
		SpotSlot->SetPosition(FVector2D(200.f, 100.f));
		SpotSlot->SetSize(FVector2D(110.f, 52.f));
	}

	Btn_Cancel = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_Cancel"), TEXT("[ESC] KAZIYI IPTAL ET"), RYStyle::Bad);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Cancel, 4.f);
}

void UWBP_CaveWeakSpotMiniGame::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);
	if (Btn_WeakSpot)
	{
		Btn_WeakSpot->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked);
	}
	if (Btn_RockMiss)
	{
		Btn_RockMiss->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked);
	}
	if (Btn_Cancel)
	{
		Btn_Cancel->OnClicked.AddDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleCancelClicked);
	}

	if (!bActive)
	{
		InitForCaveNode(ActiveCaveNode.Get());
	}
}

void UWBP_CaveWeakSpotMiniGame::NativeDestruct()
{
	if (Btn_WeakSpot)
	{
		Btn_WeakSpot->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked);
	}
	if (Btn_RockMiss)
	{
		Btn_RockMiss->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked);
	}
	if (Btn_Cancel)
	{
		Btn_Cancel->OnClicked.RemoveDynamic(this, &UWBP_CaveWeakSpotMiniGame::HandleCancelClicked);
	}

	Super::NativeDestruct();
}

void UWBP_CaveWeakSpotMiniGame::InitForCaveNode(ACaveWorkNode* InNode, int32 InSessionId)
{
	ActiveCaveNode = InNode;
	if (InSessionId > 0)
	{
		ActiveSessionId = InSessionId;
	}
	if (InNode)
	{
		RequiredHits = InNode->WeakSpotRequiredHits;
		MaxMisses = InNode->WeakSpotMaxMisses;
		TimePerSpot = InNode->WeakSpotTimePerSpot;
	}
	Hits = 0;
	Misses = 0;
	SpotIndex = 0;
	bActive = true;
	SpawnNextWeakSpot();
	SendClick(FVector2D(ACaveWorkNode::ClickReady, ACaveWorkNode::ClickReady)); // the server starts the first spot's clock now
	UpdateStatusText(TEXT("Hatasiz bitirirsen +1 bonus cevher!"));
}

void UWBP_CaveWeakSpotMiniGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bActive)
	{
		return;
	}

	SpotTimeRemaining -= InDeltaTime;
	const float Pct = FMath::Clamp(SpotTimeRemaining / FMath::Max(0.1f, CurrentSpotLimit), 0.f, 1.f);
	if (Bar_Timer)
	{
		Bar_Timer->SetPercent(Pct);
		const FLinearColor BarColor = (SpotTimeRemaining < 0.7f) ? RYStyle::Bad : RYStyle::Warn;
		Bar_Timer->SetFillColorAndOpacity(BarColor);
	}

	// Game-feel: decaying trauma shake (summed sines) + subtle hit pop settle
	if (ShakeTrauma > 0.f)
	{
		ShakeTrauma = FMath::Max(0.f, ShakeTrauma - 2.4f * InDeltaTime);
		ShakeClock += InDeltaTime * 34.f;
		const float Shake = ShakeTrauma * ShakeTrauma;
		SetRenderTranslation(FVector2D(10.f * Shake * FMath::Sin(ShakeClock * 1.7f), 6.f * Shake * FMath::Sin(ShakeClock * 2.3f)));
		if (ShakeTrauma <= 0.f)
		{
			SetRenderTranslation(FVector2D::ZeroVector);
		}
	}
	if (PopTimer > 0.f)
	{
		PopTimer = FMath::Max(0.f, PopTimer - InDeltaTime);
		const float Alpha = PopTimer / 0.14f;
		const float Scale = 1.f + 0.045f * Alpha;
		SetRenderScale(FVector2D(Scale, Scale));
		if (PopTimer <= 0.f)
		{
			SetRenderScale(FVector2D::UnitVector);
		}
	}

	if (SpotTimeRemaining <= 0.f)
	{
		SendClick(FVector2D(ACaveWorkNode::ClickTimedOut, ACaveWorkNode::ClickTimedOut));
		++SpotIndex;
		RegisterMiss(TEXT("SURE DOLDU! +15 Gurultu"));
		if (bActive)
		{
			SpawnNextWeakSpot();
		}
	}
}

FReply UWBP_CaveWeakSpotMiniGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CancelGame();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FVector2D UWBP_CaveWeakSpotMiniGame_CursorInRock(const UCanvasPanel* Canvas)
{
	if (!Canvas || !FSlateApplication::IsInitialized())
	{
		return FVector2D(-100.f, -100.f);
	}
	return Canvas->GetCachedGeometry().AbsoluteToLocal(FSlateApplication::Get().GetCursorPos());
}

void UWBP_CaveWeakSpotMiniGame::SendClick(const FVector2D& Pos) const
{
	APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
	if (PC && ActiveCaveNode.IsValid() && ActiveSessionId > 0)
	{
		PC->Server_CaveWeakSpotClick(ActiveCaveNode.Get(), ActiveSessionId, Pos);
	}
}

void UWBP_CaveWeakSpotMiniGame::Debug_ClickAt(float X, float Y)
{
	HandleClickAt(FVector2D(X, Y));
}

void UWBP_CaveWeakSpotMiniGame::Debug_SendRawClick(float X, float Y)
{
	SendClick(FVector2D(X, Y));
}

void UWBP_CaveWeakSpotMiniGame::HandleClickAt(const FVector2D& LocalPos)
{
	if (!bActive)
	{
		return;
	}
	// F5-07: the server judges the same point against the same crack; this is only the screen's quick answer
	SendClick(LocalPos);
	if (CurrentSpot.IsInside(LocalPos))
	{
		RegisterHit();
	}
	else
	{
		RegisterMiss(TEXT("ISKA! +15 Gurultu"));
	}
}

void UWBP_CaveWeakSpotMiniGame::EndFromServer()
{
	if (!IsInViewport() && !bActive)
	{
		return;
	}
	bActive = false;
	SetRenderTranslation(FVector2D::ZeroVector);
	SetRenderScale(FVector2D::UnitVector);
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
}

void UWBP_CaveWeakSpotMiniGame::HandleWeakSpotClicked()
{
	// Both buttons send where the mouse is; the crack's own outline decides (as on the server)
	HandleClickAt(UWBP_CaveWeakSpotMiniGame_CursorInRock(Canvas_RockArea));
}

void UWBP_CaveWeakSpotMiniGame::RegisterHit()
{
	Hits++;
	++SpotIndex;
	PopTimer = 0.14f;
	if (Hits >= RequiredHits)
	{
		UpdateStatusText(TEXT("KAYA KIRILDI!"));
		FinishGame(true);
		return;
	}
	SpawnNextWeakSpot();
	UpdateStatusText(TEXT("ISABET!"));
}

void UWBP_CaveWeakSpotMiniGame::HandleRockMissClicked()
{
	if (!bActive)
	{
		return;
	}
	HandleClickAt(UWBP_CaveWeakSpotMiniGame_CursorInRock(Canvas_RockArea));
}

void UWBP_CaveWeakSpotMiniGame::HandleCancelClicked()
{
	CancelGame();
}

void UWBP_CaveWeakSpotMiniGame::SpawnNextWeakSpot()
{
	// Progressive difficulty: slightly tighter time and smaller crack target per hit
	CurrentSpotLimit = ActiveCaveNode.IsValid() ? ActiveCaveNode->GetWeakSpotTimeLimit(Hits) : FMath::Max(1.45f, TimePerSpot - Hits * 0.22f);
	SpotTimeRemaining = CurrentSpotLimit;
	// F5-07: the same layout the server checks against
	CurrentSpot = ACaveWorkNode::GetWeakSpotRect(ActiveSessionId > 0 ? ActiveSessionId : FMath::Rand(), SpotIndex, Hits);

	if (Btn_WeakSpot)
	{
		if (UCanvasPanelSlot* SpotSlot = Cast<UCanvasPanelSlot>(Btn_WeakSpot->Slot))
		{
			SpotSlot->SetSize(CurrentSpot.GetSize());
			SpotSlot->SetPosition(CurrentSpot.Min);
		}

		const FLinearColor SpotColor = FMath::Lerp(
			FLinearColor(0.95f, 0.55f, 0.10f, 1.f),
			FLinearColor(1.0f, 0.28f, 0.08f, 1.f),
			FMath::Clamp(static_cast<float>(Hits) / FMath::Max(1.f, static_cast<float>(RequiredHits)), 0.f, 1.f));
		Btn_WeakSpot->SetBackgroundColor(SpotColor);
	}
}

void UWBP_CaveWeakSpotMiniGame::RegisterMiss(const FString& Reason)
{
	Misses++;
	ShakeTrauma = FMath::Clamp(ShakeTrauma + 0.65f, 0.f, 1.f);
	UpdateStatusText(Reason);
	if (Misses >= MaxMisses)
	{
		FinishGame(false);
	}
}

void UWBP_CaveWeakSpotMiniGame::FinishGame(bool bSuccess)
{
	bActive = false;
	SetRenderTranslation(FVector2D::ZeroVector);
	SetRenderScale(FVector2D::UnitVector);

	APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
	RemoveFromParent();

	// F5-07: the server has the clicks and pays out on its own; the screen just closes (so a ChoicePrompt the
	// server opens next keeps mouse and keyboard focus)
	if (PC)
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
}

void UWBP_CaveWeakSpotMiniGame::CancelGame()
{
	if (!bActive)
	{
		return;
	}
	bActive = false;

	if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
	{
		if (ActiveCaveNode.IsValid())
		{
			PC->Server_CancelCaveMiniGame(ActiveCaveNode.Get());
		}
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_CaveWeakSpotMiniGame::UpdateStatusText(const FString& ExtraNote)
{
	if (Txt_Status)
	{
		const FString Suffix = ExtraNote.IsEmpty() ? TEXT("") : FString::Printf(TEXT(" | %s"), *ExtraNote);
		Txt_Status->SetText(FText::FromString(FString::Printf(TEXT("Catlak: %d / %d | Hata: %d / %d%s"), Hits, RequiredHits, Misses, MaxMisses, *Suffix)));
	}
}

void UWBP_CaveWeakSpotMiniGame::CloseWindow(ERYWindowCloseReason Reason)
{
	if (bActive)
	{
		CancelGame(); // tells the server the dig was cancelled
		return;
	}
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
}
