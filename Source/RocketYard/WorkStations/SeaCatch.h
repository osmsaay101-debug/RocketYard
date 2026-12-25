// Rocket Yard - G-163: everything that can hang on a fishing hook: which kinds there are, how often each one bites, how heavy it gets,
// and what a heavy fish may have swallowed. The numbers are in DT_SeaCatch and DT_FishGems; the server rolls everything.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Core/RocketYardTypes.h"
#include "SeaCatch.generated.h"

class UStaticMesh;

/** The names are the rows of DT_SeaCatch and DT_FishFight */
UENUM(BlueprintType)
enum class ESeaCatchType : uint8
{
	Mackerel     = 0,
	Snapper      = 1,
	YellowBoot   = 2,
	/** Never on the hook any more: gems are inside the fish. Old tables and saves know the number */
	GoldNecklace = 3,
	HorseMackerel,
	Mullet,
	SeaBass,
	Puffer,
	Tuna,
	Shark,
	// G-165: junk
	Soap,
	SeaMine,
	Undies,
	Sock,
	Dentures,
	DiverHelmet,
	SwimRing,
	Count UMETA(Hidden)
};

UENUM(BlueprintType)
enum class ESeaTier : uint8
{
	/** Is not rolled */
	Never,
	Common,
	/** The rod's level makes these more frequent (DT_ToolUpgrades, RareMore) */
	Rare,
	Junk
};

/** One kind of catch (DT_SeaCatch) */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FSeaCatchRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") FString DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") ESeaTier Tier = ESeaTier::Never;
	/** How often it is the one, against the others of its tier */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Catch") float Share = 0.f;

	/** The weight on the board beside the scale (kg), and how far a single fish is off it (0.25: two of three are within a quarter) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") float AverageKg = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") float Spread = 0.25f;
	/** So many gems at most in the heaviest one, and so many at least once it has any (only the shark has a least) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") int32 MostGems = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") int32 LeastGems = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") int32 BaseValue = 0;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") int32 QuotaValue = 1;
	/** Too long for the basket: it is carried in both hands */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Fish") bool bTooBigForBasket = false;

	/** As big as an average one; +X = the head */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Looks") TObjectPtr<UStaticMesh> Mesh;
	/** The same with its belly slit open */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Looks") TObjectPtr<UStaticMesh> OpenMesh;

	/** The open belly, in the mesh's own space (cm): the middle of the opening, half its length along X, half its width along Y, and how deep it is */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Belly") FVector BellyAt = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Belly") float BellyHalfLength = 8.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Belly") float BellyHalfWidth = 3.f;
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Belly") float BellyDepth = 3.f;
	/** Its middle line while it is still closed, from behind the gills to the vent: X along the fish, Y = its height (Z) */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Belly") TArray<FVector2D> CutLine;

	/** Junk: its row in DT_CaveOddities */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Junk") FName JunkRow;
};

/** What a fish can have swallowed (DT_FishGems); the row's name is the ItemId, its price and model are in DT_TradeGoods */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FFishGemRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Gem") float Share = 1.f;
};

struct ROCKETYARD_API FRYSeaCatch
{
	/** ItemId of every whole fish (the quota's own name), and of one that was opened: nobody takes that */
	static const FName FishId;
	static const FName SpoiledId;

	static FName RowName(ESeaCatchType Type);
	/** Never null for a type below Count: without the table it is an empty row */
	static const FSeaCatchRow& Get(ESeaCatchType Type);
	/** The row this fish item was made from, a spoiled one too; an old fish without a Variant goes by its name. Null: it is no fish */
	static const FSeaCatchRow* Of(const FInventoryItemData& Item);

	/** A fish that ends in somebody's hands or basket: not the shark */
	static bool IsFish(ESeaCatchType Type);
	static bool IsLiving(ESeaCatchType Type) { return IsFish(Type) || Type == ESeaCatchType::Shark; }
	static bool IsJunk(ESeaCatchType Type);

	/** Roll 0..1: one of this tier, each as often as its Share says */
	static ESeaCatchType Pick(ESeaTier Tier, float Roll);
	/** Server: how heavy this one is */
	static float RollKg(ESeaCatchType Type);
	/** How much longer than an average one it is drawn */
	static float SizeOf(ESeaCatchType Type, float Kg);
	static float SizeOf(const FInventoryItemData& Item);
	/** "3,4 kg" */
	static FString KgText(float Kg);
	/** G-166, one short line: "Uskumru · Ort. ~0,8 kg", and once it was on the scale "Uskumru · 0,68 kg (Ort. 0,8)". Before that its own weight stays
	 *  a secret. Empty: it is no whole fish. bOutHeavy: weighed, and heavier than an average one */
	static FString WeightLine(const FInventoryItemData& Item, bool& bOutHeavy);

	/** A fish as goods, the way every catch is counted. Kg = 0: an average one */
	static FInventoryItemData FishItem(ESeaCatchType Type, float Kg = 0.f);
	/** What is left of it after it was opened */
	static FInventoryItemData Spoiled(const FInventoryItemData& Fish);

	/** The chance that a fish so much heavier than the average (1 = as heavy) has swallowed something; an average or a lighter one never has */
	static float GemChance(float Ratio);
	/** Server: what is inside. The same fish always has the same (its GemSeed), however often somebody lays it down and takes it up again */
	static void RollGems(const FInventoryItemData& Fish, TArray<FInventoryItemData>& Out);
	/** Every ItemId a fish can have inside, always in the same order */
	static const TArray<FName>& GemIds();
};
