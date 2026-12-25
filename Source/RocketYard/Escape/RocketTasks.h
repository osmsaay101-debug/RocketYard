// Rocket Yard - G-173: the tasks that are worked on the middle board of the rig, one that fits each rocket part (DT_RocketParts, column Task).
// Bolts, seam and gauge (G-120) are in RocketAssemblyRules; here are the others: riveting in the rhythm, a panel for two hands, sanding and a
// patch, the chain hoist, valves, ratchet straps, cables by colour, the firing order. Plain C++, no engine headers.
#pragma once

#include "Tactile/RYTaskRules.h"

namespace RYRocket
{
	class FLogic;

	constexpr double Pi = 3.14159265358979;

	/** What a part asks for. The first three are the ones of G-120 and what a stage without a table plays */
	enum ETask { TaskBolts, TaskSeam, TaskGauge, TaskRivets, TaskPanel, TaskSand, TaskHoist, TaskValves, TaskStraps, TaskCables, TaskSpark, NumTasks };

	/** The name in the table; null for no task */
	const char* TaskName(int Kind);
	/** -1: there is no task of that name */
	int TaskByName(const char* Name);

	/** Worked on the middle board by a class of this file */
	constexpr bool IsBoardTask(int Kind) { return Kind >= TaskRivets && Kind < NumTasks; }

	/** One bot's hand for one step (tests) */
	struct FBotHand
	{
		double X = 0, Y = 0;
		bool bLeft = false, bRight = false;
	};

	/**
	 * A task on the middle board. It has pieces (rivets, pegs, straps...), each done to a share of 0..1: that is all that is kept of it, that a
	 * setback takes from and that the others see. Where its pieces lie comes from the stage and from Look (a number of the site), never from
	 * the seed of the session: whoever goes on finds the same board.
	 */
	class FBoardTask
	{
	public:
		static constexpr int MaxPieces = 40;
		explicit FBoardTask(int InNum) : Num(InNum) {}
		virtual ~FBoardTask() {}

		const int Num;
		double Done[MaxPieces] = {};
		bool IsDone() const;
		/** The first piece that is not done, Num if all are */
		int First() const;

		/** A new board */
		virtual void Lay(int Stage, int Look) = 0;
		/** Done was set from outside (kept work, a setback): the rest follows, nothing is held */
		virtual void Follow() = 0;
		/** The left or the right button goes down or up */
		virtual void Button(FLogic& By, bool bRight, bool bOn) = 0;
		/** Only while it can be worked */
		virtual void Step(FLogic& By) = 0;
		/** The hand makes noise right now */
		virtual bool IsLoud() const { return false; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) = 0;
	};

	std::unique_ptr<FBoardTask> MakeBoardTask(int Kind);

	/** How many numbers of each task are kept */
	constexpr int BoardPieces[NumTasks] = { 0, 0, 0, 6, 4, 27, 1, 3, 3, 6, 3 };

	// ---- rivets: the first blow makes the hammer bounce, each further one has to fall when it comes down again
	class FRivets : public FBoardTask
	{
	public:
		static constexpr int NumRivets = BoardPieces[TaskRivets];
		static constexpr int Blows = 4;
		static constexpr double Reach = 6;       // cm from the hand to the rivet it hits
		static constexpr double Window = 0.13;   // s before and after the hammer is down
		FRivets() : FBoardTask(NumRivets) {}

		double X[NumRivets] = {}, Y[NumRivets] = {};
		double Period[NumRivets] = {};           // s from one blow to the next
		int On = -1;                             // the rivet the hammer bounces on
		double Since = 0;                        // s since its last blow
		double Stun = 0;                         // s until the hand has the hammer again
		double Rang = 9;                         // s since any blow

		int Hits(int I) const { return int(Done[I] * Blows + 0.1); }
		int Near(double AtX, double AtY) const;
		/** Height of the hammer over the rivet, 0..1, while it bounces */
		double Lift() const;

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return Rang < 0.3; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		void Blow(FLogic& By, int I);
	};

	// ---- a panel for two hands: each button holds one edge, the mouse lifts what is held. Level and at its height the peg goes in
	class FPanel : public FBoardTask
	{
	public:
		static constexpr int Pegs = BoardPieces[TaskPanel];
		static constexpr double HalfWidth = 24;  // cm from the middle to a hand
		static constexpr double Fit = 0.9;       // cm an edge may be off
		static constexpr double HoldFor = 0.7;   // s
		static constexpr double Gear = 0.7;      // cm the edge moves for one cm of the hand
		static constexpr double MaxSpeed = 95;   // cm a second of the hand
		FPanel() : FBoardTask(Pegs) {}

		double Start[Pegs][2] = {};              // where the edges rest before each peg
		double Edge[2] = {};                     // left and right, cm above where they belong
		bool bGrip[2] = {};
		double Fits = 0;                         // s it has been in place
		double Speed = 0;
		bool FitsNow(double Ease) const;

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return (bGrip[0] || bGrip[1]) && Speed > 25; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		double LastY = 0, Over = 0;
	};

	// ---- rust: rubbed off where the paper goes; in too much of a hurry it tears. Then the patch goes on the hole
	class FSand : public FBoardTask
	{
	public:
		static constexpr int Cells = BoardPieces[TaskSand] - 1; // the last piece is the patch
		static constexpr int Across = 9, Down = 5;
		static constexpr double StepX = 6.2, StepY = 6.4;
		static constexpr double Reach = 5.6;     // cm around the hand
		static constexpr double Rub = 44;        // cm of paper over a cell
		static constexpr double MaxSpeed = 185;  // cm a second
		static constexpr double PatchReach = 3.2;
		FSand() : FBoardTask(Cells + 1) {}

		double X[Cells] = {}, Y[Cells] = {};
		double HoleX = 0, HoleY = 0;
		double Torn = 0;                         // s until there is a new sheet
		double Speed = 0;
		bool bRubs = false;
		bool IsClean() const { return First() >= Cells; }

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return bRubs; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		double LastX = 0, LastY = 0, Over = 0, Rubbed = 0, NextWork = 0;
		bool bWasClean = false;
	};

	// ---- the chain hoist: hand over hand. A hand pulls for one arm's length; when neither holds the chain the load sinks
	class FHoist : public FBoardTask
	{
	public:
		static constexpr int Strokes = 22;
		static constexpr double Stroke = 0.55;   // s one pull takes
		static constexpr double Reach = 0.26;    // s a hand needs to be up again
		static constexpr double Tires = 0.5;     // s it can hold on at the bottom
		static constexpr double Drop = 0.10;     // of the way it may sink before it counts as a slip
		FHoist() : FBoardTask(BoardPieces[TaskHoist]) {}

		struct FArm { bool bGrip = false; double Pull = 1, Up = 0, Tired = 0; };
		FArm Arms[2];
		double Sink = 0;
		double Chain = 0;                        // cm of chain that ran through so far
		bool bPulls = false;
		double Height() const { return Done[0]; }

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return bPulls; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		double Peak = 0;
		int BotArm = 0;
	};

	// ---- valves: turn each wheel until its needle, which is slow, stands in the green
	class FValves : public FBoardTask
	{
	public:
		static constexpr int NumValves = BoardPieces[TaskValves];
		static constexpr double WheelY = -8, Reach = 10;
		static constexpr double Turns = 2.0;     // from shut to open
		static constexpr double Half = 0.05;     // of the band
		static constexpr double Bursts = 0.965;
		static constexpr double CalmFor = 0.8;   // s
		FValves() : FBoardTask(NumValves) {}

		static double WheelX(int I) { return (I - 1) * 21.0; }
		double Set[NumValves] = {}, Press[NumValves] = {}, Mid[NumValves] = {};
		double Angle[NumValves] = {};            // as the wheel stands (radians, clockwise)
		double Calm[NumValves] = {};
		int Held = -1;
		double Speed = 0;
		bool IsGreen(int I, double Ease) const { return std::abs(Press[I] - Mid[I]) <= Half * Ease; }

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return Held >= 0 && std::abs(Speed) > 1.5; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		double HandAngle = 0, BotAt = 0;
	};

	// ---- straps: pump the ratchet's lever, lock it while the pointer is in the green
	class FStraps : public FBoardTask
	{
	public:
		static constexpr int NumStraps = BoardPieces[TaskStraps];
		static constexpr double Reach = 10;      // cm to either side of a strap
		static constexpr double Travel = 13;     // cm of the hand for the lever's whole way
		static constexpr double Bite = 0.11;     // tension for one stroke
		static constexpr double Half = 0.065;    // of the band
		FStraps() : FBoardTask(NumStraps) {}

		static double StrapX(int I) { return (I - 1) * 20.0; }
		double Pull[NumStraps] = {}, Mid[NumStraps] = {};
		double Lever[NumStraps] = {};            // 0 down .. 1 up
		int Held = -1;
		bool bMoves = false;
		bool IsGreen(int I, double Ease) const { return std::abs(Pull[I] - Mid[I]) <= Half * Ease; }
		int Near(double AtX) const;

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual bool IsLoud() const override { return Held >= 0 && bMoves; }
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;

	private:
		double LastY = 0, Clicks = 0, NextWork = 0;
		bool bBotUp = true;
	};

	// ---- cables: each plug into the socket of its colour
	class FCables : public FBoardTask
	{
	public:
		static constexpr int NumCables = BoardPieces[TaskCables];
		static constexpr double Grab = 5, Fit = 3;
		static constexpr double PlugY = -11, SocketY = 10;
		FCables() : FBoardTask(NumCables) {}

		static double PlaceX(int Place) { return (Place - (NumCables - 1) * 0.5) * 10.0; }
		/** Place 0..5 from the left where the plug of a colour hangs and where its socket is */
		int PlugPlace[NumCables] = {}, SocketPlace[NumCables] = {};
		int Held = -1;                           // colour
		double Stun = 0;
		/** Colour of the free socket near a point, -1 for none */
		int SocketNear(double AtX, double AtY, double Within) const;

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;
	};

	// ---- the firing order: lamps go on one after another, the switches are thrown in the same order
	class FSpark : public FBoardTask
	{
	public:
		static constexpr int Rounds = BoardPieces[TaskSpark];
		static constexpr int Lamps = 5;
		static constexpr double SwitchY = -9, LampY = 7, Reach = 6.5;
		static constexpr double LampOn = 0.5, LampGap = 0.22, Lead = 0.5; // s
		static constexpr double Waits = 8;       // s, then it is shown again
		FSpark() : FBoardTask(Rounds) {}

		static double LampX(int I) { return (I - 2) * 12.0; }
		static constexpr int LengthOf(int Round) { return 3 + Round; }
		int Order[Rounds][Rounds + 2] = {};
		int At = 0;                              // how many of this round are thrown
		double Show = 0;                         // s of the showing so far; -1: his turn
		double Wrong = 0;                        // s all of them stay red
		double Idle = 0, Lit = 0;
		int LitLamp = -1;                        // the one he threw last, while Lit > 0
		/** The lamp that is on now, -1 for none */
		int LampNow() const;
		bool IsHisTurn() const { return Show < 0 && Wrong <= 0; }

		virtual void Lay(int Stage, int Look) override;
		virtual void Follow() override;
		virtual void Button(FLogic& By, bool bRight, bool bOn) override;
		virtual void Step(FLogic& By) override;
		virtual void Bot(const FLogic& By, FBotHand& Hand) override;
	};
}
