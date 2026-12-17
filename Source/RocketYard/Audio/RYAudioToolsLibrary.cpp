#include "Audio/RYAudioToolsLibrary.h"

#if WITH_EDITOR
#include "Sound/SoundCue.h"
#include "Sound/SoundWave.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundConcurrency.h"
#include "Sound/SoundNodeRandom.h"
#include "Sound/SoundNodeModulator.h"
#include "Sound/SoundNodeWavePlayer.h"

bool URYAudioToolsLibrary::BuildVariationCue(USoundCue* Cue, const TArray<USoundWave*>& Waves, USoundAttenuation* Attenuation,
	USoundConcurrency* Concurrency, float PitchMin, float PitchMax, float VolumeMin, float VolumeMax)
{
	TArray<USoundWave*> Valid;
	for (USoundWave* Wave : Waves)
	{
		if (Wave)
		{
			Valid.Add(Wave);
		}
	}
	if (!Cue || Valid.Num() == 0)
	{
		return false;
	}

	Cue->Modify();
	Cue->ResetGraph();
	Cue->FirstNode = nullptr;
	if (!Cue->GetGraph())
	{
		Cue->CreateGraph();
	}

	USoundNodeModulator* Modulator = Cue->ConstructSoundNode<USoundNodeModulator>(USoundNodeModulator::StaticClass(), false);
	Modulator->PitchMin = PitchMin;
	Modulator->PitchMax = PitchMax;
	Modulator->VolumeMin = VolumeMin;
	Modulator->VolumeMax = VolumeMax;

	USoundNodeRandom* Random = Cue->ConstructSoundNode<USoundNodeRandom>(USoundNodeRandom::StaticClass(), false);
	Random->bRandomizeWithoutReplacement = true;

	for (int32 i = 0; i < Valid.Num(); ++i)
	{
		USoundNodeWavePlayer* Player = Cue->ConstructSoundNode<USoundNodeWavePlayer>(USoundNodeWavePlayer::StaticClass(), false);
		Player->SetSoundWave(Valid[i]);
		Player->PlaceNode(2, i, Valid.Num());
		// InsertChildNode also adds the graph pin and the weight
		Random->InsertChildNode(Random->ChildNodes.Num());
		Random->ChildNodes.Last() = Player;
	}
	Random->PlaceNode(1, 0, 1);

	Modulator->InsertChildNode(0);
	Modulator->ChildNodes[0] = Random;
	Modulator->PlaceNode(0, 0, 1);

	Cue->FirstNode = Modulator;
	Cue->LinkGraphNodesFromSoundNodes();

	Cue->AttenuationSettings = Attenuation;
	Cue->bOverrideAttenuation = false;
	SetSoundConcurrency(Cue, Concurrency);

	Cue->CacheAggregateValues();
	Cue->PostEditChange();
	Cue->MarkPackageDirty();
	return true;
}

void URYAudioToolsLibrary::SetSoundConcurrency(USoundBase* Sound, USoundConcurrency* Concurrency)
{
	if (!Sound)
	{
		return;
	}
	Sound->Modify();
	Sound->bOverrideConcurrency = false;
	Sound->ConcurrencySet.Reset();
	if (Concurrency)
	{
		Sound->ConcurrencySet.Add(Concurrency);
	}
	Sound->MarkPackageDirty();
}

static FString DescribeNode(const USoundNode* Node)
{
	if (!Node)
	{
		return TEXT("null");
	}
	if (const USoundNodeWavePlayer* Player = Cast<USoundNodeWavePlayer>(Node))
	{
		const USoundWave* Wave = Player->GetSoundWave();
		return FString::Printf(TEXT("WavePlayer:%s"), Wave ? *Wave->GetName() : TEXT("none"));
	}
	FString Name = Node->GetClass()->GetName();
	Name.RemoveFromStart(TEXT("SoundNode"));
	TArray<FString> Children;
	for (const USoundNode* Child : Node->ChildNodes)
	{
		Children.Add(DescribeNode(Child));
	}
	return FString::Printf(TEXT("%s(%s)"), *Name, *FString::Join(Children, TEXT(",")));
}

float URYAudioToolsLibrary::EvaluateAttenuation(USoundBase* Sound, float Distance, USoundAttenuation* Override)
{
	const FSoundAttenuationSettings* Settings = Override ? &Override->Attenuation : (Sound ? Sound->GetAttenuationSettingsToApply() : nullptr);
	if (!Settings || !Settings->bAttenuate || !Settings->bSpatialize)
	{
		return -1.f;
	}
	return Settings->Evaluate(FTransform::Identity, FVector(Distance, 0.f, 0.f));
}

FString URYAudioToolsLibrary::DescribeCue(USoundCue* Cue)
{
	return Cue ? DescribeNode(Cue->FirstNode) : FString(TEXT("no cue"));
}
#endif
