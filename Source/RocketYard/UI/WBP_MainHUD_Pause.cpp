// Window_Pause: pause menu (the settings view is built here too)
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "UI/RYKit.h"
#include "UI/WBP_SettingsPanel.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/SteamLobbySubsystem.h"
#include "Kismet/GameplayStatics.h"

void UWBP_MainHUDBase::BuildLayout_PauseAndSettings(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 8. PAUSE MENU [ESC / P]
	// =========================================================================
	UBorder* PauseBackdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PauseBackdrop"));
	PauseBackdrop->SetBrushColor(RYStyle::Dim);
	PauseBackdrop->SetVisibility(ESlateVisibility::Collapsed);
	PauseOverlayRoot = PauseBackdrop;
	if (UCanvasPanelSlot* PSlot = Canvas->AddChildToCanvas(PauseBackdrop))
	{
		PSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		PSlot->SetOffsets(FMargin(0.f));
		PSlot->SetZOrder(45);
	}

	UBackgroundBlur* PauseBlur = WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass(), TEXT("PauseBlur"));
	PauseBlur->SetBlurStrength(7.0f);
	PauseBackdrop->AddChild(PauseBlur);

	UOverlay* PauseCenterOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseCenterOv"));
	PauseBlur->AddChild(PauseCenterOv);

	USizeBox* PauseShellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PauseShellSize"));
	PauseShellSize->SetWidthOverride(420.f);
	if (UOverlaySlot* S = PauseCenterOv->AddChildToOverlay(PauseShellSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* PauseContentSwitch = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("PauseRightPaneOv"));
	UBorder* PauseCardBorder = FRocketYardUIBuilder::MakeDarkPanel(WidgetTree, TEXT("PauseCard"));
	PauseCardBorder->SetPadding(FMargin(44.f, 40.f, 44.f, 44.f));
	PauseCardBorder->AddChild(PauseContentSwitch);
	PauseShellSize->AddChild(PauseCardBorder);

	// --- VIEW A: ULTRA-CLEAN MINIMAL PAUSE MENU (DEFAULT) ---
	UVerticalBox* MinimalPauseVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseDossierVBox"));
	PauseMainVBox = MinimalPauseVBox;
	if (UOverlaySlot* S = PauseContentSwitch->AddChildToOverlay(MinimalPauseVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UBorder* PauseHdr = RYKit::TapeLine(WidgetTree, TEXT("PauseTitleTape"), TEXT("DURAKLATILDI"), 21, -1.f, TEXT("Txt_PauseTitle"));
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, PauseHdr, 12.f, HAlign_Center);

	UButton* BtnResume = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseResume"), TEXT("DEVAM ET"), RYStyle::Accent);
	BtnResume->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseResumeClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnResume, 8.f);

	UButton* BtnSettings = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseSettings"), TEXT("AYARLAR"), Col_SteelRim);
	BtnSettings->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenSettingsClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnSettings, 8.f);

	UButton* BtnLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseLobby"), TEXT("CO-OP LOBİ"), Col_SteelRim);
	BtnLobby->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseOpenLobbyClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnLobby, 8.f);

	Btn_Unstuck = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseUnstuck"), TEXT("SIKIŞTIM"), Col_SteelRim); // G-175
	Btn_Unstuck->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseUnstuckClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, Btn_Unstuck, 8.f);

	UButton* BtnReturnMenu = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseReturnMenu"), TEXT("KAYDET VE MENÜYE DÖN"), Col_SteelRim);
	BtnReturnMenu->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseReturnMenuClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnReturnMenu, 8.f);

	UButton* BtnQuit = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PauseQuit"), TEXT("KAYDET VE ÇIK"), RYStyle::BadFill);
	BtnQuit->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseQuitClicked);
	FRocketYardUIBuilder::AddToVBox(MinimalPauseVBox, BtnQuit, 2.f);

	// Unused legacy stat pointers kept null cleanly
	Txt_PausePhaseBadge = nullptr;
	Txt_PauseStatVault = nullptr;
	Txt_PauseStatStash = nullptr;

	// --- VIEW B: COMPACT SETTINGS ---
	UVerticalBox* SetVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PauseSettingsVBox"));
	SetVBox->SetVisibility(ESlateVisibility::Collapsed);
	PauseSettingsVBox = SetVBox;
	if (UOverlaySlot* S = PauseContentSwitch->AddChildToOverlay(SetVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* SetTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetTitle"), TEXT("AYARLAR"), 20, Col_WarmCream);
	SetTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(SetVBox, SetTitle, 10.f, HAlign_Center);

	auto AddSettingCycleRow = [&](const TCHAR* RowName, const TCHAR* Label, TObjectPtr<UTextBlock>& OutValText, const TCHAR* BtnName) -> UButton*
	{
		UBorder* RowBg = FRocketYardUIBuilder::MakeCard(WidgetTree, *FString::Printf(TEXT("%s_Bg"), RowName));
		FRocketYardUIBuilder::AddToVBox(SetVBox, RowBg, 5.f);

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
		RowBg->AddChild(Row);

		UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), RowName), Label, 13, Col_WarmCream);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Lbl))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
		}

		OutValText = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), RowName), TEXT("-"), 13, Col_MustardGold);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(OutValText))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(6.f, 0.f, 8.f, 0.f));
		}

		UButton* CycleBtn = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, TEXT("< >"), Col_SteelRim);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(CycleBtn))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}
		return CycleBtn;
	};

	AddSettingCycleRow(TEXT("Row_Quality"), TEXT("Grafik"), Txt_SettingsQuality, TEXT("Btn_SetQuality"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleQualityClicked);
	AddSettingCycleRow(TEXT("Row_WinMode"), TEXT("Ekran"), Txt_SettingsWindowMode, TEXT("Btn_SetWinMode"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleWindowModeClicked);
	AddSettingCycleRow(TEXT("Row_Res"), TEXT("Çözünürlük"), Txt_SettingsResolution, TEXT("Btn_SetRes"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsCycleResolutionClicked);
	AddSettingCycleRow(TEXT("Row_VSync"), TEXT("VSync"), Txt_SettingsVSync, TEXT("Btn_SetVSync"))
		->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsToggleVSyncClicked);

	Txt_SettingsSensitivity = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetSens"), TEXT("Hassasiyet: 1.00x"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsSensitivity, 3.f);

	Slider_SettingsSensitivity = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetSens"));
	Slider_SettingsSensitivity->SetMinValue(0.2f);
	Slider_SettingsSensitivity->SetMaxValue(2.5f);
	Slider_SettingsSensitivity->SetStepSize(0.05f);
	Slider_SettingsSensitivity->SetValue(1.0f);
	Slider_SettingsSensitivity->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsSensitivityChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsSensitivity, 6.f);

	Txt_SettingsVolume = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SetVol"), TEXT("Ses: %100"), 12, Col_WarmCream);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Txt_SettingsVolume, 3.f);

	Slider_SettingsVolume = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), TEXT("Slider_SetVol"));
	Slider_SettingsVolume->SetMinValue(0.0f);
	Slider_SettingsVolume->SetMaxValue(1.0f);
	Slider_SettingsVolume->SetStepSize(0.05f);
	Slider_SettingsVolume->SetValue(1.0f);
	Slider_SettingsVolume->OnValueChanged.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsVolumeChanged);
	FRocketYardUIBuilder::AddToVBox(SetVBox, Slider_SettingsVolume, 8.f);

	UButton* BtnApply = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SetApply"), TEXT("UYGULA"), RYStyle::GoodFill);
	BtnApply->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsApplyClicked);
	FRocketYardUIBuilder::AddToVBox(SetVBox, BtnApply, 6.f);

	UButton* BtnSetBack = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_SetBack"), TEXT("GERİ"), Col_SteelRim);
	BtnSetBack->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleSettingsBackClicked);
	FRocketYardUIBuilder::AddToVBox(SetVBox, BtnSetBack, 2.f);
}

void UWBP_MainHUDBase::TogglePauseOverlay()
{
	SetPauseOpen(!bIsPauseOpen);
}

void UWBP_MainHUDBase::SetPauseOpen(bool bOpen)
{
	if (bOpen && bIsInventoryOpen)
	{
		SetInventoryOpen(false);
	}

	bIsPauseOpen = bOpen;
	bShowingSettingsPanel = false;

	if (!bOpen && ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePauseSettingsPanelClosed);
		ActiveSettingsPanel->RemoveFromParent();
		ActiveSettingsPanel = nullptr;
	}

	if (PauseMainVBox)     PauseMainVBox->SetVisibility(ESlateVisibility::Visible);
	if (PauseSettingsVBox) PauseSettingsVBox->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseOverlayRoot)  PauseOverlayRoot->SetVisibility(bIsPauseOpen ? ESlateVisibility::Visible : ESlateVisibility::Collapsed);
	if (CrosshairDot)      CrosshairDot->SetVisibility((bIsPauseOpen || bIsInventoryOpen) ? ESlateVisibility::Collapsed : ESlateVisibility::Visible);

	if (bIsPauseOpen)
	{
		// Populate live Prisoner Dossier snapshot when opening pause panel
		if (AGS_IslandState* GS = CachedIslandState.Get())
		{
			if (Txt_PausePhaseBadge)
			{
				const TCHAR* PhaseStr = (GS->CurrentPhase == EDayPhase::Day)
					? TEXT("GÜNDÜZ")
					: (GS->CurrentPhase == EDayPhase::EveningBridgeCheck ? TEXT("AKŞAM GEÇİŞİ") : TEXT("GECE"));
				Txt_PausePhaseBadge->SetText(FText::FromString(FString::Printf(TEXT("GÜN %d  •  %s"), GS->CurrentDay, PhaseStr)));
			}
			if (Txt_PauseStatVault)
			{
				Txt_PauseStatVault->SetText(FText::FromString(FString::Printf(TEXT("$%d"), GS->SharedVaultCoins)));
			}
		}
		if (UCOMP_PrisonerStash* Stash = GetOwningPrisonerStash())
		{
			if (Txt_PauseStatStash)
			{
				int32 Pieces = 0;
				for (const FInventoryItemData& Item : Stash->SecretStash)
				{
					Pieces += FMath::Max(1, Item.Quantity);
				}
				Txt_PauseStatStash->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), Pieces, Stash->GetBagCapacity())));
			}
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (bIsPauseOpen)
		{
			FInputModeGameAndUI Mode;
			Mode.SetWidgetToFocus(TakeWidget());
			Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
			PC->SetInputMode(Mode);
			PC->SetShowMouseCursor(true);
		}
		else if (!bIsInventoryOpen)
		{
			APC_PrisonerController_K2::ReleaseWindow(PC, nullptr);
		}
	}
}

void UWBP_MainHUDBase::HandlePauseResumeClicked()
{
	SetPauseOpen(false);
}

void UWBP_MainHUDBase::HandlePauseShowDossierClicked()
{
	HandleSettingsBackClicked();
}

void UWBP_MainHUDBase::HandlePauseOpenSettingsClicked()
{
	if (ActiveSettingsPanel)
	{
		return;
	}
	bShowingSettingsPanel = true;
	if (PauseMainVBox)
	{
		PauseMainVBox->SetVisibility(ESlateVisibility::Collapsed);
	}
	ActiveSettingsPanel = UWBP_SettingsPanel::OpenFor(this, GetOwningPlayer(), 80);
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.AddDynamic(this, &UWBP_MainHUDBase::HandlePauseSettingsPanelClosed);
	}
}

void UWBP_MainHUDBase::HandlePauseSettingsPanelClosed()
{
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePauseSettingsPanelClosed);
		ActiveSettingsPanel = nullptr;
	}
	bShowingSettingsPanel = false;
	if (bIsPauseOpen)
	{
		if (PauseMainVBox)
		{
			PauseMainVBox->SetVisibility(ESlateVisibility::Visible);
		}
		SetKeyboardFocus();
	}
}

void UWBP_MainHUDBase::HandlePauseOpenLobbyClicked()
{
	SetPauseOpen(false);
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer()))
	{
		PC->OpenLobbyOnly();
	}
}

void UWBP_MainHUDBase::HandlePauseUnstuckClicked()
{
	SetPauseOpen(false); // the answer is a notice, and he watches where he goes
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetOwningPlayer()))
	{
		PC->Server_Unstuck();
	}
}

void UWBP_MainHUDBase::TickUnstuckButton()
{
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(GetOwningPlayer());
	if (!bIsPauseOpen || !Btn_Unstuck || !PC)
	{
		return;
	}
	const int32 Wait = FMath::CeilToInt32(PC->GetUnstuckWait());
	if (Wait != ShownUnstuckWait)
	{
		ShownUnstuckWait = Wait;
		Btn_Unstuck->SetIsEnabled(Wait <= 0);
		if (UTextBlock* Label = Cast<UTextBlock>(Btn_Unstuck->GetContent()))
		{
			Label->SetText(FText::FromString(Wait > 0 ? FString::Printf(TEXT("SIKIŞTIM (%d sn)"), Wait) : FString(TEXT("SIKIŞTIM"))));
		}
	}
}

void UWBP_MainHUDBase::HandlePauseReturnMenuClicked()
{
	SetPauseOpen(false);
	if (UWorld* World = GetWorld())
	{
		if (AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->SaveIslandNow();
		}
	}
	if (UGameInstance* GI = GetGameInstance())
	{
		if (USteamLobbySubsystem* Lobby = GI->GetSubsystem<USteamLobbySubsystem>())
		{
			Lobby->DestroyCurrentLobby(); // G-316: else the menu still says "room open" and joining is refused
		}
	}
	UGameplayStatics::OpenLevel(this, FName(TEXT("Map_MainMenu")));
}

void UWBP_MainHUDBase::HandlePauseQuitClicked()
{
	if (UWorld* World = GetWorld())
	{
		if (AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->SaveIslandNow();
		}
	}
	UKismetSystemLibrary::QuitGame(this, GetOwningPlayer(), EQuitPreference::Quit, false);
}

void UWBP_MainHUDBase::CloseAllPanels()
{
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.RemoveDynamic(this, &UWBP_MainHUDBase::HandlePauseSettingsPanelClosed);
		ActiveSettingsPanel->RemoveFromParent();
		ActiveSettingsPanel = nullptr;
	}
	if (bIsUpgradeOpen)
	{
		CloseUpgradeMenu();
	}
	if (bIsPauseOpen)
	{
		SetPauseOpen(false);
	}
	if (bIsInventoryOpen)
	{
		SetInventoryOpen(false);
	}
}
