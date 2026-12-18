// Rocket Yard - G-22: the diamond screen, rules and drawing (see RYTaskDiamond.h). Plain C++, no engine headers.
#include "UI/TaskScreen/RYTaskDiamond.h"

#include <algorithm>

namespace RYDiamond
{
constexpr double Pie = 3.14159265358979;

// ---------------------------------------------------------------------------------------------------- the rules

FDiamondLogic::FDiamondLogic()
{
	Diamond = {{-30, -12}, {-16, -27}, {16, -27}, {30, -12}, {0, 34}};
	// lock stones around the diamond: top, right, bottom, left
	const FPt Around[NumStones] = {{0, -88}, {96, 4}, {0, 96}, {-96, 4}};
	for (int Idx = 0; Idx < NumStones; ++Idx)
	{
		FStone& St = Stones[Idx];
		const FPt C = Around[Idx];
		St.CX = DiamondX + C.X;
		St.CY = DiamondY + C.Y;
		const int N = 9;
		for (int I = 0; I < N; ++I)
		{
			const double A = double(I) / N * Pie * 2 + Rock.Next() * 0.25;
			const double RX = Idx % 2 ? 40 : 52, RY = Idx % 2 ? 50 : 38;
			double X = std::cos(A) * RX * (0.82 + Rock.Next() * 0.25);
			double Y = std::sin(A) * RY * (0.82 + Rock.Next() * 0.25);
			// flat towards the diamond
			const double WX = C.X + X, WY = C.Y + Y, D = std::hypot(WX, WY);
			if (D < 46) { const double K = 46 / D; X = WX * K - C.X; Y = WY * K - C.Y; }
			St.Pts.push_back({X, Y});
		}
		for (int I = 0; I < 14; ++I)
		{
			FSpeck S;
			S.X = (Rock.Next() - 0.5) * 60; S.Y = (Rock.Next() - 0.5) * 50; S.R = 0.6 + Rock.Next() * 1.6; S.Tone = Rock.Next();
			St.Specks.push_back(S);
		}
		// the faint crack that says "this one next"
		double A = Rock.Next() * 6.28, X = 0, Y = 0;
		St.HintA.push_back({0, 0});
		for (int I = 0; I < 4; ++I) { A += (Rock.Next() - 0.5) * 1.2; X += std::cos(A) * 10; Y += std::sin(A) * 10; St.HintA.push_back({X, Y}); }
		double B = A + Pie;
		X = 0; Y = 0;
		St.HintB.push_back({0, 0});
		for (int I = 0; I < 3; ++I) { B += (Rock.Next() - 0.5) * 1.2; X += std::cos(B) * 10; Y += std::sin(B) * 10; St.HintB.push_back({X, Y}); }
		St.Tone = Rock.Next();
	}
}

bool FDiamondLogic::InPoly(double X, double Y, const FPoly& P, double OX, double OY)
{
	bool bIn = false;
	for (size_t I = 0, J = P.size() - 1; I < P.size(); J = I++)
	{
		const double XI = P[I].X + OX, YI = P[I].Y + OY, XJ = P[J].X + OX, YJ = P[J].Y + OY;
		if ((YI > Y) != (YJ > Y) && X < (XJ - XI) * (Y - YI) / (YJ - YI) + XI) { bIn = !bIn; }
	}
	return bIn;
}

void FDiamondLogic::OnStart()
{
	for (int I = 0; I < NumStones; ++I) { Order[I] = I; Hp[I] = 2; }
	for (int I = NumStones - 1; I > 0; --I) { std::swap(Order[I], Order[Rng.Int(0, I)]); }
	Next = Mistakes = 0;
	bHolding = bSwinging = bLanded = false;
	HoldT = Power = SwingT = 0;
	HitStone = -1;
	BotWait = 40;
}

void FDiamondLogic::OnInput(const FRYTaskInput& In)
{
	switch (In.Id)
	{
	case In_Press:
		if (bHolding || bSwinging || Time() < ReadySeconds) { return; }
		bHolding = true;
		HoldT = Power = 0;
		break;
	case In_Release:
		if (!bHolding) { return; }
		bHolding = false;
		bSwinging = true;
		bLanded = false;
		SwingT = 0;
		SwingPower = Power;
		TipX = In.A / 10.0;
		TipY = In.B / 10.0;
		Event(Ev_Swing, TipX, TipY, SwingPower);
		break;
	case In_Cancel:
		bHolding = false;
		break;
	default:
		break;
	}
}

void FDiamondLogic::OnStep()
{
	if (bHolding)
	{
		HoldT += Dt;
		const double Ph = std::fmod(HoldT * 1.35, 2.0);
		Power = Ph < 1 ? Ph : 2 - Ph;
	}
	if (bSwinging)
	{
		SwingT += Dt;
		if (!bLanded && SwingT >= ContactSeconds)
		{
			bLanded = true;
			Land();
		}
		if (SwingT > SwingSeconds) { bSwinging = false; }
	}
}

void FDiamondLogic::Mistake(int Kind)
{
	++Mistakes;
	Freeze(0.11);
	Event(Ev_Strike, TipX, TipY, Kind);
	if (Mistakes >= MaxMistakes) { Finish(2, 0); }
}

void FDiamondLogic::Land()
{
	HitZone = Zone(SwingPower);
	HitStone = -1;
	Freeze(HitZone == Zone_Weak ? 0.02 : (HitZone == Zone_Hard ? 0.1 : 0.06));
	if (InPoly(TipX, TipY, Diamond, DiamondX, DiamondY)) { Mistake(Strike_Diamond); return; }
	for (int I = 0; I < NumStones && HitStone < 0; ++I)
	{
		if (Hp[I] > 0 && InPoly(TipX, TipY, Stones[I].Pts, Stones[I].CX, Stones[I].CY)) { HitStone = I; }
	}
	if (HitStone < 0)
	{
		if (HitZone == Zone_Hard && std::hypot(TipX - DiamondX, TipY - DiamondY) < 150) { Mistake(Strike_Hard); }
		else { Event(Ev_Strike, TipX, TipY, Strike_Rock); }
		return;
	}
	if (HitZone == Zone_Weak) { Event(Ev_Strike, TipX, TipY, Strike_Weak); return; }
	if (HitStone != Current()) { Mistake(Strike_Wrong); return; }
	if (HitZone == Zone_Hard) { Mistake(Strike_Hard); return; }
	if (--Hp[HitStone] > 0) { Event(Ev_Strike, TipX, TipY, Strike_Crack); return; }
	++Next;
	Event(Ev_Strike, TipX, TipY, Strike_Break);
	if (Next >= NumStones) { Finish(1, Mistakes == 0 ? 2 : 1); }
}

void FDiamondLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	if (bSwinging || IsFrozen()) { BotWait = 24; return; }
	FRYTaskInput In;
	if (!bHolding)
	{
		if (--BotWait > 0) { return; }
		In.Id = In_Press;
		Out.push_back(In);
	}
	else if (Power > 0.42 && Current() >= 0)
	{
		In.Id = In_Release;
		In.A = int16_t(Stones[Current()].CX * 10);
		In.B = int16_t(Stones[Current()].CY * 10);
		Out.push_back(In);
	}
}

// ---------------------------------------------------------------------------------------------------- the picture

class FDiamondView : public FRYTaskView
{
public:
	explicit FDiamondView(FDiamondLogic& In) : FRYTaskView(In), Rules(In)
	{
		Title = L"Elmas çıkarma";
		Hint = L"Basılı tut, güç yeşildeyken bırak. Parlayan çatlaklı taştan başla.";
	}

protected:
	enum EState { Play, Free, Shatter, Over };
	enum EGem { Set, Wiggle, Fall, Held };
	struct FCrack { FPoly Pts; double Prog = 0, W = 1, Glow = 0; };
	struct FBit
	{
		enum EKind { Chip, Dust, Spark, Glint, Splash } K = Chip;
		double X = 0, Y = 0, VX = 0, VY = 0, Life = 0, Max = 1, R = 1, Rot = 0, VR = 0;
		FRYCol Col;
		bool bIce = false;
	};
	struct FPiece { FPoly Pts; double X = 0, Y = 0, VX = 0, VY = 0, Rot = 0, VR = 0, Life = 0, Tone = 0; FRYCol Col; };
	struct FWord { double X = 0, Y = 0, Life = 0, Max = 1, Size = 15; std::wstring S; FRYCol Col; };
	struct FFacet { double CX = 0, CY = 0, Tone = 0; FPoly Pts; };
	struct FGlitter { double X = 0, Y = 0, Ph = 0, Sp = 1, R = 1; };
	struct FMote { double X = 0, Y = 0, VX = 0, VY = 0, Ph = 0, R = 1; };

	virtual void OnBegin() override;
	virtual void OnDown(int Button) override { if (Button == 0) { bInside = true; Send(In_Press); } }
	virtual void OnUp(int Button, bool bLost) override;
	virtual void OnMove() override { bInside = true; }
	virtual void OnEvent(const FRYTaskEvent& E) override;
	virtual void Update(double dt) override;
	virtual void PaintBg(FRYCanvas& g) override;
	virtual void Scene(FRYCanvas& g) override;
	virtual void Hud(FRYCanvas& g) override;
	/** The chisel and hammer are drawn in the scene; over the header the plain arrow helps */
	virtual void Cursor(FRYCanvas& g) override { if (my < 74) { Pointer(g); } }

private:
	// ---- small helpers
	static void Poly(FRYCanvas& g, const FPoly& P, double OX = 0, double OY = 0, double SX = 1, double SY = 1)
	{
		g.beginPath();
		for (size_t I = 0; I < P.size(); ++I)
		{
			if (I) { g.lineTo(P[I].X * SX + OX, P[I].Y * SY + OY); } else { g.moveTo(P[I].X * SX + OX, P[I].Y * SY + OY); }
		}
		g.closePath();
	}
	static void Line(FRYCanvas& g, const FPoly& P, double OX = 0, double OY = 0)
	{
		g.beginPath();
		for (size_t I = 0; I < P.size(); ++I)
		{
			if (I) { g.lineTo(P[I].X + OX, P[I].Y + OY); } else { g.moveTo(P[I].X + OX, P[I].Y + OY); }
		}
	}
	/** The first Prog of a line of points */
	static void PartLine(FRYCanvas& g, const FPoly& P, double Prog, double OX, double OY)
	{
		const size_t Total = P.size() - 1;
		const double Upto = Prog * double(Total);
		g.beginPath();
		g.moveTo(OX + P[0].X, OY + P[0].Y);
		for (size_t I = 1; I <= Total && double(I - 1) < Upto; ++I)
		{
			const double F = std::min(1.0, Upto - double(I - 1));
			g.lineTo(OX + lp(P[I - 1].X, P[I].X, F), OY + lp(P[I - 1].Y, P[I].Y, F));
		}
	}
	static void Star(FRYCanvas& g, double X, double Y, double R1, double R2, int N, double Rot)
	{
		g.beginPath();
		for (int I = 0; I < N * 2; ++I)
		{
			const double A = Rot + I * Pie / N - Pie / 2, Rad = I % 2 ? R2 : R1;
			if (I) { g.lineTo(X + std::cos(A) * Rad, Y + std::sin(A) * Rad); } else { g.moveTo(X + std::cos(A) * Rad, Y + std::sin(A) * Rad); }
		}
		g.closePath();
	}
	static double eic(double T) { return T * T * T; }
	static FRYCol Gray(double Base, double DR, double DG, double DB) { return RYRgba(Base + DR, Base + DG, Base + DB); }
	double Half() { return Rnd() - 0.5; }

	// ---- effects
	FBit& Bit(FBit::EKind K, double X, double Y, double Max);
	void BurstDust(double X, double Y, int N, const FRYCol& Col = FRYCol("#8C7F70"));
	void Chips(double X, double Y, int N, double Speed);
	void Sparks(double X, double Y, int N);
	void Sparkle(double X, double Y, int N);
	void Word(double X, double Y, const wchar_t* S, double Max, const FRYCol& Col, double Size);
	void MakeCracks(std::vector<FCrack>& Out, double X0, double Y0, int N, double Seg, double Spread);
	void BreakStone(int Index, double X, double Y);
	void CrackDiamond(double X, double Y);
	void ShatterDiamond();
	void Strike(double X, double Y, int Kind);

	// ---- drawing
	struct FLantern { double X, Y, A; };
	FLantern Lantern() const { const double A = std::sin(t * 1.1) * 0.07; return {122 + std::sin(A) * 60, 96 + std::cos(A) * 60, A}; }
	double Flick() const { return 0.9 + std::sin(t * 13) * 0.03 + std::sin(t * 7.3 + 1) * 0.04 + std::sin(t * 23) * 0.02; }
	void DrawCrack(FRYCanvas& g, const FPoly& P, double Prog, double W, double OX, double OY, double Glow);
	void DrawLockArea(FRYCanvas& g);
	void DrawDiamond(FRYCanvas& g, double X, double Y, double Rot);
	void DrawLight(FRYCanvas& g);
	void DrawLantern(FRYCanvas& g);
	void DrawChunk(FRYCanvas& g, const FPiece& C);
	void DrawBits(FRYCanvas& g);
	void DrawPalm(FRYCanvas& g, bool bFront);
	void DrawRays(FRYCanvas& g);
	void DrawTools(FRYCanvas& g);
	void DrawWords(FRYCanvas& g);

	FDiamondLogic& Rules;
	EState State = Play;
	bool bInside = true;
	std::vector<FFacet> Facets;
	std::vector<FGlitter> Glitter;
	std::vector<FMote> Motes;
	std::vector<FPoly> Veins;

	// the chisel hand follows the mouse on a soft spring
	double TX = 470, TY = 260, TVX = 0, TVY = 0, Jolt = 0;
	double Hands = 0; // 0 below the picture .. 1 at work
	bool bStrike = false, bContact = false;
	double StrikeT = 0, StrikeGap = 0;

	std::vector<FCrack> StoneCracks[NumStones], GemCracks, RockCracks;
	double Wobble[NumStones] = {0, 0, 0, 0};
	std::vector<FBit> Bits;
	std::vector<FPiece> Chunks, Shards;
	std::vector<FWord> Words;
	double RedFlash = 0, WhiteFlash = 0;

	EGem Gem = Set;
	double GX = DiamondX, GY = DiamondY, GVY = 0, GRot = 0, GT = 0;
	double Palm = 0, EndT = 0;
	double DripT = 1.5, DripY = 0, DripVY = 0, DripGrow = 0;
	bool bDrip = false;
};

void FDiamondView::OnBegin()
{
	TX = mx; TY = my;
	// the wall goes on with the rock's numbers, so it is the concept's wall
	FRockRng Q = Rules.Rock;
	for (int J = 0; J < 9; ++J)
	{
		for (int I = 0; I < 14; ++I)
		{
			FFacet F;
			F.CX = 22 + I * 58 + (J % 2) * 29 + (Q.Next() - 0.5) * 24;
			F.CY = 80 + J * 56 + (Q.Next() - 0.5) * 22;
			const int N = 6 + int(Q.Next() * 2);
			for (int K = 0; K < N; ++K)
			{
				const double A = double(K) / N * 6.283 + Q.Next() * 0.4, Rad = 30 + Q.Next() * 16;
				F.Pts.push_back({std::cos(A) * Rad, std::sin(A) * Rad * 0.9});
			}
			F.Tone = Q.Next();
			Facets.push_back(F);
		}
	}
	for (int I = 0; I < 40; ++I)
	{
		FGlitter S;
		S.X = 40 + Q.Next() * 720; S.Y = 100 + Q.Next() * 420; S.Ph = Q.Next() * 6.28; S.Sp = 1 + Q.Next() * 2.5; S.R = 0.8 + Q.Next() * 1.4;
		Glitter.push_back(S);
	}
	for (int I = 0; I < 30; ++I)
	{
		FMote M;
		M.X = Q.Next() * 800; M.Y = 90 + Q.Next() * 440; M.VX = (Q.Next() - 0.5) * 6; M.VY = -2 - Q.Next() * 4; M.Ph = Q.Next() * 6.28; M.R = 0.6 + Q.Next() * 1.4;
		Motes.push_back(M);
	}
	for (int I = 0; I < 6; ++I)
	{
		FPoly V;
		double X = Q.Next() * 800, Y = 90 + Q.Next() * 440, A = (Q.Next() - 0.5) * 1.5;
		for (int K = 0; K < 9; ++K) { V.push_back({X, Y}); A += (Q.Next() - 0.5) * 0.7; X += std::cos(A) * 22; Y += std::sin(A) * 16; }
		Veins.push_back(V);
	}
	Snd(ERYTaskSfx::Rustle, 0.35, 0.9);
}

void FDiamondView::OnUp(int Button, bool bLost)
{
	if (Button != 0) { return; }
	if (bLost)
	{
		bInside = false;
		if (Rules.bHolding) { Send(In_Cancel); }
	}
	else if (Rules.bHolding)
	{
		// the blow lands where the chisel is, not where the mouse is
		Send(In_Release, int(std::floor(cl(TX, 0, 800) * 10 + 0.5)), int(std::floor(cl(TY, 0, 560) * 10 + 0.5)));
	}
}

// ---------------------------------------------------------------------------------------------------- effects

FDiamondView::FBit& FDiamondView::Bit(FBit::EKind K, double X, double Y, double Max)
{
	if (Bits.size() >= 400) { Bits.erase(Bits.begin()); }
	Bits.emplace_back();
	FBit& B = Bits.back();
	B.K = K; B.X = X; B.Y = Y; B.Max = Max;
	return B;
}

void FDiamondView::BurstDust(double X, double Y, int N, const FRYCol& Col)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = R(0, 6.28), Sp = R(20, 90);
		FBit& B = Bit(FBit::Dust, X + Half() * 20, Y + Half() * 20, R(0.8, 1.5));
		B.VX = std::cos(A) * Sp; B.VY = std::sin(A) * Sp - 15; B.R = R(6, 18); B.Col = Col;
	}
}

void FDiamondView::Chips(double X, double Y, int N, double Speed)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = -Pie / 2 + Half() * 2.8 - 0.5, V = Speed * R(0.4, 1.4);
		FBit& B = Bit(FBit::Chip, X, Y, R(0.9, 1.4));
		B.VX = std::cos(A) * V - 60; B.VY = std::sin(A) * V; B.R = R(1.5, 5); B.Rot = R(0, 6); B.VR = Half() * 20;
		B.Col = Rnd() < 0.5 ? "#8E857B" : "#6E665E";
	}
}

void FDiamondView::Sparks(double X, double Y, int N)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = R(0, 6.28), V = R(150, 500);
		FBit& B = Bit(FBit::Spark, X, Y, R(0.18, 0.38));
		B.VX = std::cos(A) * V; B.VY = std::sin(A) * V - 100;
	}
}

void FDiamondView::Sparkle(double X, double Y, int N)
{
	for (int I = 0; I < N; ++I)
	{
		FBit& B = Bit(FBit::Glint, X + (N > 1 ? Half() * 70 : 0), Y + (N > 1 ? Half() * 60 : 0), R(0.5, 1.1));
		B.R = R(4, 13); B.Rot = Rnd();
	}
}

void FDiamondView::Word(double X, double Y, const wchar_t* S, double Max, const FRYCol& Col, double Size)
{
	FWord W;
	W.X = X; W.Y = Y; W.S = S; W.Max = Max; W.Col = Col; W.Size = Size;
	Words.push_back(W);
}

void FDiamondView::MakeCracks(std::vector<FCrack>& Out, double X0, double Y0, int N, double Seg, double Spread)
{
	for (int B = 0; B < N; ++B)
	{
		FCrack C;
		C.Pts.push_back({X0, Y0});
		double A = R(0, 6.28), X = X0, Y = Y0;
		const int M = 4 + int(Rnd() * 3);
		for (int I = 0; I < M; ++I)
		{
			A += Half() * Spread;
			const double Len = Seg * R(0.6, 1.3);
			X += std::cos(A) * Len; Y += std::sin(A) * Len;
			C.Pts.push_back({X, Y});
		}
		C.W = R(1.4, 2.6);
		Out.push_back(C);
		if (Rnd() < 0.6)
		{
			// a side branch
			const FPt From = C.Pts[size_t(1 + int(Rnd() * double(C.Pts.size() - 2)))];
			FCrack S;
			S.Pts.push_back(From);
			double BX = From.X, BY = From.Y, BA = A + (Rnd() < 0.5 ? 1 : -1) * 1.1;
			for (int I = 0; I < 3; ++I)
			{
				BA += Half() * 0.8;
				BX += std::cos(BA) * Seg * 0.6; BY += std::sin(BA) * Seg * 0.6;
				S.Pts.push_back({BX, BY});
			}
			S.W = 0.9;
			Out.push_back(S);
		}
	}
}

void FDiamondView::BreakStone(int Index, double X, double Y)
{
	const FStone& St = Rules.Stones[Index];
	const size_t N = St.Pts.size();
	const double HX = X - St.CX, HY = Y - St.CY;
	for (size_t I = 0; I < N; I += 2)
	{
		FPoly P = {{HX * 0.6, HY * 0.6}};
		for (size_t K = 0; K <= 2 && I + K <= N; ++K) { P.push_back(St.Pts[(I + K) % N]); }
		double CX = 0, CY = 0;
		for (const FPt& V : P) { CX += V.X; CY += V.Y; }
		CX /= double(P.size()); CY /= double(P.size());
		FPiece C;
		for (const FPt& V : P) { C.Pts.push_back({V.X - CX, V.Y - CY}); }
		const double AX = CX - HX * 0.6, AY = CY - HY * 0.6, Len = std::max(0.001, std::hypot(AX, AY)), Sp = R(90, 210);
		C.X = St.CX + CX; C.Y = St.CY + CY;
		C.VX = AX / Len * Sp; C.VY = AY / Len * Sp - R(160, 240);
		C.VR = Half() * 7; C.Tone = St.Tone;
		Chunks.push_back(C);
	}
	BurstDust(St.CX, St.CY, 14, "#9A8D7C");
	Chips(St.CX, St.CY, 18, 360);
}

void FDiamondView::CrackDiamond(double X, double Y)
{
	// across the rock into the diamond
	FCrack C;
	C.Glow = 1;
	C.Pts.push_back({X, Y});
	const double EX = DiamondX + (X - DiamondX) * 0.25, EY = DiamondY + (Y - DiamondY) * 0.25;
	for (int I = 1; I <= 6; ++I)
	{
		const double F = I / 6.0, J = I < 6 ? 14 : 0;
		C.Pts.push_back({lp(X, EX, F) + Half() * J, lp(Y, EY, F) + Half() * J});
	}
	RockCracks.push_back(C);
	// and inside it
	const double A0 = std::atan2(Y - DiamondY, X - DiamondX);
	double CX = std::cos(A0) * 26, CY = std::sin(A0) * 22, A = A0 + Pie;
	FCrack D;
	D.Pts.push_back({CX, CY});
	for (int I = 0; I < 4; ++I) { A += Half() * 1.1; CX += std::cos(A) * 11; CY += std::sin(A) * 11; D.Pts.push_back({CX, CY}); }
	GemCracks.push_back(D);
	if (Rnd() < 0.8)
	{
		FCrack B;
		B.Pts.push_back(D.Pts[2]);
		double BX = D.Pts[2].X, BY = D.Pts[2].Y, BA = A + 1.2;
		for (int I = 0; I < 2; ++I) { BX += std::cos(BA) * 9; BY += std::sin(BA) * 9; B.Pts.push_back({BX, BY}); BA -= 0.5; }
		GemCracks.push_back(B);
	}
}

void FDiamondView::ShatterDiamond()
{
	State = Shatter;
	EndT = 0;
	WhiteFlash = 0.8;
	Shake(9, 0.6);
	const FPoly& P = Rules.Diamond;
	const FPt Mid = {0, 2};
	const char* const Cols[5] = {"#E6FBFF", "#A8E6F2", "#6CC3DA", "#CFF4FA", "#8FD6E8"};
	for (size_t I = 0; I < P.size(); ++I)
	{
		const FPt A = P[I], B = P[(I + 1) % P.size()];
		const FPt M = {(A.X + B.X) / 2 + Half() * 6, (A.Y + B.Y) / 2 + Half() * 6};
		for (int K = 0; K < 2; ++K)
		{
			const FPoly Tri = K == 0 ? FPoly{Mid, A, M} : FPoly{Mid, M, B};
			const double CX = (Tri[0].X + Tri[1].X + Tri[2].X) / 3, CY = (Tri[0].Y + Tri[1].Y + Tri[2].Y) / 3;
			const double Len = std::max(0.001, std::hypot(CX, CY)), Sp = R(220, 480);
			FPiece S;
			for (const FPt& V : Tri) { S.Pts.push_back({V.X - CX, V.Y - CY}); }
			S.X = DiamondX + CX; S.Y = DiamondY + CY;
			S.VX = CX / Len * Sp; S.VY = CY / Len * Sp - 200; S.VR = Half() * 16;
			S.Col = Cols[std::min(4, int(Rnd() * 5))];
			Shards.push_back(S);
		}
	}
	Sparkle(DiamondX, DiamondY, 14);
	for (int I = 0; I < 30; ++I)
	{
		const double A = R(0, 6.28), V = R(80, 380);
		FBit& B = Bit(FBit::Spark, DiamondX, DiamondY, R(0.4, 0.8));
		B.VX = std::cos(A) * V; B.VY = std::sin(A) * V; B.bIce = true;
	}
	BurstDust(DiamondX, DiamondY, 10, "#BFD8DD");
	Snd(ERYTaskSfx::Crack, 1.2, 2.1);
	Snd(ERYTaskSfx::Splash, 0.5, 2.2);
}

void FDiamondView::Strike(double X, double Y, int Kind)
{
	const int Force = Rules.HitZone, Stone = Rules.HitStone;
	bContact = true;
	StrikeT = ContactSeconds;
	Jolt = 1;
	Sparks(X + 3, Y + 3, Force == Zone_Weak ? 4 : 9);
	Chips(X, Y, Force == Zone_Weak ? 4 : (Force == Zone_Hard ? 16 : 10), Force == Zone_Hard ? 420 : 280);
	BurstDust(X, Y, Force == Zone_Weak ? 2 : 5);
	Shake(Force == Zone_Weak ? 1 : (Force == Zone_Hard ? 6.5 : 3), 0.3);
	if (Stone >= 0) { Wobble[Stone] = 1; }
	const FRYCol Pale("#C9BFAF");
	// steel on steel every time, then what the rock says
	Snd(ERYTaskSfx::Click, Force == Zone_Weak ? 0.45 : 0.8, Force == Zone_Hard ? 0.8 : 1.15);
	switch (Kind)
	{
	case Strike_Rock:
		Word(X + 30, Y - 30, L"tık", 0.45, Pale, 15);
		Snd(ERYTaskSfx::Thud, 0.3, 1.5);
		break;
	case Strike_Weak:
		Word(X + 34, Y - 30, L"çok hafif", 0.7, Pale, 15);
		Snd(ERYTaskSfx::Thud, 0.25, 1.7);
		break;
	case Strike_Crack:
		MakeCracks(StoneCracks[Stone], X - Rules.Stones[Stone].CX, Y - Rules.Stones[Stone].CY, 4, 11, 0.9);
		Word(X + 30, Y - 34, L"çatırt", 0.6, "#F2D7A0", 17);
		Snd(ERYTaskSfx::Crack, 0.8, 1.15);
		break;
	case Strike_Break:
		BreakStone(Stone, X, Y);
		Shake(4.5, 0.35);
		Word(X + 30, Y - 34, L"TAK!", 0.6, "#F2A623", 22);
		Snd(ERYTaskSfx::Crack, 1.1, 0.85 + 0.06 * Rules.Next);
		Snd(ERYTaskSfx::Thud, 0.7, 0.8);
		if (Rules.Next >= NumStones) { State = Free; WhiteFlash = 0.5; }
		break;
	default:
		RedFlash = 1;
		Shake(7, 0.4);
		CrackDiamond(X, Y);
		if (Kind == Strike_Wrong) { MakeCracks(StoneCracks[Stone], X - Rules.Stones[Stone].CX, Y - Rules.Stones[Stone].CY, 1, 9, 1); }
		Word(X + 36, Y - 36, Kind == Strike_Diamond ? L"Elmasa vurma!" : (Kind == Strike_Hard ? L"Çok sert!" : L"Yanlış taş!"), 0.9, "#FF6A5A", 18);
		Snd(ERYTaskSfx::Crack, 1, 1.7);
		Snd(ERYTaskSfx::Thud, 0.8, 0.65);
		if (Rules.Mistakes >= MaxMistakes) { ShatterDiamond(); }
		break;
	}
}

void FDiamondView::OnEvent(const FRYTaskEvent& E)
{
	if (E.Id == Ev_Swing)
	{
		bStrike = true;
		bContact = false;
		StrikeT = 0;
		StrikeGap = 22 + 80 * E.C;
		Snd(ERYTaskSfx::Pump, 0.2 + 0.25 * E.C, 1.8);
	}
	else if (E.Id == Ev_Strike)
	{
		Strike(E.A, E.B, int(E.C));
	}
}

void FDiamondView::Update(double dt)
{
	if (bBot && Rules.Current() >= 0)
	{
		// the test player's hand
		const FStone& To = Rules.Stones[Rules.Current()];
		mx += (To.CX - mx) * std::min(1.0, dt * 14);
		my += (To.CY - my) * std::min(1.0, dt * 14);
	}
	RedFlash = std::max(0.0, RedFlash - dt * 2.2);
	WhiteFlash = std::max(0.0, WhiteFlash - dt * 3);
	Hands = cl(Hands + (State == Play ? dt / (ReadySeconds * 0.9) : -dt / 0.3), 0, 1);
	if (bStrike)
	{
		const double K = std::pow(0.6, dt * 60);
		TVX *= K; TVY *= K;
		StrikeT += dt;
		if (!bContact) { StrikeT = std::min(StrikeT, ContactSeconds - 0.001); } // the rules say when it lands
		if (StrikeT > SwingSeconds) { bStrike = false; }
	}
	else
	{
		for (int I = 0; I < 2; ++I) // a soft spring (locked while striking)
		{
			const double H = dt / 2;
			TVX += (380 * (mx - TX) - 30 * TVX) * H; TVY += (380 * (my - TY) - 30 * TVY) * H;
			TX += TVX * H; TY += TVY * H;
		}
	}
	Jolt *= std::pow(0.0005, dt);
	for (int I = 0; I < NumStones; ++I)
	{
		Wobble[I] *= std::pow(0.002, dt);
		for (FCrack& C : StoneCracks[I]) { C.Prog = std::min(1.0, C.Prog + dt / 0.2); }
	}
	for (FCrack& C : GemCracks) { C.Prog = std::min(1.0, C.Prog + dt / 0.18); }
	for (FCrack& C : RockCracks) { C.Prog = std::min(1.0, C.Prog + dt / 0.16); C.Glow = std::max(0.0, C.Glow - dt * 0.8); }

	// the freed diamond
	GT += dt;
	if (State == Free || State == Over)
	{
		if (State == Free && Gem == Set) { Gem = Wiggle; GT = 0; Snd(ERYTaskSfx::Ratchet, 0.35, 1.5); }
		if (Gem != Set) { Palm = std::min(1.0, Palm + dt / 0.5); }
		if (Gem == Wiggle)
		{
			GRot = std::sin(GT * 40) * 0.06 * (1 - GT / 0.7);
			if (GT > 0.7) { Gem = Fall; GT = 0; GVY = -120; BurstDust(GX, GY, 10, "#B7A58E"); Snd(ERYTaskSfx::Rustle, 0.5, 1.3); }
		}
		else if (Gem == Fall)
		{
			GVY += 1400 * dt; GY += GVY * dt; GRot += dt * 3;
			const double Floor = 466;
			if (GY >= Floor && GVY > 0)
			{
				GY = Floor;
				if (GVY > 260) { GVY = -GVY * 0.3; Snd(ERYTaskSfx::Thud, 0.45, 1.4); }
				else
				{
					GVY = 0; Gem = Held; GT = 0;
					Sparkle(GX, GY, 26);
					WhiteFlash = 0.6;
					Snd(ERYTaskSfx::Click, 0.6, 2.2);
				}
			}
		}
		else if (Gem == Held)
		{
			GRot *= std::pow(0.9, dt * 60);
			if (GT > 0.2 && Rnd() < dt * 15) { Sparkle(GX + Half() * 50, GY + Half() * 40, 1); }
			if (GT > 1.5 && State == Free)
			{
				State = Over;
				ShowResult(L"Elmas çıkarıldı", Fmt(L"Hata: %d / %d", Rules.Mistakes, MaxMistakes), L"Elmas avucunda", "#7FD3E6");
			}
		}
	}
	if (State == Shatter)
	{
		EndT += dt;
		if (EndT > 1.4)
		{
			State = Over;
			ShowResult(L"Elmas parçalandı", Fmt(L"%d hata yapıldı", MaxMistakes), L"Geriye taş parçası kaldı", "#E2574C");
		}
	}

	const double Drag = std::pow(0.96, dt * 60);
	for (size_t I = Bits.size(); I-- > 0;)
	{
		FBit& B = Bits[I];
		B.Life += dt;
		if (B.Life >= B.Max) { Bits.erase(Bits.begin() + std::ptrdiff_t(I)); continue; }
		switch (B.K)
		{
		case FBit::Chip: B.VY += 1300 * dt; B.Rot += B.VR * dt; break;
		case FBit::Dust: B.VX *= Drag; B.VY = B.VY * Drag + 8 * dt; break;
		case FBit::Spark: B.VY += 600 * dt; break;
		case FBit::Glint: B.Rot += dt * 3; break;
		case FBit::Splash: B.VY += 900 * dt; break;
		}
		B.X += B.VX * dt; B.Y += B.VY * dt;
	}
	const auto Fly = [dt](std::vector<FPiece>& List, double Gravity, double MaxLife)
	{
		for (size_t I = List.size(); I-- > 0;)
		{
			FPiece& C = List[I];
			C.Life += dt; C.VY += Gravity * dt; C.X += C.VX * dt; C.Y += C.VY * dt; C.Rot += C.VR * dt;
			if (C.Y > 700 || C.Life > MaxLife) { List.erase(List.begin() + std::ptrdiff_t(I)); }
		}
	};
	Fly(Chunks, 1250, 2.5);
	Fly(Shards, 900, 2);
	for (size_t I = Words.size(); I-- > 0;)
	{
		Words[I].Life += dt; Words[I].Y -= 26 * dt;
		if (Words[I].Life > Words[I].Max) { Words.erase(Words.begin() + std::ptrdiff_t(I)); }
	}
	for (FMote& M : Motes)
	{
		M.X += (M.VX + std::sin(t * 0.7 + M.Ph) * 4) * dt; M.Y += M.VY * dt;
		if (M.Y < 84) { M.Y = 535; M.X = R(0, 800); }
	}
	// water drips from the beam
	DripT -= dt;
	if (DripT <= 0 && !bDrip) { bDrip = true; DripY = 102; DripVY = 0; DripGrow = 0; DripT = R(2.6, 4.1); }
	if (bDrip)
	{
		if (DripGrow < 1) { DripGrow += dt * 1.4; }
		else
		{
			DripVY += 1200 * dt; DripY += DripVY * dt;
			if (DripY > 528)
			{
				for (int I = 0; I < 6; ++I) { FBit& B = Bit(FBit::Splash, 668, 528, 0.35); B.VX = Half() * 120; B.VY = -R(80, 200); }
				bDrip = false;
				Snd(ERYTaskSfx::Splash, 0.1, 2.2);
			}
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the still wall

void FDiamondView::PaintBg(FRYCanvas& g)
{
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Miter;
	g.fillStyle = lg(0, 80, 0, 540, {{0, "#3E362F"}, {1, "#231F1B"}});
	g.fillRect(0, 0, 800, 560);
	for (const FFacet& F : Facets)
	{
		const double Base = 52 + F.Tone * 22;
		g.fillStyle = lg(F.CX - 30, F.CY - 30, F.CX + 30, F.CY + 30,
			{{0, Gray(Base, 30, 22, 14)}, {0.55, Gray(Base, 0, -6, -12)}, {1, Gray(Base, -24, -28, -32)}});
		Poly(g, F.Pts, F.CX, F.CY);
		g.fill();
		g.strokeStyle = RYRgba(14, 11, 9, 0.7); g.lineWidth = 3;
		g.stroke();
		g.strokeStyle = RYRgba(200, 180, 150, 0.12); g.lineWidth = 1.2;
		g.beginPath();
		g.moveTo(F.Pts[3].X + F.CX, F.Pts[3].Y + F.CY);
		for (size_t I = 4; I < F.Pts.size(); ++I) { g.lineTo(F.Pts[I].X + F.CX, F.Pts[I].Y + F.CY); }
		g.stroke();
		if (F.Tone > 0.7)
		{
			g.strokeStyle = RYRgba(10, 8, 6, 0.4); g.lineWidth = 1;
			g.beginPath();
			g.moveTo(F.CX - 10, F.CY - 4); g.lineTo(F.CX + 2, F.CY + 3); g.lineTo(F.CX + 12, F.CY + 1);
			g.stroke();
		}
	}
	for (const FPoly& V : Veins)
	{
		g.strokeStyle = RYRgba(170, 150, 120, 0.22); g.lineWidth = 2;
		Line(g, V);
		g.stroke();
	}
	// damp streaks
	for (int I = 0; I < 7; ++I)
	{
		const double X = 60 + I * 110 + std::sin(I * 3.0) * 20;
		g.fillStyle = lg(X, 90, X, 400, {{0, RYRgba(10, 14, 16, 0.35)}, {1, RYRgba(10, 14, 16, 0)}});
		g.fillRect(X - 6, 90, 12 + (I % 3) * 6, 320);
	}
	// timber frame: side posts and the top beam
	const auto Wood = [&g](double X, double Y, double W, double H, bool bHor)
	{
		g.fillStyle = bHor ? lg(0, Y, 0, Y + H, {{0, "#8A6444"}, {0.5, "#6B4A30"}, {1, "#45301F"}})
			: lg(X, 0, X + W, 0, {{0, "#8A6444"}, {0.5, "#6B4A30"}, {1, "#45301F"}});
		g.fillRect(X, Y, W, H);
		g.strokeStyle = RYRgba(30, 18, 10, 0.5); g.lineWidth = 1;
		for (int K = 0; K < 6; ++K)
		{
			g.beginPath();
			if (bHor)
			{
				const double V = Y + 4 + K * (H - 8) / 5;
				g.moveTo(X, V);
				for (double U = X; U < X + W; U += 30) { g.lineTo(U, V + std::sin(U * 0.05 + K) * 1.5); }
			}
			else
			{
				const double U = X + 4 + K * (W - 8) / 5;
				g.moveTo(U, Y);
				for (double V = Y; V < Y + H; V += 30) { g.lineTo(U + std::sin(V * 0.05 + K) * 1.5, V); }
			}
			g.stroke();
		}
		g.fillStyle = RYRgba(0, 0, 0, 0.3);
		if (bHor) { g.fillRect(X, Y + H, W, 8); } else { g.fillRect(X + W, Y, 8, H); }
	};
	Wood(20, 80, 36, 460, false);
	Wood(744, 80, 36, 460, false);
	Wood(20, 80, 760, 26, true);
	g.fillStyle = "#5E5E5E";
	for (const double X : {39.0, 761.0}) { el(g, X, 93, 4, 4); g.fill(); }
	// floor rubble in the dark
	g.fillStyle = lg(0, 500, 0, 540, {{0, RYRgba(20, 16, 13, 0)}, {1, RYRgba(20, 16, 13, 0.8)}});
	g.fillRect(0, 490, 800, 60);
}

// ---------------------------------------------------------------------------------------------------- the lock stones

void FDiamondView::DrawCrack(FRYCanvas& g, const FPoly& P, double Prog, double W, double OX, double OY, double Glow)
{
	g.lineCap = ERYCap::Round;
	g.lineJoin = ERYJoin::Round;
	if (Glow > 0)
	{
		// the canvas stacks its glow in steps, so the colour is thinner than a browser needs for the same look
		g.shadowColor = RYRgba(255, 80, 60, 0.5); g.shadowBlur = 14 * Glow;
		g.strokeStyle = RYRgba(255, 90, 70, Glow); g.lineWidth = W + 2;
		PartLine(g, P, Prog, OX, OY);
		g.stroke();
		g.shadowBlur = 0;
	}
	g.strokeStyle = RYRgba(230, 215, 190, 0.35); g.lineWidth = W + 1.5;
	PartLine(g, P, Prog, OX - 1, OY - 1);
	g.stroke();
	g.strokeStyle = "#0D0907"; g.lineWidth = W;
	PartLine(g, P, Prog, OX, OY);
	g.stroke();
}

void FDiamondView::DrawLockArea(FRYCanvas& g)
{
	// the recess around the diamond, and the diamond's own shadow or empty seat
	g.fillStyle = RYRgba(8, 6, 5, 0.8);
	el(g, DiamondX, DiamondY + 2, 56, 52);
	g.fill();
	const bool bSeated = Gem == Set || Gem == Wiggle;
	g.fillStyle = bSeated ? RYRgba(0, 0, 0, 0.6) : FRYCol("#0A0806");
	Poly(g, Rules.Diamond, DiamondX, DiamondY + 1, bSeated ? 1.18 : 1.1, bSeated ? 1.15 : 1.08);
	g.fill();
	const int NextStone = State == Play ? Rules.Current() : -1;
	for (int I = 0; I < NumStones; ++I)
	{
		const FStone& St = Rules.Stones[I];
		if (Rules.Hp[I] <= 0)
		{
			// the empty socket
			g.fillStyle = FRYCanvas::createRadialGradient(St.CX - 8, St.CY - 8, 4, St.CX, St.CY, 50);
			g.fillStyle.addColorStop(0, "#16110D");
			g.fillStyle.addColorStop(1, "#2A221C");
			Poly(g, St.Pts, St.CX, St.CY, 0.9, 0.9);
			g.fill();
			g.strokeStyle = RYRgba(160, 140, 115, 0.25); g.lineWidth = 1.5;
			g.stroke();
			g.fillStyle = RYRgba(120, 108, 96, 0.7);
			for (int K = 0; K < 5; ++K)
			{
				const double Rad = 2 + K % 3;
				el(g, St.CX + std::cos(K * 2.3) * 20, St.CY + 18 + std::sin(K * 1.7) * 6, Rad, Rad);
				g.fill();
			}
			continue;
		}
		const double OX = St.CX + std::sin(t * 60) * 2.5 * Wobble[I], OY = St.CY + std::cos(t * 50) * 1.5 * Wobble[I];
		// the mortar gap
		g.strokeStyle = "#0B0806"; g.lineWidth = 6; g.lineJoin = ERYJoin::Round;
		Poly(g, St.Pts, OX, OY);
		g.stroke();
		const double Base = 104 + St.Tone * 18;
		g.fillStyle = lg(OX - 40, OY - 40, OX + 40, OY + 40,
			{{0, Gray(Base, 40, 34, 26)}, {0.5, Gray(Base, 0, -6, -12)}, {1, Gray(Base, -40, -44, -48)}});
		g.fill();
		// the bevel
		g.save();
		Poly(g, St.Pts, OX, OY);
		g.clip();
		g.strokeStyle = RYRgba(255, 236, 200, 0.28); g.lineWidth = 5;
		Poly(g, St.Pts, OX - 2, OY - 2);
		g.stroke();
		g.strokeStyle = RYRgba(0, 0, 0, 0.35); g.lineWidth = 6;
		Poly(g, St.Pts, OX + 3, OY + 3);
		g.stroke();
		for (const FSpeck& S : St.Specks)
		{
			g.fillStyle = S.Tone < 0.5 ? RYRgba(40, 34, 30, 0.5) : RYRgba(220, 205, 180, 0.35);
			el(g, OX + S.X, OY + S.Y, S.R, S.R);
			g.fill();
		}
		const std::vector<FCrack>& Cracks = StoneCracks[I];
		if (I == NextStone && Cracks.empty())
		{
			// the glowing crack: this stone next
			const double Pulse = 0.7 + 0.3 * std::sin(t * 3.2);
			g.fillStyle = rg(OX, OY, 2, 46, {{0, RYRgba(255, 180, 90, 0.22 * Pulse)}, {1, RYRgba(255, 180, 90, 0)}});
			el(g, OX, OY, 46, 46);
			g.fill();
			g.shadowColor = RYRgba(255, 190, 100, 0.34); g.shadowBlur = 10;
			g.strokeStyle = RYRgba(255, 215, 150, Pulse); g.lineWidth = 2.2;
			Line(g, St.HintA, OX, OY);
			g.stroke();
			Line(g, St.HintB, OX, OY);
			g.stroke();
			g.shadowBlur = 0;
		}
		else if (I == NextStone)
		{
			const double Pulse = 0.6 + 0.35 * std::sin(t * 3.2);
			g.shadowColor = RYRgba(255, 190, 100, 0.34); g.shadowBlur = 12;
			g.strokeStyle = RYRgba(255, 205, 130, Pulse); g.lineWidth = 3.4;
			for (const FCrack& C : Cracks) { Line(g, C.Pts, OX, OY); g.stroke(); }
			g.shadowBlur = 0;
		}
		for (const FCrack& C : Cracks) { DrawCrack(g, C.Pts, C.Prog, C.W, OX, OY, 0); }
		g.restore();
	}
	for (const FCrack& C : RockCracks) { DrawCrack(g, C.Pts, C.Prog, 2.2, 0, 0, C.Glow); }
}

void FDiamondView::DrawDiamond(FRYCanvas& g, double X, double Y, double Rot)
{
	const FPoly& P = Rules.Diamond;
	const FPt Tip = P[4], A = {-8, -12}, B = {8, -12};
	const FPoly Facet[8] = {
		{P[0], P[1], A}, {P[1], P[2], B, A}, {P[2], P[3], B},
		{P[0], A, Tip}, {A, B, Tip}, {B, P[3], Tip},
		{P[0], Tip, {-14, 6}}, {P[3], Tip, {14, 6}}};
	const double Cols[8][3] = {{200, 245, 252}, {235, 252, 255}, {150, 220, 238}, {110, 190, 215}, {170, 230, 245}, {80, 160, 195}, {130, 205, 228}, {60, 140, 180}};
	const double Light = Flick();
	g.save();
	g.translate(X, Y);
	g.rotate(Rot);
	for (int I = 0; I < 8; ++I)
	{
		const double K = (0.75 + 0.25 * std::sin(t * 2.3 + I * 1.7)) * Light;
		g.fillStyle = RYRgba(std::min(255.0, Cols[I][0] * K), std::min(255.0, Cols[I][1] * K), std::min(255.0, Cols[I][2] * K));
		Poly(g, Facet[I]);
		g.fill();
	}
	g.strokeStyle = RYRgba(255, 255, 255, 0.75); g.lineWidth = 1;
	for (const FPoly& F : Facet) { Poly(g, F); g.stroke(); }
	// the sweeping shine, and the cracks under it
	g.save();
	Poly(g, P);
	g.clip();
	const double SX = -40 + (std::fmod(t * 0.6, 2.2) - 0.6) * 80;
	g.fillStyle = lg(SX - 12, -30, SX + 12, 30, {{0, RYRgba(255, 255, 255, 0)}, {0.5, RYRgba(255, 255, 255, 0.7)}, {1, RYRgba(255, 255, 255, 0)}});
	g.fillRect(-40, -40, 80, 80);
	for (const FCrack& C : GemCracks)
	{
		PartLine(g, C.Pts, C.Prog, 0, 0);
		g.strokeStyle = RYRgba(20, 40, 60, 0.8); g.lineWidth = 2.4;
		g.stroke();
		g.strokeStyle = RYRgba(255, 255, 255, 0.95); g.lineWidth = 1;
		g.stroke();
	}
	g.restore();
	g.strokeStyle = "#3C8FAF"; g.lineWidth = 1.5;
	Poly(g, P);
	g.stroke();
	// glints
	const double G1 = (std::sin(t * 1.7) + 1) / 2, G2 = (std::sin(t * 2.3 + 2) + 1) / 2;
	g.fillStyle = RYRgba(255, 255, 255, 0.4 + 0.6 * G1);
	Star(g, -16, -26, 3 + G1 * 9, 1, 4, t * 0.5);
	g.fill();
	g.fillStyle = RYRgba(255, 255, 255, 0.3 + 0.7 * G2);
	Star(g, 22, -10, 2 + G2 * 6, 0.8, 4, -t * 0.4);
	g.fill();
	g.restore();
}

// ---------------------------------------------------------------------------------------------------- light and lantern

void FDiamondView::DrawLight(FRYCanvas& g)
{
	const FLantern Lamp = Lantern();
	const double F = Flick(), LX = Lamp.X, LY = Lamp.Y + 26;
	g.fillStyle = FRYCanvas::createRadialGradient(LX, LY, 20, LX + 120, LY + 160, 620 * F);
	g.fillStyle.addColorStop(0, RYRgba(6, 4, 3, 0));
	g.fillStyle.addColorStop(0.35, RYRgba(6, 4, 3, 0.15));
	g.fillStyle.addColorStop(0.75, RYRgba(6, 4, 3, 0.45));
	g.fillStyle.addColorStop(1, RYRgba(4, 3, 2, 0.72));
	g.fillRect(0, 60, 800, 500);
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	const double Reach = 260 * F;
	g.fillStyle = rg(LX, LY, 2, Reach, {{0, RYRgba(255, 170, 80, 0.35 * F)}, {1, RYRgba(255, 140, 60, 0)}});
	el(g, LX, LY, Reach, Reach); // the light ends here, so a disc is enough
	g.fill();
	// glinting mineral specks and dust motes in the light
	for (const FGlitter& S : Glitter)
	{
		const double A = std::max(0.0, 1 - std::hypot(S.X - LX, S.Y - LY) / 600) * std::max(0.0, std::sin(t * S.Sp + S.Ph));
		if (A < 0.05) { continue; }
		g.fillStyle = RYRgba(190, 240, 255, A);
		el(g, S.X, S.Y, S.R, S.R);
		g.fill();
	}
	for (const FMote& M : Motes)
	{
		const double K = std::max(0.0, 1 - std::hypot(M.X - LX, M.Y - LY) / 380);
		if (K <= 0) { continue; }
		g.fillStyle = RYRgba(255, 220, 170, K * 0.6);
		el(g, M.X, M.Y, M.R, M.R);
		g.fill();
	}
	g.restore();
	if (bDrip)
	{
		const double Rad = 2 + std::min(1.0, DripGrow) * 1.5;
		g.fillStyle = RYRgba(170, 210, 230, 0.75);
		el(g, 668, DripY + Rad, Rad * 0.8, Rad * (DripVY > 0 ? 1.6 : 1));
		g.fill();
	}
}

void FDiamondView::DrawLantern(FRYCanvas& g)
{
	const FLantern Lamp = Lantern();
	const double F = Flick();
	g.lineCap = ERYCap::Butt;
	ln(g, 122, 96, Lamp.X, Lamp.Y - 4, 2, "#3A2A1C");
	g.save();
	g.translate(Lamp.X, Lamp.Y);
	g.rotate(-Lamp.A);
	g.fillStyle = "#2E2A26";
	rr(g, -15, -6, 30, 9, 3);
	g.fill();
	g.strokeStyle = "#4A4440"; g.lineWidth = 2;
	g.beginPath();
	g.arc(0, -8, 6, Pie, 0);
	g.stroke();
	g.fillStyle = rg(0, 24, 2, 22, {{0, RYRgba(255, 236, 170, 0.95 * F)}, {1, RYRgba(242, 166, 35, 0.35)}});
	rr(g, -12, 3, 24, 40, 5);
	g.fill();
	// the flame
	const double FH = 14 + std::sin(t * 17) * 1.5 + std::sin(t * 9) * 1.2, FW = 5 + std::sin(t * 13) * 0.6, Sway = std::sin(t * 6) * 1.2;
	g.fillStyle = "#E85D24";
	g.beginPath();
	g.moveTo(0, 36); g.quadraticCurveTo(-FW - 1, 30, Sway, 36 - FH); g.quadraticCurveTo(FW + 1, 30, 0, 36);
	g.fill();
	g.fillStyle = "#FFE7A0";
	g.beginPath();
	g.moveTo(0, 36); g.quadraticCurveTo(-FW * 0.5, 32, Sway * 0.7, 38 - FH * 0.7); g.quadraticCurveTo(FW * 0.5, 32, 0, 36);
	g.fill();
	g.strokeStyle = "#2E2A26"; g.lineWidth = 2.5;
	g.beginPath();
	for (const double X : {-12.0, -4.0, 4.0, 12.0}) { g.moveTo(X, 3); g.lineTo(X, 43); }
	g.stroke();
	g.fillStyle = "#2E2A26";
	rr(g, -15, 41, 30, 7, 3);
	g.fill();
	g.restore();
}

// ---------------------------------------------------------------------------------------------------- flying things

void FDiamondView::DrawChunk(FRYCanvas& g, const FPiece& C)
{
	const double Base = 104 + C.Tone * 18;
	g.save();
	g.translate(C.X, C.Y);
	g.rotate(C.Rot);
	g.fillStyle = lg(-20, -20, 20, 20, {{0, Gray(Base, 30, 24, 16)}, {1, Gray(Base, -40, -44, -48)}});
	Poly(g, C.Pts);
	g.fill();
	g.strokeStyle = "#1A1310"; g.lineWidth = 1.5;
	g.stroke();
	ln(g, C.Pts[0].X, C.Pts[0].Y, C.Pts[1].X * 0.5, C.Pts[1].Y * 0.5, 1, RYRgba(40, 30, 25, 0.6));
	g.restore();
}

void FDiamondView::DrawBits(FRYCanvas& g)
{
	for (const FBit& B : Bits)
	{
		const double A = 1 - B.Life / B.Max;
		switch (B.K)
		{
		case FBit::Chip:
			g.save();
			g.translate(B.X, B.Y);
			g.rotate(B.Rot);
			g.globalAlpha = std::min(1.0, A * 2);
			g.fillStyle = B.Col;
			g.beginPath();
			g.moveTo(-B.R, -B.R * 0.4); g.lineTo(B.R * 0.2, -B.R); g.lineTo(B.R, B.R * 0.3); g.lineTo(-B.R * 0.3, B.R * 0.8);
			g.closePath();
			g.fill();
			g.restore();
			break;
		case FBit::Dust:
		{
			const double Rad = B.R * (2.6 - A * 1.3);
			g.fillStyle = rg(B.X, B.Y, 0, Rad, {{0, B.Col.WithAlpha(0.5 * A)}, {0.6, B.Col.WithAlpha(0.24 * A)}, {1, B.Col.WithAlpha(0)}});
			el(g, B.X, B.Y, Rad, Rad);
			g.fill();
			break;
		}
		case FBit::Spark:
			ln(g, B.X, B.Y, B.X - B.VX * 0.025, B.Y - B.VY * 0.025, 1.6, B.bIce ? RYRgba(220, 250, 255, A) : RYRgba(255, 214, 120, A));
			break;
		case FBit::Glint:
		{
			const double S = std::sin((1 - A) * Pie);
			g.fillStyle = RYRgba(255, 255, 255, S);
			Star(g, B.X, B.Y, B.R * S, B.R * 0.15, 4, B.Rot);
			g.fill();
			g.fillStyle = RYRgba(160, 230, 255, S * 0.4);
			el(g, B.X, B.Y, B.R * 0.5 * S, B.R * 0.5 * S);
			g.fill();
			break;
		}
		case FBit::Splash:
			g.fillStyle = RYRgba(170, 210, 230, A * 0.8);
			el(g, B.X, B.Y, 1.5, 1.5);
			g.fill();
			break;
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the hands

void FDiamondView::DrawTools(FRYCanvas& g)
{
	// the chisel leans more at the top of the picture, so the hand never covers the stone
	const double Q0 = cl((TY - 320) / 110, 0, 1), Lean = lp(0.9, 0.12, Q0 * Q0 * (3 - 2 * Q0));
	const double DX = std::cos(Lean), DY = std::sin(Lean);
	const double Away = (1 - eoc(Hands)) * 420;
	const double X = TX - DX * 6 * Jolt + (Rules.bHolding ? Half() * Rules.Power * 2 : 0) + Away * 0.55;
	const double Y = TY - DY * 6 * Jolt + Away;
	const double Turn = std::atan2(DY, DX) - Pie / 2;
	const double HX = X + DX * 70, HY = Y + DY * 70;
	// the left arm
	g.save();
	g.lineCap = ERYCap::Round;
	ln(g, HX + 70, HY + 300, HX + 4, HY + 8, 34, "#B9501F");
	ln(g, HX + 68, HY + 300, HX + 2, HY + 6, 27, "#E0662A");
	ln(g, HX + 56, HY + 300, HX - 8, HY + 10, 5, RYRgba(255, 200, 150, 0.3));
	g.restore();
	// the chisel
	g.save();
	g.translate(X, Y);
	g.rotate(Turn);
	g.fillStyle = RYRgba(0, 0, 0, 0.35);
	el(g, 8, 70, 9, 60);
	g.fill();
	const FRYPaint Steel = lg(-7, 0, 7, 0, {{0, "#C9D0D3"}, {0.4, "#9AA3A8"}, {1, "#4E565B"}});
	g.fillStyle = Steel;
	g.beginPath();
	g.moveTo(-2.2, 0); g.lineTo(2.2, 0); g.lineTo(6.5, 24); g.lineTo(-6.5, 24);
	g.closePath();
	g.fill();
	g.fillStyle = "#E6EBEE";
	g.fillRect(-2.2, 0, 4.4, 2);
	g.fillStyle = Steel;
	g.fillRect(-6.5, 23, 13, 92);
	ln(g, -3.5, 26, -3.5, 112, 1.2, RYRgba(255, 255, 255, 0.5));
	ln(g, 3, 26, 3, 112, 1.2, RYRgba(0, 0, 0, 0.35));
	// its mushroomed head
	g.fillStyle = "#7C858A";
	g.beginPath();
	g.moveTo(-6.5, 112); g.lineTo(-10, 118); g.lineTo(-9, 124); g.lineTo(9, 124); g.lineTo(10, 118); g.lineTo(6.5, 112);
	g.closePath();
	g.fill();
	g.strokeStyle = "#3F474C"; g.lineWidth = 1;
	g.stroke();
	g.fillStyle = "#B9C1C5";
	g.fillRect(-8, 122, 16, 2.5);
	// the glove
	g.fillStyle = lg(-16, 0, 16, 0, {{0, "#9C7250"}, {0.5, "#7E5A3C"}, {1, "#4E3420"}});
	rr(g, -16, 52, 32, 38, 10);
	g.fill();
	g.strokeStyle = RYRgba(30, 18, 10, 0.6); g.lineWidth = 1.2;
	for (int K = 0; K < 3; ++K)
	{
		g.beginPath();
		g.moveTo(-15, 61 + K * 9); g.quadraticCurveTo(0, 64 + K * 9, 15, 61 + K * 9);
		g.stroke();
	}
	g.fillStyle = "#6B4A30";
	rr(g, -12, 46, 12, 14, 5);
	g.fill();
	g.restore();
	// the hammer
	double Gap = -1, Alpha = 1, Swing = 0;
	const bool bComing = bStrike && StrikeT < ContactSeconds;
	if (bComing)
	{
		const double Q = eic(StrikeT / ContactSeconds);
		Gap = StrikeGap * (1 - Q);
		Swing = (1 - Q) * 0.35;
	}
	else if (bStrike)
	{
		const double Q = cl((StrikeT - ContactSeconds) / (SwingSeconds - ContactSeconds), 0, 1);
		Gap = 6 + 50 * eoc(Q);
		Alpha = 1 - Q;
		Swing = Q * 0.2;
	}
	else if (Rules.bHolding)
	{
		Gap = 22 + 80 * Rules.Power;
		Swing = 0.35 * Rules.Power + 0.1;
	}
	if (Gap >= 0 && Alpha > 0)
	{
		const double MX = X + DX * (138 + Gap), MY = Y + DY * (138 + Gap);
		g.save();
		g.globalAlpha = Alpha;
		if (bComing)
		{
			// motion lines
			for (int K = -1; K <= 1; ++K)
			{
				ln(g, MX + DX * 60 + K * DY * 12, MY + DY * 60 - K * DX * 12, MX + DX * 20 + K * DY * 12, MY + DY * 20 - K * DX * 12, 2, RYRgba(255, 240, 220, 0.35));
			}
		}
		g.translate(MX, MY);
		g.rotate(Turn - Swing);
		g.fillStyle = lg(0, -5, 0, 5, {{0, "#B88A62"}, {1, "#6B4A30"}});
		rr(g, 10, -5, 150, 10, 4);
		g.fill();
		// hand and sleeve
		g.lineCap = ERYCap::Round;
		ln(g, 150, 0, 700, -60, 30, "#B9501F");
		ln(g, 152, -2, 702, -62, 24, "#E0662A");
		g.fillStyle = "#C98E62";
		el(g, 140, 0, 15, 13);
		g.fill();
		g.fillStyle = "#A9714A";
		g.fillRect(130, 2, 20, 2);
		g.fillRect(130, 7, 18, 2);
		// the head
		g.fillStyle = lg(0, -14, 0, 14, {{0, "#9AA3A8"}, {0.5, "#5E5E5E"}, {1, "#3B3B3B"}});
		rr(g, -20, -14, 40, 28, 4);
		g.fill();
		g.fillStyle = "#7C858A";
		rr(g, -22, -16, 12, 32, 3);
		g.fill();
		rr(g, 10, -16, 12, 32, 3);
		g.fill();
		g.fillStyle = RYRgba(255, 255, 255, 0.35);
		g.fillRect(-18, -12, 36, 3);
		g.restore();
	}
	// the power meter beside the tip
	if (Rules.bHolding)
	{
		const double PX = X - 72, PY = Y - 60, H = 110;
		const auto At = [PY, H](double V) { return PY + H - V * H; };
		g.fillStyle = RYRgba(14, 16, 20, 0.85);
		rr(g, PX - 6, PY - 6, 26, H + 12, 8);
		g.fill();
		g.strokeStyle = "#2C3442"; g.lineWidth = 1.5;
		g.stroke();
		g.fillStyle = "#3A404A";
		g.fillRect(PX, At(GreenMin), 14, GreenMin * H);
		g.fillStyle = "#3FA34D";
		g.fillRect(PX, At(GreenMax), 14, (GreenMax - GreenMin) * H);
		g.fillStyle = "#B8322A";
		g.fillRect(PX, At(1), 14, (1 - GreenMax) * H);
		const double NY = At(Rules.Power);
		g.fillStyle = "#E9E2D2";
		g.fillRect(PX - 3, NY - 1.5, 20, 3);
		g.beginPath();
		g.moveTo(PX + 20, NY); g.lineTo(PX + 27, NY - 5); g.lineTo(PX + 27, NY + 5);
		g.closePath();
		g.fill();
	}
}

void FDiamondView::DrawPalm(FRYCanvas& g, bool bFront)
{
	const double Dip = Gem == Held ? std::exp(-GT * 6) * std::sin(GT * 22) * 7 : 0;
	g.save();
	g.translate(400, 600 - 112 * eoc(Palm) + Dip + std::sin(t * 2) * 1.2);
	g.lineCap = ERYCap::Round;
	g.lineJoin = ERYJoin::Round;
	if (!bFront)
	{
		// the sleeve
		ln(g, 34, 150, 6, 62, 76, "#A8481A");
		ln(g, 30, 150, 2, 62, 64, "#E0662A");
		// fingers behind the gem; they curl once it lands
		const double F[4][3] = {{-44, 44, -13}, {-21, 58, -5}, {4, 60, 3}, {28, 50, 10}};
		const double Curl = Gem == Held ? std::min(1.0, GT * 3) * 7 : 0;
		for (int Pass = 0; Pass < 2; ++Pass)
		{
			for (const double (&Fi)[3] : F)
			{
				const double X = Fi[0] + Fi[2] * 1.3, Y = -Fi[1] + Curl;
				if (Pass == 0) { g.strokeStyle = "#6E4226"; g.lineWidth = 25; }
				else { g.strokeStyle = lg(0, Y - 10, 0, 14, {{0, "#E2AD82"}, {1, "#B67C53"}}); g.lineWidth = 21; }
				g.beginPath();
				g.moveTo(Fi[0], 12); g.quadraticCurveTo(Fi[0] + Fi[2] * 1.6, Y * 0.5, X, Y);
				g.stroke();
				if (Pass == 0) { continue; }
				g.strokeStyle = RYRgba(110, 62, 34, 0.5); g.lineWidth = 1.4;
				for (const double Q : {0.35, 0.68})
				{
					const double CX = Fi[0] + Fi[2] * 1.3 * Q, CY = Y * Q + 2;
					g.beginPath();
					g.moveTo(CX - 8, CY); g.quadraticCurveTo(CX, CY + 3, CX + 8, CY);
					g.stroke();
				}
				g.fillStyle = RYRgba(255, 226, 196, 0.45);
				el(g, X - 3, Y - 3, 5, 6);
				g.fill();
			}
		}
		g.fillStyle = rg(0, 10, 6, 62, {{0, "#9A6440"}, {1, "#C48B60"}});
		el(g, -4, 12, 60, 20);
		g.fill();
	}
	else
	{
		// the thumb
		const auto Thumb = [&g]() { g.beginPath(); g.moveTo(46, 34); g.quadraticCurveTo(74, 14, 66, -20); g.stroke(); };
		g.strokeStyle = "#6E4226"; g.lineWidth = 27;
		Thumb();
		g.strokeStyle = lg(60, -30, 60, 40, {{0, "#E2AD82"}, {1, "#BC8258"}}); g.lineWidth = 23;
		Thumb();
		g.fillStyle = RYRgba(255, 232, 210, 0.6);
		el(g, 66, -24, 6, 7, 0.1);
		g.fill();
		// the front lip of the palm
		g.fillStyle = lg(0, 4, 0, 72, {{0, "#DDA679"}, {0.6, "#BE855B"}, {1, "#8C5A38"}});
		g.strokeStyle = "#6E4226"; g.lineWidth = 2;
		g.beginPath();
		g.moveTo(-62, 6); g.bezierCurveTo(-64, 46, -40, 72, -22, 78); g.lineTo(34, 78);
		g.bezierCurveTo(52, 66, 62, 44, 58, 10); g.bezierCurveTo(36, 30, -34, 34, -62, 6);
		g.closePath();
		g.fill();
		g.stroke();
		g.strokeStyle = RYRgba(110, 62, 34, 0.55); g.lineWidth = 1.6;
		g.beginPath();
		g.moveTo(-44, 32); g.quadraticCurveTo(-10, 52, 26, 38);
		g.moveTo(40, 30); g.quadraticCurveTo(18, 46, 14, 70);
		g.stroke();
		g.strokeStyle = RYRgba(255, 226, 196, 0.5); g.lineWidth = 2.5;
		g.beginPath();
		g.moveTo(-54, 14); g.bezierCurveTo(-30, 32, 30, 30, 50, 16);
		g.stroke();
		// the cuff
		ln(g, -28, 84, 42, 78, 13, "#8E3A14");
	}
	g.restore();
}

void FDiamondView::DrawRays(FRYCanvas& g)
{
	const double K = std::min(1.0, GT * 2.5);
	g.save();
	g.globalCompositeOperation = ERYComp::Lighter;
	g.translate(GX, GY);
	for (int I = 0; I < 12; ++I)
	{
		const double A = I * Pie / 6 + t * (I % 2 ? 0.35 : -0.25), Len = (90 + 45 * std::sin(t * 2 + I * 1.9)) * K, W = 0.07 + 0.04 * (I % 3);
		g.fillStyle = rg(0, 0, 6, std::max(8.0, Len), {{0, RYRgba(150, 225, 250, 0.4)}, {1, RYRgba(120, 200, 240, 0)}});
		g.beginPath();
		g.moveTo(0, 0);
		g.lineTo(std::cos(A - W) * Len, std::sin(A - W) * Len);
		g.lineTo(std::cos(A + W) * Len, std::sin(A + W) * Len);
		g.closePath();
		g.fill();
	}
	g.restore();
}

// ---------------------------------------------------------------------------------------------------- the whole scene

void FDiamondView::Scene(FRYCanvas& g)
{
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Miter;
	DrawLockArea(g);
	DrawLight(g);
	const bool bBroken = Rules.Mistakes >= MaxMistakes;
	if ((Gem == Set || Gem == Wiggle) && !bBroken)
	{
		const double Pu = 0.5 + 0.5 * std::sin(t * 1.6);
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(DiamondX, DiamondY, 6, 80, {{0, RYRgba(110, 200, 230, 0.16 + Pu * 0.08)}, {1, RYRgba(80, 170, 210, 0)}});
		el(g, DiamondX, DiamondY, 80, 80);
		g.fill();
		g.restore();
		DrawDiamond(g, DiamondX, DiamondY, GRot);
	}
	DrawLantern(g);
	for (const FPiece& C : Chunks) { DrawChunk(g, C); }
	DrawBits(g);
	for (const FPiece& S : Shards)
	{
		g.save();
		g.translate(S.X, S.Y);
		g.rotate(S.Rot);
		g.globalAlpha = std::max(0.0, 1 - S.Life / 2);
		g.fillStyle = S.Col;
		Poly(g, S.Pts);
		g.fill();
		g.strokeStyle = RYRgba(255, 255, 255, 0.8); g.lineWidth = 1;
		g.stroke();
		g.restore();
	}
	if (Palm > 0) { DrawPalm(g, false); }
	if (Gem == Held) { DrawRays(g); }
	if (Gem == Fall || Gem == Held) { DrawDiamond(g, GX, GY, GRot); }
	if (Palm > 0) { DrawPalm(g, true); }
	if (Hands > 0 && bInside) { DrawTools(g); }
	if (RedFlash > 0)
	{
		g.fillStyle = rg(400, 310, 120, 520, {{0, RYRgba(184, 50, 42, RedFlash * 0.12)}, {1, RYRgba(184, 50, 42, RedFlash * 0.55)}});
		g.fillRect(0, 60, 800, 500);
	}
	if (WhiteFlash > 0)
	{
		g.fillStyle = RYRgba(230, 250, 255, WhiteFlash * 0.35);
		g.fillRect(0, 60, 800, 500);
	}
}

void FDiamondView::DrawWords(FRYCanvas& g)
{
	g.textAlign = ERYAlign::Center;
	g.lineJoin = ERYJoin::Round;
	for (const FWord& W : Words)
	{
		const double P = W.Life / W.Max, S = P < 0.15 ? eoc(P / 0.15) * 1.2 : 1.2 - std::min(0.2, P - 0.15);
		g.save();
		g.translate(W.X, W.Y);
		g.scale(S, S);
		g.globalAlpha = P > 0.7 ? std::max(0.0, (1 - P) / 0.3) : 1;
		g.font(W.Size);
		g.lineWidth = 4;
		g.strokeStyle = RYRgba(10, 8, 6, 0.85);
		g.strokeText(W.S, 0, 0);
		g.fillStyle = W.Col;
		g.fillText(W.S, 0, 0);
		g.restore();
	}
	g.textAlign = ERYAlign::Left;
}

void FDiamondView::Hud(FRYCanvas& g)
{
	g.fillStyle = "#0F1218";
	rr(g, 488, 30, 282, 36, 10);
	g.fill();
	g.strokeStyle = "#2C3442"; g.lineWidth = 1.5;
	g.stroke();
	g.fillStyle = "#A9A294";
	g.font(12, false);
	g.fillText(L"Taş", 500, 52);
	for (int I = 0; I < NumStones; ++I)
	{
		const bool bDone = I < Rules.Next;
		const double X = 526 + I * 22;
		g.fillStyle = bDone ? "#E0662A" : "#232A36";
		rr(g, X, 40, 16, 16, 4);
		g.fill();
		if (I == Rules.Next && State == Play)
		{
			g.strokeStyle = RYRgba(255, 200, 112, 0.5 + 0.5 * std::sin(t * 5)); g.lineWidth = 1.5;
			g.stroke();
		}
		g.fillStyle = bDone ? "#14181F" : "#6C7380";
		g.font(10);
		g.textAlign = ERYAlign::Center;
		g.fillText(Fmt(L"%d", I + 1), X + 8, 52);
		g.textAlign = ERYAlign::Left;
	}
	g.fillStyle = "#A9A294";
	g.font(12, false);
	g.fillText(L"Hata", 628, 52);
	for (int I = 0; I < MaxMistakes; ++I)
	{
		const bool bBad = I < Rules.Mistakes;
		g.save();
		g.translate(676 + I * 30, 48);
		g.scale(0.36, 0.36);
		g.fillStyle = bBad ? "#B8322A" : "#7FD3E6";
		Poly(g, Rules.Diamond);
		g.fill();
		g.strokeStyle = bBad ? "#FF8B7E" : "#D8F6FC"; g.lineWidth = 3;
		g.stroke();
		if (bBad)
		{
			g.strokeStyle = "#14181F"; g.lineWidth = 4;
			g.beginPath();
			g.moveTo(-18, -20); g.lineTo(-2, -2); g.lineTo(-8, 10); g.lineTo(6, 26);
			g.stroke();
		}
		g.restore();
	}
	DrawWords(g);
}
}

std::unique_ptr<FRYTaskLogic> RYMakeDiamondLogic()
{
	return std::unique_ptr<FRYTaskLogic>(new RYDiamond::FDiamondLogic());
}

std::unique_ptr<FRYTaskView> RYMakeDiamondView(FRYTaskLogic& InLogic)
{
	return std::unique_ptr<FRYTaskView>(new RYDiamond::FDiamondView(static_cast<RYDiamond::FDiamondLogic&>(InLogic)));
}
