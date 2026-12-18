// Rocket Yard - G-22: the cooking screen (concept MG01): the rules and the drawing. See RYTaskCooking.h.
#include "UI/TaskScreen/RYTaskCooking.h"

#include <algorithm>

namespace RYCooking
{
	static constexpr double Pi = 3.14159265358979;

	static double Clamp(double V, double A, double B) { return V < A ? A : V > B ? B : V; }
	static double EaseInOut(double P) { return P < 0.5 ? 2 * P * P : 1 - (2 - 2 * P) * (2 - 2 * P) / 2; }

	FPoint GratePoint(double U, double V)
	{
		const double Lf = 120 - 25 * V, Rt = 480 + 25 * V;
		return {Lf + (Rt - Lf) * U, 262 + 76 * V};
	}
	FPoint GrateUV(double X, double Y)
	{
		const double V = (Y - 262) / 76;
		const double Lf = 120 - 25 * V, Rt = 480 + 25 * V;
		return {(X - Lf) / (Rt - Lf), V};
	}
	double HeatUV(double U, double V)
	{
		const double DU = (U - 0.5) / 0.3, DV = (V - 0.55) / 0.55;
		return 0.3 + 0.7 * std::exp(-DU * DU - DV * DV);
	}
	static double HeatAt(double X, double Y)
	{
		const FPoint Q = GrateUV(X, Y);
		return Q.X < 0 || Q.X > 1 || Q.Y < 0 || Q.Y > 1 ? 0.0 : HeatUV(Q.X, Q.Y);
	}
	static FPoint ClampGrate(double X, double Y)
	{
		const FPoint Q = GrateUV(X, Y);
		return GratePoint(Clamp(Q.X, 0.21, 0.79), Clamp(Q.Y, 0.26, 0.7));
	}
	bool OverPlate(double X, double Y)
	{
		const double DX = (X - 671) / 100, DY = (Y - 372) / 52;
		return DX * DX + DY * DY < 1;
	}
	int Category(double Doneness)
	{
		return Doneness < 0.4 ? 0 : Doneness > 1.25 ? 3 : Doneness >= 0.7 && Doneness <= 1.05 ? 2 : 1;
	}

	// ------------------------------------------------------------------------------------------------ the rules

	double FLogic::Scale() const { return bOnPlate ? 0.92 : Clamp(1 + 0.12 * ((Y - 262) / 76), 0.96, 1.14); }

	void FLogic::OnStart()
	{
		X = 232; Y = 302; Top = 0;
		Done[0] = Done[1] = 0;
		Heat = 0;
		bHeld = bOnPlate = bTurned = false;
		GripX = GripY = 0;
		HandX = 420; HandY = 275;
		Move = MoveNone;
		BotPhase = BotWait = 0;
		CookSpeed = Param(ParamCookSpeed, 0.12);
		CoalAt = Param(ParamCoalAt, 1.6);
	}

	void FLogic::StartMove(EMove Kind, double Seconds, double InToX, double InToY)
	{
		Move = Kind; MoveT = 0; MoveD = Seconds;
		FromX = X; FromY = Y; ToX = InToX; ToY = InToY;
		bTurned = false;
		Heat = 0;
	}

	void FLogic::Flip(bool bSwing)
	{
		bHeld = false;
		const FPoint G = ClampGrate(X, Y);
		StartMove(MoveFlip, bSwing ? 0.58 : 0.66, G.X, G.Y);
		Event(EvFlip, bSwing ? 1 : 0);
	}

	void FLogic::DropToGrate()
	{
		bHeld = false;
		const FPoint G = ClampGrate(X, Y);
		StartMove(MoveSlide, 0.14 + std::hypot(G.X - X, G.Y - Y) / 900, G.X, G.Y);
		Event(EvDrop);
	}

	void FLogic::OnInput(const FRYTaskInput& In)
	{
		switch (In.Id)
		{
		case InHand:
			HandX = Clamp(In.A, -200, 1000);
			HandY = Clamp(In.B, -200, 760);
			if (bHeld) { X = HandX - GripX; Y = HandY - GripY; } // the meat hangs in the tongs
			break;
		case InGrab:
		{
			if (!OnGrate()) { break; }
			const double S = Scale();
			const double DX = (In.A - X) / (82 * S), DY = (In.B - Y + 4) / (30 * S);
			if (DX * DX + DY * DY >= 1.25) { break; }
			bHeld = true;
			Heat = 0;
			GripX = HandX - X; GripY = HandY - Y;
			GrabStep = StepIndex; GrabX = In.A; GrabY = In.B;
			Event(EvGrab);
			break;
		}
		case InRelease:
			if (!bHeld) { break; }
			if ((StepIndex - GrabStep) * Dt < 0.25 && std::hypot(In.A - GrabX, In.B - GrabY) < 10) { Flip(false); break; }
			if (OverPlate(HandX, HandY))
			{
				bHeld = false;
				bOnPlate = true;
				StartMove(MoveSlide, 0.4, 671, 378);
				Event(EvServe);
				break;
			}
			DropToGrate();
			break;
		case InSwing:
			if (bHeld) { Flip(true); }
			break;
		case InLost:
			if (bHeld) { DropToGrate(); }
			break;
		default: break;
		}
	}

	void FLogic::OnStep()
	{
		if (Move != MoveNone)
		{
			MoveT += Dt;
			const double P = std::min(1.0, MoveT / MoveD), E = EaseInOut(P);
			X = FromX + (ToX - FromX) * E;
			Y = FromY + (ToY - FromY) * E;
			if (Move == MoveFlip && !bTurned && P >= 0.5) { Top = 1 - Top; bTurned = true; }
			if (P < 1) { return; }
			const EMove Was = Move;
			Move = MoveNone;
			Event(EvLand, Was == MoveFlip ? LandFlip : bOnPlate ? LandPlate : LandDrop);
			if (bOnPlate)
			{
				const int A = Category(Done[0]), B = Category(Done[1]);
				const int G = A == 2 && B == 2 ? 2 : A != 0 && A != 3 && B != 0 && B != 3 ? 1 : 0;
				Finish(G >= 1 ? 1 : 2, G);
				return;
			}
		}
		if (!OnGrate()) { Heat = 0; return; }
		Heat = HeatAt(X, Y) * (0.93 + 0.07 * std::sin((Time() + 1.7) * 6.3));
		Done[1 - Top] += Heat * CookSpeed * Dt;
		Done[Top] += Heat * CookSpeed * 0.05 * Dt; // the face that looks up only gets warm
		if (Done[1 - Top] >= CoalAt)
		{
			Event(EvCoal);
			Finish(2, 0);
		}
	}

	void FLogic::Bot(std::vector<FRYTaskInput>& Out)
	{
		const auto Put = [&Out](int Id, double A, double B)
		{
			FRYTaskInput In;
			In.Id = uint8_t(Id); In.A = int16_t(std::lround(A)); In.B = int16_t(std::lround(B));
			Out.push_back(In);
		};
		++BotWait;
		const int Was = BotPhase;
		switch (BotPhase)
		{
		case 0: // the tongs come to the meat
			Put(InHand, X + 34, Y - 6);
			BotPhase = 1;
			break;
		case 1: // golden below: a click flips it
		case 3: // golden on the other side too: take it
			if (!OnGrate() || OnFire() < 0.82) { break; }
			Put(InGrab, X + 34, Y - 6);
			++BotPhase;
			break;
		case 2:
			if (BotWait < 5) { break; }
			Put(InRelease, GrabX, GrabY);
			BotPhase = 3;
			break;
		case 4: // over to the plate
			if (BotWait <= 48 && BotWait % 6 == 0)
			{
				const double E = EaseInOut(BotWait / 48.0);
				Put(InHand, GrabX + (690 - GrabX) * E, GrabY + (366 - GrabY) * E);
			}
			if (BotWait < 70) { break; }
			Put(InRelease, 690, 366);
			BotPhase = 5;
			break;
		default: break;
		}
		if (BotPhase != Was) { BotWait = 0; }
	}

	// ------------------------------------------------------------------------------------------------ the drawing

	struct FCoal { double U, V, Rad, Ph, Sp, Ash; };
	struct FFlame { double U, V, Ph, W; };
	struct FSpot { double X, Y, Rad; };

	struct FBit
	{
		enum EKind { Smoke, Steam, Spark, Ember, Sizzle, Drop, Flare, Word };
		EKind K = Smoke;
		double X = 0, Y = 0, VX = 0, VY = 0, Life = 1, Max = 1, Ph = 0;
		double Rad = 0, Grey = 0, A = 0, Grow = 0; // smoke, steam
		double S = 0, Floor = 0;                   // grease drop
		double W = 0, H = 0;                       // flare
		std::wstring Text;
		FRYCol Col;
	};

	/** The meat as it is drawn: the rules' meat with lift, tilt and squash */
	struct FMeat
	{
		double X = 232, Y = 302, Lift = 0, LiftV = 0, Rot = 0, Sq = 0, SqV = 0;
		int Top = 0;
		EMove Move = MoveNone;
		double MT = 0, MD = 1, X0 = 0, Y0 = 0, X1 = 0, Y1 = 0, L0 = 0, H = 0, Dir = 1;
		bool bTurned = false;
	};

	struct FTongs { double X = 420, Y = 275, VX = 0, VY = 0, Open = 1; };

	class FView : public FRYTaskView
	{
	public:
		explicit FView(FRYTaskLogic& In);

	protected:
		virtual void OnBegin() override;
		virtual void OnDown(int Button) override;
		virtual void OnUp(int Button, bool bLost) override;
		virtual void OnMove() override;
		virtual void OnEvent(const FRYTaskEvent& E) override;
		virtual void Update(double dt) override;
		virtual void PaintBg(FRYCanvas& g) override;
		virtual void Scene(FRYCanvas& g) override;
		virtual void Hud(FRYCanvas& g) override;
		virtual void Cursor(FRYCanvas& g) override { DrawTongs(g); }

	private:
		static int Whole(double V) { return int(std::floor(V + 0.5)); }
		void SendHand() { Send(InHand, Whole(Tg.X), Whole(Tg.Y)); }
		void Quake(double A, double D) { QuakeA = A; QuakeT = D; Shake(A, D); }
		double MeatScale() const { return L.bOnPlate ? 0.92 : cl(1 + 0.12 * ((Me.Y - 262) / 76), 0.96, 1.14); }
		double Glow() const { return 0.86 + 0.09 * std::sin(t * 7.1) + 0.05 * std::sin(t * 17.3); }
		void BeginMove(EMove Kind, double H);
		void Land(int Kind);

		FBit* Bit(FBit::EKind K, double X, double Y, double Life);
		void Smoke(double X, double Y, double VX, double VY, double Rad, double Grey, double A, double Life, double Grow);
		void FireSpark(double X, double Y, double VX, double VY, double Life);
		void SizzleLine(double X, double Y, double VY, double Life);
		void GreaseDrop(double X, double Y, double VX, double VY, double Floor, double S);
		void FlareUp(double X, double Y, double Life, double W, double H);
		void Word(double X, double Y, const wchar_t* S, double Life, const FRYCol& Col);

		void UpdateMeat(double dt);
		void UpdateCooking(double dt);
		void UpdateEnding(double dt);
		void UpdateBits(double dt);

		void PaintFront(FRYCanvas& h);
		static void QuadPath(FRYCanvas& g);
		static void FlameShape(FRYCanvas& g, double X, double Y, double W, double H, double Sway);
		static void MeatPath(FRYCanvas& g);
		static FRYCol DoneColour(double D, double Shade);
		void DrawHanging(FRYCanvas& g);
		void DrawFire(FRYCanvas& g);
		void DrawPlate(FRYCanvas& g);
		void DrawFlares(FRYCanvas& g);
		void DrawMeat(FRYCanvas& g);
		void DrawBits(FRYCanvas& g);
		void DrawTongs(FRYCanvas& g);
		void DrawGauges(FRYCanvas& g);

		const FLogic& L;
		std::vector<FCoal> Coals;
		std::vector<FFlame> Flames;
		std::vector<FSpot> Spots, Rust;
		std::vector<FBit> Bits;
		FMeat Me;
		FTongs Tg;
		bool bMouse = false;
		struct FTrail { double T, X, Y; };
		std::vector<FTrail> Trail;
		double GreaseT = 0.4, WordT = 1.5, SizzleT = 0.1;
		double QuakeA = 0, QuakeT = 0;
		double EndT = -1, EndAt = 0.7; // seconds since the game was decided; when the card comes
	};

	FView::FView(FRYTaskLogic& In) : FRYTaskView(In), L(static_cast<const FLogic&>(In))
	{
		Title = L"Pişirme";
		Hint = L"Maşayla tut. Tıkla ya da yukarı savur: çevir. Tabağa bırak: bitir.";
		// the concept's own little random row, so the coals lie exactly as approved
		long long Seed = 11;
		const auto Next = [&Seed]() { Seed = (Seed * 16807) % 2147483647; return double(Seed - 1) / 2147483646.0; };
		for (int I = 0; I < 64; ++I)
		{
			FCoal C;
			C.U = 0.03 + Next() * 0.94; C.V = 0.06 + Next() * 0.9; C.Rad = 7 + Next() * 9;
			C.Ph = Next() * 6.28; C.Sp = 1.2 + Next() * 2.6; C.Ash = Next();
			Coals.push_back(C);
		}
		std::stable_sort(Coals.begin(), Coals.end(), [](const FCoal& A, const FCoal& B) { return A.V < B.V; });
		for (int I = 0; I < 13; ++I)
		{
			FFlame F;
			F.U = 0.1 + (I / 12.0) * 0.8 + (Next() - 0.5) * 0.05; F.V = 0.25 + Next() * 0.55; F.Ph = Next() * 6.28; F.W = 8 + Next() * 7;
			Flames.push_back(F);
		}
		std::stable_sort(Flames.begin(), Flames.end(), [](const FFlame& A, const FFlame& B) { return A.V < B.V; });
		for (int I = 0; I < 10; ++I)
		{
			FSpot S;
			S.X = (Next() - 0.5) * 120; S.Y = (Next() - 0.5) * 50; S.Rad = 5 + Next() * 9;
			Spots.push_back(S);
		}
		for (int I = 0; I < 9; ++I)
		{
			FSpot S;
			S.X = 110 + Next() * 380; S.Y = 352 + Next() * 50; S.Rad = 6 + Next() * 16;
			Rust.push_back(S);
		}
	}

	void FView::OnBegin()
	{
		t = 1.7;
		Tg.X = mx; Tg.Y = my;
		Me.X = L.X; Me.Y = L.Y;
	}

	// ---- the hand

	void FView::OnDown(int Button)
	{
		if (Button != 0 || Logic.Outcome != 0) { return; }
		bMouse = true;
		SendHand();
		Send(InGrab, Whole(mx), Whole(my));
		Trail.clear();
		Trail.push_back({Logic.Time(), mx, my});
	}

	void FView::OnMove()
	{
		if (!L.bHeld || !bMouse) { return; }
		const double Now = Logic.Time();
		Trail.push_back({Now, mx, my});
		while (Trail.size() > 2 && Now - Trail.front().T > 0.14) { Trail.erase(Trail.begin()); }
		const double Span = std::max(0.016, Now - Trail.front().T);
		const double Rise = Trail.front().Y - my;
		if (Rise > 48 && Rise / Span > 520)
		{
			SendHand();
			Send(InSwing);
		}
	}

	void FView::OnUp(int Button, bool bLost)
	{
		if (Button != 0) { return; }
		bMouse = false;
		if (!L.bHeld) { return; }
		SendHand();
		if (bLost) { Send(InLost); } else { Send(InRelease, Whole(mx), Whole(my)); }
	}

	// ---- effects

	FBit* FView::Bit(FBit::EKind K, double X, double Y, double Life)
	{
		if (Bits.size() >= 420) { return nullptr; }
		Bits.emplace_back();
		FBit& Q = Bits.back();
		Q.K = K; Q.X = X; Q.Y = Y; Q.Life = Q.Max = Life;
		Q.Ph = Rnd() * 6.28;
		return &Q;
	}
	void FView::Smoke(double X, double Y, double VX, double VY, double Rad, double Grey, double A, double Life, double Grow)
	{
		if (FBit* Q = Bit(FBit::Smoke, X, Y, Life)) { Q->VX = VX; Q->VY = VY; Q->Rad = Rad; Q->Grey = std::floor(Grey); Q->A = A; Q->Grow = Grow; }
	}
	void FView::FireSpark(double X, double Y, double VX, double VY, double Life)
	{
		if (FBit* Q = Bit(FBit::Spark, X, Y, Life)) { Q->VX = VX; Q->VY = VY; }
	}
	void FView::SizzleLine(double X, double Y, double VY, double Life)
	{
		if (FBit* Q = Bit(FBit::Sizzle, X, Y, Life)) { Q->VY = VY; }
	}
	void FView::GreaseDrop(double X, double Y, double VX, double VY, double Floor, double S)
	{
		if (FBit* Q = Bit(FBit::Drop, X, Y, 2)) { Q->VX = VX; Q->VY = VY; Q->Floor = Floor; Q->S = S; }
	}
	void FView::FlareUp(double X, double Y, double Life, double W, double H)
	{
		if (FBit* Q = Bit(FBit::Flare, X, Y, Life)) { Q->W = W; Q->H = H; }
	}
	void FView::Word(double X, double Y, const wchar_t* S, double Life, const FRYCol& Col)
	{
		if (FBit* Q = Bit(FBit::Word, X, Y, Life)) { Q->Text = S; Q->Col = Col; }
	}

	/** The drawn meat starts the same move from where it is seen */
	void FView::BeginMove(EMove Kind, double H)
	{
		Me.Move = Kind; Me.MT = 0; Me.MD = L.MoveD;
		Me.X0 = Me.X; Me.Y0 = Me.Y; Me.X1 = L.ToX; Me.Y1 = L.ToY;
		Me.L0 = Me.Lift; Me.H = H; Me.bTurned = false;
	}

	void FView::OnEvent(const FRYTaskEvent& E)
	{
		switch (E.Id)
		{
		case EvGrab:
			Me.LiftV = 90;
			for (int I = 0; I < 5; ++I) { SizzleLine(Me.X + (Rnd() - 0.5) * 100, Me.Y - 8, -40 - Rnd() * 30, 0.5); }
			Snd(ERYTaskSfx::Click, 0.5, 1.25);
			break;
		case EvFlip:
		{
			BeginMove(MoveFlip, E.A > 0 ? 125 : 95);
			Me.Dir = Rnd() < 0.5 ? -1 : 1;
			const double Y = Me.Y - Me.Lift;
			for (int I = 0; I < 7; ++I)
			{
				GreaseDrop(Me.X + (Rnd() - 0.5) * 100, Y + 6, (Rnd() - 0.5) * 160, -120 - Rnd() * 120, std::min(331.0, Me.Y + 22 + Rnd() * 10), 1.6 + Rnd() * 1.6);
			}
			for (int I = 0; I < 6; ++I) { Smoke(Me.X + (Rnd() - 0.5) * 90, Y, (Rnd() - 0.5) * 30, -50, 10, 210, 0.25, 1.2, 20); }
			Snd(ERYTaskSfx::Pump, 0.3, E.A > 0 ? 1.9 : 1.6);
			break;
		}
		case EvServe: BeginMove(MoveSlide, 38); break;
		case EvDrop: BeginMove(MoveSlide, std::min(40.0, std::hypot(L.ToX - Me.X, L.ToY - Me.Y) * 0.25)); break;
		case EvLand: Land(int(E.A)); break;
		case EvCoal: // not in the concept (there the meat could burn for ever): it goes up in flames and black smoke
			for (int I = 0; I < 14; ++I)
			{
				FlareUp(Me.X + (Rnd() - 0.5) * 130, Me.Y + 8, 0.4 + Rnd() * 0.5, 8 + Rnd() * 7, 30 + Rnd() * 34);
				Smoke(Me.X + (Rnd() - 0.5) * 110, Me.Y - 8, (Rnd() - 0.5) * 60, -70 - Rnd() * 60, 14, 24 + Rnd() * 22, 0.55, 2.2, 26);
				FireSpark(Me.X + (Rnd() - 0.5) * 120, Me.Y, (Rnd() - 0.5) * 300, -140 - Rnd() * 240, 0.5 + Rnd() * 0.5);
			}
			Word(Me.X + 10, Me.Y - 48, L"kömür!", 1.2, "#D2463A");
			Quake(4, 0.25);
			Snd(ERYTaskSfx::Hiss, 0.8, 0.8);
			Snd(ERYTaskSfx::Sizzle, 1.0, 0.7);
			EndT = 0; EndAt = 1.4;
			break;
		default: break;
		}
	}

	void FView::Land(int Kind)
	{
		const bool bFlip = Kind == LandFlip, bPlate = Kind == LandPlate;
		Me.Move = MoveNone;
		Me.X = L.X; Me.Y = L.Y; Me.Top = L.Top;
		Me.Lift = Me.LiftV = 0;
		if (bFlip) { Me.Rot = 0; }
		const double S = MeatScale();
		Me.SqV = bFlip ? 7.5 : bPlate ? 5 : 3.5;
		for (int I = 0, N = bFlip ? 14 : 7; I < N; ++I)
		{
			const double Side = I % 2 ? 1 : -1;
			Smoke(Me.X + Side * (30 + Rnd() * 40) * S, Me.Y + 4, Side * (50 + Rnd() * 90), -10 - Rnd() * 40, 7 + Rnd() * 6,
				bPlate ? 235 : 200, bPlate ? 0.3 : 0.42, 0.9 + Rnd() * 0.6, 26);
		}
		if (bPlate)
		{
			Word(Me.X + 40, Me.Y - 40, L"tak", 0.7, "#E9E2D2");
			Quake(3, 0.15);
			Snd(ERYTaskSfx::Click, 0.7, 0.75);
			Snd(ERYTaskSfx::Thud, 0.45, 1.35);
			EndT = 0; EndAt = 0.7;
			return;
		}
		for (int I = 0; I < (bFlip ? 12 : 5); ++I)
		{
			FireSpark(Me.X + (Rnd() - 0.5) * 110 * S, Me.Y + 6, (Rnd() - 0.5) * 260, -120 - Rnd() * 220, 0.5 + Rnd() * 0.4);
		}
		for (int I = 0; I < 6; ++I) { SizzleLine(Me.X + (Rnd() - 0.5) * 120 * S, Me.Y - 6, -50 - Rnd() * 40, 0.6); }
		Word(Me.X + 50, Me.Y - 40, bFlip ? L"cızzz!" : L"cız", 0.8, "#F2A623");
		Quake(bFlip ? 5 : 2, bFlip ? 0.22 : 0.12);
		Snd(ERYTaskSfx::Sizzle, bFlip ? 1.0 : 0.6, bFlip ? 1.15 : 1.25);
		Snd(ERYTaskSfx::Thud, bFlip ? 0.4 : 0.2, 1.5);
		SizzleT = 0.5;
	}

	// ---- every frame

	void FView::Update(double dt)
	{
		if (QuakeT > 0) { QuakeT -= dt; }
		// the tongs trail the hand on a spring; once the card is up they are put down at the grill's foot
		const bool bRest = HasResult();
		const double AimX = bRest ? 66 : bBot ? L.HandX : mx;
		const double AimY = bRest ? 512 : bBot ? L.HandY : my;
		const double K = bRest ? 60 : 300, C = bRest ? 15 : 26;
		Tg.VX += ((AimX - Tg.X) * K - Tg.VX * C) * dt;
		Tg.VY += ((AimY - Tg.Y) * K - Tg.VY * C) * dt;
		Tg.X += Tg.VX * dt; Tg.Y += Tg.VY * dt;
		Tg.Open += ((L.bHeld || bMouse ? 0 : 1) - Tg.Open) * std::min(1.0, dt * 16);

		UpdateMeat(dt);
		UpdateCooking(dt);
		UpdateEnding(dt);
		UpdateBits(dt);
	}

	void FView::UpdateMeat(double dt)
	{
		if (Me.Move != MoveNone)
		{
			Me.MT += dt;
			const double P = std::min(1.0, Me.MT / Me.MD), E = eio(P);
			Me.X = lp(Me.X0, Me.X1, E); Me.Y = lp(Me.Y0, Me.Y1, E);
			if (Me.Move == MoveSlide)
			{
				Me.Lift = Me.L0 * (1 - E) + std::sin(Pi * P) * Me.H;
				Me.Rot *= 0.85;
			}
			else
			{
				Me.Lift = Me.L0 * (1 - P) + std::sin(Pi * P) * Me.H;
				Me.Rot = std::sin(P * Pi * 2) * 0.2 * Me.Dir;
				if (!Me.bTurned && P >= 0.5) { Me.Top = 1 - Me.Top; Me.bTurned = true; }
				if (Rnd() < dt * 30) { Smoke(Me.X + (Rnd() - 0.5) * 60, Me.Y - Me.Lift + 10, 0, 20, 6, 215, 0.2, 0.6, 14); }
			}
		}
		else if (L.bHeld)
		{
			Me.LiftV += ((24 - Me.Lift) * 240 - Me.LiftV * 20) * dt;
			Me.Lift += Me.LiftV * dt;
			Me.X = Tg.X - L.GripX; Me.Y = Tg.Y - L.GripY;
			Me.Rot += (cl(Tg.VX * 0.0009, -0.28, 0.28) - Me.Rot) * std::min(1.0, dt * 9);
			if (Rnd() < dt * 8 * std::max(L.Done[0], L.Done[1]))
			{
				Smoke(Me.X + (Rnd() - 0.5) * 70, Me.Y - Me.Lift - 4, (Rnd() - 0.5) * 10, -30, 6, 215, 0.18, 1.2, 14);
			}
		}
		else
		{
			Me.Lift = 0;
			Me.Rot *= 0.9;
		}
		Me.SqV += (-Me.Sq * 320 - Me.SqV * 15) * dt;
		Me.Sq += Me.SqV * dt;
	}

	void FView::UpdateCooking(double dt)
	{
		if (L.Heat > 0)
		{
			const double H = L.Heat, Cb = L.OnFire(), S = MeatScale();
			GreaseT -= dt * H * (0.7 + std::min(Cb, 1.2));
			if (GreaseT <= 0)
			{
				GreaseT = 0.22 + Rnd() * 0.45;
				GreaseDrop(Me.X + (Rnd() < 0.5 ? -1 : 1) * (45 + Rnd() * 40) * S, Me.Y + 8, 0, 30, std::min(331.0, Me.Y + 22 + Rnd() * 10), 1.8 + Rnd() * 1.5);
			}
			if (Rnd() < dt * 24 * H)
			{
				const double Side = Rnd() < 0.5 ? -1 : 1;
				SizzleLine(Me.X + Side * (40 + Rnd() * 30) * S, Me.Y - 2 - Rnd() * 10, -40 - Rnd() * 40, 0.45 + Rnd() * 0.3);
			}
			const double Burn = std::max(0.0, Cb - 1.1);
			if (Rnd() < dt * (2 + 5 * H + Burn * 45))
			{
				const bool bDark = Cb > 1.15;
				const double Grey = bDark ? 30 + Rnd() * 25 : 205;
				Smoke(Me.X + (Rnd() - 0.5) * 100 * S, Me.Y - 6, (Rnd() - 0.5) * 14, -(bDark ? 75 : 35) - Rnd() * 25 - Burn * 40,
					bDark ? 12 : 8, Grey, bDark ? 0.5 : 0.2, bDark ? 2.6 : 1.6, bDark ? 22 : 16);
			}
			if (L.Done[L.Top] > 0.3 && Rnd() < dt * 6) { Smoke(Me.X + (Rnd() - 0.5) * 80 * S, Me.Y - 14, 0, -30, 5, 235, 0.16, 1.1, 12); }
			WordT -= dt * H * (1 + Burn * 3);
			if (WordT <= 0)
			{
				WordT = 1.8 + Rnd() * 2;
				Word(Me.X + (Rnd() - 0.5) * 80, Me.Y - 34, Cb > 1.2 ? L"cızz" : L"cız", 0.9, RYRgba(233, 226, 210, 0.9));
			}
			if (Cb > 1.2 && Rnd() < dt * 10) { FlareUp(Me.X + (Rnd() - 0.5) * 110 * S, Me.Y + 6, 0.35, 7 + Rnd() * 5, 18 + Rnd() * 16); }
			SizzleT -= dt;
			if (SizzleT <= 0)
			{
				SizzleT = 0.5 + Rnd() * 0.25;
				Snd(ERYTaskSfx::Sizzle, 0.16 + 0.3 * H * std::min(1.4, 0.3 + Cb), Cb > 1.15 ? 0.8 + Rnd() * 0.1 : 0.95 + Rnd() * 0.15);
			}
		}
		// the fire itself
		if (Rnd() < dt * 5)
		{
			const FPoint Q = GratePoint(0.1 + Rnd() * 0.8, 0.1 + Rnd() * 0.7);
			Smoke(Q.X, Q.Y - 4, (Rnd() - 0.5) * 8, -22 - Rnd() * 12, 14, 170, 0.06, 3.2, 14);
		}
		if (Rnd() < dt * 4)
		{
			const FPoint Q = GratePoint(0.15 + Rnd() * 0.7, 0.2 + Rnd() * 0.6);
			if (FBit* E = Bit(FBit::Ember, Q.X, Q.Y, 1.2 + Rnd() * 1.2)) { E->VX = (Rnd() - 0.5) * 20; E->VY = -40 - Rnd() * 50; }
		}
	}

	void FView::UpdateEnding(double dt)
	{
		if (EndT < 0) { return; }
		EndT += dt;
		if (L.bOnPlate && Rnd() < dt * 7)
		{
			if (FBit* Q = Bit(FBit::Steam, Me.X + (Rnd() - 0.5) * 70, Me.Y - 14, 1.6)) { Q->VY = -26 - Rnd() * 10; Q->Rad = 5; }
		}
		if (EndT > EndAt && !HasResult())
		{
			static const wchar_t* const Names[4] = {L"Çiğ", L"Pişmiş", L"Altın", L"Yanık"};
			const std::wstring Sub = std::wstring(L"1. yüz: ") + Names[Category(L.Done[0])] + L"   ·   2. yüz: " + Names[Category(L.Done[1])];
			if (L.Grade == 2) { ShowResult(L"Mükemmel!", Sub, L"+45 Can", "#F2C14E"); }
			else if (L.Grade == 1) { ShowResult(L"Yenilebilir", Sub, L"+25 Can", "#8CC56E"); }
			else { ShowResult(L"Olmadı", Sub, L"+5 Can", "#D2463A"); }
		}
	}

	void FView::UpdateBits(double dt)
	{
		for (size_t I = Bits.size(); I-- > 0;)
		{
			FBit Q = Bits[I]; // a copy: a landing drop adds more bits
			Q.Life -= dt;
			switch (Q.K)
			{
			case FBit::Drop:
				Q.VY += 700 * dt; Q.X += Q.VX * dt; Q.Y += Q.VY * dt; Q.VX *= 1 - dt * 2;
				if (Q.VY > 0 && Q.Y >= Q.Floor)
				{
					Q.Life = 0;
					for (int J = 0; J < 5; ++J) { FireSpark(Q.X, Q.Y, (Rnd() - 0.5) * 140, -90 - Rnd() * 170, 0.35 + Rnd() * 0.35); }
					FlareUp(Q.X, Q.Y + 4, 0.32, 6 + Rnd() * 5, 22 + Rnd() * 18);
					Smoke(Q.X, Q.Y - 6, 0, -30, 6, 120, 0.22, 1.1, 14);
					if (Rnd() < 0.35) { Snd(ERYTaskSfx::Hiss, 0.12, 1.5 + Rnd() * 0.4); }
				}
				break;
			case FBit::Spark:
				Q.VY += 520 * dt; Q.VX *= 1 - dt * 1.5; Q.X += Q.VX * dt; Q.Y += Q.VY * dt;
				break;
			case FBit::Smoke:
			case FBit::Steam:
				Q.X += (Q.VX + std::sin(t * 1.7 + Q.Ph) * 9) * dt; Q.Y += Q.VY * dt; Q.VY *= 1 - 0.25 * dt;
				Q.Rad += (Q.K == FBit::Steam ? 8 : Q.Grow) * dt;
				break;
			case FBit::Ember:
				Q.X += (Q.VX + std::sin(t * 4 + Q.Ph) * 18) * dt; Q.Y += Q.VY * dt; Q.VY *= 1 - 0.5 * dt;
				break;
			case FBit::Sizzle: Q.Y += Q.VY * dt; break;
			case FBit::Word: Q.Y -= 26 * dt; break;
			default: break;
			}
			if (Q.Life <= 0) { Bits.erase(Bits.begin() + std::ptrdiff_t(I)); }
			else { Bits[I] = Q; }
		}
	}

	// ---- still pictures

	void FView::PaintBg(FRYCanvas& g)
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		// the brick wall
		g.fillStyle = lg(0, 80, 0, 470, {{0, "#2B2420"}, {1, "#1D1815"}});
		g.fillRect(0, 0, 800, 480);
		for (int Row = 0; 92 + Row * 26 < 470; ++Row)
		{
			const double Y = 92 + Row * 26;
			ln(g, 0, Y, 800, Y, 2, RYRgba(0, 0, 0, 0.25));
			ln(g, 0, Y + 2, 800, Y + 2, 2, RYRgba(255, 220, 180, 0.035));
			for (double X = 6 + (Row % 2) * 28; X < 800; X += 56) { ln(g, X, Y, X, Y + 26, 2, RYRgba(0, 0, 0, 0.25)); }
		}
		for (int I = 0; I < 14; ++I)
		{
			g.fillStyle = RYRgba(0, 0, 0, 0.06 + (I % 3) * 0.03);
			el(g, 40 + I * 57, 140 + ((I * 97) % 280), 30 + (I % 4) * 10, 14 + (I % 3) * 6);
			g.fill();
		}
		// the barred window
		g.fillStyle = "#0E1622";
		rr(g, 92, 98, 120, 70, 6);
		g.fill();
		g.fillStyle = lg(0, 100, 0, 166, {{0, "#2A4664"}, {1, "#16273A"}});
		g.fillRect(98, 104, 108, 58);
		g.fillStyle = RYRgba(233, 226, 210, 0.7);
		el(g, 180, 120, 5, 5);
		g.fill();
		g.fillStyle = "#3B3F44";
		for (int I = 0; I < 6; ++I) { g.fillRect(104 + I * 18, 104, 4, 58); }
		g.strokeStyle = "#555B61";
		g.lineWidth = 4;
		rr(g, 94, 100, 116, 66, 5);
		g.stroke();
		ln(g, 560, 104, 752, 104, 5, "#3A3F44");
		// the floor
		g.fillStyle = lg(0, 466, 0, 540, {{0, "#2C2622"}, {1, "#171310"}});
		g.fillRect(0, 466, 800, 94);
		for (const double Y : {482.0, 502.0, 528.0}) { ln(g, 0, Y, 800, Y, 1.5, RYRgba(0, 0, 0, 0.3)); }
		for (int I = -6; I <= 6; ++I) { ln(g, 400 + I * 70, 466, 400 + I * 110, 545, 1.5, RYRgba(0, 0, 0, 0.3)); }
		ln(g, 0, 467, 800, 467, 3, RYRgba(255, 230, 200, 0.05));
		g.fillStyle = RYRgba(0, 0, 0, 0.45);
		el(g, 300, 520, 240, 15);
		g.fill();
		g.fillStyle = RYRgba(0, 0, 0, 0.4);
		el(g, 672, 524, 96, 10);
		g.fill();
		// the grill's legs
		for (const double X : {158.0, 442.0})
		{
			for (const double S : {-1.0, 1.0})
			{
				ln(g, X + S * 34, 518, X - S * 12, 400, 8, "#2C2F32");
				ln(g, X + S * 34 - 2, 516, X - S * 12 - 2, 402, 2, "#5A5F63");
			}
			g.fillStyle = "#2C2F32";
			g.fillRect(X - 40, 514, 22, 6);
			g.fillRect(X + 18, 514, 22, 6);
			g.fillStyle = "#4A4E52";
			el(g, X, 460, 4, 4);
			g.fill();
		}
		// the open lid
		const auto Lid = [&g](bool bClose)
		{
			g.beginPath();
			g.moveTo(118, 264); g.lineTo(124, 172); g.quadraticCurveTo(128, 150, 152, 148); g.lineTo(448, 148);
			g.quadraticCurveTo(472, 150, 476, 172); g.lineTo(482, 264);
			if (bClose) { g.closePath(); }
		};
		g.fillStyle = lg(0, 150, 0, 262, {{0, "#26221F"}, {1, "#3A3430"}});
		Lid(true);
		g.fill();
		g.save();
		g.clip();
		for (int I = 0; I < 26; ++I)
		{
			const double X = 130 + I * 13.5;
			g.strokeStyle = RYRgba(0, 0, 0, 0.12 + (I % 4) * 0.05);
			g.lineWidth = 3 + (I % 3) * 2;
			g.beginPath();
			g.moveTo(X, 150);
			g.bezierCurveTo(X + 4, 190, X - 3, 220, X + 2, 264);
			g.stroke();
		}
		g.fillStyle = rg(300, 250, 10, 200, {{0, RYRgba(232, 93, 36, 0.18)}, {1, RYRgba(232, 93, 36, 0)}});
		g.fillRect(100, 140, 400, 130);
		g.restore();
		g.strokeStyle = "#6E7478";
		g.lineWidth = 6;
		Lid(false);
		g.stroke();
		g.strokeStyle = "#A9B0B4";
		g.lineWidth = 1.5;
		g.beginPath();
		g.moveTo(124, 172); g.quadraticCurveTo(128, 150, 152, 148); g.lineTo(448, 148);
		g.stroke();
		g.fillStyle = RYRgba(160, 82, 45, 0.55);
		el(g, 410, 158, 18, 6);
		g.fill();
		el(g, 190, 152, 10, 4);
		g.fill();
		for (const double X : {134.0, 466.0})
		{
			g.fillStyle = "#4C5054";
			rr(g, X - 8, 252, 16, 16, 3);
			g.fill();
			g.fillStyle = "#7B8185";
			el(g, X, 260, 3, 3);
			g.fill();
		}
		// the crate the plate stands on
		g.fillStyle = lg(0, 396, 0, 522, {{0, "#7E5A3A"}, {1, "#5A3D27"}});
		g.fillRect(590, 396, 162, 126);
		for (int I = 0; I < 4; ++I)
		{
			const double Y = 396 + I * 31.5;
			g.fillStyle = RYRgba(0, 0, 0, 0.3);
			g.fillRect(590, Y + 29, 162, 3);
			g.strokeStyle = RYRgba(40, 25, 15, 0.35);
			g.lineWidth = 1;
			for (int J = 0; J < 3; ++J)
			{
				g.beginPath();
				g.moveTo(600, Y + 8 + J * 7);
				g.bezierCurveTo(650, Y + 5 + J * 7, 700, Y + 12 + J * 7, 744, Y + 8 + J * 7);
				g.stroke();
			}
		}
		g.fillStyle = "#4A3220";
		g.fillRect(590, 396, 13, 126);
		g.fillRect(739, 396, 13, 126);
		g.fillStyle = "#8F949A";
		for (int I = 0; I < 4; ++I)
		{
			for (const double X : {596.0, 746.0}) { el(g, X, 410 + I * 31.5, 2, 2); g.fill(); }
		}
		g.fillStyle = "#9C7250";
		g.beginPath();
		g.moveTo(600, 356); g.lineTo(742, 356); g.lineTo(752, 396); g.lineTo(590, 396);
		g.closePath();
		g.fill();
		for (int I = 1; I < 5; ++I) { ln(g, 600 + I * 28.4, 356, 590 + I * 32.4, 396, 1.5, RYRgba(60, 40, 25, 0.5)); }
		ln(g, 590, 396, 752, 396, 2, "#C49A72");
		g.fillStyle = RYRgba(0, 0, 0, 0.22);
		el(g, 640, 372, 14, 5, 0.2);
		g.fill();
	}

	/** The grill's body, in front of the fire */
	void FView::PaintFront(FRYCanvas& h)
	{
		h.lineCap = ERYCap::Butt;
		h.lineJoin = ERYJoin::Miter;
		FRYPath Body;
		Body.moveTo(95, 338); Body.lineTo(505, 338); Body.quadraticCurveTo(518, 380, 486, 414); Body.lineTo(114, 414);
		Body.quadraticCurveTo(82, 380, 95, 338); Body.closePath();
		h.fillStyle = lg(0, 338, 0, 414, {{0, "#8C9398"}, {0.35, "#646B70"}, {1, "#2E3235"}});
		h.fill(Body);
		h.save();
		h.clip(Body);
		h.fillStyle = lg(90, 0, 510, 0, {{0, RYRgba(0, 0, 0, 0.45)}, {0.18, RYRgba(0, 0, 0, 0)}, {0.75, RYRgba(255, 255, 255, 0.05)}, {1, RYRgba(0, 0, 0, 0.5)}});
		h.fillRect(80, 330, 440, 90);
		for (const FSpot& S : Rust)
		{
			h.fillStyle = rg(S.X, S.Y, 0, S.Rad, {{0, RYRgba(74, 38, 22, 0.8)}, {0.55, RYRgba(120, 66, 40, 0.5)}, {1, RYRgba(130, 74, 46, 0)}});
			el(h, S.X, S.Y, S.Rad * 1.6, S.Rad * 0.7);
			h.fill();
			h.strokeStyle = RYRgba(96, 50, 30, 0.4);
			h.lineWidth = 2;
			h.beginPath();
			h.moveTo(S.X - S.Rad * 0.4, S.Y); h.lineTo(S.X - S.Rad * 0.4, S.Y + S.Rad * 1.6);
			h.moveTo(S.X + S.Rad * 0.5, S.Y); h.lineTo(S.X + S.Rad * 0.5, S.Y + S.Rad * 1.1);
			h.stroke();
		}
		for (const double U : {0.17, 0.83})
		{
			const double X = 95 + 410 * U, B = U < 0.5 ? -6 : 6, F = U < 0.5 ? 4 : -4;
			h.strokeStyle = "#3E4347";
			h.lineWidth = 9;
			h.beginPath();
			h.moveTo(X, 336); h.quadraticCurveTo(X + B, 380, X + F, 416);
			h.stroke();
			h.strokeStyle = RYRgba(200, 206, 210, 0.35);
			h.lineWidth = 2;
			h.beginPath();
			h.moveTo(X - 3, 338); h.quadraticCurveTo(X - 3 + B, 380, X + 1 + F, 414);
			h.stroke();
		}
		h.fillStyle = RYRgba(0, 0, 0, 0.25);
		for (int I = 0; I < 40; ++I)
		{
			el(h, 100 + ((I * 53) % 400), 345 + ((I * 29) % 65), 1 + (I % 3), 1 + (I % 3));
			h.fill();
		}
		h.fillStyle = "#1A0E0A";
		for (int I = 0; I < 3; ++I) { rr(h, 250 + I * 39, 368, 22, 8, 4); h.fill(); }
		h.restore();
		h.lineCap = ERYCap::Round;
		ln(h, 95, 338, 505, 338, 6, "#A3AAAE");
		ln(h, 100, 336, 500, 336, 1.6, "#DCE1E4");
		h.strokeStyle = RYRgba(0, 0, 0, 0.5);
		h.lineWidth = 2;
		h.stroke(Body);
	}

	// ---- the moving picture

	void FView::QuadPath(FRYCanvas& g)
	{
		const FPoint A = GratePoint(0, 0), B = GratePoint(1, 0), C = GratePoint(1, 1), D = GratePoint(0, 1);
		g.beginPath();
		g.moveTo(A.X, A.Y); g.lineTo(B.X, B.Y); g.lineTo(C.X, C.Y); g.lineTo(D.X, D.Y);
		g.closePath();
	}

	void FView::FlameShape(FRYCanvas& g, double X, double Y, double W, double H, double Sway)
	{
		g.beginPath();
		g.moveTo(X - W, Y);
		g.bezierCurveTo(X - W, Y - H * 0.45, X + Sway - W * 0.35, Y - H * 0.7, X + Sway * 1.6, Y - H);
		g.bezierCurveTo(X + Sway + W * 0.35, Y - H * 0.7, X + W, Y - H * 0.45, X + W, Y);
		g.quadraticCurveTo(X, Y + W * 0.5, X - W, Y);
		g.closePath();
	}

	void FView::DrawHanging(FRYCanvas& g)
	{
		const double Sh = QuakeT > 0 ? QuakeA * 0.01 : 0;
		const double At[3][2] = {{590, 70}, {640, 84}, {702, 60}};
		for (int K = 0; K < 3; ++K)
		{
			const double Len = At[K][1];
			g.save();
			g.translate(At[K][0], 104);
			g.rotate(std::sin(t * 1.3 + K * 1.7) * 0.035 + std::sin(t * 31) * Sh);
			g.strokeStyle = "#7A8085";
			g.lineWidth = 2;
			g.beginPath();
			g.arc(0, 6, 5, Pi, 0.2);
			g.stroke();
			if (K == 0) // a ladle
			{
				ln(g, 0, 10, 0, Len, 5, "#6B4A30");
				g.fillStyle = "#5E6468";
				el(g, 0, Len + 10, 14, 11);
				g.fill();
				g.fillStyle = "#2E3235";
				el(g, 0, Len + 8, 10, 7);
				g.fill();
			}
			else if (K == 1) // a spatula
			{
				ln(g, 0, 10, 0, Len, 5, "#6B4A30");
				g.fillStyle = "#8A9196";
				rr(g, -11, Len - 2, 22, 30, 4);
				g.fill();
				g.fillStyle = RYRgba(0, 0, 0, 0.3);
				for (int I = 0; I < 3; ++I) { g.fillRect(-6 + I * 5, Len + 4, 2, 20); }
			}
			else // a pan
			{
				ln(g, 0, 10, 0, Len, 6, "#3A3F44");
				g.fillStyle = "#30353A";
				el(g, 0, Len + 26, 28, 26);
				g.fill();
				g.strokeStyle = "#596066";
				g.lineWidth = 3;
				g.stroke();
				g.fillStyle = RYRgba(232, 93, 36, 0.12);
				el(g, -8, Len + 22, 12, 16);
				g.fill();
			}
			g.restore();
		}
	}

	void FView::DrawFire(FRYCanvas& g)
	{
		const double Fl = Glow();
		g.save();
		QuadPath(g);
		g.fillStyle = lg(0, 262, 0, 340, {{0, "#0C0705"}, {1, "#1F100A"}});
		g.fill();
		g.clip();
		g.fillStyle = rg(300, 305, 10, 220, {{0, RYRgba(232, 93, 36, 0.45 * Fl)}, {1, RYRgba(120, 30, 10, 0)}});
		g.fillRect(90, 255, 420, 90);
		for (const FCoal& C : Coals)
		{
			const FPoint P = GratePoint(C.U, C.V);
			const double Y = P.Y + 5;
			const double Gl = cl((0.55 + 0.45 * std::sin(t * C.Sp + C.Ph)) * HeatUV(C.U, C.V) * Fl, 0, 1);
			const double Rad = C.Rad * (0.88 + 0.2 * C.V);
			g.fillStyle = "#1F110C";
			el(g, P.X, Y, Rad, Rad * 0.62);
			g.fill();
			FRYPaint Hot = FRYCanvas::createRadialGradient(P.X, Y - Rad * 0.1, 0, P.X, Y, Rad);
			Hot.addColorStop(0, RYRgba(255, 218, 125, Gl));
			Hot.addColorStop(0.45, RYRgba(242, 118, 38, Gl * 0.85));
			Hot.addColorStop(1, RYRgba(90, 25, 10, Gl * 0.2));
			g.fillStyle = Hot;
			el(g, P.X, Y, Rad * 0.9, Rad * 0.55);
			g.fill();
			g.strokeStyle = RYRgba(25, 10, 6, 0.75);
			g.lineWidth = 1.4;
			g.beginPath();
			g.moveTo(P.X - Rad * 0.6, Y - Rad * 0.08); g.lineTo(P.X - Rad * 0.1, Y + Rad * 0.16); g.lineTo(P.X + Rad * 0.5, Y - Rad * 0.14);
			g.stroke();
			if (C.Ash > 0.6)
			{
				g.fillStyle = RYRgba(200, 190, 180, 0.4 * (1 - Gl));
				el(g, P.X - Rad * 0.2, Y - Rad * 0.25, Rad * 0.4, Rad * 0.18);
				g.fill();
			}
		}
		g.restore();

		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		for (const FFlame& F : Flames)
		{
			const FPoint P = GratePoint(F.U, F.V);
			const double Hu = HeatUV(F.U, F.V);
			for (int J = 0; J < 3; ++J)
			{
				const double Ph = F.Ph + J * 2.1, OX = (J - 1) * F.W * 0.75, Kk = J == 1 ? 1 : 0.62;
				const double H = (26 + 46 * Hu) * Kk * (0.7 + 0.22 * std::sin(t * 8.5 + Ph) + 0.1 * std::sin(t * 21 + Ph * 2));
				const double Sw = std::sin(t * 5 + Ph) * 5 + std::sin(t * 13 + Ph) * 2;
				const double W = F.W * 0.72 * Kk, Y0 = P.Y + 5;
				g.fillStyle = lg(0, Y0 + 3, 0, Y0 - H, {{0, RYRgba(232, 93, 36, 0.05)}, {0.18, RYRgba(255, 190, 80, 0.5)}, {0.5, RYRgba(242, 130, 35, 0.42)}, {1, RYRgba(200, 50, 20, 0)}});
				FlameShape(g, P.X + OX, Y0, W, H, Sw);
				g.fill();
				g.fillStyle = lg(0, Y0 + 2, 0, Y0 - H * 0.55, {{0, RYRgba(255, 240, 190, 0)}, {0.3, RYRgba(255, 236, 170, 0.45)}, {1, RYRgba(255, 200, 90, 0)}});
				FlameShape(g, P.X + OX, Y0, W * 0.5, H * 0.55, Sw * 0.5);
				g.fill();
			}
		}
		g.restore();

		// the grate: bars glow where the fire is hot
		for (int I = 0; I <= 24; ++I)
		{
			const double U = 0.02 + I * 0.96 / 24;
			const FPoint A = GratePoint(U, 0.02), B = GratePoint(U, 0.98);
			const double Hu = HeatUV(U, 0.55);
			ln(g, A.X, A.Y, B.X, B.Y, 3.6, "#1E1F21");
			ln(g, A.X - 0.8, A.Y, B.X - 0.8, B.Y, 1.2, RYRgba(std::floor(120 + 120 * Hu * Fl), std::floor(110 - 30 * Hu), std::floor(100 - 50 * Hu), 0.9));
		}
		for (const double V : {0.05, 0.5, 0.95})
		{
			const FPoint A = GratePoint(0, V), B = GratePoint(1, V);
			ln(g, A.X, A.Y, B.X, B.Y, 4, "#26282A");
			ln(g, A.X, A.Y - 1.5, B.X, B.Y - 1.5, 1, RYRgba(170, 140, 120, 0.6));
		}
		QuadPath(g);
		g.strokeStyle = "#7C8286";
		g.lineWidth = 5;
		g.stroke();
		const FPoint A = GratePoint(0, 0), B = GratePoint(1, 0);
		ln(g, A.X, A.Y - 2, B.X, B.Y - 2, 1.2, RYRgba(220, 225, 228, 0.5));
	}

	void FView::MeatPath(FRYCanvas& g)
	{
		g.beginPath();
		g.moveTo(-70, 0);
		g.bezierCurveTo(-72, -30, -38, -42, 0, -38);
		g.bezierCurveTo(34, -35, 60, -22, 78, -8);
		g.bezierCurveTo(85, -3, 85, 5, 78, 8);
		g.bezierCurveTo(56, 22, 24, 38, -10, 38);
		g.bezierCurveTo(-46, 38, -68, 26, -70, 0);
		g.closePath();
	}

	/** Raw pink, pale, golden, brown, coal */
	FRYCol FView::DoneColour(double D, double Shade)
	{
		static const double St[7][4] = {{0, 242, 146, 128}, {0.4, 238, 204, 176}, {0.7, 228, 168, 84}, {0.9, 204, 128, 58}, {1.05, 158, 90, 42}, {1.25, 70, 42, 26}, {1.6, 26, 19, 16}};
		int I = 0;
		while (I < 5 && D > St[I + 1][0]) { ++I; }
		const double* A = St[I];
		const double* B = St[I + 1];
		const double K = cl((D - A[0]) / (B[0] - A[0]), 0, 1);
		return RYRgba(std::floor((A[1] + (B[1] - A[1]) * K) * Shade), std::floor((A[2] + (B[2] - A[2]) * K) * Shade), std::floor((A[3] + (B[3] - A[3]) * K) * Shade));
	}

	void FView::DrawMeat(FRYCanvas& g)
	{
		const double S = MeatScale();
		const double Sy = Me.Move == MoveFlip ? std::fabs(std::cos(Pi * std::min(1.0, Me.MT / Me.MD))) : 1;
		const double Band = 1 - Sy;
		g.fillStyle = RYRgba(0, 0, 0, 0.5 / (1 + Me.Lift * 0.03));
		el(g, Me.X + 4, Me.Y + 10, 72 * S * (1 + Me.Lift * 0.006), 17 * S * (1 + Me.Lift * 0.004));
		g.fill();
		g.save();
		g.translate(Me.X, Me.Y - Me.Lift);
		g.rotate(Me.Rot);
		g.scale(S * (1 + Me.Sq * 0.55), S * std::max(0.3, 1 - Me.Sq));
		const double Ct = L.Done[Me.Top], Cb = L.Done[1 - Me.Top];
		const double Thick = 13 + Band * 20, Fy = 0.5 * std::max(0.03, Sy);
		// the side, slice by slice: cooked from below and from above
		const int N = 7;
		for (int K = N; K >= 1; --K)
		{
			const double H = 1 - double(K) / N;
			const double D = std::max(Cb * cl(1 - H / (0.12 + 0.42 * std::min(Cb, 1.3)), 0, 1), Ct * cl(1 - (1 - H) / (0.12 + 0.42 * std::min(Ct, 1.3)), 0, 1));
			g.save();
			g.translate(0, Thick * K / N);
			g.scale(1, Fy);
			MeatPath(g);
			g.fillStyle = DoneColour(D, 0.8 - 0.05 * (double(K) / N));
			g.fill();
			g.restore();
		}
		if (L.Heat > 0 && Cb > 1.12) // the edge burns
		{
			g.save();
			g.globalCompositeOperation = ERYComp::Lighter;
			g.translate(0, Thick);
			g.scale(1, Fy);
			MeatPath(g);
			g.strokeStyle = RYRgba(255, std::floor(110 + 60 * std::sin(t * 15)), 30, cl((Cb - 1.12) * 2.2, 0, 0.8));
			g.lineWidth = 6;
			g.stroke();
			g.restore();
		}
		g.save();
		g.scale(1, Fy);
		MeatPath(g);
		g.save();
		g.clip();
		g.fillStyle = DoneColour(Ct, 1);
		g.fillRect(-95, -50, 190, 100);
		FRYPaint Round = FRYCanvas::createRadialGradient(-12, -10, 4, 0, 0, 85);
		Round.addColorStop(0, RYRgba(255, 255, 255, 0.14));
		Round.addColorStop(1, RYRgba(0, 0, 0, 0.16));
		g.fillStyle = Round;
		g.fillRect(-95, -50, 190, 100);
		const double Raw = cl(1 - Ct / 0.55, 0, 1);
		g.lineWidth = 3;
		for (int I = -3; I <= 3; ++I)
		{
			g.beginPath();
			g.moveTo(I * 19 - 8, -42);
			g.quadraticCurveTo(I * 19 + 12, 0, I * 19 - 6, 42);
			g.strokeStyle = RYRgba(255, 246, 236, 0.42 * Raw);
			g.stroke();
			g.strokeStyle = RYRgba(110, 62, 28, 0.22 * (1 - Raw));
			g.stroke();
		}
		if (Ct > 0.3)
		{
			MeatPath(g);
			g.lineWidth = 8 + Ct * 12;
			g.strokeStyle = RYRgba(92, 46, 18, cl((Ct - 0.3) * 0.65, 0, 0.6));
			g.stroke();
		}
		const double Mark = cl((Ct - 0.12) * 1.35, 0, 0.88);
		if (Mark > 0) // the grate's marks, the other way round on the second face
		{
			const double Dir = Me.Top == 0 ? 1 : -1;
			g.lineCap = ERYCap::Round;
			for (int I = -2; I <= 2; ++I)
			{
				ln(g, I * 30 - 22 * Dir, -40, I * 30 + 22 * Dir, 40, 8, RYRgba(40, 20, 8, Mark));
				ln(g, I * 30 - 22 * Dir + 5, -40, I * 30 + 22 * Dir + 5, 40, 2, RYRgba(255, 190, 110, Mark * 0.25));
			}
		}
		if (Ct > 0.95) // charred spots spread
		{
			g.fillStyle = RYRgba(18, 12, 9, 0.9);
			for (const FSpot& Sp : Spots)
			{
				const double Rad = Sp.Rad * cl((Ct - 0.95) * 2.6, 0, 1.7);
				if (Rad > 0.5) { el(g, Sp.X, Sp.Y, Rad * 1.3, Rad); g.fill(); }
			}
		}
		if (Ct < 0.6)
		{
			g.fillStyle = RYRgba(255, 255, 255, (0.6 - Ct) * 0.6);
			el(g, -22, -16, 28, 7, -0.15);
			g.fill();
			el(g, 26, -14, 10, 4, -0.1);
			g.fill();
		}
		else if (Ct < 1.1)
		{
			g.fillStyle = RYRgba(255, 214, 140, 0.22);
			el(g, -18, -16, 30, 8, -0.15);
			g.fill();
		}
		g.restore();
		MeatPath(g);
		g.lineWidth = 2.5;
		g.strokeStyle = RYRgba(60, 25, 15, 0.55);
		g.stroke();
		g.restore();
		g.restore();
	}

	void FView::DrawPlate(FRYCanvas& g)
	{
		g.fillStyle = RYRgba(0, 0, 0, 0.3);
		el(g, 674, 384, 80, 22);
		g.fill();
		g.fillStyle = lg(0, 352, 0, 402, {{0, "#D3D8DB"}, {1, "#7E8589"}});
		el(g, 671, 376, 78, 25);
		g.fill();
		g.fillStyle = lg(0, 360, 0, 392, {{0, "#8E9599"}, {1, "#BCC2C5"}});
		el(g, 671, 377, 60, 17);
		g.fill();
		g.strokeStyle = RYRgba(255, 255, 255, 0.55);
		g.lineWidth = 2;
		g.beginPath();
		g.ellipse(671, 376, 77, 24, 0, Pi * 1.1, Pi * 1.75);
		g.stroke();
		g.strokeStyle = RYRgba(60, 64, 68, 0.5);
		g.lineWidth = 1.5;
		g.beginPath();
		g.arc(700, 382, 7, 3.6, 5);
		g.stroke();
		g.beginPath();
		g.arc(645, 372, 5, 0.3, 1.8);
		g.stroke();
		if (L.bHeld && OverPlate(Tg.X, Tg.Y))
		{
			g.strokeStyle = RYRgba(242, 193, 78, 0.5 + 0.3 * std::sin(t * 10));
			g.lineWidth = 3;
			el(g, 671, 376, 84, 29);
			g.stroke();
		}
	}

	void FView::DrawFlares(FRYCanvas& g)
	{
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		for (const FBit& Q : Bits)
		{
			if (Q.K != FBit::Flare) { continue; }
			const double A = cl(Q.Life / Q.Max, 0, 1), H = Q.H * (0.4 + 0.6 * std::sin(A * Pi));
			g.fillStyle = lg(0, Q.Y, 0, Q.Y - H, {{0, RYRgba(255, 240, 170, A)}, {0.5, RYRgba(242, 140, 35, A * 0.7)}, {1, RYRgba(232, 93, 36, 0)}});
			FlameShape(g, Q.X, Q.Y, Q.W, H, std::sin(t * 20 + Q.X) * 3);
			g.fill();
		}
		g.restore();
	}

	void FView::DrawBits(FRYCanvas& g)
	{
		for (const FBit& Q : Bits)
		{
			if (Q.K != FBit::Smoke && Q.K != FBit::Steam) { continue; }
			const bool bSteam = Q.K == FBit::Steam;
			const double C = bSteam ? 245 : Q.Grey;
			const double Al = (bSteam ? 0.22 : Q.A) * std::min(1.0, (Q.Max - Q.Life) * 5) * cl(Q.Life / Q.Max, 0, 1);
			g.fillStyle = rg(Q.X, Q.Y, 0, Q.Rad, {{0, RYRgba(C, C, C, Al)}, {1, RYRgba(C, C, C, 0)}});
			el(g, Q.X, Q.Y, Q.Rad, Q.Rad);
			g.fill();
		}
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		for (const FBit& Q : Bits)
		{
			const double A = cl(Q.Life / Q.Max, 0, 1);
			if (Q.K == FBit::Spark)
			{
				ln(g, Q.X, Q.Y, Q.X - Q.VX * 0.03, Q.Y - Q.VY * 0.03, 2, RYRgba(255, std::floor(140 + 100 * A), std::floor(60 * A), A));
			}
			else if (Q.K == FBit::Ember)
			{
				g.fillStyle = RYRgba(255, 170, 70, A * 0.9);
				el(g, Q.X, Q.Y, 1.6, 1.6);
				g.fill();
				g.fillStyle = RYRgba(255, 120, 40, A * 0.25);
				el(g, Q.X, Q.Y, 4, 4);
				g.fill();
			}
		}
		g.restore();
		for (const FBit& Q : Bits)
		{
			const double A = cl(Q.Life / Q.Max, 0, 1);
			if (Q.K == FBit::Drop)
			{
				g.fillStyle = RYRgba(255, 214, 130, 0.9);
				el(g, Q.X, Q.Y, Q.S, Q.S * 1.6);
				g.fill();
				g.fillStyle = RYRgba(255, 255, 255, 0.8);
				el(g, Q.X - Q.S * 0.3, Q.Y - Q.S * 0.5, Q.S * 0.35, Q.S * 0.35);
				g.fill();
			}
			else if (Q.K == FBit::Sizzle)
			{
				g.strokeStyle = RYRgba(240, 235, 225, A * 0.7);
				g.lineWidth = 1.4;
				g.beginPath();
				for (int J = 0; J <= 6; ++J)
				{
					const double Y = Q.Y - J * 2.2, X = Q.X + std::sin(J * 1.3 + Q.Ph + t * 12) * 2.2;
					if (J == 0) { g.moveTo(X, Y); } else { g.lineTo(X, Y); }
				}
				g.stroke();
			}
			else if (Q.K == FBit::Word)
			{
				const double S = 1 + (1 - A) * 0.4;
				g.save();
				g.translate(Q.X, Q.Y);
				g.scale(S, S);
				g.transform(1, 0, -0.21, 1, 0, 0); // the canvas has no italic letters: lean them
				g.font(15);
				g.textAlign = ERYAlign::Center;
				g.fillStyle = RYRgba(0, 0, 0, A * 0.5);
				g.fillText(Q.Text, 1, 1);
				g.globalAlpha = A;
				g.fillStyle = Q.Col;
				g.fillText(Q.Text, 0, 0);
				g.restore();
			}
		}
	}

	void FView::DrawTongs(FRYCanvas& g)
	{
		const double X = Tg.X, Y = Tg.Y - (L.bHeld ? Me.Lift : 0);
		const double An = -0.95 + cl(Tg.VX * 0.0005, -0.25, 0.25) + cl(Tg.VY * 0.0003, -0.15, 0.15);
		const double CX = std::cos(An), CY = std::sin(An), HX = X + CX * 250, HY = Y + CY * 250;
		const double NX = -CY, NY = CX, Op = 5 + Tg.Open * 18;
		g.save();
		g.lineJoin = ERYJoin::Miter;
		g.lineCap = ERYCap::Round;
		ln(g, X + 10, Y + 16, HX + 10, HY + 16, 8, RYRgba(0, 0, 0, 0.25));
		for (const double S : {-1.0, 1.0})
		{
			const double JX = X + NX * S * Op * 0.5, JY = Y + NY * S * Op * 0.5;
			const double QX = (JX + HX) / 2 + NX * S * (Op * 0.7 + 7), QY = (JY + HY) / 2 + NY * S * (Op * 0.7 + 7);
			const double BX = HX + NX * S * 3, BY = HY + NY * S * 3;
			const auto Arm = [&](double Off, double Width, const char* Col)
			{
				g.strokeStyle = Col;
				g.lineWidth = Width;
				g.beginPath();
				g.moveTo(BX - NX * Off, BY - NY * Off);
				g.quadraticCurveTo(QX - NX * Off, QY - NY * Off, JX - NX * Off, JY - NY * Off);
				g.stroke();
			};
			Arm(0, 7.5, "#33383B");
			Arm(0, 5, "#9AA3A8");
			Arm(1.4, 1.4, "#E2E7EA");
			// the teeth
			g.strokeStyle = "#5E5E5E";
			g.lineWidth = 3;
			g.beginPath();
			for (int I = 0; I <= 5; ++I)
			{
				const double D = I * 3.4, Bite = I % 2 ? 3 : 0;
				const double PX = JX + CX * D - NX * S * Bite, PY = JY + CY * D - NY * S * Bite;
				if (I == 0) { g.moveTo(PX, PY); } else { g.lineTo(PX, PY); }
			}
			g.stroke();
			// the grip
			const double GX = HX - CX * 90 + NX * S * (Op * 0.25 + 4), GY = HY - CY * 90 + NY * S * (Op * 0.25 + 4);
			ln(g, GX, GY, BX - CX * 6, BY - CY * 6, 10, "#2A1E17");
			for (int I = 1; I < 8; ++I)
			{
				const double PX = lp(GX, BX - CX * 6, I / 8.0), PY = lp(GY, BY - CY * 6, I / 8.0);
				ln(g, PX - NX * 4, PY - NY * 4, PX + NX * 4, PY + NY * 4, 2, RYRgba(255, 255, 255, 0.12));
			}
		}
		g.strokeStyle = "#9AA3A8";
		g.lineWidth = 3;
		el(g, HX + CX * 6, HY + CY * 6, 7, 7);
		g.stroke();
		g.restore();
	}

	void FView::DrawGauges(FRYCanvas& g)
	{
		struct FZone { double A, B; const char* Col; };
		static const FZone Zones[5] = {{0, 0.4, "#E8968C"}, {0.4, 0.7, "#E3C49A"}, {0.7, 1.05, "#E0A43A"}, {1.05, 1.25, "#8A5128"}, {1.25, 1.5, "#231A16"}};
		for (int I = 0; I < 2; ++I)
		{
			const double Y = 28 + I * 24, X0 = 612, W = 160;
			g.font(12);
			g.textAlign = ERYAlign::Left;
			g.fillStyle = RYRgba(233, 226, 210, 0.85);
			g.fillText(Fmt(L"%d. yüz", I + 1), 566, Y + 9);
			g.save();
			rr(g, X0, Y, W, 10, 5);
			g.clip();
			for (const FZone& Z : Zones)
			{
				g.fillStyle = Z.Col;
				g.fillRect(X0 + Z.A / 1.5 * W, Y, (Z.B - Z.A) / 1.5 * W + 0.5, 10);
			}
			g.restore();
			g.strokeStyle = RYRgba(255, 236, 170, 0.9);
			g.lineWidth = 1.5;
			g.strokeRect(X0 + 0.7 / 1.5 * W, Y - 1, 0.35 / 1.5 * W, 12);
			rr(g, X0, Y, W, 10, 5);
			g.strokeStyle = RYRgba(0, 0, 0, 0.6);
			g.lineWidth = 1;
			g.stroke();
			const double X = X0 + cl(L.Done[I] / 1.5, 0, 1) * W;
			g.fillStyle = "#E9E2D2";
			g.beginPath();
			g.moveTo(X - 5, Y - 6); g.lineTo(X + 5, Y - 6); g.lineTo(X, Y + 1);
			g.closePath();
			g.fill();
			g.fillRect(X - 1, Y, 2, 10);
			if (I == 1 - L.Top && L.Heat > 0) // this face is on the fire
			{
				const double H = 11 + std::sin(t * 14) * 2;
				g.fillStyle = lg(0, Y + 12, 0, Y + 12 - H, {{0, "#F2A623"}, {1, RYRgba(232, 93, 36, 0.2)}});
				FlameShape(g, 553, Y + 11, 5, H, std::sin(t * 9) * 1.5);
				g.fill();
			}
		}
	}

	void FView::Scene(FRYCanvas& g)
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		const double Fl = Glow();
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = rg(300, 270, 20, 360, {{0, RYRgba(255, 140, 50, 0.17 * Fl)}, {1, RYRgba(255, 140, 50, 0)}});
		g.fillRect(0, 80, 660, 460); // as far as the glow reaches
		g.restore();
		DrawHanging(g);
		DrawFire(g);
		g.save();
		g.beginPath();
		g.rect(80, 330, 440, 92); // the rest of this picture is empty
		g.clip();
		g.drawImage(Layer(g, 1, [this](FRYCanvas& C) { PaintFront(C); }), 0, 0);
		g.restore();
		g.save();
		g.globalCompositeOperation = ERYComp::Lighter;
		g.fillStyle = RYRgba(255, 130, 40, (0.55 + 0.35 * std::sin(t * 8.3)) * Fl);
		for (int I = 0; I < 3; ++I) { rr(g, 252 + I * 39, 369.5, 18, 5, 2.5); g.fill(); }
		g.restore();
		DrawPlate(g);
		DrawFlares(g);
		DrawMeat(g);
		DrawBits(g);
	}

	void FView::Hud(FRYCanvas& g)
	{
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Miter;
		rr(g, 21.5, 81.5, 757, 457, 13);
		g.strokeStyle = RYRgba(233, 226, 210, 0.06);
		g.lineWidth = 1;
		g.stroke();
		DrawGauges(g);
		if (HasResult())
		{
			// the card has its own pointer: the tongs are put down in the scene
			rr(g, 20, 80, 760, 460, 14);
			g.clip();
			DrawTongs(g);
		}
	}
}

std::unique_ptr<FRYTaskLogic> RYMakeCookingLogic() { return std::make_unique<RYCooking::FLogic>(); }
std::unique_ptr<FRYTaskView> RYMakeCookingView(FRYTaskLogic& InLogic) { return std::make_unique<RYCooking::FView>(InLogic); }
