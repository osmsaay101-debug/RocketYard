// G-78: where the cobs lie in the basket, from the first one that goes in to the last (cm, from the middle of the basket's underside).
// Written by Tools/Blender/build_corn_basket_g78.py (drop): each cob really fell onto the ones before it.
#pragma once

#include "CoreMinimal.h"

namespace CornBasket
{
	constexpr float CobScale = 1.06f;
	struct FCob { FVector3f At; FQuat4f Rot; };
	inline const FCob Cobs[] = {
		{ FVector3f(0.75f, -0.01f, 5.39f), FQuat4f(-0.43915f, -0.70609f, 0.47812f, 0.28282f) },
		{ FVector3f(-1.33f, -10.58f, 10.10f), FQuat4f(-0.56705f, -0.06865f, -0.25948f, 0.77872f) },
		{ FVector3f(3.94f, 8.50f, 8.43f), FQuat4f(0.18242f, 0.14286f, 0.92995f, 0.28551f) },
		{ FVector3f(-3.45f, 4.20f, 12.89f), FQuat4f(-0.95581f, -0.19084f, -0.22145f, 0.03116f) },
		{ FVector3f(1.27f, -3.23f, 13.11f), FQuat4f(0.04285f, -0.84906f, -0.52439f, 0.04762f) },
		{ FVector3f(13.02f, 4.13f, 17.26f), FQuat4f(-0.49978f, -0.16513f, 0.77540f, 0.34886f) },
		{ FVector3f(-0.76f, -6.77f, 20.26f), FQuat4f(0.27134f, -0.40601f, -0.80456f, 0.33794f) },
		{ FVector3f(-6.65f, 9.62f, 17.87f), FQuat4f(-0.93407f, -0.35059f, 0.00291f, 0.06775f) },
		{ FVector3f(-10.93f, -3.40f, 21.20f), FQuat4f(-0.03967f, 0.44883f, -0.54338f, 0.70832f) },
		{ FVector3f(-7.46f, -11.44f, 26.60f), FQuat4f(0.31374f, -0.00786f, -0.32507f, 0.89210f) },
		{ FVector3f(0.75f, -8.74f, 27.43f), FQuat4f(-0.68849f, 0.35963f, -0.09171f, 0.62308f) },
		{ FVector3f(7.35f, -12.59f, 32.60f), FQuat4f(-0.29256f, 0.88698f, -0.34093f, 0.10694f) },
		{ FVector3f(1.95f, 11.06f, 24.53f), FQuat4f(-0.06987f, -0.98496f, 0.13389f, 0.08398f) },
		{ FVector3f(2.59f, 5.66f, 30.55f), FQuat4f(-0.83619f, 0.25677f, -0.00878f, 0.48454f) },
		{ FVector3f(2.27f, -4.63f, 34.88f), FQuat4f(0.67149f, 0.30205f, -0.24974f, 0.62888f) },
		{ FVector3f(-8.49f, 3.45f, 36.72f), FQuat4f(-0.02930f, 0.83018f, 0.54643f, 0.10656f) },
		{ FVector3f(10.76f, -2.33f, 37.14f), FQuat4f(-0.26372f, 0.02731f, -0.85652f, 0.44280f) },
		{ FVector3f(6.97f, 15.40f, 32.23f), FQuat4f(-0.27509f, -0.27457f, 0.91860f, 0.07154f) },
		{ FVector3f(2.42f, 12.47f, 37.67f), FQuat4f(-0.30025f, -0.37342f, 0.86072f, 0.17199f) },
		{ FVector3f(5.01f, -1.96f, 45.68f), FQuat4f(0.08607f, 0.68389f, 0.71577f, 0.11205f) },
	};
}
