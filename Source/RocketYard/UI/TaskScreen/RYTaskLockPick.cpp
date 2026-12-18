// Rocket Yard - G-22: the cell lock's 2D screen: rules and drawing (concept MG03 "Kilit açma"). Plain C++, no engine headers.
#include "UI/TaskScreen/RYTaskLockPick.h"

#include <algorithm>

namespace RYLockPick
{

// ---------------------------------------------------------------------------------------------------- the rules

int FLogic::NumSet() const
{
	int N = 0;
	for (const FPin& P : Pins) { N += P.bSet ? 1 : 0; }
	return N;
}

void FLogic::OnStart()
{
	for (FPin& P : Pins)
	{
		P = FPin();
		P.Len = Rng.Int(42, 70);
		P.Ok = Rest - P.Len - Shear;
	}
	Ten = TenV = 0;
	bTension = bHold = bLock = false;
	Active = -1;
	Miss = 0;
	BotAt = 0;
}

void FLogic::OnInput(const FRYTaskInput& In)
{
	switch (In.Id)
	{
	case InTension:
		bTension = In.A != 0;
		break;
	case InPress:
		bHold = true;
		bLock = false;
		Active = In.A >= 0 && In.A < NumPins && !Pins[In.A].bSet ? In.A : -1;
		if (Active >= 0)
		{
			// the pick's tip already held the pin up a little
			const double D = std::max(-PickReach, std::min(PickReach, In.B / 100.0));
			Pins[Active].L = std::max(Pins[Active].L, Bump(D));
			Pins[Active].V = 0;
		}
		break;
	case InRelease:
	{
		if (!bHold) { break; }
		bHold = false;
		const int I = Active;
		Active = -1;
		if (I < 0 || bLock || In.A != 0 || !IsNear(I)) { break; }
		FPin& P = Pins[I];
		P.bSet = true;
		P.L = P.Ok;
		P.V = 0;
		const int N = NumSet();
		Event(EvSet, I, N);
		Freeze(0.035);
		if (N == NumPins)
		{
			Event(EvOpen, 0, Miss);
			Finish(1, N);
		}
		break;
	}
	default:
		break;
	}
}

void FLogic::Strike(int I)
{
	FPin& P = Pins[I];
	bLock = true;
	++Miss;
	P.V = -160;
	Event(EvStrike, I, Miss, P.L);
	Freeze(0.06);
	if (Miss >= MaxMiss)
	{
		bHold = bTension = false;
		Event(EvBreak, I, NumSet(), P.L);
		Freeze(0.12);
		Finish(2, NumSet());
	}
}

void FLogic::OnStep()
{
	TenV += (((bTension ? 1 : 0) - Ten) * 260 - TenV * 20) * Dt;
	Ten += TenV * Dt;
	for (int I = 0; I < NumPins && Outcome == 0; ++I)
	{
		FPin& P = Pins[I];
		if (P.bSet) { continue; }
		if (IsPushed(I))
		{
			P.L += (IsNear(I) ? 13 : 62) * Dt;
			P.V = 0;
			if ((Ten < 0.5 && P.L > 13) || P.L > P.Ok + 6) { Strike(I); }
		}
		else
		{
			P.V -= 1100 * Dt;
			P.L += P.V * Dt;
			if (P.L < 0)
			{
				P.L = 0;
				P.V = P.V < -40 ? -P.V * 0.28 : 0;
			}
		}
	}
}

void FLogic::Bot(std::vector<FRYTaskInput>& Out)
{
	const auto Do = [&Out](int Id, int A) { FRYTaskInput In; In.Id = uint8_t(Id); In.A = int16_t(A); Out.push_back(In); };
	if (!bTension)
	{
		Do(InTension, 1);
		BotAt = StepIndex + 30;
		return;
	}
	if (bHold)
	{
		if (bLock || Active < 0 || (IsNear(Active) && Pins[Active].L >= Pins[Active].Ok - 0.5))
		{
			Do(InRelease, 0);
			BotAt = StepIndex + 24; // the hand moves on to the next pin
		}
		return;
	}
	if (StepIndex >= BotAt && Ten > 0.8)
	{
		for (int I = 0; I < NumPins; ++I)
		{
			if (!Pins[I].bSet) { Do(InPress, I); return; }
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the picture

class FView : public FRYTaskView
{
public:
	explicit FView(FLogic& InLogic) : FRYTaskView(InLogic), K(InLogic)
	{
		Title = L"Kilit açma";
		Hint = L"Sağ tık basılı: gerilim. Sol tık basılı: pimi kaldır, titreyince bırak.";
		mx = 396;
		my = 440;
	}

protected:
	static constexpr double DriverLen = 62;
	static constexpr double HalfTurn = 3.14159265358979 / 2;

	/** What the picture adds to a pin of the rules: the lift as drawn (with the bounces on the pick's tip), the knock
	 *  when it sets, the glow */
	struct FPinPic
	{
		double L = 0, V = 0;
		double Off = 0; // drawn lift - the rules' lift when a push began, fades at once
		double B = 0, BV = 0;
		double Glow = 0;
		bool bJig = false;
	};
	struct FFrag { double X, Y, VX, VY, Rot, W, Len; };

	virtual void OnDown(int Button) override;
	virtual void OnUp(int Button, bool bLost) override;
	virtual void OnEvent(const FRYTaskEvent& E) override;
	virtual void Update(double dt) override;
	virtual void PaintBg(FRYCanvas& g) override;
	virtual void Scene(FRYCanvas& g) override;
	virtual void Hud(FRYCanvas& g) override;
	virtual void Cursor(FRYCanvas& g) override;

	void UpdatePins(double dt);
	void UpdateEnding(double dt);
	static void Spring(FRYCanvas& g, double X, double Y0, double Y1, double Sh);
	void KeyPin(FRYCanvas& g, int I, double J, double JY);
	void Wrench(FRYCanvas& g);
	void Pick(FRYCanvas& g);
	void Inset(FRYCanvas& g);
	bool IsOpen() const { return K.Outcome == 1; }
	bool IsBroken() const { return K.Outcome == 2; }

	FLogic& K;
	FPinPic Pic[NumPins];
	double Px = 396, PV = 0;        // the pick follows the mouse
	double Lift = 0;                // the pick's tip
	double Ten = 0, TenV = 0;       // the tension (goes on after the end)
	bool bTen = false;
	double Red = 0, Green = 0;
	double Bend = 0, BendV = 0;
	double Rot = 0, Bolt = 0, BoltV = 0, Ot = 0, OutT = 0;
	bool bClank = false;
	std::vector<FFrag> Frags;
	double TrembleSnd = 0, RotSnd = 0;
	int UnderPin = -1;
};

void FView::OnDown(int Button)
{
	if (K.Outcome != 0) { return; }
	if (Button == 2)
	{
		Send(InTension, 1);
		Snd(ERYTaskSfx::Strain, 0.18, 1.8);
		return;
	}
	if (Button != 0) { return; }
	int Pin = -1;
	for (int I = 0; I < NumPins; ++I)
	{
		if (std::fabs(PinX(I) - Px) < PickReach && !K.Pins[I].bSet) { Pin = I; }
	}
	const double Was = Pin >= 0 ? Pic[Pin].L : 0;
	Send(InPress, Pin, Pin >= 0 ? int(std::floor((Px - PinX(Pin)) * 100 + 0.5)) : 0);
	if (Pin >= 0)
	{
		Pic[Pin].Off = Was - K.Pins[Pin].L;
		Snd(ERYTaskSfx::Click, 0.12, 1.7);
	}
}

void FView::OnUp(int Button, bool bLost)
{
	if (Button == 2)
	{
		bTen = false;
		if (K.bTension) { Send(InTension, 0); }
	}
	else if (Button == 0 && K.bHold)
	{
		Send(InRelease, bLost ? 1 : 0);
	}
}

void FView::OnEvent(const FRYTaskEvent& E)
{
	const int I = int(E.A);
	switch (E.Id)
	{
	case EvSet:
	{
		FPinPic& P = Pic[I];
		const double X = PinX(I);
		P.L = K.Pins[I].Ok; P.V = 0; P.Off = 0; P.BV = 95; P.Glow = 1;
		Text(X, 262, L"tık", "#8CC56E", 24);
		Ring(X, Shear, 34, RYRgba(140, 197, 110));
		Spark(X, Shear, 7, 130);
		Shake(2, 0.12);
		Snd(ERYTaskSfx::Click, 0.9, 0.95 + 0.07 * E.B);
		break;
	}
	case EvStrike:
	{
		const double X = PinX(I);
		Pic[I].L = E.C; Pic[I].V = -160; Pic[I].Off = 0;
		Red = 1;
		BendV = 420;
		Shake(7, 0.28);
		if (E.B < MaxMiss)
		{
			Text(X, 250, L"ZORLAMA!", "#E85D4A", 24);
			Snd(ERYTaskSfx::Strain, 0.6, 1.35);
			Snd(ERYTaskSfx::Thud, 0.35, 1.7);
		}
		Spark(X, Rest - E.C, 10, 190);
		break;
	}
	case EvBreak:
	{
		const double Y = Rest - E.C;
		Ot = 0;
		bTen = false;
		Shake(11, 0.45);
		Frags = {{Px - 12, Y + 8, 40, -70, -0.3, 9, 34}, {Px - 48, Y + 14, -60, -110, 0.2, -12, 22}};
		Chip(Px - 30, Y + 10, 12, 260, "#C9D0D3", 426);
		Spark(Px - 30, Y + 10, 22, 300);
		Text(Px, 220, L"ÇIT!", "#E9E2D2", 34);
		Snd(ERYTaskSfx::Crack, 0.9, 1.9);
		break;
	}
	case EvOpen:
		Ot = 0;
		Green = 1;
		break;
	default:
		break;
	}
}

void FView::Update(double dt)
{
	const bool bPlay = K.Outcome == 0;
	if (bBot && bPlay)
	{
		for (int I = NumPins - 1; I >= 0; --I) { if (!K.Pins[I].bSet) { mx = PinX(I); my = 480; } }
	}
	const double TX = bPlay && K.bHold && K.Active >= 0 ? PinX(K.Active) : cl(mx, 196, 588);
	PV += ((TX - Px) * 420 - PV * 34) * dt;
	Px += PV * dt;
	if (bPlay) { Ten = K.Ten; TenV = K.TenV; bTen = K.bTension; }
	else { TenV += (((bTen ? 1 : 0) - Ten) * 260 - TenV * 20) * dt; Ten += TenV * dt; }
	BendV += (-Bend * 380 - BendV * 13) * dt;
	Bend += BendV * dt;
	Red *= std::exp(-dt * 4.5);
	Green *= std::exp(-dt * 1.2);
	if (Rnd() < dt * 3)
	{
		FRYPart& Q = Add(FRYPart::Mote, R(60, 740), R(100, 440), 4);
		Q.VY = R(3, 9);
	}
	UpdatePins(dt);
	UpdateEnding(dt);
}

void FView::UpdatePins(double dt)
{
	const bool bPlay = K.Outcome == 0;
	double Want = 0;
	int Under = -1;
	for (int I = 0; I < NumPins; ++I)
	{
		FPinPic& P = Pic[I];
		const double X = PinX(I);
		P.BV += (-P.B * 620 - P.BV * 15) * dt;
		P.B += P.BV * dt;
		P.Glow *= std::exp(-dt * 2.2);
		P.bJig = false;
		if (K.Pins[I].bSet) { P.L = K.Pins[I].Ok; continue; }
		if (K.IsPushed(I))
		{
			P.Off *= std::exp(-dt * 25);
			P.L = K.Pins[I].L + P.Off;
			P.V = 0;
			Want = P.L;
			if (K.IsNear(I))
			{
				P.bJig = true;
				if (Rnd() < dt * 14) { Spark(X + R(-12, 12), Shear, 1, 70); }
				TrembleSnd -= dt;
				if (TrembleSnd <= 0) { TrembleSnd = 0.07; Snd(ERYTaskSfx::Click, 0.14, R(2.2, 2.6)); }
			}
			continue;
		}
		const double Up = bPlay && !K.bHold ? Bump(Px - X) : 0;
		if (Up > 2) { Under = I; }
		P.V -= 1100 * dt;
		P.L += P.V * dt;
		if (P.L < Up)
		{
			if (P.V < -60)
			{
				FRYPart& Q = Add(FRYPart::Ring, X, Rest, 0.2);
				Q.R = 10; Q.Col = RYRgba(233, 226, 210);
				Snd(ERYTaskSfx::Click, 0.2, 1.4);
			}
			P.L = Up;
			P.V = P.V < -40 ? -P.V * 0.28 : 0;
		}
	}
	// the tip ticks against each pin it passes
	if (Under >= 0 && Under != UnderPin) { Snd(ERYTaskSfx::Click, 0.08, 2.1); }
	UnderPin = Under;
	if (K.bHold && !K.bLock && K.Active < 0) { Want = 5; }
	Lift += (Want - Lift) * std::min(1.0, dt * 30);
}

void FView::UpdateEnding(double dt)
{
	if (IsBroken())
	{
		Ot += dt;
		OutT += (1 - OutT) * std::min(1.0, dt * 3);
		for (FFrag& F : Frags)
		{
			F.VY += 620 * dt;
			F.X += F.VX * dt; F.Y += F.VY * dt; F.Rot += F.W * dt;
			if (F.Y > 424)
			{
				if (F.VY > 60) { Snd(ERYTaskSfx::Click, std::min(0.4, F.VY / 900), 1.9); }
				F.Y = 424; F.VY *= -0.35; F.VX *= 0.5; F.W *= 0.35;
				if (std::fabs(F.VY) < 30) { F.Rot += (0 - std::atan2(std::sin(F.Rot), std::cos(F.Rot))) * 0.3; F.W = 0; }
			}
		}
		if (Ot > 1.5 && !HasResult())
		{
			ShowResult(L"Maymuncuk kırıldı", Fmt(L"%d kez zorladın.", K.Miss), Fmt(L"%d / %d pim", K.NumSet(), NumPins), "#D2463A");
		}
	}
	if (IsOpen())
	{
		Ot += dt;
		OutT = eio(cl((Ot - 0.15) / 0.5, 0, 1));
		const double P = cl((Ot - 0.5) / 0.75, 0, 1);
		Rot = eio(P) * HalfTurn;
		if (P > 0 && P < 1)
		{
			RotSnd -= dt;
			if (RotSnd <= 0) { RotSnd = 0.3; Snd(ERYTaskSfx::Ratchet, 0.35, 0.8 + 0.3 * P); }
		}
		if (Ot > 1.15)
		{
			BoltV += ((1 - Bolt) * 320 - BoltV * 16) * dt;
			Bolt += BoltV * dt;
			if (!bClank && Bolt > 0.96)
			{
				bClank = true;
				Shake(8, 0.35);
				K.HoldPicture(0.07);
				Dust(700, 372, 16, 130, RYRgba(225, 215, 195));
				Spark(704, 365, 14, 230);
				Text(690, 300, L"ŞAK!", "#F2A623", 32);
				Green = 1;
				Snd(ERYTaskSfx::Thud, 1, 1.15);
				Snd(ERYTaskSfx::Click, 0.9, 0.6);
			}
		}
		if (Ot > 2.4 && !HasResult())
		{
			ShowResult(L"Kilit açıldı", L"Beş pim de hizada, sürgü çekildi.", Fmt(L"Hata: %d / %d", K.Miss, MaxMiss), "#8CC56E");
		}
	}
}

void FView::PaintBg(FRYCanvas& g)
{
	// the steel door
	g.fillStyle = lg(0, 80, 800, 540, {{0, "#3A4450"}, {0.5, "#2C343E"}, {1, "#1E242C"}});
	g.fillRect(0, 0, 800, 560);
	for (int I = 0; I < 90; ++I)
	{
		const double X = (I * 137) % 800, Y = 80 + (I * 89) % 460;
		ln(g, X, Y, X + 10 + I % 30, Y + (I % 5) - 2, 1, RYRgba(255, 255, 255, 0.02 + (I % 4) * 0.012));
	}
	const double Rust[3][3] = {{60, 130, 34}, {90, 510, 46}, {664, 506, 30}};
	for (const auto& Q : Rust)
	{
		g.fillStyle = rg(Q[0], Q[1], 2, Q[2], {{0, "rgba(120,62,38,0.3)"}, {1, "rgba(140,72,42,0)"}});
		el(g, Q[0], Q[1], Q[2], Q[2]);
		g.fill();
	}
	for (int I = 0; I < 9; ++I)
	{
		for (const double Y : {98.0, 524.0})
		{
			const double X = 44 + I * 82;
			g.fillStyle = "rgba(0,0,0,0.4)";
			el(g, X + 1, Y + 2, 8, 8);
			g.fill();
			g.fillStyle = rg(X - 2, Y - 2, 1, 9, {{0, "#8E9AA6"}, {1, "#3D4752"}});
			el(g, X, Y, 7, 7);
			g.fill();
		}
	}
	// the cut-open lock case
	g.fillStyle = "rgba(0,0,0,0.35)";
	rr(g, 158, 128, 478, 364, 18);
	g.fill();
	g.fillStyle = lg(0, 120, 0, 480, {{0, "#A7B0B6"}, {0.2, "#868F95"}, {1, "#555E65"}});
	rr(g, 150, 120, 478, 364, 18);
	g.fill();
	g.save();
	g.clip();
	for (int X = -200; X < 800; X += 11) { ln(g, X, 490, X + 370, 120, 1.2, "rgba(30,38,46,0.16)"); }
	g.restore();
	g.strokeStyle = "#2A3138";
	g.lineWidth = 4;
	rr(g, 150, 120, 478, 364, 18);
	g.stroke();
	g.strokeStyle = "rgba(255,255,255,0.35)";
	g.lineWidth = 1.5;
	rr(g, 154, 124, 470, 356, 15);
	g.stroke();
	const double Screws[4][2] = {{170, 140}, {608, 140}, {170, 464}, {608, 464}};
	for (const auto& Q : Screws)
	{
		g.fillStyle = "#4D565D";
		el(g, Q[0], Q[1], 8, 8);
		g.fill();
		g.strokeStyle = "#2A3138";
		g.lineWidth = 1.5;
		g.stroke();
		ln(g, Q[0] - 5, Q[1] - 3, Q[0] + 5, Q[1] + 3, 2.4, "#262D33");
	}
	// the pin chambers
	for (int I = 0; I < NumPins; ++I)
	{
		const double X = PinX(I);
		g.fillStyle = lg(X - 18, 0, X + 18, 0, {{0, "#0E1216"}, {0.5, "#242B32"}, {1, "#0B0E12"}});
		g.beginPath();
		g.moveTo(X - 17, 320); g.lineTo(X - 17, 160); g.quadraticCurveTo(X - 17, 150, X - 8, 150);
		g.lineTo(X + 8, 150); g.quadraticCurveTo(X + 17, 150, X + 17, 160); g.lineTo(X + 17, 320);
		g.closePath();
		g.fill();
		g.strokeStyle = "rgba(20,26,32,0.8)";
		g.lineWidth = 2;
		g.stroke();
		ln(g, X + 18.5, 162, X + 18.5, 316, 1.2, "rgba(255,255,255,0.35)");
	}
	// the door frame with the strike plate
	g.fillStyle = lg(712, 0, 780, 0, {{0, "#5A4636"}, {1, "#3A2C21"}});
	g.fillRect(714, 220, 86, 320);
	g.fillStyle = "rgba(0,0,0,0.4)";
	g.fillRect(706, 220, 8, 320);
	g.fillStyle = lg(714, 0, 734, 0, {{0, "#AEB7BC"}, {1, "#6C757B"}});
	rr(g, 714, 296, 18, 144, 4);
	g.fill();
	g.strokeStyle = "#2A3138";
	g.lineWidth = 2;
	g.stroke();
	for (const double Y : {308.0, 428.0})
	{
		g.fillStyle = "#3B4349";
		el(g, 723, Y, 4, 4);
		g.fill();
	}
	g.fillStyle = "#0A0D10";
	g.fillRect(714, 328, 66, 80);
}

void FView::Spring(FRYCanvas& g, double X, double Y0, double Y1, double Sh)
{
	const int N = 8;
	const double H = (Y1 - Y0) / N;
	for (int I = 0; I < N; ++I)
	{
		const double Y = Y0 + I * H;
		ln(g, X + 11 + Sh, Y + H * 0.5, X - 11 + Sh, Y + H, 2.6, "#59636A");
	}
	for (int I = 0; I < N; ++I)
	{
		const double Y = Y0 + I * H;
		ln(g, X - 11 + Sh, Y, X + 11 + Sh, Y + H * 0.5, 4, "#2E363C");
		ln(g, X - 11 + Sh, Y, X + 11 + Sh, Y + H * 0.5, 2.6, "#C9D2D7");
	}
}

void FView::Scene(FRYCanvas& g)
{
	const double C = std::cos(Rot);
	const double DX = IsOpen() ? 0 : 3 * Ten;
	// the bolt and its gear
	const double BX = -62 * Bolt;
	g.fillStyle = "rgba(0,0,0,0.5)";
	rr(g, 624, 316, 84, 104, 8);
	g.fill();
	g.fillStyle = lg(0, 334, 0, 402, {{0, "#DDE3E6"}, {0.25, "#A9B2B7"}, {1, "#596268"}});
	rr(g, 640 + BX, 334, 126, 68, 7);
	g.fill();
	g.strokeStyle = "#2A3138";
	g.lineWidth = 2.5;
	g.stroke();
	ln(g, 650 + BX, 344, 756 + BX, 344, 2, "rgba(255,255,255,0.6)");
	for (int I = 0; I < 3; ++I) { ln(g, 722 + BX + I * 12, 346, 722 + BX + I * 12, 392, 2, "rgba(40,48,54,0.4)"); }
	g.fillStyle = lg(0, 306, 0, 430, {{0, "#808A90"}, {1, "#465057"}});
	rr(g, 626, 306, 56, 124, 8);
	g.fill();
	g.strokeStyle = "#2A3138";
	g.lineWidth = 3;
	g.stroke();
	g.save();
	g.translate(654, 368);
	g.rotate(Rot);
	g.fillStyle = "#B98532";
	el(g, 0, 0, 20, 20);
	g.fill();
	g.strokeStyle = "#5C3F14";
	g.lineWidth = 2;
	g.stroke();
	g.fillStyle = "#E3BC63";
	rr(g, -5, -26, 10, 26, 4);
	g.fill();
	g.stroke();
	g.restore();

	// the brass plug: turning, it is squashed and its light moves
	g.save();
	g.beginPath();
	g.rect(152, Shear, 476, 112);
	g.clip();
	g.fillStyle = lg(0, Shear, 0, Shear + 112, {{0, "#8E6420"}, {cl(0.3 + 0.35 * std::sin(Rot), 0, 1), "#E0B559"}, {0.8, "#A87A2C"}, {1, "#6F4C17"}});
	g.fillRect(152, Shear, 476, 112);
	for (int X = 0; X < 760; X += 11) { ln(g, X, Shear, X + 112, Shear + 112, 1.1, RYRgba(80, 50, 10, 0.2 * C)); }
	if (C >= 0.05)
	{
		g.translate(0, 374);
		g.scale(1, std::max(0.02, C));
		g.translate(DX, -374);
		g.fillStyle = lg(0, 388, 0, 430, {{0, "#0D0A06"}, {1, "#2A1D0C"}});
		g.beginPath();
		g.moveTo(140, 388); g.lineTo(596, 388); g.quadraticCurveTo(606, 390, 606, 400); g.lineTo(606, 429); g.lineTo(140, 429);
		g.closePath();
		g.fill();
		ln(g, 152, 429, 606, 429, 2, "rgba(255,220,140,0.4)");
		for (int I = 0; I < NumPins; ++I)
		{
			const double X = PinX(I);
			g.fillStyle = lg(X - 17, 0, X + 17, 0, {{0, "#120D06"}, {0.5, "#33240F"}, {1, "#0E0A05"}});
			g.fillRect(X - 17, Shear, 34, 76);
			ln(g, X - 17, Shear, X - 17, 388, 1.5, "rgba(50,32,8,0.9)");
			ln(g, X + 18, Shear, X + 18, 388, 1.2, "rgba(255,225,150,0.4)");
		}
		if (IsOpen()) { for (int I = 0; I < NumPins; ++I) { KeyPin(g, I, 0, 0); } }
	}
	g.restore();

	if (!IsOpen() || OutT < 0.98) { Wrench(g); Pick(g); }

	for (int I = 0; I < NumPins; ++I)
	{
		const FPin& P = K.Pins[I];
		const FPinPic& Q = Pic[I];
		const double X = PinX(I);
		const double J = Q.bJig ? std::sin(t * 70) * 1.5 : 0, JY = Q.bJig ? std::sin(t * 53) : 0;
		const double Top = Rest - Q.L - Q.B - P.Len + JY - DriverLen;
		Spring(g, X, 156, Top, J * 0.5 + (Q.V < -50 ? std::sin(t * 60) * 1.5 : 0));
		g.fillStyle = lg(X - 14, 0, X + 14, 0, {{0, "#5D676D"}, {0.3, "#E4EAED"}, {0.6, "#A2ACB2"}, {1, "#4B545A"}});
		rr(g, X - 14 + J, Top, 28, DriverLen, 4);
		g.fill();
		g.strokeStyle = "#22292E";
		g.lineWidth = 2;
		g.stroke();
		ln(g, X - 13 + J, Top + 12, X + 13 + J, Top + 12, 1.5, "rgba(30,38,44,0.35)");
		if (!IsOpen()) { KeyPin(g, I, J, JY); }
		if (P.bSet || Q.bJig)
		{
			const double A = P.bSet ? 0.4 + Q.Glow * 0.6 : 0.5 + 0.4 * std::sin(t * 22);
			const FRYCol Col = P.bSet ? RYRgba(140, 215, 110, A) : RYRgba(255, 205, 90, A);
			g.save();
			g.globalCompositeOperation = ERYComp::Lighter;
			g.fillStyle = rg(X, Shear, 1, 34, {{0, Col}, {1, Col.WithAlpha(0)}});
			el(g, X, Shear, 34, 15);
			g.fill();
			g.restore();
		}
		g.fillStyle = "#1B2228";
		el(g, X, 137, 6.5, 6.5);
		g.fill();
		g.fillStyle = P.bSet ? "#8CD76E" : Q.bJig ? "#F2C14E" : "#4A3A34";
		el(g, X, 137, 4.2, 4.2);
		g.fill();
	}

	// the shear line
	g.save();
	g.setLineDash({9, 6});
	g.lineDashOffset = -t * 8;
	ln(g, 156, Shear, 624, Shear, 2.2, RYRgba(242, 166, 35, 0.6 + 0.2 * std::sin(t * 3)));
	g.restore();
	g.font(11);
	g.textAlign = ERYAlign::Right;
	g.fillStyle = "rgba(20,24,31,0.8)";
	rr(g, 70, Shear - 9, 76, 18, 6);
	g.fill();
	g.fillStyle = "#F2A623";
	g.fillText(L"kesme hattı", 140, Shear + 4);
	g.textAlign = ERYAlign::Left;

	for (const FFrag& F : Frags)
	{
		g.save();
		g.translate(F.X, F.Y);
		g.rotate(F.Rot);
		ln(g, -F.Len / 2, 0, F.Len / 2, 0, 6, "#2A3036");
		ln(g, -F.Len / 2, 0, F.Len / 2, 0, 3.6, "#C9D0D3");
		g.restore();
	}

	// now and then a shine runs over the case
	const double SX = 150 + std::fmod(t * 120, 1400);
	if (SX < 640)
	{
		g.save();
		rr(g, 150, 120, 478, 364, 18);
		g.clip();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = "rgba(255,255,255,0.05)";
		g.beginPath();
		g.moveTo(SX, 120); g.lineTo(SX + 50, 120); g.lineTo(SX - 60, 490); g.lineTo(SX - 110, 490);
		g.fill();
		g.restore();
	}

	Inset(g);
	DrawParts(g);
	if (Red > 0.03)
	{
		g.fillStyle = rg(400, 310, 120, 470, {{0, RYRgba(184, 50, 42, Red * 0.12)}, {1, RYRgba(184, 50, 42, Red * 0.65)}});
		g.fillRect(0, 60, 800, 500);
	}
	if (Green > 0.03 && IsOpen())
	{
		g.fillStyle = RYRgba(140, 215, 110, Green * 0.12);
		g.fillRect(0, 60, 800, 500);
	}
}

void FView::KeyPin(FRYCanvas& g, int I, double J, double JY)
{
	const double YB = Rest - Pic[I].L - Pic[I].B + JY, Y = YB - K.Pins[I].Len, X = PinX(I) + J;
	g.beginPath();
	g.moveTo(X - 14, Y + 3); g.quadraticCurveTo(X - 14, Y, X - 11, Y);
	g.lineTo(X + 11, Y); g.quadraticCurveTo(X + 14, Y, X + 14, Y + 3);
	g.lineTo(X + 14, YB - 12); g.lineTo(X + 4, YB); g.lineTo(X - 4, YB); g.lineTo(X - 14, YB - 12);
	g.closePath();
	g.fillStyle = lg(X - 14, 0, X + 14, 0, {{0, "#8F6420"}, {0.3, "#FFE4A0"}, {0.6, "#D9A646"}, {1, "#7A5216"}});
	g.fill();
	g.strokeStyle = "#3F2A0A";
	g.lineWidth = 2;
	g.stroke();
	ln(g, X - 13, YB - 12, X + 13, YB - 12, 1.3, "rgba(70,45,10,0.5)");
}

void FView::Wrench(FRYCanvas& g)
{
	const double Gone = IsBroken() ? 0 : OutT * 260;
	const auto Shape = [&g]()
	{
		g.beginPath();
		g.moveTo(62, 0); g.lineTo(-42, 0); g.quadraticCurveTo(-60, 0, -62, 16); g.lineTo(-74, 92);
	};
	g.save();
	g.translate(172 - Gone, 424);
	g.rotate(-Ten * 0.13);
	g.lineCap = ERYCap::Butt;
	Shape();
	g.strokeStyle = "#1F262B";
	g.lineWidth = 12;
	g.stroke();
	Shape();
	g.strokeStyle = "#7E898F";
	g.lineWidth = 8;
	g.stroke();
	g.save();
	g.translate(-1, -2);
	Shape();
	g.strokeStyle = "#D5DCE0";
	g.lineWidth = 2;
	g.stroke();
	g.restore();
	g.lineCap = ERYCap::Round;
	ln(g, -67, 48, -74, 92, 16, "#1F262B");
	ln(g, -67, 48, -74, 92, 12, "#E0662A");
	for (int I = 0; I < 4; ++I) { ln(g, -73 - I * 1.6, 52 + I * 11, -61 - I * 1.6, 54 + I * 11, 1.6, "rgba(60,20,5,0.45)"); }
	g.restore();
	if (Ten > 0.3 && K.Outcome == 0)
	{
		// which way it pulls
		const FRYCol Col = RYRgba(242, 166, 35, cl(Ten * (0.6 + 0.3 * std::sin(t * 9)), 0, 1));
		g.strokeStyle = Col;
		g.lineWidth = 4;
		g.beginPath();
		g.arc(172, 424, 100, 1.74, 2.0);
		g.stroke();
		g.save();
		g.translate(172 + 100 * std::cos(1.72), 424 + 100 * std::sin(1.72));
		g.rotate(1.72 - 1.57);
		g.fillStyle = Col;
		g.beginPath();
		g.moveTo(12, 0); g.lineTo(-3, -8); g.lineTo(-3, 8);
		g.fill();
		g.restore();
	}
}

void FView::Pick(FRYCanvas& g)
{
	const bool bBr = IsBroken();
	const double X = Px - (bBr ? OutT * 120 + 60 : OutT * 560);
	const double W = std::sin(t * 2.3) * 0.6;
	const double J = K.Active >= 0 && Pic[K.Active].bJig ? std::sin(t * 64) * 1.1 : 0;
	const double TY = Rest + 2 - Lift + W + J, B = Bend;
	const double Y1 = 415 - Lift * 0.25 + W, HX = X - 400, Y2 = 432 + Lift * 0.55 + B * 0.8;
	const auto Shape = [&]()
	{
		g.beginPath();
		if (bBr) { g.moveTo(X - 20, Y1); }
		else
		{
			g.moveTo(X + 3, TY);
			g.bezierCurveTo(X + 3, TY + 12, X - 8, TY + 12, X - 18, TY + 13);
			g.bezierCurveTo(X - 32, TY + 14, X - 38, Y1 + B * 0.4, X - 64, Y1 + B * 0.7);
		}
		g.quadraticCurveTo(X - 190, Y1 + B * 1.5, HX, Y2);
	};
	g.save();
	Shape();
	g.strokeStyle = "#1F262B";
	g.lineWidth = 8;
	g.stroke();
	Shape();
	g.strokeStyle = "#B9C3C8";
	g.lineWidth = 5;
	g.stroke();
	g.translate(0, -1.4);
	Shape();
	g.strokeStyle = "rgba(255,255,255,0.75)";
	g.lineWidth = 1.4;
	g.stroke();
	g.restore();
	ln(g, HX - 110, Y2 + 8, HX, Y2, 24, "#1F262B");
	ln(g, HX - 110, Y2 + 8, HX, Y2, 19, "#2F4B71");
	ln(g, HX - 110, Y2 + 3, HX, Y2 - 5, 3, "rgba(255,255,255,0.28)");
	for (int I = 0; I < 5; ++I) { ln(g, HX - 12 - I * 15, Y2 - 8 + I, HX - 12 - I * 15, Y2 + 10 + I, 2, "rgba(0,0,0,0.3)"); }
}

void FView::Inset(FRYCanvas& g)
{
	// the lock's face: how far the plug has turned
	const double X = 702, Y = 178, Rad = 50;
	const double A = IsOpen() ? Rot : Ten * 0.035 + std::sin(t * 50) * 0.006 * Red;
	g.fillStyle = "rgba(20,24,31,0.92)";
	rr(g, 640, 112, 124, 146, 14);
	g.fill();
	g.strokeStyle = "rgba(233,226,210,0.2)";
	g.lineWidth = 1.5;
	g.stroke();
	g.fillStyle = lg(X - Rad, Y - Rad, X + Rad, Y + Rad, {{0, "#C3CBD0"}, {1, "#5A646B"}});
	el(g, X, Y, Rad, Rad);
	g.fill();
	g.strokeStyle = "#20272C";
	g.lineWidth = 3;
	g.stroke();
	ln(g, X, Y - Rad + 3, X, Y - 37, 3, "#F2A623");
	g.save();
	g.translate(X, Y);
	g.rotate(A);
	g.fillStyle = rg(-9, -12, 4, 42, {{0, "#FFE4A0"}, {0.6, "#CF9C3E"}, {1, "#8A6020"}});
	el(g, 0, 0, 34, 34);
	g.fill();
	g.strokeStyle = "#4A320D";
	g.lineWidth = 2;
	g.stroke();
	g.fillStyle = "#120C05";
	el(g, 0, -8, 8, 9);
	g.fill();
	g.beginPath();
	g.moveTo(-5, -6); g.lineTo(-5, 4); g.lineTo(-1, 8); g.lineTo(-5, 12); g.lineTo(-5, 22); g.lineTo(5, 22); g.lineTo(5, -6);
	g.fill();
	ln(g, 0, -33, 0, -27, 3, "#4A320D");
	g.restore();
	g.font(13);
	g.textAlign = ERYAlign::Center;
	g.fillStyle = "#E9E2D2";
	const double Deg = A * 57.3;
	g.fillText(Deg < 3 ? Fmt(L"Göbek %.1f°", std::max(0.0, Deg)) : Fmt(L"Göbek %.0f°", Deg), X, 248);
	g.textAlign = ERYAlign::Left;
}

void FView::Hud(FRYCanvas& g)
{
	g.font(13);
	g.fillStyle = "rgba(233,226,210,0.8)";
	g.textAlign = ERYAlign::Right;
	g.fillText(L"Maymuncuk", 652, 44);
	const double Left = K.Param(ParamSecondsLeft, 0) - K.Time();
	if (Left > 0 && K.Outcome == 0)
	{
		g.fillStyle = Left < 10 ? "#E85D4A" : "rgba(233,226,210,0.72)";
		g.fillText(Fmt(L"Ceza: %d sn", int(std::ceil(Left))), 560, 44);
	}
	g.textAlign = ERYAlign::Left;
	for (int I = 0; I < MaxMiss; ++I)
	{
		const bool bDead = I >= MaxMiss - K.Miss;
		const char* Col = bDead ? "#B8322A" : "#C9D0D3";
		g.save();
		g.translate(668 + I * 36, 40);
		if (bDead)
		{
			g.globalAlpha = 0.75;
			ln(g, 0, 14, 5, 0, 4, Col);
			g.translate(5, -1);
			g.rotate(0.6);
			ln(g, 2, -3, 6, -15, 3, Col);
		}
		else
		{
			ln(g, 2, 12, 10, -12, 3, Col);
			ln(g, 10, -12, 15, -13, 3, Col);
			ln(g, 0, 18, 4, 6, 7, "#2F4B71");
		}
		g.restore();
	}
}

void FView::Cursor(FRYCanvas& g)
{
	// a little mouse showing which buttons are held
	g.translate(mx, cl(my, 450, 520));
	g.globalAlpha = 0.92;
	g.fillStyle = "#E9E2D2";
	rr(g, -11, -14, 22, 32, 11);
	g.fill();
	g.strokeStyle = "#14181F";
	g.lineWidth = 2;
	g.stroke();
	g.save();
	g.clip();
	if (K.bHold) { g.fillStyle = "#E0662A"; g.fillRect(-11, -14, 11, 14); }
	if (bTen) { g.fillStyle = "#F2A623"; g.fillRect(0, -14, 11, 14); }
	g.restore();
	ln(g, 0, -13, 0, 0, 1.6, "#14181F");
	ln(g, -10, 0, 10, 0, 1.6, "#14181F");
}

} // namespace RYLockPick

std::unique_ptr<FRYTaskLogic> RYMakeLockPickLogic()
{
	return std::make_unique<RYLockPick::FLogic>();
}

std::unique_ptr<FRYTaskView> RYMakeLockPickView(FRYTaskLogic& InLogic)
{
	return std::make_unique<RYLockPick::FView>(static_cast<RYLockPick::FLogic&>(InLogic));
}
