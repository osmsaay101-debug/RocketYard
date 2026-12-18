// Rocket Yard - G-22: the thief mole's 2D task screen. Rules and drawing follow the approved concept MG11_Kostebek.
#include "UI/TaskScreen/RYTaskMole.h"

#include <algorithm>

namespace RYMole
{
	constexpr double Pi = 3.14159265358979;

	static double Clamp(double V, double A, double B) { return V < A ? A : V > B ? B : V; }
	static double Lerp(double A, double B, double T) { return A + (B - A) * T; }
	static double EaseOut(double T) { return 1 - std::pow(1 - T, 3); }
	static double EaseIn(double T) { return T * T * T; }
	static double EaseInOut(double T) { return T < 0.5 ? 4 * T * T * T : 1 - std::pow(-2 * T + 2, 3) / 2; }

	const FHole& Hole(int I)
	{
		static const FHole Holes[NumHoles] = {
			{210, 332, 0.76}, {400, 332, 0.76}, {590, 332, 0.76},
			{118, 452, 1}, {308, 452, 1}, {498, 452, 1}, {688, 452, 1}};
		return Holes[I];
	}

	// ================================================================================================ the rules

	void FLogic::OnStart()
	{
		Count = int(Clamp(Param(PCount, MaxItems), 1, MaxItems) + 0.5);
		Seconds = Left = Clamp(Param(PSeconds, 30), 5, 120);
		for (int I = 0; I < MaxItems; ++I)
		{
			Kinds[I] = SlotKind[I] = Param(size_t(PKind0 + I), I % 2 ? Pouch : Cob) > 0.5 ? Pouch : Cob;
			bWon[I] = false;
		}
		for (FMole& M : Moles) { M = FMole(); }
		Swing = FSwing();
		Items.clear();
		Recovered = Shown = 0;
		Played = 0;
		SpawnT = 0.55;
		LastThief = -1.4;
		LastHole = -1;
	}

	void FLogic::OnInput(const FRYTaskInput& In)
	{
		// one blow at a time: the next may start once the shovel has sprung back
		if (In.Id == InHit && (Swing.St == ESwing::Idle || (Swing.St == ESwing::Recover && Swing.T > 0.08)))
		{
			Swing.St = ESwing::Wind;
			Swing.T = 0;
			Swing.X = Clamp(In.A, 0, 800);
			Swing.Y = Clamp(In.B, 0, 560);
			Event(EvSwing, Swing.X, Swing.Y);
		}
	}

	void FLogic::OnStep()
	{
		Played += Dt;
		StepSwing();
		if (Outcome == 0)
		{
			const double Diff = Clamp(Played / Seconds, 0, 1);
			Left = std::max(0.0, Left - Dt);
			if (Left > 0)
			{
				SpawnT -= Dt;
				int Active = 0;
				for (const FMole& M : Moles) { if (M.St != EMole::Hidden) { ++Active; } }
				if (SpawnT <= 0 && Active < (Diff < 0.35 ? 2 : 3))
				{
					Spawn(Diff);
					SpawnT = Lerp(0.85, 0.4, Diff) * (0.7 + Rng.Unit() * 0.6);
				}
			}
			else if (Swing.St != ESwing::Wind && Swing.St != ESwing::Smack)
			{
				Finish(2, Recovered); // a blow that was on its way still counted
			}
		}
		for (int I = 0; I < NumHoles; ++I) { StepMole(I); }
		StepItems();
	}

	void FLogic::After()
	{
		StepSwing();
		for (int I = 0; I < NumHoles; ++I) { StepMole(I); }
		StepItems();
	}

	void FLogic::StepSwing()
	{
		Swing.T += Dt;
		switch (Swing.St)
		{
		case ESwing::Wind:
			if (Swing.T >= WindSeconds) { Swing.St = ESwing::Smack; Swing.T = 0; }
			break;
		case ESwing::Smack:
			if (Swing.T >= SmackSeconds) { Swing.St = ESwing::Recover; Swing.T = 0; Impact(); }
			break;
		case ESwing::Recover:
			if (Swing.T >= RecoverSeconds) { Swing.St = ESwing::Idle; Swing.T = 0; }
			break;
		default: break;
		}
	}

	void FLogic::Spawn(double Diff)
	{
		int Free[NumHoles];
		int N = 0;
		for (int I = 0; I < NumHoles; ++I)
		{
			if (Moles[I].St == EMole::Hidden && Moles[I].Cool <= 0 && I != LastHole) { Free[N++] = I; }
		}
		if (N == 0) { return; }
		const int H = Free[Rng.Int(0, N - 1)];
		LastHole = H;
		FMole& M = Moles[H];
		M = FMole();
		M.St = EMole::Up;
		M.Tgt = 1;
		M.K = Lerp(330, 560, Diff);
		M.C = Lerp(15, 20, Diff);
		M.Dur = Lerp(1.4, 0.62, Diff) * (0.85 + Rng.Unit() * 0.3) + 0.12;
		if (Recovered + int(Items.size()) < Count || Rng.Unit() < 0.3)
		{
			if (Played - LastThief > 2.1 || Rng.Unit() < 0.34)
			{
				// one of the things still missing that no other mole is showing right now
				int Missing[MaxItems];
				int K = 0;
				for (int J = 0; J < Count; ++J)
				{
					bool bOut = bWon[J];
					for (const FMole& Other : Moles) { bOut = bOut || (Other.St != EMole::Hidden && Other.Item == J); }
					if (!bOut) { Missing[K++] = J; }
				}
				if (K > 0)
				{
					M.Item = Missing[Rng.Int(0, K - 1)];
					LastThief = Played;
					M.Dur *= 0.92;
				}
			}
		}
		M.Look = M.LookTo = (Rng.Unit() * 2 - 1) * 0.6;
		M.LookT = 0.15;
		Event(EvPop, H);
	}

	void FLogic::StepMole(int I)
	{
		FMole& M = Moles[I];
		M.EV += (-M.K * (M.E - M.Tgt) - M.C * M.EV) * Dt;
		M.E += M.EV * Dt;
		if (M.Tgt == 0 && M.E < 0) { M.E = 0; M.EV = 0; }
		M.T += Dt;
		M.Cool -= Dt;
		M.LookT -= Dt;
		if (M.LookT <= 0) { M.LookTo = Rng.Unit() * 2 - 1; M.LookT = 0.22 + Rng.Unit() * 0.4; }
		M.Look += (M.LookTo - M.Look) * std::min(1.0, Dt * 14);
		if (M.St == EMole::Up)
		{
			if (M.T >= M.Dur) { M.St = EMole::Dive; M.T = 0; Event(EvDive, I); }
		}
		else if (M.St == EMole::Dive)
		{
			if (M.T > 0.075 && M.Tgt != 0) { M.Tgt = 0; M.K = 950; M.C = 44; Event(EvDuck, I); }
			if (M.Tgt == 0 && M.E <= 0.02 && M.T > 0.14)
			{
				Event(EvGone, I, M.Item >= 0 && Outcome == 0 ? 1 : 0);
				M.St = EMole::Hidden;
				M.E = M.EV = 0;
				M.Item = -1;
				M.Cool = 0.35;
			}
		}
		else if (M.St == EMole::Hit)
		{
			if (M.T > 0.9 && M.Tgt != 0) { M.Tgt = 0; M.K = 90; M.C = 16; }
			if (M.Tgt == 0 && M.E <= 0.03 && M.T > 1.0) { M.St = EMole::Hidden; M.E = M.EV = 0; M.Cool = 0.4; }
		}
	}

	void FLogic::Impact()
	{
		const double X = Swing.X, Y = Swing.Y;
		int Best = -1;
		double BestD = 1.0e9;
		for (int I = 0; I < NumHoles; ++I)
		{
			const FMole& M = Moles[I];
			if ((M.St != EMole::Up && M.St != EMole::Dive) || M.E < 0.3) { continue; }
			const FHole& H = Hole(I);
			const double Top = H.Y + (34 - M.E * 120) * H.S;
			if (std::fabs(X - H.X) < 46 * H.S && Y > Top && Y < H.Y + 22 * H.S)
			{
				const double D = std::fabs(X - HeadX(I)) + std::fabs(Y - HeadY(I)) * 0.5;
				if (D < BestD) { BestD = D; Best = I; }
			}
		}
		if (Best < 0)
		{
			Freeze(0.035);
			Event(EvMiss, X, std::max(Y, 248.0));
			return;
		}
		FMole& M = Moles[Best];
		const FHole& H = Hole(Best);
		M.St = EMole::Hit;
		M.T = 0;
		M.Tgt = Clamp(M.E, 0.62, 0.9);
		M.K = 260;
		M.C = 20;
		M.EV = 0;
		Freeze(0.085);
		const int Item = Outcome == 0 && M.Item >= 0 && !bWon[M.Item] ? M.Item : -1;
		M.Item = -1;
		Event(EvHit, Best, Item);
		if (Item < 0) { return; }
		FItem It;
		It.Kind = Kinds[Item];
		It.X = HeadX(Best) + 8 * H.S;
		It.Y = HeadY(Best) + 18 * H.S;
		It.VX = (H.X < 400 ? 1 : -1) * (80 + Rng.Unit() * 110);
		It.VY = -520;
		It.VR = (Rng.Unit() - 0.5) * 16;
		It.GY = H.Y + 40 * H.S;
		It.S = H.S;
		It.Slot = Recovered;
		Items.push_back(It);
		SlotKind[Recovered] = It.Kind;
		bWon[Item] = true;
		++Recovered;
		Event(EvWon, Item, Recovered, Count);
		if (Recovered >= Count) { Finish(1, Recovered); }
	}

	void FLogic::StepItems()
	{
		for (size_t J = Items.size(); J-- > 0;)
		{
			FItem& It = Items[J];
			It.T += Dt;
			It.Sq += (1 - It.Sq) * std::min(1.0, Dt * 14);
			if (It.St == EFly::Air)
			{
				It.VY += 1500 * Dt;
				It.X += It.VX * Dt; It.Y += It.VY * Dt; It.Rot += It.VR * Dt;
				if ((It.X < 60 && It.VX < 0) || (It.X > 740 && It.VX > 0)) { It.VX *= -0.6; }
				if (It.Y > It.GY && It.VY > 0)
				{
					It.Y = It.GY;
					++It.Bounces;
					It.Sq = 0.6;
					Event(EvBounce, It.X, It.GY, It.S);
					if (It.Bounces >= 3 || std::fabs(It.VY) < 120) { It.St = EFly::Rest; It.T = 0; It.VY = 0; It.VR = 0; }
					else { It.VY *= -0.45; It.VX *= 0.65; It.VR *= 0.6; }
				}
			}
			else if (It.St == EFly::Rest)
			{
				It.Rot *= 0.85;
				if (It.T > 0.35) { It.St = EFly::Fly; It.T = 0; It.FX = It.X; It.FY = It.Y; }
			}
			else
			{
				const double P = std::min(1.0, It.T / 0.6), Q = EaseInOut(P);
				const double TX = 612 + It.Slot * 50, TY = 46;
				const double CX = (It.FX + TX) / 2, CY = std::min(It.FY, TY) - 120;
				It.X = (1 - Q) * (1 - Q) * It.FX + 2 * (1 - Q) * Q * CX + Q * Q * TX;
				It.Y = (1 - Q) * (1 - Q) * It.FY + 2 * (1 - Q) * Q * CY + Q * Q * TY;
				It.Rot = std::sin(P * Pi) * 0.8;
				if (P >= 1)
				{
					const int Slot = It.Slot;
					Items.erase(Items.begin() + std::ptrdiff_t(J));
					++Shown;
					Event(EvStored, Slot);
				}
			}
		}
	}

	void FLogic::Bot(std::vector<FRYTaskInput>& Out)
	{
		if (Swing.St != ESwing::Idle) { return; }
		// a thief first; a moment to see it, and only one that will still be up when the shovel lands
		int Best = -1;
		for (int I = 0; I < NumHoles; ++I)
		{
			const FMole& M = Moles[I];
			if (M.St != EMole::Up || M.T < 0.22 || M.Dur - M.T < 0.1) { continue; }
			if (Best < 0 || (M.Item >= 0 && Moles[Best].Item < 0)) { Best = I; }
		}
		if (Best >= 0)
		{
			FRYTaskInput In;
			In.Id = InHit;
			In.A = int16_t(HeadX(Best));
			In.B = int16_t(HeadY(Best) - 8);
			Out.push_back(In);
		}
	}

	// ================================================================================================ the picture

	/** Soil, dust, stars... (the concept's own kinds, with their own motion) */
	struct FBit
	{
		enum EKindOf { Dirt, Puff, Star, Flare, Wave };
		EKindOf K = Dirt;
		double X = 0, Y = 0, VX = 0, VY = 0, Floor = 0, Age = 0, Max = 1, Size = 1, Rot = 0, VR = 0;
		FRYCol Col;
	};
	struct FWord { double X = 0, Y = 0, Age = 0, Max = 1, Size = 14; std::wstring S; FRYCol Col; };
	struct FDivot { double X = 0, Y = 0, S = 1, Age = 0; };

	class FView : public FRYTaskView
	{
	public:
		explicit FView(FRYTaskLogic& InLogic) : FRYTaskView(InLogic), L(static_cast<FLogic&>(InLogic)) { Build(); }

	protected:
		virtual void OnBegin() override;
		virtual void OnDown(int Button) override;
		virtual void OnEvent(const FRYTaskEvent& E) override;
		virtual void Update(double dt) override;
		virtual void PaintBg(FRYCanvas& g) override { PaintField(g); }
		virtual void Scene(FRYCanvas& g) override;
		virtual void Hud(FRYCanvas& g) override;
		virtual void Cursor(FRYCanvas& g) override;

	private:
		FLogic& L;

		// ---- the still things, made once from the concept's own seed (the very same field as in the concept)
		struct FLeaf { double F, Side, Len, Droop; };
		struct FStalk { double X = 0, H = 0, Ph = 0, Lean = 0, CobF = 0, CobSide = 1, Shade = 0; bool bCob = false; std::vector<FLeaf> Leaves; };
		struct FFar { double X, H, Ph, Lean; };
		struct FClod { double X, Y, Size, C, A; };
		struct FSprout { double X, S; int K; };
		struct FCloud { double X, Y, W, Speed; };
		struct FBump { double X, Y, Size, C; };
		struct FFur { double X, Y, Len, A; };
		std::vector<FStalk> NearCorn;
		std::vector<FFar> FarCorn;
		std::vector<double> Ridges;
		std::vector<FClod> Clods;
		std::vector<FSprout> Sprouts;
		std::vector<FCloud> Clouds;
		std::vector<FBump> FrontBumps[NumHoles], BackBumps[NumHoles];
		std::vector<FFur> Fur;
		double BuildSeed = 20261218;
		double Bd() { BuildSeed = std::fmod(BuildSeed * 1664525 + 1013904223, 4294967296.0); return BuildSeed / 4294967296.0; }
		void Build();

		// ---- what only the picture knows
		struct FFace { double Blink = 0, BlinkT = 1, Sq = 1, SqV = 0, Tw = 0; };
		FFace Faces[NumHoles];
		std::vector<FBit> Bits;
		std::vector<FWord> Words;
		std::vector<FDivot> Divots;
		double ShovelX = 470, ShovelY = 300, ShovelVX = 0, ShovelVY = 0;
		double SinceHit = 9;
		double SlotPop[MaxItems] = {0, 0, 0};
		double JoltSize = 0, FlashSize = 0;
		int JoltStep = 0;
		double AfterAcc = 0, EndT = 0;
		int LastSecond = 99;
		bool bEndSound = false;

		double SinceJolt() const { return (L.StepIndex - JoltStep) * FRYTaskLogic::Dt; } // runs on through a hit-stop
		void Jolt(double Size, double FlashTo) { JoltSize = Size; JoltStep = L.StepIndex; FlashSize = FlashTo; }
		FBit& NewBit(FBit::EKindOf K, double X, double Y, double Max, double Size);
		void BurstDirt(double X, double Y, double S, int N);
		void Word(double X, double Y, const wchar_t* S, double Max, const char* Col, double Size);
		double SwingAngle(double Ago) const;

		static FRYCol DirtCol(double C) { return FRYCol(C < 0.33 ? "#8E6442" : C < 0.66 ? "#7A5436" : "#A0744C"); }
		static void StarPath(FRYCanvas& g, double X, double Y, double R1, double R2, int N, double Rot);
		void PaintField(FRYCanvas& g);
		void DrawBack(FRYCanvas& g);
		void DrawStalk(FRYCanvas& g, const FStalk& S, double Wind);
		void DrawDivots(FRYCanvas& g);
		void DrawHole(FRYCanvas& g, int I);
		void DrawMole(FRYCanvas& g, int I);
		void DrawItem(FRYCanvas& g, int Kind, double X, double Y, double Rot, double Size, double Sq, bool bInMouth = false);
		void DrawBits(FRYCanvas& g, bool bTop);
		void DrawWords(FRYCanvas& g);
		void DrawShovel(FRYCanvas& g);
	};

	void FView::Build()
	{
		for (int I = 0; I < 36; ++I)
		{
			FFar F;
			F.X = 18 + I * 22 + Bd() * 10; F.H = 70 + Bd() * 30; F.Ph = Bd() * 6.28; F.Lean = (Bd() - 0.5) * 0.12;
			FarCorn.push_back(F);
		}
		for (int I = 0; I < 24; ++I)
		{
			FStalk S;
			const int N = 4 + int(Bd() * 2);
			for (int K = 0; K < N; ++K)
			{
				FLeaf F;
				F.F = 0.22 + K * 0.15 + Bd() * 0.05; F.Side = (K + I) % 2 ? 1 : -1; F.Len = 30 + Bd() * 20; F.Droop = 0.35 + Bd() * 0.5;
				S.Leaves.push_back(F);
			}
			S.X = 8 + I * 34 + Bd() * 16; S.H = 118 + Bd() * 42; S.Ph = Bd() * 6.28; S.Lean = (Bd() - 0.5) * 0.14;
			S.bCob = Bd() < 0.65; S.CobF = 0.48 + Bd() * 0.12; S.CobSide = Bd() < 0.5 ? -1 : 1; S.Shade = Bd();
			NearCorn.push_back(S);
		}
		for (int K = 0; K <= 12; ++K) { Ridges.push_back(244 + 300 * std::pow(K / 12.0, 1.55)); }
		for (int I = 0; I < 220; ++I)
		{
			const double YY = Bd();
			FClod C;
			C.X = 22 + Bd() * 756; C.Y = 248 + std::pow(YY, 1.25) * 290; C.Size = (0.8 + Bd() * 2.4) * (0.45 + YY * 1.1); C.C = Bd(); C.A = Bd() * 6.28;
			Clods.push_back(C);
		}
		for (int I = 0; I < 26; ++I)
		{
			FSprout S;
			S.K = 1 + int(Bd() * 10); S.X = 30 + Bd() * 740; S.S = 0.5 + S.K / 12.0;
			Sprouts.push_back(S);
		}
		for (int I = 0; I < 4; ++I)
		{
			FCloud C;
			C.X = Bd() * 800; C.Y = 105 + Bd() * 50; C.W = 70 + Bd() * 60; C.Speed = 4 + Bd() * 5;
			Clouds.push_back(C);
		}
		for (int H = 0; H < NumHoles; ++H)
		{
			for (int I = 0; I < 11; ++I)
			{
				const double A = Pi * (0.02 + 0.96 * I / 10);
				FBump B;
				B.X = std::cos(A) * (54 + Bd() * 6); B.Y = std::sin(A) * (17 + Bd() * 4) + 2; B.Size = 5 + Bd() * 5; B.C = Bd();
				FrontBumps[H].push_back(B);
			}
			for (int I = 0; I < 8; ++I)
			{
				const double A = Pi + Pi * (0.05 + 0.9 * I / 7);
				FBump B;
				B.X = std::cos(A) * (52 + Bd() * 6); B.Y = std::sin(A) * (15 + Bd() * 3) - 1; B.Size = 4 + Bd() * 4; B.C = Bd();
				BackBumps[H].push_back(B);
			}
		}
		for (int I = 0; I < 26; ++I)
		{
			FFur F;
			F.X = (Bd() - 0.5) * 56; F.Y = Bd(); F.Len = 4 + Bd() * 5; F.A = (Bd() - 0.5) * 0.8;
			Fur.push_back(F);
		}
	}

	void FView::OnBegin()
	{
		Title = L"K\u00F6stebek";
		Hint = L.Count > 1 ? Fmt(L"K\u00FCre\u011Fi vurmak i\u00E7in t\u0131kla. \u00C7al\u0131nan %d e\u015Fyay\u0131 geri al.", L.Count)
			: std::wstring(L"K\u00FCre\u011Fi vurmak i\u00E7in t\u0131kla. \u00C7al\u0131nan e\u015Fyay\u0131 geri al.");
		ShovelX = mx;
		ShovelY = my;
		for (FFace& F : Faces) { F.BlinkT = 1 + Rnd() * 2; F.Tw = Rnd() * 3; }
	}

	void FView::OnDown(int Button)
	{
		if (Button == 0) { Send(InHit, int(std::floor(mx + 0.5)), int(std::floor(my + 0.5))); }
	}

	FBit& FView::NewBit(FBit::EKindOf K, double X, double Y, double Max, double Size)
	{
		if (Bits.size() >= 400) { Bits.erase(Bits.begin()); }
		Bits.emplace_back();
		FBit& B = Bits.back();
		B.K = K; B.X = X; B.Y = Y; B.Max = Max; B.Size = Size;
		return B;
	}

	void FView::BurstDirt(double X, double Y, double S, int N)
	{
		static const char* const Cols[5] = {"#7A5234", "#5E3E26", "#94663F", "#4A301D", "#A97B4F"};
		for (int I = 0; I < N; ++I)
		{
			const double A = -Pi / 2 + (Rnd() - 0.5) * 2.2, Sp = (180 + Rnd() * 320) * S;
			FBit& B = NewBit(FBit::Dirt, X + (Rnd() - 0.5) * 50 * S, Y, 0.7 + Rnd() * 0.5, (2.5 + Rnd() * 4.5) * S);
			B.VX = std::cos(A) * Sp; B.VY = std::sin(A) * Sp; B.Floor = Y + (8 + Rnd() * 22) * S;
			B.Col = Cols[std::min(4, int(Rnd() * 5))]; B.Rot = Rnd() * 6; B.VR = (Rnd() - 0.5) * 18;
		}
		for (int I = 0; I < (N + 2) / 3; ++I)
		{
			FBit& B = NewBit(FBit::Puff, X + (Rnd() - 0.5) * 70 * S, Y - Rnd() * 10 * S, 0.6 + Rnd() * 0.4, (10 + Rnd() * 10) * S);
			B.VX = (Rnd() - 0.5) * 60; B.VY = -20 - Rnd() * 40;
		}
	}

	void FView::Word(double X, double Y, const wchar_t* S, double Max, const char* Col, double Size)
	{
		FWord W;
		W.X = X; W.Y = Y; W.S = S; W.Max = Max; W.Col = Col; W.Size = Size;
		Words.push_back(W);
	}

	void FView::OnEvent(const FRYTaskEvent& E)
	{
		switch (E.Id)
		{
		case EvPop:
		{
			const int I = int(E.A);
			const FHole& H = Hole(I);
			Faces[I].Sq = 0.68; Faces[I].SqV = 7.5;
			BurstDirt(H.X, H.Y - 4 * H.S, H.S, 13);
			Snd(ERYTaskSfx::Rustle, 0.5 * H.S, R(1.0, 1.25));
			if (L.Moles[I].Item >= 0) { Snd(ERYTaskSfx::Squeak, 0.55, R(1.1, 1.3)); }
			break;
		}
		case EvSwing:
			Snd(ERYTaskSfx::Pump, 0.22, 1.7);
			break;
		case EvDive:
			Faces[int(E.A)].Sq = 0.8; Faces[int(E.A)].SqV = -1;
			break;
		case EvDuck:
			Faces[int(E.A)].SqV = 7;
			break;
		case EvGone:
		{
			const FHole& H = Hole(int(E.A));
			if (E.B > 0.5)
			{
				Word(H.X - 18, H.Y - 26 * H.S, L"ka\u00E7t\u0131", 0.8, "#B9AFA0", 14);
				Snd(ERYTaskSfx::Squeak, 0.45, 1.5);
			}
			BurstDirt(H.X, H.Y - 2, H.S, 5);
			Snd(ERYTaskSfx::Rustle, 0.22 * H.S, 0.8);
			break;
		}
		case EvHit:
		{
			const int I = int(E.A);
			const FHole& H = Hole(I);
			const double HX = L.HeadX(I), HY = L.HeadY(I);
			ShovelX = L.Swing.X; ShovelY = L.Swing.Y;
			Faces[I].Sq = 0.52; Faces[I].SqV = 0;
			SinceHit = 0;
			Jolt(10, 0.9);
			for (int K = 0; K < 8; ++K)
			{
				const double A = Rnd() * 6.28, Sp = 220 + Rnd() * 260;
				FBit& B = NewBit(FBit::Star, HX, HY - 20 * H.S, 0.45 + Rnd() * 0.25, (7 + Rnd() * 6) * H.S);
				B.VX = std::cos(A) * Sp; B.VY = std::sin(A) * Sp - 80; B.Rot = Rnd() * 6; B.VR = (Rnd() - 0.5) * 14;
			}
			NewBit(FBit::Wave, HX, HY - 20 * H.S, 0.25, 20 * H.S);
			BurstDirt(L.Swing.X, H.Y, H.S, 8);
			Word(HX + 30, HY - 70 * H.S, L"PAT!", 0.6, "#FFD54A", 26);
			Snd(ERYTaskSfx::Thud, 1.0, 1.15);
			Snd(ERYTaskSfx::Crack, 0.35, 1.3);
			Snd(ERYTaskSfx::Squeak, 0.8, 0.8);
			break;
		}
		case EvMiss:
		{
			const double S = Clamp((E.B - 240) / 220, 0.45, 1.05);
			ShovelX = L.Swing.X; ShovelY = L.Swing.Y;
			Jolt(4, 0);
			BurstDirt(E.A, E.B, S, 12);
			FDivot D;
			D.X = E.A; D.Y = E.B; D.S = S;
			Divots.push_back(D);
			Word(E.A + 24, E.B - 30, L"tok", 0.5, "#C9B79C", 17);
			Snd(ERYTaskSfx::Thud, 0.5, 0.75);
			break;
		}
		case EvBounce:
			NewBit(FBit::Puff, E.A, E.B, 0.5, 12 * E.C).VY = -10;
			Snd(ERYTaskSfx::Thud, 0.22, 1.7);
			break;
		case EvStored:
		{
			const int Slot = int(E.A);
			SlotPop[Slot] = 1;
			for (int K = 0; K < 10; ++K)
			{
				const double A = K / 10.0 * 6.28;
				FBit& B = NewBit(FBit::Flare, 612 + Slot * 50, 46, 0.4, 2.5);
				B.VX = std::cos(A) * 140; B.VY = std::sin(A) * 140;
			}
			Snd(ERYTaskSfx::Click, 0.8, 1.3 + 0.2 * Slot);
			break;
		}
		default: break;
		}
	}

	void FView::Update(double dt)
	{
		if (L.Outcome != 0)
		{
			AfterAcc += dt;
			while (AfterAcc >= FRYTaskLogic::Dt) { AfterAcc -= FRYTaskLogic::Dt; L.After(); }
		}
		// the shovel follows the hand with a little lag; a blow pulls it to where it was aimed
		if (L.Swing.St == ESwing::Wind || L.Swing.St == ESwing::Smack)
		{
			const double F = std::min(1.0, dt * 40);
			ShovelX += (L.Swing.X - ShovelX) * F; ShovelY += (L.Swing.Y - ShovelY) * F;
			ShovelVX *= 0.5; ShovelVY *= 0.5;
		}
		else
		{
			ShovelVX += (520 * (mx - ShovelX) - 36 * ShovelVX) * dt; ShovelVY += (520 * (my - ShovelY) - 36 * ShovelVY) * dt;
			ShovelX += ShovelVX * dt; ShovelY += ShovelVY * dt;
		}
		SinceHit = L.Swing.St == ESwing::Wind ? 9 : SinceHit + dt;

		for (FFace& F : Faces)
		{
			F.SqV += (-280 * (F.Sq - 1) - 11 * F.SqV) * dt;
			F.Sq += F.SqV * dt;
			F.Tw += dt;
			F.BlinkT -= dt;
			if (F.BlinkT <= 0) { F.Blink = 0.13; F.BlinkT = 1.1 + Rnd() * 2.2; }
			if (F.Blink > 0) { F.Blink -= dt; }
		}
		for (const FItem& It : L.Items)
		{
			if (It.St == EFly::Fly && Rnd() < 0.6 * dt * 60)
			{
				FBit& B = NewBit(FBit::Flare, It.X, It.Y, 0.35, 2 + Rnd() * 2);
				B.VX = (Rnd() - 0.5) * 40; B.VY = (Rnd() - 0.5) * 40;
			}
		}
		for (double& P : SlotPop) { P = std::max(0.0, P - dt * 2.5); }

		for (size_t J = Bits.size(); J-- > 0;)
		{
			FBit& B = Bits[J];
			B.Age += dt;
			if (B.Age >= B.Max) { Bits.erase(Bits.begin() + std::ptrdiff_t(J)); continue; }
			switch (B.K)
			{
			case FBit::Dirt:
				B.VY += 1700 * dt; B.X += B.VX * dt; B.Y += B.VY * dt; B.Rot += B.VR * dt;
				if (B.Y > B.Floor && B.VY > 0) { B.Y = B.Floor; B.VY *= -0.28; B.VX *= 0.5; B.VR *= 0.5; }
				break;
			case FBit::Puff:
				B.X += B.VX * dt; B.Y += B.VY * dt; B.VX *= std::pow(0.95, dt * 60);
				break;
			case FBit::Star:
			{
				const double F = std::pow(0.02, dt);
				B.VX *= F; B.VY = B.VY * F + 200 * dt;
				B.X += B.VX * dt; B.Y += B.VY * dt; B.Rot += B.VR * dt;
				break;
			}
			case FBit::Flare:
			{
				const double F = std::pow(0.9, dt * 60);
				B.X += B.VX * dt; B.Y += B.VY * dt; B.VX *= F; B.VY *= F;
				break;
			}
			default: break;
			}
		}
		for (size_t J = Words.size(); J-- > 0;)
		{
			Words[J].Age += dt; Words[J].Y -= 30 * dt;
			if (Words[J].Age > Words[J].Max) { Words.erase(Words.begin() + std::ptrdiff_t(J)); }
		}
		for (size_t J = Divots.size(); J-- > 0;)
		{
			Divots[J].Age += dt;
			if (Divots[J].Age > 2.2) { Divots.erase(Divots.begin() + std::ptrdiff_t(J)); }
		}
		for (FCloud& C : Clouds) { C.X += C.Speed * dt; if (C.X > 860) { C.X = -80; } }

		const int Second = int(std::ceil(L.Left));
		if (L.Outcome == 0 && Second < LastSecond && Second > 0 && Second < 8) { Snd(ERYTaskSfx::Click, 0.35, Second % 2 ? 0.8 : 1.0); }
		LastSecond = Second;

		if (L.Outcome == 1 && L.Shown >= L.Count)
		{
			EndT += dt;
			if (EndT > 0.5)
			{
				ShowResult(L"Hepsi geri al\u0131nd\u0131", Fmt(L"Kalan s\u00FCre: %d sn", int(std::ceil(L.Left))), Fmt(L"+%d e\u015Fya", L.Count), "#E0662A");
			}
		}
		else if (L.Outcome == 2 && L.Items.empty())
		{
			if (!bEndSound) { bEndSound = true; Snd(ERYTaskSfx::Squeak, 0.8, 1.35); Snd(ERYTaskSfx::Strain, 0.4, 0.8); }
			EndT += dt;
			if (EndT > 0.5)
			{
				ShowResult(L"S\u00FCre doldu", Fmt(L"%d / %d e\u015Fya geri al\u0131nd\u0131", L.Shown, L.Count),
					L.Shown > 0 ? Fmt(L"+%d e\u015Fya", L.Shown) : std::wstring(L"K\u00F6stebek ka\u00E7t\u0131"), "#B8322A");
			}
		}
	}

	// ------------------------------------------------------------------------------------------------ the field

	void FView::StarPath(FRYCanvas& g, double X, double Y, double R1, double R2, int N, double Rot)
	{
		g.beginPath();
		for (int I = 0; I < N * 2; ++I)
		{
			const double A = Rot + I * Pi / N - Pi / 2, Rad = I % 2 ? R2 : R1;
			if (I == 0) { g.moveTo(X + std::cos(A) * Rad, Y + std::sin(A) * Rad); }
			else { g.lineTo(X + std::cos(A) * Rad, Y + std::sin(A) * Rad); }
		}
		g.closePath();
	}

	void FView::PaintField(FRYCanvas& g)
	{
		// a little higher and deeper than the window: the picture shakes
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		g.fillStyle = lg(0, 80, 0, 250, {{0, "#9CC0CC"}, {0.65, "#E7D7AE"}, {1, "#F2CF95"}});
		g.fillRect(0, 60, 800, 200);
		g.fillStyle = rg(640, 170, 4, 140, {{0, "rgba(255,244,210,1)"}, {0.15, "rgba(255,230,170,0.85)"}, {1, "rgba(255,220,150,0)"}});
		g.fillRect(480, 60, 320, 220);
		// distant hills and the watch tower
		g.fillStyle = "#9DAE9A";
		g.beginPath();
		g.moveTo(0, 240);
		for (int X = 0; X <= 800; X += 40) { g.lineTo(X, 226 - std::sin(X * 0.011) * 10 - std::sin(X * 0.031) * 4); }
		g.lineTo(800, 250); g.lineTo(0, 250);
		g.fill();
		g.fillStyle = "#5E6E7C";
		g.fillRect(92, 168, 6, 64); g.fillRect(118, 168, 6, 64); g.fillRect(88, 160, 40, 10);
		g.beginPath(); g.moveTo(84, 160); g.lineTo(108, 146); g.lineTo(132, 160); g.fill();
		g.strokeStyle = "#5E6E7C"; g.lineWidth = 2;
		g.beginPath(); g.moveTo(95, 180); g.lineTo(121, 200); g.moveTo(121, 180); g.lineTo(95, 200); g.stroke();
		// the ground and its furrows
		g.fillStyle = lg(0, 244, 0, 540, {{0, "#8A6240"}, {1, "#5C3C24"}});
		g.fillRect(0, 244, 800, 316);
		for (size_t K = 0; K + 1 < Ridges.size(); ++K)
		{
			const double Y0 = Ridges[K], Y1 = Ridges[K + 1], Hgt = Y1 - Y0;
			g.fillStyle = lg(0, Y0, 0, Y1, {{0, "rgba(176,128,84,0.75)"}, {0.35, "rgba(140,96,60,0.35)"}, {0.75, "rgba(60,38,22,0.35)"}, {1, "rgba(45,28,16,0.6)"}});
			g.beginPath();
			g.moveTo(0, Y0);
			for (int X = 0; X <= 800; X += 20) { g.lineTo(X, Y0 + std::sin(X * 0.02 + double(K)) * Hgt * 0.06); }
			g.lineTo(800, Y1); g.lineTo(0, Y1);
			g.closePath();
			g.fill();
			g.strokeStyle = "rgba(205,160,110,0.35)";
			g.lineWidth = std::max(1.0, Hgt * 0.06);
			g.beginPath();
			for (int X = 0; X <= 800; X += 20)
			{
				const double YY = Y0 + 1 + std::sin(X * 0.02 + double(K)) * Hgt * 0.06;
				if (X == 0) { g.moveTo(X, YY); } else { g.lineTo(X, YY); }
			}
			g.stroke();
		}
		for (const FClod& C : Clods)
		{
			g.fillStyle = C.C < 0.5 ? "rgba(60,38,22,0.55)" : "rgba(190,146,100,0.5)";
			el(g, C.X, C.Y, C.Size * 1.4, C.Size, C.A * 0.2);
			g.fill();
			if (C.C > 0.85)
			{
				g.fillStyle = "rgba(170,165,150,0.8)";
				el(g, C.X + 4, C.Y - 1, C.Size * 0.9, C.Size * 0.6);
				g.fill();
			}
		}
		g.lineCap = ERYCap::Round;
		for (const FSprout& S : Sprouts)
		{
			const double Y = Ridges[size_t(S.K)] + 2;
			ln(g, S.X, Y, S.X, Y - 8 * S.S, 1.6 * S.S, "#6E8A38");
			g.fillStyle = "#86A346";
			el(g, S.X - 4 * S.S, Y - 9 * S.S, 4.5 * S.S, 2.2 * S.S, -0.5);
			g.ellipse(S.X + 4 * S.S, Y - 10 * S.S, 4.5 * S.S, 2.2 * S.S, 0.5, 0, 6.283);
			g.fill();
		}
		g.fillStyle = rg(400, 330, 200, 560, {{0, "rgba(0,0,0,0)"}, {1, "rgba(20,12,6,0.45)"}});
		g.fillRect(0, 60, 800, 500);
	}

	void FView::DrawBack(FRYCanvas& g)
	{
		g.fillStyle = "rgba(255,246,228,0.55)";
		for (const FCloud& C : Clouds)
		{
			g.beginPath();
			g.ellipse(C.X, C.Y, C.W * 0.5, 10, 0, 0, 6.283);
			g.ellipse(C.X - C.W * 0.2, C.Y - 7, C.W * 0.25, 10, 0, 0, 6.283);
			g.ellipse(C.X + C.W * 0.15, C.Y - 9, C.W * 0.22, 11, 0, 0, 6.283);
			g.fill();
		}
		const double Wind = std::sin(t * 0.7) * 0.5 + std::sin(t * 1.9) * 0.25;
		// the far corn
		g.lineCap = ERYCap::Round;
		const FRYCol Stem("#7F8F5C"), Leaf("#86975F"), Top("#C9B06A");
		for (const FFar& S : FarCorn)
		{
			const double Sway = std::sin(t * 1.4 + S.Ph) * 3 + Wind * 3;
			const double X0 = S.X, Y0 = 248, X1 = S.X + S.Lean * S.H + Sway, Y1 = 248 - S.H;
			g.strokeStyle = Stem; g.lineWidth = 3;
			g.beginPath(); g.moveTo(X0, Y0); g.quadraticCurveTo(X0 + Sway * 0.3, Y0 - S.H * 0.5, X1, Y1); g.stroke();
			g.fillStyle = Leaf;
			for (int K = 0; K < 3; ++K)
			{
				const double F = 0.3 + K * 0.22, PX = Lerp(X0, X1, F * F) + Sway * 0.1, PY = Y0 - S.H * F, Sd = K % 2 ? 1 : -1;
				g.beginPath();
				g.moveTo(PX, PY);
				g.quadraticCurveTo(PX + Sd * 12, PY - 8, PX + Sd * 20, PY + 4 + Sway * 0.2);
				g.quadraticCurveTo(PX + Sd * 10, PY - 2, PX, PY + 3);
				g.fill();
			}
			g.strokeStyle = Top; g.lineWidth = 1.2;
			g.beginPath();
			for (int K = -1; K <= 1; ++K) { g.moveTo(X1, Y1); g.lineTo(X1 + K * 5 + Sway * 0.3, Y1 - 9); }
			g.stroke();
		}
		g.fillStyle = "rgba(232,214,170,0.28)";
		g.fillRect(0, 150, 800, 100);
		for (const FStalk& S : NearCorn) { DrawStalk(g, S, Wind); }
		g.fillStyle = lg(0, 250, 0, 290, {{0, "rgba(40,28,15,0.45)"}, {1, "rgba(40,28,15,0)"}});
		g.fillRect(0, 250, 800, 40);
	}

	void FView::DrawStalk(FRYCanvas& g, const FStalk& S, double Wind)
	{
		const double H = S.H;
		const double Sway = std::sin(t * 1.25 + S.Ph) * 5 + std::sin(t * 2.7 + S.Ph * 2) * 1.6 + Wind * 6;
		const double X0 = S.X, Y0 = 262, CX = S.X + Sway * 0.25, CY = Y0 - H * 0.5, X1 = S.X + S.Lean * H + Sway, Y1 = Y0 - H;
		const auto PX = [&](double F) { return (1 - F) * (1 - F) * X0 + 2 * (1 - F) * F * CX + F * F * X1; };
		const auto PY = [&](double F) { return (1 - F) * (1 - F) * Y0 + 2 * (1 - F) * F * CY + F * F * Y1; };
		const bool bDark = S.Shade < 0.5;
		g.lineCap = ERYCap::Round;
		g.strokeStyle = bDark ? "#4E6A2C" : "#5D7A33"; g.lineWidth = 6;
		g.beginPath(); g.moveTo(X0, Y0); g.quadraticCurveTo(CX, CY, X1, Y1); g.stroke();
		g.strokeStyle = RYRgba(190, 210, 120, 0.45); g.lineWidth = 1.6;
		g.beginPath(); g.moveTo(X0 - 1.5, Y0); g.quadraticCurveTo(CX - 1.5, CY, X1 - 1, Y1); g.stroke();
		g.strokeStyle = RYRgba(40, 55, 20, 0.6); g.lineWidth = 1.5;
		for (int K = 1; K < 5; ++K)
		{
			const double X = PX(K / 5.2), Y = PY(K / 5.2);
			g.beginPath(); g.moveTo(X - 3.5, Y); g.lineTo(X + 3.5, Y); g.stroke();
		}
		const FRYCol Root(bDark ? "#55762E" : "#668A38"), Tip(bDark ? "#7C9A44" : "#93AE52"), Vein = RYRgba(220, 235, 160, 0.35);
		for (const FLeaf& F : S.Leaves)
		{
			const double X = PX(F.F), Y = PY(F.F), Flap = std::sin(t * 2.2 + S.Ph + F.F * 6) * 4 + Sway * 0.25;
			const double Reach = F.Side * F.Len, TipX = X + Reach, TipY = Y + F.Len * F.Droop * 0.5 + Flap;
			g.fillStyle = lg(X, Y, TipX, TipY, {{0, Root}, {1, Tip}});
			g.beginPath();
			g.moveTo(X, Y - 2);
			g.quadraticCurveTo(X + Reach * 0.55, Y - F.Len * 0.42 + Flap * 0.3, TipX, TipY);
			g.quadraticCurveTo(X + Reach * 0.45, Y - F.Len * 0.12 + Flap * 0.2, X, Y + 5);
			g.closePath();
			g.fill();
			g.strokeStyle = Vein; g.lineWidth = 1;
			g.beginPath(); g.moveTo(X, Y + 1); g.quadraticCurveTo(X + Reach * 0.5, Y - F.Len * 0.28 + Flap * 0.25, TipX, TipY); g.stroke();
		}
		if (S.bCob)
		{
			const double Sd = S.CobSide;
			g.save();
			g.translate(PX(S.CobF) + Sd * 4, PY(S.CobF));
			g.rotate(Sd * 0.45 + Sway * 0.01);
			g.fillStyle = "#7E9A45"; el(g, 0, -11, 6, 15); g.fill();
			g.fillStyle = "#E8C25A"; el(g, Sd * 1.5, -16, 3.2, 8); g.fill();
			g.fillStyle = "#9BB45A";
			g.beginPath(); g.moveTo(-6, -4); g.quadraticCurveTo(-2, -20, 1, -28); g.quadraticCurveTo(-7, -18, -6, -4); g.fill();
			g.strokeStyle = "#C89A5A"; g.lineWidth = 1;
			g.beginPath();
			g.moveTo(0, -26); g.quadraticCurveTo(Sd * 5, -32, Sd * 8 + Sway * 0.2, -30);
			g.moveTo(0, -26); g.quadraticCurveTo(Sd * 2, -34, Sd * 3 + Sway * 0.2, -36);
			g.stroke();
			g.restore();
		}
		g.strokeStyle = "#D6B45C"; g.lineWidth = 1.4;
		g.beginPath();
		for (int K = -2; K <= 2; ++K)
		{
			g.moveTo(X1, Y1);
			g.quadraticCurveTo(X1 + K * 4 + Sway * 0.2, Y1 - 9, X1 + K * 7 + Sway * 0.5, Y1 - 13 + std::abs(K) * 3);
		}
		g.stroke();
	}

	// ------------------------------------------------------------------------------------------------ holes and moles

	void FView::DrawDivots(FRYCanvas& g)
	{
		for (const FDivot& D : Divots)
		{
			const double A = std::max(0.0, 1 - D.Age / 2.2);
			g.fillStyle = RYRgba(40, 24, 12, 0.55 * A);
			el(g, D.X, D.Y + 3 * D.S, 26 * D.S, 7 * D.S);
			g.fill();
			g.fillStyle = RYRgba(160, 115, 75, 0.5 * A);
			g.beginPath(); g.ellipse(D.X, D.Y + D.S, 18 * D.S, 3 * D.S, 0, Pi, 6.283); g.fill();
		}
	}

	void FView::DrawHole(FRYCanvas& g, int I)
	{
		const FHole& H = Hole(I);
		const FMole& M = L.Moles[I];
		g.save();
		g.translate(H.X, H.Y);
		g.scale(H.S, H.S);
		g.fillStyle = "rgba(30,18,8,0.35)"; el(g, 4, 10, 74, 26); g.fill();
		// the mound behind
		g.fillStyle = lg(0, -24, 0, 8, {{0, "#A87A50"}, {1, "#6E4A2E"}}); el(g, 0, -2, 64, 24); g.fill();
		for (const FBump& B : BackBumps[I]) { g.fillStyle = DirtCol(B.C); el(g, B.X, B.Y - 4, B.Size * 1.3, B.Size); g.fill(); }
		// the pit
		FRYPaint Pit = FRYCanvas::createRadialGradient(0, 4, 4, 0, 0, 50);
		Pit.addColorStop(0, "#0E0805"); Pit.addColorStop(0.7, "#24160D"); Pit.addColorStop(1, "#3E2817");
		g.fillStyle = Pit; el(g, 0, 0, 48, 16); g.fill();
		g.fillStyle = "rgba(0,0,0,0.35)";
		g.beginPath(); g.ellipse(0, -4, 44, 10, 0, Pi, 6.283); g.fill();
		if (M.E > 0.01)
		{
			g.save();
			g.beginPath(); g.rect(-110, -300, 220, 300); g.ellipse(0, 0, 48, 16, 0, 0, 6.283); g.clip();
			DrawMole(g, I);
			g.restore();
		}
		// the rim in front
		g.fillStyle = lg(0, -2, 0, 26, {{0, "#B4865A"}, {1, "#6A462B"}});
		g.beginPath();
		g.moveTo(-64, -1); g.bezierCurveTo(-60, 30, 60, 30, 64, -1); g.lineTo(48, 0); g.ellipse(0, 0, 48, 16, 0, 0, Pi, false);
		g.closePath();
		g.fill();
		for (const FBump& B : FrontBumps[I])
		{
			g.fillStyle = DirtCol(B.C); el(g, B.X, B.Y, B.Size * 1.3, B.Size); g.fill();
			g.fillStyle = "rgba(230,190,140,0.25)"; el(g, B.X - 1, B.Y - B.Size * 0.4, B.Size * 0.8, B.Size * 0.4); g.fill();
		}
		// the paws on it
		if (M.E > 0.55 && M.St != EMole::Hidden)
		{
			const double Lift = M.St == EMole::Hit ? 3 : std::sin(t * 6 + I) * 1.2, Pa = Clamp((M.E - 0.55) / 0.3, 0, 1);
			for (int Sd = -1; Sd <= 1; Sd += 2)
			{
				g.save();
				g.translate(Sd * 28, 8 - 6 * Pa + Lift);
				g.rotate(Sd * 0.25);
				g.fillStyle = "#E3A6A0"; el(g, 0, 0, 13, 8); g.fill();
				g.fillStyle = "#C98580"; g.beginPath(); g.ellipse(0, 3, 11, 4, 0, 0, Pi); g.fill();
				g.fillStyle = "#F4EBDD";
				for (int K = -2; K <= 2; ++K) { g.beginPath(); g.moveTo(K * 4.5 - 1.6, 6); g.lineTo(K * 4.5, 11); g.lineTo(K * 4.5 + 1.6, 6); g.fill(); }
				g.restore();
			}
		}
		// the stars round a dizzy head
		if (M.St == EMole::Hit && M.E > 0.2)
		{
			const double Top = 40 - M.E * 120;
			for (int K = 0; K < 3; ++K)
			{
				const double A = M.T * 6 + K * 2.094, Sc = 0.7 + 0.3 * std::sin(A);
				StarPath(g, std::cos(A) * 34, Top - 10 + std::sin(A) * 9, 7 * Sc, 3 * Sc, 5, A);
				g.fillStyle = "#FFD54A"; g.fill();
				g.strokeStyle = "#B5781E"; g.lineWidth = 1; g.stroke();
			}
		}
		g.restore();
	}

	void FView::DrawMole(FRYCanvas& g, int I)
	{
		const FMole& M = L.Moles[I];
		const FFace& F = Faces[I];
		const bool bHit = M.St == EMole::Hit;
		const double Top = 40 - M.E * 120, Dizzy = bHit ? M.T : 0;
		const double SX = 1 / std::sqrt(std::max(0.3, F.Sq)), SY = F.Sq + std::sin(t * 3 + F.Tw) * 0.015;
		g.save();
		g.translate(0, 34); g.scale(SX, SY); g.translate(0, -34);
		// body, its shaded side, the light along the edge, the belly
		g.fillStyle = lg(-36, 0, 36, 0, {{0, "#6F5C54"}, {0.45, "#544540"}, {1, "#2E2522"}});
		g.beginPath();
		g.moveTo(-44, 96);
		g.bezierCurveTo(-44, Top + 70, -38, Top + 52, -37, Top + 34);
		g.bezierCurveTo(-36, Top - 6, 36, Top - 6, 37, Top + 34);
		g.bezierCurveTo(38, Top + 52, 44, Top + 70, 44, 96);
		g.closePath();
		g.fill();
		g.fillStyle = "rgba(20,14,12,0.35)";
		g.beginPath();
		g.moveTo(44, 96);
		g.bezierCurveTo(44, Top + 70, 38, Top + 52, 37, Top + 34);
		g.bezierCurveTo(33, Top + 60, 30, Top + 80, 26, 96);
		g.closePath();
		g.fill();
		g.strokeStyle = "rgba(255,214,160,0.35)"; g.lineWidth = 2.5;
		g.beginPath();
		g.moveTo(-41, Top + 84);
		g.bezierCurveTo(-40, Top + 64, -36, Top + 50, -35, Top + 34);
		g.bezierCurveTo(-34, Top + 4, -14, Top - 3, 0, Top - 2.5);
		g.stroke();
		g.fillStyle = rg(0, Top + 84, 4, 30, {{0, "rgba(150,126,110,0.6)"}, {1, "rgba(150,126,110,0)"}});
		el(g, 0, Top + 86, 26, 32);
		g.fill();
		// fur and the tuft
		g.strokeStyle = "rgba(30,22,20,0.45)"; g.lineWidth = 1.2;
		for (const FFur& U : Fur)
		{
			const double YY = Top + 20 + U.Y * 70;
			g.beginPath(); g.moveTo(U.X, YY); g.lineTo(U.X + std::sin(U.A) * U.Len, YY + std::cos(U.A) * U.Len); g.stroke();
		}
		g.strokeStyle = "#3B302C"; g.lineWidth = 2;
		g.beginPath();
		g.moveTo(-3, Top + 2); g.quadraticCurveTo(-6, Top - 8, -2, Top - 12);
		g.moveTo(2, Top + 2); g.quadraticCurveTo(4, Top - 9, 9, Top - 10);
		g.stroke();
		// the bump that swells after a blow
		if (bHit)
		{
			const double Br = 9 * std::min(1.0, M.T * 6);
			g.fillStyle = "#C98580"; el(g, 6, Top + 4 - Br * 0.6, Br, Br * 0.8); g.fill();
			g.fillStyle = "rgba(255,230,220,0.6)"; el(g, 4, Top + 1 - Br * 0.8, Br * 0.35, Br * 0.25); g.fill();
		}
		const double LX = M.Look * 9, FY = Top + 36;
		const double Brow = M.Item >= 0 ? 1.5 : 0; // a thief looks sly
		for (int Sd = -1; Sd <= 1; Sd += 2)
		{
			const double EX = Sd * 13 + LX, EY = FY - 10;
			if (bHit)
			{
				g.strokeStyle = "#120C0A"; g.lineWidth = 1.6;
				g.beginPath();
				for (int K = 0; K < 30; ++K)
				{
					const double A = K * 0.4, Rad = A * 0.5, An = A + Dizzy * 9 * Sd;
					if (K == 0) { g.moveTo(EX + std::cos(An) * Rad, EY + std::sin(An) * Rad); }
					else { g.lineTo(EX + std::cos(An) * Rad, EY + std::sin(An) * Rad); }
				}
				g.stroke();
			}
			else
			{
				const double Open = F.Blink > 0 ? 0.12 : 1;
				g.fillStyle = "#120C0A"; el(g, EX, EY, 3.8, 4.6 * Open); g.fill();
				if (Open > 0.5) { g.fillStyle = "#FFFFFF"; el(g, EX - 1.2 + M.Look, EY - 1.6, 1.3, 1.3); g.fill(); }
				ln(g, EX - 5, EY - 7 - Brow * Sd, EX + 4, EY - 7 + Brow * Sd, 1.2, "rgba(20,14,12,0.6)");
			}
		}
		g.fillStyle = "rgba(230,140,140,0.25)";
		el(g, -20 + LX, FY + 2, 6, 4); g.fill();
		el(g, 20 + LX, FY + 2, 6, 4); g.fill();
		// the twitching snout
		const bool bTwitch = std::sin(F.Tw * 30) > 0.2 && std::sin(F.Tw * 2.3) > 0.4;
		const double Ss = 1 + (bTwitch ? 0.08 * std::sin(F.Tw * 60) : 0);
		g.save();
		g.translate(LX * 1.1, FY + 5); g.scale(Ss, 1 / Ss);
		FRYPaint Nose = FRYCanvas::createRadialGradient(-3, -3, 1, 0, 0, 14);
		Nose.addColorStop(0, "#F7C3BD"); Nose.addColorStop(1, "#D38A85");
		g.fillStyle = Nose; el(g, 0, 0, 13, 9); g.fill();
		g.fillStyle = "#B5605C"; el(g, -3.5, 1, 1.8, 2.4); g.fill(); el(g, 3.5, 1, 1.8, 2.4); g.fill();
		g.fillStyle = "rgba(255,255,255,0.6)"; el(g, -4, -4, 4, 2, -0.3); g.fill();
		g.restore();
		g.strokeStyle = "rgba(240,230,215,0.75)"; g.lineWidth = 1;
		for (int Sd = -1; Sd <= 1; Sd += 2)
		{
			for (int K = -1; K <= 1; ++K)
			{
				const double Wv = std::sin(F.Tw * 18 + K) * (bTwitch ? 2 : 0.6);
				g.beginPath();
				g.moveTo(LX + Sd * 11, FY + 5 + K * 2.5);
				g.quadraticCurveTo(LX + Sd * 22, FY + 3 + K * 4 + Wv, LX + Sd * 31, FY + 2 + K * 6 + Wv);
				g.stroke();
			}
		}
		if (bHit)
		{
			g.fillStyle = "#3A1512"; el(g, LX, FY + 18, 6, 5); g.fill();
			g.fillStyle = "#E07878"; el(g, LX + 1, FY + 21, 3.5, 2.5); g.fill();
		}
		else
		{
			g.strokeStyle = "#2A1A16"; g.lineWidth = 1.5;
			g.beginPath(); g.moveTo(LX - 5, FY + 14); g.quadraticCurveTo(LX - 2.5, FY + 17, LX, FY + 14); g.quadraticCurveTo(LX + 2.5, FY + 17, LX + 5, FY + 14); g.stroke();
			g.fillStyle = "#F6F0E4"; g.fillRect(LX - 2.6, FY + 14.5, 2.3, 3.4); g.fillRect(LX + 0.4, FY + 14.5, 2.3, 3.4);
		}
		if (M.Item >= 0)
		{
			if (L.Kinds[M.Item] == Cob) { DrawItem(g, Cob, LX + 5, FY + 19, 0.12 + M.Look * 0.1, 1, 1, true); }
			else { DrawItem(g, Pouch, LX + 3, FY + 26, std::sin(t * 5 + F.Tw) * 0.15, 1, 1, true); }
		}
		g.restore();
	}

	void FView::DrawItem(FRYCanvas& g, int Kind, double X, double Y, double Rot, double Size, double Sq, bool bInMouth)
	{
		g.save();
		g.translate(X, Y); g.rotate(Rot); g.scale(Size * (2 - Sq), Size * Sq);
		if (Kind == Cob)
		{
			if (!bInMouth) { g.fillStyle = "rgba(0,0,0,0.18)"; el(g, 2, 10, 22, 4); g.fill(); }
			g.fillStyle = lg(0, -8, 0, 8, {{0, "#FBE07A"}, {0.6, "#EDBB3A"}, {1, "#C48F22"}}); el(g, 0, 0, 22, 8.5); g.fill();
			g.save();
			el(g, 0, 0, 22, 8.5);
			g.clip();
			g.fillStyle = "rgba(150,100,20,0.45)";
			for (int C = 0; C < 10; ++C)
			{
				for (int K = 0; K < 4; ++K) { el(g, -18 + C * 4.2, -7 + K * 3.6, 1.1, 1.4); g.fill(); }
			}
			g.fillStyle = "rgba(255,255,220,0.5)"; el(g, -2, -4, 16, 2); g.fill();
			g.restore();
			g.fillStyle = "#7E9A45"; g.beginPath(); g.moveTo(14, -2); g.quadraticCurveTo(26, -14, 34, -6); g.quadraticCurveTo(24, -4, 18, 3); g.fill();
			g.fillStyle = "#93AE52"; g.beginPath(); g.moveTo(14, 3); g.quadraticCurveTo(28, 10, 33, 4); g.quadraticCurveTo(24, 1, 17, -2); g.fill();
			g.strokeStyle = "#C89A5A"; g.lineWidth = 1;
			g.beginPath(); g.moveTo(-21, 0); g.quadraticCurveTo(-28, -4, -31, 2); g.moveTo(-21, 1); g.quadraticCurveTo(-27, 5, -30, 6); g.stroke();
		}
		else
		{
			if (bInMouth)
			{
				g.strokeStyle = "#5B3A22"; g.lineWidth = 1.6;
				g.beginPath(); g.moveTo(-2, -12); g.quadraticCurveTo(-3, -6, 0, -3); g.stroke();
			}
			else { g.fillStyle = "rgba(0,0,0,0.18)"; el(g, 0, 13, 16, 4); g.fill(); }
			FRYPaint Bag = FRYCanvas::createRadialGradient(-4, 0, 2, 0, 4, 16);
			Bag.addColorStop(0, "#B98556"); Bag.addColorStop(1, "#7A5030");
			g.fillStyle = Bag;
			g.beginPath(); g.moveTo(-5, -3); g.bezierCurveTo(-18, 0, -16, 14, 0, 14); g.bezierCurveTo(16, 14, 18, 0, 5, -3); g.closePath(); g.fill();
			g.fillStyle = "#8E6038";
			g.beginPath(); g.moveTo(-5, -3); g.lineTo(-8, -9); g.lineTo(-2, -6); g.lineTo(1, -10); g.lineTo(3, -6); g.lineTo(8, -9); g.lineTo(5, -3); g.closePath(); g.fill();
			g.strokeStyle = "#4E3018"; g.lineWidth = 1.4;
			g.beginPath(); g.moveTo(-6, -3); g.quadraticCurveTo(0, -1, 6, -3); g.stroke();
			g.strokeStyle = "rgba(70,40,20,0.5)"; g.lineWidth = 1;
			g.beginPath(); g.moveTo(-7, 3); g.quadraticCurveTo(-8, 9, -4, 12); g.moveTo(6, 2); g.quadraticCurveTo(8, 8, 5, 12); g.stroke();
			// the coin that looks out, with a glint
			el(g, 4, -6, 4, 2.4, 0.2);
			g.fillStyle = "#F2C744"; g.fill();
			g.strokeStyle = "#A77A14"; g.stroke();
			const double Gl = (std::sin(t * 4 + X * 0.1) + 1) / 2;
			g.fillStyle = RYRgba(255, 255, 230, 0.3 + Gl * 0.7);
			StarPath(g, 6, -7, 3.5 * Gl + 1, 0.8, 4, 0);
			g.fill();
		}
		g.restore();
	}

	// ------------------------------------------------------------------------------------------------ bits, words, header

	void FView::DrawBits(FRYCanvas& g, bool bTop)
	{
		for (const FBit& B : Bits)
		{
			if ((B.K == FBit::Dirt || B.K == FBit::Puff) == bTop) { continue; }
			const double A = 1 - B.Age / B.Max, Z = B.Size;
			switch (B.K)
			{
			case FBit::Dirt:
				g.save();
				g.translate(B.X, B.Y); g.rotate(B.Rot);
				g.globalAlpha = std::min(1.0, A * 2);
				g.fillStyle = B.Col;
				g.beginPath(); g.moveTo(-Z, 0); g.lineTo(-Z * 0.3, -Z * 0.9); g.lineTo(Z * 0.8, -Z * 0.6); g.lineTo(Z, Z * 0.4); g.lineTo(-Z * 0.2, Z * 0.8); g.closePath();
				g.fill();
				g.restore();
				break;
			case FBit::Puff:
			{
				const double Rad = Z * (2.3 - A * 1.1);
				g.fillStyle = rg(B.X, B.Y, 0, Rad, {{0, RYRgba(214, 180, 138, 0.55 * A)}, {0.6, RYRgba(196, 160, 118, 0.28 * A)}, {1, RYRgba(196, 160, 118, 0)}});
				el(g, B.X, B.Y, Rad, Rad);
				g.fill();
				break;
			}
			case FBit::Star:
				g.save();
				g.globalAlpha = std::min(1.0, A * 1.6);
				g.fillStyle = "#FFD54A";
				StarPath(g, B.X, B.Y, Z * (0.5 + A * 0.5), Z * 0.42 * (0.5 + A * 0.5), 5, B.Rot);
				g.fill();
				g.fillStyle = "#FFF6C8"; el(g, B.X, B.Y, Z * 0.2, Z * 0.2); g.fill();
				g.restore();
				break;
			case FBit::Flare:
				g.fillStyle = RYRgba(255, 226, 140, A);
				el(g, B.X, B.Y, Z * A + 0.5, Z * A + 0.5);
				g.fill();
				break;
			default:
				g.strokeStyle = RYRgba(255, 240, 200, A); g.lineWidth = 4 * A;
				el(g, B.X, B.Y, Z + (1 - A) * 50, Z + (1 - A) * 50);
				g.stroke();
				break;
			}
		}
	}

	void FView::DrawWords(FRYCanvas& g)
	{
		g.textAlign = ERYAlign::Center;
		for (const FWord& W : Words)
		{
			const double P = W.Age / W.Max, S = P < 0.15 ? EaseOut(P / 0.15) * 1.25 : 1.25 - std::min(0.25, (P - 0.15) * 1.5);
			g.save();
			g.translate(W.X, W.Y); g.scale(S, S); g.rotate(-0.08);
			g.font(W.Size);
			g.globalAlpha = P > 0.7 ? std::max(0.0, (1 - P) / 0.3) : 1;
			g.lineWidth = 4; g.strokeStyle = "rgba(30,18,10,0.8)";
			g.strokeText(W.S, 0, 0);
			g.fillStyle = W.Col;
			g.fillText(W.S, 0, 0);
			g.restore();
		}
		g.textAlign = ERYAlign::Left;
	}

	void FView::Scene(FRYCanvas& g)
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		// the concept's own shake: it trembles through the hit-stop too, so it runs on the rules' step count
		const double Since = SinceJolt(), Amount = JoltSize * std::pow(0.0008, Since);
		if (Amount > 0.05)
		{
			const double DX = (Rnd() - 0.5) * Amount, DY = (Rnd() - 0.5) * Amount;
			g.translate(DX, DY);
			// the still field trembles along (the base has drawn it at rest)
			g.drawImage(Layer(g, -1, [this](FRYCanvas& C) { PaintField(C); }), 0, 0);
		}
		DrawBack(g);
		for (int I = 0; I < 3; ++I) { DrawHole(g, I); }
		DrawDivots(g);
		for (int I = 3; I < NumHoles; ++I) { DrawHole(g, I); }
		for (const FItem& It : L.Items) { if (It.St != EFly::Fly) { DrawItem(g, It.Kind, It.X, It.Y, It.Rot, It.S * 1.15, It.Sq); } }
		DrawBits(g, false);
		const double Flash = FlashSize - Since * 5;
		if (Flash > 0) { g.fillStyle = RYRgba(255, 240, 200, Flash * 0.18); g.fillRect(0, 0, 800, 560); }
	}

	void FView::Hud(FRYCanvas& g)
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		const double Frac = L.Left / L.Seconds;
		const bool bLow = L.Left < 8 && L.Outcome == 0;
		const double Pulse = bLow ? 0.5 + 0.5 * std::sin(t * 10) : 0;
		rr(g, 420, 30, 150, 36, 10);
		g.fillStyle = "#0F1218"; g.fill();
		g.strokeStyle = "#2C3442"; g.lineWidth = 1.5; g.stroke();
		const double A = -1.57 + (1 - Frac) * 6.283;
		g.strokeStyle = bLow ? "#B8322A" : "#E9E2D2"; g.lineWidth = 2;
		el(g, 442, 48, 9, 9); g.stroke();
		g.beginPath(); g.moveTo(442, 48); g.lineTo(442 + std::cos(A) * 6, 48 + std::sin(A) * 6); g.stroke();
		g.fillStyle = bLow ? RYRgba(200 + 55 * Pulse, 80, 70) : FRYCol("#E9E2D2");
		g.font(16);
		const int Sec = int(std::ceil(L.Left));
		g.fillText(Fmt(L"%d:%02d", Sec / 60, Sec % 60), 458, 54);
		rr(g, 502, 44, 58, 8, 4); g.fillStyle = "#232A36"; g.fill();
		rr(g, 502, 44, std::max(4.0, 58 * Frac), 8, 4); g.fillStyle = bLow ? "#B8322A" : "#E0662A"; g.fill();
		for (int I = 0; I < L.Count; ++I)
		{
			const double X = 612 + I * 50, Y = 46, S = 1 + std::sin(SlotPop[I] * Pi) * 0.35;
			const bool bHere = I < L.Shown;
			g.save();
			g.translate(X, Y); g.scale(S, S);
			FRYPaint Cup = FRYCanvas::createRadialGradient(0, -4, 2, 0, 0, 20);
			Cup.addColorStop(0, "#1C222C"); Cup.addColorStop(1, "#0C0F14");
			el(g, 0, 0, 19, 19);
			g.fillStyle = Cup; g.fill();
			g.lineWidth = 2; g.strokeStyle = bHere ? "#E0662A" : "#2F3846"; g.stroke();
			g.restore();
			if (bHere) { DrawItem(g, L.SlotKind[I], X, Y, 0.2, 0.55 * S, 1); }
			else
			{
				g.save();
				g.strokeStyle = "#2F3846"; g.lineWidth = 1.5; g.setLineDash({3, 4});
				el(g, X, Y, 11, 11);
				g.stroke();
				g.restore();
			}
		}
		// what flies home crosses from the field into the header
		for (const FItem& It : L.Items) { if (It.St == EFly::Fly) { DrawItem(g, It.Kind, It.X, It.Y, It.Rot, It.S * (1.15 - 0.45 * std::min(1.0, It.T / 0.6)), 1); } }
		DrawBits(g, true);
		DrawWords(g);
	}

	// ------------------------------------------------------------------------------------------------ the shovel

	/** The swing's angle now, or Ago seconds earlier (for the smear) */
	double FView::SwingAngle(double Ago) const
	{
		const double T = L.Swing.T - Ago;
		switch (L.Swing.St)
		{
		case ESwing::Wind: return T < 0 ? 0 : 1.05 * EaseOut(std::min(1.0, T / WindSeconds));
		case ESwing::Smack: return T < 0 ? 1.05 : 1.05 * (1 - EaseIn(std::min(1.0, T / SmackSeconds)));
		case ESwing::Recover:
		{
			if (T < 0) { return 1.05 * (1 - EaseIn(Clamp((SmackSeconds + T) / SmackSeconds, 0, 1))); }
			const double P = T / RecoverSeconds;
			return -0.16 * std::sin(P * Pi * 2.2) * std::exp(-4 * P);
		}
		default: return Clamp(-ShovelVX * 0.0005, -0.22, 0.22) + std::sin(t * 2.2) * 0.02;
		}
	}

	void FView::Cursor(FRYCanvas& g)
	{
		// the round corners of the window cost a full mask; the plain frame does while nothing comes near them
		const double ArmTop = ShovelX + 136 + std::max(0.0, ShovelY - 230) * 0.772; // where the sleeve leaves the window
		if (ShovelX > 170 && ArmTop < 730) { g.beginPath(); g.rect(20, 80, 760, 460); }
		else { rr(g, 20, 80, 760, 460, 14); }
		g.clip();
		DrawShovel(g);
	}

	void FView::DrawShovel(FRYCanvas& g)
	{
		const ESwing St = L.Swing.St;
		const double T = L.Swing.T;
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		const double Lift = St == ESwing::Wind ? EaseOut(std::min(1.0, T / WindSeconds)) : St == ESwing::Smack ? 1 - EaseIn(std::min(1.0, T / SmackSeconds)) : 0;
		const double Rc = SinceHit < 0.14 ? EaseOut(SinceHit / 0.14) : std::exp(-(SinceHit - 0.14) * 3);
		const double PX = ShovelX + 74 + Rc * 62, PY = ShovelY - 150 - Lift * 16 - Rc * 46;
		const double A0 = std::atan2(74.0, 150.0), Len = std::hypot(74.0, 150.0);
		const double Ang = A0 + SwingAngle(0), PrevAng = A0 + SwingAngle(FRYTaskLogic::Dt);
		if (St == ESwing::Smack || (St == ESwing::Recover && T < 0.05))
		{
			const double A1 = std::min(Ang, PrevAng) - 0.02, A2 = std::max(Ang, PrevAng) + (St == ESwing::Smack ? 0.5 : 0.25);
			g.save();
			g.translate(PX, PY);
			g.fillStyle = rg(0, 0, Len - 50, Len + 30, {{0, "rgba(255,255,255,0)"}, {0.6, "rgba(235,240,245,0.28)"}, {1, "rgba(255,255,255,0)"}});
			g.beginPath();
			g.arc(0, 0, Len + 26, Pi / 2 + A1, Pi / 2 + A2);
			g.arc(0, 0, Len - 44, Pi / 2 + A2, Pi / 2 + A1, true);
			g.closePath();
			g.fill();
			g.restore();
		}
		g.save();
		g.translate(PX, PY); g.rotate(Ang);
		g.scale(1 + Lift * 0.06, 1 + Lift * 0.06);
		const double Imp = St == ESwing::Recover ? std::max(0.0, 1 - T / 0.12) : 0;
		// the blade
		g.save();
		g.translate(0, Len); g.scale(1 + Imp * 0.12, 1 - Imp * 0.12);
		g.fillStyle = "rgba(0,0,0,0.25)"; el(g, 6, 22, 22, 6); g.fill();
		g.beginPath();
		g.moveTo(-22, -38); g.lineTo(22, -38); g.bezierCurveTo(26, -10, 22, 10, 0, 24); g.bezierCurveTo(-22, 10, -26, -10, -22, -38);
		g.closePath();
		g.fillStyle = lg(-24, 0, 24, 0, {{0, "#D3DADD"}, {0.45, "#9AA3A8"}, {1, "#5E676C"}}); g.fill();
		g.strokeStyle = "#3F474C"; g.lineWidth = 1.6; g.stroke();
		g.fillStyle = "rgba(110,75,45,0.55)";
		g.beginPath(); g.moveTo(-17, 2); g.bezierCurveTo(-12, 16, 12, 16, 17, 2); g.bezierCurveTo(10, 22, -10, 22, -17, 2); g.fill();
		g.strokeStyle = "rgba(255,255,255,0.55)"; g.lineWidth = 2;
		g.beginPath(); g.moveTo(-15, -32); g.bezierCurveTo(-18, -12, -14, 2, -6, 12); g.stroke();
		g.strokeStyle = "rgba(60,40,30,0.45)"; g.lineWidth = 1;
		g.beginPath(); g.moveTo(6, -30); g.lineTo(10, -14); g.moveTo(-4, -20); g.lineTo(-1, -8); g.stroke();
		rr(g, -9, -50, 18, 16, 3);
		g.fillStyle = "#7C858A"; g.fill();
		g.strokeStyle = "#3F474C"; g.lineWidth = 1.2; g.stroke();
		g.fillStyle = "#C9D0D3"; el(g, 0, -42, 2.2, 2.2); g.fill();
		g.restore();
		// the handle, its grain, the D grip, the lower hand
		rr(g, -5, -34, 10, Len - 14, 5);
		g.fillStyle = lg(-6, 0, 6, 0, {{0, "#B88A62"}, {0.5, "#9C7250"}, {1, "#6B4A30"}}); g.fill();
		g.strokeStyle = "rgba(70,45,25,0.6)"; g.lineWidth = 1;
		g.beginPath(); g.moveTo(-1, -10); g.lineTo(-2, 50); g.moveTo(2, 70); g.lineTo(1, 120); g.stroke();
		g.strokeStyle = "#6B4A30"; g.lineWidth = 6;
		g.beginPath(); g.moveTo(-4, -30); g.lineTo(-14, -52); g.lineTo(14, -52); g.lineTo(4, -30); g.stroke();
		ln(g, -14, -52, 14, -52, 3, "#9C7250");
		rr(g, -9, 54, 18, 22, 7);
		g.fillStyle = "#C98E62"; g.fill();
		g.fillStyle = "#A9714A"; g.fillRect(-9, 60, 18, 2); g.fillRect(-9, 66, 18, 2);
		g.restore();
		// the arm in its orange sleeve and the top hand
		g.lineCap = ERYCap::Round;
		ln(g, PX + 440, PY - 570, PX + 8, PY - 6, 26, "#B9501F");
		ln(g, PX + 438, PY - 572, PX + 6, PY - 8, 20, "#E0662A");
		ln(g, PX + 428, PY - 576, PX - 2, PY - 10, 4, "rgba(255,200,150,0.35)");
		ln(g, PX + 20, PY - 26, PX + 14, PY - 18, 24, "#8E3A14");
		g.fillStyle = "#C98E62"; el(g, PX, PY, 13, 13); g.fill();
		g.fillStyle = "#A9714A"; g.beginPath(); g.arc(PX - 3, PY + 3, 8, 0, Pi); g.fill();
	}
}

std::unique_ptr<FRYTaskLogic> RYMakeMoleLogic()
{
	return std::make_unique<RYMole::FLogic>();
}

std::unique_ptr<FRYTaskView> RYMakeMoleView(FRYTaskLogic& InLogic)
{
	return std::make_unique<RYMole::FView>(InLogic);
}
