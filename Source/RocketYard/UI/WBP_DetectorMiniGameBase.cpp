#include "UI/WBP_DetectorMiniGameBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

TSharedRef<SWidget> UWBP_DetectorMiniGameBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_DetectorMiniGameBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(500.f, 240.f));
	if (!Box)
	{
		return;
	}

	UTextBlock* Header = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Header"), TEXT("DEDEKTOR KONTROL"), 22, FLinearColor(1.f, 0.78f, 0.2f, 1.f));
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 6.f);

	Txt_Instruction = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Instruction"), TEXT("Yesil bolgede [SPACE] bas!"), 16);
	Txt_Instruction->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Instruction, 6.f);

	Bar_Needle = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Needle"), FLinearColor(0.25f, 0.90f, 0.35f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_Needle, 10.f);

	Btn_StopNeedle = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_StopNeedle"), TEXT("[SPACE] Durdur"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_StopNeedle, 8.f);
}

void UWBP_DetectorMiniGameBase::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);

	if (Btn_StopNeedle)
	{
		Btn_StopNeedle->OnClicked.AddDynamic(this, &UWBP_DetectorMiniGameBase::HandleStopClicked);
	}

	StartDetectorMiniGame();
}

void UWBP_DetectorMiniGameBase::NativeDestruct()
{
	if (Btn_StopNeedle)
	{
		Btn_StopNeedle->OnClicked.RemoveDynamic(this, &UWBP_DetectorMiniGameBase::HandleStopClicked);
	}

	Super::NativeDestruct();
}

void UWBP_DetectorMiniGameBase::StartDetectorMiniGame()
{
	float SuspicionRatio = 0.f;
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				SuspicionRatio = FMath::Clamp(Stash->SuspicionLevel / 100.f, 0.f, 1.f);
			}
		}
	}

	const float Width = FMath::Max(MinGreenZoneWidth, FMath::Lerp(BaseGreenZoneWidth, MinGreenZoneWidth, SuspicionRatio));
	const float Center = FMath::FRandRange(0.25f, 0.75f);
	GreenZoneStart = FMath::Clamp(Center - (Width * 0.5f), 0.f, 1.f - Width);
	GreenZoneEnd = GreenZoneStart + Width;

	NeedlePosition = 0.f;
	NeedleDirection = 1;
	bIsRunning = true;

	if (Txt_Instruction)
	{
		const int32 StartPct = FMath::RoundToInt(GreenZoneStart * 100.f);
		const int32 EndPct = FMath::RoundToInt(GreenZoneEnd * 100.f);
		Txt_Instruction->SetText(FText::FromString(FString::Printf(TEXT("Yesil Bolge: %%%d - %%%d | [SPACE] bas!"), StartPct, EndPct)));
	}
}

void UWBP_DetectorMiniGameBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bIsRunning)
	{
		return;
	}

	NeedlePosition += NeedleDirection * BaseNeedleSpeed * InDeltaTime;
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

	if (Bar_Needle)
	{
		Bar_Needle->SetPercent(NeedlePosition);
	}
}

void UWBP_DetectorMiniGameBase::SubmitAttempt()
{
	if (!bIsRunning)
	{
		return;
	}

	bIsRunning = false;
	const bool bHitGreenSpot = (NeedlePosition >= GreenZoneStart && NeedlePosition <= GreenZoneEnd);

	if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
	{
		PC->Server_ReportDetectorResult(bHitGreenSpot);
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}

	BP_OnDetectorResolved(bHitGreenSpot);
	RemoveFromParent();
}

FReply UWBP_DetectorMiniGameBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::SpaceBar)
	{
		SubmitAttempt();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_DetectorMiniGameBase::HandleStopClicked()
{
	SubmitAttempt();
}
