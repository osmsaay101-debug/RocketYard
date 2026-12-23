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
