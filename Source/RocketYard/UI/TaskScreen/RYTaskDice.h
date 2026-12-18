// Rocket Yard - G-22: dice against the house on a 2D task screen (concept MG04_Zar).
// The roll is the server's secret, so it is not in these rules: the Logic only keeps the order of a round (bet, throw,
// over, next) and passes the throw on as an event. The station (ADiceDealer) takes the money, rolls, pays and answers
// with ServerSendTaskData; the View lets the dice land on exactly those faces.
#pragma once

#include "UI/TaskScreen/RYTaskGame.h"

namespace RYDice
{
	/** What the hand did */
	enum EInput { InBet = 1 /* A = 25, 50, 100 */, InThrow = 2, InThud = 3 /* a cup hit the table: hit-stop */, InRoundOver = 4, InNext = 5 };
	/** EvThrow reaches the station on the server: A = the bet */
	enum EEvent { EvBet = 1, EvThrow = 2, EvNext = 3 };
	/** TaskParams: coins in the pocket, 1 = the table is open */
	enum EParam { PaCoins = 0, PaOpen = 1 };
	/** ServerSendTaskData: always this many numbers, in this order */
	enum EData { DaPlayerA = 0, DaPlayerB, DaHouseA, DaHouseB, DaPayout, DaCoins, DaError, DaCount };
	/** DaError. ErrCoinsOnly: not an answer, only the pocket changed. ErrNoAnswer: never sent, the screen's own */
	enum EError { ErrCoinsOnly = -1, ErrNone = 0, ErrNoMoney = 1, ErrClosed = 2, ErrTooFast = 3, ErrBadBet = 4, ErrNoAnswer = 5 };

	inline bool IsBet(int V) { return V == 25 || V == 50 || V == 100; }

	class FLogic : public FRYTaskLogic
	{
	public:
		enum EPhase { Betting, BetDown, Thrown, Over };
		EPhase Phase = Betting;
		int Bet = 0;

		virtual void Bot(std::vector<FRYTaskInput>& Out) override;

	protected:
		virtual void OnStart() override;
		virtual void OnStep() override {}
		virtual void OnInput(const FRYTaskInput& In) override;

	private:
		void Go(EPhase To) { Phase = To; PhaseStep = StepIndex; }
		int PhaseStep = 0;
		int BotBets = 0;
	};
}
