// Rocket Yard - G-324: what a dart is worth where it sticks. A standard board: 20 sectors, the double ring at the rim, the treble ring
// half way, the outer bull (25) and the bull (50). Pure rules, no world: the server asks them, the tests too.
#pragma once

#include "CoreMinimal.h"

namespace RYDart
{
	enum class ERing : uint8 { Miss, Single, Double, Treble, OuterBull, Bull };

	struct FHit
	{
		ERing Ring = ERing::Miss;
		/** 1..20, 25 for both bulls, 0 for a miss */
		int32 Sector = 0;
		int32 Points = 0;
	};

	/** Clockwise from the top, as the thrower sees it */
	inline constexpr int32 Sectors[20] = { 20, 1, 18, 4, 13, 6, 10, 15, 2, 17, 3, 19, 7, 16, 8, 11, 14, 9, 12, 5 };

	/** The radii of a real board (cm): bull, outer bull, treble ring, double ring */
	inline constexpr float BullR = 0.635f, OuterBullR = 1.59f, TrebleIn = 9.9f, TrebleOut = 10.7f, DoubleIn = 16.2f, DoubleOut = 17.f;

	/** Right and Up: where the point sticks from the bull, as the thrower sees the face (cm). Scale: how much bigger than a real board this one is */
	inline FHit Score(float Right, float Up, float Scale = 1.f)
	{
		FHit Hit;
		const float R = FMath::Sqrt(Right * Right + Up * Up) / FMath::Max(Scale, 0.01f);
		if (R > DoubleOut)
		{
			return Hit;
		}
		if (R <= BullR)
		{
			Hit.Ring = ERing::Bull;
			Hit.Sector = 25;
			Hit.Points = 50;
			return Hit;
		}
		if (R <= OuterBullR)
		{
			Hit.Ring = ERing::OuterBull;
			Hit.Sector = 25;
			Hit.Points = 25;
			return Hit;
		}
		float Angle = FMath::RadiansToDegrees(FMath::Atan2(Right, Up)); // 0 at the top, growing clockwise
		Angle = FMath::Fmod(Angle + 360.f + 9.f, 360.f);
		Hit.Sector = Sectors[FMath::Clamp(FMath::FloorToInt(Angle / 18.f), 0, 19)];
		Hit.Ring = R >= DoubleIn ? ERing::Double : (R >= TrebleIn && R <= TrebleOut) ? ERing::Treble : ERing::Single;
		Hit.Points = Hit.Sector * (Hit.Ring == ERing::Double ? 2 : Hit.Ring == ERing::Treble ? 3 : 1);
		return Hit;
	}

	/** "Üçlü 20", "Çift 5", "Boğa", "Iska" */
	inline FString Words(const FHit& Hit)
	{
		switch (Hit.Ring)
		{
		case ERing::Bull: return TEXT("Tam Orta");
		case ERing::OuterBull: return TEXT("Orta Halka");
		case ERing::Treble: return FString::Printf(TEXT("Üçlü %d"), Hit.Sector);
		case ERing::Double: return FString::Printf(TEXT("Çift %d"), Hit.Sector);
		case ERing::Single: return FString::Printf(TEXT("%d"), Hit.Sector);
		default: return TEXT("Iska");
		}
	}
}
