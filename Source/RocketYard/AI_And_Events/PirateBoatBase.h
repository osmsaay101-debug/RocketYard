#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "PirateBoatBase.generated.h"

class APC_PrisonerController;
class ACH_Prisoner;
class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UCOMP_BoatVoyage;
class UStaticMesh;
class USceneComponent;


class APlayerState;

/** F5-03: one line of a sale: which item from the secret stash and how many */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FBoatSaleLine
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Pirate")
	FName ItemId = NAME_None;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Pirate")
	int32 Quantity = 1;
};

/** F5-03: the captain's patience with one prisoner, for this night */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FBoatPatienceEntry
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Pirate")
	int32 PlayerId = INDEX_NONE;

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Pirate")
	float Patience = 100.f;
};

UCLASS(Blueprintable)
class ROCKETYARD_API APirateBoatBase : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	APirateBoatBase();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_Presence, BlueprintReadOnly, Category = "RocketYard|Pirate")
	bool bIsPresent = false;

	/** Kept for older Blueprints; F5-03 keeps patience per prisoner in PlayerPatience (see GetPatienceFor) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float CurrentPatience = 100.f;

	/** F5-03: patience per prisoner for tonight; a prisoner who is not listed still has MaxPatience */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Pirate")
	TArray<FBoatPatienceEntry> PlayerPatience;

	/** F5-03: the captain's patience with this prisoner tonight */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	float GetPatienceFor(const APlayerState* PlayerState) const;

	/** F5-03: the boat pays for this stash item (contraband) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	static bool CanSellItemToBoat(const FInventoryItemData& Item);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Pirate")
	float MaxPatience = 100.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> NightBoatsTable;

	/** Server: gives this trader its own boat and its place on the dorm pier (0..NumBoatSpots-1) */
	void AssignBoat(int32 NewBoatIndex);

	/** Server: the trader shows up only on the night its boat is the active one.
	 *  F5-01: the boat sails in first; trade opens (bIsPresent) once it has moored, and closes as it pulls away. */
	void SetPresentTonight(bool bPresent);

	/** F5-01: sails this trader's boat (the map's boat model) in and out */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_BoatVoyage> Voyage;

	/** F5-01: the boat leaves this many seconds (plus its sailing time) before the night ends */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Pirate")
	float LeaveBeforeDawnSeconds = 8.f;

	/** The DT_NightBoats BoatId of this trader (G-02: blueprint/test access) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	FName GetBoatId() const;

	/** G-02: this boat's name (DT_NightBoats BoatDisplayName); two boats can be at the pier on one night */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	FText GetBoatDisplayName() const;

	static constexpr int32 NumBoatSpots = 4;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 GetBuyPriceForItem(FName BoatId, const FInventoryItemData& Item) const;

	/** The DT_NightBoats price before the F6-02 reward cut */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 GetTablePriceForItem(FName BoatId, const FInventoryItemData& Item) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 CalculateTotalStashOffer(ACH_Prisoner* Prisoner) const;

	/** F5-03: sells only the chosen items. The server checks every line against the seller's secret stash; one bad line
	 *  refuses the whole sale and nothing is taken. The haggle uses the seller's own patience. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Pirate")
	bool SellItemsToBoat(APC_PrisonerController* Seller, const TArray<FBoatSaleLine>& Lines, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Pirate")
	bool SellStashToBoat(APC_PrisonerController* Seller, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Pirate")
	bool EvaluateHaggleOffer(APC_PrisonerController* Seller, int32 BaseOffer, float RequestedMarkupPercent, float& InOutPatience, int32& OutFinalPrice);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

protected:
	UPROPERTY(ReplicatedUsing = OnRep_BoatIndex)
	int32 BoatIndex = INDEX_NONE;

	UFUNCTION()
	void OnRep_BoatIndex();

	UFUNCTION()
	void OnRep_Presence();

	/** F5-01: the trader wants to be here tonight (server) */
	bool bWantedTonight = false;

	/** Every machine: G-09: the trader stands in the boat, sails with it and is hidden with it (UCOMP_BoatVoyage); what is
	 *  left here is who is seen and, without a boat model (test maps), the stall that always stays */
	void UpdateStall();

	UFUNCTION()
	void HandleVoyageChanged(EBoatVoyageState NewState);

	float& PatienceRef(const APlayerState* PlayerState);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TradeCrate;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> CaptainMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> SignalLight;

	/** F5-11: each trader's boat gets its own night look (colour and silhouette), built on every machine */
	void BuildNightLook();

	/** G-50: the ship has its own trader and counter inside (DT_ShipFits) */
	bool bFittedOut = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USceneComponent>> NightLookParts;

	/** G-09, per boat (null: the boat has its own): the trader's counter, the gangplank, and mast, flag and lanterns */
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> CounterMeshes;
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> BoardingMeshes;
	UPROPERTY()
	TArray<TObjectPtr<UStaticMesh>> NightKitMeshes;

public:
	/** F5-11 (tests): how many night-look parts this boat carries */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	int32 GetNightLookPartCount() const { return NightLookParts.Num(); }

	/** F5-11 (tests): the middle of the night-look parts in the world (they sail with the boat) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Pirate")
	FVector GetNightLookCenter() const;
};
