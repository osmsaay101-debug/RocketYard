// Rocket Yard - F3-10: which footstep sound plays on which ground. Data in DA_Footsteps
// (/Game/Audio/Player/Footsteps, made by Tools/UE5/import_footsteps.py).
#pragma once

#include "CoreMinimal.h"
#include "Chaos/ChaosEngineInterface.h"
#include "Engine/DataAsset.h"
#include "RYFootstepSet.generated.h"

class USoundBase;
class USoundAttenuation;

USTRUCT(BlueprintType)
struct FRYFootstepSurface
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	FName Name;

	/** Physical surface types that mean this ground (when the hit has a physical material) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<TEnumAsByte<EPhysicalSurface>> PhysicalSurfaces;

	/** Lower-case words looked for in the hit's physical material, material, mesh and actor names */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<FString> Keywords;

	/** One is picked at random per step */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<TObjectPtr<USoundBase>> Sounds;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float Volume = 1.f;
};

UCLASS(BlueprintType)
class ROCKETYARD_API URYFootstepSet : public UDataAsset
{
	GENERATED_BODY()

public:
	/** Checked in order; the first match wins */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TArray<FRYFootstepSurface> Surfaces;

	/** Used when nothing matches */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	FName DefaultSurface = TEXT("Stone");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	TObjectPtr<USoundAttenuation> Attenuation;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float CrouchVolume = 0.3f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float WalkVolume = 0.6f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float RunVolume = 1.f;

	/** Ground speed (cm/s) at and above which a step counts as running */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Footsteps")
	float RunSpeed = 450.f;

	const FRYFootstepSurface* FindSurface(FName SurfaceName) const
	{
		return Surfaces.FindByPredicate([SurfaceName](const FRYFootstepSurface& S) { return S.Name == SurfaceName; });
	}
};
