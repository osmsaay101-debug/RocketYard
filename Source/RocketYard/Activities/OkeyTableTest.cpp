// G-128 without starting the game: the real okey table with two real players in a world of its own. What is thrown away lies in one pile, the view
// stands still, and with the pointer alone a player draws, takes the neighbour's tile and throws one away.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Okey.Table; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"
#include "Misc/ScopeExit.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/OkeyTable.h"
#include "Activities/PistiTable.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Tactile/RYTactileStation.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYOkeyTableTest, "RocketYard.Okey.Table", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYOkeyTableTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYOkeyTableTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	ON_SCOPE_EXIT
	{
		World->EndPlay(EEndPlayReason::Quit); // this world has begun play: without it the water plugin falls over at the next garbage collection
		GEngine->DestroyWorldContext(World);
		World->DestroyWorld(false);
	};
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 60.f);
		}
	};
	AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(22.0, 12.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));

	AOkeyTable* Table = World->SpawnActor<AOkeyTable>(AOkeyTable::StaticClass(), FTransform(FRotator(0.f, 25.f, 0.f)), Always);
	APistiTable* CardTable = World->SpawnActor<APistiTable>(APistiTable::StaticClass(), FTransform(FVector(700.0, 0.0, 0.0)), Always);
	if (!TestTrue(TEXT("both tables"), Table && CardTable))
	{
		return false;
	}

	// ---- tea and ashtrays: on the cloth, clear of the racks, the thrown tiles, the groups and each other
	for (ASeatedGameTable* Any : TArray<ASeatedGameTable*>{ Table, CardTable })
	{
		AOkeyTable* AsOkey = Cast<AOkeyTable>(Any);
		const UInstancedStaticMeshComponent* Teas = AsOkey ? AsOkey->Teas : nullptr;
		if (!Teas)
		{
			TInlineComponentArray<UInstancedStaticMeshComponent*> All(Any);
			UInstancedStaticMeshComponent** Found = All.FindByPredicate([](const UInstancedStaticMeshComponent* C) { return C->GetFName() == TEXT("Teas"); });
			Teas = Found ? *Found : nullptr;
		}
		TestTrue(TEXT("a glass of tea for every stool"), Teas && Teas->GetStaticMesh() && Teas->GetInstanceCount() == 4);
	}
	TestTrue(TEXT("two ashtrays, and something rises from every glass and ashtray"), Table->Ashtrays->GetStaticMesh() && Table->Ashtrays->GetInstanceCount() == 2
		&& Table->Wisps->GetStaticMesh() && Table->Wisps->GetInstanceCount() == 6);
	{
		struct FThing { FVector2D At; float Radius; };
		TArray<FThing> Things;
		auto Add = [&Things](const UInstancedStaticMeshComponent* Mesh, float Radius)
		{
			for (int32 i = 0; i < Mesh->GetInstanceCount(); ++i)
			{
				FTransform At;
				Mesh->GetInstanceTransform(i, At);
				Things.Add({ FVector2D(At.GetLocation()), Radius });
			}
		};
		Add(Table->Teas, 5.4f);
		Add(Table->Ashtrays, 4.7f);
		bool bFree = true, bOn = true;
		for (int32 a = 0; a < Things.Num(); ++a)
		{
			bOn &= Things[a].At.GetAbsMax() + Things[a].Radius < AOkeyTable::ClothHalf + 0.4;
			for (int32 b = a + 1; b < Things.Num(); ++b)
			{
				bFree &= FVector2D::Distance(Things[a].At, Things[b].At) > Things[a].Radius + Things[b].Radius;
			}
			for (int32 s = 0; s < 4; ++s)
			{
				const FVector2D Mine(AOkeyTable::SeatFrame(s).InverseTransformPosition(FVector(Things[a].At, 0.0)));
				const auto Clear = [&](const FBox2D& Box) { return FMath::Sqrt(Box.ComputeSquaredDistanceToPoint(Mine)) > Things[a].Radius; };
				bFree &= Clear(FBox2D(FVector2D(-60.6, -32.4), FVector2D(-46.6, 32.4)))       // the rack
					&& Clear(FBox2D(FVector2D(-36.3, 30.7), FVector2D(-29.7, 37.3)))          // the thrown tiles, however whoever looks sees them turned
					&& Clear(AOkeyTable::MeldField());                                        // the groups (OkeyOpenedTest goes through every tile)
			}
		}
		TestTrue(TEXT("they stand on the cloth"), bOn);
		TestTrue(TEXT("nothing of the game lies where they stand"), bFree);
	}

	// ---- two players; the first one is the player of this machine
	APC_PrisonerController* PC[2] = {};
	ACH_Prisoner* P[2] = {};
	for (int32 i = 0; i < 2; ++i)
	{
		const FTransform Frame = AOkeyTable::SeatFrame(i * 2) * Table->GetActorTransform();
		PC[i] = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(Frame.GetRotation(), Frame.TransformPosition(FVector(-150.0, 0.0, 100.0))), Always);
		if (!TestTrue(TEXT("prisoner and controller"), PC[i] && P[i]))
		{
			return false;
		}
		if (i == 0) { PC[i]->SetAsLocalPlayerController(); }
		PC[i]->Possess(P[i]);
	}
	Wait(0.4f);
	P[0]->ToggleCameraPerspective(); // he came seeing himself from behind
	const FOkeyShown& Shown = Table->Shown;
	for (int32 i = 0; i < 2; ++i) { IInteractableInterface::Execute_Interact(Table, PC[i]); }
	Wait(1.5f);
	if (!TestTrue(TEXT("both sit opposite each other"), Table->SeatOf(P[0]) == 0 && Table->SeatOf(P[1]) == 2 && Table->LocalSeat == 0))
	{
		return false;
	}
	TestFalse(TEXT("at the table he sees with his own eyes"), P[0]->IsThirdPerson());
	URYTactileComponent* Mouse = P[0]->GetTactileComponent();
	const FRotator Look = PC[0]->GetControlRotation();
	const FVector Eye = Table->PointerAim().ViewLoc;
	bool bTook = true;
	for (int32 i = 0; i < 20; ++i) { bTook &= Mouse->LocalTakeLook(FVector2D(i % 2 ? 9.0 : -7.0, 5.0)); }
	Wait(0.2f);
	TestTrue(TEXT("the view stands still when the mouse moves"), bTook && PC[0]->GetControlRotation().Equals(Look, 0.01f) && Table->PointerAim().ViewLoc.Equals(Eye, 0.01));
	FVector Under;
	TestTrue(TEXT("the screen gets the pointer"), Table->TactilePointer(Under) && !Under.Equals(Eye, 1.0));

	/** The pointer over a point of the table, as the mouse would bring it there. False: the view does not reach it */
	auto PointAt = [&](const FVector& Spot)
	{
		const FVector To = Look.UnrotateVector(Table->GetActorTransform().TransformPosition(Spot) - Table->PointerAim().ViewLoc);
		const FVector2D Goal(To.Y / To.X, To.Z / To.X);
		Mouse->LocalTakeLook(FVector2D(-1000.0, -1000.0)); // into the corner first: how far one unit goes
		const FVector2D Corner = Table->Pointer;
		Mouse->LocalTakeLook(FVector2D(1.0, 1.0));
		const FVector2D Unit = Table->Pointer - Corner;
		Mouse->LocalTakeLook((Goal - Table->Pointer) / Unit);
		Wait(0.05f);
		return Table->Pointer.Equals(Goal, 0.001);
	};
	// ---- G-178: with the right button held the mouse turns the view, and [T] takes it back
	{
		const FRotator Table0 = Table->ViewNow();
		const FVector2D Before = Table->Pointer;
		Mouse->Debug_LocalInput(2);
		Mouse->LocalTakeLook(FVector2D(10.0, 6.0));
		TestTrue(TEXT("the right button and the mouse turn the view"), Table->ViewNow().Yaw > Table0.Yaw + 10.0 && Table->ViewNow().Pitch > Table0.Pitch + 5.0 && Table->Pointer.Equals(Before));
		Mouse->LocalTakeLook(FVector2D(1000.0, 1000.0));
		TestTrue(TEXT("but never round behind him"), Table->ViewNow().Yaw < Table0.Yaw + 71.0 && Table->ViewNow().Pitch < 11.0);
		Mouse->Debug_LocalInput(3);
		TestTrue(TEXT("it stays there when he lets go"), !Table->ViewNow().Equals(Table0, 1.0) && !Table->bTurning);
		TestTrue(TEXT("[T] is for the table now"), Mouse->LocalKey(EKeys::T) && Table->ViewNow().Equals(Table0, 0.01));
	}
	// ---- G-207: from above within a fifth of a second, and back. (Nobody holds a key in this world: the first call goes up, the second one back)
	{
		const FRotator Table0 = Table->ViewNow();
		Table->LocalToggleInfo();
		Wait(0.2f + 2.f / 60.f);
		TestTrue(TEXT("he sees the table from above"), Table->IsFromAbove() && FMath::IsNearlyEqual(Table->ViewNow().Pitch, -70.0, 0.1) && Table->PointerAim().ViewLoc.Z > Eye.Z + 20.0);
		TestTrue(TEXT("the tea stays where he drinks it"), Table->GetSeatLook(P[0]).Equals(FRotator(Table->GetSeatViewPitch(), 0.f, 0.f), 0.01));
		Table->LocalToggleInfo();
		Wait(0.2f + 2.f / 60.f);
		TestTrue(TEXT("and as before"), !Table->IsFromAbove() && Table->ViewNow().Equals(Table0, 0.01) && Table->PointerAim().ViewLoc.Equals(Eye, 0.01));
	}
	auto Press = [&](bool bDown) { Mouse->Debug_LocalInput(bDown ? 0 : 1); Wait(0.1f); };
	auto Ready = [&]() { Wait(FMath::Max(0.f, Shown.ReadyAt - Table->ServerNow()) + 0.1f); };
	auto Other = [&](int32 Choice) { P[1]->GetTactileComponent()->Server_StationChoice_Implementation(Table, Choice); Ready(); };
	auto SlotOf = [&](uint8 Tile) { for (int32 i = 0; i < AOkeyTable::NumSlots; ++i) { if (Table->Rack[i] == Tile) { return i; } } return static_cast<int32>(INDEX_NONE); };
	auto OnSlot = [&](int32 Slot) { return (AOkeyTable::SlotSpot(Slot) * Table->RackFrame(0)).TransformPosition(FVector(0.0, 0.0, 1.1)); };
	auto PileTop = [&](int32 Seat) { return Table->ThrownSpot(Seat, Table->NumThrown(Seat) - 1, Table->NumThrown(Seat)) + FVector(0.0, 0.0, 1.1); };

	Ready();
	Press(true); // deals
	Press(false);
	Ready();
	Wait(1.f);
	if (!TestTrue(TEXT("a hand is dealt"), Shown.Phase == EOkeyPhase::Play))
	{
		return false;
	}
	bool bReach = true;
	constexpr int32 InRow = AOkeyTable::RowSlots;
	for (const int32 Slot : { 0, InRow / 2, InRow - 1, InRow, InRow + InRow / 2, InRow * 2 - 1 })
	{
		bReach &= PointAt(OnSlot(Slot)) && Table->AimAt == AOkeyTable::EAim::Slot && Table->AimIndex == Slot;
	}
	TestTrue(TEXT("the pointer reaches both ends of both rows of the rack"), bReach);

	// ---- G-214: the right button arranges the rack, another way every time. G-209: the tile under the pointer, the note and the rules
	{
		using ESort = AOkeyTable::ESort;
		const auto Row = [&]() { TArray<uint8> All; for (int32 i = 0; i < AOkeyTable::NumSlots; ++i) { const uint8 Tile = Table->Rack[(i + AOkeyTable::RowSlots) % AOkeyTable::NumSlots]; if (Tile != RYOkey::Closed) { All.Add(Tile); } } return All; };
		const int32 Num = Row().Num();
		bool bSorts = true, bColours = true;
		for (const ESort How : { ESort::Runs, ESort::Pairs, ESort::Colours })
		{
			Table->NextSort = How == ESort::Runs ? ESort::Runs : Table->NextSort;
			bSorts &= Table->NextSort == How;
			Mouse->Debug_LocalInput(2);
			Mouse->Debug_LocalInput(3);
			bSorts &= Row().Num() == Num && Table->Held == RYOkey::Closed && Table->NextSort != How;
		}
		TestTrue(TEXT("right clicks arrange the rack in three ways, and no tile gets lost"), bSorts && Table->NextSort == ESort::Runs);
		int32 Last = -1;
		for (const uint8 Tile : Row())
		{
			const int32 Worth = RYOkey::IsOkey(Tile, Shown.Indicator) ? 100 : RYOkey::FaceOf(Tile);
			bColours &= Worth >= Last;
			Last = Worth;
		}
		TestTrue(TEXT("by colours: one after the other, each from its lowest number up"), bColours);

		const int32 Full = SlotOf(Row()[0]);
		const FVector Before = (AOkeyTable::SlotSpot(Full) * Table->RackFrame(0)).GetLocation();
		PointAt(OnSlot(Full));
		Wait(0.6f);
		const int32 Shows = Table->Tiles.IndexOfByPredicate([&](const AOkeyTable::FTile& T) { return T.Id == Table->Rack[Full]; });
		const FTransform Up = Table->Tiles[Shows].Now;
		const FTransform Flat0 = AOkeyTable::SlotSpot(Full) * Table->RackFrame(0);
		const double Rise = FVector::DotProduct(Up.TransformPosition(FVector(-2.0, 0.0, 0.0)) - Flat0.TransformPosition(FVector(-2.0, 0.0, 0.0)), Flat0.GetUnitAxis(EAxis::X));
		TestTrue(TEXT("the tile under the pointer rises 1.5 cm and leans towards him"), Table->AimIndex == Full && FMath::IsNearlyEqual(Rise, 1.5, 0.1)
			&& FVector::DotProduct(Up.GetUnitAxis(EAxis::X), Flat0.GetUnitAxis(EAxis::Z)) > 0.1 && !Up.GetLocation().Equals(Before, 0.5));

		FRYTactileHudState Hud;
		TestTrue(TEXT("no card beside the table; the note above the rack says how it stands"), Table->TactileHudState(P[0], Hud) && !Hud.bPanelAside && Hud.bThin && !Hud.Tag.IsEmpty() && Hud.Status.IsEmpty() && Hud.Controls.Num() <= 3);
		Table->LocalToggleRules();
		FRYTactileHudState Rules;
		TestTrue(TEXT("the rules open with [H]"), Table->TactileHudState(P[0], Rules) && Rules.bPanelAside && Rules.Subtitle.ToString().Contains(Table->RulesText()) && Table->RulesText().Len() > 50);
		Table->LocalToggleRules();
		TestFalse(TEXT("and close with it"), Table->IsInfoOpen());
	}

	// ---- a few turns: he draws and throws with the pointer alone, the other one only plays along
	/** What he throws away: never the last tile of a hand that is through, the game has to go on here (G-234) */
	const auto Loose = [&](int32 Player)
	{
		const TArray<uint8>& Hand = Table->Rules.GetHand(Player);
		const auto Ends = [&](uint8 Tile) { return FRYOkeyGame::CanFinish(ERYOkeyMode::Plain, Hand, Tile, Shown.Indicator, false, false, 0); };
		const uint8 Best = Table->Rules.PickDiscard(Player);
		const uint8* Any = Ends(Best) ? Hand.FindByPredicate([&](uint8 Tile) { return !Ends(Tile); }) : nullptr;
		return Any ? *Any : Best;
	};
	int32 Turns = 0, Thrown = 0;
	bool bDrew = true, bThrew = true, bTookLeft = false;
	for (int32 Guard = 0; Guard < 40 && Turns < 16 && Shown.Phase == EOkeyPhase::Play; ++Guard)
	{
		Ready();
		if (Shown.Turn != 0)
		{
			const int32 Player = Table->PlayerOfSeat(2);
			if (Shown.bMustDraw) { Other(AOkeyTable::DrawChoice); }
			Other(AOkeyTable::DiscardChoice + Loose(Player));
			continue;
		}
		++Turns;
		if (Shown.bMustDraw)
		{
			const int32 Left = Table->LeftOf(0);
			const int32 There = Table->NumThrown(Left);
			const bool bLeft = !bTookLeft && !Shown.bHundred && There >= 4;
			bReach &= PointAt(bLeft ? PileTop(Left) : FVector(9.0, 0.0, 58.5));
			TestTrue(TEXT("it aims at the stock, or at the top of the neighbour's pile"), Table->AimAt == (bLeft ? AOkeyTable::EAim::Left : AOkeyTable::EAim::Stock));
			Press(true);
			Press(false);
			Ready();
			bDrew &= !Shown.bMustDraw;
			if (bLeft)
			{
				bTookLeft = Table->NumThrown(Left) == There - 1;
			}
			Wait(0.3f);
		}
		const TArray<uint8> Hand = Mouse->GetStationPrivate();
		const uint8 Tile = Loose(Table->PlayerOfSeat(0));
		const int32 Slot = SlotOf(Tile);
		if (!TestTrue(TEXT("the tile stands on the rack"), Hand.Contains(Tile) && Slot != INDEX_NONE))
		{
			break;
		}
		bReach &= PointAt(OnSlot(Slot));
		Press(true);
		bThrew &= Table->Held == Tile;
		const int32 Mine = Table->NumThrown(0);
		bReach &= PointAt(Mine > 0 ? PileTop(0) : Table->ThrownSpot(0, 0, 1));
		Wait(0.4f);
		const int32 Index = Table->Tiles.IndexOfByPredicate([Tile](const AOkeyTable::FTile& T) { return T.Id == Tile; });
		const FVector Over = Table->Tiles[Index].Now.GetLocation() - Table->ThrownSpot(0, Mine, Mine + 1);
		bThrew &= Over.Size2D() < 0.6 && Over.Z > 1.0 && Over.Z < 4.0; // it hovers over the pile
		Press(false);
		Wait(0.2f);
		bThrew &= Table->NumThrown(0) == Mine + 1 && Shown.Thrown[0].Tiles.Last() == Tile;
		++Thrown;
	}
	TestTrue(TEXT("sixteen turns"), Turns == 16 && Thrown == 16);
	TestTrue(TEXT("a click on the stock draws"), bDrew);
	TestTrue(TEXT("a tile dragged over the own pile hovers there and is thrown away"), bThrew);
	TestTrue(TEXT("the neighbour's last tile was taken from the top of his pile"), bTookLeft);
	TestTrue(TEXT("the pointer reached everything without moving the view"), bReach && PC[0]->GetControlRotation().Equals(Look, 0.01f));

	// ---- the piles
	Wait(2.f);
	for (const int32 Seat : { 0, 2 })
	{
		const int32 Count = Table->NumThrown(Seat);
		TArray<const AOkeyTable::FTile*> Pile;
		for (const AOkeyTable::FTile& Tile : Table->Tiles) { if (Tile.Zone == AOkeyTable::EZone::Thrown && Tile.Whose == Seat) { Pile.Add(&Tile); } }
		Pile.Sort([](const AOkeyTable::FTile& A, const AOkeyTable::FTile& B) { return A.Place < B.Place; });
		bool bOne = Pile.Num() == Count && Count > 12, bUp = true;
		int32 Seen = 0;
		for (int32 i = 0; i < Pile.Num(); ++i)
		{
			const FVector At = Pile[i]->Now.GetLocation();
			bOne &= FVector::Dist2D(At, Pile.Last()->Now.GetLocation()) < 0.6;
			bUp &= i == 0 || At.Z > Pile[i - 1]->Now.GetLocation().Z - 0.02;
			Seen += Pile[i]->Now.GetScale3D().X > 1.49; // G-208: as large as the last one
			bUp &= i < Pile.Num() - 2 || FMath::Abs(Pile[i]->Now.GetUnitAxis(EAxis::Z).Z) > 0.999; // and flat
		}
		AddInfo(FString::Printf(TEXT("pile of stool %d: %d tiles, %d seen, top at %.1f"), Seat, Count, Seen, Pile.Num() > 0 ? Pile.Last()->Now.GetLocation().Z : 0.0));
		TestTrue(TEXT("all the tiles somebody threw away lie at one place"), bOne);
		TestTrue(TEXT("every one on top of the one before"), bUp);
		TestTrue(TEXT("the pile stops growing"), Seen == 2 && Pile.Last()->Now.GetLocation().Z < 58.0 + 2 * 1.65);
	}

#if WITH_EDITOR
	// ---- G-234: the last tile finishes the hand in the middle and aside; one click on the middle opens
	{
		using RYOkey::Make;
		using EAim = AOkeyTable::EAim;
		const FVector Stock(9.0, 0.0, 58.5), Cloth(12.0, -24.0, 58.0); // the middle, and a place between the middle and the groups of somebody else
		/** He has these tiles and the turn; they stand on his rack so that no two that belong together touch */
		auto Give = [&](bool bHundred, const TArray<uint8>& Hand)
		{
			Table->Shown.Phase = EOkeyPhase::Result;
			if (Shown.bHundred != bHundred) { Table->ChangeGameKind(bHundred ? 1 : 0); }
			const bool bDealt = Table->Deal(0) && Table->DealKnown(0, Hand) == Hand.Last();
			Ready();
			Wait(2.f);
			for (uint8& Slot : Table->Rack) { Slot = RYOkey::Closed; }
			for (int32 i = 0; i < Hand.Num(); ++i)
			{
				const int32 At = i * 5 % Hand.Num(); // 5 has no common divisor with 21 or 22; the hands of 15 go by 7
				Table->Rack[Hand.Num() == 15 ? i * 7 % 15 : At] = Hand[i];
			}
			Table->ReadRack();
			Table->Settle(false, true);
			return bDealt && Shown.Phase == EOkeyPhase::Play && Table->IsMyTurn() && !Shown.bMustDraw;
		};
		/** Takes that tile from the rack and lets go of it there */
		auto Carry = [&](uint8 Tile, const FVector& To, EAim Wanted)
		{
			bool bAll = PointAt(OnSlot(SlotOf(Tile)));
			Press(true);
			bAll &= Table->Held == Tile && PointAt(To) && Table->AimAt == Wanted;
			Press(false);
			Wait(1.4f); // a tile that the server does not take is back on the rack after 1.2 seconds
			return bAll;
		};
		auto Aside = [&]() { return Table->NumThrown(0) > 0 ? PileTop(0) : Table->ThrownSpot(0, 0, 1); };
		const int32 Me = Table->PlayerOfSeat(0);
		auto Won = [&]() { return Shown.Phase == EOkeyPhase::Result && Shown.MoveKind == EOkeyMove::Finish && Table->Rules.GetWinner() == Table->PlayerOfSeat(0); };

		const TArray<uint8> Plain = { Make(0, 1), Make(0, 2), Make(0, 3), Make(0, 4), Make(1, 9), Make(1, 10), Make(1, 11), Make(1, 12), Make(0, 7), Make(1, 7), Make(2, 7), Make(0, 13), Make(2, 13), Make(3, 13), Make(3, 5) };
		TestTrue(TEXT("plain: a hand that is through"), Give(false, Plain));
		TestTrue(TEXT("plain: the last tile thrown aside finishes"), Carry(Plain.Last(), Aside(), EAim::OwnThrown) && Won());
		TestTrue(TEXT("plain: into the middle too"), Give(false, Plain) && Carry(Plain.Last(), Stock, EAim::Middle) && Won());
		TestTrue(TEXT("plain: another tile thrown aside is only thrown away"), Give(false, Plain) && Carry(Make(0, 7), Aside(), EAim::OwnThrown) && Shown.Phase == EOkeyPhase::Play
			&& Shown.MoveKind == EOkeyMove::Discard && Shown.Turn != 0);
		TestTrue(TEXT("plain: and it does not go into the middle"), Give(false, Plain) && Carry(Make(0, 7), Stock, EAim::Middle) && Shown.Phase == EOkeyPhase::Play && Table->IsMyTurn()
			&& Table->Rules.GetHand(Me).Num() == 15);

		// 46 + 42 + 24 + 6 + 15 = 133, and five that belong to nothing
		const TArray<uint8> Opens = { Make(0, 10), Make(0, 11), Make(0, 12), Make(0, 13), Make(1, 9), Make(1, 10), Make(1, 11), Make(1, 12), Make(0, 8), Make(2, 8), Make(3, 8), Make(3, 1), Make(3, 2), Make(3, 3),
			Make(0, 5), Make(1, 5), Make(2, 5), Make(3, 9), Make(2, 1), Make(1, 2), Make(2, 12), Make(0, 2) };
		TestTrue(TEXT("101: a hand that can open, but nothing of it stands together"), Give(true, Opens) && Table->RackSum < 101 && Table->BestSum >= 101 && Table->CanOpen());
		TestTrue(TEXT("101: he points at the cloth in the middle"), PointAt(Cloth) && Table->AimAt == EAim::OwnArea);
		Press(true);
		Press(false);
		Wait(0.3f);
		TestTrue(TEXT("101: one click opens"), Table->Rules.HasOpened(Table->PlayerOfSeat(0)) && Shown.Melds.Num() >= 5 && Table->Rules.GetHand(Table->PlayerOfSeat(0)).Num() == 5 && Table->IsMyTurn());
		Ready();
		TestTrue(TEXT("101: an opened hand that is not through only throws away"), Carry(Make(3, 9), Aside(), EAim::OwnThrown) && Shown.Phase == EOkeyPhase::Play && Shown.MoveKind == EOkeyMove::Discard);

		// 21 tiles in groups, 46 + 42 + 24 + 6 + 15 + 18 and the last one
		TArray<uint8> Through = Opens;
		Through.SetNum(17);
		Through.Append({ Make(2, 9), Make(2, 10), Make(2, 11), Make(2, 12), Make(1, 2) });
		TestTrue(TEXT("101: from the hand, thrown aside"), Give(true, Through) && Carry(Through.Last(), Aside(), EAim::OwnThrown) && Won() && Table->Rules.IsDoubleFinish());
		TestTrue(TEXT("101: from the hand, into the middle"), Give(true, Through) && Carry(Through.Last(), Cloth, EAim::OwnArea) && Won());
		TestTrue(TEXT("101: opens with one click on the very middle"), Give(true, Through) && PointAt(FVector(0.0, 0.0, 58.0)) && Table->AimAt == EAim::OwnArea && Table->CanOpen());
		Press(true);
		Press(false);
		Wait(0.3f);
		Ready();
		TestTrue(TEXT("101: one tile stays"), Table->Rules.GetHand(Table->PlayerOfSeat(0)).Num() == 1 && Shown.Phase == EOkeyPhase::Play);
		TestTrue(TEXT("101: and thrown aside it ends the hand"), Carry(Through.Last(), Aside(), EAim::OwnThrown) && Won());

		// Nothing to open with
		const TArray<uint8> Poor = { Make(0, 1), Make(0, 3), Make(0, 5), Make(0, 7), Make(0, 9), Make(0, 11), Make(1, 2), Make(1, 4), Make(1, 6), Make(1, 8), Make(1, 10), Make(1, 12), Make(2, 1), Make(2, 3),
			Make(2, 5), Make(2, 7), Make(2, 9), Make(2, 11), Make(3, 2), Make(3, 4), Make(3, 6), Make(3, 8) };
		TestTrue(TEXT("101: a poor hand"), Give(true, Poor) && !Table->CanOpen() && PointAt(Cloth));
		Press(true);
		Press(false);
		Wait(0.3f);
		TestTrue(TEXT("101: a click opens nothing"), !Table->Rules.HasOpened(Table->PlayerOfSeat(0)) && Table->Rules.GetHand(Table->PlayerOfSeat(0)).Num() == 22);
		TestTrue(TEXT("101: thrown aside a tile is only thrown away"), Carry(Make(0, 1), Aside(), EAim::OwnThrown) && Shown.Phase == EOkeyPhase::Play && Shown.MoveKind == EOkeyMove::Discard);
	}
#endif

	// ---- up again
	P[0]->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Cancelled);
	Wait(1.f);
	TestTrue(TEXT("he stands beside the table and has his old view back"), !P[0]->IsSeated() && P[0]->IsThirdPerson() && Table->LocalSeat == INDEX_NONE);
	TestFalse(TEXT("the mouse turns the view again"), Mouse->LocalTakeLook(FVector2D(1.0, 0.0)));
	return true;
}

#endif
