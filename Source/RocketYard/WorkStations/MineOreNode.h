#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "MineOreNode.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class USoundBase;
class ACH_Prisoner;

/**
 * Rust-style 5-hit Ore Node (e.g., Iron Ore in Cave Room 2, or deeper Rare Ore).
 * - Takes 5 pickaxe hits (!bPickAxeInAxeMode), shrinking visibly with each strike.
 * - On the 5th hit, shatters and physically drops raw Ore (AItemPickupActor) onto the ground.
 * - Automatically respawns at the start of every new Day phase!
 * - G-15: a glowing vein spot sits on the ore (a replicated seed + spot index, so every machine draws it in the same
 *   place). The normal pickaxe swing is the input: the server's own swing trace gives the hit point, and a hit within
 *   VeinHitRadius of the spot is a strong hit (StrongHitDamage, hit-stop and a camera kick for the miner, sparks and
 *   bigger chips, a rising pitch); then the spot moves. Anywhere else is a normal hit with small chips.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AMineOreNode : public AActor
{
	GENERATED_BODY()

public:
	AMineOreNode();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Mining")
	void ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation);

	/** One-off hit effects on every machine. Kind: 0 normal, 1 strong (on the vein), 2 shattered */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayHitFX(FVector_NetQuantize HitLocation, FVector_NetQuantizeNormal Normal, uint8 Kind, uint8 Streak, ACH_Prisoner* Miner);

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

	// ---------------------------------------------------------------- G-15: the vein spot

	/** Server-rolled seed of this ore's vein spots (replicated: every machine places the spot the same way) */
	UPROPERTY(ReplicatedUsing = OnRep_Vein, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 VeinSeed = 0;

	/** Which spot of the seed is lit now; goes up by one after every strong hit (the spot moves) */
	UPROPERTY(ReplicatedUsing = OnRep_Vein, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 VeinSpotIndex = 0;

	/** A pick hit this close (cm, server measure) to the lit spot is a strong hit */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	float VeinHitRadius = 14.f;

	/** How many of the node's hits a strong hit takes off (a normal hit takes 1) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	int32 StrongHitDamage = 2;

	/** The vein's glow colour */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Mining")
	FLinearColor VeinColor = FLinearColor(1.f, 0.36f, 0.05f);

	/** Where the lit spot is (world), and the rock's outward normal there */
	/** Test hook (server): use this vein seed (spot index back to 0), so a seed seen in a failing run can be replayed */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Debug")
	void Debug_SetVeinSeed(int32 Seed);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Mining")
	FVector GetVeinSpotWorld() const;
	UFUNCTION(BlueprintPure, Category = "RocketYard|Mining")
	FVector GetVeinSpotNormal() const;

	/** Server (tests): strong and normal hits judged on this node since it was last full */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 ServerStrongHits = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 ServerNormalHits = 0;

	/** This machine (tests): strong-hit and normal-hit effects that played here */
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 LocalStrongFx = 0;
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Mining")
	int32 LocalNormalFx = 0;

	// ---------------------------------------------------------------- art slots (all optional)

	/** The glowing vein mark (null: three small glowing shards made from the engine cube) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> VeinSpotMesh;

	/** Strong hit burst (null: code sparks + ore chips + a flash) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> StrongHitNiagara;

	/** Normal hit burst (null: the small rock chips) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> NormalHitNiagara;

	/** Strong hit ring (null: the pick hit sound, higher, with a procedural crack) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> StrongHitSound;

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
	void OnRep_Vein();

	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	void RefreshVisuals();

private:
	/** Works out (once per seed + index) where the lit spot sits on the rock, in the ore's own unscaled space */
	void EnsureVeinSpot() const;
	void UpdateVeinVisual();
	void PlayHitFxNow(FVector Loc, FVector Normal, uint8 Kind, uint8 Streak, ACH_Prisoner* Miner);

	mutable FVector VeinLocal = FVector::ZeroVector;
	mutable FVector VeinLocalNormal = FVector::UpVector;
	mutable int64 VeinKey = -1;
	// G-15: the rock's own scale as placed (the hits shrink it from there, not from 1)
	FVector SavedOreScale = FVector::OneVector;
	bool bSavedOreScale = false;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> VeinMarks;
	UPROPERTY(Transient)
	TArray<TObjectPtr<UMaterialInstanceDynamic>> VeinMids;

	int32 StrongStreak = 0;
	float VeinFlash = 0.f;
};
