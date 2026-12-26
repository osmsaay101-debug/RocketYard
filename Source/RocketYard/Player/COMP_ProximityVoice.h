#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_ProximityVoice.generated.h"

class ACH_Prisoner;
class USoundAttenuation;

/** G-170: whether somebody speaks right now, from how loud his voice comes in. A level that does not move is a stream that has ended */
struct ROCKETYARD_API FRYVoiceSense
{
	/** Quiet: the loudest that is still silence (0..1). Hold: seconds a sound counts for, the breath between two words */
	bool Hear(float Level, double Now, float Quiet = 0.02f, double Hold = 0.4);

private:
	float Last = 0.f;
	double LookedAt = -1000.0;
	double HeardAt = -1000.0;
};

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

	/** G-52, every machine: while he carries the megaphone his voice is heard up to Range (cm) away, also in the middle of a word */
	void SetMegaphone(bool bOn, float Range);

	bool IsOpenMicEnabled() const { return bOpenMicEnabled; }
	void SetOpenMicEnabled(bool bEnableOpenMic);
	bool IsVoiceTransmitting() const { return bOpenMicEnabled || bVoicePTTActive; }

	/** G-170, for another player's prisoner on any machine: his voice comes in at this moment. Ask a few times a second */
	bool IsTalkingNow();

	void HandleVoicePTTStart();
	void HandleVoicePTTStop();

private:
	ACH_Prisoner* Prisoner() const;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> ProximityVoiceAttenuation;

	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> MegaphoneAttenuation;
	bool bMegaphone = false;

	bool bOpenMicEnabled = false;
	bool bVoicePTTActive = false;

	/** G-170: the voice as it is played here, and as loud as its packets say it is */
	FRYVoiceSense Played;
	FRYVoiceSense Sent;
};
