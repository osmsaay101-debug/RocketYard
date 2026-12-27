// G-227 without starting the game: what lies how deep in the mine, on many days, for every size of team.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.MinePlan; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYMinePlanTest, "RocketYard.MinePlan", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYMinePlanTest::RunTest(const FString& Parameters)
{
	const ADailyCave* Cave = GetDefault<ADailyCave>(); // for its tables
	constexpr int32 Seeds = 12;
	constexpr float CartHalf = 60.f; // half its width and a hand's breadth
	for (const int32 Team : { 1, 2, 3, 4, 6, 8 })
	{
		const int32 Quota = 10 * Team; // the smallest day
		float Beds[5] = { 0.f, 0.f, 0.f, 0.f, 0.f };
		int32 LeastStone = 100000;
		int32 MostEntrance = 0;
		float NearestSolid = 1.0e6f;
		float NearestCart = 1.0e6f;
		int32 Bad[7] = { 0, 0, 0, 0, 0, 0, 0 };
		for (int32 Day = 1; Day <= 4; ++Day)
		{
			for (int32 Seed = 1; Seed <= Seeds; ++Seed)
			{
				const FDailyCaveOrder Order = Cave->OrderFor(Day, Seed * 7919 + Day, Team);
				FDailyCaveLayout Plan;
				Plan.Make(Order);
				int32 Entrance = 0;
				int32 All = 0;
				int32 WallGems = 0;
				int32 RoomGems = 0;
				const FCaveRoom* Last = Plan.Rooms.FindByPredicate([](const FCaveRoom& R) { return R.Kind == ECaveRoom::Treasure; });
				for (const FCaveRock& R : Plan.Rocks)
				{
					const FVector2D At(R.At);
					const ECaveZone Zone = Plan.ZoneAt(At);
					const int32 Stone = Order.StoneBySize[R.Size];
					All += R.bLoose ? 0 : Stone;
					Entrance += Zone == ECaveZone::Entrance ? Stone : 0;
					const bool bBed = Order.Beds.IsValidIndex(R.Bed);
					const bool bGem = bBed && Order.Beds[R.Bed].bPeel;
					Beds[bBed ? FMath::Min<int32>(R.Bed, 3) : 4] += 1.f / (4 * Seeds);
					Bad[0] += Zone == ECaveZone::Entrance && bBed && (R.Bed != 0 || R.Size > 0) ? 1 : 0; // row 0 = silver
					Bad[1] += bGem && (Zone != ECaveZone::Deep || R.Size == 0) ? 1 : 0;
					if (bGem)
					{
						WallGems += Plan.OpenDistance(At, false) < 0.5f * R.Radius() ? 1 : 0;
						RoomGems += Last && FVector2D::Distance(At, FVector2D(Last->At)) < Last->Radius + 30.f ? 1 : 0;
					}
					NearestSolid = FMath::Min(NearestSolid, static_cast<float>(FVector2D::Distance(At, FVector2D(Plan.NearestOnTrack(At)))) - R.Radius());
				}
				for (const FCaveCart& C : Plan.Carts)
				{
					NearestCart = FMath::Min(NearestCart, static_cast<float>(FVector2D::Distance(FVector2D(C.At), FVector2D(Plan.NearestOnTrack(FVector2D(C.At))))));
				}
				struct FSolid { ECaveProp Prop; float Half; };
				for (const FSolid& S : { FSolid{ ECaveProp::Crates, 60.f }, FSolid{ ECaveProp::Sacks, 56.f }, FSolid{ ECaveProp::Stalagmites, 60.f }, FSolid{ ECaveProp::Pillar, 60.f }, FSolid{ ECaveProp::Lever, 42.f }, FSolid{ ECaveProp::LanternPost, 17.f } })
				{
					for (const FTransform& T : Plan.Props[static_cast<int32>(S.Prop)])
					{
						if (T.GetLocation().Z < 300.0) // not those of the upper station
						{
							const FVector2D At(T.GetLocation());
							NearestSolid = FMath::Min(NearestSolid, static_cast<float>(FVector2D::Distance(At, FVector2D(Plan.NearestOnTrack(At)))) - S.Half);
						}
					}
				}
				for (const FVector& F : Plan.Finds)
				{
					Bad[2] += Plan.ZoneAt(FVector2D(F)) != ECaveZone::Middle ? 1 : 0;
				}
				for (int32 i = 0; i < Plan.Places.Num(); ++i)
				{
					Bad[3] += Plan.ZoneAt(FVector2D(Plan.PlaceMiddle(i))) == ECaveZone::Entrance ? 1 : 0;
				}
				Bad[4] += Last ? 0 : 1;
				if (Last)
				{
					// Behind the far end, no other place lies further in, soil all round it
					Bad[4] += Plan.DepthAt(FVector2D(Last->At)) < 0.99f || Plan.SoilEdge(FVector2D(Last->At)) > -Last->Radius ? 1 : 0;
				}
				Bad[5] += WallGems == 0 ? 1 : 0;
				Bad[6] += Last && RoomGems == 0 ? 1 : 0;
				LeastStone = FMath::Min(LeastStone, All);
				MostEntrance = FMath::Max(MostEntrance, Entrance);

				FDailyCaveLayout Again;
				Again.Make(Order);
				bool bSame = Again.Rocks.Num() == Plan.Rocks.Num();
				for (int32 i = 0; bSame && i < Plan.Rocks.Num(); ++i)
				{
					bSame = Again.Rocks[i].Bed == Plan.Rocks[i].Bed && Again.Rocks[i].At == Plan.Rocks[i].At;
				}
				TestTrue(TEXT("the same order gives the same stones with the same beds"), bSame);
			}
		}
		AddInfo(FString::Printf(TEXT("%d prisoners, a day: %.1f silver, %.1f gold, %.1f diamond, %.1f emerald, %.1f plain; at least %d stone of %d, at most %d at the entrance; solid things %.0f cm and old carts %.0f cm from the track"),
			Team, Beds[0], Beds[1], Beds[2], Beds[3], Beds[4], LeastStone, Quota, MostEntrance, NearestSolid, NearestCart));
		const FString Name = FString::Printf(TEXT("%d prisoners: "), Team);
		TestEqual(Name + TEXT("only plain stone or a small silver bed at the entrance"), Bad[0], 0);
		TestEqual(Name + TEXT("crystals only deep in, in stones with veins"), Bad[1], 0);
		TestEqual(Name + TEXT("odd finds only half way"), Bad[2], 0);
		TestEqual(Name + TEXT("nothing hidden at the entrance"), Bad[3], 0);
		TestEqual(Name + TEXT("the last room lies at the very bottom"), Bad[4], 0);
		TestEqual(Name + TEXT("a crystal looks out of the deep corridor's wall"), Bad[5], 0);
		TestEqual(Name + TEXT("and one stands in the last room"), Bad[6], 0);
		TestTrue(Name + TEXT("the entrance gives at most 40 percent of the quota"), MostEntrance <= 0.4f * Quota);
		TestTrue(Name + TEXT("the mine has far more stone than the quota"), LeastStone >= 1.5f * Quota);
		TestTrue(Name + TEXT("nothing the cart could hit"), NearestSolid > CartHalf);
		TestTrue(Name + TEXT("old carts stand far from the track"), NearestCart > 300.f);
	}
	return true;
}

#endif
