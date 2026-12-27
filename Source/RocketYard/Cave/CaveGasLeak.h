// Rocket Yard - G-229: gas that streams out of a hole somebody has struck into a pocket. The server only says where and when it
// began; how far the cloud has come and how thick it is follows from its age, so it is the same cloud on every machine and for
// everybody who joins later. No engine objects in here.
#pragma once

#include "CoreMinimal.h"

struct FCaveGasLeak
{
	/** How far the cloud spreads from the hole (cm), and how long it takes to get there */
	float Reach = 600.f;
	float GrowSeconds = 8.f;
	/** So long after it began gas still streams out, and then the cloud thins out for so long */
	float LeakSeconds = 30.f;
	float FadeSeconds = 10.f;

	/** Radius of the cloud (cm): fast in the first second, then slower and slower; while it thins out it still drifts apart a little */
	float Radius(float Age) const
	{
		if (Age <= 0.f || IsOver(Age))
		{
			return 0.f;
		}
		const float Part = FMath::Clamp(Age / FMath::Max(0.1f, GrowSeconds), 0.f, 1.f);
		return Reach * (0.08f + 0.92f * (1.f - FMath::Square(1.f - Part))) * (1.f + 0.12f * Fading(Age));
	}
	/** 0 = nothing to be seen .. 1 = full */
	float Density(float Age) const
	{
		return Age <= 0.f || IsOver(Age) ? 0.f : FMath::Clamp(Age / 1.2f, 0.f, 1.f) * (1.f - Fading(Age));
	}
	/** How strong the jet out of the hole is */
	float Jet(float Age) const { return Age <= 0.f ? 0.f : FMath::Clamp((LeakSeconds - Age) / 2.5f, 0.f, 1.f); }
	bool IsOver(float Age) const { return Age >= LeakSeconds + FadeSeconds; }
	/** Who breathes it. In the thin rest of the cloud nothing happens any more */
	bool Reaches(float Distance, float Age) const { return Density(Age) > 0.3f && Distance < 0.92f * Radius(Age); }

private:
	float Fading(float Age) const { return FMath::SmoothStep(LeakSeconds, LeakSeconds + FMath::Max(0.1f, FadeSeconds), Age); }
};
