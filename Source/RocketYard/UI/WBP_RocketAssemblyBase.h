#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_RocketAssemblyBase.generated.h"

class ARocketSiteBase;
class UButton;
class UProgressBar;
class UTextBlock;

/**
 * The rocket panel ([E] at the console without the next part, or with the rocket finished): how far the rocket is, which
 * part is next and whether it is missing, and the extra seats. The assembly itself is a 2D task screen (G-24).
 */
UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_RocketAssemblyBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	TWeakObjectPtr<ARocketSiteBase> CachedRocketSite;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void InitWithRocketSite(ARocketSiteBase* InRocketSite);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void InstallExtraSeat();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void CloseAssemblyUI();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_StageTitle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SeatStatus;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_LaunchCountdown;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_AssemblyProgress;

	/** The old assembly key: a layout that still has it keeps it hidden */
	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_BoltStep;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_InstallExtraSeat;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Close;

	UFUNCTION()
	void HandleInstallExtraSeatClicked();

	UFUNCTION()
	void HandleCloseClicked();

private:
	void BuildDefaultLayout();
	void UpdateAssemblyWidgets();
};
