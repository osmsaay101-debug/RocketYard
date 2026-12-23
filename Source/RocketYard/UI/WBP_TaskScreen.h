// Rocket Yard - G-22: the window of a 2D task screen. It runs the game's View and the player's copy of the rules, paints
// them with the 2D canvas on worker threads, sends the hand's moves to the server and shows the server's result.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Styling/SlateBrush.h"
#include "UI/RYWindow.h"
#include "UI/TaskScreen/RYTaskGame.h"
#include "WBP_TaskScreen.generated.h"

class URYTactileComponent;
class UTexture2D;
struct FRYTaskFrame;

UCLASS()
class ROCKETYARD_API UWBP_TaskScreen : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	UWBP_TaskScreen(const FObjectInitializer& ObjectInitializer);

	/** Before it is shown: the game, the server's seed and numbers. False if there is no such game */
	bool SetupTask(URYTactileComponent* InTactile, AActor* InStation, ERYTask InGame, int32 Seed, const TArray<float>& Params);

	AActor* GetStation() const { return Station.Get(); }

	/** From the server */
	void TaskData(const TArray<int32>& Data);
	void TaskResult(int32 Outcome, int32 Grade, const FString& Reward);
	/** The session is over on the server. Without a result (cancelled, tased, walked off) the screen closes */
	void SessionEnded();

	/** IRYWindow: [Esc], shock, match end */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

	// ---- tests
	/** The rules' own test player takes over */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_SetBot(bool bOn);
	/** "game step outcome grade result(0/1) frames" of this machine's copy */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Debug")
	FString Debug_GetState() const;
	/** Kind 0 move, 1 button down, 2 button up; X, Y in canvas units (800 x 560); Button 0 left, 2 right */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Debug")
	void Debug_Mouse(int32 Kind, float X, float Y, int32 Button);
	/** This machine's copy of the rules, to look at */
	const FRYTaskLogic* Debug_GetLogic() const { return Logic.Get(); }

protected:
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual void NativeDestruct() override;
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect,
		FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual void NativeOnMouseCaptureLost(const FCaptureLostEvent& CaptureLostEvent) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FCursorReply NativeOnCursorQuery(const FGeometry& InGeometry, const FPointerEvent& InCursorEvent) override;

private:
	/** Where the 800 x 560 panel lies in the window (local units) and how big one canvas unit is */
	void PanelRect(const FGeometry& Geometry, FVector2D& OutPos, double& OutUnit) const;
	void FeedMouse(const FGeometry& Geometry, const FPointerEvent& Event);
	void FlushInputs(bool bNow);
	void PlaySounds();
	void UpdatePicture(const FGeometry& Geometry);

	TWeakObjectPtr<URYTactileComponent> Tactile;
	TWeakObjectPtr<AActor> Station;
	ERYTask Game = ERYTask::None;
	TUniquePtr<FRYTaskLogic> Logic;
	TUniquePtr<FRYTaskView> View;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Picture;
	FSlateBrush PictureBrush;
	FSlateBrush ShadeBrush;
	TSharedPtr<FRYTaskFrame> Working;
	TArray<TSharedPtr<FRYTaskFrame>> Idle;

	float OpenTime = 0.f;
	float SendTimer = 0.f;
	/** > 0: closes when it runs out (the session ended without a word / the card never came) */
	float CloseTimer = 0.f;
	bool bClosed = false;
	bool bServerDone = false;
	bool bSessionOver = false;
	int32 FramesShown = 0;
};
