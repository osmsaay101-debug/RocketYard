// Rocket Yard - G-219: the twelve games in which a rocket part is fitted at its own place on the rocket, one for each part (number 1..12 of
// DT_RocketParts). Plain C++, no engine headers. The same rules run on the worker's machine and on the server (Tactile/RYTaskRules.h).
// Places are cm on the board in front of him: x to the right, y up, from its middle.
#pragma once

#include "Tactile/RYTaskRules.h"

namespace RYFit
{
	constexpr double Pi = 3.14159265358979;
	constexpr int NumGames = 12;

	/** FRYTaskInput::Id. A, B: the hand on the board, cm x 100 */
	enum EIn { InAim = 1, InDown, InUp, InAltDown, InAltUp };

	/** FRYTaskEvent::Id */
	enum EEv
	{
		/** A: the piece that is done */
		EvPiece = 1,
		/** A: EKnock, B, C: where */
		EvKnock,
		/** Something went wrong. A: a number the game's words belong to (RocketFitView.cpp), B, C: where */
		EvSlip,
		/** All of it is done; the rules end a moment later */
		EvDone
	};
	enum EKnock { KnHammer, KnWood, KnClick, KnRatchet, KnHiss, KnWet, KnPop, KnThud, KnTin, KnSqueak, KnWeld, KnSolder, KnFlame, NumKnocks };

	/** What the game starts with: [0] the rocket's own number for how its boards are laid out, then what is kept (Keep) */
	enum EParam { PaLook, PaKept };

	/** One bot's hand for one step (tests, pictures) */
	struct FBotHand { double X = 0, Y = 0; bool bLeft = false, bRight = false; };

	class FGame : public FRYTaskLogic
	{
	public:
		static constexpr int MaxPieces = 16;
		static constexpr double HalfWide = 32, HalfHigh = 20; // where the hand can be

		FGame(int InNumber, int InNum) : Number(InNumber), Num(InNum) {}
		const int Number;       // of the part, 1..12
		const int Num;          // of its pieces: what is kept of it and what the others see
		double Done[MaxPieces] = {}; // 0..1 each
		double HX = 0, HY = 0;  // the hand
		double Speed = 0;       // cm/s
		bool bLeft = false, bRight = false;
		double DoneT = 0;       // s since all was done

		virtual bool IsDone() const { return First() >= Num; }
		/** The first piece that is not done, Num if all are */
		int First() const { int I = 0; while (I < Num && Done[I] >= 1) { ++I; } return I; }
		/** For the strip: so many of so many */
		virtual void Tally(int& Of, int& Is) const { Of = Num; Is = 0; for (int I = 0; I < Num; ++I) { Is += Done[I] >= 1 ? 1 : 0; } }
		void Keep(std::vector<uint8_t>& Out) const;
		/** The hand goes round this point; false: it is free */
		virtual bool Hub(double& X, double& Y) const { return false; }
		virtual void BotHand(FBotHand& Hand) = 0;

		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		/** A new board: everything that is thrown, from Rng, which was seeded with the look; Done is set already */
		virtual void Lay() = 0;
		virtual void Button(bool bRightOne, bool bOn) {}
		virtual void Work() = 0;

		void Piece(int I) { Done[I] = 1; Event(EvPiece, I); }
		void Knock(int Kind, double X, double Y) { Event(EvKnock, Kind, X, Y); }
		void Slip(int Word, double X, double Y) { Event(EvSlip, Word, X, Y); }

		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void TakeHand(const FRYTaskInput& In);
		double LastX = 0, LastY = 0;
	};

	std::unique_ptr<FGame> MakeGame(int Number);

	inline double Clamp(double V, double Lo, double Hi) { return V < Lo ? Lo : V > Hi ? Hi : V; }
	/** -Pi..Pi */
	inline double Wrap(double A) { return A - 2 * Pi * std::floor((A + Pi) / (2 * Pi)); }

	/** 1, legs: the left hand presses the shock absorber's rod up against its spring; while its hole lies on the tube's the right one drives the pin */
	class FSpring : public FGame
	{
	public:
		static constexpr int Strikes = 2;
		static constexpr double Rest = -7, Fit = 0.6;
		FSpring() : FGame(1, 2) {}
		double Rod = Rest;       // the rod's hole above the tube's
		double Sag = 0;          // how far the spring pushes it down right now
		double Swing = 9;        // s since the last blow
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override {}
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Off = 0, Phase = 0, Jolt = 0;
	};

	/** 2, tail sheets: held down, the torch is led along the joint of two sheets. Where it was too quick or beside the joint a gap stays, and is closed afterwards */
	class FSeam : public FGame
	{
	public:
		static constexpr int Cells = 48, PerPiece = 4;
		static constexpr double EndX = 25.9, Near = 2.4, Reach = 1.7, Melts = 0.17, Fast = 26; // cm, cm, cm, s, cm/s
		FSeam() : FGame(2, Cells / PerPiece) {}
		double Fill[Cells] = {}; // 0..1 how much of the seam is laid there
		double Age[Cells] = {};  // s since it was closed: it still glows
		bool bArc = false;       // the torch burns
		static double JointY(double X) { return 2.6 * std::sin(0.115 * X) + std::sin(0.27 * X + 1); }
		static double CellX(int I) { return -EndX + (I + 0.5) * 2 * EndX / Cells; }
		/** The first cell that is still open, Cells if none is */
		int Gap() const { int I = 0; while (I < Cells && Fill[I] >= 1) { ++I; } return I; }
		virtual void Tally(int& Of, int& Is) const override { Of = Is = 0; } // the seam itself shows it
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Work() override;
	private:
		double Bad = 0, Crackle = 0;
	};

	/** 3, sill: the beam hangs on one bolt; its loose end is lifted until the bubble of the spirit level rests in the middle, then both bolts are tightened */
	class FSill : public FGame
	{
	public:
		static constexpr double Rest = -6.5, Mark = 4, Fit = 0.45, HoldFor = 0.7, BoltX = 17, Turns = 1.6;
		FSill() : FGame(3, 3) {}
		int Loose = 1;           // the end that is lifted: 0 left, 1 right
		double End = Rest;       // how far it is above level
		double Holds = 0;        // s the bubble rests in the middle
		double Angle[2] = {};    // the ratchet on each bolt, radians clockwise
		int Held = -1;           // the bolt he turns
		static double SideX(int I) { return I == 0 ? -BoltX : BoltX; }
		virtual bool Hub(double& X, double& Y) const override { X = SideX(Held < 0 ? 0 : Held); Y = Mark; return Held >= 0; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Shift = 0, Sag = 0, Last = 0, Clicks = 0;
	};

	/** 4, hull sheets: the rolled sheet is pulled shut in one go, then its edge gets four rivets */
	class FRivet : public FGame
	{
	public:
		static constexpr double From = -29, Shut = 24, HoleX = Shut - 1.2, Near = 4.2, Pulls = 48; // the last: cm/s at most
		FRivet() : FGame(4, 5) {}
		double Edge = From + 1.5; // the sheet's free edge
		double Jab = 9;           // s since the rivet gun was pressed on
		static double HoleY(int I) { return 13.5 - 9 * I; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override { Edge = Done[0] >= 1 ? Shut : From + 1.5; }
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	};

	/** 5, nose: the cone hangs on a rope and swings; it is let down on its flange, then the clamp round both is closed */
	class FCone : public FGame
	{
	public:
		static constexpr double High = 17, Bottom = -11, Top = 1, Fit = 1.8, Pull = 3.2, Snaps = 0.22;
		FCone() : FGame(5, 2) {}
		double Hook = 0;         // where the rope runs over the beam
		double X = 0, VX = 0;    // the load
		double Y = Top;          // its underside
		double Closes = 0;       // 0..1 the clamp
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Gust = 0;
	};

	/** 6, portholes: each glass has three uneven teeth and goes in one way only: turned until they lie over the notches, then pressed home */
	class FPorthole : public FGame
	{
	public:
		static constexpr double Fit = 6, Seat = 0.42; // degrees, s
		FPorthole() : FGame(6, 2) {}
		double Angle[2] = {};    // degrees, 0 = it fits
		double In[2] = {};       // 0..1 pressed in
		int Held = -1;
		static double SeatX(int I) { return -12 + 24 * I; }
		virtual bool Hub(double& X, double& Y) const override { X = SeatX(Held < 0 ? 0 : Held); Y = 0; return Held >= 0; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Last = 0;
	};

	/** 7, fuel lines: every pipe is turned by hand until there is a way through, then the valve is opened */
	class FPipes : public FGame
	{
	public:
		static constexpr int Wide = 5, High = 3, Cells = Wide * High;
		static constexpr double Step = 10.5, ValveX = -29, FillTime = 0.42;
		enum EKind { Straight, Elbow, Tee };
		FPipes() : FGame(7, 1 + Cells) {}
		int Kind[Cells] = {};
		int Turn[Cells] = {};    // quarter turns clockwise; Done[1 + cell] keeps it
		bool bOpen = false;
		/** The cells the fuel has run through in turn, and how far it is in the last */
		int Run[Cells] = {};
		int NumRun = 0;
		double Fill = 0;
		static double CellX(int C) { return (C % Wide - 2) * Step; }
		static double CellY(int C) { return (1 - C / Wide) * Step; }
		/** The sides a cell is open to: 1 right, 2 down, 4 left, 8 up */
		static int Opens(int InKind, int InTurn);
		virtual bool IsDone() const override { return Done[0] >= 1; }
		virtual void Tally(int& Of, int& Is) const override;
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		/** Follows the way from the valve; the number of cells that hang together, bThrough: it reaches the engine */
		int Way(int* Out, bool& bThrough) const;
		int Good[Cells] = {};    // a turn that works, for the bot; -1: any
		double BotWait = 0;
	};

	/** 8, oxygen: foam is wiped over the pipe; where it blows bubbles there is a leak, and tape goes round it */
	class FLeak : public FGame
	{
	public:
		static constexpr int NumPoints = 24, Laps = 5;
		static const double Pipe[NumPoints][2];
		static constexpr double Wipes = 4.2, Near = 4.5, Found = 0.34;
		FLeak() : FGame(8, 2) {}
		double LeakX[2] = {}, LeakY[2] = {};
		bool Foam[NumPoints * 2] = {}; // every point and the middle of the way to the next
		static void FoamAt(int I, double& X, double& Y);
		int At = -1;             // the leak he tapes
		double Miss = 0;
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		int SideOf = 0, BotAt = 0;
	};

	/** 9, tanks: too heavy to be pushed over the hump of the cradle at once: rocked until it rolls into its bed; then the strap and the fuel hose */
	class FRoll : public FGame
	{
	public:
		static constexpr double End = 26.5, Fit = 1.6, Slow = 6, Reach = 13, Radius = 6.5, Axis = -2.06, Snaps = 0.22, Plugs = 1.7;
		FRoll() : FGame(9, 3) {}
		double X = 0, VX = 0;
		double Goal = 9;
		bool bPushes = false;
		double Closes = 0;       // 0..1 the strap
		double HoseX = 0, HoseY = 0;
		bool bHose = false;      // the hose is in his hand
		static double Height(double X) { return -9 + 2.2 * (1 - std::cos(2 * Pi * (X + 27) / 18)); }
		/** Where the hose hangs, and the connector on the tank */
		double RestX() const { return Goal > 0 ? -12 : 12; }
		static constexpr double RestY = 5;
		double PlugX() const { return Goal - 3.3; }
		static constexpr double PlugY = Axis + 1.9;
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Rests = 0;
	};

	/** 10, engine: three screw jacks are cranked in turn; it slides off when one side runs ahead */
	class FJacks : public FGame
	{
	public:
		static constexpr double Rise = 7.5, PerTurn = 2.5, Creaks = 1.9, Slides = 3.1, CrankY = 5; // the last: the cranks are under the ring
		FJacks() : FGame(10, 3) {}
		double Angle[3] = {};    // the cranks, radians clockwise
		int Held = -1;
		double Lean = 0;         // the greatest difference between two neighbours
		static double JackX(int I) { return -17 + 17 * I; }
		double Raised(int I) const { return Done[I] * Rise; }
		virtual bool Hub(double& X, double& Y) const override { X = JackX(Held < 0 ? 0 : Held); Y = CrankY; return Held >= 0; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override {}
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Last = 0, Clicks = 0, Creak = 0;
	};

	/** 11, helm: the chip goes into its socket, its four corner legs are soldered; the old television comes on and its wave is laid on the one of the chip */
	class FTune : public FGame
	{
	public:
		static constexpr int Pads = 4, Tuned = 1 + Pads; // the pieces: the chip, its legs, the wave
		static constexpr double Fit = 0.055, HoldFor = 0.8, SocketY = 3, ChipFit = 1.2, PadFit = 2.7, Solders = 0.4;
		FTune() : FGame(11, Tuned + 1) {}
		double ChipX = 0, ChipY = 0;
		double Lifts = 0;        // s it stays up after it was pressed down askew
		double On = 0;           // 0..1 the television comes on
		double Knob[3] = {};     // 0..1: waves, height, shift
		double Goal[3] = {};
		int Held = -1;
		double Holds = 0;
		static double PadX(int I) { return I % 2 ? 8.2 : -8.2; }
		static double PadY(int I) { return SocketY + (I < 2 ? 4 : -4); }
		/** The pad under the hand that is not soldered yet, -1: none */
		int PadAt() const;
		bool IsSoldered() const { return First() >= Tuned; }
		static double KnobX(int I) { return I == 0 ? -18 : I == 1 ? 18 : 0; }
		static constexpr double KnobY = -14;
		/** Height of the wave (cm) at X from the screen's middle, for these knobs */
		static double Wave(const double* K, double X) { return (1.5 + 6.5 * K[1]) * std::sin(2 * Pi * ((1 + 2.4 * K[0]) * X / 40 + K[2])); }
		bool Matches(double Ease) const;
		virtual bool Hub(double& X, double& Y) const override { X = KnobX(Held < 0 ? 0 : Held); Y = KnobY; return Held >= 0; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double OffX = 0, OffY = 0, Last = 0, Ticks = 0;
	};

	/** 12, thrusters: three ignition leads go to the poles of their colours; then the switch, and the needle is kept in the green for a moment */
	class FIgnite : public FGame
	{
	public:
		static constexpr int Leads = 3;
		static constexpr double RestX = -15, PoleX = 1, Near = 4, Snaps = 1.4, LeverX = 20.5, LeverY = -9.5;
		static constexpr double GreenFrom = 0.55, GreenTo = 0.80, RedFrom = 0.88, HoldFor = 1.6;
		FIgnite() : FGame(12, Leads + 1) {}
		int Pole[Leads] = {};    // for each lead: which pole has its colour, from above
		double PlugX[Leads] = {}, PlugY[Leads] = {};
		int Held = -1;
		bool bOn = false;        // the switch
		double Gauge = 0;        // 0..1
		double Holds = 0;        // s the needle was in the green
		static double RowY(int I) { return 12 - 8.5 * I; }
		bool IsPlugged() const { return First() >= Leads; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		void PlugIn(int I);
		double Rate = 0, Roars = 0;
	};
}
