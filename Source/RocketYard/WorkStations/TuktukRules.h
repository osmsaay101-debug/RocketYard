// Rocket Yard - G-174: how well the tuktuk holds the road, and which plants give way to it, without world and people.
// ATuktuk asks here in every small step, on the server and on the machine of a guest who drives it. RocketYard.TuktukGrip tests it.
#pragma once

#include "CoreMinimal.h"

namespace TuktukRules
{
	/** What a bend pulls outwards (cm/s2), + = to its left. Speed in cm/s, the front wheel in degrees, + = to the right */
	inline float PullOf(float Speed, float Steer, float WheelBase)
	{
		return FMath::Square(Speed) * FMath::Tan(FMath::DegreesToRadians(Steer)) / WheelBase;
	}

	/** So fast (cm/s, + = to its right) it slides outwards while the bend pulls more than the tyres hold: Gain for every cm/s2 too much, never more than Most */
	inline float SlideOf(float Pull, float Grip, float Gain, float Most)
	{
		return -FMath::Sign(Pull) * FMath::Min(FMath::Max(0.f, FMath::Abs(Pull) - Grip) * Gain, Most);
	}

	/** Small plants give way to it, by the name and the size (cm) of their mesh. Not the green ground of an island, no tree, no rock, no goods */
	inline bool GivesWay(const FString& Mesh, const FVector& Size)
	{
		if (Size.Z > 320.0 || FMath::Max(Size.X, Size.Y) > 640.0)
		{
			return false;
		}
		for (const TCHAR* Word : { TEXT("Bush"), TEXT("Shrub"), TEXT("Fern"), TEXT("Flower"), TEXT("Grass"), TEXT("Vine"), TEXT("Reed"), TEXT("Nature_Weed"), TEXT("Farm_Weed") })
		{
			if (Mesh.Contains(Word))
			{
				return true;
			}
		}
		return false;
	}
}
