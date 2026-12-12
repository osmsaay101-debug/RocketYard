#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_DetectorMiniGameBase.generated.h"

class UBorder;
class UButton;
class UProgressBar;
class USizeBox;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_DetectorMiniGameBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float BaseNeedleSpeed = 1.25f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float BaseGreenZoneWidth = 0.26f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float MinGreenZoneWidth = 0.09f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Detector")
	float NeedlePosition = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Detector")
	float GreenZoneStart = 0.38f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Detector")
	float GreenZoneEnd = 0.62f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Detector")
	bool bIsRunning = false;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Detector")
	void StartDetectorMiniGame();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Detector")
	void SubmitAttempt();

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Detector")
	void BP_OnDetectorResolved(bool bHitGreenSpot);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Needle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_Instruction;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_StopNeedle;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SuspicionInfo;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> GreenZoneWidget;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> GreenZoneSizer;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> ScannerNeedleWidget;

	UFUNCTION()
	void HandleStopClicked();

private:
	void BuildDefaultLayout();
	int32 NeedleDirection = 1;
	float ActiveNeedleSpeed = 1.25f;
	static constexpr float TrackPixelWidth = 460.f;
	static constexpr float NeedlePixelWidth = 8.f;
};
