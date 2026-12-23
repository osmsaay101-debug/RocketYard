// G-85: how the corn basket hangs on each prisoner's back (space of the bone, without its scale).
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
		{ TEXT("SK_Prisoner_V3_Clean"), FVector(0.0, 0.0, -34.0), FQuat::Identity, FVector::OneVector, FVector::ZeroVector },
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
