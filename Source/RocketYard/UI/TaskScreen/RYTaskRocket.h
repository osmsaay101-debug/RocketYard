// Rocket Yard - G-24: rocket assembly on a 2D task screen (concept "Roket montaji" v2): 4 stages x 3 tasks. One session
// plays one stage. This header is the contract between the core (RYTaskRocket.cpp) and the tasks (RYTaskRocketS1..S4.cpp).
//
// A task is a pair: FTaskRules (what can change the result; runs on both machines) and FTaskView (the drawing; player only).
// Both work in the concept's "logical" bay coordinates (bay x 60..740, y 104..512). Plain C++.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

#include <initializer_list>
#include <memory>
#include <string>
#include <vector>

namespace RYRocket
{
	/** The bay and its place on the panel (the concept's BX, BY, BW, BH, FL, SC, OX, OY) */
	constexpr double BX = 60, BY = 104, BW = 680, BH = 408, FL = 466, SC = 0.844, OX = 200, OY = 130;

	/** Inputs: A, B = logical bay position x10 */
	enum EInput { InAim = 1, InDown = 2, InUp = 3 };

	/** Events of the core. A task's own events start at EvTask and only reach that task's view */
	enum EEvent
	{
		EvTaskStart = 1, // A = task in the stage (0..2); it slides in
		EvTaskDone,      // A = task in the stage; the station keeps it: the next player goes on after it
		EvMiss,          // a mistake
		EvWork,          // A = EWork: what the others near the console see and hear (the station)
		EvSlideEnd,      // A = task in the stage: it has slid in, the hand is free
		EvTask = 20
	};
	enum EWork { WorkClank, WorkSpark, WorkWeld, WorkHiss, WorkPump, WorkBad };

	/** Parameters, in order: the stage 0..3, how many of its tasks are done already (0..2) and the task the parts at hand
	 *  end before (1..3; without it all three are played) */
	enum EParam { PaStage, PaTasksDone, PaLast };

	class FLogic;

	/** The rules of one task: the concept object's init / down / move / up / update / progress, without any effect */
	class FTaskRules
	{
	public:
		virtual ~FTaskRules() {}
		virtual void Init() = 0;
		virtual void Down() {}
		virtual void Move() {}
		virtual void Up() {}
		/** Every step. bOn = the concept's "on": false while the task slides in and after it is solved */
		virtual void Step(double dt, bool bOn) = 0;
		/** 0..1 */
		virtual double Progress() const = 0;
		/** Tests: what a good hand does now; use L->BotAim / BotDown / BotUp */
		virtual void Bot() {}
		FLogic* L = nullptr; // set before Init
	};

	class FLogic : public FRYTaskLogic
	{
	public:
		int Stage = 0;
		int Cur = 0;        // task in the stage
		int Last = 3;       // the screen ends before this one (PaLast)
		double Slide = -1;  // 0..1 while the task slides in, else -1
		double DoneT = 0;   // > 0 since the task was solved
		int Misses = 0;
		std::unique_ptr<FTaskRules> Tasks[3];
		bool CanPlay() const { return Outcome == 0 && Slide < 0 && DoneT <= 0; }

		// ---- for the tasks: the hand as the rules know it (glides between the sent positions), button held
		double MX = 400, MY = 330;
		bool bDown = false;
		/** The concept's C.finish(): this task is solved */
		void Solved();
		/** The mistake counter (the concept's C.fail()); the effects come from the task's own event */
		void Miss() { ++Misses; Event(EvMiss); Event(EvWork, WorkBad); }
		void Work(EWork Kind) { Event(EvWork, Kind); }
		void Ev(int Id, double A = 0, double B = 0, double C = 0) { Event(Id, A, B, C); }
		/** The concept's C.stop(t): hit-stop */
		void Stop(double Seconds) { Freeze(Seconds); }
		FRYRng& Rand() { return Rng; }

		// ---- for Bot(): moves the hand there / presses / lets go (logical positions)
		void BotAim(double X, double Y);
		void BotDown(double X, double Y);
		void BotUp(double X, double Y);
		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Begin(int Task);
		void Release();
		double ToX = 400, ToY = 330;
		int AimLeft = 0;
		std::vector<FRYTaskInput>* BotOut = nullptr;
	};

	// ---------------------------------------------------------------------------------------------- drawing

	using FPt = std::pair<double, double>;
	/** Pass this where the concept passes null for "no fill" / "no stroke" */
	extern const FRYPaint NoPaint;

	class FView;

	/** The picture of one task: the concept object's draw / cursor and every effect of its update */
	class FTaskView
	{
	public:
		explicit FTaskView(FView& InC, const wchar_t* InName, const wchar_t* InHint) : C(InC), Name(InName), Hint(InHint) {}
		virtual ~FTaskView() {}
		/** When the task slides in (its rules have been initialised) */
		virtual void Init() {}
		/** Every frame, not in a hit-stop: springs, smoke, random sparks, cursor lag */
		virtual void Update(double dt, bool bOn) {}
		/** Inside the bay: logical coordinates, clipped and shaken. The bay's background is already there */
		virtual void Draw(FRYCanvas& g) = 0;
		/** The tool in the hand (logical coordinates) */
		virtual void Cursor(FRYCanvas& g) = 0;
		/** The button, for the looks only: the rules get their own Down / Up */
		virtual void Down() {}
		virtual void Up() {}
		/** One of this task's events (EvTask and up) */
		virtual void OnEvent(const FRYTaskEvent& E) {}
		FView& C;
		const wchar_t* Name;
		const wchar_t* Hint;
	};

	/** The concept's particles */
	struct FPart
	{
		enum EKind { Spark, Steam, Ring, Splat, Curl, Drop, Flake };
		EKind K = Spark;
		double X = 0, Y = 0, VX = 0, VY = 0, Life = 0, Max = 1, R = 3, S = 3, Rot = 0, VR = 0;
		FRYCol Col = FRYCol(1, 1, 1);
	};

	/** The concept's "C": state the tasks read, feedback helpers and the shared drawing helpers, same names */
	class FView : public FRYTaskView
	{
	public:
		explicit FView(FRYTaskLogic& In);

		FLogic& L;
		// ---- state, the concept's names. MX, MY = the real mouse in the bay (looks only), HX.. = the springy hand
		double time = 0, MX = 420, MY = 420, HX = 420, HY = 420, HVX = 0, HVY = 0;
		bool btn = false;

		// ---- feedback (C.bump, C.text, ...)
		void bump(double V) { ShakeV = ShakeV > V ? ShakeV : V; }
		void text(double X, double Y, const std::wstring& S, const FRYCol& Col = FRYCol("#A8F0B0"), double Size = 18, double Max = 0.8);
		/** C.bad(): the red text (the miss itself is counted by the rules) */
		void bad(double X, double Y, const std::wstring& S) { text(X, Y, S, FRYCol("#FF8B7E"), 19, 1.4); }
		void ring(double X, double Y, const FRYCol& Col = FRYCol("#C8FFD2"));
		/** Every direction */
		void spark(double X, double Y, int N, const FRYCol& Col = FRYCol("#FFE08A"));
		/** Around Dir, Spread radians wide, Sp = speed factor */
		void spark(double X, double Y, int N, const FRYCol& Col, double Dir, double Spread, double Sp = 1);
		void puff(double X, double Y, int N, double Sp, double Rad, const FRYCol& Col = FRYCol("#F0F4F6"));
		void jet(double X, double Y, double VX, double VY, double Rad, const FRYCol& Col = FRYCol("#F0F4F6"));
		void curl(double X, double Y);
		void drop(double X, double Y, double VX, double VY, const FRYCol& Col, double Rad = 3);
		void flake(double X, double Y, double VX, double VY, const FRYCol& Col, double S, double Max = 0.7);
		/** C.parts.push({...}) */
		FPart& part(FPart::EKind K, double X, double Y, double VX, double VY, double Max);
		void snd(ERYTaskSfx S, double Volume = 1, double Pitch = 1) { Snd(S, Volume, Pitch); }

		// ---- math (static, so `C.lerp` and `FView::lerp` both work)
		double rnd() { return Rnd(); }                           // Math.random()
		double rr2(double A, double B) { return R(A, B); }
		static double lerp(double A, double B, double T) { return A + (B - A) * T; }
		static double clamp(double V, double A, double B) { return V < A ? A : V > B ? B : V; }
		static double eOut(double T) { return 1 - std::pow(1 - T, 3); }
		static double eIn(double T) { return T * T * T; }
		static double eInOut(double T) { return T < 0.5 ? 4 * T * T * T : 1 - std::pow(-2 * T + 2, 3) / 2; }
		static double eBack(double T) { const double K = 1.9; return 1 + (K + 1) * std::pow(T - 1, 3) + K * std::pow(T - 1, 2); }
		/** Colours between two: mix([70,78,83],[160,170,176],t) -> mix(RYRgba(70,78,83), RYRgba(160,170,176), t) */
		static FRYCol mix(const FRYCol& A, const FRYCol& B, double T) { return RYMix(A, B, clamp(T, 0, 1)); }
		static FRYCol hot(double H);
		/** COL[i][k]: the four cable colours (red, blue, yellow, green), k = 0 body, 1 light, 2 dark */
		static FRYCol COL(int I, int K);
		static std::wstring fmt(const wchar_t* F, int A) { return Fmt(F, A); }
		static std::wstring fmt(const wchar_t* F, int A, int B) { return Fmt(F, A, B); }

		// ---- drawing helpers (C.box(g, ...) and friends)
		static void rr(FRYCanvas& g, double X, double Y, double W, double H, double Rad) { FRYTaskView::rr(g, X, Y, W, H, Rad); }
		static void box(FRYCanvas& g, double X, double Y, double W, double H, double Rad, const FRYPaint& Fill, const FRYPaint& Stroke = NoPaint, double Lw = 1.5);
		/** Gradient with the colours evenly spread */
		static FRYPaint gr(double X0, double Y0, double X1, double Y1, std::initializer_list<const char*> Cols);
		static FRYPaint grc(double X0, double Y0, double X1, double Y1, std::initializer_list<FRYCol> Cols);
		static FRYPaint radial(double X0, double Y0, double R0, double X1, double Y1, double R1, std::initializer_list<FRYStop> St);
		static void poly(FRYCanvas& g, std::initializer_list<FPt> P, const FRYPaint& Fill, const FRYPaint& Stroke = NoPaint, double Lw = 1.5);
		static void poly(FRYCanvas& g, const std::vector<FPt>& P, const FRYPaint& Fill, const FRYPaint& Stroke = NoPaint, double Lw = 1.5);
		static void seg(FRYCanvas& g, double X0, double Y0, double X1, double Y1, const FRYPaint& Col, double W) { ln(g, X0, Y0, X1, Y1, W, Col); }
		static void disc(FRYCanvas& g, double X, double Y, double Rad, const FRYPaint& Fill, const FRYPaint& Stroke = NoPaint, double Lw = 1.5);
		static void oval(FRYCanvas& g, double X, double Y, double RX, double RY, const FRYPaint& Fill, const FRYPaint& Stroke = NoPaint, double Lw = 1.5);
		static void glow(FRYCanvas& g, double X, double Y, double Rad, const FRYCol& Col, double A);
		static void label(FRYCanvas& g, const std::wstring& S, double X, double Y, const FRYPaint& Col, double Size, bool bBold = false, ERYAlign Al = ERYAlign::Center);
		static void tickMark(FRYCanvas& g, double X, double Y, double S, const FRYPaint& Col, double W);
		/** The hexagon as the current path */
		static void hexPath(FRYCanvas& g, double Rad, double Rot, double SY);
		static void hazard(FRYCanvas& g, double X, double Y, double W, double H, double St);
		static void rivet(FRYCanvas& g, double X, double Y, double Rad);
		void scratches(FRYCanvas& g, double A);
		static void led(FRYCanvas& g, double X, double Y, double Rad, double Gr, double Pow);
		void flame(FRYCanvas& g, double X, double Y, double W, double H, double O = 0);
		static void drawFist(FRYCanvas& g, double X, double Y, double A);
		static void drawHand(FRYCanvas& g, double X, double Y, double Press = 0);
		void drawCraneRail(FRYCanvas& g, double X);
		void drawCraneHook(FRYCanvas& g, double X, double Y, double W);
		/** A still picture of the task, painted once per size; Key 100 x (stage + 1) + your own number. Draw it with g.drawImage(pic, 0, 0) */
		std::shared_ptr<const FRYBitmap> picture(FRYCanvas& g, int Key, const std::function<void(FRYCanvas&)>& Paint) { return Layer(g, Key, Paint); }
		void dropPicture(int Key) { DropLayer(Key); }

	protected:
		virtual void OnBegin() override;
		virtual void OnDown(int Button) override;
		virtual void OnUp(int Button, bool bLost) override;
		virtual void OnMove() override;
		virtual void OnEvent(const FRYTaskEvent& E) override;
		virtual void Update(double dt) override;
		virtual void PaintBg(FRYCanvas& g) override;
		virtual void Scene(FRYCanvas& g) override;
		virtual void Cursor(FRYCanvas& g) override;

	private:
		struct FTxt { double X, Y, Life, Max, Size; FRYCol Col; std::wstring S; };
		struct FMark { double X, Y, L, A, W, D; };
		enum class EMode { Play, Trans, Win };

		void SetMouse();
		bool InBay() const { return mx > 188 && mx < 788 && my > 118 && my < 490; }
		bool HandShown() const;
		void UpdTrans(double dt);
		void UpdWin(double dt);
		void ToBay(FRYCanvas& g, bool bShake) const;
		void DrawHeader(FRYCanvas& g);
		void DrawStrip(FRYCanvas& g);
		void DrawRocketAt(FRYCanvas& g, double X, double Y, double S, int St, double Lit, bool bGhost = false);
		void Bell(FRYCanvas& g, double X, double Y, double W, double H);
		void RocketPart(FRYCanvas& g, int I, double Sp, double Lit);
		void NavTip(FRYCanvas& g, double Lit);
		void DrawSilo(FRYCanvas& g);
		void DrawTrans(FRYCanvas& g);
		void DrawDoors(FRYCanvas& g, double Q);
		void DrawWin(FRYCanvas& g);
		void DrawPlate(FRYCanvas& g);
		void DrawBayBack(FRYCanvas& g);
		void DrawBayParts(FRYCanvas& g);
		void DrawTexts(FRYCanvas& g);

		std::unique_ptr<FTaskView> TV[3];
		EMode Mode = EMode::Play;
		std::vector<FPart> Bits;
		std::vector<FTxt> Texts;
		std::vector<FMark> Scr, ScrB;
		struct FRust { double X, Y, R; };
		std::vector<FRust> Rust;
		double ShakeV = 0, ShX = 0, ShY = 0, Flash = 0, InstPop = 0, Inst[4] = {0, 0, 0, 0}, Lamps[3] = {0, 0, 0};
		/** The result card waits for the server's word; without it the card says so. Late = seconds since it could show */
		void EndCard(double Late, const std::wstring& InTitle, const std::wstring& Sub, const std::wstring& Reward);
		double TrT = 0, WinT = 0, HoldT = 0;
		bool bTrHit = false, bTrClank = false, bCard = false;
	};

	// ---- one pair per stage file; Task = 0..2
	std::unique_ptr<FTaskRules> MakeStage1Rules(int Task); // bolts, rivets, level the ramp
	std::unique_ptr<FTaskView> MakeStage1View(int Task, FView& C, FTaskRules& R);
	std::unique_ptr<FTaskRules> MakeStage2Rules(int Task); // rust, hull plates on the crane, weld
	std::unique_ptr<FTaskView> MakeStage2View(int Task, FView& C, FTaskRules& R);
	std::unique_ptr<FTaskRules> MakeStage3Rules(int Task); // coolant pipes, tape, fuel
	std::unique_ptr<FTaskView> MakeStage3View(int Task, FView& C, FTaskRules& R);
	std::unique_ptr<FTaskRules> MakeStage4Rules(int Task); // jack, cables, ignition
	std::unique_ptr<FTaskView> MakeStage4View(int Task, FView& C, FTaskRules& R);
}
