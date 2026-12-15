#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/RocketYardTypes.h"
#include "WBP_WorkMiniGameBase.generated.h"

class AWorkNodeBase;
class UBorder;
class UButton;
class UCanvasPanel;
class UProgressBar;
class UTextBlock;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FOnWorkMiniGameFinished, bool, bSuccess, float, Accuracy);

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_WorkMiniGameBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintAssignable, Category = "RocketYard|WorkNode")
	FOnWorkMiniGameFinished OnMiniGameFinished;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	TWeakObjectPtr<AWorkNodeBase> ActiveWorkNode;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	int32 ActiveSessionId = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	EWorkJobType CurrentJobType = EWorkJobType::Fishing;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float NeedlePosition = 0.f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float TargetStart = 0.35f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	float TargetEnd = 0.65f;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	int32 RequiredHits = 3;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	int32 SuccessfulHits = 0;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|WorkNode")
	int32 MissedHits = 0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|WorkNode")
	void StartWorkMiniGame(EWorkJobType InJobType, int32 InRequiredHits = 3, float InSpeed = 1.1f);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|WorkNode")
	void StartWorkMiniGameForNode(AWorkNodeBase* WorkNode, int32 InSessionId = 0, int32 InRequiredHits = 3, float InSpeed = 1.1f);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|WorkNode")
	void TriggerHit();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_TimingNeedle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_JobTitle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_HitsProgress;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_ActionHit;

	UFUNCTION()
	void HandleActionHitClicked();

private:
	void BuildDefaultLayout();
	void UpdateTargetVisuals();

	UPROPERTY(Transient)
	TObjectPtr<UBorder> TargetZoneBorder;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> NeedleBorder;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_Feedback;

	float TrackWidth = 440.f;
	float NeedleSpeed = 0.85f;
	int32 NeedleDirection = 1;
	bool bIsActive = false;
	float AccumulatedAccuracy = 0.f;

	void RandomizeTargetWindow();
	void UpdateProgressText();
	void FinishMiniGame(bool bSuccess);
};
