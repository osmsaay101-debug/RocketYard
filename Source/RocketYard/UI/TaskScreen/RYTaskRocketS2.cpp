// Rocket Yard - G-24: rocket assembly, stage 2 (see RYTaskRocket.h): scrub the rust off, drop the hull plates with the
// crane, weld the seam. Port of the approved concept's taskScrub / taskCrane / taskWeld. Plain C++.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>
#include <cmath>

namespace RYRocket
{
namespace S2
{
constexpr double Pi = 3.14159265358979323846;

/** The concept rolls its random effects once per 60 Hz frame; this gives the same rate at any frame rate */
struct FTicks
{
	double Acc = 0;
	int Run(double dt)
	{
		Acc += dt * 60;
		const int N = int(Acc);
		Acc -= N;
		return std::min(N, 4);
	}
};

/** The browser's defaults, which the concept counts on */
inline void Plain(FRYCanvas& g)
{
	g.lineCap = ERYCap::Butt;
	g.lineJoin = ERYJoin::Round;
}

// ================================================================================================================
// TASK 0: rust. Scrub back and forth. Mistake: a clogged brush smears rust back on.
// ================================================================================================================

class FScrubRules : public FTaskRules
{
public:
	static constexpr double SheetX = 92, SheetY = 144, SheetW = 500, SheetH = 316, Rad = 36, BucketX = 668, BucketY = 400;
	static constexpr int NX = 20, NY = 13;
	enum EEv
	{
		EvDab = EvTask, // the brush moved over the sheet: A, B = place on the sheet, C = way; < 0 = a clogged brush
		EvFull,         // the brush is full
		EvSmear,        // counted mistake: scrubbing with a full brush
		EvClean,        // the brush is washed
		EvShiny         // all rust is off
	};

	double Cell[NX * NY] = {};
	double X = 0, Y = 0, DX = 0, DY = 0, Got = 0; // the brush, its last step, the rust that step took
	double Dirt = 0;
	bool bHeld = false, bWashing = false;

	virtual void Init() override
	{
		for (double& V : Cell) { V = 0; }
		Dirt = 0; Told = 0; DX = DY = Got = 0; Way = 0;
		X = L->MX; Y = L->MY;
		bHeld = bWashing = bBotWash = false;
		BotN = 0;
	}
	double Pct() const
	{
		double Sum = 0;
		for (const double V : Cell) { Sum += std::min(1.0, V); }
		return Sum / (NX * NY);
	}
	virtual double Progress() const override { return Pct() / 0.93; }
	bool InBucket() const { return std::fabs(X - BucketX) < 52 && Y > BucketY - 46; }
	virtual void Down() override { bHeld = true; }
	virtual void Up() override { bHeld = false; }

	virtual void Step(double dt, bool bOn) override
	{
		const double PX = X, PY = Y, K = std::min(1.0, dt * 26);
		X += (L->MX - X) * K;
		Y += (L->MY - Y) * K;
		DX = X - PX; DY = Y - PY;
		const double D = std::hypot(DX, DY);
		Told = std::max(0.0, Told - dt);
		bWashing = false;
		if (!bOn) { return; }
		if (InBucket())
		{
			if (Dirt > 0.02)
			{
				Dirt = std::max(0.0, Dirt - dt * 1.9);
				bWashing = true;
				if (Dirt <= 0.02)
				{
					Dirt = 0;
					L->Ev(EvClean);
					L->Work(WorkHiss);
				}
			}
			return;
		}
		if (!bHeld || D < 0.4) { return; }
		const double LX = X - SheetX, LY = Y - SheetY;
		if (LX < -20 || LY < -20 || LX > SheetW + 20 || LY > SheetH + 20) { return; }
		const bool bClog = Dirt >= 1;
		Got = 0;
		for (int J = 0; J < NY; ++J)
		{
			for (int I = 0; I < NX; ++I)
			{
				const double CX = (I + 0.5) * SheetW / NX, CY = (J + 0.5) * SheetH / NY;
				if (std::hypot(CX - LX, CY - LY) > Rad + 6) { continue; }
				double& V = Cell[J * NX + I];
				const double Old = V;
				if (bClog) { V = std::max(0.0, Old - D * 0.004); }
				else
				{
					V = std::min(1.15, Old + D * 0.0125);
					if (Old < 1) { Got += D * 0.0125; }
				}
			}
		}
		if (bClog) // rust goes back on
		{
			L->Ev(EvDab, LX, LY, -D);
			if (Told <= 0)
			{
				Told = 2.4;
				L->Miss();
				L->Ev(EvSmear);
			}
		}
		else
		{
			L->Ev(EvDab, LX, LY, D);
			Dirt = std::min(1.0, Dirt + Got * 0.0088);
			Way += D;
			if (Way > 900) { Way = 0; L->Work(WorkSpark); }
			if (Dirt >= 1)
			{
				Told = 0.7; // short grace before smearing counts as a mistake
				L->Ev(EvFull);
			}
		}
		if (Pct() >= 0.93)
		{
			bHeld = false;
			L->Ev(EvShiny);
			L->Work(WorkClank);
			L->Solved();
		}
	}

	virtual void Bot() override
	{
		if (Dirt > 0.9) { bBotWash = true; }
		else if (Dirt <= 0) { bBotWash = false; }
		if (bBotWash && L->bDown) { L->BotUp(X, Y); return; }
		if (++BotN % 6 != 0) { return; }
		if (bBotWash) { L->BotAim(BucketX, BucketY); return; }
		// the nearest place that is still rusty, with short strokes over it
		int Best = -1;
		double BestD = 1.0e9;
		for (int I = 0; I < NX * NY; ++I)
		{
			if (Cell[I] >= 1) { continue; }
			const double D = std::hypot(SheetX + (I % NX + 0.5) * SheetW / NX - X, SheetY + (I / NX + 0.5) * SheetH / NY - Y);
			if (D < BestD) { BestD = D; Best = I; }
		}
		if (Best < 0) { return; }
		const double TX = SheetX + (Best % NX + 0.5) * SheetW / NX + ((BotN / 6) % 2 ? 30 : -30);
		const double TY = SheetY + (Best / NX + 0.5) * SheetH / NY;
		if (!L->bDown) { L->BotDown(TX, TY); } else { L->BotAim(TX, TY); }
	}

private:
	double Told = 0, Way = 0;
	bool bBotWash = false;
	int BotN = 0;
};

class FScrubView : public FTaskView
{
public:
	FScrubView(FView& InC, FScrubRules& InRl) : FTaskView(InC, L"Pas", L"Basılı tutup fırçala. Fırça dolunca kovaya batırıp yıka."), Rl(InRl) {}

	virtual void Init() override
	{
		if (Grit.empty())
		{
			for (int I = 0; I < 260; ++I)
			{
				FGrit P;
				P.X = C.rnd(); P.Y = C.rnd(); P.R = C.rnd(); P.D = C.rnd();
				Grit.push_back(P);
			}
			for (int I = 0; I < 900; ++I)
			{
				FGrit P;
				P.X = C.rnd(); P.Y = C.rnd(); P.D = C.rnd(); P.R = C.rnd();
				Specks.push_back(P);
			}
			for (int I = 0; I < 16; ++I)
			{
				FGrit P;
				P.X = C.rnd(); P.Y = C.rnd(); P.R = C.rnd(); P.D = C.rnd();
				Runs.push_back(P);
			}
		}
		Dabs.clear();
		Applied = 0;
		Mask = RustPic;
		Bend = Sweep = Water = Mud = Dust = Way = WashSnd = 0;
	}

	virtual void Update(double dt, bool bOn) override
	{
		Bend += (FView::clamp(Rl.DX / FRYTaskLogic::Dt * 0.02, -13, 13) * (Rl.bHeld ? 1 : 0.15) - Bend) * std::min(1.0, dt * 16);
		Water = std::max(0.0, Water - dt * 1.3);
		if (Sweep > 0) { Sweep += dt * 1.25; }
		const int N = Ticks.Run(dt);
		WashSnd = std::max(0.0, WashSnd - dt);
		if (!bOn || !Rl.bWashing) { return; }
		Mud = std::min(1.0, Mud + dt * 0.4);
		Water = 1;
		if (WashSnd <= 0) { WashSnd = 0.3; C.snd(ERYTaskSfx::Splash, 0.4, C.rr2(0.95, 1.25)); }
		for (int K = 0; K < N; ++K)
		{
			for (int I = 0; I < 2; ++I)
			{
				const double DropX = FScrubRules::BucketX + C.rr2(-34, 34), VX = C.rr2(-130, 130), VY = C.rr2(-300, -120);
				const char* Col = C.rnd() < 0.5 ? "#8FC3DA" : "#8A6248";
				C.drop(DropX, FScrubRules::BucketY - 22, VX, VY, Col, C.rr2(2, 4));
			}
			if (C.rnd() < 0.2) { C.bump(1.6); }
		}
	}

	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		const double X = Rl.X, Y = Rl.Y;
		switch (E.Id)
		{
		case FScrubRules::EvDab: Dab(E.A, E.B, E.C); break;
		case FScrubRules::EvFull:
			C.text(668, 290, L"yıka!", "#E9C98A", 20, 1);
			C.snd(ERYTaskSfx::Click, 0.6, 0.7);
			break;
		case FScrubRules::EvSmear:
			C.bump(5);
			C.bad(X, Y - 70, L"Fırça doldu! Kovaya batır");
			C.snd(ERYTaskSfx::Squeak, 0.7, 0.75);
			break;
		case FScrubRules::EvClean:
			C.text(FScrubRules::BucketX, FScrubRules::BucketY - 74, L"temiz", "#A8E4F0", 19, 0.8);
			C.ring(FScrubRules::BucketX, FScrubRules::BucketY - 20, RYRgba(180, 230, 250));
			C.snd(ERYTaskSfx::Splash, 0.6, 1.5);
			break;
		case FScrubRules::EvShiny:
			Sweep = 0.01;
			C.bump(5);
			C.text(340, 210, L"pırıl pırıl", "#A8F0B0", 24, 1);
			C.snd(ERYTaskSfx::Click, 0.8, 1.6);
			C.snd(ERYTaskSfx::Hiss, 0.3, 1.7);
			break;
		default: break;
		}
	}

	virtual void Draw(FRYCanvas& g) override
	{
		const double X = FScrubRules::SheetX, Y = FScrubRules::SheetY, W = FScrubRules::SheetW, H = FScrubRules::SheetH, T = C.time;
		Plain(g);
		C.box(g, X - 6, Y - 2, W + 24, H + 22, 8, "rgba(0,0,0,0.5)");
		C.box(g, X - 12, Y - 12, W + 24, H + 24, 8, C.gr(X, Y, X + W, Y + H, {"#7C878D", "#59646B"}), "#1B2024", 2);
		// clean titanium sheet below the rust
		g.save();
		g.beginPath(); g.rect(X, Y, W, H); g.clip();
		g.fillStyle = C.gr(X, Y, X + W * 0.9, Y + H, {"#DCE4E8", "#AEBBC2", "#EDF3F5", "#9FADB5", "#C6D0D6"});
		g.fillRect(X, Y, W, H);
		for (int I = 0; I < int(H); I += 4) { C.seg(g, X, Y + I, X + W, Y + I, I % 8 ? "rgba(255,255,255,0.13)" : "rgba(60,80,92,0.08)", 1); }
		g.fillStyle = "#E0662A"; g.fillRect(X, Y + 222, W, 22);
		g.fillStyle = "rgba(255,255,255,0.25)"; g.fillRect(X, Y + 222, W, 5);
		C.label(g, L"RY-07", X + W / 2, Y + 168, "#2F4B71", 116, true);
		for (const double SX : {X + 166, X + 333})
		{
			C.seg(g, SX, Y, SX, Y + H, "rgba(40,56,66,0.45)", 2.5);
			C.seg(g, SX + 2, Y, SX + 2, Y + H, "rgba(255,255,255,0.6)", 1.2);
			for (int I = 0; I < 7; ++I) { C.rivet(g, SX - 9, Y + 22 + I * 45, 3); }
		}
		const double Gl = std::fmod(T * 60, W + 400) - 200;
		g.fillStyle = C.gr(X + Gl, Y, X + Gl + 120, Y + 40, {"rgba(255,255,255,0)", "rgba(255,255,255,0.28)", "rgba(255,255,255,0)"});
		g.fillRect(X, Y, W, H);
		g.globalAlpha = Sweep > 0 ? FView::clamp(1 - Sweep * 3, 0, 1) : 1;
		g.drawImage(RustLayer(g), X, Y);
		g.globalAlpha = 1;
		if (Sweep > 0)
		{
			const double SX = X - 160 + Sweep * 800;
			g.fillStyle = C.gr(SX, Y, SX + 150, Y + 50, {"rgba(255,255,255,0)", "rgba(255,255,255,0.95)", "rgba(255,255,255,0)"});
			g.fillRect(X, Y, W, H);
		}
		g.restore();
		C.box(g, X, Y, W, H, 3, NoPaint, "rgba(0,0,0,0.5)", 2);
		for (int I = 0; I < 11; ++I) { C.rivet(g, X + I * 50, Y - 6, 3.2); C.rivet(g, X + I * 50, Y + H + 6, 3.2); }
		DrawBucket(g);
		// brush load gauge
		const double KX = FScrubRules::BucketX, Dirt = Rl.Dirt;
		const bool bNeed = Dirt >= 1;
		C.box(g, KX - 48, 150, 96, 92, 10, "#1A2027", "#3A4452", 1.5);
		C.label(g, L"FIRÇA", KX, 170, "#C9C2B2", 13, true);
		C.box(g, KX - 38, 180, 76, 16, 8, "#0E1216", "#39434F", 1.2);
		if (Dirt > 0.04)
		{
			C.box(g, KX - 36, 182, 72 * Dirt, 12, 6, bNeed && std::sin(T * 12) > 0 ? FRYCol("#E8402E") : C.mix(RYRgba(90, 180, 110), RYRgba(176, 84, 40), Dirt));
		}
		C.label(g, bNeed ? L"YIKA!" : (Dirt > 0.65 ? L"doluyor" : L"temiz"), KX, 222, bNeed ? "#FF8B7E" : "#E9E2D2", 15, true);
	}

	virtual void Cursor(FRYCanvas& g) override // wire brush: bristles bend against the stroke and clog with rust
	{
		const double X = Rl.X, Y = Rl.Y, Lift = Rl.bHeld ? 0 : 6, B = Bend, D = Rl.Dirt;
		const bool bIn = Rl.InBucket();
		Plain(g);
		if (bIn)
		{
			g.save();
			g.beginPath(); g.rect(40, 80, 720, FScrubRules::BucketY - 12 - 80); g.clip();
		}
		if (!bIn) { C.oval(g, X + 6, Y + 14 + Lift, 42, 18, "rgba(0,0,0,0.3)"); }
		for (int J = 0; J < 4; ++J)
		{
			for (int I = 0; I < 13; ++I)
			{
				const double TX = X - 33 + I * 5.5, TY = Y - 14 + J * 6 - Lift;
				g.strokeStyle = C.mix(RYRgba(205, 178, 92), RYRgba(104, 50, 24), D * (0.65 + 0.35 * std::sin(double(I * 3 + J))));
				g.lineWidth = 2.4;
				g.beginPath();
				g.moveTo(TX, TY - 4);
				g.quadraticCurveTo(TX, TY + 6, TX - B + std::sin(double(I * 5 + J)) * 1.5, TY + 15 - std::fabs(B) * 0.35);
				g.stroke();
			}
		}
		if (D > 0.3)
		{
			for (int I = 0; I < int(std::floor(D * 12)); ++I)
			{
				C.disc(g, X - 30 + (I * 23 % 60) - B * 0.6, Y + 2 + (I * 7 % 12) - Lift, 2 + (I % 3), I % 2 ? "#7A3A1C" : "#A85A30");
			}
		}
		C.box(g, X - 40, Y - 40 - Lift, 80, 26, 8, "#3A2415");
		C.box(g, X - 39, Y - 41 - Lift, 78, 23, 8, C.gr(0, Y - 41, 0, Y - 18, {"#C79A6E", "#8A5E3C"}));
		C.seg(g, X - 30, Y - 35 - Lift, X + 30, Y - 35 - Lift, "rgba(255,240,215,0.45)", 2);
		C.drawFist(g, X + 6, Y - 40 - Lift, 0.05);
		if (bIn) { g.restore(); }
	}

private:
	struct FGrit { double X, Y, R, D; };
	struct FDab { double X, Y, A; bool bBack; };

	/** One step of the brush over the sheet: the mark on the rust picture, and the dust it throws */
	void Dab(double LX, double LY, double D)
	{
		const double X = Rl.X, Y = Rl.Y, Len = std::fabs(D);
		Way += Len;
		if (Way > 85)
		{
			Way = 0;
			if (D < 0) { C.snd(ERYTaskSfx::Squeak, 0.2, C.rr2(0.7, 0.85)); }
			else { C.snd(ERYTaskSfx::Rustle, 0.4, C.rr2(1.25, 1.6)); }
		}
		if (D < 0)
		{
			Dabs.push_back({LX, LY, std::min(0.5, Len * 0.02), true});
			if (C.rnd() < 0.5) { C.puff(X, Y, 1, 60, 9, RYRgba(140, 80, 50)); }
			return;
		}
		Dabs.push_back({LX, LY, std::min(0.9, Len * 0.018), false});
		Dust += Rl.Got;
		while (Dust > 0.35)
		{
			Dust -= 0.35;
			const double Sg = Rl.DX < 0 ? -1 : 1;
			const double FX = X + Sg * 22, FY = Y + C.rr2(-22, 22), VX = Sg * C.rr2(30, 260) + Rl.DX * 4, VY = C.rr2(-170, 40);
			const int Pick = int(C.rnd() * 3);
			C.flake(FX, FY, VX, VY, Pick == 0 ? "#A85A30" : (Pick == 1 ? "#6E3418" : "#CB7C48"), C.rr2(1.8, 4.6));
			if (C.rnd() < 0.35) { C.puff(X + Sg * 16, Y, 1, 50, 8, RYRgba(190, 120, 80)); }
			if (C.rnd() < 0.18) { C.spark(X + Sg * 20, Y + 10, 1, "#FFE08A"); }
		}
	}

	/** The full rust, painted once per size; the live layer is a copy that gets erased */
	void PaintRust(FRYCanvas& g) const
	{
		const double W = FScrubRules::SheetW, H = FScrubRules::SheetH;
		Plain(g);
		g.fillStyle = C.gr(0, 0, W, H, {"#A85A30", "#8A4423", "#B0683A", "#7A3A1C"});
		g.fillRect(0, 0, W + 2, H + 2); // over the edge: the last pixel must be covered whole
		for (const FGrit& P : Grit)
		{
			const double R = 6 + P.R * 34;
			const char* Col = P.D < 0.35 ? "60,24,10" : (P.D < 0.7 ? "205,120,60" : "130,62,30");
			C.disc(g, P.X * W, P.Y * H, R, C.radial(P.X * W, P.Y * H, 1, P.X * W, P.Y * H, R,
				{{0, RYRgba(Col, 0.6)}, {0.7, RYRgba(Col, 0.25)}, {1, RYRgba(Col, 0)}}));
		}
		for (const FGrit& P : Specks)
		{
			g.fillStyle = P.D < 0.5 ? "rgba(48,20,8,0.5)" : "rgba(228,150,86,0.45)";
			g.fillRect(P.X * W, P.Y * H, 1 + P.D * 2.6, 1 + P.R * 2.2);
		}
		for (const FGrit& P : Runs)
		{
			const double X = P.X * W, Y = P.Y * H * 0.6, Len = 30 + P.R * 110;
			g.fillStyle = C.gr(0, Y, 0, Y + Len, {"rgba(66,28,12,0.55)", "rgba(66,28,12,0)"});
			g.fillRect(X, Y, 3 + P.D * 6, Len);
		}
	}

	/** The rust as it is now, at the bay's pixel size. New marks are put on a fresh copy, because pictures already handed
	 *  to the canvas may still be painting on a worker thread */
	std::shared_ptr<const FRYBitmap> RustLayer(FRYCanvas& g)
	{
		const int W = int(FScrubRules::SheetW), H = int(FScrubRules::SheetH);
		const double Zoom = g.GetScale() * SC;
		if (!RustPic || std::fabs(Zoom - MaskZoom) > 1.0e-6)
		{
			Pad.Begin(W, H, Zoom);
			PaintRust(Pad);
			std::shared_ptr<FRYBitmap> Full = std::make_shared<FRYBitmap>();
			Pad.Render(*Full);
			RustPic = Full;
			Mask = RustPic;
			MaskZoom = Zoom;
			Applied = 0; // another window size: all marks again
			Pool.clear();
		}
		if (Applied < Dabs.size())
		{
			Pad.Begin(W, H, Zoom);
			Pad.drawImage(Mask, 0, 0);
			for (; Applied < Dabs.size(); ++Applied)
			{
				const FDab& Q = Dabs[Applied];
				Pad.save();
				if (Q.bBack)
				{
					Pad.beginPath(); Pad.arc(Q.X, Q.Y, FScrubRules::Rad, 0, 6.283); Pad.clip();
					Pad.globalAlpha = Q.A;
					Pad.drawImage(RustPic, 0, 0);
				}
				else
				{
					Pad.globalCompositeOperation = ERYComp::DestinationOut;
					Pad.fillStyle = C.radial(Q.X, Q.Y, 4, Q.X, Q.Y, FScrubRules::Rad + 4,
						{{0, RYRgba(0, 0, 0, Q.A)}, {0.75, RYRgba(0, 0, 0, Q.A * 0.85)}, {1, RYRgba(0, 0, 0, 0)}});
					Pad.fillRect(Q.X - 44, Q.Y - 44, 88, 88);
				}
				Pad.restore();
			}
			std::shared_ptr<FRYBitmap> Out;
			for (const std::shared_ptr<FRYBitmap>& P : Pool)
			{
				if (P.use_count() == 1) { Out = P; break; }
			}
			if (!Out)
			{
				Out = std::make_shared<FRYBitmap>();
				Pool.push_back(Out);
			}
			Pad.Render(*Out);
			Mask = Out;
			Pad.Begin(W, H, Zoom); // lets go of the old picture
		}
		return Mask;
	}

	void DrawBucket(FRYCanvas& g)
	{
		const double X = FScrubRules::BucketX, Y = FScrubRules::BucketY, Wv = Water, T = C.time;
		const FRYCol Wc = C.mix(RYRgba(86, 150, 178), RYRgba(122, 92, 66), Mud * 0.8);
		C.oval(g, X, Y + 84, 62, 10, "rgba(0,0,0,0.45)");
		if (Rl.Dirt >= 1)
		{
			C.glow(g, X, Y + 10, 130, RYRgba(120, 210, 240), 0.45 + 0.25 * std::sin(T * 7));
			const double K = std::fabs(std::sin(T * 4)) * 10;
			C.poly(g, {{X - 14, Y - 92 - K}, {X + 14, Y - 92 - K}, {X, Y - 72 - K}}, "#8FE0F2", "#14303A", 1.5);
		}
		g.strokeStyle = "#8A949A"; g.lineWidth = 4;
		g.beginPath(); g.ellipse(X, Y - 18, 50, 46, 0, Pi, 0); g.stroke();
		C.oval(g, X, Y - 18, 52, 14, "#3A444B", "#C3CCD0", 3);
		C.oval(g, X, Y - 15 + std::sin(T * 2) * 0.8, 47, 10.5, Wc);
		for (int I = 0; I < 3; ++I)
		{
			const double R = std::fmod(T * (0.5 + Wv * 1.6) + I / 3.0, 1.0);
			C.oval(g, X, Y - 15, 8 + R * 38, 2 + R * 8, NoPaint, RYRgba(225, 245, 255, 0.5 * (1 - R) * (0.4 + Wv)), 1.6);
		}
		for (int I = 0; I < 7; ++I)
		{
			C.disc(g, X - 32 + I * 10 + std::sin(T * 2 + I) * 3, Y - 14 + std::cos(I * 2.2) * 4, 2.5 + (I % 3) * 1.4, "rgba(255,255,255,0.65)");
		}
		g.fillStyle = C.gr(X - 52, 0, X + 52, 0, {"#3D6E88", "#8FC3DA", "#4E8BA8", "#274A5C"});
		g.beginPath();
		g.moveTo(X - 52, Y - 18);
		g.ellipse(X, Y - 18, 52, 14, 0, Pi, 0, true);
		g.lineTo(X + 42, Y + 76);
		g.ellipse(X, Y + 76, 42, 10, 0, 0, Pi);
		g.closePath();
		g.fill();
		g.strokeStyle = "#16303C"; g.lineWidth = 2;
		g.stroke();
		for (const double HoopY : {Y + 14, Y + 52})
		{
			g.strokeStyle = "rgba(255,255,255,0.3)"; g.lineWidth = 3;
			g.beginPath(); g.ellipse(X, HoopY - 8, 48 - (HoopY - Y) * 0.09, 12, 0, 0.1, Pi - 0.1); g.stroke();
		}
	}

	FScrubRules& Rl;
	FTicks Ticks;
	std::vector<FGrit> Grit, Specks, Runs;
	std::vector<FDab> Dabs;
	size_t Applied = 0;
	double MaskZoom = 0;
	FRYCanvas Pad{8, 8, 1.0};
	std::shared_ptr<const FRYBitmap> RustPic, Mask;
	std::vector<std::shared_ptr<FRYBitmap>> Pool;
	double Bend = 0, Sweep = 0, Water = 0, Mud = 0, Dust = 0, Way = 0, WashSnd = 0;
};

// ================================================================================================================
// TASK 1: hull plates on a crane. Steer a swinging load and drop it. Mistake: it bounces off the edge.
// ================================================================================================================

class FCraneRules : public FTaskRules
{
public:
	static constexpr double HullY = 366, Len = 148, Tol = 17;
	enum EEv
	{
		EvDrop = EvTask, // the magnet lets go: A, B = the load
		EvFit,           // A = opening: the plate sits
		EvBounce         // A = opening, B = the plate's X, C = EWhy
	};
	enum EWhy { WhyFull, WhyShape, WhySwing, WhyEdge };
	enum class EState { Hang, Fall, Wait };

	struct FGap { double X = 0; int Shape = 0; bool bFull = false; double Off = 0, Rot = 0; };
	struct FPlate { double X = 0, Y = 0, VX = 0, VY = 0, Rot = 0, VR = 0; bool bBounced = false; int Shape = 0; };

	FGap Gap[3];
	int Ord[3] = {0, 1, 2};
	int Idx = 0;
	double TX = 400, TV = 0, Ang = 0.12, AV = 0, Rope = 0; // trolley, swing, rope 0..1
	EState St = EState::Hang;
	bool bPlate = false; // a plate is in the air
	FPlate Plate;

	virtual void Init() override
	{
		int Sh[3];
		Shuffle(Sh);
		for (int I = 0; I < 3; ++I)
		{
			Gap[I] = FGap();
			Gap[I].X = 190 + I * 210;
			Gap[I].Shape = Sh[I];
		}
		Shuffle(Ord);
		Idx = 0; TX = 400; TV = 0; Ang = 0.12; AV = 0; Rope = 0; Wait = 0;
		St = EState::Hang; bPlate = false;
		BotN = 0;
	}
	virtual double Progress() const override { return Idx / 3.0; }
	FPt LoadPos() const
	{
		const double R = Len * Rope;
		return FPt(TX + std::sin(Ang) * R, 128 + std::cos(Ang) * R);
	}
	/** The shape on the hook (or the one that just fell) */
	int Current() const { return Ord[std::min(Idx, 2)]; }

	virtual void Down() override
	{
		if (St != EState::Hang || Rope < 0.98) { return; }
		const FPt Q = LoadPos();
		Plate = FPlate();
		Plate.X = Q.first; Plate.Y = Q.second;
		Plate.VX = TV + std::cos(Ang) * AV * Len;
		Plate.Rot = -Ang; Plate.VR = -AV;
		Plate.Shape = Current();
		bPlate = true;
		St = EState::Fall;
		L->Ev(EvDrop, Q.first, Q.second);
	}

	virtual void Step(double dt, bool bOn) override
	{
		const double Want = FView::clamp(L->MX, 110, 690), AX = FView::clamp((Want - TX) * 26 - TV * 8.5, -1500, 1500);
		if (bOn) { TV += AX * dt; TX += TV * dt; }
		AV += (-(980 / Len) * std::sin(Ang) - (bOn ? AX / Len : 0) * std::cos(Ang) - 1.15 * AV) * dt;
		Ang = FView::clamp(Ang + AV * dt, -1.1, 1.1);
		if (St == EState::Hang) { Rope += (1 - Rope) * std::min(1.0, dt * 6); }
		else if (St == EState::Fall) { FallStep(dt); }
		else
		{
			Rope += (0.35 - Rope) * std::min(1.0, dt * 7);
			Wait -= dt;
			if (Wait <= 0) { St = EState::Hang; }
		}
	}

	virtual void Bot() override
	{
		if (L->bDown) { L->BotUp(L->MX, L->MY); return; }
		double GX = 400;
		for (const FGap& Q : Gap) { if (Q.Shape == Current()) { GX = Q.X; } }
		const double FallT = 0.346; // from the hook to the hull
		const double LandX = LoadPos().first + (TV + std::cos(Ang) * AV * Len) * FallT, LandR = Ang + AV * FallT;
		if (St == EState::Hang && Rope > 0.99 && std::fabs(LandX - GX) < 7 && std::fabs(LandR) < 0.13) { L->BotDown(GX, 330); return; }
		if (++BotN % 6 == 0) { L->BotAim(GX, 330); }
	}

private:
	void Shuffle(int* Out)
	{
		for (int I = 0; I < 3; ++I) { Out[I] = I; }
		for (int I = 2; I > 0; --I) { std::swap(Out[I], Out[int(L->Rand().Unit() * (I + 1))]); }
	}

	void FallStep(double dt)
	{
		FPlate& P = Plate;
		P.VY += 1500 * dt;
		P.X += P.VX * dt;
		P.Y += P.VY * dt;
		P.Rot += P.VR * dt;
		if (!P.bBounced && P.Y >= HullY)
		{
			int Near = 0;
			for (int I = 1; I < 3; ++I) { if (std::fabs(Gap[I].X - P.X) < std::fabs(Gap[Near].X - P.X)) { Near = I; } }
			FGap& Q = Gap[Near];
			const double Off = P.X - Q.X;
			if (Q.Shape == P.Shape && !Q.bFull && std::fabs(Off) < Tol && std::fabs(P.Rot) < 0.2)
			{
				Q.bFull = true; Q.Off = Off; Q.Rot = P.Rot;
				++Idx;
				bPlate = false;
				St = EState::Wait;
				Wait = 0.5;
				L->Stop(0.07);
				L->Ev(EvFit, Near);
				L->Work(WorkClank);
				if (Idx >= 3) { Wait = 99; L->Solved(); }
			}
			else
			{
				const double Side = Off >= 0 ? 1 : -1;
				P.bBounced = true; P.Y = HullY; P.VY = -330;
				P.VX = Side * L->Rand().Range(90, 170);
				P.VR = Side * 4.5;
				L->Stop(0.05);
				const EWhy Why = Q.bFull ? WhyFull : (Q.Shape != P.Shape && std::fabs(Off) < 40 ? WhyShape
					: (std::fabs(P.Rot) >= 0.2 && std::fabs(Off) < Tol ? WhySwing : WhyEdge));
				L->Miss();
				L->Ev(EvBounce, Near, P.X, Why);
			}
		}
		else if (P.bBounced && P.Y > 560)
		{
			bPlate = false;
			St = EState::Wait;
			Wait = 0.25;
		}
	}

	double Wait = 0;
	int BotN = 0;
};

class FCraneView : public FTaskView
{
public:
	FCraneView(FView& InC, FCraneRules& InRl) : FTaskView(InC, L"Levha", L"Vinci fareyle sür, sallanma durulsun; levha boşluğa gelince tıkla."), Rl(InRl) {}

	virtual void Init() override
	{
		for (int I = 0; I < 3; ++I) { Pop[I] = Dent[I] = 0; }
		RailSnd = 0;
	}

	virtual void Update(double dt, bool bOn) override
	{
		const int N = Ticks.Run(dt);
		RailSnd = std::max(0.0, RailSnd - dt);
		if (bOn && std::fabs(Rl.TV) > 260)
		{
			for (int I = 0; I < N; ++I)
			{
				if (C.rnd() < 0.25) { C.spark(Rl.TX + (C.rnd() < 0.5 ? -14 : 14), 132, 1, "#FFE08A"); }
			}
			if (RailSnd <= 0) { RailSnd = 0.3; C.snd(ERYTaskSfx::Ratchet, 0.22, C.rr2(0.75, 0.9)); }
		}
		for (int I = 0; I < 3; ++I)
		{
			Pop[I] = std::max(0.0, Pop[I] - dt * 2.4);
			Dent[I] = std::max(0.0, Dent[I] - dt * 0.5);
		}
	}

	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		const double Y = FCraneRules::HullY;
		if (E.Id == FCraneRules::EvDrop)
		{
			C.spark(E.A, E.B - 48, 10, "#BFE6FF");
			C.text(E.A + 30, E.B - 66, L"klik", "#BFE6FF", 16, 0.45);
			C.snd(ERYTaskSfx::Click, 0.9, 0.9);
		}
		else if (E.Id == FCraneRules::EvFit)
		{
			const int I = int(E.A);
			const double X = Rl.Gap[I].X;
			Pop[I] = 1;
			C.bump(11);
			C.ring(X, Y);
			for (const int Sd : {-1, 1})
			{
				C.spark(X + Sd * 54, Y, 14, "#FFE08A");
				C.puff(X + Sd * 54, Y, 5, 120, 8);
			}
			C.text(X, Y - 66, L"ÇAT!", "#A8F0B0", 26, 0.8);
			C.snd(ERYTaskSfx::Thud, 1, 0.8);
			C.snd(ERYTaskSfx::Click, 1, 0.6);
		}
		else if (E.Id == FCraneRules::EvBounce)
		{
			Dent[int(E.A)] = 1;
			C.bump(10);
			C.spark(E.B, Y, 20, "#FF9A6A");
			C.puff(E.B, Y, 6, 110, 8);
			const int Why = int(E.C);
			C.bad(E.B, Y - 78, Why == FCraneRules::WhyFull ? L"Orası dolu!" : (Why == FCraneRules::WhyShape ? L"Şekil uymuyor!"
				: (Why == FCraneRules::WhySwing ? L"Çok sallandı, sekti!" : L"Kenara çarptı!")));
			C.snd(ERYTaskSfx::Thud, 0.9, 1.15);
			C.snd(ERYTaskSfx::Squeak, 0.4, 0.7);
		}
	}

	virtual void Draw(FRYCanvas& g) override
	{
		const double T = C.time, Y = FCraneRules::HullY;
		const bool bAct = Rl.St == FCraneRules::EState::Hang;
		const int Cs = Rl.Current();
		Plain(g);
		// workshop wall: blueprint of the three cut-outs
		C.box(g, 86, 160, 150, 96, 4, "#27496B", "#5F86AC", 2);
		for (int I = 1; I < 6; ++I)
		{
			C.seg(g, 86 + I * 25, 160, 86 + I * 25, 256, "rgba(255,255,255,0.12)", 1);
			C.seg(g, 86, 160 + I * 16, 236, 160 + I * 16, "rgba(255,255,255,0.12)", 1);
		}
		for (int I = 0; I < 3; ++I)
		{
			const FCraneRules::FGap& Q = Rl.Gap[I];
			g.save();
			g.translate(112 + I * 49, 194);
			g.scale(0.4, 0.4);
			ShapePath(g, Q.Shape, 0);
			g.strokeStyle = Q.bFull ? "#7BE08C" : "#DCEBFA"; g.lineWidth = 4;
			g.stroke();
			g.restore();
			if (Q.bFull) { C.tickMark(g, 112 + I * 49, 236, 0.9, "#7BE08C", 3); Plain(g); }
			else { C.label(g, std::to_wstring(I + 1), 112 + I * 49, 240, "#DCEBFA", 12, true); }
		}
		// hull lying on cradles
		for (const double X : {140.0, 660.0})
		{
			C.poly(g, {{X - 34, 500}, {X + 34, 500}, {X + 26, 440}, {X - 26, 440}}, C.gr(0, 440, 0, 500, {"#8A5E3C", "#4E3420"}), "#2A1A10", 2);
		}
		g.fillStyle = "#0F1418";
		C.rr(g, 84, Y, 632, 106, 8);
		g.fill();
		for (const FCraneRules::FGap& Q : Rl.Gap)
		{
			for (int K = -2; K <= 2; ++K) { C.seg(g, Q.X + K * 22, Y, Q.X + K * 22, Y + 60, "#3A4650", 4); }
			C.seg(g, Q.X - 56, Y + 30, Q.X + 56, Y + 30, "#4C5A65", 5);
			C.glow(g, Q.X, Y + 40, 60, RYRgba(255, 150, 70), 0.18 + 0.05 * std::sin(T * 3 + Q.X));
		}
		g.save();
		g.beginPath();
		g.rect(40, Y - 4, 720, 120);
		for (const FCraneRules::FGap& Q : Rl.Gap) // holes: drawn the other way round than the rectangle
		{
			const std::vector<FPt>& P = Shape(Q.Shape);
			const auto At = [&](size_t I) { return FPt(Q.X + P[I].first + (P[I].first > 0 ? 2 : -2), Y + P[I].second + (P[I].second > 10 ? 2 : -5)); };
			g.moveTo(At(0).first, At(0).second);
			for (size_t I = P.size(); I-- > 0;) { g.lineTo(At(I).first, At(I).second); }
			g.closePath();
		}
		g.clip();
		C.box(g, 84, Y, 632, 106, 8, C.gr(0, Y, 0, Y + 106, {"#FBF6EA", "#E9E2D2", "#B9AF9B", "#6E6656"}), "#2A261E", 2);
		for (const double X : {295.0, 505.0})
		{
			C.seg(g, X, Y, X, Y + 106, "rgba(60,52,40,0.5)", 2.5);
			for (int I = 0; I < 5; ++I) { C.rivet(g, X - 10, Y + 14 + I * 20, 2.8); }
		}
		g.fillStyle = "#E0662A"; g.fillRect(85, Y + 76, 630, 10);
		C.label(g, L"RY-07", 400, Y + 72, "rgba(47,75,113,0.85)", 18, true);
		g.restore();
		for (int I = 0; I < 3; ++I)
		{
			const FCraneRules::FGap& Q = Rl.Gap[I];
			const bool bWant = bAct && Q.Shape == Cs && !Q.bFull;
			g.save();
			g.translate(Q.X, Y);
			ShapePath(g, Q.Shape, 2);
			g.strokeStyle = bWant ? RYRgba(255, 205, 110, 0.55 + 0.35 * std::sin(T * 5)) : RYRgba(30, 26, 20, 0.7);
			g.lineWidth = bWant ? 3 : 2;
			g.stroke();
			if (Q.bFull)
			{
				const double K = Pop[I];
				g.translate(Q.Off * K * K, -std::sin(K * 9) * K * 7);
				g.rotate(Q.Rot * K * K);
				DrawPlate(g, Q.Shape);
				if (K > 0)
				{
					g.save();
					g.globalCompositeOperation = ERYComp::Lighter;
					g.globalAlpha = K * 0.6;
					g.fillStyle = "#FFE7B0"; g.fillRect(-60, -10, 120, 11);
					g.restore();
				}
			}
			g.restore();
			if (Dent[I] > 0)
			{
				C.disc(g, Q.X - 54, Y + 4, 6, RYRgba(60, 40, 24, 0.6 * Dent[I]));
				C.disc(g, Q.X + 54, Y + 4, 6, RYRgba(60, 40, 24, 0.6 * Dent[I]));
			}
		}
		// drop guide under the load
		const FPt Lp = Rl.LoadPos();
		if (bAct && Rl.Rope > 0.95 && Rl.L->CanPlay())
		{
			double GX = 0;
			for (const FCraneRules::FGap& Q : Rl.Gap) { if (Q.Shape == Cs) { GX = Q.X; } }
			const bool bHit = std::fabs(Lp.first - GX) < FCraneRules::Tol - 5 && std::fabs(Rl.AV) < 0.35;
			g.setLineDash({6, 6});
			g.lineDashOffset = -T * 30;
			for (const int Sd : {-50, 50})
			{
				C.seg(g, Lp.first + Sd, Lp.second + 14, Lp.first + Sd, Y - 8, bHit ? "rgba(123,224,140,0.95)" : "rgba(255,255,255,0.28)", 2);
			}
			g.setLineDash({});
			g.lineDashOffset = 0;
			if (bHit) { C.glow(g, GX, Y, 80, RYRgba(123, 224, 140), 0.4); }
		}
		DrawCrane(g);
		if (Rl.bPlate)
		{
			g.save();
			g.translate(Rl.Plate.X, Rl.Plate.Y);
			g.rotate(Rl.Plate.Rot);
			DrawPlate(g, Rl.Plate.Shape);
			g.restore();
		}
	}

	virtual void Cursor(FRYCanvas& g) override // pendant control box in the hand
	{
		const double X = C.HX + (C.HX > 600 ? -84 : 84), Y = std::max(C.HY, 300.0);
		const bool bPress = Rl.St != FCraneRules::EState::Hang;
		Plain(g);
		g.strokeStyle = "#0E1114"; g.lineWidth = 6;
		g.beginPath();
		g.moveTo(X - 4, Y - 34);
		g.bezierCurveTo(X - 10, Y - 130, (X + Rl.TX) / 2, 240, Rl.TX + 20, 130);
		g.stroke();
		g.strokeStyle = "rgba(255,255,255,0.12)"; g.lineWidth = 1.6;
		g.stroke();
		C.box(g, X - 18, Y - 40, 36, 66, 8, C.gr(X - 18, 0, X + 18, 0, {"#B88A1C", "#F2C84E", "#A0761A"}), "#3A2A08", 2);
		C.disc(g, X, Y - 22, 9, bPress ? "#7E2016" : "#E8402E", "#2A0C08", 2);
		C.disc(g, X - 2, Y - 25, 3, "rgba(255,255,255,0.5)");
		C.disc(g, X, Y, 6, "#39424F", "#14181B", 1.5);
		C.drawFist(g, X + 8, Y + 24, 0.1);
	}

private:
	static const std::vector<FPt>& Shape(int I)
	{
		static const std::vector<FPt> Sh[3] = {
			{{-50, 0}, {50, 0}, {28, 50}, {-28, 50}},
			{{-50, 0}, {50, 0}, {47, 22}, {36, 39}, {19, 48}, {0, 51}, {-19, 48}, {-36, 39}, {-47, 22}},
			{{-50, 0}, {50, 0}, {50, 22}, {8, 22}, {8, 50}, {-50, 50}}};
		return Sh[I];
	}
	static void ShapePath(FRYCanvas& g, int I, double Off)
	{
		const std::vector<FPt>& P = Shape(I);
		g.beginPath();
		for (size_t K = 0; K < P.size(); ++K)
		{
			const double X = P[K].first + (P[K].first > 0 ? Off : (P[K].first < 0 ? -Off : 0)), Y = P[K].second + (P[K].second > 10 ? Off : 0);
			if (K) { g.lineTo(X, Y); } else { g.moveTo(X, Y); }
		}
		g.closePath();
	}
	/** Plate with a flange on top; origin = flange line */
	void DrawPlate(FRYCanvas& g, int I)
	{
		g.save();
		ShapePath(g, I, 0);
		g.fillStyle = C.gr(-50, 0, 50, 50, {"#F4FAFC", "#A9B8C0", "#DCE6EA", "#83929B"});
		g.fill();
		g.strokeStyle = "#1B2A33"; g.lineWidth = 2.2;
		g.stroke();
		g.clip();
		for (int X = -60; X < 60; X += 9) { C.seg(g, X, 0, X + 26, 54, "rgba(255,255,255,0.16)", 3); }
		g.fillStyle = "rgba(224,102,42,0.9)"; g.fillRect(-50, 10, 100, 6);
		g.restore();
		C.box(g, -60, -10, 120, 11, 3, C.gr(0, -10, 0, 1, {"#F2F6F7", "#8C979D"}), "#1B2A33", 1.8);
		for (const double X : {-52.0, -26.0, 0.0, 26.0, 52.0}) { C.disc(g, X, -4.5, 2.2, "#4A555C"); }
	}
	void DrawCrane(FRYCanvas& g)
	{
		const double R = FCraneRules::Len * Rl.Rope;
		const bool bHang = Rl.St == FCraneRules::EState::Hang;
		C.drawCraneRail(g, Rl.TX);
		Plain(g);
		g.save();
		g.translate(Rl.TX, 128);
		g.rotate(-Rl.Ang);
		for (const double D : {-6.0, 6.0}) { C.seg(g, D, 0, D, R - 62, "#0E1114", 3); }
		C.seg(g, -6.6, 0, -6.6, R - 62, "rgba(255,255,255,0.25)", 1);
		C.box(g, -16, R - 78, 32, 20, 4, "#E5B53A", "#4A3608", 1.8);
		C.hazard(g, -15, R - 72, 30, 8, 5);
		C.box(g, -27, R - 58, 54, 16, 5, C.gr(-27, 0, 27, 0, {"#7E2016", "#E8604C", "#7E2016"}), "#2A0C08", 1.8);
		C.disc(g, 0, R - 50, 3.5, bHang ? "#9BF0FF" : "#39424F");
		if (bHang) { C.glow(g, 0, R - 40, 44, RYRgba(120, 210, 255), 0.35 + 0.12 * std::sin(C.time * 20)); }
		if (bHang)
		{
			for (const int Sd : {-1, 1}) { C.seg(g, Sd * 20, R - 42, Sd * 46, R - 9, "#8A949A", 3); }
			g.translate(0, R);
			DrawPlate(g, Rl.Current());
		}
		g.restore();
	}

	FCraneRules& Rl;
	FTicks Ticks;
	double Pop[3] = {0, 0, 0}, Dent[3] = {0, 0, 0}, RailSnd = 0;
};

// ================================================================================================================
// TASK 2: weld the hull seam. Hold the arc and trace at a steady speed. Mistake: too slow burns a hole.
// ================================================================================================================

class FWeldRules : public FTaskRules
{
public:
	static constexpr int Num = 84;
	static constexpr double Rad = 17;
	enum EEv
	{
		EvArc = EvTask, // the arc strikes
		EvBurn,         // A = the point of the seam that melted through
		EvWelded        // the whole seam is closed
	};

	/** A point of the seam: filled 0..1, heat, seconds its hole stays open */
	struct FSeam { double X = 0, Y = 0, F = 0, H = 0, Hole = 0; };
	FSeam P[Num];
	double X = 0, Y = 0, Speed = 0, Near = 99; // the torch, its speed, its distance to the seam
	bool bHeld = false, bArc = false;

	virtual void Init() override
	{
		const double A = L->Rand().Range(0, 6.28), Sg = L->Rand().Unit() < 0.5 ? -1 : 1;
		for (int I = 0; I < Num; ++I)
		{
			const double U = double(I) / (Num - 1);
			P[I] = FSeam();
			P[I].X = 112 + U * 576;
			P[I].Y = 306 + Sg * (52 * std::sin(U * 8.4 + 0.3) + 11 * std::sin(U * 17 + A)) * std::pow(std::max(0.0, std::sin(Pi * U)), 0.6);
		}
		bHeld = bArc = false;
		Cut = 0; Speed = 0; Near = 99; WorkT = 0;
		X = L->MX; Y = L->MY;
		BotAt = 0; BotN = 0;
	}
	virtual double Progress() const override
	{
		double Sum = 0;
		for (const FSeam& Q : P) { Sum += std::min(1.0, Q.F); }
		return Sum / Num;
	}
	virtual void Down() override { if (Cut <= 0) { bHeld = true; } }
	virtual void Up() override { bHeld = false; }

	virtual void Step(double dt, bool bOn) override
	{
		const double PX = X, PY = Y, K = std::min(1.0, dt * 18);
		X += (L->MX - X) * K;
		Y += (L->MY - Y) * K;
		Speed = std::hypot(X - PX, Y - PY) / std::max(dt, 0.004);
		Cut = std::max(0.0, Cut - dt);
		const bool bWas = bArc;
		bArc = bOn && bHeld && Cut <= 0;
		double Best = 999;
		for (FSeam& Q : P)
		{
			const double D = std::hypot(Q.X - X, Q.Y - Y);
			if (D < Best) { Best = D; }
			Q.H = std::max(0.0, Q.H - dt * 0.42);
			Q.Hole = std::max(0.0, Q.Hole - dt);
			if (bArc && D < Rad && Q.Hole <= 0)
			{
				const double W = 1 - D / Rad * 0.6;
				Q.F = std::min(1.0, Q.F + dt * 5.2 * W);
				Q.H = std::min(1.3, Q.H + dt * 2.5 * W);
			}
		}
		Near = Best;
		if (!bArc) { WorkT = 0; return; }
		if (!bWas) { L->Ev(EvArc); }
		WorkT -= dt;
		if (WorkT <= 0) { WorkT = 0.8; L->Work(WorkWeld); }
		int Burnt = -1;
		for (int I = 0; I < Num && Burnt < 0; ++I) { if (P[I].H > 1.12 && P[I].Hole <= 0) { Burnt = I; } }
		if (Burnt >= 0)
		{
			for (int I = std::max(0, Burnt - 3); I <= std::min(Num - 1, Burnt + 3); ++I) { P[I].F = 0; P[I].H = 0.55; P[I].Hole = 0.9; }
			bHeld = false;
			Cut = 0.55;
			L->Stop(0.06);
			L->Miss();
			L->Ev(EvBurn, Burnt);
		}
		for (const FSeam& Q : P) { if (Q.F < 1) { return; } }
		bHeld = bArc = false; // the stage may end here: the rules get no further step
		L->Ev(EvWelded);
		L->Work(WorkSpark);
		L->Solved();
	}

	virtual void Bot() override
	{
		if (L->bDown && !bHeld) { L->BotUp(X, Y); return; }
		++BotN;
		if (!L->bDown)
		{
			int First = 0;
			while (First < Num - 1 && P[First].F >= 1) { ++First; }
			BotAt = First;
			if (Cut <= 0 && P[First].Hole <= 0 && std::hypot(P[First].X - X, P[First].Y - Y) < 5) { L->BotDown(P[First].X, P[First].Y); }
			else if (BotN % 6 == 0) { L->BotAim(P[First].X, P[First].Y); }
			return;
		}
		// along the seam, about 80 units a second, never ahead of the bead
		const int I0 = std::min(Num - 2, int(BotAt));
		const double SegLen = std::hypot(P[I0 + 1].X - P[I0].X, P[I0 + 1].Y - P[I0].Y);
		if (P[I0].F > 0.8) { BotAt = std::min(double(Num - 1), BotAt + 80 * FRYTaskLogic::Dt / SegLen); }
		if (BotAt >= Num - 1 && P[Num - 1].F >= 1) { L->BotUp(X, Y); return; } // a gap is left behind
		if (BotN % 6 == 0)
		{
			const double U = BotAt - I0;
			L->BotAim(P[I0].X + (P[I0 + 1].X - P[I0].X) * U, P[I0].Y + (P[I0 + 1].Y - P[I0].Y) * U);
		}
	}

private:
	double Cut = 0, WorkT = 0, BotAt = 0;
	int BotN = 0;
};

class FWeldView : public FTaskView
{
public:
	FWeldView(FView& InC, FWeldRules& InRl) : FTaskView(InC, L"Kaynak", L"Basılı tut, torcu dikiş boyunca sabit hızla gezdir. Durursan deler."), Rl(InRl) {}

	virtual void Init() override
	{
		Scorch.clear();
		Arc = Dark = Sp = Told = ArcSnd = 0;
	}

	virtual void Update(double dt, bool bOn) override
	{
		const double X = Rl.X, Y = Rl.Y;
		const bool bArc = Rl.bArc;
		const int N = Ticks.Run(dt);
		Sp += (Rl.Speed - Sp) * std::min(1.0, dt * 8);
		Arc += ((bArc ? 1 : 0) - Arc) * std::min(1.0, dt * 22);
		Dark += ((bArc ? 1 : 0) - Dark) * std::min(1.0, dt * 9);
		Told = std::max(0.0, Told - dt);
		ArcSnd = std::max(0.0, ArcSnd - dt);
		for (FScorch& Q : Scorch) { Q.H = std::max(0.0, Q.H - dt * 0.6); }
		if (!bArc) { return; }
		if (ArcSnd <= 0) { ArcSnd = 0.42; C.snd(ERYTaskSfx::Arc, 0.45, C.rr2(0.92, 1.1)); }
		C.bump(0.9);
		const bool bOnSeam = Rl.Near < FWeldRules::Rad;
		for (int I = 0; I < N; ++I)
		{
			C.spark(X, Y, bOnSeam ? 2 : 1, C.rnd() < 0.5 ? "#FFE9B8" : "#BFE6FF", -Pi / 2, 4, 0.9);
			if (C.rnd() < 0.35) { C.jet(X + C.rr2(-5, 5), Y - 4, C.rr2(-20, 20), -70, 9, RYRgba(150, 160, 172)); }
		}
		if (!bOnSeam)
		{
			if (Scorch.empty() || std::hypot(Scorch.back().X - X, Scorch.back().Y - Y) > 7)
			{
				Scorch.push_back({X, Y, 1});
				if (Scorch.size() > 60) { Scorch.erase(Scorch.begin()); }
			}
			if (Rl.Near > 34 && Told <= 0)
			{
				Told = 1.6;
				C.text(X, Y - 46, L"dikişten çıktın", "#E9C98A", 17, 0.9);
			}
		}
	}

	virtual void OnEvent(const FRYTaskEvent& E) override
	{
		if (E.Id == FWeldRules::EvArc) { C.snd(ERYTaskSfx::Click, 0.5, 1.5); }
		else if (E.Id == FWeldRules::EvBurn)
		{
			const FWeldRules::FSeam& Q = Rl.P[int(E.A)];
			C.bump(12);
			C.spark(Q.X, Q.Y, 34, "#FFB050");
			C.puff(Q.X, Q.Y, 8, 120, 11, RYRgba(120, 120, 128));
			for (int I = 0; I < 8; ++I)
			{
				const double VX = C.rr2(-160, 160), VY = C.rr2(-260, -40);
				C.drop(Q.X, Q.Y, VX, VY, "#FF9A3A", C.rr2(2, 4));
			}
			C.bad(Q.X, Q.Y - 60, L"Saç delindi! Durma, ilerle");
			C.snd(ERYTaskSfx::Crack, 0.8, 0.9);
			C.snd(ERYTaskSfx::Sizzle, 0.8, 0.8);
		}
		else if (E.Id == FWeldRules::EvWelded)
		{
			C.bump(6);
			for (int I = 0; I < FWeldRules::Num; I += 6) { C.spark(Rl.P[I].X, Rl.P[I].Y, 4, "#FFE08A"); }
			C.snd(ERYTaskSfx::Hiss, 0.5, 1.1);
			C.snd(ERYTaskSfx::Click, 0.8, 1.3);
		}
	}

	virtual void Draw(FRYCanvas& g) override
	{
		const FWeldRules::FSeam* P = Rl.P;
		constexpr int Num = FWeldRules::Num;
		const double T = C.time;
		Plain(g);
		C.box(g, 82, 138, 648, 350, 8, "rgba(0,0,0,0.5)");
		g.save();
		C.rr(g, 76, 132, 648, 350, 8);
		g.clip();
		// two titanium sheets meeting in the wavy seam
		g.fillStyle = C.gr(76, 132, 600, 400, {"#E4EAED", "#B4C0C6", "#D2DBDF", "#94A2AA"});
		g.fillRect(76, 132, 648, 350);
		g.beginPath();
		g.moveTo(76, P[0].Y);
		for (int I = 0; I < Num; ++I) { g.lineTo(P[I].X, P[I].Y); }
		g.lineTo(724, P[Num - 1].Y); g.lineTo(724, 482); g.lineTo(76, 482);
		g.closePath();
		g.fillStyle = C.gr(76, 300, 724, 482, {"#AAB7BE", "#DDE5E8", "#A3B0B8", "#7F8D95"});
		g.fill();
		C.scratches(g, 0.9);
		g.fillStyle = "rgba(224,102,42,0.85)"; g.fillRect(76, 432, 648, 13);
		C.label(g, L"KUŞAK 2", 640, 170, "rgba(47,75,113,0.55)", 22, true);
		C.label(g, L"KUŞAK 1", 150, 422, "rgba(47,75,113,0.55)", 19, true);
		for (int I = 0; I < 12; ++I) { C.rivet(g, 100 + I * 54.5, 146, 4); C.rivet(g, 100 + I * 54.5, 464, 4); }
		for (const FScorch& Q : Scorch)
		{
			C.disc(g, Q.X, Q.Y, 7, "rgba(70,44,30,0.28)");
			if (Q.H > 0.02) { C.glow(g, Q.X, Q.Y, 13, RYRgba(255, 120, 40), Q.H * 0.7); }
		}
		g.lineCap = ERYCap::Round;
		g.strokeStyle = "rgba(255,255,255,0.6)"; g.lineWidth = 13; SeamPath(g, 2); g.stroke();
		g.strokeStyle = "rgba(40,52,60,0.9)"; g.lineWidth = 10; SeamPath(g, 0); g.stroke();
		g.strokeStyle = "#080B0D"; g.lineWidth = 5; SeamPath(g, -1); g.stroke();
		g.lineCap = ERYCap::Butt;
		// heat tint, then the bead as overlapping scales
		for (int I = 0; I < Num; ++I) { if (P[I].H > 0.12 && P[I].F > 0.1) { C.glow(g, P[I].X, P[I].Y, 24, RYRgba(255, 110, 30), P[I].H * 0.28); } }
		for (int I = 0; I < Num; ++I)
		{
			const FWeldRules::FSeam& Q = P[I];
			if (Q.F < 0.06) { continue; }
			const FWeldRules::FSeam& Nx = P[std::min(I + 1, Num - 1)];
			const FWeldRules::FSeam& Pv = P[std::max(0, I - 1)];
			const double H = FView::clamp(Q.H, 0, 1), S = Q.F;
			g.save();
			g.translate(Q.X, Q.Y);
			g.rotate(std::atan2(Nx.Y - Pv.Y, Nx.X - Pv.X));
			C.oval(g, 0, 1.5, 6.5 * S, 10.5 * S, "rgba(20,24,28,0.5)");
			C.oval(g, 0, 0, 6 * S, 9.5 * S, H > 0.05 ? C.hot(H) : FRYCol(I % 2 ? "#8E99A0" : "#A7B2B8"));
			g.strokeStyle = H > 0.5 ? "rgba(255,250,210,0.8)" : "rgba(236,244,248,0.7)"; g.lineWidth = 1.5;
			g.beginPath(); g.ellipse(1, -1, 4.4 * S, 7.6 * S, 0, -1.3, 0.9); g.stroke();
			g.strokeStyle = RYRgba(70, 60, 110, 0.25 * (1 - H));
			g.beginPath(); g.ellipse(-1, 0, 5 * S, 8.5 * S, 0, 1.8, 4.4); g.stroke();
			g.restore();
		}
		for (int I = 0; I < Num; ++I)
		{
			if (P[I].Hole > 0) { C.disc(g, P[I].X, P[I].Y, 10 * std::min(1.0, P[I].Hole * 2), "#060809", RYRgba(255, 130, 40, std::min(1.0, P[I].Hole)), 2.5); }
		}
		if (!Rl.bHeld && Rl.L->CanPlay()) // where to go on
		{
			int First = 0;
			while (First < Num && P[First].F >= 1) { ++First; }
			if (First < Num)
			{
				const double R = std::fmod(T * 1.3, 1.0);
				C.disc(g, P[First].X, P[First].Y, 10 + R * 18, NoPaint, RYRgba(255, 190, 90, 1 - R), 3);
			}
		}
		// welder's visor: the room darkens, the arc lights the sheet
		if (Dark > 0.01)
		{
			const double F = 0.9 + 0.1 * std::sin(T * 70);
			g.fillStyle = C.radial(Rl.X, Rl.Y, 20, Rl.X, Rl.Y, 330,
				{{0, RYRgba(6, 14, 16, 0)}, {0.35, RYRgba(6, 14, 16, 0.45 * Dark)}, {1, RYRgba(4, 10, 12, 0.82 * Dark)}});
			g.fillRect(60, 104, 680, 408);
			C.glow(g, Rl.X, Rl.Y, 190 * F, RYRgba(130, 190, 255), 0.5 * Arc);
		}
		g.restore();
		C.box(g, 76, 132, 648, 350, 8, NoPaint, "#1B2024", 2.5);
	}

	virtual void Cursor(FRYCanvas& g) override
	{
		const double X = Rl.X, Y = Rl.Y, A = Arc;
		Plain(g);
		g.save();
		g.translate(X, Y);
		if (A < 0.5) { C.oval(g, 12, 18, 16, 6, "rgba(0,0,0,0.3)"); }
		// torch: copper tip, gas cup, neck, hose
		g.save();
		g.rotate(0.72); g.translate(0, -2 - (1 - A) * 8); g.rotate(-Pi / 2);
		C.box(g, 5, -2, 14, 4, 1.5, "#E8A56A", "#5C3A1E", 1);
		C.box(g, 16, -8, 26, 16, 4, C.gr(0, -8, 0, 8, {"#F0C49A", "#B56F3C", "#6E3F1E"}), "#2E1A0C", 1.5);
		C.box(g, 40, -6.5, 34, 13, 4, C.gr(0, -6, 0, 6, {"#59646B", "#23292E"}), "#0E1114", 1.5);
		C.box(g, 70, -10, 62, 20, 8, C.gr(0, -10, 0, 10, {"#E8604C", "#A83226"}), "#2A0C08", 1.8);
		C.box(g, 84, -4, 34, 4, 2, "rgba(255,255,255,0.3)");
		g.restore();
		g.restore();
		const double EX = std::sin(0.72) * 128, EY = -std::cos(0.72) * 128;
		C.drawFist(g, X + EX * 0.8, Y + EY * 0.8 + 4, -0.85);
		if (A <= 0.05) { return; }
		const double F = 0.75 + 0.25 * std::sin(C.time * 90), Jit = C.rr2(-2, 2);
		C.glow(g, X, Y, 78 * F, RYRgba(170, 215, 255), 0.95 * A);
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.lineCap = ERYCap::Round;
		C.seg(g, X + 6, Y - 7, X + Jit, Y + 1, "#DDF0FF", 4 * A);
		for (int I = 0; I < 6; ++I)
		{
			const double Q = I * 1.047 + C.time * 9, RX = C.rr2(12, 30), RY = C.rr2(12, 30);
			C.seg(g, X, Y, X + std::cos(Q) * RX, Y + std::sin(Q) * RY, "rgba(190,225,255,0.7)", 1.6);
		}
		C.disc(g, X, Y, 6 * F, "#FFFFFF");
		g.restore();
		const bool bLow = Sp < 45, bHigh = Sp > 130;
		C.box(g, X - 34, Y + 26, 68, 20, 10, "rgba(12,16,20,0.85)");
		C.label(g, bLow ? L"çok yavaş" : (bHigh ? L"çok hızlı" : L"iyi hız"), X, Y + 40, bLow ? "#E8402E" : (bHigh ? "#F2A623" : "#4FCB63"), 13, true);
	}

private:
	struct FScorch { double X, Y, H; };

	void SeamPath(FRYCanvas& g, double Off) const
	{
		g.beginPath();
		for (int I = 0; I < FWeldRules::Num; ++I)
		{
			if (I) { g.lineTo(Rl.P[I].X, Rl.P[I].Y + Off); } else { g.moveTo(Rl.P[I].X, Rl.P[I].Y + Off); }
		}
	}

	FWeldRules& Rl;
	FTicks Ticks;
	std::vector<FScorch> Scorch;
	double Arc = 0, Dark = 0, Sp = 0, Told = 0, ArcSnd = 0;
};
} // namespace S2

std::unique_ptr<FTaskRules> MakeStage2Rules(int Task)
{
	if (Task == 0) { return std::make_unique<S2::FScrubRules>(); }
	if (Task == 1) { return std::make_unique<S2::FCraneRules>(); }
	return std::make_unique<S2::FWeldRules>();
}

std::unique_ptr<FTaskView> MakeStage2View(int Task, FView& C, FTaskRules& R)
{
	if (Task == 0) { return std::make_unique<S2::FScrubView>(C, static_cast<S2::FScrubRules&>(R)); }
	if (Task == 1) { return std::make_unique<S2::FCraneView>(C, static_cast<S2::FCraneRules&>(R)); }
	return std::make_unique<S2::FWeldView>(C, static_cast<S2::FWeldRules&>(R));
}
} // namespace RYRocket
