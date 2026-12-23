// Rocket Yard - G-68: what flies off a tree under the axe: wood chips, bark, leaves and dust. Cosmetic, never replicated.
#pragma once

#include "CoreMinimal.h"
#include "Engine/HitResult.h"
#include "GameFramework/Actor.h"
#include "TreeDebris.generated.h"

class UInstancedStaticMeshComponent;

/** One throw of debris */
struct ROCKETYARD_API FRYTreeDebrisThrow
{
	/** Where the axe struck and which way the chips fly */
	FVector Loc = FVector::ZeroVector;
	FVector Dir = FVector::UpVector;
	float Speed = 330.f;
	/** The chips start spread over this box (half size); zero: from the point */
	FVector Spread = FVector::ZeroVector;
	int32 Chips = 0;
	int32 Bark = 0;
	int32 Dust = 0;
	float DustSize = 22.f;
	FLinearColor DustColor = FLinearColor(0.62f, 0.50f, 0.34f);
	/** Leaves come down from a box round LeafAt */
	int32 Leaves = 0;
	FVector LeafAt = FVector::ZeroVector;
	FVector LeafSpread = FVector(150.f, 150.f, 90.f);
};

UCLASS(NotBlueprintable, NotPlaceable, Transient)
class ROCKETYARD_API ARYTreeDebris : public AActor
{
	GENERATED_BODY()

public:
	ARYTreeDebris();
	virtual void Tick(float DeltaSeconds) override;

	/** Throws it on this machine; the oldest debris goes when there is too much lying about */
	static void Throw(const UObject* WorldContext, const FRYTreeDebrisThrow& What);

	/** Loads what a throw needs into the caller's list, so that the first one does not stall */
	static void LoadArt(TArray<TObjectPtr<UObject>>& Out);

	/** The ground prisoners walk on under (or a little over) At: water volumes, triggers, trees, logs and people do not count */
	static bool FindGround(const UWorld* World, const FVector& At, float Up, float Down, FHitResult& OutHit, const AActor* Ignore = nullptr);

private:
	enum EKind : uint8 { ChipA, ChipB, ChipC, BarkBit, LeafBit, DustPuff, NumKinds };

	struct FBit
	{
		uint8 Kind = 0;
		int32 Instance = INDEX_NONE;
		FVector Pos = FVector::ZeroVector;
		FVector Vel = FVector::ZeroVector;
		FQuat Rot = FQuat::Identity;
		FVector SpinAxis = FVector::UpVector;
		float Spin = 0.f;
		float Size = 1.f;
		float Age = 0.f;
		float Life = 1.f;
		float Phase = 0.f;
		uint8 Bounces = 0;
		bool bResting = false;
		bool bGone = false;
	};

	void Begin(const FRYTreeDebrisThrow& What);
	void AddBit(uint8 Kind, const FVector& Pos, const FVector& Vel, float Size, float Life);
	void LayDown(FBit& Bit);
	float GroundZ(const FVector& At) const;
	bool Step(FBit& Bit, float Dt);

	UPROPERTY(Transient)
	TArray<TObjectPtr<UInstancedStaticMeshComponent>> Meshes;
	TArray<FBit> Bits;
	FPlane Ground = FPlane(0.f, 0.f, 1.f, -1.e6f);
	bool bHasGround = false;
};
