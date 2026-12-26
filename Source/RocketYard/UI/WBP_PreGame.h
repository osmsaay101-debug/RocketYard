// Rocket Yard - G-170: the screen before the first day, in the shared window theme (G-93): who is here, who is ready, "HAZIRIM" for
// everybody and "OYUNU BAŞLAT" for the host. It can be closed to look round the dorm; a small line under the clock says how it comes back.

#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYTextCache.h"
#include "UI/RYWindow.h"
#include "WBP_PreGame.generated.h"

class UBorder;
class UButton;
class UImage;
class USettingsPanelClick;
class UTextBlock;

/** One player in the list */
USTRUCT()
struct FRYPreGameRow
{
	GENERATED_BODY()

	UPROPERTY(Transient) TObjectPtr<UBorder> Card;
	UPROPERTY(Transient) TObjectPtr<UImage> Dot;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Name;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Role;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> State;
	int8 Shown = -1; // 0 waits, 1 ready
};

UCLASS()
class ROCKETYARD_API UWBP_PreGame : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnKeyUp(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	void BuildLayout();
	void Refresh();
	bool TakeKey(const FKeyEvent& Key);
	/** The main button, also [Enter]: a host who is alone starts, everybody else is ready (or not any more) */
	void PressMain();
	void PressStart();
	/** [V] goes on working while the window has the keyboard */
	void Talk(bool bOn);
	void Bind(UButton* Btn, TFunction<void()> Fn);

	UPROPERTY(Transient) TArray<FRYPreGameRow> Rows;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Status;
	UPROPERTY(Transient) TObjectPtr<UButton> Btn_Ready;
	UPROPERTY(Transient) TObjectPtr<UButton> Btn_Start;
	UPROPERTY(Transient) TArray<TObjectPtr<USettingsPanelClick>> ClickHandlers;

	FRYTextCache Texts;
	int8 ReadyShown = -1;
	float RefreshIn = 0.f;
	bool bTalking = false;
};

/** The line under the clock while that window is closed */
UCLASS()
class ROCKETYARD_API UWBP_PreGameHint : public UUserWidget
{
	GENERATED_BODY()

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Txt_Hint;
	FRYTextCache Texts;
};
