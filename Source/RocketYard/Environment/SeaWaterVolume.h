#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PhysicsVolume.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "SeaWaterVolume.generated.h"

class UBoxComponent;

/**
 * F4-06: a box of real sea water, placed in the map. The top of the box is the water surface.
 * The sea is made of several boxes so that the dry places under sea level (the volcano mine, the cave and the
 * secret passage) are simply not covered. Nothing collides with it; USeaWaterLibrary reads it, and (F4-07) it is
 * a water physics volume, so a character whose middle is inside it swims.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASeaWaterVolume : public APhysicsVolume
{
	GENERATED_BODY()

public:
	ASeaWaterVolume();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Water")
	TObjectPtr<UBoxComponent> WaterBox;

	/** F4-07: the character movement asks this for its component's middle */
	virtual bool IsOverlapInVolume(const USceneComponent& TestComponent) const override;

	/** The point is inside this box of water (at or below its surface) */
	bool ContainsPoint(const FVector& Location) const;

	/** The point is above or below this box's footprint; OutSurfaceZ is its water surface */
	bool CoversXY(const FVector& Location, float& OutSurfaceZ) const;
};

/** F4-06: every "is this water?" question in the game goes through here. */
UCLASS()
class ROCKETYARD_API USeaWaterLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** True when the point is in sea water (under the surface of a sea water box) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Water", meta = (WorldContext = "WorldContext"))
	static bool IsPointInWater(const UObject* WorldContext, FVector Location);

	/** True when there is sea water straight above or below the point; OutSurfaceZ is that water's surface */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Water", meta = (WorldContext = "WorldContext"))
	static bool GetWaterSurfaceAt(const UObject* WorldContext, FVector Location, float& OutSurfaceZ);

	/** The sea surface height (the highest sea water box top); 65 when the map has no sea water boxes */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Water", meta = (WorldContext = "WorldContext"))
	static float GetSeaLevelZ(const UObject* WorldContext);
};
