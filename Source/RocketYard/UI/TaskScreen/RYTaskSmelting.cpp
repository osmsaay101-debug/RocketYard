// Rocket Yard - G-22: smelting, rules and drawing (see RYTaskSmelting.h). Port of the approved concept "Eritme".
#include "UI/TaskScreen/RYTaskSmelting.h"

#include <algorithm>

namespace RYSmelting
{
constexpr double Pi = 3.14159265358979;

static double Clamp(double V, double A, double B) { return V < A ? A : V > B ? B : V; }
static double Lerp(double A, double B, double K) { return A + (B - A) * K; }
static double Ease(double X) { return X < 0.5 ? 2 * X * X : 1 - (2 - 2 * X) * (2 - 2 * X) / 2; }

// ======================================================================================================= the rules

// ---- the metal in the crucible: a trapezoid cut by a level line
static const double Inner[4][2] = {{-40, -42}, {40, -42}, {27, 34}, {-27, 34}};

static double AreaOf(const FVec* P, int N)
{
	double A = 0;
	for (int I = 0; I < N; ++I)
	{
		const FVec& Q = P[(I + 1) % N];
		A += P[I].X * Q.Y - Q.X * P[I].Y;
	}
	return std::fabs(A) / 2;
}

static double AreaBelow(const FVec* P, double Level)
{
	FVec O[8];
	int N = 0;
	for (int I = 0; I < 4; ++I)
	{
		const FVec& A = P[I];
		const FVec& B = P[(I + 1) % 4];
		if (A.Y >= Level) { O[N++] = A; }
		if ((A.Y >= Level) != (B.Y >= Level))
		{
			const double U = (Level - A.Y) / (B.Y - A.Y);
			O[N++] = FVec{A.X + (B.X - A.X) * U, Level};
		}
	}
	return N < 3 ? 0 : AreaOf(O, N);
}

static void RotInner(double A, FVec* Out)
{
	const double C = std::cos(A), S = std::sin(A);
	for (int I = 0; I < 4; ++I) { Out[I] = FVec{Inner[I][0] * C - Inner[I][1] * S, Inner[I][0] * S + Inner[I][1] * C}; }
}

static double InnerArea()
{
	FVec P[4];
	RotInner(0, P);
	return AreaOf(P, 4);
}

double FWork::LevelFor(double Angle, double Amount)
{
	FVec P[4];
	RotInner(Angle, P);
	double Lo = -70, Hi = 70;
	const double Want = Amount * InnerArea();
	for (int I = 0; I < 18; ++I)
	{
		const double M = (Lo + Hi) / 2;
		if (AreaBelow(P, M) > Want) { Lo = M; } else { Hi = M; }
	}
	return (Lo + Hi) / 2;
}

FVec FWork::Handle(double Angle) const { return FVec{PvX - std::cos(Angle) * HandleLen, PvY - std::sin(Angle) * HandleLen}; }

FVec FWork::Lip() const
{
	const double C = std::cos(Tilt), S = std::sin(Tilt);
	return FVec{Cx + 48 * C + 43 * S, Cy + 48 * S - 43 * C};
}

FVec FWork::StreamAt(double U) const
{
	const FVec L = Lip();
	const double Vx = 26 + Flow * 60, Gr = 900, V0 = 30;
	const double Fall = std::max(4.0, MoldY() - L.Y);
	const double K = U * (-V0 + std::sqrt(V0 * V0 + 2 * Gr * Fall)) / Gr;
	return FVec{L.X + Vx * K, L.Y + V0 * K + 0.5 * Gr * K * K};
}

// ---- the hand

void FWork::Press()
{
	if (State == EState::Melt)
	{
		const FVec Q = Handle(Th);
		if (std::hypot(AimX - Q.X, AimY - Q.Y) < 58) { bGrab = true; GrabDy = AimY - Q.Y; }
	}
	else if (State == EState::Ready)
	{
		if (std::fabs(AimX - Cx) < 75 && std::fabs(AimY - Cy) < 75)
		{
			Go(EState::Lift);
			Ev.push_back({EvLift});
		}
	}
	else if (State == EState::Pour)
	{
		GrabX = AimX - Tilt / TiltPerPx;
		bGrab = true;
	}
}

/** The hand's place comes about 12 times a second: the stroke runs on evenly to the next one (a staircase would pump
 *  in jerks); the tilt has a slow spring of its own and takes X at once */
void FWork::Aim(double X, double Y)
{
	AimX = X;
	NextY = Y;
	AimLeft = 5;
}

// ---- one step

void FWork::Step(double dt)
{
	T += dt;
	StateT += dt;
	if (AimLeft > 0) { AimY += (NextY - AimY) / AimLeft; --AimLeft; }
	if (!bDown) { bGrab = false; }
	StepBellows(dt);
	StepHeat(dt);
	StepCrucible(dt);
}

void FWork::StepBellows(double dt)
{
	const double Prev = Th;
	if (State == EState::Melt && bGrab)
	{
		const double S = Clamp((PvY - (AimY - GrabDy)) / HandleLen, std::sin(ThMin), std::sin(ThMax));
		ThV += ((std::asin(S) - Th) * 260 - ThV * 26) * dt;
	}
	else { ThV += ((ThMin + 0.02 - Th) * 5 - ThV * 6) * dt; }
	Th += ThV * dt;
	if (Th < ThMin)
	{
		if (ThV < -1.2) { Ev.push_back({EvKnock, -ThV}); }
		Th = ThMin;
		ThV = std::fabs(ThV) * 0.2;
	}
	if (Th > ThMax + 0.03) { Th = ThMax + 0.03; ThV = 0; }
	const double Rate = dt > 0 ? std::max(0.0, -(Th - Prev) / dt) : 0;
	const double Open = dt > 0 ? std::max(0.0, (Th - Prev) / dt) : 0;
	Air += (Rate - Air) * std::min(1.0, dt * 18);
	Flap += ((Open > 0.25 ? 1 : 0) - Flap) * std::min(1.0, dt * 14);
	H += Rate * std::min(1.0, Rate / 0.8) * 0.29 * dt;
	const double Ft = std::min(1.0, Air * 0.5);
	Flare += (Ft - Flare) * std::min(1.0, dt * (Ft > Flare ? 16 : 2.6));

	if (!bSqueeze && Air > 0.5) { bSqueeze = true; Ev.push_back({EvStroke, Rate}); }
	else if (bSqueeze && Air < 0.15) { bSqueeze = false; }
	if (!bIntake && Flap > 0.5) { bIntake = true; Ev.push_back({EvIntake}); }
	else if (bIntake && Flap < 0.15) { bIntake = false; }
}

void FWork::StepHeat(double dt)
{
	if (State == EState::Fail) { H = std::max(0.2, H - 0.25 * dt); }
	else { H -= (0.04 + 0.10 * H) * dt * (State == EState::Melt ? 1 : 0.35); }
	H = Clamp(H, 0.04, 1);
	const double Nz = std::sin(T * 9.1) * 0.008 + std::sin(T * 23) * 0.005 * (1 + Flare * 3) + (H > BandMax ? std::sin(T * 47) * 0.012 : 0);
	GvV += ((H + Nz - Gv) * 42 - GvV * 6.5) * dt;
	Gv += GvV * dt;
	if (State == EState::Melt)
	{
		if (Gv > BandMax)
		{
			Over += dt;
			Melted = std::max(0.0, Melted - 0.07 * dt);
			if (Over > CrackSeconds)
			{
				Go(EState::Fail);
				Crack = 0.01;
				bGrab = false;
				bDecided = true;
				Ev.push_back({EvCrack});
			}
		}
		else
		{
			Over = std::max(0.0, Over - dt * 0.8);
			if (Gv >= BandMin) { Melted += dt / MeltSeconds; }
		}
		Amt = 0.8 * Clamp(Melted, 0, 1);
		if (State == EState::Melt && Melted >= 1)
		{
			Melted = 1;
			Go(EState::Ready);
			bGrab = false;
			Ev.push_back({EvReady});
		}
	}
	else if (State == EState::Fail)
	{
		Crack = std::min(1.0, Crack + dt * 3.2);
		Amt = std::max(0.0, Amt - dt * 0.3);
	}
}

void FWork::StepCrucible(double dt)
{
	const double WasX = Cx;
	if (State == EState::Lift)
	{
		const double K = Ease(std::min(1.0, StateT / 0.95));
		Cx = Lerp(HomeX, PourX, K);
		Cy = Lerp(HomeY, PourY, K) + std::sin(K * Pi) * 14;
		if (StateT >= 0.95) { Go(EState::Pour); GrabX = AimX; bGrab = bDown; }
	}
	else if (State == EState::Pour)
	{
		const double Want = bDown ? Clamp((AimX - GrabX) * TiltPerPx, 0, 2.05) : 0;
		TiltV += ((Want - Tilt) * 46 - TiltV * 11) * dt;
		Tilt = std::max(0.0, Tilt + TiltV * dt);
	}
	else if (State == EState::Cool || State == EState::Won)
	{
		TiltV += ((0 - Tilt) * 40 - TiltV * 11) * dt;
		Tilt = std::max(0.0, Tilt + TiltV * dt);
		const double K = State == EState::Won ? 1 : Ease(Clamp((StateT - 0.4) / 1.1, 0, 1));
		Cx = Lerp(PourX, HomeX, K);
		Cy = Lerp(PourY, HomeY, K) + std::sin(K * Pi) * 14;
	}
	const double Acc = dt > 0 ? (Cx - WasX) / dt : 0;
	SloshV += ((-Acc * 0.0011 - Slosh) * 90 - SloshV * 3.2) * dt;
	Slosh += SloshV * dt;

	// what runs over the lip
	double Out = 0;
	if (State == EState::Pour && Amt > 0.004)
	{
		FVec P[4];
		RotInner(Tilt, P);
		const double LipLevel = 40 * std::sin(Tilt) - 42 * std::cos(Tilt);
		const double Extra = Amt - AreaBelow(P, LipLevel) / InnerArea();
		if (Extra > 0.001 && Tilt > 0.1) { Out = std::min(0.55, Extra * 2 + 0.02); }
	}
	bPouring = Out > 0;
	Flow += (Out - Flow) * std::min(1.0, dt * 10);
	if (Out > 0)
	{
		Amt = std::max(0.0, Amt - Flow * dt);
		StreamHead = std::min(1.0, StreamHead + dt * 3.4);
		StreamTail = 0;
	}
	else if (StreamHead > 0)
	{
		StreamTail += dt * 3.2;
		if (StreamTail >= StreamHead) { StreamHead = 0; StreamTail = 0; }
	}

	// what lands in the mould: above 0.24 most of the extra splashes away
	if (StreamHead >= 1 && Flow > 0.012 && Mold < 1)
	{
		Mold = std::min(1.0, Mold + (Flow - TooFast() * 0.85) * dt / 0.6);
		Ripple = std::min(1.0, Ripple + dt * 6);
		if (Mold >= 1)
		{
			Go(EState::Cool);
			bDecided = true;
			Ev.push_back({EvFull});
		}
	}
	else { Ripple = std::max(0.0, Ripple - dt * 1.4); }
	if (State == EState::Pour && Amt < 0.012 && Mold < 1 && StreamHead == 0 && !bDecided)
	{
		bDecided = true;
		Ev.push_back({EvShort});
	}

	// the ending
	if (State == EState::Cool)
	{
		if (StateT > 0.8) { Cooled = std::min(1.0, Cooled + dt / 3.4); }
		if (Cooled >= 1)
		{
			Go(EState::Won);
			IngV = -290;
			Ev.push_back({EvIngot});
		}
	}
	else if (State == EState::Won)
	{
		IngV += 820 * dt;
		IngY += IngV * dt;
		if (IngY > -40 && IngV > 0)
		{
			IngY = -40;
			if (IngV > 60) { Ev.push_back({EvIngotLand, IngV}); }
			IngV *= -0.32;
		}
	}
}

// ---- the task

void FLogic::OnStart()
{
	W = FWork();
	W.BandMin = Clamp(Param(PBandMin, W.BandMin), 0.05, 0.9);
	W.BandMax = Clamp(Param(PBandMax, W.BandMax), W.BandMin + 0.05, 0.98);
	W.MeltSeconds = std::max(0.5, Param(PMeltSeconds, W.MeltSeconds));
	W.CrackSeconds = std::max(0.5, Param(PCrackSeconds, W.CrackSeconds));
	BotLast = -100;
	bBotUp = true;
}

void FLogic::OnStep()
{
	W.Step(Dt);
	Flush();
}

void FLogic::OnInput(const FRYTaskInput& In)
{
	switch (In.Id)
	{
	case InAim:
		W.Aim(In.A, In.B);
		break;
	case InDown:
		W.AimX = In.A;
		W.AimY = W.NextY = In.B;
		W.AimLeft = 0;
		W.bDown = true;
		W.Press();
		break;
	case InUp:
		W.bDown = false;
		break;
	default:
		break;
	}
	Flush();
}

void FLogic::Flush()
{
	for (const FRYTaskEvent& E : W.Ev)
	{
		Event(E.Id, E.A, E.B, E.C);
		if (E.Id == EvCrack) { Freeze(0.14); Finish(2, 0); }
		else if (E.Id == EvShort) { Finish(2, 0); }
		else if (E.Id == EvFull) { Freeze(0.05); Finish(1, 1); }
	}
	W.Ev.clear();
}

void FLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	const auto Put = [&Out, this](int Id, double X, double Y)
	{
		FRYTaskInput In;
		In.Step = StepIndex;
		In.Id = uint8_t(Id);
		In.A = int16_t(std::floor(X + 0.5));
		In.B = int16_t(std::floor(Y + 0.5));
		Out.push_back(In);
		BotLast = StepIndex;
	};
	if (StepIndex - BotLast < 5) { return; }
	switch (W.State)
	{
	case EState::Melt:
		if (!W.bGrab)
		{
			const FVec Q = W.Handle(W.Th);
			BotY = Q.Y;
			if (W.bDown) { Put(InUp, Q.X, Q.Y); } else { Put(InDown, Q.X, Q.Y); }
			return;
		}
		// strokes while the fire is on the cool side, else wait with the bellows open
		if (bBotUp && W.Th > FWork::ThMax - 0.05 && W.Gv < (W.BandMin + W.BandMax) / 2) { bBotUp = false; }
		else if (!bBotUp && W.Th < FWork::ThMin + 0.05) { bBotUp = true; }
		{
			const double Goal = FWork::PvY - FWork::HandleLen * std::sin(bBotUp ? FWork::ThMax : FWork::ThMin) + W.GrabDy;
			BotY += Clamp(Goal - BotY, -34, 34);
			Put(InAim, W.Handle(W.Th).X, BotY);
		}
		break;
	case EState::Ready:
		if (W.bDown) { Put(InUp, W.Cx, W.Cy); }
		else if (W.StateT > 0.5) { Put(InDown, W.Cx, W.Cy); BotX = W.Cx; }
		break;
	case EState::Pour:
		if (!W.bDown) { BotX = W.Cx; Put(InDown, W.Cx, W.Cy); return; }
		BotX += W.Flow < 0.15 ? 7 : W.Flow > 0.21 ? -7 : 2;
		Put(InAim, BotX, W.AimY);
		break;
	default:
		break;
	}
}

// ======================================================================================================= the drawing

static FRYCol HeatCol(double V, double A = 1)
{
	static const double S[6][4] = {{0, 34, 24, 24}, {0.25, 74, 26, 20}, {0.45, 150, 42, 20}, {0.65, 232, 93, 36}, {0.82, 246, 166, 48}, {1, 255, 232, 160}};
	V = Clamp(V, 0, 1);
	int I = 0;
	while (I < 4 && V > S[I + 1][0]) { ++I; }
	const double U = (V - S[I][0]) / (S[I + 1][0] - S[I][0]);
	return RYRgba(Lerp(S[I][1], S[I + 1][1], U), Lerp(S[I][2], S[I + 1][2], U), Lerp(S[I][3], S[I + 1][3], U), Clamp(A, 0, 1));
}

/** The poured bar's colour while it cools (K darkens it) */
static FRYCol IngotCol(double V, double K = 1)
{
	static const double S[5][4] = {{0, 255, 206, 92}, {0.25, 247, 140, 40}, {0.5, 190, 66, 30}, {0.75, 112, 88, 86}, {1, 146, 153, 158}};
	int I = 0;
	while (I < 3 && V > S[I + 1][0]) { ++I; }
	const double U = Clamp((V - S[I][0]) / (S[I + 1][0] - S[I][0]), 0, 1);
	return RYRgba(Lerp(S[I][1], S[I + 1][1], U) * K, Lerp(S[I][2], S[I + 1][2], U) * K, Lerp(S[I][3], S[I + 1][3], U) * K);
}

class FView : public FRYTaskView
{
public:
	explicit FView(FRYTaskLogic& InLogic) : FRYTaskView(InLogic), Rules(static_cast<FLogic&>(InLogic)) {}

protected:
	virtual void OnBegin() override;
	virtual void OnDown(int Button) override;
	virtual void OnUp(int Button, bool bLost) override;
	virtual void OnEvent(const FRYTaskEvent& E) override;
	virtual void Update(double dt) override;
	virtual void PaintBg(FRYCanvas& g) override;
	virtual void Scene(FRYCanvas& g) override;
	virtual void Hud(FRYCanvas& g) override;
	virtual void Cursor(FRYCanvas& g) override;

private:
	struct FCoal { double X, Y, Rad, Ph, Sp; std::vector<double> Pts; };
	struct FOre { double X, Y, Rad, Rot, Th, Fl[4]; std::vector<double> Pts; };
	struct FFlame { double X, Ph, S; };
	struct FBit { enum EKind { Spark, Air, Smoke, Steam, Melt }; EKind K; double X, Y, VX, VY, Life, Max, Rad, Ph; };
	struct FPuddle { double X, Y, Rad, Age; };
	struct FPop { std::wstring S; double X, Y, Size, Age; FRYCol Col; };

	// the hand: the live mouse, or the bot's
	double HandX() const { return bBot ? W.AimX : mx; }
	double HandY() const { return bBot ? W.AimY : my; }
	/** The concept's shake: only a stronger one replaces the one that runs */
	void Jolt(double A) { if (A > Jolted) { Jolted = A; Shake(A / 2, A / 26); } }
	void Pop(const wchar_t* S, double X, double Y, const FRYCol& Col, double Size) { Pops.push_back({S, X, Y, Size, 0, Col}); }
	void Put(FBit::EKind K, double X, double Y, double VX, double VY, double Life, double Rad)
	{
		if (Bits.size() < 420) { Bits.push_back({K, X, Y, VX, VY, Life, Life, Rad, R(0, 6)}); }
	}
	void Glint(double X, double Y, double VX, double VY, double Life, double Rad) { Put(FBit::Spark, X, Y, VX, VY, Life, Rad); }
	void SetHint();
	void Emit(double dt);
	void UpdateBits(double dt);

	static void Blob(FRYCanvas& g, const std::vector<double>& Pts, double Rad);
	static void BodyPath(FRYCanvas& g);
	static void MouthPath(FRYCanvas& g);
	void DrawFlame(FRYCanvas& g, double X, double Y, double Wide, double High, double Ph, double Al);
	void DrawCoals(FRYCanvas& g, double E);
	void DrawCrucible(FRYCanvas& g);
	void DrawTongs(FRYCanvas& g);
	void DrawStream(FRYCanvas& g);
	void DrawMold(FRYCanvas& g);
	void DrawBoard(FRYCanvas& g, double Angle, bool bTop);
	void DrawBellows(FRYCanvas& g);
	void DrawGauge(FRYCanvas& g);
	void DrawBits(FRYCanvas& g);
	void DrawGlove(FRYCanvas& g, double X, double Y, bool bClosed, double Rot);
	void DrawArrow(FRYCanvas& g);

	FLogic& Rules;
	FWork W;            // the rules' state now; after the decision the ending goes on here
	bool bEnding = false;
	bool bShort = false;

	std::vector<FCoal> Coals;
	std::vector<FOre> Ore;
	std::vector<FFlame> Flames;
	std::vector<FBit> Bits;
	std::vector<FPuddle> Puddles;
	std::vector<FPop> Pops;

	double Jolted = 0, Flash = 0, WarnT = 0, PuffT = 0, PourSnd = 0;
	FRYCol FlashCol;
	double BoardTh = 0.3, BoardV = 0;                  // the board as the hand feels it (no network delay)
	double CuX = 400, CuY = 330, CuVX = 0, CuVY = 0;   // the glove trails the mouse
};

void FView::OnBegin()
{
	Title = L"Eritme";
	W = Rules.W;
	CuX = mx;
	CuY = my;
	for (int Row = 0; Row < 3; ++Row)
	{
		for (int I = 0; I < 13; ++I)
		{
			FCoal C;
			for (int K = 0; K < 7; ++K) { C.Pts.push_back(R(0.78, 1.12)); }
			C.X = 358 + I * 15.5 + R(-4, 4) + (Row % 2) * 7;
			C.Y = 412 + Row * 11 + R(-3, 3);
			C.Rad = R(8, 12);
			C.Ph = R(0, 6.28);
			C.Sp = R(1.5, 4);
			Coals.push_back(C);
		}
	}
	static const double At[11][2] = {{-16, 22}, {2, 24}, {17, 20}, {-22, 4}, {-4, 6}, {14, 3}, {-14, -14}, {6, -13}, {24, -12}, {-26, -20}, {-3, -28}};
	for (int I = 0; I < 11; ++I)
	{
		FOre O;
		for (int K = 0; K < 8; ++K) { O.Pts.push_back(R(0.78, 1.15)); }
		O.X = At[I][0];
		O.Y = At[I][1];
		O.Rad = R(10, 13);
		O.Rot = R(0, 6);
		O.Th = (10 - I) / 11.0 * 0.82;
		for (double& F : O.Fl) { F = R(-5, 5); }
		Ore.push_back(O);
	}
	for (int I = 0; I < 11; ++I) { Flames.push_back({366.0 + I * 17, R(0, 6.28), R(0.7, 1.2)}); }
	SetHint();
}

void FView::OnDown(int Button)
{
	if (Button == 2 || bBot) { return; }
	Send(InDown, int(std::floor(mx + 0.5)), int(std::floor(my + 0.5)));
}

void FView::OnUp(int Button, bool bLost)
{
	if (Button == 2 || bBot || !Rules.W.bDown) { return; }
	Send(InUp, int(std::floor(mx + 0.5)), int(std::floor(my + 0.5)));
}

void FView::OnEvent(const FRYTaskEvent& E)
{
	switch (E.Id)
	{
	case EvStroke:
		Snd(ERYTaskSfx::Pump, Clamp(0.45 + E.A * 0.15, 0.45, 0.95), R(0.92, 1.08));
		break;
	case EvIntake:
		Snd(ERYTaskSfx::Hiss, 0.14, 1.7);
		break;
	case EvKnock:
		Jolt(3);
		Snd(ERYTaskSfx::Thud, 0.4, 1.3);
		break;
	case EvReady:
		Flash = 0.35; FlashCol = RYRgba(255, 220, 140);
		Pop(L"ERİDİ!", 450, 290, "#FFD36A", 34);
		Jolt(4);
		for (int I = 0; I < 20; ++I) { Glint(FWork::HomeX + R(-30, 30), FWork::HomeY - 36, R(-110, 110), -R(80, 260), R(0.5, 1), 1.8); }
		Snd(ERYTaskSfx::Sizzle, 0.8, 1.15);
		Snd(ERYTaskSfx::Click, 0.8, 1.3);
		break;
	case EvLift:
		Pop(L"Kavradın", FWork::HomeX, FWork::HomeY - 70, "#E9E2D2", 18);
		Jolt(3);
		Snd(ERYTaskSfx::Click, 1, 0.7);
		Snd(ERYTaskSfx::Strain, 0.5, 1);
		break;
	case EvFull:
		Flash = 0.3; FlashCol = RYRgba(255, 220, 140);
		WarnT = 0.3;
		Pop(L"Kalıp doldu!", 680, 416, "#FFD36A", 24);
		Snd(ERYTaskSfx::Thud, 0.7, 1.1);
		Snd(ERYTaskSfx::Click, 0.9, 1.4);
		break;
	case EvCrack:
		Flash = 0.6; FlashCol = RYRgba(255, 120, 60);
		Jolt(13);
		Pops.clear();
		Pop(L"ÇATIRT!", 450, 300, "#FF6A4A", 36);
		for (int I = 0; I < 46; ++I) { Glint(FWork::HomeX + R(-30, 30), FWork::HomeY + R(-30, 20), R(-240, 240), -R(40, 330), R(0.4, 1.1), R(1.2, 2.8)); }
		Snd(ERYTaskSfx::Crack, 1, 0.8);
		Snd(ERYTaskSfx::Sizzle, 0.9, 0.8);
		break;
	case EvShort:
		bShort = true;
		Snd(ERYTaskSfx::Hiss, 0.6, 0.7);
		break;
	case EvIngot:
		Jolt(5);
		Flash = 0.25; FlashCol = RYRgba(255, 255, 255);
		Pop(L"KÜLÇE!", 690, 380, "#E9E2D2", 32);
		for (int I = 0; I < 16; ++I) { Glint(R(650, 730), 452, R(-130, 130), -R(60, 200), R(0.4, 0.8), 1.6); }
		Snd(ERYTaskSfx::Click, 1, 0.9);
		break;
	case EvIngotLand:
		Jolt(E.A * 0.014);
		for (int I = 0; I < 5; ++I) { Put(FBit::Steam, R(640, 740), 448, R(-50, 50), -12, 0.6, 5); }
		Snd(ERYTaskSfx::Thud, Clamp(E.A / 260, 0.2, 1), 1.2);
		break;
	default:
		break;
	}
}

void FView::SetHint()
{
	switch (W.State)
	{
	case EState::Melt:
		if (W.Gv > W.BandMax) { Hint = L"Çok sıcak! Pompalamayı bırak, soğusun."; }
		else if (W.Gv < W.BandMin) { Hint = L"Isı düşük: körüğün sapını tut, aşağı yukarı çek."; }
		else { Hint = L"Körüğü pompala, ibreyi yeşilde tut."; }
		break;
	case EState::Ready: Hint = L"Maşayla potayı tut."; break;
	case EState::Lift:
	case EState::Pour: Hint = bShort ? L"Olmadı..." : L"Basılı tut, sağa sürükle: potayı yavaşça eğ."; break;
	case EState::Cool: Hint = L"Külçe soğuyor..."; break;
	case EState::Won: Hint = L"Tamam!"; break;
	case EState::Fail: Hint = L"Olmadı..."; break;
	}
}

void FView::Update(double dt)
{
	if (!bBot && Logic.Outcome == 0 && Rules.W.bDown) { SendAim(InAim, mx, my, 5, 2); }

	if (bEnding)
	{
		W.Step(dt);
		const std::vector<FRYTaskEvent> Now = W.Ev;
		W.Ev.clear();
		for (const FRYTaskEvent& E : Now) { OnEvent(E); }
	}
	else
	{
		W = Rules.W;
		if (Logic.Outcome != 0) { bEnding = true; W.bDown = false; }
	}

	// the board under the hand: the same spring as the rules', fed by the live mouse
	if (W.State == EState::Melt && W.bGrab)
	{
		const double S = Clamp((FWork::PvY - (HandY() - W.GrabDy)) / FWork::HandleLen, std::sin(FWork::ThMin), std::sin(FWork::ThMax));
		BoardV += ((std::asin(S) - BoardTh) * 260 - BoardV * 26) * dt;
	}
	else
	{
		BoardV += ((FWork::ThMin + 0.02 - BoardTh) * 5 - BoardV * 6) * dt;
		BoardTh += (W.Th - BoardTh) * std::min(1.0, dt * 6);
	}
	BoardTh += BoardV * dt;
	if (BoardTh < FWork::ThMin) { BoardTh = FWork::ThMin; BoardV = std::fabs(BoardV) * 0.2; }
	if (BoardTh > FWork::ThMax + 0.03) { BoardTh = FWork::ThMax + 0.03; BoardV = 0; }

	Jolted = std::max(0.0, Jolted - dt * 26);
	Flash = std::max(0.0, Flash - dt * 2);
	for (FPop& P : Pops) { P.Age += dt; }
	Pops.erase(std::remove_if(Pops.begin(), Pops.end(), [](const FPop& P) { return P.Age >= 1.1; }), Pops.end());
	CuVX += ((mx - CuX) * 420 - CuVX * 34) * dt;
	CuVY += ((my - CuY) * 420 - CuVY * 34) * dt;
	CuX += CuVX * dt;
	CuY += CuVY * dt;

	Emit(dt);
	UpdateBits(dt);
	SetHint();

	if (bShort) { ShowResult(L"Metal yetmedi", L"Çok hızlı döktün, saçıldı. Potayı yavaş eğ.", L"Cevher gitti", "#B8322A"); }
	else if (W.State == EState::Fail && W.StateT > 1.5) { ShowResult(L"Pota çatladı", L"Fazla ısıttın. Kırmızıda pompalamayı bırak.", L"Cevher gitti", "#B8322A"); }
	else if (W.State == EState::Won && W.StateT > 1.5) { ShowResult(L"Metal külçe hazır", L"Kalıptan temiz çıktı.", L"+1 Metal Destek", "#6FBF5A"); }
}

/** Everything that flies, smokes and steams, and the words that pop up over it */
void FView::Emit(double dt)
{
	// bellows: air into the fire, sparks off the coals
	if (W.Air > 0.25)
	{
		if (Rnd() < W.Air * dt * 46) { Put(FBit::Air, 356 + R(0, 10), 424 + R(-5, 5), R(160, 330) * (0.6 + W.Air * 0.4), R(-50, 14), 0.42, R(4, 9)); }
		if (Rnd() < W.Air * dt * 34) { Glint(R(370, 530), R(398, 420), R(-40, 70), -R(90, 260), R(0.5, 1.1), R(1, 2.2)); }
		PuffT -= dt;
		if (W.Air > 0.9 && PuffT <= 0) { PuffT = 0.8; Pop(L"püff", 314, 372, "#E9E2D2", 15); }
	}
	if (Rnd() < dt * (1 + W.H * 7)) { Glint(R(370, 530), R(400, 420), R(-14, 14), -R(40, 120), R(0.7, 1.6), R(0.8, 1.7)); }
	if (W.State == EState::Melt)
	{
		if (W.Gv > W.BandMax)
		{
			Jolt(1.4 + W.Over * 0.5);
			WarnT -= dt;
			if (WarnT <= 0) { WarnT = 1.3; Pop(L"ÇOK SICAK!", 450, 236, "#FF6A4A", 24); Snd(ERYTaskSfx::Sizzle, 0.55, 0.9 + W.Over * 0.08); }
			if (Rnd() < dt * 26) { Put(FBit::Smoke, R(375, 525), R(264, 292), R(-16, 16), -R(40, 80), 1.9, R(9, 16)); }
		}
		else { WarnT = 0; }
	}
	else if (W.State == EState::Fail)
	{
		if (W.Amt > 0.02 && Rnd() < dt * 30) { Put(FBit::Melt, W.Cx + R(-20, 20), W.Cy + 34, R(-30, 30), 10, 0.5, R(2, 4)); }
		if (Rnd() < dt * 22) { Put(FBit::Smoke, R(390, 510), R(280, 340), R(-12, 12), -R(40, 90), 2, R(10, 18)); }
	}
	else if (W.State == EState::Lift)
	{
		if (Rnd() < dt * 20) { Put(FBit::Melt, W.Cx + R(-30, 30), W.Cy + 44, 0, 20, 1, R(0.8, 1.7)); }
	}
	// the stream in the mould
	if (W.State == EState::Pour && W.StreamHead >= 1 && W.Flow > 0.012 && W.Mold < 1)
	{
		const double Fast = W.TooFast();
		const FVec P = W.StreamAt(1);
		if (Rnd() < (14 + W.Flow * 60 + Fast * 260) * dt) { Glint(P.X + R(-6, 6), P.Y - 2, R(-150, 150) * (0.5 + W.Flow * 2), -R(80, 280) * (0.6 + W.Flow), R(0.3, 0.8), R(1, 2.3)); }
		if (Fast > 0.02 && Rnd() < dt * 40) { Put(FBit::Melt, P.X, P.Y - 4, R(-170, 170), -R(90, 220), 1.4, R(2, 4.5)); Jolt(2.5); }
		if (Fast > 0.06)
		{
			WarnT -= dt;
			if (WarnT <= 0) { WarnT = 1.2; Pop(L"Yavaş dök!", 690, 420, "#FF6A4A", 20); Snd(ERYTaskSfx::Splash, 0.6, 1.2); }
		}
		PourSnd -= dt;
		if (PourSnd <= 0) { PourSnd = 0.34; Snd(ERYTaskSfx::Sizzle, Clamp(0.2 + W.Flow * 1.4, 0.2, 0.9), 1.1 - W.Flow * 0.5); }
	}
	// the last drops off the lip
	if ((W.State == EState::Cool || W.State == EState::Pour) && W.Tilt > 0.15 && !W.bPouring && W.Amt > 0.02 && Rnd() < dt * 5)
	{
		const FVec L = W.Lip();
		Put(FBit::Melt, L.X, L.Y, 14, 20, 1.4, R(1.5, 3));
	}
	if (W.State == EState::Cool && W.StateT > 0.8)
	{
		if (Rnd() < dt * (30 - W.Cooled * 20)) { Put(FBit::Steam, R(646, 734), 452, R(-10, 10), -R(34, 74), 1.7, R(5, 10)); }
		if (W.Cooled < 0.8)
		{
			WarnT -= dt;
			if (WarnT <= 0) { WarnT = 1.3; Pop(L"tısss", R(660, 720), 430, "#DCE4E8", 15); Snd(ERYTaskSfx::Hiss, 0.45, 1.1); }
		}
	}
}

void FView::UpdateBits(double dt)
{
	std::vector<FBit> Born;
	for (FBit& P : Bits)
	{
		P.Life -= dt;
		P.X += P.VX * dt;
		P.Y += P.VY * dt;
		switch (P.K)
		{
		case FBit::Spark:
			P.VY += (P.VY < -60 ? 160 : 60) * dt;
			P.VX += std::sin(t * 8 + P.Rad * 9) * 60 * dt;
			if (P.Y > 498) { P.Y = 498; P.VY *= -0.4; }
			break;
		case FBit::Air:
			P.VX *= std::exp(-dt * 3.2);
			P.VY -= 160 * dt;
			P.Rad += 26 * dt;
			break;
		case FBit::Smoke:
		case FBit::Steam:
			P.Rad += (P.K == FBit::Smoke ? 15 : 10) * dt;
			P.VX += std::sin(t * 2 + P.Rad) * 14 * dt;
			P.VY *= std::exp(-dt * 0.5);
			break;
		case FBit::Melt:
			P.VY += 760 * dt;
			if (P.Y > 502)
			{
				P.Life = 0;
				if (P.Rad > 1.9 && Puddles.size() < 40) { Puddles.push_back({P.X, 503 + R(0, 14), P.Rad * 1.6, 0}); }
				Born.push_back({FBit::Spark, P.X, 500, R(-70, 70), -R(40, 130), 0.35, 0.35, 1.2, 0});
			}
			break;
		}
	}
	Bits.erase(std::remove_if(Bits.begin(), Bits.end(), [](const FBit& P) { return P.Life <= 0; }), Bits.end());
	Bits.insert(Bits.end(), Born.begin(), Born.end());
	for (FPuddle& Q : Puddles) { Q.Age += dt; }
}

// ---------------------------------------------------------------------------------------------------- the room (cached)

void FView::BodyPath(FRYCanvas& g)
{
	g.beginPath();
	g.moveTo(288, 480); g.lineTo(304, 262); g.quadraticCurveTo(312, 196, 384, 162); g.lineTo(390, 10); g.lineTo(510, 10);
	g.lineTo(516, 162); g.quadraticCurveTo(588, 196, 596, 262); g.lineTo(612, 480);
	g.closePath();
}

void FView::MouthPath(FRYCanvas& g)
{
	g.beginPath();
	g.moveTo(355, 442); g.lineTo(355, 348); g.bezierCurveTo(355, 290, 396, 264, 450, 264);
	g.bezierCurveTo(504, 264, 545, 290, 545, 348); g.lineTo(545, 442);
	g.closePath();
}

/** The furnace's mouth is painted over, the fire is drawn into it every frame */
void FView::PaintBg(FRYCanvas& g)
{
	long long Sd = 7; // the concept's own number row: the same stones
	const auto Rr = [&Sd](double A, double B) { Sd = (Sd * 16807) % 2147483647LL; return A + (double(Sd) / 2147483647.0) * (B - A); };
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Miter;
	g.fillStyle = "#2A2523";
	g.fillRect(0, 0, 800, 560);
	for (int Y = 0, Row = 0; Y < 480; Y += 30, ++Row)
	{
		for (int X = -40 + (Row % 2) * 32; X < 800; X += 64)
		{
			const double V = Rr(-9, 9);
			g.fillStyle = RYRgba(64 + V, 56 + V, 52 + V);
			rr(g, X + 1.5, Y + 1.5, 61, 27, 5);
			g.fill();
			g.fillStyle = "rgba(255,235,210,0.05)";
			g.fillRect(X + 5, Y + 3, 53, 2.5);
			g.fillStyle = "rgba(0,0,0,0.16)";
			g.fillRect(X + 5, Y + 24, 53, 3);
			if (Rr(0, 1) < 0.16)
			{
				g.strokeStyle = "rgba(0,0,0,0.3)";
				g.lineWidth = 1;
				g.beginPath();
				g.moveTo(X + 20, Y + 4); g.lineTo(X + 27, Y + 13); g.lineTo(X + 23, Y + 24);
				g.stroke();
			}
		}
	}
	// barred window
	g.fillStyle = "#1B1816"; rr(g, 152, 112, 92, 76, 8); g.fill();
	g.fillStyle = "#5C5049"; rr(g, 156, 116, 84, 68, 6); g.fill();
	g.fillStyle = lg(0, 120, 0, 180, {{0, "#5E87A0"}, {1, "#D9A873"}});
	g.fillRect(163, 122, 70, 56);
	g.fillStyle = "rgba(46,76,92,0.8)";
	g.beginPath();
	g.moveTo(163, 178); g.lineTo(163, 166); g.quadraticCurveTo(186, 154, 206, 166); g.lineTo(233, 162); g.lineTo(233, 178);
	g.fill();
	for (int I = 0; I < 4; ++I)
	{
		g.fillStyle = lg(173 + I * 17, 0, 179 + I * 17, 0, {{0, "#8D969B"}, {1, "#33383C"}});
		g.fillRect(173 + I * 17, 120, 5.5, 60);
	}
	g.fillStyle = "#75665C"; g.fillRect(150, 184, 96, 8);
	// hammer and tongs on the rail
	g.fillStyle = "#4A3220"; g.fillRect(34, 120, 96, 9);
	g.fillStyle = "#7A5438"; g.fillRect(34, 120, 96, 3);
	g.fillStyle = "#8A6242"; g.fillRect(58, 134, 7, 66);
	g.fillStyle = "#6E767B"; rr(g, 46, 190, 31, 17, 4); g.fill();
	g.fillStyle = "rgba(255,255,255,0.2)"; g.fillRect(48, 192, 26, 3);
	g.strokeStyle = "#7C858A";
	g.lineWidth = 4;
	g.beginPath();
	g.moveTo(102, 132); g.lineTo(98, 176); g.quadraticCurveTo(94, 196, 102, 206);
	g.moveTo(108, 132); g.lineTo(112, 176); g.quadraticCurveTo(116, 196, 106, 206);
	g.stroke();
	// floor
	g.fillStyle = lg(0, 470, 0, 550, {{0, "#4B3D33"}, {1, "#2A221D"}});
	g.fillRect(0, 474, 800, 90);
	g.strokeStyle = "rgba(0,0,0,0.28)";
	g.lineWidth = 1.5;
	for (int I = 0; I < 15; ++I)
	{
		g.beginPath();
		g.moveTo(400 + (I - 7) * 62, 474); g.lineTo(400 + (I - 7) * 92, 560);
		g.stroke();
	}
	for (const double Y : {490.0, 514.0})
	{
		g.beginPath();
		g.moveTo(0, Y); g.lineTo(800, Y);
		g.stroke();
	}
	g.fillStyle = "rgba(0,0,0,0.35)";
	g.fillRect(0, 474, 800, 4);
	for (int I = 0; I < 90; ++I)
	{
		g.fillStyle = Rr(0, 1) < 0.5 ? "rgba(0,0,0,0.22)" : "rgba(220,190,160,0.08)";
		const double X = Rr(0, 800);
		const double Y = Rr(480, 550);
		const double Rad = Rr(0.7, 2.4);
		g.beginPath();
		g.arc(X, Y, Rad, 0, 7);
		g.fill();
	}
	// the furnace: stones, shade, soot
	g.fillStyle = "rgba(0,0,0,0.4)";
	el(g, 454, 482, 190, 15);
	g.fill();
	g.save();
	BodyPath(g);
	g.clip();
	g.fillStyle = "#2F2A28";
	g.fillRect(280, 0, 340, 490);
	for (double Y = 8; Y < 480;)
	{
		const double Hi = Rr(24, 32);
		for (double X = 276 - Rr(0, 34); X < 620;)
		{
			const double Wi = Rr(34, 60);
			const double Q = 108 + Rr(-13, 13);
			g.fillStyle = lg(0, Y, 0, Y + Hi, {{0, RYRgba(Q + 20, Q + 13, Q + 6)}, {1, RYRgba(Q - 22, Q - 26, Q - 28)}});
			rr(g, X + 1.5, Y + 1.5, Wi - 3, Hi - 3, 8);
			g.fill();
			g.fillStyle = "rgba(255,245,230,0.10)";
			rr(g, X + 6, Y + 4, Wi - 15, 4, 2);
			g.fill();
			X += Wi;
		}
		Y += Hi;
	}
	g.fillStyle = lg(288, 0, 612, 0, {{0, "rgba(0,0,0,0.5)"}, {0.2, "rgba(0,0,0,0)"}, {0.8, "rgba(0,0,0,0)"}, {1, "rgba(0,0,0,0.5)"}});
	g.fillRect(280, 0, 340, 490);
	g.fillStyle = rg(450, 236, 5, 84, {{0, "rgba(10,8,8,0.7)"}, {1, "rgba(10,8,8,0)"}});
	g.fillRect(340, 140, 220, 150);
	g.restore();
	// the arch
	for (int I = 0; I <= 10; ++I)
	{
		const double A = Pi + (I / 10.0) * Pi;
		const double V = Rr(-10, 10);
		g.save();
		g.translate(450 + std::cos(A) * 108, 350 + std::sin(A) * 98);
		g.rotate(A + Pi / 2);
		g.fillStyle = "#241D1A"; rr(g, -18, -15, 36, 30, 6); g.fill();
		g.fillStyle = lg(0, -15, 0, 15, {{0, RYRgba(146 + V, 130 + V, 116 + V)}, {1, RYRgba(92 + V, 76 + V, 66 + V)}});
		rr(g, -16, -13, 32, 26, 6); g.fill();
		g.restore();
	}
	for (const double X : {342.0, 558.0})
	{
		for (int I = 0; I < 3; ++I)
		{
			g.fillStyle = "#241D1A"; rr(g, X - 16, 362 + I * 28, 32, 29, 6); g.fill();
			g.fillStyle = I % 2 ? "#857366" : "#78675B"; rr(g, X - 14, 364 + I * 28, 28, 25, 5); g.fill();
			g.fillStyle = "rgba(255,240,220,0.14)"; g.fillRect(X - 10, 366 + I * 28, 20, 3);
		}
	}
	g.fillStyle = rg(450, 330, 200, 520, {{0, "rgba(0,0,0,0)"}, {1, "rgba(6,5,8,0.62)"}});
	g.fillRect(0, 0, 800, 560);
}

// ---------------------------------------------------------------------------------------------------- what moves

void FView::Scene(FRYCanvas& g)
{
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Miter;
	const double Fl = 0.5 + 0.5 * std::sin(t * 11) * std::sin(t * 7.3);
	const double E = Clamp(W.H + W.Flare * 0.35 + Fl * 0.05, 0, 1.3);
	const bool bInFire = W.InFire();
	const bool bBack = W.State == EState::Won || (W.State == EState::Cool && W.StateT > 1.45);

	// inside the mouth: glow, bricks, flames, crucible, coals
	FRYPaint Glow = FRYCanvas::createRadialGradient(450, 430, 10, 450, 400, 170);
	Glow.addColorStop(0, HeatCol(0.35 + E * 0.4));
	Glow.addColorStop(0.5, HeatCol(0.12 + E * 0.36));
	Glow.addColorStop(1, HeatCol(E * 0.22));
	g.save();
	MouthPath(g);
	g.clip();
	g.fillStyle = Glow;
	g.fillRect(340, 250, 220, 200);
	g.strokeStyle = "rgba(0,0,0,0.22)";
	g.lineWidth = 2;
	for (int I = 0; I < 6; ++I) { g.beginPath(); g.moveTo(350, 280 + I * 22); g.lineTo(550, 280 + I * 22); g.stroke(); }
	for (const FFlame& F : Flames) { DrawFlame(g, F.X, 424, 20 * F.S, (26 + W.H * 92 + W.Flare * 62) * F.S, F.Ph, 0.9); }
	if (bInFire || bBack) { DrawCrucible(g); }
	DrawCoals(g, E);
	for (size_t I = 1; I < Flames.size(); I += 2)
	{
		const FFlame& F = Flames[I];
		DrawFlame(g, F.X, 438, 13 * F.S, (12 + W.H * 34 + W.Flare * 40) * F.S, F.Ph + 2, 0.75);
	}
	g.restore();

	// the fire's light on the room
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	g.fillStyle = rg(450, 380, 60, 330, {{0, RYRgba(255, 130, 50, 0.30 * E)}, {0.5, RYRgba(230, 90, 30, 0.11 * E)}, {1, RYRgba(200, 70, 20, 0)}});
	el(g, 450, 380, 330, 330);
	g.fill();
	g.fillStyle = rg(450, 486, 10, 190, {{0, RYRgba(255, 140, 60, 0.32 * E)}, {1, RYRgba(255, 120, 40, 0)}});
	g.fillRect(260, 474, 380, 60);
	g.restore();
	if (W.Gv > W.BandMax)
	{
		g.save();
		BodyPath(g);
		g.clip();
		g.fillStyle = RYRgba(220, 40, 20, 0.16 + 0.1 * std::sin(t * 12));
		g.fillRect(280, 10, 340, 480);
		g.restore();
		for (int I = 0; I < 5; ++I) { DrawFlame(g, 385 + I * 33, 296, 17, 34 + W.Over * 13 + 12 * std::sin(t * 9 + I), I * 1.7, 0.7); }
	}
	g.fillStyle = lg(0, 440, 0, 462, {{0, "#93806F"}, {1, "#54463D"}});
	rr(g, 332, 440, 236, 20, 5);
	g.fill();
	g.fillStyle = HeatCol(0.7 + E * 0.2, 0.3 * E);
	g.fillRect(350, 440, 200, 3.5);

	DrawBellows(g);
	DrawGauge(g);
	DrawMold(g);
	for (const FPuddle& Q : Puddles)
	{
		const double V = Clamp(1 - Q.Age / 4, 0, 1);
		g.fillStyle = V > 0.05 ? HeatCol(0.25 + V * 0.7) : FRYCol("#5C6165");
		el(g, Q.X, Q.Y, Q.Rad * 1.6, Q.Rad * 0.5);
		g.fill();
	}
	if (!bInFire)
	{
		DrawStream(g);
		DrawTongs(g);
		if (!bBack) { DrawCrucible(g); }
	}
	DrawBits(g);
	if (Flash > 0.01)
	{
		g.fillStyle = FlashCol.WithAlpha(Flash * 0.4);
		g.fillRect(0, 0, 800, 560);
	}
}

void FView::DrawFlame(FRYCanvas& g, double X, double Y, double Wide, double High, double Ph, double Al)
{
	static const double Cs[3][3] = {{232, 80, 30}, {246, 150, 36}, {255, 226, 130}};
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	for (int I = 0; I < 3; ++I)
	{
		const double K = 1 - I * 0.28, Hh = High * K * (0.82 + 0.18 * std::sin(t * 13 + Ph * 3 + I)), Ww = Wide * K;
		const double Sx = std::sin(t * 6.5 + Ph) * Wide * 0.42 + std::sin(t * 11 + Ph * 2) * Wide * 0.2;
		const double* C = Cs[I];
		g.fillStyle = lg(0, Y, 0, Y - Hh, {{0, RYRgba(C[0], C[1], C[2], 0.55 * Al)}, {0.7, RYRgba(C[0], C[1], C[2], 0.32 * Al)}, {1, RYRgba(C[0], C[1], C[2], 0)}});
		g.beginPath();
		g.moveTo(X - Ww * 0.5, Y);
		g.bezierCurveTo(X - Ww * 0.9, Y - Hh * 0.35, X - Ww * 0.15 + Sx * 0.4, Y - Hh * 0.55, X + Sx, Y - Hh);
		g.bezierCurveTo(X + Ww * 0.3 + Sx * 0.4, Y - Hh * 0.6, X + Ww * 0.95, Y - Hh * 0.3, X + Ww * 0.5, Y);
		g.closePath();
		g.fill();
	}
	g.restore();
}

void FView::Blob(FRYCanvas& g, const std::vector<double>& Pts, double Rad)
{
	g.beginPath();
	for (size_t I = 0; I < Pts.size(); ++I)
	{
		const double A = double(I) / double(Pts.size()) * Pi * 2;
		const double X = std::cos(A) * Rad * Pts[I], Y = std::sin(A) * Rad * Pts[I];
		if (I) { g.lineTo(X, Y); } else { g.moveTo(X, Y); }
	}
	g.closePath();
}

void FView::DrawCoals(FRYCanvas& g, double E)
{
	for (const FCoal& C : Coals)
	{
		const double Near = W.Flare * 0.55 * (1 - (C.X - 358) / 340);
		const double V = Clamp(E * 0.72 + Near + std::sin(t * C.Sp + C.Ph) * 0.10 - 0.05, 0.05, 1);
		g.save();
		g.translate(C.X, C.Y);
		g.rotate(C.Ph);
		g.fillStyle = rg(0, 0, 1, C.Rad * 1.1, {{0, HeatCol(V + 0.12)}, {0.6, HeatCol(V * 0.86)}, {1, HeatCol(V * 0.4)}});
		Blob(g, C.Pts, C.Rad);
		g.fill();
		g.strokeStyle = "rgba(20,10,8,0.55)";
		g.lineWidth = 1.3;
		g.stroke();
		g.fillStyle = RYRgba(160, 150, 145, 0.28 * (1 - V));
		el(g, -2, -C.Rad * 0.45, C.Rad * 0.5, C.Rad * 0.2, 0.3);
		g.fill();
		g.restore();
	}
}

void FView::DrawCrucible(FRYCanvas& g)
{
	const double Hot = Clamp(W.H * 1.1, 0, 1);
	const bool bInFire = W.InFire(), bReady = W.State == EState::Ready;
	const double Jx = bReady ? std::sin(t * 30) * 0.6 : 0;
	const double Heat = bInFire ? Hot : 0.55;
	g.save();
	g.translate(W.Cx + Jx, W.Cy);
	if (W.Amt > 0.05)
	{
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(0, -10, 10, 110, {{0, RYRgba(255, 170, 70, 0.35 * W.Amt)}, {1, RYRgba(255, 140, 40, 0)}});
		g.fillRect(-110, -120, 220, 220);
		g.globalCompositeOperation = ERYComp::SourceOver;
	}
	g.save();
	g.rotate(W.Tilt);
	FRYPath Outer;
	Outer.moveTo(-49, -46); Outer.lineTo(44, -46); Outer.lineTo(55, -49); Outer.lineTo(47, -34); Outer.lineTo(36, 34);
	Outer.quadraticCurveTo(34, 43, 24, 43); Outer.lineTo(-24, 43); Outer.quadraticCurveTo(-34, 43, -36, 34);
	Outer.closePath();
	g.fillStyle = lg(-48, 0, 48, 0, {{0, "#5B4238"}, {0.3, "#A57B64"}, {0.7, "#86604D"}, {1, "#4A352C"}});
	g.fill(Outer);
	g.fillStyle = lg(0, 43, 0, -46, {{0, HeatCol(0.3 + Heat * 0.5, 0.75 * Heat)}, {1, HeatCol(0.2 + Heat * 0.3, 0.15 * Heat)}});
	g.fill(Outer);
	g.strokeStyle = "#2B1D17";
	g.lineWidth = 2;
	g.stroke(Outer);
	FRYPath Inn;
	Inn.moveTo(-41, -46); Inn.lineTo(41, -46); Inn.lineTo(27, 30); Inn.quadraticCurveTo(26, 34, 21, 34);
	Inn.lineTo(-21, 34); Inn.quadraticCurveTo(-26, 34, -27, 30);
	Inn.closePath();
	g.save();
	g.clip(Inn);
	g.fillStyle = lg(0, -46, 0, 34, {{0, "#241714"}, {1, HeatCol(0.12 + Heat * 0.35)}});
	g.fillRect(-50, -50, 100, 90);
	double Lv = 99;
	if (W.Amt > 0.004)
	{
		Lv = FWork::LevelFor(W.Tilt, W.Amt);
		const auto Wy = [this, Lv](double X) { return Lv + X * W.Slosh * 0.5 + std::sin(X * 0.18 + t * 5) * 0.9; };
		g.save();
		g.rotate(-W.Tilt); // the metal stays level
		g.fillStyle = lg(0, Lv, 0, Lv + 60, {{0, "#FFF1B8"}, {0.2, "#FFC44D"}, {1, "#F07A20"}});
		g.beginPath();
		g.moveTo(-90, 90);
		for (int X = -90; X <= 90; X += 6) { g.lineTo(X, Wy(X)); }
		g.lineTo(90, 90);
		g.closePath();
		g.fill();
		g.strokeStyle = "rgba(255,252,225,0.95)";
		g.lineWidth = 2;
		g.beginPath();
		for (int X = -90; X <= 90; X += 6) { if (X == -90) { g.moveTo(X, Wy(X)); } else { g.lineTo(X, Wy(X)); } }
		g.stroke();
		for (int I = 0; I < 4; ++I) // bubbles
		{
			const double Q = t * 0.9 + I * 0.27, P = Q - std::floor(Q);
			g.strokeStyle = RYRgba(255, 250, 210, 0.8 * (1 - P));
			g.lineWidth = 1.4;
			el(g, -24 + I * 16 + std::sin(I * 5 + std::floor(Q)) * 6, Lv + 5 - P * 3, 2 + P * 5, 1 + P * 2.2);
			g.stroke();
		}
		for (int I = 0; I < 5; ++I) // darker currents
		{
			g.fillStyle = "rgba(200,80,20,0.28)";
			el(g, std::sin(t * 0.5 + I * 1.9) * 28, Lv + 12 + I * 7, 11, 2);
			g.fill();
		}
		g.restore();
	}
	if (bInFire && W.Melted < 1)
	{
		for (const FOre& O : Ore) // the lumps sink, soften and flatten one after the other
		{
			const double K = Clamp(1 - (W.Melted - O.Th) / 0.17, 0, 1);
			if (K <= 0) { continue; }
			const double Soft = Clamp((W.Melted - O.Th + 0.1) / 0.2, 0, 1);
			const double Y = O.Y + W.Melted * 16 * (O.Y < 0 ? 1 : 0.2) + (Lv < O.Y ? std::sin(t * 2 + O.X) * 1.2 : 0);
			g.save();
			g.translate(O.X, Y);
			g.rotate(O.Rot + W.Melted * 0.8);
			g.scale(1 + Soft * 0.1, K * (1 - Soft * 0.15) + 0.02);
			Blob(g, O.Pts, O.Rad * (0.55 + K * 0.45));
			FRYPaint Rock = FRYCanvas::createRadialGradient(-3, -4, 1, 0, 0, O.Rad * 1.2);
			Rock.addColorStop(0, "#8F8B88");
			Rock.addColorStop(1, "#4C4643");
			g.fillStyle = Rock;
			g.fill();
			g.fillStyle = HeatCol(0.35 + Hot * 0.4 + Soft * 0.3, Hot * 0.75 - 0.1 + Soft * 0.5);
			g.fill();
			g.strokeStyle = "rgba(25,15,12,0.6)";
			g.lineWidth = 1.2;
			g.stroke();
			g.fillStyle = "#F0B070";
			g.beginPath(); g.arc(O.Fl[0], O.Fl[1], 1.7, 0, 7); g.fill();
			g.beginPath(); g.arc(O.Fl[2], O.Fl[3], 1.2, 0, 7); g.fill();
			g.restore();
		}
	}
	g.restore();
	g.strokeStyle = "rgba(255,225,190,0.35)";
	g.lineWidth = 2;
	g.beginPath(); g.moveTo(-46, -44); g.lineTo(-42, -10); g.stroke();
	g.strokeStyle = "rgba(30,18,14,0.5)";
	g.lineWidth = 2.5;
	g.beginPath(); g.moveTo(-43, -22); g.lineTo(-36, -22); g.moveTo(36, -22); g.lineTo(43, -22); g.stroke();
	if (W.Crack > 0)
	{
		static const std::vector<FVec> Cracks[3] = {
			{{-30, -38}, {-22, -20}, {-28, -6}, {-14, 10}, {-18, 34}}, {{24, -40}, {16, -22}, {24, -8}, {12, 8}, {20, 30}}, {{-14, 10}, {0, 4}, {12, 8}}};
		for (const std::vector<FVec>& C : Cracks)
		{
			for (int Pass = 0; Pass < 2; ++Pass)
			{
				g.strokeStyle = Pass == 0 ? "rgba(255,120,40,0.5)" : "#FFE39A";
				g.lineWidth = Pass == 0 ? 5 : 2;
				const double N = double(C.size() - 1) * W.Crack;
				g.beginPath();
				g.moveTo(C[0].X, C[0].Y);
				for (int I = 1; I <= int(std::ceil(N)) && I < int(C.size()); ++I)
				{
					const double U = std::min(1.0, N - I + 1);
					const FVec& A = C[size_t(I - 1)];
					const FVec& B = C[size_t(I)];
					g.lineTo(Lerp(A.X, B.X, U), Lerp(A.Y, B.Y, U));
				}
				g.stroke();
			}
		}
	}
	g.restore();
	if (bReady)
	{
		const double P = std::fmod(t * 1.2, 1.0);
		g.strokeStyle = RYRgba(255, 211, 106, 1 - P);
		g.lineWidth = 3;
		g.beginPath(); g.arc(0, 0, 52 + P * 18, 0, 7); g.stroke();
	}
	g.restore();
}

void FView::DrawTongs(FRYCanvas& g)
{
	if (W.State != EState::Lift && W.State != EState::Pour && !(W.State == EState::Cool && W.StateT < 1.6)) { return; }
	const double A = W.Tilt * 0.55 - 0.1;
	g.save();
	g.translate(W.Cx, W.Cy);
	g.rotate(A);
	g.lineCap = ERYCap::Round;
	g.lineJoin = ERYJoin::Round;
	for (const int Jaw : {-1, 1})
	{
		FRYPath P;
		P.moveTo(Jaw < 0 ? -50 : 46, -16);
		P.lineTo(Jaw < 0 ? -56 : 50, -62);
		P.quadraticCurveTo(Jaw < 0 ? -50 : 30, -84, -30, -92);
		P.lineTo(-118, -126 - Jaw * 9);
		g.strokeStyle = "#24292C"; g.lineWidth = 9; g.stroke(P);
		g.strokeStyle = "#8D969B"; g.lineWidth = 5; g.stroke(P);
		g.strokeStyle = "rgba(255,255,255,0.3)"; g.lineWidth = 1.4; g.stroke(P);
	}
	g.fillStyle = "#4A5054"; g.beginPath(); g.arc(-30, -92, 8, 0, 7); g.fill();
	g.fillStyle = "#A8B0B5"; g.beginPath(); g.arc(-31, -93, 3.5, 0, 7); g.fill();
	g.restore();
	const double C = std::cos(A), S = std::sin(A);
	DrawGlove(g, W.Cx - 112 * C + 124 * S, W.Cy - 112 * S - 124 * C, true, A + 1.9);
}

void FView::DrawStream(FRYCanvas& g)
{
	if (W.StreamHead <= 0) { return; }
	const double Wide = 2.5 + W.Flow * 26;
	const double A = W.StreamTail, B = W.StreamHead;
	constexpr int N = 22;
	struct FPt { double X, Y, Wd; };
	FPt Pts[N + 1];
	for (int I = 0; I <= N; ++I)
	{
		const double U = A + (B - A) * I / N;
		const FVec P = W.StreamAt(U);
		Pts[I] = {P.X + std::sin(U * 14 - t * 26) * 1.3 * U, P.Y, Wide * (1.15 - U * 0.5) * (1 + 0.16 * std::sin(U * 20 - t * 34))};
	}
	const auto Rib = [&g, &Pts](double K)
	{
		g.beginPath();
		for (int I = 0; I <= 22; ++I)
		{
			const double X = Pts[I].X - Pts[I].Wd * K / 2;
			if (I) { g.lineTo(X, Pts[I].Y); } else { g.moveTo(X, Pts[I].Y); }
		}
		for (int I = 22; I >= 0; --I) { g.lineTo(Pts[I].X + Pts[I].Wd * K / 2, Pts[I].Y); }
		g.closePath();
		g.fill();
	};
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	g.fillStyle = "rgba(255,120,30,0.16)"; Rib(4.5);
	g.fillStyle = "rgba(255,140,40,0.28)"; Rib(2.3);
	g.restore();
	g.fillStyle = "#F78B25"; Rib(1.15);
	g.fillStyle = "#FFC95A"; Rib(0.8);
	g.fillStyle = "#FFF4C6"; Rib(0.35);
	if (B >= 1)
	{
		const FPt& E = Pts[N];
		const double Rad = 26 + W.Flow * 60 + std::sin(t * 40) * 3;
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(E.X, E.Y, 2, Rad, {{0, "rgba(255,230,150,0.8)"}, {1, "rgba(255,130,40,0)"}});
		g.fillRect(E.X - Rad, E.Y - Rad, Rad * 2, Rad * 2);
		g.restore();
	}
}

void FView::DrawMold(FRYCanvas& g)
{
	g.fillStyle = "rgba(0,0,0,0.38)"; el(g, 692, 512, 78, 9); g.fill();
	g.fillStyle = "#2B2F33"; rr(g, 640, 498, 22, 14, 3); g.fill(); rr(g, 720, 498, 22, 14, 3); g.fill();
	g.fillStyle = lg(0, 446, 0, 504, {{0, "#70787D"}, {0.25, "#50575B"}, {1, "#2C3134"}});
	rr(g, 624, 447, 134, 55, 7);
	g.fill();
	g.strokeStyle = "#1B1F22";
	g.lineWidth = 1.5;
	g.stroke();
	FRYPath Cav;
	Cav.moveTo(638, 447); Cav.lineTo(744, 447); Cav.lineTo(734, 490); Cav.lineTo(648, 490);
	Cav.closePath();
	g.fillStyle = "#15181A";
	g.fill(Cav);
	const double Hot = 1 - W.Cooled;
	if (W.Mold > 0.005 && W.State != EState::Won)
	{
		const double Y = W.MoldY();
		g.save();
		g.clip(Cav);
		g.fillStyle = lg(0, Y, 0, 490, {{0, IngotCol(W.Cooled)}, {1, IngotCol(W.Cooled, 0.72)}});
		g.beginPath();
		g.moveTo(630, 495);
		const double Sx = W.StreamAt(1).X;
		for (int X = 630; X <= 750; X += 4)
		{
			const double D = (X - Sx) / 9;
			g.lineTo(X, Y + std::sin(X * 0.2 + t * 12) * 1.8 * W.Ripple + W.Ripple * 4 * std::exp(-D * D));
		}
		g.lineTo(750, 495);
		g.closePath();
		g.fill();
		g.fillStyle = RYRgba(255, 255, 230, 0.15 + 0.5 * Hot);
		g.fillRect(636, Y, 110, 2);
		if (W.Cooled > 0.1 && W.Cooled < 0.85)
		{
			for (int I = 0; I < 6; ++I)
			{
				g.strokeStyle = RYRgba(40, 15, 10, 0.5 * std::sin(W.Cooled * Pi));
				g.lineWidth = 1.2;
				g.beginPath();
				g.moveTo(650 + I * 15, Y + 3); g.lineTo(656 + I * 15 + (I % 2) * 6, Y + 12 + (I * 7) % 14);
				g.stroke();
			}
		}
		g.restore();
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(691, Y, 10, 120, {{0, RYRgba(255, 150, 60, 0.42 * W.Mold * Hot)}, {1, RYRgba(255, 120, 40, 0)}});
		g.fillRect(570, Y - 120, 240, 220);
		g.restore();
	}
	g.strokeStyle = "rgba(200,210,215,0.4)";
	g.lineWidth = 2;
	g.beginPath(); g.moveTo(628, 449); g.lineTo(638, 449); g.moveTo(744, 449); g.lineTo(754, 449); g.stroke();
	for (const double X : {631.0, 751.0}) { g.fillStyle = "#8F979C"; g.beginPath(); g.arc(X, 474, 3, 0, 7); g.fill(); }
	if (W.State == EState::Won)
	{
		const auto Bar = [&g]()
		{
			g.beginPath();
			g.moveTo(-44, -32); g.lineTo(-36, -42); g.lineTo(38, -42); g.lineTo(44, -32); g.lineTo(53, 0); g.lineTo(-53, 0);
			g.closePath();
		};
		g.save();
		g.translate(691, 486 + W.IngY);
		const double Sq = Clamp(1 - W.IngV * 0.0002, 0.9, 1.1);
		g.scale(2 - Sq, Sq);
		Bar();
		g.fillStyle = lg(0, -34, 0, 0, {{0, "#B9C1C6"}, {1, "#6D757A"}});
		g.fill();
		g.strokeStyle = "#3C4246";
		g.lineWidth = 1.5;
		g.stroke();
		g.fillStyle = "#D6DCE0";
		g.beginPath();
		g.moveTo(-44, -32); g.lineTo(-36, -42); g.lineTo(38, -42); g.lineTo(44, -32);
		g.closePath();
		g.fill();
		g.stroke();
		g.fillStyle = "rgba(60,66,70,0.6)";
		g.font(15);
		g.textAlign = ERYAlign::Center;
		g.fillText(L"RY", 0, -10);
		g.textAlign = ERYAlign::Left;
		const double S = std::fmod(t * 0.6, 1.6);
		if (S < 1)
		{
			g.save();
			Bar();
			g.clip();
			g.fillStyle = "rgba(255,255,255,0.55)";
			const double X = -80 + S * 160;
			g.beginPath();
			g.moveTo(X, 4); g.lineTo(X + 12, 4); g.lineTo(X + 30, -46); g.lineTo(X + 18, -46);
			g.fill();
			g.restore();
		}
		g.restore();
	}
}

void FView::DrawBoard(FRYCanvas& g, double Angle, bool bTop)
{
	constexpr double BL = FWork::BoardLen, HL = FWork::HandleLen;
	g.save();
	g.translate(FWork::PvX, FWork::PvY);
	g.rotate(Angle);
	const double Y = bTop ? -13 : 0, Sy = bTop ? Y + 10 : Y + 3;
	g.fillStyle = lg(0, Y, 0, Y + 13, {{0, "#BC8C63"}, {0.35, "#9C7250"}, {1, "#5F4029"}});
	rr(g, -BL, Y, BL + 8, 13, 5);
	g.fill();
	g.strokeStyle = "#34210F";
	g.lineWidth = 1.4;
	g.stroke();
	g.strokeStyle = "rgba(60,36,18,0.45)";
	g.lineWidth = 1;
	for (int I = 0; I < 3; ++I)
	{
		g.beginPath();
		g.moveTo(-BL + 8, Y + 4 + I * 3);
		g.bezierCurveTo(-120, Y + 2 + I * 3.4, -70, Y + 6 + I * 2, -6, Y + 4 + I * 3);
		g.stroke();
	}
	for (int I = 0; I < 8; ++I)
	{
		const double X = -BL + 14 + I * 20;
		g.fillStyle = "#7A5A1E"; g.beginPath(); g.arc(X, Sy, 2.6, 0, 7); g.fill();
		g.fillStyle = "#E8C46A"; g.beginPath(); g.arc(X - 0.6, Sy - 0.7, 1.4, 0, 7); g.fill();
	}
	if (bTop)
	{
		g.fillStyle = "#4A3220"; rr(g, -HL - 6, Y + 2, 48, 9, 4); g.fill();
		g.fillStyle = lg(0, Y - 5, 0, Y + 17, {{0, "#E98A52"}, {1, "#A3461A"}});
		rr(g, -HL - 14, Y - 4, 30, 21, 8);
		g.fill();
		g.strokeStyle = "#5A260D";
		g.lineWidth = 1.2;
		g.stroke();
		g.strokeStyle = "rgba(70,28,8,0.5)";
		for (int I = 0; I < 4; ++I) { g.beginPath(); g.moveTo(-HL - 8 + I * 6, Y - 2); g.lineTo(-HL - 8 + I * 6, Y + 15); g.stroke(); }
	}
	else
	{
		// the inlet flap, and the air it lets in
		g.save();
		g.translate(-104, 13);
		g.rotate(W.Flap * 0.6);
		g.fillStyle = "#3A2318";
		rr(g, 0, 0, 34, 5, 2);
		g.fill();
		g.restore();
		if (W.Flap > 0.3)
		{
			g.strokeStyle = RYRgba(230, 235, 240, 0.5 * W.Flap);
			g.lineWidth = 1.5;
			for (int I = 0; I < 3; ++I)
			{
				const double K = std::fmod(t * 3 + I * 0.33, 1.0);
				g.beginPath(); g.moveTo(-98 + I * 12, 44 - K * 24); g.lineTo(-98 + I * 12, 36 - K * 24); g.stroke();
			}
		}
	}
	g.restore();
}

void FView::DrawBellows(FRYCanvas& g)
{
	constexpr double B0 = -0.10;
	const double Open = (BoardTh - FWork::ThMin) / (FWork::ThMax - FWork::ThMin);
	const auto At = [](double Rad, double A) { return FVec{FWork::PvX - std::cos(A) * Rad, FWork::PvY - std::sin(A) * Rad}; };
	g.fillStyle = "rgba(0,0,0,0.35)"; el(g, 170, 488, 110, 9); g.fill();
	for (const double X : {112.0, 226.0})
	{
		g.fillStyle = lg(X - 7, 0, X + 7, 0, {{0, "#5A3E28"}, {0.5, "#93694A"}, {1, "#4A3220"}});
		g.fillRect(X - 7, 426, 14, 62);
	}
	g.fillStyle = "#6B4A30"; g.fillRect(106, 462, 126, 8);
	g.fillStyle = "rgba(255,220,180,0.16)"; g.fillRect(106, 462, 126, 2);
	// nozzle, swelling with the air
	const double Pw = 1 + W.Air * 1.2;
	g.fillStyle = lg(0, 404, 0, 430, {{0, "#A8B0B5"}, {0.4, "#6E767B"}, {1, "#34393C"}});
	g.beginPath();
	g.moveTo(256, 399 - Pw); g.lineTo(288, 412); g.lineTo(334, 417); g.lineTo(334, 431); g.lineTo(288, 428); g.lineTo(256, 426 + Pw);
	g.closePath();
	g.fill();
	g.strokeStyle = "#22272A";
	g.lineWidth = 1.5;
	g.stroke();
	g.fillStyle = "#A0522D";
	g.fillRect(284, 409, 7, 21);
	g.fillRect(326, 414, 7, 19);
	// leather folds
	constexpr int N = 10;
	FVec Pr = At(20, B0), PrO = At(150, B0);
	for (int I = 1; I <= N; ++I)
	{
		const double A = B0 + (BoardTh - B0) * I / N;
		const bool bRidge = I % 2 == 1;
		const double Bul = std::sin(double(I) / N * Pi);
		const double Rad = (bRidge ? 158 + (1 - Open) * 9 : 143 + (1 - Open) * 3) + Bul * (6 + W.Air * 5);
		const FVec O = At(Rad, A), Q = At(20, A);
		g.beginPath();
		g.moveTo(Pr.X, Pr.Y); g.lineTo(PrO.X, PrO.Y); g.lineTo(O.X, O.Y); g.lineTo(Q.X, Q.Y);
		g.closePath();
		g.fillStyle = lg(PrO.X, 0, Pr.X, 0, {{0, bRidge ? "#A5663C" : "#6A3C24"}, {1, bRidge ? "#7B4629" : "#47281A"}});
		g.fill();
		g.strokeStyle = "rgba(30,15,8,0.55)";
		g.lineWidth = 1;
		g.stroke();
		if (bRidge)
		{
			g.strokeStyle = "rgba(255,205,150,0.3)";
			g.lineWidth = 1.4;
			g.beginPath(); g.moveTo(O.X + 3, O.Y); g.lineTo(Q.X, Q.Y); g.stroke();
		}
		Pr = Q;
		PrO = O;
	}
	DrawBoard(g, B0, false);
	DrawBoard(g, BoardTh, true);
	g.fillStyle = "#4A5054"; g.beginPath(); g.arc(FWork::PvX, FWork::PvY, 12, 0, 7); g.fill();
	g.fillStyle = "#9AA3A8"; g.beginPath(); g.arc(FWork::PvX - 1, FWork::PvY - 1, 6, 0, 7); g.fill();
	if (W.State == EState::Melt && !W.bGrab && !HasResult())
	{
		const FVec Hd = W.Handle(BoardTh);
		const double K = std::fmod(t * 1.1, 1.0);
		g.strokeStyle = RYRgba(242, 166, 35, 1 - K);
		g.lineWidth = 3;
		g.beginPath(); g.arc(Hd.X, Hd.Y - 6, 20 + K * 14, 0, 7); g.stroke();
	}
}

void FView::DrawGauge(FRYCanvas& g)
{
	// 38 lower than in the concept: the game's header strip is taller there
	constexpr double X = 696, Y = 156, Rad = 62;
	const auto A = [](double V) { return Pi * 0.75 + V * Pi * 1.5; };
	const bool bRed = W.Gv > W.BandMax;
	g.strokeStyle = "#7A4A28";
	g.lineWidth = 6;
	g.beginPath(); g.moveTo(X - 46, Y + 44); g.quadraticCurveTo(620, 234, 578, 246); g.stroke();
	g.strokeStyle = "#C98A55";
	g.lineWidth = 2.5;
	g.stroke();
	g.save();
	if (bRed) { g.translate(std::sin(t * 60) * 1.5, std::cos(t * 53) * 1.5); }
	g.fillStyle = "rgba(0,0,0,0.4)"; g.beginPath(); g.arc(X + 3, Y + 5, Rad + 9, 0, 7); g.fill();
	g.fillStyle = lg(X - Rad, Y - Rad, X + Rad, Y + Rad, {{0, "#F0CE85"}, {0.5, "#9C7230"}, {1, "#5E4018"}});
	g.beginPath(); g.arc(X, Y, Rad + 8, 0, 7); g.fill();
	FRYPaint Face = FRYCanvas::createRadialGradient(X, Y - 10, 5, X, Y, Rad);
	Face.addColorStop(0, "#F3EBD8");
	Face.addColorStop(1, "#CDBF9F");
	g.fillStyle = Face;
	g.beginPath(); g.arc(X, Y, Rad, 0, 7); g.fill();
	const auto Band = [&](double V0, double V1, const char* Col)
	{
		g.strokeStyle = Col;
		g.lineWidth = 12;
		g.beginPath(); g.arc(X, Y, Rad - 12, A(V0), A(V1)); g.stroke();
	};
	Band(0, W.BandMin, "#5F93AD");
	Band(W.BandMin, W.BandMax, W.Gv >= W.BandMin && !bRed && std::sin(t * 6) > 0 ? "#7BD06A" : "#5DAA4E");
	Band(W.BandMax, 1, bRed && std::sin(t * 18) > 0 ? "#FF5A3C" : "#B8322A");
	g.strokeStyle = "#2A2420";
	for (int I = 0; I <= 20; ++I)
	{
		const double An = A(I / 20.0), Q = I % 5 == 0 ? 11 : 6;
		g.lineWidth = I % 5 == 0 ? 2 : 1;
		g.beginPath();
		g.moveTo(X + std::cos(An) * (Rad - 4), Y + std::sin(An) * (Rad - 4));
		g.lineTo(X + std::cos(An) * (Rad - 4 - Q), Y + std::sin(An) * (Rad - 4 - Q));
		g.stroke();
	}
	g.fillStyle = "#3A302A";
	g.font(12);
	g.textAlign = ERYAlign::Center;
	g.fillText(L"ISI", X, Y + 34);
	const double Needle = A(Clamp(W.Gv, -0.02, 1.04));
	g.save();
	g.translate(X + 2, Y + 3);
	g.rotate(Needle);
	g.fillStyle = "rgba(0,0,0,0.25)";
	g.beginPath(); g.moveTo(-14, -3); g.lineTo(46, 0); g.lineTo(-14, 3); g.fill();
	g.restore();
	g.save();
	g.translate(X, Y);
	g.rotate(Needle);
	g.fillStyle = "#B8322A";
	g.beginPath(); g.moveTo(-15, -3.6); g.lineTo(47, -0.6); g.lineTo(47, 0.6); g.lineTo(-15, 3.6); g.closePath(); g.fill();
	g.restore();
	g.fillStyle = "#3A302A"; g.beginPath(); g.arc(X, Y, 7, 0, 7); g.fill();
	g.fillStyle = "#C9A050"; g.beginPath(); g.arc(X - 1, Y - 1, 3.6, 0, 7); g.fill();
	g.fillStyle = "rgba(255,255,255,0.22)"; el(g, X - 18, Y - 28, 30, 15, -0.6); g.fill();
	g.restore();

	// progress: melting, then the mould, then cooling
	const bool bLow = W.State == EState::Lift || W.State == EState::Pour;
	const bool bMelt = W.InFire() || W.State == EState::Lift;
	const bool bPour = W.State == EState::Pour;
	const double Bx = bLow ? 440 : 622, By = bLow ? 494 : 242, Bw = 148;
	const double V = Clamp(bMelt ? W.Melted : bPour ? W.Mold : W.Cooled, 0, 1);
	g.fillStyle = "rgba(20,24,31,0.88)"; rr(g, Bx, By, Bw, 40, 10); g.fill();
	g.fillStyle = "#E9E2D2";
	g.font(11);
	g.textAlign = ERYAlign::Left;
	g.fillText(bMelt ? L"ERİME" : bPour ? L"KALIP" : L"SOĞUMA", Bx + 12, By + 16);
	g.textAlign = ERYAlign::Right;
	g.fillText(Fmt(L"%%%d", int(std::floor(V * 100))), Bx + Bw - 12, By + 16);
	g.textAlign = ERYAlign::Left;
	g.fillStyle = "#0B0E13"; rr(g, Bx + 10, By + 22, Bw - 20, 10, 5); g.fill();
	g.save();
	rr(g, Bx + 10, By + 22, Bw - 20, 10, 5);
	g.clip();
	if (W.State == EState::Cool || W.State == EState::Won) { g.fillStyle = "#8FB3C4"; }
	else if (bRed && bMelt) { g.fillStyle = "#B8322A"; }
	else { g.fillStyle = lg(Bx, 0, Bx + Bw, 0, {{0, "#E85D24"}, {1, "#FFD36A"}}); }
	g.fillRect(Bx + 10, By + 22, (Bw - 20) * V, 10);
	g.restore();
}

void FView::DrawBits(FRYCanvas& g)
{
	for (const FBit& P : Bits)
	{
		const double K = P.Life / P.Max;
		if (P.K == FBit::Smoke || P.K == FBit::Steam)
		{
			const bool bSm = P.K == FBit::Smoke;
			const double Al = (bSm ? 0.7 : 0.34) * std::min(1.0, K * 1.5) * std::min(1.0, (1 - K) * 6 + 0.1);
			const FRYCol C = bSm ? RYRgba(52, 46, 46, Al) : RYRgba(236, 242, 246, Al);
			g.fillStyle = rg(P.X, P.Y, 0, P.Rad, {{0, C}, {1, C.WithAlpha(0)}});
			g.beginPath(); g.arc(P.X, P.Y, P.Rad, 0, 7); g.fill();
		}
		else if (P.K == FBit::Air)
		{
			g.strokeStyle = RYRgba(240, 246, 250, 0.5 * K);
			g.lineWidth = 2.4 * K + 0.5;
			g.beginPath();
			g.moveTo(P.X - P.Rad * 2.6, P.Y + std::sin(P.Ph) * 3);
			g.quadraticCurveTo(P.X - P.Rad, P.Y - 4, P.X, P.Y);
			g.arc(P.X, P.Y - P.Rad * 0.4, P.Rad * 0.4, Pi / 2, -Pi * 0.7, true);
			g.stroke();
		}
		else if (P.K == FBit::Melt)
		{
			g.fillStyle = "rgba(255,130,40,0.3)"; g.beginPath(); g.arc(P.X, P.Y, P.Rad * 2.4, 0, 7); g.fill();
			g.fillStyle = "#FFD36A"; el(g, P.X, P.Y, P.Rad, P.Rad * (1 + std::min(0.8, std::fabs(P.VY) * 0.002))); g.fill();
		}
	}
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	g.lineCap = ERYCap::Round;
	for (const FBit& P : Bits)
	{
		if (P.K != FBit::Spark) { continue; }
		const double K = P.Life / P.Max;
		ln(g, P.X, P.Y, P.X - P.VX * 0.035, P.Y - P.VY * 0.035, P.Rad, HeatCol(0.45 + K * 0.5, K * 1.6));
	}
	g.restore();
}

void FView::DrawGlove(FRYCanvas& g, double X, double Y, bool bClosed, double Rot)
{
	const FRYCol Skin("#D3A56E"), Edge("#6E4A26");
	g.save();
	g.translate(X, Y);
	g.rotate(Rot);
	g.lineJoin = ERYJoin::Round;
	g.fillStyle = "#E0662A"; rr(g, -13, 16, 26, 17, 4); g.fill();
	g.strokeStyle = "#7E3411"; g.lineWidth = 1.6; g.stroke();
	g.fillStyle = "#B34C1B"; g.fillRect(-12, 17, 24, 4);
	g.strokeStyle = Edge;
	g.lineWidth = 1.6;
	if (bClosed)
	{
		g.fillStyle = Skin; rr(g, -15, -11, 30, 29, 9); g.fill(); g.stroke();
		for (int I = 0; I < 4; ++I)
		{
			g.fillStyle = I % 2 ? "#C9995F" : "#DBB07A";
			rr(g, -15 + I * 7.4, -14, 7.6, 17, 3.6); g.fill(); g.stroke();
		}
		g.save();
		g.rotate(0.15);
		g.fillStyle = "#E0B580"; rr(g, -17, 1, 22, 9, 4.4); g.fill(); g.stroke();
		g.restore();
	}
	else
	{
		const auto Fin = [&](double Fx, double Fy, double Wi, double Hi, double A)
		{
			g.save();
			g.translate(Fx, Fy);
			g.rotate(A);
			g.fillStyle = Skin; rr(g, -Wi / 2, -Hi, Wi, Hi + 5, Wi / 2 - 0.1); g.fill(); g.stroke();
			g.fillStyle = "rgba(255,240,210,0.35)"; rr(g, -Wi / 2 + 1.6, -Hi + 2, 2, Hi * 0.6, 1); g.fill();
			g.restore();
		};
		Fin(-10, -6, 7.4, 15, -0.22);
		Fin(-3.3, -8, 7.6, 19, -0.06);
		Fin(4, -8, 7.6, 18, 0.07);
		Fin(11, -5, 7, 13, 0.24);
		Fin(-14, 8, 8, 14, -0.95);
		g.fillStyle = Skin; rr(g, -14, -10, 28, 28, 9); g.fill();
		g.strokeStyle = "rgba(110,74,38,0.6)";
		g.beginPath(); g.moveTo(-6, 8); g.quadraticCurveTo(2, 2, 10, 6); g.stroke();
	}
	g.restore();
}

void FView::DrawArrow(FRYCanvas& g)
{
	g.fillStyle = "#E9E2D2";
	g.strokeStyle = "#14181F";
	g.lineWidth = 1.5;
	g.beginPath();
	g.moveTo(mx, my); g.lineTo(mx + 4, my + 15); g.lineTo(mx + 7, my + 9); g.lineTo(mx + 13, my + 8);
	g.closePath();
	g.fill();
	g.stroke();
}

void FView::Hud(FRYCanvas& g)
{
	for (const FPop& P : Pops)
	{
		const double K = P.Age / 1.1;
		const double Sc = K < 0.18 ? eob(K / 0.18) : 1;
		g.save();
		g.globalAlpha = Clamp(K > 0.7 ? 1 - (K - 0.7) / 0.3 : 1, 0, 1);
		g.translate(P.X, P.Y - K * 26);
		g.scale(Sc, Sc);
		g.font(P.Size);
		g.textAlign = ERYAlign::Center;
		g.lineWidth = std::max(3.0, P.Size * 0.2);
		g.strokeStyle = "rgba(20,24,31,0.9)";
		g.lineJoin = ERYJoin::Round;
		g.strokeText(P.S, 0, P.Size * 0.35);
		g.fillStyle = P.Col;
		g.fillText(P.S, 0, P.Size * 0.35);
		g.restore();
	}
}

void FView::Cursor(FRYCanvas& g)
{
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Miter;
	const double X = HandX(), Y = HandY();
	if (W.State == EState::Melt)
	{
		if (W.bGrab)
		{
			const FVec Hd = W.Handle(BoardTh);
			DrawGlove(g, Hd.X, Hd.Y - 6, true, BoardTh * 0.6 - 0.15);
		}
		else { DrawGlove(g, CuX, CuY, false, Clamp(CuVX * 0.0005, -0.4, 0.4)); }
	}
	else if (W.State == EState::Ready)
	{
		const bool bNear = std::fabs(X - W.Cx) < 75 && std::fabs(Y - W.Cy) < 75;
		const double O = bNear ? 0.3 : 0.8 + std::sin(t * 4) * 0.1;
		g.save();
		g.translate(CuX, CuY);
		g.rotate(0.7);
		g.lineCap = ERYCap::Round;
		for (const int Jaw : {-1, 1})
		{
			FRYPath P;
			P.moveTo(70, -Jaw * (4 + O * 9));
			P.lineTo(0, 0);
			P.quadraticCurveTo(-18, Jaw * (14 + O * 16), -46, Jaw * (3 + O * 15));
			g.strokeStyle = "#24292C"; g.lineWidth = 9; g.stroke(P);
			g.strokeStyle = "#939CA1"; g.lineWidth = 5; g.stroke(P);
			g.strokeStyle = "rgba(255,255,255,0.35)"; g.lineWidth = 1.3; g.stroke(P);
		}
		g.fillStyle = "#C5CCD0"; g.beginPath(); g.arc(0, 0, 5.5, 0, 7); g.fill();
		g.restore();
		DrawGlove(g, CuX + 52, CuY + 46, true, -0.7);
	}
	else if (W.State == EState::Pour)
	{
		g.strokeStyle = "rgba(233,226,210,0.8)";
		g.lineWidth = 2;
		g.beginPath(); g.arc(X, Y, 8, 0, 7); g.stroke();
		if (!W.bDown || W.Tilt < 0.25)
		{
			const double K = std::fmod(t * 1.2, 1.0);
			const double Ax = X + 18 + K * 26;
			g.fillStyle = RYRgba(242, 166, 35, 1 - K);
			g.beginPath(); g.moveTo(Ax, Y - 8); g.lineTo(Ax + 13, Y); g.lineTo(Ax, Y + 8); g.fill();
		}
	}
	else if (W.State != EState::Lift) { DrawArrow(g); }
}
}

std::unique_ptr<FRYTaskLogic> RYMakeSmeltingLogic() { return std::make_unique<RYSmelting::FLogic>(); }
std::unique_ptr<FRYTaskView> RYMakeSmeltingView(FRYTaskLogic& InLogic) { return std::make_unique<RYSmelting::FView>(InLogic); }
