#include "UI/WBP_DetectorMiniGameBase.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 290.f));
	if (!Box)
	{
		return;
	}

	UTextBlock* Header = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_Header"),
		TEXT("X-RAY DEDEKTOR TARAMASI"),
		21, FLinearColor(0.22f, 0.88f, 0.96f, 1.f));
	Header->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Header, 4.f);

	Txt_SuspicionInfo = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_SuspicionInfo"),
		TEXT("SUPHE: %0  |  GIZLI ZULA: 0 ESYA"),
		13, FLinearColor(0.96f, 0.78f, 0.24f, 1.f));
	Txt_SuspicionInfo->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SuspicionInfo, 6.f);

	Txt_Instruction = FRocketYardUIBuilder::MakeText(
		WidgetTree, TEXT("Txt_Instruction"),
		TEXT("Yesil bolgedeyken [SPACE] bas — kacirirsan alarm oter!"),
		14, FLinearColor(0.95f, 0.92f, 0.84f, 1.f));
	Txt_Instruction->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_Instruction, 10.f);

	// Schedule 1 style visual X-Ray Green-Spot Track
	UBorder* TrackFrame = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("XRayTrackFrame"));
	TrackFrame->SetBrushColor(FLinearColor(0.76f, 0.56f, 0.20f, 1.f));
	TrackFrame->SetPadding(FMargin(3.f));
	FRocketYardUIBuilder::AddToVBox(Box, TrackFrame, 12.f);

	UBorder* TrackBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("XRayTrackBg"));
	TrackBg->SetBrushColor(FLinearColor(0.06f, 0.09f, 0.11f, 0.98f));
	TrackBg->SetPadding(FMargin(0.f));
	TrackFrame->AddChild(TrackBg);

	USizeBox* TrackBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("XRayTrackSizeBox"));
	TrackBox->SetWidthOverride(TrackPixelWidth);
	TrackBox->SetHeightOverride(38.f);
	TrackBg->AddChild(TrackBox);

	UOverlay* TrackOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("XRayTrackOv"));
	TrackBox->AddChild(TrackOv);

	// Subtle red danger tint across full track
	UBorder* DangerTint = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("XRayDangerTint"));
	DangerTint->SetBrushColor(FLinearColor(0.45f, 0.08f, 0.08f, 0.32f));
	if (UOverlaySlot* S = TrackOv->AddChildToOverlay(DangerTint))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	// Dynamic bright Emerald Green-Spot Target Zone
	GreenZoneWidget = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("XRayGreenZone"));
	GreenZoneWidget->SetBrushColor(FLinearColor(0.16f, 0.86f, 0.36f, 0.92f));
	if (UOverlaySlot* S = TrackOv->AddChildToOverlay(GreenZoneWidget))
	{
		S->SetHorizontalAlignment(HAlign_Left);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(0.f, 3.f));
	}

	GreenZoneSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("XRayGreenZoneSizer"));
	GreenZoneSizer->SetWidthOverride(100.f);
	GreenZoneSizer->SetHeightOverride(32.f);
	GreenZoneWidget->AddChild(GreenZoneSizer);

	// High-contrast sliding X-Ray scanner needle
	ScannerNeedleWidget = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("XRayScannerNeedle"));
	ScannerNeedleWidget->SetBrushColor(FLinearColor(1.0f, 0.85f, 0.22f, 1.f));
	if (UOverlaySlot* S = TrackOv->AddChildToOverlay(ScannerNeedleWidget))
	{
		S->SetHorizontalAlignment(HAlign_Left);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	USizeBox* NeedleSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("XRayNeedleSizer"));
	NeedleSizer->SetWidthOverride(NeedlePixelWidth);
	NeedleSizer->SetHeightOverride(38.f);
	ScannerNeedleWidget->AddChild(NeedleSizer);

	Btn_StopNeedle = FRocketYardUIBuilder::MakeButton(
		WidgetTree, TEXT("Btn_StopNeedle"),
		TEXT("[SPACE] TARAMAYI DURDUR"),
		FLinearColor(0.14f, 0.62f, 0.36f, 1.f));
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
	float SuspicionLevel = 0.f;
	int32 ContrabandCount = 0;

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
			{
				SuspicionLevel = FMath::Clamp(Stash->SuspicionLevel, 0.f, 100.f);
				for (const FInventoryItemData& Item : Stash->SecretStash)
				{
					ContrabandCount += FMath::Max(1, Item.Quantity);
				}
			}
		}
	}

	const float SuspicionRatio = SuspicionLevel / 100.f;
	const float Width = FMath::Max(MinGreenZoneWidth, FMath::Lerp(BaseGreenZoneWidth, MinGreenZoneWidth, SuspicionRatio));
	const float Center = FMath::FRandRange(0.24f, 0.76f);
	GreenZoneStart = FMath::Clamp(Center - (Width * 0.5f), 0.04f, 0.96f - Width);
	GreenZoneEnd = GreenZoneStart + Width;

	ActiveNeedleSpeed = FMath::Lerp(BaseNeedleSpeed, BaseNeedleSpeed * 1.38f, SuspicionRatio);
	NeedlePosition = 0.f;
	NeedleDirection = 1;
	bIsRunning = true;

	if (GreenZoneSizer)
	{
		GreenZoneSizer->SetWidthOverride(FMath::Max(18.f, Width * TrackPixelWidth));
	}
	if (GreenZoneWidget)
	{
		GreenZoneWidget->SetRenderTranslation(FVector2D(GreenZoneStart * TrackPixelWidth, 0.f));
	}
	if (ScannerNeedleWidget)
	{
		ScannerNeedleWidget->SetRenderTranslation(FVector2D(0.f, 0.f));
	}

	if (Txt_SuspicionInfo)
	{
		const int32 SuspPct = FMath::RoundToInt(SuspicionLevel);
		Txt_SuspicionInfo->SetText(FText::FromString(FString::Printf(
			TEXT("SUPHE: %%%d  |  GIZLI ZULA: %d ESYA"), SuspPct, ContrabandCount)));
		const FLinearColor InfoCol = (SuspPct >= 50)
			? FLinearColor(0.95f, 0.25f, 0.20f, 1.f)
			: (SuspPct >= 20 ? FLinearColor(0.96f, 0.72f, 0.20f, 1.f) : FLinearColor(0.32f, 0.92f, 0.56f, 1.f));
		Txt_SuspicionInfo->SetColorAndOpacity(FSlateColor(InfoCol));
	}

	if (Txt_Instruction)
	{
		Txt_Instruction->SetText(FText::FromString(
			TEXT("Yesil hedef bolgesindeyken [SPACE] bas — kacirirsan alarm calar!")));
	}
}

void UWBP_DetectorMiniGameBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	if (!bIsRunning)
	{
		return;
	}

	NeedlePosition += NeedleDirection * ActiveNeedleSpeed * InDeltaTime;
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

	if (ScannerNeedleWidget)
	{
		const float Travel = TrackPixelWidth - NeedlePixelWidth;
		ScannerNeedleWidget->SetRenderTranslation(FVector2D(NeedlePosition * Travel, 0.f));
		const bool bInsideGreen = (NeedlePosition >= GreenZoneStart && NeedlePosition <= GreenZoneEnd);
		ScannerNeedleWidget->SetBrushColor(bInsideGreen
			? FLinearColor(0.85f, 1.0f, 0.88f, 1.f)
			: FLinearColor(1.0f, 0.84f, 0.22f, 1.f));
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
