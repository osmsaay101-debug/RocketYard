// Rocket Yard - G-22: smelting on a 2D task screen (concept "Eritme"). Pump the bellows, keep the needle in the green
// until the ore has melted, lift the crucible with the tongs and tilt it slowly over the mould. Plain C++.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

#include <vector>

namespace RYSmelting
{
	/** Inputs (A, B = canvas units). Aim is throttled; Down and Up carry the exact place of the hand */
	enum EInput { InAim = 1, InDown = 2, InUp = 3 };

	/** Events of the rules */
	enum EEvent
	{
		EvStroke = 1, // the bellows squeezes (A = how fast)
		EvIntake,     // the bellows opens, air comes in
		EvKnock,      // the board hits its stop (A = speed)
		EvReady,      // the ore has melted
		EvLift,       // the tongs hold the crucible
		EvFull,       // the mould is full: won
		EvCrack,      // overheated: the crucible cracked, lost
		EvShort,      // the metal ran out before the mould was full, lost
		EvIngot,      // ending: the bar jumps out of the mould
		EvIngotLand   // ending: it lands (A = speed)
	};

	/** Parameters, in order. All optional */
	enum EParam { PBandMin, PBandMax, PMeltSeconds, PCrackSeconds };

	enum class EState : uint8_t { Melt, Ready, Lift, Pour, Cool, Won, Fail };

	struct FVec { double X = 0, Y = 0; };

	/** The furnace, the bellows, the crucible and the mould. The rules step one of these; after the game is decided the
	 *  View goes on stepping its own copy for the ending */
	struct FWork
	{
		// where things are on the canvas
		static constexpr double PvX = 262, PvY = 410, BoardLen = 168, HandleLen = 206; // bellows hinge, board, handle
		static constexpr double ThMin = 0.05, ThMax = 0.58;                           // the top board's angle
		static constexpr double HomeX = 450, HomeY = 376, PourX = 622, PourY = 322;   // crucible in the fire / over the mould
		static constexpr double TiltPerPx = 0.0075;

		double BandMin = 0.45, BandMax = 0.82, MeltSeconds = 13, CrackSeconds = 4;

		EState State = EState::Melt;
		double StateT = 0, T = 0;
		bool bDecided = false;

		// the hand, as the rules know it
		bool bDown = false, bGrab = false;
		double AimX = 150, AimY = 330, NextY = 330;
		int AimLeft = 0;
		double GrabDy = 0, GrabX = 0;

		// bellows and fire
		double Th = 0.3, ThV = 0, Air = 0, Flap = 0;
		bool bSqueeze = false, bIntake = false;
		double H = 0.32, Gv = 0.32, GvV = 0, Flare = 0; // heat, the needle and its speed, the flare of a stroke
		double Melted = 0, Over = 0, Crack = 0;

		// crucible
		double Cx = HomeX, Cy = HomeY, Tilt = 0, TiltV = 0, Amt = 0, Slosh = 0, SloshV = 0;

		// pouring: flow, the stream's head and tail (0..1 of its way), mould, cooling, the bar
		double Flow = 0, StreamHead = 0, StreamTail = 0, Mold = 0, Cooled = 0, Ripple = 0;
		bool bPouring = false;
		double IngY = 0, IngV = 0;

		std::vector<FRYTaskEvent> Ev;

		void Press();
		void Aim(double X, double Y);
		void Step(double dt);

		bool InFire() const { return State == EState::Melt || State == EState::Ready || State == EState::Fail; }
		FVec Handle(double Angle) const;
		FVec Lip() const;
		double MoldY() const { return 487 - Mold * 33; }
		FVec StreamAt(double U) const;
		/** Splash part of the flow: the metal that misses the mould */
		double TooFast() const { return Flow > 0.24 ? Flow - 0.24 : 0; }
		/** Height of the metal in the crucible turned by Angle (measured level, from the crucible's middle) */
		static double LevelFor(double Angle, double Amount);

	private:
		void Go(EState S) { State = S; StateT = 0; }
		void StepBellows(double dt);
		void StepHeat(double dt);
		void StepCrucible(double dt);
	};

	class FLogic : public FRYTaskLogic
	{
	public:
		FWork W;
		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Flush();
		int BotLast = -100;
		double BotX = 0, BotY = 0;
		bool bBotUp = true;
	};
}
