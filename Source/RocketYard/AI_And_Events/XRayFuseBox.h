#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "XRayFuseBox.generated.h"

/** G-344: the fuse box is out of the game: the X-ray always has power. The map still holds the actor; this is only there so that the map loads
 *  without an error, and can go once K1_XRayFuseBox is deleted in it. */
UCLASS(NotPlaceable)
class ROCKETYARD_API AXRayFuseBox : public AActor
{
	GENERATED_BODY()

public:
	AXRayFuseBox();

protected:
	virtual void BeginPlay() override;
};
