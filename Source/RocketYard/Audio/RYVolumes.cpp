#include "Audio/RYVolumes.h"
#include "AudioDevice.h"
#include "Engine/World.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/ConfigCacheIni.h"
#include "Sound/SoundClass.h"
#include "Sound/SoundMix.h"

namespace
{
	const TCHAR* const VolumeSection = TEXT("/Script/RocketYard.Settings");
	/** Not quite nothing: a loop that is not heard at all is ended by the engine and would not come back */
	constexpr float Silent = 0.001f;

	struct FVolumeRow
	{
		const TCHAR* Key;
		const TCHAR* Class; // null: not a sound class
		float Loudest;
	};
	const FVolumeRow VolumeRows[] = {
		{ TEXT("MasterVolume"), nullptr, 1.f },
		{ TEXT("AmbienceVolume"), TEXT("/Game/Audio/Classes/SC_Ambience.SC_Ambience"), 1.f },
		{ TEXT("EffectsVolume"), TEXT("/Game/Audio/Classes/SC_Effects.SC_Effects"), 1.f },
		{ TEXT("FootstepVolume"), TEXT("/Game/Audio/Classes/SC_Steps.SC_Steps"), 1.f },
		{ TEXT("MusicVolume"), TEXT("/Game/Audio/Classes/SC_Music.SC_Music"), 1.f },
		{ TEXT("VoiceVolume"), TEXT("/Game/Audio/Classes/SC_Voices.SC_Voices"), 2.f },
		{ TEXT("MicVolume"), nullptr, 2.f },
	};
	static_assert(UE_ARRAY_COUNT(VolumeRows) == static_cast<int32>(ERYVolume::Num), "one row for each volume");

	const FVolumeRow& RowOf(ERYVolume What) { return VolumeRows[static_cast<int32>(What)]; }

	USoundMix* PlayersMix()
	{
		static TWeakObjectPtr<USoundMix> Mix;
		if (!Mix.IsValid())
		{
			Mix = NewObject<USoundMix>(GetTransientPackage(), TEXT("RYPlayersMix"));
			Mix->AddToRoot();
			Mix->Duration = -1.f; // until it is taken away
			Mix->FadeInTime = 0.f;
			Mix->FadeOutTime = 0.f;
			Mix->InitialDelay = 0.f;
		}
		return Mix.Get();
	}
}

float RYVolumes::Loudest(ERYVolume What)
{
	return RowOf(What).Loudest;
}

float RYVolumes::Saved(ERYVolume What)
{
	float Volume = 1.f;
	if (GConfig)
	{
		GConfig->GetFloat(VolumeSection, RowOf(What).Key, Volume, GGameUserSettingsIni);
	}
	return FMath::Clamp(Volume, 0.f, Loudest(What));
}

void RYVolumes::Save(ERYVolume What, float Volume)
{
	if (GConfig)
	{
		GConfig->SetFloat(VolumeSection, RowOf(What).Key, FMath::Clamp(Volume, 0.f, Loudest(What)), GGameUserSettingsIni);
	}
}

void RYVolumes::Hear(const UWorld* World, ERYVolume What, float Volume)
{
	Volume = FMath::Clamp(Volume, 0.f, Loudest(What));
	if (What == ERYVolume::Mic)
	{
		if (IConsoleVariable* Gain = IConsoleManager::Get().FindConsoleVariable(TEXT("voice.MicInputGain")))
		{
			Gain->Set(Volume, ECVF_SetByGameSetting);
		}
		return;
	}
	FAudioDeviceHandle Device = World ? World->GetAudioDevice() : FAudioDeviceHandle();
	if (!Device)
	{
		return;
	}
	if (What == ERYVolume::Master)
	{
		Device->SetTransientPrimaryVolume(Volume);
	}
	else if (USoundClass* Class = LoadObject<USoundClass>(nullptr, RowOf(What).Class))
	{
		UGameplayStatics::SetSoundMixClassOverride(World, PlayersMix(), Class, FMath::Max(Volume, Silent), 1.f, 0.f, true);
	}
}

void RYVolumes::HearSaved(const UWorld* World, bool bMaster)
{
	for (int32 i = bMaster ? 0 : 1; i < static_cast<int32>(ERYVolume::Num); ++i)
	{
		Hear(World, static_cast<ERYVolume>(i), Saved(static_cast<ERYVolume>(i)));
	}
	if (World && World->GetAudioDevice())
	{
		// taken away first: every world asks for it, and it must not pile up
		UGameplayStatics::PopSoundMixModifier(World, PlayersMix());
		UGameplayStatics::PushSoundMixModifier(World, PlayersMix());
	}
}
