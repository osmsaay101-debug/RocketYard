// G-354 without starting the game: whoever pushes back and lets go of the gas in a rage splits the stone, whoever does not loses the drill,
// two are better than one unless they push against each other; and the bays of the mine lie off the track, open to the corridor.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.RockDrill; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"
#include "WorkStations/RockDrill.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRockDrillTest, "RocketYard.RockDrill", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RockDrillTest
{
	constexpr float Frame = 1.f / 60.f;
	constexpr int32 Fights = 60;

	struct FHands
	{
		/** He sees and hears it so late (s), and closes so much of the gap in a second */
		float Late = 0.28f;
		float Quick = 2.2f;
		bool bLetsGo = true;
		int32 Crew = 1;
		bool bAgainst = false;
	};

	struct FResult { int32 Won = 0; float Seconds = 0.f; };

	FResult Play(const FRYDrillRules& Rules, const FHands& Hands)
	{
		FResult All;
		for (int32 Seed = 1; Seed <= Fights; ++Seed)
		{
			FRYDrillFight Fight;
			Fight.Begin(Rules, 0.f, Seed * 131);
			TArray<TPair<float, bool>> Seen;
			const int32 Delay = FMath::Max(1, FMath::RoundToInt(Hands.Late / Frame));
			ERYDrillEnd End = ERYDrillEnd::None;
			float Time = 0.f;
			for (; End == ERYDrillEnd::None && Time < 240.f; Time += Frame)
			{
				Seen.Add({ Fight.Slip, Fight.Phase != ERYDrillPhase::Calm });
				const TPair<float, bool> Knows = Seen[FMath::Max(0, Seen.Num() - Delay)];
				const float Push = FMath::Clamp(-Knows.Key * Hands.Quick, -1.6f, 1.6f) * Frame;
				const bool bGas = !(Hands.bLetsGo && Knows.Value);
				End = Fight.Step(Rules, Frame, bGas, Push, Hands.Crew < 2 ? 0.f : (Hands.bAgainst ? FMath::Sin(Time * 3.f) * 2.5f * Frame : Push), Hands.Crew);
				if (Hands.bAgainst)
				{
					End = End == ERYDrillEnd::None ? Fight.Step(Rules, 0.0001f, bGas, -FMath::Sin(Time * 3.f) * 2.5f * Frame, 0.f, Hands.Crew) : End;
				}
			}
			All.Won += End == ERYDrillEnd::Split ? 1 : 0;
			All.Seconds += Time / Fights;
		}
		return All;
	}
}

bool FRYRockDrillTest::RunTest(const FString& Parameters)
{
	using namespace RockDrillTest;
	const FRYDrillRules& Rules = FRYDrillRules::Get();
	FHands Good, Slow, Stubborn, Idle, Two, Against;
	Slow.Late = 0.5f; Slow.Quick = 1.f;
	Stubborn.bLetsGo = false;
	Idle.Quick = 0.f; Idle.bLetsGo = false;
	Two = Slow; Two.Crew = 2;
	Against.Crew = 2; Against.bAgainst = true;
	const FResult RGood = Play(Rules, Good), RSlow = Play(Rules, Slow), RStubborn = Play(Rules, Stubborn), RIdle = Play(Rules, Idle), RTwo = Play(Rules, Two), RAgainst = Play(Rules, Against);
	AddInfo(FString::Printf(TEXT("of %d fights: good hands %d (%.0f s), slow hands %d (%.0f s), never lets go %d (%.0f s), does nothing %d (%.0f s), two slow ones %d (%.0f s), two against each other %d (%.0f s)"), Fights,
		RGood.Won, RGood.Seconds, RSlow.Won, RSlow.Seconds, RStubborn.Won, RStubborn.Seconds, RIdle.Won, RIdle.Seconds, RTwo.Won, RTwo.Seconds, RAgainst.Won, RAgainst.Seconds));
	TestTrue(TEXT("good hands nearly always win"), RGood.Won >= Fights * 9 / 10);
	TestTrue(TEXT("who never lets go loses it"), RStubborn.Won <= Fights / 10);
	TestTrue(TEXT("who does nothing loses it"), RIdle.Won == 0);
	TestTrue(TEXT("two slow ones are at least as good as one"), RTwo.Won >= RSlow.Won);
	TestTrue(TEXT("two against each other lose it"), RAgainst.Won < RGood.Won / 2);

	const ADailyCave* Cave = GetDefault<ADailyCave>();
	int32 Missing = 0, Bad = 0, Plans = 0;
	float NearestStone = 1.0e6f, NearestDrill = 1.0e6f, NearestPost = 1.0e6f;
	for (const int32 Team : { 1, 2, 4, 8 })
	{
		for (int32 Seed = 1; Seed <= 40; ++Seed, ++Plans)
		{
			const FDailyCaveOrder Order = Cave->OrderFor(1 + Seed % 4, Seed * 7919, Team);
			FDailyCaveLayout Plan;
			Plan.Make(Order);
			Missing += Order.HardStones - Plan.Bays.Num();
			for (const FCaveBay& Bay : Plan.Bays)
			{
				auto FromTrack = [&Plan](const FVector& At) { return static_cast<float>(FVector2D::Distance(FVector2D(At), FVector2D(Plan.NearestOnTrack(FVector2D(At))))); };
				NearestStone = FMath::Min(NearestStone, FromTrack(Bay.Stone.GetLocation()) - 95.f);
				NearestDrill = FMath::Min(NearestDrill, FromTrack(Bay.Drill.GetLocation()) - 63.f);
				const FVector Stands = Bay.Stone.TransformPosition(FVector(233.0, 0.0, 0.0));
				NearestPost = FMath::Min(NearestPost, FromTrack(Stands) - 40.f);
				Bad += Plan.OpenDistance(FVector2D(Stands), false) > -45.f || Plan.OpenDistance(FVector2D(Bay.Drill.GetLocation()), false) > -45.f ? 1 : 0;
				Bad += Plan.Rocks.ContainsByPredicate([&Stands](const FCaveRock& R) { return FVector2D::Distance(FVector2D(R.At), FVector2D(Stands)) < R.Radius() + 40.f; }) ? 1 : 0;
			}
		}
	}
	AddInfo(FString::Printf(TEXT("%d plans: %d bays missing; from the track: stones %.0f, the drill %.0f, who works there %.0f cm"), Plans, Missing, NearestStone, NearestDrill, NearestPost));
	TestTrue(TEXT("hardly a bay is missing"), Missing <= Plans / 10);
	TestEqual(TEXT("one can stand before every stone"), Bad, 0);
	TestTrue(TEXT("stone and drill are far from the rails"), FMath::Min(NearestStone, NearestDrill) > 65.f);
	TestTrue(TEXT("the cart does not hit who works there"), NearestPost > 62.f);
	return true;
}

#endif
