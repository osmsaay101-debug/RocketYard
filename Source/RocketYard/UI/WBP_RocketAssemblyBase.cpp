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
#include "GameFramework/PlayerState.h"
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
	Txt_LaunchCountdown->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_LaunchCountdown, 5.f);

	// Slim rounded bar (the sizer only sets its height)
	USizeBox* BarSizer = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("Bar_AssemblyProgress_Size"));
	BarSizer->SetHeightOverride(14.f);
	Bar_AssemblyProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_AssemblyProgress"), RYStyle::Accent, 0.f);
	FRocketYardUIBuilder::StyleGlassProgressBar(Bar_AssemblyProgress, RYStyle::Accent);
	BarSizer->AddChild(Bar_AssemblyProgress);
	FRocketYardUIBuilder::AddToVBox(Box, BarSizer, 10.f);

	Btn_BoltStep = FRocketYardUIBuilder::MakeGlassButton(WidgetTree, TEXT("Btn_BoltStep"), TEXT("[SPACE / E] BAS / BASILI TUT"), RYStyle::Good);
	FRocketYardUIBuilder::AddToVBox(Box, Btn_BoltStep, 4.f);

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
		Btn_BoltStep->OnPressed.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleStepPressed);
		Btn_BoltStep->OnReleased.AddDynamic(this, &UWBP_RocketAssemblyBase::HandleStepReleased);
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
		Btn_BoltStep->OnPressed.RemoveDynamic(this, &UWBP_RocketAssemblyBase::HandleStepPressed);
		Btn_BoltStep->OnReleased.RemoveDynamic(this, &UWBP_RocketAssemblyBase::HandleStepReleased);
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
	CompletedAssemblySteps = 0;
	bKeyDown = false;

	if (InRocketSite)
	{
		ActivePartId = InRocketSite->GetNextPartId();
	}
	// F5-08: the part's own steps (bolts, welding, fuel)
	TotalAssemblySteps = ActivePartId.IsNone() ? FMath::Max(1, InTotalSteps) : ARocketSiteBase::GetAssemblySteps(ActivePartId).Num();

	UpdateAssemblyWidgets();
}

void UWBP_RocketAssemblyBase::PerformAssemblyStep()
{
	SetAssemblyKey(true);
	SetAssemblyKey(false);
}

void UWBP_RocketAssemblyBase::SetAssemblyKey(bool bDown)
{
	if (bDown == bKeyDown || ActivePartId.IsNone())
	{
		return;
	}
	bKeyDown = bDown;
	if (bDown)
	{
		LocalPressStart = FPlatformTime::Seconds();
	}
	if (CachedRocketSite.IsValid())
	{
		if (APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>())
		{
			PC->Server_RocketAssemblyInput(CachedRocketSite.Get(), bDown);
		}
	}
}

ERocketAssemblyStep UWBP_RocketAssemblyBase::CurrentStepKind() const
{
	const TArray<ERocketAssemblyStep> Steps = ARocketSiteBase::GetAssemblySteps(ActivePartId);
	return Steps[FMath::Clamp(CompletedAssemblySteps, 0, Steps.Num() - 1)];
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
		const bool bWasMine = CompletedAssemblySteps > 0 || bKeyDown;
		InitWithRocketSite(RocketSite, TotalAssemblySteps); // the part was fitted (by me or a teammate)
		if (bWasMine)
		{
			OnAssemblyComplete.Broadcast(true);
		}
	}
	FRocketAssemblyProgress Progress;
	const bool bHasProgress = RocketSite->GetAssemblyProgressFor(GetOwningPlayerState(), Progress);
	CompletedAssemblySteps = bHasProgress ? Progress.StepIndex : 0;
	UpdateAssemblyWidgets();
	if (Bar_AssemblyProgress && !ActivePartId.IsNone())
	{
		// The bar shows the step in hand: bolts tightened, the torch held, the tank filled
		const float Held = bKeyDown ? static_cast<float>(FPlatformTime::Seconds() - LocalPressStart) : 0.f;
		float Pct = 0.f;
		FLinearColor Color = RYStyle::Accent;
		switch (CurrentStepKind())
		{
		case ERocketAssemblyStep::Bolt:
			Pct = (bHasProgress ? Progress.BoltsDone : 0) / static_cast<float>(FMath::Max(1, RocketSite->BoltsPerStep));
			break;
		case ERocketAssemblyStep::Weld:
			Pct = Held / FMath::Max(0.1f, RocketSite->WeldMaxHold);
			Color = Held < RocketSite->WeldMinHold ? RYStyle::Warn
				: (Held <= RocketSite->WeldMaxHold ? RYStyle::Good : RYStyle::Bad);
			break;
		case ERocketAssemblyStep::Fuel:
			Pct = (bHasProgress ? Progress.Fuel : 0.f) + Held * RocketSite->FuelPerSecond;
			Color = Pct < RocketSite->FuelMin ? RYStyle::Warn
				: (Pct <= RocketSite->FuelMax ? RYStyle::Good : RYStyle::Bad);
			break;
		}
		Bar_AssemblyProgress->SetPercent(FMath::Clamp(Pct, 0.f, 1.f));
		Bar_AssemblyProgress->SetFillColorAndOpacity(Color);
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
			FString Hint = TEXT("Bu parca sende yok. Iskeledeki Kara Borsa'dan al.");
			if (HasActivePart())
			{
				switch (CurrentStepKind())
				{
				case ERocketAssemblyStep::Bolt:
					Hint = FString::Printf(TEXT("CIVATA: %d civatayi tek tek sik (cok hizli = yalama)"), RocketSite->BoltsPerStep);
					break;
				case ERocketAssemblyStep::Weld:
					Hint = FString::Printf(TEXT("KAYNAK: tusu %.1f - %.1f sn basili tut, sonra birak"), RocketSite->WeldMinHold, RocketSite->WeldMaxHold);
					break;
				case ERocketAssemblyStep::Fuel:
					Hint = FString::Printf(TEXT("YAKIT: basili tutup doldur, %%%d - %%%d arasinda birak (tasarsa dokulur)"),
						FMath::RoundToInt(RocketSite->FuelMin * 100.f), FMath::RoundToInt(RocketSite->FuelMax * 100.f));
					break;
				}
			}
			Txt_LaunchCountdown->SetText(FText::FromString(Hint));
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
	if (PressedKey == EKeys::SpaceBar || PressedKey == EKeys::E)
	{
		if (!InKeyEvent.IsRepeat())
		{
			SetAssemblyKey(true);
		}
		return FReply::Handled();
	}

	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_RocketAssemblyBase::NativeOnKeyUp(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::SpaceBar || InKeyEvent.GetKey() == EKeys::E)
	{
		SetAssemblyKey(false);
		return FReply::Handled();
	}
	return Super::NativeOnKeyUp(InGeometry, InKeyEvent);
}

void UWBP_RocketAssemblyBase::HandleStepPressed()
{
	SetAssemblyKey(true);
}

void UWBP_RocketAssemblyBase::HandleStepReleased()
{
	SetAssemblyKey(false);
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
			// Caps title (G-18 heading style)
			Txt_StageTitle->SetText(FText::FromString(ActivePartId.IsNone() ? FString(TEXT("ROKET TAMAM"))
				: FString::Printf(TEXT("ASAMA %d/5: %s - ADIM %d/%d: %s"), FMath::Min(5, static_cast<int32>(RocketSite->CurrentStage) + 1),
					*ARocketSiteBase::GetPartLabel(ActivePartId).ToUpper(), FMath::Min(CompletedAssemblySteps + 1, TotalAssemblySteps), TotalAssemblySteps,
					*UEnum::GetDisplayValueAsText(CurrentStepKind()).ToString().ToUpper())));
		}
		else
		{
			Txt_StageTitle->SetText(FText::FromString(FString::Printf(TEXT("ROKET MONTAJI (%d/%d)"), CompletedAssemblySteps, TotalAssemblySteps)));
		}
	}
}

void UWBP_RocketAssemblyBase::CloseWindow(ERYWindowCloseReason Reason)
{
	CloseAssemblyUI();
}
