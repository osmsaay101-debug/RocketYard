// Rocket Yard - G-24: rocket assembly, stage 4 "Motor & Ateşleme": jack, cables, ignition (see RYTaskRocket.h).
// Port of the approved concept's taskJack, taskCables and taskIgnition.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>
#include <cmath>

namespace RYRocket
{
namespace S4
{
constexpr double Pi = 3.14159265358979;

static double Hyp(double X, double Y) { return std::sqrt(X * X + Y * Y); }
/** Never 0, to divide by */
static double Dist(double X, double Y) { const double D = Hyp(X, Y); return D > 0 ? D : 0.001; }

// =====================================================================
// TASK 1: jack the engine up. Verb: long lever strokes up and down. Mistake: yanking it squirts oil and the engine sinks.
// =====================================================================
enum EJackEvent { JkGrab = EvTask, JkCreak, JkStroke, JkBurst, JkHome, JkLocked };

class FJack : public FTaskRules
{
public:
	static constexpr double PX = 250, PY = 388, LEN = 158, A0 = -0.2, A1 = 0.92, EX = 470;
	double A = 0.15, Lift = 0, Strain = 0, Slip = 0, Lock = 0;
	bool bHeld = false;
	bool bPress = false; // the last step pushed the lever down

	FPt Tip() const { return FPt(PX - std::cos(A) * LEN, PY - std::sin(A) * LEN); }

	virtual void Init() override
	{
		A = 0.15; Lift = 0; Strain = 0; Slip = 0; Lock = 0; Creak = 0;
		bHeld = bPress = bUp = bBotUp = false;
	}
	virtual double Progress() const override { return Lift; }
	virtual void Down() override
	{
		const FPt P = Tip();
		if (Hyp(L->MX - P.first, L->MY - P.second) < 58 && Slip <= 0)
		{
			bHeld = true;
			L->Ev(JkGrab);
		}
	}
	virtual void Up() override { bHeld = false; }
	virtual void Step(double dt, bool bOn) override
	{
		bPress = false;
		Slip = std::max(0.0, Slip - dt);
		if (bOn && bHeld && Slip <= 0 && Lift < 1)
		{
			const double Tg = FView::clamp(std::atan2(PY - L->MY, PX - L->MX), A0, A1), D = Tg - A;
			if (D < 0) // pressing down: oil resists, this is the part that lifts
			{
				bPress = true;
				const double S = std::max(D, -2.5 * dt);
				A += S;
				Lift = std::min(1.0, Lift - S * 0.098);
				if (D < -0.5) { Strain += dt * 2.3; } else { Strain = std::max(0.0, Strain - dt * 0.8); }
				Creak += -S;
				if (Creak > 0.3) { Creak = 0; L->Ev(JkCreak); }
				if (bUp && A <= A0 + 0.03)
				{
					bUp = false;
					L->Ev(JkStroke);
					L->Work(WorkPump);
				}
			}
			else
			{
				A += std::min(D, 7.5 * dt);
				Strain = std::max(0.0, Strain - dt * 1.1);
				if (A > A1 - 0.1) { bUp = true; }
			}
			if (Strain >= 1)
			{
				Strain = 0; Slip = 0.8; bHeld = false;
				Lift = std::max(0.0, Lift - 0.16);
				L->Stop(0.05);
				L->Miss();
				L->Ev(JkBurst);
			}
			if (Lift >= 1)
			{
				bHeld = false;
				L->Stop(0.07);
				L->Ev(JkHome);
				L->Work(WorkClank);
			}
		}
		else
		{
			Strain = std::max(0.0, Strain - dt);
			if (!bHeld) { A += (0.15 - A) * std::min(1.0, dt * 2.2); }
		}
		if (Lift >= 1)
		{
			Lock = std::min(1.0, Lock + dt / 0.55);
			if (bOn && Lock >= 1)
			{
				L->Ev(JkLocked);
				L->Solved();
			}
		}
	}
	virtual void Bot() override
	{
		if (Lift >= 1) { return; }
		if (!bHeld)
		{
			const FPt P = Tip();
			if (L->bDown) { L->BotUp(P.first, P.second); }
			else if (Slip <= 0) { L->BotDown(P.first, P.second); }
			return;
		}
		if (bBotUp && A > A1 - 0.05) { bBotUp = false; }
		else if (!bBotUp && A < A0 + 0.02) { bBotUp = true; }
		const double Want = bBotUp ? A1 : std::max(A0 - 0.05, A - 0.35);
		L->BotAim(PX - std::cos(Want) * LEN, PY - std::sin(Want) * LEN);
	}

private:
	double Creak = 0;
	bool bUp = false; // the lever has been all the way up since the last full stroke
	bool bBotUp = false;
};

class FJackView : public FTaskView
{
public:
	FJackView(FView& InC, FJack& InR)
		: FTaskView(InC, L"Kriko", L"Kolu tut, yukarı kaldırıp yavaşça bastır. Motor yuvaya kadar çıksın."), R(InR) {}

	virtual void Init() override
	{
		Vis = VV = Sway = SV = Oil = Mn = MV = Drops = 0;
		bGroan = false;
	}
	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		const double PX = FJack::PX, PY = FJack::PY, EX = FJack::EX;
		switch (E.Id)
		{
		case JkGrab: C.snd(ERYTaskSfx::Click, 0.35, 0.8); break;
		case JkCreak:
			SV += C.rr2(-0.35, 0.35);
			C.bump(1.5);
			C.snd(ERYTaskSfx::Squeak, 0.18, C.rr2(0.7, 0.95));
			break;
		case JkStroke:
			C.bump(3);
			C.puff(PX - 60, PY + 60, 3, 60, 6, RYRgba(190, 170, 140));
			C.text(PX - 70, PY - 70, L"gıcır", "#E9C98A", 16, 0.45);
			C.snd(ERYTaskSfx::Pump, 0.6, C.rr2(0.85, 1));
			break;
		case JkBurst:
			Oil = 1;
			C.bump(12);
			SV += 1.4;
			C.bad(PX, PY - 130, L"Yağ fışkırdı! Yavaş bastır");
			C.snd(ERYTaskSfx::Splash, 0.9, 0.9);
			C.snd(ERYTaskSfx::Hiss, 0.6, 1.2);
			break;
		case JkHome:
			C.bump(12);
			for (const double S : {-1.0, 1.0})
			{
				C.spark(EX + S * 60, 206, 18, "#FFE08A");
				C.puff(EX + S * 60, 208, 6, 130, 9);
			}
			C.text(EX, 250, L"KLANK!", "#A8F0B0", 27, 0.9);
			C.snd(ERYTaskSfx::Thud, 1, 0.8);
			C.snd(ERYTaskSfx::Ratchet, 0.7, 0.8);
			break;
		case JkLocked:
			C.spark(EX - 78, 196, 8, "#A8F0B0");
			C.spark(EX + 78, 196, 8, "#A8F0B0");
			C.snd(ERYTaskSfx::Ratchet, 0.8, 1.1);
			break;
		default: break;
		}
	}
	virtual void Update(double dt, bool bOn) override
	{
		const double PX = FJack::PX, PY = FJack::PY;
		Oil = std::max(0.0, Oil - dt * 0.25);
		if (R.bPress && C.rnd() < dt * 12) { C.jet(PX + 26, PY + 20, C.rr2(-20, 20), -30, 4); }
		if (R.Slip > 0.25) // 5 drops every 1/60 s
		{
			for (Drops += dt * 300; Drops >= 1; Drops -= 1)
			{
				const double VX = C.rr2(-40, 260), VY = C.rr2(-420, -160);
				const FRYCol Col = C.rnd() < 0.6 ? FRYCol("#3A2A14") : FRYCol("#7A5A24");
				C.drop(PX + 30, PY + 6, VX, VY, Col, C.rr2(2.5, 5.5));
			}
		}
		VV += ((R.Lift - Vis) * 130 - VV * 13) * dt;
		Vis += VV * dt;
		MV += ((R.Strain - Mn) * 160 - MV * 14) * dt;
		Mn += MV * dt;
		SV += (-38 * Sway - 2.6 * SV) * dt;
		Sway += SV * dt;
		if (R.Lift >= 1) { Sway *= std::pow(0.85, dt * 60); }
		if (R.Strain > 0.45 && !bGroan) { bGroan = true; C.snd(ERYTaskSfx::Strain, 0.6, 1); }
		else if (R.Strain < 0.2) { bGroan = false; }
	}
	virtual void Draw(FRYCanvas& g) override
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Round;
		// Top = the platform the engine stands on
		const double t = C.time, X = FJack::EX, PX = FJack::PX, PY = FJack::PY, LEN = FJack::LEN, Top = 446 - Vis * 112;

		// rocket tail with the mounting ring
		g.fillStyle = C.gr(X - 110, 0, X + 110, 0, {"#7F7768", "#EDE5D4", "#FBF6EA", "#CFC6B3", "#746C5E"});
		g.fillRect(X - 110, 100, 220, 66);
		g.fillStyle = "#E0662A";
		g.fillRect(X - 110, 124, 220, 12);
		for (const double S : {-1.0, 1.0})
		{
			C.box(g, X + S * 152 - 30, 100, 60, 84, 8, C.gr(X + S * 152 - 30, 0, X + S * 152 + 30, 0, {"#7E2A14", "#F08A50", "#E0662A", "#7A2A12"}), "#2A0E06", 1.5);
			C.box(g, X + S * 152 - 33, 168, 66, 10, 3, "#8A949A", "#2A3136", 1.2);
		}
		C.box(g, X - 118, 162, 236, 22, 5, C.gr(X - 118, 0, X + 118, 0, {"#4A5358", "#E2E8EA", "#59646B"}), "#1B2024", 2);
		for (int I = 0; I < 9; ++I) { C.rivet(g, X - 100 + I * 25, 173, 4); }
		C.box(g, X - 62, 183, 124, 8, 2, "#12161A");
		for (const double S : {-1.0, 1.0}) { C.seg(g, X + S * 52, 184, X + S * 52, 208, "#C3CCD0", 6); }

		// scissor lift
		const double Bw = 92, Fy = 486, Hh = Fy - Top - 12;
		C.box(g, X - 120, Fy, 240, 14, 4, C.gr(0, Fy, 0, Fy + 14, {"#E5B53A", "#8A6A1C"}), "#3A2A08", 1.8);
		const double W = std::sqrt(std::max(400.0, 190.0 * 190 - Hh * Hh)) / 2;
		for (const double S : {-1.0, 1.0})
		{
			C.seg(g, X - S * W, Fy, X + S * W, Top + 12, "#1B2024", 15);
			C.seg(g, X - S * W, Fy, X + S * W, Top + 12, S > 0 ? "#E5B53A" : "#B88A1C", 10);
			C.seg(g, X - S * W + 2, Fy - 3, X + S * W - 2, Top + 9, "rgba(255,255,255,0.3)", 2);
		}
		C.rivet(g, X, (Fy + Top + 12) / 2, 7);
		for (const double S : {-1.0, 1.0})
		{
			C.disc(g, X + S * W, Fy - 2, 7, "#2A3136", "#8A949A", 2);
			C.disc(g, X + S * W, Top + 14, 7, "#2A3136", "#8A949A", 2);
		}
		const double Cx = X - 52;
		C.seg(g, Cx, Fy, Cx, Fy - 22, "#39424F", 24);
		C.seg(g, Cx, Fy - 22, Cx + 14, Top + 14, "#D5DCDF", 10);
		C.seg(g, Cx - 2, Fy - 22, Cx + 12, Top + 14, "#FFFFFF", 2.5);
		C.box(g, X - Bw - 14, Top, Bw * 2 + 28, 14, 4, C.gr(0, Top, 0, Top + 14, {"#C3CBCF", "#59646B"}), "#1B2024", 1.8);
		C.hazard(g, X - Bw - 12, Top + 2, Bw * 2 + 24, 5, 6);
		Engine(g, X, Top, Sway);

		// clamps close once the engine is home
		const double K = C.eBack(C.clamp(R.Lock * 1.2, 0, 1));
		for (const double S : {-1.0, 1.0})
		{
			g.save();
			g.translate(X + S * 104, 190);
			g.rotate(S * (1 - K) * 1.25);
			C.box(g, S > 0 ? -40 : 0, -7, 40, 15, 5, C.gr(0, -7, 0, 8, {"#F08A50", "#A8481A"}), "#3A1608", 1.8);
			C.disc(g, 0, 0, 7, "#4A5358", "#14181B", 1.5);
			g.restore();
		}
		if (R.Lock > 0.6) { C.glow(g, X, 196, 130, RYRgba(110, 240, 140), 0.4 * R.Lock); }

		// remaining height marks
		for (int I = 0; I <= 5; ++I) { C.seg(g, X + 132, 446 - I * 22.4, X + (I % 5 ? 142 : 150), 446 - I * 22.4, "rgba(233,226,210,0.6)", 2); }
		C.poly(g, {{X + 128, Top}, {X + 114, Top - 7}, {X + 114, Top + 7}}, R.Lift >= 1 ? "#4FCB63" : "#F2A623");
		C.box(g, X + 154, 334 - 11, 44, 22, 6, R.Lift >= 1 ? "#2E9B45" : "#1A2027", "#4FCB63", 1.8);
		C.label(g, L"YUVA", X + 176, 339, "#E9E2D2", 12, true);

		// pump unit: hose, body, gauge, lever
		g.strokeStyle = "#0E1114";
		g.lineWidth = 11;
		g.beginPath();
		g.moveTo(PX + 36, 462);
		g.bezierCurveTo(PX + 80, 500, X - 130, 500, Cx, 480);
		g.stroke();
		g.strokeStyle = "rgba(255,255,255,0.18)";
		g.lineWidth = 2.5;
		g.stroke();
		if (Oil > 0) { C.oval(g, PX + 54, 494, 62 * std::min(1.0, Oil * 2), 8, "rgba(40,28,10,0.8)"); }
		C.box(g, PX - 50, 476, 104, 18, 5, "#3A444B", "#12161A", 2);
		C.box(g, PX - 34, PY + 6, 72, 92, 10, C.gr(PX - 34, 0, PX + 38, 0, {"#7E2016", "#E8604C", "#B8322A", "#6A1810"}), "#2A0C08", 2);
		C.box(g, PX - 12, PY - 12, 24, 26, 4, "#59646B", "#14181B", 1.8);
		const double Gx = PX + 2, Gy = PY + 54, Na = Pi * (0.8 + 1.4 * C.clamp(Mn, 0, 1.1));
		C.disc(g, Gx, Gy, 27, "#AEB8BC", "#14181B", 2);
		C.disc(g, Gx, Gy, 22, "#F4EDDC");
		g.lineWidth = 6;
		g.strokeStyle = "#3FA34D";
		g.beginPath();
		g.arc(Gx, Gy, 17, Pi * 0.8, Pi * 1.65);
		g.stroke();
		g.strokeStyle = "#C4331F";
		g.beginPath();
		g.arc(Gx, Gy, 17, Pi * 1.78, Pi * 2.2);
		g.stroke();
		C.seg(g, Gx, Gy, Gx + std::cos(Na) * 18, Gy + std::sin(Na) * 18, "#14181B", 3);
		C.disc(g, Gx, Gy, 4, "#14181B");
		if (Mn > 0.5) { C.glow(g, Gx, Gy, 60, RYRgba(255, 70, 40), (Mn - 0.4) * 0.9); }
		const double Rod = PY + 8 - std::sin(R.A) * 26;
		C.seg(g, PX - 26, PY + 16, PX - 26, Rod, "#D5DCDF", 8);
		g.save();
		g.translate(PX, PY);
		g.rotate(R.A);
		C.box(g, -LEN - 6, -7, LEN + 20, 15, 7, "#14181B");
		C.box(g, -LEN - 4, -6, LEN + 16, 11, 5, C.gr(0, -6, 0, 5, {"#E8EEF0", "#8C979D"}));
		C.box(g, -LEN - 16, -10, 52, 21, 9, "#1B2024");
		C.box(g, -LEN - 14, -9, 48, 16, 8, R.bHeld ? "#F07A3C" : "#E0662A");
		for (int I = 0; I < 5; ++I) { C.seg(g, -LEN - 6 + I * 8, -8, -LEN - 6 + I * 8, 7, "rgba(0,0,0,0.3)", 2); }
		g.restore();
		C.rivet(g, PX, PY, 9);
		if (C.L.CanPlay() && !R.bHeld && R.Slip <= 0 && R.Lift < 1)
		{
			const FPt P = R.Tip();
			const double Q = std::sin(t * 4) * 5;
			C.disc(g, P.first, P.second, 34 + Q * 0.6, NoPaint, "rgba(255,210,122,0.8)", 3);
			for (const double S : {-1.0, 1.0})
			{
				C.poly(g, {{P.first - 9, P.second + S * (48 + Q)}, {P.first + 9, P.second + S * (48 + Q)}, {P.first, P.second + S * (60 + Q)}}, "#FFD27A");
			}
		}
	}
	virtual void Cursor(FRYCanvas& g) override
	{
		if (R.bHeld)
		{
			const FPt P = R.Tip();
			C.drawFist(g, P.first + 6, P.second, R.A);
		}
		else { C.drawHand(g, C.HX, C.HY, C.btn ? 1 : 0); }
	}

private:
	/** The concept's C.bell (the core keeps its own for itself) */
	static void Bell(FRYCanvas& g, double X, double Y, double W, double H)
	{
		g.beginPath();
		g.moveTo(X - W * 0.45, Y);
		g.bezierCurveTo(X - W * 0.5, Y + H * 0.4, X - W, Y + H * 0.5, X - W, Y + H);
		g.lineTo(X + W, Y + H);
		g.bezierCurveTo(X + W, Y + H * 0.5, X + W * 0.5, Y + H * 0.4, X + W * 0.45, Y);
		g.closePath();
		g.fillStyle = FView::gr(X - W, 0, X + W, 0, {"#4A3A30", "#C98B5A", "#8A5A3A", "#33261F"});
		g.fill();
		FView::oval(g, X, Y + H, W, W * 0.22, "#1A1412", "#D9A878", 1.2);
	}
	/** Turbopump, chamber and copper bell; stands 142 px tall on the platform */
	void Engine(FRYCanvas& g, double X, double Y, double Sw)
	{
		g.save();
		g.translate(X, Y);
		g.rotate(Sw * 0.045);
		for (const double S : {-1.0, 1.0}) { C.poly(g, {{S * 50, 0}, {S * 74, 0}, {S * 56, -26}, {S * 44, -22}}, "#8A5E3C", "#2A1A10", 1.5); }
		Bell(g, 0, -78, 56, 72);
		for (int I = 1; I < 5; ++I)
		{
			g.strokeStyle = "rgba(40,20,10,0.35)";
			g.lineWidth = 1.6;
			g.beginPath();
			g.ellipse(0, -72 + I * 15, 27 + I * 7, 5, 0, 0.1, 3.04);
			g.stroke();
		}
		C.box(g, -30, -118, 60, 42, 8, C.gr(-30, 0, 30, 0, {"#4A5358", "#E2E8EA", "#8C979D", "#39424F"}), "#14181B", 1.8);
		for (const double Q : {-110.0, -88.0}) { C.seg(g, -30, Q, 30, Q, "rgba(20,26,30,0.5)", 2.5); }
		g.strokeStyle = "#1B2024";
		g.lineWidth = 12;
		g.beginPath();
		g.moveTo(28, -108);
		g.bezierCurveTo(64, -108, 60, -70, 40, -56);
		g.stroke();
		g.strokeStyle = "#E5B53A";
		g.lineWidth = 7.5;
		g.stroke();
		g.strokeStyle = "#1B2024";
		g.lineWidth = 12;
		g.beginPath();
		g.moveTo(-28, -104);
		g.bezierCurveTo(-66, -104, -62, -66, -42, -54);
		g.stroke();
		g.strokeStyle = "#5FA6C4";
		g.lineWidth = 7.5;
		g.stroke();
		C.disc(g, 44, -94, 14, "#B8322A", "#2A0C08", 2);
		C.disc(g, 44, -94, 5, "#F2C0B4");
		C.disc(g, -46, -90, 13, "#2E6A8A", "#0C1A22", 2);
		C.disc(g, -46, -90, 4.5, "#CBE8F4");
		C.box(g, -74, -138, 148, 20, 5, C.gr(-74, 0, 74, 0, {"#59646B", "#F2F6F7", "#6E7A80"}), "#14181B", 2);
		for (int I = 0; I < 6; ++I) { C.rivet(g, -62 + I * 24.8, -128, 3.4); }
		for (const double S : {-1.0, 1.0}) { C.disc(g, S * 52, -138, 4, "#0C0F12"); }
		g.restore();
	}

	FJack& R;
	double Vis = 0, VV = 0, Sway = 0, SV = 0, Oil = 0, Mn = 0, MV = 0, Drops = 0;
	bool bGroan = false;
};

// =====================================================================
// TASK 2: cables. Verb: drag the plug to the jack of the same colour. Mistake: wrong colour sparks and throws the plug back.
// The ropes are judged (where the plug is when it is let go), so they swing in the rules.
// =====================================================================
enum ECableEvent { CbGrab = EvTask, CbDrop, CbPlug, CbWrong };

class FCables : public FTaskRules
{
public:
	static constexpr int NP = 24;
	static constexpr double AY[4] = {186, 242, 298, 354};
	static constexpr double AX = 92, JX = 648, SEG = 26;
	struct FNode { double X = 0, Y = 0, PX = 0, PY = 0; };
	struct FCable
	{
		int Col = 0;
		FNode P[NP];
		double Fl = 0;
		int Con = -1;
		const FNode& End() const { return P[NP - 1]; }
	};
	struct FHole { int Col = 0; double X = 0, Y = 0; bool bUsed = false; };
	FCable Cb[4];
	FHole Jk[4];
	int Grab = -1;

	virtual void Init() override
	{
		int Pm[4] = {0, 1, 2, 3};
		int N = 0, Same = 0;
		do
		{
			for (int I = 3; I > 0; --I) { std::swap(Pm[I], Pm[L->Rand().Int(0, I)]); }
			++N;
			Same = 0;
			for (int I = 0; I < 4; ++I) { Same += Pm[I] == I ? 1 : 0; }
		} while (N < 20 && Same > 1);
		for (int I = 0; I < 4; ++I)
		{
			Jk[I] = FHole();
			Jk[I].Col = Pm[I]; Jk[I].X = JX; Jk[I].Y = AY[I];
			NewCable(I);
		}
		Grab = -1;
		Hx = L->MX; Hy = L->MY; Hvx = Hvy = 0;
		for (int K = 0; K < 160; ++K) { Sim(1.0 / 120); }
	}
	virtual double Progress() const override
	{
		int N = 0;
		for (const FHole& J : Jk) { N += J.bUsed ? 1 : 0; }
		return N / 4.0;
	}
	virtual void Down() override
	{
		double Best = 36;
		int Bi = -1;
		for (int I = 0; I < 4; ++I)
		{
			if (Cb[I].Con >= 0) { continue; }
			for (int K = 0; K < 3; ++K)
			{
				const FNode& P = Cb[I].P[NP - 1 - K];
				const double D = Hyp(P.X - L->MX, P.Y - L->MY);
				if (D < Best) { Best = D; Bi = I; }
			}
		}
		Grab = Bi;
		if (Grab >= 0) { L->Ev(CbGrab, Grab); }
	}
	virtual void Up() override
	{
		if (Grab < 0) { return; }
		FCable& B = Cb[Grab];
		double Best = 46;
		int Ji = -1;
		for (int I = 0; I < 4; ++I)
		{
			if (Jk[I].bUsed) { continue; }
			double D = Hyp(Jk[I].X - B.End().X, Jk[I].Y - B.End().Y);
			// the plug swings behind a quick hand: let go right at the jack counts too, if the plug is nearly there
			if (D < 110) { D = std::min(D, Hyp(Jk[I].X - L->MX, Jk[I].Y - L->MY)); }
			if (D < Best) { Best = D; Ji = I; }
		}
		if (Ji < 0) { L->Ev(CbDrop, Grab); }
		else if (Jk[Ji].Col == B.Col)
		{
			B.Con = Ji;
			Jk[Ji].bUsed = true;
			L->Stop(0.04);
			L->Ev(CbPlug, Grab, Ji);
			L->Work(WorkClank);
		}
		else
		{
			for (int K = 1; K < 8; ++K)
			{
				FNode& P = B.P[NP - K];
				P.PX = P.X + (17 - K * 1.8);
				P.PY = P.Y + (4 - K * 0.5);
			}
			L->Miss();
			L->Ev(CbWrong, Grab, Ji);
		}
		Grab = -1;
	}
	virtual void Step(double dt, bool bOn) override
	{
		// the springy hand the plug hangs on (the concept's C.hx, C.hy)
		Hvx += (620 * (L->MX - Hx) - 40 * Hvx) * dt;
		Hvy += (620 * (L->MY - Hy) - 40 * Hvy) * dt;
		Hx += Hvx * dt;
		Hy += Hvy * dt;
		Sim(dt / 2);
		Sim(dt / 2);
		if (!bOn) { return; }
		bool bAll = true;
		for (const FHole& J : Jk) { bAll = bAll && J.bUsed; }
		if (bAll) { L->Solved(); }
	}
	virtual void Bot() override
	{
		if (Grab >= 0)
		{
			const FCable& B = Cb[Grab];
			for (const FHole& J : Jk)
			{
				if (J.Col != B.Col) { continue; }
				if (Hyp(B.End().X - J.X, B.End().Y - J.Y) < 16) { L->BotUp(J.X, J.Y); }
				else { L->BotAim(J.X, J.Y); }
				return;
			}
			return;
		}
		for (const FCable& B : Cb)
		{
			if (B.Con >= 0) { continue; }
			if (L->bDown) { L->BotUp(B.End().X, B.End().Y); }
			else { L->BotDown(B.End().X, B.End().Y); }
			return;
		}
	}

private:
	void NewCable(int Col)
	{
		FCable& B = Cb[Col];
		B = FCable();
		const double Ay = AY[Col], Fl = 502 - Col * 9, Drop = Fl - Ay - 10;
		B.Col = Col;
		B.Fl = Fl;
		for (int K = 0; K < NP; ++K)
		{
			const double D = K * SEG;
			double X = 0, Y = 0;
			if (K < 2) { X = AX + D; Y = Ay; }
			else if (D - SEG < Drop) { X = AX + SEG + 10; Y = Ay + D - SEG; }
			else { X = AX + SEG + 10 + (D - SEG - Drop); Y = Fl; }
			FNode& P = B.P[K];
			P.X = P.PX = X;
			P.Y = P.PY = Y;
		}
	}
	/** Verlet rope, 4 cables */
	void Sim(double H)
	{
		for (int Ci = 0; Ci < 4; ++Ci)
		{
			FCable& Cable = Cb[Ci];
			FNode* P = Cable.P;
			for (int K = 2; K < NP; ++K)
			{
				FNode& N = P[K];
				const double VX = (N.X - N.PX) * 0.986, VY = (N.Y - N.PY) * 0.986;
				N.PX = N.X; N.PY = N.Y;
				N.X += VX;
				N.Y += VY + 1500 * H * H;
			}
			double Ex = 0, Ey = 0;
			int Pin = 0;
			if (Cable.Con >= 0)
			{
				const FHole& J = Jk[Cable.Con];
				Ex = J.X - 2; Ey = J.Y; Pin = 2;
			}
			else if (Grab == Ci)
			{
				const FNode& N = P[1];
				double DX = Hx - N.X, DY = Hy - N.Y;
				const double D = Hyp(DX, DY), M = SEG * (NP - 2) - 8;
				if (D > M) { DX *= M / D; DY *= M / D; }
				Ex = FView::clamp(N.X + DX, 74, 726);
				Ey = std::min(N.Y + DY, Cable.Fl);
				Pin = 1;
			}
			for (int It = 0; It < 22; ++It)
			{
				if (Pin)
				{
					P[NP - 1].X = Ex; P[NP - 1].Y = Ey;
					if (Pin == 2) { P[NP - 2].X = Ex - SEG; P[NP - 2].Y = Ey; }
				}
				for (int K = 1; K < NP - 1; ++K)
				{
					FNode& A = P[K];
					FNode& B = P[K + 1];
					const double DX = B.X - A.X, DY = B.Y - A.Y, D = Dist(DX, DY);
					double Wa = K <= 1 ? 0 : 1, Wb = 1;
					if (Pin && K + 1 == NP - 1) { Wb = 0; }
					if (Pin == 2 && K + 1 == NP - 2) { Wb = 0; }
					if (Pin == 2 && K == NP - 2) { Wa = 0; }
					const double W = Wa + Wb;
					if (W <= 0) { continue; }
					const double Q = (D - SEG) / D / W;
					A.X += DX * Q * Wa; A.Y += DY * Q * Wa;
					B.X -= DX * Q * Wb; B.Y -= DY * Q * Wb;
				}
				// stiffness: every second node keeps its distance
				for (int K = 1; K < NP - 2; ++K)
				{
					FNode& A = P[K];
					FNode& B = P[K + 2];
					const double DX = B.X - A.X, DY = B.Y - A.Y, D = Dist(DX, DY);
					if (D < SEG * 1.8)
					{
						const double Q = (D - SEG * 1.8) / D * 0.16;
						if (K > 1) { A.X += DX * Q; A.Y += DY * Q; }
						if (!(Pin && K + 2 >= NP - Pin)) { B.X -= DX * Q; B.Y -= DY * Q; }
					}
				}
				for (int K = 2; K < NP; ++K)
				{
					FNode& N = P[K];
					if (N.Y < 130) { N.Y = 130; }
					const double Fy = Cable.Fl + std::sin(K * 0.75 + Ci * 1.9) * 4.5;
					if (N.Y > Fy) { N.Y = Fy; N.PX = FView::lerp(N.X, N.PX, 0.75); }
					N.X = FView::clamp(N.X, 78, 722);
				}
			}
		}
	}

	double Hx = 400, Hy = 330, Hvx = 0, Hvy = 0;
};

class FCablesView : public FTaskView
{
public:
	FCablesView(FView& InC, FCables& InR) : FTaskView(InC, L"Kablo", L"Kablo ucunu aynı renkli yuvaya sürükle."), R(InR) {}

	virtual void Init() override
	{
		for (int I = 0; I < 4; ++I) { Pop[I] = Bad[I] = Ins[I] = 0; }
		Idle = 1.2;
	}
	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		const int I = int(E.A), J = int(E.B);
		switch (E.Id)
		{
		case CbGrab: C.snd(ERYTaskSfx::Rustle, 0.4, 1.1); break;
		case CbDrop: C.snd(ERYTaskSfx::Rustle, 0.3, 0.8); break;
		case CbPlug:
		{
			const FCables::FHole& H = R.Jk[J];
			Pop[J] = 1;
			C.bump(4);
			C.spark(H.X - 4, H.Y, 22, C.COL(R.Cb[I].Col, 1));
			C.ring(H.X, H.Y);
			C.text(H.X - 30, H.Y - 24, L"tık", "#DDF5D8", 19, 0.6);
			C.snd(ERYTaskSfx::Click, 0.9, 0.9);
			C.snd(ERYTaskSfx::Arc, 0.25, 1.5);
			break;
		}
		case CbWrong:
		{
			const FCables::FHole& H = R.Jk[J];
			Bad[J] = 1;
			C.bump(6);
			C.spark(H.X - 4, H.Y, 14, "#FF8B6A");
			C.bad(H.X - 46, H.Y - 24, L"Renk yanlış");
			C.snd(ERYTaskSfx::Arc, 0.8, 0.8);
			break;
		}
		default: break;
		}
	}
	virtual void Update(double dt, bool bOn) override
	{
		for (int I = 0; I < 4; ++I)
		{
			Pop[I] = std::max(0.0, Pop[I] - dt * 2.2);
			Bad[I] = std::max(0.0, Bad[I] - dt * 1.6);
			Ins[I] += ((R.Cb[I].Con >= 0 ? 1 : 0) - Ins[I]) * std::min(1.0, dt * 20);
		}
		if (!bOn) { return; }
		Idle -= dt;
		if (Idle <= 0)
		{
			Idle = C.rr2(1.4, 3.4);
			int Free[4] = {0, 0, 0, 0}, N = 0;
			for (int I = 0; I < 4; ++I) { if (R.Cb[I].Con < 0) { Free[N++] = I; } }
			if (N > 0)
			{
				const FCables::FNode& P = R.Cb[Free[std::min(N - 1, int(C.rnd() * N))]].End();
				C.spark(P.X + 8, P.Y, 5, "#BFE6FF");
				C.snd(ERYTaskSfx::Arc, 0.12, 1.7);
			}
		}
	}
	virtual void Draw(FRYCanvas& g) override
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Round;
		const double t = C.time;
		const int Gi = R.Grab;
		C.label(g, L"MOTOR KABLOLARI", 400, 144, "rgba(233,226,210,0.35)", 15, true);
		C.box(g, 54, 160, 40, 222, 6, C.gr(60, 0, 100, 0, {"#4B555C", "#788389"}), "rgba(0,0,0,0.5)", 1.5);
		C.rivet(g, 74, 168, 3);
		C.rivet(g, 74, 374, 3);
		C.box(g, 640, 162, 92, 226, 8, "rgba(0,0,0,0.4)");
		C.box(g, 636, 156, 92, 228, 8, C.gr(636, 0, 730, 0, {"#808B91", "#4B555C"}), "rgba(0,0,0,0.5)", 1.5);
		C.seg(g, 642, 158, 722, 158, "rgba(255,255,255,0.25)", 1.5);
		for (int I = 0; I < 4; ++I)
		{
			const FCables::FHole& J = R.Jk[I];
			const double S = 1 + std::sin(Pop[I] * Pi) * 0.18;
			g.save();
			g.translate(J.X + 10, J.Y);
			g.scale(S, S);
			if (Gi >= 0 && !J.bUsed)
			{
				const FCables::FNode& E = R.Cb[Gi].End();
				const bool bNear = Hyp(E.X - J.X, E.Y - J.Y) < 70;
				C.disc(g, 0, 0, 24, NoPaint, RYRgba(255, 240, 200, bNear ? 0.9 : 0.25 + 0.2 * std::sin(t * 6)), bNear ? 3 : 1.5);
			}
			C.disc(g, 0, 0, 18.5, C.grc(-12, -14, 12, 16, {C.COL(J.Col, 1), C.COL(J.Col, 0), C.COL(J.Col, 2)}), "rgba(0,0,0,0.5)", 1.2);
			C.disc(g, 0, 0, 12.5, "#AEB7BB");
			C.disc(g, 0, 0, 10, "#0B0D0F");
			for (const FPt& Q : {FPt(-3, -3), FPt(3.4, -3), FPt(0, 3.6)}) { C.disc(g, Q.first, Q.second, 1.8, "#B7793C"); }
			g.restore();
			C.led(g, J.X + 56, J.Y, 7, J.bUsed ? 1 : 0, Bad[I] > 0 ? (std::sin(Bad[I] * 30) > 0 ? 1 : 0.2) : (J.bUsed ? 1 : 0.22 + 0.1 * std::sin(t * 2 + J.Y)));
		}
		g.lineCap = ERYCap::Round;
		for (const FCables::FCable& B : R.Cb)
		{
			g.strokeStyle = "rgba(0,0,0,0.3)";
			g.lineWidth = 10;
			Rope(g, B, 5, 7);
			g.stroke();
		}
		g.lineCap = ERYCap::Butt;
		// the one in the hand comes last
		for (int I = 0; I < 4; ++I) { if (I != Gi) { DrawCable(g, I); } }
		if (Gi >= 0) { DrawCable(g, Gi); }
		for (int I = 0; I < 4; ++I)
		{
			const double Y = FCables::AY[I];
			C.box(g, 84, Y - 11, 20, 22, 4, C.gr(0, Y - 12, 0, Y + 12, {"#A7B1B6", "#4A5257"}), "rgba(0,0,0,0.5)", 1.2);
			g.fillStyle = C.COL(I, 0);
			g.fillRect(100, Y - 11, 4, 22);
		}
	}
	virtual void Cursor(FRYCanvas& g) override
	{
		if (R.Grab >= 0)
		{
			const FCables::FNode& P = R.Cb[R.Grab].End();
			C.drawFist(g, P.X - 12, P.Y + 2, 0);
		}
		else { C.drawHand(g, C.HX, C.HY, C.btn ? 1 : 0); }
	}

private:
	/** The cable as the current path */
	static void Rope(FRYCanvas& g, const FCables::FCable& B, double Ox, double Oy)
	{
		const FCables::FNode* P = B.P;
		const int N = FCables::NP;
		g.beginPath();
		g.moveTo(P[0].X + Ox, P[0].Y + Oy);
		for (int K = 1; K < N - 1; ++K)
		{
			g.quadraticCurveTo(P[K].X + Ox, P[K].Y + Oy, (P[K].X + P[K + 1].X) / 2 + Ox, (P[K].Y + P[K + 1].Y) / 2 + Oy);
		}
		g.lineTo(P[N - 1].X + Ox, P[N - 1].Y + Oy);
	}
	void DrawCable(FRYCanvas& g, int Index)
	{
		const FCables::FCable& B = R.Cb[Index];
		const FRYCol K0 = C.COL(B.Col, 0), K1 = C.COL(B.Col, 1), K2 = C.COL(B.Col, 2);
		struct FCoat { FRYCol Col; double W, Ox, Oy; };
		const FCoat Coats[4] = {{FRYCol("#0F1113"), 11.5, 0, 0}, {K2, 9, 0, 0}, {K0, 6.5, -0.4, -1}, {K1, 1.8, -0.8, -2.6}};
		g.lineCap = ERYCap::Round;
		for (const FCoat& Q : Coats)
		{
			g.strokeStyle = Q.Col;
			g.lineWidth = Q.W;
			Rope(g, B, Q.Ox, Q.Oy);
			g.stroke();
		}
		g.lineCap = ERYCap::Butt;
		const FCables::FNode& E = B.P[FCables::NP - 1];
		const FCables::FNode& Back = B.P[FCables::NP - 3];
		g.save();
		g.translate(E.X, E.Y);
		g.rotate(B.Con >= 0 ? 0 : std::atan2(E.Y - Back.Y, E.X - Back.X));
		C.box(g, -24, -8.5, 25, 17, 5, K2);
		C.box(g, -24, -8.5, 25, 13, 5, K0);
		for (int I = 0; I < 4; ++I) { C.seg(g, -19 + I * 5, -8, -19 + I * 5, 8, "rgba(0,0,0,0.35)", 1.4); }
		const double Ln = 14 - Ins[Index] * 8;
		C.box(g, 0, -7, Ln, 14, 2, C.gr(0, -7, 0, 7, {"#F0F4F5", "#A3ADB2", "#5A6368"}));
		if (Ins[Index] < 0.5)
		{
			g.fillStyle = "#D08B45";
			for (const double Y : {-4.5, -0.8, 2.8}) { g.fillRect(Ln, Y, 6, 2.4); }
		}
		g.restore();
	}

	FCables& R;
	double Pop[4] = {0, 0, 0, 0}, Bad[4] = {0, 0, 0, 0}; // by jack
	double Ins[4] = {0, 0, 0, 0};                        // by cable
	double Idle = 1.2;
};

// =====================================================================
// TASK 3: ignition sequence on the nav chip. Verb: watch, remember, flip the switches in order. Mistake: the board shorts out and replays.
// =====================================================================
enum EIgniteEvent { IgLamp = EvTask, IgSwitch, IgRight, IgRound, IgShort, IgBack };

class FIgnite : public FTaskRules
{
public:
	enum class EState { Show, Input, Pause, Err, Boot };
	static constexpr double X[5] = {148, 274, 400, 526, 652};
	struct FSwitch { double A = 0, V = 0, Lamp = 0; bool bOn = false; };
	FSwitch Sw[5];
	EState St = EState::Show;
	int Round = 0;
	double Boot = 0;

	/** Switches in a round: 3, 4, 5 */
	static int Need(int InRound) { return InRound == 0 ? 3 : InRound == 1 ? 4 : 5; }
	/** The switch under a point, or -1 */
	static int At(double Mx, double My)
	{
		for (int K = 0; K < 5; ++K) { if (std::fabs(Mx - X[K]) < 50 && My > 318 && My < 492) { return K; } }
		return -1;
	}

	virtual void Init() override
	{
		Round = 0;
		for (FSwitch& S : Sw) { S = FSwitch(); }
		NewSeq();
		St = EState::Show;
		T = -0.7;
		Idx = 0;
		Boot = 0;
	}
	virtual double Progress() const override { return (Round + (St == EState::Input ? double(Idx) / Need(Round) : 0)) / 3; }
	virtual void Down() override
	{
		if (St != EState::Input) { return; }
		const int K = At(L->MX, L->MY);
		if (K < 0 || Sw[K].bOn) { return; }
		FSwitch& S = Sw[K];
		S.bOn = true;
		S.V += 6;
		L->Ev(IgSwitch, K);
		if (Seq[Idx] == K)
		{
			S.Lamp = 1;
			++Idx;
			L->Ev(IgRight, K);
			if (Idx >= Need(Round))
			{
				++Round;
				St = Round >= 3 ? EState::Boot : EState::Pause;
				T = 0;
				L->Ev(IgRound, Round);
				L->Work(Round >= 3 ? WorkHiss : WorkClank);
			}
		}
		else
		{
			St = EState::Err;
			T = 0;
			L->Stop(0.05);
			L->Miss();
			L->Ev(IgShort, K);
			L->Work(WorkSpark);
		}
	}
	virtual void Step(double dt, bool bOn) override
	{
		for (FSwitch& S : Sw)
		{
			S.V += (((S.bOn ? 1 : 0) - S.A) * 520 - S.V * 20) * dt;
			S.A += S.V * dt;
			if (St != EState::Input || !S.bOn) { S.Lamp = std::max(0.0, S.Lamp - dt * 5); }
		}
		T += dt;
		if (St == EState::Show && bOn)
		{
			const int K = int(std::floor(T / 0.56)), N = Need(Round);
			const double F = T / 0.56 - K;
			if (T >= 0 && K < N)
			{
				if (F < 0.66)
				{
					if (Idx != K + 1) { Idx = K + 1; L->Ev(IgLamp, Seq[K]); }
					Sw[Seq[K]].Lamp = 1;
				}
			}
			else if (K >= N) { St = EState::Input; Idx = 0; }
		}
		else if (St == EState::Pause)
		{
			if (T > 0.45) { AllOff(); }
			if (T > 0.8) { NewSeq(); St = EState::Show; T = -0.25; Idx = 0; }
		}
		else if (St == EState::Err)
		{
			if (T < 0.6) { for (FSwitch& S : Sw) { S.Lamp = std::sin(T * 42) > 0 ? 1 : 0; } }
			if (T > 0.35) { AllOff(); }
			if (T > 1.1) { St = EState::Show; T = -0.2; Idx = 0; }
		}
		else if (St == EState::Boot)
		{
			Boot = std::min(1.0, Boot + dt / 0.9);
			for (FSwitch& S : Sw) { S.bOn = true; S.Lamp = 1; }
			if (bOn && Boot >= 1) { L->Solved(); }
		}
	}
	virtual void Bot() override
	{
		if (St != EState::Input) { return; }
		const double Bx = X[Seq[Idx]], By = 410;
		if (L->bDown) { L->BotUp(Bx, By); } else { L->BotDown(Bx, By); }
	}

private:
	void AllOff()
	{
		bool bAny = false;
		for (FSwitch& S : Sw) { bAny = bAny || S.bOn; S.bOn = false; }
		if (bAny) { L->Ev(IgBack); }
	}
	/** A round asks for the first Need(Round) of a shuffled five */
	void NewSeq()
	{
		for (int I = 0; I < 5; ++I) { Seq[I] = I; }
		for (int I = 4; I > 0; --I) { std::swap(Seq[I], Seq[L->Rand().Int(0, I)]); }
	}

	int Seq[5] = {0, 1, 2, 3, 4};
	int Idx = 0;
	double T = 0;
};

class FIgniteView : public FTaskView
{
public:
	FIgniteView(FView& InC, FIgnite& InR)
		: FTaskView(InC, L"Ateşleme", L"Lambaların sırasını izle, sonra şalterleri aynı sırayla kaldır."), R(InR) {}

	virtual void Init() override { Err = Chip = Press = 0; }
	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		const int K = int(E.A);
		switch (E.Id)
		{
		case IgLamp:
			C.ring(FIgnite::X[K], 290, RYRgba(Rgb(K), 1.0));
			C.snd(ERYTaskSfx::Click, 0.6, 0.8 + K * 0.16);
			break;
		case IgSwitch:
			Press = 1;
			C.bump(3);
			C.spark(FIgnite::X[K], 402, 4, "#FFE08A");
			C.snd(ERYTaskSfx::Ratchet, 0.6, 1.1);
			break;
		case IgRight:
			C.ring(FIgnite::X[K], 290, RYRgba(Rgb(K), 1.0));
			C.text(FIgnite::X[K] - 30, 350, L"tak", "#E9E2D2", 16, 0.4);
			C.snd(ERYTaskSfx::Click, 0.6, 0.8 + K * 0.16);
			break;
		case IgRound: // K = rounds done
			C.bump(6);
			C.spark(400, 190, 22, "#A8F0B0");
			C.text(400, 262, K >= 3 ? std::wstring(L"Ateşleme hazır") : C.fmt(L"Tur %d tamam", K), "#A8F0B0", 23, 0.9);
			if (K >= 3) { C.snd(ERYTaskSfx::Hiss, 0.7, 0.8); C.snd(ERYTaskSfx::Strain, 0.5, 1.3); }
			else { C.snd(ERYTaskSfx::Arc, 0.3, 1.5); }
			break;
		case IgShort:
			Err = 1;
			C.bump(12);
			C.spark(FIgnite::X[K], 400, 22, "#FF8B6A");
			C.spark(400, 190, 26, "#FFB06A");
			C.puff(400, 176, 9, 90, 11, RYRgba(110, 110, 118));
			C.bad(400, 262, L"Kısa devre! Baştan izle");
			C.snd(ERYTaskSfx::Arc, 1, 0.8);
			C.snd(ERYTaskSfx::Crack, 0.5, 1.2);
			break;
		case IgBack: C.snd(ERYTaskSfx::Ratchet, 0.4, 0.8); break;
		default: break;
		}
	}
	virtual void Update(double dt, bool bOn) override
	{
		Press = std::max(0.0, Press - dt * 5);
		Err = std::max(0.0, Err - dt * 0.9);
		Chip += (R.Round / 3.0 - Chip) * std::min(1.0, dt * 4);
		if (R.St == FIgnite::EState::Err && C.rnd() < dt * 14)
		{
			const double X = 400 + C.rr2(-30, 30), VX = C.rr2(-10, 10);
			C.jet(X, 168, VX, -60, 9, RYRgba(110, 110, 118));
		}
	}
	virtual void Draw(FRYCanvas& g) override
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Round;
		const double t = C.time;
		const bool bEr = Err > 0.4 && std::sin(t * 40) > 0;
		DrawBoard(g);
		DrawTraces(g, t);
		DrawChip(g, t, bEr);
		// console with lamps and switches
		C.poly(g, {{78, 268}, {722, 268}, {740, 500}, {60, 500}}, C.gr(0, 268, 0, 500, {"#6E7A82", "#4B565E", "#2C353C"}), "#12161A", 2.5);
		C.seg(g, 82, 270, 718, 270, "rgba(255,255,255,0.4)", 2.5);
		for (int I = 0; I < 5; ++I) { DrawSwitch(g, I); }
		DrawSigns(g);
	}
	virtual void Cursor(FRYCanvas& g) override { C.drawHand(g, C.HX, C.HY, std::max(Press, C.btn ? 1.0 : 0.0)); }

private:
	static const char* Hex(int K)
	{
		static const char* const V[5] = {"#E8503C", "#F2B52C", "#5CC46C", "#4FA8E8", "#C98BF0"};
		return V[K];
	}
	static const char* Rgb(int K)
	{
		static const char* const V[5] = {"232,80,60", "242,181,44", "92,196,108", "79,168,232", "201,139,240"};
		return V[K];
	}

	/** Circuit board with the navigation chip */
	void DrawBoard(FRYCanvas& g)
	{
		C.box(g, 96, 120, 608, 138, 10, C.gr(96, 120, 704, 258, {"#1F5A40", "#174A34", "#123A29"}), "#0A1E15", 2.5);
		for (int I = 0; I < 26; ++I)
		{
			const double X = 112 + (I * 61) % 570, Y = 130 + (I * 37) % 116;
			C.seg(g, X, Y, X + 22, Y, "rgba(150,220,170,0.16)", 2);
			C.disc(g, X, Y, 2.4, "rgba(200,170,90,0.6)");
		}
		for (const FPt& Q : {FPt(126, 140), FPt(676, 140), FPt(126, 238), FPt(676, 238)})
		{
			C.disc(g, Q.first, Q.second, 7, "#C9A24A", "#0A1E15", 1.5);
			C.disc(g, Q.first, Q.second, 3.4, "#0A1E15");
		}
		for (int I = 0; I < 4; ++I)
		{
			C.box(g, 176 + I * 22, 150, 13, 26, 4, C.gr(176 + I * 22, 0, 189 + I * 22, 0, {"#2F4B71", "#8FB2DC", "#22385A"}), "#0A1422", 1);
			C.box(g, 556 + I * 24, 200, 18, 10, 2, "#1A1A1E", "#C9A24A", 1.4);
		}
	}
	/** Traces from the chip to each lamp; they light with the lamps */
	void DrawTraces(FRYCanvas& g, double t)
	{
		for (int I = 0; I < 5; ++I)
		{
			const double X = FIgnite::X[I], Lit = std::max(R.Sw[I].Lamp, R.Boot), Sx = 400 + (I - 2) * 17, Y = 234 + std::abs(I - 2) * 6;
			const auto Trace = [&]()
			{
				g.beginPath();
				g.moveTo(Sx, 222);
				g.lineTo(Sx, Y);
				g.lineTo(X, Y);
				g.lineTo(X, 276);
				g.stroke();
			};
			g.strokeStyle = "#C9A24A";
			g.lineWidth = 3.5;
			Trace();
			if (Lit > 0.02)
			{
				g.save();
				g.globalCompositeOperation = ERYComp::Lighter;
				g.strokeStyle = RYRgba(Rgb(I), 0.9 * Lit);
				g.lineWidth = 6;
				Trace();
				g.strokeStyle = RYRgba(255, 255, 255, 0.8 * Lit);
				g.lineWidth = 2;
				g.setLineDash({9, 12});
				g.lineDashOffset = -t * 130;
				Trace();
				g.setLineDash({});
				g.restore();
			}
		}
	}
	/** The chip and its screen: radar sweep, fills in with each round */
	void DrawChip(FRYCanvas& g, double t, bool bEr)
	{
		for (int I = 0; I < 8; ++I)
		{
			const double X = 354 + I * 13;
			C.seg(g, X, 134, X, 146, "#E2E8EA", 4);
			C.seg(g, X, 220, X, 230, "#E2E8EA", 4);
		}
		C.box(g, 344, 144, 112, 78, 6, C.gr(344, 144, 456, 222, {"#39424F", "#14181F", "#20262F"}), bEr ? "#FF6A4A" : "#0A0C10", 2.5);
		C.disc(g, 355, 155, 3.5, "#59646B");
		C.box(g, 364, 156, 72, 54, 5, bEr ? "#4A120C" : "#081C22", "#2C6A7A", 1.5);
		g.save();
		C.rr(g, 365, 157, 70, 52, 4);
		g.clip();
		const char* Gc = bEr ? "255,90,60" : (R.Round >= 3 ? "120,240,150" : "90,215,240");
		for (int Rad = 8; Rad < 36; Rad += 9) { C.disc(g, 400, 183, Rad, NoPaint, RYRgba(Gc, 0.2 + 0.35 * Chip), 1.2); }
		const double A = t * 2.6;
		for (int K = 0; K < 14; ++K)
		{
			C.seg(g, 400, 183, 400 + std::cos(A - K * 0.06) * 40, 183 + std::sin(A - K * 0.06) * 40, RYRgba(Gc, 0.28 * (1 - K / 14.0)), 3);
		}
		for (int K = 0; K < 3; ++K) { if (R.Round > K) { C.disc(g, 382 + K * 18, 176 + (K % 2) * 14, 3.4, "#A8F0B0"); } }
		g.restore();
		C.glow(g, 400, 183, 120, RYRgba(Gc, 1.0), 0.12 + 0.25 * Chip + 0.3 * R.Boot);
	}
	void DrawSwitch(FRYCanvas& g, int I)
	{
		const FIgnite::FSwitch& S = R.Sw[I];
		const double X = FIgnite::X[I], Lit = S.Lamp;
		C.disc(g, X, 296, 24, "#1A2027", "#8A949A", 3);
		const FRYPaint Bulb = C.radial(X - 6, 289, 1, X, 296, 19, {{0, Lit > 0.5 ? FRYCol("#FFFFFF") : RYRgba(255, 255, 255, 0.5)}, {0.4, FRYCol(Hex(I))}, {1, RYRgba(0, 0, 0, 0.75)}});
		g.globalAlpha = 0.42 + 0.58 * Lit;
		C.disc(g, X, 296, 18, Bulb);
		g.globalAlpha = 1;
		C.glow(g, X, 296, 84, RYRgba(Rgb(I), 1.0), 0.9 * Lit);
		C.oval(g, X - 6, 288, 5, 3, "rgba(255,255,255,0.6)");
		C.box(g, X - 44, 332, 88, 158, 10, C.gr(0, 332, 0, 490, {"#262E35", "#171C21"}), "#0C0F12", 2);
		C.box(g, X - 43, 333, 86, 10, 5, Hex(I));
		if (C.L.CanPlay() && R.St == FIgnite::EState::Input && !S.bOn && FIgnite::At(C.MX, C.MY) == I) { C.box(g, X - 44, 332, 88, 158, 10, NoPaint, "#F2A623", 3); }
		C.label(g, L"1", X, 364, S.A > 0.5 ? "#A8F0B0" : "#59646B", 14, true);
		C.label(g, L"0", X, 480, S.A > 0.5 ? "#59646B" : "#E9E2D2", 14, true);
		// bat handle: foreshortens through the middle
		const double K = C.clamp(S.A, -0.12, 1.12) * 2 - 1, Cy = 414, Ty = Cy - K * 40;
		C.oval(g, X, Cy, 21, 18, C.gr(X - 20, Cy - 18, X + 20, Cy + 18, {"#D5DCDF", "#59646B"}), "#0C0F12", 2);
		C.oval(g, X, Cy, 12, 10, "#0C0F12");
		g.lineCap = ERYCap::Round;
		C.seg(g, X + 4, Cy + 6, X + 6, Ty + 10, "rgba(0,0,0,0.45)", 17);
		C.seg(g, X, Cy, X, Ty, "#59646B", 15);
		C.seg(g, X - 2, Cy, X - 2, Ty, "#D5DCDF", 7);
		g.lineCap = ERYCap::Butt;
		const double Br = 12 + (1 - std::fabs(K)) * 4;
		C.disc(g, X, Ty, Br, C.gr(X - 10, Ty - 10, X + 10, Ty + 12, {"#FFFFFF", Hex(I), "#2A2A30"}), "#0C0F12", 1.8);
	}
	void DrawSigns(FRYCanvas& g)
	{
		const wchar_t* Msg = L"";
		const char* Mc = "#A8F0B0";
		switch (R.St)
		{
		case FIgnite::EState::Show: Msg = L"İZLE"; Mc = "#F2C14A"; break;
		case FIgnite::EState::Input: Msg = L"SIRA SENDE"; break;
		case FIgnite::EState::Pause: Msg = L"GÜZEL"; break;
		case FIgnite::EState::Err: Msg = L"HATA"; Mc = "#FF8B7E"; break;
		case FIgnite::EState::Boot: Msg = L"HAZIR"; break;
		}
		C.box(g, 118, 186, 150, 42, 8, "#0B1013", "#3A4452", 2);
		C.label(g, Msg, 193, 213, Mc, 18, true);
		C.box(g, 540, 142, 140, 42, 8, "#0B1013", "#3A4452", 2);
		C.label(g, L"Tur", 574, 169, "#C9C2B2", 15, true);
		for (int I = 0; I < 3; ++I)
		{
			C.disc(g, 608 + I * 22, 163, 7, I < R.Round ? "#4FCB63" : (I == R.Round ? "#E0662A" : "#232A34"), "#59646B", 1.5);
		}
	}

	FIgnite& R;
	double Err = 0, Chip = 0, Press = 0;
};
} // namespace S4

// =====================================================================

std::unique_ptr<FTaskRules> MakeStage4Rules(int Task)
{
	switch (Task)
	{
	case 0: return std::make_unique<S4::FJack>();
	case 1: return std::make_unique<S4::FCables>();
	default: return std::make_unique<S4::FIgnite>();
	}
}

std::unique_ptr<FTaskView> MakeStage4View(int Task, FView& C, FTaskRules& R)
{
	switch (Task)
	{
	case 0: return std::make_unique<S4::FJackView>(C, static_cast<S4::FJack&>(R));
	case 1: return std::make_unique<S4::FCablesView>(C, static_cast<S4::FCables&>(R));
	default: return std::make_unique<S4::FIgniteView>(C, static_cast<S4::FIgnite&>(R));
	}
}
} // namespace RYRocket
