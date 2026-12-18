// Rocket Yard - G-24: rocket assembly, stage 3 "Yakıt Tankları" (concept taskPipes, taskTape, taskFuel): turn the coolant pipes
// and open the valve, tape the leaking tank, pump fuel into the two side tanks. Rules and view of each. Plain C++.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>
#include <cmath>
#include <cwchar>

namespace RYRocket
{
namespace S3
{
	constexpr double Pi3 = 3.14159265358979323846;

	/** The concept's "every frame" randomness, held to 60 times a second on any screen */
	struct FTick
	{
		double Acc = 0;
		int Take(double dt) { Acc += dt * 60; const int N = int(Acc); Acc -= N; return N; }
	};

	// =================================================================================================================
	// TASK 1: coolant pipes. Click tiles to rotate them, then open the valve. Mistake: it leaks at the gap.
	// =================================================================================================================

	enum EPipeEvent
	{
		EvTurn = EvTask, // A, B = tile, C = 1 the water gets further now, 2 the way is complete
		EvValve,         // the valve opens
		EvLeak,          // A, B = the gap
		EvFlowOk,        // the water reached the engine
		EvFull           // the engine's jacket is full
	};

	enum class EPipe { Idle, Flow, Leak, Drain, Ok };

	class FPipesRules : public FTaskRules
	{
	public:
		static constexpr int NC = 5, NR = 3;
		static constexpr double T = 84, X0 = 190, Y0 = 168;

		struct FTile { bool bBend = false; int Rot = 0; };
		struct FCell { int C = 0, R = 0; };
		struct FTrace
		{
			std::vector<FPt> Pts;
			bool bOk = false;
			int N = 0;
			bool Lit[NC * NR] = {};
			double X = 0, Y = 0;
			int D = 2;
		};

		FTile Tiles[NC * NR];
		std::vector<FCell> Path;
		std::vector<int> Need; // the openings every tile of the path must have (for the bot)
		int R0 = 1, R1 = 1;    // rows of the inlet and the outlet
		EPipe St = EPipe::Idle;
		double Flow = 0, Lk = 0, Fill = 0;
		FTrace Tr;

		static int DX(int D) { return D == 2 ? 1 : D == 8 ? -1 : 0; }
		static int DY(int D) { return D == 1 ? -1 : D == 4 ? 1 : 0; }
		static int Opp(int D) { return D < 4 ? D * 4 : D / 4; }
		static int Turn(int B, int N) { for (int I = 0; I < N; ++I) { B = ((B << 1) | (B >> 3)) & 15; } return B; }
		static int DirTo(const FCell& A, const FCell& B)
		{
			const int Dx = B.C - A.C, Dy = B.R - A.R;
			return Dx > 0 ? 2 : (Dx < 0 ? 8 : (Dy > 0 ? 4 : 1));
		}
		int Bits(int Cc, int Rr) const { const FTile& Q = Tiles[Rr * NC + Cc]; return Turn(Q.bBend ? 3 : 10, Q.Rot); }
		double ValveY() const { return Y0 + (R0 + 0.5) * T - (R0 == 0 ? -78 : 78); }

		/** Random walk from the left edge to the right edge, 7 to 9 tiles */
		std::vector<FCell> MakePath()
		{
			for (int K = 0; K < 400; ++K)
			{
				R0 = L->Rand().Int(0, NR - 1);
				std::vector<FCell> P;
				P.push_back({0, R0});
				bool Seen[NC * NR] = {};
				Seen[R0 * NC] = true;
				int Cc = 0, Rr = R0;
				for (int S = 0; S < 12; ++S)
				{
					if (Cc == NC - 1 && P.size() >= 7) { R1 = Rr; return P; }
					std::vector<FCell> O;
					for (const int D : {1, 2, 4, 8})
					{
						const FCell Q = {Cc + DX(D), Rr + DY(D)};
						if (Q.C >= 0 && Q.C < NC && Q.R >= 0 && Q.R < NR && !Seen[Q.R * NC + Q.C]) { O.push_back(Q); }
					}
					if (O.empty() || P.size() >= 9) { break; }
					const FCell Q = O[size_t(L->Rand().Int(0, int(O.size()) - 1))];
					Cc = Q.C; Rr = Q.R;
					Seen[Rr * NC + Cc] = true;
					P.push_back(Q);
				}
			}
			R0 = 1; R1 = 1;
			return {{0, 1}, {0, 0}, {1, 0}, {1, 1}, {2, 1}, {3, 1}, {4, 1}};
		}

		virtual void Init() override
		{
			Path = MakePath();
			for (FTile& Q : Tiles) { Q.bBend = L->Rand().Unit() < 0.55; Q.Rot = L->Rand().Int(0, 3); }
			Need.clear();
			for (size_t I = 0; I < Path.size(); ++I)
			{
				const FCell& Q = Path[I];
				const int A = I ? DirTo(Q, Path[I - 1]) : 8, B = I + 1 < Path.size() ? DirTo(Q, Path[I + 1]) : 2, Want = A | B;
				Need.push_back(Want);
				FTile& Ti = Tiles[Q.R * NC + Q.C];
				Ti.bBend = !(Want == 10 || Want == 5);
				std::vector<int> Good, Wrong;
				for (int N = 0; N < 4; ++N) { (Turn(Ti.bBend ? 3 : 10, N) == Want ? Good : Wrong).push_back(N); }
				Ti.Rot = (I % 4 == 2 ? Good : Wrong)[0];
				if (Ti.bBend && I % 4 != 2) { Ti.Rot = Wrong[size_t(L->Rand().Int(0, int(Wrong.size()) - 1))]; }
			}
			St = EPipe::Idle; Flow = 0; Lk = 0; Fill = 0;
			BotWait = 0;
			Tr = Trace();
		}

		/** Follows the pipe from the inlet; a polyline and where it ends */
		FTrace Trace() const
		{
			FTrace O;
			O.Pts.push_back(FPt(150, Y0 + (R0 + 0.5) * T));
			O.Pts.push_back(FPt(X0, Y0 + (R0 + 0.5) * T));
			int Cc = 0, Rr = R0, In = 8;
			for (int K = 0; K < 24; ++K)
			{
				const int B = Bits(Cc, Rr);
				const FPt E = O.Pts.back();
				if (!(B & In)) { O.X = E.first; O.Y = E.second; O.D = Opp(In); return O; }
				const int Out = B & ~In;
				const double Cx = X0 + (Cc + 0.5) * T, Cy = Y0 + (Rr + 0.5) * T, Ex = Cx + DX(Out) * T / 2, Ey = Cy + DY(Out) * T / 2;
				O.Lit[Rr * NC + Cc] = true;
				++O.N;
				for (int I = 1; I <= 8; ++I)
				{
					const double U = I / 8.0, Q = 1 - U;
					O.Pts.push_back(FPt(Q * Q * E.first + 2 * Q * U * Cx + U * U * Ex, Q * Q * E.second + 2 * Q * U * Cy + U * U * Ey));
				}
				if (Cc == NC - 1 && Rr == R1 && Out == 2) { O.Pts.push_back(FPt(640, Ey)); O.bOk = true; return O; }
				Cc += DX(Out); Rr += DY(Out);
				In = Opp(Out);
				if (Cc < 0 || Rr < 0 || Cc >= NC || Rr >= NR) { O.X = Ex; O.Y = Ey; O.D = Out; return O; }
			}
			O.X = O.Pts[0].first; O.Y = O.Pts[0].second; O.D = 2;
			return O;
		}

		virtual double Progress() const override
		{
			if (St == EPipe::Ok) { return 0.85 + 0.15 * Fill; }
			int M = 0;
			for (const FCell& Q : Path) { if (!Tr.Lit[Q.R * NC + Q.C]) { break; } ++M; }
			return Path.empty() ? 0 : 0.85 * M / double(Path.size());
		}

		virtual void Down() override
		{
			if (St != EPipe::Idle) { return; }
			if (std::hypot(L->MX - 112, L->MY - ValveY()) < 46)
			{
				St = EPipe::Flow; Flow = 0;
				Tr = Trace();
				L->Ev(EvValve);
				L->Work(WorkHiss);
				return;
			}
			const int Cc = int(std::floor((L->MX - X0) / T)), Rr = int(std::floor((L->MY - Y0) / T));
			if (Cc < 0 || Rr < 0 || Cc >= NC || Rr >= NR) { return; }
			FTile& Q = Tiles[Rr * NC + Cc];
			Q.Rot = (Q.Rot + 1) % 4;
			const int N0 = Tr.N;
			Tr = Trace();
			L->Ev(EvTurn, Cc, Rr, Tr.bOk ? 2 : Tr.N > N0 ? 1 : 0);
			if (Tr.bOk) { L->Work(WorkClank); }
		}

		virtual void Step(double dt, bool bOn) override
		{
			const double Len = double(Tr.Pts.size());
			if (St == EPipe::Flow)
			{
				Flow += dt * 46;
				if (Flow >= Len)
				{
					Flow = Len;
					if (Tr.bOk) { St = EPipe::Ok; L->Ev(EvFlowOk); L->Work(WorkPump); }
					else { St = EPipe::Leak; Lk = 1.15; L->Miss(); L->Ev(EvLeak, Tr.X, Tr.Y); }
				}
			}
			else if (St == EPipe::Leak) { Lk -= dt; if (Lk <= 0) { St = EPipe::Drain; } }
			else if (St == EPipe::Drain) { Flow -= dt * 110; if (Flow <= 0) { Flow = 0; St = EPipe::Idle; } }
			else if (St == EPipe::Ok)
			{
				const double P = Fill;
				Fill = std::min(1.0, Fill + dt / 0.9);
				if (P < 1 && Fill >= 1 && bOn) { L->Ev(EvFull); L->Solved(); }
			}
		}

		virtual void Bot() override
		{
			if (--BotWait > 0) { return; }
			BotWait = 7;
			if (L->bDown) { L->BotUp(L->MX, L->MY); return; }
			if (!L->CanPlay() || St != EPipe::Idle) { return; }
			for (size_t I = 0; I < Path.size(); ++I)
			{
				if (Bits(Path[I].C, Path[I].R) != Need[I]) { L->BotDown(X0 + (Path[I].C + 0.5) * T, Y0 + (Path[I].R + 0.5) * T); return; }
			}
			L->BotDown(112, ValveY());
		}

	private:
		int BotWait = 0;
	};

	class FPipesView : public FTaskView
	{
	public:
		FPipesView(FView& InC, FPipesRules& InR)
			: FTaskView(InC, L"Boru", L"Boruları tıklayıp çevir, yol tamamsa soldaki vanayı aç."), Ru(InR) {}

		virtual void Init() override
		{
			for (int I = 0; I < NT; ++I) { Sp[I] = FSpin(); Sp[I].Ang = Ru.Tiles[I].Rot * Pi3 / 2; }
			Valve = Vv = Sl = Dash = Press = 0;
			Tick = FTick();
		}

		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			const double T = FPipesRules::T;
			switch (E.Id)
			{
			case EvTurn:
			{
				FSpin& Q = Sp[int(E.B) * FPipesRules::NC + int(E.A)];
				Q.Pop = 1; Q.V += 5;
				Press = 1;
				C.bump(2);
				const double X = FPipesRules::X0 + (E.A + 0.5) * T, Y = FPipesRules::Y0 + (E.B + 0.5) * T;
				C.spark(X, Y, 5, "#FFE08A");
				C.snd(ERYTaskSfx::Ratchet, 0.55, C.rr2(0.95, 1.15));
				if (E.C > 1.5)
				{
					C.text(400, 152, L"Yol tamam, vanayı aç", "#A8E4F0", 19, 1.5);
					C.ring(X, Y, RYRgba(150, 220, 255));
					C.snd(ERYTaskSfx::Click, 0.9, 1.3);
				}
				else if (E.C > 0.5) { C.ring(X, Y, RYRgba(150, 220, 255)); C.snd(ERYTaskSfx::Click, 0.45, 1.1); }
				break;
			}
			case EvValve:
				C.bump(3);
				C.text(112, Ru.ValveY() - 54, L"fışş", "#A8E4F0", 17, 0.6);
				C.snd(ERYTaskSfx::Squeak, 0.5, 0.9);
				C.snd(ERYTaskSfx::Hiss, 0.6, 1.1);
				break;
			case EvLeak:
				C.bump(11);
				C.bad(E.A, E.B - 46, L"Kaçak! Boru bağlı değil");
				C.snd(ERYTaskSfx::Hiss, 1, 0.8);
				C.snd(ERYTaskSfx::Splash, 0.9, 1);
				break;
			case EvFlowOk:
				C.bump(5);
				C.snd(ERYTaskSfx::Splash, 0.6, 0.8);
				C.snd(ERYTaskSfx::Pump, 0.6, 0.9);
				break;
			case EvFull:
				C.puff(684, 190, 10, 120, 10, RYRgba(215, 240, 250));
				C.snd(ERYTaskSfx::Hiss, 0.5, 1.4);
				break;
			default: break;
			}
		}

		virtual void Update(double dt, bool bOn) override
		{
			Press = std::max(0.0, Press - dt * 6);
			Dash += dt * 120;
			Sl *= std::pow(0.3, dt);
			for (int I = 0; I < NT; ++I)
			{
				FSpin& Q = Sp[I];
				Q.Pop = std::max(0.0, Q.Pop - dt * 4);
				double D = Ru.Tiles[I].Rot * Pi3 / 2 - Q.Ang;
				while (D < -0.6) { D += 6.28318; Q.Ang -= 6.28318; }
				Q.V += (D * 420 - Q.V * 24) * dt;
				Q.Ang += Q.V * dt;
			}
			const double Op = Ru.St == EPipe::Flow || Ru.St == EPipe::Leak || Ru.St == EPipe::Ok ? 1 : 0;
			Vv += ((Op * 5.2 - Valve) * 60 - Vv * 11) * dt;
			Valve += Vv * dt;
			const int N = Tick.Take(dt);
			if (Ru.St == EPipe::Leak)
			{
				C.bump(2.2);
				const double Dx = FPipesRules::DX(Ru.Tr.D), Dy = FPipesRules::DY(Ru.Tr.D), X = Ru.Tr.X, Y = Ru.Tr.Y;
				for (int K = 0; K < N; ++K)
				{
					for (int I = 0; I < 4; ++I)
					{
						const double Vx = Dx * C.rr2(160, 420) + C.rr2(-110, 110), Vy = Dy * C.rr2(160, 420) + C.rr2(-150, 60);
						C.drop(X, Y, Vx, Vy, C.rnd() < 0.6 ? "#5FC1E8" : "#BDEBFA", C.rr2(2, 5));
					}
					C.jet(X, Y, Dx * 190 + C.rr2(-50, 50), Dy * 190 + C.rr2(-50, 50), 12, RYRgba(190, 230, 245));
				}
			}
			else if (Ru.St == EPipe::Ok && Ru.Fill < 1) { Sl = 1; }
		}

		static void PipeShape(FRYCanvas& g, bool bBend, double W)
		{
			const double H = FPipesRules::T / 2;
			g.beginPath();
			if (bBend) { g.moveTo(0, -H); g.quadraticCurveTo(0, 0, H, 0); }
			else { g.moveTo(-H, 0); g.lineTo(H, 0); }
			g.lineWidth = W;
			g.stroke();
		}

		virtual void Draw(FRYCanvas& g) override
		{
			const double T = FPipesRules::T, t = C.time, X = FPipesRules::X0, Y = FPipesRules::Y0;
			const double yi = Y + (Ru.R0 + 0.5) * T, yo = Y + (Ru.R1 + 0.5) * T;
			const int hc = int(std::floor((C.MX - X) / T)), hr = int(std::floor((C.MY - Y) / T));
			g.lineCap = ERYCap::Butt; g.lineJoin = ERYJoin::Round;
			C.box(g, X - 14, Y - 14, T * 5 + 28, T * 3 + 28, 12, C.gr(0, Y, 0, Y + 260, {"#59646B", "#39434A"}), "#14181B", 2);
			for (const FPt& Q : {FPt(X - 6, Y - 6), FPt(X + T * 5 + 6, Y - 6), FPt(X - 6, Y + T * 3 + 6), FPt(X + T * 5 + 6, Y + T * 3 + 6)}) { C.rivet(g, Q.first, Q.second, 4); }

			// coolant tank and inlet
			C.box(g, 74, 128, 76, 332, 16, C.gr(74, 0, 150, 0, {"#1D4A5E", "#5FA6C4", "#2E6A8A", "#173848"}), "#0C1A22", 2);
			for (const double y : {170.0, 418.0}) { C.box(g, 70, y, 84, 10, 3, C.gr(70, 0, 154, 0, {"#4A5358", "#D5DCDF", "#4A5358"})); }
			C.label(g, L"SOĞUTMA", 112, 448, "#DDF0F8", 13, true);
			C.seg(g, 146, yi, X, yi, "#12181C", 34); C.seg(g, 146, yi, X, yi, "#7F8B92", 28);
			C.seg(g, 146, yi - 6, X, yi - 6, "#C9D3D8", 6); C.seg(g, 150, yi, X, yi, "#16222A", 11);

			// engine jacket (the goal) with a filling window
			C.seg(g, X + T * 5, yo, 644, yo, "#12181C", 34); C.seg(g, X + T * 5, yo, 644, yo, "#7F8B92", 28);
			C.seg(g, X + T * 5, yo - 6, 644, yo - 6, "#C9D3D8", 6); C.seg(g, X + T * 5, yo, 644, yo, "#16222A", 11);
			C.box(g, 640, 148, 88, 300, 14, C.gr(640, 0, 728, 0, {"#8E3A14", "#F08A50", "#C2531F", "#6E2A10"}), "#2A0E06", 2);
			C.label(g, L"MOTOR", 684, 176, "#FFEBD8", 15, true);
			C.box(g, 660, 192, 48, 230, 10, "#0C1216", "#E5C9B4", 2.5);
			if (Ru.Fill > 0)
			{
				g.save();
				C.rr(g, 663, 195, 42, 224, 8); g.clip();
				const double ly = 419 - 224 * C.eInOut(Ru.Fill);
				g.fillStyle = C.gr(663, 0, 705, 0, {"#2E88AE", "#8FE0F8", "#3A9AC2"});
				g.beginPath(); g.moveTo(660, 424);
				for (double x = 660; x <= 710; x += 5) { g.lineTo(x, ly + std::sin(x * 0.16 + t * 8) * (1 + Sl * 4)); }
				g.lineTo(710, 424); g.fill();
				for (int i = 0; i < 7; ++i)
				{
					const double q = std::fmod(t * 0.7 + i * 0.143, 1.0);
					C.disc(g, 668 + (i * 17) % 34, 418 - q * 224 * Ru.Fill, 1.5 + i % 3, NoPaint, "rgba(255,255,255,0.7)", 1.1);
				}
				g.restore();
				C.glow(g, 684, 310, 110, RYRgba(90, 200, 255), 0.35 * Ru.Fill);
			}
			g.fillStyle = "rgba(255,255,255,0.22)"; g.fillRect(667, 200, 6, 212);

			for (int r = 0; r < FPipesRules::NR; ++r)
			{
				for (int c = 0; c < FPipesRules::NC; ++c)
				{
					const int Ix = r * FPipesRules::NC + c;
					const bool bBend = Ru.Tiles[Ix].bBend;
					const double x = X + c * T, y = Y + r * T, s = 1 + std::sin(Sp[Ix].Pop * Pi3) * 0.07;
					const bool hv = C.L.CanPlay() && Ru.St == EPipe::Idle && hc == c && hr == r;
					C.box(g, x + 2, y + 2, T - 4, T - 4, 8, hv ? "#33414B" : "#232C33", hv ? "#F2A623" : "#11161A", hv ? 2.5 : 1.5);
					for (const FPt& k : {FPt(12, 12), FPt(T - 12, 12), FPt(12, T - 12), FPt(T - 12, T - 12)}) { C.disc(g, x + k.first, y + k.second, 2.4, "#4A555D"); }
					g.save();
					g.translate(x + T / 2, y + T / 2); g.scale(s, s); g.rotate(Sp[Ix].Ang);
					g.strokeStyle = "rgba(0,0,0,0.45)"; PipeShape(g, bBend, 36);
					g.strokeStyle = "#12181C"; PipeShape(g, bBend, 33);
					g.strokeStyle = "#76828A"; PipeShape(g, bBend, 28);
					g.strokeStyle = "#A9B5BB"; PipeShape(g, bBend, 20);
					g.strokeStyle = "#DDE5E8"; PipeShape(g, bBend, 15);
					g.strokeStyle = "#1A2730"; PipeShape(g, bBend, 11);
					for (int k = 0; k < 2; ++k)
					{
						g.save();
						g.rotate(bBend ? (k ? 0 : -Pi3 / 2) : (k ? Pi3 : 0));
						C.box(g, T / 2 - 11, -20, 10, 40, 3, C.gr(0, -20, 0, 20, {"#D5DCDF", "#8C979D", "#59646B"}), "#1B2024", 1.4);
						for (const double d : {-14.0, 14.0}) { C.disc(g, T / 2 - 6, d, 2, "#39424F"); }
						g.restore();
					}
					g.restore();
				}
			}

			// coolant running through the sight slot
			const int n = int(std::floor(Ru.Flow));
			if (n > 1)
			{
				const std::vector<FPt>& P = Ru.Tr.Pts;
				const int Cnt = std::min(n, int(P.size()));
				const auto Pa = [&]()
				{
					g.beginPath();
					g.moveTo(P[0].first, P[0].second);
					for (int i = 1; i < Cnt; ++i) { g.lineTo(P[size_t(i)].first, P[size_t(i)].second); }
				};
				g.lineCap = ERYCap::Round;
				g.save();
				g.globalCompositeOperation = ERYComp::Lighter;
				g.strokeStyle = "rgba(60,170,230,0.28)"; g.lineWidth = 26; Pa(); g.stroke();
				g.restore();
				g.strokeStyle = "#2C93C4"; g.lineWidth = 10; Pa(); g.stroke();
				g.strokeStyle = "#A8ECFF"; g.lineWidth = 4; g.setLineDash({16, 11}); g.lineDashOffset = -Dash; Pa(); g.stroke();
				g.setLineDash({}); g.lineDashOffset = 0; g.lineCap = ERYCap::Butt;
				const FPt& E = P[size_t(Cnt - 1)];
				C.glow(g, E.first, E.second, 34, RYRgba(150, 230, 255), 0.8);
			}

			// valve wheel
			const double vy = Ru.ValveY();
			const bool rd = Ru.Tr.bOk && Ru.St == EPipe::Idle;
			C.seg(g, 112, vy, 112, yi, "#3A444B", 16); C.seg(g, 112, yi, 150, yi, "#3A444B", 16);
			if (rd) { C.glow(g, 112, vy, 84, RYRgba(120, 230, 255), 0.55 + 0.25 * std::sin(t * 7)); }
			g.save();
			g.translate(112, vy); g.rotate(Valve);
			C.disc(g, 0, 3, 30, NoPaint, "#0E2430", 12);
			C.disc(g, 0, 0, 30, NoPaint, rd ? "#5CC46C" : "#E0662A", 9);
			for (int k = 0; k < 4; ++k) { C.seg(g, 0, 0, std::cos(k * 1.571) * 28, std::sin(k * 1.571) * 28, rd ? "#4FA65A" : "#C2531F", 7); }
			g.restore();
			C.disc(g, 112, vy, 30, NoPaint, "rgba(255,255,255,0.2)", 2);
			C.rivet(g, 112, vy, 8);
		}

		virtual void Cursor(FRYCanvas& g) override { C.drawHand(g, C.HX, C.HY, std::max(Press, C.btn ? 1.0 : 0.0)); }

	private:
		static constexpr int NT = FPipesRules::NC * FPipesRules::NR;
		struct FSpin { double Ang = 0, V = 0, Pop = 0; };
		FPipesRules& Ru;
		FSpin Sp[NT];
		double Valve = 0, Vv = 0, Sl = 0, Dash = 0, Press = 0;
		FTick Tick;
	};

	// =================================================================================================================
	// TASK 2: tape the leaks. Quick swipe across the crack. Mistake: tape that misses or runs along the crack peels off.
	// =================================================================================================================

	enum ETapeEvent
	{
		EvCrack = EvTask, // A, B = a new crack
		EvPatch,          // A, B = the crack that is shut now
		EvPeel,           // the strip in Off falls; A = 0 nothing there, 1 it missed the crack, 2 along the crack
		EvBlow            // the pressure is gone: the strips in Off blow off
	};

	struct FStrip
	{
		double X0 = 0, Y0 = 0, X1 = 0, Y1 = 0, T = 0, Sd = 0; // ends, age, the wrinkles' own number
		int Leak = -1;                                        // the crack under it
		double VX = 0, VY = 0, VR = 0, R = 0;                 // when it flies (view only)
	};

	class FTapeRules : public FTaskRules
	{
	public:
		static constexpr int Total = 7;
		struct FLeak { double X = 0, Y = 0, A = 0, S = 1, T = 0; bool bShut = false; };

		std::vector<FPt> Spots;
		std::vector<FLeak> Lk;
		std::vector<FStrip> Pt, Off; // Off: what the last EvPeel / EvBlow threw away
		double Next = 0.35, P = 1, X0 = 0, Y0 = 0;
		int N = 0, Ok = 0;
		bool bHeld = false;

		virtual void Init() override
		{
			Spots = {{176, 250}, {300, 222}, {430, 262}, {566, 230}, {650, 310}, {224, 372}, {352, 350}, {492, 372}, {612, 400}, {290, 296}};
			for (int I = int(Spots.size()) - 1; I > 0; --I) { std::swap(Spots[size_t(I)], Spots[size_t(L->Rand().Int(0, I))]); }
			Lk.clear(); Pt.clear(); Off.clear();
			Next = 0.35; N = 0; P = 1; bHeld = false; X0 = 0; Y0 = 0; Ok = 0;
			BotWait = 0;
		}

		virtual double Progress() const override { return double(Ok) / Total; }
		virtual void Down() override { bHeld = true; X0 = L->MX; Y0 = L->MY; }
		int NumOpen() const { int K = 0; for (const FLeak& Q : Lk) { K += Q.bShut ? 0 : 1; } return K; }

		/** The strip's other end for a hand at Mx, My (the tape is 230 long); returns its length */
		double End(double Mx, double My, double& OutX, double& OutY) const
		{
			const double M = 230;
			double Dx = Mx - X0, Dy = My - Y0;
			const double D = std::hypot(Dx, Dy);
			if (D > M) { Dx *= M / D; Dy *= M / D; }
			OutX = X0 + Dx; OutY = Y0 + Dy;
			return std::min(D, M);
		}

		virtual void Up() override
		{
			if (!bHeld) { return; }
			bHeld = false;
			FStrip S;
			S.X0 = X0; S.Y0 = Y0;
			const double Len = End(L->MX, L->MY, S.X1, S.Y1);
			if (Len < 26) { return; }
			const double Ux = (S.X1 - X0) / Len, Uy = (S.Y1 - Y0) / Len;
			int Hit = -1, Why = 0;
			for (int I = 0; I < int(Lk.size()); ++I)
			{
				const FLeak& Q = Lk[size_t(I)];
				if (Q.bShut) { continue; }
				const double Px = Q.X - X0, Py = Q.Y - Y0, Al = Px * Ux + Py * Uy, Dist = std::fabs(Px * Uy - Py * Ux);
				if (Al < -20 || Al > Len + 20 || Dist > 30) { continue; }
				const double Cr = std::fabs(std::cos(Q.A) * Uy - std::sin(Q.A) * Ux);
				if (Dist > 17 || Al < 20 || Al > Len - 20) { if (!Why) { Why = 1; } continue; }
				if (Cr < 0.5) { Why = 2; continue; }
				Hit = I;
				break;
			}
			S.Sd = std::fmod(std::fabs(S.X0 * 0.37 + S.Y0 * 0.71 + S.X1 * 0.13), 9.0); // looks only: no random number spent
			if (Hit >= 0)
			{
				FLeak& Q = Lk[size_t(Hit)];
				Q.bShut = true;
				S.Leak = Hit;
				Pt.push_back(S);
				++Ok;
				L->Stop(0.035);
				L->Ev(EvPatch, Q.X, Q.Y);
				L->Work(WorkClank);
				if (Next > 0.45) { Next = 0.45; }
			}
			else
			{
				Off.assign(1, S);
				if (Why) { L->Miss(); P = std::max(0.02, P - 0.05); }
				L->Ev(EvPeel, Why);
			}
		}

		virtual void Step(double dt, bool bOn) override
		{
			for (FStrip& S : Pt) { S.T += dt; }
			const int Op = NumOpen();
			for (FLeak& Q : Lk) { if (!Q.bShut) { Q.T += dt; } }
			if (!bOn) { return; }
			P = FView::clamp(P + (Op ? -0.062 * Op : 0.07) * dt, 0, 1);
			if (N < Total)
			{
				Next -= dt;
				if (Next <= 0 && Op < 3)
				{
					const FPt& S = Spots[size_t(N) % Spots.size()];
					FLeak Q;
					Q.X = S.first; Q.Y = S.second;
					Q.A = L->Rand().Range(0, Pi3);
					Q.S = L->Rand().Unit() < 0.5 ? 1 : -1;
					Lk.push_back(Q);
					++N;
					Next = 1.5;
					L->Ev(EvCrack, Q.X, Q.Y);
					L->Work(WorkHiss);
				}
			}
			if (P <= 0) // pressure is gone: the newest patches blow off again
			{
				P = 0.6;
				L->Stop(0.06);
				L->Miss();
				const size_t From = Pt.size() > 2 ? Pt.size() - 2 : 0;
				Off.assign(Pt.begin() + std::ptrdiff_t(From), Pt.end());
				Pt.resize(From);
				for (const FStrip& S : Off)
				{
					FLeak& Q = Lk[size_t(S.Leak)];
					Q.bShut = false; Q.T = 0;
					--Ok;
				}
				L->Ev(EvBlow);
			}
			if (N >= Total && NumOpen() == 0) { bHeld = false; L->Solved(); }
		}

		virtual void Bot() override
		{
			if (--BotWait > 0) { return; }
			BotWait = 6;
			if (L->bDown)
			{
				if (!bBotAimed) { bBotAimed = true; L->BotAim(BotX, BotY); }
				else { L->BotUp(BotX, BotY); BotWait = 10; }
				return;
			}
			if (!L->CanPlay()) { return; }
			for (const FLeak& Q : Lk)
			{
				if (Q.bShut || Q.T < 0.25) { continue; }
				const double Dx = -std::sin(Q.A) * 60, Dy = std::cos(Q.A) * 60; // across the crack
				BotX = Q.X + Dx; BotY = Q.Y + Dy;
				bBotAimed = false;
				L->BotDown(Q.X - Dx, Q.Y - Dy);
				return;
			}
		}

	private:
		int BotWait = 0;
		bool bBotAimed = false;
		double BotX = 0, BotY = 0;
	};

	class FTapeView : public FTaskView
	{
	public:
		FTapeView(FView& InC, FTapeRules& InR)
			: FTaskView(InC, L"Bant", L"Basılı tutup bandı çatlağın üstünden çapraz geçir, bırak. Çabuk ol!"), Ru(InR)
		{
			// the concept's C.scr (its scratches on the plate, also drawn on the tank): the same numbers from the same seed
			uint64_t Seed = 424242;
			const auto Rn = [&Seed]() { Seed = (Seed * 1664525ull + 1013904223ull) % 4294967296ull; return double(Seed) / 4294967296.0; };
			for (int I = 0; I < 40; ++I)
			{
				FScr S;
				S.X = 50 + Rn() * 700; S.Y = 94 + Rn() * 430; S.Len = 8 + Rn() * 40; S.A = -0.5 + Rn() * 1.0; S.W = 0.5 + Rn() * 1.1;
				Rn();
				Scr.push_back(S);
			}
		}

		virtual void Init() override { Fly.clear(); Nd = 1; Nv = 0; HissT = 0; Tick = FTick(); }

		virtual void Down() override { C.snd(ERYTaskSfx::Rustle, 0.5, 1.2); }

		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			switch (E.Id)
			{
			case EvCrack:
				C.bump(7);
				C.spark(E.A, E.B, 12, "#FFF2D0");
				C.puff(E.A, E.B, 6, 150, 9);
				C.text(E.A, E.B - 36, L"tıss", "#E9E2D2", 17, 0.6);
				C.snd(ERYTaskSfx::Crack, 0.8, C.rr2(0.9, 1.1));
				C.snd(ERYTaskSfx::Hiss, 0.7, 1.2);
				break;
			case EvPatch:
				C.bump(5);
				C.ring(E.A, E.B, RYRgba(225, 235, 240));
				C.puff(E.A, E.B, 6, 120, 8);
				C.text(E.A, E.B - 34, L"şap!", "#A8F0B0", 21, 0.6);
				C.snd(ERYTaskSfx::Thud, 0.7, 1.5);
				C.snd(ERYTaskSfx::Rustle, 0.6, 0.9);
				break;
			case EvPeel:
				for (const FStrip& S : Ru.Off)
				{
					FStrip F = S;
					F.VX = C.rr2(-60, 60); F.VY = -130; F.VR = C.rr2(-5, 5); F.R = 0; F.T = 0;
					Fly.push_back(F);
					if (E.A > 0)
					{
						C.bump(6);
						C.bad((S.X0 + S.X1) / 2, (S.Y0 + S.Y1) / 2 - 40, E.A > 1.5 ? L"Çatlak boyunca tutmaz, çapraz çek!" : L"Çatlağı kapatmadı!");
					}
				}
				C.snd(ERYTaskSfx::Rustle, 0.8, 0.7);
				break;
			case EvBlow:
				C.bump(14);
				C.bad(400, 220, L"Basınç bitti! Bantlar attı");
				for (const FStrip& S : Ru.Off)
				{
					FStrip F = S;
					F.VX = C.rr2(-160, 160); F.VY = -280; F.VR = 8; F.R = 0; F.T = 0;
					Fly.push_back(F);
					const FTapeRules::FLeak& Q = Ru.Lk[size_t(S.Leak)];
					C.puff(Q.X, Q.Y, 12, 220, 12);
				}
				C.snd(ERYTaskSfx::Hiss, 1, 0.7);
				C.snd(ERYTaskSfx::Crack, 1, 0.7);
				break;
			default: break;
			}
		}

		virtual void Update(double dt, bool bOn) override
		{
			for (size_t I = Fly.size(); I-- > 0;)
			{
				FStrip& F = Fly[I];
				F.T += dt;
				F.VY += 500 * dt;
				F.X0 += F.VX * dt; F.X1 += F.VX * dt;
				F.Y0 += F.VY * dt; F.Y1 += F.VY * dt;
				F.R += F.VR * dt;
				if (F.T > 1.1) { Fly.erase(Fly.begin() + std::ptrdiff_t(I)); }
			}
			Nv += ((Ru.P - Nd) * 120 - Nv * 12) * dt;
			Nd += Nv * dt;
			const int Frames = Tick.Take(dt);
			int Open = 0;
			for (const FTapeRules::FLeak& Q : Ru.Lk)
			{
				if (Q.bShut) { continue; }
				++Open;
				const double A = Q.A + Pi3 / 2 * Q.S;
				for (int K = 0; K < Frames; ++K)
				{
					if (C.rnd() < 0.75)
					{
						const double Vx = std::cos(A) * C.rr2(150, 330) + C.rr2(-35, 35), Vy = std::sin(A) * C.rr2(150, 330) + C.rr2(-35, 35);
						C.jet(Q.X, Q.Y, Vx, Vy, C.rr2(5, 11));
					}
					if (C.rnd() < 0.3)
					{
						const double Vx = std::cos(A) * 190 + C.rr2(-60, 60), Vy = std::sin(A) * 190 + C.rr2(-60, 60);
						C.drop(Q.X, Q.Y, Vx, Vy, "#F2A83A", C.rr2(2, 4));
					}
				}
			}
			HissT -= dt;
			if (Open && HissT <= 0) { HissT = 0.55; C.snd(ERYTaskSfx::Hiss, 0.14 + 0.08 * Open, 1.35); }
		}

		/** Duct tape with torn ends, threads and wrinkles; W = width, Al = how flat it lies */
		static void Strip(FRYCanvas& g, const FStrip& p, double W, double Al)
		{
			const double dx = p.X1 - p.X0, dy = p.Y1 - p.Y0, h = W / 2;
			double Len = std::hypot(dx, dy);
			if (Len <= 0) { Len = 1; }
			const double hl = Len / 2;
			g.save();
			g.translate((p.X0 + p.X1) / 2, (p.Y0 + p.Y1) / 2);
			g.rotate(std::atan2(dy, dx) + p.R);
			const auto Sh = [&]()
			{
				g.beginPath(); g.moveTo(-hl, -h); g.lineTo(hl, -h);
				for (int i = 0; i <= 4; ++i) { g.lineTo(hl + (i % 2 ? 5 : 0), -h + i * W / 4); }
				g.lineTo(-hl, h);
				for (int i = 4; i >= 0; --i) { g.lineTo(-hl - (i % 2 ? 5 : 0), -h + i * W / 4); }
				g.closePath();
			};
			g.save(); g.translate(2, 4 + (1 - Al) * 9); Sh(); g.fillStyle = "rgba(0,0,0,0.35)"; g.fill(); g.restore();
			Sh(); g.fillStyle = FView::gr(0, -h, 0, h, {"#DDE3E6", "#AEB8BD", "#8A959B"}); g.fill();
			g.strokeStyle = "rgba(30,38,44,0.55)"; g.lineWidth = 1.3; g.stroke();
			g.save();
			Sh(); g.clip();
			for (double x = -hl; x < hl; x += 5) { FView::seg(g, x, -h, x, h, "rgba(60,72,80,0.16)", 1); }
			for (double y = -h + 4; y < h; y += 5) { FView::seg(g, -hl, y, hl, y, "rgba(255,255,255,0.2)", 1); }
			for (int i = 0; i < 4; ++i)
			{
				const double x = -hl + Len * (0.18 + 0.21 * i), Wr = 7 * std::sin(p.Sd + i * 3);
				FView::seg(g, x, -h, x + Wr, h, "rgba(50,60,68,0.4)", 1.6);
				FView::seg(g, x + 2, -h, x + 2 + Wr, h, "rgba(255,255,255,0.5)", 1.2);
			}
			g.restore();
			g.restore();
		}

		virtual void Draw(FRYCanvas& g) override
		{
			const double t = C.time, sh = Ru.P < 0.35 ? std::sin(t * 60) * 1.3 : 0;
			g.lineCap = ERYCap::Butt; g.lineJoin = ERYJoin::Round;

			// pressure gauge bar
			C.box(g, 236, 122, 328, 44, 12, "#1A2027", "#3A4452", 1.8);
			C.label(g, L"BASINÇ", 284, 150, "#C9C2B2", 14, true);
			C.box(g, 326, 134, 222, 20, 10, "#0C1013", "#39434F", 1.5);
			const double pw = 216 * C.clamp(Nd, 0.03, 1);
			const char* Col = Ru.P < 0.35 ? (std::sin(t * 12) > 0 ? "#E8402E" : "#8E241A") : (Ru.P < 0.65 ? "#F2A623" : "#4FCB63");
			C.box(g, 329, 137, pw, 14, 7, Col);
			C.box(g, 332, 139, std::max(0.0, pw - 6), 4, 2, "rgba(255,255,255,0.35)");
			for (int i = 0; i < FTapeRules::Total; ++i) { C.disc(g, 596 + i * 18, 144, 6, i < Ru.Ok ? "#4FCB63" : "#232A34", "#3A4452", 1.5); }

			g.save();
			g.translate(sh, 0);
			for (const double x : {190.0, 610.0})
			{
				C.poly(g, {FPt(x - 42, 500), FPt(x + 42, 500), FPt(x + 30, 430), FPt(x - 30, 430)}, C.gr(0, 430, 0, 500, {"#59646B", "#262D31"}), "#12161A", 2);
			}

			// fuel tank
			C.box(g, 92, 196, 630, 262, 92, "rgba(0,0,0,0.45)");
			g.save();
			C.rr(g, 84, 186, 632, 262, 92);
			g.fillStyle = C.gr(0, 186, 0, 448, {"#B34A1C", "#FFB07C", "#F08040", "#D0581F", "#7A2A0E"}); g.fill();
			g.strokeStyle = "#3A1206"; g.lineWidth = 2.5; g.stroke();
			g.clip();
			for (const double x : {188.0, 400.0, 612.0})
			{
				g.fillStyle = C.gr(0, 186, 0, 448, {"#59646B", "#F2F6F7", "#AEB8BD", "#3E474D"}); g.fillRect(x - 11, 180, 22, 280);
				C.seg(g, x - 11, 186, x - 11, 448, "rgba(0,0,0,0.5)", 1.5); C.seg(g, x + 11, 186, x + 11, 448, "rgba(0,0,0,0.5)", 1.5);
				for (int i = 0; i < 6; ++i) { C.rivet(g, x, 206 + i * 44, 3.4); }
			}
			g.fillStyle = "rgba(252,224,140,0.92)"; g.fillRect(84, 300, 632, 34);
			g.fillStyle = "rgba(0,0,0,0.12)"; g.fillRect(84, 326, 632, 8);
			C.label(g, L"YAKIT", 294, 326, "#7A2A0E", 26, true);
			C.label(g, L"TANK 1", 506, 326, "#7A2A0E", 26, true);
			g.fillStyle = "rgba(255,255,255,0.25)"; g.beginPath(); g.ellipse(400, 214, 290, 12, 0, 0, 6.283); g.fill();
			for (const FScr& s : Scr)
			{
				if (s.Y > 190) { C.seg(g, s.X, s.Y, s.X + std::cos(s.A) * s.Len, s.Y + std::sin(s.A) * s.Len, "rgba(80,24,8,0.3)", s.W); }
			}
			g.restore();
			C.box(g, 372, 168, 56, 24, 5, C.gr(372, 0, 428, 0, {"#4A5358", "#D5DCDF", "#4A5358"}), "#14181B", 1.5);

			// cracks
			for (const FTapeRules::FLeak& l : Ru.Lk)
			{
				const double k = std::min(1.0, l.T * 9 + (l.bShut ? 1 : 0));
				g.save();
				g.translate(l.X, l.Y); g.rotate(l.A);
				for (int w = 0; w < 2; ++w)
				{
					g.strokeStyle = w ? "#180804" : "rgba(60,18,6,0.5)"; g.lineWidth = w ? 4.5 : 9; g.lineJoin = ERYJoin::Miter;
					g.beginPath(); g.moveTo(-25 * k, 2); g.lineTo(-14 * k, -5); g.lineTo(-5 * k, 4); g.lineTo(5 * k, -4); g.lineTo(14 * k, 5); g.lineTo(25 * k, -2); g.stroke();
				}
				g.lineJoin = ERYJoin::Round;
				g.restore();
				if (l.bShut) { continue; }
				C.glow(g, l.X, l.Y, 44, RYRgba(255, 240, 210), 0.4 + 0.15 * std::sin(t * 30));
				if (l.T > 2.2) { C.disc(g, l.X, l.Y, 34 + std::sin(t * 10) * 3, NoPaint, "rgba(255,90,60,0.8)", 3); }
				else if (Ru.N < 3 && C.L.CanPlay())
				{
					// the way to swipe, shown for the first cracks
					const double q = std::fmod(t * 1.1, 1.0), n = l.A + Pi3 / 2, cx = std::cos(n), cy = std::sin(n);
					g.globalAlpha = 1 - q; g.setLineDash({7, 6});
					C.seg(g, l.X - cx * 60, l.Y - cy * 60, l.X + cx * (-60 + 120 * q), l.Y + cy * (-60 + 120 * q), "#FFF6DC", 3.5);
					g.setLineDash({}); g.globalAlpha = 1;
				}
			}
			for (const FStrip& p : Ru.Pt)
			{
				const double k = std::min(1.0, p.T / 0.22), s = 1 + (1 - C.eBack(k)) * 0.5;
				Strip(g, p, 30 * s, k);
				const double w = std::sin(t * 22 + p.Sd) * 1.2;
				const FTapeRules::FLeak& l = Ru.Lk[size_t(p.Leak)];
				C.oval(g, l.X, l.Y + w * 0.3, 11, 7, "rgba(255,255,255,0.22)");
			}
			g.restore();
			for (const FStrip& f : Fly) { g.globalAlpha = C.clamp(2 - f.T * 2, 0, 1); Strip(g, f, 27, 0); g.globalAlpha = 1; }
			if (Ru.bHeld)
			{
				FStrip S;
				const double Len = Ru.End(C.MX, C.MY, S.X1, S.Y1);
				if (Len > 6)
				{
					S.X0 = Ru.X0; S.Y0 = Ru.Y0; S.Y1 += std::sin(t * 40) * 1.2; S.Sd = 2;
					Strip(g, S, 28 - std::min(5.0, Len * 0.02), 0.3);
				}
			}
		}

		/** The tape roll in the fist, unrolls while pulling */
		virtual void Cursor(FRYCanvas& g) override
		{
			double x = C.HX, y = C.HY, sp = C.HVX * 0.0015;
			if (Ru.bHeld) { sp = Ru.End(C.MX, C.MY, x, y) * 0.05; }
			const double r = 25 - Ru.Ok * 0.9;
			g.save();
			g.translate(x + 16, y + 15);
			C.disc(g, 4, 7, r, "rgba(0,0,0,0.3)");
			g.rotate(sp);
			C.disc(g, 0, 0, r, C.gr(-r, -r, r, r, {"#E9EEF0", "#A5AFB4", "#6E7A80"}), "#2A3136", 1.8);
			for (int i = 1; i < 4; ++i) { C.disc(g, 0, 0, r - i * 3, NoPaint, "rgba(50,60,68,0.35)", 1); }
			C.disc(g, 0, 0, 12, "#B08560", "#5A3B26", 2.5);
			C.disc(g, 0, 0, 8.5, "#1A1410");
			C.seg(g, 0, -r + 2, 0, -13, "rgba(255,255,255,0.7)", 2.5);
			g.restore();
			C.drawFist(g, x + 40, y + 34, 0.4);
		}

	private:
		struct FScr { double X = 0, Y = 0, Len = 0, A = 0, W = 1; };
		FTapeRules& Ru;
		std::vector<FScr> Scr;
		std::vector<FStrip> Fly;
		double Nd = 1, Nv = 0, HissT = 0;
		FTick Tick;
	};

	// =================================================================================================================
	// TASK 3: fuel. Hold to pump, release in the green. Mistake: too much pressure blows the relief vent.
	// =================================================================================================================

	enum EFuelEvent
	{
		EvStroke = EvTask, // the pump turns round; A = 1 at the bottom, 0 at the top
		EvBurst,           // too much pressure
		EvLock,            // let go in the green
		EvOff,             // let go outside it; A = 0 too low, 1 past the green
		EvSwap             // the second tank is next
	};

	class FFuelRules : public FTaskRules
	{
	public:
		static constexpr double PMax = 0.93;
		int N = 0;                        // which tank
		double G0 = 0.66, G1 = 0.8;       // the green band
		double Press = 0, Sph = 0, Swap = 0, Burst = 0, Wheel = 0; // pressure, pump phase, timers, the valve wheel
		bool bPumping = false, bLocked = false;

		void Band(int In) { N = In; G0 = In ? 0.46 : 0.66; G1 = In ? 0.57 : 0.8; }

		virtual void Init() override
		{
			Band(0);
			Press = Sph = Swap = Burst = Wheel = 0;
			bPumping = bLocked = false;
			BotWait = 0;
		}

		virtual double Progress() const override { return (N + (bLocked ? 1 : FView::clamp(Press / G0, 0, 1) * 0.9)) / 2; }
		virtual void Down() override { if (!bLocked && Burst <= 0 && Swap <= 0) { bPumping = true; } }

		virtual void Up() override
		{
			if (!bPumping) { return; }
			bPumping = false;
			if (Press >= G0 && Press <= G1) { bLocked = true; L->Stop(0.05); L->Ev(EvLock); L->Work(WorkClank); }
			else if (Press > 0.05) { L->Ev(EvOff, Press < G0 ? 0 : 1); }
		}

		virtual void Step(double dt, bool bOn) override
		{
			if (bOn && bPumping)
			{
				const double Pf = std::fmod(Sph, 1.0);
				Sph += dt * 2.3;
				const double Fr = std::fmod(Sph, 1.0);
				if (Fr < 0.5) { Press += dt * 2.3 * 2 * 0.062 * (1 + Press * 0.5); }
				if (Fr < Pf) { L->Ev(EvStroke, 0); L->Work(WorkPump); }
				else if (Pf < 0.5 && Fr >= 0.5) { L->Ev(EvStroke, 1); }
				if (Press > PMax) { bPumping = false; Burst = 1.25; L->Stop(0.07); L->Miss(); L->Ev(EvBurst); L->Work(WorkHiss); }
			}
			else { Sph = 0; }
			if (Burst > 0) { Burst -= dt; Press = std::max(0.0, Press - dt * 1.1); }
			else if (bOn && !bPumping && !bLocked) { Press = std::max(0.0, Press - dt * 0.035); }
			Press = FView::clamp(Press, 0, 1);
			if (bLocked)
			{
				Wheel += (Pi3 * 3 - Wheel) * std::min(1.0, dt * 4.5);
				if (bOn && Wheel > Pi3 * 2.7)
				{
					if (N == 0) { bLocked = false; Swap = 1; Band(1); L->Ev(EvSwap); }
					else { L->Solved(); }
				}
			}
			else { Wheel *= std::pow(0.02, dt); }
			if (Swap > 0) { Swap -= dt; Press = std::max(0.0, Press - dt * 1.1); }
		}

		virtual void Bot() override
		{
			if (bPumping) { if (Press >= (G0 + G1) / 2) { L->BotUp(168, 240); BotWait = 10; } return; }
			if (--BotWait > 0) { return; }
			BotWait = 10;
			if (L->bDown) { L->BotUp(168, 240); }
			else if (L->CanPlay() && !bLocked && Burst <= 0 && Swap <= 0) { L->BotDown(168, 240); }
		}

	private:
		int BotWait = 0;
	};

	class FFuelView : public FTaskView
	{
	public:
		FFuelView(FView& InC, FFuelRules& InR)
			: FTaskView(InC, L"Yakıt", L"Basılı tutup pompala, ibre yeşildeyken bırak. İki tank var."), Ru(InR) {}

		virtual void Init() override
		{
			Needle = Nv = Level = Lv = Slosh = Stroke = Flow = 0;
			FlashStep = -1000;
			Bub.clear();
			Tick = FTick();
		}

		virtual void OnEvent(const FRYTaskEvent& E) override
		{
			switch (E.Id)
			{
			case EvStroke:
				Slosh = std::min(1.6, Slosh + 0.45);
				Nv += 1.6;
				C.bump(1.6);
				if (E.A > 0.5) { C.snd(ERYTaskSfx::Squeak, 0.18, 0.8 + Ru.Press * 0.4); }
				else { C.snd(ERYTaskSfx::Pump, 0.6, 0.85 + Ru.Press * 0.5); }
				break;
			case EvBurst:
				C.bump(15);
				FlashStep = C.L.StepIndex;
				Nv = 9;
				C.bad(390, 428, L"Tısss! Fazla basınç");
				C.snd(ERYTaskSfx::Hiss, 1, 0.8);
				C.snd(ERYTaskSfx::Crack, 0.8, 0.8);
				break;
			case EvLock:
				C.bump(5);
				C.ring(390, 290);
				C.spark(390, 436, 14, "#A8F0B0");
				C.text(390, 176, L"kilitlendi", "#A8F0B0", 22, 1.1);
				C.snd(ERYTaskSfx::Click, 1, 0.9);
				C.snd(ERYTaskSfx::Ratchet, 0.7, 0.8);
				break;
			case EvOff:
				C.text(390, 176, E.A < 0.5 ? L"basınç düşük" : L"yeşili geçti", "#E9C98A", 18, 0.8);
				C.snd(ERYTaskSfx::Thud, 0.35, 1.2);
				break;
			case EvSwap:
				C.text(390, 176, L"sıra 2. tankta", "#E9C98A", 20, 1.1);
				C.snd(ERYTaskSfx::Splash, 0.5, 0.8);
				break;
			default: break;
			}
		}

		virtual void Update(double dt, bool bOn) override
		{
			const int Frames = Tick.Take(dt);
			const bool bPump = bOn && Ru.bPumping;
			if (bPump)
			{
				const double Fr = std::fmod(Ru.Sph, 1.0);
				Stroke = Fr < 0.5 ? C.eInOut(Fr * 2) : 1 - C.eInOut((Fr - 0.5) * 2);
				if (Fr < 0.5) { Flow += dt * 190; }
				for (int K = 0; K < Frames; ++K)
				{
					if (C.rnd() < 0.4) { AddBubble(C.rr2(1.2, 4.4), C.rr2(40, 110)); }
				}
			}
			else { Stroke += (0 - Stroke) * std::min(1.0, dt * 6); }
			if (Ru.Burst > 0)
			{
				for (int I = 0; I < Frames * (Ru.Burst > 0.35 ? 4 : 1); ++I)
				{
					const double Sd = C.rnd() < 0.5 ? -1 : 1, Vx = Sd * C.rr2(160, 420), Vy = C.rr2(-170, -50);
					C.jet(390 + Sd * 12, 176, Vx, Vy, C.rr2(10, 26));
				}
			}
			const double Tg = Ru.Press + (Ru.bPumping ? std::sin(C.time * 47) * 0.006 : 0);
			Nv += ((Tg - Needle) * 190 - Nv * 11) * dt;
			Needle = C.clamp(Needle + Nv * dt, -0.02, 1.04);
			Lv += ((Ru.Press - Level) * 42 - Lv * 7) * dt;
			Level = C.clamp(Level + Lv * dt, 0, 1);
			Slosh *= std::pow(0.28, dt);
			const double Top = 456 - Level * 270;
			for (size_t J = Bub.size(); J-- > 0;)
			{
				FBub& B = Bub[J];
				B.Y -= B.V * dt;
				B.X += std::sin(C.time * 6 + B.Ph) * 12 * dt;
				if (B.Y < Top + 3) { Bub.erase(Bub.begin() + std::ptrdiff_t(J)); }
			}
			if (Level > 0.08 && C.rnd() < dt * 2) { AddBubble(C.rr2(1, 3), C.rr2(30, 60)); }
			if (Ru.Swap > 0)
			{
				Flow += dt * 260;
				if (Ru.Press > 0.05) { Slosh = std::min(1.0, Slosh + dt * 2); }
			}
		}

		void Pipe(FRYCanvas& g, std::initializer_list<FPt> Pts, double W) const
		{
			const auto Path = [&]()
			{
				g.beginPath();
				bool bFirst = true;
				for (const FPt& p : Pts) { if (bFirst) { g.moveTo(p.first, p.second); } else { g.lineTo(p.first, p.second); } bFirst = false; }
				g.stroke();
			};
			g.strokeStyle = "#1A2025"; g.lineWidth = W + 4; Path();
			g.strokeStyle = "#6D777C"; g.lineWidth = W; Path();
			g.strokeStyle = "#AEB8BC"; g.lineWidth = W * 0.35; g.save(); g.translate(-1.5, -2); Path(); g.restore();
			if (Level > 0.01 || Ru.bPumping)
			{
				g.strokeStyle = "rgba(242,150,35,0.9)"; g.lineWidth = 3.4; g.setLineDash({12, 9}); g.lineDashOffset = -Flow; Path();
				g.setLineDash({}); g.lineDashOffset = 0;
			}
		}

		virtual void Draw(FRYCanvas& g) override
		{
			const double t = C.time;
			g.lineCap = ERYCap::Butt; g.lineJoin = ERYJoin::Round;
			Pipe(g, {FPt(168, 468), FPt(390, 468), FPt(390, 380)}, 15);
			Pipe(g, {FPt(390, 468), FPt(620, 468)}, 15);
			for (const double x : {230.0, 330.0, 480.0, 560.0}) { C.box(g, x - 6, 455, 12, 26, 3, "#4A5358", "rgba(0,0,0,0.4)", 1); }

			// hand pump
			const double hy = 212 + Stroke * 74;
			g.fillStyle = C.gr(162, 0, 174, 0, {"#6D777C", "#F2F6F7", "#5A6368"}); g.fillRect(162, hy, 12, 330 - hy);
			C.box(g, 134, 318, 68, 158, 8, C.gr(134, 0, 202, 0, {"#7E2A14", "#E0662A", "#F7A070", "#B24A1E", "#7E2A14"}), "rgba(0,0,0,0.5)", 1.5);
			C.box(g, 128, 310, 80, 16, 5, "#4A5358", "rgba(0,0,0,0.5)", 1.5);
			C.box(g, 122, 470, 92, 18, 5, "#4A5358", "rgba(0,0,0,0.5)", 1.5);
			C.hazard(g, 136, 396, 64, 14, 9);
			C.label(g, L"YAKIT", 168, 372, "rgba(255,245,230,0.9)", 15, true);
			C.box(g, 116, hy - 14, 104, 22, 11, "#15191C");
			C.box(g, 118, hy - 13, 100, 11, 5.5, "#39434A");
			for (int k = 0; k < 5; ++k) { for (const double b : {124.0, 186.0}) { C.seg(g, b + k * 6, hy - 12, b + k * 6, hy + 6, "rgba(0,0,0,0.5)", 1.5); } }

			// gauge with the relief vent on top
			const double gx = 390, gy = 290, Rd = 98;
			const auto A = [](double p) { return Pi3 * (0.75 + 1.5 * p); };
			C.box(g, 378, 168, 24, 36, 4, "#4A5358");
			g.fillStyle = "#2E363B"; g.fillRect(366, 168, 48, 9);
			C.disc(g, gx + 4, gy + 7, Rd + 2, "rgba(0,0,0,0.45)");
			C.disc(g, gx, gy, Rd, C.gr(gx - Rd, gy - Rd, gx + Rd, gy + Rd, {"#EDF2F3", "#8C969B", "#B9C2C6", "#4C565B"}));
			C.disc(g, gx, gy, Rd - 13, C.radial(gx - 20, gy - 26, 8, gx, gy, Rd, {{0, "#FBF5E6"}, {1, "#D2C7AD"}}), "rgba(0,0,0,0.4)", 2);
			const auto Arc = [&](double p0, double p1, const char* Col, double w)
			{
				g.strokeStyle = Col; g.lineWidth = w;
				g.beginPath(); g.arc(gx, gy, Rd - 25, A(p0), A(p1)); g.stroke();
			};
			Arc(0, Ru.G0, "rgba(80,90,96,0.45)", 8);
			Arc(Ru.G0, Ru.G1, Ru.bLocked ? "#37C653" : "#3FA34D", 14 + (Ru.bPumping ? std::sin(t * 8) * 1.5 : 0));
			Arc(Ru.G1, FFuelRules::PMax, "#E8A52C", 8);
			Arc(FFuelRules::PMax, 1, "#C4331F", 12);
			for (int i = 0; i <= 20; ++i)
			{
				const double a = A(i / 20.0), l = i % 5 ? 6 : 12;
				C.seg(g, gx + std::cos(a) * (Rd - 17), gy + std::sin(a) * (Rd - 17), gx + std::cos(a) * (Rd - 17 - l), gy + std::sin(a) * (Rd - 17 - l), "#2A2E31", i % 5 ? 1.2 : 2.4);
			}
			C.label(g, L"BAR", gx, gy + 36, "#3A3F42", 13, true);
			wchar_t Num[32];
			std::swprintf(Num, 32, L"%.1f", Needle * 10);
			std::wstring NumS = Num;
			std::replace(NumS.begin(), NumS.end(), L'.', L',');
			C.label(g, NumS, gx, gy + 56, "#3A3F42", 17, true);
			const double na = A(Needle);
			for (const int s : {1, 0})
			{
				g.save();
				g.translate(gx + s * 2, gy + s * 4); g.rotate(na);
				C.poly(g, {FPt(-20, -5), FPt(Rd - 24, 0), FPt(-20, 5)}, s ? "rgba(0,0,0,0.25)" : "#B8322A");
				g.restore();
			}
			C.rivet(g, gx, gy, 10);
			g.save();
			g.beginPath(); g.arc(gx, gy, Rd - 14, 0, 6.283); g.clip();
			C.oval(g, gx - 22, gy - 52, 62, 30, "rgba(255,255,255,0.2)");
			g.restore();
			if (Ru.bLocked)
			{
				g.save();
				g.globalCompositeOperation = ERYComp::Lighter;
				C.disc(g, gx, gy, Rd + 5, NoPaint, RYRgba(80, 230, 110, 0.4 + 0.25 * std::sin(t * 6)), 8);
				g.restore();
			}

			// valve wheel
			g.save();
			g.translate(390, 438); g.scale(1, 0.92); g.rotate(Ru.Wheel);
			C.disc(g, 0, 2, 27, NoPaint, "#651912", 13);
			const char* Vc = Ru.bLocked ? "#3FA34D" : "#C8402F";
			C.disc(g, 0, 0, 27, NoPaint, Vc, 9);
			for (int k = 0; k < 5; ++k) { C.seg(g, 0, 0, std::cos(k * 1.2566) * 25, std::sin(k * 1.2566) * 25, Vc, 6); }
			g.restore();
			C.rivet(g, 390, 438, 7);

			// which side tank is being filled
			for (int i = 0; i < 2; ++i)
			{
				const double x = 482 + i * 46;
				const bool ok = Ru.N > i || (Ru.N == i && Ru.bLocked), c = Ru.N == i && !ok;
				C.box(g, x, 176, 36, 74, 12, ok ? "#2E9B45" : (c ? "#E0662A" : "#39424F"), c ? "#FFD27A" : "#14181B", 2.2);
				C.poly(g, {FPt(x + 4, 180), FPt(x + 32, 180), FPt(x + 18, 160)}, "#E9E2D2", "#14181B", 1.6);
				C.label(g, i ? L"2" : L"1", x + 18, 220, "#FFF6E6", 20, true);
			}
			DrawTube(g);
		}

		void DrawTube(FRYCanvas& g)
		{
			const double t = C.time, x0 = 588, x1 = 652, yt = 178, yb = 456;
			C.box(g, x0, yt, x1 - x0, yb - yt, 10, "rgba(8,14,18,0.75)");
			if (Level > 0.004)
			{
				g.save();
				C.rr(g, x0 + 4, yt + 2, x1 - x0 - 8, yb - yt - 4, 8); g.clip();
				const double ly = yb - Level * 270, am = 1.6 + Slosh * 8;
				const auto Sf = [&](double x, double o) { return ly + std::sin(x * 0.085 + t * 7 + o) * am * 0.6 + std::sin(x * 0.045 - t * 4.6 + o) * am * 0.7; };
				const auto Shape = [&](double o, double dy)
				{
					g.beginPath(); g.moveTo(x0, yb + 4);
					for (double x = x0; x <= x1; x += 4) { g.lineTo(x, Sf(x, o) + dy); }
					g.lineTo(x1, yb + 4); g.closePath();
				};
				g.fillStyle = "#A8501A"; Shape(1.7, -4); g.fill();
				g.fillStyle = C.gr(x0, 0, x1, 0, {"#B5561A", "#F5A52E", "#EE8A22", "#A8480F"}); Shape(0, 0); g.fill();
				g.strokeStyle = "rgba(255,230,160,0.9)"; g.lineWidth = 2.2;
				g.beginPath(); g.moveTo(x0, Sf(x0, 0));
				for (double x = x0 + 4; x <= x1; x += 4) { g.lineTo(x, Sf(x, 0)); }
				g.stroke();
				for (const FBub& b : Bub)
				{
					C.disc(g, b.X, b.Y, b.R, NoPaint, "rgba(255,240,200,0.75)", 1.2);
					C.disc(g, b.X - b.R * 0.3, b.Y - b.R * 0.3, b.R * 0.3, "rgba(255,255,255,0.5)");
				}
				g.restore();
			}
			C.box(g, x0 + 8, yt + 10, 8, yb - yt - 24, 4, "rgba(255,255,255,0.22)");
			C.box(g, x0, yt, x1 - x0, yb - yt, 10, NoPaint, "rgba(200,225,235,0.6)", 2.5);
			for (int i = 0; i <= 10; ++i) { C.seg(g, x1 + 5, yb - i * 27, x1 + (i % 5 ? 12 : 18), yb - i * 27, "rgba(233,226,210,0.55)", i % 5 ? 1 : 2); }
			const double g0 = yb - Ru.G1 * 270, g1 = yb - Ru.G0 * 270;
			g.strokeStyle = "#4FCB63"; g.lineWidth = 4;
			g.beginPath(); g.moveTo(x0 - 6, g0); g.lineTo(x0 - 12, g0); g.lineTo(x0 - 12, g1); g.lineTo(x0 - 6, g1); g.stroke();
			for (const double y : {yt - 12, yb - 4})
			{
				C.box(g, x0 - 8, y, x1 - x0 + 16, 18, 5, C.gr(x0 - 8, 0, x1 + 8, 0, {"#59636A", "#DDE4E6", "#4A5358"}), "rgba(0,0,0,0.5)", 1.2);
			}
		}

		virtual void Cursor(FRYCanvas& g) override
		{
			if (Ru.bPumping) { C.drawFist(g, 168, 214 + Stroke * 74, 0); }
			else { C.drawHand(g, C.HX, C.HY, 0); }
			// the concept's C.flash = 0.2 of the burst: over the hand, and it fades during the hit-stop too (the step count goes on)
			const double Fl = 0.2 - (C.L.StepIndex - FlashStep) * FRYTaskLogic::Dt * 2.5;
			if (Fl > 0) { g.fillStyle = RYRgba(220, 255, 225, Fl * 0.35); g.fillRect(40, 80, 720, 460); }
		}

	private:
		struct FBub { double X = 0, Y = 0, R = 0, V = 0, Ph = 0; };
		void AddBubble(double Rad, double Speed) { Bub.push_back({600 + C.rnd() * 40, 452, Rad, Speed, C.rnd() * 6}); }
		FFuelRules& Ru;
		std::vector<FBub> Bub;
		double Needle = 0, Nv = 0, Level = 0, Lv = 0, Slosh = 0, Stroke = 0, Flow = 0;
		int FlashStep = -1000;
		FTick Tick;
	};
}

	std::unique_ptr<FTaskRules> MakeStage3Rules(int Task)
	{
		if (Task == 0) { return std::make_unique<S3::FPipesRules>(); }
		if (Task == 1) { return std::make_unique<S3::FTapeRules>(); }
		return std::make_unique<S3::FFuelRules>();
	}

	std::unique_ptr<FTaskView> MakeStage3View(int Task, FView& C, FTaskRules& R)
	{
		if (Task == 0) { return std::make_unique<S3::FPipesView>(C, static_cast<S3::FPipesRules&>(R)); }
		if (Task == 1) { return std::make_unique<S3::FTapeView>(C, static_cast<S3::FTapeRules&>(R)); }
		return std::make_unique<S3::FFuelView>(C, static_cast<S3::FFuelRules&>(R));
	}
}
