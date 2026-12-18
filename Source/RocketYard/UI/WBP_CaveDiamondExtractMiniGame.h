#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_CaveDiamondExtractMiniGame.generated.h"

class ACaveWorkNode;
class UBorder;
class UButton;
class UCanvasPanel;
class UProgressBar;
class UTextBlock;

/** G-25: the old diamond window. Nothing opens it any more; the class stays only for its asset /Game/UI/WBP_CaveDiamondExtract. */
UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_CaveDiamondExtractMiniGame : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	TWeakObjectPtr<ACaveWorkNode> ActiveCaveNode;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 ActiveSessionId = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float NeedleSpeed = 1.15f;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void InitForCaveNode(ACaveWorkNode* InNode, int32 InSessionId = 0);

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
	TObjectPtr<UTextBlock> Txt_ZoneBadge;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UCanvasPanel> Canvas_PrecisionTrack;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UBorder> Border_SafeZone;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UBorder> Border_Needle;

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
	float ShakeTrauma = 0.f;
	float ShakeClock = 0.f;
	float PopTimer = 0.f;
	bool bActive = false;

	static constexpr float TrackWidth = 540.f;
	static constexpr float SafeMin = 0.30f;
	static constexpr float SafeMax = 0.70f;

	void BuildDefaultLayout();
	void RefreshLockVisuals();
	void TryUnlock(int32 Index, UButton* Btn);
	void FinishExtract(bool bPerfectExtract);
	void CancelExtract();
	void UpdateStatusText(const FString& ExtraNote = FString());
	UButton* GetLockButton(int32 Index) const;
};
