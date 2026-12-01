#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "WBP_NightBoatTradeBase.generated.h"

class UButton;
class UDataTable;
class UTextBlock;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_NightBoatTradeBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Trade")
	TObjectPtr<UDataTable> NightBoatsDataTable;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	TWeakObjectPtr<AActor> ActiveBoatActor;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	int32 BaseOfferAmount = 0;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void InitWithBoat(AActor* PirateBoatActor, int32 InBaseOffer);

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

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_BoatName;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PriceComparison;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PersonalCash;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SharedVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_DepositHalfToVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_DepositAllToVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_Close;

	UFUNCTION()
	void HandleDepositHalfClicked();

	UFUNCTION()
	void HandleDepositAllClicked();

	UFUNCTION()
	void HandleCloseClicked();

private:
	void BuildDefaultLayout();
};
