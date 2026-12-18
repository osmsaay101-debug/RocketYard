// Rocket Yard - G-22: the shared part of the 2D task screens (see RYTaskGame.h). Plain C++, no engine headers.
#include "UI/TaskScreen/RYTaskGame.h"

#include <algorithm>
#include <cstdarg>
#include <cwchar>

// ---------------------------------------------------------------------------------------------------- time and input

void FRYTaskView::Drain()
{
	// an event's effect may cause another one
	for (int Guard = 0; Guard < 8 && !Logic.Events.empty(); ++Guard)
	{
		std::vector<FRYTaskEvent> Now;
		Now.swap(Logic.Events);
		for (const FRYTaskEvent& E : Now) { OnEvent(E); }
	}
}

void FRYTaskView::Tick(double RealDt)
{
	if (!bBegun)
	{
		bBegun = true;
		OnBegin();
		Drain();
	}
	// the rules follow the real clock (the server's copy does too); after a long hitch they catch up over a few frames
	StepAcc = std::min(StepAcc + RealDt, 20.0);
	int Steps = 0;
	while (StepAcc >= FRYTaskLogic::Dt && Steps < 30)
	{
		StepAcc -= FRYTaskLogic::Dt;
		++Steps;
		Logic.Step();
		Drain();
		if (bBot && Logic.Outcome == 0)
		{
			std::vector<FRYTaskInput> Moves;
			Logic.Bot(Moves);
			for (const FRYTaskInput& In : Moves) { Send(In.Id, In.A, In.B); }
		}
	}
	if (!Logic.IsFrozen())
	{
		const double dt = cl(RealDt, 0.0, 1.0 / 30.0);
		t += dt;
		Update(dt);
		Drain();
		UpdateParts(dt);
		if (ShakeT > 0) { ShakeT -= dt; }
	}
	if (bResult) { ResultT += RealDt; }
}

void FRYTaskView::MouseDown(int Button)
{
	if (bResult)
	{
		if (Button == 0 && ResultT > 0.3 && InBtn()) { bCloseAsked = true; }
		return;
	}
	OnDown(Button);
}

void FRYTaskView::Send(int Id, int A, int B)
{
	if (Logic.Outcome != 0) { return; }
	FRYTaskInput In;
	In.Step = Logic.StepIndex;
	In.Id = uint8_t(Id);
	In.A = int16_t(std::max(-32768, std::min(32767, A)));
	In.B = int16_t(std::max(-32768, std::min(32767, B)));
	Outbox.push_back(In);
	Logic.Input(In);
	Drain();
}

void FRYTaskView::SendAim(int Id, double X, double Y, int MinSteps, int MinMove)
{
	const int A = int(std::floor(X + 0.5)), B = int(std::floor(Y + 0.5));
	const auto It = LastAim.find(Id);
	if (It != LastAim.end())
	{
		const FRYTaskInput& L = It->second;
		if (std::abs(A - L.A) < MinMove && std::abs(B - L.B) < MinMove) { return; }
		if (Logic.StepIndex - L.Step < MinSteps) { return; }
	}
	FRYTaskInput& L = LastAim[Id];
	L.Step = Logic.StepIndex;
	L.A = int16_t(A);
	L.B = int16_t(B);
	Send(Id, A, B);
}

void FRYTaskView::ShowResult(const std::wstring& InTitle, const std::wstring& Sub, const std::wstring& Reward, const FRYCol& Col)
{
	if (bResult) { return; }
	bResult = true;
	ResultT = 0;
	RTitle = InTitle;
	RSub = Sub;
	RReward = bServerSaid && !ServerReward.empty() ? ServerReward : Reward;
	RCol = Col;
	bHover = InBtn();
	FitServerWord();
}

void FRYTaskView::FitServerWord()
{
	// the two copies of the rules always agree; should they ever not, the server is right
	if (bResult && bServerSaid && bServerGood != (Logic.Outcome == 1))
	{
		RTitle = bServerGood ? L"Oldu" : L"Olmadı";
		RSub.clear();
		RCol = bServerGood ? FRYCol("#8CC56E") : FRYCol("#D2463A");
	}
}

void FRYTaskView::ServerResult(bool bGood, const std::wstring& Reward)
{
	bServerSaid = true;
	bServerGood = bGood;
	ServerReward = Reward;
	if (bResult && !Reward.empty()) { RReward = Reward; }
	FitServerWord();
}

// ---------------------------------------------------------------------------------------------------- helpers

void FRYTaskView::rr(FRYCanvas& g, double X, double Y, double W, double H, double Rad)
{
	Rad = std::min(Rad, std::min(std::fabs(W) / 2, std::fabs(H) / 2));
	g.beginPath();
	g.moveTo(X + Rad, Y);
	g.arcTo(X + W, Y, X + W, Y + H, Rad);
	g.arcTo(X + W, Y + H, X, Y + H, Rad);
	g.arcTo(X, Y + H, X, Y, Rad);
	g.arcTo(X, Y, X + W, Y, Rad);
	g.closePath();
}

FRYPaint FRYTaskView::lg(double X0, double Y0, double X1, double Y1, std::initializer_list<FRYStop> St)
{
	FRYPaint P = FRYCanvas::createLinearGradient(X0, Y0, X1, Y1);
	P.Stops.assign(St.begin(), St.end());
	return P;
}

FRYPaint FRYTaskView::rg(double X, double Y, double R0, double R1, std::initializer_list<FRYStop> St)
{
	FRYPaint P = FRYCanvas::createRadialGradient(X, Y, R0, X, Y, R1);
	P.Stops.assign(St.begin(), St.end());
	return P;
}

void FRYTaskView::el(FRYCanvas& g, double X, double Y, double RX, double RY, double Rot)
{
	g.beginPath();
	g.ellipse(X, Y, std::max(0.0, RX), std::max(0.0, RY), Rot, 0, 6.2832);
}

void FRYTaskView::ln(FRYCanvas& g, double X0, double Y0, double X1, double Y1, double Width, const FRYPaint& Col)
{
	g.strokeStyle = Col;
	g.lineWidth = Width;
	g.beginPath();
	g.moveTo(X0, Y0);
	g.lineTo(X1, Y1);
	g.stroke();
}

std::wstring FRYTaskView::Fmt(const wchar_t* Format, ...)
{
	wchar_t Buf[256];
	va_list Args;
	va_start(Args, Format);
	const int N = std::vswprintf(Buf, 256, Format, Args);
	va_end(Args);
	return N > 0 ? std::wstring(Buf, size_t(N)) : std::wstring();
}

std::shared_ptr<const FRYBitmap> FRYTaskView::Layer(FRYCanvas& g, int Key, const std::function<void(FRYCanvas&)>& Paint)
{
	const double S = g.GetScale();
	auto& Slot = Layers[Key];
	if (!Slot.second || std::fabs(Slot.first - S) > 1.0e-6)
	{
		FRYCanvas C(800, 560, S);
		C.lineCap = ERYCap::Round;
		C.lineJoin = ERYJoin::Round;
		Paint(C);
		std::shared_ptr<FRYBitmap> B = std::make_shared<FRYBitmap>();
		C.Render(*B);
		Slot = {S, B};
	}
	return Slot.second;
}

// ---------------------------------------------------------------------------------------------------- particles

FRYPart& FRYTaskView::Add(FRYPart::EKind K, double X, double Y, double Life)
{
	if (Parts.size() >= 360) { Parts.erase(Parts.begin()); }
	Parts.emplace_back();
	FRYPart& Q = Parts.back();
	Q.K = K; Q.X = X; Q.Y = Y; Q.Life = Q.Max = std::max(0.01, Life);
	Q.Ph = R(0, 6.28);
	return Q;
}

void FRYTaskView::Dust(double X, double Y, int N, double Speed, const FRYCol& Col)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = R(0, 6.28);
		FRYPart& Q = Add(FRYPart::Dust, X + R(-10, 10), Y + R(-4, 4), R(0.6, 1.2));
		Q.VX = std::cos(A) * Speed * R(0.4, 1);
		Q.VY = std::sin(A) * Speed * 0.35 * R(0.4, 1) - 14;
		Q.R = R(6, 13); Q.A = 0.4; Q.Col = Col;
	}
}

void FRYTaskView::Spark(double X, double Y, int N, double Speed)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = R(0, 6.28), S = Speed * R(0.3, 1);
		FRYPart& Q = Add(FRYPart::Spark, X, Y, R(0.25, 0.6));
		Q.VX = std::cos(A) * S;
		Q.VY = std::sin(A) * S - Speed * 0.3;
	}
}

void FRYTaskView::Chip(double X, double Y, int N, double Speed, const FRYCol& Col, double Floor)
{
	for (int I = 0; I < N; ++I)
	{
		const double A = R(3.5, 5.9), S = Speed * R(0.4, 1);
		FRYPart& Q = Add(FRYPart::Chip, X, Y, R(0.6, 1.1));
		Q.VX = std::cos(A) * S;
		Q.VY = std::sin(A) * S;
		Q.Rot = R(0, 6); Q.VR = R(-14, 14); Q.S = R(2, 5); Q.Col = Col; Q.Fl = Floor;
	}
}

void FRYTaskView::Text(double X, double Y, const std::wstring& S, const FRYCol& Col, double Size)
{
	FRYPart& Q = Add(FRYPart::Txt, X, Y, 0.95);
	Q.Text = S; Q.Col = Col; Q.Size = Size;
}

void FRYTaskView::Ring(double X, double Y, double Rad, const FRYCol& Col)
{
	FRYPart& Q = Add(FRYPart::Ring, X, Y, 0.35);
	Q.R = Rad; Q.Col = Col;
}

void FRYTaskView::UpdateParts(double dt)
{
	for (size_t I = Parts.size(); I-- > 0;)
	{
		FRYPart& Q = Parts[I];
		Q.Life -= dt;
		if (Q.Life <= 0)
		{
			Parts.erase(Parts.begin() + std::ptrdiff_t(I));
			continue;
		}
		switch (Q.K)
		{
		case FRYPart::Dust:
			Q.X += (Q.VX + std::sin(t * 2 + Q.Ph) * 5) * dt; Q.Y += Q.VY * dt;
			Q.VX *= 1 - 3 * dt; Q.VY *= 1 - 2 * dt; Q.R += 16 * dt;
			break;
		case FRYPart::Spark:
			Q.VY += 520 * dt; Q.X += Q.VX * dt; Q.Y += Q.VY * dt;
			break;
		case FRYPart::Chip:
		case FRYPart::Sweat:
			Q.VY += 700 * dt; Q.X += Q.VX * dt; Q.Y += Q.VY * dt;
			if (Q.K == FRYPart::Chip) { Q.Rot += Q.VR * dt; }
			if (Q.Fl > 0 && Q.Y > Q.Fl)
			{
				if (Q.K == FRYPart::Sweat)
				{
					const double X = Q.X, Y = Q.Fl;
					Parts.erase(Parts.begin() + std::ptrdiff_t(I));
					Ring(X, Y, 7, FRYCol("#BEDCEB"));
				}
				else
				{
					Q.Y = Q.Fl; Q.VY *= -0.4; Q.VX *= 0.6; Q.VR *= 0.5;
				}
			}
			break;
		case FRYPart::Txt: Q.Y -= 34 * dt; break;
		case FRYPart::Mote: Q.X += std::sin(t + Q.Ph) * 8 * dt; Q.Y += Q.VY * dt; break;
		default: break;
		}
	}
}

void FRYTaskView::DrawParts(FRYCanvas& g)
{
	for (const FRYPart& Q : Parts)
	{
		const double A = cl(Q.Life / Q.Max, 0, 1);
		switch (Q.K)
		{
		case FRYPart::Dust:
			g.fillStyle = rg(Q.X, Q.Y, 0, Q.R, {{0, Q.Col.WithAlpha(Q.A * A)}, {1, Q.Col.WithAlpha(0)}});
			el(g, Q.X, Q.Y, Q.R, Q.R);
			g.fill();
			break;
		case FRYPart::Spark:
			g.save();
			g.globalCompositeOperation = ERYComp::Lighter;
			g.lineCap = ERYCap::Round;
			ln(g, Q.X, Q.Y, Q.X - Q.VX * 0.03, Q.Y - Q.VY * 0.03, 2, RYRgba(255, 130 + 110 * A, 70, A));
			g.restore();
			break;
		case FRYPart::Chip:
			g.save();
			g.globalAlpha = std::min(1.0, A * 2);
			g.translate(Q.X, Q.Y);
			g.rotate(Q.Rot);
			g.fillStyle = Q.Col;
			g.beginPath();
			g.moveTo(-Q.S, -Q.S * 0.5); g.lineTo(Q.S, -Q.S * 0.3); g.lineTo(Q.S * 0.4, Q.S * 0.6);
			g.closePath();
			g.fill();
			g.restore();
			break;
		case FRYPart::Sweat:
			g.save();
			g.translate(Q.X, Q.Y);
			g.rotate(std::atan2(Q.VY, Q.VX) + 1.57);
			g.fillStyle = RYRgba(190, 225, 240, 0.9);
			g.beginPath();
			g.moveTo(0, -Q.S * 2);
			g.quadraticCurveTo(Q.S * 1.3, Q.S * 0.4, 0, Q.S);
			g.quadraticCurveTo(-Q.S * 1.3, Q.S * 0.4, 0, -Q.S * 2);
			g.fill();
			g.fillStyle = "#FFFFFF";
			el(g, -Q.S * 0.3, 0, Q.S * 0.25, Q.S * 0.4);
			g.fill();
			g.restore();
			break;
		case FRYPart::Ring:
			g.strokeStyle = Q.Col.WithAlpha(A);
			g.lineWidth = 3 * A + 0.5;
			el(g, Q.X, Q.Y, Q.R * (1.3 - A), Q.R * (1.3 - A));
			g.stroke();
			break;
		case FRYPart::Mote:
			g.fillStyle = RYRgba(255, 235, 190, 0.35 * std::sin(A * 3.14159265));
			el(g, Q.X, Q.Y, 1.4, 1.4);
			g.fill();
			break;
		case FRYPart::Txt:
		{
			const double P = 1 - A, S = P < 0.18 ? eob(P / 0.18) : 1;
			g.save();
			g.translate(Q.X, Q.Y);
			g.scale(S, S);
			g.textAlign = ERYAlign::Center;
			g.font(Q.Size);
			g.globalAlpha = std::min(1.0, A * 2.2);
			g.lineWidth = 4;
			g.lineJoin = ERYJoin::Round;
			g.strokeStyle = RYRgba(15, 12, 10, 0.85);
			g.strokeText(Q.Text, 0, 0);
			g.fillStyle = Q.Col;
			g.fillText(Q.Text, 0, 0);
			g.restore();
			break;
		}
		default: break;
		}
	}
}

// ---------------------------------------------------------------------------------------------------- the panel

void FRYTaskView::DrawResult(FRYCanvas& g)
{
	const double P = cl((ResultT - 0.1) / 0.45, 0, 1);
	if (P <= 0) { return; }
	const double S = eob(P);
	g.fillStyle = RYRgba(8, 10, 14, 0.5 * P);
	rr(g, 20, 80, 760, 460, 14);
	g.fill();
	g.save();
	g.translate(400, 300); g.scale(S, S); g.translate(-400, -300);
	g.fillStyle = RYRgba(0, 0, 0, 0.4);
	rr(g, 229, 190, 350, 230, 18);
	g.fill();
	rr(g, 225, 182, 350, 230, 18);
	g.fillStyle = "#14181F";
	g.fill();
	g.strokeStyle = RCol;
	g.lineWidth = 3;
	g.stroke();
	g.textAlign = ERYAlign::Center;
	g.fillStyle = RCol;
	g.font(32);
	g.fillText(RTitle, 400, 232);
	g.fillStyle = RYRgba(233, 226, 210, 0.85);
	g.font(15, false);
	g.fillText(RSub, 400, 266);
	g.fillStyle = "#E9E2D2";
	double Px = 26;
	g.font(Px);
	const double Wide = g.measureText(RReward);
	if (Wide > 320) { Px *= 320 / Wide; g.font(Px); }
	g.fillText(RReward, 400, 312);
	rr(g, 330, 350, 140, 44, 12);
	g.fillStyle = bHover ? "#F07A3C" : "#E0662A";
	g.fill();
	g.fillStyle = "#E9E2D2";
	g.font(18);
	g.fillText(L"Tamam", 400, 378);
	g.restore();
}

void FRYTaskView::Pointer(FRYCanvas& g)
{
	g.save();
	g.translate(mx, my);
	g.beginPath();
	g.moveTo(0, 0); g.lineTo(0, 20); g.lineTo(5, 15.5); g.lineTo(9, 23); g.lineTo(12.5, 21.2); g.lineTo(8.8, 14); g.lineTo(15, 13.5);
	g.closePath();
	g.fillStyle = "#E9E2D2";
	g.fill();
	g.strokeStyle = "#14181F";
	g.lineWidth = 2;
	g.stroke();
	g.restore();
}

void FRYTaskView::Draw(FRYCanvas& g)
{
	g.lineCap = ERYCap::Round;
	g.lineJoin = ERYJoin::Round;
	rr(g, 8, 8, 784, 544, 22);
	g.fillStyle = "#14181F";
	g.fill();
	g.lineWidth = 2;
	g.strokeStyle = RYRgba(233, 226, 210, 0.16);
	g.stroke();
	g.save();
	rr(g, 20, 80, 760, 460, 14);
	g.clip();
	g.fillStyle = "#0D1015";
	g.fillRect(0, 60, 800, 500);
	if (ShakeT > 0 && !Logic.IsFrozen())
	{
		const double A = ShakeA * (ShakeT / ShakeD);
		const double SX = R(-A, A), SY = R(-A, A);
		g.translate(SX, SY);
	}
	g.drawImage(Layer(g, -1, [this](FRYCanvas& C) { PaintBg(C); }), 0, 0);
	g.save();
	Scene(g);
	g.restore();
	g.restore();
	rr(g, 20, 80, 760, 460, 14);
	g.strokeStyle = RYRgba(0, 0, 0, 0.55);
	g.lineWidth = 3;
	g.stroke();
	g.textAlign = ERYAlign::Left;
	g.fillStyle = "#E9E2D2";
	g.font(22);
	g.fillText(Title, 30, 42);
	g.font(14, false);
	g.fillStyle = RYRgba(233, 226, 210, 0.72);
	g.fillText(Hint, 30, 66);
	g.save();
	Hud(g);
	g.restore();
	if (bResult) { DrawResult(g); Pointer(g); }
	else { g.save(); Cursor(g); g.restore(); }
}
