#include "UI/WBP_WorkMiniGameBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ProgressBar.h"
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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(480.f, 240.f));
	if (!Box)
	{
		return;
	}

	Txt_JobTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_JobTitle"), TEXT("CALISMA"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	Txt_JobTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_JobTitle, 6.f);

	Txt_HitsProgress = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HitsProgress"), TEXT("Isabet: 0 / 3"), 16);
	Txt_HitsProgress->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_HitsProgress, 6.f);

	Bar_TimingNeedle = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_TimingNeedle"), FLinearColor(0.20f, 0.72f, 0.98f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_TimingNeedle, 10.f);

	Btn_ActionHit = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ActionHit"), TEXT("[SPACE / E] Vur"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_ActionHit, 8.f);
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

	if (Txt_JobTitle)
	{
		FString Title;
		switch (CurrentJobType)
		{
		case EWorkJobType::Fishing:
			Title = TEXT("Balikcilik");
			break;
		case EWorkJobType::Mining:
			Title = TEXT("Madencilik");
			break;
		case EWorkJobType::Woodcutting:
			Title = TEXT("Odunculuk");
			break;
		case EWorkJobType::Farming:
			Title = TEXT("Tarim");
			break;
		default:
			Title = TEXT("Calisma");
			break;
		}
		Txt_JobTitle->SetText(FText::FromString(Title));
	}

	UpdateProgressText();
}

void UWBP_WorkMiniGameBase::StartWorkMiniGameForNode(AWorkNodeBase* WorkNode, int32 InRequiredHits, float InSpeed)
{
	ActiveWorkNode = WorkNode;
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

		if (SuccessfulHits >= RequiredHits)
		{
			FinishMiniGame(true);
			return;
		}

		RandomizeTargetWindow();
	}
	else
	{
		MissedHits++;
		UpdateProgressText();

		if (MissedHits >= RequiredHits)
		{
			FinishMiniGame(false);
		}
	}
}

FReply UWBP_WorkMiniGameBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey PressedKey = InKeyEvent.GetKey();
	if (PressedKey == EKeys::SpaceBar || PressedKey == EKeys::E)
	{
		TriggerHit();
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
	const float Width = 0.25f;
	const float Center = FMath::FRandRange(0.25f, 0.75f);
	TargetStart = FMath::Clamp(Center - (Width * 0.5f), 0.f, 1.f - Width);
	TargetEnd = TargetStart + Width;
}

void UWBP_WorkMiniGameBase::UpdateProgressText()
{
	if (Txt_HitsProgress)
	{
		const int32 StartPct = FMath::RoundToInt(TargetStart * 100.f);
		const int32 EndPct = FMath::RoundToInt(TargetEnd * 100.f);
		Txt_HitsProgress->SetText(FText::FromString(FString::Printf(TEXT("Hedef: %%%d-%%%d | Isabet: %d/%d (Hata: %d)"), StartPct, EndPct, SuccessfulHits, RequiredHits, MissedHits)));
	}
}

void UWBP_WorkMiniGameBase::FinishMiniGame(bool bSuccess)
{
	bIsActive = false;

	if (bSuccess && ActiveWorkNode.IsValid())
	{
		if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
		{
			PC->Server_CompleteWorkNode(ActiveWorkNode.Get(), false);
		}
	}

	const float AvgAccuracy = SuccessfulHits > 0 ? (AccumulatedAccuracy / static_cast<float>(SuccessfulHits)) : 0.f;
	OnMiniGameFinished.Broadcast(bSuccess, AvgAccuracy);

	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	RemoveFromParent();
}
