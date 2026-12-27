// Rocket Yard — G-143: what suspicion, contraband and the guards cost each other.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "AI_And_Events/GuardTurn.h"
#include "GuardRules.generated.h"

/** The one row ("Default") of DT_GuardRules. Handing goods in must always beat paying the guard */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Suspicion lost for each piece put into the drop-off box at the bridge */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BoxRelief = 40.f;

	/** ... and for a find handed over on the spot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float FindRelief = 30.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BribeRelief = 15.f;

	/** ... and when a pat-down finds nothing: it comes for free, so it is worth the least */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float CleanRelief = 10.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	int32 BribePrice = 45;

	/** On top for each hidden piece, when he is already searching: he knows what he would find */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	int32 BribePerPiece = 20;

	/** Below this suspicion there is nothing to pay for */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BribeFrom = 35.f;

	/** A guard this near to the X-ray (cm) searches by hand whoever walks through while it is off, one at a time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float HandSearchRange = 900.f;

	/** From this far (cm) a guard runs to the X-ray when it goes off */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float GateCallRange = 3500.f;

	/** How long he stays there after the power is back */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float GateStaySeconds = 6.f;

	/** Suspicion for carrying goods through the dead X-ray with no guard there */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float UnsearchedPass = 20.f;

	/** G-205: a guard this near to the live X-ray (cm) comes and searches whoever set it off; without one everything is taken at once */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float XRayCallRange = 1500.f;

	/** ... how near he stands for it (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	float XRayStand = 80.f;

	/** ... how long the moment is in which he has to press (from the sign to the beep), and how long the detector stays over a pocket (seconds): X with one piece, Y from three on */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	FVector2D XRayWindow = FVector2D(1.0, 0.62);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Gate")
	FVector2D XRayCross = FVector2D(1.3, 0.75);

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

	/** Suspicion for pulling it; on top with a guard near; on top when one sees him at it or still standing there while the power is off */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseSuspicion = 12.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseNearGuard = 15.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Fuse")
	float FuseSeen = 15.f;

	/** From this suspicion on the guards look at a prisoner by day */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float WatchFrom = 35.f;

	/** X at WatchFrom, Y at 100: how far away he is noticed (cm), how long a look lasts and how long the guard then minds his round (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	FVector2D WatchDistance = FVector2D(900.0, 2800.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	FVector2D LookSeconds = FVector2D(1.5, 9.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	FVector2D RestSeconds = FVector2D(14.0, 1.5);

	/** From this suspicion on a guard comes over and does not leave the prisoner's side ... */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float FollowFrom = 100.f;

	/** ... until it is down to this */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float FollowUntil = 70.f;

	/** From how far away he comes, and how near he stays (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float FollowRange = 9000.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float FollowDistance = 230.f;

	/** This long at his side he does not search him: time to hand the goods in or to pay (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float FollowGrace = 45.f;

	/** G-171: from here on a guard who comes by stops and watches; below it he only walks past */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float MidFrom = 35.f;

	/** ... and from here on he stays at the prisoner's side for the whole visit */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float HighFrom = 75.f;

	/** How long a visit lasts (seconds, picked between the two) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D VisitSeconds = FVector2D(15.0, 25.0);

	/** ... from HighFrom on. Keep it below FollowGrace, or he searches him meanwhile */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D ShadowSeconds = FVector2D(25.0, 40.0);

	/** How long he then stays away */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D BreakSeconds = FVector2D(30.0, 50.0);

	/** Between the break and the next visit he minds his own round this long: X when nobody is suspicious, Y at 100 */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	FVector2D DutySeconds = FVector2D(60.0, 5.0);

	/** How far he stays from the prisoners on a visit (cm): below MidFrom, and from there on */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float PassDistance = 1500.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Turns")
	float LookDistance = 1000.f;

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

	/** 0 at WatchFrom, 1 at 100 */
	float GetHeat(float Suspicion) const;

	/** G-171 */
	EGuardBand GetBand(float Suspicion) const;
	double GetVisitDistance(EGuardBand Band) const { return Band == EGuardBand::Low ? PassDistance : LookDistance; }
};
