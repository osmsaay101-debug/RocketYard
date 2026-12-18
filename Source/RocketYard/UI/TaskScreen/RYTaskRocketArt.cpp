// Rocket Yard - G-24: rocket assembly, the shared pictures (see RYTaskRocket.h): drawing helpers with the concept's names,
// the hands, the rocket in its four parts, the silo, the doors and the service bay.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>

namespace RYRocket
{
	const FRYPaint NoPaint = FRYPaint(FRYCol(0, 0, 0, 0));

	namespace Art
	{
		inline bool Paints(const FRYPaint& P) { return P.Kind != FRYPaint::Solid || P.Col.A > 0; }

		/** Fills and strokes the current path */
		inline void Ink(FRYCanvas& g, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
		{
			if (Paints(Fill))
			{
				g.fillStyle = Fill;
				g.fill();
			}
			if (Paints(Stroke))
			{
				g.strokeStyle = Stroke;
				g.lineWidth = Lw;
				g.stroke();
			}
		}

		template <class T>
		void PolyPath(FRYCanvas& g, const T& P)
		{
			g.beginPath();
			bool bFirst = true;
			for (const FPt& Q : P)
			{
				if (bFirst) { g.moveTo(Q.first, Q.second); }
				else { g.lineTo(Q.first, Q.second); }
				bFirst = false;
			}
			g.closePath();
		}
	}

	// ---------------------------------------------------------------------------------------------- helpers

	FRYCol FView::hot(double H)
	{
		if (H < 0.4) { return mix(RYRgba(112, 120, 126), RYRgba(176, 52, 28), H / 0.4); }
		if (H < 0.75) { return mix(RYRgba(176, 52, 28), RYRgba(246, 136, 34), (H - 0.4) / 0.35); }
		return mix(RYRgba(246, 136, 34), RYRgba(255, 240, 178), (H - 0.75) / 0.25);
	}

	FRYCol FView::COL(int I, int K)
	{
		static const char* const Css[4][3] = {{"#C8402F", "#F08A78", "#7E2016"}, {"#3D7CC9", "#8FBCF2", "#1E4379"},
			{"#E5B53A", "#FCE08C", "#93701A"}, {"#4FA65A", "#98DDA0", "#265E2E"}};
		return FRYCol(Css[I & 3][K < 0 ? 0 : K > 2 ? 2 : K]);
	}

	void FView::box(FRYCanvas& g, double X, double Y, double W, double H, double Rad, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
	{
		rr(g, X, Y, W, H, Rad);
		Art::Ink(g, Fill, Stroke, Lw);
	}

	FRYPaint FView::gr(double X0, double Y0, double X1, double Y1, std::initializer_list<const char*> Cols)
	{
		FRYPaint P = FRYCanvas::createLinearGradient(X0, Y0, X1, Y1);
		const double N = std::max(1.0, double(Cols.size()) - 1);
		int I = 0;
		for (const char* Css : Cols) { P.addColorStop(I++ / N, FRYCol(Css)); }
		return P;
	}

	FRYPaint FView::grc(double X0, double Y0, double X1, double Y1, std::initializer_list<FRYCol> Cols)
	{
		FRYPaint P = FRYCanvas::createLinearGradient(X0, Y0, X1, Y1);
		const double N = std::max(1.0, double(Cols.size()) - 1);
		int I = 0;
		for (const FRYCol& Col : Cols) { P.addColorStop(I++ / N, Col); }
		return P;
	}

	FRYPaint FView::radial(double X0, double Y0, double R0, double X1, double Y1, double R1, std::initializer_list<FRYStop> St)
	{
		FRYPaint P = FRYCanvas::createRadialGradient(X0, Y0, R0, X1, Y1, R1);
		P.Stops.assign(St.begin(), St.end());
		return P;
	}

	void FView::poly(FRYCanvas& g, std::initializer_list<FPt> P, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
	{
		Art::PolyPath(g, P);
		Art::Ink(g, Fill, Stroke, Lw);
	}

	void FView::poly(FRYCanvas& g, const std::vector<FPt>& P, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
	{
		Art::PolyPath(g, P);
		Art::Ink(g, Fill, Stroke, Lw);
	}

	void FView::disc(FRYCanvas& g, double X, double Y, double Rad, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
	{
		g.beginPath();
		g.arc(X, Y, std::max(0.0, Rad), 0, 6.2832);
		Art::Ink(g, Fill, Stroke, Lw);
	}

	void FView::oval(FRYCanvas& g, double X, double Y, double RX, double RY, const FRYPaint& Fill, const FRYPaint& Stroke, double Lw)
	{
		el(g, X, Y, RX, RY);
		Art::Ink(g, Fill, Stroke, Lw);
	}

	void FView::glow(FRYCanvas& g, double X, double Y, double Rad, const FRYCol& Col, double A)
	{
		if (A <= 0.004)
		{
			return;
		}
		A = std::min(1.0, A);
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(X, Y, 0, Rad, {{0, Col.WithAlpha(A)}, {0.4, Col.WithAlpha(A * 0.35)}, {1, Col.WithAlpha(0)}});
		g.fillRect(X - Rad, Y - Rad, Rad * 2, Rad * 2);
		g.restore();
	}

	void FView::label(FRYCanvas& g, const std::wstring& S, double X, double Y, const FRYPaint& Col, double Size, bool bBold, ERYAlign Al)
	{
		g.textAlign = Al;
		g.fillStyle = Col;
		g.font(Size, bBold);
		g.fillText(S, X, Y);
		g.textAlign = ERYAlign::Left;
	}

	void FView::tickMark(FRYCanvas& g, double X, double Y, double S, const FRYPaint& Col, double W)
	{
		g.strokeStyle = Col;
		g.lineWidth = W;
		g.lineCap = ERYCap::Round;
		g.lineJoin = ERYJoin::Round;
		g.beginPath();
		g.moveTo(X - 5 * S, Y);
		g.lineTo(X - S, Y + 4 * S);
		g.lineTo(X + 5.5 * S, Y - 4 * S);
		g.stroke();
		g.lineCap = ERYCap::Butt;
	}

	void FView::hexPath(FRYCanvas& g, double Rad, double Rot, double SY)
	{
		g.beginPath();
		for (int I = 0; I < 6; ++I)
		{
			const double A = Rot + I * 3.14159265 / 3, X = std::cos(A) * Rad, Y = std::sin(A) * Rad * SY;
			if (I) { g.lineTo(X, Y); }
			else { g.moveTo(X, Y); }
		}
		g.closePath();
	}

	void FView::hazard(FRYCanvas& g, double X, double Y, double W, double H, double St)
	{
		g.save();
		g.beginPath();
		g.rect(X, Y, W, H);
		g.clip();
		g.fillStyle = "#D9A72C";
		g.fillRect(X, Y, W, H);
		g.fillStyle = "#1B1B1B";
		for (double I = -H; I < W + H; I += St * 2)
		{
			g.beginPath();
			g.moveTo(X + I, Y + H);
			g.lineTo(X + I + St, Y + H);
			g.lineTo(X + I + St + H, Y);
			g.lineTo(X + I + H, Y);
			g.closePath();
			g.fill();
		}
		g.fillStyle = "rgba(255,255,255,0.14)";
		g.fillRect(X, Y, W, H * 0.28);
		g.fillStyle = "rgba(0,0,0,0.2)";
		g.fillRect(X, Y + H * 0.75, W, H * 0.25);
		g.restore();
	}

	void FView::rivet(FRYCanvas& g, double X, double Y, double Rad)
	{
		disc(g, X + 1, Y + 1.6, Rad + 0.8, "rgba(0,0,0,0.4)");
		disc(g, X, Y, Rad, radial(X - Rad * 0.4, Y - Rad * 0.4, 0.5, X, Y, Rad, {{0, "#E2E8EA"}, {0.5, "#949DA2"}, {1, "#545C61"}}));
	}

	void FView::scratches(FRYCanvas& g, double A)
	{
		for (const FMark& S : ScrB)
		{
			seg(g, S.X, S.Y, S.X + std::cos(S.A) * S.L, S.Y + std::sin(S.A) * S.L,
				S.D < 0.5 ? RYRgba(255, 255, 255, 0.3 * A) : RYRgba(30, 36, 40, 0.28 * A), 0.9);
		}
	}

	void FView::led(FRYCanvas& g, double X, double Y, double Rad, double Gr, double Pow)
	{
		const double Cr = Gr > 0.5 ? 80 : 225, Cg = Gr > 0.5 ? 225 : 62, Cb = Gr > 0.5 ? 110 : 48;
		auto Cs = [=](double M) { return RYRgba(Cr * M, Cg * M, Cb * M); };
		disc(g, X, Y, Rad + 2.5, "#12161A");
		disc(g, X, Y, Rad, radial(X - Rad * 0.3, Y - Rad * 0.35, 0.5, X, Y, Rad,
			{{0, Pow > 0.6 ? FRYCol(1, 1, 1) : Cs(1)}, {0.35, Cs(0.35 + Pow * 0.65)}, {1, Cs(0.2 + Pow * 0.35)}}));
		glow(g, X, Y, Rad * 3.4, Cs(1), 0.6 * Pow);
		oval(g, X - Rad * 0.3, Y - Rad * 0.42, Rad * 0.32, Rad * 0.2, "rgba(255,255,255,0.55)");
	}

	void FView::flame(FRYCanvas& g, double X, double Y, double W, double H, double O)
	{
		const char* const Cols[3] = {"#D8451C", "#F2852A", "#FFD468"};
		for (int K = 0; K < 3; ++K)
		{
			const double WW = W * (1 - K * 0.27), HH = H * (1 - K * 0.27);
			g.fillStyle = Cols[K];
			g.beginPath();
			g.moveTo(X - WW, Y);
			for (int I = 0; I < 3; ++I)
			{
				const double CX = X - WW + (I + 0.5) * WW * 2 / 3;
				const double Tip = HH * (0.62 + (I == 1 ? 0.38 : 0) + 0.16 * std::sin(time * (9 + I * 2.3) + I * 2 + O + K));
				const double Sw = std::sin(time * 7 + I + O) * W * 0.12, EX = X - WW + (I + 1) * WW * 2 / 3;
				g.quadraticCurveTo(CX - WW * 0.36, Y - Tip * 0.45, CX + Sw, Y - Tip);
				g.quadraticCurveTo(CX + WW * 0.34, Y - Tip * 0.45, EX, I < 2 ? Y - HH * 0.24 : Y);
			}
			g.closePath();
			g.fill();
		}
	}

	// gloved fist with the orange prison sleeve
	void FView::drawFist(FRYCanvas& g, double X, double Y, double A)
	{
		g.save();
		g.lineCap = ERYCap::Round;
		seg(g, X + 330, Y + 725, X + 18, Y + 40, "#A8481A", 42);
		seg(g, X + 328, Y + 725, X + 16, Y + 38, "#E0662A", 34);
		seg(g, X + 21, Y + 48, X + 17, Y + 39, "#8E3A14", 38);
		g.translate(X, Y);
		g.rotate(A);
		box(g, -20, -19, 40, 40, 13, "#4E3420");
		box(g, -18, -17, 36, 36, 12, gr(0, -18, 0, 20, {"#B08560", "#6B4A30"}));
		for (int K = -1; K <= 1; ++K)
		{
			seg(g, K * 9, -15, K * 9, 5, "rgba(45,28,16,0.65)", 2);
		}
		seg(g, -13, -13, 13, -13, "rgba(255,230,200,0.35)", 2);
		g.restore();
	}

	// open hand, index finger at (x, y); press 0..1 pushes it down a bit
	void FView::drawHand(FRYCanvas& g, double X, double Y, double Press)
	{
		Y += Press * 6;
		g.save();
		g.lineCap = ERYCap::Round;
		g.lineJoin = ERYJoin::Round;
		seg(g, X + 340, Y + 728, X + 42, Y + 84, "#A8481A", 42);
		seg(g, X + 338, Y + 728, X + 40, Y + 82, "#E0662A", 34);
		for (int Ps = 0; Ps < 2; ++Ps)
		{
			g.strokeStyle = Ps ? "#A17852" : "#4E3420";
			g.lineWidth = Ps ? 12 : 16;
			g.beginPath(); g.moveTo(X + 5, Y + 6); g.lineTo(X + 20, Y + 44); g.stroke();
			g.beginPath(); g.moveTo(X + 24, Y + 16); g.quadraticCurveTo(X + 32, Y + 28, X + 32, Y + 46); g.stroke();
			g.beginPath(); g.moveTo(X + 39, Y + 22); g.quadraticCurveTo(X + 45, Y + 32, X + 42, Y + 48); g.stroke();
			g.beginPath(); g.moveTo(X - 3, Y + 44); g.quadraticCurveTo(X + 8, Y + 54, X + 20, Y + 62); g.stroke();
			g.lineWidth = Ps ? 34 : 38;
			g.beginPath(); g.moveTo(X + 28, Y + 54); g.lineTo(X + 35, Y + 68); g.stroke();
		}
		seg(g, X + 3, Y + 9, X + 14, Y + 38, "rgba(255,232,200,0.4)", 2.5);
		seg(g, X + 45, Y + 92, X + 42, Y + 86, "#8E3A14", 38);
		g.restore();
	}

	// ---------------------------------------------------------------------------------------------- the rocket, in 4 parts.
	// Units: base at y 0, tip at y -305, drawn upwards

	void FView::DrawRocketAt(FRYCanvas& g, double X, double Y, double S, int St, double Lit, bool bGhost)
	{
		g.save();
		g.translate(X, Y);
		g.scale(S, S);
		for (int I = 0; I < 4; ++I)
		{
			if (Inst[I] > 0.5)
			{
				RocketPart(g, I, 0, Lit);
			}
			else if (bGhost)
			{
				g.save();
				g.globalAlpha = I == St ? 0.22 + 0.1 * std::sin(time * 3) : 0.07;
				RocketPart(g, I, 0, 0);
				g.restore();
			}
		}
		g.restore();
	}

	void FView::Bell(FRYCanvas& g, double X, double Y, double W, double H)
	{
		g.beginPath();
		g.moveTo(X - W * 0.45, Y);
		g.bezierCurveTo(X - W * 0.5, Y + H * 0.4, X - W, Y + H * 0.5, X - W, Y + H);
		g.lineTo(X + W, Y + H);
		g.bezierCurveTo(X + W, Y + H * 0.5, X + W * 0.5, Y + H * 0.4, X + W * 0.45, Y);
		g.closePath();
		g.fillStyle = gr(X - W, 0, X + W, 0, {"#4A3A30", "#C98B5A", "#8A5A3A", "#33261F"});
		g.fill();
		oval(g, X, Y + H, W, W * 0.22, "#1A1412", "#D9A878", 1.2);
	}

	void FView::RocketPart(FRYCanvas& g, int I, double Sp, double Lit)
	{
		if (I == 0)
		{
			poly(g, {{-80, 0}, {-56, -12}, {-56, 0}}, "#6E777C");
			for (int K = 0; K < 4; ++K)
			{
				seg(g, -76 + K * 6, -2 - K * 3, -76 + K * 6, 0, "#3A4248", 1.5);
			}
			box(g, -56, -12, 134, 12, 2, gr(0, -12, 0, 0, {"#8A949A", "#3F474C"}));
			hazard(g, -56, -12, 134, 4, 4);
			oval(g, 0, -11, 24, 4, "#14181B");
			for (double Sd : {-1.0, 1.0})
			{
				poly(g, {{Sd * 34, -12}, {Sd * 40, -12}, {Sd * 30, -50}, {Sd * 26, -50}}, "#A8481A");
			}
			// service tower
			seg(g, 61, -12, 61, -240, "#7A3B1E", 3);
			seg(g, 75, -12, 75, -240, "#A0522D", 3);
			for (int K = 0; K < 10; ++K)
			{
				const double Y = -14 - K * 22.5;
				seg(g, 61, Y, 75, Y - 22, "#8B4726", 1.4);
				seg(g, 75, Y, 61, Y - 22, "#8B4726", 1.4);
				seg(g, 59, Y - 22, 77, Y - 22, "#B8683C", 2);
			}
			for (double Y : {-232.0, -216.0})
			{
				box(g, 27, Y, 36, 4, 1.5, "#7E888E", "#333B40", 0.8);
			}
			box(g, 58, -246, 20, 6, 2, "#9C7250");
			// skeleton
			const FRYPaint Q = gr(-28, 0, 28, 0, {"#4B555C", "#B5BEC2", "#4B555C"});
			for (double X : {-25.0, -12.0, 0.0, 12.0, 25.0})
			{
				g.strokeStyle = Q;
				g.lineWidth = 2.2;
				g.beginPath();
				g.moveTo(X, -50);
				g.lineTo(X, -210);
				g.quadraticCurveTo(X * 0.95, -256, 0, -284);
				g.stroke();
			}
			for (int K = 0; K < 7; ++K)
			{
				oval(g, 0, -50 - K * 26.6, 26, 4, NoPaint, K % 2 ? "#7B868C" : "#A9B3B8", 2.6);
			}
			oval(g, 0, -244, 17, 3, NoPaint, "#8A959B", 2);
		}
		else if (I == 1)
		{
			for (double Sd : {-1.0, 1.0})
			{
				poly(g, {{Sd * 27, -100}, {Sd * 46, -50}, {Sd * 27, -54}}, Sd < 0 ? "#C2531F" : "#8E3A14");
			}
			g.fillStyle = gr(-28, 0, 28, 0, {"#7F7768", "#EDE5D4", "#FBF6EA", "#CFC6B3", "#746C5E"});
			g.fillRect(-28, -212, 56, 162);
			g.beginPath();
			g.moveTo(-28, -212);
			g.bezierCurveTo(-28, -250, -13, -274, 0, -287);
			g.bezierCurveTo(13, -274, 28, -250, 28, -212);
			g.closePath();
			g.fillStyle = gr(-28, 0, 28, 0, {"#24595C", "#8CCFCB", "#5BA9A8", "#1D4A4D"});
			g.fill();
			for (double Y : {-92.0, -134.0, -172.0})
			{
				seg(g, -28, Y, 28, Y, "rgba(70,62,50,0.35)", 0.9);
			}
			seg(g, -9, -134, -9, -92, "rgba(70,62,50,0.3)", 0.9);
			seg(g, 11, -172, 11, -134, "rgba(70,62,50,0.3)", 0.9);
			for (double Y : {-216.0, -60.0})
			{
				box(g, -30, Y, 60, 8, 2, gr(-30, 0, 30, 0, {"#8A8272", "#FFFBF0", "#9A917F"}));
				for (int K = 0; K < 7; ++K)
				{
					disc(g, -24 + K * 8, Y + 4, 0.9, "#6B6454");
				}
			}
			g.fillStyle = "#E0662A";
			g.fillRect(-28, -150, 56, 5);
			disc(g, 0, -186, 9, "#8A949A", "#4A5358", 1);
			disc(g, 0, -186, 6.4, Lit > 0 ? "#FFE3A0" : "#2F4B71");
			oval(g, -2, -188.5, 2.4, 1.4, "rgba(255,255,255,0.45)");
			label(g, L"RY", 0, -118, "#2F4B71", 15, true);
			label(g, L"07", 0, -102, "#2F4B71", 15, true);
		}
		else if (I == 2)
		{
			for (double Sd : {-1.0, 1.0})
			{
				g.save();
				g.translate(Sd * (41 + Sp * 70), 0);
				if (Sp < 0.05)
				{
					for (double Y : {-156.0, -76.0})
					{
						box(g, Sd < 0 ? 10 : -16, Y, 7, 5, 1, "#8A949A");
					}
				}
				box(g, -12, -170, 24, 118, 3, gr(-12, 0, 12, 0, {"#7E2A14", "#F08A50", "#E0662A", "#7A2A12"}));
				g.fillStyle = gr(-12, 0, 12, 0, {"#93701A", "#FCE08C", "#93701A"});
				g.fillRect(-12, -126, 24, 20);
				g.beginPath();
				g.moveTo(-13, -169);
				g.quadraticCurveTo(-9, -186, 0, -198);
				g.quadraticCurveTo(9, -186, 13, -169);
				g.closePath();
				g.fillStyle = gr(-13, 0, 13, 0, {"#8A8272", "#FFFBF0", "#8A8272"});
				g.fill();
				for (double Y : {-158.0, -90.0, -62.0})
				{
					box(g, -13.5, Y, 27, 4.5, 1.5, gr(-13, 0, 13, 0, {"#4A5358", "#D5DCDF", "#4A5358"}));
				}
				g.strokeStyle = "#D9D2C2";
				g.lineWidth = 2.6;
				g.beginPath();
				g.moveTo(Sd * 5, -150);
				g.lineTo(Sd * 15, -146);
				g.lineTo(Sd * 15, -76);
				g.lineTo(Sd * 8, -70);
				g.stroke();
				g.restore();
			}
		}
		else
		{
			box(g, -15, -52, 30, 8, 2, gr(-15, 0, 15, 0, {"#4A5358", "#D5DCDF", "#3A4248"}));
			Bell(g, 0, -45, 19, 29);
			for (double Sd : {-1.0, 1.0})
			{
				Bell(g, Sd * 41, -52, 9, 17);
			}
			seg(g, -15, -48, -8, -32, "#AEB8BC", 1.6);
			seg(g, 15, -48, 8, -32, "#AEB8BC", 1.6);
			if (Sp <= 0)
			{
				NavTip(g, Lit);
			}
			if (Lit > 0)
			{
				for (int K = 0; K < 9; ++K)
				{
					const double Y = -62 - K * 18, On = 0.35 + 0.65 * std::max(0.0, std::sin(time * 5 - K * 0.8));
					for (double Sd : {-1.0, 1.0})
					{
						disc(g, Sd * 24, Y, 1.8, "#FFF2C8");
						glow(g, Sd * 24, Y, 11, RYRgba(255, 200, 100), On * Lit);
					}
				}
				glow(g, 0, -186, 30, RYRgba(255, 210, 120), 0.7 * Lit);
				glow(g, 0, -18, 46, RYRgba(255, 140, 50), (0.4 + 0.15 * std::sin(time * 17)) * Lit);
				for (double Sd : {-1.0, 1.0})
				{
					glow(g, Sd * 41, -34, 22, RYRgba(255, 140, 50), 0.35 * Lit);
				}
			}
		}
	}

	void FView::NavTip(FRYCanvas& g, double Lit)
	{
		box(g, -6, -290, 12, 5, 1.5, "#8A949A");
		seg(g, 0, -290, 0, -302, "#C9D1D4", 1.8);
		seg(g, -5, -296, 5, -296, "#C9D1D4", 1.2);
		disc(g, 0, -303, 2.4, Lit > 0 ? "#FF8A70" : "#B8322A");
		if (Lit > 0)
		{
			glow(g, 0, -303, 18, RYRgba(255, 80, 50), 0.5 + 0.5 * std::sin(time * 6));
		}
	}

	// ---------------------------------------------------------------------------------------------- the silo

	void FView::DrawSilo(FRYCanvas& g)
	{
		const std::shared_ptr<const FRYBitmap> Pic = Layer(g, 2, [this](FRYCanvas& P)
		{
			P.lineCap = ERYCap::Butt;
			ToBay(P, false);
			FRYRng Rn;
			Rn.Seed(424242);
			P.fillStyle = gr(0, 104, 0, 512, {"#1C2230", "#2B3342", "#3A3A42"});
			P.fillRect(0, 0, 800, 560);
			for (int I = 0; I < 34; ++I)
			{
				const double X = Rn.Range(40, 760), W = Rn.Range(8, 34), Y = Rn.Range(100, 220), H = Rn.Range(160, 400);
				P.fillStyle = Rn.Unit() < 0.5 ? "rgba(8,10,16,0.28)" : "rgba(110,122,150,0.10)";
				P.beginPath();
				P.moveTo(X, Y);
				P.bezierCurveTo(X + W, Y + H * 0.3, X - W * 0.6, Y + H * 0.6, X + W * 0.4, Y + H);
				P.bezierCurveTo(X + W * 1.6, Y + H * 0.6, X + W * 1.9, Y + H * 0.3, X + W * 0.5, Y);
				P.fill();
			}
			glow(P, 400, 100, 330, RYRgba(150, 180, 215), 0.5);
			P.fillStyle = gr(0, 470, 0, 512, {"#8A7048", "#5C4A30"});
			P.beginPath();
			P.moveTo(40, 486);
			for (int X = 40; X <= 760; X += 40)
			{
				P.lineTo(X, 482 + std::sin(X * 0.031) * 5);
			}
			P.lineTo(760, 560);
			P.lineTo(40, 560);
			P.fill();
			// wooden scaffolds and lanterns like the ones in the game's silo
			for (int K = 0; K < 2; ++K)
			{
				const double X0 = K ? 628 : 86, Y0 = K ? 190 : 250, W = K ? 84 : 92;
				for (double X : {X0, X0 + W})
				{
					seg(P, X, Y0, X, 492, "#4A3020", 8);
					seg(P, X - 1, Y0, X - 1, 492, "#8A5E3C", 4);
				}
				for (double Y = Y0 + 10; Y < 480; Y += 74)
				{
					seg(P, X0, Y, X0 + W, std::min(490.0, Y + 74), "#5A3B26", 4);
					box(P, X0 - 10, Y, W + 20, 9, 2, gr(0, Y, 0, Y + 9, {"#B08560", "#6B4A30"}));
				}
			}
			for (int K = 0; K < 2; ++K)
			{
				const double X = K ? 604 : 200, Y = K ? 300 : 330;
				seg(P, X, Y - 24, X, Y, "#2A2018", 2);
				box(P, X - 8, Y, 16, 20, 3, "#FFE7A8", "#4A3020", 2.5);
				glow(P, X, Y + 10, 95, RYRgba(255, 190, 100), 0.55);
			}
		});
		// the picture is already in the bay's place on the panel
		g.save();
		g.translate(BX, BY);
		g.scale(1 / SC, 1 / SC);
		g.translate(-OX, -OY);
		g.drawImage(Pic, 0, 0);
		g.restore();
		const double F = 0.10 + 0.03 * std::sin(time * 7) + 0.02 * std::sin(time * 17);
		glow(g, 200, 340, 120, RYRgba(255, 190, 100), F);
		glow(g, 604, 310, 120, RYRgba(255, 190, 100), F);
	}

	void FView::drawCraneRail(FRYCanvas& g, double X)
	{
		g.fillStyle = gr(0, 108, 0, 124, {"#E5B53A", "#8A6A1C"});
		g.fillRect(60, 108, 680, 14);
		for (int I = 0; I < 18; ++I)
		{
			seg(g, 60 + I * 40, 121, 80 + I * 40, 109, "rgba(60,44,10,0.5)", 2);
		}
		box(g, X - 26, 106, 52, 22, 5, "#4A5358", "#20262A", 1.5);
		for (double D : {-14.0, 14.0})
		{
			disc(g, X + D, 128, 6, "#2A3136", "#8A949A", 2);
			const double A = X * 0.16;
			seg(g, X + D, 128, X + D + std::cos(A) * 5, 128 + std::sin(A) * 5, "#D5DCDF", 1.5);
		}
	}

	void FView::drawCraneHook(FRYCanvas& g, double X, double Y, double W)
	{
		drawCraneRail(g, X);
		for (double D : {-8.0, 8.0})
		{
			seg(g, X + D, 128, X + D, Y - 18, "#14181B", 2.5);
		}
		box(g, X - 15, Y - 26, 30, 18, 4, "#E0662A", "#5C2410", 1.5);
		if (W > 0)
		{
			box(g, X - W, Y - 6, W * 2, 7, 3, "#8A949A", "#2A3136", 1.3);
			seg(g, X, Y - 9, X - W * 0.8, Y - 4, "#14181B", 2);
			seg(g, X, Y - 9, X + W * 0.8, Y - 4, "#14181B", 2);
		}
		else
		{
			g.strokeStyle = "#C9D1D4";
			g.lineWidth = 3.5;
			g.beginPath();
			g.arc(X, Y - 2, 6, -1.2, 2.6);
			g.stroke();
		}
	}

	void FView::DrawDoors(FRYCanvas& g, double Q)
	{
		const double Off = (1 - Q) * 344;
		for (int Sd = -1; Sd <= 1; Sd += 2)
		{
			g.save();
			g.translate(Sd * Off, 0);
			const double X = Sd < 0 ? 60 : 400;
			g.fillStyle = gr(X, 104, X + 340, 512, {"#9CA6AB", "#7C878C", "#5C676C"});
			g.fillRect(X, 104, 340, 408);
			box(g, X + 30, 146, 280, 324, 12, NoPaint, "rgba(0,0,0,0.28)", 2);
			box(g, X + 31.5, 148, 280, 324, 12, NoPaint, "rgba(255,255,255,0.28)", 2);
			g.save();
			g.beginPath();
			g.rect(X, 104, 340, 408);
			g.clip();
			scratches(g, 0.8);
			g.restore();
			g.save();
			g.translate(Sd < 0 ? 400 : 418, 104);
			g.rotate(1.5707963);
			hazard(g, 0, 0, 408, 18, 13);
			g.restore();
			for (int I = 0; I < 8; ++I)
			{
				rivet(g, Sd < 0 ? 72 : 728, 126 + I * 52, 4.5);
			}
			label(g, Sd < 0 ? L"RY" : L"07", Sd < 0 ? 206 : 594, 330, "rgba(25,31,35,0.5)", 62, true);
			g.restore();
		}
	}

	// ---------------------------------------------------------------------------------------------- the bay

	void FView::DrawPlate(FRYCanvas& g)
	{
		box(g, 46, 92, 708, 434, 14, gr(46, 92, 700, 526, {"#8E989D", "#788287", "#868F94", "#5A6368"}));
		g.save();
		rr(g, 46, 92, 708, 434, 14);
		g.clip();
		for (const FRust& S : Rust)
		{
			disc(g, S.X, S.Y, S.R, rg(S.X, S.Y, 1, S.R, {{0, "rgba(160,82,45,0.45)"}, {1, "rgba(160,82,45,0)"}}));
		}
		for (const FMark& S : Scr)
		{
			seg(g, S.X, S.Y, S.X + std::cos(S.A) * S.L, S.Y + std::sin(S.A) * S.L, S.D < 0.5 ? "rgba(235,242,245,0.32)" : "rgba(30,36,40,0.35)", S.W);
		}
		g.restore();
		box(g, 47, 93, 706, 432, 13, NoPaint, "rgba(255,255,255,0.4)", 1.5);
		for (int I = 0; I < 14; ++I)
		{
			rivet(g, 60 + I * 52.3, 519, 3);
			rivet(g, 60 + I * 52.3, 98, 3);
		}
		for (double X : {53.0, 747.0})
		{
			for (int I = 1; I < 8; ++I)
			{
				rivet(g, X, 98 + I * 52, 3);
			}
		}
	}

	void FView::DrawBayBack(FRYCanvas& g)
	{
		g.fillStyle = gr(0, BY, 0, BY + BH, {"#1B2229", "#252E36", "#1E262C"});
		g.fillRect(BX, BY, BW, BH);
		for (double X = BX + 85; X < BX + BW; X += 85)
		{
			seg(g, X, BY, X, FL, "rgba(0,0,0,0.35)", 2);
			seg(g, X + 2, BY, X + 2, FL, "rgba(255,255,255,0.04)", 2);
		}
		g.fillStyle = gr(0, FL, 0, BY + BH, {"#2C353C", "#4A555D"});
		g.fillRect(BX, FL, BW, BY + BH - FL);
		for (int X = -6; X <= 6; ++X)
		{
			seg(g, 400 + X * 56, FL, 400 + X * 66, BY + BH, "rgba(0,0,0,0.25)", 1.5);
		}
		g.fillStyle = "rgba(255,255,255,0.16)";
		g.fillRect(BX, FL, BW, 1.5);
		glow(g, 400, 120, 420, RYRgba(255, 200, 140), 0.13 + 0.03 * std::sin(time * 1.8));
	}
}
