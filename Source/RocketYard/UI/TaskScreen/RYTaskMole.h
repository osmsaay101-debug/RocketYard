// Rocket Yard - G-22: the thief mole's 2D task screen (concept MG11): whack the mole that carries your things, 7 holes, 30 s.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

namespace RYMole
{
	constexpr int NumHoles = 7;
	constexpr int MaxItems = 3;

	/** The numbers the station hands over, in this order (FRYTaskLogic::Start) */
	enum EParam
	{
		PCount,   // stolen items, 1..3
		PSeconds, // how long the mole stays
		PKind0,   // what each item is (EKind): PKind0 + item
		PKind1,
		PKind2
	};

	enum EKind { Cob, Pouch };

	/** What the hand does: a click. A, B = where the shovel comes down (canvas units) */
	enum EInput { InHit = 1 };

	enum EEvent
	{
		EvPop = 1, // A hole: a mole came up
		EvSwing,   // A, B: the shovel goes up for a blow there
		EvDive,    // A hole: it braces to dive
		EvDuck,    // A hole: down it goes
		EvGone,    // A hole, B 1 = with a stolen thing in its mouth
		EvHit,     // A hole, B item won back (-1: it carried nothing)
		EvWon,     // A item, B how many are back now, C how many were stolen (the station gives the item back on this)
		EvMiss,    // A, B: the shovel hit the soil there
		EvBounce,  // A, B where, C size
		EvStored   // A slot: the thing reached the header
	};

	struct FHole { double X, Y, S; };
	const FHole& Hole(int I);

	enum class EMole : uint8_t { Hidden, Up, Dive, Hit };
	struct FMole
	{
		EMole St = EMole::Hidden;
		double T = 0;                  // seconds in this state
		double E = 0, EV = 0, Tgt = 0; // how far out of the hole (a spring)
		double K = 380, C = 17;
		double Dur = 1;
		double Cool = 0;
		double Look = 0, LookTo = 0, LookT = 0.3; // moves the head, so it belongs to the rules
		int Item = -1;                 // the stolen thing in its mouth
	};

	enum class ESwing : uint8_t { Idle, Wind, Smack, Recover };
	struct FSwing { ESwing St = ESwing::Idle; double T = 0, X = 0, Y = 0; };

	enum class EFly : uint8_t { Air, Rest, Fly };
	/** A thing knocked out of a mole's mouth on its way to the header */
	struct FItem
	{
		EFly St = EFly::Air;
		int Kind = Cob, Slot = 0, Bounces = 0;
		double X = 0, Y = 0, VX = 0, VY = 0, Rot = 0, VR = 0, GY = 0, S = 1, T = 0, Sq = 1, FX = 0, FY = 0;
	};

	constexpr double WindSeconds = 0.09, SmackSeconds = 0.055, RecoverSeconds = 0.3;

	class FLogic : public FRYTaskLogic
	{
	public:
		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

		/** The picture goes on for a moment after the end (moles sink, things fly home). Only the player's copy calls it */
		void After();

		double HeadX(int I) const { return Hole(I).X + Moles[I].Look * 9 * Hole(I).S; }
		double HeadY(int I) const { return Hole(I).Y + (80 - Moles[I].E * 120) * Hole(I).S; }

		FMole Moles[NumHoles];
		FSwing Swing;
		std::vector<FItem> Items;
		int Count = MaxItems;        // stolen
		int Recovered = 0;           // knocked out of a mole's mouth: won back
		int Shown = 0;               // arrived in the header
		int Kinds[MaxItems] = {Cob, Pouch, Cob};
		int SlotKind[MaxItems] = {Cob, Pouch, Cob};
		bool bWon[MaxItems] = {false, false, false};
		double Seconds = 30, Left = 30;
		double Played = 0;           // seconds without the hit-stops

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override;
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void StepSwing();
		void StepMole(int I);
		void StepItems();
		void Spawn(double Diff);
		void Impact();

		double SpawnT = 0.55, LastThief = -1.4;
		int LastHole = -1;
	};
}
