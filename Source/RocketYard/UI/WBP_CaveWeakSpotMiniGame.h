#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_CaveWeakSpotMiniGame.generated.h"

class ACaveWorkNode;
class UButton;
class UCanvasPanel;
class UProgressBar;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_CaveWeakSpotMiniGame : public UUserWidget, public IRYWindow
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
	int32 RequiredHits = 4;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 MaxMisses = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float TimePerSpot = 2.6f;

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
	TObjectPtr<UProgressBar> Bar_Timer;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UCanvasPanel> Canvas_RockArea;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_RockMiss;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_WeakSpot;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Cancel;

	UFUNCTION()
	void HandleWeakSpotClicked();

	UFUNCTION()
	void HandleRockMissClicked();

	UFUNCTION()
	void HandleCancelClicked();

private:
	TArray<uint8> RecordedInputs;
	int32 Hits = 0;
	int32 Misses = 0;
	float SpotTimeRemaining = 2.6f;
	float CurrentSpotLimit = 2.6f;
	float ShakeTrauma = 0.f;
	float ShakeClock = 0.f;
	float PopTimer = 0.f;
	bool bActive = false;

	void BuildDefaultLayout();
	void SpawnNextWeakSpot();
	void RegisterMiss(const FString& Reason);
	void FinishGame(bool bSuccess);
	void CancelGame();
	void UpdateStatusText(const FString& ExtraNote = FString());
};
