#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "WBP_MainHUDBase.generated.h"

class UTextBlock;
class UProgressBar;
class AGS_IslandState;
class ACaveNoiseManager;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainHUDBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowStatusToast(const FText& Message, float Duration = 3.0f);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnQuotasRefreshed(const TArray<FResourceQuotaEntry>& Quotas);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_DayNumber;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PhaseName;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PhaseTimer;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_QuotaSummary;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SharedVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PersonalCash;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ActiveNightBoat;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_StatusToast;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_InteractPrompt;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_CaveAlert;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_VoiceEffect;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Suspicion;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Oxygen;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_RocketProgress;

	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	UFUNCTION()
	void HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas);

	UFUNCTION()
	void HandleSharedVaultUpdated(int32 NewVaultCoins);

	UFUNCTION()
	void HandleNightBoatChanged(FName BoatId, const FText& BoatDisplayName);

	UFUNCTION()
	void HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent);

private:
	void BuildDefaultLayout();
	TWeakObjectPtr<AGS_IslandState> CachedIslandState;
	TWeakObjectPtr<ACaveNoiseManager> CachedNoiseManager;
	float NoiseLookupTimer = 0.f;
	float ToastTimeRemaining = 0.f;

	void RefreshAllFromIslandState();
};
