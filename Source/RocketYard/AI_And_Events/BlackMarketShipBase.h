#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "BlackMarketShipBase.generated.h"

class APC_PrisonerController;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UCOMP_BoatVoyage;

UCLASS(Blueprintable)
class ROCKETYARD_API ABlackMarketShipBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ABlackMarketShipBase();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_IsDocked, BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	bool bIsDocked = false;

	/** Server: opens or closes the market at once (tests, and a map without the ship model) */
	void SetDocked(bool bNewDocked);

	/** G-02 (server): the black market is one of tonight's boats. Its ship sails in; the market opens once it has
	 *  moored and closes as it pulls away, before dawn. */
	void SetTonight(bool bTonight);

	/** G-02: sails the map's black-market ship (SM_Boat_BlackMarket) in and out */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** G-02: the ship leaves this many seconds (plus its sailing time) before the night ends */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|BlackMarket")
	float LeaveBeforeDawnSeconds = 8.f;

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
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

protected:
	UFUNCTION()
	void OnRep_IsDocked();

	/** Every machine: G-09: the stall stands in the ship, sails with it and is hidden with it (UCOMP_BoatVoyage); without
	 *  the ship model (test maps) the stall always stays */
	void UpdateStall();

	UFUNCTION()
	void HandleVoyageChanged(EBoatVoyageState NewState);

	/** G-02: the market wants to be here tonight (server) */
	bool bWantedTonight = false;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> StallMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> SmugglerMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> StallLight;

	/** G-09: the ship's gangplank, for a pier on its right and on its left (the outrigger is on one side only) */
	UPROPERTY()
	TObjectPtr<UStaticMesh> BoardingMesh;
	UPROPERTY()
	TObjectPtr<UStaticMesh> BoardingLeftMesh;
};
