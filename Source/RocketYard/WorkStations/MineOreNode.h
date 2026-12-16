#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "MineOreNode.generated.h"

class UStaticMeshComponent;
class USoundBase;
class ACH_Prisoner;

/**
 * Rust-style 5-hit Ore Node (e.g., Iron Ore in Cave Room 2, or deeper Rare Ore).
 * - Takes 5 pickaxe hits (!bPickAxeInAxeMode), shrinking visibly with each strike.
 * - On the 5th hit, shatters and physically drops raw Ore (AItemPickupActor) onto the ground.
 * - Automatically respawns at the start of every new Day phase!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AMineOreNode : public AActor
{
	GENERATED_BODY()

public:
	AMineOreNode();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Mining")
	void ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayHitFX(const FVector& HitLocation, bool bShattered);

	/** F3-10: world time (on this machine) the last hit sound played */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	float LastHitFXTime = -1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	FName OreItemId = FName(TEXT("IronOre"));

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	FText OreDisplayName = FText::FromString(TEXT("Demir Cevheri"));

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	bool bIsContrabandOre = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	int32 DropQuantity = 2;

	/** F5-06 (tests): how many ore the last shatter dropped (co-op adds one) */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 LastDropQuantity = 0;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	int32 OreBaseValue = 35;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	int32 MaxHits = 5;

	UPROPERTY(ReplicatedUsing = OnRep_NodeState, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 CurrentHits = 5;

	UPROPERTY(ReplicatedUsing = OnRep_NodeState, BlueprintReadOnly, Category = "RocketYard|Mining")
	bool bIsDepleted = false;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Mining")
	TObjectPtr<UStaticMeshComponent> OreMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mining|Audio")
	TObjectPtr<USoundBase> PickHitSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Mining|Audio")
	TObjectPtr<USoundBase> RockBreakSound;

	UFUNCTION()
	void OnRep_NodeState();

	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	void RefreshVisuals();
};
