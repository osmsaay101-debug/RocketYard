#include "UI/WBP_WorkMiniGameBase.h"
#include "Core/RYKeys.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "WorkStations/WorkNodeBase.h"

TSharedRef<SWidget> UWBP_WorkMiniGameBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_WorkMiniGameBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 290.f));
	if (!Box)
	{
		return;
	}

	Txt_JobTitle = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_JobTitle"), TEXT("ÇALIŞMA"), 20, RYStyle::TextMain);
	Txt_JobTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_JobTitle, 3.f);

	Txt_HitsProgress = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HitsProgress"), TEXT("Yeşil Bölgede Vur!  İsabet: 0 / 3"), 14, RYStyle::TextDim);
	Txt_HitsProgress->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_HitsProgress, 4.f);

	// Timing track: dark rounded groove, green target band, off-white needle with a dark outline
	USizeBox* TrackSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("TimingTrackSizer"));
	TrackSizer->SetWidthOverride(TrackWidth);
	TrackSizer->SetHeightOverride(42.f);

	UCanvasPanel* TrackCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("TimingTrackCanvas"));
	TrackSizer->AddChild(TrackCanvas);

	UBorder* TrackBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TimingTrackBg"));
	TrackBg->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::WithAlpha(RYStyle::TextMain, 0.16f), 7.f, 1.f));
	TrackBg->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* BgSlot = TrackCanvas->AddChildToCanvas(TrackBg))
	{
		BgSlot->SetPosition(FVector2D(0.f, 6.f));
		BgSlot->SetSize(FVector2D(TrackWidth, 30.f));
	}

	TargetZoneBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("TargetZoneBorder"));
	TargetZoneBorder->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::Good, 0.55f), RYStyle::WithAlpha(RYStyle::Good, 0.90f), 6.f, 1.f));
	TargetZoneBorder->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* ZSlot = TrackCanvas->AddChildToCanvas(TargetZoneBorder))
	{
		ZSlot->SetPosition(FVector2D(TrackWidth * 0.35f, 6.f));
		ZSlot->SetSize(FVector2D(TrackWidth * 0.30f, 30.f));
	}

	NeedleBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("NeedleBorder"));
	NeedleBorder->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::TextMain, FLinearColor(0.f, 0.f, 0.f, 0.80f), 3.f, 1.5f));
	NeedleBorder->SetBrushColor(FLinearColor::White);
	if (UCanvasPanelSlot* NSlot = TrackCanvas->AddChildToCanvas(NeedleBorder))
	{
		NSlot->SetPosition(FVector2D(0.f, 1.f));
		NSlot->SetSize(FVector2D(10.f, 40.f));
	}

	FRocketYardUIBuilder::AddToVBox(Box, TrackSizer, 10.f, HAlign_Center);

	Txt_Feedback = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Feedback"), TEXT("[BOŞLUK] veya [SOL TIK] ile yeşilde vur  |  [ESC] Çıkış"), 13, RYStyle::TextDim);
	Txt_Feedback->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Feedback, 6.f);

	Btn_ActionHit = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ActionHit"), TEXT("VUR!  [BOŞLUK] / [SOL TIK]"), RYStyle::GoodFill);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_ActionHit, 6.f);
}

void UWBP_WorkMiniGameBase::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);

	if (Btn_ActionHit)
	{
		Btn_ActionHit->OnClicked.AddDynamic(this, &UWBP_WorkMiniGameBase::HandleActionHitClicked);
	}
}

void UWBP_WorkMiniGameBase::NativeDestruct()
{
	if (Btn_ActionHit)
	{
		Btn_ActionHit->OnClicked.RemoveDynamic(this, &UWBP_WorkMiniGameBase::HandleActionHitClicked);
	}

	Super::NativeDestruct();
}

void UWBP_WorkMiniGameBase::StartWorkMiniGame(EWorkJobType InJobType, int32 InRequiredHits, float InSpeed)
{
	CurrentJobType = InJobType;
	RequiredHits = FMath::Max(1, InRequiredHits);
	NeedleSpeed = FMath::Max(0.2f, InSpeed);
	SuccessfulHits = 0;
	MissedHits = 0;
	AccumulatedAccuracy = 0.f;
	NeedlePosition = 0.f;
	NeedleDirection = 1;
	bIsActive = true;

	RandomizeTargetWindow();
	UpdateTargetVisuals();
	SetKeyboardFocus();

	if (Txt_JobTitle)
	{
		FString Title;
		switch (CurrentJobType)
		{
		case EWorkJobType::Fishing:
			Title = TEXT("BALIKÇILIK");
			break;
		case EWorkJobType::Mining:
			Title = TEXT("MADENCİLİK");
			break;
		case EWorkJobType::Woodcutting:
			Title = TEXT("ODUNCULUK");
			break;
		case EWorkJobType::Farming:
			Title = TEXT("TARIM");
			break;
		default:
			Title = TEXT("ÇALIŞMA");
			break;
		}
		Txt_JobTitle->SetText(FText::FromString(Title));
	}

	UpdateProgressText();
}

void UWBP_WorkMiniGameBase::StartWorkMiniGameForNode(AWorkNodeBase* WorkNode, int32 InSessionId, int32 InRequiredHits, float InSpeed)
{
	ActiveWorkNode = WorkNode;
	ActiveSessionId = InSessionId;
	const EWorkJobType Job = WorkNode ? WorkNode->JobType : EWorkJobType::Fishing;
	StartWorkMiniGame(Job, InRequiredHits, InSpeed);
}

void UWBP_WorkMiniGameBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bIsActive)
	{
		return;
	}

	NeedlePosition += NeedleDirection * NeedleSpeed * InDeltaTime;
	if (NeedlePosition >= 1.f)
	{
		NeedlePosition = 1.f;
		NeedleDirection = -1;
	}
	else if (NeedlePosition <= 0.f)
	{
		NeedlePosition = 0.f;
		NeedleDirection = 1;
	}

	if (Bar_TimingNeedle)
	{
		Bar_TimingNeedle->SetPercent(NeedlePosition);
	}
	if (NeedleBorder)
	{
		if (UCanvasPanelSlot* NSlot = Cast<UCanvasPanelSlot>(NeedleBorder->Slot))
		{
			NSlot->SetPosition(FVector2D(NeedlePosition * (TrackWidth - 10.f), 1.f));
		}
	}
}

void UWBP_WorkMiniGameBase::UpdateTargetVisuals()
{
	if (TargetZoneBorder)
	{
		if (UCanvasPanelSlot* ZSlot = Cast<UCanvasPanelSlot>(TargetZoneBorder->Slot))
		{
			ZSlot->SetPosition(FVector2D(TargetStart * TrackWidth, 6.f));
			ZSlot->SetSize(FVector2D(FMath::Max(20.f, (TargetEnd - TargetStart) * TrackWidth), 30.f));
		}
	}
}

void UWBP_WorkMiniGameBase::TriggerHit()
{
	if (!bIsActive)
	{
		return;
	}

	if (NeedlePosition >= TargetStart && NeedlePosition <= TargetEnd)
	{
		const float Center = (TargetStart + TargetEnd) * 0.5f;
		const float HalfWidth = FMath::Max(0.01f, (TargetEnd - TargetStart) * 0.5f);
		const float HitAccuracy = FMath::Clamp(1.f - (FMath::Abs(NeedlePosition - Center) / HalfWidth), 0.f, 1.f);

		AccumulatedAccuracy += HitAccuracy;
		SuccessfulHits++;
		UpdateProgressText();
		if (Txt_Feedback)
		{
			Txt_Feedback->SetText(FText::FromString(FString::Printf(TEXT("İSABET! (%d / %d)"), SuccessfulHits, RequiredHits)));
			Txt_Feedback->SetColorAndOpacity(FSlateColor(RYStyle::Good));
		}

		if (SuccessfulHits >= RequiredHits)
		{
			FinishMiniGame(true);
			return;
		}

		RandomizeTargetWindow();
		UpdateTargetVisuals();
	}
	else
	{
		MissedHits++;
		UpdateProgressText();
		if (Txt_Feedback)
		{
			Txt_Feedback->SetText(FText::FromString(TEXT("KAÇIRDIN! Yeşil bölgeyi bekle!")));
			Txt_Feedback->SetColorAndOpacity(FSlateColor(RYStyle::Bad));
		}

		if (MissedHits >= RequiredHits)
		{
			FinishMiniGame(false);
		}
	}
}

FReply UWBP_WorkMiniGameBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey PressedKey = RYKeys::Meant(InKeyEvent.GetKey());
	if (PressedKey == EKeys::SpaceBar || PressedKey == EKeys::E)
	{
		TriggerHit();
		return FReply::Handled();
	}
	if (PressedKey == EKeys::Escape)
	{
		FinishMiniGame(false);
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_WorkMiniGameBase::HandleActionHitClicked()
{
	TriggerHit();
}

void UWBP_WorkMiniGameBase::RandomizeTargetWindow()
{
	const float Width = 0.28f;
	const float Center = FMath::FRandRange(0.24f, 0.76f);
	TargetStart = FMath::Clamp(Center - (Width * 0.5f), 0.f, 1.f - Width);
	TargetEnd = TargetStart + Width;
}

void UWBP_WorkMiniGameBase::UpdateProgressText()
{
	if (Txt_HitsProgress)
	{
		Txt_HitsProgress->SetText(FText::FromString(FString::Printf(TEXT("İsabet: %d / %d   |   Hata: %d / %d"), SuccessfulHits, RequiredHits, MissedHits, RequiredHits)));
	}
}

void UWBP_WorkMiniGameBase::FinishMiniGame(bool bSuccess)
{
	bIsActive = false;

	if (ActiveWorkNode.IsValid())
	{
		if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
		{
			if (bSuccess)
			{
				PC->Server_CompleteWorkNode(ActiveWorkNode.Get(), ActiveSessionId);
			}
			else
			{
				PC->Server_CancelWorkNode(ActiveWorkNode.Get());
			}
		}
	}
	ActiveSessionId = 0;

	const float AvgAccuracy = SuccessfulHits > 0 ? (AccumulatedAccuracy / static_cast<float>(SuccessfulHits)) : 0.f;
	OnMiniGameFinished.Broadcast(bSuccess, AvgAccuracy);

	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_WorkMiniGameBase::CloseWindow(ERYWindowCloseReason Reason)
{
	// Cancels the work session on the server and closes
	FinishMiniGame(false);
}
