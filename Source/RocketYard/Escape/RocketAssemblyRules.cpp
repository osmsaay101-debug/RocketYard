// Rocket Yard - G-120: the rules of fitting a rocket part by hand. Plain C++, no engine headers.
#include "Escape/RocketAssemblyRules.h"

#include <algorithm>

namespace RYRocket
{

void BoltAt(int Stage, int I, double& X, double& Y)
{
	static const double At[Stages][NumBolts][2] =
	{
		{{-14, 14}, {14, 14}, {14, -14}, {-14, -14}},
		{{0, 16}, {16, 0}, {0, -16}, {-16, 0}},
		{{-16, 10}, {16, 10}, {9, -14}, {-9, -14}},
		{{-16, -12}, {-6, 13}, {6, -13}, {16, 12}}
	};
	const double* P = At[std::max(0, std::min(Stages - 1, Stage))][std::max(0, std::min(NumBolts - 1, I))];
	X = P[0];
	Y = P[1];
}

double SeamY(int Stage, double X)
{
	// every second stage has the plates upside down
	const double Side = Stage % 2 ? -1 : 1;
	const double U = std::max(0.0, std::min(1.0, (Side * X / SeamHalf + 1) / 2));
	return Side * (4.7 * std::sin(U * 8.4 + 0.3) + std::sin(U * 17 + 1.3)) * std::pow(std::max(0.0, std::sin(Pi * U)), 0.6);
}

void GaugeBand(int Stage, int Round, double& Lo, double& Hi)
{
	static const double Bands[Stages][GaugeRounds][2] =
	{
		{{0.62, 0.78}, {0.44, 0.58}},
		{{0.40, 0.54}, {0.68, 0.81}},
		{{0.66, 0.79}, {0.46, 0.57}},
		{{0.50, 0.61}, {0.71, 0.82}}
	};
	const double* B = Bands[std::max(0, std::min(Stages - 1, Stage))][std::max(0, std::min(GaugeRounds - 1, Round))];
	Lo = B[0];
	Hi = B[1];
}

// ---------------------------------------------------------------------------------------------------- the frame

void FLogic::OnStart()
{
	Stage = std::max(0, std::min(Stages - 1, int(Param(PaStage, 0) + 0.5)));
	Misses = 0;
	HX = HY = ToX = ToY = 0;
	AimLeft = 0;
	LetGo = 0;
	for (int I = 0; I < TasksInStage; ++I)
	{
		// without a word from the table the three of G-120
		const int Kind = int(Param(size_t(PaKind + I), 0) + 0.5) - 1;
		Kinds[I] = Kind >= 0 && Kind < NumTasks ? Kind : I;
	}
	Look = int(Param(PaLook, 0) + 0.5);
	const int First = std::max(0, std::min(TasksInStage - 1, int(Param(PaTasksDone, 0) + 0.5)));
	Last = std::max(First + 1, std::min(int(TasksInStage), int(Param(PaLast, TasksInStage) + 0.5)));
	bHelp = false;
	LastSetback = int(Param(PaSetback, 0) + 0.5);
	const double Defaults[3] = { HelpSpeed, HelpHeat, HelpBand };
	for (int I = 0; I < 3; ++I)
	{
		const double By = Param(PaHelpSpeed + I, 0);
		HelpBy[I] = By > 0 ? By : Defaults[I];
	}
	// all three boards have a state to draw from the start: what was done before, what is still to do (G-173: a stage without bolts has
	// them all in, one without a seam none that is open)
	const auto IsOver = [this, First](int Kind)
	{
		for (int I = First; I < TasksInStage; ++I)
		{
			if (Kinds[I] == Kind)
			{
				return false;
			}
		}
		return true;
	};
	LayBolts(IsOver(TaskBolts));
	LaySeam(IsOver(TaskSeam));
	Middle = -2;
	Board.reset();
	Round = 0;
	SetBand();
	Press = Pump = InGreen = Burst = Vent = 0;
	Begin(First);
	TakeKept();
	Slide = -1; // the view flies to the first board anyway
}

void FLogic::LayBolts(bool bDone)
{
	for (FBolt& B : Bolts)
	{
		B = FBolt();
		B.Rot = Rng.Range(0, Pi * 2);
		B.bDone = bDone;
	}
}

void FLogic::LaySeam(bool bDone)
{
	for (int I = 0; I < NumSeam; ++I)
	{
		Seam[I] = FSeamPoint();
		Seam[I].X = -SeamHalf + 2 * SeamHalf * I / (NumSeam - 1);
		Seam[I].Y = SeamY(Stage, Seam[I].X);
		Seam[I].Fill = bDone ? 1 : 0;
	}
}

void FLogic::LayMiddle()
{
	const auto IsMiddle = [this](int I) { return Kinds[I] == TaskSeam || IsBoardTask(Kinds[I]); };
	int At = -1;
	for (int I = Cur; I >= 0 && At < 0; --I) { At = IsMiddle(I) ? I : -1; }
	for (int I = Cur + 1; I < TasksInStage && At < 0; ++I) { At = IsMiddle(I) ? I : -1; }
	if (At == Middle)
	{
		return; // it lies there already
	}
	Middle = At;
	Board = MakeBoardTask(MiddleKind());
	if (Board)
	{
		for (int I = 0; I < Board->Num; ++I) { Board->Done[I] = Middle < Cur ? 1 : 0; }
		Board->Lay(Stage, Look);
	}
}

void FLogic::Begin(int Task)
{
	Cur = Task;
	DoneT = 0;
	Slide = 0;
	bDown = bAlt = bPumping = bTorch = bArc = false;
	LayMiddle();
	// the same task twice in one stage: a new one
	if (Kind() == TaskBolts && Bolts[0].bDone && Bolts[1].bDone && Bolts[2].bDone && Bolts[3].bDone) { LayBolts(false); }
	if (Kind() == TaskSeam && Seam[0].Fill >= 1) { LaySeam(false); }
	if (Kind() == TaskGauge)
	{
		Round = 0;
		InGreen = Press = Pump = 0;
		SetBand();
	}
	Held = -1;
	Speed = 0;
	Cut = WeldWork = 0;
	OffSeam = 99;
	TX = HX;
	TY = HY;
	BotAt = 0;
	BotN = 0;
	Event(EvTaskStart, Cur);
}

void FLogic::SetBand()
{
	GaugeBand(Stage, Round, Lo, Hi);
	if (bHelp)
	{
		Lo -= HelpBy[2];
		Hi = std::min(Hi + HelpBy[2], GaugeMax - 0.04); // never up to where it bursts
	}
}

void FLogic::SetHelp(bool bOn)
{
	if (bOn == bHelp || (bOn && MayHelp && !MayHelp()))
	{
		return;
	}
	bHelp = bOn;
	SetBand();
	LetGo = bOn ? 0 : HelpLetGo;
	if (!bOn)
	{
		// what was fine a moment ago is no mistake now: time to slow down, and the seam does not burn at once
		for (FBolt& B : Bolts)
		{
			B.Over = -HelpLetGo;
		}
		for (FSeamPoint& Q : Seam)
		{
			Q.Heat = std::min(Q.Heat, SeamBurns * 0.85);
		}
	}
	Event(EvHelp, bOn ? 1 : 0);
}

void FLogic::Keep(std::vector<uint8_t>& Out) const
{
	Out.clear();
	if (Outcome != 0 || DoneT > 0)
	{
		return; // the part is on, nothing is left over
	}
	// rounded down: it never comes back as more than it was, and full only if it is
	const auto Put = [&Out](double V) { Out.push_back(V >= 1 ? uint8_t(255) : uint8_t(std::max(0.0, std::min(254.0, std::floor(V * 255 + 1e-6))))); };
	if (HasBoard())
	{
		for (int I = 0; I < Board->Num; ++I) { Put(Board->Done[I]); }
	}
	else if (Kind() == TaskBolts)
	{
		for (const FBolt& B : Bolts) { Put(B.Share()); }
		for (const FBolt& B : Bolts) { Put(B.bStrip ? 1 : 0); }
	}
	else if (Kind() == TaskSeam)
	{
		for (const FSeamPoint& Q : Seam) { Put(Q.Fill); }
	}
	else
	{
		Out.push_back(uint8_t(Round));
		Put(InGreen / GaugeHold);
	}
	for (const uint8_t V : Out)
	{
		if (V != 0)
		{
			return;
		}
	}
	Out.clear();
}

void FLogic::TakeKept()
{
	if (int(Params.size()) != PaKept + KeptSize(Kind()))
	{
		return; // begun by nobody
	}
	const auto At = [this](int I) { return std::max(0.0, std::min(1.0, Param(size_t(PaKept + I), 0) / 255)); };
	if (HasBoard())
	{
		for (int I = 0; I < Board->Num; ++I) { Board->Done[I] = At(I); }
		if (Board->IsDone())
		{
			Board->Done[Board->Num - 1] = 0.9; // cannot be: there must be something left to do
		}
		Board->Follow();
	}
	else if (Kind() == TaskBolts)
	{
		bool bAll = true;
		for (int I = 0; I < NumBolts; ++I)
		{
			FBolt& B = Bolts[I];
			B.Prog = At(I) * BoltAngle;
			B.Rot += B.Prog;
			B.bDone = At(I) >= 1;
			B.bStrip = !B.bDone && At(NumBolts + I) >= 1;
			bAll = bAll && B.bDone;
		}
		if (bAll)
		{
			Bolts[NumBolts - 1].bDone = false; // cannot be: there must be something left to turn
			Bolts[NumBolts - 1].Prog = BoltAngle * 0.9;
		}
	}
	else if (Kind() == TaskSeam)
	{
		for (int I = 0; I < NumSeam; ++I)
		{
			Seam[I].Fill = At(I);
		}
	}
	else
	{
		Round = std::max(0, std::min(GaugeRounds - 1, int(Param(PaKept, 0) + 0.5)));
		InGreen = std::min(At(1), 0.98) * GaugeHold;
		SetBand();
	}
}

void FLogic::Setback()
{
	if (Outcome != 0 || DoneT > 0)
	{
		return;
	}
	bDown = bAlt = bPumping = bTorch = bArc = false; // it is knocked out of the hand: nothing is plugged in by letting go
	Held = -1;
	Speed = 0;
	double All = 0;
	if (HasBoard())
	{
		// what is fitted half stays only if the task knows halves
		for (int I = 0; I < Board->Num; ++I) { All += Board->Done[I]; }
		All /= 2;
		for (int I = 0; I < Board->Num; ++I)
		{
			const double Now = std::min(Board->Done[I], All);
			All -= Now;
			Board->Done[I] = Now;
		}
		Board->Follow();
	}
	else if (Kind() == TaskBolts)
	{
		// the first ones hold, the others spin out again
		for (const FBolt& B : Bolts) { All += B.Share(); }
		All /= 2;
		for (FBolt& B : Bolts)
		{
			const double Now = std::min(B.Share(), All);
			All -= Now;
			B.bDone = B.bDone && Now >= 1;
			B.Prog = Now * BoltAngle;
			B.Over = B.Back = 0;
			B.bStrip = false;
		}
	}
	else if (Kind() == TaskSeam)
	{
		for (const FSeamPoint& Q : Seam) { All += Q.Fill; }
		All /= 2;
		for (FSeamPoint& Q : Seam)
		{
			const double Now = std::min(Q.Fill, All);
			All -= Now;
			Q.Fill = Now;
			Q.Heat = std::min(Q.Heat, 0.5);
		}
	}
	else
	{
		All = (Round * GaugeHold + InGreen) / 2;
		Round = std::min(GaugeRounds - 1, int(All / GaugeHold));
		InGreen = All - Round * GaugeHold;
		SetBand();
	}
	Event(EvSetback, Cur);
}

void FLogic::Solved()
{
	if (DoneT > 0 || Outcome != 0)
	{
		return;
	}
	DoneT = 0.001;
	bDown = bAlt = bPumping = bTorch = bArc = false;
	Held = -1;
	Event(EvTaskDone, Cur);
	Event(EvWork, WorkClank);
}

void FLogic::OnInput(const FRYTaskInput& In)
{
	// a little more than the board: no real hand is further out
	const double X = std::max(-60.0, std::min(60.0, In.A / 100.0)), Y = std::max(-45.0, std::min(45.0, In.B / 100.0));
	switch (In.Id)
	{
	case InAim:
		ToX = X;
		ToY = Y;
		AimLeft = 2;
		break;
	case InDown:
	case InUp:
		HX = ToX = X;
		HY = ToY = Y;
		AimLeft = 0;
		SetButton(In.Id == InDown);
		break;
	case InAltDown:
	case InAltUp:
		HX = ToX = X;
		HY = ToY = Y;
		AimLeft = 0;
		if (In.Id == InAltUp || (CanPlay() && !bAlt))
		{
			bAlt = In.Id == InAltDown;
			if (HasBoard())
			{
				Board->Button(*this, true, bAlt);
			}
		}
		break;
	case InHelp:
		SetHelp(In.A != 0);
		break;
	case InSetback:
		if (In.A > LastSetback)
		{
			LastSetback = In.A;
			Setback();
		}
		break;
	default:
		break;
	}
}

void FLogic::SetButton(bool bOn)
{
	if (!bOn)
	{
		bDown = bPumping = bTorch = false;
		Held = -1;
		if (HasBoard())
		{
			Board->Button(*this, false, false);
		}
		return;
	}
	if (!CanPlay() || bDown)
	{
		return;
	}
	bDown = true;
	if (HasBoard())
	{
		Board->Button(*this, false, true);
	}
	else if (Kind() == TaskBolts)
	{
		double Best = BoltReach;
		for (int I = 0; I < NumBolts; ++I)
		{
			double X, Y;
			BoltAt(Stage, I, X, Y);
			const double D = std::hypot(HX - X, HY - Y);
			if (!Bolts[I].bDone && D < Best)
			{
				Best = D;
				Held = I;
				SpannerAngle = std::atan2(HY - Y, HX - X);
			}
		}
		Speed = 0;
		if (Held >= 0)
		{
			Event(EvBoltGrab, Held);
		}
	}
	else if (Kind() == TaskSeam)
	{
		bTorch = Cut <= 0;
	}
	else
	{
		bPumping = Burst <= 0 && Vent <= 0;
	}
}

void FLogic::OnStep()
{
	if (AimLeft > 0)
	{
		HX += (ToX - HX) / AimLeft;
		HY += (ToY - HY) / AimLeft;
		--AimLeft;
	}
	LetGo = std::max(0.0, LetGo - Dt);
	const bool bOn = Slide < 0 && DoneT <= 0;
	StepBolts(bOn && Kind() == TaskBolts);
	StepSeam(bOn && Kind() == TaskSeam);
	StepGauge(bOn && Kind() == TaskGauge);
	if (bOn && HasBoard())
	{
		Board->Step(*this);
		if (Board->IsDone())
		{
			Solved();
		}
	}
	if (Slide >= 0)
	{
		Slide += Dt / 0.6;
		if (Slide >= 1)
		{
			Slide = -1;
			Event(EvSlideEnd, Cur);
		}
	}
	else if (DoneT > 0)
	{
		DoneT += Dt;
		if (DoneT > 0.95)
		{
			if (Cur + 1 >= Last)
			{
				Finish(1, Misses);
			}
			else
			{
				Begin(Cur + 1);
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the three tasks

void FLogic::StepBolts(bool bOn)
{
	if (!bOn || Held < 0)
	{
		Speed *= 0.9;
		return;
	}
	const int I = Held;
	FBolt& B = Bolts[I];
	double X, Y;
	BoltAt(Stage, I, X, Y);
	const double A = std::atan2(HY - Y, HX - X);
	double D = std::remainder(SpannerAngle - A, 2 * Pi); // clockwise is in
	SpannerAngle = A;
	if (std::hypot(HX - X, HY - Y) < 1.3)
	{
		D = 0; // too close to the middle to have a direction
	}
	Speed += (D / Dt - Speed) * std::min(1.0, Dt * 11);
	const double Tick0 = std::floor(B.Rot / (Pi / 4));
	B.Rot += D;
	const bool bTick = std::floor(B.Rot / (Pi / 4)) != Tick0;
	if (B.bStrip)
	{
		if (D < 0)
		{
			B.Back -= D;
			B.Prog = std::max(0.0, B.Prog + D);
			if (B.Back > 4.4 || B.Prog <= 0)
			{
				B.bStrip = false;
				B.Over = 0;
				Event(EvBoltFixed, I);
			}
		}
		return;
	}
	B.Prog = std::max(0.0, B.Prog + D);
	if (bTick && D > 0)
	{
		Event(EvBoltTick, I);
	}
	B.Over = Speed > MaxSpeed() ? B.Over + Dt : std::max(0.0, B.Over - Dt * 2);
	if (B.Over > 0.13)
	{
		B.bStrip = true;
		B.Back = 0;
		Freeze(0.06);
		Miss();
		Event(EvBoltStrip, I);
	}
	else if (B.Prog >= BoltAngle)
	{
		B.Prog = BoltAngle;
		B.bDone = true;
		Held = -1;
		Freeze(0.06);
		Event(EvWork, WorkClank);
		Event(EvBoltTight, I);
		for (const FBolt& Other : Bolts)
		{
			if (!Other.bDone)
			{
				return;
			}
		}
		Solved();
	}
}

void FLogic::StepSeam(bool bOn)
{
	const double K = std::min(1.0, Dt * 18);
	TX += (HX - TX) * K;
	TY += (HY - TY) * K;
	Cut = std::max(0.0, Cut - Dt);
	const double Burns = BurnHeat();
	const bool bWas = bArc;
	bArc = bOn && bTorch && Cut <= 0;
	OffSeam = 99;
	for (FSeamPoint& Q : Seam)
	{
		const double D = std::hypot(Q.X - TX, Q.Y - TY);
		OffSeam = std::min(OffSeam, D);
		Q.Heat = std::max(0.0, Q.Heat - Dt * 0.42);
		Q.Hole = std::max(0.0, Q.Hole - Dt);
		if (bArc && D < SeamReach && Q.Hole <= 0)
		{
			const double W = 1 - D / SeamReach * 0.6;
			Q.Fill = std::min(1.0, Q.Fill + Dt * 5.2 * W);
			Q.Heat = std::min(Burns + 0.18, Q.Heat + Dt * 2.5 * W);
		}
	}
	if (!bArc)
	{
		WeldWork = 0;
		return;
	}
	if (!bWas)
	{
		Event(EvArc);
	}
	WeldWork -= Dt;
	if (WeldWork <= 0)
	{
		WeldWork = 0.8;
		Event(EvWork, WorkWeld);
	}
	int Burnt = -1;
	bool bClosed = true;
	for (int I = 0; I < NumSeam && Burnt < 0; ++I)
	{
		if (Seam[I].Heat > Burns && Seam[I].Hole <= 0)
		{
			Burnt = I;
		}
	}
	if (Burnt >= 0)
	{
		for (int I = std::max(0, Burnt - 3); I <= std::min(NumSeam - 1, Burnt + 3); ++I)
		{
			Seam[I].Fill = 0;
			Seam[I].Heat = 0.55;
			Seam[I].Hole = 0.9;
		}
		bTorch = bArc = false;
		Cut = 0.55;
		Freeze(0.06);
		Miss();
		Event(EvBurn, Burnt);
	}
	for (const FSeamPoint& Q : Seam)
	{
		bClosed = bClosed && Q.Fill >= 1;
	}
	if (bClosed)
	{
		Event(EvWelded);
		Event(EvWork, WorkSpark);
		Solved();
	}
}

void FLogic::StepGauge(bool bOn)
{
	static const double Leak[Stages] = {0.05, 0.06, 0.075, 0.09};
	if (!bOn)
	{
		return; // before its turn and after it the needle stands still
	}
	if (bPumping)
	{
		const double Was = std::fmod(Pump, 1.0);
		Pump += Dt * 2.3;
		const double Now = std::fmod(Pump, 1.0);
		if (Now < 0.5)
		{
			Press += Dt * 2.3 * 2 * 0.062 * (1 + Press * 0.5);
		}
		if (Now < Was || Pump <= Dt * 2.3)
		{
			Event(EvStroke);
			Event(EvWork, WorkPump);
		}
	}
	else
	{
		Pump = 0;
	}
	if (Press > GaugeMax)
	{
		bPumping = false;
		Burst = 1.1;
		InGreen *= 0.5;
		Freeze(0.07);
		Miss();
		Event(EvBurst);
		Event(EvWork, WorkHiss);
	}
	if (Burst > 0 || Vent > 0)
	{
		Burst = std::max(0.0, Burst - Dt);
		Vent = std::max(0.0, Vent - Dt);
		Press = std::max(0.0, Press - Dt * 1.1);
		return;
	}
	if (!bPumping)
	{
		Press = std::max(0.0, Press - Dt * Leak[Stage]);
	}
	if (!IsGreen())
	{
		return;
	}
	InGreen += Dt;
	if (InGreen < GaugeHold)
	{
		return;
	}
	if (Round + 1 < GaugeRounds)
	{
		++Round;
		SetBand();
		InGreen = 0;
		Vent = 0.55;
		bPumping = false;
		Event(EvRound, Round);
		Event(EvWork, WorkHiss);
	}
	else
	{
		Event(EvHeld);
		Solved();
	}
}

// ---------------------------------------------------------------------------------------------------- the bot (tests)

void FLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	const auto Do = [&Out](int Id, double X, double Y)
	{
		FRYTaskInput In;
		In.Id = uint8_t(Id);
		In.A = int16_t(std::floor(X * 100 + 0.5));
		In.B = int16_t(std::floor(Y * 100 + 0.5));
		Out.push_back(In);
	};
	if (!CanPlay())
	{
		return;
	}
	++BotN;
	if (HasBoard())
	{
		FBotHand Hand;
		Hand.X = HX;
		Hand.Y = HY;
		Board->Bot(*this, Hand);
		if (Hand.bLeft != bDown) { Do(Hand.bLeft ? InDown : InUp, HX, HY); }
		if (Hand.bRight != bAlt) { Do(Hand.bRight ? InAltDown : InAltUp, HX, HY); }
		if (BotN % 3 == 0) { Do(InAim, Hand.X, Hand.Y); }
		return;
	}
	if (Kind() == TaskBolts)
	{
		int I = Held;
		for (int N = 0; N < NumBolts && I < 0; ++N) { I = Bolts[N].bDone ? -1 : N; }
		if (I < 0 || (Held < 0 && bDown)) { Do(InUp, HX, HY); return; }
		double X, Y;
		BoltAt(Stage, I, X, Y);
		if (Held < 0) { BotAt = 0; Do(InDown, X + 5, Y); return; }
		if (BotN % 3 == 0)
		{
			// with the lever held as fast as a bare hand would strip it
			BotAt += (Bolts[I].bStrip ? 6.0 : bHelp ? -12.0 : -6.0) * 3 * Dt;
			Do(InAim, X + std::cos(BotAt) * 5, Y + std::sin(BotAt) * 5);
		}
	}
	else if (Kind() == TaskSeam)
	{
		if (bDown && !bTorch) { Do(InUp, HX, HY); return; }
		if (!bDown)
		{
			int First = 0;
			while (First < NumSeam - 1 && Seam[First].Fill >= 1) { ++First; }
			BotAt = First;
			const FSeamPoint& Q = Seam[First];
			if (Cut <= 0 && Q.Hole <= 0 && std::hypot(Q.X - TX, Q.Y - TY) < 0.5) { Do(InDown, Q.X, Q.Y); }
			else if (BotN % 6 == 0) { Do(InAim, Q.X, Q.Y); }
			return;
		}
		// along the groove, about 7 cm a second, never ahead of the bead
		const int I = std::min(NumSeam - 2, int(BotAt));
		const double Len = std::hypot(Seam[I + 1].X - Seam[I].X, Seam[I + 1].Y - Seam[I].Y);
		if (Seam[I].Fill > 0.8) { BotAt = std::min(double(NumSeam - 1), BotAt + 7.2 * Dt / Len); }
		if (BotAt >= NumSeam - 1 && Seam[NumSeam - 1].Fill >= 1) { Do(InUp, HX, HY); return; } // a gap is left behind
		if (BotN % 6 == 0)
		{
			const double T = BotAt - I;
			Do(InAim, Seam[I].X + (Seam[I + 1].X - Seam[I].X) * T, Seam[I].Y + (Seam[I + 1].Y - Seam[I].Y) * T);
		}
	}
	else if (BotN % 6 == 0)
	{
		const double Mid = (Lo + Hi) / 2;
		if (!bDown && Burst <= 0 && Vent <= 0 && Press < Mid) { Do(InDown, 0, 0); }
		else if (bDown && (!bPumping || Press > Mid)) { Do(InUp, 0, 0); }
	}
}

}
