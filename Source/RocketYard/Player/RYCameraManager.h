#pragma once

#include "CoreMinimal.h"
#include "Camera/PlayerCameraManager.h"
#include "RYCameraManager.generated.h"

/**
 * G-74: the engine sets the game's volume back to 100 percent at the end of every camera fade, even of one that does
 * not fade the sound (the mine's entrance fades on the way in and out). Here it goes back to what the player has set.
 * G-120: moves the view softly up to something the hands work at, and back to the player's own eyes.
 */
UCLASS()
class ROCKETYARD_API ARYCameraManager : public APlayerCameraManager
{
	GENERATED_BODY()

public:
	/** Sets the volume of World to the one saved in the player's settings; leaves it alone if none was ever saved */
	static void ApplySavedVolume(const UWorld* World);

	/** The view goes to this place for as long as this is called every frame, then back by itself. A place that jumps is
	 *  followed softly. The view target stays the pawn: camera shakes and what only the owner sees are as always */
	void HoldCloseUp(const FVector& Location, const FRotator& Rotation, float Fov);

	/** 0 the player's own view .. 1 close up */
	float GetCloseUpAlpha() const { return CloseUpAlpha; }
	FVector GetCloseUpLocation() const { return CloseUpLocation; }
	FRotator GetCloseUpRotation() const { return CloseUpRotation.Rotator(); }

protected:
	virtual void StopAudioFade() override;
	virtual void UpdateViewTargetInternal(FTViewTarget& OutVT, float DeltaTime) override;

private:
	uint64 CloseUpFrame = 0;
	float CloseUpAlpha = 0.f;
	FVector CloseUpLocation = FVector::ZeroVector, WantedLocation = FVector::ZeroVector;
	FQuat CloseUpRotation = FQuat::Identity, WantedRotation = FQuat::Identity;
	float CloseUpFov = 60.f, WantedFov = 60.f;
	/** G-361: 0 .. 1 while he walks on a log */
	float LogWiden = 0.f;
};
