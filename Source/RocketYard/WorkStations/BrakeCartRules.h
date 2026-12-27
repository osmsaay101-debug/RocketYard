// Rocket Yard - G-174: what the hill, the hands and the brake make of the mine cart's speed, without world and people.
// ABrakeCart asks here in every frame of the server, RocketYard.BrakeCart tests it.
#pragma once

#include "CoreMinimal.h"

namespace BrakeCartRules
{
	/** Hands bring it to their pace so quickly, and hold it back to it (cm/s per second) */
	constexpr float PushGrip = 520.f;
	constexpr float HoldGrip = 320.f;
	/** The shoe that is set for good. The one the brakeman holds is in DT_DailyCave (CartBrake) */
	constexpr float SetGrip = 900.f;
	/** Whatever the table says, a shoe holds at least so many times what the hill pulls: a braked cart never creeps */
	constexpr float HillTimes = 3.f;
	/** A guest is as far behind the server's cart as his line is long, and the faster it goes the farther: whoever pushes already may
	 *  be so much farther away (cm), and this part of its speed more, before his hands let go */
	constexpr float PushReach = 38.f;
	constexpr float PushSlack = 30.f;
	constexpr float PushLate = 0.12f;

	/** G-230: how full the tub is (0..1). Up to LightLoad it goes as if it was empty, from HeavyLoad on it takes two */
	constexpr float LightLoad = 0.40f;
	constexpr float HeavyLoad = 0.75f;
	/** Part of the pace that is left to one just before HeavyLoad, to two and more from there on, and to the only player there is */
	constexpr float PaceBeforeHeavy = 0.55f;
	constexpr float PaceTogether = 0.60f;
	constexpr float PaceAlone = 0.30f;
	/** One of two stumbles on a sleeper: so long (s) he still counts */
	constexpr double TogetherFor = 0.3;

	/** Everything that acts on the cart in one step; speeds in cm/s, > 0 = downhill */
	struct FStep
	{
		/** The hill along the track (cm/s per second) */
		float Pull = 0.f;
		/** Lost by rolling (cm/s per second) */
		float Rolling = 14.f;
		/** The brake shoe (cm/s per second), 0 = it is off */
		float Brake = 0.f;
		/** Somebody leans on it. Hands = the pace he wants, 0 = as many push at one end as at the other */
		bool bHands = false;
		float Hands = 0.f;
		/** He also holds it back where the hill is faster than he is. Not while somebody stands at the brake: that one lets it run on purpose */
		bool bHoldBack = true;
	};

	inline float NextSpeed(float Speed, const FStep& S, float Dt)
	{
		Speed += S.Pull * Dt;
		if (S.Brake > 0.f)
		{
			return FMath::FInterpConstantTo(Speed, 0.f, Dt, S.Rolling + FMath::Max(S.Brake, FMath::Abs(S.Pull) * HillTimes));
		}
		if (S.bHands)
		{
			if (S.Hands > 0.f ? Speed < S.Hands : S.Hands < 0.f && Speed > S.Hands)
			{
				return FMath::FInterpConstantTo(Speed, S.Hands, Dt, PushGrip);
			}
			if (S.bHoldBack)
			{
				return FMath::FInterpConstantTo(Speed, S.Hands, Dt, S.Rolling + FMath::Max(HoldGrip, FMath::Abs(S.Pull) * HillTimes));
			}
		}
		return FMath::FInterpConstantTo(Speed, 0.f, Dt, S.Rolling);
	}

	/** A brake that is off catches by itself as soon as nobody has the cart: nobody rides it or leans on it, and nobody let it run on purpose */
	inline bool CatchesByItself(bool bRidden, bool bHands, bool bLetRun) { return !bRidden && !bHands && !bLetRun; }

	/** G-230: Fill = how full it is, People = how many push the same way, Players = how many play. 0 = it does not move from the spot */
	inline float LoadPace(float Fill, int32 People, int32 Players)
	{
		if (Fill >= HeavyLoad)
		{
			return People >= 2 ? PaceTogether : Players <= 1 ? PaceAlone : 0.f;
		}
		return FMath::Lerp(1.f, PaceBeforeHeavy, FMath::Clamp((Fill - LightLoad) / (HeavyLoad - LightLoad), 0.f, 1.f));
	}

	/** G-230: with a brakeman nobody holds it back, but one who strains against a cart that is too heavy for him is not run over by it */
	inline bool HoldsBack(bool bBrakeman, int32 StuckWay, float Pull) { return !bBrakeman || StuckWay * Pull < 0.f; }

	/** G-230: how hard he throws himself against it at this moment (0..1): in heaves, a short rest between them */
	constexpr float HeaveSeconds = 1.5f;
	inline float HeaveAt(float Time) { return FMath::Square(FMath::Max(0.f, FMath::Sin(FMath::Fmod(Time, HeaveSeconds) / HeaveSeconds * UE_TWO_PI))); }

	/** How far from the end of the cart (cm, from skin to iron) somebody may be who walks against it */
	inline float ReachOfHands(bool bPushesAlready, float Speed) { return bPushesAlready ? PushReach + PushSlack + FMath::Abs(Speed) * PushLate : PushReach; }

	/** So fast (cm/s) one has to be shoved to come to stand By cm farther aside: a small hop, then the soles brake */
	inline float ShoveFor(double By) { return FMath::Clamp(static_cast<float>(FMath::Abs(By)) * 4.1f, 180.f, 620.f); }
}
