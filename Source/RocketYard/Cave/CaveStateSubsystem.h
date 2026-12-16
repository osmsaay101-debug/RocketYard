#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "CaveStateSubsystem.generated.h"

/** F4-05: what a cave minecart held when its streamed level was unloaded */
USTRUCT()
struct FCaveCartSavedState
{
	GENERATED_BODY()

	int32 StoredOreCount = 0;
	float TrackProgress = 0.f;
};

/**
 * F4-05: server-side memory of the cave interior that outlives the streamed cave level.
 * When nobody is in the cave its level is unloaded and its actors are destroyed; carts write their state here on the way
 * out and read it back when the level is loaded again, so ore in a cart is not lost by leaving the cave.
 */
UCLASS()
class ROCKETYARD_API UCaveStateSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	void SaveCart(FName Key, int32 StoredOreCount, float TrackProgress);
	bool RestoreCart(FName Key, int32& OutStoredOreCount, float& OutTrackProgress) const;

private:
	TMap<FName, FCaveCartSavedState> Carts;
};
