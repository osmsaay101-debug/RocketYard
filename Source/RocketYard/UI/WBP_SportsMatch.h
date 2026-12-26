// Rocket Yard — G-179: "Maç Başlat" at a scoreboard: who plays with whom, how many, what decides. In the shared window theme (G-93).

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Sports/SportsScoreboard.h"
#include "UI/RYTextCache.h"
#include "UI/RYWindow.h"
#include "WBP_SportsMatch.generated.h"

class UBorder;
class UButton;
class UHorizontalBox;
class USettingsPanelClick;
class UTextBlock;
class UVerticalBox;

/** One team's side of the window */
USTRUCT()
struct FRYMatchSide
{
	GENERATED_BODY()

	UPROPERTY(Transient) TObjectPtr<UTextBlock> Size;
	UPROPERTY(Transient) TArray<TObjectPtr<UTextBlock>> Names;
	UPROPERTY(Transient) TObjectPtr<UButton> Less;
	UPROPERTY(Transient) TObjectPtr<UButton> More;
	UPROPERTY(Transient) TObjectPtr<UButton> Join;
};

/** One row of choices */
USTRUCT()
struct FRYMatchChoice
{
	GENERATED_BODY()

	UPROPERTY(Transient) TArray<TObjectPtr<UButton>> Buttons;
	int32 Shown = INDEX_NONE;
};

UCLASS()
class ROCKETYARD_API UWBP_SportsMatch : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** Before it is shown */
	UPROPERTY(Transient)
	TObjectPtr<ASportsScoreboard> Board;

	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildLayout();
	void BuildSide(UHorizontalBox* Row, int32 Team);
	void BuildChoice(UVerticalBox* Page, const TCHAR* Name, const FString& Label, const TArray<FString>& Texts, ERYMatchAsk Asks, FRYMatchChoice& Out);
	void Choose(FRYMatchChoice& Choice, int32 Index, bool bEnabled);
	void Refresh();
	void PressMain();
	void Ask(ERYMatchAsk What, int32 Value = 0);
	void Bind(UButton* Btn, TFunction<void()> Fn);

	UPROPERTY(Transient) FRYMatchSide Sides[2];
	UPROPERTY(Transient) FRYMatchChoice Styles;
	UPROPERTY(Transient) FRYMatchChoice Targets;
	UPROPERTY(Transient) FRYMatchChoice Minutes;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Style;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Status;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Score;
	UPROPERTY(Transient) TObjectPtr<UButton> Btn_Main;
	UPROPERTY(Transient) TObjectPtr<UButton> Btn_Leave;
	UPROPERTY(Transient) TObjectPtr<UButton> Btn_Reset;
	UPROPERTY(Transient) TArray<TObjectPtr<USettingsPanelClick>> ClickHandlers;

	FRYTextCache TextCache;
	float RefreshIn = 0.f;
	int8 MainShown = -1;
};
