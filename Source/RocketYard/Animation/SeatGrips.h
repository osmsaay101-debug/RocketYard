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
	/** G-167: radius of what the fingers close round (cm) */
	float Radius = 1.5f;
	/** The hands may lie this far along the bar from At (cm), as the clip has them */
	float Slide = 0.f;
	/** Own view: a hand without a grip rests here, beside the hip. The others see it on his knee, but he does not see his own legs:
	 *  over them it would hang in the air */
	FVector Free = FVector::ZeroVector;
	/** G-124: he hangs, leans or lies instead of sitting. For the own view, left and right, in the seat's axes: where the arms begin (from his eyes, not
	 *  from where they look: G-148) and which way the elbows bend */
	bool bBody = false;
	FVector Shoulder[2] = { FVector::ZeroVector, FVector::ZeroVector };
	FVector Pole[2] = { FVector::RightVector, FVector::RightVector };
	/** G-148: which way the forearms come to the bar. It stays the same during the whole movement: a fist does not roll on the steel */
	FVector Forearm[2] = { FVector::UpVector, FVector::UpVector };

	/** G-361: he keeps his balance: both arms are out, the empty hands are here */
	bool bArmsOut = false;
	FVector FreeAt[2] = { FVector::ZeroVector, FVector::ZeroVector };

	static bool Find(const ACH_Prisoner* Who, FRYSeatGrips& Out);
};
