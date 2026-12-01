#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "BlackMarketShipBase.generated.h"

class APC_PrisonerController;
class UDataTable;

UCLASS(Blueprintable)
class ROCKETYARD_API ABlackMarketShipBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ABlackMarketShipBase();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	bool bIsDocked = false;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|BlackMarket")
	TArray<FInventoryItemData> MarketCatalog;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> BlackMarketTable;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|BlackMarket")
	bool PurchaseFromBlackMarket(APC_PrisonerController* Buyer, FName ItemId, bool bUseSharedVault);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|BlackMarket")
	bool ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
};
