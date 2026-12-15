#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "PirateBoatBase.generated.h"

class APC_PrisonerController;
class ACH_Prisoner;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API APirateBoatBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	APirateBoatBase();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_Presence, BlueprintReadOnly, Category = "RocketYard|Pirate")
	bool bIsPresent = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float CurrentPatience = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float MaxPatience = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> NightBoatsTable;

	/** Server: gives this trader its own boat and its place on the dorm pier (0..NumBoatSpots-1) */
	void AssignBoat(int32 NewBoatIndex);

	/** Server: the trader shows up only on the night its boat is the active one */
	void SetPresentTonight(bool bPresent);

	FName GetBoatId() const;

	static constexpr int32 NumBoatSpots = 4;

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

protected:
	UPROPERTY(ReplicatedUsing = OnRep_BoatIndex)
	int32 BoatIndex = INDEX_NONE;

	UFUNCTION()
	void OnRep_BoatIndex();

	UFUNCTION()
	void OnRep_Presence();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TradeCrate;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> CaptainMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> SignalLight;
};
