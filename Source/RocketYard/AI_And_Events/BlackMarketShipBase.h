#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "BlackMarketShipBase.generated.h"

class APC_PrisonerController;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API ABlackMarketShipBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ABlackMarketShipBase();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_IsDocked, BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	bool bIsDocked = false;

	/** Server: the smuggler hides while guards check the bridge in the evening */
	void SetDocked(bool bNewDocked);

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

protected:
	UFUNCTION()
	void OnRep_IsDocked();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> StallMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> SmugglerMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> StallLight;
};
