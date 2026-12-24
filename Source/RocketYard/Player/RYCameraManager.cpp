#include "Player/RYCameraManager.h"
#include "AudioDevice.h"
#include "Engine/World.h"
#include "Misc/ConfigCacheIni.h"

void ARYCameraManager::ApplySavedVolume(const UWorld* World)
{
	float Volume = 1.f;
	if (!World || !GConfig || !GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), Volume, GGameUserSettingsIni))
	{
		return;
	}
	if (FAudioDeviceHandle AudioDev = World->GetAudioDevice())
	{
		AudioDev->SetTransientPrimaryVolume(FMath::Clamp(Volume, 0.f, 1.f));
	}
}

void ARYCameraManager::StopAudioFade()
{
	// Not Super first: even a moment of full volume would be heard by somebody who plays with the sound off
	float Saved = 1.f;
	if (OnAudioFadeChangeEvent.IsBound() || !GConfig
		|| !GConfig->GetFloat(TEXT("/Script/RocketYard.Settings"), TEXT("MasterVolume"), Saved, GGameUserSettingsIni))
	{
		Super::StopAudioFade();
		return;
	}
	ApplySavedVolume(GetWorld());
}

void ARYCameraManager::HoldCloseUp(const FVector& Location, const FRotator& Rotation, float Fov)
{
	WantedLocation = Location;
	WantedRotation = Rotation.Quaternion();
	WantedFov = Fov;
	CloseUpFrame = GFrameCounter;
}

void ARYCameraManager::UpdateViewTargetInternal(FTViewTarget& OutVT, float DeltaTime)
{
	Super::UpdateViewTargetInternal(OutVT, DeltaTime);

	constexpr float SecondsThere = 0.5f, SecondsBack = 0.4f, FollowSpeed = 6.f;
	constexpr double Farthest = 1500.0; // carried off or teleported: no flight across the island
	const bool bHeld = CloseUpFrame != 0 && GFrameCounter <= CloseUpFrame + 1;
	if (FVector::DistSquared(OutVT.POV.Location, bHeld ? WantedLocation : CloseUpLocation) > FMath::Square(Farthest))
	{
		CloseUpAlpha = 0.f;
		return;
	}
	if (bHeld)
	{
		const bool bNew = CloseUpAlpha <= 0.f;
		CloseUpLocation = bNew ? WantedLocation : FMath::VInterpTo(CloseUpLocation, WantedLocation, DeltaTime, FollowSpeed);
		CloseUpRotation = bNew ? WantedRotation : FMath::QInterpTo(CloseUpRotation, WantedRotation, DeltaTime, FollowSpeed);
		CloseUpFov = bNew ? WantedFov : FMath::FInterpTo(CloseUpFov, WantedFov, DeltaTime, FollowSpeed);
	}
	CloseUpAlpha = FMath::Clamp(CloseUpAlpha + (bHeld ? DeltaTime / SecondsThere : -DeltaTime / SecondsBack), 0.f, 1.f);
	if (CloseUpAlpha <= 0.f)
	{
		return;
	}
	const float Blend = FMath::SmoothStep(0.f, 1.f, CloseUpAlpha);
	OutVT.POV.Location = FMath::Lerp(OutVT.POV.Location, CloseUpLocation, Blend);
	OutVT.POV.Rotation = FQuat::Slerp(OutVT.POV.Rotation.Quaternion(), CloseUpRotation, Blend).Rotator();
	OutVT.POV.FOV = FMath::Lerp(OutVT.POV.FOV, CloseUpFov, Blend);
}
