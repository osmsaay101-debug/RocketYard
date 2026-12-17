#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_PrisonMiniGame.generated.h"

class UAdminPanelClick;
class UBorder;
class USizeBox;
class UTextBlock;
class UVerticalBox;

/** One screen for every prison mini-game: a track with a needle, a line of feedback and a few buttons */
UCLASS()
class ROCKETYARD_API UWBP_PrisonMiniGame : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	/** Call before the widget is shown */
	void StartMiniGame(APrisonMiniGameActor* InSource);

	APrisonMiniGameActor* GetSource() const { return Source.Get(); }

	/** Server answer; bClose leaves it on screen for a moment and then closes */
	void ShowFeedback(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed = false);

	void CloseMiniGame();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildDefaultLayout();
	void AddTrack(UVerticalBox* Box);
	void AddClickButton(UVerticalBox* Box, const FString& Name, const FString& Label, const FLinearColor& Color, TFunction<void()> OnClick);
	void PlaceZone(float Start, float Width);
	void PlaceNeedle(float Position);
	void SetInfo(const FString& Text);

	void PressAction();
	void StartPin(int32 NewPin);
	void PlaceBet(int32 Bet);

	/** Leaves the game; the server hears about it where it matters */
	void GiveUp();

	void SendInput(int32 Value) const;

	TWeakObjectPtr<APrisonMiniGameActor> Source;
	EPrisonMiniGame Mode = EPrisonMiniGame::LockPick;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_Info;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_Feedback;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> ZoneWidget;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> ZoneSizer;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> NeedleWidget;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAdminPanelClick>> ClickHandlers;

	float NeedlePosition = 0.f;
	float NeedleSpeed = 0.f;
	float ZoneStart = 0.f;
	float ZoneWidth = 0.f;
	int32 Pin = 0;
	int32 UnsentPresses = 0;
	float SendTimer = 0.f;
	float RollTimer = 0.f;
	float CloseTimer = 0.f;
	bool bRunning = true;
};
