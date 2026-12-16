#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_ConnectionError.generated.h"

class UButton;
class UTextBlock;

UCLASS(Blueprintable)
class ROCKETYARD_API UWBP_ConnectionError : public UUserWidget
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void InitError(const FText& Reason, const FString& Detail = TEXT(""));

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void DismissError();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ErrorTitle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ErrorReason;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ErrorDetail;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_ErrorOk;

	UFUNCTION()
	void HandleOkClicked();

private:
	void BuildDefaultLayout();
	void ApplyCachedError();

	FText CachedReason;
	FString CachedDetail;
};
