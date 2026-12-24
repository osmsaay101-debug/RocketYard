// Rocket Yard - G-120: fitting a rocket part by hand at the rig (before: twelve 2D tasks, G-24). The rules; the rig itself is
// drawn by ARocketSiteBase (RocketAssemblyRig.cpp). Four stages of three tasks, one part each: four bolts, a weld seam and
// the pressure gauge. Mistakes only cost time, the work cannot be lost. Plain C++, no engine headers.
#pragma once

#include "Tactile/RYTaskRules.h"

namespace RYRocket
{
	constexpr double Pi = 3.14159265358979;
	constexpr int Stages = 4;

	enum ETask { TaskBolts, TaskSeam, TaskGauge, TasksInStage };

	/** A, B = the hand on the board, cm x100: to the right and up from the board's middle, as the player sees it */
	enum EInput { InAim = 1, InDown = 2, InUp = 3 };

	enum EEvent
	{
		EvTaskStart = 1, // A = task of the stage; the view moves on to its board
		EvTaskDone,      // A = task of the stage; the part is on: the next player goes on after it
		EvMiss,          // a mistake
		EvWork,          // A = EWork: what the others near the rig see and hear
		EvSlideEnd,      // A = task of the stage: the hand is free

		EvBoltGrab = 20, // A = bolt
		EvBoltTick,      // A = bolt: one more eighth of a turn
		EvBoltStrip,     // A = bolt: turned too fast, the thread is gone until it is turned back
		EvBoltFixed,     // A = bolt: the thread is good again
		EvBoltTight,     // A = bolt

		EvArc = 30,      // the arc strikes
		EvBurn,          // A = the point of the seam that melted through
		EvWelded,        // the whole seam is closed

		EvStroke = 40,   // the pump goes down
		EvBurst,         // too much pressure
		EvRound,         // A = the next round: held long enough, now the other band
		EvHeld           // held long enough for the last time
	};
	enum EWork { WorkClank, WorkSpark, WorkWeld, WorkHiss, WorkPump, WorkBad };

	/** Parameters, in order: the stage 0..3, how many of its tasks are done already (0..2) and the task the parts at hand
	 *  end before (1..3; without it all three are played) */
	enum EParam { PaStage, PaTasksDone, PaLast };

	// ---- the bolts: grab one, pull the spanner round clockwise; too fast strips the thread
	constexpr int NumBolts = 4;
	constexpr double BoltAngle = Pi * 5;    // two and a half turns
	constexpr double BoltMaxSpeed = 11;     // radians a second
	constexpr double BoltReach = 8;         // cm from the hand to a bolt it can grab
	/** Bolt I of the stage on its board (cm, right and up from the middle) */
	void BoltAt(int Stage, int I, double& X, double& Y);

	// ---- the seam: hold the arc and follow the groove; standing still burns a hole
	constexpr double SeamHalf = 26;         // cm to either end
	constexpr int NumSeam = 84;             // points the bead is laid in
	constexpr double SeamReach = 1.6;       // cm around the torch that melt
	/** The groove's height at X (cm). The mesh of the plates has the same curve (build_tactile_props_g120.py: seam_z) */
	double SeamY(int Stage, double X);

	// ---- the gauge: pump until the needle is in the green, keep it there; the pressure leaks, too much blows the valve
	constexpr int GaugeRounds = 2;
	constexpr double GaugeHold = 3;         // seconds in the green, each round
	constexpr double GaugeMax = 0.93;
	/** The green band of a round */
	void GaugeBand(int Stage, int Round, double& Lo, double& Hi);

	struct FBolt
	{
		double Rot = 0;  // as the spanner stands (radians, clockwise)
		double Prog = 0; // turned in so far, up to BoltAngle
		double Back = 0, Over = 0;
		bool bStrip = false, bDone = false;
		double Share() const { return bDone ? 1 : Prog / BoltAngle; }
	};

	/** Filled 0..1, heat, seconds its hole stays open */
	struct FSeamPoint { double X = 0, Y = 0, Fill = 0, Heat = 0, Hole = 0; };

	class FLogic : public FRYTaskLogic
	{
	public:
		int Stage = 0;
		int Cur = 0;        // task of the stage
		int Last = 3;       // the work ends before this one (PaLast)
		double Slide = -1;  // 0..1 while the view moves to the next board, else -1
		double DoneT = 0;   // > 0 since the task was solved
		int Misses = 0;
		/** The hand as the rules know it (it glides between the sent positions), and its button */
		double HX = 0, HY = 0;
		bool bDown = false;

		FBolt Bolts[NumBolts];
		int Held = -1;           // the bolt the spanner turns
		double SpannerAngle = 0; // where its handle points (radians, counterclockwise from the right)
		double Speed = 0;        // how fast it turns

		FSeamPoint Seam[NumSeam];
		double TX = 0, TY = 0;   // the torch, a little behind the hand
		double OffSeam = 99;     // its distance to the groove
		bool bArc = false;

		int Round = 0;
		double Lo = 0, Hi = 0;   // the green band
		double Press = 0, Pump = 0, InGreen = 0, Burst = 0, Vent = 0;
		bool bPumping = false;
		bool IsGreen() const { return Press >= Lo && Press <= Hi; }

		bool CanPlay() const { return Outcome == 0 && Slide < 0 && DoneT <= 0; }
		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Begin(int Task);
		void Solved();
		void Miss() { ++Misses; Event(EvMiss); Event(EvWork, WorkBad); }
		void SetButton(bool bOn);
		void StepBolts(bool bOn);
		void StepSeam(bool bOn);
		void StepGauge(bool bOn);

		double ToX = 0, ToY = 0;
		int AimLeft = 0;
		double Cut = 0, WeldWork = 0;
		bool bTorch = false;
		// the bot
		double BotAt = 0;
		int BotN = 0;
	};
}
