// Rocket Yard — G-337: who looks after which part of the main island, and how a guard hunts. The numbers are in DT_GuardPosts and DT_GuardHunt.

#pragma once

#include "CoreMinimal.h"
#include "Core/RocketYardTypes.h"
#include "Engine/DataTable.h"
#include "GuardPosts.generated.h"

/** One row of DT_GuardPosts: the beat of one guard on the main island. Tools/UE5/plan_guard_ways_g171.py writes it */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardBeatRow : public FTableRowBase
{
	GENERATED_BODY()

	/** The work places (rows of DT_GuardWays with a Radius) he visits by day; nobody else does */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	TArray<FName> Areas;

	/** His round by day, through his work places */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	TArray<FVector> Day;

	/** In the evening he goes this way once, towards the bridge, and stays at its end */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	TArray<FVector> Evening;

	/** His round at night */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	TArray<FVector> Night;

	/** Where he has his break; only one of them is on a break at a time */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	FVector Break = FVector::ZeroVector;

	/** How long he looks round where people work, and how long his break is (seconds, from - to) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	FVector2D VisitSeconds = FVector2D(28.0, 42.0);

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Beat")
	FVector2D BreakSeconds = FVector2D(22.0, 34.0);

	const TArray<FVector>& RoundOf(EDayPhase Phase) const
	{
		return Phase == EDayPhase::Night ? Night : Phase == EDayPhase::EveningBridgeCheck ? Evening : Day;
	}
};

/** The one row ("Default") of DT_GuardHunt */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FGuardHuntRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Running after somebody (cm/s), and for how long at the most (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float ChaseSpeed = 430.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float ChaseSeconds = 30.f;
	/** He keeps a runner in sight up to this far (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float ChaseReach = 2400.f;
	/** Out of sight he still knows for so long where the runner is (seconds); then he goes to where he saw him last */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float KeepSeconds = 0.9f;
	/** ... looks round there for so long (seconds), this far around (cm), and gives up */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float SearchSeconds = 13.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float SearchReach = 1100.f;
	/** Before he runs he points and calls (seconds); so many others within this distance (cm) come along */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float ShoutSeconds = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float CallReach = 4500.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") int32 CallMost = 1;

	/** At night, 0 .. 1 of having made somebody out: from here on he stops and looks there, from there on he goes to have a look */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float NoticeAt = 0.15f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Hunt") float CheckAt = 0.45f;

	/** Whoever is not on the dorm's island when the night begins has so long (seconds) to get there; then a guard has him, whatever he does */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Curfew") float CurfewSeconds = 30.f;
	/** ... the guard comes at this speed (cm/s) and needs this long at the most (seconds) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Curfew") float SeizeSpeed = 780.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Curfew") float SeizeSeconds = 3.f;
	/** ... whoever came back in time may walk to his cell for this long: the yard's guard leaves him alone */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Curfew") float WalkHomeSeconds = 25.f;

	/** How fast his body turns, calm and while he hunts, and his head (degrees a second); how far the head turns to each side */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float TurnSpeed = 190.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float HuntTurnSpeed = 420.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float HeadSpeed = 230.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float HeadMost = 68.f;
	/** The nearest lamp within this distance (cm) of the player's eyes casts shadows; the others end at the wall in front of them */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Body") float LampShadowReach = 4000.f;

	static const FGuardHuntRow& Get();
};

namespace RYGuardPosts
{
	/** Null when there is no such beat */
	ROCKETYARD_API const FGuardBeatRow* Find(FName Beat);
	ROCKETYARD_API TArray<FName> All();

	/** Server: the guard on the island's road gets the beat he stands on, and the other beats get a guard of their own. Only on the real island (it has the bridge gate) */
	ROCKETYARD_API void Man(UWorld* World);
}
