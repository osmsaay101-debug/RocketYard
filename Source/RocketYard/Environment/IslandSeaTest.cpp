#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Environment/IslandSafety.h"
#include "Environment/OpenSeaShark.h"

// G-169: who is below the island and where he is put back to
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYIslandSafetyTest, "RocketYard.IslandSea.Safety", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYIslandSafetyTest::RunTest(const FString& Parameters)
{
	const FIslandSafetyRow R;
	FIslandPlace Place;
	Place.Z = 300.0;
	TestFalse(TEXT("On open ground nothing is over him"), Place.IsBelow(R));
	Place.LooksUp = Place.LooksDown = 1;
	TestFalse(TEXT("Under an overhang there is a ceiling and a top"), Place.IsBelow(R));
	Place.LooksDown = 0;
	TestTrue(TEXT("Under the shell there is only the top"), Place.IsBelow(R));
	Place.LooksUp = 3;
	Place.LooksDown = 2;
	TestTrue(TEXT("Under the shell and under an overhang"), Place.IsBelow(R));
	Place.bInDailyMine = true;
	Place.Z = -1500.0;
	TestFalse(TEXT("The day's mine is as deep as it likes"), Place.IsBelow(R));
	Place.bInDailyMine = false;
	Place.bInPortalMine = true;
	Place.Z = 190.0;
	TestFalse(TEXT("On the floor of the mine behind the portal"), Place.IsBelow(R));
	Place.Z = R.LowestMineZ - 10.0;
	TestTrue(TEXT("Fallen through that floor"), Place.IsBelow(R));
	Place.bInRoom = true;
	TestFalse(TEXT("In a hall that was built into the ground"), Place.IsBelow(R));

	TestTrue(TEXT("First back to where he stood"), URYIslandSafety::ChooseWayBack(R, 1, true, 400.0) == EIslandWayBack::LastPlace);
	TestTrue(TEXT("Not halfway round the island"), URYIslandSafety::ChooseWayBack(R, 1, true, R.BackRange + 1.0) == EIslandWayBack::NearestGround);
	TestTrue(TEXT("He has never stood anywhere"), URYIslandSafety::ChooseWayBack(R, 1, false, 0.0) == EIslandWayBack::NearestGround);
	TestTrue(TEXT("Not twice to the same place"), URYIslandSafety::ChooseWayBack(R, 2, true, 400.0) == EIslandWayBack::NearestGround);
	TestTrue(TEXT("The third time to the dorm"), URYIslandSafety::ChooseWayBack(R, 3, true, 400.0) == EIslandWayBack::Dorm);

	FRYShore Shore;
	TestEqual(TEXT("Without a shore no distance"), Shore.Distance(FVector2D(5000.0, 0.0)), -1.0);
	Shore.Step = 300.f;
	Shore.Points = { FVector2f(0.f, 0.f), FVector2f(1000.f, 0.f) };
	FVector2D Nearest;
	TestEqual(TEXT("From the edge of the nearest point"), Shore.Distance(FVector2D(1000.0, 2000.0), &Nearest), 1850.0, 0.1);
	TestEqual(TEXT("That point"), Nearest.X, 1000.0, 0.1);
	TestEqual(TEXT("On the shore"), Shore.Distance(FVector2D(100.0, 0.0)), 0.0);
	return true;
}

namespace IslandSeaLocal
{
	/** The shore is the line x = 0, the open sea is where x is large */
	struct FBot
	{
		FVector2D At = FVector2D::ZeroVector;
		FVector2D Way = FVector2D::ZeroVector;
		bool bSwims = true;

		FOpenSeaRules Rules;
		FOpenSeaCourse Course;
		float Time = 0.f;
		float DryFor = 0.f;
		float RoseAt = -1.f, ChargedAt = -1.f, BittenAt = -1.f, LeftAt = -1.f;
		float ChargedShore = 0.f, BittenShore = 0.f;
		float Nearest = 1.e6f;
		float Fastest = 0.f, Sharpest = 0.f;

		/** Until it is over or Most seconds have passed; Think steers him: his speed (cm/s) */
		void Run(const FOpenSeaSharkRow& R, float Dt, float Most, TFunctionRef<FVector2D(FBot&)> Think)
		{
			for (; Time < Most && LeftAt < 0.f; Time += Dt)
			{
				Way = Rules.Phase == EOpenSeaSharkPhase::Biting ? FVector2D::ZeroVector : Think(*this);
				At += Way * Dt;
				FOpenSeaLook Look;
				Look.At = At;
				Look.Way = Way;
				Look.Shore = static_cast<float>(At.X);
				Look.Homeward = static_cast<float>(-Way.X);
				Look.DryFor = DryFor = bSwims ? 0.f : DryFor + Dt;
				if (RoseAt < 0.f)
				{
					if (FOpenSeaRules::ComesUp(R, Look.Shore))
					{
						RoseAt = Time;
						Course.Begin(R, Look, 1.f);
					}
					continue;
				}
				Look.Apart = static_cast<float>(FVector2D::Distance(At, Course.At));
				Look.ToMouth = static_cast<float>(FVector2D::Distance(At, Course.Mouth(R)));
				if (Rules.Phase == EOpenSeaSharkPhase::Circling && Rules.Age > R.RiseSeconds)
				{
					Nearest = FMath::Min(Nearest, Look.Apart);
				}
				if (Rules.Step(R, Look, Dt))
				{
					float& When = Rules.Phase == EOpenSeaSharkPhase::Charging ? ChargedAt : Rules.Phase == EOpenSeaSharkPhase::Biting ? BittenAt : LeftAt;
					When = Time;
					ChargedShore = Rules.Phase == EOpenSeaSharkPhase::Charging ? Look.Shore : ChargedShore;
					BittenShore = Rules.Phase == EOpenSeaSharkPhase::Biting ? Look.Shore : BittenShore;
				}
				Course.Go(R, Rules, Look, Dt);
				Fastest = FMath::Max(Fastest, Course.Speed);
				Sharpest = FMath::Max(Sharpest, FMath::Abs(Course.YawRate));
			}
		}
	};
}

// G-169: when the shark of the open sea comes, when it bites and whom it leaves alone
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYOpenSeaSharkTest, "RocketYard.IslandSea.Shark", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYOpenSeaSharkTest::RunTest(const FString& Parameters)
{
	using IslandSeaLocal::FBot;
	const FOpenSeaSharkRow& R = FOpenSeaSharkRow::Get(); // the table's numbers: these are the ones people swim with
	TestTrue(TEXT("It leaves nearer to the shore than it comes up, and bites farther out"), R.CalmDistance < R.WarnDistance && R.WarnDistance < R.BiteDistance);
	TestTrue(TEXT("Its widest circle does not reach the shore"), R.CircleWide * 1.25f + R.FollowSlack < R.CalmDistance);

	for (const float Dt : { 1.f / 60.f, 1.f / 15.f })
	{
		const FString At = FString::Printf(TEXT(" (%.0f fps)"), 1.f / Dt);

		FBot Out;
		Out.Run(R, Dt, 90.f, [](FBot&) { return FVector2D(300.0, 0.0); });
		AddInfo(FString::Printf(TEXT("Straight out%s: up after %.1f s, charge %.1f, bite %.1f at %.0f cm"), *At, Out.RoseAt, Out.ChargedAt, Out.BittenAt, Out.BittenShore));
		TestTrue(TEXT("Straight out: bitten") + At, Out.BittenAt > 0.f);
		TestTrue(TEXT("Straight out: time to turn back") + At, Out.ChargedAt - Out.RoseAt >= R.RiseSeconds);
		TestTrue(TEXT("Straight out: not far behind the limit") + At, Out.BittenShore < R.BiteDistance + 300.f * (R.ChargeSecondsMost + 0.5f));
		TestTrue(TEXT("Straight out: it caught him itself") + At, Out.BittenAt - Out.ChargedAt < R.ChargeSecondsMost);
		TestTrue(TEXT("It never swims faster than its charge") + At, Out.Fastest <= R.ChargeSpeed + 1.f);
		TestTrue(TEXT("It never spins") + At, Out.Sharpest <= 500.f);

		FBot Back;
		Back.Run(R, Dt, 90.f, [](FBot& B) { return FVector2D(B.RoseAt >= 0.f && B.Time > B.RoseAt + 3.f ? -220.0 : 300.0, 0.0); });
		AddInfo(FString::Printf(TEXT("Turns back%s: leaves after %.1f s, was as near as %.0f cm"), *At, Back.LeftAt, Back.Nearest));
		TestTrue(TEXT("Turns back: it leaves him alone") + At, Back.LeftAt > 0.f && Back.ChargedAt < 0.f);
		TestTrue(TEXT("Turns back: it never stands in his way") + At, Back.Nearest > R.TooNear);

		FBot Stays;
		Stays.Run(R, Dt, 90.f, [&R](FBot& B) { return FVector2D(B.At.X < R.WarnDistance + 200.f ? 300.0 : 0.0, 0.0); });
		TestTrue(TEXT("Treads water: its patience ends") + At, Stays.ChargedAt - Stays.RoseAt >= R.Patience && Stays.BittenAt > 0.f);

		FBot Bold;
		bool bAfterIt = false; // from far enough out: nearer to the shore the hunt leads him home, and there it leaves
		Bold.Run(R, Dt, 90.f, [&R, &bAfterIt](FBot& B)
		{
			bAfterIt = bAfterIt || B.At.X > R.WarnDistance + 800.f;
			return bAfterIt ? (B.Course.At - B.At).GetSafeNormal() * 300.0 : FVector2D(300.0, 0.0);
		});
		AddInfo(FString::Printf(TEXT("Swims at it%s: charge %.1f s after it came up"), *At, Bold.ChargedAt - Bold.RoseAt));
		TestTrue(TEXT("Swims at it: bitten sooner than its patience") + At, Bold.BittenAt > 0.f && Bold.ChargedAt - Bold.RoseAt < R.Patience && Bold.ChargedShore < R.BiteDistance);

		FBot Along;
		Along.Run(R, Dt, 90.f, [&R](FBot& B) { return FVector2D(B.At.X < R.WarnDistance + 200.f ? 300.0 : 0.0, 300.0); });
		TestTrue(TEXT("Along the shore: time to turn back") + At, Along.ChargedAt - Along.RoseAt >= 2.f * R.RiseSeconds - 2.f * Dt);

		FBot Climbs;
		Climbs.Run(R, Dt, 90.f, [](FBot& B)
		{
			B.bSwims = B.RoseAt < 0.f || B.Time < B.RoseAt + 4.f; // out of the water, onto a ship
			return FVector2D(B.bSwims ? 100.0 : 0.0, 0.0);
		});
		TestTrue(TEXT("Climbs out: it leaves") + At, Climbs.LeftAt > 0.f && Climbs.BittenAt < 0.f);

		FBot Dodges;
		Dodges.Run(R, Dt, 90.f, [](FBot& B)
		{
			return B.ChargedAt < 0.f ? FVector2D(300.0, 0.0) : FVector2D(0.0, FMath::Fmod(B.Time, 1.2f) < 0.6f ? 300.0 : -300.0);
		});
		TestTrue(TEXT("Dodges: it has him in the end") + At, Dodges.BittenAt > 0.f && Dodges.BittenAt - Dodges.ChargedAt < R.ChargeSecondsMost + 0.2f);
	}

	FBot Beach;
	Beach.Run(R, 0.05f, 60.f, [&R](FBot& B) { return FVector2D(300.0 * FMath::Sin(B.Time * 0.3), 100.0); });
	TestTrue(TEXT("Near the beach nothing comes up"), Beach.RoseAt < 0.f);
	return true;
}

#endif
