// G-102: how things are stowed on the bed of the tuktuk. Pure arithmetic on a grid of 2 cm: neither traces nor actors, so it is the same
// uphill, in a bend and in a test. A thing always comes down from above until its model - not its box - touches what is there.
#pragma once

#include "CoreMinimal.h"
#include "WorkStations/TuktukShape.h"

class ACaveOddity;

namespace TuktukStow
{
	constexpr double Cell = 2.0;
	/** Cells of the bed: from the tailgate to the front, from left to right */
	constexpr int32 Rows = static_cast<int32>((TuktukShape::BedFront - TuktukShape::BedBack) / Cell);
	constexpr int32 Files = static_cast<int32>(2.0 * TuktukShape::BedSide / Cell);
	/** The load may stand so high above the bed's floor (cm): four crates or four logs, about 60 above the boards */
	constexpr float Most = 108.f;

	/** A thing seen from below and from above, lying one way */
	struct FShape
	{
		int32 X = 0, Y = 0;
		/** From the underside of its body; NoModel = nothing over this cell */
		TArray<float> Low, High;
		/** What it can stand on: the cells near its lowest ones, without knots and fins */
		TArray<uint16> Sole;
		float SoleLow = 0.f, Tall = 0.f;
		/** Knots, fins and tips: so many cells may sink into what is below */
		int32 Tips = 0;
		/** The same on other pieces: rough stones settle into each other */
		int32 Settle = 0;
		float Lowest = 0.f;
		/** How far the sole reaches (cells) */
		int32 SoleX = 0, SoleY = 0;
		/** How far its middle may lie outside of what it touches (half cells, 8 directions): as much as on a flat floor and one cell */
		int32 Lean[8] = {};
		/** So many of it cover the floor this way round */
		int32 PerLayer = 0;
	};

	struct FThing
	{
		FName Kind;
		/** As its body lies, and turned by 90 degrees */
		const FShape* Way[2] = { nullptr, nullptr };
		double HalfHeight = 0.0;
		/** Goes into another of its kind */
		bool bNests = false;
	};

	/** Its lower corner on the grid, the height of its body's underside above the floor (cm) */
	struct FPut
	{
		int32 X = 0, Y = 0;
		bool bTurned = false;
		float Z = 0.f;
	};

	/** How well it lies: most of its sole is held; held with small hollows; with larger ones; only here and there. None = it would tip or seem to hang */
	enum class EHold : uint8 { Firm, Good, Fair, Balanced, None };

	FThing ThingOf(const ACaveOddity* Piece);
	/** Place of its body on the bed */
	FTransform ToBed(const FThing& Thing, const FPut& Put);
	/** false = it does not lie level on the grid there */
	bool FromBed(const FThing& Thing, const FTransform& OnBed, FPut& Out);

	class ROCKETYARD_API FLoad
	{
	public:
		FLoad();
		void Add(const FThing& Thing, const FPut& Put);
		/** Lets it down at its place; OutHeld = part of its sole with something right under it */
		EHold Drop(const FThing& Thing, FPut& Put, float* OutHeld = nullptr) const { return Land(Thing, Put, FirstTouch(Thing, Put), OutHeld); }
		/** The tidiest place that is left: as low and as far in front as there is one, or with Aim (cm on the bed) as near to it */
		bool FindPlace(const FThing& Thing, const FVector2D* Aim, FPut& Out) const;

	private:
		struct FLies
		{
			int32 X0, X1, Y0, Y1;
			float Z0, Z1;
			FName Kind;
			bool bTurned;
		};
		struct FTry
		{
			FPut Put;
			float Score;
		};
		/** Height at which its first knot or tip touches */
		float FirstTouch(const FThing& Thing, const FPut& Put) const;
		EHold Land(const FThing& Thing, FPut& Put, float First, float* OutHeld) const;
		/** Beside what it leans, on what it lies: 0 = best. false = no room */
		bool Fits(const FThing& Thing, const FPut& Put, bool bAimed, float& OutCost) const;

		/** Height of the load over every cell (cm above the floor) */
		TArray<float> Top;
		TArray<FLies> Lying;
	};
}
