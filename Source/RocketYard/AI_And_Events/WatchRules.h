// Rocket Yard — G-155: what the guards hear and see of the work, and what honest work is worth.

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
	RocketWork,  // a ratchet, the pump, the torch
	RocketMiss,  // a stripped thread, a burnt seam, a burst hose
	GoodsBreak,  // something dear cracked on the ground
	Throw        // G-171: something thrown comes down; the guards near it look that way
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
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float RocketWork = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Noise") float RocketMiss = 30.f;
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

	/** Suspicion lost for one piece of honest work under a guard's eyes, and the most in a minute */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Honest") float HonestRelief = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Honest") float HonestPerMinute = 10.f;
	/** Seen by nobody this long (seconds) he is slowly forgotten: this much a second, down to QuietFloor. By day only */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Honest") float QuietAfter = 20.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Honest") float QuietRelief = 0.12f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Honest") float QuietFloor = 15.f;

	/** In the standing corn: crouched he is seen only from this near (cm), walking from HideWalk; faster than HideSpeed (cm/s) the corn gives him away */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideCrouch = 260.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideWalk = 700.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hide") float HideSpeed = 330.f;

	static const FWatchRulesRow& Get();

	float LoudnessOf(ERYNoise Kind) const;
};
