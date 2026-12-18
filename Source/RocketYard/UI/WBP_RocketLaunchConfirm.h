#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_RocketLaunchConfirm.generated.h"

class ARocketSiteBase;
class UButton;

/**
 * G-14: "are you sure?" before the rocket leaves. Opened by [E] on the cabin console; the server checks everything
 * again when the answer comes back (APC_PrisonerController::Server_ConfirmRocketLaunch). Built in code, no asset.
 */
UCLASS()
class ROCKETYARD_API UWBP_RocketLaunchConfirm : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	void InitWithRocketSite(ARocketSiteBase* InSite) { Site = InSite; }

	/** Yes: the rocket takes off (after the short countdown) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void Confirm();

	/** No: close, nothing happens */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void Cancel();

	/** IRYWindow */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_Yes;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_No;

	UFUNCTION()
	void HandleYes();

	UFUNCTION()
	void HandleNo();

private:
	void BuildLayout();
	void Finish(bool bLaunch);

	TWeakObjectPtr<ARocketSiteBase> Site;
	bool bAnswered = false;
};
