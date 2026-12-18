// Rocket Yard - G-24: rocket assembly, stage 1 "İskelet & Rampa": bolts, hot rivets, levelling the ramp.
// Ported from the concept's taskBolts, taskRivets, taskBalance; the rules keep the concept's numbers.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>
#include <cmath>

namespace RYRocket
{
namespace S1
{
	constexpr double Pi = 3.14159265358979;

	inline double Clamp(double V, double A, double B) { return FView::clamp(V, A, B); }
	inline double Sign(double V) { return V > 0 ? 1.0 : V < 0 ? -1.0 : 0.0; }
	/** An angle difference into -pi..pi */
	inline double Wrap(double D)
	{
		while (D > Pi) { D -= 6.28318; }
		while (D < -Pi) { D += 6.28318; }
		return D;
	}

	// =====================================================================
	// TASK 1: bolts. Verb: grab and turn in circles. Mistake: too fast strips the thread.
	// =====================================================================
	class FBoltRules : public FTaskRules
	{
	public:
		enum EEv
		{
			EvGrab = EvTask, // A = bolt
			EvTick,          // A = bolt: one more eighth of a turn
			EvStrip,         // A = bolt, B = the head's y
			EvFixed,         // A = bolt, B = the head's y: the thread is good again
			EvTight          // A = bolt
		};
		static constexpr double Req = Pi * 5, MaxW = 11;
		struct FBolt { double x = 0, y = 0, rot = 0, prog = 0, back = 0, over = 0; bool strip = false, done = false; };
		FBolt Bolts[4];
		int Held = -1;
		double Pa = 0, Om = 0;
		double Turn = 0; // what the last step turned (the view's shavings)

		static double Height(const FBolt& b) { return b.done ? 3 : 3 + 45 * (1 - Clamp(b.prog / Req, 0, 1)); }

		virtual void Init() override
		{
			const double At[4][2] = {{206, 236}, {594, 236}, {206, 432}, {594, 432}};
			for (int i = 0; i < 4; ++i)
			{
				Bolts[i] = FBolt();
				Bolts[i].x = At[i][0];
				Bolts[i].y = At[i][1];
				Bolts[i].rot = L->Rand().Unit();
			}
			Held = -1; Pa = 0; Om = 0; Turn = 0; BotA = 0;
		}
		virtual double Progress() const override
		{
			double s = 0;
			for (const FBolt& b : Bolts) { s += b.done ? 1 : Clamp(b.prog / Req, 0, 1); }
			return s / 4;
		}
		virtual void Down() override
		{
			double best = 84;
			int bi = -1;
			for (int i = 0; i < 4; ++i)
			{
				const FBolt& b = Bolts[i];
				if (b.done) { continue; }
				const double d = std::hypot(b.x - L->MX, b.y - Height(b) - L->MY);
				if (d < best) { best = d; bi = i; }
			}
			Held = bi;
			Om = 0;
			if (bi >= 0)
			{
				const FBolt& b = Bolts[bi];
				Pa = std::atan2(L->MY - (b.y - Height(b)), L->MX - b.x);
				L->Ev(EvGrab, bi);
			}
		}
		virtual void Up() override { Held = -1; }
		virtual void Step(double dt, bool bOn) override
		{
			Turn = 0;
			if (bOn && Held >= 0)
			{
				const int bi = Held;
				FBolt& b = Bolts[bi];
				const double cy = b.y - Height(b), dist = std::hypot(L->MX - b.x, L->MY - cy), a = std::atan2(L->MY - cy, L->MX - b.x);
				double d = Wrap(a - Pa);
				Pa = a;
				if (dist < 14) { d = 0; }
				Turn = d;
				Om += (d / std::max(dt, 0.004) - Om) * std::min(1.0, dt * 11);
				const double q0 = std::floor(b.rot / (Pi / 4));
				b.rot += d;
				const double q1 = std::floor(b.rot / (Pi / 4));
				if (b.strip)
				{
					if (d < 0)
					{
						b.back -= d;
						b.prog = std::max(0.0, b.prog + d);
						if (b.back > 4.4 || b.prog <= 0) { b.strip = false; b.over = 0; L->Ev(EvFixed, bi, cy); }
					}
				}
				else
				{
					b.prog = std::max(0.0, b.prog + d);
					if (q0 != q1 && d > 0) { L->Ev(EvTick, bi); }
					if (Om > MaxW) { b.over += dt; } else { b.over = std::max(0.0, b.over - dt * 2); }
					if (b.over > 0.13)
					{
						b.strip = true;
						b.back = 0;
						L->Stop(0.06);
						L->Miss();
						L->Ev(EvStrip, bi, cy);
					}
					else if (b.prog >= Req)
					{
						b.prog = Req;
						b.done = true;
						Held = -1;
						L->Stop(0.06);
						L->Work(WorkClank);
						L->Ev(EvTight, bi);
					}
				}
			}
			else
			{
				Om *= 0.9;
			}
			bool bAll = true;
			for (const FBolt& b : Bolts) { bAll = bAll && b.done; }
			if (bOn && bAll) { L->Solved(); }
		}
		virtual void Bot() override
		{
			int bi = Held;
			for (int i = 0; i < 4 && bi < 0; ++i) { if (!Bolts[i].done) { bi = i; } }
			if (bi < 0 || (Held < 0 && L->bDown)) { if (L->bDown) { L->BotUp(L->MX, L->MY); } return; }
			const FBolt& b = Bolts[bi];
			const double cy = b.y - Height(b);
			if (Held < 0) { BotA = 0; L->BotDown(b.x + 50, cy); return; }
			BotA += (b.strip ? -6.0 : 6.0) / 60;
			L->BotAim(b.x + std::cos(BotA) * 50, cy + std::sin(BotA) * 50);
		}

	private:
		double BotA = 0;
	};

	class FBoltView : public FTaskView
	{
	public:
		FBoltView(FView& InC, FBoltRules& InR) : FTaskView(InC, L"Civata", L"Civatayı tut, fareyle saat yönünde çevir. Acele etme."), R(InR) {}

		virtual void Init() override
		{
			for (FLook& k : Looks) { k = FLook(); }
			Wa = 0.9; Wx = C.MX; Wy = C.MY;
		}
		virtual void Update(double dt, bool bOn) override
		{
			for (int i = 0; i < 4; ++i)
			{
				FLook& k = Looks[i];
				k.pop = std::max(0.0, k.pop - dt * 2);
				k.tick = std::max(0.0, k.tick - dt * 6);
				k.heat += ((R.Bolts[i].strip ? 1 : 0) - k.heat) * std::min(1.0, dt * 8);
			}
			if (bOn && R.Held >= 0)
			{
				const FBoltRules::FBolt& b = R.Bolts[R.Held];
				// a stripped thread keeps tearing shavings (the concept: half of its frames)
				if (b.strip && R.Turn > 0.02 && C.rnd() < 30 * dt) { C.curl(b.x, b.y - R.Height(b)); C.snd(ERYTaskSfx::Squeak, 0.25, C.rr2(1.3, 1.7)); }
				Pin(b);
			}
			else
			{
				Wx += (C.MX - Wx) * std::min(1.0, dt * 16);
				Wy += (C.MY - Wy) * std::min(1.0, dt * 16);
				Wa += Wrap(0.9 + Clamp(C.HVX * 0.0004, -0.3, 0.3) - Wa) * std::min(1.0, dt * 8);
			}
		}
		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			const int i = int(E.A);
			if (i < 0 || i > 3) { return; }
			const FBoltRules::FBolt& b = R.Bolts[i];
			switch (E.Id)
			{
			case FBoltRules::EvGrab:
				C.spark(b.x, b.y - R.Height(b), 3, "#FFE7A0");
				C.snd(ERYTaskSfx::Click, 0.6, 0.8);
				break;
			case FBoltRules::EvTick:
				Looks[i].tick = 1;
				C.bump(1.2);
				if (C.rnd() < 0.35) { C.curl(b.x, b.y); }
				C.snd(ERYTaskSfx::Ratchet, 0.55, 0.85 + 0.35 * Clamp(b.prog / R.Req, 0, 1));
				break;
			case FBoltRules::EvFixed:
				C.text(b.x, E.B - 56, L"diş düzeldi", "#A8F0B0", 17, 0.9);
				C.ring(b.x, E.B);
				C.snd(ERYTaskSfx::Click, 0.8, 1.2);
				break;
			case FBoltRules::EvStrip:
				C.bump(9);
				C.spark(b.x, E.B, 20, "#FFB06A");
				for (int k = 0; k < 8; ++k) { C.curl(b.x, E.B); }
				C.bad(b.x, E.B - 58, L"Diş sıyırdı! Geri çevir");
				C.snd(ERYTaskSfx::Crack, 0.9, 1.2);
				C.snd(ERYTaskSfx::Squeak, 0.6, 0.8);
				Pin(b);
				break;
			case FBoltRules::EvTight:
				Looks[i].pop = 1;
				C.bump(7);
				C.ring(b.x, b.y);
				C.spark(b.x, b.y, 16, "#FFE08A");
				C.puff(b.x, b.y + 6, 10, 90, 7);
				C.text(b.x, b.y - 52, L"sıkı!", "#A8F0B0", 21, 0.7);
				C.snd(ERYTaskSfx::Thud, 0.8, 1.1);
				C.snd(ERYTaskSfx::Click, 0.9, 0.7);
				Pin(b);
				break;
			default:
				break;
			}
		}
		virtual void Draw(FRYCanvas& g) override
		{
			C.box(g, 138, 172, 536, 318, 14, "rgba(0,0,0,0.5)");
			C.box(g, 130, 164, 540, 318, 14, C.gr(130, 166, 670, 480, {"#AAB3B7", "#8B959A", "#69747A"}));
			C.box(g, 131.5, 165.5, 537, 315, 13, NoPaint, "rgba(255,255,255,0.45)", 1.6);
			C.scratches(g, 1);
			C.box(g, 290, 220, 220, 206, 12, "rgba(0,0,0,0.14)", "rgba(0,0,0,0.3)", 1.5);
			C.box(g, 291.5, 222, 220, 206, 12, NoPaint, "rgba(255,255,255,0.28)", 1.5);
			C.hazard(g, 312, 242, 176, 16, 11);
			C.label(g, L"TABAN FLANŞI", 400, 298, "rgba(25,30,34,0.75)", 23, true);
			C.label(g, L"4 civata · 2,5 tur", 400, 321, "rgba(25,30,34,0.75)", 15);
			int n = 0;
			for (const FBoltRules::FBolt& b : R.Bolts) { n += b.done ? 1 : 0; }
			for (int i = 0; i < 4; ++i) { C.led(g, 352 + i * 32, 370, 8, i < n ? 1 : 0, i < n ? 1 : 0.25); }
			for (int i = 0; i < 4; ++i) { DrawBolt(g, R.Bolts[i], Looks[i]); }
		}
		virtual void Cursor(FRYCanvas& g) override
		{
			const double x = Wx, y = Wy, a = Wa;
			const bool on = R.Held >= 0;
			const double lift = on ? 0 : 5 + std::sin(C.time * 3) * 1.5;
			// shadow
			g.save(); g.translate(x + 6, y + 10 + lift); g.rotate(a);
			C.box(g, 24, -10, 170, 20, 9, "rgba(0,0,0,0.28)");
			g.fillStyle = "rgba(0,0,0,0.28)";
			g.beginPath(); g.arc(0, 0, 39, 0, 6.283); g.arc(0, 0, 25, 6.283, 0, true); g.fill();
			g.restore();
			g.save(); g.translate(x, y - lift); g.rotate(a);
			const FRYPaint mg = C.gr(0, -13, 0, 13, {"#E8EEF0", "#B3BDC2", "#5F696E"});
			g.fillStyle = mg;
			g.beginPath(); g.moveTo(30, -15); g.quadraticCurveTo(48, -9, 62, -9); g.lineTo(188, -11); g.lineTo(188, 11); g.lineTo(62, 9); g.quadraticCurveTo(48, 9, 30, 15); g.closePath(); g.fill();
			g.strokeStyle = "#333B40"; g.lineWidth = 1.4; g.stroke();
			C.box(g, 66, -4, 58, 8, 4, "rgba(30,36,40,0.35)");
			C.label(g, L"RY 24", 95, 2.6, "rgba(255,255,255,0.6)", 7, true);
			g.fillStyle = mg; g.strokeStyle = "#333B40"; g.lineWidth = 1.4;
			g.beginPath(); g.moveTo(184, -11); g.quadraticCurveTo(200, -26, 220, -20); g.lineTo(214, -8); g.lineTo(202, -7); g.lineTo(202, 7); g.lineTo(214, 8); g.lineTo(220, 20); g.quadraticCurveTo(200, 26, 184, 11); g.closePath(); g.fill(); g.stroke();
			// ring end with a hex hole (drawn the other way round, so it stays open)
			g.fillStyle = C.gr(-38, -38, 38, 38, {"#F2F6F7", "#A9B3B8", "#59636A"});
			g.beginPath(); g.arc(0, 0, 38, 0, 6.283);
			for (int i = 0; i < 6; ++i)
			{
				const double q = -i * Pi / 3;
				if (i) { g.lineTo(std::cos(q) * 27, std::sin(q) * 27); } else { g.moveTo(27, 0); }
			}
			g.closePath(); g.fill(); g.stroke();
			g.strokeStyle = "rgba(255,255,255,0.6)"; g.lineWidth = 2;
			g.beginPath(); g.arc(0, 0, 34, 2.6, 4.6); g.stroke();
			g.restore();
			if (on) // speed warning arc
			{
				const double k = Clamp(R.Om / R.MaxW, 0, 1.15);
				g.lineCap = ERYCap::Round; g.lineWidth = 6; g.strokeStyle = "rgba(10,14,18,0.55)";
				g.beginPath(); g.arc(x, y, 66, -2.5, -0.64); g.stroke();
				if (k > 0.03)
				{
					g.strokeStyle = k > 0.85 ? "#E8402E" : (k > 0.6 ? "#F2A623" : "#4FCB63");
					g.beginPath(); g.arc(x, y, 66, -2.5, -2.5 + 1.86 * std::min(1.0, k)); g.stroke();
				}
				g.lineCap = ERYCap::Butt;
			}
			C.drawFist(g, x + std::cos(a) * 172, y + std::sin(a) * 172 - lift, a);
		}

	private:
		struct FLook { double pop = 0, heat = 0, tick = 0; };
		FBoltRules& R;
		FLook Looks[4];
		double Wa = 0.9, Wx = 0, Wy = 0;

		/** The wrench sits on the bolt's head and follows the judged angle */
		void Pin(const FBoltRules::FBolt& b) { Wa = R.Pa; Wx = b.x; Wy = b.y - R.Height(b); }

		void DrawBolt(FRYCanvas& g, const FBoltRules::FBolt& b, const FLook& k)
		{
			const double h = R.Height(b), t = C.time, ht = k.heat, hy = b.y - h;
			C.oval(g, b.x + 4 + h * 0.3, b.y + 6 + h * 0.2, 34, 29, "rgba(0,0,0,0.35)");
			C.oval(g, b.x, b.y, 33, 29, C.gr(b.x - 30, b.y - 26, b.x + 30, b.y + 26, {"#D4DBDE", "#6C767B"}), "rgba(0,0,0,0.45)", 1.3);
			C.oval(g, b.x, b.y, 15, 12, "#101417");
			// progress ticks
			const double fr = b.done ? 1 : b.prog / R.Req;
			g.lineCap = ERYCap::Round;
			for (int i = 0; i < 20; ++i)
			{
				const double a = -Pi / 2 + i / 20.0 * 6.283;
				const bool on = i / 20.0 < fr - 0.001;
				C.seg(g, b.x + std::cos(a) * 46, b.y + std::sin(a) * 42, b.x + std::cos(a) * 51, b.y + std::sin(a) * 47,
					b.strip ? "#B8322A" : (on ? (b.done ? "#4FCB63" : "#E0662A") : "rgba(20,26,30,0.45)"), on ? 4 : 2.5);
			}
			g.lineCap = ERYCap::Butt;
			// threaded shank sinking into the hole
			if (h > 4)
			{
				g.save();
				g.beginPath(); g.rect(b.x - 13, hy, 26, h); g.moveTo(b.x + 12, b.y); g.ellipse(b.x, b.y, 12, 9, 0, 0, 6.283); g.clip();
				g.fillStyle = C.gr(b.x - 12, 0, b.x + 12, 0, {"#59636A", "#E3E9EB", "#9AA4A9", "#3E474C"});
				g.fillRect(b.x - 12, hy, 24, h + 12);
				const double ph = std::fmod((b.rot / 6.283) * 7, 7.0);
				for (double y = hy - 8 + ph; y < b.y + 14; y += 7)
				{
					C.seg(g, b.x - 13, y + 3.5, b.x + 13, y - 1.5, "rgba(25,30,34,0.85)", 2.2);
					C.seg(g, b.x - 13, y + 5.6, b.x + 13, y + 0.6, "rgba(255,255,255,0.5)", 1);
				}
				if (ht > 0.02) { g.fillStyle = RYRgba(230, 60, 30, 0.45 * ht); g.fillRect(b.x - 13, hy, 26, h + 12); }
				g.restore();
			}
			// hex head
			const double pop = 1 + std::sin(k.pop * Pi) * 0.12;
			g.save(); g.translate(b.x, hy); g.scale(pop, pop);
			g.save(); g.translate(0, 8); g.fillStyle = "#343C41"; C.hexPath(g, 25, b.rot, 0.88); g.fill(); g.restore();
			for (int i = 0; i < 6; ++i)
			{
				const double a0 = b.rot + i * Pi / 3, a1 = a0 + Pi / 3;
				if (std::sin((a0 + a1) / 2) < -0.05) { continue; }
				const double lt = 0.5 + 0.5 * std::cos((a0 + a1) / 2 + 2.4);
				C.poly(g, {{std::cos(a0) * 25, std::sin(a0) * 22}, {std::cos(a1) * 25, std::sin(a1) * 22}, {std::cos(a1) * 25, std::sin(a1) * 22 + 8}, {std::cos(a0) * 25, std::sin(a0) * 22 + 8}},
					C.mix(RYRgba(70, 78, 83), RYRgba(160, 170, 176), lt));
			}
			g.fillStyle = C.gr(-22, -20, 22, 20, {"#E4EAEC", "#A5AFB4", "#737D82"});
			C.hexPath(g, 25, b.rot, 0.88); g.fill();
			g.strokeStyle = "rgba(20,25,28,0.65)"; g.lineWidth = 1.2; g.stroke();
			C.oval(g, 0, 0, 18, 15.8, NoPaint, "rgba(255,255,255,0.65)", 1.4);
			g.save(); g.scale(1, 0.88); g.rotate(b.rot);
			C.label(g, L"8.8", 0, -2, "rgba(30,36,40,0.75)", 10, true);
			g.fillStyle = "rgba(30,36,40,0.75)"; g.fillRect(-7, 3, 14, 1.8);
			g.restore();
			if (ht > 0.02) { g.fillStyle = RYRgba(225, 50, 30, 0.5 * ht * (0.75 + 0.25 * std::sin(t * 14))); C.hexPath(g, 25, b.rot, 0.88); g.fill(); }
			if (b.done) { C.disc(g, 0, 0, 11, "#2E9B45"); C.tickMark(g, 0, 0, 1.05, "#EFFFF1", 3); }
			g.restore();
			C.glow(g, b.x, hy, 70, RYRgba(255, 70, 30), 0.5 * ht);
			if (k.tick > 0)
			{
				for (int i = 0; i < 3; ++i)
				{
					const double a = -0.9 + i * 0.5;
					C.seg(g, b.x + std::cos(a) * 58, hy + std::sin(a) * 54, b.x + std::cos(a) * (66 + (1 - k.tick) * 8), hy + std::sin(a) * (62 + (1 - k.tick) * 8), RYRgba(255, 244, 214, k.tick), 2);
				}
			}
		}
	};

	// =====================================================================
	// TASK 2: hot rivets. Verb: click on the beat. Mistake: off the beat bends the rivet.
	// =====================================================================
	class FRivetRules : public FTaskRules
	{
	public:
		// High = how far the head stood out of the plate just before (without the view's squash)
		enum EEv
		{
			EvUp = EvTask, // A = rivet: the fresh one is all the way up
			EvBeat,        // A = rivet: the ring has closed (sound only)
			EvCold,        // A = rivet, B = High, C = heat: it went cold, a new one comes
			EvGood,        // A = rivet, B = High, C = hits now
			EvBent         // A = rivet, B = High, C = heat
		};
		static constexpr double Beat = 0.8, Win = 0.13, PlateY = 356;
		static constexpr int Num = 5;
		struct FRivet { double x = 0, heat = 1, rise = 0; int hits = 0; bool done = false; };
		FRivet Rv[Num];
		int Idx = 0;
		double T = 0, Lock = 0, St = -1;
		bool bGood = false, bPerfect = false, bLate = false;

		static double High(const FRivet& r)
		{
			const double Tall[3] = {38, 23, 12};
			return (r.done ? 12 : Tall[std::min(r.hits, 2)]) * std::min(1.0, r.rise);
		}

		virtual void Init() override
		{
			for (int i = 0; i < Num; ++i) { Rv[i] = FRivet(); Rv[i].x = 144 + i * 128; Rv[i].rise = i ? 0 : 0.01; }
			Idx = 0; T = 0; Lock = 0; St = -1; bGood = bPerfect = bLate = false;
		}
		virtual double Progress() const override
		{
			double s = 0;
			for (const FRivet& r : Rv) { s += r.hits / 2.0; }
			return s / Num;
		}
		virtual void Down() override
		{
			if (Lock > 0 || St >= 0 || Idx >= Num) { return; }
			const double e = std::min(T, Beat - T);
			bGood = e < Win && Rv[Idx].rise >= 1;
			bPerfect = e < 0.05;
			St = 0;
			Lock = 0.34;
		}
		virtual void Step(double dt, bool bOn) override
		{
			const int At = std::min(Idx, Num - 1);
			FRivet& r = Rv[At];
			Lock = std::max(0.0, Lock - dt);
			for (FRivet& q : Rv) { if (q.done) { q.heat = std::max(0.0, q.heat - dt * 0.22); } }
			const double hh = High(r); // before this step moves it, as the concept measures it
			if (bOn)
			{
				if (r.rise < 1)
				{
					r.rise = std::min(1.0, r.rise + dt * 4);
					if (r.rise >= 1) { L->Ev(EvUp, At); T = 0.12; }
				}
				T += dt;
				if (T >= Beat) { T -= Beat; if (r.rise >= 1 && Idx < Num) { L->Ev(EvBeat, At); } }
				r.heat = std::max(0.0, r.heat - dt * 0.09);
				if (r.heat < 0.28 && St < 0) { L->Ev(EvCold, At, hh, r.heat); Eject(r); }
			}
			if (St >= 0) // strike: 55 ms down, then the hammer springs back up
			{
				const double p = St;
				St += dt;
				if (p < 0.055 && St >= 0.055) { Hit(At, hh); }
				if (St > 0.1) { St = -1; }
			}
			if (bOn && Idx >= Num) { L->Solved(); }
		}
		virtual void Bot() override
		{
			if (L->bDown) { L->BotUp(L->MX, L->MY); return; }
			if (Idx >= Num || Lock > 0 || St >= 0 || Rv[Idx].rise < 1) { return; }
			if (std::min(T, Beat - T) < 0.03) { L->BotDown(Rv[Idx].x, PlateY - 30); }
		}

	private:
		void Hit(int At, double hh)
		{
			FRivet& r = Rv[At];
			if (bGood)
			{
				++r.hits;
				L->Stop(0.05);
				r.heat = std::max(0.5, r.heat);
				L->Work(WorkSpark);
				L->Ev(EvGood, At, hh, r.hits);
				if (r.hits >= 2)
				{
					r.done = true;
					++Idx;
					if (Idx < Num) { Rv[Idx].rise = 0.01; }
					Lock = 0.2;
				}
			}
			else
			{
				bLate = T < Beat / 2;
				L->Miss();
				L->Ev(EvBent, At, hh, r.heat);
				Eject(r);
			}
		}
		/** The bent or cold rivet flies off and a fresh hot one is pushed up */
		static void Eject(FRivet& r) { r.hits = 0; r.rise = 0.01; r.heat = 1; }
	};

	class FRivetView : public FTaskView
	{
	public:
		FRivetView(FView& InC, FRivetRules& InR) : FTaskView(InC, L"Perçin", L"Halka perçinin başına kapandığı anda tıkla, çekici indir."), R(InR) {}

		virtual void Init() override
		{
			for (int i = 0; i < FRivetRules::Num; ++i) { Sq[i] = 0; SqV[i] = 0; }
			Ang = 0.8; Av = 0; Hx = 144; Hy = 250; Clang = 0; bStrike = false;
		}
		virtual void Update(double dt, bool bOn) override
		{
			const int At = std::min(R.Idx, R.Num - 1);
			const FRivetRules::FRivet& r = R.Rv[At];
			Clang = std::max(0.0, Clang - dt * 3);
			for (int i = 0; i < R.Num; ++i)
			{
				const double a = -520 * Sq[i] - 16 * SqV[i];
				SqV[i] += a * dt;
				Sq[i] += SqV[i] * dt;
			}
			Hx += (r.x - Hx) * std::min(1.0, dt * 9);
			const double ty = Top(At);
			Hy += (ty - Hy) * std::min(1.0, dt * 14);
			if (bOn && C.rnd() < dt * 7)
			{
				const double px = r.x + C.rr2(-8, 8), vx = C.rr2(-20, 20);
				C.part(FPart::Spark, px, ty + 6, vx, -90, 0.5).Col = "#FFB050";
			}
			if (R.St >= 0)
			{
				Ang = C.lerp(0.8, 0, std::min(1.0, R.St / 0.055));
				Av = 0;
				bStrike = true;
			}
			else if (bStrike) // the blow is over: springs back up from the rivet
			{
				bStrike = false;
				Ang = 0;
				Av = 7;
			}
			else
			{
				const double a = (0.8 + std::sin(C.time * 2.4) * 0.03 - Ang) * 190 - Av * 15;
				Av += a * dt;
				Ang += Av * dt;
			}
		}
		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			const int i = int(E.A);
			if (i < 0 || i >= R.Num) { return; }
			const double x = R.Rv[i].x, ty = R.PlateY - E.B * (1 + Sq[i]);
			switch (E.Id)
			{
			case FRivetRules::EvUp:
				C.puff(x, R.PlateY, 4, 50, 6);
				C.snd(ERYTaskSfx::Hiss, 0.3, 1.4);
				break;
			case FRivetRules::EvBeat:
				C.snd(ERYTaskSfx::Click, 0.22, 1.5);
				break;
			case FRivetRules::EvCold:
				C.text(x, ty - 50, L"Soğudu, yenisi geliyor", "#A9D4F0", 17, 1.1);
				Eject(x, E.C);
				C.snd(ERYTaskSfx::Sizzle, 0.5, 0.8);
				break;
			case FRivetRules::EvGood:
				Land();
				SqV[i] = -7;
				C.bump(6 + E.C * 2);
				C.spark(x, ty + 4, int(16 + E.C * 8), "#FFC860", -Pi / 2, 2.7, 1.1);
				C.puff(x, ty, 5, 70, 6, RYRgba(255, 200, 150));
				C.ring(x, ty, RYRgba(255, 220, 150));
				C.text(x - 34, ty - 46, R.bPerfect ? L"tam vuruş" : L"çın", R.bPerfect ? "#A8F0B0" : "#FFE7A0", 18, 0.5);
				C.snd(ERYTaskSfx::Thud, 0.9, E.C > 1 ? 0.95 : 1.15);
				C.snd(ERYTaskSfx::Click, 1, R.bPerfect ? 0.75 : 0.65);
				break;
			case FRivetRules::EvBent:
				Land();
				C.bump(9);
				C.spark(x, ty + 4, 12, "#FF8B6A");
				C.bad(x, ty - 60, R.bLate ? L"Geç kaldın, eğildi!" : L"Erken vurdun, eğildi!");
				Eject(x, E.C);
				C.snd(ERYTaskSfx::Thud, 0.8, 0.7);
				C.snd(ERYTaskSfx::Crack, 0.7, 1.1);
				break;
			default:
				break;
			}
		}
		virtual void Draw(FRYCanvas& g) override
		{
			const double t = C.time, py = R.PlateY, fl = 0.75 + 0.15 * std::sin(t * 13) + 0.1 * std::sin(t * 23);
			// truss behind
			for (int k = 0; k < 6; ++k)
			{
				const double x = 70 + k * 112;
				C.seg(g, x, 150, x + 112, 340, "#10151A", 15); C.seg(g, x + 112, 150, x, 340, "#10151A", 15);
				C.seg(g, x, 150, x + 112, 340, "#3B4650", 10); C.seg(g, x + 112, 150, x, 340, "#34404A", 10);
				C.seg(g, x - 2, 148, x + 108, 338, "rgba(255,255,255,0.1)", 2);
				C.disc(g, x + 56, 245, 15, "#2A333B", "#4A5660", 2); C.rivet(g, x + 56, 245, 5);
			}
			C.box(g, 60, 136, 680, 24, 2, C.gr(0, 136, 0, 160, {"#5A6670", "#323C45"}));
			for (int i = 0; i < 17; ++i) { C.rivet(g, 78 + i * 40, 148, 3.5); }
			// brazier with the next rivets heating, between the trestles
			C.glow(g, 400, 440, 250, RYRgba(255, 130, 40), 0.55 * fl);
			for (const double x : {336.0, 464.0}) { C.seg(g, x, 450, x + (x < 400 ? -14 : 14), 500, "#14181B", 7); }
			C.flame(g, 400, 440, 66, 48 + 6 * fl, 0); C.flame(g, 372, 440, 30, 34, 2.1); C.flame(g, 430, 440, 30, 38, 4.2);
			C.poly(g, {{322, 428}, {478, 428}, {458, 470}, {342, 470}}, C.gr(322, 0, 478, 0, {"#1B2024", "#4A3A32", "#1B2024"}), "#0C0F12", 2);
			for (int i = 0; i < 8; ++i) { C.disc(g, 350 + i * 14.5, 450 + (i % 2) * 8, 4, RYRgba(255, std::round(110 + 60 * std::sin(t * 4 + i)), 40, 0.8 * fl)); }
			for (int i = R.Idx + 1; i < R.Num; ++i)
			{
				const double x = 348 + (i - 1) * 34;
				C.box(g, x - 5, 406 + std::sin(i * 2.0) * 3, 10, 24, 3, C.hot(0.75 + 0.15 * std::sin(t * 3 + i)));
				C.glow(g, x, 414, 20, RYRgba(255, 150, 50), 0.4);
			}
			// trestles and the two plates being joined
			for (const double x : {118.0, 682.0})
			{
				C.poly(g, {{x - 20, 400}, {x + 20, 400}, {x + 38, 494}, {x + 24, 494}, {x, 424}, {x - 24, 494}, {x - 38, 494}}, C.gr(x - 30, 0, x + 30, 0, {"#8A5E3C", "#5A3B26"}), "#2E1D12", 2);
				C.seg(g, x - 26, 462, x + 26, 462, "#6B4A30", 8);
			}
			const double sh = Clang * std::sin(t * 90) * 2.2;
			g.save(); g.translate(0, sh);
			C.box(g, 74, py + 22, 652, 22, 3, C.gr(0, py + 22, 0, py + 44, {"#5F6B73", "#2F383F"}), "#14181B", 1.5);
			C.box(g, 66, py, 660, 22, 3, C.gr(0, py, 0, py + 22, {"#C3CBCF", "#89949A", "#59646B"}), "#1B2024", 1.5);
			C.seg(g, 68, py + 1.5, 724, py + 1.5, "rgba(255,255,255,0.7)", 2);
			C.label(g, L"RAMPA KİRİŞİ", 660, py + 38, "rgba(230,236,240,0.4)", 12, true);
			for (int i = 0; i < R.Num; ++i)
			{
				const FRivetRules::FRivet& r = R.Rv[i];
				C.oval(g, r.x, py + 1, 13, 4, "#0C0F12");
				if (i > R.Idx) { continue; }
				const double Wide[3] = {10, 13, 19};
				const double tp = Top(i), hh = py - tp, w = r.done ? 19 : Wide[std::min(r.hits, 2)] * (1 - Sq[i] * 0.8);
				g.save(); g.beginPath(); g.rect(r.x - 60, 110, 120, py - 108); g.clip();
				const FRYPaint q = C.grc(r.x - w, 0, r.x + w, 0, {C.hot(r.heat * 0.6), C.hot(r.heat), C.hot(std::min(1.0, r.heat + 0.22)), C.hot(r.heat * 0.55)});
				if (r.hits < 1) { C.box(g, r.x - w, tp, w * 2, hh + 8, 4, q); }
				else
				{
					g.fillStyle = q;
					g.beginPath(); g.moveTo(r.x - w, py + 2);
					g.bezierCurveTo(r.x - w * 1.1, tp + hh * 0.2, r.x - w * 0.6, tp, r.x, tp);
					g.bezierCurveTo(r.x + w * 0.6, tp, r.x + w * 1.1, tp + hh * 0.2, r.x + w, py + 2);
					g.fill();
				}
				C.oval(g, r.x - w * 0.3, tp + hh * 0.25, w * 0.28, std::max(1.0, hh * 0.1), "rgba(255,255,255,0.45)");
				g.restore();
				C.glow(g, r.x, py - hh * 0.5, 60, RYRgba(255, 140, 50), 0.7 * r.heat);
				if (r.done && r.heat < 0.6)
				{
					const double Was = g.globalAlpha;
					g.globalAlpha = Was * (1 - r.heat / 0.6);
					C.tickMark(g, r.x, py + 33, 1.2, "#7BE08C", 3.5);
					g.globalAlpha = Was;
				}
			}
			g.restore();
			// closing ring: meets the rivet head exactly on the beat
			if (C.L.CanPlay() && R.Idx < R.Num && R.Rv[R.Idx].rise >= 1)
			{
				const FRivetRules::FRivet& r = R.Rv[R.Idx];
				const double cy = Top(R.Idx) + 4, k = R.T / R.Beat, e = std::min(R.T, R.Beat - R.T);
				const bool hot = e < R.Win;
				C.disc(g, r.x, cy, 21, NoPaint, hot ? "#7BE08C" : "rgba(255,240,205,0.55)", hot ? 4.5 : 2.5);
				C.disc(g, r.x, cy, 21 + 62 * (1 - k), NoPaint, hot ? FRYCol("#7BE08C") : RYRgba(255, 205, 110, 0.25 + 0.7 * k), 3 + 2 * k);
				if (hot) { C.glow(g, r.x, cy, 60, RYRgba(120, 230, 140), 0.4); }
			}
		}
		virtual void Cursor(FRYCanvas& g) override // sledge hammer pivoting in the hand; the head lands on the rivet
		{
			const double a = Ang, hx = Hx + 178, hy = Hy - 20;
			g.save(); g.translate(hx, hy); g.rotate(a);
			C.box(g, -166, -8, 176, 16, 7, "#3A2415");
			C.box(g, -166, -7, 174, 12, 6, C.gr(0, -7, 0, 6, {"#C79A6E", "#8A5E3C"}));
			for (int i = 0; i < 5; ++i) { C.seg(g, -140 + i * 26, -4 + (i % 2) * 4, -122 + i * 26, -4 + (i % 2) * 4, "rgba(60,35,18,0.4)", 1.2); }
			C.box(g, -200, -24, 44, 46, 7, "#161B1F");
			C.box(g, -198, -23, 40, 42, 6, C.gr(-198, 0, -158, 0, {"#59646B", "#C3CCD0", "#7B868C", "#3E474D"}));
			C.box(g, -201, 13, 46, 8, 3, "#98A3A9", "#262D31", 1.2);
			C.box(g, -201, -27, 46, 8, 3, "#AEB8BC", "#262D31", 1.2);
			C.seg(g, -190, -14, -190, 8, "rgba(255,255,255,0.5)", 2.5);
			g.restore();
			C.drawFist(g, hx, hy, a * 0.8);
		}

	private:
		FRivetRules& R;
		double Sq[FRivetRules::Num] = {}, SqV[FRivetRules::Num] = {};
		double Ang = 0.8, Av = 0, Hx = 144, Hy = 250, Clang = 0;
		bool bStrike = false;

		double Top(int i) const { return R.PlateY - R.High(R.Rv[i]) * (1 + Sq[i]); }
		/** The head is on the rivet before the hit-stop holds the picture */
		void Land() { Clang = 1; Ang = 0; Av = 0; bStrike = true; }
		void Eject(double x, double Heat)
		{
			const double sd = C.rnd() < 0.5 ? -1 : 1;
			FPart& p = C.part(FPart::Flake, x, R.PlateY - 24, sd * 170, -330, 1.1);
			p.Col = C.hot(Heat * 0.8);
			p.S = 13;
			p.Rot = 0;
			p.VR = sd * 14;
		}
	};

	// =====================================================================
	// TASK 3: level the ramp. Verb: hold a heavy weight and balance. Mistake: the ramp slams down.
	// =====================================================================
	class FBalanceRules : public FTaskRules
	{
	public:
		enum EEv
		{
			EvHold = EvTask, // the hand has the weight
			EvLand,          // A = crate: it is down on the ramp
			EvSlam,          // A = side: the ramp tipped over
			EvBounce,        // A = x from the middle: the fallen crate hits the floor
			EvLevel          // A = crate: balanced and strapped
		};
		static constexpr double PX = 400, PY = 372, Half = 258, Limit = 0.22, HoldS = 1.1;
		struct FFall { bool bOn = false, bHit = false; double x = 0, y = 0, vx = 0, vy = 0, r = 0, vr = 0, t = 0; };
		struct FCrate { double x = 0, m = 0, base = 0, load = 0, y = -1; bool on = false, vis = false; FFall fall; };
		FCrate Cr[3];
		int Idx = 0;
		double Ang = 0, Vel = 0, W = 0, Ok = 0, Wait = 0.5, Slam = 0, Off = 0, Tm = 0;
		bool bHeld = false;
		double Drag = 0; // how far the hand is ahead of the weight (the view's sparks)

		static double Size(const FCrate& c) { return 40 + c.m * 11; }
		double Net() const { double s = W; for (const FCrate& c : Cr) { s += c.x * c.m * c.load; } return s; }
		FPt WPos() const { return {PX + std::cos(Ang) * W - std::sin(Ang) * -46, PY + std::sin(Ang) * W - 46}; }

		virtual void Init() override
		{
			const double s = L->Rand().Unit() < 0.5 ? -1 : 1;
			double To[3];
			To[0] = s * L->Rand().Range(100, 130);
			To[1] = -s * L->Rand().Range(80, 120);
			To[2] = s * L->Rand().Range(90, 130);
			// each crate is chosen so that the whole load swaps side; x is where it lands, m how heavy it is
			double sum = 0;
			for (int i = 0; i < 3; ++i)
			{
				const double d = To[i] - sum;
				sum = To[i];
				Cr[i] = FCrate();
				Cr[i].x = Sign(d) * 208;
				Cr[i].m = d / Cr[i].x;
			}
			Cr[2].base = Size(Cr[0]); // the third crate is stacked on the first
			Idx = 0; Ang = 0; Vel = 0; W = 0; bHeld = false; Ok = 0; Wait = 0.5; Slam = 0; Off = 0; Tm = 0; Drag = 0;
		}
		virtual double Progress() const override { return (Idx + Clamp(Ok / HoldS, 0, 1) * 0.9) / 3; }
		virtual void Down() override
		{
			const FPt p = WPos();
			if (std::hypot(L->MX - p.first, L->MY - p.second) < 66) { bHeld = true; Off = Clamp(p.first - L->MX, -24, 24); L->Ev(EvHold); }
		}
		virtual void Up() override { bHeld = false; }
		virtual void Step(double dt, bool bOn) override
		{
			Tm += dt;
			Drag = 0;
			FCrate* c = Idx < 3 ? &Cr[Idx] : nullptr;
			if (bOn && bHeld)
			{
				const double d = Clamp(L->MX + Off - PX, -158, 158) - W;
				W += Clamp(d * 9, -380, 380) * dt;
				Drag = d;
			}
			if (bOn && c)
			{
				if (Wait > 0 || Slam != 0)
				{
					if (Slam == 0) { Wait -= dt; }
					if (Wait <= 0 && Slam == 0) { c->y = -200; c->vis = true; }
				}
				else if (!c->on) // the crane lowers the crate, then its weight settles slowly
				{
					c->y = std::min(0.0, c->y + dt * 230);
					if (c->y >= 0) { c->on = true; Vel += c->x * c->m * 0.0006; L->Work(WorkClank); L->Ev(EvLand, Idx); }
				}
				else
				{
					c->load = std::min(1.0, c->load + dt / 1.1);
				}
			}
			// beam: torque against a soft spring
			const double n = Net() / 100, wind = std::sin(Tm * 1.7) * 0.02 + std::sin(Tm * 3.1) * 0.012;
			Vel += (0.92 * n + wind - 2.4 * Ang - 1.7 * Vel) * dt;
			Ang += Vel * dt;
			// after a slam the beam lies on its stop block until the weight is brought back
			if (Slam != 0)
			{
				if (Ang * Slam > Limit) { Ang = Slam * Limit; Vel = -Vel * 0.3; }
				if (std::fabs(Ang) < 0.1) { Slam = 0; }
			}
			else if (bOn && std::fabs(Ang) > Limit && c) { Fall(*c); }
			for (FCrate& q : Cr)
			{
				FFall& f = q.fall;
				if (!f.bOn) { continue; }
				f.t += dt; f.vy += 1100 * dt; f.x += f.vx * dt; f.y += f.vy * dt; f.r += f.vr * dt;
				if (f.y > 70 && !f.bHit) { f.bHit = true; f.vy = -220; f.vr *= -0.6; L->Ev(EvBounce, f.x); }
				if (f.t > 1) { f.bOn = false; Wait = 0.25; }
			}
			if (bOn && c && c->on && c->load >= 1 && std::fabs(Ang) < 0.045)
			{
				Ok += dt;
				if (Ok >= HoldS)
				{
					Ok = 0;
					L->Work(WorkClank);
					L->Ev(EvLevel, Idx);
					++Idx;
					Wait = 0.45;
					if (Idx >= 3) { L->Solved(); }
				}
			}
			else { Ok = std::max(0.0, Ok - dt * 1.5); }
		}
		virtual void Bot() override
		{
			if (L->bDown && !bHeld) { L->BotUp(L->MX, L->MY); return; }
			if (!bHeld) { const FPt p = WPos(); L->BotDown(p.first, p.second); return; }
			double Load = 0;
			for (const FCrate& q : Cr) { Load += q.x * q.m * q.load; }
			L->BotAim(PX + Clamp(-Load, -158, 158) - Off, PY - 46);
		}

	private:
		void Fall(FCrate& c)
		{
			const double s = Sign(Ang);
			Slam = s;
			Ang = s * Limit;
			Vel = -Vel * 0.35;
			L->Stop(0.06);
			L->Miss();
			L->Ev(EvSlam, s);
			Ok = 0;
			bHeld = false;
			L->bDown = false;
			if (c.vis) { c.fall = FFall(); c.fall.bOn = true; c.fall.x = c.x; c.fall.y = -20; c.fall.vx = s * 130; c.fall.vy = -180; c.fall.vr = s * 5; }
			c.on = false; c.load = 0; c.y = -1; c.vis = false;
			Wait = c.fall.bOn ? 9 : 0.5; // 9: until the fallen one is gone
		}
	};

	class FBalanceView : public FTaskView
	{
	public:
		FBalanceView(FView& InC, FBalanceRules& InR) : FTaskView(InC, L"Terazi", L"Ağırlığı tutup kaydır. Kabarcık yeşilde kalsın, rampa yatmasın."), R(InR) {}

		virtual void Init() override { Bub = 0; Bv = 0; DragSnd = 0; for (double& s : Strap) { s = 0; } }
		virtual void Update(double dt, bool bOn) override
		{
			DragSnd = std::max(0.0, DragSnd - dt);
			if (bOn && R.bHeld && std::fabs(R.Drag) > 20)
			{
				const double sd = Sign(R.Drag);
				if (C.rnd() < 18 * dt) // the concept: 0.3 of its frames
				{
					const FPt p = R.WPos();
					C.part(FPart::Spark, p.first - sd * 22, p.second + 34, -sd * 120, -40, 0.25).Col = "#FFE08A";
				}
				if (DragSnd <= 0) { DragSnd = 0.32; C.snd(ERYTaskSfx::Squeak, 0.3, C.rr2(0.6, 0.75)); }
			}
			const double tg = -R.Ang * 520;
			Bv += ((tg - Bub) * 60 - Bv * 7) * dt;
			Bub = Clamp(Bub + Bv * dt, -112, 112);
			for (double& s : Strap) { s = std::max(0.0, s - dt * 3); }
		}
		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			const double px = R.PX, py = R.PY;
			const FRYCol Dirt = RYRgba(190, 170, 140);
			const int i = int(Clamp(E.A, 0, 2));
			switch (E.Id)
			{
			case FBalanceRules::EvHold:
				C.snd(ERYTaskSfx::Click, 0.6, 0.6);
				break;
			case FBalanceRules::EvLand:
				C.bump(5);
				C.puff(px + R.Cr[i].x, py - 20 - R.Cr[i].base, 8, 110, 8, Dirt);
				C.text(px + R.Cr[i].x, py - 90, L"güm", "#E9C98A", 17, 0.5);
				C.snd(ERYTaskSfx::Thud, 0.85, 0.8);
				C.snd(ERYTaskSfx::Strain, 0.4, 1);
				break;
			case FBalanceRules::EvSlam:
			{
				C.bump(13);
				const double ex = px + E.A * R.Half * 0.95;
				C.spark(ex, 440, 18, "#FFB06A");
				C.puff(ex, 452, 14, 200, 12, Dirt);
				C.bad(px, 250, L"Rampa yattı! Sandık düştü");
				C.btn = false;
				C.snd(ERYTaskSfx::Thud, 1, 0.6);
				C.snd(ERYTaskSfx::Crack, 0.7, 0.7);
				break;
			}
			case FBalanceRules::EvBounce:
				C.bump(8);
				C.puff(px + E.A, 470, 10, 160, 10, Dirt);
				for (int k = 0; k < 9; ++k)
				{
					const double vx = C.rr2(-200, 200), vy = C.rr2(-300, -90);
					C.flake(px + E.A, 455, vx, vy, "#9C7250", C.rr2(3, 7));
				}
				C.snd(ERYTaskSfx::Crack, 0.8, 0.9);
				C.snd(ERYTaskSfx::Thud, 0.8, 0.9);
				break;
			case FBalanceRules::EvLevel:
				Strap[i] = 1;
				C.bump(4);
				C.ring(px, 168);
				C.spark(px, 168, 14, "#A8F0B0");
				C.text(px, 226, L"dengede", "#A8F0B0", 21, 0.8);
				if (i >= 2) { C.spark(px, py, 24, "#FFE08A"); }
				C.snd(ERYTaskSfx::Ratchet, 0.8, 0.8);
				C.snd(ERYTaskSfx::Click, 0.9, 1.3);
				break;
			default:
				break;
			}
		}
		virtual void Draw(FRYCanvas& g) override
		{
			const double t = C.time, X = R.PX, Y = R.PY, Half = R.Half;
			// bubble level on the wall
			C.box(g, X - 160, 130, 320, 76, 14, C.gr(0, 130, 0, 206, {"#E5B53A", "#A67A1C"}), "#4A3608", 2);
			C.box(g, X - 136, 142, 272, 44, 22, "#20301A", "#3A2A08", 3);
			g.save(); C.rr(g, X - 133, 145, 266, 38, 19); g.clip();
			g.fillStyle = C.gr(0, 145, 0, 183, {"#D8EE7A", "#9CC23A", "#6C9024"}); g.fillRect(X - 133, 145, 266, 38);
			const bool gz = std::fabs(R.Ang) < 0.045;
			g.fillStyle = gz ? "rgba(40,190,80,0.6)" : "rgba(40,150,70,0.28)"; g.fillRect(X - 34, 145, 68, 38);
			const double bx = X + Bub, st = 1 + std::min(0.3, std::fabs(Bv) * 0.0012);
			C.oval(g, bx, 161, 23 * st, 12 / st, C.gr(0, 148, 0, 174, {"#FBFFE6", "#D9EFA0"}), "#5C7C20", 1.6);
			C.oval(g, bx - 7, 156, 7, 3, "#FFFFFF");
			for (int i = 0; i < 3; ++i) { C.disc(g, bx + std::sin(t * 2 + i * 2) * 8 - Sign(Bv) * (26 + i * 9), 158 + i * 5, 2.2 - i * 0.5, "rgba(250,255,230,0.7)"); }
			g.fillStyle = "rgba(255,255,255,0.35)"; g.fillRect(X - 124, 148, 248, 6);
			g.restore();
			for (const double d : {-34.0, 34.0}) { C.seg(g, X + d, 143, X + d, 185, "#1B2A10", 2.5); }
			for (int i = 0; i < 3; ++i) { C.led(g, X - 24 + i * 24, 196, 4, i < R.Idx ? 1 : 0, i < R.Idx ? 1 : 0.25); }
			if (R.Ok > 0)
			{
				const double len = 266 * std::min(1.0, R.Ok / R.HoldS) * 0.36;
				C.box(g, X - 133, 189, len, 8, 4, "#4FCB63");
				C.box(g, X + 133 - len, 189, len, 8, 4, "#4FCB63");
			}
			// stop blocks and the trunnion
			for (const double s : {-1.0, 1.0})
			{
				const double x = X + s * 246;
				C.box(g, x - 26, 446, 52, 44, 5, C.gr(0, 446, 0, 490, {"#4A5358", "#262D31"}), "#12161A", 2);
				C.hazard(g, x - 24, 446, 48, 9, 7);
			}
			C.poly(g, {{X - 78, 494}, {X + 78, 494}, {X + 30, Y + 8}, {X - 30, Y + 8}}, C.gr(X - 70, 0, X + 70, 0, {"#8E3A14", "#E0662A", "#8E3A14"}), "#3A1608", 2);
			C.hazard(g, X - 72, 476, 144, 12, 10);
			for (const double s : {-1.0, 1.0}) { C.rivet(g, X + s * 44, 462, 4.5); }
			// beam with rail, crates and weight
			g.save(); g.translate(X, Y); g.rotate(R.Ang);
			C.box(g, -Half, 4, Half * 2, 12, 2, "rgba(0,0,0,0.35)");
			C.box(g, -Half, -12, Half * 2, 22, 3, C.gr(0, -12, 0, 10, {"#C3CBCF", "#7E898F", "#4A555C"}), "#1B2024", 2);
			for (int i = -10; i <= 10; ++i) { C.seg(g, i * 24, 10, i * 24 + 12, -2, "rgba(20,26,30,0.4)", 3); }
			C.seg(g, -Half + 3, -10, Half - 3, -10, "rgba(255,255,255,0.7)", 2);
			C.hazard(g, -Half, -2, 34, 11, 7);
			C.hazard(g, Half - 34, -2, 34, 11, 7);
			for (int i = 0; i < 3; ++i)
			{
				const FBalanceRules::FCrate& c = R.Cr[i];
				if (!c.on) { continue; }
				const double s = Crate(g, c.x, -12 - c.base, c.m), y = -12 - c.base;
				if (i < R.Idx) // strapped down
				{
					C.seg(g, c.x - s / 2 - 5, y, c.x - s / 2 + 2, y - 2 - s, "#E0662A", 3.5);
					C.seg(g, c.x + s / 2 + 5, y, c.x + s / 2 - 2, y - 2 - s, "#E0662A", 3.5);
					C.seg(g, c.x - s / 2, y - 2 - s - Strap[i] * 8, c.x + s / 2, y - 2 - s - Strap[i] * 8, "#E0662A", 4.5);
				}
			}
			// cast iron weight on small wheels
			const double w = R.W;
			for (const double s : {-1.0, 1.0})
			{
				C.disc(g, w + s * 18, -17, 6, "#20262A", "#8A949A", 2);
				C.seg(g, w + s * 18, -17, w + s * 18 + std::cos(w * 0.16) * 5, -17 + std::sin(w * 0.16) * 5, "#D5DCDF", 1.5);
			}
			C.poly(g, {{w - 34, -23}, {w + 34, -23}, {w + 26, -62}, {w - 26, -62}}, C.gr(w - 34, 0, w + 34, 0, {"#23292E", "#6A757C", "#2B3237"}), R.bHeld ? "#FFD27A" : "#0E1114", 2.5);
			C.seg(g, w - 24, -59, w + 24, -59, "rgba(255,255,255,0.45)", 2);
			g.strokeStyle = "#14181B"; g.lineWidth = 8; g.beginPath(); g.arc(w, -66, 13, Pi, 0); g.stroke();
			g.strokeStyle = "#8A949A"; g.lineWidth = 4; g.beginPath(); g.arc(w, -66, 13, Pi, 0); g.stroke();
			C.label(g, L"100", w, -35, "#E9E2D2", 18, true);
			g.restore();
			C.disc(g, X, Y + 2, 17, "#2A3136", "#8A949A", 3);
			C.rivet(g, X, Y + 2, 8);
			if (C.L.CanPlay() && !R.bHeld && std::fabs(R.W) < 4) // "push me" arrows
			{
				const FPt p = R.WPos();
				const double k = 6 + 4 * std::sin(t * 5);
				for (const double s : {-1.0, 1.0})
				{
					C.poly(g, {{p.first + s * (46 + k), p.second + 4}, {p.first + s * (36 + k), p.second - 6}, {p.first + s * (36 + k), p.second + 14}}, "#FFD27A");
				}
			}
			// crate on the crane, and fallen ones
			if (R.Idx < 3)
			{
				const FBalanceRules::FCrate& c = R.Cr[R.Idx];
				if (c.vis && !c.on && R.Wait <= 0)
				{
					const double ty = Y - 12 - c.base + std::sin(R.Ang) * c.x + c.y, s = R.Size(c), sx = std::sin(t * 3) * 3;
					C.seg(g, X + c.x, 104, X + c.x + sx, ty - s - 22, "#0E1114", 3);
					C.seg(g, X + c.x + sx, ty - s - 22, X + c.x + sx - s * 0.4, ty - s, "#8A949A", 2);
					C.seg(g, X + c.x + sx, ty - s - 22, X + c.x + sx + s * 0.4, ty - s, "#8A949A", 2);
					Crate(g, X + c.x + sx, ty, c.m, sx * 0.01);
					C.oval(g, X + c.x, Y - 12 - c.base + std::sin(R.Ang) * c.x, 26 * (1 + c.y / 260), 4, "rgba(0,0,0,0.4)");
				}
			}
			for (const FBalanceRules::FCrate& q : R.Cr) { if (q.fall.bOn) { Crate(g, X + q.fall.x, Y + q.fall.y, q.m, q.fall.r); } }
		}
		virtual void Cursor(FRYCanvas& g) override
		{
			if (R.bHeld) { const FPt p = R.WPos(); C.drawFist(g, p.first + std::sin(R.Ang) * 30, p.second - 34, 0); }
			else { C.drawHand(g, C.HX, C.HY, C.btn ? 1 : 0); }
		}

	private:
		FBalanceRules& R;
		double Bub = 0, Bv = 0, DragSnd = 0, Strap[3] = {0, 0, 0};

		/** x, y = the middle of its underside; returns its size */
		double Crate(FRYCanvas& g, double x, double y, double m, double Rot = 0)
		{
			const double s = 40 + m * 11;
			g.save(); g.translate(x, y - s / 2); g.rotate(Rot);
			C.box(g, -s / 2, -s / 2, s, s, 3, C.gr(0, -s / 2, 0, s / 2, {"#B88A60", "#7A5436"}), "#2E1D12", 2);
			for (int i = 1; i < 4; ++i) { C.seg(g, -s / 2, -s / 2 + i * s / 4, s / 2, -s / 2 + i * s / 4, "rgba(50,30,16,0.6)", 1.6); }
			C.seg(g, -s / 2 + 5, -s / 2 + 5, s / 2 - 5, s / 2 - 5, "#5E3F28", 8);
			C.seg(g, -s / 2 + 5, -s / 2 + 4, s / 2 - 5, s / 2 - 6, "#C99A6C", 4);
			for (const double qy : {-1.0, 1.0}) { for (const double qx : {-1.0, 1.0}) { C.disc(g, qx * (s / 2 - 6), qy * (s / 2 - 6), 2.6, "#D5DCDF"); } }
			C.label(g, C.fmt(L"%d kg", int(std::lround(m * 100))), 0, 5, "#FFF2DC", 13, true);
			g.restore();
			return s;
		}
	};
}

std::unique_ptr<FTaskRules> MakeStage1Rules(int Task)
{
	if (Task == 0) { return std::make_unique<S1::FBoltRules>(); }
	if (Task == 1) { return std::make_unique<S1::FRivetRules>(); }
	return std::make_unique<S1::FBalanceRules>();
}

std::unique_ptr<FTaskView> MakeStage1View(int Task, FView& C, FTaskRules& R)
{
	if (Task == 0) { return std::make_unique<S1::FBoltView>(C, static_cast<S1::FBoltRules&>(R)); }
	if (Task == 1) { return std::make_unique<S1::FRivetView>(C, static_cast<S1::FRivetRules&>(R)); }
	return std::make_unique<S1::FBalanceView>(C, static_cast<S1::FBalanceRules&>(R));
}
}
