#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_ProximityVoice.generated.h"

class ACH_Prisoner;
class USoundAttenuation;

/** F3-08: proximity voice - the prisoner's VOIP talker is heard around them; open mic or push-to-talk [V]. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_ProximityVoice : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_ProximityVoice();

	/** Points the talker at the player state and the body; safe to call again when either changes. */
	void SetupProximityVoice();
	/** Restores the saved open-mic setting and starts talking if it is on (BeginPlay). */
	void RestoreSavedOpenMic();

	bool IsOpenMicEnabled() const { return bOpenMicEnabled; }
	void SetOpenMicEnabled(bool bEnableOpenMic);
	bool IsVoiceTransmitting() const { return bOpenMicEnabled || bVoicePTTActive; }

	void HandleVoicePTTStart();
	void HandleVoicePTTStop();

private:
	ACH_Prisoner* Prisoner() const;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> ProximityVoiceAttenuation;

	bool bOpenMicEnabled = false;
	bool bVoicePTTActive = false;
};
