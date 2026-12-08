#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_CaveDiamondExtractMiniGame.generated.h"

class ACaveWorkNode;
class UButton;
class UCanvasPanel;
class UProgressBar;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_CaveDiamondExtractMiniGame : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	TWeakObjectPtr<ACaveWorkNode> ActiveCaveNode;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float NeedleSpeed = 1.25f;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void InitForCaveNode(ACaveWorkNode* InNode);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_Title;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_Status;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Precision;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UCanvasPanel> Canvas_DiamondArea;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Lock_0;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Lock_1;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Lock_2;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Lock_3;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_DiamondCore;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Cancel;

	UFUNCTION()
	void HandleLock0();

	UFUNCTION()
	void HandleLock1();

	UFUNCTION()
	void HandleLock2();

	UFUNCTION()
	void HandleLock3();

	UFUNCTION()
	void HandleDiamondCoreClicked();

	UFUNCTION()
	void HandleCancelClicked();

private:
	bool bLockCleared[4] = { false, false, false, false };
	int32 ClearedCount = 0;
	int32 MissCount = 0;
	float NeedlePosition = 0.f;
	int32 NeedleDir = 1;
	bool bActive = false;

	void BuildDefaultLayout();
	void TryUnlock(int32 Index, UButton* Btn);
	void FinishExtract(bool bPerfectExtract);
	void CancelExtract();
	void UpdateStatusText(const FString& ExtraNote = FString());
};
