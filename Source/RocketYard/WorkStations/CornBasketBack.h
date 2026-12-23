// G-85: how the corn basket hangs on each prisoner's back (space of the bone, without its scale). The first row is for every body not named here.
// The numbers were measured on the bodies in their standing pose: Tools/Blender/build_sickle_g85.py
#pragma once

#include "CoreMinimal.h"
#include "Engine/SkeletalMesh.h"

namespace CornBasket
{
	inline const FName BackBone(TEXT("Spine2"));

	struct FBackFit
	{
		const TCHAR* Body;
		FVector At;
		FQuat Turn;
		/** The shoulder straps, in the basket's space */
		FVector StrapSize;
		FVector StrapMove;
	};
	inline const FBackFit BackFits[] = {
		{ TEXT("SK_Prisoner_V3_Clean"), FVector(-39.304, -0.263, -4.997), FQuat(0.68618, -0.00184, 0.08625, 0.7223), FVector(0.619, 0.8412, 0.8866), FVector(8.622, 0.473, 2.332) },
		{ TEXT("SK_Prisoner_G50_1"), FVector(-43.52, -2.294, -5.449), FQuat(0.68618, -0.00184, 0.08625, 0.7223), FVector(0.9691, 1.0014, 0.9696), FVector(1.279, 0.057, 1.387) },
		{ TEXT("SK_Zargana"), FVector(-39.026, -0.731, -4.941), FQuat(0.68618, -0.00184, 0.08625, 0.7223), FVector(0.6344, 0.7701, 1.0417), FVector(7.534, 0.105, -0.706) },
	};

	inline const FBackFit& FitOf(const USkeletalMesh* Body)
	{
		for (const FBackFit& Fit : BackFits)
		{
			if (Body && Body->GetName() == Fit.Body)
			{
				return Fit;
			}
		}
		return BackFits[0];
	}
}
