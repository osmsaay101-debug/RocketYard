// Rocket Yard - G-22: the cooking screen's rules (concept MG01). Meat on a grate over coals: the middle is hotter, the
// tongs move it, a click or a flick up flips it, the plate ends it. Both faces count. The drawing is in RYTaskCooking.cpp.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

namespace RYCooking
{
	/** What the hand sends */
	enum EInput : uint8_t
	{
		InHand = 1,    // A, B: where the tongs are (they trail the mouse); sent right before the others
		InGrab = 2,    // A, B: the mouse, for the hit test
		InRelease = 3, // A, B: the mouse; a quick click on the spot flips, over the plate serves, else puts it down
		InSwing = 4,   // a flick up with the meat in the tongs: flips
		InLost = 5     // the mouse left the window: the meat goes back on the grate
	};

	enum EEvent
	{
		EvGrab = 1,
		EvFlip = 2,  // A: 1 from a flick up
		EvDrop = 3,
		EvServe = 4,
		EvLand = 5,  // A: ELand
		EvCoal = 6   // left on the fire until it was coal
	};
	enum ELand { LandFlip = 0, LandDrop = 1, LandPlate = 2 };
	enum EMove { MoveNone = 0, MoveSlide = 1, MoveFlip = 2 };

	/** Order of the numbers from the station: how fast a face cooks at full heat (per second), and how done is coal */
	enum EParam { ParamCookSpeed = 0, ParamCoalAt = 1 };

	struct FPoint { double X = 0, Y = 0; };

	/** Grate coordinates (0..1, left to right and back to front) to the canvas and back */
	FPoint GratePoint(double U, double V);
	FPoint GrateUV(double X, double Y);
	/** How hot the coals are there: 0.3 at the edge, 1 in the middle */
	double HeatUV(double U, double V);
	bool OverPlate(double X, double Y);
	/** 0 raw, 1 cooked, 2 golden, 3 burnt */
	int Category(double Doneness);

	class FLogic : public FRYTaskLogic
	{
	public:
		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

		/** Lying on the grate, over the fire */
		bool OnGrate() const { return !bHeld && Move == MoveNone && !bOnPlate; }
		double OnFire() const { return Done[1 - Top]; }
		double Scale() const;

		// the meat
		double X = 232, Y = 302;
		int Top = 0;                 // the face that looks up; the other one is on the fire
		double Done[2] = {0, 0};     // 0 raw, 0.7..1.05 golden, past 1.25 burnt
		double Heat = 0;             // what the lower face gets now (0: not on the grate)
		bool bHeld = false;
		bool bOnPlate = false;
		double GripX = 0, GripY = 0; // from the meat to the tongs
		double HandX = 420, HandY = 275;

		// a move through the air
		EMove Move = MoveNone;
		double MoveT = 0, MoveD = 1;
		double FromX = 0, FromY = 0, ToX = 0, ToY = 0;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Flip(bool bSwing);
		void DropToGrate();
		void StartMove(EMove Kind, double Seconds, double InToX, double InToY);

		double CookSpeed = 0.12, CoalAt = 1.6;
		bool bTurned = false;
		int GrabStep = 0;
		double GrabX = 0, GrabY = 0;
		int BotPhase = 0, BotWait = 0;
	};
}
