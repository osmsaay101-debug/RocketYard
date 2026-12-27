#include "Escape/RocketFitRules.h"

namespace RYFit
{
	namespace
	{
		constexpr double Dt = FRYTaskLogic::Dt;
		double Far(double X, double Y) { return std::sqrt(X * X + Y * Y); }
		double Sign(double V) { return V < 0 ? -1 : 1; }
	}

	// ------------------------------------------------------------------------------------------------------ the base

	void FGame::Keep(std::vector<uint8_t>& Out) const
	{
		Out.clear();
		for (int I = 0; I < Num; ++I)
		{
			Out.push_back(uint8_t(Clamp(Done[I], 0, 1) * 240 + 0.5)); // 240: thirds, quarters and fifths stay whole
		}
	}

	void FGame::OnStart()
	{
		HX = HY = Speed = DoneT = LastX = LastY = 0;
		bLeft = bRight = false;
		for (int I = 0; I < Num; ++I)
		{
			// a job saved while this game still had another number of pieces is begun anew
			const double Kept = Params.size() == size_t(PaKept + Num) ? Param(PaKept + I, 0) : 0;
			Done[I] = Kept >= 0 ? Clamp(Kept / 240, 0, 1) : 0;
		}
		Rng.Seed(uint32_t(Clamp(Param(PaLook, 0), 0, 255)) * 31u + uint32_t(Number)); // whoever goes on finds the same board
		Lay();
	}

	void FGame::TakeHand(const FRYTaskInput& In)
	{
		HX = Clamp(In.A / 100.0, -HalfWide, HalfWide);
		HY = Clamp(In.B / 100.0, -HalfHigh, HalfHigh);
	}

	void FGame::OnInput(const FRYTaskInput& In)
	{
		if (In.Id < InAim || In.Id > InAltUp)
		{
			return;
		}
		TakeHand(In);
		if (In.Id == InAim || DoneT > 0)
		{
			return;
		}
		const bool bRightOne = In.Id == InAltDown || In.Id == InAltUp, bOn = In.Id == InDown || In.Id == InAltDown;
		bool& bNow = bRightOne ? bRight : bLeft;
		if (bNow != bOn)
		{
			bNow = bOn;
			Button(bRightOne, bOn);
		}
	}

	void FGame::OnStep()
	{
		if (DoneT > 0)
		{
			DoneT += Dt;
			if (DoneT > 0.5)
			{
				Finish(1, 0);
			}
			return;
		}
		Speed += (Far(HX - LastX, HY - LastY) / Dt - Speed) * 0.25;
		LastX = HX;
		LastY = HY;
		if (!IsDone())
		{
			Work();
		}
		if (IsDone())
		{
			DoneT = Dt;
			Event(EvDone);
		}
	}

	void FGame::Bot(std::vector<FRYTaskInput>& Out)
	{
		if (DoneT > 0 || Outcome != 0)
		{
			return;
		}
		FBotHand Hand;
		Hand.X = HX;
		Hand.Y = HY;
		BotHand(Hand);
		FRYTaskInput In;
		In.A = int16_t(std::lround(Clamp(Hand.X, -HalfWide, HalfWide) * 100));
		In.B = int16_t(std::lround(Clamp(Hand.Y, -HalfHigh, HalfHigh) * 100));
		// like a player's hand: not at every step, the server takes 40 inputs a second and no more
		const bool bMoved = std::fabs(In.A - HX * 100) > 1 || std::fabs(In.B - HY * 100) > 1;
		if (bMoved && (StepIndex % 3 == 0 || Hand.bLeft != bLeft || Hand.bRight != bRight))
		{
			In.Id = InAim;
			Out.push_back(In);
		}
		if (Hand.bLeft != bLeft)
		{
			In.Id = uint8_t(Hand.bLeft ? InDown : InUp);
			Out.push_back(In);
		}
		if (Hand.bRight != bRight)
		{
			In.Id = uint8_t(Hand.bRight ? InAltDown : InAltUp);
			Out.push_back(In);
		}
	}

	// ------------------------------------------------------------------------------------------------------ 1, legs

	void FSpring::Button(bool bRightOne, bool bOn)
	{
		if (!bOn)
		{
			return;
		}
		if (!bRightOne)
		{
			Off = Rod + Sag - HY * 0.7; // he takes hold of it where it is
			Knock(KnClick, 0, Rod - 24);
			return;
		}
		const int I = First();
		if (Swing < 0.25)
		{
			return;
		}
		Swing = 0;
		if (std::fabs(Rod) <= Fit)
		{
			Done[I] = std::fmin(1, Done[I] + 1.0 / Strikes);
			Knock(KnHammer, 0, 0);
			Jolt = (Rng.Unit() < 0.5 ? -1 : 1) * Rng.Range(1.6, 2.8); // the blow shakes it
			if (Done[I] > 0.99)
			{
				Piece(I);
				Rod = Rest;
				bLeft = false; // the next leg: he takes hold of it anew
			}
		}
		else
		{
			Done[I] = std::fmax(0, Done[I] - 1.0 / Strikes);
			Slip(0, 0, 0);
			Jolt = -3;
		}
	}

	void FSpring::Work()
	{
		Swing += Dt;
		Phase += Dt;
		Sag = 0.9 * std::sin(Phase * 1.7) + 0.6 * std::sin(Phase * 2.9 + 1);
		Jolt *= 1 - 5 * Dt;
		const double Goal = bLeft ? Clamp(HY * 0.7 + Off - Sag + Jolt, Rest - 1, 3) : Rest;
		Rod += (Goal - Rod) * std::fmin(1, Dt * (bLeft ? 11 : 6));
	}

	void FSpring::BotHand(FBotHand& Hand)
	{
		Hand.bLeft = bLeft || HY < -5;
		if (bLeft)
		{
			const double Goal = (Sag - Off - Jolt) / 0.7;
			Hand.Y += Clamp(Goal - Hand.Y, -0.6, 0.6);
		}
		else
		{
			Hand.Y = -6;
		}
		Hand.bRight = !bRight && std::fabs(Rod) < Fit * 0.6 && Swing > 0.7;
	}

	// ------------------------------------------------------------------------------------------------------ 2, tail sheets

	void FSeam::Lay()
	{
		for (int I = 0; I < Cells; ++I)
		{
			Fill[I] = I % PerPiece < int(Done[I / PerPiece] * PerPiece + 0.5) ? 1 : 0;
			Age[I] = 9;
		}
		bArc = false;
	}

	void FSeam::Work()
	{
		Bad = std::fmax(0, Bad - Dt);
		for (double& A : Age)
		{
			A += Dt;
		}
		const bool bInside = std::fabs(HX) < EndX + 1.5;
		if (!bLeft || !bInside || std::fabs(HY - JointY(HX)) > Near)
		{
			if (bLeft && bArc && bInside)
			{
				Bad = 0.8;
				Slip(0, HX, HY); // it spatters on the bare sheet
			}
			bArc = false;
			return;
		}
		bArc = true;
		if ((Crackle -= Dt) <= 0)
		{
			Crackle = 0.09;
			Knock(KnWeld, HX, JointY(HX));
		}
		bool bOpen = false;
		for (int I = 0; I < Cells; ++I)
		{
			if (Fill[I] >= 1 || std::fabs(CellX(I) - HX) > Reach)
			{
				continue;
			}
			bOpen = true;
			if ((Fill[I] += Dt / Melts) >= 1)
			{
				Fill[I] = 1;
				Age[I] = 0;
				const int P = I / PerPiece;
				int Closed = 0;
				for (int K = 0; K < PerPiece; ++K)
				{
					Closed += Fill[P * PerPiece + K] >= 1 ? 1 : 0;
				}
				Done[P] = double(Closed) / PerPiece;
				if (Closed == PerPiece)
				{
					Piece(P);
				}
			}
		}
		if (bOpen && Speed > Fast && Bad <= 0)
		{
			Bad = 0.8;
			Slip(1, HX, HY);
		}
	}

	void FSeam::BotHand(FBotHand& Hand)
	{
		const double To = CellX(Gap()) + 1.0, Way = To - Hand.X;
		const bool bThere = std::fabs(Way) < 2.6;
		Hand.X += Clamp(Way, bThere ? -0.45 : -1.2, bThere ? 0.45 : 1.2);
		Hand.Y = JointY(Hand.X);
		Hand.bLeft = bThere && (bLeft || Speed < 14) && std::fabs(HY - JointY(HX)) < 1;
	}

	// ------------------------------------------------------------------------------------------------------ 3, sill

	void FSill::Lay()
	{
		Loose = Rng.Int(0, 1);
		Shift = Rng.Range(1.5, 4) * (Rng.Unit() < 0.5 ? -1 : 1);
		End = Done[0] >= 1 ? 0 : Rest;
	}

	void FSill::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		Held = -1;
		if (!bOn)
		{
			return;
		}
		if (Done[0] < 1)
		{
			Knock(KnClick, SideX(Loose), Mark + End);
			return;
		}
		const int I = HX < 0 ? 0 : 1;
		if (Done[1 + I] < 1 && Far(HX - SideX(I), HY - Mark) < 12)
		{
			Held = I;
			Last = std::atan2(HY - Mark, HX - SideX(I));
			Knock(KnClick, SideX(I), Mark);
		}
	}

	void FSill::Work()
	{
		if (Done[0] < 1)
		{
			// it is heavy: it follows late and never lies quite still
			Sag = 0.45 * std::sin(Time() * 1.6) + 0.25 * std::sin(Time() * 2.7 + 1);
			const double Goal = bLeft ? Clamp(HY * 0.55 + Shift - Sag, Rest, 7) : Rest;
			End += (Goal - End) * std::fmin(1, Dt * (bLeft ? 6 : 4));
			Holds = bLeft && std::fabs(End) <= Fit * (Holds > 0 ? 1.6 : 1) ? Holds + Dt : 0;
			if (Holds > HoldFor)
			{
				End = Holds = 0;
				bLeft = false; // the bolt goes through; he lets go
				Knock(KnThud, SideX(Loose), Mark);
				Piece(0);
			}
			return;
		}
		if (Held < 0)
		{
			return;
		}
		const double Now = std::atan2(HY - Mark, HX - SideX(Held));
		const double By = Clamp(-Wrap(Now - Last), -0.35, 0.35);
		Last = Now;
		Angle[Held] += By;
		if (By <= 0)
		{
			return; // backward it only rattles, that is what a ratchet is for
		}
		double& Tight = Done[1 + Held];
		Tight = std::fmin(1, Tight + By / (2 * Pi) / Turns);
		if ((Clicks += By) > Pi / 6)
		{
			Clicks = 0;
			Knock(KnRatchet, SideX(Held), Mark);
		}
		if (Tight >= 1)
		{
			Knock(KnThud, SideX(Held), Mark);
			Piece(1 + Held);
			Held = -1;
		}
	}

	void FSill::BotHand(FBotHand& Hand)
	{
		if (Done[0] < 1)
		{
			Hand.bLeft = true;
			Hand.Y += Clamp((Sag - Shift) / 0.55 - Hand.Y, -0.4, 0.4);
			return;
		}
		if (Held < 0)
		{
			const int I = Done[1] < 1 ? 0 : 1;
			Hand.X = SideX(I);
			Hand.Y = Mark + 6;
			Hand.bLeft = !bLeft && Far(HX - Hand.X, HY - Hand.Y) < 0.5;
			return;
		}
		Hand.bLeft = true;
		Hand.X = SideX(Held) + 6 * std::cos(Last - 0.10);
		Hand.Y = Mark + 6 * std::sin(Last - 0.10);
	}

	// ------------------------------------------------------------------------------------------------------ 4, hull sheets

	void FRivet::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne || !bOn)
		{
			return;
		}
		if (Done[0] < 1)
		{
			Knock(KnClick, Edge, 0);
			return;
		}
		if (Jab < 0.12)
		{
			return;
		}
		Jab = 0;
		for (int I = 0; I < 4; ++I)
		{
			if (Done[1 + I] < 1 && Far(HX - HoleX, HY - HoleY(I)) < Near)
			{
				Knock(KnHammer, HoleX, HoleY(I));
				Piece(1 + I);
				return;
			}
		}
		Knock(KnTin, HX, HY);
	}

	void FRivet::Work()
	{
		Jab += Dt;
		if (Done[0] >= 1)
		{
			return;
		}
		const double Start = From + 1.5, Goal = bLeft ? Clamp(HX, Start, Shut + 1) : Start; // let go, it rolls up again
		Edge += Clamp((Goal - Edge) * 9, -Pulls, Pulls) * Dt;
		if (Edge >= Shut - 0.4)
		{
			Edge = Shut;
			bLeft = false; // now the rivet gun
			Knock(KnThud, Shut, 0);
			Piece(0);
		}
	}

	void FRivet::BotHand(FBotHand& Hand)
	{
		if (Done[0] < 1)
		{
			Hand.bLeft = true;
			Hand.X = std::fmin(28, Hand.X + 0.9);
			return;
		}
		const int I = First() - 1;
		const double DX = HoleX - Hand.X, DY = HoleY(I) - Hand.Y, D = Far(DX, DY);
		if (D > 0.3)
		{
			Hand.X += DX / D * std::fmin(D, 0.8);
			Hand.Y += DY / D * std::fmin(D, 0.8);
		}
		Hand.bLeft = !bLeft && D < 0.6 && Jab > 0.25;
	}

	// ------------------------------------------------------------------------------------------------------ 5, nose

	void FCone::Lay()
	{
		const bool bSits = Done[0] >= 1;
		X = bSits ? 0 : Rng.Range(5, 9) * (Rng.Unit() < 0.5 ? -1 : 1);
		Y = bSits ? Bottom : Top;
		Closes = Done[1] >= 1 ? 1 : 0;
		Hook = 0;
	}

	void FCone::Button(bool bRightOne, bool bOn)
	{
		if (bOn && Done[0] >= 1 && Closes <= 0)
		{
			Closes = Dt;
			Knock(KnRatchet, 0, Bottom);
		}
	}

	void FCone::Work()
	{
		if (Done[0] >= 1)
		{
			if (Closes > 0 && (Closes += Dt / Snaps) >= 1)
			{
				Closes = 1;
				Knock(KnHammer, 3, Bottom);
				Piece(1);
			}
			return;
		}
		const double Want = Clamp(HX, -20, 20) - Hook;
		Hook += Clamp(Want, -45 * Dt, 45 * Dt);
		if ((Gust -= Dt) < 0)
		{
			Gust = Rng.Range(1.6, 3.2);
			VX += Rng.Range(-9, 9); // a draught in the shaft
		}
		VX += (-Pull * Pull * (X - Hook) - 0.25 * VX) * Dt;
		X += VX * Dt;
		if (bLeft)
		{
			Y -= 6 * Dt;
		}
		else if (bRight)
		{
			Y = std::fmin(Top, Y + 9 * Dt);
		}
		if (Y > Bottom)
		{
			return;
		}
		if (std::fabs(X) <= Fit && std::fabs(VX) < 14)
		{
			X = VX = 0;
			Y = Bottom;
			bLeft = bRight = false; // the clamp wants a press of its own
			Knock(KnThud, 0, Bottom);
			Piece(0);
		}
		else
		{
			Slip(std::fabs(X) > Fit ? 0 : 1, X, Bottom);
			Y = Bottom + 3.5;
			VX += Sign(X) * 14;
		}
	}

	void FCone::BotHand(FBotHand& Hand)
	{
		if (Done[0] >= 1)
		{
			Hand.bRight = !bRight;
			return;
		}
		Hand.X = Clamp(-3.0 * VX / (Pull * Pull), -9, 9);
		Hand.Y = 0;
		Hand.bLeft = std::fabs(X) < 1.2 && std::fabs(VX) < 6 && (Y > Bottom + 1 || std::fabs(X) < 1);
		Hand.bRight = !Hand.bLeft && Y < Bottom + 1.5;
	}

	// ------------------------------------------------------------------------------------------------------ 6, portholes

	void FPorthole::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			Angle[I] = Done[I] >= 1 ? 0 : Rng.Range(60, 170) * (Rng.Unit() < 0.5 ? -1 : 1);
			In[I] = Done[I] >= 1 ? 1 : 0;
		}
	}

	void FPorthole::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		Held = -1;
		for (int I = 0; bOn && I < Num; ++I)
		{
			if (Done[I] < 1 && Far(HX - SeatX(I), HY) < 9.5)
			{
				Held = I;
				Last = std::atan2(HY, HX - SeatX(I));
				Knock(KnClick, SeatX(I), 0);
			}
		}
	}

	void FPorthole::Work()
	{
		for (int I = 0; I < Num; ++I)
		{
			if (I != Held && Done[I] < 1)
			{
				In[I] = std::fmax(0, In[I] - Dt * 3);
			}
		}
		if (Held < 0)
		{
			return;
		}
		const int I = Held;
		const double Now = std::atan2(HY, HX - SeatX(I));
		const double By = Wrap(Now - Last) * 180 / Pi;
		Last = Now;
		// pressed against the rubber it turns heavily, and the rubber turns it back a little
		Angle[I] += By * (bRight ? 0.35 : 0.85);
		if (bRight)
		{
			Angle[I] += Sign(Angle[I]) * 5 * Dt;
		}
		Angle[I] = Wrap(Angle[I] * Pi / 180) * 180 / Pi;
		if (!bRight)
		{
			In[I] = std::fmax(0, In[I] - Dt * 3);
			return;
		}
		In[I] += Dt / Seat;
		if (std::fabs(Angle[I]) > Fit && In[I] > 0.35)
		{
			In[I] = 0; // a tooth stands on the rim: it springs back out
			Angle[I] += Sign(Angle[I]) * 12;
			bRight = false;
			Slip(0, SeatX(I), 0);
		}
		else if (In[I] >= 1)
		{
			In[I] = 1;
			Angle[I] = 0;
			Held = -1;
			Knock(KnThud, SeatX(I), 0);
			Knock(KnPop, SeatX(I), 0); // its latch
			Piece(I);
		}
	}

	void FPorthole::BotHand(FBotHand& Hand)
	{
		if (Held < 0)
		{
			const int I = First();
			Hand.X = SeatX(I) + 5;
			Hand.Y = 0;
			Hand.bLeft = !bLeft && Far(HX - Hand.X, HY) < 1;
			return;
		}
		Hand.bLeft = true;
		const bool bFits = std::fabs(Angle[Held]) < Fit * 0.5;
		const double By = bFits ? 0 : Clamp(-Angle[Held] * 0.4, -5, 5) * Pi / 180;
		Hand.X = SeatX(Held) + 5 * std::cos(Last + By);
		Hand.Y = 5 * std::sin(Last + By);
		Hand.bRight = bFits;
	}

	// ------------------------------------------------------------------------------------------------------ 7, fuel lines

	int FPipes::Opens(int InKind, int InTurn)
	{
		static const int Base[] = { 1 | 4, 4 | 2, 1 | 2 | 4 };
		const int B = Base[InKind];
		return ((B << (InTurn & 3)) | (B >> (4 - (InTurn & 3)))) & 15; // right, down, left, up: clockwise
	}

	void FPipes::Lay()
	{
		// a way from the left edge to the right one, both in the middle row: in every column it may go up or down before it goes on
		int Way[Cells], NumWay = 0, From[Cells + 1] = {}, Row = 1;
		From[0] = 4;
		bool bStraightThrough = true;
		for (int Col = 0; Col < Wide; ++Col)
		{
			int To = Col == Wide - 1 ? 1 : Rng.Int(0, High - 1);
			if (Col == 2 && bStraightThrough && To == Row)
			{
				To = Row == 0 ? 2 : 0; // it never is one straight line
			}
			bStraightThrough = bStraightThrough && To == Row;
			while (true)
			{
				Way[NumWay++] = Row * Wide + Col;
				if (Row == To)
				{
					break;
				}
				From[NumWay] = To > Row ? 8 : 2;
				Row += To > Row ? 1 : -1;
			}
			From[NumWay] = 4;
		}
		for (int C = 0; C < Cells; ++C)
		{
			Kind[C] = Rng.Int(Straight, Tee);
			Turn[C] = Rng.Int(0, 3);
			Good[C] = -1;
		}
		for (int I = 0; I < NumWay; ++I)
		{
			const int Next = I + 1 < NumWay ? From[I + 1] : 4;
			const int Out = Next == 4 ? 1 : Next == 8 ? 2 : 8; // the side opposite to where the next one takes it in
			const int Sides = From[I] | Out;
			const int C = Way[I];
			Kind[C] = Sides == 5 || Sides == 10 ? Straight : Elbow;
			for (int T = 3; T >= 0; --T)
			{
				Good[C] = Opens(Kind[C], T) == Sides ? T : Good[C];
			}
			Turn[C] = (Good[C] + Rng.Int(1, Kind[C] == Straight ? 1 : 3)) & 3;
		}
		// what was turned before is kept as 0.1 + a quarter for each turn
		for (int C = 0; C < Cells; ++C)
		{
			if (Done[1 + C] > 0.05)
			{
				Turn[C] = int(Clamp((Done[1 + C] - 0.1) * 4 + 0.5, 0, 3));
			}
			Done[1 + C] = 0.1 + Turn[C] * 0.25;
		}
		bOpen = false;
		NumRun = 0;
		Fill = 0;
	}

	int FPipes::Way(int* Out, bool& bThrough) const
	{
		bThrough = false;
		int C = Wide, In = 4, Count = 0;
		while (Count < Cells)
		{
			const int Open = Opens(Kind[C], Turn[C]);
			if (!(Open & In))
			{
				return Count;
			}
			Out[Count++] = C;
			const int Rest = Open & ~In;
			if (Rest & (Rest - 1))
			{
				return Count; // a tee: it runs out at its other end
			}
			const int Col = C % Wide, Row = C / Wide;
			if (Rest == 1 && Col == Wide - 1)
			{
				bThrough = Row == 1;
				return Count;
			}
			if ((Rest == 4 && Col == 0) || (Rest == 2 && Row == High - 1) || (Rest == 8 && Row == 0))
			{
				return Count;
			}
			C += Rest == 1 ? 1 : Rest == 4 ? -1 : Rest == 2 ? Wide : -Wide;
			In = Rest == 1 ? 4 : Rest == 4 ? 1 : Rest == 2 ? 8 : 2;
			for (int I = 0; I < Count; ++I)
			{
				if (Out[I] == C)
				{
					return Count; // round in a circle
				}
			}
		}
		return Count;
	}

	void FPipes::Tally(int& Of, int& Is) const
	{
		Of = 0;
		Is = 0;
	}

	void FPipes::Button(bool bRightOne, bool bOn)
	{
		if (!bOn)
		{
			return;
		}
		if (!bRightOne && HX < CellX(0) - Step * 0.5)
		{
			if (!bOpen && std::fabs(HY) < 7)
			{
				bOpen = true;
				NumRun = 0;
				Fill = 0;
				Knock(KnSqueak, ValveX, 0);
			}
			return;
		}
		const int Col = int(std::floor((HX - CellX(0)) / Step + 0.5)), Row = int(std::floor((CellY(0) - HY) / Step + 0.5));
		if (Col < 0 || Col >= Wide || Row < 0 || Row >= High)
		{
			return;
		}
		const int C = Row * Wide + Col;
		for (int I = 0; I < NumRun; ++I)
		{
			if (Run[I] == C)
			{
				return; // there is fuel in it
			}
		}
		Turn[C] = (Turn[C] + (bRightOne ? 3 : 1)) & 3;
		Done[1 + C] = 0.1 + Turn[C] * 0.25;
		Knock(KnRatchet, CellX(C), CellY(C));
	}

	void FPipes::Work()
	{
		if (!bOpen)
		{
			return;
		}
		int Cell[Cells];
		bool bThrough = false;
		const int Count = Way(Cell, bThrough);
		if (NumRun == 0)
		{
			if (Count == 0)
			{
				bOpen = false;
				Slip(0, CellX(Wide) - Step * 0.5, 0);
				return;
			}
			Run[NumRun++] = Cell[0];
		}
		if ((Fill += Dt / FillTime) < 1)
		{
			return;
		}
		Fill = 0;
		if (NumRun < Count)
		{
			Run[NumRun] = Cell[NumRun];
			++NumRun;
			Knock(KnWet, CellX(Run[NumRun - 1]), CellY(Run[NumRun - 1]));
		}
		else if (bThrough)
		{
			Knock(KnThud, 29, 0);
			Piece(0);
		}
		else
		{
			const int C = Run[NumRun - 1];
			bOpen = false;
			NumRun = 0;
			Slip(0, CellX(C), CellY(C)); // it sprays out of the open end
		}
	}

	void FPipes::BotHand(FBotHand& Hand)
	{
		if ((BotWait -= Dt) > 0 || bOpen)
		{
			return;
		}
		BotWait = 0.12;
		for (int C = 0; C < Cells; ++C)
		{
			if (Good[C] >= 0 && Opens(Kind[C], Turn[C]) != Opens(Kind[C], Good[C]))
			{
				Hand.X = CellX(C);
				Hand.Y = CellY(C);
				Hand.bLeft = !bLeft;
				return;
			}
		}
		Hand.X = ValveX;
		Hand.Y = 0;
		Hand.bLeft = !bLeft;
	}

	// ------------------------------------------------------------------------------------------------------ 8, oxygen

	const double FLeak::Pipe[NumPoints][2] = {
		{ -26, 10 }, { -20, 11 }, { -14, 10 }, { -8, 7 }, { -3, 3 }, { 2, 6 }, { 7, 10 }, { 13, 11 }, { 19, 10 }, { 24, 7 }, { 25, 2 }, { 21, -2 },
		{ 15, -3 }, { 9, -2 }, { 4, -5 }, { -1, -9 }, { -7, -10 }, { -12, -7 }, { -15, -3 }, { -20, -2 }, { -25, -5 }, { -24, -10 }, { -18, -13 }, { -10, -13.5 } };

	void FLeak::FoamAt(int I, double& X, double& Y)
	{
		const int A = I / 2, B = A + 1 < NumPoints ? A + 1 : A;
		X = I % 2 ? (Pipe[A][0] + Pipe[B][0]) / 2 : Pipe[A][0];
		Y = I % 2 ? (Pipe[A][1] + Pipe[B][1]) / 2 : Pipe[A][1];
	}

	void FLeak::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			const int P = Rng.Int(2 + I * 12, 9 + I * 12); // one on each half of the pipe
			LeakX[I] = Pipe[P][0];
			LeakY[I] = Pipe[P][1];
		}
		for (bool& F : Foam)
		{
			F = false;
		}
	}

	void FLeak::Button(bool bRightOne, bool bOn)
	{
		if (!bRightOne)
		{
			return;
		}
		At = -1;
		if (!bOn || Miss > 0)
		{
			return;
		}
		for (int I = 0; I < Num; ++I)
		{
			if (Done[I] < 1 && Done[I] >= Found && Far(HX - LeakX[I], HY - LeakY[I]) < Near)
			{
				At = I;
				SideOf = HY > LeakY[I] ? 1 : -1;
				Knock(KnClick, LeakX[I], LeakY[I]);
				return;
			}
		}
		Miss = 0.8;
		Slip(0, HX, HY); // tape where nothing leaks
	}

	void FLeak::Work()
	{
		Miss = std::fmax(0, Miss - Dt);
		if (bRight && At >= 0)
		{
			// round and round: up past the pipe and down again
			if (std::fabs(HX - LeakX[At]) > 7 || std::fabs(HY - LeakY[At]) > 9)
			{
				At = -1;
				return;
			}
			const double Off = HY - LeakY[At];
			if (Off * SideOf < 0 && std::fabs(Off) > 1.6)
			{
				SideOf = -SideOf;
				Done[At] = std::fmin(1, Done[At] + (1 - Found) / Laps);
				Knock(KnSqueak, LeakX[At], LeakY[At]);
				if (Done[At] > 0.99)
				{
					Piece(At);
					At = -1;
				}
			}
			return;
		}
		if (!bLeft || bRight)
		{
			return;
		}
		for (int I = 0; I < NumPoints * 2; ++I)
		{
			double X, Y;
			FoamAt(I, X, Y);
			if (!Foam[I] && Far(HX - X, HY - Y) < Wipes)
			{
				Foam[I] = true;
				Knock(KnWet, X, Y);
			}
		}
		for (int I = 0; I < Num; ++I)
		{
			if (Done[I] < Found && Far(HX - LeakX[I], HY - LeakY[I]) < Wipes)
			{
				Done[I] = std::fmin(Found, Done[I] + Dt * 0.6);
				if (Done[I] >= Found)
				{
					Knock(KnPop, LeakX[I], LeakY[I]); // there it blows
				}
			}
		}
	}

	void FLeak::BotHand(FBotHand& Hand)
	{
		for (int I = 0; I < Num; ++I)
		{
			if (Done[I] >= Found && Done[I] < 1)
			{
				if (At != I)
				{
					Hand.X = LeakX[I];
					Hand.Y = LeakY[I] + 1;
					Hand.bRight = !bRight && Far(HX - Hand.X, HY - Hand.Y) < 1;
					return;
				}
				Hand.bRight = true;
				Hand.Y += SideOf > 0 ? -0.7 : 0.7;
				return;
			}
		}
		const double DX = Pipe[BotAt][0] - Hand.X, DY = Pipe[BotAt][1] - Hand.Y, D = Far(DX, DY);
		Hand.bLeft = true;
		if (D < 0.5)
		{
			BotAt = (BotAt + 1) % NumPoints;
			return;
		}
		Hand.X += DX / D * std::fmin(D, 0.4);
		Hand.Y += DY / D * std::fmin(D, 0.4);
	}

	// ------------------------------------------------------------------------------------------------------ 9, tanks

	void FRoll::Lay()
	{
		const double S = Rng.Unit() < 0.5 ? -1 : 1;
		Goal = 9 * S;
		X = Done[0] >= 1 ? Goal : 26 * S;
		Closes = Done[1] >= 1 ? 1 : 0;
		HoseX = Done[2] >= 1 ? PlugX() : RestX();
		HoseY = Done[2] >= 1 ? PlugY : RestY;
	}

	void FRoll::Button(bool bRightOne, bool bOn)
	{
		if (!bOn || Done[0] < 1)
		{
			return;
		}
		if (Done[1] < 1)
		{
			if (Closes <= 0)
			{
				Closes = Dt;
				Knock(KnRatchet, Goal, Axis);
			}
		}
		else if (!bRightOne && Far(HX - HoseX, HY - HoseY) < 7)
		{
			bHose = true;
			Knock(KnClick, HoseX, HoseY);
		}
	}

	void FRoll::Work()
	{
		if (Done[0] >= 1 && Done[1] < 1)
		{
			if (Closes > 0 && (Closes += Dt / Snaps) >= 1)
			{
				Closes = 1;
				bLeft = false; // the hose wants a press of its own
				Knock(KnHammer, Goal, Axis + Radius);
				Piece(1);
			}
			return;
		}
		if (Done[0] >= 1)
		{
			bHose = bHose && bLeft;
			const double Way = std::fmin(1, Dt * (bHose ? 11 : 5));
			HoseX += ((bHose ? HX : RestX()) - HoseX) * Way;
			HoseY += ((bHose ? HY : RestY) - HoseY) * Way;
			if (bHose && Far(HoseX - PlugX(), HoseY - PlugY) < Plugs)
			{
				HoseX = PlugX();
				HoseY = PlugY;
				bHose = false;
				Knock(KnPop, HoseX, HoseY);
				Knock(KnHiss, HoseX, HoseY);
				Piece(2);
			}
			return;
		}
		const double Slope = 0.768 * std::sin(2 * Pi * (X + 27) / 18);
		double A = -90 * Slope / (1 + Slope * Slope) - 0.35 * VX;
		bPushes = bLeft && std::fabs(HX - X) < Reach;
		if (bPushes)
		{
			A += Clamp((HX - X) * 9, -42, 42);
		}
		VX += A * Dt;
		X += VX * Dt;
		if (std::fabs(X) > End)
		{
			if (std::fabs(VX) > 12)
			{
				Knock(KnThud, X, Height(X));
			}
			X = Sign(X) * End;
			VX *= -0.3;
		}
		Rests = std::fabs(X - Goal) <= Fit && std::fabs(VX) <= Slow ? Rests + Dt : 0;
		if (Rests > 0.15)
		{
			X = Goal;
			VX = 0;
			bLeft = bPushes = false;
			Knock(KnThud, X, Height(X));
			Piece(0);
		}
	}

	void FRoll::BotHand(FBotHand& Hand)
	{
		if (Done[0] >= 1 && Done[1] < 1)
		{
			Hand.bLeft = !bLeft;
			return;
		}
		if (Done[0] >= 1)
		{
			const double DX = (bHose ? PlugX() : HoseX) - Hand.X, DY = (bHose ? PlugY : HoseY) - Hand.Y, D = Far(DX, DY);
			if (D > 0.05)
			{
				Hand.X += DX / D * std::fmin(D, 0.6);
				Hand.Y += DY / D * std::fmin(D, 0.6);
			}
			Hand.bLeft = bHose || (!bLeft && D < 1);
			return;
		}
		Hand.bLeft = true;
		Hand.Y = -2;
		if (std::fabs(X - Goal) < 7)
		{
			Hand.X = X + Clamp(-VX * 0.5, -8, 8); // in the right hollow: he brakes it
			return;
		}
		// he pushes the way it goes, and at rest toward the goal
		const double Way = std::fabs(VX) < 1.5 ? Sign(Goal - X) : Sign(VX);
		Hand.X = X + Way * 8;
	}

	// ------------------------------------------------------------------------------------------------------ 10, engine

	void FJacks::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		Held = -1;
		if (!bOn)
		{
			return;
		}
		const int I = HX < -8.5 ? 0 : HX > 8.5 ? 2 : 1;
		if (Done[I] < 1 && std::fabs(HY - CrankY) < 12)
		{
			Held = I;
			Last = std::atan2(HY - CrankY, HX - JackX(I));
			Knock(KnClick, JackX(I), CrankY);
		}
	}

	void FJacks::Work()
	{
		Lean = std::fmax(std::fabs(Raised(0) - Raised(1)), std::fabs(Raised(1) - Raised(2)));
		Creak = std::fmax(0, Creak - Dt);
		if (Held >= 0)
		{
			const int I = Held;
			const double Now = std::atan2(HY - CrankY, HX - JackX(I));
			const double By = Clamp(-Wrap(Now - Last), -0.35, 0.35); // clockwise lifts
			Last = Now;
			Angle[I] += By;
			// the one that is ahead carries the weight
			double Low = Rise;
			for (int K = 0; K < 3; ++K)
			{
				Low = std::fmin(Low, Raised(K));
			}
			const double Heavy = By > 0 ? 1 / (1 + 0.35 * std::fmax(0, Raised(I) - Low)) : 1;
			Done[I] = Clamp(Done[I] + By / (2 * Pi) * PerTurn / Rise * Heavy, 0, 1);
			if ((Clicks += std::fabs(By)) > Pi / 4)
			{
				Clicks = 0;
				Knock(KnRatchet, JackX(I), CrankY);
			}
			if (Done[I] >= 1)
			{
				Piece(I);
				Held = -1;
			}
		}
		if (Lean > Creaks && Creak <= 0)
		{
			Creak = 0.7;
			Knock(KnSqueak, 0, 0);
		}
		if (Lean > Slides)
		{
			for (int I = 0; I < 3; ++I)
			{
				Done[I] = std::fmax(0, Done[I] - 0.35);
			}
			Done[0] = Done[2] = Done[1] = std::fmin(Done[0], std::fmin(Done[1], Done[2]));
			Held = -1;
			Slip(0, 0, 0);
		}
	}

	void FJacks::BotHand(FBotHand& Hand)
	{
		int Low = 0;
		for (int I = 1; I < 3; ++I)
		{
			Low = Done[I] < Done[Low] - 0.001 ? I : Low;
		}
		if (Held < 0 || Raised(Held) > Raised(Low) + 1.4)
		{
			Hand.X = JackX(Low) + 5;
			Hand.Y = CrankY;
			Hand.bLeft = Held < 0 && !bLeft && std::fabs(HX - Hand.X) < 0.5;
			return;
		}
		Hand.bLeft = true;
		Hand.X = JackX(Held) + 5 * std::cos(Last - 0.13);
		Hand.Y = CrankY + 5 * std::sin(Last - 0.13);
	}

	// ------------------------------------------------------------------------------------------------------ 11, helm

	void FTune::Lay()
	{
		// how far beside his hand the chip sits in the tweezers: it never starts over its socket
		OffX = Rng.Range(9, 15) * (Rng.Unit() < 0.5 ? -1 : 1);
		OffY = Rng.Range(-9, 5);
		ChipX = Done[0] >= 1 ? 0 : OffX;
		ChipY = Done[0] >= 1 ? SocketY : OffY;
		for (int K = 0; K < 3; ++K)
		{
			Knob[K] = K == 2 ? 0.5 : Rng.Range(0.05, 0.25);
			do
			{
				Goal[K] = Rng.Range(0.08, 0.92);
			}
			while (std::fabs(Goal[K] - Knob[K]) < 0.28);
			Knob[K] = IsDone() ? Goal[K] : Knob[K];
		}
		On = IsDone() ? 1 : 0;
	}

	bool FTune::Matches(double Ease) const
	{
		bool bAll = On >= 1;
		for (int K = 0; bAll && K < 3; ++K)
		{
			bAll = std::fabs(Knob[K] - Goal[K]) <= Fit * Ease;
		}
		return bAll;
	}

	int FTune::PadAt() const
	{
		for (int I = 0; I < Pads; ++I)
		{
			if (Done[1 + I] < 1 && Far(HX - PadX(I), HY - PadY(I)) < PadFit)
			{
				return I;
			}
		}
		return -1;
	}

	void FTune::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		Held = -1;
		if (!bOn)
		{
			return;
		}
		if (Done[0] < 1)
		{
			const double D = Far(ChipX, ChipY - SocketY);
			if (D <= ChipFit)
			{
				ChipX = 0;
				ChipY = SocketY;
				bLeft = false; // now the soldering iron
				Knock(KnPop, 0, SocketY);
				Piece(0);
			}
			else if (D < 9 && Lifts <= 0)
			{
				Lifts = 0.5;
				Slip(0, ChipX, ChipY); // a leg stands beside its hole
			}
			return;
		}
		for (int K = 0; On >= 1 && K < 3; ++K)
		{
			if (Far(HX - KnobX(K), HY - KnobY) < 8)
			{
				Held = K;
				Last = std::atan2(HY - KnobY, HX - KnobX(K));
				Knock(KnClick, KnobX(K), KnobY);
			}
		}
	}

	void FTune::Work()
	{
		if (Done[0] < 1)
		{
			Lifts = std::fmax(0, Lifts - Dt);
			const double Way = std::fmin(1, Dt * 9);
			ChipX += (HX + OffX + 0.5 * std::sin(Time() * 1.9) - ChipX) * Way;
			ChipY += (HY + OffY + 0.4 * std::sin(Time() * 2.6 + 1) - ChipY) * Way;
			return;
		}
		if (!IsSoldered())
		{
			const int I = bLeft ? PadAt() : -1;
			if (I < 0)
			{
				Ticks = 0;
				return;
			}
			if ((Ticks -= Dt) <= 0)
			{
				Ticks = 0.14;
				Knock(KnSolder, PadX(I), PadY(I));
			}
			if ((Done[1 + I] += Dt / Solders) >= 1)
			{
				Piece(1 + I);
				Ticks = 0;
			}
			return;
		}
		if (On < 1)
		{
			if ((On += Dt / 0.7) >= 1)
			{
				On = 1;
				Knock(KnPop, 0, 5);
			}
			return;
		}
		if (Held >= 0)
		{
			const double Now = std::atan2(HY - KnobY, HX - KnobX(Held));
			const double By = -Wrap(Now - Last);
			Last = Now;
			Knob[Held] = Clamp(Knob[Held] + By / (2 * Pi) * 0.75, 0, 1);
			if ((Ticks += std::fabs(By)) > 0.6)
			{
				Ticks = 0;
				Knock(KnClick, KnobX(Held), KnobY);
			}
		}
		Holds = Matches(Holds > 0 ? 1.3 : 1) ? Holds + Dt : 0;
		if (Holds > HoldFor)
		{
			Knock(KnPop, 0, 5);
			Piece(Tuned);
		}
	}

	void FTune::BotHand(FBotHand& Hand)
	{
		if (Done[0] < 1)
		{
			const double DX = -ChipX, DY = SocketY - ChipY, D = Far(DX, DY);
			Hand.X += Clamp(DX * 0.1, -0.5, 0.5);
			Hand.Y += Clamp(DY * 0.1, -0.5, 0.5);
			Hand.bLeft = !bLeft && D < ChipFit * 0.6;
			return;
		}
		if (!IsSoldered())
		{
			const int I = First() - 1;
			const double DX = PadX(I) - Hand.X, DY = PadY(I) - Hand.Y, D = Far(DX, DY);
			if (D > 0.05)
			{
				Hand.X += DX / D * std::fmin(D, 0.6);
				Hand.Y += DY / D * std::fmin(D, 0.6);
			}
			Hand.bLeft = D < 1;
			return;
		}
		if (On < 1)
		{
			Hand.bLeft = false;
			return;
		}
		if (Held >= 0 && std::fabs(Knob[Held] - Goal[Held]) > Fit * 0.4)
		{
			const double By = Clamp((Goal[Held] - Knob[Held]) * 2, -0.12, 0.12);
			Hand.bLeft = true;
			Hand.X = KnobX(Held) + 5 * std::cos(Last - By);
			Hand.Y = KnobY + 5 * std::sin(Last - By);
			return;
		}
		for (int K = 0; Held < 0 && K < 3; ++K)
		{
			if (std::fabs(Knob[K] - Goal[K]) > Fit * 0.5)
			{
				Hand.X = KnobX(K) + 5;
				Hand.Y = KnobY;
				Hand.bLeft = !bLeft && std::fabs(HX - Hand.X) < 0.5;
				return;
			}
		}
	}

	// ------------------------------------------------------------------------------------------------------ 12, thrusters

	void FIgnite::Lay()
	{
		const int By = Rng.Int(1, 2); // no lead goes straight across
		for (int I = 0; I < Leads; ++I)
		{
			Pole[I] = (I + By) % Leads;
			PlugX[I] = Done[I] >= 1 ? PoleX : RestX;
			PlugY[I] = RowY(Done[I] >= 1 ? Pole[I] : I);
		}
		// what is kept of the test is only how it looks to the others; it is begun anew
		bOn = Done[Leads] > 0;
		Gauge = bOn ? 0.6 : 0;
		Holds = 0;
	}

	void FIgnite::PlugIn(int I)
	{
		PlugX[I] = PoleX;
		PlugY[I] = RowY(Pole[I]);
		Held = -1;
		Knock(KnPop, PlugX[I], PlugY[I]);
		Piece(I);
	}

	void FIgnite::Button(bool bRightOne, bool bPress)
	{
		if (bRightOne)
		{
			return;
		}
		if (IsPlugged())
		{
			if (bPress && !bOn && Far(HX - LeverX, HY - LeverY) < 8)
			{
				bOn = true;
				bLeft = false; // the test wants a press of its own
				Knock(KnClick, LeverX, LeverY);
			}
			return;
		}
		if (bPress)
		{
			double Best = 6.5;
			for (int I = 0; I < Leads; ++I)
			{
				const double D = Far(HX - PlugX[I] + 2, HY - PlugY[I] + 2); // by its body, it hangs down to the left
				if (Done[I] < 1 && D < Best)
				{
					Best = D;
					Held = I;
				}
			}
			if (Held >= 0)
			{
				Knock(KnClick, PlugX[Held], PlugY[Held]);
			}
			return;
		}
		const int I = Held;
		Held = -1;
		for (int P = 0; I >= 0 && P < Leads; ++P)
		{
			if (Far(PlugX[I] - PoleX, PlugY[I] - RowY(P)) < Near)
			{
				if (Pole[I] == P)
				{
					PlugIn(I);
				}
				else
				{
					Slip(0, PoleX, RowY(P)); // the wrong colour: a spark
				}
				return;
			}
		}
	}

	void FIgnite::Work()
	{
		for (int I = 0; I < Leads; ++I)
		{
			if (Done[I] >= 1)
			{
				continue;
			}
			const double Way = std::fmin(1, Dt * (I == Held ? 14 : 6));
			PlugX[I] += ((I == Held ? HX : RestX) - PlugX[I]) * Way;
			PlugY[I] += ((I == Held ? HY : RowY(I)) - PlugY[I]) * Way;
			if (I == Held && Far(PlugX[I] - PoleX, PlugY[I] - RowY(Pole[I])) < Snaps)
			{
				PlugIn(I);
				bLeft = false;
			}
		}
		if (!IsPlugged())
		{
			return;
		}
		const bool bFeeds = bOn && bLeft;
		Rate += ((bFeeds ? 0.6 : -0.5) - Rate) * std::fmin(1, Dt * 6);
		Gauge = Clamp(Gauge + Rate * Dt, 0, 1);
		if (bOn && Gauge > 0.08 && (Roars -= Dt) <= 0)
		{
			Roars = 0.22;
			Knock(KnFlame, -9, -13);
		}
		if (Gauge >= RedFrom)
		{
			Gauge = 0.2;
			Rate = Holds = 0;
			bLeft = false;
			Slip(1, -9, -13); // it blows off
		}
		Holds = Gauge >= GreenFrom && Gauge <= GreenTo ? Holds + Dt : std::fmax(0, Holds - Dt * 0.4);
		Done[Leads] = std::fmin(0.95, Holds / HoldFor);
		if (Holds >= HoldFor)
		{
			Knock(KnThud, -9, -13);
			Piece(Leads);
		}
	}

	void FIgnite::BotHand(FBotHand& Hand)
	{
		auto Go = [&Hand](double X, double Y)
		{
			const double DX = X - Hand.X, DY = Y - Hand.Y, D = Far(DX, DY);
			if (D > 0.05)
			{
				Hand.X += DX / D * std::fmin(D, 0.6);
				Hand.Y += DY / D * std::fmin(D, 0.6);
			}
			return D;
		};
		if (!IsPlugged())
		{
			if (Held >= 0)
			{
				Hand.bLeft = true;
				Go(PoleX, RowY(Pole[Held]));
				return;
			}
			const int I = First();
			Hand.bLeft = Go(PlugX[I] - 2, PlugY[I] - 2) < 0.5 && !bLeft;
			return;
		}
		if (!bOn)
		{
			Hand.bLeft = Go(LeverX, LeverY) < 1 && !bLeft;
			return;
		}
		Hand.bLeft = Gauge + Rate * 0.12 < (GreenFrom + GreenTo) / 2;
	}

	// ------------------------------------------------------------------------------------------------------

	std::unique_ptr<FGame> MakeGame(int Number)
	{
		switch (Number)
		{
		case 1: return std::make_unique<FSpring>();
		case 2: return std::make_unique<FSeam>();
		case 3: return std::make_unique<FSill>();
		case 4: return std::make_unique<FRivet>();
		case 5: return std::make_unique<FCone>();
		case 6: return std::make_unique<FPorthole>();
		case 7: return std::make_unique<FPipes>();
		case 8: return std::make_unique<FLeak>();
		case 9: return std::make_unique<FRoll>();
		case 10: return std::make_unique<FJacks>();
		case 11: return std::make_unique<FTune>();
		case 12: return std::make_unique<FIgnite>();
		default: return nullptr;
		}
	}
}
