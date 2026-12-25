// Window_Settings: settings handlers
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

void UWBP_MainHUDBase::RefreshSettingsMenuLabels()
{
	static const TCHAR* QualNames[4] = { TEXT("DÜŞÜK"), TEXT("ORTA"), TEXT("YÜKSEK"), TEXT("EPİK") };
	static const TCHAR* WinNames[3]  = { TEXT("TAM EKRAN"), TEXT("ÇERÇEVESİZ"), TEXT("PENCERELİ") };
	static const TCHAR* ResNames[4]  = { TEXT("1280x720"), TEXT("1600x900"), TEXT("1920x1080"), TEXT("2560x1440") };

	if (Txt_SettingsQuality)     Txt_SettingsQuality->SetText(FText::FromString(QualNames[FMath::Clamp(PendingQualityLevel, 0, 3)]));
	if (Txt_SettingsWindowMode)  Txt_SettingsWindowMode->SetText(FText::FromString(WinNames[FMath::Clamp(PendingWindowModeIdx, 0, 2)]));
	if (Txt_SettingsResolution)  Txt_SettingsResolution->SetText(FText::FromString(ResNames[FMath::Clamp(PendingResolutionIdx, 0, 3)]));
	if (Txt_SettingsVSync)       Txt_SettingsVSync->SetText(FText::FromString(bPendingVSync ? TEXT("AÇIK") : TEXT("KAPALI")));
	if (Txt_SettingsSensitivity) Txt_SettingsSensitivity->SetText(FText::FromString(FString::Printf(TEXT("Fare Hassasiyeti: %.2fx"), PendingSensitivity)));
	if (Txt_SettingsVolume)      Txt_SettingsVolume->SetText(FText::FromString(FString::Printf(TEXT("Ana Ses Seviyesi: %%%d"), FMath::RoundToInt(PendingMasterVolume * 100.f))));
}

void UWBP_MainHUDBase::HandleSettingsCycleQualityClicked()
{
	PendingQualityLevel = (PendingQualityLevel + 1) % 4;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsCycleWindowModeClicked()
{
	PendingWindowModeIdx = (PendingWindowModeIdx + 1) % 3;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsCycleResolutionClicked()
{
	PendingResolutionIdx = (PendingResolutionIdx + 1) % 4;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsToggleVSyncClicked()
{
	bPendingVSync = !bPendingVSync;
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsSensitivityChanged(float NewValue)
{
	PendingSensitivity = FMath::Clamp(NewValue, 0.2f, 2.5f);
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			Prisoner->SetMouseSensitivity(PendingSensitivity);
		}
	}
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsVolumeChanged(float NewValue)
{
	PendingMasterVolume = FMath::Clamp(NewValue, 0.f, 1.f);
	if (UWorld* World = GetWorld())
	{
		if (FAudioDeviceHandle AudioDev = World->GetAudioDevice())
		{
			AudioDev->SetTransientPrimaryVolume(PendingMasterVolume);
		}
	}
	if (GConfig)
	{
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), PendingMasterVolume, GGameUserSettingsIni);
	}
	RefreshSettingsMenuLabels();
}

void UWBP_MainHUDBase::HandleSettingsApplyClicked()
{
	static const FIntPoint ResList[4] = { FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080), FIntPoint(2560, 1440) };
	static const EWindowMode::Type ModeList[3] = { EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed };

	if (UGameUserSettings* Settings = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		Settings->SetOverallScalabilityLevel(FMath::Clamp(PendingQualityLevel, 0, 3));
		Settings->SetFullscreenMode(ModeList[FMath::Clamp(PendingWindowModeIdx, 0, 2)]);
		Settings->SetScreenResolution(ResList[FMath::Clamp(PendingResolutionIdx, 0, 3)]);
		Settings->SetVSyncEnabled(bPendingVSync);
		Settings->ApplySettings(false);
		Settings->SaveSettings();
	}
	if (GConfig)
	{
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MouseSensitivity"), PendingSensitivity, GGameUserSettingsIni);
		GConfig->SetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), PendingMasterVolume, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	ShowNotification(FText::FromString(TEXT("Ayarlar uygulandı ve kaydedildi!")), ENotifySeverity::Success, 2.5f);
	HandleSettingsBackClicked();
}

void UWBP_MainHUDBase::HandleSettingsBackClicked()
{
	bShowingSettingsPanel = false;
	if (PauseSettingsVBox) PauseSettingsVBox->SetVisibility(ESlateVisibility::Collapsed);
	if (PauseMainVBox)     PauseMainVBox->SetVisibility(ESlateVisibility::Visible);
}
