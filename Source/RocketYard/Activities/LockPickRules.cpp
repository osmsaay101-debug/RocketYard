// Rocket Yard - G-22 / G-120: the rules of picking the cell lock. Plain C++, no engine headers.
#include "Activities/LockPickRules.h"

#include <algorithm>

namespace RYLockPick
{

int FLogic::NumSet() const
{
	int N = 0;
	for (const FPin& P : Pins) { N += P.bSet ? 1 : 0; }
	return N;
}

void FLogic::OnStart()
{
	for (FPin& P : Pins)
	{
		P = FPin();
		P.Len = Rng.Int(42, 70);
		P.Ok = Rest - P.Len - Shear;
		P.Pace = Rng.Range(SlowPin, FastPin);
	}
	Ten = TenV = 0;
	bTension = bHold = bLock = false;
	Active = -1;
	Miss = 0;
	BotAt = 0;
}

void FLogic::OnInput(const FRYTaskInput& In)
{
	switch (In.Id)
	{
	case InTension:
		bTension = In.A != 0;
		break;
	case InPress:
		bHold = true;
		bLock = false;
		Active = In.A >= 0 && In.A < NumPins && !Pins[In.A].bSet ? In.A : -1;
		if (Active >= 0)
		{
			// the pick's tip already held the pin up a little
			const double D = std::max(-PickReach, std::min(PickReach, In.B / 100.0));
			Pins[Active].L = std::max(Pins[Active].L, Bump(D));
			Pins[Active].V = 0;
		}
		break;
	case InRelease:
	{
		if (!bHold) { break; }
		bHold = false;
		const int I = Active;
		Active = -1;
		if (I < 0 || bLock || In.A != 0 || !IsNear(I)) { break; }
		FPin& P = Pins[I];
		P.bSet = true;
		P.SetAt = StepIndex;
		P.L = P.Ok;
		P.V = 0;
		const int N = NumSet();
		Event(EvSet, I, N);
		Freeze(0.035);
		if (N == NumPins)
		{
			Event(EvOpen, 0, Miss);
			Finish(1, N);
		}
		break;
	}
	default:
		break;
	}
}

void FLogic::Strike(int I)
{
	FPin& P = Pins[I];
	bLock = true;
	++Miss;
	P.V = -160;
	FPin* Last = nullptr;
	for (FPin& Other : Pins)
	{
		Last = Other.bSet && (!Last || Other.SetAt > Last->SetAt) ? &Other : Last;
	}
	if (Last)
	{
		Last->bSet = false; // it drops, OnStep lets it fall
	}
	Event(EvStrike, I, Miss, P.L);
	Freeze(0.06);
	if (Miss >= MaxMiss)
	{
		bHold = bTension = false;
		Event(EvBreak, I, NumSet(), P.L);
		Freeze(0.12);
		Finish(2, NumSet());
	}
}

void FLogic::OnStep()
{
	TenV += (((bTension ? 1 : 0) - Ten) * 260 - TenV * 20) * Dt;
	Ten += TenV * Dt;
	for (int I = 0; I < NumPins && Outcome == 0; ++I)
	{
		FPin& P = Pins[I];
		if (P.bSet) { continue; }
		if (IsPushed(I))
		{
			P.L += (IsNear(I) ? NearPace : P.Pace) * Dt;
			P.V = 0;
			if ((Ten < 0.5 && P.L > 13) || P.L > P.Ok + Near + Past) { Strike(I); }
		}
		else
		{
			P.V -= 1100 * Dt;
			P.L += P.V * Dt;
			if (P.L < 0)
			{
				P.L = 0;
				P.V = P.V < -40 ? -P.V * 0.28 : 0;
			}
		}
	}
}

void FLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	const auto Do = [&Out](int Id, int A) { FRYTaskInput In; In.Id = uint8_t(Id); In.A = int16_t(A); Out.push_back(In); };
	if (!bTension)
	{
		Do(InTension, 1);
		BotAt = StepIndex + 30;
		return;
	}
	if (bHold)
	{
		if (bLock || Active < 0 || (IsNear(Active) && Pins[Active].L >= Pins[Active].Ok - 0.5))
		{
			Do(InRelease, 0);
			BotAt = StepIndex + 24; // the hand moves on to the next pin
		}
		return;
	}
	if (StepIndex >= BotAt && Ten > 0.8)
	{
		for (int I = 0; I < NumPins; ++I)
		{
			if (!Pins[I].bSet) { Do(InPress, I); return; }
		}
	}
}
}
