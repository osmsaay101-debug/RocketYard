// Rocket Yard - G-181: the two slaps that knock a wriggling fish out, the first one with the right hand, the second one with the left.
// Only the movement, the same for the own view and for the body the others see; what a slap counts the server decides (ACaughtSeaActor).
#pragma once

#include "CoreMinimal.h"

/** One hand on its way, in the holder's directions: x ahead, y to the right, z up (cm) */
struct FRYSlapHand
{
	/** The middle of the palm, from the cheek it hits */
	FVector Offset = FVector::ZeroVector;
	FVector Palm = FVector::RightVector;
	FVector Fingers = FVector::UpVector;
	/** 0 = still where it holds the fish, 1 = all of it slaps */
	float Weight = 0.f;
};

struct FRYFishSlap
{
	/** Seconds from the click: the hand is furthest out, it hits, it has gone through, it is back on the fish (the next slap may begin) */
	static constexpr float DrawnBack = 0.11f;
	static constexpr float Contact = 0.18f;
	static constexpr float Through = 0.25f;
	static constexpr float Length = 0.46f;
	/** The second slap: so long after the click he has a fish that lies still */
	static constexpr float KnockedOut = 0.68f;

	/** Which hand the slap uses (FRYHandRig::Left, Right); Index: 0 the first one, 1 the second one */
	static int32 SideOf(int32 Index) { return Index == 0 ? 1 : 0; }
	static double Sign(int32 Side) { return Side == 1 ? 1.0 : -1.0; }

	static FRYSlapHand Hand(int32 Side, float Time)
	{
		FRYSlapHand Out;
		if (Time < 0.f || Time >= Length)
		{
			return Out;
		}
		const double S = Sign(Side);
		const FVector Back(-5.0, S * 23.0, 3.0), Past(-6.0, -S * 6.0, -1.0); // G-197: it stops with the head it hit
		const FVector BackPalm(0.45, -S * 0.89, 0.0), HitPalm(0.0, -S, 0.0), PastPalm(-0.55, -S * 0.83, 0.0);
		if (Time < Contact)
		{
			const double T = FMath::Clamp((Time - DrawnBack) / (Contact - DrawnBack), 0.f, 1.f);
			const double Fast = T * T;
			Out.Offset = Back * (1.0 - Fast);
			Out.Palm = FMath::Lerp(BackPalm, HitPalm, Fast);
		}
		else
		{
			const double T = FMath::Clamp((Time - Contact) / (Through - Contact), 0.f, 1.f);
			const double Slows = 1.0 - (1.0 - T) * (1.0 - T);
			Out.Offset = Past * Slows;
			Out.Palm = FMath::Lerp(HitPalm, PastPalm, Slows);
		}
		Out.Palm.Normalize();
		Out.Fingers = FVector(0.55, 0.0, 0.83);
		Out.Weight = Time < Through ? FMath::SmoothStep(0.f, DrawnBack, Time) : 1.f - FMath::SmoothStep(Through, Length, Time);
		return Out;
	}

	/** G-235: how a living fish in the hands beats its tail, -1..1: a few soft strokes, then it rests a little. Never faster than eight a second */
	static float Flap(float Clock)
	{
		const float Burst = 0.5f + 0.5f * FMath::Sin(1.7f * Clock);
		return (0.25f + 0.75f * Burst * Burst) * FMath::Sin(7.5f * Clock);
	}

	/** ... it holds still for a slap: 1 = beats freely, 0 = the slap has it */
	static float Free(float Time)
	{
		return Time < Contact ? 1.f - FMath::SmoothStep(0.f, DrawnBack, Time) : FMath::SmoothStep(0.3f, 0.8f, Time);
	}

	/** How far the fish's head is thrown aside, away from the hand (degrees). bLast: it stays there, limp */
	static float Thrown(float Time, bool bLast)
	{
		const float T = Time - Contact;
		if (T <= 0.f)
		{
			return 0.f;
		}
		// G-197: one short, clean shake about the place it is held at, over before the hand is back
		const float Hit = 1.f - FMath::Exp(-T / 0.02f);
		const float Swing = FMath::Exp(-9.f * T) * FMath::Cos(18.f * T);
		return Hit * (bLast ? 12.f + 14.f * Swing : 24.f * Swing);
	}
};
