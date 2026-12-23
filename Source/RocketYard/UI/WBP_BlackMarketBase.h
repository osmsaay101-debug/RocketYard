#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "Core/RocketYardTypes.h"
#include "WBP_BlackMarketBase.generated.h"

class UButton;
class UTextBlock;
class UVerticalBox;
class UWBP_BlackMarketBase;

UCLASS()
class ROCKETYARD_API UBlackMarketBuyHandler : public UObject
{
	GENERATED_BODY()

public:
	FName ItemId = NAME_None;
	bool bUseSharedVault = false;
	TWeakObjectPtr<UWBP_BlackMarketBase> OwnerWidget;

	UFUNCTION()
	void HandleClick();
};

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_BlackMarketBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

public:
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	TWeakObjectPtr<AActor> MarketShipActor;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	void InitWithMarketShip(AActor* InMarketShipActor);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	void PurchaseItem(FName ItemId, bool bUseSharedVault);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	TArray<FBlackMarketItemRow> GetAvailableItems() const;

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|BlackMarket")
	void BP_OnCatalogLoaded(const TArray<FBlackMarketItemRow>& Items);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	void CloseMarketUI();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_MarketHeader;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_CatalogSummary;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_Balances;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UVerticalBox> Box_ItemButtons;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Close;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBlackMarketBuyHandler>> BuyHandlers;

	UFUNCTION()
	void HandleCloseClicked();

private:
	void BuildDefaultLayout();
	void RefreshMarketDisplay();
	void RefreshBalances();
	/** Sold out, or a thing for his own pocket that the looking player has already (G-83) */
	bool IsTaken(FName ItemId) const;
	/** The goods as they are shown: one line each, changes when one is sold */
	FString DescribeGoods() const;
	FString ShownGoods;
	float NextGoodsCheck = 0.f;
};
