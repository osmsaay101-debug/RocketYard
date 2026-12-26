// G-179: how the referee's things lie in his right hand and the cloth bands on the players' upper arms (relative to the bone)

#pragma once

#include "CoreMinimal.h"

namespace RYSportsProps
{
	const FTransform Whistle(FQuat::Identity, FVector::ZeroVector, FVector(0.01));
	const FTransform Card(FQuat::Identity, FVector::ZeroVector, FVector(0.01));
	/** On LeftArm and RightArm alike */
	const FTransform Band(FRotator(90.0, -90.0, 0.0), FVector(0.0, -0.125, 0.0), FVector(0.01));
}
