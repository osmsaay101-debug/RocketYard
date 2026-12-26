// G-173 without starting the game: each of the tasks on the rig's middle board is won by a careful hand on both copies of the rules, a careless
// one is noticed, what is begun is kept; every part of DT_RocketParts names a task and no two neighbours the same; the boards fit every screen.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.HandGames; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/RocketYardTypes.h"
#include "Escape/RocketAssemblyRules.h"
#include "Escape/RocketSiteBase.h"
#include "Escape/RocketTaskView.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRocketTasksTest, "RocketYard.HandGamesRocket", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RocketTasksTest
{
	using namespace RYRocket;

	/** The task alone, the second of its stage */
	std::vector<float> Only(int32 Kind, int32 Stage, int32 Look)
	{
		return { static_cast<float>(Stage), 1.f, 2.f, 0.f, 0.f, 0.f, 0.f, static_cast<float>(TaskBolts + 1), static_cast<float>(Kind + 1), static_cast<float>(TaskGauge + 1), static_cast<float>(Look) };
	}

	/** Two copies of the rules that hear the same */
	struct FPair
	{
		FLogic Mine, Theirs;
		int32 Slips = 0;

		void Start(const std::vector<float>& Params)
		{
			Mine.Start(1, Params);
			Theirs.Start(2, Params); // the seed must not matter: whoever goes on finds the same board
		}
		void Send(int32 Id, double X, double Y)
		{
			FRYTaskInput In;
			In.Step = Mine.StepIndex;
			In.Id = static_cast<uint8>(Id);
			In.A = static_cast<int16>(FMath::RoundToInt32(X * 100.0));
			In.B = static_cast<int16>(FMath::RoundToInt32(Y * 100.0));
			Mine.Input(In);
			Theirs.Input(In);
		}
		void Step()
		{
			Mine.Step();
			Theirs.Step();
			for (const FRYTaskEvent& E : Mine.Events)
			{
				Slips += E.Id == EvSlip ? 1 : 0;
			}
			Mine.Events.clear();
			Theirs.Events.clear();
		}
		/** The bot's careful hand; stops early when Stop says so. Seconds */
		double Play(TFunctionRef<bool(const FLogic&)> Stop)
		{
			const int32 From = Mine.StepIndex;
			while (Mine.Outcome == 0 && Mine.StepIndex - From < 60 * 120 && !Stop(Mine))
			{
				Step();
				std::vector<FRYTaskInput> Moves;
				Mine.Bot(Moves);
				for (FRYTaskInput& In : Moves)
				{
					In.Step = Mine.StepIndex;
					Mine.Input(In);
					Theirs.Input(In);
				}
			}
			return (Mine.StepIndex - From) / 60.0;
		}
		/** A hand that does this in every step, for at most so many seconds or until it slips */
		void Careless(double Seconds, TFunctionRef<void(FPair&, int32)> Hand)
		{
			for (int32 i = 0; i < Seconds * 60 && Slips == 0 && Mine.Outcome == 0; ++i)
			{
				Step();
				Hand(*this, i);
			}
		}
		bool Won() const { return Mine.Outcome == 1 && Theirs.Outcome == 1; }
		bool Same() const
		{
			std::vector<uint8_t> A, B;
			Mine.Keep(A);
			Theirs.Keep(B);
			return A == B;
		}
		template <typename T> const T& As() const { return static_cast<const T&>(*Mine.Board); }
	};

	double Sum(const FLogic& Work)
	{
		double All = 0;
		for (int32 i = 0; Work.Board && i < Work.Board->Num; ++i)
		{
			All += Work.Board->Done[i];
		}
		return All;
	}
}

bool FRYRocketTasksTest::RunTest(const FString& Parameters)
{
	using namespace RocketTasksTest;
	const auto ToTheEnd = [](const FLogic&) { return false; };

	// ---- every task: won, the same on both copies, kept, shaken loose
	for (int32 Kind = TaskRivets; Kind < NumTasks; ++Kind)
	{
		const FString Name(TaskName(Kind));
		double Longest = 0;
		for (int32 Stage = 0; Stage < Stages; ++Stage)
		{
			for (int32 Look = 0; Look < 5; ++Look)
			{
				FPair Run;
				Run.Start(Only(Kind, Stage, Look * 37));
				Longest = FMath::Max(Longest, Run.Play(ToTheEnd));
				TestTrue(FString::Printf(TEXT("%s, stage %d, look %d: done on both sides without a mistake"), *Name, Stage + 1, Look), Run.Won() && Run.Slips == 0);
			}
		}
		AddInfo(FString::Printf(TEXT("%s: the bot needs up to %.1f s"), *Name, Longest));
		TestTrue(Name + TEXT(": not over at once, not endless"), Longest > 2.0 && Longest < 40.0);

		FPair First;
		First.Start(Only(Kind, 2, 9));
		First.Play([](const FLogic& Work) { return Sum(Work) >= Work.Board->Num * 0.5; });
		std::vector<uint8_t> Kept;
		First.Theirs.Keep(Kept);
		TestEqual(Name + TEXT(": what is kept has its size"), static_cast<int32>(Kept.size()), KeptSize(Kind));
		std::vector<float> Params = Only(Kind, 2, 9);
		Params.insert(Params.end(), Kept.begin(), Kept.end());
		FPair Next;
		Next.Start(Params);
		TestTrue(Name + TEXT(": the next one finds nearly as much"), Sum(Next.Mine) > Sum(First.Mine) - Next.Mine.Board->Num * 0.25 - 0.01 && Next.Same());
		TestTrue(Name + TEXT(": and ends it"), Next.Play(ToTheEnd) > 0.0 && Next.Won());
		const double Before = Sum(First.Mine);
		First.Send(InSetback, 0.01, 0.0);
		TestTrue(Name + TEXT(": a setback takes some of it, on both sides"), Sum(First.Mine) < Before && First.Same());
		TestTrue(Name + TEXT(": and it can still be done"), First.Play(ToTheEnd) > 0.0 && First.Won());
	}

	// ---- careless hands
	{
		FPair Run; // strikes again while the hammer is still in the air
		Run.Start(Only(TaskRivets, 0, 0));
		const double X = Run.As<FRivets>().X[0], Y = Run.As<FRivets>().Y[0];
		Run.Careless(6, [X, Y](FPair& P, int32 i) { P.Send(i % 14 == 0 ? InDown : i % 14 == 7 ? InUp : InAim, X, Y); });
		TestEqual(TEXT("A blow that comes too early is a mistake"), Run.Slips, 1);
	}
	{
		FPair Run; // pulls it up with a jerk
		Run.Start(Only(TaskPanel, 0, 0));
		Run.Send(InDown, 0, 0);
		Run.Send(InAltDown, 0, 0);
		Run.Careless(6, [](FPair& P, int32 i) { P.Send(InAim, 0, (i / 6) % 2 ? 20 : -20); });
		TestEqual(TEXT("A panel torn up and down slips"), Run.Slips, 1);
	}
	{
		FPair Run;
		Run.Start(Only(TaskSand, 0, 0));
		Run.Send(InDown, -20, 0);
		Run.Careless(6, [](FPair& P, int32 i) { P.Send(InAim, (i / 5) % 2 ? 28 : -28, 0); });
		TestEqual(TEXT("Paper that is rushed tears"), Run.Slips, 1);
	}
	{
		FPair Run; // up a good way, then he lets go
		Run.Start(Only(TaskHoist, 0, 0));
		Run.Play([](const FLogic& Work) { return Work.Board->Done[0] > 0.4; });
		Run.Send(InUp, 0, 0);
		Run.Send(InAltUp, 0, 0);
		Run.Careless(8, [](FPair&, int32) {});
		TestEqual(TEXT("A load nobody holds sinks, and that counts"), Run.Slips, 1);
	}
	{
		FPair Run; // turns and turns, never looks at the needle
		Run.Start(Only(TaskValves, 0, 0));
		const double X = FValves::WheelX(1);
		Run.Send(InAim, X + 5, FValves::WheelY);
		for (int32 i = 0; i < 30; ++i) { Run.Step(); }
		Run.Send(InDown, X + 5, FValves::WheelY);
		Run.Careless(12, [X](FPair& P, int32 i) { P.Send(InAim, X + 5 * FMath::Cos(i * -0.09), FValves::WheelY + 5 * FMath::Sin(i * -0.09)); });
		TestEqual(TEXT("A valve opened all the way blows off"), Run.Slips, 1);
	}
	{
		FPair Run;
		Run.Start(Only(TaskStraps, 0, 0));
		const double X = FStraps::StrapX(1);
		Run.Send(InAim, X, 0);
		for (int32 i = 0; i < 30; ++i) { Run.Step(); }
		Run.Send(InDown, X, 0);
		Run.Careless(20, [X](FPair& P, int32 i) { P.Send(InAim, X, 8 * FMath::Sin(i * 0.2)); });
		TestEqual(TEXT("A strap that is pumped on and on snaps back"), Run.Slips, 1);
	}
	{
		FPair Run; // colour 0 into the socket of colour 1
		Run.Start(Only(TaskCables, 0, 0));
		const FCables& B = Run.As<FCables>();
		const double From = FCables::PlaceX(B.PlugPlace[0]), To = FCables::PlaceX(B.SocketPlace[1]);
		Run.Send(InAim, From, FCables::PlugY);
		for (int32 i = 0; i < 40; ++i) { Run.Step(); }
		Run.Send(InDown, From, FCables::PlugY);
		for (int32 i = 0; i < 60; ++i) { Run.Step(); Run.Send(InAim, To, FCables::SocketY); }
		Run.Send(InUp, To, FCables::SocketY);
		Run.Step();
		TestEqual(TEXT("A plug in a socket of another colour is a mistake"), Run.Slips, 1);
		TestTrue(TEXT("and stays out"), Run.As<FCables>().Done[0] < 1 && Run.Same());
	}
	{
		FPair Run; // his turn, and he throws another switch than the first one
		Run.Start(Only(TaskSpark, 0, 0));
		for (int32 i = 0; i < 60 * 10 && !Run.As<FSpark>().IsHisTurn(); ++i) { Run.Step(); }
		const double X = FSpark::LampX((Run.As<FSpark>().Order[0][0] + 1) % FSpark::Lamps);
		Run.Send(InAim, X, FSpark::SwitchY);
		for (int32 i = 0; i < 20; ++i) { Run.Step(); }
		Run.Send(InDown, X, FSpark::SwitchY);
		Run.Step();
		TestEqual(TEXT("The wrong switch is a mistake"), Run.Slips, 1);
	}

	// ---- the table: a task for every part, none more than twice, neighbours differ
	int32 Count[NumTasks] = {};
	int32 Different = 0;
	for (int32 i = 1; i <= ARocketSiteBase::PartCount; ++i)
	{
		const FRocketPartRow* Row = ARocketSiteBase::FindPart(ARocketSiteBase::GetPartAt(i));
		const FString Word = Row ? Row->Task.ToString() : FString();
		TestTrue(FString::Printf(TEXT("Part %d names a task that there is (%s)"), i, *Word), Row && TaskByName(TCHAR_TO_ANSI(*Word)) >= 0);
		const int32 Kind = ARocketSiteBase::GetPartTask(i);
		Different += Count[Kind]++ == 0 ? 1 : 0;
		TestTrue(FString::Printf(TEXT("Part %d: its task comes twice at most"), i), Count[Kind] <= 2);
		TestTrue(FString::Printf(TEXT("Parts %d and %d differ"), i, i + 1), i == ARocketSiteBase::PartCount || Kind != ARocketSiteBase::GetPartTask(i + 1));
	}
	AddInfo(FString::Printf(TEXT("%d parts, %d different tasks"), ARocketSiteBase::PartCount, Different));
	TestTrue(TEXT("At least eight different tasks"), Different >= 8);
	TestTrue(TEXT("A word that is no task is none"), TaskByName("Nothing") == -1 && TaskByName("") == -1 && TaskByName(nullptr) == -1);
	{
		FLogic Old; // parameters of before: bolts, seam, gauge
		Old.Start(1, { 0.f, 0.f, 3.f });
		TestTrue(TEXT("Without a table it is bolts, seam and gauge"), Old.Kinds[0] == TaskBolts && Old.Kinds[1] == TaskSeam && Old.Kinds[2] == TaskGauge && !Old.Board);
	}

	// ---- the framing: the middle board, 62 x 40 cm, is seen whole on every screen, and the view never comes nearer than it stood
	constexpr float Fov = 64.f;
	constexpr double Nearest = 59.7;
	const FVector2D HalfBoard(31.0, 20.0);
	for (const float Aspect : { 4.f / 3.f, 5.f / 4.f, 16.f / 10.f, 16.f / 9.f, 21.f / 9.f, 32.f / 9.f })
	{
		for (const bool bKeepsHeight : { true, false })
		{
			const FVector2D Seen = FRocketFraming::HalfView(Fov, Aspect, bKeepsHeight);
			const double Far = FRocketFraming::Distance(HalfBoard, Seen, Nearest);
			TestTrue(FString::Printf(TEXT("%.2f:1, %s: the board fits"), Aspect, bKeepsHeight ? TEXT("height kept") : TEXT("width kept")),
				Far >= Nearest && Seen.X * Far >= HalfBoard.X && Seen.Y * Far >= HalfBoard.Y);
			AddInfo(FString::Printf(TEXT("%.2f:1 %s: %.1f cm"), Aspect, bKeepsHeight ? TEXT("height kept") : TEXT("width kept"), Far));
		}
	}
	TestTrue(TEXT("On 16:9 it stands where it stood"), FMath::IsNearlyEqual(FRocketFraming::Distance(HalfBoard, FRocketFraming::HalfView(Fov, 16.f / 9.f, true), Nearest), Nearest, 0.01));
	return true;
}

#endif
