#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RYAudioToolsLibrary.generated.h"

class USoundBase;
class USoundCue;
class USoundWave;
class USoundAttenuation;
class USoundConcurrency;

/**
 * Editor helpers for the sound import scripts (Tools/UE5/g07_import_sounds.py). Python cannot build a SoundCue graph,
 * so the script calls these. Not used by gameplay; compiled out of non-editor builds.
 */
UCLASS()
class ROCKETYARD_API URYAudioToolsLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
#if WITH_EDITOR
	/** Rebuilds Cue as Random (without replacement) -> Modulator -> output over Waves, with the given attenuation and
	 *  concurrency (either may be null). Returns false if there is nothing to build. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Audio Tools")
	static bool BuildVariationCue(USoundCue* Cue, const TArray<USoundWave*>& Waves, USoundAttenuation* Attenuation,
		USoundConcurrency* Concurrency, float PitchMin = 0.95f, float PitchMax = 1.05f, float VolumeMin = 0.9f, float VolumeMax = 1.0f);

	/** Makes Concurrency the only concurrency group of Sound (null clears it) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Audio Tools")
	static void SetSoundConcurrency(USoundBase* Sound, USoundConcurrency* Concurrency);

	/** Node layout of a cue, for the import check: "Modulator(Random(WavePlayer:SFX_A,WavePlayer:SFX_B))" */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Audio Tools")
	static FString DescribeCue(USoundCue* Cue);

	/** How loud Sound is Distance cm from where it plays (1 = full, 0 = silent); -1 if it has no 3D attenuation */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Audio Tools")
	static float EvaluateAttenuation(USoundBase* Sound, float Distance, USoundAttenuation* Override = nullptr);
#endif
};
