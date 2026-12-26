// G-174 without starting the game: what lies open on the okey table can be read from every stool. All the groups are there, none lies on another one,
// nothing on the table hides them, and they stand upright and large in the picture, on a wide screen and on a narrow one.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Okey.Opened; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"

#if WITH_DEV_AUTOMATION_TESTS && WITH_EDITOR

#include "Activities/OkeyTable.h"
#include "Algo/Reverse.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"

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

	// ---- any groups at all, in the four places in front of the players and in the middle of the table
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
			const FBox2D Area = bHand ? FBox2D(FVector2D(-14.0, -33.0), FVector2D(24.0, 33.0)) : Table->MeldArea(n % 5);
			const TArray<AOkeyTable::FMeldPiece> Pieces = AOkeyTable::LayOpen(Sizes, Area, Eye2D, bHand ? 2.6f : 1.5f, bHand ? 25.f : 20.f, bHand);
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
