// Rocket Yard - G-205, G-223: the rules of the search at the X-ray. Plain C++, no engine headers (see Tactile/RYTaskRules.h).
//
// The guard's hand detector goes once from the chest over the waist to the legs. Contraband lies in one, two or all three of these pockets
// (as many as there are pieces). The prisoner covers it with his hand: he presses when the detector comes and keeps pressing until it has
// left. There are only two mistakes: the detector is over a pocket that is not covered (it beeps), and a hand that lies there too long (the
// guard sees it). The more pieces, the faster the detector and the shorter all of it; from three on it also feints.
// Whoever is searched for the first time learns it: before his first pocket the detector waits until he presses.
#pragma once

#include "Tactile/RYTaskRules.h"

#include <algorithm>

namespace RYSearch
{
	constexpr int Zones = 3; // chest, waist, legs
	enum EParam { PaPieces, PaWindow1, PaWindow3, PaCross1, PaCross3, PaLearns };
	enum EInput { InHide = 1, InShow = 2 };
	enum EEvent
	{
		EvEnter = 1, // A zone, B 1 = something is in it
		EvHide,      // A zone
		EvSaved,     // A zone
		EvCaught,    // A zone, B 0 not covered, 1 let go, 2 covered too long
		EvClear
	};
	/** Where the detector is on its way: zone Z lies from Z + EdgeIn to Z + EdgeOut, between them it touches nothing */
	constexpr double EdgeIn = 0.22, EdgeOut = 0.78;
	constexpr double StartAt = -0.55;
	/** Letting go this little before the detector has left does no harm */
	constexpr double LetGo = 0.15;
	/** Here it is on its way into a pocket for sure (a feint turns round before): from now on it is time to press */
	constexpr double CueAt = 0.04, FeintTo = 0.01;
	/** This part of the moment lies before the detector is in */
	constexpr double Before = 0.6;
	/** He may cover for as long as one pocket takes, and this much longer (one piece, three pieces) */
	constexpr double Spare1 = 0.8, Spare3 = 0.6;
	/** So long the detector waits for somebody who is still learning */
	constexpr double LearnWait = 8.0;

	class FLogic : public FRYTaskLogic
	{
	public:
		struct FKey { double At, Along; };
		struct FZone
		{
			double Cue = 0, Enter = 0, Leave = 0;
			bool bLoaded = false, bSaved = false, bTold = false;
		};

		FZone Zone[Zones];
		std::vector<FKey> Way;
		int Pieces = 1;
		double Window = 0.5, Cross = 1.0;
		double End = 0;
		bool bHeld = false, bHidden = false;
		double Most = 2.5;     // so long he may cover
		double Covered = 0;    // so long he has by now
		double Waited = 0;     // the detector has stood still for him
		bool bLearns = false;
		int CaughtAt = -1;
		double StoodAt = 0;

		/** The detector's own clock: it stands while it waits for him, and when it has found something */
		double Now() const { return (CaughtAt >= 0 ? StoodAt : Time()) - Waited; }
		double Along() const { return AlongAt(Now()); }
		double AlongAt(double T) const
		{
			for (size_t I = 1; I < Way.size(); ++I)
			{
				if (T < Way[I].At)
				{
					const double A = (T - Way[I - 1].At) / std::fmax(Way[I].At - Way[I - 1].At, 1e-6);
					return Way[I - 1].Along + (Way[I].Along - Way[I - 1].Along) * std::fmin(std::fmax(A, 0.0), 1.0);
				}
			}
			return Way.empty() ? StartAt : Way.back().Along;
		}
		/** The next pocket with something in it that the detector has not passed yet; -1 none */
		int Next() const
		{
			for (int Z = 0; Z < Zones; ++Z)
			{
				if (Zone[Z].bLoaded && !Zone[Z].bSaved) { return Z; }
			}
			return -1;
		}
		/** In which pocket piece I lies */
		int ZoneOf(int I) const
		{
			int Loaded[Zones], N = 0;
			for (int Z = 0; Z < Zones; ++Z) { if (Zone[Z].bLoaded) { Loaded[N++] = Z; } }
			return N > 0 ? Loaded[I % N] : 0;
		}
		/** 0 far from the next pocket with something in it .. 1 in it: what the detector's beep follows */
		double Near() const
		{
			const int Z = Next();
			if (Z < 0) { return 0; }
			const double Off = std::fabs(Along() - (Z + 0.5)) - (EdgeOut - EdgeIn) * 0.5;
			return 1.0 - std::fmin(std::fmax(Off / 1.2, 0.0), 1.0);
		}
		double Until(int Z) const { return Zone[Z].Enter + Window * (1.0 - Before); }
		/** It is time to press */
		bool IsCue() const { const int Z = Next(); return Z >= 0 && !bHidden && Now() >= Zone[Z].Cue; }
		/** 0 the detector is far away .. 1 it is time to press */
		double Coming() const
		{
			const int Z = Next();
			return Z < 0 ? 0 : std::fmin(std::fmax(1.0 - (Z + CueAt - Along()) / 0.55, 0.0), 1.0);
		}
		/** What is left of the time he may cover, 1 .. 0 */
		double Left() const { return std::fmin(std::fmax(1.0 - Covered / Most, 0.0), 1.0); }

		virtual void Bot(std::vector<FRYTaskInput>& Out) override
		{
			FRYTaskInput In;
			if (IsCue() && !bHeld) { In.Id = InHide; Out.push_back(In); }
			else if (bHeld && !bHidden) { In.Id = InShow; Out.push_back(In); }
		}

	protected:
		virtual void OnStart() override
		{
			Pieces = std::max(1, int(Param(PaPieces, 1) + 0.5));
			bLearns = Param(PaLearns, 0) > 0.5;
			const double Hard = std::fmin((Pieces - 1) * 0.5, 1.0) * (bLearns ? 0.4 : 1.0);
			Window = Param(PaWindow1, 0.55) + (Param(PaWindow3, 0.36) - Param(PaWindow1, 0.55)) * Hard;
			Cross = Param(PaCross1, 1.1) + (Param(PaCross3, 0.6) - Param(PaCross1, 1.1)) * Hard;
			const int Loaded = std::min(Pieces, int(Zones));
			for (int Left = Loaded; Left > 0;)
			{
				const int Z = Rng.Int(0, Zones - 1);
				if (!Zone[Z].bLoaded) { Zone[Z].bLoaded = true; --Left; }
			}
			Most = Window + Cross + Spare1 + (Spare3 - Spare1) * Hard;
			double T = 0.9;
			Way.push_back({ 0.0, StartAt });
			for (int Z = 0; Z < Zones; ++Z)
			{
				Way.push_back({ T, double(Z) - 0.1 });
				T += Rng.Range(0.20, 0.75);
				Way.push_back({ T, double(Z) - 0.1 });
				if (Pieces >= Zones && Rng.Unit() < 0.4) // a feint
				{
					Way.push_back({ T + 0.25, Z + FeintTo });
					Way.push_back({ T + 0.5, double(Z) - 0.1 });
					T += 0.5 + Rng.Range(0.15, 0.4);
					Way.push_back({ T, double(Z) - 0.1 });
				}
				T += 0.25;
				Zone[Z].Cue = T;
				Way.push_back({ T, Z + CueAt });
				T += Window * Before;
				Zone[Z].Enter = T;
				Way.push_back({ T, Z + EdgeIn });
				T += Cross;
				Zone[Z].Leave = T;
				Way.push_back({ T, Z + EdgeOut });
				T += 0.25;
			}
			Way.push_back({ T, Zones - 0.1 });
			End = T + 0.15;
		}

		virtual void OnStep() override
		{
			const int Z = Next();
			// Still learning: it stands before the first pocket until he presses
			const bool bFirst = bLearns && Z >= 0 && !AnySaved();
			if (bFirst && !bHidden && Waited < LearnWait && Now() - Dt >= Zone[Z].Cue) { Waited += Dt; }
			const double T = Now();
			for (int I = 0; I < Zones; ++I)
			{
				FZone& It = Zone[I];
				if (!It.bTold && T >= It.Enter)
				{
					It.bTold = true;
					Event(EvEnter, I, It.bLoaded ? 1 : 0);
				}
			}
			if (bHeld && Z >= 0 && !bFirst)
			{
				Covered += Dt;
				if (Covered > Most) { Caught(Z, 2); return; }
			}
			if (Z >= 0)
			{
				if (!bHidden && T > Until(Z)) { Caught(Z, 0); return; }
				if (bHidden && T >= Zone[Z].Leave)
				{
					bHidden = false; // the next pocket needs his hand anew
					Zone[Z].bSaved = true;
					Event(EvSaved, Z);
				}
			}
			if (T >= End)
			{
				Event(EvClear);
				Finish(1, Pieces);
			}
		}

		virtual void OnInput(const FRYTaskInput& In) override
		{
			const int Z = Next();
			if (In.Id == InHide)
			{
				if (bHeld) { return; }
				bHeld = true;
				Covered = 0;
				if (Z < 0) { return; }
				bHidden = true; // (after Until he is caught already)
				Event(EvHide, Z);
			}
			else if (In.Id == InShow)
			{
				bHeld = false;
				if (!bHidden || Z < 0) { return; }
				bHidden = false;
				if (Now() >= Zone[Z].Leave - LetGo)
				{
					Zone[Z].bSaved = true;
					Event(EvSaved, Z);
				}
				else if (Now() >= Zone[Z].Enter) { Caught(Z, 1); }
				// (let go again before it was there: he may still press once more in time)
			}
		}

	private:
		bool AnySaved() const { return Zone[0].bSaved || Zone[1].bSaved || Zone[2].bSaved; }
		void Caught(int Z, int Why)
		{
			StoodAt = Time();
			CaughtAt = Z;
			Event(EvCaught, Z, Why);
			Finish(2, 0);
		}
	};
}
