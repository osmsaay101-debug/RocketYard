#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_DetectorMiniGameBase.generated.h"

class UButton;
class UProgressBar;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_DetectorMiniGameBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float BaseNeedleSpeed = 1.35f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float BaseGreenZoneWidth = 0.24f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Detector")
	float MinGreenZoneWidth = 0.08f;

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

	UFUNCTION()
	void HandleStopClicked();

private:
	void BuildDefaultLayout();
	int32 NeedleDirection = 1;
};
