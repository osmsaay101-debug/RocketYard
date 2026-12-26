// Rocket Yard — G-171: guards come, look around and leave again, so that there is always a moment without them. The rules alone, without
// an actor, so that a test can run them. All the numbers are in DT_GuardRules.

#pragma once

#include "CoreMinimal.h"

struct FGuardRulesRow;

/** What a prisoner's suspicion makes of a visit */
enum class EGuardBand : uint8
{
	Low,   // below MidFrom: he only walks past, far away
	Mid,   // he stops some way off and watches for a while
	High,  // from HighFrom: he stays at his side as long as the visit lasts
	Full   // from FollowFrom: he does not leave him at all (G-143)
};

/** One guard's visit to a work place and the break after it */
struct ROCKETYARD_API FGuardTurn
{
	enum class EStep : uint8
	{
		Duty,    // his own round
		Going,   // on the way to a work place
		Looking, // there. The clock runs whatever he does
		Leaving, // on the way to somewhere far off
		Resting  // there, his back to the work
	};

	EStep Step = EStep::Duty;
	/** Seconds until this step is over; on the two ways it is his patience, set by whoever knows how far it is */
	float Left = 0.f;
	/** Seconds since it began, and how long the one before it took */
	float Spent = 0.f;
	float LastSpent = 0.f;

	void Begin(EStep Next, float Seconds);

	/** One moment later. bThere: he stands where this step leads. Chance: 0..1, picks the length of what begins. True: a new step has begun */
	bool Advance(float DeltaSeconds, bool bThere, EGuardBand Band, const FGuardRulesRow& Rules, float Chance);

	/** From the end of the visit to the end of the break nobody comes to that place by himself */
	bool IsAway() const { return Step == EStep::Leaving || Step == EStep::Resting; }
};

/** What keeps a guard busy while a friend does something behind his back */
enum class EGuardTrick : uint8
{
	Talk,
	Throw,
	Run,
	Num
};

/** One guard's patience with tricks: the same one works for a shorter time each time, and he forgets it only slowly */
struct ROCKETYARD_API FGuardTricks
{
	/** Seconds it keeps him busy now; 0 = he does not fall for it any more */
	float Take(EGuardTrick Kind, double Now, const FGuardRulesRow& Rules, float Chance);

private:
	int32 Worn[static_cast<int32>(EGuardTrick::Num)] = {};
	double Last[static_cast<int32>(EGuardTrick::Num)] = {};
};

namespace RYGuardTurn
{
	/** The best of these places for a visit: about Wanted (cm) away from Aim, the way there from Here does not lead right past him, and nobody
	 *  else is much nearer than that either. Not = where he stands already. INDEX_NONE without places */
	ROCKETYARD_API int32 PickStand(TConstArrayView<FVector> Places, const FVector& Here, const FVector& Aim, TConstArrayView<FVector> Others, double Wanted, int32 Not);

	/** Which work place the next visit goes to: those with people first, the suspicious ones more often, but everybody gets his turn.
	 *  Suspicion: of the worst one there, below 0 = nobody. Since: seconds since the last visit. Closed: a guard is there or has just been.
	 *  INDEX_NONE when all are closed */
	ROCKETYARD_API int32 PickArea(TConstArrayView<float> Suspicion, TConstArrayView<float> Since, TConstArrayView<bool> Closed);

	/** Where the break is: the nearest of these places that is this far (cm) from everybody and from where he was needed, else the loneliest */
	ROCKETYARD_API int32 PickRest(TConstArrayView<FVector> Places, const FVector& From, TConstArrayView<FVector> People, double Away);
}
