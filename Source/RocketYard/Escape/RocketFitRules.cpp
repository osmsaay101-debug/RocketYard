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
		HX = HY = Speed = DoneT = Noisy = LastX = LastY = 0;
		bLeft = bRight = false;
		for (int I = 0; I < Num; ++I)
		{
			const double Kept = Params.size() >= size_t(PaKept + Num) ? Param(PaKept + I, 0) : 0;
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
		Noisy = std::fmax(0, Noisy - Dt);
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

	void FBlister::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			Gate[I] = I == 0 ? Rng.Int(0, 2) : (Gate[I - 1] + Rng.Int(1, 2)) % 3;
			// on the other side of the sheet than its gap
			StartX[I] = Gate[I] == 0 ? Rng.Range(-18, -6) : Gate[I] == 1 ? Rng.Range(6, 18) : Rng.Range(-16, 16);
			StartY[I] = Gate[I] == 2 ? Rng.Range(-9, -4) : Rng.Range(-8, 8);
		}
		Next();
	}

	void FBlister::Next()
	{
		const int I = First();
		if (I < Num)
		{
			X = StartX[I];
			Y = StartY[I];
		}
		VX = VY = 0;
	}

	void FBlister::Work()
	{
		Popped += Dt;
		const int I = First();
		const double DX = X - HX, DY = Y - HY, D = Far(DX, DY);
		if (bLeft && D < Palm)
		{
			if (D < 1.6 && Speed < 40)
			{
				// pressed right on its middle: it shoots off to any side
				const double A = Rng.Range(0, 2 * Pi);
				VX = 75 * std::cos(A);
				VY = 75 * std::sin(A);
				Slip(0, X, Y);
			}
			else
			{
				const double Push = (Palm - D) * 55;
				VX += DX / std::fmax(D, 0.5) * Push * Dt * 10;
				VY += DY / std::fmax(D, 0.5) * Push * Dt * 10;
			}
		}
		VX -= VX * 7 * Dt;
		VY -= VY * 7 * Dt;
		const double V = Far(VX, VY);
		if (V > 90)
		{
			VX *= 90 / V;
			VY *= 90 / V;
		}
		X += VX * Dt;
		Y += VY * Dt;
		if ((Side += V * Dt) > 9)
		{
			Side = 0;
			Knock(KnTin, X, Y); // the sheet crackles
		}
		const int G = Gate[I];
		const bool bOut = (G == 0 && X > SideX && std::fabs(Y) < GateHalf) || (G == 1 && X < -SideX && std::fabs(Y) < GateHalf) || (G == 2 && Y > SideY && std::fabs(X) < GateHalf);
		if (bOut)
		{
			Popped = 0;
			Knock(KnHiss, X, Y);
			Piece(I);
			Next();
			return;
		}
		if (std::fabs(X) > SideX) { X = Sign(X) * SideX; VX *= -0.4; }
		if (std::fabs(Y) > SideY) { Y = Sign(Y) * SideY; VY *= -0.4; }
	}

	void FBlister::BotHand(FBotHand& Hand)
	{
		double GX, GY;
		GateAt(Gate[First()], GX, GY);
		const double D = std::fmax(0.5, Far(GX - X, GY - Y)), UX = (GX - X) / D, UY = (GY - Y) / D;
		const double BX = X - UX * 6.2, BY = Y - UY * 6.2; // behind it
		const double TX = BX - Hand.X, TY = BY - Hand.Y, T = Far(TX, TY);
		// is the hand on the far side already?
		const bool bBehind = (X - Hand.X) * UX + (Y - Hand.Y) * UY > 3.5 && std::fabs((X - Hand.X) * UY - (Y - Hand.Y) * UX) < 2.5;
		Hand.bLeft = bBehind;
		const double S = std::fmin(T, bBehind ? 0.45 : 1.2);
		if (T > 0.01)
		{
			Hand.X += TX / T * S;
			Hand.Y += TY / T * S;
		}
	}

	// ------------------------------------------------------------------------------------------------------ 3, sill

	void FWedge::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			Start[I][0] = -Rng.Range(4.5, 8);
			Start[I][1] = -Rng.Range(4.5, 8);
		}
		const int I = First();
		for (int S = 0; S < 2; ++S)
		{
			End[S] = I < Num ? Start[I][S] : 0;
		}
	}

	void FWedge::Button(bool bRightOne, bool bOn)
	{
		Side = HX < 0 ? 0 : 1;
		const double At = Side == 0 ? -WedgeX : WedgeX;
		if (bRightOne)
		{
			if (bOn)
			{
				End[Side] = std::fmax(-9, End[Side] - 1.1);
				Knock(KnSqueak, At, -14);
			}
			return;
		}
		if (bOn)
		{
			Drawn = 0;
			return;
		}
		if (Swing > 0.2)
		{
			End[Side] = std::fmin(4, End[Side] + Lift(Drawn));
			End[1 - Side] = std::fmax(-9, End[1 - Side] - Lift(Drawn) * 0.15); // the beam tips on the other wedge
			Swing = 0;
			Knock(KnWood, At, -14);
			if (End[Side] > 2.5)
			{
				Slip(0, At, 4); // far too high: the wedge jumps out
				End[Side] = -4;
			}
		}
		Drawn = 0;
	}

	void FWedge::Work()
	{
		Swing += Dt;
		if (bLeft)
		{
			Drawn = std::fmin(1, Drawn + Dt / DrawTime);
		}
		else
		{
			Side = HX < 0 ? 0 : 1;
		}
		Rests = std::fabs(End[0]) <= Fit && std::fabs(End[1]) <= Fit && !bLeft ? Rests + Dt : 0;
		if (Rests > 0.6)
		{
			const int I = First();
			Rests = 0;
			Piece(I);
			Knock(KnThud, 0, 4);
			if (I + 1 < Num)
			{
				End[0] = Start[I + 1][0];
				End[1] = Start[I + 1][1];
			}
		}
	}

	void FWedge::BotHand(FBotHand& Hand)
	{
		if (bLeft)
		{
			const double Want = Clamp((-End[Side] - 0.5) / 3.0, 0, 1);
			Hand.bLeft = Drawn < Want;
			return;
		}
		if (Swing < 0.3 || bRight)
		{
			return;
		}
		const int S = std::fabs(End[0]) > std::fabs(End[1]) ? 0 : 1;
		if (std::fabs(End[S]) <= Fit * 0.9)
		{
			return;
		}
		Hand.X = S == 0 ? -WedgeX : WedgeX;
		Hand.Y = -10;
		if (Side == S)
		{
			(End[S] < 0 ? Hand.bLeft : Hand.bRight) = true;
		}
	}

	// ------------------------------------------------------------------------------------------------------ 4, hull sheets

	void FStretch::Button(bool bRightOne, bool bOn)
	{
		if (!bOn)
		{
			return;
		}
		if (!bRightOne)
		{
			Off = Edge - HX;
			Knock(KnClick, Edge, HY);
			return;
		}
		const int I = First();
		const double Over = Edge - RibAt(I);
		if (bLeft && Over >= 0 && Over <= Window && std::fabs(Sheet) <= Level)
		{
			Knock(KnHammer, RibAt(I), 0);
			Piece(I);
		}
		else
		{
			Slip(!bLeft ? 0 : Over < 0 ? 1 : 2, RibAt(I), 0); // the hook finds no edge
		}
	}

	void FStretch::Work()
	{
		Phase += Dt;
		const int I = First();
		if (!bLeft)
		{
			Edge += (Held() - Edge) * std::fmin(1, Dt * 9); // it springs back
			Sheet *= 1 - 6 * Dt;
			return;
		}
		// the farther from the last hook the harder it pulls back, and it trembles
		const double Out = std::fmax(0, Edge - Held());
		const double Goal = std::fmax(Held(), HX + Off - Out * 0.12) + 0.05 * Out * std::sin(Phase * 7);
		Edge += (Goal - Edge) * std::fmin(1, Dt * 8);
		Sheet += (HY - Sheet) * std::fmin(1, Dt * 8);
		if (Edge > RibAt(I) + Tears)
		{
			Slip(3, Edge, 0); // torn out of his glove
			bLeft = false;
			Edge -= 4;
		}
	}

	void FStretch::BotHand(FBotHand& Hand)
	{
		const int I = First();
		Hand.bLeft = true;
		if (!bLeft)
		{
			Hand.X = Edge;
			Hand.Y = 0;
			return;
		}
		const double Want = RibAt(I) + 1.2;
		Hand.X += Clamp((Want - Edge) * 0.2, -0.4, 0.4);
		Hand.Y = 0;
		Hand.bRight = !bRight && std::fabs(Edge - Want) < 0.7;
	}

	// ------------------------------------------------------------------------------------------------------ 5, nose

	void FLower::Lay()
	{
		X = Rng.Range(5, 9) * (Rng.Unit() < 0.5 ? -1 : 1);
		Hook = 0;
		Y = Top;
	}

	void FLower::Work()
	{
		const double Want = Clamp(HX, -20, 20) - Hook;
		Hook += Clamp(Want, -45 * Dt, 45 * Dt);
		if ((Gust -= Dt) < 0)
		{
			Gust = Rng.Range(1.6, 3.2);
			VX += Rng.Range(-9, 9); // a draught in the shaft
		}
		VX += (-Pull * Pull * (X - Hook) - 0.25 * VX) * Dt;
		X += VX * Dt;
		bGoesDown = bLeft;
		if (bLeft)
		{
			Y -= 6 * Dt;
		}
		else if (bRight)
		{
			Y = std::fmin(Top, Y + 9 * Dt);
		}
		if (Y > Ground())
		{
			return;
		}
		const int I = First();
		if (std::fabs(X) <= Fit && std::fabs(VX) < 14)
		{
			Knock(KnThud, 0, Ground());
			Piece(I);
			Y = Top;
			X = Hook + Rng.Range(4, 7) * (Rng.Unit() < 0.5 ? -1 : 1);
			VX = 0;
		}
		else
		{
			Slip(std::fabs(X) > Fit ? 0 : 1, X, Ground());
			Y = Ground() + 3.5;
			VX += Sign(X) * 14;
		}
	}

	void FLower::BotHand(FBotHand& Hand)
	{
		Hand.X = Clamp(-3.0 * VX / (Pull * Pull), -9, 9);
		Hand.Y = 0;
		Hand.bLeft = std::fabs(X) < 1.2 && std::fabs(VX) < 6 && (Y > Ground() + 1 || std::fabs(X) < 1);
		Hand.bRight = !Hand.bLeft && Y < Ground() + 1.5;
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
			const int P = Rng.Int(1 + I * 8, 5 + I * 8); // one on each third of the pipe
			LeakX[I] = Pipe[P][0];
			LeakY[I] = Pipe[P][1];
		}
		for (bool& F : Foam)
		{
			F = false;
		}
	}

	void FLeak::Tally(int& Of, int& Is) const
	{
		Of = Num;
		Is = 0;
		for (int I = 0; I < Num; ++I)
		{
			Is += Done[I] >= 1 ? 1 : 0;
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
		Hand.X += DX / D * std::fmin(D, 0.22);
		Hand.Y += DY / D * std::fmin(D, 0.22);
	}

	// ------------------------------------------------------------------------------------------------------ 9, tanks

	void FRoll::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			const double S = Rng.Unit() < 0.5 ? -1 : 1;
			From[I] = 26 * S;
			Goal[I] = (I == 0 ? 9 : -9) * S; // the first over one hump, the others over two
		}
		Next();
	}

	void FRoll::Next()
	{
		const int I = First();
		X = I < Num ? From[I] : 9;
		VX = 0;
	}

	void FRoll::Button(bool bRightOne, bool bOn)
	{
		if (!bRightOne || !bOn)
		{
			return;
		}
		const int I = First();
		if (std::fabs(X - Goal[I]) <= Fit && std::fabs(VX) <= Slow)
		{
			Knock(KnHammer, Goal[I], Height(Goal[I]));
			Piece(I);
			Next();
		}
		else
		{
			Slip(std::fabs(X - Goal[I]) > Fit ? 0 : 1, X, Height(X) + 6);
			VX += Sign(X - Goal[I]) * 6;
		}
	}

	void FRoll::Work()
	{
		const double Slope = 0.768 * std::sin(2 * Pi * (X + 27) / 18);
		double A = -90 * Slope / (1 + Slope * Slope) - 0.35 * VX;
		bPushes = bLeft && std::fabs(HX - X) < Reach;
		if (bPushes)
		{
			A += Clamp((HX - X) * 9, -42, 42);
		}
		VX += A * Dt;
		X += VX * Dt;
		Turned += VX * Dt / 6.5;
		if (std::fabs(X) > End)
		{
			if (std::fabs(VX) > 12)
			{
				Knock(KnThud, X, Height(X));
			}
			X = Sign(X) * End;
			VX *= -0.3;
		}
	}

	void FRoll::BotHand(FBotHand& Hand)
	{
		const int I = First();
		const double G = Goal[I];
		Hand.bLeft = true;
		Hand.Y = -2;
		if (std::fabs(X - G) < 7)
		{
			// in the right hollow: he brakes it
			Hand.X = X + Clamp(-VX * 0.5, -8, 8);
			Hand.bRight = !bRight && std::fabs(X - G) < Fit * 0.8 && std::fabs(VX) < Slow * 0.7;
			return;
		}
		// he pushes the way it goes, and at rest toward the goal
		const double Way = std::fabs(VX) < 1.5 ? Sign(G - X) : Sign(VX);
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
		if (Done[I] < 1 && std::fabs(HY - CrankY) < 9)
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
		for (int K = 0; K < 3; ++K)
		{
			Start[K] = K == 2 ? 0.5 : Rng.Range(0.05, 0.25);
		}
		for (int R = 0; R < Num; ++R)
		{
			for (int K = 0; K < 3; ++K)
			{
				const double Before = R == 0 ? Start[K] : Goal[R - 1][K];
				double New = Before;
				while (K < KnobsOf(R) && std::fabs(New - Before) < 0.28)
				{
					New = Rng.Range(0.08, 0.92);
				}
				Goal[R][K] = New;
			}
		}
		const int R = First();
		for (int K = 0; K < 3; ++K)
		{
			Knob[K] = R == 0 || R >= Num ? (R == 0 ? Start[K] : Goal[Num - 1][K]) : Goal[R - 1][K];
		}
	}

	bool FTune::Matches(double Ease) const
	{
		const int R = First();
		bool bAll = R < Num;
		for (int K = 0; bAll && K < 3; ++K)
		{
			bAll = std::fabs(Knob[K] - Goal[R][K]) <= Fit * Ease;
		}
		return bAll;
	}

	void FTune::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		Held = -1;
		if (!bOn || First() >= Num)
		{
			return;
		}
		for (int K = 0; K < KnobsOf(First()); ++K)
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
			Holds = 0;
			Knock(KnPop, 0, 5);
			Piece(First());
		}
	}

	void FTune::BotHand(FBotHand& Hand)
	{
		const int R = First();
		if (Held >= 0 && std::fabs(Knob[Held] - Goal[R][Held]) > Fit * 0.4)
		{
			const double By = Clamp((Goal[R][Held] - Knob[Held]) * 2, -0.12, 0.12);
			Hand.bLeft = true;
			Hand.X = KnobX(Held) + 5 * std::cos(Last - By);
			Hand.Y = KnobY + 5 * std::sin(Last - By);
			return;
		}
		for (int K = 0; Held < 0 && K < KnobsOf(R); ++K)
		{
			if (std::fabs(Knob[K] - Goal[R][K]) > Fit * 0.5)
			{
				Hand.X = KnobX(K) + 5;
				Hand.Y = KnobY;
				Hand.bLeft = !bLeft && std::fabs(HX - Hand.X) < 0.5;
				return;
			}
		}
	}

	// ------------------------------------------------------------------------------------------------------ 12, thrusters

	void FPuff::Lay()
	{
		for (int I = 0; I < Num; ++I)
		{
			Speeds[I] = Rng.Range(1.3, 2.3);
			Amp[I] = Rng.Range(0.12, 0.34);
			Shift[I] = Rng.Range(0, 2 * Pi);
		}
	}

	void FPuff::Tally(int& Of, int& Is) const
	{
		Of = Num;
		Is = 0;
		for (int I = 0; I < Num; ++I)
		{
			Is += Done[I] >= 1 ? 1 : 0;
		}
	}

	void FPuff::Button(bool bRightOne, bool bOn)
	{
		if (bRightOne)
		{
			return;
		}
		if (bOn)
		{
			Steam = Dt;
			return;
		}
		if (Steam <= 0)
		{
			return;
		}
		const double F = Force(Steam);
		Steam = 0;
		for (FRing& R : Rings)
		{
			if (R.Age < 0)
			{
				R.X = FromX + Length * std::cos(Angle);
				R.Y = FromY + Length * std::sin(Angle);
				R.VX = F * std::cos(Angle);
				R.VY = F * std::sin(Angle);
				R.Age = 0;
				Knock(KnHiss, R.X, R.Y);
				return;
			}
		}
	}

	void FPuff::Work()
	{
		const double Want = Clamp(std::atan2(HY - FromY, std::fmax(1, HX - FromX)), -0.3, 1.2);
		Angle += (Want - Angle) * std::fmin(1, Dt * 9); // it is heavy
		for (int I = 0; I < Num; ++I)
		{
			Sway[I] = Amp[I] * std::sin(Time() * Speeds[I] + Shift[I]);
		}
		if (Steam > 0 && (Steam += Dt) > Bursts)
		{
			Steam = 0;
			bLeft = false;
			Slip(0, FromX, FromY); // it blows off
		}
		for (FRing& R : Rings)
		{
			if (R.Age < 0)
			{
				continue;
			}
			R.Age += Dt;
			R.VX -= R.VX * 0.5 * Dt;
			R.VY += (-R.VY * 0.5 - 14) * Dt;
			R.X += R.VX * Dt;
			R.Y += R.VY * Dt;
			for (int I = 0; I < Num; ++I)
			{
				double X, Y;
				CanAt(I, X, Y);
				if (Done[I] < 1 && Far(R.X - X, R.Y - Y) < Hits)
				{
					Knock(KnTin, X, Y);
					Piece(I);
					R.Age = -1;
					break;
				}
			}
			if (R.Age > 2 || std::fabs(R.X) > 40 || R.Y < -24 || R.Y > 24)
			{
				R.Age = -1;
			}
		}
	}

	void FPuff::BotHand(FBotHand& Hand)
	{
		int I = 0;
		while (I < Num && Done[I] >= 1)
		{
			++I;
		}
		if (I >= Num)
		{
			return;
		}
		// tries angles on paper: where is the tin when the ring gets there
		const double F = Force(Full);
		double Best = 1e9, Good = Angle;
		for (double A = -0.2; A < 1.15; A += 0.02)
		{
			double X = FromX + Length * std::cos(A), Y = FromY + Length * std::sin(A), VX = F * std::cos(A), VY = F * std::sin(A);
			for (double T = 0; T < 1.2; T += Dt * 2)
			{
				VX -= VX * 0.5 * Dt * 2;
				VY += (-VY * 0.5 - 14) * Dt * 2;
				X += VX * Dt * 2;
				Y += VY * Dt * 2;
				const double S = Amp[I] * std::sin((Time() + T) * Speeds[I] + Shift[I]);
				const double D = Far(X - CanX(I) - String * std::sin(S), Y - Line + String * std::cos(S));
				if (D < Best)
				{
					Best = D;
					Good = A;
				}
			}
		}
		Hand.X = FromX + 30 * std::cos(Good);
		Hand.Y = FromY + 30 * std::sin(Good);
		bool bFlying = false;
		for (const FRing& R : Rings)
		{
			bFlying |= R.Age >= 0;
		}
		Hand.bLeft = !bFlying && !(Steam >= Full && std::fabs(Angle - Good) < 0.02);
	}

	// ------------------------------------------------------------------------------------------------------

	std::unique_ptr<FGame> MakeGame(int Number)
	{
		switch (Number)
		{
		case 1: return std::make_unique<FSpring>();
		case 2: return std::make_unique<FBlister>();
		case 3: return std::make_unique<FWedge>();
		case 4: return std::make_unique<FStretch>();
		case 5: return std::make_unique<FLower>();
		case 6: return std::make_unique<FPorthole>();
		case 7: return std::make_unique<FPipes>();
		case 8: return std::make_unique<FLeak>();
		case 9: return std::make_unique<FRoll>();
		case 10: return std::make_unique<FJacks>();
		case 11: return std::make_unique<FTune>();
		case 12: return std::make_unique<FPuff>();
		default: return nullptr;
		}
	}

	void Setback(int Number, std::vector<uint8_t>& Kept)
	{
		if (Number == 7)
		{
			return;
		}
		if (Number == 10)
		{
			// the engine sinks as a whole, or one side would run ahead
			uint8_t Low = 240;
			for (const uint8_t V : Kept) { Low = V < Low ? V : Low; }
			for (uint8_t& V : Kept) { V = uint8_t(Low / 2); }
			return;
		}
		for (size_t I = Kept.size(); I-- > 0;)
		{
			if (Kept[I] > 0)
			{
				Kept[I] = 0;
				return;
			}
		}
	}
}
