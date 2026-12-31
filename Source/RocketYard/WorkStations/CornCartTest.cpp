// G-362 without starting the game: a cage that is only full holds, one cob too many bursts it in time and many more at once; it follows the way he
// walks but does not turn round when he pulls it; a row gives about a day's corn; and a cob from a full cage flies much farther.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.CornCart; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "WorkStations/CornCartRules.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCornCartTest, "RocketYard.CornCart", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace CornCartTest
{
	/** Seconds until it bursts, or 100 */
	float Holds(const FRYCornCartRules& Rules, int32 Cobs)
	{
		FRYCornCage Cage;
		Cage.Cobs = Cobs;
		float Time = 0.f;
		while (Time < 100.f && Cage.Step(Rules, 0.05f))
		{
			Time += 0.05f;
		}
		return Time;
	}

	/** How far from the pipe a cob comes down when he looks straight ahead */
	double Reach(const FRYCornCartRules& Rules, int32 Cobs)
	{
		FRYCornCage Cage;
		Cage.Cobs = Cobs;
		FVector At(0.0, 0.0, 150.0), Speed = FRotator(Rules.Lift, 0.f, 0.f).Vector() * Cage.ThrowSpeed(Rules);
		while (At.Z > 0.0)
		{
			CornCartRules::Fly(At, Speed, 1.f / 60.f);
		}
		return At.X;
	}
}

bool FRYCornCartTest::RunTest(const FString& Parameters)
{
	using namespace CornCartTest;
	const FRYCornCartRules& Rules = FRYCornCartRules::Get();
	TestTrue(TEXT("the table is there"), !Rules.Park.IsZero());

	const float Full = Holds(Rules, Rules.Full), One = Holds(Rules, Rules.Full + 1), Some = Holds(Rules, Rules.Full + 4), All = Holds(Rules, Rules.Most);
	AddInfo(FString::Printf(TEXT("full %.1f s, one more %.1f s, four more %.1f s, the most %.1f s"), Full, One, Some, All));
	TestTrue(TEXT("a full cage holds"), Full >= 99.f);
	TestTrue(TEXT("too full it bursts, sooner the fuller"), One < 30.f && Some < One && All <= 0.05f);

	FRYCornCage Cage;
	Cage.Cobs = 3;
	Cage.Gold = 1;
	TestTrue(TEXT("the golden one comes first, and only once"), Cage.TakeOne() && !Cage.TakeOne() && Cage.Cobs == 1);

	const double Near = Reach(Rules, 1), Far = Reach(Rules, Rules.Full);
	AddInfo(FString::Printf(TEXT("a cob flies %.0f .. %.0f cm"), Near, Far));
	TestTrue(TEXT("from a full cage it flies farther"), Far > Near * 2.0 && Near > 300.0);

	TestEqual(TEXT("it turns after him"), CornCartRules::Heading(0.f, FVector(0.0, 200.0, 0.0), 100.f, 0.5f), 50.f, 0.1f);
	TestEqual(TEXT("pulled back it keeps its way"), CornCartRules::Heading(0.f, FVector(-200.0, 0.0, 0.0), 100.f, 0.5f), 0.f, 0.1f);
	TestEqual(TEXT("standing it does not turn"), CornCartRules::Heading(30.f, FVector(0.0, 5.0, 0.0), 100.f, 0.5f), 30.f, 0.1f);

	int32 Cobs = 0, Stones = 0, Moles = 0, Same = 0;
	constexpr int32 Many = 4000;
	for (int32 i = 0; i < Many; ++i)
	{
		const CornCartRules::FSquare Now = CornCartRules::InSquare(Rules, 777 + i / 400, 3, i % 400), Next = CornCartRules::InSquare(Rules, 777 + i / 400, 4, i % 400);
		Cobs += Now.bCob;
		Stones += Now.bStone;
		Moles += Now.bMole;
		Same += Now.bCob == Next.bCob;
	}
	AddInfo(FString::Printf(TEXT("of %d squares: %d cobs, %d stones, %d moles"), Many, Cobs, Stones, Moles));
	TestTrue(TEXT("squares are as the table says"), FMath::Abs(Cobs / static_cast<float>(Many) - Rules.CobShare) < 0.04f && FMath::Abs(Stones / static_cast<float>(Many) - Rules.StoneShare) < 0.015f);
	TestTrue(TEXT("tomorrow they are others"), Same < Many * 0.75f);
	return true;
}

#endif
