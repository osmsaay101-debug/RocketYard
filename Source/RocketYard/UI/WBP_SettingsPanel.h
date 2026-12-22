#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_SettingsPanel.generated.h"

class UButton;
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

	UFUNCTION()
	void HandleClicked() { if (Callback) { Callback(); } }
};

/**
 * Shared settings panel (main menu + pause menu): GORUNTU / SES / KONTROL tabs.
 * Built fully in C++, values are read from GameUserSettings + GameUserSettings.ini on open.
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

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UFUNCTION()
	void HandleVolumeChanged(float Value);

	UFUNCTION()
	void HandleSensitivityChanged(float Value);

	UFUNCTION()
	void HandleResScaleChanged(float Value);

private:
	void BuildLayout();
	void LoadCurrentValues();
	void ResetDefaults();
	void ApplyAndSave();
	void RefreshLabels();
	void SetActiveTab(int32 TabIdx);
	void Bind(UButton* Btn, TFunction<void()> Fn);

	UVerticalBox* MakePage(FName Name);
	UVerticalBox* AddRowShell(UVerticalBox* Page, FName RowName, const FString& Label, class UHorizontalBox*& OutControlRow);
	void AddCycleRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<UTextBlock>& OutValue, TFunction<void(int32)> OnStep);
	void AddSliderRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<USlider>& OutSlider, TObjectPtr<UTextBlock>& OutValue, float Min, float Max, float Step);
	void AddSectionTitle(UVerticalBox* Page, FName Name, const FString& Title);
	void AddKeyRow(UVerticalBox* Page, FName RowName, const FString& Action, const FString& Key);
	UButton* MakeFlatButton(FName Name, const FString& Label, int32 FontSize, const FLinearColor& Fill);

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
	UPROPERTY(Transient) TObjectPtr<USlider>    Slider_Volume;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_Volume;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_MicMode;

	// KONTROL
	UPROPERTY(Transient) TObjectPtr<USlider>    Slider_Sensitivity;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_Sensitivity;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Val_InvertY;

	int32 QualityLvl = 2;
	int32 WindowModeIdx = 1;
	int32 ResolutionIdx = 2;
	bool bVSync = true;
	int32 FrameLimitIdx = 1;
	float ResScale = 1.f;
	float MasterVolume = 1.f;
	bool bOpenMic = false;
	float Sensitivity = 1.f;
	bool bInvertY = false;
	int32 ActiveTab = 0;
	bool bSyncingSliders = false;
};
