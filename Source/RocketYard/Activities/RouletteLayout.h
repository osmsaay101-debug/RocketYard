// Rocket Yard - G-09, G-168: where the parts of the roulette table are and when they move (for the RouletteTable*.cpp only).
#pragma once

#include "CoreMinimal.h"
#include "Activities/CasinoRules.h"

namespace RYRoulette
{
	// In the croupier's space (SM_Boat_Casino_Games is built with the same numbers)
	inline constexpr float Felt = 92.f;
	inline const FVector WheelPlace(72.f, 0.f, Felt);
	/** G-168: the bowl stands above the cloth: who points at its rim means the wheel */
	inline constexpr float WheelRadius = 39.f, WheelRim = Felt + 8.f;
	inline constexpr float TrackRadius = 34.f, TrackHeight = 7.03f;
	inline constexpr float PocketRadius = 19.2f, PocketHeight = 2.3f;
	inline const FVector BankPlace(98.f, -46.f, Felt + 0.1f);

	inline constexpr double PushTime = 0.2;            // the croupier's hand on the wheel
	inline constexpr double BallTime = 6.0;            // from his push until it lies still
	inline constexpr double SettleTime = 1.0;          // and a look at it, before the view goes back to the cloth
	inline constexpr double ResultTime = 5.1;
	inline constexpr double DollyStart = 0.9, DollyEnd = 1.15;
	inline constexpr double SweepStart = 1.4, SweepEnd = 1.9, PayStart = 2.1, PayEnd = 2.5, HomeStart = 3.6, HomeEnd = 4.2;
	inline constexpr double ToWheel = 1.1, ToCloth = 0.9; // the view's way there and back
	inline constexpr float WheelTurns = 2.f;

	inline float Ease(double T, double From, double To)
	{
		return FMath::SmoothStep(0.f, 1.f, static_cast<float>((T - From) / (To - From)));
	}

	inline FString NumberText(int32 Number)
	{
		return FString::Printf(TEXT("%d %s"), Number, Number == 0 ? TEXT("yeşil") : RYCasino::IsRed(Number) ? TEXT("kırmızı") : TEXT("siyah"));
	}
}
