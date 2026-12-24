// Rocket Yard - G-22 / G-120: picking the cell lock. The rules; the lock itself is drawn by ASolitaryLockView.
// Five pins. Hold the tension (right button), push a pin up (left button) and let go while it trembles at the shear line.
// Pushing without tension, or past the line, is a force; the third force breaks the pick.
// G-144: every pin has its own pace, the trembling is short, and a force shakes the pin that was set last loose again.
#pragma once

#include "Tactile/RYTaskRules.h"

namespace RYLockPick
{
	constexpr int NumPins = 5;
	constexpr int MaxMiss = 3;
	// The rules measure in steps of the first drawing, downwards; ASolitaryLockView::UnitCm turns them into cm
	constexpr double Shear = 318;   // the shear line
	constexpr double Rest = 406;    // the bottom of a key pin at rest
	constexpr double Near = 3.4;    // this close to the line the pin trembles (and sets when let go)
	constexpr double Past = 1.4;    // so far beyond the trembling it is a force
	constexpr double NearPace = 15; // how quickly it goes through the trembling (steps/s)
	constexpr double SlowPin = 54, FastPin = 84; // how quickly the pins go up to there (steps/s)
	constexpr double PickReach = 24; // the pick works the pin whose middle is this close
	inline double PinX(int I) { return 240 + I * 78; }
	/** How far the resting pick's tip lifts a pin it passes under (D = pick x - pin x) */
	inline double Bump(double D) { return 4 * std::exp(-std::pow(D / 11, 2)); }

	enum EInput
	{
		InTension = 1, // A: 1 the tension is held, 0 let go
		InPress = 2,   // A: the pin over the pick (-1 none), B: pick x - pin x, x100
		InRelease = 3  // A: 0 let go by the player, 1 the mouse was lost (nothing is judged)
	};

	enum EEvent
	{
		EvSet = 1,    // A: pin, B: pins set so far
		EvStrike = 2, // A: pin, B: forces so far, C: how high the pin was
		EvBreak = 3,  // A: pin, B: pins set so far, C: how high the pin was
		EvOpen = 4    // B: forces
	};

	struct FPin
	{
		int Len = 50;        // of the key pin
		double Ok = 0;       // the lift that brings its top to the shear line
		double Pace = 62;    // how quickly it goes up
		double L = 0, V = 0; // lift now and its speed
		bool bSet = false;
		int SetAt = 0;       // the step in which it was set
	};

	/** Outcome 1 opened, 2 the pick broke; Grade = pins set */
	class FLogic : public FRYTaskLogic
	{
	public:
		FPin Pins[NumPins];
		double Ten = 0, TenV = 0; // the tension, 0..1
		bool bTension = false;    // right button
		bool bHold = false;       // left button
		bool bLock = false;       // this push was a force: it does nothing until the next one
		int Active = -1;          // the pin being pushed
		int Miss = 0;

		int NumSet() const;
		bool IsPushed(int I) const { return bHold && !bLock && Active == I && Outcome == 0; }
		/** The pushed pin is at the line and trembles */
		bool IsNear(int I) const { return std::fabs(Pins[I].L - Pins[I].Ok) <= Near && Ten > 0.5; }

		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Strike(int I);
		int BotAt = 0;
	};
}
