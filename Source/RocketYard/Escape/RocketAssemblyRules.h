// Rocket Yard - G-120: fitting a rocket part by hand at the rig (before: twelve 2D tasks, G-24). The rules; the rig itself is
// drawn by ARocketSiteBase (RocketAssemblyRig.cpp). Four stages of three tasks, one part each: four bolts, a weld seam and
// the pressure gauge. Mistakes only cost time, the work cannot be lost. Plain C++, no engine headers.
// G-160: a second player at the lever makes it easier (InHelp), what is begun is kept for the next one (Keep, PaKept), and a hush
// that was heard shakes half of the task loose (InSetback).
// G-173: each part names its own task (PaKind); all but the three above are worked on the middle board (RocketTasks.h).
#pragma once

#include "Escape/RocketTasks.h"

#include <functional>

namespace RYRocket
{
	constexpr int Stages = 4;
	/** One part each */
	constexpr int TasksInStage = 3;

	/** A, B = the hand on the board, cm x100: to the right and up from the board's middle, as the player sees it */
	enum EInput
	{
		InAim = 1, InDown = 2, InUp = 3,
		InHelp,   // G-160: A = 1 someone holds the lever, 0 nobody does. The worker's machine sends it, so both copies change at the same step
		InSetback, // G-160: A = how many times the guard heard the work; each number shakes the task loose once
		InAltDown, InAltUp // G-173: the right button, the other hand
	};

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
		EvHeld,          // held long enough for the last time

		EvHelp = 50,     // A = 1 the lever is held, 0 it is not any more
		EvSetback,       // A = task of the stage: half of it came loose

		// G-173, the tasks of the middle board
		EvPiece = 60,    // A = piece: it is done
		EvSlip,          // A = piece: what went wrong there (after EvMiss)
		EvTick,          // A = piece: one small bit of work that can be heard, B = the task's own
		EvGrab,          // A = piece or hand (0 left, 1 right): taken hold of
		EvPhase,         // A = the task goes on with something else (the patch; his turn)
		EvPound,         // A = rivet, B = how flat it is: a blow
		EvOff,           // A = piece: that was not it, but no mistake either; B = the task's own
		EvLamp           // A = lamp: it goes on
	};
	enum EWork { WorkClank, WorkSpark, WorkWeld, WorkHiss, WorkPump, WorkBad, WorkTap, WorkScrape, WorkChain, WorkClick };

	/** Parameters, in order: the stage 0..3, how many of its tasks are done already (0..2) and the task the parts at hand
	 *  end before (1..3; without it all three are played). G-160: what the lever is worth (DT_RocketCrew; 0 = as below), how many setbacks
	 *  there were before this work began. G-173: the ETask of each of the three plus one (0: bolts, seam, gauge) and the site's own number that
	 *  says how the boards are laid out. From PaKept on what is left of the task at hand (FLogic::Keep, one number each) */
	enum EParam { PaStage, PaTasksDone, PaLast, PaHelpSpeed, PaHelpHeat, PaHelpBand, PaSetback, PaKind, PaLook = PaKind + TasksInStage, PaKept };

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
	constexpr double SeamBurns = 1.12;      // heat that melts through
	/** The groove's height at X (cm). The mesh of the plates has the same curve (build_tactile_props_g120.py: seam_z) */
	double SeamY(int Stage, double X);

	// ---- the gauge: pump until the needle is in the green, keep it there; the pressure leaks, too much blows the valve
	constexpr int GaugeRounds = 2;
	constexpr double GaugeHold = 3;         // seconds in the green, each round
	constexpr double GaugeMax = 0.93;
	/** The green band of a round */
	void GaugeBand(int Stage, int Round, double& Lo, double& Hi);

	// ---- G-160: with the lever held: the thread takes a faster hand, the seam more heat, the band is wider at both ends
	constexpr double HelpSpeed = 1.45, HelpHeat = 1.35, HelpBand = 0.035;
	/** The lever slipped: so long (s) a hand that was fast enough with help may still slow down */
	constexpr double HelpLetGo = 0.35;

	/** How many numbers a task that is begun keeps (ETask) */
	constexpr int KeptSize(int Kind) { return IsBoardTask(Kind) ? BoardPieces[Kind] : Kind == TaskBolts ? NumBolts * 2 : Kind == TaskSeam ? NumSeam : 2; }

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
		int Kinds[TasksInStage] = { TaskBolts, TaskSeam, TaskGauge };
		/** What is done now (ETask) */
		int Kind() const { return Kinds[Cur]; }
		int Last = 3;       // the work ends before this one (PaLast)
		double Slide = -1;  // 0..1 while the view moves to the next board, else -1
		double DoneT = 0;   // > 0 since the task was solved
		int Misses = 0;
		/** The hand as the rules know it (it glides between the sent positions), and its button */
		double HX = 0, HY = 0;
		bool bDown = false;
		bool bAlt = false;  // G-173: the right button

		/** G-173: the task of the stage that lies on the middle board: the one at hand, else the one before it, else the next one. -1: none */
		int Middle = -1;
		int MiddleKind() const { return Middle >= 0 ? Kinds[Middle] : -1; }
		/** Its pieces, unless it is the seam */
		std::unique_ptr<FBoardTask> Board;
		int Look = 0;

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

		// ---- G-160
		bool bHelp = false;      // someone holds the lever
		int LastSetback = 0;     // the number of the last one that counted
		/** Only the server's copy has one: whether somebody really holds the lever (or did a moment ago). The worker's machine only claims it */
		std::function<bool()> MayHelp;
		double MaxSpeed() const { return BoltMaxSpeed * (bHelp ? HelpBy[0] : 1); }
		double BurnHeat() const { return SeamBurns * (bHelp ? HelpBy[1] : 1); }
		/** G-173: how much more room the tasks of the middle board leave with the lever held (and a moment after), 1 without */
		double Ease() const { return bHelp || LetGo > 0 ? HelpBy[0] : 1; }
		/** The hand makes noise right now */
		bool IsLoud() const { return Outcome == 0 && (bArc || bPumping || (Held >= 0 && std::abs(Speed) > 1.5) || (HasBoard() && CanPlay() && Board->IsLoud())); }
		/** The task at hand as far as it is, 0..255 each (255 only for what is really done); empty if nothing is begun */
		void Keep(std::vector<uint8_t>& Out) const;
		/** Half of the task at hand comes loose; what is fitted stays */
		void Setback();

		bool CanPlay() const { return Outcome == 0 && Slide < 0 && DoneT <= 0; }
		/** The task at hand is one of the middle board */
		bool HasBoard() const { return Board && Middle == Cur; }

		// ---- G-173, for the tasks of the middle board
		void Tell(int Id, double A = 0, double B = 0) { Event(Id, A, B); }
		void Slip(int Piece) { Freeze(0.06); Miss(); Event(EvSlip, Piece); }
		void Hold(double Seconds) { Freeze(Seconds); }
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
		void LayBolts(bool bDone);
		void LaySeam(bool bDone);
		void LayMiddle();
		void SetHelp(bool bOn);
		void SetBand();
		void TakeKept();
		void StepBolts(bool bOn);
		void StepSeam(bool bOn);
		void StepGauge(bool bOn);

		double ToX = 0, ToY = 0;
		int AimLeft = 0;
		double Cut = 0, WeldWork = 0;
		bool bTorch = false;
		double HelpBy[3] = { HelpSpeed, HelpHeat, HelpBand };
		double LetGo = 0;
		// the bot
		double BotAt = 0;
		int BotN = 0;
	};
}
