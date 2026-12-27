// Rocket Yard - G-157: reading the rock. A medium or large stone of the daily mine has one vein at a time: a glowing crack on a side
// one can stand before. A blow on it counts several, then the vein opens somewhere else; a blow beside it counts one and tears a dark
// crack that runs towards the vein. In here: the shape of the stones, where a vein can be, what a blow counts, and the cracks as
// triangles. No engine objects, so the same on every machine and without a picture card; ADailyCave does the rest.
#pragma once

#include "CoreMinimal.h"

/** The drawn surface of one of the four stones as seen from its middle (RockVein.inl). Stone's own space, cm, without its scale */
class FRockShape
{
public:
	/** Null for small stones: they have no vein */
	static const FRockShape* Of(int32 Size, int32 Variant);

	/** How far the surface is in this direction */
	float Reach(const FVector& Way) const;
	/** The place on the surface in this direction */
	FVector Surface(const FVector& Way) const;
	FVector Normal(const FVector& Way) const;
	bool Holds(const FVector& P) const;
	/** Where a look along Way meets the drawn stone. The engine's own hit lies on the hull, which stands a little before it */
	FVector Meet(const FVector& From, const FVector& Way) const;
	/** Straight out of the middle through this place */
	FVector WayTo(const FVector& P) const { return (P - Middle).GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector); }

	/** The places a vein can open at, all round the stone */
	static constexpr int32 SlotTurns = 24;
	static constexpr int32 NumSlots = SlotTurns * 5;
	struct FSlot
	{
		FVector Spot = FVector::ZeroVector;
		FVector Normal = FVector::UpVector;
		/** The surface lies open there: no deep fold, no overhang, not the top */
		bool bGood = false;
		/** Hardly any fold: the vein looks best here */
		bool bFlat = false;
	};
	bool HasSlot(int32 Slot) const { return Slots.IsValidIndex(Slot); }
	const FSlot& GetSlot(int32 Slot) const { return Slots[Slot]; }

	FVector Middle = FVector::ZeroVector;

private:
	explicit FRockShape(int32 Index);
	TArray<float> Far;
	TArray<FSlot> Slots;
};

/** What the choice of a vein depends on */
struct FRockVeinAsk
{
	int32 Seed = 1;
	int32 Rock = 0;
	/** So many veins of this stone have been struck */
	int32 Stage = 0;
	/** The slot it was at; the new one is at least Move cm away when there is one */
	int32 Last = INDEX_NONE;
	float Move = 40.f;
	/** G-228: the nests of crystals in it (the stone's own space). The vein opens beside one, never nearer than NestClear cm */
	TArray<FVector> Nests;
	float NestClear = 0.f;
	/** Who struck last looks from here: mostly on his side */
	bool bEye = false;
	FVector Eye = FVector::ZeroVector;
};

/** A dark crack: from a blow towards the vein of that time, or (bSpent) a vein that has been struck. Directions from the stone's middle */
struct FRockMark
{
	FVector From = FVector::UpVector;
	FVector To = FVector::UpVector;
	int32 Seed = 0;
	bool bSpent = false;
};

/** Red: it glows. Green: pale broken edge. Neither: dark */
struct FRockCracks
{
	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	TArray<FColor> Colors;
};

struct FRockVein
{
	/** Over the foot of the stone (cm): a pick gets there from a standing man */
	static constexpr float Lowest = 28.f;
	static constexpr float Highest = 165.f;

	/** The slot the vein opens at, INDEX_NONE = nowhere. IsOpen: can one stand before this place and strike it (Out = level, away from the stone)? Stone: from its own space into the caller's */
	static int32 Choose(const FRockShape& Shape, const FTransform& Stone, const FRockVeinAsk& Ask, TFunctionRef<bool(const FVector& Spot, const FVector& Out)> IsOpen);

	/** So many blows this one counts */
	static int32 Points(bool bOnVein, bool bPair, int32 VeinBlows) { return (bOnVein ? FMath::Max(1, VeinBlows) : 1) + (bPair ? 1 : 0); }
	/** Enough of the work was done on veins: what is inside comes out whole */
	static bool IsClean(int32 FromVein, int32 All, float Share) { return All > 0 && FromVein >= Share * All - 0.001f; }

	// ---- G-228: a stone with crystals. The pick has to stay in the glowing cracks round them ----
	/** Slots the nests of crystals sit at: all round the stone, so that one of them looks at whoever comes */
	static TArray<int32> Nests(const FRockShape& Shape, const FTransform& Stone, int32 Size, int32 Seed, int32 Rock);
	enum class EPeel : uint8 { Crack, Rough, Crystal };
	/** What the pick has met. Along = the way it came, Vein = middle of the glowing crack (null = none), Nests = middles of the crystals; OutNest = the one it struck */
	static EPeel Peel(const FVector& Met, const FVector& Along, const FVector* Vein, float VeinReach, TConstArrayView<FVector> Nests, float NestReach, int32& OutNest);
	/** Cracks the crystal comes out with: one for every blow on the crystals, one more when too little of the work was done in the glowing cracks. 0 = perfect */
	static int32 PeelWear(int32 OnCrystal, int32 FromVein, int32 All, float CleanShare, int32 Most);

	/** Slot = the glowing vein (INDEX_NONE = none). VeinGrown and MarkGrown (of the last mark): 0..1 */
	static void Draw(const FRockShape& Shape, int32 Slot, int32 Seed, float VeinGrown, TConstArrayView<FRockMark> Marks, float MarkGrown, FRockCracks& Out);
};
