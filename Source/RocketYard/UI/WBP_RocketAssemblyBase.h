#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/RocketYardTypes.h"
#include "WBP_RocketAssemblyBase.generated.h"

class ARocketSiteBase;
class UButton;
class UProgressBar;
class UTextBlock;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnRocketAssemblyComplete, bool, bSuccess);

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_RocketAssemblyBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Escape")
	FOnRocketAssemblyComplete OnAssemblyComplete;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	TWeakObjectPtr<ARocketSiteBase> CachedRocketSite;

	UPROPERTY(BlueprintReadWrite, Category = "RocketYard|Escape")
	FName ActivePartId = FName(TEXT("RocketFrame"));

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 TotalAssemblySteps = 5;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Escape")
	int32 CompletedAssemblySteps = 0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void InitWithRocketSite(ARocketSiteBase* InRocketSite, int32 InTotalSteps = 5);

	/** A quick tap of the assembly key (press and release) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void PerformAssemblyStep();

	/** F5-08: the assembly key goes down / up; the server times it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void SetAssemblyKey(bool bDown);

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
	virtual FReply NativeOnKeyUp(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_StageTitle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SeatStatus;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_LaunchCountdown;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_AssemblyProgress;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_BoltStep;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_InstallExtraSeat;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Close;

	UFUNCTION()
	void HandleBoltStepClicked();

	UFUNCTION()
	void HandleStepPressed();

	UFUNCTION()
	void HandleStepReleased();

	UFUNCTION()
	void HandleInstallExtraSeatClicked();

	UFUNCTION()
	void HandleCloseClicked();

private:
	void BuildDefaultLayout();
	void UpdateAssemblyWidgets();
	bool HasActivePart() const;
	/** F5-08 */
	bool bKeyDown = false;
	double LocalPressStart = 0.0;
	ERocketAssemblyStep CurrentStepKind() const;
};
