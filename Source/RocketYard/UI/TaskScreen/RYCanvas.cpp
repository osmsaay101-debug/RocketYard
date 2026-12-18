// Rocket Yard - G-22: the task screens' 2D canvas, recording side (see RYCanvas.h). Plain C++, no engine headers.
// The painting (bands, coverage, blending) is in RYCanvasRender.cpp.
#include "UI/TaskScreen/RYCanvas.h"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <cstring>

namespace RYCanvasImpl
{
	struct FRYGlyph { int Code, Adv, First, Contours; };
#include "UI/TaskScreen/RYCanvasFont.inl"

	static const double Pi = 3.14159265358979323846;

	static int HexDigit(char C)
	{
		if (C >= '0' && C <= '9') { return C - '0'; }
		if (C >= 'a' && C <= 'f') { return C - 'a' + 10; }
		if (C >= 'A' && C <= 'F') { return C - 'A' + 10; }
		return 0;
	}

	static int ReadNumbers(const char* S, double* Out, int Max)
	{
		int N = 0;
		while (*S && N < Max)
		{
			while (*S && !((*S >= '0' && *S <= '9') || *S == '-' || *S == '.')) { ++S; }
			if (!*S) { break; }
			char* End = nullptr;
			Out[N++] = std::strtod(S, &End);
			if (End == S) { break; }
			S = End;
		}
		return N;
	}

	static float Clamp01(double V) { return V < 0.0 ? 0.f : (V > 1.0 ? 1.f : float(V)); }

	static uint32_t Pack(const FRYCol& C, double Alpha)
	{
		const float A = Clamp01(double(C.A) * Alpha);
		const uint32_t R8 = uint32_t(Clamp01(C.R) * A * 255.f + 0.5f);
		const uint32_t G8 = uint32_t(Clamp01(C.G) * A * 255.f + 0.5f);
		const uint32_t B8 = uint32_t(Clamp01(C.B) * A * 255.f + 0.5f);
		const uint32_t A8 = uint32_t(A * 255.f + 0.5f);
		return B8 | (G8 << 8) | (R8 << 16) | (A8 << 24);
	}

	static const FRYGlyph* FindGlyph(bool bBold, int Code)
	{
		const FRYGlyph* G = bBold ? RYBoldGlyphs : RYRegularGlyphs;
		int Lo = 0;
		int Hi = int(bBold ? sizeof(RYBoldGlyphs) / sizeof(FRYGlyph) : sizeof(RYRegularGlyphs) / sizeof(FRYGlyph)) - 1;
		while (Lo <= Hi)
		{
			const int Mid = (Lo + Hi) / 2;
			if (G[Mid].Code == Code) { return &G[Mid]; }
			if (G[Mid].Code < Code) { Lo = Mid + 1; } else { Hi = Mid - 1; }
		}
		return Code == '?' ? nullptr : FindGlyph(bBold, '?');
	}
}

// ---------------------------------------------------------------------------------------------------- colours

FRYCol::FRYCol(const char* Css)
{
	using namespace RYCanvasImpl;
	if (!Css || !*Css) { return; }
	if (*Css == '#')
	{
		const size_t Len = std::strlen(Css + 1);
		if (Len >= 6)
		{
			R = float(HexDigit(Css[1]) * 16 + HexDigit(Css[2])) / 255.f;
			G = float(HexDigit(Css[3]) * 16 + HexDigit(Css[4])) / 255.f;
			B = float(HexDigit(Css[5]) * 16 + HexDigit(Css[6])) / 255.f;
			if (Len >= 8) { A = float(HexDigit(Css[7]) * 16 + HexDigit(Css[8])) / 255.f; }
		}
		else if (Len >= 3)
		{
			R = float(HexDigit(Css[1]) * 17) / 255.f;
			G = float(HexDigit(Css[2]) * 17) / 255.f;
			B = float(HexDigit(Css[3]) * 17) / 255.f;
		}
		return;
	}
	double N[4] = {0, 0, 0, 1};
	const int Count = ReadNumbers(Css, N, 4);
	if (Count >= 3)
	{
		R = float(N[0] / 255.0); G = float(N[1] / 255.0); B = float(N[2] / 255.0); A = float(N[3]);
	}
	else
	{
		A = 0.f; // 'transparent'
	}
}

FRYCol RYRgba(double R, double G, double B, double A) { return FRYCol(R / 255.0, G / 255.0, B / 255.0, A); }

FRYCol RYRgba(const char* Rgb, double A)
{
	double N[3] = {0, 0, 0};
	RYCanvasImpl::ReadNumbers(Rgb, N, 3);
	return FRYCol(N[0] / 255.0, N[1] / 255.0, N[2] / 255.0, A);
}

FRYCol RYMix(const FRYCol& A, const FRYCol& B, double T)
{
	const float K = RYCanvasImpl::Clamp01(T);
	return FRYCol(A.R + (B.R - A.R) * K, A.G + (B.G - A.G) * K, A.B + (B.B - A.B) * K, A.A + (B.A - A.A) * K);
}

FRYMat FRYMat::Inverse() const
{
	const double Dt = Det();
	FRYMat R;
	if (std::fabs(Dt) < 1.0e-12) { R.A = R.D = 0; return R; }
	const double K = 1.0 / Dt;
	R.A = D * K; R.B = -B * K; R.C = -C * K; R.D = A * K;
	R.E = (C * F - D * E) * K; R.F = (B * E - A * F) * K;
	return R;
}

// ---------------------------------------------------------------------------------------------------- path

FRYPath::FSub& FRYPath::NewSub()
{
	if (Count >= int(Subs.size())) { Subs.emplace_back(); }
	FSub& S = Subs[size_t(Count++)];
	S.P.clear();
	S.bClosed = false;
	return S;
}

void FRYPath::Add(double X, double Y)
{
	// after closePath the next line starts a new piece at the closed piece's first point
	if (Count > 0 && Subs[size_t(Count - 1)].bClosed)
	{
		NewSub().P.push_back({float(StartX), float(StartY)});
	}
	if (Count == 0)
	{
		StartX = X; StartY = Y;
		NewSub();
	}
	Subs[size_t(Count - 1)].P.push_back({float(X), float(Y)});
	CurX = X; CurY = Y;
	bHas = true;
}

void FRYPath::moveTo(double X, double Y)
{
	double DX, DY;
	M.Apply(X, Y, DX, DY);
	if (Count > 0 && Subs[size_t(Count - 1)].P.size() <= 1 && !Subs[size_t(Count - 1)].bClosed)
	{
		--Count;
	}
	NewSub().P.push_back({float(DX), float(DY)});
	CurX = StartX = DX;
	CurY = StartY = DY;
	bHas = true;
}

void FRYPath::lineTo(double X, double Y)
{
	double DX, DY;
	M.Apply(X, Y, DX, DY);
	Add(DX, DY);
}

void FRYPath::bezierCurveTo(double C1X, double C1Y, double C2X, double C2Y, double X, double Y)
{
	if (!bHas) { moveTo(C1X, C1Y); }
	const double P0X = CurX, P0Y = CurY;
	double P1X, P1Y, P2X, P2Y, P3X, P3Y;
	M.Apply(C1X, C1Y, P1X, P1Y);
	M.Apply(C2X, C2Y, P2X, P2Y);
	M.Apply(X, Y, P3X, P3Y);
	const double D1 = std::hypot(P0X - 2 * P1X + P2X, P0Y - 2 * P1Y + P2Y);
	const double D2 = std::hypot(P1X - 2 * P2X + P3X, P1Y - 2 * P2Y + P3Y);
	const int N = std::min(64, std::max(1, int(std::ceil(std::sqrt(0.75 * std::max(D1, D2) * FlattenScale / 0.12)))));
	for (int I = 1; I <= N; ++I)
	{
		const double T = double(I) / N;
		const double U = 1 - T;
		const double K0 = U * U * U, K1 = 3 * U * U * T, K2 = 3 * U * T * T, K3 = T * T * T;
		Add(K0 * P0X + K1 * P1X + K2 * P2X + K3 * P3X, K0 * P0Y + K1 * P1Y + K2 * P2Y + K3 * P3Y);
	}
}

void FRYPath::quadraticCurveTo(double CX, double CY, double X, double Y)
{
	if (!bHas) { moveTo(CX, CY); }
	const double P0X = CurX, P0Y = CurY;
	double P1X, P1Y, P2X, P2Y;
	M.Apply(CX, CY, P1X, P1Y);
	M.Apply(X, Y, P2X, P2Y);
	const double Dd = std::hypot(P0X - 2 * P1X + P2X, P0Y - 2 * P1Y + P2Y);
	const int N = std::min(48, std::max(1, int(std::ceil(std::sqrt(0.25 * Dd * FlattenScale / 0.12)))));
	for (int I = 1; I <= N; ++I)
	{
		const double T = double(I) / N;
		const double U = 1 - T;
		Add(U * U * P0X + 2 * U * T * P1X + T * T * P2X, U * U * P0Y + 2 * U * T * P1Y + T * T * P2Y);
	}
}

namespace RYCanvasImpl
{
	static double MaxScale(const FRYMat& M)
	{
		return std::sqrt(std::max(1.0e-9, std::max(M.A * M.A + M.B * M.B, M.C * M.C + M.D * M.D)));
	}
	/** The angle one line of a circle of R pixels may span */
	static double ArcStep(double R)
	{
		return std::max(0.02, 2 * std::acos(std::max(0.0, 1 - 0.12 / std::max(R, 0.13))));
	}
}

void FRYPath::ellipse(double X, double Y, double RX, double RY, double Rot, double A0, double A1, bool bCCW)
{
	using namespace RYCanvasImpl;
	const double Two = 2 * Pi;
	double Da = A1 - A0;
	if (!bCCW)
	{
		if (Da >= Two) { Da = Two; }
		else { Da = std::fmod(Da, Two); if (Da < 0) { Da += Two; } }
	}
	else
	{
		if (Da <= -Two) { Da = -Two; }
		else { Da = std::fmod(Da, Two); if (Da > 0) { Da -= Two; } }
	}
	const double Cr = std::cos(Rot), Sr = std::sin(Rot);
	const double R = std::max(std::fabs(RX), std::fabs(RY)) * MaxScale(M) * FlattenScale;
	const int N = std::min(160, std::max(2, int(std::ceil(std::fabs(Da) / ArcStep(R)))));
	for (int I = 0; I <= N; ++I)
	{
		const double T = A0 + Da * I / N;
		const double EX = RX * std::cos(T), EY = RY * std::sin(T);
		const double UX = X + EX * Cr - EY * Sr, UY = Y + EX * Sr + EY * Cr;
		if (I == 0 && !bHas) { moveTo(UX, UY); }
		else { lineTo(UX, UY); }
	}
}

void FRYPath::arcTo(double X1, double Y1, double X2, double Y2, double R)
{
	using namespace RYCanvasImpl;
	if (!bHas) { moveTo(X1, Y1); return; }
	double P0X, P0Y;
	M.Inverse().Apply(CurX, CurY, P0X, P0Y);
	double UX = P0X - X1, UY = P0Y - Y1, VX = X2 - X1, VY = Y2 - Y1;
	const double Lu = std::hypot(UX, UY), Lv = std::hypot(VX, VY);
	if (Lu < 1.0e-9 || Lv < 1.0e-9 || R <= 0) { lineTo(X1, Y1); return; }
	UX /= Lu; UY /= Lu; VX /= Lv; VY /= Lv;
	const double Cos = UX * VX + UY * VY;
	if (std::fabs(UX * VY - UY * VX) < 1.0e-7) { lineTo(X1, Y1); return; }
	const double Dist = R / std::sqrt((1 - Cos) / (1 + Cos));
	const double Bl = std::hypot(UX + VX, UY + VY);
	const double Hyp = std::sqrt(Dist * Dist + R * R);
	const double CX = X1 + (UX + VX) / Bl * Hyp, CY = Y1 + (UY + VY) / Bl * Hyp;
	const double T0X = X1 + UX * Dist, T0Y = Y1 + UY * Dist, T1X = X1 + VX * Dist, T1Y = Y1 + VY * Dist;
	const double A0 = std::atan2(T0Y - CY, T0X - CX);
	double Da = std::atan2(T1Y - CY, T1X - CX) - A0;
	while (Da > Pi) { Da -= 2 * Pi; }
	while (Da < -Pi) { Da += 2 * Pi; }
	lineTo(T0X, T0Y);
	const int N = std::min(32, std::max(1, int(std::ceil(std::fabs(Da) / ArcStep(R * MaxScale(M) * FlattenScale)))));
	for (int I = 1; I <= N; ++I)
	{
		const double T = A0 + Da * I / N;
		lineTo(CX + R * std::cos(T), CY + R * std::sin(T));
	}
}

void FRYPath::rect(double X, double Y, double W, double H)
{
	moveTo(X, Y);
	lineTo(X + W, Y);
	lineTo(X + W, Y + H);
	lineTo(X, Y + H);
	closePath();
}

void FRYPath::closePath()
{
	if (Count > 0 && !Subs[size_t(Count - 1)].P.empty())
	{
		Subs[size_t(Count - 1)].bClosed = true;
		CurX = StartX;
		CurY = StartY;
	}
}

// ---------------------------------------------------------------------------------------------------- recording

void FRYCanvas::Begin(int InW, int InH, double InScale)
{
	Scale = InScale;
	PW = std::max(1, int(std::ceil(InW * InScale - 0.001)));
	PH = std::max(1, int(std::ceil(InH * InScale - 0.001)));
	Edges.clear(); Ops.clear(); Clips.clear(); Luts.clear(); Stack.clear(); Dash.clear();
	fillStyle = FRYPaint(FRYCol(0, 0, 0));
	strokeStyle = FRYPaint(FRYCol(0, 0, 0));
	lineWidth = 1; globalAlpha = 1; globalCompositeOperation = ERYComp::SourceOver;
	lineCap = ERYCap::Butt; lineJoin = ERYJoin::Miter; miterLimit = 10; lineDashOffset = 0;
	textAlign = ERYAlign::Left; shadowBlur = 0; shadowColor = FRYCol(0, 0, 0, 0);
	FontPx = 14; bBold = true; CurClip = -1;
	Path.Reset();
	Path.FlattenScale = 1.0; // its points are already pixels
	resetTransform();
}

void FRYCanvas::save()
{
	Stack.push_back({fillStyle, strokeStyle, lineWidth, globalAlpha, miterLimit, lineDashOffset, FontPx, shadowBlur,
		globalCompositeOperation, lineCap, lineJoin, textAlign, bBold, Dash, shadowColor, M, CurClip});
}

void FRYCanvas::restore()
{
	if (Stack.empty()) { return; }
	FState& S = Stack.back();
	fillStyle = std::move(S.Fill); strokeStyle = std::move(S.Stroke);
	lineWidth = S.LineWidth; globalAlpha = S.Alpha; miterLimit = S.Miter; lineDashOffset = S.DashOff; FontPx = S.FontPx;
	shadowBlur = S.ShBlur; globalCompositeOperation = S.Comp; lineCap = S.Cap; lineJoin = S.Join; textAlign = S.Align;
	bBold = S.bBold; Dash = std::move(S.Dash); shadowColor = S.ShCol; M = S.M; CurClip = S.Clip;
	Stack.pop_back();
}

void FRYCanvas::resetTransform() { M = FRYMat(); M.A = M.D = Scale; }
void FRYCanvas::translate(double X, double Y) { FRYMat T; T.E = X; T.F = Y; M = M.Mul(T); }
void FRYCanvas::scale(double SX, double SY) { FRYMat T; T.A = SX; T.D = SY; M = M.Mul(T); }
void FRYCanvas::rotate(double Rad)
{
	FRYMat T;
	T.A = T.D = std::cos(Rad);
	T.B = std::sin(Rad);
	T.C = -T.B;
	M = M.Mul(T);
}
void FRYCanvas::transform(double A, double B, double C, double D, double E, double F)
{
	FRYMat T;
	T.A = A; T.B = B; T.C = C; T.D = D; T.E = E; T.F = F;
	M = M.Mul(T);
}

void FRYCanvas::EdgeBounds(int EdgeA, float& MinX, float& MinY, float& MaxX, float& MaxY) const
{
	MinX = MinY = 1.0e9f;
	MaxX = MaxY = -1.0e9f;
	for (size_t I = size_t(EdgeA); I < Edges.size(); ++I)
	{
		const FEdge& E = Edges[I];
		MinX = std::min(MinX, std::min(E.X0, E.X1)); MaxX = std::max(MaxX, std::max(E.X0, E.X1));
		MinY = std::min(MinY, std::min(E.Y0, E.Y1)); MaxY = std::max(MaxY, std::max(E.Y0, E.Y1));
	}
}

void FRYCanvas::AddPolyFill(const FRYPath& P, const FRYMat* Extra)
{
	for (int S = 0; S < P.NumSubs(); ++S)
	{
		const std::vector<FRYPt>& V = P.Sub(S).P;
		const size_t N = V.size();
		if (N < 3) { continue; }
		const auto Get = [&](size_t I) -> FRYPt
		{
			if (!Extra) { return V[I]; }
			double X, Y;
			Extra->Apply(V[I].X, V[I].Y, X, Y);
			return {float(X), float(Y)};
		};
		FRYPt Prev = Get(N - 1);
		for (size_t I = 0; I < N; ++I)
		{
			const FRYPt C = Get(I);
			Edges.push_back({Prev.X, Prev.Y, C.X, C.Y});
			Prev = C;
		}
	}
}

/** A convex piece of a stroke, always wound the same way so the pieces add up to one shape */
void FRYCanvas::AddPiece(const FRYPt* P, int N, const FRYMat& To)
{
	FRYPt Q[40];
	N = std::min(N, 40);
	float Area = 0.f;
	for (int I = 0; I < N; ++I)
	{
		double X, Y;
		To.Apply(P[I].X, P[I].Y, X, Y);
		Q[I] = {float(X), float(Y)};
	}
	for (int I = 0; I < N; ++I)
	{
		const FRYPt& A = Q[I];
		const FRYPt& B = Q[(I + 1) % N];
		Area += (A.X - Q[0].X) * (B.Y - Q[0].Y) - (B.X - Q[0].X) * (A.Y - Q[0].Y);
	}
	for (int I = 0; I < N; ++I)
	{
		const FRYPt& A = Q[I];
		const FRYPt& B = Q[(I + 1) % N];
		if (Area >= 0.f) { Edges.push_back({A.X, A.Y, B.X, B.Y}); }
		else { Edges.push_back({B.X, B.Y, A.X, A.Y}); }
	}
}

void FRYCanvas::AddStroke(const FRYPath& P, bool bPathInDevice, double Width)
{
	using namespace RYCanvasImpl;
	const double Hw = Width * 0.5;
	if (Hw <= 0) { return; }
	const FRYMat Inv = M.Inverse();
	const double MScale = std::sqrt(std::fabs(M.Det()));
	if (MScale < 1.0e-5) { return; }
	const double Step = ArcStep(Hw * MScale);
	std::vector<FRYPt> V;
	std::vector<FRYPt> Part;

	const auto Fan = [&](FRYPt C, double A0, double Da)
	{
		FRYPt Q[40];
		const int N = std::min(36, std::max(1, int(std::ceil(std::fabs(Da) / Step))));
		Q[0] = C;
		for (int I = 0; I <= N; ++I)
		{
			const double A = A0 + Da * I / N;
			Q[I + 1] = {float(C.X + std::cos(A) * Hw), float(C.Y + std::sin(A) * Hw)};
		}
		AddPiece(Q, N + 2, M);
	};
	const auto Join = [&](FRYPt C, double D0X, double D0Y, double D1X, double D1Y)
	{
		const double Cr = D0X * D1Y - D0Y * D1X;
		const double Dt = D0X * D1X + D0Y * D1Y;
		if (std::fabs(Cr) < 1.0e-5 && Dt > 0) { return; }
		const double S = Cr > 0 ? -1.0 : 1.0; // the outer side
		const double N0X = -D0Y * S * Hw, N0Y = D0X * S * Hw, N1X = -D1Y * S * Hw, N1Y = D1X * S * Hw;
		if (lineJoin == ERYJoin::Round && Dt < 0.995)
		{
			const double A0 = std::atan2(N0Y, N0X);
			double Da = std::atan2(N1Y, N1X) - A0;
			while (Da > Pi) { Da -= 2 * Pi; }
			while (Da < -Pi) { Da += 2 * Pi; }
			Fan(C, A0, Da);
			return;
		}
		FRYPt Q[4];
		Q[0] = C;
		Q[1] = {float(C.X + N0X), float(C.Y + N0Y)};
		if (lineJoin == ERYJoin::Miter && Dt > -0.9999 && std::sqrt(2.0 / (1.0 + Dt)) <= miterLimit)
		{
			Q[2] = {float(C.X + (N0X + N1X) / (1 + Dt)), float(C.Y + (N0Y + N1Y) / (1 + Dt))};
			Q[3] = {float(C.X + N1X), float(C.Y + N1Y)};
			AddPiece(Q, 4, M);
			return;
		}
		Q[2] = {float(C.X + N1X), float(C.Y + N1Y)};
		AddPiece(Q, 3, M);
	};
	const auto Cap = [&](FRYPt C, double DX, double DY) // DX, DY points out of the line
	{
		if (lineCap == ERYCap::Round)
		{
			Fan(C, std::atan2(DY, DX) - Pi * 0.5, Pi);
		}
		else if (lineCap == ERYCap::Square)
		{
			const double NX = -DY * Hw, NY = DX * Hw, EX = DX * Hw, EY = DY * Hw;
			const FRYPt Q[4] = {{float(C.X + NX), float(C.Y + NY)}, {float(C.X + NX + EX), float(C.Y + NY + EY)},
				{float(C.X - NX + EX), float(C.Y - NY + EY)}, {float(C.X - NX), float(C.Y - NY)}};
			AddPiece(Q, 4, M);
		}
	};
	const auto Line = [&](const std::vector<FRYPt>& L, bool bClosed)
	{
		const size_t N = L.size();
		if (N == 0) { return; }
		if (N == 1)
		{
			if (lineCap == ERYCap::Round) { Fan(L[0], 0, Pi); Fan(L[0], Pi, Pi); }
			return;
		}
		const size_t Segs = bClosed ? N : N - 1;
		double FirstX = 0, FirstY = 0, LastX = 0, LastY = 0;
		for (size_t I = 0; I < Segs; ++I)
		{
			const FRYPt A = L[I];
			const FRYPt B = L[(I + 1) % N];
			double DX = double(B.X) - A.X, DY = double(B.Y) - A.Y;
			const double Len = std::max(1.0e-9, std::hypot(DX, DY));
			DX /= Len; DY /= Len;
			const double NX = -DY * Hw, NY = DX * Hw;
			const FRYPt Q[4] = {{float(A.X + NX), float(A.Y + NY)}, {float(B.X + NX), float(B.Y + NY)},
				{float(B.X - NX), float(B.Y - NY)}, {float(A.X - NX), float(A.Y - NY)}};
			AddPiece(Q, 4, M);
			if (I == 0) { FirstX = DX; FirstY = DY; }
			else { Join(A, LastX, LastY, DX, DY); }
			LastX = DX; LastY = DY;
		}
		if (bClosed)
		{
			Join(L[0], LastX, LastY, FirstX, FirstY);
		}
		else
		{
			Cap(L[0], -FirstX, -FirstY);
			Cap(L[N - 1], LastX, LastY);
		}
	};

	double DashSum = 0;
	for (const double D : Dash) { DashSum += D; }
	const double Eps = 1.0e-3 / MScale;
	for (int S = 0; S < P.NumSubs(); ++S)
	{
		const FRYPath::FSub& Sub = P.Sub(S);
		V.clear();
		for (const FRYPt& Pt : Sub.P)
		{
			FRYPt U = Pt;
			if (bPathInDevice)
			{
				double X, Y;
				Inv.Apply(Pt.X, Pt.Y, X, Y);
				U = {float(X), float(Y)};
			}
			if (V.empty() || std::hypot(double(U.X) - V.back().X, double(U.Y) - V.back().Y) > Eps) { V.push_back(U); }
		}
		bool bClosed = Sub.bClosed;
		if (bClosed && V.size() > 1 && std::hypot(double(V[0].X) - V.back().X, double(V[0].Y) - V.back().Y) <= Eps) { V.pop_back(); }
		if (V.size() < 3) { bClosed = false; }
		if (V.size() == 1 && Sub.P.size() == 1) { continue; } // a lone moveTo
		if (DashSum <= 1.0e-6)
		{
			Line(V, bClosed);
			continue;
		}
		// dashes: walk the line and stroke the "on" pieces
		if (bClosed) { const FRYPt First = V[0]; V.push_back(First); }
		const size_t Nd = Dash.size();
		const size_t Cycle = Nd % 2 ? Nd * 2 : Nd;
		const double Total = Nd % 2 ? DashSum * 2 : DashSum;
		double Off = std::fmod(lineDashOffset, Total);
		if (Off < 0) { Off += Total; }
		size_t Di = 0;
		while (Off > 0 && Off >= Dash[Di % Nd]) { Off -= Dash[Di % Nd]; Di = (Di + 1) % Cycle; }
		double Left = std::max(1.0e-4, Dash[Di % Nd] - Off);
		bool bOn = Di % 2 == 0;
		Part.clear();
		if (bOn && !V.empty()) { Part.push_back(V[0]); }
		for (size_t I = 0; I + 1 < V.size(); ++I)
		{
			FRYPt A = V[I];
			const FRYPt B = V[I + 1];
			double Len = std::hypot(double(B.X) - A.X, double(B.Y) - A.Y);
			while (Len > Left)
			{
				const double T = Left / Len;
				A = {float(A.X + (B.X - A.X) * T), float(A.Y + (B.Y - A.Y) * T)};
				Len -= Left;
				if (bOn)
				{
					Part.push_back(A);
					if (Part.size() > 1) { Line(Part, false); }
					Part.clear();
				}
				else
				{
					Part.clear();
					Part.push_back(A);
				}
				bOn = !bOn;
				Di = (Di + 1) % Cycle;
				Left = std::max(0.05, Dash[Di % Nd]);
			}
			Left -= Len;
			if (bOn && Len > Eps) { Part.push_back(B); }
		}
		if (bOn && Part.size() > 1) { Line(Part, false); }
	}
}

void FRYCanvas::Emit(int EdgeA, const FRYPaint& Paint, double AlphaMul)
{
	using namespace RYCanvasImpl;
	const int EdgeB = int(Edges.size());
	if (EdgeB <= EdgeA) { return; }
	FOp Op;
	Op.EdgeA = EdgeA;
	Op.EdgeB = EdgeB;
	Op.Clip = CurClip;
	Op.Comp = globalCompositeOperation;
	EdgeBounds(EdgeA, Op.MinX, Op.MinY, Op.MaxX, Op.MaxY);
	float CX0 = 0.f, CY0 = 0.f, CX1 = float(PW), CY1 = float(PH);
	if (CurClip >= 0)
	{
		const FClip& C = Clips[size_t(CurClip)];
		CX0 = C.MinX; CY0 = C.MinY; CX1 = C.MaxX; CY1 = C.MaxY;
	}
	Op.MinX = std::max(Op.MinX, CX0); Op.MinY = std::max(Op.MinY, CY0);
	Op.MaxX = std::min(Op.MaxX, CX1); Op.MaxY = std::min(Op.MaxY, CY1);
	const double Alpha = globalAlpha * AlphaMul;
	if (!(Op.MinX < Op.MaxX) || !(Op.MinY < Op.MaxY) || !(Alpha > 0.0))
	{
		Edges.resize(size_t(EdgeA));
		return;
	}
	if (Paint.Kind == FRYPaint::Solid || Paint.Stops.empty())
	{
		Op.Solid = Pack(Paint.Col, Alpha);
		if ((Op.Solid >> 24) == 0) { Edges.resize(size_t(EdgeA)); return; }
	}
	else
	{
		Op.Lut = int(Luts.size());
		Luts.resize(Luts.size() + 256);
		uint32_t* L = &Luts[size_t(Op.Lut)];
		size_t K = 0;
		const std::vector<FRYStop>& St = Paint.Stops;
		for (int I = 0; I < 256; ++I)
		{
			const float T = float(I) / 255.f;
			while (K + 1 < St.size() && St[K + 1].T <= T) { ++K; }
			if (T <= St[0].T) { L[I] = Pack(St[0].Col, Alpha); }
			else if (K + 1 >= St.size()) { L[I] = Pack(St.back().Col, Alpha); }
			else { L[I] = Pack(RYMix(St[K].Col, St[K + 1].Col, (T - St[K].T) / std::max(1.0e-6f, St[K + 1].T - St[K].T)), Alpha); }
		}
		const FRYMat Inv = M.Inverse();
		if (Paint.Kind == FRYPaint::Linear)
		{
			const double DX = Paint.X1 - Paint.X0, DY = Paint.Y1 - Paint.Y0;
			const double L2 = DX * DX + DY * DY;
			if (L2 < 1.0e-12) { Edges.resize(size_t(EdgeA)); return; }
			Op.PaintKind = 1;
			Op.Gx = float((Inv.A * DX + Inv.B * DY) / L2);
			Op.Gy = float((Inv.C * DX + Inv.D * DY) / L2);
			Op.Gc = float(((Inv.E - Paint.X0) * DX + (Inv.F - Paint.Y0) * DY) / L2);
		}
		else
		{
			Op.PaintKind = 2;
			Op.Ia = float(Inv.A); Op.Ib = float(Inv.B); Op.Ic = float(Inv.C); Op.Id = float(Inv.D);
			Op.Ie = float(Inv.E - Paint.X0); Op.If = float(Inv.F - Paint.Y0);
			Op.Gx = float(Paint.X1 - Paint.X0); Op.Gy = float(Paint.Y1 - Paint.Y0);
			if (std::fabs(Op.Gx) + std::fabs(Op.Gy) > 1.0e-4f) { Op.PaintKind = 3; }
			const double Rd = Paint.R1 - Paint.R0;
			Op.T0 = float(Paint.R0);
			Op.TS = Op.PaintKind == 3 ? float(Rd) : float(std::fabs(Rd) < 1.0e-9 ? 1.0e6 : 1.0 / Rd);
		}
	}
	Ops.push_back(std::move(Op));
}

void FRYCanvas::Shadow(const FRYPath& P, bool bDevice)
{
	// a soft glow of the shape's own outline, in four steps (a stand-in for the browser's blur)
	if (shadowBlur <= 0.2 || shadowColor.A <= 0.f) { return; }
	const ERYJoin OldJoin = lineJoin;
	const ERYCap OldCap = lineCap;
	lineJoin = ERYJoin::Round;
	lineCap = ERYCap::Round;
	for (int I = 4; I >= 1; --I)
	{
		const int A = int(Edges.size());
		AddStroke(P, bDevice, shadowBlur * 0.5 * I + 0.5);
		Emit(A, FRYPaint(shadowColor), 0.16);
	}
	lineJoin = OldJoin;
	lineCap = OldCap;
}

void FRYCanvas::fill() { Shadow(Path, true); const int A = int(Edges.size()); AddPolyFill(Path, nullptr); Emit(A, fillStyle); }
void FRYCanvas::fill(const FRYPath& P) { Shadow(P, false); const int A = int(Edges.size()); AddPolyFill(P, &M); Emit(A, fillStyle); }
void FRYCanvas::stroke() { Shadow(Path, true); const int A = int(Edges.size()); AddStroke(Path, true, lineWidth); Emit(A, strokeStyle); }
void FRYCanvas::stroke(const FRYPath& P) { Shadow(P, false); const int A = int(Edges.size()); AddStroke(P, false, lineWidth); Emit(A, strokeStyle); }
void FRYCanvas::clip() { const int A = int(Edges.size()); AddPolyFill(Path, nullptr); PushClip(A); }
void FRYCanvas::clip(const FRYPath& P) { const int A = int(Edges.size()); AddPolyFill(P, &M); PushClip(A); }

void FRYCanvas::PushClip(int EdgeA)
{
	FClip C;
	C.Parent = CurClip;
	C.EdgeA = EdgeA;
	C.EdgeB = int(Edges.size());
	if (C.EdgeB > C.EdgeA)
	{
		EdgeBounds(EdgeA, C.MinX, C.MinY, C.MaxX, C.MaxY);
	}
	// four axis-aligned sides: only the bounds matter
	C.bRect = C.EdgeB - C.EdgeA == 4;
	for (int I = C.EdgeA; I < C.EdgeB && C.bRect; ++I)
	{
		const FEdge& E = Edges[size_t(I)];
		if (std::fabs(E.X0 - E.X1) > 0.01f && std::fabs(E.Y0 - E.Y1) > 0.01f) { C.bRect = false; }
	}
	if (C.bRect)
	{
		C.MinX = std::floor(C.MinX + 0.5f); C.MinY = std::floor(C.MinY + 0.5f);
		C.MaxX = std::floor(C.MaxX + 0.5f); C.MaxY = std::floor(C.MaxY + 0.5f);
	}
	float PX0 = 0.f, PY0 = 0.f, PX1 = float(PW), PY1 = float(PH);
	if (CurClip >= 0)
	{
		const FClip& Q = Clips[size_t(CurClip)];
		PX0 = Q.MinX; PY0 = Q.MinY; PX1 = Q.MaxX; PY1 = Q.MaxY;
	}
	C.MinX = std::max(C.MinX, PX0); C.MinY = std::max(C.MinY, PY0);
	C.MaxX = std::min(C.MaxX, PX1); C.MaxY = std::min(C.MaxY, PY1);
	Clips.push_back(C);
	CurClip = int(Clips.size()) - 1;
}

void FRYCanvas::fillRect(double X, double Y, double RW, double RH)
{
	FRYPath P;
	P.rect(X, Y, RW, RH);
	fill(P);
}

void FRYCanvas::strokeRect(double X, double Y, double RW, double RH)
{
	FRYPath P;
	P.rect(X, Y, RW, RH);
	stroke(P);
}

double FRYCanvas::measureText(const std::wstring& S) const
{
	using namespace RYCanvasImpl;
	double Adv = 0;
	for (const wchar_t C : S)
	{
		const FRYGlyph* G = FindGlyph(bBold, int(C));
		Adv += G ? G->Adv : 0;
	}
	return Adv * FontPx / double(bBold ? RYBoldUpm : RYRegularUpm);
}

void FRYCanvas::TextPath(const std::wstring& S, double X, double Y, FRYPath& Out) const
{
	using namespace RYCanvasImpl;
	const double K = FontPx / double(bBold ? RYBoldUpm : RYRegularUpm);
	const int16_t* Data = bBold ? RYBoldData : RYRegularData;
	if (textAlign != ERYAlign::Left) { X -= measureText(S) * (textAlign == ERYAlign::Center ? 0.5 : 1.0); }
	Out.FlattenScale = std::sqrt(std::fabs(M.Det()));
	for (const wchar_t Ch : S)
	{
		const FRYGlyph* G = FindGlyph(bBold, int(Ch));
		if (!G) { continue; }
		const int16_t* D = Data + G->First;
		for (int C = 0; C < G->Contours; ++C)
		{
			const int N = *D++;
			struct FP { double X, Y; bool On; };
			const auto At = [&](int I) -> FP
			{
				const int16_t* Q = D + 2 * (((I % N) + N) % N);
				const bool bOn = (Q[0] & 1) != 0;
				return {X + double((int(Q[0]) - (bOn ? 1 : 0)) / 2) * K, Y - double(Q[1]) * K, bOn};
			};
			int First = 0;
			while (First < N && !At(First).On) { ++First; }
			FP Start = First < N ? At(First) : At(0);
			if (First >= N) // all points off the curve
			{
				const FP L = At(-1);
				Start = {(Start.X + L.X) * 0.5, (Start.Y + L.Y) * 0.5, true};
				First = -1;
			}
			Out.moveTo(Start.X, Start.Y);
			FP Ctrl = Start;
			bool bCtrl = false;
			const int Last = First < 0 ? N - 1 : First + N - 1;
			for (int I = First + 1; I <= Last; ++I)
			{
				const FP P = At(I);
				if (P.On)
				{
					if (bCtrl) { Out.quadraticCurveTo(Ctrl.X, Ctrl.Y, P.X, P.Y); } else { Out.lineTo(P.X, P.Y); }
					bCtrl = false;
				}
				else
				{
					if (bCtrl) { Out.quadraticCurveTo(Ctrl.X, Ctrl.Y, (Ctrl.X + P.X) * 0.5, (Ctrl.Y + P.Y) * 0.5); }
					Ctrl = P;
					bCtrl = true;
				}
			}
			if (bCtrl) { Out.quadraticCurveTo(Ctrl.X, Ctrl.Y, Start.X, Start.Y); }
			Out.closePath();
			D += 2 * N;
		}
		X += double(G->Adv) * K;
	}
}

void FRYCanvas::fillText(const std::wstring& S, double X, double Y)
{
	FRYPath P;
	TextPath(S, X, Y, P);
	fill(P);
}

void FRYCanvas::strokeText(const std::wstring& S, double X, double Y)
{
	FRYPath P;
	TextPath(S, X, Y, P);
	stroke(P);
}

void FRYCanvas::drawImage(const std::shared_ptr<const FRYBitmap>& Img, double X, double Y)
{
	if (!Img || Img->W <= 0 || globalAlpha <= 0) { return; }
	double DX, DY;
	M.Apply(X, Y, DX, DY);
	FOp Op;
	Op.Type = 1;
	Op.Comp = globalCompositeOperation;
	Op.Clip = CurClip;
	Op.Img = Img;
	Op.ImgX = int(std::floor(DX + 0.5));
	Op.ImgY = int(std::floor(DY + 0.5));
	Op.Alpha = uint8_t(RYCanvasImpl::Clamp01(globalAlpha) * 255.f + 0.5f);
	Op.MinX = float(Op.ImgX); Op.MinY = float(Op.ImgY);
	Op.MaxX = float(Op.ImgX + Img->W); Op.MaxY = float(Op.ImgY + Img->H);
	Ops.push_back(std::move(Op));
}

FRYPaint FRYCanvas::createLinearGradient(double X0, double Y0, double X1, double Y1)
{
	FRYPaint P;
	P.Kind = FRYPaint::Linear;
	P.X0 = X0; P.Y0 = Y0; P.X1 = X1; P.Y1 = Y1;
	return P;
}

FRYPaint FRYCanvas::createRadialGradient(double X0, double Y0, double R0, double X1, double Y1, double R1)
{
	FRYPaint P;
	P.Kind = FRYPaint::Radial;
	P.X0 = X0; P.Y0 = Y0; P.R0 = R0; P.X1 = X1; P.Y1 = Y1; P.R1 = R1;
	return P;
}
