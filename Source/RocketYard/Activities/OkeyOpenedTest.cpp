// G-174 without starting the game: what lies open on the okey table can be read from every stool. All the groups are there, none lies on another one,
// nothing on the table hides them, and they stand upright and large in the picture, on a wide screen and on a narrow one.
// G-207, G-208, G-209: from each stool his rack is in the lowest third of the picture, the others, the tea and the ashtrays are in it too; from above the
// whole table is. No tile touches another one, a glass or an ashtray, and all of his tiles stand between the ends of his rack.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Okey.Opened; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"

#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR

#include "Activities/OkeyTable.h"
#include "Algo/Reverse.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"

namespace RYOkeyOpenedTestLocal
{
	constexpr double TileLong = 4.0, TileWide = 2.9, TileThick = 1.1; // SM_OkeyTile

	FBox TileBox() { return FBox(FVector(-TileLong * 0.5, -TileWide * 0.5, 0.0), FVector(TileLong * 0.5, TileWide * 0.5, TileThick)); }

	/** Two tiles as they lie: is one more than a hair inside the other? (separating axes) */
	bool Touch(const FTransform& A, const FTransform& B)
	{
		constexpr double Hair = 0.03;
		const FTransform* const Both[2] = { &A, &B };
		FVector Axis[2][3], Middle[2];
		double Half[2][3];
		for (int32 k = 0; k < 2; ++k)
		{
			const FVector Size = Both[k]->GetScale3D();
			Middle[k] = Both[k]->TransformPosition(TileBox().GetCenter());
			for (int32 i = 0; i < 3; ++i)
			{
				Axis[k][i] = Both[k]->GetUnitAxis(static_cast<EAxis::Type>(EAxis::X + i));
				Half[k][i] = TileBox().GetExtent()[i] * Size[i];
			}
		}
		const auto Apart = [&](const FVector& Along)
		{
			double Reach = 0.0;
			for (int32 k = 0; k < 2; ++k)
			{
				for (int32 i = 0; i < 3; ++i) { Reach += Half[k][i] * FMath::Abs(FVector::DotProduct(Axis[k][i], Along)); }
			}
			return FMath::Abs(FVector::DotProduct(Middle[1] - Middle[0], Along)) > Reach - Hair;
		};
		for (int32 i = 0; i < 3; ++i)
		{
			if (Apart(Axis[0][i]) || Apart(Axis[1][i])) { return false; }
			for (int32 j = 0; j < 3; ++j)
			{
				const FVector Cross = FVector::CrossProduct(Axis[0][i], Axis[1][j]);
				if (Cross.SizeSquared() > 0.0001 && Apart(Cross.GetSafeNormal())) { return false; }
			}
		}
		return true;
	}
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYOkeyOpenedTest, "RocketYard.Okey.Opened", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYOkeyOpenedTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYOkeyOpenedTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	ON_SCOPE_EXIT
	{
		World->EndPlay(EEndPlayReason::Quit);
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AOkeyTable* Table = World->SpawnActor<AOkeyTable>(AOkeyTable::StaticClass(), FTransform::Identity, Always);
	if (!TestNotNull(TEXT("the table"), Table))
	{
		return false;
	}
	constexpr double Long = 4.0, Wide = 2.95, Thick = 1.1, Cloth = 58.0; // a tile, as in OkeyTable.cpp
	const FVector2D Eye2D(Table->SeatEye.X - Table->StoolOut, Table->SeatEye.Z - Cloth);

	// ---- any groups at all in the middle of the table, as they lie at 101 and as a finished hand
	{
		FRandomStream Random(174);
		bool bAll = true, bInside = true, bApart = true;
		float Least = 100.f, LeastHand = 100.f;
		Table->LocalSeat = 0;
		for (int32 n = 0; n < 600; ++n)
		{
			const bool bHand = n % 5 == 4;
			TArray<int32> Sizes;
			int32 Num = 0;
			for (int32 g = Random.RandRange(1, bHand ? 5 : 8); g > 0; --g)
			{
				Sizes.Add(Random.RandRange(2, n % 7 == 0 ? 13 : 5));
				Num += Sizes.Last();
			}
			const FBox2D Area = AOkeyTable::MeldField();
			const TArray<AOkeyTable::FMeldPiece> Pieces = AOkeyTable::LayOpen(Sizes, Area, Eye2D, bHand ? 2.6f : 1.6f, bHand ? 25.f : 10.f, bHand);
			TArray<int32> Seen;
			Seen.SetNumZeroed(Sizes.Num());
			TArray<FBox2D> Cells;
			for (const AOkeyTable::FMeldPiece& Piece : Pieces)
			{
				bAll &= Sizes.IsValidIndex(Piece.Meld) && Piece.From == Seen[Piece.Meld] && Piece.Num > 0;
				Seen[Piece.Meld] += Piece.Num;
				// The cloth a row takes, with what stays hidden behind the tiles that lean
				const double Lean = FMath::DegreesToRadians(Piece.Tilt);
				const double Row = Long * Piece.Scale * (FMath::Cos(Lean) + FMath::Sin(Lean) * (Area.Max.X - Eye2D.X) / Eye2D.Y);
				const FBox2D Cell(FVector2D(Piece.First.X, Piece.First.Y - Wide * Piece.Scale * 0.5), FVector2D(Piece.First.X + Row, Piece.First.Y + Wide * Piece.Scale * (Piece.Num - 0.5)));
				bInside &= Cell.Min.X > Area.Min.X - 0.05 && Cell.Min.Y > Area.Min.Y - 0.05 && Cell.Max.X < Area.Max.X + 0.05 && Cell.Max.Y < Area.Max.Y + 0.05;
				for (const FBox2D& Other : Cells)
				{
					bApart &= Cell.Min.X > Other.Max.X - 0.01 || Cell.Max.X < Other.Min.X + 0.01 || Cell.Min.Y > Other.Max.Y - 0.01 || Cell.Max.Y < Other.Min.Y + 0.01;
				}
				Cells.Add(Cell);
				if (n % 7 != 0 && Num <= (bHand ? 14 : 20))
				{
					float& Lowest = bHand ? LeastHand : Least;
					Lowest = FMath::Min(Lowest, Piece.Scale);
				}
			}
			bAll &= Seen == Sizes;
		}
		TestTrue(TEXT("every tile of every group lies there once"), bAll);
		TestTrue(TEXT("all of them in the place that is theirs"), bInside);
		TestTrue(TEXT("no group on another one, no row behind another one"), bApart);
		AddInfo(FString::Printf(TEXT("smallest tiles: groups of up to 20 tiles %.2f, a hand of up to 14 %.2f"), Least, LeastHand));
		TestTrue(TEXT("never smaller than the tiles are"), Least >= 1.f && LeastHand >= 1.8f);
	}

	// ---- G-208: what the group under the pointer is called
	{
		using RYOkey::Make;
		const uint8 Sign = Make(3, 4); // the okey is the yellow 5
		const auto Name = [Sign](const TArray<uint8>& Group, bool bPair)
		{
			FOkeyMeldShown Meld;
			Meld.Tiles = Group;
			Meld.bPair = bPair;
			return AOkeyTable::MeldName(Meld, Sign);
		};
		const FString Blue = AOkeyTable::TileName(RYOkey::FaceOf(Make(2, 7)));
		TestEqual(TEXT("a run by its colour and its numbers"), Name({ Make(2, 7), Make(2, 8), Make(2, 9) }, false), Blue + TEXT("-8-9"));
		TestEqual(TEXT("an okey in it is the number that is missing"), Name({ Make(2, 7), Make(3, 5), Make(2, 9) }, false), Blue + TEXT("-8-9"));
		TestTrue(TEXT("12-13-1 of plain okey"), Name({ Make(2, 12), Make(2, 13), Make(3, 5, 1) }, false).EndsWith(TEXT(" 12-13-1")));
		TestTrue(TEXT("a set by its number"), Name({ Make(0, 7), Make(1, 7), Make(2, 7) }, false).StartsWith(TEXT("7 ")));
		TestTrue(TEXT("a pair by its tile"), Name({ Make(2, 7), Make(2, 7, 1) }, true).StartsWith(Blue + TEXT(" ")));
	}

	// ---- real hands, seen by whoever sits on each of the four stools
	using RYOkey::Make;
	const TArray<TArray<uint8>> Winning = { // the last one of each is the tile he finishes with
		{ Make(0, 1), Make(0, 2), Make(0, 3), Make(0, 4), Make(1, 9), Make(1, 10), Make(1, 11), Make(1, 12), Make(0, 7), Make(1, 7), Make(2, 7), Make(0, 13), Make(2, 13), Make(3, 13), Make(3, 5) },
		{ Make(0, 1), Make(0, 2), Make(0, 3), Make(0, 4), Make(0, 5), Make(2, 6), Make(2, 7), Make(2, 8), Make(2, 9), Make(2, 10), Make(0, 9), Make(1, 9), Make(2, 9, 1), Make(3, 9), Make(1, 2) },
		{ Make(0, 1), Make(0, 1, 1), Make(1, 4), Make(1, 4, 1), Make(2, 7), Make(2, 7, 1), Make(3, 10), Make(3, 10, 1), Make(0, 12), Make(0, 12, 1), Make(1, 13), Make(1, 13, 1), Make(2, 2), Make(2, 2, 1),
			Make(3, 5) },
		{ Make(3, 1), Make(3, 2), Make(3, 3), Make(3, 4), Make(3, 5), Make(3, 6), Make(3, 7), Make(3, 8), Make(3, 9), Make(3, 10), Make(0, 12), Make(1, 12), Make(2, 12), Make(3, 12), Make(1, 2) } };
	/** The player of stool 0 has finished with this hand, and whoever sits on this machine's stool looks at it */
	const auto Finish = [&](const TArray<uint8>& Hand, int32 Seat)
	{
		TArray<uint8> Deck = Hand;
		for (int32 i = 0; i < RYOkey::NumTiles; ++i) { Deck.AddUnique(static_cast<uint8>((i * 37 + 31) % RYOkey::NumTiles)); }
		Algo::Reverse(Deck);
		Table->LayOutForPicture(false, 4, 0, Seat, 1); // he sits there, with any hand
		if (!Table->Rules.StartWith(ERYOkeyMode::Plain, 4, 0, Deck, FRYOkeyPoints()) || Table->Rules.Finish(0, Hand.Last()) != ERYOkeyNo::Yes)
		{
			return false;
		}
		Table->Shown.Phase = EOkeyPhase::Result;
		Table->Shown.MoveKind = EOkeyMove::Finish;
		Table->Shown.MoveTile = Hand.Last();
		Table->Publish(false);
		for (int32 i = 0; i < AOkeyTable::NumSlots; ++i)
		{
			Table->Rack[i] = Seat != 0 && Table->Rules.GetHand(Seat).IsValidIndex(i) ? Table->Rules.GetHand(Seat)[i] : RYOkey::Closed;
		}
		Table->Settle(false, true);
		return true;
	};
	const double HalfHigh = FMath::Tan(FMath::DegreesToRadians(Table->SeatFov * 0.5)) * 9.0 / 16.0; // the height of the picture is the same on every screen
	// G-207, G-208, G-209: everything on the table as whoever sits at this machine has it. Seat: his stool
	int32 Tables = 0, Touching = 0, AtGlass = 0, AtTray = 0, AtRack = 0, OffRack = 0, OffTable = 0, RackLow = 0, RackHigh = 0, Lost = 0, LostAbove = 0, Covered = 0, MostOpen = 0;
	double SmallPile = 1000.0, SmallAbove = 1000.0, SmallOwn = 1000.0;
	const FBox Tile0 = RYOkeyOpenedTestLocal::TileBox();
	const auto CheckTable = [&](int32 Seat)
	{
		using RYOkeyOpenedTestLocal::Touch;
		++Tables;
		const FTransform Frame = AOkeyTable::SeatFrame(Seat);
		TArray<const AOkeyTable::FTile*> Lying;
		for (const AOkeyTable::FTile& Tile : Table->Tiles)
		{
			if (Tile.Zone != AOkeyTable::EZone::Thrown || Tile.Place >= Table->NumThrown(Tile.Whose) - 4) // the oldest ones have sunk into the pile
			{
				Lying.Add(&Tile);
			}
		}
		struct FRound { FVector2D At; double Radius; bool bGlass; };
		TArray<FRound> Rounds;
		for (const bool bGlass : { true, false })
		{
			const UInstancedStaticMeshComponent* Mesh = bGlass ? Table->Teas : Table->Ashtrays;
			for (int32 i = 0; i < Mesh->GetInstanceCount(); ++i)
			{
				FTransform At;
				Mesh->GetInstanceTransform(i, At);
				Rounds.Add({ FVector2D(At.GetLocation()), bGlass ? 5.4 : 4.7, bGlass });
			}
		}
		TArray<FBox> Woods;
		for (int32 s = 0; s < 4; ++s)
		{
			const UStaticMesh* Mesh = Table->Racks[s]->GetStaticMesh();
			Woods.Add((Mesh ? Mesh->GetBoundingBox() : FBox(FVector(-5.0, -23.5, 0.0), FVector(4.2, 23.5, 7.3))).TransformBy(Table->Racks[s]->GetRelativeTransform()));
			for (const FRound& Round : Rounds)
			{
				const FBox2D Foot(FVector2D(Woods[s].Min), FVector2D(Woods[s].Max));
				(Round.bGlass ? AtGlass : AtTray) += FMath::Sqrt(Foot.ComputeSquaredDistanceToPoint(Round.At)) < Round.Radius;
			}
		}
		// All from the seat and all from above: the picture is 2 high and 2 * 16 / 9 wide
		const auto OnScreen = [&Frame, Table](const FVector& At, const FVector& From, float Pitch, float Fov)
		{
			const FTransform See(FRotator(Pitch, 0.f, 0.f), From - FVector(Table->StoolOut, 0.0, 0.0));
			const FVector P = See.InverseTransformPosition(Frame.InverseTransformPosition(At));
			return P.X > 1.0 ? FVector2D(P.Y / P.X, P.Z / P.X) / (FMath::Tan(FMath::DegreesToRadians(Fov * 0.5)) * 9.0 / 16.0) : FVector2D(9.0, 9.0);
		};
		const auto FromSeat = [&](const FVector& At) { return OnScreen(At, Table->SeatEye, Table->SeatViewPitch, Table->SeatFov); };
		const auto FromTop = [&](const FVector& At) { return OnScreen(At, Table->TopEye, Table->TopPitch, Table->TopFov); };
		const auto Inside = [](const FVector2D& At, double Wide) { return FMath::Abs(At.X) < Wide && FMath::Abs(At.Y) < 1.0; };
		const FVector Eye = Frame.TransformPosition(Table->SeatEye - FVector(Table->StoolOut, 0.0, 0.0));

		for (int32 a = 0; a < Lying.Num(); ++a)
		{
			const AOkeyTable::FTile& Tile = *Lying[a];
			const FBox Whole = Tile0.TransformBy(Tile.Now);
			const FBox2D Foot(FVector2D(Whole.Min), FVector2D(Whole.Max));
			OffTable += FMath::Max(Foot.Min.GetAbsMax(), Foot.Max.GetAbsMax()) > 46.6;
			for (int32 b = a + 1; b < Lying.Num(); ++b)
			{
				if (FVector::DistSquared(Tile.Now.GetLocation(), Lying[b]->Now.GetLocation()) < 200.0 && Touch(Tile.Now, Lying[b]->Now))
				{
					++Touching;
					if (Touching < 6)
					{
						AddInfo(FString::Printf(TEXT("touching: zone %d of %d place %d and zone %d of %d place %d, seen from stool %d"), static_cast<int32>(Tile.Zone), Tile.Whose, Tile.Place,
							static_cast<int32>(Lying[b]->Zone), Lying[b]->Whose, Lying[b]->Place, Seat));
					}
				}
			}
			for (const FRound& Round : Rounds)
			{
				(Round.bGlass ? AtGlass : AtTray) += FMath::Sqrt(Foot.ComputeSquaredDistanceToPoint(Round.At)) < Round.Radius;
			}
			const FVector Face = Tile.Now.TransformPosition(FVector(0.0, 0.0, 1.1));
			const double High = (FromSeat(Tile.Now.TransformPosition(FVector(2.0, 0.0, 1.1))) - FromSeat(Tile.Now.TransformPosition(FVector(-2.0, 0.0, 1.1)))).Y * 540.0;
			if (Tile.Zone == AOkeyTable::EZone::Rack)
			{
				if (Tile.Whose == Seat)
				{
					// Between the ends of his rack (0.9 thick), in the lowest third of the picture and above the line of text at its edge
					const FTransform Wood = Table->Racks[Seat]->GetRelativeTransform();
					for (const double Y : { -1.45, 1.45 })
					{
						OffRack += FMath::Abs(Wood.InverseTransformPosition(Tile.Now.TransformPosition(FVector(0.0, Y, 0.0))).Y) > 22.6;
						RackLow += FromSeat(Tile.Now.TransformPosition(FVector(-2.0, Y, 1.1))).Y < -0.9;
						RackHigh += FromSeat(Tile.Now.TransformPosition(FVector(2.0, Y, 1.1))).Y > -1.0 / 3.0;
						Lost += !Inside(FromSeat(Tile.Now.TransformPosition(FVector(0.0, Y, 1.1))), 4.0 / 3.0);
					}
					SmallOwn = FMath::Min(SmallOwn, High);
				}
				continue;
			}
			for (const FBox& Wood : Woods)
			{
				AtRack += Wood.Intersect(Whole);
			}
			if (Tile.Zone == AOkeyTable::EZone::Meld || Tile.Zone == AOkeyTable::EZone::Middle || Tile.Zone == AOkeyTable::EZone::Thrown)
			{
				LostAbove += !Inside(FromTop(Face), 4.0 / 3.0);
				SmallAbove = FMath::Min(SmallAbove, (FromTop(Tile.Now.TransformPosition(FVector(2.0, 0.0, 1.1))) - FromTop(Tile.Now.TransformPosition(FVector(-2.0, 0.0, 1.1)))).Y * 540.0);
			}
			// The last tile of every pile, and the indicator: all of its number is to be seen from every stool
			if (Tile.Zone == AOkeyTable::EZone::Middle || (Tile.Zone == AOkeyTable::EZone::Thrown && Tile.Place == Table->NumThrown(Tile.Whose) - 1))
			{
				SmallPile = FMath::Min(SmallPile, High);
				Lost += !Inside(FromSeat(Face), 4.0 / 3.0);
				for (const FVector2D& Point : { FVector2D(0.0, 0.0), FVector2D(-1.6, 0.0), FVector2D(1.6, -1.0), FVector2D(1.6, 1.0) })
				{
					const FVector Spot = Tile.Now.TransformPosition(FVector(Point.X, Point.Y, 1.12));
					bool bCovered = false;
					for (const AOkeyTable::FTile* Other : Lying)
					{
						const FVector From = Other->Now.InverseTransformPosition(Eye), To = Other->Now.InverseTransformPosition(Spot);
						bCovered |= Other != &Tile && FMath::LineBoxIntersection(Tile0, From, To, To - From);
					}
					for (int32 i = 0; i < AOkeyTable::NumSorts && Table->Shown.Phase == EOkeyPhase::Play; ++i)
					{
						// The strips above his rack
						const FTransform Strip = AOkeyTable::SortSpot(i) * Table->RackFrame(Seat);
						const FVector From = Strip.InverseTransformPosition(Eye), To = Strip.InverseTransformPosition(Spot);
						bCovered |= FMath::LineBoxIntersection(FBox(FVector(-0.9, -3.3, -0.05), FVector(0.9, 3.3, 0.05)), From, To, To - From);
					}
					Covered += bCovered;
				}
			}
		}
		// The tea, the ashtrays, and the faces of the others (hips 45 up on the stool, the face 61 above them, a little over the table)
		for (const FRound& Round : Rounds)
		{
			Lost += !Inside(FromSeat(FVector(Round.At, 60.0)), 16.0 / 9.0);
			LostAbove += !Inside(FromTop(FVector(Round.At, 60.0)), 16.0 / 9.0);
		}
		for (int32 Other = 1; Other < 4; ++Other)
		{
			Lost += !Inside(FromSeat(AOkeyTable::SeatFrame((Seat + Other) % 4).TransformPosition(FVector(6.0 - Table->StoolOut, 0.0, 106.0))), 16.0 / 9.0);
		}
	};
	int32 Finished = 0, Laid = 0, LessThan[2] = { 0, 0 }, Hidden = 0, Outside = 0, Askew = 0, Checked = 0;
	double SmallHand = 1000.0, SmallGroup = 1000.0;
	for (int32 Hand = 0; Hand < 8 + 12; ++Hand)
	{
		const bool bHundred = Hand % 2 == 1 || Hand >= 8;
		for (int32 Seat = 0; Seat < 4; ++Seat)
		{
			if (bHundred)
			{
				Table->LayOutForPicture(true, 4, 8 + Hand * 3, Seat, 500 + Hand);
			}
			else if (!TestTrue(TEXT("the hand can be finished"), Finish(Winning[Hand / 2 % Winning.Num()], Seat)))
			{
				continue;
			}
			CheckTable(Seat);
			int32 Expected = 0;
			for (const FOkeyMeldShown& Meld : Table->Shown.Melds) { Expected += Meld.Tiles.Num(); }
			const FTransform View(FRotator(Table->SeatViewPitch, AOkeyTable::SeatFrame(Seat).Rotator().Yaw, 0.f),
				AOkeyTable::SeatFrame(Seat).TransformPosition(FVector(Eye2D.X, 0.0, Table->SeatEye.Z)));
			TArray<const AOkeyTable::FTile*> Open;
			for (const AOkeyTable::FTile& Tile : Table->Tiles) { if (Tile.Zone == AOkeyTable::EZone::Meld) { Open.Add(&Tile); } }
			LessThan[bHundred] += Open.Num() != Expected;
			(bHundred ? Laid : Finished) += Open.Num() > 0;
			for (const AOkeyTable::FTile* Tile : Open)
			{
				++Checked;
				// The foot of its picture is at -X, and that has to be the lower end in his view
				Askew += FMath::Abs(FRotator::NormalizeAxis(Tile->Now.Rotator().Yaw - View.Rotator().Yaw)) > 2.0;
				const auto OnScreen = [&](double X, double Y)
				{
					const FVector P = View.InverseTransformPosition(Tile->Now.TransformPosition(FVector(X, Y, Thick)));
					return FVector2D(P.Y / P.X, P.Z / P.X) / HalfHigh; // 1.0: the upper and the lower edge of the picture
				};
				const double High = (OnScreen(Long * 0.5, 0.0) - OnScreen(-Long * 0.5, 0.0)).Y * 540.0; // of 1080 lines
				double& Least = bHundred ? SmallGroup : SmallHand;
				Least = FMath::Min(Least, High);
				for (const FVector2D& Point : { FVector2D(0.0, 0.0), FVector2D(-1.75, -1.3), FVector2D(-1.75, 1.3), FVector2D(1.75, -1.3), FVector2D(1.75, 1.3) })
				{
					const FVector2D At = OnScreen(Point.X, Point.Y);
					Outside += FMath::Abs(At.X) > 4.0 / 3.0 || FMath::Abs(At.Y) > 1.0; // a screen of 4 : 3 shows the least of the sides
					const FVector Spot = Tile->Now.TransformPosition(FVector(Point.X, Point.Y, Thick + 0.02));
					for (const AOkeyTable::FTile& Other : Table->Tiles)
					{
						if (&Other != Tile)
						{
							const FVector From = Other.Now.InverseTransformPosition(View.GetLocation()), To = Other.Now.InverseTransformPosition(Spot);
							if (FMath::LineBoxIntersection(FBox(FVector(-Long * 0.5, -Wide * 0.5, 0.0), FVector(Long * 0.5, Wide * 0.5, Thick)), From, To, To - From))
							{
								++Hidden;
								break;
							}
						}
					}
				}
			}
		}
	}
	// The most that can ever lie there: all four have opened and have laid down all their tiles but one, and there are four in every pile. Then a whole
	// hand of 101 before anybody has opened, on a rack that is as full as it gets
	for (int32 Seat = 0; Seat < 4; ++Seat)
	{
		Table->LayOutForPicture(true, 4, 0, Seat, 7);
		TestEqual(TEXT("a hand of 21 tiles or, for whoever begins, 22"), Table->Rules.GetHand(Seat).Num(), Seat == 0 ? 22 : 21);
		CheckTable(Seat);
		FOkeyShown& Shown = Table->Shown;
		TArray<uint8> Deck;
		for (int32 i = 0; i < RYOkey::NumTiles; ++i)
		{
			if (i != Shown.Indicator) { Deck.Add(static_cast<uint8>(i)); }
		}
		Shown.Melds.Reset();
		for (int32 m = 0; m < 28; ++m)
		{
			FOkeyMeldShown& Meld = Shown.Melds.AddDefaulted_GetRef();
			Meld.Owner = static_cast<uint8>(m % 4);
			for (int32 i = 0; i < 3; ++i) { Meld.Tiles.Add(Deck.Pop()); }
		}
		for (int32 s = 0; s < 4; ++s)
		{
			Shown.InHand[s] = s == Seat ? 0 : 1;
			Shown.Thrown[s].Tiles.Reset();
			for (int32 i = 0; i < 4; ++i) { Shown.Thrown[s].Tiles.Add(Deck.Pop()); }
		}
		for (uint8& Slot : Table->Rack) { Slot = RYOkey::Closed; }
		Shown.Stock = static_cast<uint8>(Deck.Num() - 3);
		Table->Settle(false, true);
		int32 Open = 0;
		for (const AOkeyTable::FTile& Tile : Table->Tiles) { Open += Tile.Zone == AOkeyTable::EZone::Meld; }
		MostOpen = FMath::Max(MostOpen, Open);
		CheckTable(Seat);
	}
	AddInfo(FString::Printf(TEXT("%d tables, up to %d open tiles: %d pairs of tiles touch, %d at a glass, %d at an ashtray, %d at a rack, %d off the cloth"), Tables, MostOpen, Touching, AtGlass, AtTray, AtRack, OffTable));
	AddInfo(FString::Printf(TEXT("his rack: %d off its ends, %d too low, %d too high, smallest tile %.0f of 1080 lines; last tiles thrown away and indicator: %.0f, %d points covered; %d things not in the picture; from above: smallest %.0f, %d not in the picture"),
		OffRack, RackLow, RackHigh, SmallOwn, SmallPile, Covered, Lost, SmallAbove, LostAbove));
	TestEqual(TEXT("all that four players can lay down"), MostOpen, 84);
	TestEqual(TEXT("no tile touches another one"), Touching, 0);
	TestEqual(TEXT("no tile and no rack touches a glass of tea"), AtGlass, 0);
	TestEqual(TEXT("or an ashtray"), AtTray, 0);
	TestEqual(TEXT("no tile on the table touches a rack"), AtRack, 0);
	TestEqual(TEXT("all of them on the cloth"), OffTable, 0);
	TestEqual(TEXT("his tiles stand between the ends of his rack"), OffRack, 0);
	TestTrue(TEXT("his rack is in the lowest third of the picture, above the line of text"), RackLow == 0 && RackHigh == 0);
	TestEqual(TEXT("his tiles, the piles, the tea, the ashtrays and the faces of the others are in the picture"), Lost, 0);
	TestEqual(TEXT("nothing covers the last tile of a pile or the indicator"), Covered, 0);
	TestTrue(TEXT("these can be read"), SmallOwn > 60.0 && SmallPile > 28.0);
	TestTrue(TEXT("from above all that lies open can be read, up to the corners"), LostAbove == 0 && SmallAbove > 30.0);

	AddInfo(FString::Printf(TEXT("%d open tiles seen from the stools (%d finished hands, %d tables of 101): lowest picture of a tile %.0f and %.0f of 1080 lines; %d points hidden, %d outside, %d askew"),
		Checked, Finished, Laid, SmallHand, SmallGroup, Hidden, Outside, Askew));
	TestTrue(TEXT("there were finished hands and groups of 101 to look at"), Finished == 16 && Laid >= 8);
	TestTrue(TEXT("all the tiles that everybody may see lie there"), LessThan[0] == 0 && LessThan[1] == 0);
	TestTrue(TEXT("upright for whoever looks"), Askew == 0);
	TestTrue(TEXT("all of them in the picture, also at 4 : 3"), Outside == 0);
	TestTrue(TEXT("nothing hides them"), Hidden * 100 <= Checked * 5); // of five points each: at the most one in a hundred
	TestTrue(TEXT("large enough to be read"), SmallHand > 40.0 && SmallGroup > 18.0);
	return true;
}

#endif
