// Rocket Yard — G-171: the main island as the guards know it. There is no navmesh: DT_GuardWays holds places in the map and which of them one
// can walk between in a straight line. Measured with Tools/UE5/probe_guard_ways_g171.py, worked out by Tools/UE5/plan_guard_ways_g171.py;
// both can be run again when the map has changed.

#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "GuardWays.generated.h"

/** One row of DT_GuardWays: a place to walk to, or (Radius above 0) a whole work place */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardPlaceRow : public FTableRowBase
{
	GENERATED_BODY()

	/** On the ground */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ways")
	FVector Location = FVector::ZeroVector;

	/** The rows with nothing between them and this one. It is enough when one of the two names the other */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ways")
	TArray<FName> Ways;

	/** A crossing or a post where a guard has his break */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ways")
	bool bBreak = false;

	/** Above 0: not a place but the middle of where people work, this far around (cm). The row's name is its name */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Ways")
	float Radius = 0.f;
};

namespace RYGuardWays
{
	/** Where people work out in the open */
	struct FArea
	{
		FName Name;
		FVector Middle;
		double Radius;
	};

	ROCKETYARD_API TConstArrayView<FVector> Places();
	/** The places one can walk to from this one */
	ROCKETYARD_API TConstArrayView<int32> WaysFrom(int32 Place);
	/** Where a break is spent (indices into Places) */
	ROCKETYARD_API TConstArrayView<int32> Breaks();
	ROCKETYARD_API TConstArrayView<FArea> Areas();

	/** Which area this is in, INDEX_NONE = none */
	ROCKETYARD_API int32 AreaAt(const FVector& Where);

	/** The places on the shortest way there, To itself not among them. Empty when nobody knows a way */
	ROCKETYARD_API void FindWay(const FVector& From, const FVector& To, TArray<FVector>& Out);
}
