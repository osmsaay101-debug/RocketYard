// Rocket Yard - G-362: the corn cart's rules without world and people: how full its cage is, when it bursts, how far it throws, and how it
// follows the one who pushes it. RocketYard.CornCart tests it.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "CornCartRules.generated.h"

/** The one row ("Default") of DT_CornCart */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYCornCartRules : public FTableRowBase
{
	GENERATED_BODY()

	/** Where it stands at first (its height is found), on ground without corn; and how far round it nothing grows (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Place") FVector Park = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Place") float ParkYaw = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Place") float ParkClear = 190.f;
	/** So far beyond the corn it still goes (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Place") float BeyondField = 95.f;

	/** Whoever pushes it walks no faster (cm/s); it turns after him so quickly (degrees per second) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push") float MostSpeed = 270.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push") float TurnRate = 130.f;
	/** Its middle is so far before him, and when it is stuck and he walks on, it slips out of his hands at this distance from there (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push") float Ahead = 150.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Push") float SlipsAt = 130.f;

	/** The field is stripped in squares (cm); this part of them has a cob besides the ripe ones that are seen */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float Square = 230.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float CobShare = 0.35f;
	/** Ripe cobs this near to its mouth go in (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float MouthReach = 135.f;
	/** In this part of the squares it swallows a stone, a mole */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float StoneShare = 0.035f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float MoleShare = 0.03f;
	/** Kicks that get a stone out; so long a mole rumbles about inside (s), and so many cobs come out behind it at least */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") int32 StoneKicks = 3;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") float MoleSeconds = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Strip") int32 MoleCobs = 2;

	/** The cage is full with so many cobs; above that it strains, and with this many it bursts at once */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") int32 Full = 14;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") int32 Most = 22;
	/** One cob too many bursts it after so long, every further one makes it so much quicker; it calms down in so long */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float StrainSeconds = 14.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float StrainMore = 0.3f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float CalmSeconds = 2.5f;
	/** After a burst it does nothing for so long (s); who pushed it flies so fast (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float BurstSeconds = 4.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float ShoveBack = 520.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Cage") float ShoveUp = 330.f;

	/** How fast a cob leaves the pipe, with one cob in the cage and with a full one (cm/s) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float SpeedEmpty = 650.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float SpeedFull = 1550.f;
	/** It leaves so much above the way he looks, and strays so much (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float Lift = 12.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float Stray = 1.6f;
	/** The pipe turns so far to either side of the cart (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float PipeSide = 150.f;
	/** Seconds from cob to cob; one click throws so many */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float ShotSeconds = 0.13f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") int32 ShotsPerClick = 3;
	/** A cob that flies by a basket this near lands in it: one that somebody holds, one that stands (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float CatchHeld = 95.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|Throw") float CatchStanding = 62.f;

	static const FRYCornCartRules& Get();
};

/** What is in the cage */
struct ROCKETYARD_API FRYCornCage
{
	int32 Cobs = 0;
	/** ... so many of them are golden */
	int32 Gold = 0;
	/** 0 .. 1: at 1 it bursts */
	float Strain = 0.f;

	/** false: nothing is left of it, everything flies */
	bool Step(const FRYCornCartRules& Rules, float Seconds);
	/** 0 .. 1 */
	float Fill(const FRYCornCartRules& Rules) const { return FMath::Clamp(static_cast<float>(Cobs) / FMath::Max(1, Rules.Full), 0.f, 1.f); }
	float ThrowSpeed(const FRYCornCartRules& Rules) const { return FMath::Lerp(Rules.SpeedEmpty, Rules.SpeedFull, Fill(Rules)); }
	/** One less; true: it was a golden one (they come first) */
	bool TakeOne();
};

namespace CornCartRules
{
	/** Where it looks after a step: along his way, or backwards when he pulls it. It stands still when he does */
	ROCKETYARD_API float Heading(float Yaw, const FVector& Walks, float TurnRate, float Seconds);
	/** One step of a cob through the air */
	inline void Fly(FVector& At, FVector& Speed, float Seconds)
	{
		At += Speed * Seconds + FVector(0.0, 0.0, -490.0 * Seconds * Seconds);
		Speed.Z -= 980.0 * Seconds;
	}
	/** What grows in this square today */
	struct FSquare { bool bCob = false, bStone = false, bMole = false; };
	ROCKETYARD_API FSquare InSquare(const FRYCornCartRules& Rules, int32 FieldSeed, int32 Day, int32 Index);
}
