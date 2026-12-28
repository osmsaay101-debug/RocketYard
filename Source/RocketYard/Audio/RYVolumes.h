#pragma once

#include "CoreMinimal.h"

/**
 * G-245: how loud the player wants what. Every sound belongs to one sound class (/Game/Audio/Classes, set by Tools/UE5/set_sound_classes_g245.py;
 * a sound without one is an effect, the voices get theirs from DefaultEngine.ini), and each class has its own slider.
 */
enum class ERYVolume : uint8 { Master, Ambience, Effects, Steps, Music, Voices, Mic, Num };

namespace RYVolumes
{
	/** What is written down, 0..Loudest */
	ROCKETYARD_API float Saved(ERYVolume What);
	/** Voices and the own microphone can be made louder than they are */
	ROCKETYARD_API float Loudest(ERYVolume What);
	/** At once, for whoever moves the slider; nothing is written down */
	ROCKETYARD_API void Hear(const UWorld* World, ERYVolume What, float Volume);
	ROCKETYARD_API void Save(ERYVolume What, float Volume);
	/** All of them as they are written down: at the start of every world */
	ROCKETYARD_API void HearSaved(const UWorld* World, bool bMaster = true);
}
