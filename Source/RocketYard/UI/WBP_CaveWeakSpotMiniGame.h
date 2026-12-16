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

	/** F5-07: the server ended the dig; close without telling it again */
	void EndFromServer();

	/** Test hook: a click at this point of the rock area, as if the mouse were there */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void Debug_ClickAt(float X, float Y);

	/** Test hook (a cheat): sends a click to the server without the screen's own bookkeeping */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Cave")
	void Debug_SendRawClick(float X, float Y);

	/** Where the current crack is in the rock area (for tests) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	FVector2D GetCurrentSpotCenter() const { return CurrentSpot.GetCenter(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsDigActive() const { return bActive; }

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
	/** F5-07: spots shown so far (hits and run-outs) and the one that is up */
	int32 SpotIndex = 0;
	FBox2D CurrentSpot = FBox2D(FVector2D::ZeroVector, FVector2D(110.f, 52.f));
	void HandleClickAt(const FVector2D& LocalPos);
	void RegisterHit();
	void SendClick(const FVector2D& Pos) const;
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
