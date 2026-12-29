// Rocket Yard — G-143: the guards, the X-ray and what they cost.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "AI_And_Events/GuardTurn.h"
#include "GuardRules.generated.h"

/** The one row ("Default") of DT_GuardRules */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	/** G-290: how likely (0..1) a guard who chases somebody falls over his own feet, asked every so many seconds (between the two), and at most once in
	 *  a chase. What the prisoners do to him (undies, soap, bombs) always works */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Chase")
	float TripChance = 0.01f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Chase")
	FVector2D TripEvery = FVector2D(8.0, 12.0);

	/** What ends a pat-down */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Bribe")
	int32 BribePrice = 45;

	/** On top for each hidden piece, when he is already searching: he knows what he would find */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Bribe")
	int32 BribePerPiece = 20;

	/** A guard this near to the X-ray (cm) searches by hand whoever walks through while it is off, one at a time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float HandSearchRange = 900.f;

	/** From this far (cm) a guard runs to the X-ray when it goes off */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float GateCallRange = 3500.f;

	/** How long he stays there after the power is back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float GateStaySeconds = 6.f;

	/** G-205: a guard this near to the live X-ray (cm) comes and searches whoever set it off; without one he keeps everything (G-224) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float XRayCallRange = 2600.f;

	/** ... how near he stands for it (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float XRayStand = 80.f;

	/** G-224: the guard of the X-ray stands there while somebody is this near to it (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float ArchRange = 1700.f;

	/** G-224: how long the detector searches one pocket (seconds), how fast it goes to and fro over it (pocket halves a second), and how much
	 *  faster it is over each further pocket */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pocket")
	float PocketSeconds = 5.5f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pocket")
	float PocketSpeed = 0.85f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pocket")
	float PocketFaster = 1.15f;

	/** ... so long (seconds, all in all in one pocket) the light may lie on the goods before he has them */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Pocket")
	float PocketAlarm = 0.8f;

	/** G-174: this long after such a pass a guard who gets there still stops him, as long as he is within HandSearchRange of the gate */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float GateMemory = 0.f;

	/** G-174: the fuse box. How long the first pull of a day keeps the X-ray off (seconds) ... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseSeconds = 6.5f;

	/** ... and each further one of that day only this part of the time before */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseFade = 1.f;

	/** Seconds until it can be pulled again, and how often a day (0 = no limit) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseRest = 90.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	int32 FusePulls = 2;

	/** How long a visit lasts (seconds, picked between the two) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D VisitSeconds = FVector2D(15.0, 25.0);

	/** How long he then stays away */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D BreakSeconds = FVector2D(30.0, 50.0);

	/** Between the break and the next visit he minds his own round this long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float DutySeconds = 50.f;

	/** How far he stays from the prisoners on a visit (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float PassDistance = 1500.f;

	/** The break is this far from everybody (cm), if there is such a place */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float BreakAway = 3500.f;

	/** On his break he hears a pocket being filled only this near (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float BreakHearing = 500.f;

	/** G-171: something thrown, a runner behind him or a chat keeps him busy this long the first time (seconds) ... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	FVector2D TrickSeconds = FVector2D(10.0, 15.0);

	/** ... each time after that only this part of it, down to TrickLeast; below that he does not fall for it any more */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	float TrickFade = 0.6f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	float TrickLeast = 4.f;

	/** He forgets one time of it in this many seconds */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	float TrickForget = 60.f;

	/** How far he hears something land (cm), and how near somebody has to stay to keep him talking */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	float TrickRange = 1500.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Tricks")
	float TalkRange = 320.f;

	/** The mine's guard shows himself early: how far his torch reaches (cm) and how far his boots are heard, and how loud */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Mine")
	float TorchReach = 2600.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Mine")
	float StepReach = 2600.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Mine")
	float StepVolume = 1.6f;

	static const FGuardRulesRow& Get();

	/** G-174: how long the X-ray stays off when the fuse was pulled this often before on the same day */
	float GetFuseSeconds(int32 PullsBefore) const;
};
