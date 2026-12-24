// G-118: where the fish lie in the fish basket, from the first one that goes in to the last (cm, from the middle of the basket's underside).
// Written by Tools/Blender/build_fish_basket_g118.py (drop): each fish really fell onto the ones before it. At = the middle of the fish.
#pragma once

#include "CoreMinimal.h"

namespace FishBasket
{
	/** So long is a fish in there (cm), whatever the size of its model */
	constexpr float FishLong = 44.0f;
	struct FFish { FVector3f At; FQuat4f Rot; };
	inline const FFish Fish[] = {
		{ FVector3f(-7.18f, 1.86f, 5.47f), FQuat4f(0.53174f, 0.35741f, 0.47067f, 0.60661f) },
		{ FVector3f(-13.14f, -2.44f, 9.32f), FQuat4f(0.66831f, -0.65333f, -0.17778f, 0.30808f) },
		{ FVector3f(6.61f, -0.92f, 5.47f), FQuat4f(-0.62070f, -0.45192f, 0.34100f, 0.54241f) },
		{ FVector3f(0.31f, -5.79f, 8.93f), FQuat4f(0.45239f, -0.62047f, -0.54189f, 0.34165f) },
		{ FVector3f(-3.83f, 5.17f, 12.24f), FQuat4f(0.44403f, 0.45857f, 0.54264f, 0.54598f) },
		{ FVector3f(-13.80f, 5.57f, 14.49f), FQuat4f(-0.36553f, 0.10860f, -0.67708f, 0.62942f) },
		{ FVector3f(11.20f, -5.09f, 10.35f), FQuat4f(-0.28725f, -0.45295f, 0.52209f, 0.66313f) },
		{ FVector3f(4.46f, -8.95f, 15.45f), FQuat4f(0.68815f, -0.27418f, -0.37704f, 0.55599f) },
		{ FVector3f(-3.48f, -7.06f, 20.36f), FQuat4f(-0.54325f, -0.65796f, 0.16994f, 0.49305f) },
		{ FVector3f(14.22f, -1.40f, 18.61f), FQuat4f(-0.64045f, 0.68182f, -0.28455f, 0.20972f) },
		{ FVector3f(5.51f, 6.35f, 20.24f), FQuat4f(-0.62275f, -0.52048f, 0.49473f, 0.31069f) },
		{ FVector3f(14.96f, 6.69f, 24.29f), FQuat4f(-0.66704f, 0.64591f, -0.34330f, 0.14142f) },
		{ FVector3f(-10.74f, -7.48f, 26.06f), FQuat4f(0.46606f, 0.60489f, 0.53915f, 0.35527f) },
		{ FVector3f(-3.35f, -8.39f, 29.08f), FQuat4f(-0.60999f, 0.45978f, -0.34483f, 0.54554f) },
	};
}
