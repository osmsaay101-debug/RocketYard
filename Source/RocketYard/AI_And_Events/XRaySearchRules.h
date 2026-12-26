// Rocket Yard - G-205: the rules of the search at the X-ray. Plain C++, no engine headers (see Tactile/RYTaskRules.h).
//
// The guard's hand detector goes once from the chest over the waist to the legs. Contraband lies in one, two or all three of these pockets
// (as many as there are pieces). In the short moment in which the detector enters a pocket with something in it the prisoner presses and
// keeps pressing until it has left again. Too early: his hand moves for nothing, the second time the guard sees it. Too late, or let go too
// soon: it beeps, and that is that. The more pieces, the faster the detector and the shorter the moment; from three on it also feints.
#pragma once

#include "Tactile/RYTaskRules.h"

#include <algorithm>

namespace RYSearch
{
	constexpr int Zones = 3; // chest, waist, legs
	enum EParam { PaPieces, PaWindow1, PaWindow3, PaCross1, PaCross3 };
	enum EInput { InHide = 1, InShow = 2 };
	enum EEvent
	{
		EvEnter = 1, // A zone, B 1 = something is in it
		EvHide,      // A zone
		EvEarly,     // A zone, B how often so far
		EvSaved,     // A zone
		EvCaught,    // A zone, B 0 too late, 1 let go, 2 moved for nothing twice
		EvClear
	};
	/** Where the detector is on its way: zone Z lies from Z + EdgeIn to Z + EdgeOut, between them it touches nothing */
	constexpr double EdgeIn = 0.22, EdgeOut = 0.78;
	constexpr double StartAt = -0.55;
	/** The hand that moved for nothing rests this long */
	constexpr double Rest = 0.5;
	/** Letting go this little before the detector has left does no harm */
	constexpr double LetGo = 0.10;
	/** This part of the moment lies before the detector is in */
	constexpr double Before = 0.42;
	constexpr int MostEarly = 2;

	class FLogic : public FRYTaskLogic
	{
	public:
		struct FKey { double At, Along; };
		struct FZone
		{
			double Enter = 0, Leave = 0;
			bool bLoaded = false, bSaved = false, bTold = false;
		};

		FZone Zone[Zones];
		std::vector<FKey> Way;
		int Pieces = 1;
		double Window = 0.5, Cross = 1.0;
		double End = 0;
		bool bHeld = false, bHidden = false;
		int Early = 0;
		double RestUntil = 0;
		int CaughtAt = -1;

		double Along() const { return AlongAt(Time()); }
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
		double From(int Z) const { return Zone[Z].Enter - Window * Before; }
		double Until(int Z) const { return Zone[Z].Enter + Window * (1.0 - Before); }

		virtual void Bot(std::vector<FRYTaskInput>& Out) override
		{
			const int Z = Next();
			FRYTaskInput In;
			if (Z >= 0 && !bHeld && Time() >= Zone[Z].Enter - 0.02) { In.Id = InHide; Out.push_back(In); }
			else if (bHeld && !bHidden) { In.Id = InShow; Out.push_back(In); }
		}

	protected:
		virtual void OnStart() override
		{
			Pieces = std::max(1, int(Param(PaPieces, 1) + 0.5));
			const double Hard = std::fmin((Pieces - 1) * 0.5, 1.0);
			Window = Param(PaWindow1, 0.55) + (Param(PaWindow3, 0.36) - Param(PaWindow1, 0.55)) * Hard;
			Cross = Param(PaCross1, 1.1) + (Param(PaCross3, 0.6) - Param(PaCross1, 1.1)) * Hard;
			const int Loaded = std::min(Pieces, int(Zones));
			for (int Left = Loaded; Left > 0;)
			{
				const int Z = Rng.Int(0, Zones - 1);
				if (!Zone[Z].bLoaded) { Zone[Z].bLoaded = true; --Left; }
			}
			const double Reach = 0.30 + Cross * 0.18; // from where it waits to the pocket's edge
			double T = 0.9;
			Way.push_back({ 0.0, StartAt });
			for (int Z = 0; Z < Zones; ++Z)
			{
				Way.push_back({ T, double(Z) - 0.1 });
				T += Rng.Range(0.20, 0.75);
				Way.push_back({ T, double(Z) - 0.1 });
				if (Pieces >= Zones && Rng.Unit() < 0.4) // a feint
				{
					Way.push_back({ T + Reach * 0.6, Z + 0.08 });
					Way.push_back({ T + Reach * 1.3, double(Z) - 0.1 });
					T += Reach * 1.3 + Rng.Range(0.15, 0.4);
					Way.push_back({ T, double(Z) - 0.1 });
				}
				T += Reach;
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
			const double Now = Time();
			for (int Z = 0; Z < Zones; ++Z)
			{
				FZone& It = Zone[Z];
				if (!It.bTold && Now >= It.Enter)
				{
					It.bTold = true;
					Event(EvEnter, Z, It.bLoaded ? 1 : 0);
				}
			}
			const int Z = Next();
			if (Z >= 0)
			{
				if (!bHidden && Now > Until(Z)) { Caught(Z, 0); return; }
				if (bHidden && Now >= Zone[Z].Leave)
				{
					bHidden = false;
					Zone[Z].bSaved = true;
					Event(EvSaved, Z);
				}
			}
			if (Now >= End)
			{
				Event(EvClear);
				Finish(1, Pieces);
			}
		}

		virtual void OnInput(const FRYTaskInput& In) override
		{
			const double Now = Time();
			const int Z = Next();
			if (In.Id == InHide)
			{
				if (bHeld || Now < RestUntil) { return; }
				bHeld = true;
				if (Z < 0) { return; }
				if (Now >= From(Z)) // (after Until he is caught already)
				{
					bHidden = true;
					Event(EvHide, Z);
					return;
				}
				++Early;
				RestUntil = Now + Rest;
				Event(EvEarly, Z, Early);
				if (Early >= MostEarly) { Caught(Z, 2); }
			}
			else if (In.Id == InShow)
			{
				bHeld = false;
				if (!bHidden || Z < 0) { return; }
				bHidden = false;
				if (Now >= Zone[Z].Leave - LetGo)
				{
					Zone[Z].bSaved = true;
					Event(EvSaved, Z);
				}
				else if (Now >= Zone[Z].Enter) { Caught(Z, 1); }
				// (let go again before it was there: he may still press once more in time)
			}
		}

	private:
		void Caught(int Z, int Why)
		{
			CaughtAt = Z;
			Event(EvCaught, Z, Why);
			Finish(2, 0);
		}
	};
}
