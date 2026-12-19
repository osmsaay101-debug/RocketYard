// Rocket Yard - G-22: dice against the house (see RYTaskDice.h). Plain C++, no engine headers.
#include "UI/TaskScreen/RYTaskDice.h"

#include <algorithm>

namespace RYDice
{

// ---------------------------------------------------------------------------------------------------- rules

void FLogic::OnStart()
{
	Bet = 0;
	BotBets = 0;
	Go(Betting);
}

void FLogic::OnInput(const FRYTaskInput& In)
{
	switch (In.Id)
	{
	case InBet:
		if (Phase == Betting && IsBet(In.A))
		{
			Bet = In.A;
			Go(BetDown);
			Event(EvBet, Bet);
		}
		break;
	case InThrow:
		if (Phase == BetDown)
		{
			Go(Thrown);
			Event(EvThrow, Bet);
		}
		break;
	case InThud: Freeze(0.07); break;
	case InRoundOver:
		if (Phase == Thrown) { Go(Over); }
		break;
	case InNext: // from Thrown too: the station refused the bet
		if (Phase == Thrown || Phase == Over)
		{
			Bet = 0;
			Go(Betting);
			Event(EvNext);
		}
		break;
	default: break;
	}
}

void FLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	// three rounds of $25, then the last card stays up
	const int Waited = StepIndex - PhaseStep;
	FRYTaskInput In;
	In.Step = StepIndex;
	if (Phase == Betting && BotBets < 3 && Waited >= 60) { ++BotBets; In.Id = InBet; In.A = 25; Out.push_back(In); }
	else if (Phase == BetDown && Waited >= 80) { In.Id = InThrow; Out.push_back(In); }
	else if (Phase == Over && BotBets < 3 && Waited >= 90) { In.Id = InNext; Out.push_back(In); }
}

// ---------------------------------------------------------------------------------------------------- drawing

/** One slide of a chip or a die */
struct FMove
{
	bool bOn = false;
	double X0 = 0, Y0 = 0, Z0 = 0, X1 = 0, Y1 = 0, Z1 = 0, T = 0, D = 1, H = 0, A0 = 0;
};

enum EGroup { Rack25, Rack50, Rack100, Bank, OnBet };

struct FChip
{
	EGroup G = Bank;
	double X = 0, Y = 0, Z = 0, Rot = 0, Sq = 0, Hop = 0;
	int C = 0;
	FMove Mv;
};

struct FCupDie { double X = 0, Y = 0, VX = 0, VY = 0, A = 0; int F = 1; };

struct FCup
{
	enum EPh { Rest, Shake, AutoShake, Back, Slam, Down, Lift, Done };
	EPh Ph = Rest;
	double X = 0, Y = 0, RX = 0, RY = 0, VX = 0, VY = 0, A = 0, AV = 0, E = 0, T = 0, Sq = 0, SqV = 0, Hit = 0, Side = 1, PVX = 0;
	double OX = 0, OY = 0, X0 = 0, Y0 = 0, A0 = 0, ToX = 0, ToY = 0;
	bool bFull = true; // the dice are in it
	FCupDie D[2];
};

struct FDie
{
	int Who = 0;
	double X = 0, Y = 0, VX = 0, VY = 0, Z = 0, VZ = 0, A = 0, W = 0, F = 0, Still = 0, Pop = 0;
	bool bRest = false;
	int Flips = 0;
	/** The faces this die turns up on its way; the last but one is the server's */
	std::vector<int> Faces;
	FMove Mv;
	int Cur() const { return Faces[std::min(size_t(Flips), Faces.size() - 1)]; }
	int Next() const { return Faces[std::min(size_t(Flips) + 1, Faces.size() - 1)]; }
};

class FView : public FRYTaskView
{
public:
	explicit FView(FLogic& InRules) : FRYTaskView(InRules), Rules(InRules)
	{
		Title = L"Zar";
		mx = 250;
		my = 420;
		DiceRng.Seed(77);
		Reset();
	}

	virtual void OnServer(const std::vector<int32_t>& Data) override;

protected:
	enum EState { StBet, StAnte, StShake, StPSum, StHouse, StHSum, StPay, StRefused };

	static constexpr double TrayX = 232, TrayY = 112, TrayW = 336, TrayH = 284;
	static constexpr double DiceDt = 1.0 / 240.0;

	virtual void OnBegin() override
	{
		Coins = Pocket = int(Rules.Param(PaCoins, 0) + 0.5);
		bClosed = Rules.Param(PaOpen, 1) < 0.5;
		SetHint();
	}
	virtual void OnDown(int Button) override;
	virtual void OnUp(int Button, bool bLost) override;
	virtual void OnMove() override { bCardHover = InCardBtn(); }
	virtual void OnEvent(const FRYTaskEvent& E) override;
	virtual void Update(double dt) override;
	virtual void PaintBg(FRYCanvas& g) override;
	virtual void Scene(FRYCanvas& g) override;
	virtual void Hud(FRYCanvas& g) override;
	virtual void Cursor(FRYCanvas& g) override;

	void Reset();
	void Go(EState To) { State = To; st = 0; }
	void SetHint();
	static FCup MakeCup(double X, double Y);
	bool OverCup() const { return std::fabs(mx - Cups[0].X) < 54 && std::fabs(my - Cups[0].Y) < 66; }
	int OverRack() const;
	static double RackX(int V) { return V == 25 ? 78 : V == 50 ? 138 : 198; }
	static EGroup RackOf(int V) { return V == 25 ? Rack25 : V == 50 ? Rack50 : Rack100; }
	bool InCardBtn() const { return bCard && mx >= 330 && mx <= 470 && my >= 350 && my <= 394; }
	void SendChip(FChip& Q, double X, double Y, double Z, double D, double Delay, double H);
	void StartBet(int V);
	void StartSlam(FCup& C, double X, double Y);
	void Message(const std::wstring& S) { Msg = S; MsgT = 2.6; }
	int Adjacent(int F) { int N; do { N = 1 + int(Rnd() * 6); } while (N == F || N == 7 - F); return N; }
	void Launch(FCup& C, int Who);
	void UpdateCup(FCup& C, double dt, int Who);
	/** One small step of the rolling dice. bShow: with dust, rings and sounds (false: only looking ahead) */
	void StepDice(std::vector<FDie>& List, FRYRng& InRng, bool bShow);
	void Bump(FDie& D, double NX, double NY, FRYRng& InRng, bool bShow);
	void MoveDice(double dt);
	/** Both dice of Who lie still (Out: the two) */
	bool AllRest(int Who, FDie* Out[2]);
	void UpdateRound();

	void DrawChip(FRYCanvas& g, const FChip& Q);
	void Face(FRYCanvas& g, int N, int Who, double Sh);
	void DrawDie(FRYCanvas& g, const FDie& D);
	void Arm(FRYCanvas& g, int Who, double GX, double GY);
	void DrawCup(FRYCanvas& g, const FCup& C, int Who);
	void Pill(FRYCanvas& g, double X, double Y, const std::wstring& S, const FRYCol& Col, double PopK);
	void DrawCard(FRYCanvas& g);

	FLogic& Rules;
	EState State = StBet;
	double st = 0, hx = 250, hy = 420, HopT = 9, BackAt = 0;
	bool bHold = false, bPaid = false;
	int PilesKey = 0;
	int Bet = 0, Mult = 0;
	int Show[2] = {0, 0};
	double Pop[2] = {0, 0};
	FCup Cups[2];
	std::vector<FDie> Dice;
	std::vector<FChip> Chips;
	FRYRng DiceRng;
	double DiceAcc = 0, CupClickT = 0, WaitT = 0;

	// the station's side
	bool bWaiting = false, bRoll = false, bClosed = false;
	int Refused = ErrNone;
	int Rolled[4] = {1, 1, 1, 1};
	int Payout = 0;
	int Coins = 0;      // what the server said last
	int Pocket = 0;     // what the screen shows (does not give the result away early)
	double PocketPop = 0;
	std::wstring Msg;
	double MsgT = 0;

	// the round's card (the game goes on after it, so it is not the base's result card)
	bool bCard = false, bCardHover = false;
	double CardT = 0;
	std::wstring CardTitle, CardSub, CardReward;
	FRYCol CardCol;
};

void FView::Reset()
{
	Go(StBet);
	Bet = Mult = 0;
	BackAt = 0;
	bHold = bPaid = false;
	Show[0] = Show[1] = 0;
	Pop[0] = Pop[1] = 0;
	bWaiting = bRoll = false;
	Refused = ErrNone;
	bCard = bCardHover = false;
	Cups[0] = MakeCup(676, 402);
	Cups[1] = MakeCup(676, 206);
	Dice.clear();
	Chips.clear();
	const auto Pile = [this](EGroup G, int N, double X, double Y, int C)
	{
		for (int I = 0; I < N; ++I)
		{
			FChip Q;
			Q.G = G; Q.X = X + (I % 2) * 1.5; Q.Y = Y; Q.Z = I * 6; Q.Rot = I * 1.1; Q.C = C;
			Chips.push_back(Q);
		}
	};
	Pile(Rack25, 1, 78, 462, 0);
	Pile(Rack50, 2, 138, 462, 0);
	Pile(Rack100, 4, 198, 462, 0);
	Pile(Bank, 7, 76, 168, 1);
	Pile(Bank, 5, 122, 176, 0);
	Pile(Bank, 6, 98, 222, 2);
	SetHint();
}

void FView::SetHint()
{
	if (bCard) { Hint = L"Tekrar oyna ya da [E] ile masadan kalk."; }
	else if (State == StBet && Pocket < 25) { Hint = L"En küçük bahis $25, cebindeki para yetmiyor. [E] ile masadan kalk."; }
	else { Hint = L"Önce bahis seç. Sonra kupayı basılı tut, sağa sola salla ve bırak."; }
}

FCup FView::MakeCup(double X, double Y)
{
	FCup C;
	C.X = C.RX = X;
	C.Y = C.RY = Y;
	C.D[0].X = -11; C.D[0].A = 0.2; C.D[0].F = 3;
	C.D[1].X = 12; C.D[1].A = -0.4; C.D[1].F = 5;
	return C;
}

int FView::OverRack() const
{
	if (my < 420 || my > 500) { return 0; }
	return std::fabs(mx - 78) < 29 ? 25 : std::fabs(mx - 138) < 29 ? 50 : std::fabs(mx - 198) < 30 ? 100 : 0;
}

void FView::SendChip(FChip& Q, double X, double Y, double Z, double D, double Delay, double H)
{
	Q.Mv.bOn = true;
	Q.Mv.X0 = Q.X; Q.Mv.Y0 = Q.Y; Q.Mv.Z0 = Q.Z;
	Q.Mv.X1 = X; Q.Mv.Y1 = Y; Q.Mv.Z1 = Z;
	Q.Mv.T = -Delay; Q.Mv.D = D; Q.Mv.H = H;
}

// ---------------------------------------------------------------------------------------------------- the hand and the station

void FView::OnDown(int Button)
{
	if (Button != 0) { return; }
	if (bCard)
	{
		if (CardT > 0.3 && InCardBtn())
		{
			Snd(ERYTaskSfx::Click, 0.6, 1.2);
			Send(InNext);
		}
		return;
	}
	bHold = true;
	if (State == StBet)
	{
		const int V = OverRack();
		if (!V || bClosed) { return; }
		if (Pocket < V)
		{
			Message(L"Cebindeki para bu bahse yetmiyor");
			Snd(ERYTaskSfx::Thud, 0.4, 1.5);
			for (FChip& Q : Chips) { if (Q.G == RackOf(V)) { Q.Sq = 1; } }
			return;
		}
		Send(InBet, V);
	}
	else if (State == StShake && Cups[0].Ph == FCup::Rest && OverCup())
	{
		FCup& C = Cups[0];
		C.Ph = FCup::Shake;
		C.E = 0;
		C.OX = mx - C.X;
		C.OY = my - C.Y;
		C.SqV = -4;
		Snd(ERYTaskSfx::Rustle, 0.4, 1.2);
	}
}

void FView::OnUp(int Button, bool bLost)
{
	if (Button != 0) { return; }
	bHold = false;
	FCup& C = Cups[0];
	if (C.Ph != FCup::Shake) { return; }
	if (C.E < 0.3)
	{
		C.Ph = FCup::Back;
		Text(C.X, C.Y - 80, L"Biraz daha salla", "#E9E2D2", 18);
	}
	else
	{
		Send(InThrow);
	}
}

void FView::OnEvent(const FRYTaskEvent& E)
{
	switch (E.Id)
	{
	case EvBet: StartBet(int(E.A)); break;
	case EvThrow:
		bWaiting = true;
		WaitT = 0;
		bRoll = false;
		Refused = ErrNone;
		if (State != StShake) { Go(StShake); }
		if (Cups[0].Ph == FCup::Shake) { StartSlam(Cups[0], 490, 322); }
		else { Cups[0].Ph = FCup::AutoShake; Cups[0].T = 0; Cups[0].E = 0; } // the test player has no mouse
		break;
	case EvNext: Reset(); break;
	default: break;
	}
}

void FView::OnServer(const std::vector<int32_t>& Data)
{
	if (Data.size() < size_t(DaCount)) { return; }
	Coins = Data[DaCoins];
	const int Error = Data[DaError];
	if (Error == ErrClosed) { bClosed = true; }
	if (bWaiting && Error == ErrNone)
	{
		bWaiting = false;
		bRoll = true;
		for (int I = 0; I < 4; ++I) { Rolled[I] = std::max(1, std::min(6, int(Data[size_t(I)]))); }
		Payout = std::max(0, int(Data[DaPayout]));
		Pocket = Coins - Payout; // the stake is gone; what came back shows when the chips do
		PocketPop = 1;
	}
	else if (bWaiting && Error != ErrCoinsOnly)
	{
		bWaiting = false;
		Refused = Error;
	}
	if (!bRoll && Pocket != Coins)
	{
		Pocket = Coins;
		PocketPop = 1;
		SetHint();
	}
}

void FView::StartBet(int V)
{
	Bet = V;
	Go(StAnte);
	int I = 0;
	for (FChip& Q : Chips)
	{
		if (Q.G != RackOf(V)) { continue; }
		Q.G = OnBet;
		SendChip(Q, 430, 462, I * 6, 0.5, I * 0.09, 46);
		++I;
	}
	const double X = RackX(V) + cl(mx - RackX(V), -30, 30);
	Text(X, 420, Fmt(L"$%d", V), "#F2C14E", 26);
	Ring(X, 462, 40, "#F2C14E");
	Snd(ERYTaskSfx::Click, 0.8, 1.35);
	SetHint();
}

void FView::StartSlam(FCup& C, double X, double Y)
{
	C.Ph = FCup::Slam;
	C.T = 0;
	C.X0 = C.X; C.Y0 = C.Y; C.A0 = C.A;
	C.ToX = X; C.ToY = Y;
	Snd(ERYTaskSfx::Rustle, 0.5, 0.9);
}

// ---------------------------------------------------------------------------------------------------- dice

void FView::Bump(FDie& D, double NX, double NY, FRYRng& InRng, bool bShow)
{
	const double V = std::fabs(D.VX * NX + D.VY * NY);
	if (V <= 60) { return; }
	D.W = -D.W * 0.7 + InRng.Range(-7, 7);
	D.VZ += std::min(130.0, V * 0.35);
	if (bShow)
	{
		Dust(D.X - NX * 19, D.Y - NY * 19, 4, 70, "#DCBE96");
		Ring(D.X - NX * 19, D.Y - NY * 19, 16, "#E9E2D2");
		Shake(std::min(4.0, V / 110), 0.12);
		Snd(ERYTaskSfx::Click, cl(V / 420, 0.25, 0.9), R(0.75, 0.95));
	}
}

void FView::StepDice(std::vector<FDie>& List, FRYRng& InRng, bool bShow)
{
	const double dt = DiceDt, Rad = 19;
	for (FDie& D : List)
	{
		if (D.Mv.bOn || D.bRest) { continue; }
		D.VZ -= 900 * dt;
		D.Z += D.VZ * dt;
		if (D.Z < 0)
		{
			D.Z = 0;
			if (D.VZ < -70)
			{
				const double Fall = -D.VZ;
				D.VZ *= -0.48;
				D.W += InRng.Range(-5, 5);
				if (bShow)
				{
					Dust(D.X, D.Y + 12, 2, 50, "#BED7AA");
					Snd(ERYTaskSfx::Click, cl(Fall / 400, 0.2, 0.7), R(1.0, 1.25));
				}
			}
			else { D.VZ = 0; }
		}
		double Sp = std::hypot(D.VX, D.VY);
		const double Fr = D.Z > 1 ? 0.35 : 1.25;
		const double K = std::max(0.0, 1 - Fr * dt - (D.Z > 1 ? 0 : 95 * dt / std::max(Sp, 1.0)));
		D.VX *= K; D.VY *= K; Sp *= K;
		D.W *= std::exp(-dt * 1.7);
		D.X += D.VX * dt; D.Y += D.VY * dt; D.A += D.W * dt;
		if (D.X < TrayX + Rad) { D.X = TrayX + Rad; Bump(D, 1, 0, InRng, bShow); D.VX = std::fabs(D.VX) * 0.72; }
		if (D.X > TrayX + TrayW - Rad) { D.X = TrayX + TrayW - Rad; Bump(D, -1, 0, InRng, bShow); D.VX = -std::fabs(D.VX) * 0.72; }
		if (D.Y < TrayY + Rad) { D.Y = TrayY + Rad; Bump(D, 0, 1, InRng, bShow); D.VY = std::fabs(D.VY) * 0.72; }
		if (D.Y > TrayY + TrayH - Rad) { D.Y = TrayY + TrayH - Rad; Bump(D, 0, -1, InRng, bShow); D.VY = -std::fabs(D.VY) * 0.72; }
		if (Sp > 34)
		{
			D.F += Sp * dt / 40;
			if (D.F >= 1) { D.F -= 1; ++D.Flips; }
		}
		else
		{
			D.F += ((D.F > 0.5 ? 1 : 0) - D.F) * std::min(1.0, dt * 15);
			D.W *= std::exp(-dt * 8);
			if (D.F > 0.985) { ++D.Flips; D.F = 0; }
			if (D.F < 0.015) { D.F = 0; }
		}
		if (Sp < 6 && D.Z == 0 && D.F == 0)
		{
			D.Still += dt;
			if (D.Still > 0.12)
			{
				D.bRest = true;
				D.VX = D.VY = D.W = 0;
				D.Pop = 1;
				if (bShow)
				{
					Ring(D.X, D.Y, 30, "#F2C14E");
					Snd(ERYTaskSfx::Click, 0.35, 1.5);
				}
			}
		}
		else { D.Still = 0; }
	}
	for (size_t I = 0; I < List.size(); ++I)
	{
		for (size_t J = I + 1; J < List.size(); ++J)
		{
			FDie& A = List[I];
			FDie& B = List[J];
			if (A.Mv.bOn || B.Mv.bOn || A.Who != B.Who) { continue; }
			const double DX = B.X - A.X, DY = B.Y - A.Y;
			const double Dist = std::max(0.001, std::hypot(DX, DY));
			if (Dist >= 45) { continue; }
			const double NX = DX / Dist, NY = DY / Dist, O = (45 - Dist) / 2;
			A.X -= NX * O; A.Y -= NY * O;
			B.X += NX * O; B.Y += NY * O;
			const double V = (B.VX - A.VX) * NX + (B.VY - A.VY) * NY;
			if (V < 0)
			{
				const double Im = V * 0.9;
				A.VX += Im * NX; A.VY += Im * NY;
				B.VX -= Im * NX; B.VY -= Im * NY;
				A.W -= 4; B.W += 4;
				if (V < -80 && bShow)
				{
					Spark((A.X + B.X) / 2, (A.Y + B.Y) / 2, 4, 110);
					Snd(ERYTaskSfx::Click, cl(-V / 400, 0.3, 0.8), R(1.3, 1.5));
				}
			}
		}
	}
}

void FView::Launch(FCup& C, int Who)
{
	// How the dice roll on the table is free; which face is up at the end is not. So the throw is first played ahead
	// out of sight to count how often each die turns over, and its faces are written backwards from the server's number.
	const double Pw = lp(430, 700, cl(C.E, 0, 1));
	std::vector<FDie> Pair;
	for (int Try = 0; Try < 24; ++Try)
	{
		Pair.clear();
		for (int I = 0; I < 2; ++I)
		{
			const double A = 3.14159265 + (Who ? -0.1 : 0.12) + (I ? 0.38 : -0.38) + R(-0.22, 0.22), S = Pw * R(0.85, 1.1);
			FDie D;
			D.Who = Who;
			D.X = C.X - 10 + I * 4;
			D.Y = C.Y + (I ? 24 : -18);
			D.VX = std::cos(A) * S;
			D.VY = std::sin(A) * S * 1.2;
			D.Z = 6;
			D.VZ = R(150, 250);
			D.A = A;
			D.W = R(-9, 9);
			Pair.push_back(D);
		}
		std::vector<FDie> Ahead = Pair;
		FRYRng AheadRng = DiceRng;
		const int MaxSteps = int(5.0 / DiceDt);
		for (int S = 0; S < MaxSteps && !(Ahead[0].bRest && Ahead[1].bRest); ++S) { StepDice(Ahead, AheadRng, false); }
		for (size_t I = 0; I < 2; ++I)
		{
			const size_t N = size_t(Ahead[I].Flips);
			std::vector<int>& F = Pair[I].Faces;
			F.assign(N + 2, 1);
			F[N] = Rolled[size_t(Who) * 2 + I];
			F[N + 1] = Adjacent(F[N]);
			for (size_t K = N; K-- > 0;) { F[K] = Adjacent(F[K + 1]); }
		}
		if (Ahead[0].bRest && Ahead[1].bRest) { break; }
	}
	for (const FDie& D : Pair) { Dice.push_back(D); }
	C.bFull = false;
	DiceAcc = 0;
	Snd(ERYTaskSfx::Rustle, 0.6, 1.4);
}

void FView::MoveDice(double dt)
{
	bool bRolling = false;
	for (FDie& D : Dice)
	{
		D.Pop *= std::exp(-dt * 6);
		if (D.Mv.bOn)
		{
			FMove& M = D.Mv;
			M.T += dt;
			const double P = cl(M.T / M.D, 0, 1), E = eio(P);
			D.X = lp(M.X0, M.X1, E);
			D.Y = lp(M.Y0, M.Y1, E);
			D.Z = std::sin(P * 3.14159265) * 34;
			D.A = lp(M.A0, 0, E);
			if (P >= 1) { M.bOn = false; D.Z = 0; Snd(ERYTaskSfx::Click, 0.35, 1.2); }
		}
		else if (!D.bRest) { bRolling = true; }
	}
	if (!bRolling) { DiceAcc = 0; return; }
	DiceAcc += dt;
	while (DiceAcc >= DiceDt) { DiceAcc -= DiceDt; StepDice(Dice, DiceRng, true); }
}

bool FView::AllRest(int Who, FDie* Out[2])
{
	int N = 0;
	for (FDie& D : Dice)
	{
		if (D.Who != Who) { continue; }
		if (!D.bRest) { return false; }
		if (N < 2) { Out[N++] = &D; }
	}
	return N == 2;
}

// ---------------------------------------------------------------------------------------------------- cups

void FView::UpdateCup(FCup& C, double dt, int Who)
{
	const double Pi = 3.14159265;
	C.T += dt;
	C.Hit *= std::exp(-dt * 9);
	C.SqV += (-C.Sq * 420 - C.SqV * 16) * dt;
	C.Sq += C.SqV * dt;
	double Lean = 0;
	if (C.Ph == FCup::Shake || C.Ph == FCup::AutoShake)
	{
		double GX, GY;
		if (C.Ph == FCup::Shake)
		{
			GX = cl(mx - C.OX, 560, 722);
			GY = cl(my - C.OY, 330, 440) - 16;
		}
		else
		{
			GX = C.RX + std::sin(C.T * 19) * 44;
			GY = C.RY - 16 + std::sin(C.T * 38) * 5;
			C.E = std::min(1.0, C.T * 0.9);
			if (C.T > 1.25) { StartSlam(C, 490, Who ? 232 : 322); return; }
		}
		C.VX += ((GX - C.X) * 520 - C.VX * 30) * dt;
		C.VY += ((GY - C.Y) * 420 - C.VY * 30) * dt;
		C.X += C.VX * dt;
		C.Y += C.VY * dt;
		Lean = cl(C.VX * 0.0011, -0.5, 0.5);
		if (C.Ph == FCup::Shake) { C.E = std::min(1.0, C.E + std::fabs(C.VX) * dt * 0.00085); }
		const double AX = (C.VX - C.PVX) / std::max(dt, 0.004);
		C.PVX = C.VX;
		for (int I = 0; I < 2; ++I)
		{
			FCupDie& D = C.D[I];
			D.VX += (-AX * 0.85 - D.X * 60) * dt;
			D.VY += (900 - std::fabs(AX) * 0.1) * dt;
			D.X += D.VX * dt;
			D.Y += D.VY * dt;
			D.A += D.VX * 0.05 * dt;
			const double Lo = I == 0 ? -19 : -5, Hi = I == 0 ? 5 : 19;
			if (D.X < Lo || D.X > Hi)
			{
				const double S = D.X > Hi ? 1 : -1, V = std::fabs(D.VX);
				D.X = S > 0 ? Hi : Lo;
				D.VX *= -0.55;
				if (V > 110)
				{
					D.VY = -std::min(235.0, V * R(0.35, 0.8));
					D.F = Adjacent(D.F);
					C.Hit = 1;
					C.Side = S;
					C.SqV += 1.2;
					if (Rnd() < 0.3) { Text(C.X + S * 62, C.Y - 20 + R(-14, 14), L"tık", RYRgba(233, 226, 210, 0.9), 14); }
					if (CupClickT <= 0)
					{
						CupClickT = 0.045;
						Snd(ERYTaskSfx::Click, cl(V / 900, 0.3, 0.75), R(0.85, 1.3));
					}
				}
			}
			if (D.Y > 0) { D.Y = 0; D.VY *= -0.4; D.VX *= 0.96; }
			if (D.Y < -56) { D.Y = -56; D.VY = 30; }
		}
	}
	else if (C.Ph == FCup::Slam)
	{
		const double P = std::min(1.0, C.T / 0.3), E = P * P * (3 - 2 * P);
		C.X = lp(C.X0, C.ToX, E);
		C.Y = lp(C.Y0, C.ToY, P * P) - std::sin(P * Pi) * 90;
		C.A = lp(C.A0, -Pi, E);
		C.AV = 0;
		if (P >= 1)
		{
			C.Ph = FCup::Down;
			C.T = 0;
			C.SqV = 9;
			Shake(9, 0.3);
			Dust(C.X, C.Y + 40, 20, 260, "#BED7AA");
			Ring(C.X, C.Y + 40, 90, "#E9E2D2");
			Text(C.X, C.Y - 70, L"PAT!", "#F2A623", 30);
			for (FChip& Q : Chips) { if (!Q.Mv.bOn) { Q.Hop = R(0.5, 1); } }
			HopT = 0;
			Snd(ERYTaskSfx::Thud, 1, 0.85);
			Snd(ERYTaskSfx::Click, 0.5, 0.8);
			Send(InThud); // the hit-stop is the rules' (both copies hold)
		}
		return;
	}
	else if (C.Ph == FCup::Down)
	{
		// while the house's answer is on its way the hand keeps rattling the cup on the table
		const bool bHeld = Who == 0 && !bRoll && Refused == ErrNone;
		const double W = C.T <= 0.42 ? C.T : std::fmod(C.T, 0.42);
		C.A = -Pi + std::sin(C.T * 46) * 0.035 * std::exp(-W * 5);
		if (C.T > 0.42 && bHeld)
		{
			C.X = C.ToX + std::sin(C.T * 23) * 3 * std::exp(-W * 4);
			if (W < dt) { C.SqV += 2.5; Snd(ERYTaskSfx::Click, 0.4, R(0.8, 1.1)); }
		}
		else if (C.T > 0.42)
		{
			C.Ph = FCup::Lift;
			C.T = 0;
			C.X0 = C.X;
			C.Y0 = C.Y;
			if (Who == 1 || bRoll)
			{
				Launch(C, Who);
				Dust(C.X - 20, C.Y + 36, 8, 120, "#BED7AA");
			}
			else
			{
				// refused: the cup comes back with the dice in it and the chips go home
				Go(StRefused);
				Message(Refused == ErrNoMoney ? L"Cebindeki para bu bahse yetmiyor"
					: Refused == ErrClosed ? L"Krupiye: Gemi kalkıyor, zar masası kapandı"
					: Refused == ErrTooFast ? L"Zarlar henüz durmadı, bir saniye bekle"
					: Refused == ErrNoAnswer ? L"Krupiye görmedi, tekrar at"
					: L"Krupiye bu bahsi kabul etmedi");
				Snd(ERYTaskSfx::Thud, 0.5, 1.4);
				int I = 0;
				for (FChip& Q : Chips)
				{
					if (Q.G != OnBet) { continue; }
					SendChip(Q, RackX(Bet) + (I % 2) * 1.5, 462, I * 6, 0.5, 0.25 + I * 0.09, 46);
					++I;
				}
			}
		}
		return;
	}
	else if (C.Ph == FCup::Lift)
	{
		const double P = std::min(1.0, C.T / 0.62), E = eio(P);
		C.X = lp(C.X0, C.RX, E);
		C.Y = lp(C.Y0, C.RY, E) - std::sin(P * Pi) * 70;
		C.A = lp(-Pi, 0, cl((P - 0.15) / 0.85, 0, 1));
		if (P >= 1) { C.Ph = FCup::Done; C.A = 0; C.AV = 0; C.SqV = 4; Snd(ERYTaskSfx::Thud, 0.3, 1.5); }
		return;
	}
	else
	{
		C.VX *= 0.8;
		C.VY *= 0.8;
		C.X += (C.RX - C.X) * std::min(1.0, dt * 10);
		C.Y += (C.RY - C.Y) * std::min(1.0, dt * 10);
		if (C.Ph == FCup::Back && std::hypot(C.X - C.RX, C.Y - C.RY) < 2) { C.Ph = FCup::Rest; }
		if (C.Ph == FCup::Rest && Who == 0 && State == StShake) { Lean = std::sin(t * 3) * 0.04; }
		for (int I = 0; I < 2; ++I)
		{
			FCupDie& D = C.D[I];
			D.X += ((I == 0 ? -11 : 12) - D.X) * dt * 6;
			D.Y = std::min(0.0, D.Y + 120 * dt);
		}
	}
	C.AV += ((Lean - C.A) * 240 - C.AV * 13) * dt;
	C.A += C.AV * dt;
}

// ---------------------------------------------------------------------------------------------------- one frame

void FView::Update(double dt)
{
	st += dt;
	hx += (mx - hx) * std::min(1.0, dt * 24);
	hy += (my - hy) * std::min(1.0, dt * 24);
	HopT += dt;
	CupClickT -= dt;
	Pop[0] *= std::exp(-dt * 5);
	Pop[1] *= std::exp(-dt * 5);
	PocketPop *= std::exp(-dt * 5);
	if (MsgT > 0) { MsgT -= dt; }
	if (bWaiting && (WaitT += dt) > 8) { bWaiting = false; Refused = ErrNoAnswer; } // the throw got lost: nothing was paid
	if (bCard) { CardT += dt; }
	if (Rnd() < dt * 4) { const double X = R(60, 740), Y = R(100, 460); Add(FRYPart::Mote, X, Y, 4).VY = R(3, 9); }
	for (FChip& Q : Chips)
	{
		if (Q.Mv.bOn)
		{
			FMove& M = Q.Mv;
			M.T += dt;
			const double P = cl(M.T / M.D, 0, 1), E = eio(P);
			Q.X = lp(M.X0, M.X1, E);
			Q.Y = lp(M.Y0, M.Y1, E);
			Q.Z = lp(M.Z0, M.Z1, E) + std::sin(P * 3.14159265) * M.H;
			if (P > 0 && P < 1) { Q.Rot += dt * 5; }
			if (P >= 1)
			{
				M.bOn = false;
				Q.Sq = 1;
				Ring(Q.X, Q.Y, 26, "#E9E2D2");
				if (Q.Z < 3) { Dust(Q.X, Q.Y + 6, 4, 60, "#BED7AA"); }
				Snd(ERYTaskSfx::Click, 0.6, R(1.5, 1.75));
			}
		}
		else if (Q.Sq > 0) { Q.Sq = Q.Sq < 0.02 ? 0 : Q.Sq * std::exp(-dt * 12); }
	}
	UpdateCup(Cups[0], dt, 0);
	UpdateCup(Cups[1], dt, 1);
	MoveDice(dt);
	UpdateRound();
}

void FView::UpdateRound()
{
	FDie* Own[2] = {nullptr, nullptr};
	FDie* House[2] = {nullptr, nullptr};
	switch (State)
	{
	case StAnte:
		if (st > 1) { Go(StShake); }
		break;
	case StShake:
		if (Cups[0].Ph == FCup::Done && AllRest(0, Own))
		{
			Show[0] = Own[0]->Cur() + Own[1]->Cur();
			Pop[0] = 1;
			Go(StPSum);
			const bool bDouble = Show[0] == 12;
			Text(400, 258, bDouble ? std::wstring(L"ÇİFT ALTI!") : Fmt(L"%d", Show[0]), "#F2C14E", bDouble ? 42 : 54);
			if (bDouble) { Spark(400, 250, 30, 380); }
			Snd(ERYTaskSfx::Ratchet, bDouble ? 0.8 : 0.35, bDouble ? 1.5 : 1.3);
		}
		break;
	case StPSum:
		if (st > 0.9 && AllRest(0, Own))
		{
			for (int I = 0; I < 2; ++I)
			{
				FMove& M = Own[I]->Mv;
				M.bOn = true;
				M.X0 = Own[I]->X; M.Y0 = Own[I]->Y;
				M.X1 = 304 + I * 46; M.Y1 = 462;
				M.T = -I * 0.08; M.D = 0.5;
				M.A0 = std::atan2(std::sin(Own[I]->A), std::cos(Own[I]->A));
			}
			Cups[1].Ph = FCup::AutoShake;
			Cups[1].T = 0;
			Go(StHouse);
		}
		break;
	case StHouse:
		if (Cups[1].Ph == FCup::Done && AllRest(1, House))
		{
			Show[1] = House[0]->Cur() + House[1]->Cur();
			Pop[1] = 1;
			Go(StHSum);
			Text(400, 258, Fmt(L"%d", Show[1]), "#8FB4E0", 54);
			Snd(ERYTaskSfx::Ratchet, 0.35, 1.0);
		}
		break;
	case StHSum:
		if (st > 1)
		{
			Mult = Bet > 0 ? Payout / Bet : 0; // the station's word, not worked out again here
			int N = 0;
			for (const FChip& C : Chips) { N += C.G == OnBet ? 1 : 0; }
			Go(StPay);
			if (Mult > 0)
			{
				std::vector<FChip*> Pay;
				for (FChip& C : Chips) { if (C.G == Bank) { Pay.push_back(&C); } }
				std::stable_sort(Pay.begin(), Pay.end(), [](const FChip* A, const FChip* B) { return A->Z > B->Z; });
				Pay.resize(std::min(Pay.size(), size_t(N * (Mult - 1))));
				for (size_t I = 0; I < Pay.size(); ++I)
				{
					Pay[I]->G = OnBet;
					SendChip(*Pay[I], 486 + double(I / 5) * 52, 462, double(I % 5) * 6, 0.55, double(I) * 0.09, 70);
				}
				BackAt = 0.75 + double(Pay.size()) * 0.09;
				Spark(400, 260, 26, 330);
				Shake(4, 0.2);
				Snd(ERYTaskSfx::Ratchet, 0.9, 1.6);
			}
			else
			{
				int I = 0;
				for (FChip& C : Chips)
				{
					if (C.G != OnBet) { continue; }
					SendChip(C, 150, 226, (N - 1 - I) * 6, 0.6, I * 0.08, 60);
					++I;
				}
				BackAt = 99;
				Snd(ERYTaskSfx::Rustle, 0.6, 0.8);
			}
		}
		break;
	case StPay:
		if (!bPaid && st > BackAt)
		{
			bPaid = true;
			int I = 0;
			for (FChip& C : Chips)
			{
				if (C.G != OnBet) { continue; }
				SendChip(C, 76 + (I % 3) * 56, 384, (I / 3) * 6, 0.5, I * 0.05, 50);
				++I;
			}
		}
		if (Pocket != Coins && st > (Mult ? BackAt + 0.6 : 0.8)) { Pocket = Coins; PocketPop = 1; }
		if (!bCard && !HasResult() && st > (Mult ? BackAt + 1.3 : 1.5))
		{
			const bool bWin = Mult > 0;
			bCard = true;
			CardT = 0;
			CardTitle = bWin ? L"KAZANDIN" : L"KAYBETTİN";
			CardSub = Fmt(L"Sen %d  ·  Kasa %d", Show[0], Show[1])
				+ (!bWin && Show[0] == Show[1] ? L"  (beraberlik kasanın)" : Mult == 3 ? L"  (çift altı)" : L"");
			CardReward = bWin ? Fmt(L"×%d   $%d", Mult, Payout) : Fmt(L"-$%d", Bet);
			CardCol = bWin ? "#F2C14E" : "#D2463A";
			bCardHover = InCardBtn();
			SetHint();
			Snd(bWin ? ERYTaskSfx::Ratchet : ERYTaskSfx::Thud, 0.6, bWin ? 1.8 : 0.6);
			Send(InRoundOver);
		}
		break;
	case StRefused:
		if (st > 1.2 && !bClosed)
		{
			Send(InNext);
			return;
		}
		break;
	default: break;
	}

	// morning came: the round on the table is played out first, then the last card closes the window
	if (bClosed && !HasResult())
	{
		const bool bIdle = State == StBet || State == StAnte || (State == StShake && !bWaiting && !bRoll && Refused == ErrNone)
			|| (State == StRefused && st > 1.6) || (bCard && CardT > 2.8);
		if (bIdle)
		{
			bCard = false;
			ShowResult(L"MASA KAPANDI", L"Krupiye: Gemi kalkıyor, zar masası kapandı.", Fmt(L"Cebinde $%d", Coins), "#8FB4E0");
			Snd(ERYTaskSfx::Thud, 0.5, 0.7);
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the table

void FView::PaintBg(FRYCanvas& g)
{
	g.fillStyle = lg(0, 80, 0, 540, {{0, "#8A6344"}, {1, "#5B3E28"}});
	g.fillRect(0, 0, 800, 560);
	for (int I = 0; I < 46; ++I)
	{
		const double Y = 82 + I * 10;
		g.strokeStyle = RYRgba(40, 24, 12, 0.1 + (I % 3) * 0.06);
		g.lineWidth = 1.2;
		g.beginPath();
		g.moveTo(0, Y);
		g.bezierCurveTo(200, Y + (I % 4) * 3 - 5, 560, Y - (I % 5) * 2 + 4, 800, Y);
		g.stroke();
	}
	const double Scratches[4][4] = {{90, 92, 130, 99}, {520, 528, 590, 521}, {770, 300, 762, 360}, {32, 380, 38, 420}};
	for (const auto& S : Scratches) { ln(g, S[0], S[1], S[2], S[3], 2, RYRgba(230, 190, 145, 0.4)); }

	// the felt
	g.fillStyle = RYRgba(0, 0, 0, 0.5);
	rr(g, 40, 98, 720, 426, 20);
	g.fill();
	g.fillStyle = rg(400, 290, 60, 470, {{0, "#3F7A55"}, {0.6, "#2C5E40"}, {1, "#1B3F2A"}});
	rr(g, 44, 102, 712, 418, 17);
	g.fill();
	g.save();
	g.clip();
	for (int I = 0; I < 2600; ++I)
	{
		const double X = std::fmod(I * 197.3, 800), Y = 96 + std::fmod(I * 83.7, 440);
		g.fillStyle = I % 2 ? RYRgba(255, 255, 255, 0.035) : RYRgba(0, 0, 0, 0.07);
		g.fillRect(X, Y, 2, 1);
	}
	// worn spots
	const double Worn[6][4] = {{180, 478, 110, 34}, {430, 466, 90, 30}, {690, 440, 70, 60}, {60, 110, 70, 40}, {740, 120, 50, 40}, {752, 514, 60, 36}};
	for (const auto& W : Worn)
	{
		g.fillStyle = rg(W[0], W[1], 2, W[2], {{0, RYRgba(190, 200, 150, 0.2)}, {1, RYRgba(190, 200, 150, 0)}});
		g.save();
		g.translate(0, W[1] * (1 - W[3] / W[2]));
		g.scale(1, W[3] / W[2]);
		el(g, W[0], W[1], W[2], W[2]);
		g.fill();
		g.restore();
	}
	// a wet glass stood here
	g.strokeStyle = RYRgba(20, 36, 24, 0.35);
	g.lineWidth = 5;
	el(g, 640, 300, 24, 24);
	g.stroke();
	g.strokeStyle = RYRgba(20, 36, 24, 0.2);
	el(g, 636, 306, 24, 24);
	g.stroke();
	// the printed places
	g.strokeStyle = RYRgba(233, 226, 210, 0.4);
	g.lineWidth = 2.5;
	el(g, 430, 462, 38, 34);
	g.stroke();
	g.font(12);
	g.textAlign = ERYAlign::Center;
	g.fillStyle = RYRgba(233, 226, 210, 0.55);
	g.fillText(L"BAHİS", 430, 512);
	g.fillText(L"KASA", 110, 270);
	rr(g, 48, 424, 180, 72, 12);
	g.stroke();
	rr(g, 48, 140, 124, 112, 12);
	g.stroke();
	g.setLineDash({6, 5});
	rr(g, 278, 434, 98, 56, 10);
	g.stroke();
	g.restore();
	// brass corners
	const double Corners[4][2] = {{44, 102}, {756, 102}, {44, 520}, {756, 520}};
	for (const auto& C : Corners)
	{
		g.fillStyle = RYRgba(0, 0, 0, 0.35);
		el(g, C[0], C[1] + 2, 15, 15);
		g.fill();
		g.fillStyle = rg(C[0] - 4, C[1] - 4, 1, 15, {{0, "#E3BC63"}, {1, "#7A5318"}});
		el(g, C[0], C[1], 13, 13);
		g.fill();
		g.strokeStyle = "#3F2A0A";
		g.lineWidth = 2;
		g.stroke();
	}
	// the tray
	const double X0 = TrayX, Y0 = TrayY, W0 = TrayW, H0 = TrayH;
	g.fillStyle = RYRgba(0, 0, 0, 0.35);
	rr(g, X0 - 16, Y0 - 10, W0 + 34, H0 + 32, 18);
	g.fill();
	g.fillStyle = lg(0, Y0 - 16, 0, Y0 + H0 + 16, {{0, "#A97C56"}, {1, "#6B4A30"}});
	rr(g, X0 - 15, Y0 - 13, W0 + 30, H0 + 28, 16);
	g.fill();
	g.strokeStyle = "#352113";
	g.lineWidth = 2.5;
	g.stroke();
	ln(g, X0, Y0 - 10, X0 + W0, Y0 - 10, 2, RYRgba(255, 225, 185, 0.45));
	g.fillStyle = rg(X0 + W0 / 2, Y0 + H0 / 2, 30, 230, {{0, "#36704C"}, {1, "#1F4A32"}});
	rr(g, X0, Y0, W0, H0, 8);
	g.fill();
	g.save();
	g.clip();
	g.fillStyle = lg(0, Y0, 0, Y0 + 20, {{0, RYRgba(0, 0, 0, 0.5)}, {1, RYRgba(0, 0, 0, 0)}});
	g.fillRect(X0, Y0, W0, 20);
	g.fillStyle = lg(X0, 0, X0 + 14, 0, {{0, RYRgba(0, 0, 0, 0.35)}, {1, RYRgba(0, 0, 0, 0)}});
	g.fillRect(X0, Y0, 14, H0);
	for (int I = 0; I < 900; ++I)
	{
		g.fillStyle = I % 2 ? RYRgba(255, 255, 255, 0.04) : RYRgba(0, 0, 0, 0.08);
		g.fillRect(X0 + std::fmod(I * 61.7, W0), Y0 + std::fmod(I * 37.9, H0), 2, 1);
	}
	g.strokeStyle = RYRgba(233, 226, 210, 0.14);
	g.lineWidth = 2;
	g.translate(400, 254);
	g.rotate(0.785);
	g.strokeRect(-56, -56, 112, 112);
	g.strokeRect(-47, -47, 94, 94);
	g.restore();
}

void FView::DrawChip(FRYCanvas& g, const FChip& Q)
{
	static const char* const Cols[3][2] = {{"#C23B30", "#7C1F18"}, {"#36577F", "#1D324D"}, {"#3A3F47", "#1B1E23"}};
	const FRYCol C0(Cols[Q.C][0]), C1(Cols[Q.C][1]);
	const double Hop = Q.Hop > 0 && HopT < 0.3 ? std::sin(HopT / 0.3 * 3.14159265) * 9 * Q.Hop : 0;
	const double S = 1 + Q.Sq * 0.14;
	if (Q.Z < 1 || Q.Mv.bOn)
	{
		g.fillStyle = RYRgba(0, 0, 0, 0.32);
		el(g, Q.X + 3 + Q.Z * 0.12, Q.Y + 7 + Hop * 0.3, 24, 20);
		g.fill();
	}
	g.save();
	g.translate(Q.X, Q.Y - Q.Z - Hop);
	g.scale(S, 1 / S);
	g.fillStyle = C1;
	el(g, 0, 5, 23, 19);
	g.fill();
	for (int I = 0; I < 4; ++I)
	{
		const double A = Q.Rot + I * 0.785, X = std::cos(A) * 23;
		if (std::sin(A) > 0) { ln(g, X, std::sin(A) * 19, X, std::sin(A) * 19 + 5, 5, "#D9D0BC"); }
	}
	g.fillStyle = lg(-20, -18, 20, 18, {{0, C0}, {1, C1}});
	el(g, 0, 0, 23, 19);
	g.fill();
	g.save();
	g.scale(1, 19.0 / 23);
	g.strokeStyle = "#E9E2D2";
	g.lineCap = ERYCap::Butt;
	g.lineWidth = 6;
	for (int I = 0; I < 8; ++I)
	{
		const double A = Q.Rot + I * 0.785;
		g.beginPath();
		g.arc(0, 0, 19.6, A - 0.15, A + 0.15);
		g.stroke();
	}
	g.restore();
	g.strokeStyle = RYRgba(20, 10, 8, 0.65);
	g.lineWidth = 1.6;
	el(g, 0, 0, 23, 19);
	g.stroke();
	g.fillStyle = "#E9E2D2";
	el(g, 0, 0, 12.5, 10);
	g.fill();
	g.strokeStyle = C1;
	g.lineWidth = 1.2;
	g.stroke();
	g.fillStyle = "#2A2320";
	g.font(11);
	g.textAlign = ERYAlign::Center;
	g.fillText(L"25", 0, 4);
	g.strokeStyle = RYRgba(255, 255, 255, 0.4);
	g.lineWidth = 1.5;
	g.beginPath();
	g.ellipse(0, 0, 21.5, 17.5, 0, 3.5, 4.9);
	g.stroke();
	g.restore();
}

void FView::Face(FRYCanvas& g, int N, int Who, double Sh)
{
	const double S = 20;
	g.fillStyle = Who ? lg(-S, -S, S, S, {{0, "#5580B4"}, {1, "#25405F"}}) : lg(-S, -S, S, S, {{0, "#FFFAEC"}, {1, "#D3C5A4"}});
	rr(g, -S, -S, 40, 40, 8);
	g.fill();
	g.strokeStyle = Who ? "#13263C" : "#6E5F42";
	g.lineWidth = 1.8;
	g.stroke();
	g.strokeStyle = RYRgba(255, 255, 255, Who ? 0.25 : 0.9);
	g.lineWidth = 1.5;
	rr(g, -S + 3, -S + 3, 34, 34, 6);
	g.stroke();
	static const int Spots[6][6][2] = {
		{{0, 0}},
		{{-1, -1}, {1, 1}},
		{{-1, -1}, {0, 0}, {1, 1}},
		{{-1, -1}, {1, -1}, {-1, 1}, {1, 1}},
		{{-1, -1}, {1, -1}, {0, 0}, {-1, 1}, {1, 1}},
		{{-1, -1}, {1, -1}, {-1, 0}, {1, 0}, {-1, 1}, {1, 1}}};
	const double Rad = N == 1 ? 5.4 : 3.9;
	for (int I = 0; I < N; ++I)
	{
		const double X = Spots[N - 1][I][0] * 10, Y = Spots[N - 1][I][1] * 10;
		g.fillStyle = Who ? "#F3EDDD" : N == 1 ? "#B8322A" : "#2A2320";
		el(g, X, Y, Rad, Rad);
		g.fill();
		g.fillStyle = Who ? RYRgba(20, 38, 60, 0.3) : RYRgba(255, 255, 255, 0.35);
		el(g, X + 0.8, Y + 1.2, 1.5, 1.2);
		g.fill();
	}
	if (Sh != 0)
	{
		g.fillStyle = Sh > 0 ? RYRgba(0, 0, 0, Sh * 0.5) : RYRgba(255, 255, 255, -Sh * 0.3);
		rr(g, -S, -S, 40, 40, 8);
		g.fill();
	}
}

void FView::DrawDie(FRYCanvas& g, const FDie& D)
{
	const double Z = D.Z, S = 1 + Z * 0.004 + D.Pop * 0.22;
	g.fillStyle = RYRgba(0, 0, 0, cl(0.42 - Z * 0.004, 0.12, 0.42));
	g.save();
	g.translate(D.X + 5 + Z * 0.3, D.Y + 7 + Z * 0.35);
	g.rotate(D.A);
	const double E = 20 + Z * 0.06;
	rr(g, -E, -E, E * 2, E * 2, 9);
	g.fill();
	g.restore();
	const double Sp = D.bRest ? 0 : std::hypot(D.VX, D.VY);
	if (Sp > 170 && !D.Mv.bOn)
	{
		const FRYCol Streak = RYRgba(255, 250, 230, cl((Sp - 170) / 500, 0, 0.5));
		for (int I = -1; I <= 1; ++I)
		{
			const double OX = -D.VY / Sp * I * 13, OY = D.VX / Sp * I * 13;
			ln(g, D.X + OX - D.VX / Sp * 26, D.Y + OY - Z - D.VY / Sp * 26, D.X + OX - D.VX * 0.1, D.Y + OY - Z - D.VY * 0.1, 2.5, Streak);
		}
	}
	g.save();
	g.translate(D.X, D.Y - Z);
	g.rotate(D.A);
	g.scale(S, S);
	// two faces of the cube share the width while it turns over
	const double A = std::cos(D.F * 3.14159265 / 2), B = std::sin(D.F * 3.14159265 / 2), W = (A + B) * 20;
	if (D.F < 0.01) { Face(g, D.Cur(), D.Who, 0); }
	else
	{
		if (B > 0.03)
		{
			g.save();
			g.translate(-W + B * 20, 0);
			g.scale(B, 1);
			Face(g, D.Next(), D.Who, -(1 - B) * 0.6);
			g.restore();
		}
		if (A > 0.03)
		{
			g.save();
			g.translate(W - A * 20, 0);
			g.scale(A, 1);
			Face(g, D.Cur(), D.Who, 1 - A);
			g.restore();
		}
	}
	g.restore();
}

void FView::Arm(FRYCanvas& g, int Who, double GX, double GY)
{
	const double EX = 800, EY = Who ? 130 : 560;
	static const char* const Cols[2][4] = {{"#E0662A", "#9C3F14", "#E3AE86", "#B97E58"}, {"#2F4B71", "#1B2F4A", "#C08A62", "#8F6040"}};
	const char* const* S = Cols[Who];
	const double Len = std::hypot(GX - EX, GY - EY);
	g.save();
	g.translate(EX, EY);
	g.rotate(std::atan2(GY - EY, GX - EX));
	g.fillStyle = RYRgba(0, 0, 0, 0.22);
	rr(g, -60, -16, Len + 46, 46, 18);
	g.fill();
	g.fillStyle = lg(0, -17, 0, 17, {{0, S[2]}, {1, S[3]}});
	rr(g, Len - 50, -15, 64, 30, 12);
	g.fill();
	g.strokeStyle = RYRgba(40, 20, 12, 0.6);
	g.lineWidth = 2.2;
	g.stroke();
	g.fillStyle = lg(0, -27, 0, 27, {{0, S[0]}, {1, S[1]}});
	g.beginPath();
	g.moveTo(-60, -34);
	g.lineTo(Len - 34, -22);
	g.lineTo(Len - 34, 22);
	g.lineTo(-60, 34);
	g.closePath();
	g.fill();
	g.stroke();
	g.fillStyle = S[1];
	rr(g, Len - 44, -24, 14, 48, 5);
	g.fill();
	g.stroke();
	g.restore();
}

void FView::DrawCup(FRYCanvas& g, const FCup& C, int Who)
{
	const bool bInAir = C.Ph == FCup::Slam || C.Ph == FCup::Lift;
	const bool bHeld = Who ? (C.Ph != FCup::Rest && C.Ph != FCup::Done)
		: (C.Ph == FCup::Shake || C.Ph == FCup::AutoShake || C.Ph == FCup::Slam || C.Ph == FCup::Down || (C.Ph == FCup::Lift && C.T < 0.5));
	const bool bUp = std::cos(C.A) > 0;
	const double Air = bInAir ? 26 : bHeld && C.Ph != FCup::Down ? 16 : 0;
	g.fillStyle = RYRgba(0, 0, 0, Air > 0 ? 0.25 : 0.4);
	el(g, C.X + 8 + Air * 0.5, C.Y + 46 + Air, 44, 15);
	g.fill();
	if (bHeld) { Arm(g, Who, C.X + 34, C.Y + 4); }

	g.save();
	g.translate(C.X, C.Y);
	g.rotate(C.A);
	g.scale(1 + C.Sq * 0.5, 1 - C.Sq);
	static const char* const Cols[2][3] = {{"#8A5230", "#4E2A16", "#B4744A"}, {"#4A5160", "#2A303B", "#6C7687"}};
	const char* const* M = Cols[Who];
	if (bUp)
	{
		g.fillStyle = M[1];
		el(g, 0, -44, 42, 14);
		g.fill();
		g.fillStyle = lg(0, -56, 0, -32, {{0, "#0D0805"}, {1, "#3B2212"}});
		el(g, 0, -44, 36, 10.5);
		g.fill();
		if (C.bFull && C.Ph != FCup::Slam && C.Ph != FCup::Down)
		{
			for (const FCupDie& D : C.D)
			{
				// only what shows over the front rim
				g.save();
				g.beginPath();
				g.rect(-70, -190, 140, 148);
				g.moveTo(36, -44);
				g.ellipse(0, -44, 36, 10.5, 0, 0, 3.1416);
				g.clip();
				g.translate(D.X, -36 + D.Y);
				g.rotate(D.A + D.Y * 0.02);
				g.scale(0.62, 0.56);
				Face(g, D.F, Who, D.Y > -14 ? 0.5 : 0);
				g.restore();
			}
		}
	}
	g.beginPath();
	g.moveTo(-42, -44);
	if (bUp) { g.bezierCurveTo(-40, -27, 40, -27, 42, -44); }
	else { g.bezierCurveTo(-40, -59, 40, -59, 42, -44); }
	g.lineTo(32, 40);
	g.bezierCurveTo(28, 54, -28, 54, -32, 40);
	g.closePath();
	g.fillStyle = lg(-42, 0, 42, 0, {{0, M[1]}, {0.3, M[2]}, {0.55, M[0]}, {1, M[1]}});
	g.fill();
	g.strokeStyle = RYRgba(25, 12, 6, 0.75);
	g.lineWidth = 2.5;
	g.stroke();
	// stitched bands, scratches and the stamp
	g.save();
	g.clip();
	for (const double Y : {-20.0, 30.0})
	{
		g.strokeStyle = M[1];
		g.lineWidth = 9;
		g.beginPath();
		g.moveTo(-44, Y - 5);
		g.quadraticCurveTo(0, Y + 15, 44, Y - 5);
		g.stroke();
		g.setLineDash({4, 4});
		g.strokeStyle = "#E3C89A";
		g.lineWidth = 1.4;
		for (const double K : {-3.0, 3.0})
		{
			g.beginPath();
			g.moveTo(-44, Y - 5 + K);
			g.quadraticCurveTo(0, Y + 15 + K, 44, Y - 5 + K);
			g.stroke();
		}
		g.setLineDash({});
	}
	g.strokeStyle = RYRgba(255, 220, 180, 0.2);
	g.lineWidth = 1.5;
	g.beginPath();
	g.moveTo(-24, 2); g.lineTo(-12, 12);
	g.moveTo(14, -2); g.lineTo(20, 14);
	g.stroke();
	g.translate(0, 8);
	g.rotate(0.785);
	g.strokeStyle = RYRgba(227, 200, 154, 0.7);
	g.lineWidth = 2;
	g.strokeRect(-7, -7, 14, 14);
	g.restore();
	if (bUp)
	{
		g.strokeStyle = M[2];
		g.lineWidth = 3.5;
		g.beginPath();
		g.ellipse(0, -44, 40, 12.5, 0, 0, 3.1416);
		g.stroke();
	}
	else
	{
		g.fillStyle = lg(-32, 0, 32, 0, {{0, M[2]}, {1, M[0]}});
		el(g, 0, 42, 32, 11);
		g.fill();
		g.strokeStyle = RYRgba(25, 12, 6, 0.75);
		g.lineWidth = 2;
		g.stroke();
		el(g, 0, 42, 23, 7);
		g.strokeStyle = RYRgba(227, 200, 154, 0.5);
		g.stroke();
	}
	if (bHeld)
	{
		for (int I = 0; I < 4; ++I)
		{
			const double Y = -18 + I * 11.5;
			g.fillStyle = lg(-6, 0, 42, 0, {{0, Who ? "#C08A62" : "#E3AE86"}, {1, Who ? "#8F6040" : "#B97E58"}});
			rr(g, -6 + I * 2, Y, 44 - I * 2, 12, 6);
			g.fill();
			g.strokeStyle = RYRgba(40, 20, 12, 0.65);
			g.lineWidth = 2;
			g.stroke();
			g.fillStyle = RYRgba(255, 235, 220, 0.65);
			rr(g, -3 + I * 2, Y + 2.5, 8, 6, 3);
			g.fill();
		}
	}
	g.restore();

	if (C.Hit > 0.12 && (C.Ph == FCup::Shake || C.Ph == FCup::AutoShake))
	{
		g.strokeStyle = RYRgba(255, 245, 215, C.Hit);
		g.lineWidth = 3;
		for (int I = -1; I <= 1; ++I)
		{
			const double X0 = C.X + C.Side * (50 + (1 - C.Hit) * 14);
			g.beginPath();
			g.moveTo(X0, C.Y - 8 + I * 17);
			g.lineTo(X0 + C.Side * 13, C.Y - 8 + I * 23);
			g.stroke();
		}
	}
	if (C.Ph == FCup::Shake)
	{
		g.strokeStyle = RYRgba(20, 24, 31, 0.7);
		g.lineWidth = 9;
		g.beginPath();
		g.arc(C.X, C.Y, 80, -2.5, -0.64);
		g.stroke();
		g.strokeStyle = C.E > 0.3 ? "#8CC56E" : "#F2A623";
		g.lineWidth = 5;
		g.beginPath();
		g.arc(C.X, C.Y, 80, -2.5, -2.5 + 1.86 * std::max(0.01, C.E));
		g.stroke();
	}
}

void FView::Pill(FRYCanvas& g, double X, double Y, const std::wstring& S, const FRYCol& Col, double PopK)
{
	g.save();
	g.translate(X, Y);
	const double K = 1 + PopK * 0.35;
	g.scale(K, K);
	g.font(15);
	const double W = g.measureText(S) + 24;
	rr(g, -W / 2, -14, W, 28, 14);
	g.fillStyle = RYRgba(20, 24, 31, 0.92);
	g.fill();
	g.strokeStyle = Col;
	g.lineWidth = 2;
	g.stroke();
	g.fillStyle = "#E9E2D2";
	g.textAlign = ERYAlign::Center;
	g.fillText(S, 0, 5);
	g.restore();
}

void FView::Scene(FRYCanvas& g)
{
	// the lamp over the table
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	g.fillStyle = rg(400 + std::sin(t * 0.8) * 10, 250, 30, 380, {{0, RYRgba(255, 215, 140, 0.13 + 0.012 * std::sin(t * 5))}, {1, RYRgba(255, 215, 140, 0)}});
	g.fillRect(0, 60, 800, 500);
	g.restore();

	static const int Bets[3] = {25, 50, 100};
	if (State == StBet)
	{
		const int Under = OverRack();
		for (int I = 0; I < 3; ++I)
		{
			if (Pocket < Bets[I]) { continue; }
			const double A = Under == Bets[I] ? 0.95 : 0.3 + 0.25 * std::sin(t * 4 - I * 0.9);
			g.strokeStyle = RYRgba(242, 193, 78, A);
			g.lineWidth = 3;
			el(g, RackX(Bets[I]), 465, 29, 25);
			g.stroke();
		}
	}
	// the house's piles lie behind every other chip: one kept picture while they stand still
	const auto Behind = [](const FChip* A, const FChip* B) { return A->Y != B->Y ? A->Y < B->Y : A->Z < B->Z; };
	std::vector<const FChip*> Piles, Ch;
	bool bStill = HopT >= 0.3;
	for (const FChip& Q : Chips)
	{
		if (Q.G == Bank) { Piles.push_back(&Q); bStill = bStill && !Q.Mv.bOn && Q.Sq <= 0; }
		else { Ch.push_back(&Q); }
	}
	std::stable_sort(Piles.begin(), Piles.end(), Behind);
	std::stable_sort(Ch.begin(), Ch.end(), Behind);
	if (bStill)
	{
		const int Key = int(Piles.size()); // the top chips leave first, so the number says which ones are left
		if (Key != PilesKey) { DropLayer(PilesKey); PilesKey = Key; }
		g.drawImage(Layer(g, Key, [this, &Piles](FRYCanvas& C) { for (const FChip* Q : Piles) { DrawChip(C, *Q); } }), 0, 0);
	}
	else { for (const FChip* Q : Piles) { DrawChip(g, *Q); } }
	for (const FChip* Q : Ch) { if (!Q->Mv.bOn) { DrawChip(g, *Q); } }
	g.font(13);
	g.textAlign = ERYAlign::Center;
	for (const int V : Bets)
	{
		g.fillStyle = State != StBet ? RYRgba(233, 226, 210, 0.45) : Pocket < V ? FRYCol("#D2463A") : FRYCol("#F2C14E");
		g.fillText(Fmt(L"$%d", V), RackX(V), 511);
	}
	g.textAlign = ERYAlign::Left;

	std::vector<const FDie*> Ds;
	for (const FDie& D : Dice) { Ds.push_back(&D); }
	std::stable_sort(Ds.begin(), Ds.end(), [](const FDie* A, const FDie* B) { return A->Y < B->Y; });
	for (const FDie* D : Ds) { if (!D->Mv.bOn) { DrawDie(g, *D); } }
	const auto Busy = [](const FCup& C) { return C.Ph != FCup::Rest && C.Ph != FCup::Done; };
	const int First = Busy(Cups[0]) && !Busy(Cups[1]) ? 1 : 0; // the cup in a hand is drawn over the other
	DrawCup(g, Cups[First], First);
	DrawCup(g, Cups[1 - First], 1 - First);
	for (const FDie* D : Ds) { if (D->Mv.bOn) { DrawDie(g, *D); } }
	for (const FChip* Q : Ch) { if (Q->Mv.bOn) { DrawChip(g, *Q); } }

	if (Show[0]) { Pill(g, 327, State == StPSum ? 412 : 418, Fmt(L"Sen: %d", Show[0]), "#E0662A", Pop[0]); }
	if (Show[1]) { Pill(g, 400, 132, Fmt(L"Kasa: %d", Show[1]), "#5580B4", Pop[1]); }
	if (Bet && State != StAnte && State != StRefused) { Pill(g, 430, 418, Fmt(L"$%d", Bet), "#F2C14E", 0); }
	const FCup& Mine = Cups[0];
	if (State == StShake && Mine.Ph == FCup::Rest)
	{
		const double B = std::sin(t * 5) * 6;
		g.strokeStyle = RYRgba(242, 193, 78, 0.6 + 0.3 * std::sin(t * 5));
		g.lineWidth = 3.5;
		for (const int S : {-1, 1})
		{
			const double X = Mine.X + S * (58 + B);
			g.beginPath();
			g.moveTo(X - S * 7, Mine.Y - 12);
			g.lineTo(X + S * 4, Mine.Y);
			g.lineTo(X - S * 7, Mine.Y + 12);
			g.stroke();
		}
		Pill(g, 664, Mine.Y - 80, L"Basılı tut ve salla", "#F2C14E", 0);
	}
	DrawParts(g);
	if (MsgT > 0)
	{
		g.globalAlpha = cl(MsgT / 0.3, 0, 1);
		Pill(g, 400, 254, Msg, "#D2463A", 0.35 + cl((MsgT - 2.4) / 0.2, 0, 1) * 0.6);
		g.globalAlpha = 1;
	}
}

void FView::Hud(FRYCanvas& g)
{
	const wchar_t* S = L"";
	switch (State)
	{
	case StBet: S = L"Bahis seç"; break;
	case StAnte: S = L"Bahis ortada"; break;
	case StShake: S = L"Sıra sende"; break;
	case StPSum: S = L"Sen attın"; break;
	case StHouse: S = L"Kasa atıyor"; break;
	case StHSum: S = L"Karşılaştır"; break;
	case StPay: S = Mult ? L"Ödeme" : L"Kasa alıyor"; break;
	case StRefused: S = L"Bahis geri"; break;
	}
	Pill(g, 700, 44, S, State == StHouse || State == StHSum ? "#5580B4" : "#E0662A", 0);
	Pill(g, 560, 44, Fmt(L"Cebinde: $%d", Pocket), "#F2C14E", PocketPop);
	if (bCard) { DrawCard(g); }
}

void FView::DrawCard(FRYCanvas& g)
{
	const double P = cl((CardT - 0.1) / 0.45, 0, 1);
	if (P <= 0) { return; }
	const double S = eob(P);
	g.fillStyle = RYRgba(8, 10, 14, 0.5 * P);
	rr(g, 20, 80, 760, 460, 14);
	g.fill();
	g.save();
	g.translate(400, 300);
	g.scale(S, S);
	g.translate(-400, -300);
	g.fillStyle = RYRgba(0, 0, 0, 0.4);
	rr(g, 229, 190, 350, 230, 18);
	g.fill();
	rr(g, 225, 182, 350, 230, 18);
	g.fillStyle = "#14181F";
	g.fill();
	g.strokeStyle = CardCol;
	g.lineWidth = 3;
	g.stroke();
	g.textAlign = ERYAlign::Center;
	g.fillStyle = CardCol;
	g.font(32);
	g.fillText(CardTitle, 400, 232);
	g.fillStyle = RYRgba(233, 226, 210, 0.85);
	g.font(15, false);
	g.fillText(CardSub, 400, 266);
	g.fillStyle = "#E9E2D2";
	g.font(26);
	g.fillText(CardReward, 400, 312);
	rr(g, 330, 350, 140, 44, 12);
	g.fillStyle = bCardHover ? "#F07A3C" : "#E0662A";
	g.fill();
	g.fillStyle = "#E9E2D2";
	g.font(18);
	g.fillText(L"Tekrar", 400, 378);
	g.restore();
}

void FView::Cursor(FRYCanvas& g)
{
	if (bCard) { Pointer(g); return; }
	const FCup& C = Cups[0];
	if (C.Ph != FCup::Rest && C.Ph != FCup::Done && C.Ph != FCup::Back) { return; } // the hand is on the cup
	g.translate(hx, hy);
	g.rotate(-0.15);
	if (bHold) { g.scale(0.9, 0.9); }
	g.lineWidth = 2;
	g.strokeStyle = RYRgba(40, 18, 10, 0.85);
	g.fillStyle = "#E0662A";
	rr(g, -8, 30, 26, 14, 4);
	g.fill();
	g.stroke();
	g.fillStyle = lg(-12, 0, 22, 0, {{0, "#F0C09A"}, {1, "#C98F68"}});
	rr(g, -13, 8, 14, 18, 7);
	g.fill();
	g.stroke();
	for (int I = 3; I > 0; --I)
	{
		rr(g, -5 + I * 6.8, bHold ? 5 : 3 + I, 8, 16, 4);
		g.fill();
		g.stroke();
	}
	rr(g, -9, 9, 30, 25, 9);
	g.fill();
	g.stroke();
	rr(g, -5, bHold ? 2 : -3, 9, 24, 4.5);
	g.fill();
	g.stroke();
}

} // namespace RYDice

std::unique_ptr<FRYTaskLogic> RYMakeDiceLogic()
{
	return std::make_unique<RYDice::FLogic>();
}

std::unique_ptr<FRYTaskView> RYMakeDiceView(FRYTaskLogic& InLogic)
{
	return std::make_unique<RYDice::FView>(static_cast<RYDice::FLogic&>(InLogic));
}
