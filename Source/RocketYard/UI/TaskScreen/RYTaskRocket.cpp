// Rocket Yard - G-24: rocket assembly, the core of the 2D task screen (see RYTaskRocket.h). The stage's three tasks slide
// through the service bay; then the doors shut, the silo opens and the finished part is craned onto the rocket.
// The drawing of the silo, the rocket and the shared helpers is in RYTaskRocketArt.cpp.
#include "UI/TaskScreen/RYTaskRocket.h"

#include <algorithm>

namespace RYRocket
{
	namespace Core
	{
		inline const wchar_t* StageName(int I)
		{
			static const wchar_t* const Names[4] = {L"Ayaklar & Kapı", L"Gövde & Burun", L"Yakıt & Oksijen", L"Motor & Kumanda"};
			return Names[I < 0 ? 0 : I > 3 ? 3 : I];
		}
		inline const wchar_t* StageDone(int I)
		{
			static const wchar_t* const Names[4] = {L"Roket ayakta", L"Gövde kapandı", L"Tanklar bağlandı", L"Motor ve kumanda yerinde"};
			return Names[I < 0 ? 0 : I > 3 ? 3 : I];
		}

		inline std::unique_ptr<FTaskRules> MakeRules(int Stage, int Task)
		{
			switch (Stage)
			{
			case 0: return MakeStage1Rules(Task);
			case 1: return MakeStage2Rules(Task);
			case 2: return MakeStage3Rules(Task);
			default: return MakeStage4Rules(Task);
			}
		}
		inline std::unique_ptr<FTaskView> MakeView(int Stage, int Task, FView& C, FTaskRules& R)
		{
			switch (Stage)
			{
			case 0: return MakeStage1View(Task, C, R);
			case 1: return MakeStage2View(Task, C, R);
			case 2: return MakeStage3View(Task, C, R);
			default: return MakeStage4View(Task, C, R);
			}
		}
	}

	// ---------------------------------------------------------------------------------------------- the rules

	void FLogic::OnStart()
	{
		Stage = std::max(0, std::min(3, int(Param(PaStage, 0) + 0.5)));
		Misses = 0;
		bDown = false;
		AimLeft = 0;
		MX = ToX = 400;
		MY = ToY = 330;
		for (int I = 0; I < 3; ++I)
		{
			Tasks[I] = Core::MakeRules(Stage, I);
			Tasks[I]->L = this;
			Tasks[I]->Init(); // every task has a state to draw from the start
		}
		const int First = std::max(0, std::min(2, int(Param(PaTasksDone, 0) + 0.5)));
		Last = std::max(First + 1, std::min(3, int(Param(PaLast, 3) + 0.5)));
		Begin(First);
		Slide = -1; // the first one is there at once
	}

	void FLogic::Begin(int Task)
	{
		Cur = Task;
		DoneT = 0;
		Slide = 0;
		bDown = false;
		Tasks[Cur]->Init();
		Event(EvTaskStart, Cur);
	}

	void FLogic::Solved()
	{
		if (DoneT > 0 || Outcome != 0)
		{
			return;
		}
		DoneT = 0.001;
		bDown = false;
		Event(EvTaskDone, Cur);
		Event(EvWork, WorkClank);
	}

	void FLogic::Release()
	{
		if (bDown)
		{
			bDown = false;
			Tasks[Cur]->Up();
		}
	}

	void FLogic::OnInput(const FRYTaskInput& In)
	{
		// a little more than the whole panel: no real hand is further out
		const double X = std::max(-250.0, std::min(1050.0, In.A / 10.0)), Y = std::max(-100.0, std::min(750.0, In.B / 10.0));
		switch (In.Id)
		{
		case InAim:
			ToX = X;
			ToY = Y;
			AimLeft = 2;
			break;
		case InDown:
		case InUp:
			MX = ToX = X;
			MY = ToY = Y;
			AimLeft = 0;
			if (In.Id == InUp)
			{
				Release();
			}
			else if (CanPlay() && !bDown)
			{
				bDown = true;
				Tasks[Cur]->Down();
			}
			break;
		default: break;
		}
	}

	void FLogic::OnStep()
	{
		if (AimLeft > 0)
		{
			MX += (ToX - MX) / AimLeft;
			MY += (ToY - MY) / AimLeft;
			--AimLeft;
			if (CanPlay())
			{
				Tasks[Cur]->Move();
			}
		}
		if (Slide >= 0)
		{
			Slide += Dt / 0.6;
			Tasks[Cur]->Step(Dt, false);
			if (Slide >= 1)
			{
				Slide = -1;
				Event(EvSlideEnd, Cur);
			}
			return;
		}
		Tasks[Cur]->Step(Dt, DoneT <= 0);
		if (DoneT > 0)
		{
			DoneT += Dt;
			if (DoneT > 0.95)
			{
				if (Cur + 1 >= Last)
				{
					Finish(1, Misses);
				}
				else
				{
					Begin(Cur + 1);
				}
			}
		}
	}

	void FLogic::BotAim(double X, double Y)
	{
		if (BotOut)
		{
			FRYTaskInput In;
			In.Id = InAim;
			In.A = int16_t(std::floor(X * 10 + 0.5));
			In.B = int16_t(std::floor(Y * 10 + 0.5));
			BotOut->push_back(In);
		}
	}

	void FLogic::BotDown(double X, double Y)
	{
		BotAim(X, Y);
		if (BotOut)
		{
			BotOut->back().Id = InDown;
		}
	}

	void FLogic::BotUp(double X, double Y)
	{
		BotAim(X, Y);
		if (BotOut)
		{
			BotOut->back().Id = InUp;
		}
	}

	void FLogic::Bot(std::vector<FRYTaskInput>& Out)
	{
		// the hand moves about 20 times a second, like a player's sent aim
		if (CanPlay() && StepIndex % 3 == 0)
		{
			BotOut = &Out;
			Tasks[Cur]->Bot();
			BotOut = nullptr;
		}
	}

	// ---------------------------------------------------------------------------------------------- input, events

	FView::FView(FRYTaskLogic& In) : FRYTaskView(In), L(static_cast<FLogic&>(In))
	{
		Title = L"Roket montajı";
		for (int I = 0; I < 40; ++I)
		{
			Scr.push_back({R(50, 750), R(94, 524), R(8, 48), R(-0.5, 0.5), R(0.5, 1.6), Rnd()});
		}
		for (int I = 0; I < 46; ++I)
		{
			ScrB.push_back({R(140, 660), R(178, 478), R(8, 48), R(-0.6, 0.6), 0.9, Rnd()});
		}
		for (int I = 0; I < 16; ++I)
		{
			Rust.push_back({R(50, 750), R(94, 524), R(8, 32)});
		}
	}

	void FView::OnBegin()
	{
		SetMouse();
		HX = MX;
		HY = MY;
		for (int I = 0; I < 3; ++I)
		{
			TV[I] = Core::MakeView(L.Stage, I, *this, *L.Tasks[I]);
			TV[I]->Init();
			Lamps[I] = L.Cur > I ? 1 : 0;
		}
		for (int I = 0; I < 4; ++I)
		{
			Inst[I] = I < L.Stage ? 1 : 0;
		}
		Hint = TV[L.Cur]->Hint;
	}

	void FView::SetMouse()
	{
		MX = (mx - OX) / SC + BX;
		MY = (my - OY) / SC + BY;
	}

	void FView::OnMove()
	{
		SetMouse();
		if (Mode == EMode::Play && L.Outcome == 0) // also while a task slides in: the hand must be there when it starts
		{
			SendAim(InAim, MX * 10, MY * 10, 2, 4);
		}
	}

	void FView::OnDown(int Button)
	{
		SetMouse();
		if (Button != 0 || Mode != EMode::Play || !TV[0] || !L.CanPlay() || !InBay())
		{
			return;
		}
		btn = true;
		TV[L.Cur]->Down();
		Send(InDown, int(std::floor(MX * 10 + 0.5)), int(std::floor(MY * 10 + 0.5)));
	}

	void FView::OnUp(int Button, bool bLost)
	{
		SetMouse();
		if (Button != 0 || !btn)
		{
			return;
		}
		btn = false;
		TV[L.Cur]->Up();
		Send(InUp, int(std::floor(MX * 10 + 0.5)), int(std::floor(MY * 10 + 0.5)));
	}

	void FView::OnEvent(const FRYTaskEvent& E)
	{
		if (!TV[0])
		{
			return;
		}
		switch (E.Id)
		{
		case EvTaskStart:
			btn = false;
			Texts.clear();
			TV[L.Cur]->Init();
			Hint = TV[L.Cur]->Hint;
			break;
		case EvSlideEnd:
			bump(3);
			break;
		case EvTaskDone:
			Flash = 0.35;
			btn = false;
			text(400, 300, std::wstring(TV[L.Cur]->Name) + L" tamam", FRYCol("#A8F0B0"), 30, 1.0);
			snd(ERYTaskSfx::Click, 0.9, 1.3);
			snd(ERYTaskSfx::Ratchet, 0.6, 1.4);
			break;
		default:
			if (E.Id >= EvTask)
			{
				TV[L.Cur]->OnEvent(E);
			}
			break;
		}
	}

	// ---------------------------------------------------------------------------------------------- effects

	void FView::text(double X, double Y, const std::wstring& S, const FRYCol& Col, double Size, double Max)
	{
		Texts.push_back({X, Y, 0, Max, Size, Col, S});
	}

	FPart& FView::part(FPart::EKind K, double X, double Y, double VX, double VY, double Max)
	{
		if (Bits.size() >= 420)
		{
			Bits.erase(Bits.begin(), Bits.begin() + 20);
		}
		Bits.emplace_back();
		FPart& Q = Bits.back();
		Q.K = K; Q.X = X; Q.Y = Y; Q.VX = VX; Q.VY = VY; Q.Max = Max;
		return Q;
	}

	void FView::ring(double X, double Y, const FRYCol& Col) { part(FPart::Ring, X, Y, 0, 0, 0.35).Col = Col; }

	void FView::spark(double X, double Y, int N, const FRYCol& Col)
	{
		for (int I = 0; I < N; ++I)
		{
			const double A = Rnd() * 6.28, V = 80 + Rnd() * 300;
			part(FPart::Spark, X, Y, std::cos(A) * V, std::sin(A) * V - 60, 0.2 + Rnd() * 0.35).Col = Col;
		}
	}

	void FView::spark(double X, double Y, int N, const FRYCol& Col, double Dir, double Spread, double Sp)
	{
		for (int I = 0; I < N; ++I)
		{
			const double A = Dir + (Rnd() - 0.5) * Spread, V = Sp * (80 + Rnd() * 300);
			part(FPart::Spark, X, Y, std::cos(A) * V, std::sin(A) * V, 0.2 + Rnd() * 0.35).Col = Col;
		}
	}

	void FView::puff(double X, double Y, int N, double Sp, double Rad, const FRYCol& Col)
	{
		for (int I = 0; I < N; ++I)
		{
			const double A = Rnd() * 6.28, V = Sp * (0.3 + Rnd());
			FPart& Q = part(FPart::Steam, X, Y, std::cos(A) * V, std::sin(A) * V * 0.5 - Sp * 0.2, 0.5 + Rnd() * 0.6);
			Q.R = Rad * (0.6 + Rnd() * 0.8);
			Q.Col = Col;
		}
	}

	void FView::jet(double X, double Y, double VX, double VY, double Rad, const FRYCol& Col)
	{
		FPart& Q = part(FPart::Steam, X, Y, VX, VY, 0.4 + Rnd() * 0.5);
		Q.R = Rad;
		Q.Col = Col;
	}

	void FView::curl(double X, double Y)
	{
		const double A = -1.5708 + (Rnd() - 0.5) * 2.4, V = 80 + Rnd() * 180;
		FPart& Q = part(FPart::Curl, X + (Rnd() - 0.5) * 30, Y, std::cos(A) * V, std::sin(A) * V, 0.8);
		Q.R = 2.5 + Rnd() * 3;
		Q.Rot = Rnd() * 6;
		Q.VR = (Rnd() - 0.5) * 20;
	}

	void FView::drop(double X, double Y, double VX, double VY, const FRYCol& Col, double Rad)
	{
		FPart& Q = part(FPart::Drop, X, Y, VX, VY, 1.1);
		Q.Col = Col;
		Q.R = Rad;
	}

	void FView::flake(double X, double Y, double VX, double VY, const FRYCol& Col, double S, double Max)
	{
		FPart& Q = part(FPart::Flake, X, Y, VX, VY, Max);
		Q.Col = Col;
		Q.S = S;
		Q.Rot = Rnd() * 6;
		Q.VR = (Rnd() - 0.5) * 22;
	}

	void FView::Update(double dt)
	{
		if (bBot)
		{
			// the pictures follow the bot's hand
			mx = (L.MX - BX) * SC + OX;
			my = (L.MY - BY) * SC + OY;
			btn = L.bDown;
		}
		SetMouse();
		if (Mode == EMode::Play && L.Outcome == 0 && !bBot)
		{
			SendAim(InAim, MX * 10, MY * 10, 2, 4); // the last bit of a movement
		}
		ShakeV *= std::pow(0.001, dt);
		ShX = (Rnd() - 0.5) * ShakeV;
		ShY = (Rnd() - 0.5) * ShakeV;
		Flash = std::max(0.0, Flash - dt * 2.5);
		InstPop = std::max(0.0, InstPop - dt * 1.8);
		if (HoldT > 0)
		{
			HoldT -= dt; // the transition's own hit-stop
			return;
		}
		time += dt;
		HVX += (620 * (MX - HX) - 40 * HVX) * dt;
		HVY += (620 * (MY - HY) - 40 * HVY) * dt;
		HX += HVX * dt;
		HY += HVY * dt;

		if (Mode == EMode::Play)
		{
			if (L.Outcome != 0)
			{
				Mode = EMode::Trans;
				TrT = 0;
				bTrHit = bTrClank = false;
				Hint = L.Last >= 3 ? L"Vinç parçayı rokete takıyor." : L"Sıradaki parça gelince buradan devam edilir.";
			}
			else
			{
				TV[L.Cur]->Update(dt, L.CanPlay());
			}
		}
		if (Mode == EMode::Trans)
		{
			UpdTrans(dt);
		}
		else if (Mode == EMode::Win)
		{
			UpdWin(dt);
		}

		for (int I = 0; I < 3; ++I)
		{
			const bool bOn = L.Cur > I || (L.Cur == I && (L.DoneT > 0 || Mode != EMode::Play));
			Lamps[I] += ((bOn ? 1 : 0) - Lamps[I]) * std::min(1.0, dt * 9);
		}
		for (size_t J = Bits.size(); J-- > 0;)
		{
			FPart& Q = Bits[J];
			Q.Life += dt;
			if (Q.Life >= Q.Max)
			{
				Bits.erase(Bits.begin() + std::ptrdiff_t(J));
				continue;
			}
			if (Q.K == FPart::Ring || Q.K == FPart::Splat)
			{
				continue;
			}
			if (Q.K == FPart::Spark)
			{
				Q.VY += 700 * dt;
			}
			else if (Q.K == FPart::Steam)
			{
				Q.VX *= std::pow(0.12, dt);
				Q.VY = Q.VY * std::pow(0.12, dt) - 40 * dt;
			}
			else
			{
				Q.VY += 900 * dt;
			}
			Q.X += Q.VX * dt;
			Q.Y += Q.VY * dt;
			Q.Rot += Q.VR * dt;
			if (Q.K == FPart::Drop && Q.Y > FL + 16 && Q.VY > 0)
			{
				Q.K = FPart::Splat;
				Q.Y = FL + 16 + Rnd() * 14;
				Q.Life = 0;
				Q.Max = 0.7;
			}
		}
		for (size_t J = Texts.size(); J-- > 0;)
		{
			FTxt& Q = Texts[J];
			Q.Life += dt;
			Q.Y -= 22 * dt;
			if (Q.Life > Q.Max)
			{
				Texts.erase(Texts.begin() + std::ptrdiff_t(J));
			}
		}
	}

	// doors shut, open on the silo, the part is craned on
	void FView::UpdTrans(double dt)
	{
		TrT += dt;
		const int S = L.Stage;
		if (L.Last < 3)
		{
			// the stage is not complete: the next part is still at the smuggler's, so no crane
			if (TrT > 0.5 && !bCard)
			{
				EndCard(TrT - 0.5, L"Parça takıldı", Fmt(L"Bu aşamada %d/3 parça. Hata: %d", L.Last, L.Misses), L"Parça takıldı");
			}
			return;
		}
		if (TrT > 0.4 && !bTrClank)
		{
			bTrClank = true;
			bump(12);
			HoldT = 0.05;
			for (int I = 0; I < 9; ++I) { puff(400, 124 + I * 44, 2, 160, 10); }
			spark(400, 308, 22);
			snd(ERYTaskSfx::Thud, 1, 0.7);
			snd(ERYTaskSfx::Hiss, 0.5, 0.8);
		}
		if (TrT > 2.15 && !bTrHit)
		{
			bTrHit = true;
			Inst[S] = 1;
			InstPop = 1;
			bump(13);
			HoldT = 0.07;
			Flash = 0.35;
			const double Ys[4] = {488, 440, 400, 452};
			const double Y = Ys[S];
			for (int Sd = -1; Sd <= 1; Sd += 2)
			{
				spark(400 + Sd * 34, Y, 18, FRYCol("#FFE08A"));
				for (int I = 0; I < 9; ++I)
				{
					FPart& Q = part(FPart::Steam, 400 + Sd * 40, 492, Sd * R(60, 320), R(-60, 5), R(0.6, 1.2));
					Q.R = R(10, 22);
					Q.Col = RYRgba(205, 180, 145);
				}
			}
			ring(400, Y);
			text(400, 180, Core::StageDone(S), FRYCol("#A8F0B0"), 30, 1.25);
			snd(ERYTaskSfx::Thud, 1, 0.9);
			snd(ERYTaskSfx::Ratchet, 0.8, 0.8);
		}
		if (S == 3 && TrT > 3.5)
		{
			Mode = EMode::Win;
			WinT = 0;
			Hint = L"Bütün parçalar yerinde.";
		}
		else if (S < 3 && TrT > 3.15 && !bCard)
		{
			EndCard(TrT - 3.15, Core::StageDone(S), Fmt(L"Aşama %d/4 tamam. Hata: %d", S + 1, L.Misses), L"Parça takıldı");
		}
	}

	void FView::EndCard(double Late, const std::wstring& InTitle, const std::wstring& Sub, const std::wstring& Reward)
	{
		if (ServerSaid() || bBot)
		{
			bCard = true;
			ShowResult(InTitle, Sub, Reward, FRYCol("#5CC46C"));
		}
		else if (Late > 2.5)
		{
			bCard = true;
			ShowResult(L"Sunucu onaylamadı", L"Biten görevler duruyor, kaldığın yerden dene.", L"Parça takılmadı", FRYCol("#D2463A"));
		}
	}

	void FView::UpdWin(double dt)
	{
		WinT += dt;
		if (Rnd() < dt * 14)
		{
			const double Sd = Rnd() < 0.5 ? -1 : 1;
			FPart& Q = part(FPart::Steam, 545 + Sd * 14, 480, Sd * R(30, 150), R(-14, 4), R(0.8, 1.5));
			Q.R = R(8, 16);
			Q.Col = RYRgba(236, 230, 220);
		}
		if (WinT > 1.8 && !bCard)
		{
			EndCard(WinT - 1.8, L"Roket hazır", Fmt(L"4 aşama tamam. Son aşamada hata: %d", L.Misses), L"Roket tamamlandı");
		}
	}

	// ---------------------------------------------------------------------------------------------- the panel

	bool FView::HandShown() const
	{
		return TV[0] && Mode == EMode::Play && L.CanPlay() && (InBay() || btn || bBot);
	}

	void FView::ToBay(FRYCanvas& g, bool bShake) const
	{
		g.translate(OX + (bShake ? ShX : 0), OY + (bShake ? ShY : 0));
		g.scale(SC, SC);
		g.translate(-BX, -BY);
	}

	void FView::PaintBg(FRYCanvas& g)
	{
		g.fillStyle = "#14181F";
		g.fillRect(0, 60, 800, 500);
	}

	void FView::Scene(FRYCanvas& g)
	{
		if (!TV[0])
		{
			return;
		}
		g.lineCap = ERYCap::Butt;
		g.lineJoin = ERYJoin::Round;
		DrawHeader(g);
		DrawStrip(g);

		g.save();
		g.beginPath();
		g.rect(184, 114, 606, 426);
		g.clip();
		const std::shared_ptr<const FRYBitmap> Plate = Layer(g, 1, [this](FRYCanvas& P)
		{
			P.lineCap = ERYCap::Butt;
			ToBay(P, false);
			DrawPlate(P);
		});
		g.drawImage(Plate, ShX, ShY);
		ToBay(g, true);
		g.save();
		rr(g, BX, BY, BW, BH, 12);
		g.clip();
		if (Mode == EMode::Trans && L.Last >= 3)
		{
			DrawTrans(g);
		}
		else if (Mode == EMode::Win)
		{
			DrawWin(g);
		}
		else if (L.Slide >= 0 && L.Cur > 0)
		{
			// the solved task leaves to the left, the next one comes in from the right
			const double Q = eInOut(std::min(1.0, L.Slide)) * BW;
			DrawBayBack(g);
			for (int I = 0; I < 2; ++I)
			{
				g.save();
				g.translate(I ? BW - Q : -Q, 0);
				g.beginPath();
				g.rect(BX, BY, BW, BH);
				g.clip();
				TV[L.Cur - 1 + I]->Draw(g);
				g.restore();
			}
		}
		else
		{
			DrawBayBack(g);
			g.save();
			TV[L.Cur]->Draw(g);
			g.restore();
		}
		g.fillStyle = gr(0, BY, 0, BY + 24, {"rgba(0,0,0,0.55)", "rgba(0,0,0,0)"});
		g.fillRect(BX, BY, BW, 24);
		g.fillStyle = gr(BX, 0, BX + 18, 0, {"rgba(0,0,0,0.5)", "rgba(0,0,0,0)"});
		g.fillRect(BX, BY, 18, BH);
		DrawBayParts(g);
		g.restore();
		box(g, BX, BY, BW, BH, 12, NoPaint, "#3A4248", 4);
		box(g, BX - 2.5, BY - 2.5, BW + 5, BH + 5, 14, NoPaint, "rgba(255,255,255,0.28)", 1.2);
		if (HandShown())
		{
			g.save();
			rr(g, 46, 92, 708, 434, 14);
			g.clip();
			TV[L.Cur]->Cursor(g);
			g.restore();
		}
		if (Flash > 0)
		{
			g.fillStyle = RYRgba(220, 255, 225, Flash * 0.35);
			g.fillRect(40, 80, 720, 460);
		}
		DrawTexts(g);
		g.restore();
	}

	void FView::Cursor(FRYCanvas& g)
	{
		if (!HandShown())
		{
			Pointer(g);
		}
	}

	void FView::DrawHeader(FRYCanvas& g)
	{
		box(g, 188, 80, 591, 32, 10, "#1A2029", "#2C3442", 1.5);
		box(g, 188, 80, 92, 32, 10, "#E0662A");
		label(g, Fmt(L"Aşama %d/4", L.Stage + 1), 234, 101, "#14181F", 14, true);
		label(g, Core::StageName(L.Stage), 292, 101, "#E9E2D2", 15, true, ERYAlign::Left);
		for (int I = 0; I < 3; ++I)
		{
			const double X = 458 + I * 109, Y = 96, K = Lamps[I];
			const bool bLit = K > 0.5, bCur = L.Cur == I && K < 0.5;
			disc(g, X, Y, 10, bLit ? "#5CC46C" : (bCur ? "#2A313C" : "#232A34"), bLit ? "#9BE8A6" : "#3A4452", 1.5);
			if (bCur)
			{
				g.strokeStyle = "#E0662A";
				g.lineWidth = 4;
				g.lineCap = ERYCap::Round;
				g.beginPath();
				g.arc(X, Y, 10, -1.571, -1.571 + 6.283 * clamp(L.Tasks[I]->Progress(), 0.02, 1));
				g.stroke();
				g.lineCap = ERYCap::Butt;
			}
			if (bLit)
			{
				tickMark(g, X, Y, 1, "#14181F", 2.5);
			}
			else
			{
				label(g, Fmt(L"%d", I + 1), X, Y + 4, bCur ? "#E9E2D2" : "#8B8576", 11, true);
			}
			label(g, TV[I]->Name, X + 17, 101, bLit ? "#BFEBC6" : (bCur ? "#E9E2D2" : "#8B8576"), 13, bCur, ERYAlign::Left);
		}
	}

	void FView::DrawStrip(FRYCanvas& g)
	{
		const int St = L.Stage;
		box(g, 21, 81, 157, 458, 14, gr(18, 80, 178, 540, {"#1C2430", "#151B24"}), "#2C3442", 1.5);
		g.save();
		rr(g, 22, 82, 155, 329, 13);
		g.clip();
		glow(g, 98, 250, 170, RYRgba(70, 110, 140), 0.32);
		for (int I = 0; I < 9; ++I)
		{
			seg(g, 18, 100 + I * 36, 178, 100 + I * 36, "rgba(255,255,255,0.035)", 1);
		}
		DrawRocketAt(g, 98, 400, 0.98 * (1 + std::sin(InstPop * 3.14) * 0.05), St, Mode == EMode::Win ? 1 : 0, true);
		g.restore();
		for (int I = 0; I < 4; ++I)
		{
			const double Y = 416 + I * 30;
			const bool bDone = Inst[I] > 0.5, bCur = I == St && !bDone;
			box(g, 27, Y, 144, 26, 8, bDone ? "#1F3A28" : (bCur ? "#3A2A20" : "#1A2029"), bDone ? "#4E9A5C" : (bCur ? "#E0662A" : "#2C3442"), 1.3);
			disc(g, 41, Y + 13, 8, bDone ? "#5CC46C" : (bCur ? "#E0662A" : "#39424F"));
			if (bDone)
			{
				tickMark(g, 41, Y + 13, 0.8, "#14181F", 2);
			}
			else
			{
				label(g, Fmt(L"%d", I + 1), 41, Y + 17, bCur ? "#14181F" : "#A9A294", 11, true);
			}
			label(g, Core::StageName(I), 54, Y + 17.5, bDone ? "#BFEBC6" : (bCur ? "#F8EBDD" : "#8B8576"), 12, bCur, ERYAlign::Left);
		}
	}

	// ---------------------------------------------------------------------------------------------- stage transition, the finished rocket

	void FView::DrawTrans(FRYCanvas& g)
	{
		const int S = L.Stage;
		const double T = TrT, Sz = 1.2, X = 400, Y = 496, Q = clamp((T - 0.85) / 1.3, 0, 1), E = 1 - std::pow(1 - Q, 2.2);
		if (T < 0.4)
		{
			DrawBayBack(g);
			g.save();
			TV[L.Cur]->Draw(g);
			g.restore();
		}
		else
		{
			DrawSilo(g);
			const double Z = bTrHit ? std::max(0.0, 1 - (T - 2.15) / 0.4) : 0;
			g.save();
			g.translate(0, std::sin(Z * 14) * Z * 4);
			DrawRocketAt(g, X, Y, Sz, S, S == 3 && bTrHit ? clamp((T - 2.3) / 0.8, 0, 1) : 0);
			g.restore();
			const double Tops[4] = {-284, -287, -200, -304};
			const double Up = bTrHit ? eIn(clamp((T - 2.3) / 0.7, 0, 1)) * 420 : 0, Dy = -(1 - E) * 330, Top = Tops[S] * Sz;
			const double Sw = std::sin(T * 3.1) * (1 - E) * 0.07;
			if (!bTrHit)
			{
				g.save();
				g.translate(X, Y + Dy + Top);
				g.rotate(Sw);
				g.translate(0, -Top);
				g.scale(Sz, Sz);
				if (S < 3)
				{
					RocketPart(g, S, S == 2 ? (1 - E) * 0.5 : 0, 0);
				}
				else
				{
					NavTip(g, 0);
				}
				g.restore();
				if (S == 3)
				{
					// the engine rolls in on a dolly and is jacked up the last bit, the nav mast comes by crane
					const double X1 = X - (1 - eInOut(Q)) * 300;
					g.save();
					g.translate(X1, Y + (1 - clamp((Q - 0.82) / 0.18, 0, 1)) * 8);
					g.scale(Sz, Sz);
					RocketPart(g, 3, 1, 0);
					g.restore();
					box(g, X1 - 62, 476, 124, 8, 3, "#E5B53A", "#4A3A10", 1.5);
					for (double D : {-46.0, 0.0, 46.0})
					{
						disc(g, X1 + D, 489, 7, "#2A3136", "#8A949A", 2);
						const double A = X1 * 0.14;
						seg(g, X1 + D, 489, X1 + D + std::cos(A) * 6, 489 + std::sin(A) * 6, "#C9D1D4", 1.5);
					}
				}
			}
			drawCraneHook(g, X, std::max(90.0, Y + Dy + Top - Up), S == 2 ? 60 : 0);
		}
		if (T < 1.1)
		{
			DrawDoors(g, T < 0.4 ? eIn(T / 0.4) : (T < 0.62 ? 1 : 1 - eInOut(clamp((T - 0.62) / 0.42, 0, 1))));
		}
	}

	void FView::DrawWin(FRYCanvas& g)
	{
		const double P = eInOut(std::min(1.0, WinT / 0.7)), X = 400 + P * 145;
		DrawSilo(g);
		for (int I = 0; I < 2; ++I)
		{
			const double A = std::sin(time * 0.7 + (I ? 1 : -1)) * 14, Bx = I ? 720 : 120;
			g.save();
			g.globalCompositeOperation = ERYComp::Lighter;
			g.fillStyle = grc(Bx, 500, X + A, 160, {RYRgba(255, 235, 190, 0.4 * P), RYRgba(255, 235, 190, 0)});
			g.beginPath();
			g.moveTo(Bx - 8, 500);
			g.lineTo(X + A - 80, 120);
			g.lineTo(X + A + 80, 120);
			g.lineTo(Bx + 8, 500);
			g.fill();
			g.restore();
			box(g, Bx - 14, 488, 28, 14, 4, "#39424F", "#8A949A", 1.5);
		}
		glow(g, X, 320, 260, RYRgba(255, 220, 160), 0.25 * P);
		DrawRocketAt(g, X, 496, 1.2, 3, 1);
	}

	void FView::DrawBayParts(FRYCanvas& g)
	{
		for (const FPart& Q : Bits)
		{
			const double A = 1 - Q.Life / Q.Max;
			switch (Q.K)
			{
			case FPart::Spark:
				g.save();
				g.globalCompositeOperation = ERYComp::Lighter;
				g.globalAlpha = A;
				g.lineCap = ERYCap::Round;
				seg(g, Q.X, Q.Y, Q.X - Q.VX * 0.03, Q.Y - Q.VY * 0.03, Q.Col, 2);
				g.restore();
				break;
			case FPart::Steam:
			{
				const double Rad = Q.R * (1 + (1 - A) * 2.4);
				disc(g, Q.X, Q.Y, Rad, rg(Q.X, Q.Y, 0, Rad, {{0, Q.Col.WithAlpha(0.42 * A)}, {1, Q.Col.WithAlpha(0)}}));
				break;
			}
			case FPart::Ring:
				disc(g, Q.X, Q.Y, 18 + (1 - A) * 60, NoPaint, Q.Col.WithAlpha(A), 4 * A + 0.1);
				break;
			case FPart::Splat:
				g.save();
				g.globalAlpha = A * 0.8;
				oval(g, Q.X, Q.Y, Q.R * (2 + (1 - A) * 3), Q.R * 0.7, Q.Col);
				g.restore();
				break;
			case FPart::Drop:
				g.save();
				g.translate(Q.X, Q.Y);
				g.rotate(std::atan2(Q.VY, Q.VX));
				oval(g, 0, 0, Q.R * 1.7, Q.R * 0.75, Q.Col);
				disc(g, Q.R * 0.5, -Q.R * 0.25, Q.R * 0.25, "rgba(255,255,255,0.5)");
				g.restore();
				break;
			default:
				g.save();
				g.translate(Q.X, Q.Y);
				g.rotate(Q.Rot);
				g.globalAlpha = std::min(1.0, A * 2);
				if (Q.K == FPart::Curl)
				{
					g.strokeStyle = "#DDE4E6";
					g.lineWidth = 1.7;
					g.beginPath();
					g.arc(0, 0, Q.R, 0, 4.4);
					g.stroke();
				}
				else
				{
					poly(g, {{-Q.S, -Q.S * 0.4}, {Q.S * 0.6, -Q.S * 0.6}, {Q.S, Q.S * 0.4}, {-Q.S * 0.4, Q.S * 0.6}}, Q.Col);
				}
				g.restore();
				break;
			}
		}
	}

	void FView::DrawTexts(FRYCanvas& g)
	{
		for (const FTxt& Q : Texts)
		{
			const double P = Q.Life / Q.Max, S = P < 0.15 ? eOut(P / 0.15) * 1.2 : 1.2 - std::min(0.2, P - 0.15);
			g.save();
			g.font(Q.Size);
			const double Hw = g.measureText(Q.S) * 0.6 + 10;
			g.translate(clamp(Q.X, 62 + Hw, 738 - Hw), std::max(Q.Y, 132.0));
			g.scale(S, S);
			g.globalAlpha = P > 0.7 ? std::max(0.0, 1 - P) / 0.3 : 1;
			g.textAlign = ERYAlign::Center;
			g.lineJoin = ERYJoin::Round;
			g.lineWidth = 5;
			g.strokeStyle = "rgba(10,13,17,0.88)";
			g.strokeText(Q.S, 0, 0);
			g.fillStyle = Q.Col;
			g.fillText(Q.S, 0, 0);
			g.restore();
		}
		g.textAlign = ERYAlign::Left;
	}
}

std::unique_ptr<FRYTaskLogic> RYMakeRocketLogic() { return std::make_unique<RYRocket::FLogic>(); }
std::unique_ptr<FRYTaskView> RYMakeRocketView(FRYTaskLogic& InLogic) { return std::make_unique<RYRocket::FView>(InLogic); }
