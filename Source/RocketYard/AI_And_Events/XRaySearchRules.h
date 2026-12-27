// Rocket Yard - G-224: the rules of the search at the X-ray. Plain C++, no engine headers (see Tactile/RYTaskRules.h).
//
// The guard's hand detector goes from the chest over the waist to the legs. What he carries lies in one, two or all three of these pockets;
// more than three pieces share them as bundles, so that there is only one thing to move in each. At a pocket with something in it one looks
// into it: the light of the detector goes slowly to and fro over it and follows the goods a little up and down; the prisoner takes them with
// the mouse and pulls them out of its way until it has gone. The light may lie on them for a moment, not longer.
// The first pocket he loses costs what was in it. The second one costs everything (and the third is not opened any more).
#pragma once

#include "Tactile/RYTaskRules.h"

#include <algorithm>

namespace RYSearch
{
	constexpr int Zones = 3; // chest, waist, legs
	enum EParam { PaPieces, PaSeconds, PaSpeed, PaFaster, PaAlarm, PaLearns };
	enum EInput { InGrab = 1, InAim = 2, InDrop = 3 }; // A, B: the hand, x100
	enum EEvent
	{
		EvOpen = 1, // A zone: one looks into it now
		EvGrab,
		EvTouch,    // the light has just come over it
		EvSaved,    // A zone
		EvCaught,   // A zone, B how many pockets he has lost by now
		EvClear
	};
	enum EPhase { PhWalk, PhOpen, PhScan, PhShut };

	/** The pocket from inside: X to the right, Y up, both from its middle */
	constexpr double HalfWide = 1.0, HalfHigh = 0.62;
	/** The detector's light */
	constexpr double LightR = 0.24;
	constexpr double StartAt = -0.55;
	/** Outside: from one pocket to the next */
	constexpr double WalkSeconds = 0.75;
	constexpr double OpenSeconds = 0.9, ShutSeconds = 0.55, LostSeconds = 1.25;
	/** So long the detector waits at the edge for somebody who has never done it */
	constexpr double LearnWait = 8.0;

	/** How big a bundle of N pieces is, and how fast (pocket halves a second) he can pull it */
	inline double SizeOf(int N) { return 0.13 + 0.025 * (std::min(N, 5) - 1); }
	inline double PullOf(int N) { return 1.9 - 0.18 * (std::min(N, 5) - 1); }

	class FLogic : public FRYTaskLogic
	{
	public:
		int Pieces = 1;
		int Loaded[Zones] = { 0, 0, 0 }; // so many pieces lie in it
		bool bLost[Zones] = { false, false, false };
		bool bDone[Zones] = { false, false, false };
		int Lost = 0;
		int Opened = 0;
		EPhase Phase = PhWalk;
		int Zone = 0;          // where the detector is, or goes to
		double In = 0;         // seconds of this phase
		double GoodsX = 0, GoodsY = 0;
		double HandX = 0, HandY = 0;
		double GripX = 0, GripY = 0;
		bool bHeld = false;
		double LightX = -1.4, LightY = 0;
		int Way = 1;
		double Alarm = 0;      // 0 .. 1: then he has it
		bool bTouches = false;
		bool bLearns = false;
		double Waited = 0;
		bool bTaken = false;   // he has pulled at something at least once

		double Size() const { return SizeOf(Loaded[Zone]); }
		/** One looks into a pocket */
		bool IsInside() const { return Phase != PhWalk; }
		double Speed() const { return Param(PaSpeed, 0.85) * std::pow(Param(PaFaster, 1.15), Opened - 1) * (bLearns ? 0.8 : 1.0); }
		double Seconds() const { return Param(PaSeconds, 5.5); }
		/** What is left of the search of this pocket, 1 .. 0 */
		double Left() const { return Phase == PhOpen ? 1.0 : Phase == PhScan ? std::fmin(std::fmax(1.0 - In / Seconds(), 0.0), 1.0) : 0.0; }
		/** Where the detector is on the body: zone Z from Z to Z + 1 */
		double Along() const
		{
			if (Phase != PhWalk) { return Zone + 0.5; }
			const double From = Zone == 0 ? StartAt : Zone - 0.5;
			return From + (Zone + 0.5 - From) * std::fmin(In / WalkSeconds, 1.0);
		}
		/** 0 far from the goods .. 1 on them: what its beep follows */
		double Near() const
		{
			if (Phase != PhScan) { return 0; }
			const double Off = Distance() - LightR - Size();
			return 1.0 - std::fmin(std::fmax(Off / 0.8, 0.0), 1.0);
		}
		double Distance() const { return std::hypot(GoodsX - LightX, GoodsY - LightY); }
		/** In which pocket piece I lies */
		int ZoneOf(int I) const
		{
			int At[Zones], N = 0;
			for (int Z = 0; Z < Zones; ++Z) { if (Loaded[Z] > 0) { At[N++] = Z; } }
			return N > 0 ? At[I % N] : 0;
		}

		/** A good hand: to the side the light is not on, and behind its back whenever it can */
		virtual void Bot(std::vector<FRYTaskInput>& Out) override
		{
			if (Phase != PhScan && Phase != PhOpen) { return; }
			FRYTaskInput I;
			if (!bHeld)
			{
				I.Id = InGrab;
				I.A = int16_t(GoodsX * 100); I.B = int16_t(GoodsY * 100);
				Out.push_back(I);
				return;
			}
			if (StepIndex >= BotNext) { Flee(BotX, BotY); BotNext = StepIndex + 15; } // it makes up its mind four times a second
			I.Id = InAim;
			I.A = int16_t((BotX + GripX) * 100); I.B = int16_t((BotY + GripY) * 100);
			Out.push_back(I);
		}
		/** Where a good hand would pull the goods */
		void Flee(double& X, double& Y) const
		{
			const double MaxX = HalfWide - Size(), MaxY = HalfHigh - Size();
			// over or under it: where there is more room; the side it is on stays until the other one is clearly better
			const double Side = LightY > 0.03 ? -1 : LightY < -0.03 ? 1 : (GoodsY >= LightY ? 1 : -1);
			const double Ahead = (GoodsX - LightX) * Way; // > 0: it comes towards them
			Y = Side * MaxY;
			X = Ahead > 0 && Ahead < 0.75 ? LightX - Way * 0.6 : GoodsX;
			X = std::fmin(std::fmax(X, -MaxX), MaxX);
			// not through the light: first to the other side, then past it
			if (Ahead > 0 && (GoodsY - LightY) * Side < LightR + Size() * 0.8) { X = GoodsX + Way * 0.3; X = std::fmin(std::fmax(X, -MaxX), MaxX); }
		}

	protected:
		virtual void OnStart() override
		{
			Pieces = std::max(1, int(Param(PaPieces, 1) + 0.5));
			bLearns = Param(PaLearns, 0) > 0.5;
			for (int Left = std::min(Pieces, int(Zones)); Left > 0;)
			{
				const int Z = Rng.Int(0, Zones - 1);
				if (Loaded[Z] == 0) { Loaded[Z] = 1; --Left; }
			}
			int N = 0, At[Zones];
			for (int Z = 0; Z < Zones; ++Z) { if (Loaded[Z]) { At[N++] = Z; } }
			for (int I = N; I < Pieces; ++I) { ++Loaded[At[I % N]]; }
			In = -0.5; // a breath
		}

		virtual void OnStep() override
		{
			In += Dt;
			switch (Phase)
			{
			case PhWalk:
				if (In < WalkSeconds) { return; }
				if (Loaded[Zone] == 0 || bDone[Zone]) { Next(); return; }
				Open();
				return;
			case PhOpen:
				Pull();
				LightX = -Way * (HalfWide + 0.42 - 0.12 * std::fmax(In, 0.0) / OpenSeconds);
				if (bLearns && Opened == 1 && !bTaken && Waited < LearnWait)
				{
					Waited += Dt;
					In = std::fmin(In, OpenSeconds * 0.5);
				}
				if (In >= OpenSeconds) { Phase = PhScan; In = 0; }
				return;
			case PhScan:
				Pull();
				Search();
				return;
			case PhShut:
				if (In >= (bLost[Zone] ? LostSeconds : ShutSeconds)) { Next(); }
				return;
			}
		}

		virtual void OnInput(const FRYTaskInput& I) override
		{
			const double X = std::fmin(std::fmax(I.A / 100.0, -HalfWide), HalfWide), Y = std::fmin(std::fmax(I.B / 100.0, -HalfHigh), HalfHigh);
			if (I.Id == InAim || I.Id == InGrab) { HandX = X; HandY = Y; }
			if (I.Id == InDrop) { bHeld = false; }
			else if (I.Id == InGrab && !bHeld && (Phase == PhOpen || Phase == PhScan) && std::hypot(HandX - GoodsX, HandY - GoodsY) < Size() + 0.12)
			{
				bHeld = bTaken = true;
				GripX = HandX - GoodsX;
				GripY = HandY - GoodsY;
				Event(EvGrab, Zone);
			}
		}

	private:
		double BotX = 0, BotY = 0;
		int BotNext = 0;
		void Next()
		{
			bDone[Zone] = true;
			if (Zone + 1 < Zones)
			{
				++Zone;
				Phase = PhWalk;
				In = 0;
				return;
			}
			Event(EvClear);
			Finish(1, Lost);
		}
		void Open()
		{
			++Opened;
			Phase = PhOpen;
			In = 0;
			Alarm = 0;
			bTouches = bHeld = false;
			Way = Rng.Unit() < 0.5 ? 1 : -1; // it comes in from the other side
			LightX = -Way * (HalfWide + 0.42);
			LightY = Rng.Range(-0.15, 0.15);
			GoodsX = Way * Rng.Range(0.0, 0.45);
			GoodsY = -(HalfHigh - Size()) * Rng.Range(0.55, 1.0); // they lie at the bottom
			Event(EvOpen, Zone);
		}
		void Pull()
		{
			if (!bHeld) { return; }
			const double MaxX = HalfWide - Size(), MaxY = HalfHigh - Size();
			const double X = std::fmin(std::fmax(HandX - GripX, -MaxX), MaxX), Y = std::fmin(std::fmax(HandY - GripY, -MaxY), MaxY);
			const double DX = X - GoodsX, DY = Y - GoodsY, Far = std::hypot(DX, DY), Most = PullOf(Loaded[Zone]) * Dt;
			const double K = Far > Most ? Most / Far : 1.0;
			GoodsX += DX * K;
			GoodsY += DY * K;
		}
		void Search()
		{
			LightX += Way * Speed() * Dt;
			const double Edge = HalfWide - LightR * 0.4;
			if (LightX * Way > Edge) { LightX = Way * Edge; Way = -Way; }
			// it feels where they are, but only slowly
			const double Seek = 0.30 * Dt, Most = 0.36, Off = GoodsY - LightY;
			LightY = std::fmin(std::fmax(LightY + std::fmin(std::fmax(Off, -Seek), Seek), -Most), Most);

			const bool bNow = Distance() < LightR + Size() * 0.7;
			if (bNow && !bTouches) { Event(EvTouch, Zone); }
			bTouches = bNow;
			const double Alarms = Param(PaAlarm, 0.8) * (bLearns ? 1.5 : 1.0);
			Alarm = std::fmax(0.0, Alarm + (bNow ? Dt / Alarms : -Dt * 0.12));
			if (Alarm >= 1.0)
			{
				bLost[Zone] = true;
				++Lost;
				Phase = PhShut;
				In = 0;
				bHeld = false;
				Event(EvCaught, Zone, Lost);
				if (Lost >= 2) { Finish(2, Lost); }
			}
			else if (In >= Seconds())
			{
				Phase = PhShut;
				In = 0;
				bHeld = bTouches = false;
				Event(EvSaved, Zone);
			}
		}
	};
}
