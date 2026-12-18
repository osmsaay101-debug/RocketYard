// Rocket Yard - G-22: one 2D task screen game = a Logic (the rules) and a View (the drawing). Plain C++, no engine headers.
//
// The same Logic runs on the player's machine and on the server, in fixed steps of 1/60 s from the same seed. The player's
// machine sends only what the hand did (FRYTaskInput, stamped with the step it happened in); the server replays it on its
// own Logic and alone decides the result. So everything that can change the result (timers, needles, physics of the judged
// thing, random numbers of the rules) belongs in the Logic; sparks, springs, smoke and faces belong in the View.
#pragma once

#include "UI/TaskScreen/RYCanvas.h"

#include <cmath>
#include <cstdint>
#include <functional>
#include <map>
#include <memory>
#include <string>
#include <vector>

/** The games, in the order of the concept list (the number goes over the network) */
enum class ERYTask : uint8_t { None, Cooking, LockPick, Dice, Smelting, Mole, Diamond, Rocket, Count };

/** One thing the player's hand did. Id and the meaning of A, B are the game's own; A, B are whole numbers (canvas units or x100) */
struct FRYTaskInput
{
	int32_t Step = 0;
	uint8_t Id = 0;
	int16_t A = 0;
	int16_t B = 0;
};

/** Something that happened in the rules: the View reacts with effects, the server's station with sounds for others / items */
struct FRYTaskEvent
{
	int Id = 0;
	double A = 0, B = 0, C = 0;
};

/** Small repeatable random numbers (the same on every machine) */
struct FRYRng
{
	uint32_t S = 0x9E3779B9u;
	void Seed(uint32_t In) { S = In * 2654435761u + 0x9E3779B9u; if (S == 0) { S = 1; } for (int I = 0; I < 4; ++I) { Next(); } }
	uint32_t Next() { S ^= S << 13; S ^= S >> 17; S ^= S << 5; return S; }
	double Unit() { return double(Next() >> 8) / 16777216.0; }          // 0 .. <1 (Math.random())
	double Range(double A, double B) { return A + Unit() * (B - A); }
	int Int(int A, int B) { return A + int(Unit() * double(B - A + 1)); } // A .. B, both included
};

class FRYTaskLogic
{
public:
	static constexpr double Dt = 1.0 / 60.0;
	virtual ~FRYTaskLogic() {}

	/** Params: what the station hands to the game (its own order, see the game's header) */
	void Start(uint32_t Seed, const std::vector<float>& InParams)
	{
		Rng.Seed(Seed);
		Params = InParams;
		StepIndex = 0; Outcome = 0; Grade = 0; FreezeLeft = 0;
		Events.clear();
		OnStart();
	}
	void Step()
	{
		++StepIndex;
		if (FreezeLeft > 0) { --FreezeLeft; return; }
		if (Outcome == 0) { OnStep(); }
	}
	void Input(const FRYTaskInput& In) { if (Outcome == 0) { OnInput(In); } }
	/** Tests: what a good player's hand would do right now (called after every step while the bot plays) */
	virtual void Bot(std::vector<FRYTaskInput>& Out) {}

	bool IsFrozen() const { return FreezeLeft > 0; }
	double Time() const { return StepIndex * Dt; }
	double Param(size_t I, double Default) const { return I < Params.size() ? double(Params[I]) : Default; }

	int StepIndex = 0;
	/** 0 still playing, 1 done well, 2 failed. Once set the rules stop (the View plays the ending) */
	int Outcome = 0;
	/** The game's own measure of how well (cooking 0..2, items taken...) */
	int Grade = 0;
	/** Filled by the rules, emptied by the View (player) or the session (server) */
	std::vector<FRYTaskEvent> Events;

protected:
	virtual void OnStart() = 0;
	virtual void OnStep() = 0;
	virtual void OnInput(const FRYTaskInput& In) = 0;
	void Event(int Id, double A = 0, double B = 0, double C = 0) { Events.push_back({Id, A, B, C}); }
	void Finish(int InOutcome, int InGrade) { if (Outcome == 0) { Outcome = InOutcome; Grade = InGrade; } }
	/** Hit-stop: the rules (and with them the picture) hold still for this long, the same on both machines */
	void Freeze(double Seconds) { const int N = int(Seconds / Dt + 0.5); if (N > FreezeLeft) { FreezeLeft = N; } }

	FRYRng Rng;
	std::vector<float> Params;
	int FreezeLeft = 0;
};

/** The sounds a View can ask for; the window plays them with the game's procedural sounds (same order as ERYProcSfx) */
enum class ERYTaskSfx : uint8_t { None, Ratchet, Click, Hiss, Arc, Sizzle, Crack, Thud, Squeak, Rustle, Splash, Pump, Strain };
struct FRYTaskSound { ERYTaskSfx Sfx = ERYTaskSfx::None; float Volume = 1.f; float Pitch = 1.f; };

/** A particle of the shared set (the concepts' P({k: ...})) */
struct FRYPart
{
	enum EKind { Dust, Spark, Chip, Sweat, Ring, Mote, Txt, Custom };
	EKind K = Dust;
	double X = 0, Y = 0, VX = 0, VY = 0, R = 0, A = 1, Life = 1, Max = 1, Ph = 0, Rot = 0, VR = 0, S = 0, Size = 18, Fl = 0;
	FRYCol Col = FRYCol(1, 1, 1);
	std::wstring Text;
};

/** The drawing side: the panel frame, header, shake, shared particles, result card and the concepts' small helpers */
class FRYTaskView
{
public:
	explicit FRYTaskView(FRYTaskLogic& InLogic) : Logic(InLogic) { ViewRng.Seed(0x51ED270Bu); }
	virtual ~FRYTaskView() {}

	// ---- called by the window (and the offline preview)
	void Tick(double RealDt);
	void MouseMove(double X, double Y) { mx = X; my = Y; if (bResult) { bHover = InBtn(); } else { OnMove(); } }
	void MouseDown(int Button); // 0 left, 1 middle, 2 right (as in the browser)
	void MouseUp(int Button) { if (!bResult) { OnUp(Button, false); } }
	/** The pointer left the window or the window lost the mouse: every held button counts as let go */
	void MouseLost() { if (!bResult) { OnUp(0, true); OnUp(2, true); } }
	void Draw(FRYCanvas& g);
	/** The server's final word: Reward replaces the card's big line */
	void ServerResult(bool bGood, const std::wstring& Reward);
	/** Whole numbers the station sent during the game (dice: the roll) */
	virtual void OnServer(const std::vector<int32_t>& Data) {}
	/** The player closed the result card, or it has been up long enough */
	bool WantsClose() const { return bCloseAsked || (bResult && ResultT > ResultSeconds); }
	bool HasResult() const { return bResult; }

	std::vector<FRYTaskInput> Outbox;   // to the server, in order
	std::vector<FRYTaskSound> Sounds;   // to play, in order
	bool bBot = false;                  // tests: the Logic's Bot plays

protected:
	// ---- what a game fills in
	/** Once, before the first Tick (the Logic has started) */
	virtual void OnBegin() {}
	virtual void OnDown(int Button) {}
	virtual void OnUp(int Button, bool bLost) {}
	virtual void OnMove() {}
	/** An event of the rules (also fires for the player's own inputs at once) */
	virtual void OnEvent(const FRYTaskEvent& E) {}
	/** Every frame, not while a hit-stop holds. The rules have already been stepped */
	virtual void Update(double dt) {}
	/** The still background, painted once into a picture (canvas units 800 x 560; the scene window is 20,80 760x460) */
	virtual void PaintBg(FRYCanvas& g) {}
	/** Everything that moves, clipped to the scene window and shaken */
	virtual void Scene(FRYCanvas& g) {}
	/** Over the header, not clipped (top right corner is free from x = 500) */
	virtual void Hud(FRYCanvas& g) {}
	/** The tool in the hand, on top of everything */
	virtual void Cursor(FRYCanvas& g) { Pointer(g); }

	/** Tell the rules (here and on the server) what the hand did. Only whole numbers travel */
	void Send(int Id, int A = 0, int B = 0);
	/** For a position the rules need all the time: sends at most every MinSteps and only when it moved by MinMove or more.
	 *  The rules must use the sent value, never the live mouse */
	void SendAim(int Id, double X, double Y, int MinSteps = 6, int MinMove = 2);
	/** Show the result card (once the ending animation is over) */
	void ShowResult(const std::wstring& Title, const std::wstring& Sub, const std::wstring& Reward, const FRYCol& Col);

	// ---- helpers with the concepts' names
	static double cl(double V, double A, double B) { return V < A ? A : V > B ? B : V; }
	static double lp(double A, double B, double T) { return A + (B - A) * T; }
	double R(double A, double B) { return ViewRng.Range(A, B); } // looks only, never the rules
	double Rnd() { return ViewRng.Unit(); }
	static double eio(double T) { return T < 0.5 ? 2 * T * T : 1 - std::pow(-2 * T + 2, 2) / 2; }
	static double eoc(double T) { return 1 - std::pow(1 - T, 3); }
	static double eob(double T) { const double C1 = 1.70158, C3 = C1 + 1; return 1 + C3 * std::pow(T - 1, 3) + C1 * std::pow(T - 1, 2); }
	/** A rounded rectangle as the current path */
	static void rr(FRYCanvas& g, double X, double Y, double W, double H, double Rad);
	static FRYPaint lg(double X0, double Y0, double X1, double Y1, std::initializer_list<FRYStop> St);
	static FRYPaint rg(double X, double Y, double R0, double R1, std::initializer_list<FRYStop> St);
	/** An ellipse as the current path */
	static void el(FRYCanvas& g, double X, double Y, double RX, double RY, double Rot = 0);
	static void ln(FRYCanvas& g, double X0, double Y0, double X1, double Y1, double Width, const FRYPaint& Col);
	/** printf for screen text: Fmt(L"%d / 5 pim", N) */
	static std::wstring Fmt(const wchar_t* Format, ...);

	void Shake(double Amount, double Seconds) { ShakeA = Amount; ShakeT = ShakeD = Seconds; }
	void Snd(ERYTaskSfx Sfx, double Volume = 1, double Pitch = 1) { if (Sounds.size() < 12) { Sounds.push_back({Sfx, float(Volume), float(Pitch)}); } }
	FRYPart& Add(FRYPart::EKind K, double X, double Y, double Life);
	void Dust(double X, double Y, int N, double Speed, const FRYCol& Col = FRYCol("#C8AF8C"));
	void Spark(double X, double Y, int N, double Speed);
	void Chip(double X, double Y, int N, double Speed, const FRYCol& Col, double Floor = 0);
	void Text(double X, double Y, const std::wstring& S, const FRYCol& Col, double Size = 18);
	void Ring(double X, double Y, double Rad, const FRYCol& Col);
	/** Draws the shared particles; call it in Scene where they belong */
	void DrawParts(FRYCanvas& g);
	/** The plain arrow pointer */
	void Pointer(FRYCanvas& g);
	/** A picture painted once per canvas size and kept (layers of the background) */
	std::shared_ptr<const FRYBitmap> Layer(FRYCanvas& g, int Key, const std::function<void(FRYCanvas&)>& Paint);
	/** Paint Key again the next time it is asked for */
	void DropLayer(int Key) { Layers.erase(Key); }

	/** The server's result has come */
	bool ServerSaid() const { return bServerSaid; }

	FRYTaskLogic& Logic;
	std::wstring Title;
	std::wstring Hint;
	double t = 0;            // seconds of picture time (stands still in a hit-stop)
	double mx = 400, my = 330; // the mouse in canvas units
	std::vector<FRYPart> Parts;
	double ResultSeconds = 4.0;

private:
	void Drain();
	void UpdateParts(double dt);
	void DrawResult(FRYCanvas& g);
	void FitServerWord();
	bool InBtn() const { return mx >= 330 && mx <= 470 && my >= 350 && my <= 394; }

	FRYRng ViewRng;
	bool bBegun = false;
	double StepAcc = 0;
	double ShakeA = 0, ShakeT = 0, ShakeD = 1;
	bool bResult = false, bHover = false, bCloseAsked = false, bServerSaid = false, bServerGood = false;
	double ResultT = 0;
	std::wstring RTitle, RSub, RReward, ServerReward;
	FRYCol RCol;
	std::map<int, std::pair<double, std::shared_ptr<const FRYBitmap>>> Layers;
	std::map<int, FRYTaskInput> LastAim;
};

// One pair per game, defined in the game's own file
#define RY_TASK_GAME(Name) \
	std::unique_ptr<FRYTaskLogic> RYMake##Name##Logic(); \
	std::unique_ptr<FRYTaskView> RYMake##Name##View(FRYTaskLogic& InLogic);
RY_TASK_GAME(Cooking)
RY_TASK_GAME(LockPick)
RY_TASK_GAME(Dice)
RY_TASK_GAME(Smelting)
RY_TASK_GAME(Mole)
RY_TASK_GAME(Diamond)
RY_TASK_GAME(Rocket)

/** By number (RYTaskGames.cpp); null for None */
std::unique_ptr<FRYTaskLogic> RYMakeTaskLogic(ERYTask Game);
std::unique_ptr<FRYTaskView> RYMakeTaskView(ERYTask Game, FRYTaskLogic& InLogic);
