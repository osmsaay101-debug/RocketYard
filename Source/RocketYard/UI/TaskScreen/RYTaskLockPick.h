// Rocket Yard - G-22: picking the cell lock (concept MG03 "Kilit açma"). The rules; the drawing is in RYTaskLockPick.cpp.
// Five pins. Hold the tension (right button), push a pin up (left button) and let go while it trembles at the shear line.
// Pushing without tension, or past the line, is a force; the third force breaks the pick.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

namespace RYLockPick
{
	constexpr int NumPins = 5;
	constexpr int MaxMiss = 3;
	// canvas heights the rules and the picture share
	constexpr double Shear = 318;   // the shear line
	constexpr double Rest = 406;    // the bottom of a key pin at rest
	constexpr double Near = 4.5;    // this close to the line the pin trembles (and sets when let go)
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

	/** Param 0: seconds left of the sentence (only shown on the screen) */
	enum EParam { ParamSecondsLeft = 0 };

	struct FPin
	{
		int Len = 50;        // of the key pin
		double Ok = 0;       // the lift that brings its top to the shear line
		double L = 0, V = 0; // lift now and its speed
		bool bSet = false;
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

		/** After the end only: the closing picture's own hit-stop */
		void HoldPicture(double Seconds) { if (Outcome != 0) { Freeze(Seconds); } }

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
