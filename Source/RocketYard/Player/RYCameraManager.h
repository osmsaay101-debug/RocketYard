#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "RYCameraManager.generated.h"

/**
 * G-74: the engine sets the game's volume back to 100 percent at the end of every camera fade, even of one that does
 * not fade the sound (the mine's entrance fades on the way in and out). Here it goes back to what the player has set.
 */
UCLASS()
class ROCKETYARD_API ARYCameraManager : public APlayerCameraManager
{
	GENERATED_BODY()

public:
	/** Sets the volume of World to the one saved in the player's settings; leaves it alone if none was ever saved */
	static void ApplySavedVolume(const UWorld* World);

protected:
	virtual void StopAudioFade() override;
};
