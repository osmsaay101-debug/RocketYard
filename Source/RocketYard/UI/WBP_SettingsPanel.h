#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Audio/RYVolumes.h"
#include "InputCoreTypes.h"
#include "WBP_SettingsPanel.generated.h"

class UBorder;
class UButton;
class UHorizontalBox;
class USlider;
class UTextBlock;
class UVerticalBox;
class UWidgetSwitcher;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FOnSettingsPanelClosed);

/** Small click forwarder so one panel can bind many buttons to lambdas */
UCLASS()
class ROCKETYARD_API USettingsPanelClick : public UObject
{
	GENERATED_BODY()

public:
	TFunction<void()> Callback;

	TFunction<void(float)> Slid;

	UFUNCTION()
	void HandleClicked() { if (Callback) { Callback(); } }
	UFUNCTION()
	void HandleSlid(float Value) { if (Slid) { Slid(Value); } }
};

/**
 * Shared settings panel (main menu + pause menu): GORUNTU / SES / KONTROL tabs.
 * Built fully in C++, values are read from GameUserSettings + GameUserSettings.ini on open.
 * G-245: a slider for each group of sounds, heard at once; G-246: a click on a key waits for the new one. Both are kept only by UYGULA.
 */
UCLASS()
class ROCKETYARD_API UWBP_SettingsPanel : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Settings")
	FOnSettingsPanelClosed OnClosed;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Settings")
	void ClosePanel();

	/** Opens a fresh panel on top of everything and focuses it */
	static UWBP_SettingsPanel* OpenFor(UObject* WorldContext, APlayerController* Owner, int32 ZOrder = 80);

	/** For pictures and tests: 0 picture, 1 sound, 2 keys; Action: as if its key had been clicked */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void ShowPage(int32 TabIdx, int32 Action = -1);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void PressForAction(FKey Key) { TakeNewKey(Key); }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void ApplyNow() { ApplyAndSave(); }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

	UFUNCTION()
	void HandleSensitivityChanged(float Value);

	UFUNCTION()
	void HandleResScaleChanged(float Value);

private:
	void BuildLayout();
	void LoadCurrentValues();
	void SyncSliders();
	void ResetDefaults();
	void ApplyAndSave();
	void RefreshLabels();
	void SetActiveTab(int32 TabIdx);
	void Bind(UButton* Btn, TFunction<void()> Fn);

	UVerticalBox* MakePage(FName Name);
	void AddCycleRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<UTextBlock>& OutValue, TFunction<void(int32)> OnStep);
	void AddSliderRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<USlider>& OutSlider, TObjectPtr<UTextBlock>& OutValue, float Min, float Max, float Step);
	void AddVolumeRow(UVerticalBox* Page, ERYVolume What, FName RowName, const FString& Label);
	void SetVolumeText(int32 What);
	void AddKeyRow(UVerticalBox* Column, int32 Action);
	/** The key he wants to change; INDEX_NONE: none */
	void WaitForKey(int32 Action);
	void TakeNewKey(const FKey& Key);
	void RefreshKeys();

	UPROPERTY(Transient) TArray<TObjectPtr<USettingsPanelClick>> ClickHandlers;
	UPROPERTY(Transient) TObjectPtr<UWidgetSwitcher> PageSwitcher;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> TabButtons;

	// GORUNTU
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_Quality;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_WindowMode;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_Resolution;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_VSync;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_FrameLimit;
	UPROPERTY(Transient) TObjectPtr<USlider>    Slider_ResScale;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_ResScale;

	// SES
	UPROPERTY(Transient) TArray<TObjectPtr<USlider>> VolumeSliders; // in the order of ERYVolume
	UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> VolumeTexts;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_MicMode;

	// KONTROL
	UPROPERTY(Transient) TObjectPtr<USlider>    Slider_Sensitivity;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_Sensitivity;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_InvertY;
	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> KeyButtons; // in the order of RYKeys::Actions
	UPROPERTY(Transient) TArray<TObjectPtr<UBorder>> KeyCaps;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_KeyHint;

	int32 QualityLvl = 2;
	int32 WindowModeIdx = 1;
	int32 ResolutionIdx = 2;
	bool bVSync = true;
	int32 FrameLimitIdx = 1;
	float ResScale = 1.f;
	float Volumes[static_cast<int32>(ERYVolume::Num)] = { 1.f, 1.f, 1.f, 1.f, 1.f, 1.f, 1.f };
	TArray<FKey> Keys;
	int32 WaitingAction = INDEX_NONE;
	bool bApplied = false;
	bool bOpenMic = false;
	float Sensitivity = 1.f;
	bool bInvertY = false;
	int32 ActiveTab = 0;
	bool bSyncingSliders = false;
};
