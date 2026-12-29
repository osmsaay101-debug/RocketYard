// Rocket Yard - G-268: the fallen stones that close the way from the mine's first hall to the hidden workshop.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CaveRubbleBlocker.generated.h"

class ACH_Prisoner;
class UInstancedStaticMeshComponent;
class UPrimitiveComponent;
class USoundBase;
class UStaticMesh;

/**
 * A heap of the pale, cracked stones that the pick breaks in the mine too, any pick. Every blow takes something off the stone it meets; a broken one is
 * gone for good and what lay on it drops. The server counts the blows; how the heap lies follows from the stones that are left, so every machine and
 * whoever joins later works out the same heap. Which stones are left is in the saved game; a new day brings none back.
 * Local space: the origin is on the floor at the front of the heap, +X into the tunnel. The game mode puts it there (Spot).
 */
UCLASS()
class ROCKETYARD_API ACaveRubbleBlocker : public AActor
{
	GENERATED_BODY()

public:
	ACaveRubbleBlocker();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void PostInitializeComponents() override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Where it lies in the mine */
	static const FVector Spot;
	static constexpr float SpotYaw = 90.f;

	/** Server: a blow of the pick has met this part of it. Who, how far, how often: the server's own trace after a swing it has allowed (UCOMP_PrisonerTools) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Cave")
	void HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitItem, const FVector& HitLocation);

	/** Server: the whole heap is back, or all of it is gone */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Cave")
	void SetCollapsed(bool bCollapsed);

	/** Is any stone left */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	bool IsBlocking() const { return GetStonesLeft() > 0; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	int32 GetStonesLeft() const;

	/** The middle of the biggest stone that is left (tests aim at it) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Cave")
	FVector GetNextStonePlace() const;

	/** For the saved game: the blows every stone still takes. Loading nothing leaves the heap whole; stones the save does not know are gone */
	const TArray<uint8>& GetBlowsLeft() const { return BlowsLeft; }
	void LoadBlowsLeft(const TArray<uint8>& Saved);

protected:
	/** One for each kind of stone (CaveRubble::Kinds in the .cpp) */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cave") TArray<TObjectPtr<UInstancedStaticMeshComponent>> StoneMeshes;
	/** What stays on the floor of a stone that was broken: flat shards, nobody trips over them */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Cave") TObjectPtr<UInstancedStaticMeshComponent> ShardMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Cave") TObjectPtr<USoundBase> PickSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Cave") TObjectPtr<USoundBase> BreakSound;

private:
	UPROPERTY(ReplicatedUsing = OnRep_BlowsLeft)
	TArray<uint8> BlowsLeft;

	UFUNCTION()
	void OnRep_BlowsLeft();

	/** Left: the blows this stone still takes, 0 = it has just been broken */
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Blow(FVector_NetQuantize Loc, uint8 Left);

	/** How high every stone lies now that some are gone */
	TArray<float> Settle() const;
	/** The state has changed: shows the stones that are left; those that lost their hold start to fall (or lie there already) */
	void ShowStones(bool bFall);
	FTransform StoneTransform(int32 Stone) const;
	/** Server: after any change of BlowsLeft */
	void Changed(bool bFall);

	/** Every machine: where the stones are drawn, and how fast they fall */
	TArray<float> ShownZ;
	TArray<float> WantedZ;
	TArray<float> FallSpeed;
	/** The stone behind each instance of StoneMeshes */
	TArray<TArray<int32>> StoneOfInstance;
	TArray<uint8> SeenLeft;
};
