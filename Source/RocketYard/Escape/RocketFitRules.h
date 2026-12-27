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
	enum EKnock { KnHammer, KnWood, KnClick, KnRatchet, KnHiss, KnWet, KnPop, KnThud, KnTin, KnSqueak, NumKnocks };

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
		virtual void Tally(int& Of, int& Is) const { Of = Num; Is = First(); }
		void Keep(std::vector<uint8_t>& Out) const;
		/** Something in his hand made a noise a moment ago */
		bool IsLoud() const { return Noisy > 0; }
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
		void Knock(int Kind, double X, double Y) { Event(EvKnock, Kind, X, Y); if (Kind != KnClick && Kind != KnWet) { Noisy = 0.3; } }
		void Slip(int Word, double X, double Y) { Event(EvSlip, Word, X, Y); Noisy = 0.4; }

		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void TakeHand(const FRYTaskInput& In);
		double Noisy = 0, LastX = 0, LastY = 0;
	};

	std::unique_ptr<FGame> MakeGame(int Number);

	/** What is kept of a game (Keep) loses the last thing that was done; the pipes stay as they are */
	void Setback(int Number, std::vector<uint8_t>& Kept);

	inline double Clamp(double V, double Lo, double Hi) { return V < Lo ? Lo : V > Hi ? Hi : V; }
	/** -Pi..Pi */
	inline double Wrap(double A) { return A - 2 * Pi * std::floor((A + Pi) / (2 * Pi)); }

	/** 1, legs: the left hand presses the shock absorber's rod up against its spring; while its hole lies on the tube's the right one drives the pin */
	class FSpring : public FGame
	{
	public:
		static constexpr int Strikes = 3;
		static constexpr double Rest = -7, Fit = 0.6;
		FSpring() : FGame(1, 3) {}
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

	/** 2, tail sheets: air under the sheet runs away from the palm that is pressed on it; out with it through the open gap in the frame */
	class FBlister : public FGame
	{
	public:
		static constexpr double SideX = 26, SideY = 13, Palm = 8, GateHalf = 5.5;
		FBlister() : FGame(2, 4) {}
		double X = 0, Y = 0, VX = 0, VY = 0;
		int Gate[4] = {};        // for each blister: 0 right, 1 left, 2 top
		double Popped = 9;       // s since the last one was out
		static void GateAt(int G, double& GX, double& GY) { GX = G == 0 ? SideX : G == 1 ? -SideX : 0; GY = G == 2 ? SideY : 0; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Work() override;
	private:
		void Next();
		double StartX[4] = {}, StartY[4] = {}, Side = 0;
	};

	/** 3, sill: two wooden wedges lift the beam to its mark; the longer the hammer is drawn back the harder it falls. Right button: a wedge comes out a little */
	class FWedge : public FGame
	{
	public:
		static constexpr double Fit = 0.5, DrawTime = 0.8, WedgeX = 17;
		FWedge() : FGame(3, 3) {}
		double End[2] = {};      // how far each end of the beam is above its mark
		double Drawn = 0;        // 0..1 how far the hammer is back
		double Swing = 9;        // s since the last blow
		int Side = 0;            // the wedge at his hand
		double Rests = 0;        // s it lies level
		static double Lift(double InDrawn) { return 0.5 + 3.0 * InDrawn; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Start[3][2] = {};
	};

	/** 4, hull sheets: the springy sheet is pulled across the ribs and hooked to each */
	class FStretch : public FGame
	{
	public:
		static constexpr double From = -29, Window = 2.4, Tears = 5, Level = 3.2;
		FStretch() : FGame(4, 4) {}
		double Edge = From + 1.5; // the sheet's free edge
		double Sheet = 0;         // how far his hand is above its middle
		static double RibAt(int I) { return -15 + 14 * I; }
		double Held() const { const int I = First(); return I == 0 ? From + 1.5 : RibAt(I - 1) + 0.6; }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override { Edge = Held(); }
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Off = 0, Phase = 0;
	};

	/** 5, nose: three rings hang on a rope and swing; let down one upon the other */
	class FLower : public FGame
	{
	public:
		static constexpr double Ring = 8, Bottom = -15, Top = 9.5, Fit = 1.7, Pull = 3.2;
		FLower() : FGame(5, 3) {}
		double Hook = 0;         // where the rope runs over the beam
		double X = 0, VX = 0;    // the load
		double Y = Top;          // its underside
		bool bGoesDown = false;
		double Ground() const { return Bottom + Ring * First(); }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Work() override;
	private:
		double Gust = 0;
	};

	/** 6, portholes: each glass has three uneven teeth and goes in one way only: turned until they lie over the notches, then pressed home */
	class FPorthole : public FGame
	{
	public:
		static constexpr double Fit = 6, Seat = 0.55; // degrees, s
		FPorthole() : FGame(6, 3) {}
		double Angle[3] = {};    // degrees, 0 = it fits
		double In[3] = {};       // 0..1 pressed in
		int Held = -1;
		static double SeatX(int I) { return -20 + 20 * I; }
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
		FLeak() : FGame(8, 3) {}
		double LeakX[3] = {}, LeakY[3] = {};
		bool Foam[NumPoints * 2] = {}; // every point and the middle of the way to the next
		static void FoamAt(int I, double& X, double& Y);
		int At = -1;             // the leak he tapes
		double Miss = 0;
		virtual void Tally(int& Of, int& Is) const override;
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		int SideOf = 0, BotAt = 0;
	};

	/** 9, tanks: too heavy to be pushed over the humps of the cradle at once: rocked until it rolls over, strapped down where it belongs */
	class FRoll : public FGame
	{
	public:
		static constexpr double End = 26.5, Fit = 1.4, Slow = 5, Reach = 13;
		FRoll() : FGame(9, 3) {}
		double X = 0, VX = 0, Turned = 0;
		double Goal[3] = {}, From[3] = {};
		bool bPushes = false;
		static double Height(double X) { return -9 + 2.2 * (1 - std::cos(2 * Pi * (X + 27) / 18)); }
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		void Next();
	};

	/** 10, engine: three screw jacks are cranked in turn; it slides off when one side runs ahead */
	class FJacks : public FGame
	{
	public:
		static constexpr double Rise = 7.5, PerTurn = 2.5, Creaks = 1.9, Slides = 3.1, CrankY = -14;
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

	/** 11, helm: the knobs of the old television until its wave lies on the one of the chip */
	class FTune : public FGame
	{
	public:
		static constexpr double Fit = 0.055, HoldFor = 0.8;
		FTune() : FGame(11, 3) {}
		double Knob[3] = {};     // 0..1: waves, height, shift
		double Goal[3][3] = {};
		int Held = -1;
		double Holds = 0;
		/** So many knobs matter in this round */
		static int KnobsOf(int Round) { return Round >= 2 ? 3 : 2; }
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
		double Start[3] = {}, Last = 0, Ticks = 0;
	};

	/** 12, thrusters: the nozzle is aimed and puffs rings of smoke at tins on a line */
	class FPuff : public FGame
	{
	public:
		static constexpr double FromX = -24, FromY = -10, Length = 13, Line = 17, String = 11.5, Full = 1.0, Bursts = 1.9, Hits = 4;
		static constexpr int MaxRings = 4;
		FPuff() : FGame(12, 5) {}
		struct FRing { double X = 0, Y = 0, VX = 0, VY = 0, Age = -1; }; // Age < 0: none
		FRing Rings[MaxRings];
		double Angle = 0.4;      // radians, 0 = to the right
		double Steam = 0;        // s it has been building up
		double Sway[5] = {}, Speeds[5] = {}, Amp[5] = {}; // of the tins (radians)
		static double CanX(int I) { return -2 + 8 * I; }
		void CanAt(int I, double& X, double& Y) const { X = CanX(I) + String * std::sin(Sway[I]); Y = Line - String * std::cos(Sway[I]); }
		virtual void Tally(int& Of, int& Is) const override;
		virtual void BotHand(FBotHand& Hand) override;
	protected:
		virtual void Lay() override;
		virtual void Button(bool bRightOne, bool bOn) override;
		virtual void Work() override;
	private:
		double Shift[5] = {};
		static double Force(double InSteam) { return 45 + 65 * Clamp(InSteam / Full, 0, 1); }
	};
}
