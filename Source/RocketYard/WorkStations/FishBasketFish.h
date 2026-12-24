// G-118: where the fish lie in the fish basket, from the first one that goes in to the last (cm, from the middle of the basket's underside).
// Written by Tools/Blender/build_fish_basket_g118.py (drop): each fish really fell onto the ones before it. At = the middle of the fish.
#pragma once

#include "CoreMinimal.h"

namespace FishBasket
{
	/** So long is a fish in there (cm), whatever the size of its model */
	constexpr float FishLong = 42.0f;
	struct FFish { FVector3f At; FQuat4f Rot; };
	inline const FFish Fish[] = {
		{ FVector3f(-7.02f, 1.49f, 5.35f), FQuat4f(0.51719f, 0.37816f, 0.49429f, 0.58752f) },
		{ FVector3f(-9.25f, -4.75f, 9.72f), FQuat4f(0.64585f, -0.56668f, -0.33932f, 0.38291f) },
		{ FVector3f(6.31f, -2.13f, 5.35f), FQuat4f(-0.49401f, -0.58776f, 0.46128f, 0.44465f) },
		{ FVector3f(2.29f, -6.36f, 8.88f), FQuat4f(0.46284f, -0.60526f, -0.59600f, 0.25344f) },
		{ FVector3f(-9.93f, -3.21f, 15.04f), FQuat4f(0.40427f, 0.31052f, 0.58797f, 0.62804f) },
		{ FVector3f(-11.72f, 4.45f, 20.62f), FQuat4f(-0.32530f, 0.15896f, -0.66059f, 0.65767f) },
		{ FVector3f(-0.99f, 5.12f, 12.61f), FQuat4f(0.35737f, 0.47328f, 0.59767f, 0.53953f) },
		{ FVector3f(10.92f, -5.21f, 12.83f), FQuat4f(-0.60179f, 0.75142f, -0.12196f, 0.24155f) },
		{ FVector3f(-0.24f, -6.53f, 17.64f), FQuat4f(0.52651f, 0.24174f, 0.50146f, 0.64257f) },
		{ FVector3f(6.41f, -8.96f, 22.23f), FQuat4f(-0.56701f, 0.54604f, -0.14229f, 0.60008f) },
		{ FVector3f(-9.30f, 7.04f, 27.31f), FQuat4f(0.47018f, 0.57370f, 0.39541f, 0.54172f) },
		{ FVector3f(13.24f, 6.39f, 23.71f), FQuat4f(-0.71256f, 0.70000f, -0.03704f, 0.02958f) },
		{ FVector3f(3.24f, -20.27f, 23.74f), FQuat4f(-0.66259f, -0.25078f, -0.10263f, 0.69825f) },
		{ FVector3f(0.32f, -11.99f, 28.59f), FQuat4f(0.31592f, -0.59342f, -0.69616f, 0.25181f) },
	};
}
