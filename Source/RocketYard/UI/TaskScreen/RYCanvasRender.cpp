// Rocket Yard - G-22: the task screens' 2D canvas, painting side: signed-area coverage per row, clip masks, gradient
// look-up and SSE2 blending. One call paints one band of rows, so bands can run on worker threads.
#include "UI/TaskScreen/RYCanvas.h"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <emmintrin.h>

namespace RYCanvasPaint
{
	// x * y / 255 for 16-bit lanes holding 0..255
	static inline __m128i Mul255(__m128i X, __m128i Y)
	{
		const __m128i T = _mm_add_epi16(_mm_mullo_epi16(X, Y), _mm_set1_epi16(128));
		return _mm_srli_epi16(_mm_add_epi16(T, _mm_srli_epi16(T, 8)), 8);
	}
	static inline __m128i SplatA(__m128i X)
	{
		return _mm_shufflehi_epi16(_mm_shufflelo_epi16(X, _MM_SHUFFLE(3, 3, 3, 3)), _MM_SHUFFLE(3, 3, 3, 3));
	}

	static inline __m128i Blend2(__m128i D, __m128i S, __m128i C, ERYComp Comp)
	{
		const __m128i K = _mm_set1_epi16(255);
		const __m128i Sc = Mul255(S, C);
		switch (Comp)
		{
		case ERYComp::Lighter: return _mm_add_epi16(D, Sc);
		case ERYComp::DestinationOut: return Mul255(D, _mm_sub_epi16(K, SplatA(Sc)));
		case ERYComp::SourceAtop: return _mm_add_epi16(Mul255(Sc, SplatA(D)), Mul255(D, _mm_sub_epi16(K, SplatA(Sc))));
		default: return _mm_add_epi16(Sc, Mul255(D, _mm_sub_epi16(K, SplatA(Sc))));
		}
	}

	static inline __m128i Blend4(__m128i D, __m128i S, uint32_t Cov4, ERYComp Comp)
	{
		const __m128i Z = _mm_setzero_si128();
		__m128i C = _mm_cvtsi32_si128(int(Cov4));
		C = _mm_unpacklo_epi8(C, C);
		C = _mm_unpacklo_epi16(C, C); // c0 x4, c1 x4, c2 x4, c3 x4 as bytes
		const __m128i Lo = Blend2(_mm_unpacklo_epi8(D, Z), _mm_unpacklo_epi8(S, Z), _mm_unpacklo_epi8(C, Z), Comp);
		const __m128i Hi = Blend2(_mm_unpackhi_epi8(D, Z), _mm_unpackhi_epi8(S, Z), _mm_unpackhi_epi8(C, Z), Comp);
		return _mm_packus_epi16(Lo, Hi);
	}

	/** Blend N pixels; Src is one colour (bConst) or one per pixel */
	static void BlendRow(uint32_t* Dst, const uint32_t* Src, bool bConst, const uint8_t* Cov, int N, ERYComp Comp)
	{
		const __m128i Const = _mm_set1_epi32(int(Src[0]));
		const bool bOpaque = bConst && Comp == ERYComp::SourceOver && (Src[0] >> 24) == 255;
		int I = 0;
		for (; I + 4 <= N; I += 4)
		{
			uint32_t C4;
			std::memcpy(&C4, Cov + I, 4);
			if (C4 == 0) { continue; }
			if (bOpaque && C4 == 0xFFFFFFFFu)
			{
				_mm_storeu_si128(reinterpret_cast<__m128i*>(Dst + I), Const);
				continue;
			}
			const __m128i S = bConst ? Const : _mm_loadu_si128(reinterpret_cast<const __m128i*>(Src + I));
			const __m128i D = _mm_loadu_si128(reinterpret_cast<const __m128i*>(Dst + I));
			_mm_storeu_si128(reinterpret_cast<__m128i*>(Dst + I), Blend4(D, S, C4, Comp));
		}
		if (I < N)
		{
			uint32_t D4[4] = {0, 0, 0, 0};
			uint32_t S4[4] = {0, 0, 0, 0};
			uint8_t C4[4] = {0, 0, 0, 0};
			const int Left = N - I;
			for (int K = 0; K < Left; ++K)
			{
				D4[K] = Dst[I + K];
				S4[K] = bConst ? Src[0] : Src[I + K];
				C4[K] = Cov[I + K];
			}
			uint32_t Cv;
			std::memcpy(&Cv, C4, 4);
			const __m128i R = Blend4(_mm_loadu_si128(reinterpret_cast<const __m128i*>(D4)), _mm_loadu_si128(reinterpret_cast<const __m128i*>(S4)), Cv, Comp);
			_mm_storeu_si128(reinterpret_cast<__m128i*>(D4), R);
			for (int K = 0; K < Left; ++K) { Dst[I + K] = D4[K]; }
		}
	}

	/** Adds one line's signed area to the accumulation rows (Acc: rows of Stride floats, origin X0, Y0) */
	static void AddLine(float* Acc, int Stride, int X0, int Y0, int W, int H, float AX, float AY, float BX, float BY)
	{
		if (AY == BY) { return; }
		float Dir = 1.f;
		if (AY > BY) { std::swap(AX, BX); std::swap(AY, BY); Dir = -1.f; }
		AX -= float(X0); BX -= float(X0); AY -= float(Y0); BY -= float(Y0);
		if (BY <= 0.f || AY >= float(H)) { return; }
		const float DxDy = (BX - AX) / (BY - AY);
		float X = AX;
		float Y = AY;
		if (Y < 0.f) { X -= Y * DxDy; Y = 0.f; }
		const float EndY = std::min(BY, float(H));
		const float WF = float(W);
		for (int Row = int(Y); Row < H && float(Row) < EndY; ++Row)
		{
			float* A = Acc + size_t(Row) * size_t(Stride);
			const float Y1 = std::min(float(Row + 1), EndY);
			const float Dy = Y1 - Y;
			const float XN = X + DxDy * Dy;
			float D = Dy * Dir;
			float Lo = std::min(X, XN);
			float Hi = std::max(X, XN);
			X = XN;
			Y = Y1;
			if (Hi <= 0.f) { A[0] += D; continue; }
			if (Lo >= WF) { continue; }
			if (Lo < 0.f)
			{
				const float Outside = D * (-Lo) / (Hi - Lo);
				A[0] += Outside;
				D -= Outside;
				Lo = 0.f;
			}
			if (Hi > WF)
			{
				if (Hi - Lo > 1.0e-6f) { D *= (WF - Lo) / (Hi - Lo); }
				Hi = WF;
			}
			const int I0 = int(Lo);
			const float Lf = float(I0);
			const float HiCeil = std::ceil(Hi);
			const int I1 = int(HiCeil);
			if (I1 <= I0 + 1)
			{
				const float Xm = 0.5f * (Lo + Hi) - Lf;
				A[I0] += D - D * Xm;
				A[I0 + 1] += D * Xm;
			}
			else
			{
				const float S = 1.f / (Hi - Lo);
				const float F0 = Lo - Lf;
				const float A0 = 0.5f * S * (1.f - F0) * (1.f - F0);
				const float F1 = Hi - HiCeil + 1.f;
				const float Am = 0.5f * S * F1 * F1;
				A[I0] += D * A0;
				if (I1 == I0 + 2)
				{
					A[I0 + 1] += D * (1.f - A0 - Am);
				}
				else
				{
					const float A1 = S * (1.5f - F0);
					A[I0 + 1] += D * (A1 - A0);
					for (int K = I0 + 2; K < I1 - 1; ++K) { A[K] += D * S; }
					const float A2 = A1 + float(I1 - I0 - 3) * S;
					A[I1 - 1] += D * (1.f - A2 - Am);
				}
				A[I1] += D * Am;
			}
		}
	}

	/** The row's coverage bytes; false if the row is empty */
	static bool Resolve(const float* Acc, uint8_t* Cov, int W)
	{
		float Sum = 0.f;
		uint32_t Any = 0;
		for (int X = 0; X < W; ++X)
		{
			Sum += Acc[X];
			const float C = Sum < 0.f ? -Sum : Sum;
			const uint8_t V = C >= 1.f ? uint8_t(255) : uint8_t(C * 255.f + 0.5f);
			Cov[X] = V;
			Any |= V;
		}
		return Any != 0;
	}

	static inline int ToIndex(float V) { return V <= 0.f ? 0 : (V >= 255.f ? 255 : int(V)); }
}

struct FRYCanvas::FBand
{
	struct FMask
	{
		bool bReady = false;
		int X0 = 0, Y0 = 0, W = 0, H = 0;
		std::vector<uint8_t> V;
		std::vector<int> FullA, FullB; // per row: the run of fully open pixels
	};
	std::vector<float> Acc;
	std::vector<uint8_t> Cov;
	std::vector<uint32_t> Src;
	std::vector<FMask> Masks;
};

void FRYCanvas::RenderBand(FRYBitmap& Out, int BandY0, int BandY1) const
{
	using namespace RYCanvasPaint;
	FBand B;
	B.Cov.resize(size_t(PW) + 8);
	B.Src.resize(size_t(PW) + 8);
	B.Masks.resize(Clips.size());

	// the nearest clip that is not just a rectangle (its bounds are already in the child's)
	const auto MaskOf = [&](int C) { while (C >= 0 && Clips[size_t(C)].bRect) { C = Clips[size_t(C)].Parent; } return C; };

	const auto FillAcc = [&](int EdgeA, int EdgeB, int X0, int Y0, int RW, int RH)
	{
		const size_t Need = size_t(RW + 3) * size_t(RH);
		if (B.Acc.size() < Need) { B.Acc.resize(Need); }
		std::memset(B.Acc.data(), 0, Need * sizeof(float));
		for (int I = EdgeA; I < EdgeB; ++I)
		{
			const FEdge& E = Edges[size_t(I)];
			AddLine(B.Acc.data(), RW + 3, X0, Y0, RW, RH, E.X0, E.Y0, E.X1, E.Y1);
		}
	};

	std::function<const FBand::FMask*(int)> GetMask = [&](int C) -> const FBand::FMask*
	{
		C = MaskOf(C);
		if (C < 0) { return nullptr; }
		FBand::FMask& K = B.Masks[size_t(C)];
		if (K.bReady) { return &K; }
		const FClip& Cl = Clips[size_t(C)];
		const FBand::FMask* Up = GetMask(Cl.Parent);
		K.bReady = true;
		K.X0 = std::max(0, int(std::floor(Cl.MinX)));
		K.Y0 = std::max(BandY0, int(std::floor(Cl.MinY)));
		K.W = std::max(0, std::min(PW, int(std::ceil(Cl.MaxX))) - K.X0);
		K.H = std::max(0, std::min(BandY1, int(std::ceil(Cl.MaxY))) - K.Y0);
		if (K.W == 0 || K.H == 0) { K.W = K.H = 0; return &K; }
		FillAcc(Cl.EdgeA, Cl.EdgeB, K.X0, K.Y0, K.W, K.H);
		K.V.resize(size_t(K.W) * size_t(K.H));
		K.FullA.assign(size_t(K.H), 0);
		K.FullB.assign(size_t(K.H), 0);
		for (int Y = 0; Y < K.H; ++Y)
		{
			uint8_t* V = &K.V[size_t(Y) * size_t(K.W)];
			Resolve(B.Acc.data() + size_t(Y) * size_t(K.W + 3), V, K.W);
			if (Up)
			{
				const int Uy = Y + K.Y0 - Up->Y0;
				for (int X = 0; X < K.W; ++X)
				{
					const int Ux = X + K.X0 - Up->X0;
					const int U = (Uy >= 0 && Uy < Up->H && Ux >= 0 && Ux < Up->W) ? Up->V[size_t(Uy) * size_t(Up->W) + size_t(Ux)] : 0;
					V[X] = uint8_t((V[X] * U + 127) / 255);
				}
			}
			int A = 0;
			while (A < K.W && V[A] != 255) { ++A; }
			int E = A;
			while (E < K.W && V[E] == 255) { ++E; }
			K.FullA[size_t(Y)] = A;
			K.FullB[size_t(Y)] = E;
		}
		return &K;
	};

	for (const FOp& Op : Ops)
	{
		float FX0 = Op.MinX, FY0 = Op.MinY, FX1 = Op.MaxX, FY1 = Op.MaxY;
		if (Op.Clip >= 0)
		{
			const FClip& C = Clips[size_t(Op.Clip)];
			FX0 = std::max(FX0, C.MinX); FY0 = std::max(FY0, C.MinY);
			FX1 = std::min(FX1, C.MaxX); FY1 = std::min(FY1, C.MaxY);
		}
		const int X0 = std::max(0, int(std::floor(FX0))), X1 = std::min(PW, int(std::ceil(FX1)));
		const int Y0 = std::max(BandY0, int(std::floor(FY0))), Y1 = std::min(BandY1, int(std::ceil(FY1)));
		if (X0 >= X1 || Y0 >= Y1) { continue; }
		const int RW = X1 - X0, RH = Y1 - Y0;
		const FBand::FMask* Mask = GetMask(Op.Clip); // before FillAcc: both use the same scratch rows
		if (Op.Type == 0) { FillAcc(Op.EdgeA, Op.EdgeB, X0, Y0, RW, RH); }
		uint8_t* Cov = B.Cov.data();
		uint32_t* Src = B.Src.data();
		const uint32_t* Lut = Op.Lut >= 0 ? &Luts[size_t(Op.Lut)] : nullptr;
		for (int Y = Y0; Y < Y1; ++Y)
		{
			if (Op.Type == 0)
			{
				if (!Resolve(B.Acc.data() + size_t(Y - Y0) * size_t(RW + 3), Cov, RW)) { continue; }
			}
			else
			{
				std::memset(Cov, Op.Alpha, size_t(RW));
			}
			if (Mask)
			{
				const int My = Y - Mask->Y0;
				if (My < 0 || My >= Mask->H) { continue; }
				const int Off = X0 - Mask->X0;
				if (Off < Mask->FullA[size_t(My)] || Off + RW > Mask->FullB[size_t(My)])
				{
					const uint8_t* V = &Mask->V[size_t(My) * size_t(Mask->W)];
					for (int X = 0; X < RW; ++X)
					{
						const int Mx = X + Off;
						const int K = (Mx >= 0 && Mx < Mask->W) ? V[Mx] : 0;
						if (K != 255) { Cov[X] = uint8_t((Cov[X] * K + 127) / 255); }
					}
				}
			}
			uint32_t* Dst = &Out.Px[size_t(Y) * size_t(PW) + size_t(X0)];
			// only the part of the row with something in it
			int A = 0, E = RW;
			while (A < E && Cov[A] == 0) { ++A; }
			while (E > A && Cov[E - 1] == 0) { --E; }
			if (A >= E) { continue; }
			if (Op.Type == 1)
			{
				BlendRow(Dst + A, &Op.Img->Px[size_t(Y - Op.ImgY) * size_t(Op.Img->W) + size_t(X0 - Op.ImgX + A)], false, Cov + A, E - A, Op.Comp);
				continue;
			}
			if (!Lut)
			{
				BlendRow(Dst + A, &Op.Solid, true, Cov + A, E - A, Op.Comp);
				continue;
			}
			const float Py = float(Y) + 0.5f;
			if (Op.PaintKind == 1)
			{
				const float T0 = (Op.Gx * (float(X0 + A) + 0.5f) + Op.Gy * Py + Op.Gc) * 255.f + 0.5f;
				const float Dx = Op.Gx * 255.f;
				if (std::fabs(Dx) < 1.0e-6f)
				{
					const uint32_t One = Lut[ToIndex(T0)];
					BlendRow(Dst + A, &One, true, Cov + A, E - A, Op.Comp);
					continue;
				}
				const __m128 Lo = _mm_setzero_ps(), Hi = _mm_set1_ps(255.f), St = _mm_set1_ps(Dx * 4.f);
				__m128 T = _mm_setr_ps(T0, T0 + Dx, T0 + 2 * Dx, T0 + 3 * Dx);
				for (int X = A; X < E; X += 4)
				{
					alignas(16) int32_t Ix[4];
					_mm_store_si128(reinterpret_cast<__m128i*>(Ix), _mm_cvttps_epi32(_mm_min_ps(Hi, _mm_max_ps(Lo, T))));
					Src[X] = Lut[Ix[0]]; Src[X + 1] = Lut[Ix[1]]; Src[X + 2] = Lut[Ix[2]]; Src[X + 3] = Lut[Ix[3]];
					T = _mm_add_ps(T, St);
				}
			}
			else if (Op.PaintKind == 2)
			{
				const float Sx = float(X0 + A) + 0.5f;
				const float Ux = Op.Ia * Sx + Op.Ic * Py + Op.Ie, Uy = Op.Ib * Sx + Op.Id * Py + Op.If;
				__m128 Qx = _mm_setr_ps(Ux, Ux + Op.Ia, Ux + 2 * Op.Ia, Ux + 3 * Op.Ia);
				__m128 Qy = _mm_setr_ps(Uy, Uy + Op.Ib, Uy + 2 * Op.Ib, Uy + 3 * Op.Ib);
				const __m128 Ax = _mm_set1_ps(Op.Ia * 4.f), Ay = _mm_set1_ps(Op.Ib * 4.f);
				const __m128 K = _mm_set1_ps(Op.TS * 255.f), Z = _mm_set1_ps(0.5f - Op.T0 * Op.TS * 255.f);
				const __m128 Lo = _mm_setzero_ps(), Hi = _mm_set1_ps(255.f);
				for (int X = A; X < E; X += 4)
				{
					const __m128 Len = _mm_sqrt_ps(_mm_add_ps(_mm_mul_ps(Qx, Qx), _mm_mul_ps(Qy, Qy)));
					const __m128 T = _mm_add_ps(_mm_mul_ps(Len, K), Z);
					alignas(16) int32_t Ix[4];
					_mm_store_si128(reinterpret_cast<__m128i*>(Ix), _mm_cvttps_epi32(_mm_min_ps(Hi, _mm_max_ps(Lo, T))));
					Src[X] = Lut[Ix[0]]; Src[X + 1] = Lut[Ix[1]]; Src[X + 2] = Lut[Ix[2]]; Src[X + 3] = Lut[Ix[3]];
					Qx = _mm_add_ps(Qx, Ax);
					Qy = _mm_add_ps(Qy, Ay);
				}
			}
			else // circles with different centres: the largest t whose circle passes through the point
			{
				const float Rd = Op.TS, R0 = Op.T0;
				const float Qa = Op.Gx * Op.Gx + Op.Gy * Op.Gy - Rd * Rd;
				for (int X = A; X < E; ++X)
				{
					const float Sx = float(X0 + X) + 0.5f;
					const float Ux = Op.Ia * Sx + Op.Ic * Py + Op.Ie, Uy = Op.Ib * Sx + Op.Id * Py + Op.If;
					const float Qb = Ux * Op.Gx + Uy * Op.Gy + R0 * Rd;
					const float Qc = Ux * Ux + Uy * Uy - R0 * R0;
					float T = -1.f;
					if (std::fabs(Qa) < 1.0e-5f)
					{
						T = std::fabs(Qb) > 1.0e-6f ? Qc / (2.f * Qb) : -1.f;
					}
					else
					{
						const float Dq = Qb * Qb - Qa * Qc;
						if (Dq >= 0.f)
						{
							const float Sq = std::sqrt(Dq);
							const float Ta = (Qb + Sq) / Qa, Tb = (Qb - Sq) / Qa;
							const float THi = std::max(Ta, Tb), TLo = std::min(Ta, Tb);
							T = R0 + THi * Rd >= 0.f ? THi : (R0 + TLo * Rd >= 0.f ? TLo : -1.f);
						}
					}
					Src[X] = Lut[ToIndex(T * 255.f + 0.5f)];
				}
			}
			BlendRow(Dst + A, Src + A, false, Cov + A, E - A, Op.Comp);
		}
	}
}

void FRYCanvas::Render(FRYBitmap& Out, const FParallel& For, int Bands, uint32_t Clear) const
{
	Out.W = PW;
	Out.H = PH;
	Out.Px.resize(size_t(PW) * size_t(PH));
	Bands = std::max(1, std::min(Bands, PH));
	const std::function<void(int)> Job = [&](int I)
	{
		const size_t Y0 = size_t(PH) * size_t(I) / size_t(Bands), Y1 = size_t(PH) * size_t(I + 1) / size_t(Bands);
		std::fill(Out.Px.data() + Y0 * size_t(PW), Out.Px.data() + Y1 * size_t(PW), Clear);
		RenderBand(Out, int(Y0), int(Y1));
	};
	if (For && Bands > 1)
	{
		For(Bands, Job);
	}
	else
	{
		for (int I = 0; I < Bands; ++I) { Job(I); }
	}
}
