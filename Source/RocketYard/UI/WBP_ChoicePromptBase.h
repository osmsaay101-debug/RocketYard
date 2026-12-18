#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/RocketYardTypes.h"
#include "WBP_ChoicePromptBase.generated.h"

class UButton;
class UImage;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_ChoicePromptBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|UI")
	FInventoryItemData PendingItem;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|UI")
	int32 PendingOfferId = 0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void InitWithOffer(int32 OfferId, const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void InitWithItem(const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ChooseHandOverToGuard();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ChooseStealToStash();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	double OpenedAt = 0.0;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ItemName;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ItemValue;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_ItemIcon;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_HandOverToGuard;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_StealToStash;

	UFUNCTION()
	void HandleHandOverClicked();

	UFUNCTION()
	void HandleStealClicked();

private:
	void BuildDefaultLayout();
	void ResolveChoice(bool bHandOverToGuard);
};
