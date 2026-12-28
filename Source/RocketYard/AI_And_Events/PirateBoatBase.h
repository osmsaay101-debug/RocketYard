#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "PirateBoatBase.generated.h"

class UBoxComponent;
class UDataTable;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;
class UCOMP_BoatVoyage;
class UCOMP_Trader;
class UStaticMesh;
class USceneComponent;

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

	/** G-98: buys the prisoners' contraband; prices, haggling and patience */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UCOMP_Trader> Trader;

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

	static constexpr int32 NumBoatSpots = 3; // G-259: the drunkard comes no more

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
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
