// Rocket Yard - G-163: opening a fish. The rules; AFishSurgery and its view draw them.
// The belly is 20 long (X -10 at the gills' side .. +10) and 2 x HalfWidth wide, whatever the fish; +Y is towards whoever cuts.
// First the scalpel is drawn along the belly's line: steadily and not beside it, else it slips. Then the organs lie on top of each other;
// one after the other is taken hold of and pushed aside, or pulled over the edge and thrown away. Gems lie at the bottom and are picked up once nothing lies on them.
// The green gall must not be touched: it bursts, the eyes are full of it, and one of several gems is gone.
#pragma once

#include "Tactile/RYTaskRules.h"
#include <utility>

namespace RYSurgery
{
	constexpr double HalfLength = 10;
	constexpr double CutFrom = -9.4, CutTo = 9.4;
	constexpr double CutPace = 13;      // the blade goes no faster than this (per second)
	constexpr double MostAhead = 5.0;   // G-184: forgiving for curved bellies (e.g. Puffer)
	constexpr double MostBeside = 2.6;  // G-184: forgiving lateral tolerance for curved bellies
	constexpr double StartReach = 2.8;  // G-184: easy to catch the start of the cut line
	constexpr double GemReach = 1.35;
	constexpr double HandX = 15.5, HandY = 9.4; // how far the hand goes
	constexpr double LeastSide = 4.7;   // G-166: so far to the side an organ can lie, however narrow the belly is: half over its edge
	constexpr int MostOrgans = 16;
	constexpr int MostGems = 8;

	enum EOrgan { Liver, Heart, Gut, Stomach, Bladder, Roe, Kidney, Gall, NumOrgans };

	/** Half length and half width of each */
	inline double SizeX(int Kind) { const double S[NumOrgans] = { 3.7, 1.75, 3.9, 3.1, 3.4, 3.1, 2.7, 1.25 }; return S[Kind]; }
	inline double SizeY(int Kind) { const double S[NumOrgans] = { 2.3, 1.6, 2.4, 2.1, 1.7, 1.6, 1.3, 1.15 }; return S[Kind]; }

	/** Params: half width of the belly, how big the organs are (1 a fish, less in a shark: more of them), pairs of them (1 or 2), gems, then the kind of each gem */
	enum EParam { PaWidth, PaOrganSize, PaSets, PaGems, PaFirstGem };

	/** A, B: where the hand is, x100 */
	enum EInput { InPress = 1, InMove = 2, InRelease = 3 };

	enum EEvent
	{
		EvBegun = 1,  // the first cut: the fish is spoiled from here on
		EvSlip = 2,   // A, B: where
		EvOpen = 3,
		EvGrab = 4,   // A: organ
		EvOut = 5,    // A: organ: over the edge
		EvLayDown = 6, // A: organ, let go inside
		EvGem = 7,    // A: gem
		EvBurst = 8,  // A: the gall, B: the gem that is lost (-1 none)
		EvDone = 9    // A: gems he has
	};

	struct FOrgan
	{
		int Kind = 0;
		double X = 0, Y = 0, Turn = 0; // Turn in radians
		double RX = 1, RY = 1;
		int Layer = 0;                 // a higher one lies on top
		bool bOut = false;
		bool Covers(double PX, double PY, double Grow = 1.0) const
		{
			const double DX = PX - X, DY = PY - Y, C = std::cos(Turn), S = std::sin(Turn);
			const double U = (DX * C + DY * S) / (RX * Grow), V = (DY * C - DX * S) / (RY * Grow);
			return U * U + V * V <= 1.0;
		}
	};

	struct FGem
	{
		int Kind = 0;
		double X = 0, Y = 0, Turn = 0;
		bool bTaken = false;
		bool bLost = false;
		bool IsThere() const { return !bTaken && !bLost; }
	};

	/** Outcome 1: nothing is left in it. Grade = gems he got */
	class FLogic : public FRYTaskLogic
	{
	public:
		double HalfWidth = 4;
		// the cut
		double Cut = CutFrom;
		bool bCutting = false;
		bool bBegun = false;
		bool bOpen = false;
		int Slips = 0;
		// the inside
		std::vector<FOrgan> Organs;
		std::vector<FGem> Gems;
		int Held = -1;
		bool bBurst = false;
		double HX = 0, HY = 0; // the hand

		/** The belly's line: nearly straight */
		double Line(double X) const { return WaveA * std::sin(X * 0.42 + PhaseA) + WaveB * std::sin(X * 0.95 + PhaseB); }
		int NumTaken() const { int N = 0; for (const FGem& G : Gems) { N += G.bTaken ? 1 : 0; } return N; }
		int NumLeft() const { int N = 0; for (const FGem& G : Gems) { N += G.IsThere() ? 1 : 0; } return N; }
		/** Organs that still have to come out; the gall may stay */
		int NumInside() const { int N = 0; for (const FOrgan& O : Organs) { N += !O.bOut && O.Kind != Gall ? 1 : 0; } return N; }
		bool IsBare(const FGem& G) const
		{
			for (const FOrgan& O : Organs)
			{
				if (!O.bOut && O.Covers(G.X, G.Y, Hides())) { return false; }
			}
			return true;
		}
		/** G-166: an organ hides what lies under this much of it: less of it in a narrow belly, where there is little room beside it */
		double Hides() const { return HalfWidth < 3.4 ? 0.7 : 0.85; }
		bool IsInside(double X, double Y) const { return Sq(X / (HalfLength + 0.8)) + Sq(Y / std::fmax(HalfWidth + 0.8, LeastSide)) <= 1.0; }
		/** The one under the hand that would be taken hold of; -1 none */
		int OrganAt(double X, double Y) const
		{
			int Found = -1;
			for (int I = 0; I < int(Organs.size()); ++I)
			{
				if (!Organs[I].bOut && Organs[I].Covers(X, Y) && (Found < 0 || Organs[I].Layer > Organs[Found].Layer)) { Found = I; }
			}
			return Found;
		}
		int GemAt(double X, double Y) const
		{
			int Found = -1;
			double Best = GemReach * GemReach;
			for (int I = 0; I < int(Gems.size()); ++I)
			{
				const double D = Sq(Gems[I].X - X) + Sq(Gems[I].Y - Y);
				if (Gems[I].IsThere() && D <= Best && IsBare(Gems[I])) { Best = D; Found = I; }
			}
			return Found;
		}

	protected:
		virtual void OnStart() override
		{
			HalfWidth = std::fmin(std::fmax(Param(PaWidth, 4), 2.6), 6.0);
			WaveA = Rng.Range(0.25, 0.55); WaveB = Rng.Range(0.1, 0.25);
			PhaseA = Rng.Range(0, 6.28); PhaseB = Rng.Range(0, 6.28);
			PlaceOrgans();
			PlaceGems();
		}

		virtual void OnStep() override
		{
			if (!bCutting) { return; }
			if (HX - Cut > MostAhead || std::fabs(HY - Line(HX)) > MostBeside)
			{
				Slip();
				return;
			}
			Cut = std::fmax(Cut, std::fmin(HX, Cut + CutPace * Dt));
			if (!bBegun && Cut > CutFrom + 0.6)
			{
				bBegun = true;
				Event(EvBegun);
			}
			if (Cut >= CutTo)
			{
				bCutting = false;
				bOpen = true;
				Event(EvOpen);
			}
		}

		virtual void OnInput(const FRYTaskInput& In) override
		{
			HX = std::fmin(std::fmax(In.A / 100.0, -HandX), HandX);
			HY = std::fmin(std::fmax(In.B / 100.0, -HandY), HandY);
			if (In.Id == InPress) { Press(); }
			else if (In.Id == InRelease) { Release(); }
			else if (In.Id == InMove && Held >= 0) { Drag(); }
		}

	private:
		double WaveA = 0, WaveB = 0, PhaseA = 0, PhaseB = 0;
		double GrabX = 0, GrabY = 0;
		int Top = 0;

		static double Sq(double V) { return V * V; }

		void Slip()
		{
			bCutting = false;
			++Slips;
			Event(EvSlip, HX, HY);
		}

		void Press()
		{
			if (!bOpen)
			{
				bCutting = Sq(HX - Cut) + Sq(HY - Line(Cut)) <= StartReach * StartReach;
				return;
			}
			Held = -1;
			const int G = GemAt(HX, HY);
			if (G >= 0)
			{
				Gems[G].bTaken = true;
				Event(EvGem, G);
				Check();
				return;
			}
			const int O = OrganAt(HX, HY);
			if (O < 0) { return; }
			if (Organs[O].Kind == Gall)
			{
				Burst(O);
				return;
			}
			Held = O;
			GrabX = Organs[O].X - HX;
			GrabY = Organs[O].Y - HY;
			Organs[O].Layer = ++Top;
			Event(EvGrab, O);
		}

		void Drag()
		{
			FOrgan& O = Organs[Held];
			O.X = HX + GrabX;
			O.Y = HY + GrabY;
			// It is out as soon as its middle is over the edge; it stays in the hand until he lets go
			if (!O.bOut && !IsInside(O.X, O.Y))
			{
				O.bOut = true;
				Event(EvOut, Held);
				Check();
			}
		}

		void Release()
		{
			bCutting = false;
			if (Held >= 0)
			{
				Drag();
				if (!Organs[Held].bOut) { Event(EvLayDown, Held); }
				Held = -1;
			}
		}

		void Burst(int O)
		{
			Organs[O].bOut = bBurst = true;
			int Lost = -1;
			if (NumLeft() > 1)
			{
				int Skip = Rng.Int(0, NumLeft() - 1);
				for (int I = 0; I < int(Gems.size()) && Lost < 0; ++I)
				{
					if (Gems[I].IsThere() && Skip-- == 0) { Lost = I; }
				}
				Gems[Lost].bLost = true;
			}
			Event(EvBurst, O, Lost);
			Freeze(0.12);
		}

		void Check()
		{
			if (Outcome == 0 && (Gems.empty() ? NumInside() == 0 : NumLeft() == 0))
			{
				Event(EvDone, NumTaken());
				Finish(1, NumTaken());
			}
		}

		void PlaceOrgans()
		{
			Organs.clear();
			std::vector<int> Kinds;
			const int Sets = int(std::fmin(std::fmax(Param(PaSets, 1), 1), 2));
			for (int I = 0; I < Sets; ++I)
			{
				for (int K : { int(Liver), int(Gut), int(Stomach), int(Bladder), int(Roe), int(Heart), int(Kidney) }) { Kinds.push_back(K); }
			}
			for (int I = int(Kinds.size()) - 1; I > 0; --I) { std::swap(Kinds[I], Kinds[Rng.Int(0, I)]); }
			const double Size = std::fmin(std::fmax(Param(PaOrganSize, 1), 0.4), 1.2) * std::fmin(1.0, HalfWidth / 3.4);
			const int Num = int(Kinds.size());
			// Along the belly one beside the other and in two rounds, so that everything lies on something else
			for (int I = 0; I < Num; ++I)
			{
				const double Along = std::fmod((I + 0.5) * 2.0 / Num, 1.0);
				Add(Kinds[I], -7.2 + 14.4 * Along + Rng.Range(-0.8, 0.8), Rng.Range(-0.32, 0.32) * HalfWidth, Rng.Range(-0.6, 0.6), Size);
			}
			for (int I = 0; I < Sets; ++I)
			{
				const double Side = Rng.Unit() < 0.5 ? -1 : 1;
				Add(Gall, Sets == 1 ? Rng.Range(-5, 5) : Rng.Range(1.5, 7) * (I ? 1 : -1), Side * Rng.Range(0.2, 0.5) * HalfWidth, Rng.Range(-1, 1), std::fmax(Size, 0.75));
			}
		}

		void Add(int Kind, double X, double Y, double Turn, double Size)
		{
			FOrgan O;
			O.Kind = Kind; O.X = X; O.Y = Y; O.Turn = Turn;
			O.RX = SizeX(Kind) * Size; O.RY = SizeY(Kind) * Size;
			O.Layer = ++Top;
			Organs.push_back(O);
		}

		void PlaceGems()
		{
			Gems.clear();
			const int Num = int(std::fmin(std::fmax(Param(PaGems, 0), 0), MostGems));
			for (int I = 0; I < Num; ++I)
			{
				FGem G;
				G.Kind = int(Param(size_t(PaFirstGem + I), 0));
				G.Turn = Rng.Range(0, 6.28);
				// Under something that can be pulled away, not under the gall, and apart from the others
				for (int Try = 0; Try < 80; ++Try)
				{
					G.X = Rng.Range(-7.4, 7.4);
					G.Y = Rng.Range(-0.5, 0.5) * HalfWidth;
					bool bCovered = false, bGood = true;
					for (const FOrgan& O : Organs)
					{
						if (O.Kind == Gall) { bGood = bGood && !O.Covers(G.X, G.Y, 1.7); }
						else { bCovered = bCovered || O.Covers(G.X, G.Y, 0.7); }
					}
					for (const FGem& Other : Gems) { bGood = bGood && Sq(Other.X - G.X) + Sq(Other.Y - G.Y) > (Try < 40 ? 6.0 : 2.5); }
					if (bGood && (bCovered || Try > 60)) { break; }
				}
				Gems.push_back(G);
			}
		}
	};
}
