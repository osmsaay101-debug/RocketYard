#include "Player/COMP_ProximityVoice.h"

#include "Player/CH_Prisoner.h"
#include "Components/AudioComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Misc/ConfigCacheIni.h"
#include "Net/VoiceConfig.h"
#include "Sound/SoundAttenuation.h"

UCOMP_ProximityVoice::UCOMP_ProximityVoice()
{
}

ACH_Prisoner* UCOMP_ProximityVoice::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_ProximityVoice::RestoreSavedOpenMic()
{
	bool SavedOpenMic = false;
	if (GConfig && GConfig->GetBool(TEXT("/Script/RocketYard.Settings"), TEXT("OpenMic"), SavedOpenMic, GGameUserSettingsIni))
	{
		bOpenMicEnabled = SavedOpenMic;
	}
	SetupProximityVoice();
	if (bOpenMicEnabled)
	{
		if (APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController()))
		{
			PC->StartTalking();
		}
	}
}

void UCOMP_ProximityVoice::SetupProximityVoice()
{
	if (!Prisoner()->ProximityVOIPTalker)
	{
		return;
	}

	if (!ProximityVoiceAttenuation)
	{
		ProximityVoiceAttenuation = NewObject<USoundAttenuation>(Prisoner(), TEXT("ProximityVoiceAttenuation"));
		if (ProximityVoiceAttenuation)
		{
			ProximityVoiceAttenuation->Attenuation.bAttenuate = true;
			ProximityVoiceAttenuation->Attenuation.bSpatialize = true;
			ProximityVoiceAttenuation->Attenuation.AttenuationShape = EAttenuationShape::Sphere;
			ProximityVoiceAttenuation->Attenuation.AttenuationShapeExtents = FVector(320.f, 0.f, 0.f);
			ProximityVoiceAttenuation->Attenuation.FalloffDistance = 1650.f;
			ProximityVoiceAttenuation->Attenuation.DistanceAlgorithm = EAttenuationDistanceModel::Logarithmic;
		}
	}

	Prisoner()->ProximityVOIPTalker->Settings.ComponentToAttachTo = Prisoner()->GetRootComponent();
	Prisoner()->ProximityVOIPTalker->Settings.AttenuationSettings = bMegaphone && MegaphoneAttenuation ? MegaphoneAttenuation : ProximityVoiceAttenuation;

	if (APlayerState* PS = Prisoner()->GetPlayerState())
	{
		Prisoner()->ProximityVOIPTalker->RegisterWithPlayerState(PS);
	}
}

void UCOMP_ProximityVoice::SetMegaphone(bool bOn, float Range)
{
	if (bOn && !MegaphoneAttenuation)
	{
		MegaphoneAttenuation = NewObject<USoundAttenuation>(this);
		FSoundAttenuationSettings& Loud = MegaphoneAttenuation->Attenuation;
		Loud.bAttenuate = true;
		Loud.bSpatialize = true;
		Loud.AttenuationShape = EAttenuationShape::Sphere;
		Loud.DistanceAlgorithm = EAttenuationDistanceModel::Linear;
	}
	if (bOn)
	{
		// Full volume over a quarter of the way: even at the far end it is still a voice, not a whisper
		MegaphoneAttenuation->Attenuation.AttenuationShapeExtents = FVector(FMath::Max(1000.f, Range * 0.25f), 0.f, 0.f);
		MegaphoneAttenuation->Attenuation.FalloffDistance = FMath::Max(2000.f, Range * 0.75f);
	}
	bMegaphone = bOn;
	SetupProximityVoice();

	// The talker reads its settings when somebody starts to speak; a voice that is already heard is changed here
	const USoundAttenuation* Now = bMegaphone ? MegaphoneAttenuation : ProximityVoiceAttenuation;
	const USceneComponent* Root = Prisoner()->GetRootComponent();
	if (!Now || !Root)
	{
		return;
	}
	TArray<USceneComponent*> Below;
	Root->GetChildrenComponents(true, Below);
	for (USceneComponent* Part : Below)
	{
		UAudioComponent* Audio = Cast<UAudioComponent>(Part);
		if (Audio && Audio->GetAttachParent() && Audio->GetAttachParent()->GetClass()->GetName().Contains(TEXT("Voip")))
		{
			Audio->AdjustAttenuation(Now->Attenuation);
		}
	}
}

void UCOMP_ProximityVoice::SetOpenMicEnabled(bool bEnableOpenMic)
{
	bOpenMicEnabled = bEnableOpenMic;
	if (GConfig)
	{
		GConfig->SetBool(TEXT("/Script/RocketYard.Settings"), TEXT("OpenMic"), bOpenMicEnabled, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	if (APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController()))
	{
		if (bOpenMicEnabled)
		{
			PC->StartTalking();
		}
		else if (!bVoicePTTActive)
		{
			PC->StopTalking();
		}
	}
}

void UCOMP_ProximityVoice::HandleVoicePTTStart()
{
	bVoicePTTActive = true;
	if (APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController()))
	{
		PC->StartTalking();
	}
}

void UCOMP_ProximityVoice::HandleVoicePTTStop()
{
	bVoicePTTActive = false;
	if (!bOpenMicEnabled)
	{
		if (APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController()))
		{
			PC->StopTalking();
		}
	}
}
