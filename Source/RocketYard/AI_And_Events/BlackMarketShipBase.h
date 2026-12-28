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
class UCOMP_PrisonerStash;
class UCOMP_Trader;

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

	/** G-98: he buys contraband too, at the plain value */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_Trader> Trader;

	/** G-02: the ship leaves this many seconds (plus its sailing time) before the night ends */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|BlackMarket")
	float LeaveBeforeDawnSeconds = 8.f;

	/** G-53: the first stage (0..3) whose three rocket parts he has with him, settled when he moors; INDEX_NONE = the team has all */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	int32 OfferStage = INDEX_NONE;

	/** G-172: so many stages from there on; he brings more of them every night (DT_Economy) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|BlackMarket")
	int32 OfferStages = 1;

	/** Every machine: what he sells on this visit: his rocket parts (DT_RocketParts), then DT_BlackMarket */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	TArray<FBlackMarketItemRow> GetOffers() const;

	/** Every machine: the team has this rocket part already, or all the chairs it can use */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|BlackMarket")
	bool IsSoldOut(FName ItemId) const;

	/** G-83: every machine: this prisoner has bought this thing for himself already (bag, air tank, soil vacuum) */
	static bool IsAlreadyOwned(const UCOMP_PrisonerStash* Stash, FName ItemId);

	/** G-239: every machine: why he does not sell this to this prisoner now, money and what is sold out aside: a tool that is not at its best
	 *  level, the parts of the night, a full bag. Empty = he does */
	FText GetLockReason(const UCOMP_PrisonerStash* Stash, FName ItemId) const;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> BlackMarketTable;

	/** DT_BlackMarket: a chair for the rocket */
	static const FName RocketChairId;
	/** DT_BlackMarket: the soil vacuum for the mine (G-83) */
	static const FName SoilVacuumId;
	/** DT_BlackMarket: the chainsaw for the trees (G-84) */
	static const FName ChainSawId;
	/** DT_BlackMarket: the throw net (G-87) */
	static const FName FishingNetId;
	/** G-240. The smoke bomb and the alarm clock are things for the bag and the hands (ACaveOddity), the soles and the pass he has on him */
	static const FName SmokeBombId;
	static const FName AlarmClockId;
	static const FName FeltSolesId;
	static const FName PassId;
	/** G-240: what the new things are good for, on a line of its own; empty = everybody knows */
	static FString GetUseLine(FName ItemId);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|BlackMarket")
	bool PurchaseFromBlackMarket(APC_PrisonerController* Buyer, FName ItemId, bool bUseSharedVault);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|BlackMarket")
	bool ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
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
