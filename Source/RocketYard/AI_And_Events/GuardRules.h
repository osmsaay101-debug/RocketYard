// Rocket Yard — G-143: what suspicion, contraband and the guards cost each other.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GuardRules.generated.h"

/** The one row ("Default") of DT_GuardRules. Handing goods in must always beat paying the guard */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardRulesRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Suspicion lost for each piece put into the drop-off box at the bridge */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BoxRelief = 30.f;

	/** ... and for a find handed over on the spot */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float FindRelief = 20.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BribeRelief = 15.f;

	/** ... and when a pat-down finds nothing: it comes for free, so it is worth the least */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float CleanRelief = 10.f;

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	int32 BribePrice = 75;

	/** On top for each hidden piece, when he is already searching: he knows what he would find */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	int32 BribePerPiece = 60;

	/** Below this suspicion there is nothing to pay for */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Suspicion")
	float BribeFrom = 20.f;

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

	/** From this suspicion on the guards look at a prisoner by day */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Watch")
	float WatchFrom = 15.f;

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

	static const FGuardRulesRow& Get();

	/** 0 at WatchFrom, 1 at 100 */
	float GetHeat(float Suspicion) const;
};
