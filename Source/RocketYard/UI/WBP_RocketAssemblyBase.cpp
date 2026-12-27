#include "UI/WBP_RocketAssemblyBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "Escape/RocketFitSpot.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"

TSharedRef<SWidget> UWBP_RocketAssemblyBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_RocketAssemblyBase::BuildDefaultLayout()
{
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(540.f, 340.f));
	if (!Box)
	{
		return;
	}

	// The title is long and changes with the part; it may wrap to two lines
	Txt_StageTitle = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_StageTitle"), TEXT("ROKET MONTAJI"), 17, RYStyle::TextMain);
	Txt_StageTitle->SetAutoWrapText(true);
	Txt_StageTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_StageTitle, 3.f);

	Txt_SeatStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SeatStatus"), TEXT("Sandalyeler: 0 / 8"), 15, RYStyle::Accent);
	Txt_SeatStatus->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SeatStatus, 3.f);

	Txt_LaunchCountdown = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LaunchCountdown"), TEXT("Kalkış hazır değil"), 14, RYStyle::Warn);
	Txt_LaunchCountdown->SetAutoWrapText(true);
	Txt_LaunchCountdown->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_LaunchCountdown, 5.f);

	// Slim rounded bar (the sizer only sets its height)
	USizeBox* BarSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("Bar_AssemblyProgress_Size"));
	BarSizer->SetHeightOverride(14.f);
	Bar_AssemblyProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_AssemblyProgress"), RYStyle::Accent, 0.f);
	BarSizer->AddChild(Bar_AssemblyProgress);
	FRocketYardUIBuilder::AddToVBox(Box, BarSizer, 10.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("[ESC] KAPAT"), RYStyle::BadFill);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 4.f);
}

void UWBP_RocketAssemblyBase::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);

	if (Btn_BoltStep)
	{
		Btn_BoltStep->SetVisibility(ESlateVisibility::Collapsed);
	}
	if (Btn_Close)
	{
		Btn_Close->OnClicked.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleCloseClicked);
	}

	UpdateAssemblyWidgets();
}

void UWBP_RocketAssemblyBase::NativeDestruct()
{
	if (Btn_Close)
	{
		Btn_Close->OnClicked.RemoveDynamic(this, &UWBP_RocketAssemblyBase::HandleCloseClicked);
	}

	Super::NativeDestruct();
}

void UWBP_RocketAssemblyBase::InitWithRocketSite(ARocketSiteBase* InRocketSite)
{
	CachedRocketSite = InRocketSite;
	UpdateAssemblyWidgets();
}

void UWBP_RocketAssemblyBase::CloseAssemblyUI()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}

	RemoveFromParent();
}

void UWBP_RocketAssemblyBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	UpdateAssemblyWidgets();
}

FReply UWBP_RocketAssemblyBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey PressedKey = InKeyEvent.GetKey();
	if (PressedKey == EKeys::Escape)
	{
		CloseAssemblyUI();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_RocketAssemblyBase::HandleCloseClicked()
{
	CloseAssemblyUI();
}

void UWBP_RocketAssemblyBase::UpdateAssemblyWidgets()
{
	const ARocketSiteBase* RocketSite = CachedRocketSite.Get();
	if (!RocketSite)
	{
		return;
	}
	const bool bFinished = RocketSite->IsFinished();
	const FName Next = RocketSite->GetNextPartId();
	const FString NextLabel = ARocketSiteBase::GetPartLabel(Next);

	if (Txt_StageTitle)
	{
		// Caps title (G-18 heading style)
		Txt_StageTitle->SetText(FText::FromString(bFinished ? FString(TEXT("ROKET TAMAM"))
			: FString::Printf(TEXT("PARÇA %d/%d: %s"), RocketSite->PartsBuilt + 1, ARocketSiteBase::PartCount, *NextLabel.ToUpper())));
	}

	if (Bar_AssemblyProgress)
	{
		Bar_AssemblyProgress->SetPercent(static_cast<float>(RocketSite->PartsBuilt) / ARocketSiteBase::PartCount);
		Bar_AssemblyProgress->SetFillColorAndOpacity(bFinished ? RYStyle::Good : RYStyle::Accent);
	}

	if (Txt_SeatStatus)
	{
		Txt_SeatStatus->SetText(FText::FromString(FString::Printf(TEXT("Sandalyeler: %d / %d, bağlı olan: %d"),
			RocketSite->CountChairs(false), ARocketSiteBase::MaxSeats, RocketSite->CountChairs(true))));
	}

	if (Txt_LaunchCountdown)
	{
		FString Line;
		if (RocketSite->bLaunchCountdownActive)
		{
			Line = FString::Printf(TEXT("KALKIŞ: %.1f sn"), FMath::Max(0.f, RocketSite->LaunchCountdownRemaining));
		}
		else if (bFinished)
		{
			Line = TEXT("Roket hazır. İskeleden bin, sandalyene otur. Kırmızı düğme kumanda masasında.");
		}
		else
		{
			Line = RocketSite->HasPartReady(Next) ? FString::Printf(TEXT("%s mağarada. Yükten al, %s tak."), *NextLabel, ARocketFitSpot::WhereWords(ARocketSiteBase::GetPartNumber(Next)))
				: RocketSite->IsPartOrdered(Next) ? FString::Printf(TEXT("%s yolda. Helikopter gece yanardağın deliğinden bırakacak."), *NextLabel)
				: FString::Printf(TEXT("EKSİK: %s ($%d). Kara Borsa gemisinden sipariş et."), *NextLabel, ARocketSiteBase::GetPartPrice(this, Next));
		}
		Txt_LaunchCountdown->SetText(FText::FromString(Line));
	}
}

void UWBP_RocketAssemblyBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseAssemblyUI();
}
