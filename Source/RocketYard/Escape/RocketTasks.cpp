// Rocket Yard - G-173: the rules of the tasks on the middle board of the rig. Plain C++, no engine headers.
#include "Escape/RocketTasks.h"

#include "Escape/RocketAssemblyRules.h"

#include <algorithm>
#include <cstring>

namespace RYRocket
{

static const char* const TaskNames[NumTasks] = { "Bolts", "Seam", "Gauge", "Rivets", "Panel", "Sand", "Hoist", "Valves", "Straps", "Cables", "Spark" };

const char* TaskName(int Kind)
{
	return Kind >= 0 && Kind < NumTasks ? TaskNames[Kind] : nullptr;
}

int TaskByName(const char* Name)
{
	for (int I = 0; Name && I < NumTasks; ++I)
	{
		if (std::strcmp(Name, TaskNames[I]) == 0)
		{
			return I;
		}
	}
	return -1;
}

std::unique_ptr<FBoardTask> MakeBoardTask(int Kind)
{
	switch (Kind)
	{
	case TaskRivets: return std::unique_ptr<FBoardTask>(new FRivets());
	case TaskPanel: return std::unique_ptr<FBoardTask>(new FPanel());
	case TaskSand: return std::unique_ptr<FBoardTask>(new FSand());
	case TaskHoist: return std::unique_ptr<FBoardTask>(new FHoist());
	case TaskValves: return std::unique_ptr<FBoardTask>(new FValves());
	case TaskStraps: return std::unique_ptr<FBoardTask>(new FStraps());
	case TaskCables: return std::unique_ptr<FBoardTask>(new FCables());
	case TaskSpark: return std::unique_ptr<FBoardTask>(new FSpark());
	default: return nullptr;
	}
}

static double Clamp(double V, double Lo, double Hi)
{
	return std::max(Lo, std::min(Hi, V));
}

/** The same numbers for the same board, on every machine */
static FRYRng BoardRng(int Kind, int Stage, int Look)
{
	FRYRng Rng;
	Rng.Seed(uint32_t(Kind * 1009 + Stage * 131 + Look * 7 + 1));
	return Rng;
}

bool FBoardTask::IsDone() const
{
	return First() >= Num;
}

int FBoardTask::First() const
{
	int I = 0;
	while (I < Num && Done[I] >= 1) { ++I; }
	return I;
}

// ---------------------------------------------------------------------------------------------------- rivets

void FRivets::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskRivets, Stage, Look);
	const double Side = (Stage + Look) % 2 ? -1 : 1;
	for (int I = 0; I < NumRivets; ++I)
	{
		X[I] = (I - (NumRivets - 1) * 0.5) * 9.6;
		Y[I] = (I % 2 ? 4.2 : -4.2) * Side;
		Period[I] = Rng.Range(0.54, 0.72);
	}
	Follow();
}

void FRivets::Follow()
{
	for (double& D : Done)
	{
		D = std::floor(D * Blows + 0.1) / Blows; // whole blows only; what is kept is rounded down a little
	}
	On = -1;
	Since = Stun = 0;
	Rang = 9;
}

int FRivets::Near(double AtX, double AtY) const
{
	int Best = -1;
	double Nearest = Reach;
	for (int I = 0; I < NumRivets; ++I)
	{
		const double D = std::hypot(AtX - X[I], AtY - Y[I]);
		if (Done[I] < 1 && D < Nearest)
		{
			Nearest = D;
			Best = I;
		}
	}
	return Best;
}

double FRivets::Lift() const
{
	if (On < 0)
	{
		return 1;
	}
	const double T = Clamp(Since / Period[On], 0, 1);
	return 4 * T * (1 - T);
}

void FRivets::Blow(FLogic& By, int I)
{
	Done[I] = double(Hits(I) + 1) / Blows;
	Since = Rang = 0;
	By.Tell(EvPound, I, Done[I]);
	By.Tell(EvWork, WorkTap);
	if (Done[I] >= 1)
	{
		On = -1;
		By.Hold(0.05);
		By.Tell(EvPiece, I);
	}
}

void FRivets::Button(FLogic& By, bool bRight, bool bOn)
{
	if (bRight || !bOn || Stun > 0)
	{
		return;
	}
	if (On >= 0)
	{
		if (Since < 0.14)
		{
			return; // the same blow: a finger that shook
		}
		if (std::abs(Since - Period[On]) <= Window * By.Ease())
		{
			Blow(By, On);
			return;
		}
		// it met the hammer on its way
		const int I = On;
		Done[I] = std::max(1, Hits(I) - 1) / double(Blows);
		On = -1;
		Stun = 0.5;
		Rang = 0;
		By.Slip(I);
		return;
	}
	const int I = Near(By.HX, By.HY);
	if (I < 0)
	{
		return;
	}
	On = I;
	Since = Rang = 0;
	if (Hits(I) == 0)
	{
		Blow(By, I);
	}
	else
	{
		By.Tell(EvPound, I, Done[I]); // only sets the hammer bouncing
	}
}

void FRivets::Step(FLogic& By)
{
	Stun = std::max(0.0, Stun - FLogic::Dt);
	Rang += FLogic::Dt;
	if (On < 0)
	{
		return;
	}
	Since += FLogic::Dt;
	if (Since > Period[On] + Window * By.Ease() || std::hypot(By.HX - X[On], By.HY - Y[On]) > Reach * 1.5)
	{
		On = -1; // the beat is lost, the rivet stays as it is
	}
}

void FRivets::Bot(const FLogic& By, FBotHand& Hand)
{
	const int I = On >= 0 ? On : First();
	if (I >= NumRivets)
	{
		return;
	}
	Hand.X = X[I];
	Hand.Y = Y[I];
	Hand.bLeft = On >= 0 ? Since >= Period[I] - FLogic::Dt : Stun <= 0 && std::hypot(By.HX - X[I], By.HY - Y[I]) < 1;
	if (By.bDown)
	{
		Hand.bLeft = false; // up again right after each blow
	}
}

// ---------------------------------------------------------------------------------------------------- the panel

void FPanel::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskPanel, Stage, Look);
	for (int I = 0; I < Pegs; ++I)
	{
		// one edge always hangs clearly lower than the other
		const double Low = Rng.Range(-9.0, -7.5), High = Low + Rng.Range(3.5, 5.0);
		const bool bLeftLow = ((I + Look) % 2) == 0;
		Start[I][0] = bLeftLow ? Low : High;
		Start[I][1] = bLeftLow ? High : Low;
	}
	Follow();
}

void FPanel::Follow()
{
	const int I = First();
	for (int J = 0; J < Pegs; ++J)
	{
		Done[J] = J < I ? 1 : 0;
	}
	for (int S = 0; S < 2; ++S)
	{
		Edge[S] = I < Pegs ? Start[I][S] : 0;
		bGrip[S] = false;
	}
	Fits = Speed = Over = 0;
}

bool FPanel::FitsNow(double Ease) const
{
	return std::abs(Edge[0]) <= Fit * Ease && std::abs(Edge[1]) <= Fit * Ease;
}

void FPanel::Button(FLogic& By, bool bRight, bool bOn)
{
	bool& Grip = bGrip[bRight ? 1 : 0];
	if (bOn && !Grip)
	{
		By.Tell(EvGrab, bRight ? 1 : 0);
		if (!bGrip[0] && !bGrip[1])
		{
			LastY = By.HY; // from wherever the first hand takes hold
		}
	}
	Grip = bOn;
}

void FPanel::Step(FLogic& By)
{
	const double DY = By.HY - LastY;
	LastY = By.HY;
	const int I = First();
	if (I >= Pegs)
	{
		return;
	}
	Speed += (std::abs(DY) / FLogic::Dt - Speed) * std::min(1.0, FLogic::Dt * 11);
	const bool bAny = bGrip[0] || bGrip[1];
	for (int S = 0; S < 2; ++S)
	{
		if (bGrip[S])
		{
			Edge[S] = Clamp(Edge[S] + DY * Gear, Start[I][S], 8);
		}
		else
		{
			Edge[S] = std::max(Start[I][S], Edge[S] - FLogic::Dt * 1.2 / By.Ease()); // its own weight
		}
	}
	Over = bAny && Speed > MaxSpeed * By.Ease() ? Over + FLogic::Dt : 0;
	if (Over > 0.1)
	{
		// it knocks against the frame and drops out of the hands
		for (int S = 0; S < 2; ++S)
		{
			Edge[S] = Start[I][S];
			bGrip[S] = false;
		}
		Fits = Over = Speed = 0;
		By.Slip(I);
		return;
	}
	if (bGrip[0] && bGrip[1] && FitsNow(By.Ease()))
	{
		Fits += FLogic::Dt;
	}
	else
	{
		Fits = std::max(0.0, Fits - FLogic::Dt * 2);
	}
	if (Fits >= HoldFor)
	{
		Done[I] = 1;
		By.Hold(0.06);
		By.Tell(EvPiece, I);
		By.Tell(EvWork, WorkClank);
		Follow();
	}
}

void FPanel::Bot(const FLogic& By, FBotHand& Hand)
{
	const int I = First();
	if (I >= Pegs)
	{
		return;
	}
	// the lower edge up to the other one, then both together
	const int Low = Edge[0] < Edge[1] ? 0 : 1;
	const bool bLevel = std::abs(Edge[0] - Edge[1]) < 0.35 || (bGrip[0] && bGrip[1]);
	const bool bReady = bGrip[0] || bGrip[1] || std::abs(By.HY) < 1;
	Hand.bLeft = bReady && (bLevel || Low == 0);
	Hand.bRight = bReady && (bLevel || Low == 1);
	const bool bHeld = bGrip[0] == Hand.bLeft && bGrip[1] == Hand.bRight;
	if ((By.bDown && !bGrip[0]) || (By.bAlt && !bGrip[1]))
	{
		Hand.bLeft = Hand.bRight = false; // it dropped out of the hands: they let go before they grip again
		return;
	}
	const double Need = bLevel ? -(Edge[0] + Edge[1]) * 0.5 : Edge[1 - Low] - Edge[Low];
	if (!bGrip[0] && !bGrip[1])
	{
		Hand.Y = 0;
	}
	else if (bHeld)
	{
		Hand.Y = By.HY + Clamp(Need / Gear, -1.5, 1.5);
	}
	Hand.X = 0;
}

// ---------------------------------------------------------------------------------------------------- rust and the patch

void FSand::Lay(int Stage, int Look)
{
	// the rust lies in three fields; the cells nearest to them are the ones to rub
	FRYRng Rng = BoardRng(TaskSand, Stage, Look);
	double FX[3], FY[3];
	for (int F = 0; F < 3; ++F)
	{
		FX[F] = (F - 1) * 16.5 + Rng.Range(-3.5, 3.5);
		FY[F] = Rng.Range(-8.5, 8.5);
	}
	struct FCell { double X, Y, D; };
	std::vector<FCell> All;
	for (int J = 0; J < Down; ++J)
	{
		for (int I = 0; I < Across; ++I)
		{
			FCell C;
			C.X = (I - (Across - 1) * 0.5) * StepX;
			C.Y = (J - (Down - 1) * 0.5) * StepY;
			C.D = 1e9;
			for (int F = 0; F < 3; ++F)
			{
				C.D = std::min(C.D, std::hypot(C.X - FX[F], C.Y - FY[F]));
			}
			C.X += Rng.Range(-0.7, 0.7);
			C.Y += Rng.Range(-0.7, 0.7);
			All.push_back(C);
		}
	}
	std::stable_sort(All.begin(), All.end(), [](const FCell& A, const FCell& B) { return A.D < B.D; });
	for (int I = 0; I < Cells; ++I)
	{
		X[I] = All[I].X;
		Y[I] = All[I].Y;
	}
	// the hole is under the rust, not at its rim
	const int Hole = Rng.Int(0, 3);
	HoleX = Clamp(X[Hole], -20, 20);
	HoleY = Clamp(Y[Hole], -9, 9);
	Follow();
}

void FSand::Follow()
{
	Torn = Speed = Over = Rubbed = NextWork = 0;
	bRubs = false;
	bWasClean = IsClean();
	if (!bWasClean)
	{
		Done[Cells] = 0;
	}
}

void FSand::Button(FLogic& By, bool bRight, bool bOn)
{
	if (bRight || !bOn || !IsClean() || Done[Cells] >= 1)
	{
		return;
	}
	if (std::hypot(By.HX - HoleX, By.HY - HoleY) <= PatchReach * By.Ease())
	{
		Done[Cells] = 1;
		By.Hold(0.06);
		By.Tell(EvPiece, Cells);
		By.Tell(EvWork, WorkClank);
	}
	else
	{
		By.Tell(EvOff, Cells);
	}
}

void FSand::Step(FLogic& By)
{
	const double D = std::hypot(By.HX - LastX, By.HY - LastY);
	LastX = By.HX;
	LastY = By.HY;
	Torn = std::max(0.0, Torn - FLogic::Dt);
	Speed += (D / FLogic::Dt - Speed) * std::min(1.0, FLogic::Dt * 11);
	NextWork -= FLogic::Dt;
	bRubs = By.bDown && Torn <= 0 && !IsClean() && Speed > 8;
	if (!bRubs)
	{
		Over = 0;
		return;
	}
	Over = Speed > MaxSpeed * By.Ease() ? Over + FLogic::Dt : 0;
	if (Over > 0.16)
	{
		Torn = 0.9;
		Over = 0;
		bRubs = false;
		By.Slip(First());
		return;
	}
	bool bAny = false;
	for (int I = 0; I < Cells; ++I)
	{
		const double Off = std::hypot(X[I] - By.HX, Y[I] - By.HY);
		if (Done[I] < 1 && Off < Reach)
		{
			bAny = true;
			Done[I] = std::min(1.0, Done[I] + D / Rub * (1 - 0.45 * Off / Reach));
			if (Done[I] > 0.97)
			{
				Done[I] = 1;
			}
		}
	}
	Rubbed += D;
	if (Rubbed > 15)
	{
		Rubbed = 0;
		By.Tell(EvTick, bAny ? 1 : 0, Speed / MaxSpeed);
	}
	if (bAny && NextWork <= 0)
	{
		NextWork = 0.8;
		By.Tell(EvWork, WorkScrape);
	}
	if (IsClean() && !bWasClean)
	{
		bWasClean = true;
		bRubs = false;
		By.Tell(EvPhase, 1);
	}
}

void FSand::Bot(const FLogic& By, FBotHand& Hand)
{
	if (IsClean())
	{
		Hand.X = HoleX;
		Hand.Y = HoleY;
		Hand.bLeft = !By.bDown && std::hypot(By.HX - HoleX, By.HY - HoleY) < 1;
		return;
	}
	// to and fro over the nearest rusty place
	int Best = First();
	double Nearest = 1e9;
	for (int I = 0; I < Cells; ++I)
	{
		const double Off = std::hypot(X[I] - By.HX, Y[I] - By.HY);
		if (Done[I] < 1 && Off < Nearest)
		{
			Nearest = Off;
			Best = I;
		}
	}
	const double Side = (By.StepIndex / 6) % 2 ? 3.2 : -3.2;
	const double ToX = X[Best] + Side, ToY = Y[Best] + Side * 0.4;
	const double Far = std::hypot(ToX - By.HX, ToY - By.HY), Go = std::min(1.0, 7.0 / std::max(0.01, Far));
	Hand.X = By.HX + (ToX - By.HX) * Go;
	Hand.Y = By.HY + (ToY - By.HY) * Go;
	Hand.bLeft = Torn <= 0;
}

// ---------------------------------------------------------------------------------------------------- the hoist

void FHoist::Lay(int Stage, int Look)
{
	Follow();
}

void FHoist::Follow()
{
	for (FArm& A : Arms)
	{
		A = FArm();
	}
	Sink = 0;
	Peak = Done[0];
	bPulls = false;
	Chain = Done[0] * Strokes * 16; // cm: as far as a hand goes down
}

void FHoist::Button(FLogic& By, bool bRight, bool bOn)
{
	FArm& A = Arms[bRight ? 1 : 0];
	if (!bOn)
	{
		if (A.bGrip)
		{
			A.bGrip = false;
			A.Up = Reach;
		}
		return;
	}
	if (A.bGrip || Done[0] >= 1)
	{
		return;
	}
	A.bGrip = true;
	A.Pull = Clamp(A.Up / Reach, 0, 1) * 0.6; // grabbed before the hand was up again: a short pull
	A.Tired = 0;
	By.Tell(EvGrab, bRight ? 1 : 0);
	By.Tell(EvWork, WorkChain);
}

void FHoist::Step(FLogic& By)
{
	const double Was = Done[0];
	bPulls = false;
	bool bHolds = false;
	for (FArm& A : Arms)
	{
		if (!A.bGrip)
		{
			A.Up = std::max(0.0, A.Up - FLogic::Dt);
			continue;
		}
		if (A.Pull < 1)
		{
			A.Pull = std::min(1.0, A.Pull + FLogic::Dt / Stroke);
			bPulls = true;
			A.Tired = 0;
		}
		else
		{
			A.Tired += FLogic::Dt;
		}
		if (A.Tired > Tires * By.Ease())
		{
			A.bGrip = false; // his arm is at its end, it slips through his hand
			A.Up = Reach;
			continue;
		}
		bHolds = true;
	}
	if (bPulls)
	{
		Done[0] += FLogic::Dt / (Stroke * Strokes) * By.Ease(); // the other one pulls too
		Sink = 0;
	}
	else if (!bHolds)
	{
		Sink = std::min(0.24, Sink + FLogic::Dt * 0.45 / By.Ease());
		Done[0] = std::max(0.0, Done[0] - Sink * FLogic::Dt);
	}
	else
	{
		Sink = 0;
	}
	Chain += (Done[0] - Was) * Strokes * 16;
	if (Done[0] >= 0.999)
	{
		Done[0] = 1; // it snaps into the hook
		By.Hold(0.06);
		By.Tell(EvPiece, 0);
		return;
	}
	Peak = std::max(Peak, Done[0]);
	if (Peak - Done[0] > Drop)
	{
		Peak = Done[0];
		By.Slip(0);
	}
}

void FHoist::Bot(const FLogic& By, FBotHand& Hand)
{
	// the next hand grips just before the other one is down
	const FArm& Now = Arms[BotArm];
	const FArm& Next = Arms[1 - BotArm];
	if (Now.bGrip && Now.Pull > 0.9 && Next.Up <= 0)
	{
		BotArm = 1 - BotArm;
	}
	Hand.bLeft = BotArm == 0;
	Hand.bRight = BotArm == 1;
}

// ---------------------------------------------------------------------------------------------------- the valves

void FValves::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskValves, Stage, Look);
	for (int I = 0; I < NumValves; ++I)
	{
		Mid[I] = Rng.Range(0.42, 0.78);
		Angle[I] = Rng.Range(0, Pi * 2);
	}
	Follow();
}

void FValves::Follow()
{
	for (int I = 0; I < NumValves; ++I)
	{
		Done[I] = Done[I] >= 1 ? 1 : 0;
		Set[I] = Press[I] = Done[I] >= 1 ? Mid[I] : 0.08 + 0.05 * I;
		Calm[I] = 0;
	}
	Held = -1;
	Speed = 0;
}

void FValves::Button(FLogic& By, bool bRight, bool bOn)
{
	if (bRight)
	{
		return;
	}
	Held = -1;
	Speed = 0;
	if (!bOn)
	{
		return;
	}
	double Best = Reach;
	for (int I = 0; I < NumValves; ++I)
	{
		const double D = std::hypot(By.HX - WheelX(I), By.HY - WheelY);
		if (Done[I] < 1 && D < Best)
		{
			Best = D;
			Held = I;
		}
	}
	if (Held >= 0)
	{
		HandAngle = std::atan2(By.HY - WheelY, By.HX - WheelX(Held));
		By.Tell(EvGrab, Held);
	}
}

void FValves::Step(FLogic& By)
{
	if (Held >= 0)
	{
		const int I = Held;
		const double DX = By.HX - WheelX(I), DY = By.HY - WheelY, A = std::atan2(DY, DX);
		double D = std::remainder(HandAngle - A, 2 * Pi); // clockwise opens
		HandAngle = A;
		if (std::hypot(DX, DY) < 1.3)
		{
			D = 0; // too close to the middle to have a direction
		}
		Speed += (D / FLogic::Dt - Speed) * std::min(1.0, FLogic::Dt * 11);
		const double Was = Set[I];
		Set[I] = Clamp(Set[I] + D / (Turns * 2 * Pi), 0, 1);
		const double Turned = (Set[I] - Was) * Turns * 2 * Pi, Before = std::floor(Angle[I] / (Pi / 4));
		Angle[I] += Turned;
		if (std::floor(Angle[I] / (Pi / 4)) != Before)
		{
			By.Tell(EvTick, I, Press[I]);
		}
	}
	else
	{
		Speed *= 0.9;
	}
	for (int I = 0; I < NumValves; ++I)
	{
		if (Done[I] >= 1)
		{
			continue;
		}
		Press[I] += (Set[I] - Press[I]) * std::min(1.0, FLogic::Dt * 1.8);
		if (Press[I] > Bursts)
		{
			Set[I] = 0.15;
			Calm[I] = 0;
			if (Held == I)
			{
				Held = -1;
			}
			By.Slip(I);
			By.Tell(EvWork, WorkHiss);
			continue;
		}
		Calm[I] = IsGreen(I, By.Ease()) && std::abs(Set[I] - Press[I]) < 0.03 ? Calm[I] + FLogic::Dt : 0;
		if (Calm[I] >= CalmFor)
		{
			Done[I] = 1;
			if (Held == I)
			{
				Held = -1;
			}
			By.Hold(0.05);
			By.Tell(EvPiece, I);
			By.Tell(EvWork, WorkHiss);
		}
	}
}

void FValves::Bot(const FLogic& By, FBotHand& Hand)
{
	const int I = First();
	if (I >= NumValves)
	{
		return;
	}
	const double Need = (Mid[I] - Set[I]) * Turns * 2 * Pi;
	if (Held != I)
	{
		BotAt = 0;
		Hand.X = WheelX(I) + 5;
		Hand.Y = WheelY;
		Hand.bLeft = !By.bDown && std::abs(Need) > 0.05 && std::hypot(By.HX - Hand.X, By.HY - Hand.Y) < 1;
		return;
	}
	if (std::abs(Need) > 0.05)
	{
		BotAt -= Clamp(Need, -5.0 * FLogic::Dt, 5.0 * FLogic::Dt);
	}
	Hand.X = WheelX(I) + std::cos(BotAt) * 5;
	Hand.Y = WheelY + std::sin(BotAt) * 5;
	Hand.bLeft = std::abs(Need) > 0.05;
}

// ---------------------------------------------------------------------------------------------------- the straps

void FStraps::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskStraps, Stage, Look);
	for (int I = 0; I < NumStraps; ++I)
	{
		Mid[I] = Rng.Range(0.58, 0.82);
		Lever[I] = 0;
	}
	Follow();
}

void FStraps::Follow()
{
	for (int I = 0; I < NumStraps; ++I)
	{
		Pull[I] = Done[I] >= 1 ? Mid[I] : Done[I] * Mid[I];
	}
	Held = -1;
	bMoves = false;
	Clicks = NextWork = 0;
}

int FStraps::Near(double AtX) const
{
	int Best = -1;
	double Nearest = Reach;
	for (int I = 0; I < NumStraps; ++I)
	{
		const double D = std::abs(AtX - StrapX(I));
		if (Done[I] < 1 && D <= Nearest)
		{
			Nearest = D;
			Best = I;
		}
	}
	return Best;
}

void FStraps::Button(FLogic& By, bool bRight, bool bOn)
{
	if (!bRight)
	{
		Held = bOn ? Near(By.HX) : -1;
		LastY = By.HY;
		if (Held >= 0)
		{
			By.Tell(EvGrab, Held);
		}
		return;
	}
	const int I = Held >= 0 ? Held : Near(By.HX);
	if (!bOn || I < 0)
	{
		return;
	}
	if (IsGreen(I, By.Ease()))
	{
		Done[I] = 1;
		Held = -1;
		By.Hold(0.05);
		By.Tell(EvPiece, I);
		By.Tell(EvWork, WorkClank);
	}
	else if (Pull[I] > Mid[I])
	{
		Pull[I] = std::max(0.0, Pull[I] - Bite); // lets some of it out again
		By.Tell(EvOff, I, 1);
	}
	else
	{
		By.Tell(EvOff, I, -1);
	}
}

void FStraps::Step(FLogic& By)
{
	const double DY = By.HY - LastY;
	LastY = By.HY;
	NextWork -= FLogic::Dt;
	bMoves = false;
	for (int I = 0; I < NumStraps; ++I)
	{
		if (Done[I] < 1)
		{
			Pull[I] = std::max(0.0, Pull[I] - FLogic::Dt * 0.012); // it gives a little until it is locked
		}
	}
	if (Held >= 0)
	{
		const int I = Held;
		const double Was = Lever[I];
		Lever[I] = Clamp(Was + DY / Travel, 0, 1);
		const double Moved = Lever[I] - Was;
		bMoves = std::abs(Moved) > 0.004;
		Clicks += std::abs(Moved);
		if (Clicks > 0.3)
		{
			Clicks = 0;
			By.Tell(EvTick, I, Moved < 0 ? 1 : 0);
		}
		if (Moved < 0)
		{
			Pull[I] -= Moved * Bite;
			if (NextWork <= 0)
			{
				NextWork = 0.7;
				By.Tell(EvWork, WorkClank);
			}
		}
		if (Pull[I] > 1)
		{
			Pull[I] = 0.2;
			Held = -1;
			By.Slip(I);
		}
	}
	for (int I = 0; I < NumStraps; ++I)
	{
		if (Done[I] < 1)
		{
			Done[I] = std::min(0.9, Pull[I] / Mid[I]);
		}
	}
}

void FStraps::Bot(const FLogic& By, FBotHand& Hand)
{
	const int I = First();
	if (I >= NumStraps)
	{
		return;
	}
	Hand.X = StrapX(I);
	Hand.Y = By.HY;
	const bool bTight = std::abs(Pull[I] - Mid[I]) < Half * 0.8;
	if (Held != I)
	{
		Hand.Y = 0;
		bBotUp = true;
		Hand.bLeft = !By.bDown && std::hypot(By.HX - Hand.X, By.HY) < 1;
		return;
	}
	Hand.bLeft = true;
	Hand.bRight = bTight && !By.bAlt;
	if (!bTight)
	{
		bBotUp = Lever[I] >= 1 ? false : Lever[I] <= 0 ? true : bBotUp;
		Hand.Y = By.HY + (bBotUp ? 5 : -5);
	}
}

// ---------------------------------------------------------------------------------------------------- the cables

void FCables::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskCables, Stage, Look);
	int Orders[2][NumCables];
	for (int (&Order)[NumCables] : Orders)
	{
		for (int I = 0; I < NumCables; ++I) { Order[I] = I; }
		for (int I = NumCables - 1; I > 0; --I) { std::swap(Order[I], Order[Rng.Int(0, I)]); }
	}
	for (int I = 0; I < NumCables; ++I)
	{
		PlugPlace[I] = Orders[0][I];
		SocketPlace[I] = Orders[1][I];
	}
	// not more than one hangs right under its socket
	int Under = 0;
	for (int I = 0; I < NumCables; ++I) { Under += PlugPlace[I] == SocketPlace[I] ? 1 : 0; }
	if (Under > 1)
	{
		for (int& Place : SocketPlace) { Place = (Place + 1) % NumCables; }
	}
	Follow();
}

void FCables::Follow()
{
	for (int I = 0; I < NumCables; ++I)
	{
		Done[I] = Done[I] >= 1 ? 1 : 0;
	}
	Held = -1;
	Stun = 0;
}

int FCables::SocketNear(double AtX, double AtY, double Within) const
{
	int Best = -1;
	for (int I = 0; I < NumCables; ++I)
	{
		const double D = std::hypot(AtX - PlaceX(SocketPlace[I]), AtY - SocketY);
		if (Done[I] < 1 && D < Within)
		{
			Within = D;
			Best = I;
		}
	}
	return Best;
}

void FCables::Button(FLogic& By, bool bRight, bool bOn)
{
	if (bRight || Stun > 0)
	{
		return;
	}
	if (bOn)
	{
		double Best = Grab;
		for (int I = 0; I < NumCables; ++I)
		{
			const double D = std::hypot(By.HX - PlaceX(PlugPlace[I]), By.HY - PlugY);
			if (Done[I] < 1 && D < Best)
			{
				Best = D;
				Held = I;
			}
		}
		if (Held >= 0)
		{
			By.Tell(EvGrab, Held);
		}
		return;
	}
	if (Held < 0)
	{
		return;
	}
	const int I = Held, Socket = SocketNear(By.HX, By.HY, Fit * By.Ease());
	Held = -1;
	if (Socket == I)
	{
		Done[I] = 1;
		By.Hold(0.05);
		By.Tell(EvPiece, I);
		By.Tell(EvWork, WorkClick);
	}
	else if (Socket >= 0)
	{
		Stun = 0.5;
		By.Slip(I);
	}
	else
	{
		By.Tell(EvOff, I); // it falls back
	}
}

void FCables::Step(FLogic& By)
{
	Stun = std::max(0.0, Stun - FLogic::Dt);
}

void FCables::Bot(const FLogic& By, FBotHand& Hand)
{
	const int I = Held >= 0 ? Held : First();
	if (I >= NumCables)
	{
		return;
	}
	const double X = PlaceX(Held >= 0 ? SocketPlace[I] : PlugPlace[I]), Y = Held >= 0 ? SocketY : PlugY;
	const double Far = std::hypot(X - By.HX, Y - By.HY), Go = std::min(1.0, 5.0 / std::max(0.01, Far));
	Hand.X = By.HX + (X - By.HX) * Go;
	Hand.Y = By.HY + (Y - By.HY) * Go;
	Hand.bLeft = Held >= 0 ? Far > 0.5 : Far < 0.5 && Stun <= 0 && !By.bDown;
}

// ---------------------------------------------------------------------------------------------------- the firing order

void FSpark::Lay(int Stage, int Look)
{
	FRYRng Rng = BoardRng(TaskSpark, Stage, Look);
	for (int R = 0; R < Rounds; ++R)
	{
		for (int I = 0; I < LengthOf(R); ++I)
		{
			// never the same one twice in a row
			const int Last = I > 0 ? Order[R][I - 1] : -1;
			int Lamp = Rng.Int(0, Lamps - (Last >= 0 ? 2 : 1));
			Order[R][I] = Last >= 0 && Lamp >= Last ? Lamp + 1 : Lamp;
		}
	}
	Follow();
}

void FSpark::Follow()
{
	const int R = First();
	for (int I = 0; I < Rounds; ++I)
	{
		Done[I] = I < R ? 1 : 0;
	}
	At = 0;
	Show = Wrong = Idle = Lit = 0;
	LitLamp = -1;
}

int FSpark::LampNow() const
{
	const int R = First();
	if (Lit > 0)
	{
		return LitLamp;
	}
	if (Show < Lead || R >= Rounds || Wrong > 0)
	{
		return -1;
	}
	const double One = LampOn + LampGap, T = Show - Lead;
	const int I = int(T / One);
	return I < LengthOf(R) && T - I * One < LampOn ? Order[R][I] : -1;
}

void FSpark::Button(FLogic& By, bool bRight, bool bOn)
{
	const int R = First();
	if (!bOn || !IsHisTurn() || R >= Rounds)
	{
		return;
	}
	if (bRight)
	{
		Show = 0; // once more, please
		At = 0;
		return;
	}
	int Switch = -1;
	double Best = Reach;
	for (int I = 0; I < Lamps; ++I)
	{
		const double D = std::hypot(By.HX - LampX(I), (By.HY - SwitchY) * 0.7);
		if (D < Best)
		{
			Best = D;
			Switch = I;
		}
	}
	if (Switch < 0)
	{
		return;
	}
	Idle = 0;
	if (Switch != Order[R][At])
	{
		By.Slip(Switch);
		if (By.Ease() <= 1) // the one at the lever remembers it too: go on where you were
		{
			At = 0;
			Wrong = 0.9;
		}
		return;
	}
	LitLamp = Switch;
	Lit = 0.3;
	By.Tell(EvTick, Switch, double(At) / LengthOf(R));
	if (++At >= LengthOf(R))
	{
		Done[R] = 1;
		At = 0;
		Show = 0; // the next order; its first lamp comes when the last switch has been seen
		By.Tell(EvPiece, R);
		By.Tell(EvWork, WorkClick);
	}
}

void FSpark::Step(FLogic& By)
{
	const int R = First();
	Lit = std::max(0.0, Lit - FLogic::Dt);
	if (R >= Rounds)
	{
		return;
	}
	if (Wrong > 0)
	{
		Wrong -= FLogic::Dt;
		Show = 0;
		return;
	}
	if (Show >= 0)
	{
		const int Was = LampNow();
		Show += FLogic::Dt;
		const int Now = LampNow();
		if (Now >= 0 && Now != Was)
		{
			By.Tell(EvLamp, Now);
		}
		if (Show > Lead + LengthOf(R) * (LampOn + LampGap))
		{
			Show = -1;
			Idle = 0;
			By.Tell(EvPhase, R);
		}
		return;
	}
	Idle += FLogic::Dt;
	if (Idle > Waits)
	{
		Show = 0;
		At = 0;
	}
}

void FSpark::Bot(const FLogic& By, FBotHand& Hand)
{
	const int R = First();
	if (R >= Rounds || !IsHisTurn())
	{
		return;
	}
	const double X = LampX(Order[R][At]), Far = std::hypot(X - By.HX, SwitchY - By.HY), Go = std::min(1.0, 5.0 / std::max(0.01, Far));
	Hand.X = By.HX + (X - By.HX) * Go;
	Hand.Y = By.HY + (SwitchY - By.HY) * Go;
	Hand.bLeft = !By.bDown && Far < 0.5;
}

}
