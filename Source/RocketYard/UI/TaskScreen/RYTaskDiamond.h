// Rocket Yard - G-22: the diamond screen. Four lock stones hold a diamond in the rock; they break in a set order, two
// clean blows each. Hold the button to charge the swing, let go while the needle is in the green (28..58 %).
// Too weak costs nothing; too hard, the wrong stone or the diamond itself is a mistake, and three mistakes shatter it.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

namespace RYDiamond
{
/** What the hand does. Release: where the chisel's tip is, canvas units x10 */
enum EInput : uint8_t { In_Press = 1, In_Release, In_Cancel };

/** Ev_Swing: the hammer starts down (A, B = the tip, C = power 0..1). Ev_Strike: it landed (A, B = the tip, C = EStrike) */
enum EEvent { Ev_Swing = 1, Ev_Strike };

/** What a blow did */
enum EStrike
{
	Strike_Rock,    // bare rock, nothing happens
	Strike_Weak,    // a stone, but too weak
	Strike_Crack,   // first clean blow: the stone cracks
	Strike_Break,   // second clean blow: the stone falls out
	Strike_Diamond, // mistake: on the diamond
	Strike_Hard,    // mistake: too hard
	Strike_Wrong    // mistake: not this stone's turn
};
inline bool IsMistake(int Kind) { return Kind >= Strike_Diamond; }

enum EZone { Zone_Weak, Zone_Clean, Zone_Hard };

constexpr int NumStones = 4;
constexpr int MaxMistakes = 3;
constexpr double GreenMin = 0.28, GreenMax = 0.58;
/** The diamond's middle on the canvas */
constexpr double DiamondX = 400, DiamondY = 318;
/** The hands come up first: presses before this many seconds do nothing */
constexpr double ReadySeconds = 0.6;
/** From letting go to the hammer on the chisel, and until the next swing can start */
constexpr double ContactSeconds = 0.075, SwingSeconds = 0.36;

struct FPt { double X = 0, Y = 0; };
using FPoly = std::vector<FPt>;

/** The rock's own random numbers (the same numbers, and so the same rock, as the approved concept) */
struct FRockRng
{
	uint64_t S = 777123;
	double Next() { S = (S * 1664525ull + 1013904223ull) % 4294967296ull; return double(S) / 4294967296.0; }
};

struct FSpeck { double X = 0, Y = 0, R = 0, Tone = 0; };

/** One lock stone: its outline around CX, CY (judged and drawn) and its looks */
struct FStone
{
	double CX = 0, CY = 0, Tone = 0;
	FPoly Pts, HintA, HintB;
	std::vector<FSpeck> Specks;
};

class FDiamondLogic : public FRYTaskLogic
{
public:
	FDiamondLogic();
	virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	static int Zone(double P) { return P < GreenMin ? Zone_Weak : (P <= GreenMax ? Zone_Clean : Zone_Hard); }
	static bool InPoly(double X, double Y, const FPoly& P, double OX, double OY);
	/** The stone whose turn it is (-1: none left) */
	int Current() const { return Next < NumStones ? Order[Next] : -1; }

	// ---- the rock
	FStone Stones[NumStones];
	FPoly Diamond;
	FRockRng Rock; // goes on from here for the wall behind (the View)

	// ---- the game
	int Order[NumStones] = {0, 1, 2, 3};
	int Hp[NumStones] = {2, 2, 2, 2};
	/** How many stones are out, and the mistakes so far */
	int Next = 0;
	int Mistakes = 0;
	bool bHolding = false;
	double HoldT = 0;
	double Power = 0;
	bool bSwinging = false, bLanded = false;
	double SwingT = 0, SwingPower = 0, TipX = 0, TipY = 0;
	/** The last blow: its stone (-1: none) and power zone */
	int HitStone = -1;
	int HitZone = Zone_Weak;

protected:
	virtual void OnStart() override;
	virtual void OnStep() override;
	virtual void OnInput(const FRYTaskInput& In) override;

private:
	void Land();
	void Mistake(int Kind);
	int BotWait = 0;
};
}
