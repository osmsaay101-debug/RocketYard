// Rocket Yard - G-160: the noise in the rocket silo and the hush. The work at the rig is loud; when it was too loud a guard stops behind
// the hidden door and listens. No guard can come in here: what counts is whether anybody makes a noise while he listens.
// The rules are FRYHushLogic (server only, no world needed), the numbers DT_RocketCrew. ARocketSiteBase keeps them and tells every machine
// the state (FRocketHushState); ARocketHushShow is what one machine shows and plays of it.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GameFramework/Actor.h"
#include "RocketHush.generated.h"

class USpotLightComponent;

/** The one row ("Default") of DT_RocketCrew: two at the rig, the noise they make and the hush */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRocketCrewRow : public FTableRowBase
{
	GENERATED_BODY()

	/** While someone holds the lever: how much faster a bolt may turn, how much more heat the seam takes (times), how much wider the green
	 *  band is at either end (of the whole dial), and what is left of the noise (times) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float HelpSpeed = 1.45f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float HelpHeat = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float HelpBand = 0.035f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float HelpNoise = 0.4f;

	/** The load on the lever shifts after so many seconds; he has ShiftTime to pull it back, else it slips and the help is off */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float ShiftMin = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float ShiftMax = 7.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float ShiftTime = 1.8f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Lever") float SlipNoise = 10.f;

	/** One eighth of a turn of a bolt. A clank, a stroke of the pump, the torch and a mistake are RocketWork and RocketMiss of DT_Watch */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float TurnNoise = 0.4f;
	/** This much noise brings the guard to the door */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseFull = 100.f;
	/** Quiet for FadeAfter seconds: this much is forgotten every second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseFade = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float FadeAfter = 2.f;

	/** Seconds: his steps, how long he listens, how long he knocks when he heard something, and how long he stays away afterwards */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float StepsTime = 2.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float ListenTime = 6.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float KnockTime = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float RestTime = 40.f;
	/** The first moment of the listening does not count (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float Mercy = 0.35f;
	/** Suspicion for the one who was heard, for the others in the silo, and what everybody loses if nobody was heard */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float HeardLoudest = 15.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float HeardOthers = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float QuietRelief = 5.f;
	/** Faster on foot than this is heard, and a thing that flies or falls faster than that (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float RunSpeed = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float ThrowSpeed = 450.f;
	/** So far around the rocket's pad (cm) is "in the silo" */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hush") float SiloRadius = 1150.f;

	static const FRocketCrewRow& Get();
	/** The site keeps hold of it, so that it is loaded once */
	static const UDataTable* Table();
};

UENUM()
enum class ERYHush : uint8
{
	Calm,
	/** steps and keys behind the door: time to stop */
	Steps,
	/** he listens */
	Listen,
	/** he heard something and knocks; then he listens once more */
	Knock,
	/** he is gone for a while: work makes no noise that counts */
	Rest
};

/** What has just happened */
enum class ERYHushNews : uint8
{
	None,
	/** he comes / he listens (again) / somebody was heard / he goes and heard nobody this last time / called off */
	Steps, Listen, Heard, Quiet, CalledOff
};

/** The rules, on the server. Every phase but Calm ends by itself, and he listens at most twice: it cannot hang */
struct ROCKETYARD_API FRYHushLogic
{
	ERYHush Phase = ERYHush::Calm;
	double Since = 0.0;
	float Noise = 0.f;
	/** Somebody was heard in this hush */
	bool bHeard = false;

	/** Work was done Loud loud; it counts only while nobody listens or rests */
	void Make(double Now, float Loud);
	/** Once a tick. bAnyone: a player is in the silo. bAllowed: false while the rocket is leaving */
	ERYHushNews Step(double Now, float DeltaSeconds, bool bAnyone, bool bAllowed, const FRocketCrewRow& Set);
	/** A noise now would be heard */
	bool Listens(double Now, const FRocketCrewRow& Set) const { return Phase == ERYHush::Listen && Now - Since >= Set.Mercy; }
	/** Somebody was heard. The first time he knocks and listens again, the second time he goes */
	ERYHushNews Hear(double Now, const FRocketCrewRow& Set);
	static bool IsHush(ERYHush In) { return In == ERYHush::Steps || In == ERYHush::Listen || In == ERYHush::Knock; }
	bool IsHush() const { return IsHush(Phase); }

private:
	void Enter(ERYHush In, double Now) { Phase = In; Since = Now; }
	double LastNoise = -1000.0;
};

/** What every machine knows of it; Since is the server's clock, so a late joiner is in the middle of it too */
USTRUCT()
struct FRocketHushState
{
	GENERATED_BODY()

	UPROPERTY() ERYHush Phase = ERYHush::Calm;
	/** 0..100 */
	UPROPERTY() uint8 Noise = 0;
	UPROPERTY() bool bHeard = false;
	/** How many times somebody was heard while a task was open: each time half of it came loose (RYRocket::InSetback) */
	UPROPERTY() int32 Setbacks = 0;
	UPROPERTY() double Since = 0.0;
};

/** One machine's show of a hush: steps and keys behind the door, the light of his lamp through the tunnel, the knocking. The site spawns it
 *  when the hush begins and it goes by itself, so there is no light on the map and none while nothing happens. Not replicated */
UCLASS(NotPlaceable, NotBlueprintable)
class ROCKETYARD_API ARocketHushShow : public AActor
{
	GENERATED_BODY()

public:
	ARocketHushShow();
	virtual void Tick(float DeltaSeconds) override;

	/** Where the hidden door is and where the tunnel opens into the silo; At = the place his lamp looks at */
	void Setup(const FVector& InDoor, const FVector& InMouth, const FVector& InAt);
	/** The phase now and how long it has been going on (seconds) */
	void Show(ERYHush InPhase, double Age);

private:
	void PlayStep(float Alpha, float Volume);

	UPROPERTY(Transient) TObjectPtr<USpotLightComponent> Beam;
	FVector Door = FVector::ZeroVector;
	FVector Mouth = FVector::ZeroVector;
	FVector At = FVector::ZeroVector;
	ERYHush Phase = ERYHush::Calm;
	float Age = 0.f;
	float Bright = 0.f;
	/** The next step, jingle or knock of the phase */
	int32 Next = 0;
	int32 NextKey = 0;
	float Sweep = 0.f;
};
