// Rocket Yard - G-173, G-312: soft quads of smoke and fire that face the eye, drawn as instances of SM_SmokePuff. Whoever draws them makes the
// list anew in every picture.
#pragma once

#include "CoreMinimal.h"

class UInstancedStaticMeshComponent;

/** One soft quad, facing the eye */
struct FRYPuff
{
	FVector At = FVector::ZeroVector;
	/** It is longer along this way (world) */
	FVector Along = FVector::ZeroVector;
	double Size = 0.0;
	double Long = 1.0;
	double Far = 0.0;
	float Roll = 0.f;
	float Opacity = 0.f;
	/** Picture 0..7 */
	float Look = 0.f;
	/** 0..1 */
	float Age = 0.f;
	FLinearColor Colour = FLinearColor::Black;
};

/** Kept between two pictures, so that nothing is allocated anew */
struct FRYPuffStore
{
	TArray<FTransform> Places;
	TArray<float> Data;
};

namespace RYSmokeQuads
{
	/** What M_RocketSmoke takes for each quad: opacity, picture, age, colour */
	constexpr int32 Numbers = 6;

	/** Sorts them (Far has to be set) and shows them; quads that are left over are too small to be seen */
	ROCKETYARD_API void Draw(UInstancedStaticMeshComponent* Quads, TArray<FRYPuff>& Puffs, const FVector& Eye, const FVector& EyeUp, FRYPuffStore& Store);
}
