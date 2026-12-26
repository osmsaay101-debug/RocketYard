// G-179: where things are in the clips of build_sports_anims_g179.py, measured there: cm, forward / right / up from the ground under him.
// Every body stands 3.25 cm to its left of the origin of its mesh; that is in here.
#pragma once

#include "CoreMinimal.h"

namespace RYHoopClips
{
	/** Both fists round the front of the ring while he hangs (frames 24 to 39) */
	const FVector HangGrip(17.0, -3.25, 166.0);

	struct FKey
	{
		float Frame;
		FVector At;
	};

	inline const FKey DunkBall[] = { { 0.f, { 36.0, 3.0, 83.0 } }, { 3.f, { 36.0, 17.0, 72.0 } }, { 6.f, { 28.9, 28.6, 69.0 } }, { 9.f, { 44.0, 18.0, 96.0 } },
		{ 12.f, { 44.0, 6.0, 128.0 } }, { 15.f, { 29.0, 0.0, 152.0 } }, { 18.f, { 14.5, 0.0, 165.5 } }, { 21.f, { 23.4, 0.0, 162.2 } }, { 22.2f, { 37.5, 0.0, 153.0 } } };
	inline const FKey LayupBall[] = { { 0.f, { 35.0, 24.0, 70.0 } }, { 3.f, { 36.6, 24.9, 74.7 } }, { 6.f, { 42.1, 23.3, 91.6 } }, { 9.f, { 43.5, 21.1, 116.7 } },
		{ 12.f, { 40.1, 19.5, 142.0 } }, { 15.f, { 33.0, 18.0, 163.0 } }, { 18.6f, { 35.9, 16.0, 177.2 } } };

	inline FVector Between(TConstArrayView<FKey> Keys, float Frame)
	{
		for (int32 i = 1; i < Keys.Num(); ++i)
		{
			if (Frame < Keys[i].Frame)
			{
				return FMath::Lerp(Keys[i - 1].At, Keys[i].At, static_cast<double>((Frame - Keys[i - 1].Frame) / (Keys[i].Frame - Keys[i - 1].Frame)));
			}
		}
		return Keys.Last().At;
	}

	inline FVector BallAt(bool bDunk, float Seconds)
	{
		return (bDunk ? Between(DunkBall, Seconds * 30.f) : Between(LayupBall, Seconds * 30.f)) - FVector(0.0, 3.25, 0.0);
	}
}
