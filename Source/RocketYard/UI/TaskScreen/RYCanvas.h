// Rocket Yard - G-22: a small 2D canvas for the task screens (cooking, lock, dice, smelting, mole, diamond).
// It has the drawing calls of the browser canvas the approved concepts were made with (paths, gradients, clips, strokes,
// blend modes, text) and paints them into a bitmap with real anti-aliasing. Recording happens on the game thread;
// Render() runs on worker threads, band by band. Plain C++ on purpose: the same code builds in the offline preview tool.
#pragma once

#include <cstdint>
#include <functional>
#include <initializer_list>
#include <memory>
#include <string>
#include <vector>

/** A colour, 0..1, not premultiplied. From "#RGB", "#RRGGBB" or "rgba(r,g,b,a)" text as the concepts write them */
struct FRYCol
{
	float R = 0.f, G = 0.f, B = 0.f, A = 1.f;
	FRYCol() {}
	FRYCol(double InR, double InG, double InB, double InA = 1.0) : R(float(InR)), G(float(InG)), B(float(InB)), A(float(InA)) {}
	FRYCol(const char* Css);
	FRYCol(const std::string& Css) : FRYCol(Css.c_str()) {}
	FRYCol WithAlpha(double InA) const { FRYCol C = *this; C.A = float(InA); return C; }
};

/** 'rgba(r,g,b,a)' with numbers 0..255 */
FRYCol RYRgba(double R, double G, double B, double A = 1.0);
/** 'rgba(' + Rgb + ',' + A + ')' with Rgb = "200,175,140" */
FRYCol RYRgba(const char* Rgb, double A);
inline FRYCol RYRgba(const std::string& Rgb, double A) { return RYRgba(Rgb.c_str(), A); }
/** A colour between two (T 0..1) */
FRYCol RYMix(const FRYCol& A, const FRYCol& B, double T);

struct FRYStop
{
	float T = 0.f;
	FRYCol Col;
	FRYStop() {}
	FRYStop(double InT, const FRYCol& InCol) : T(float(InT)), Col(InCol) {}
	FRYStop(double InT, const char* Css) : T(float(InT)), Col(Css) {}
};

/** What a shape is filled or stroked with */
struct FRYPaint
{
	enum EKind { Solid, Linear, Radial };
	EKind Kind = Solid;
	FRYCol Col;
	double X0 = 0, Y0 = 0, X1 = 0, Y1 = 0, R0 = 0, R1 = 0;
	std::vector<FRYStop> Stops;
	FRYPaint() {}
	FRYPaint(const FRYCol& C) : Col(C) {}
	FRYPaint(const char* Css) : Col(Css) {}
	FRYPaint(const std::string& Css) : Col(Css) {}
	void addColorStop(double T, const FRYCol& C) { Stops.emplace_back(T, C); }
};

struct FRYMat
{
	double A = 1, B = 0, C = 0, D = 1, E = 0, F = 0; // x' = A x + C y + E, y' = B x + D y + F
	void Apply(double X, double Y, double& OX, double& OY) const { OX = A * X + C * Y + E; OY = B * X + D * Y + F; }
	FRYMat Mul(const FRYMat& N) const // this after N: a point goes through N first
	{
		FRYMat M;
		M.A = A * N.A + C * N.B; M.B = B * N.A + D * N.B;
		M.C = A * N.C + C * N.D; M.D = B * N.C + D * N.D;
		M.E = A * N.E + C * N.F + E; M.F = B * N.E + D * N.F + F;
		return M;
	}
	double Det() const { return A * D - B * C; }
	FRYMat Inverse() const;
};

struct FRYPt { float X, Y; };

/** A path (Path2D). Curves are cut into short lines when they are added */
class FRYPath
{
public:
	struct FSub { std::vector<FRYPt> P; bool bClosed = false; };

	void Reset() { Count = 0; bHas = false; }
	void moveTo(double X, double Y);
	void lineTo(double X, double Y);
	void quadraticCurveTo(double CX, double CY, double X, double Y);
	void bezierCurveTo(double C1X, double C1Y, double C2X, double C2Y, double X, double Y);
	void arc(double X, double Y, double R, double A0, double A1, bool bCCW = false) { ellipse(X, Y, R, R, 0, A0, A1, bCCW); }
	void ellipse(double X, double Y, double RX, double RY, double Rot, double A0, double A1, bool bCCW = false);
	void arcTo(double X1, double Y1, double X2, double Y2, double R);
	void rect(double X, double Y, double W, double H);
	void closePath();

	int NumSubs() const { return Count; }
	const FSub& Sub(int I) const { return Subs[size_t(I)]; }

	/** Points go through this as they are added (the canvas' own path); the flattening uses its scale */
	FRYMat M;
	double FlattenScale = 1.5;

private:
	friend class FRYCanvas;
	FSub& NewSub();
	void Add(double X, double Y);
	std::vector<FSub> Subs; // Count of them in use (the rest keep their memory)
	int Count = 0;
	bool bHas = false;
	double CurX = 0, CurY = 0, StartX = 0, StartY = 0; // user space
};

/** Painted pixels: BGRA, 8 bits, premultiplied */
struct FRYBitmap
{
	int W = 0, H = 0;
	std::vector<uint32_t> Px;
	void Init(int InW, int InH, uint32_t Fill = 0) { W = InW; H = InH; Px.assign(size_t(InW) * size_t(InH), Fill); }
};

enum class ERYComp : uint8_t { SourceOver, Lighter, DestinationOut, SourceAtop };
enum class ERYCap : uint8_t { Butt, Round, Square };
enum class ERYJoin : uint8_t { Miter, Round, Bevel };
enum class ERYAlign : uint8_t { Left, Center, Right };

class FRYCanvas
{
public:
	/** W x H in drawing units (800 x 560); Scale = pixels per unit */
	FRYCanvas(int InW = 800, int InH = 560, double InScale = 1.0) { Begin(InW, InH, InScale); }

	/** Start a new picture: forgets everything recorded */
	void Begin(int InW, int InH, double InScale);
	double GetScale() const { return Scale; }
	int PixelW() const { return PW; }
	int PixelH() const { return PH; }

	// ---- state (as in the browser: part of save / restore)
	FRYPaint fillStyle;
	FRYPaint strokeStyle;
	double lineWidth = 1;
	double globalAlpha = 1;
	ERYComp globalCompositeOperation = ERYComp::SourceOver;
	ERYCap lineCap = ERYCap::Butt;
	ERYJoin lineJoin = ERYJoin::Miter;
	double miterLimit = 10;
	double lineDashOffset = 0;
	ERYAlign textAlign = ERYAlign::Left;
	double shadowBlur = 0;
	FRYCol shadowColor = FRYCol(0, 0, 0, 0);

	void save();
	void restore();
	void translate(double X, double Y);
	void rotate(double Rad);
	void scale(double SX, double SY);
	void transform(double A, double B, double C, double D, double E, double F);
	/** Back to the plain drawing units (setTransform(1,0,0,1,0,0)) */
	void resetTransform();
	void setLineDash(std::initializer_list<double> D) { Dash.assign(D.begin(), D.end()); }
	/** Bold or regular, size in units ('bold 22px') */
	void font(double SizePx, bool bInBold = true) { FontPx = SizePx; bBold = bInBold; }

	// ---- paths
	void beginPath() { Path.Reset(); }
	void moveTo(double X, double Y) { Sync(); Path.moveTo(X, Y); }
	void lineTo(double X, double Y) { Sync(); Path.lineTo(X, Y); }
	void quadraticCurveTo(double CX, double CY, double X, double Y) { Sync(); Path.quadraticCurveTo(CX, CY, X, Y); }
	void bezierCurveTo(double AX, double AY, double BX, double BY, double X, double Y) { Sync(); Path.bezierCurveTo(AX, AY, BX, BY, X, Y); }
	void arc(double X, double Y, double R, double A0, double A1, bool bCCW = false) { Sync(); Path.arc(X, Y, R, A0, A1, bCCW); }
	void ellipse(double X, double Y, double RX, double RY, double Rot, double A0, double A1, bool bCCW = false) { Sync(); Path.ellipse(X, Y, RX, RY, Rot, A0, A1, bCCW); }
	void arcTo(double X1, double Y1, double X2, double Y2, double R) { Sync(); Path.arcTo(X1, Y1, X2, Y2, R); }
	void rect(double X, double Y, double W, double H) { Sync(); Path.rect(X, Y, W, H); }
	void closePath() { Path.closePath(); }

	void fill();
	void stroke();
	void clip();
	void fill(const FRYPath& P);
	void stroke(const FRYPath& P);
	void clip(const FRYPath& P);
	void fillRect(double X, double Y, double W, double H);
	void strokeRect(double X, double Y, double W, double H);

	void fillText(const std::wstring& S, double X, double Y);
	void strokeText(const std::wstring& S, double X, double Y);
	double measureText(const std::wstring& S) const;

	/** A painted picture (a cached background) at X, Y; its pixels are at this canvas' scale. Kept alive by the recording */
	void drawImage(const std::shared_ptr<const FRYBitmap>& Img, double X, double Y);

	static FRYPaint createLinearGradient(double X0, double Y0, double X1, double Y1);
	static FRYPaint createRadialGradient(double X0, double Y0, double R0, double X1, double Y1, double R1);

	/** Paint what was recorded. For = run N jobs (in parallel or not); Clear = the first colour (BGRA premultiplied) */
	using FParallel = std::function<void(int, const std::function<void(int)>&)>;
	void Render(FRYBitmap& Out, const FParallel& For = nullptr, int Bands = 1, uint32_t Clear = 0) const;

	int NumOps() const { return int(Ops.size()); }

private:
	struct FEdge { float X0, Y0, X1, Y1; };
	struct FOp
	{
		uint8_t Type = 0; // 0 shape, 1 image
		uint8_t PaintKind = 0;
		ERYComp Comp = ERYComp::SourceOver;
		int EdgeA = 0, EdgeB = 0;
		int Clip = -1;
		float MinX = 0, MinY = 0, MaxX = 0, MaxY = 0;
		uint32_t Solid = 0;   // premultiplied
		int Lut = -1;         // gradient colours (256)
		float Gx = 0, Gy = 0, Gc = 0;        // linear: t = Gx x + Gy y + Gc
		float Ia = 0, Ib = 0, Ic = 0, Id = 0, Ie = 0, If = 0; // radial: device -> unit space
		float T0 = 0, TS = 1;                // radial: t = (len - T0) * TS
		std::shared_ptr<const FRYBitmap> Img;
		int ImgX = 0, ImgY = 0;
		uint8_t Alpha = 255;
	};
	struct FClip
	{
		int Parent = -1;
		bool bRect = false;
		int EdgeA = 0, EdgeB = 0;
		float MinX = 0, MinY = 0, MaxX = 0, MaxY = 0;
	};
	struct FState
	{
		FRYPaint Fill, Stroke;
		double LineWidth, Alpha, Miter, DashOff, FontPx, ShBlur;
		ERYComp Comp; ERYCap Cap; ERYJoin Join; ERYAlign Align;
		bool bBold;
		std::vector<double> Dash;
		FRYCol ShCol;
		FRYMat M;
		int Clip;
	};
	struct FBand;

	void Sync() { Path.M = M; }
	void AddPolyFill(const FRYPath& P, const FRYMat* Extra);
	void AddStroke(const FRYPath& P, bool bPathInDevice, double Width);
	void AddPiece(const FRYPt* P, int N, const FRYMat& To);
	void Emit(int EdgeA, const FRYPaint& Paint, double AlphaMul = 1.0);
	void EdgeBounds(int EdgeA, float& MinX, float& MinY, float& MaxX, float& MaxY) const;
	void PushClip(int EdgeA);
	void TextPath(const std::wstring& S, double X, double Y, FRYPath& Out) const;
	void Shadow(const FRYPath& P, bool bDevice);
	void RenderBand(FRYBitmap& Out, int Y0, int Y1) const;

	int PW = 800, PH = 560;
	double Scale = 1.0;
	double FontPx = 14;
	bool bBold = true;
	std::vector<double> Dash;
	FRYMat M;
	int CurClip = -1;
	FRYPath Path;
	std::vector<FState> Stack;

	std::vector<FEdge> Edges;
	std::vector<FOp> Ops;
	std::vector<FClip> Clips;
	std::vector<uint32_t> Luts;
};
