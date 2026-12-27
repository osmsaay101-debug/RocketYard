// G-157 without starting the game: where the veins of the stones open, what a blow counts, and the cracks that are drawn on them.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.RockVein; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Engine/StaticMesh.h"
#include "StaticMeshResources.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/RockVein.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYRockVeinTest, "RocketYard.RockVein", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYRockVeinTest::RunTest(const FString& Parameters)
{
	TestNull(TEXT("a small stone has no vein"), FRockShape::Of(0, 0));
	static const TCHAR* Names[4] = { TEXT("M1"), TEXT("M2"), TEXT("L1"), TEXT("L2") };
	auto Everywhere = [](const FVector&, const FVector&) { return true; };
	for (int32 n = 0; n < 4; ++n)
	{
		const FString Name = FString(Names[n]) + TEXT(": ");
		const FRockShape* Shape = FRockShape::Of(1 + n / 2, n % 2);
		if (!TestNotNull(*(Name + TEXT("has a shape")), Shape))
		{
			continue;
		}
		int32 Good = 0;
		for (int32 i = 0; i < FRockShape::NumSlots; ++i)
		{
			Good += Shape->GetSlot(i).bGood ? 1 : 0;
		}
		TestTrue(FString::Printf(TEXT("%splaces for a vein (%d of %d)"), *Name, Good, FRockShape::NumSlots), Good >= 30);

		// The table is the drawn stone: turned or mirrored it would be far off
		const FString Path = FString::Printf(TEXT("/Game/Art/DailyCave/SM_BreakRock_%s.SM_BreakRock_%s"), Names[n], Names[n]);
		const UStaticMesh* Drawn = LoadObject<UStaticMesh>(nullptr, *Path);
		if (TestNotNull(*(Name + TEXT("has a mesh")), Drawn) && Drawn->GetRenderData() && Drawn->GetRenderData()->LODResources.Num() > 0)
		{
			const FPositionVertexBuffer& Points = Drawn->GetRenderData()->LODResources[0].VertexBuffers.PositionVertexBuffer;
			int32 Near = 0;
			int32 Turned = 0;
			int32 All = 0;
			const double Close = n < 2 ? 4.0 : 8.0; // a step of the table is about 4 cm on a medium stone and 8 cm on a large one
			for (uint32 i = 0; i < Points.GetNumVertices() && Points.GetVertexData(); ++i)
			{
				const FVector P(Points.VertexPosition(i));
				if (P.Z > 20.0)
				{
					++All;
					Near += FVector::Dist(Shape->Surface(Shape->WayTo(P)), P) < Close ? 1 : 0;
					const FVector Other(-P.Y, P.X, P.Z);
					Turned += FVector::Dist(Shape->Surface(Shape->WayTo(Other)), Other) < Close ? 1 : 0;
				}
			}
			AddInfo(FString::Printf(TEXT("%s%d of %d corners of the drawn stone lie on the table's surface, %d when it is turned"), *Name, Near, All, Turned));
			TestTrue(Name + TEXT("the table is the drawn stone"), All == 0 || (Near > 0.8f * All && Near > 1.5f * Turned));
		}

		// The place a blow meets: on the surface, on the side it came from
		for (int32 k = 0; k < 12; ++k)
		{
			const FVector From = Shape->Middle + FRotator(10.f, 30.f * k, 0.f).Vector() * 170.0;
			const FVector Met = Shape->Meet(From, Shape->Middle - From);
			TestTrue(Name + TEXT("a blow meets the surface"), FMath::Abs(FVector::Dist(Met, Shape->Middle) - Shape->Reach(Met - Shape->Middle)) < 0.5);
			TestTrue(Name + TEXT("from the side it came from"), FVector::DotProduct((Met - Shape->Middle).GetSafeNormal(), (From - Shape->Middle).GetSafeNormal()) > 0.97);
		}

		// The choice: the same on every machine, on the open side, somewhere else after a blow
		const FTransform Stone(FRotator(0.f, 40.f * n, 0.f), FVector(300.0, -200.0, -4.0), FVector(0.95));
		auto OpenSide = [](const FVector&, const FVector& Out) { return Out.X > 0.3; };
		int32 HisSide = 0;
		int32 Different = 0;
		int32 Before = INDEX_NONE;
		for (int32 Seed = 1; Seed <= 100; ++Seed)
		{
			FRockVeinAsk Ask;
			Ask.Seed = Seed * 7919;
			Ask.Rock = Seed % 9;
			const int32 Slot = FRockVein::Choose(*Shape, Stone, Ask, OpenSide);
			TestEqual(Name + TEXT("asked twice, the same place"), FRockVein::Choose(*Shape, Stone, Ask, OpenSide), Slot);
			if (!TestTrue(Name + TEXT("an open side has a place"), Shape->HasSlot(Slot)))
			{
				break;
			}
			TestTrue(Name + TEXT("it is on the open side"), Stone.TransformVectorNoScale(Shape->GetSlot(Slot).Normal).X > 0.0);
			const double Up = Shape->GetSlot(Slot).Spot.Z * 0.95;
			TestTrue(Name + TEXT("a pick gets there"), Up >= FRockVein::Lowest && Up <= FRockVein::Highest);
			Different += Slot != Before ? 1 : 0;
			Before = Slot;

			Ask.Stage = 1;
			Ask.Last = Slot;
			const int32 Next = FRockVein::Choose(*Shape, Stone, Ask, Everywhere);
			TestTrue(Name + TEXT("struck, it opens far enough away"), Shape->HasSlot(Next) && FVector::Dist(Shape->GetSlot(Next).Spot, Shape->GetSlot(Slot).Spot) * 0.95 >= Ask.Move);
			Ask.bEye = true;
			Ask.Eye = Stone.GetLocation() + FVector(-250.0, 0.0, 150.0);
			const int32 His = FRockVein::Choose(*Shape, Stone, Ask, Everywhere);
			HisSide += Shape->HasSlot(His) && Stone.TransformVectorNoScale(Shape->GetSlot(His).Normal).X < 0.0 ? 1 : 0;
		}
		TestTrue(FString::Printf(TEXT("%snot always the same place (%d of 100)"), *Name, Different), Different > 60);
		TestTrue(FString::Printf(TEXT("%smostly before whoever strikes, not always (%d of 100)"), *Name, HisSide), HisSide > 60 && HisSide < 100);
		TestEqual(Name + TEXT("in the soil there is no place"), FRockVein::Choose(*Shape, Stone, FRockVeinAsk(), [](const FVector&, const FVector&) { return false; }), static_cast<int32>(INDEX_NONE));

		// The cracks: whole triangles that lie on the stone; only the vein glows
		int32 Slot = FRockVein::Choose(*Shape, FTransform::Identity, FRockVeinAsk(), Everywhere);
		TArray<FRockMark> Marks;
		for (int32 k = 0; k < 8; ++k)
		{
			FRockMark& M = Marks.AddDefaulted_GetRef();
			M.From = FRotator(-20.f + 9.f * k, 45.f * k, 0.f).Vector();
			M.To = Shape->WayTo(Shape->GetSlot(Slot).Spot);
			M.Seed = 100 + k;
			M.bSpent = k == 5;
		}
		for (const bool bGlow : { true, false })
		{
			FRockCracks Lines;
			FRockVein::Draw(*Shape, bGlow ? Slot : INDEX_NONE, 42, 1.f, bGlow ? TConstArrayView<FRockMark>() : TConstArrayView<FRockMark>(Marks), 1.f, Lines);
			bool bSound = Lines.Vertices.Num() > 0 && Lines.Triangles.Num() > 0 && Lines.Triangles.Num() % 3 == 0
				&& Lines.Normals.Num() == Lines.Vertices.Num() && Lines.UVs.Num() == Lines.Vertices.Num() && Lines.Colors.Num() == Lines.Vertices.Num();
			for (const int32 i : Lines.Triangles)
			{
				bSound &= Lines.Vertices.IsValidIndex(i);
			}
			int32 Red = 0;
			int32 Off = 0;
			for (int32 i = 0; i < Lines.Vertices.Num(); ++i)
			{
				bSound &= !Lines.Vertices[i].ContainsNaN() && !Lines.Normals[i].ContainsNaN();
				Red += Lines.Colors[i].R > 0 ? 1 : 0;
				Off += FMath::Abs(static_cast<float>(FVector::Dist(Lines.Vertices[i], Shape->Middle)) - Shape->Reach(Lines.Vertices[i] - Shape->Middle)) > 4.f ? 1 : 0;
			}
			TestTrue(Name + TEXT("the cracks are whole"), bSound);
			TestTrue(FString::Printf(TEXT("%sthey lie on the stone (%d of %d corners do not)"), *Name, Off, Lines.Vertices.Num()), Off < 0.15f * Lines.Vertices.Num());
			TestTrue(FString::Printf(TEXT("%sfew triangles (%d)"), *Name, Lines.Triangles.Num() / 3), Lines.Triangles.Num() / 3 < 2500);
			TestEqual(Name + TEXT("only the vein glows"), Red, bGlow ? Lines.Vertices.Num() : 0);
		}
	}

	// G-228: crystals. The glowing crack always opens beside them, never on them
	const FDailyCaveRow Peeling;
	for (int32 n = 0; n < 4; ++n)
	{
		const FString Name = FString(Names[n]) + TEXT(", crystals: ");
		const FRockShape& Shape = *FRockShape::Of(1 + n / 2, n % 2);
		const FTransform Stone(FRotator(0.f, 25.f * n, 0.f), FVector(100.0, 50.0, -4.0), FVector(0.95));
		const float NestReach = Peeling.GemReach * (n < 2 ? 0.9f : 1.25f);
		int32 Beside = 0;
		for (int32 Seed = 1; Seed <= 40; ++Seed)
		{
			const TArray<int32> Nests = FRockVein::Nests(Shape, Stone, 1 + n / 2, Seed * 7919, Seed);
			TestEqual(Name + TEXT("so many nests"), Nests.Num(), n < 2 ? 3 : 4);
			TestTrue(Name + TEXT("the same ones everywhere"), Nests == FRockVein::Nests(Shape, Stone, 1 + n / 2, Seed * 7919, Seed));
			FRockVeinAsk Ask;
			Ask.Seed = Seed;
			Ask.NestClear = Peeling.GemVeinReach + NestReach + 1.f;
			TArray<FVector> Points;
			for (const int32 Slot : Nests)
			{
				Ask.Nests.Add(Shape.GetSlot(Slot).Spot);
				Points.Add(Shape.GetSlot(Slot).Spot);
			}
			for (int32 Side = 0; Side < 4; ++Side) // from every side one of them is to be seen
			{
				const FVector Eye = FRotator(0.f, 90.f * Side, 0.f).Vector();
				Beside += Nests.ContainsByPredicate([&](int32 Slot) { return FVector::DotProduct(Shape.GetSlot(Slot).Normal, Eye) > 0.1; }) ? 1 : 0;
			}
			const int32 Vein = FRockVein::Choose(Shape, Stone, Ask, Everywhere);
			if (!TestTrue(Name + TEXT("there is room for a crack beside them"), Shape.HasSlot(Vein)))
			{
				continue;
			}
			// Precise: anywhere in the glowing crack is never a blow on a crystal. Rough: right onto a crystal
			const FVector Spot = Shape.GetSlot(Vein).Spot;
			const FVector In = -Shape.GetSlot(Vein).Normal;
			int32 Struck = INDEX_NONE;
			TestTrue(Name + TEXT("a precise blow is in the crack"), FRockVein::Peel(Spot, In, &Spot, Peeling.GemVeinReach, Points, NestReach, Struck) == FRockVein::EPeel::Crack && Struck == INDEX_NONE);
			for (int32 k = 0; k < Points.Num(); ++k)
			{
				TestTrue(Name + TEXT("a blow on a crystal meets that crystal"), FRockVein::Peel(Points[k], -Shape.GetSlot(Nests[k]).Normal, &Spot, Peeling.GemVeinReach, Points, NestReach, Struck) == FRockVein::EPeel::Crystal && Struck == k);
			}
			TestTrue(Name + TEXT("without a crack in reach nothing is precise"), FRockVein::Peel(Spot, In, nullptr, Peeling.GemVeinReach, Points, NestReach, Struck) == FRockVein::EPeel::Rough);
		}
		TestTrue(FString::Printf(TEXT("%sone of them looks at whoever comes (%d of 160)"), *Name, Beside), Beside > 145);
	}
	TestEqual(TEXT("only precise blows: perfect"), FRockVein::PeelWear(0, 12, 12, 0.6f, 3), 0);
	TestEqual(TEXT("one blow beside, all others precise: still perfect"), FRockVein::PeelWear(0, 12, 13, 0.6f, 3), 0);
	TestEqual(TEXT("one blow on the crystal: cracked"), FRockVein::PeelWear(1, 12, 13, 0.6f, 3), 1);
	TestEqual(TEXT("hammered anywhere: cracked"), FRockVein::PeelWear(0, 3, 12, 0.6f, 3), 1);
	TestEqual(TEXT("hammered onto the crystals: worst"), FRockVein::PeelWear(12, 0, 12, 0.6f, 3), 3);

	// What a blow counts, and when a find comes out whole
	TestEqual(TEXT("beside the vein"), FRockVein::Points(false, false, 3), 1);
	TestEqual(TEXT("on the vein"), FRockVein::Points(true, false, 3), 3);
	TestEqual(TEXT("beside, right after somebody else"), FRockVein::Points(false, true, 3), 2);
	TestEqual(TEXT("on the vein, right after somebody else"), FRockVein::Points(true, true, 3), 4);
	TestTrue(TEXT("60 percent from the vein is clean"), FRockVein::IsClean(3, 5, 0.6f));
	TestFalse(TEXT("less is not"), FRockVein::IsClean(3, 6, 0.6f));
	TestFalse(TEXT("never on the vein is not"), FRockVein::IsClean(0, 8, 0.6f));
	TestFalse(TEXT("nothing done is not"), FRockVein::IsClean(0, 0, 0.6f));

	// The numbers of the struct: only on veins a stone is clearly quicker than the 4 and 10 blows of before
	const FDailyCaveRow Set;
	TestTrue(TEXT("medium"), FMath::DivideAndRoundUp(Set.MediumHits, Set.VeinBlows) <= 2);
	TestTrue(TEXT("large"), FMath::DivideAndRoundUp(Set.LargeHits, Set.VeinBlows) <= 4);
	return true;
}

#endif
