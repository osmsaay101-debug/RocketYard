// G-179: how the referee's things lie in his right hand and the cloth bands on the players' upper arms (relative to the bone)

#pragma once

#include "CoreMinimal.h"

namespace RYSportsProps
{
	const FTransform Whistle(FRotator(-35.01, -156.51, 46.11), FVector(-0.0801, -0.1385, -0.0951), FVector(0.014)); // larger than life: the hand hides most of it
	const FTransform Card(FRotator(-75.29, 163.33, 112.34), FVector(-0.0814, -0.1232, -0.0934), FVector(0.01));
	/** On LeftArm and RightArm alike */
	const FTransform Band(FRotator(90.0, -90.0, 0.0), FVector(0.0, -0.125, 0.0), FVector(0.01));
}
