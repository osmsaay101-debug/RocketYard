// Rocket Yard - G-05: a handful of rock chips that fly off where a pickaxe bites rock or ore. Cosmetic and local to each
// machine (spawned from the hit's multicast), no physics, no light: a few small cubes thrown up and out, falling and
// shrinking until they are gone a moment later.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RYRockChips.generated.h"

class UMaterialInterface;
class UStaticMeshComponent;

UCLASS(NotBlueprintable)
class ROCKETYARD_API ARYRockChips : public AActor
{
	GENERATED_BODY()

public:
	ARYRockChips();

	/** Throws Count chips (4..12) from WorldLoc, coloured with Mat (or the cube's own material). No-op on a dedicated server. */
	static void Spawn(UObject* WorldContext, const FVector& WorldLoc, UMaterialInterface* Mat, int32 Count = 6);

	virtual void Tick(float DeltaSeconds) override;

private:
	struct FChip
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		FVector Velocity = FVector::ZeroVector;
		FRotator Spin = FRotator::ZeroRotator;
		float StartScale = 0.05f;
	};
	TArray<FChip> Chips;
	float Age = 0.f;

	static constexpr float LifeSeconds = 0.6f;
	void Throw(UMaterialInterface* Mat, int32 Count);
};
