// G-102: what somebody who sits in the tuktuk keeps hold of: the steering wheel, the handle beside the front seat, the rail
// behind the front seats. The body everybody sees (UABP_Prisoner) and the hands of the own view (URYFirstPersonHands) both
// take it from here, so that they lie on the same spot. Only looks: worked out on every machine, nothing is replicated.
#pragma once

#include "CoreMinimal.h"

class ACH_Prisoner;

struct FRYSeatGrips
{
	/** Left and right hand; everything in the world. A round bar goes through the fist at At, Thumb runs along it to the thumb's side */
	bool bOn[2] = { false, false };
	FVector At[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector Thumb[2] = { FVector::UpVector, FVector::UpVector };
	/** The seat: where his soles stand, +X ahead */
	FTransform Seat = FTransform::Identity;
	/** The steering wheel: -1 all the way to the left .. 1 to the right */
	float Steer = 0.f;
	/** The hands may lie this far along the bar from At (cm), as the clip has them */
	float Slide = 0.f;
	/** A hand without a grip lies here, on the knee */
	FVector Knee = FVector::ZeroVector;

	static bool Find(const ACH_Prisoner* Who, FRYSeatGrips& Out);
};
