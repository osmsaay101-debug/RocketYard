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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredGlassModal(WidgetTree, FVector2D(540.f, 400.f), RYStyle::Accent);
	if (!Box)
	{
		return;
	}

	// The title is long and changes with the part; it may wrap to two lines
	Txt_StageTitle = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_StageTitle"), TEXT("ROKET MONTAJI"), 17, RYStyle::TextMain);
	Txt_StageTitle->SetAutoWrapText(true);
	Txt_StageTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_StageTitle, 3.f);

	Txt_SeatStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SeatStatus"), TEXT("Koltuklar: 0 / 4"), 15, RYStyle::Accent);
	Txt_SeatStatus->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SeatStatus, 3.f);

	Txt_LaunchCountdown = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LaunchCountdown"), TEXT("Kalkis hazir degil"), 14, RYStyle::Warn);
	Txt_LaunchCountdown->SetAutoWrapText(true); // it may name two missing parts
	Txt_LaunchCountdown->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_LaunchCountdown, 5.f);

	// Slim rounded bar (the sizer only sets its height)
	USizeBox* BarSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("Bar_AssemblyProgress_Size"));
	BarSizer->SetHeightOverride(14.f);
	Bar_AssemblyProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_AssemblyProgress"), RYStyle::Accent, 0.f);
	FRocketYardUIBuilder::StyleGlassProgressBar(Bar_AssemblyProgress, RYStyle::Accent);
	BarSizer->AddChild(Bar_AssemblyProgress);
	FRocketYardUIBuilder::AddToVBox(Box, BarSizer, 10.f);

	Btn_InstallExtraSeat = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_InstallExtraSeat"), TEXT("EKSTRA KOLTUK TAK  ($150)"), RYStyle::Accent);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_InstallExtraSeat, 4.f);

	Btn_Close = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_Close"), TEXT("[ESC] KAPAT"), RYStyle::TextDim);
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
	if (Btn_InstallExtraSeat)
	{
		Btn_InstallExtraSeat->OnClicked.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleInstallExtraSeatClicked);
	}
	if (Btn_Close)
	{
		Btn_Close->OnClicked.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleCloseClicked);
	}

	UpdateAssemblyWidgets();
}

void UWBP_RocketAssemblyBase::NativeDestruct()
{
	if (Btn_InstallExtraSeat)
	{
		Btn_InstallExtraSeat->OnClicked.RemoveDynamic(this, &UWBP_RocketAssemblyBase::HandleInstallExtraSeatClicked);
	}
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

void UWBP_RocketAssemblyBase::InstallExtraSeat()
{
	if (CachedRocketSite.IsValid())
	{
		if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
		{
			PC->Server_InstallRocketSeat(CachedRocketSite.Get());
		}
	}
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

void UWBP_RocketAssemblyBase::HandleInstallExtraSeatClicked()
{
	InstallExtraSeat();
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
	const TArray<FName> Parts = RocketSite->GetStageParts();
	const bool bFinished = Parts.Num() == 0;

	if (Txt_StageTitle)
	{
		// Caps title (G-18 heading style)
		Txt_StageTitle->SetText(FText::FromString(bFinished ? FString(TEXT("ROKET TAMAM"))
			: FString::Printf(TEXT("ASAMA %d/4: %s"), RocketSite->GetScreenStage() + 1, *ARocketSiteBase::GetPartNames(Parts).ToUpper())));
	}

	if (Bar_AssemblyProgress)
	{
		// The whole rocket: the parts built in and, as a share of the next ones, the tasks done for them
		const float Share = static_cast<float>(RocketSite->StageTasksDone) / ARocketSiteBase::TasksPerStage;
		const float Built = static_cast<float>(RocketSite->CurrentStage) + Parts.Num() * Share;
		Bar_AssemblyProgress->SetPercent(FMath::Clamp(Built / static_cast<float>(ERocketStage::Stage5_ReadyToLaunch), 0.f, 1.f));
		Bar_AssemblyProgress->SetFillColorAndOpacity(bFinished ? RYStyle::Good : RYStyle::Accent);
	}

	if (Txt_SeatStatus)
	{
		Txt_SeatStatus->SetText(FText::FromString(FString::Printf(TEXT("Koltuklar: %d / %d"), RocketSite->SeatedPrisoners.Num(), RocketSite->MaxSeatCapacity)));
	}

	if (Txt_LaunchCountdown)
	{
		FString Line;
		if (RocketSite->bLaunchCountdownActive)
		{
			Line = FString::Printf(TEXT("KALKIS: %.1f sn"), FMath::Max(0.f, RocketSite->LaunchCountdownRemaining));
		}
		else if (bFinished)
		{
			Line = TEXT("Roket hazir. Kapisindan gecip koltuguna otur.");
		}
		else
		{
			const TArray<FName> Missing = RocketSite->GetMissingParts(GetOwningPlayer<APC_PrisonerController>());
			Line = Missing.Num() > 0
				? FString::Printf(TEXT("EKSIK: %s. Iskeledeki Kara Borsa'dan al."), *ARocketSiteBase::GetPartNames(Missing))
				: FString(TEXT("Parca hazir. Paneli kapat, tezgahta [E] ile montaja basla."));
			if (RocketSite->StageTasksDone > 0)
			{
				Line += FString::Printf(TEXT(" Yapilan is: %d/%d"), RocketSite->StageTasksDone, ARocketSiteBase::TasksPerStage);
			}
		}
		Txt_LaunchCountdown->SetText(FText::FromString(Line));
	}
}

void UWBP_RocketAssemblyBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseAssemblyUI();
}
