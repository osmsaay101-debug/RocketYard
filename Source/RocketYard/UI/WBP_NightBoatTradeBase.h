#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYTextCache.h"
#include "WBP_NightBoatTradeBase.generated.h"

class UButton;
class UDataTable;
class UProgressBar;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_NightBoatTradeBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Trade")
	TObjectPtr<UDataTable> NightBoatsDataTable;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	TWeakObjectPtr<AActor> ActiveBoatActor;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	int32 BaseOfferAmount = 0;

	UPROPERTY(BlueprintReadWrite, Category = "RocketYard|Trade")
	float SelectedMarkupPercent = 0.f;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void InitWithBoat(AActor* PirateBoatActor, int32 InBaseOffer);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void SellStash(bool bSendToSharedVault);

	/** F5-03: sells one of the item picked in the window */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void SellSelectedItem(bool bSendToSharedVault);

	/** F5-03: the stash item the window has picked (NAME_None when nothing sellable) */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	FName SelectedItemId = NAME_None;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void DepositToSharedVault(int32 Amount);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void RefreshTradeDisplay();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void CloseTradeUI();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_BoatName;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PriceComparison;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_MarkupInfo;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PersonalCash;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SharedVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Patience;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Markup0;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Markup15;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Markup30;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_SellToPersonal;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_SellToVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_DepositHalfToVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_DepositAllToVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Close;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SelectedItem;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_PrevItem;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_NextItem;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_SellOneToPersonal;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_SellOneToVault;

	UFUNCTION()
	void HandlePrevItemClicked();

	UFUNCTION()
	void HandleNextItemClicked();

	UFUNCTION()
	void HandleSellOneToPersonalClicked();

	UFUNCTION()
	void HandleSellOneToVaultClicked();

	UFUNCTION()
	void HandleMarkup0Clicked();

	UFUNCTION()
	void HandleMarkup15Clicked();

	UFUNCTION()
	void HandleMarkup30Clicked();

	UFUNCTION()
	void HandleSellToPersonalClicked();

	UFUNCTION()
	void HandleSellToVaultClicked();

	UFUNCTION()
	void HandleDepositHalfClicked();

	UFUNCTION()
	void HandleDepositAllClicked();

	UFUNCTION()
	void HandleCloseClicked();

private:
	void BuildDefaultLayout();
	void SetMarkup(float NewMarkup);
	/** Sellable item ids in the owner's secret stash, in stash order */
	TArray<FName> GetSellableItemIds() const;

	/** F7-10: the price table is built once when the window opens, not every frame */
	void BuildPriceComparison();
	bool bPriceComparisonBuilt = false;
	/** F7-10: texts are only re-set when their value changes */
	FRYTextCache TradeTexts;
	void StepSelectedItem(int32 Dir);
};
