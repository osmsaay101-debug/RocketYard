#include "UI/WBP_RocketAssemblyBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/ProgressBar.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/PC_PrisonerController.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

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
	UVerticalBox* Box = FRocketYardUIBuilder::AddCenteredModal(WidgetTree, FVector2D(520.f, 380.f));
	if (!Box)
	{
		return;
	}

	Txt_StageTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_StageTitle"), TEXT("Roket Montaji"), 22, FLinearColor(1.f, 0.84f, 0.25f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_StageTitle, 6.f);

	Txt_SeatStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SeatStatus"), TEXT("Koltuklar: 0 / 4"), 16, FLinearColor(0.75f, 0.9f, 1.f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_SeatStatus, 4.f);

	Txt_LaunchCountdown = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LaunchCountdown"), TEXT("Kalkis hazir degil"), 16, FLinearColor(1.f, 0.5f, 0.3f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Txt_LaunchCountdown, 6.f);

	Bar_AssemblyProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_AssemblyProgress"), FLinearColor(0.2f, 0.85f, 0.95f, 1.f), 0.f);
	FRocketYardUIBuilder::AddToVBox(Box, Bar_AssemblyProgress, 8.f);

	Btn_BoltStep = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_BoltStep"), TEXT("[SPACE / E] Parca Monte Et"), FLinearColor(0.16f, 0.58f, 0.30f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_BoltStep, 5.f);

	Btn_InstallExtraSeat = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_InstallExtraSeat"), TEXT("Ekstra Koltuk Tak ($150)"), FLinearColor(0.18f, 0.45f, 0.78f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_InstallExtraSeat, 5.f);

	Btn_Close = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_Close"), TEXT("Kapat"), FLinearColor(0.55f, 0.22f, 0.22f, 1.f));
	FRocketYardUIBuilder::AddToVBox(Box, Btn_Close, 4.f);
}

void UWBP_RocketAssemblyBase::NativeConstruct()
{
	Super::NativeConstruct();

	SetIsFocusable(true);

	if (Btn_BoltStep)
	{
		Btn_BoltStep->OnClicked.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleBoltStepClicked);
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
	if (Btn_BoltStep)
	{
		Btn_BoltStep->OnClicked.RemoveDynamic(this, &UWBP_RocketAssemblyBase::HandleBoltStepClicked);
	}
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

void UWBP_RocketAssemblyBase::InitWithRocketSite(ARocketSiteBase* InRocketSite, int32 InTotalSteps)
{
	CachedRocketSite = InRocketSite;
	TotalAssemblySteps = FMath::Max(1, InTotalSteps);
	CompletedAssemblySteps = 0;

	if (InRocketSite)
	{
		ActivePartId = InRocketSite->GetNextPartId();
	}

	UpdateAssemblyWidgets();
}

void UWBP_RocketAssemblyBase::PerformAssemblyStep()
{
	if (CompletedAssemblySteps >= TotalAssemblySteps || !HasActivePart())
	{
		return;
	}

	CompletedAssemblySteps++;
	UpdateAssemblyWidgets();

	if (CompletedAssemblySteps >= TotalAssemblySteps)
	{
		if (CachedRocketSite.IsValid())
		{
			if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
			{
				PC->Server_CompleteRocketAssembly(CachedRocketSite.Get(), ActivePartId);
			}
		}

		OnAssemblyComplete.Broadcast(true);
		CloseAssemblyUI();
	}
}

bool UWBP_RocketAssemblyBase::HasActivePart() const
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (ActivePartId.IsNone())
	{
		return false;
	}
	if (CachedRocketSite.IsValid() && CachedRocketSite->HasPartReady(ActivePartId))
	{
		return true; // F5-04: bought parts wait in the team's rocket parts
	}
	return Stash && Stash->CountItem(true, ActivePartId) > 0;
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

	ARocketSiteBase* RocketSite = CachedRocketSite.Get();
	if (!RocketSite)
	{
		return;
	}

	if (RocketSite->GetNextPartId() != ActivePartId)
	{
		InitWithRocketSite(RocketSite, TotalAssemblySteps); // A teammate just finished this step
	}

	if (Txt_SeatStatus)
	{
		Txt_SeatStatus->SetText(FText::FromString(FString::Printf(TEXT("Koltuklar: %d / %d"), RocketSite->SeatedPrisoners.Num(), RocketSite->MaxSeatCapacity)));
	}

	if (Txt_LaunchCountdown)
	{
		if (RocketSite->bLaunchCountdownActive)
		{
			Txt_LaunchCountdown->SetText(FText::FromString(FString::Printf(TEXT("KALKIS: %.1f sn"), FMath::Max(0.f, RocketSite->LaunchCountdownRemaining))));
		}
		else
		{
			Txt_LaunchCountdown->SetText(FText::FromString(HasActivePart()
				? TEXT("Parca hazir: civatalari sik!")
				: TEXT("Bu parca sende yok. Iskeledeki Kara Borsa'dan al.")));
		}
	}
}

FReply UWBP_RocketAssemblyBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	const FKey PressedKey = InKeyEvent.GetKey();
	if (PressedKey == EKeys::Escape)
	{
		CloseAssemblyUI();
		return FReply::Handled();
	}
	if ((PressedKey == EKeys::SpaceBar || PressedKey == EKeys::E) && !InKeyEvent.IsRepeat())
	{
		PerformAssemblyStep();
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_RocketAssemblyBase::HandleBoltStepClicked()
{
	PerformAssemblyStep();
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
	if (Bar_AssemblyProgress)
	{
		const float Percent = TotalAssemblySteps > 0
			? static_cast<float>(CompletedAssemblySteps) / static_cast<float>(TotalAssemblySteps)
			: 0.f;
		Bar_AssemblyProgress->SetPercent(FMath::Clamp(Percent, 0.f, 1.f));
	}

	if (Txt_StageTitle)
	{
		if (ARocketSiteBase* RocketSite = CachedRocketSite.Get())
		{
			Txt_StageTitle->SetText(FText::FromString(FString::Printf(TEXT("Asama %d/5: %s (%d/%d)"), FMath::Min(5, static_cast<int32>(RocketSite->CurrentStage) + 1), ActivePartId.IsNone() ? TEXT("Roket tamam") : *ARocketSiteBase::GetPartLabel(ActivePartId), CompletedAssemblySteps, TotalAssemblySteps)));
		}
		else
		{
			Txt_StageTitle->SetText(FText::FromString(FString::Printf(TEXT("Roket Montaji (%d/%d)"), CompletedAssemblySteps, TotalAssemblySteps)));
		}
	}
}

void UWBP_RocketAssemblyBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseAssemblyUI();
}
