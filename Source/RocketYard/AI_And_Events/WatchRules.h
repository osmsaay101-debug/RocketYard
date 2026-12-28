// Rocket Yard — G-155: what the guards hear and see of the work.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "WatchRules.generated.h"

/** What made the noise. How loud each one is stands in DT_Watch */
UENUM(BlueprintType)
enum class ERYNoise : uint8
{
	MineHit,     // a blow on the vein of a stone
	MineMiss,    // a blow beside it
	LineSnap,    // the fishing line tore, the net was lost
	CornYank,    // a cob torn off in a hurry
	GoodsBreak,  // something dear cracked on the ground
	Throw        // G-171: something thrown comes down; the guards near it look that way
};

/** How a prisoner's own feet sound */
enum class ERYSteps : uint8
{
	None, // he crouches, or stands
	Walk,
	Run
};

/** The one row ("Default") of DT_Watch. Noise piles up at a place (0..NoiseSpill) and fades by itself; when it spills over, the
 *  nearest guard with nothing better to do comes to look */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FWatchRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float MineHit = 3.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float MineMiss = 9.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float LineSnap = 45.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float CornYank = 16.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float GoodsBreak = 30.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float Throw = 12.f;

	/** This much at one place brings a guard */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseSpill = 100.f;
	/** ... this much of it is forgotten every second */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseFade = 4.f;
	/** Noises this near to each other (cm) are one place */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoisePlace = 1400.f;
	/** From how far a guard comes (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseReach = 3200.f;
	/** After one came, the place is left alone this long (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float NoiseRest = 30.f;

	/** In the standing corn: crouched he is seen only from this near (cm), walking from HideWalk; faster than HideSpeed (cm/s) the corn gives him away */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideCrouch = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideWalk = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideSpeed = 330.f;

	/** G-233: upright he is heard walking from this near (cm) and running from that far; crouched never */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Steps") float WalkHeard = 480.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Steps") float RunHeard = 1200.f;
	/** ... slower than WalkFrom (cm/s) is no sound at all, faster than RunFrom is running */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Steps") float WalkFrom = 150.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Steps") float RunFrom = 420.f;

	/** G-240, the smoke bomb: how wide its cloud gets (cm) and for how long it hides */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float SmokeRadius = 430.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float SmokeSeconds = 18.f;
	/** ... the alarm clock: it rings so long after it was wound up, for so long, and can be wound again so long after that (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float ClockDelay = 12.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float ClockRings = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float ClockRest = 40.f;
	/** ... with felt under the shoes his steps are heard from this part of the distance */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float FeltHeard = 0.45f;
	/** ... a guard who has read the pass leaves him alone for so long (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Shop") float PassSeconds = 90.f;

	static const FWatchRulesRow& Get();

	ERYSteps StepsAt(bool bCrouched, float Speed) const
	{
		return bCrouched || Speed < WalkFrom ? ERYSteps::None : Speed > RunFrom ? ERYSteps::Run : ERYSteps::Walk;
	}
	float HeardFrom(ERYSteps Steps) const { return Steps == ERYSteps::Run ? RunHeard : Steps == ERYSteps::Walk ? WalkHeard : 0.f; }

	float LoudnessOf(ERYNoise Kind) const;
};
