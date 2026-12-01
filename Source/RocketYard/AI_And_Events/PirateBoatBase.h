#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "PirateBoatBase.generated.h"

class APC_PrisonerController;
class ACH_Prisoner;
class UDataTable;

UCLASS(Blueprintable)
class ROCKETYARD_API APirateBoatBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	APirateBoatBase();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Pirate")
	bool bIsPresent = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float CurrentPatience = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float MaxPatience = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> NightBoatsTable;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 GetBuyPriceForItem(FName BoatId, const FInventoryItemData& Item) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 CalculateTotalStashOffer(ACH_Prisoner* Prisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Pirate")
	bool SellStashToBoat(APC_PrisonerController* Seller, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Pirate")
	bool EvaluateHaggleOffer(APC_PrisonerController* Seller, int32 BaseOffer, float RequestedMarkupPercent, float& InOutPatience, int32& OutFinalPrice);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
};
