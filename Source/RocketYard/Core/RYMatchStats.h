// Rocket Yard - G-173: what a prisoner did in this match, for the table at the end. The server counts with one line (RYStats::Add) at the
// place where it gives the reward or the punishment; APS_Prisoner holds the numbers and replicates them, FRYPrisonerRecord keeps them for a
// rejoin and in the save. The titles are made of the numbers alone, so every machine finds the same ones.
#pragma once

#include "CoreMinimal.h"
#include "RYMatchStats.generated.h"

class AActor;
class APS_Prisoner;

UENUM()
enum class ERYStat : uint8
{
	/** What came out of the water, off the field, from a felled tree, out of the rock: at the moment it is won, not when it is picked up again */
	Fish,
	Corn,
	Wood,
	Stone,
	/** Pieces sold to a boat: that is when they are off the island */
	Goods,
	Gems,
	/** Money for sales, the quota and finds. No gambling, no money taken from the vault or picked up from the floor */
	Earned,
	/** Won minus lost at the casino and at arm wrestling */
	Gambled,
	/** Locked up in the cell */
	Caught,
	/** Parts he fitted to the rocket */
	RocketParts,
	Num UMETA(Hidden)
};

USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYMatchStats
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Fish = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Corn = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Wood = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Stone = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Goods = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Gems = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Earned = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Gambled = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Caught = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 RocketParts = 0;
	/** G-291: what he brought to the quota box, in quota points */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") int32 Delivered = 0;
	/** He sat in the rocket when it left */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Stats") bool bEscaped = false;

	int32 Get(ERYStat What) const;
	/** Only Gambled goes below 0 */
	void Add(ERYStat What, int32 Count);
};

namespace RYStats
{
	/** Server: Who (his pawn, controller or player state; null is nobody) did Count more of it. Does nothing on a client */
	ROCKETYARD_API void Add(AActor* Who, ERYStat What, int32 Count = 1);
	/** Server: ItemId was sold to a boat */
	ROCKETYARD_API void AddSale(AActor* Seller, FName ItemId, int32 Pieces, int32 Money);

	ROCKETYARD_API bool IsGem(FName ItemId);
	ROCKETYARD_API APS_Prisoner* PlayerOf(AActor* Who);

	/** One title for each of them, in the same order: nobody has the same as somebody else but those who did nothing special */
	ROCKETYARD_API TArray<FText> Titles(TConstArrayView<FRYMatchStats> Players);
}
