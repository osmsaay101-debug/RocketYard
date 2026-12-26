// G-08 without starting the game: the rules over whole decks, then the real table with real prisoners and controllers in a world of its own.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Pisti; Quit" -unattended -nosplash -nullrhi
// With -AllowCommandletRendering -RenderOffscreen -RYPistiPictures=<folder> instead of -nullrhi also pictures.
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/PistiRules.h"
#include "Activities/PistiTable.h"
#include "AssetCompilingManager.h"
#include "Camera/CameraComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "ContentStreaming.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/PointLight.h"
#include "Engine/SceneCapture2D.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/WorldSettings.h"
#include "ImageUtils.h"
#include "Misc/App.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Player/CH_Prisoner.h"
#include "ShaderCompiler.h"
#include "Tactile/RYTactileComponent.h"
#include "TimerManager.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYPistiRulesTest, "RocketYard.Pisti.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYPistiTableTest, "RocketYard.Pisti.Table", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace RYPistiTestLocal
{
	/** A deck that deals exactly these: hands of the first round, the four table cards, then the hands of the next rounds. The rest follows in any order. */
	TArray<uint8> DeckOf(std::initializer_list<uint8> First)
	{
		TArray<uint8> Order(First);
		for (uint8 Card = 0; Card < RYPisti::NumCards; ++Card)
		{
			Order.AddUnique(Card);
		}
		Algo::Reverse(Order); // the next card is the last one
		return Order;
	}
}

bool FRYPistiRulesTest::RunTest(const FString& Parameters)
{
	using namespace RYPistiTestLocal;
	using RYPisti::Make;
	const FRYPistiPoints Worth;
	TestTrue(TEXT("what the cards are worth"), Worth.Of(Make(0, 10)) == 1 && Worth.Of(Make(1, 0)) == 1 && Worth.Of(Make(2, 9)) == 3 && Worth.Of(Make(3, 1)) == 2
		&& Worth.Of(Make(0, 9)) == 0 && Worth.Of(Make(2, 1)) == 0);

	// ---- whole decks: nothing gets lost, every deck is worth the same
	FRandomStream Stream(8);
	int32 Pistis = 0, Decks = 0, Ties = 0;
	bool bAllThere = true, bSums = true, bOwnTurnOnly = true, bClosed = true;
	for (int32 n = 0; n < 2000; ++n)
	{
		const int32 Players = n % 2 ? 4 : 2;
		FRYPistiGame Game;
		if (!Game.Start(Players, n % Players, [&Stream]() { return Stream.GetUnsignedInt(); }))
		{
			AddError(TEXT("a deck does not start"));
			return false;
		}
		bClosed &= Game.GetClosed() == 3 && Game.GetPile().Num() == 4 && Game.GetStock() == 52 - 4 - 4 * Players;
		int32 Moves = 0;
		while (Game.IsRunning() && Moves < 60)
		{
			const int32 Turn = Game.GetTurn();
			ERYPistiTake Take;
			bOwnTurnOnly &= !Game.Play((Turn + 1) % Players, Game.GetHand((Turn + 1) % Players).Num() ? Game.GetHand((Turn + 1) % Players)[0] : 0, Take);
			const uint8 Card = n % 3 ? Game.PickFor(Turn) : Game.GetHand(Turn)[Stream.RandHelper(Game.GetHand(Turn).Num())];
			if (!Game.Play(Turn, Card, Take))
			{
				break;
			}
			++Moves;
			Game.DealIfNeeded();
		}
		TSet<uint8> Seen;
		for (int32 Side = 0; Side < 2; ++Side)
		{
			Seen.Append(Game.GetTaken(Side));
		}
		Seen.Append(Game.GetPile());
		bAllThere &= Game.IsOver() && Moves == 48 && Seen.Num() == 52 && (Game.GetLastTaker() < 0 || Game.GetPile().Num() == 0);
		const bool bTie = Game.GetTaken(0).Num() == Game.GetTaken(1).Num();
		const int32 Tens = (Game.GetPistis(0) + Game.GetPistis(1)) * 10 + (Game.GetJackPistis(0) + Game.GetJackPistis(1)) * 20;
		bSums &= Game.GetLastTaker() < 0 || Game.GetPoints(0) + Game.GetPoints(1) == 13 + (bTie ? 0 : 3) + Tens; // 4 jacks, 4 aces, 3, 2
		Pistis += Tens / 10;
		Ties += bTie;
		++Decks;
	}
	AddInfo(FString::Printf(TEXT("%d decks, %.2f pistis each, %d with 26 cards on both sides"), Decks, static_cast<float>(Pistis) / Decks, Ties));
	TestTrue(TEXT("three closed cards and an open one, four in every hand"), bClosed);
	TestTrue(TEXT("after 48 moves all 52 cards are with the sides"), bAllThere);
	TestTrue(TEXT("the points of a deck add up"), bSums);
	TestTrue(TEXT("nobody plays out of turn"), bOwnTurnOnly);

	// ---- single moves, two players; the hands are dealt one card at a time: 0, 1, 0, 1 ...
	{
		FRYPistiGame Game;
		const uint8 Jack = Make(0, 10), Five = Make(0, 4), Five2 = Make(1, 4), Jack2 = Make(1, 10), Jack3 = Make(2, 10), King = Make(0, 12), King2 = Make(1, 12), Nine = Make(3, 8);
		// hand 0: J, 5, J3, 9   hand 1: 5', K', J2, 2 of hearts   table: 3, 4, 6 closed, K open
		TestTrue(TEXT("a known deck"), Game.StartWith(2, 0, DeckOf({ Jack, Five2, Five, King2, Jack3, Jack2, Nine, Make(1, 1), Make(0, 2), Make(0, 3), Make(0, 5), King })));
		ERYPistiTake Take;
		TestTrue(TEXT("not a card he does not hold"), !Game.Play(0, Five2, Take) && Game.GetTurn() == 0);
		TestTrue(TEXT("a jack takes everything"), Game.Play(0, Jack, Take) && Take == ERYPistiTake::Take && Game.GetTaken(0).Num() == 5 && Game.GetPile().Num() == 0);
		TestTrue(TEXT("a card on the empty table stays"), Game.Play(1, Five2, Take) && Take == ERYPistiTake::None && Game.GetPile().Num() == 1);
		TestTrue(TEXT("the same rank on a single card: pisti"), Game.Play(0, Five, Take) && Take == ERYPistiTake::Pisti && Game.GetPistis(0) == 1);
		TestTrue(TEXT("a jack on the empty table takes nothing"), Game.Play(1, Jack2, Take) && Take == ERYPistiTake::None);
		TestTrue(TEXT("a jack on a single jack: the double one"), Game.Play(0, Jack3, Take) && Take == ERYPistiTake::JackPisti && Game.GetJackPistis(0) == 1);
		TestEqual(TEXT("10 + 20 + three jacks"), Game.GetPoints(0), 33);
		Game.Play(1, King2, Take);
		Game.Play(0, Nine, Take);
		TestTrue(TEXT("another rank stays on top"), Take == ERYPistiTake::None && Game.GetPile().Num() == 2);
	}
	{
		// a jack on a single card that is no jack takes it, but that is no pisti
		FRYPistiGame Game;
		TestTrue(TEXT("a second known deck"), Game.StartWith(2, 0, DeckOf({ Make(0, 12), Make(0, 6), Make(0, 7), Make(0, 10), Make(0, 8), Make(1, 1), Make(1, 2), Make(1, 3), Make(2, 1), Make(2, 2), Make(2, 3), Make(1, 12) })));
		ERYPistiTake Take;
		TestTrue(TEXT("king on king with closed cards below"), Game.Play(0, Make(0, 12), Take) && Take == ERYPistiTake::Take);
		Game.Play(1, Make(0, 6), Take);
		Game.Play(0, Make(0, 7), Take);
		TestTrue(TEXT("a jack takes two"), Game.Play(1, Make(0, 10), Take) && Take == ERYPistiTake::Take && Game.GetTaken(1).Num() == 3 && Game.GetPistis(1) == 0);
	}
	return true;
}

namespace RYPistiTestLocal
{
	UCameraComponent* EyeOf(const ACH_Prisoner* Prisoner)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		UCameraComponent** Found = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		return Found ? *Found : nullptr;
	}

	struct FTableCamera
	{
		FString Folder;
		USceneCaptureComponent2D* Eye = nullptr;
		UTextureRenderTarget2D* Target = nullptr;

		void Open(UWorld* World, const FActorSpawnParameters& Always)
		{
			if (!FParse::Value(FCommandLine::Get(), TEXT("RYPistiPictures="), Folder) || !FApp::CanEverRender())
			{
				return;
			}
			auto Lamp = [&](const FVector& At, float Lumens)
			{
				if (APointLight* L = World->SpawnActor<APointLight>(At, FRotator::ZeroRotator, Always))
				{
					L->PointLightComponent->SetMobility(EComponentMobility::Movable);
					L->PointLightComponent->SetIntensityUnits(ELightUnits::Lumens);
					L->PointLightComponent->SetIntensity(Lumens);
					L->PointLightComponent->SetAttenuationRadius(900.f);
					L->PointLightComponent->SetSourceRadius(8.f);
				}
			};
			Lamp(FVector(30.0, -40.0, 260.0), 1100.f);
			Lamp(FVector(-190.0, 160.0, 170.0), 500.f);
			Target = NewObject<UTextureRenderTarget2D>(World);
			Target->InitCustomFormat(1280, 720, PF_B8G8R8A8, false);
			Target->TargetGamma = 2.2f;
			Eye = World->SpawnActor<ASceneCapture2D>(FVector::ZeroVector, FRotator::ZeroRotator, Always)->GetCaptureComponent2D();
			Eye->TextureTarget = Target;
			Eye->CaptureSource = SCS_FinalColorLDR;
			Eye->bCaptureEveryFrame = Eye->bCaptureOnMovement = false;
			Eye->bAlwaysPersistRenderingState = true;
			Eye->PostProcessSettings.bOverride_AutoExposureMethod = true;
			Eye->PostProcessSettings.AutoExposureMethod = AEM_Manual;
			Eye->PostProcessSettings.bOverride_AutoExposureApplyPhysicalCameraExposure = true;
			Eye->PostProcessSettings.AutoExposureApplyPhysicalCameraExposure = false;
			Eye->PostProcessSettings.bOverride_AutoExposureBias = true;
			Eye->PostProcessSettings.AutoExposureBias = -2.f;
		}

		/** Me: through his eyes; null: from From to To */
		void Shoot(UWorld* World, const TCHAR* Name, ACH_Prisoner* Me, const FVector& From = FVector::ZeroVector, const FVector& To = FVector::ZeroVector, float Fov = 60.f)
		{
			if (!Eye)
			{
				return;
			}
			for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
			{
				TInlineComponentArray<UPrimitiveComponent*> Parts(*It);
				for (UPrimitiveComponent* C : Parts) // the capture belongs to nobody: show what only the owner sees, hide what the owner does not see
				{
					C->SetHiddenInSceneCapture(*It == Me ? C->bOwnerNoSee : C->bOnlyOwnerSee || C->ComponentHasTag(TEXT("OwnerOnly")));
					if (C->bOnlyOwnerSee)
					{
						C->ComponentTags.AddUnique(TEXT("OwnerOnly"));
						C->SetOnlyOwnerSee(false);
					}
				}
			}
			for (TActorIterator<AActor> It(World); It; ++It)
			{
				TInlineComponentArray<UPrimitiveComponent*> Parts(*It);
				for (UPrimitiveComponent* C : Parts)
				{
					TArray<UTexture*> Used;
					C->GetUsedTextures(Used, EMaterialQualityLevel::High);
					for (UTexture* T : Used)
					{
						if (UTexture2D* T2 = Cast<UTexture2D>(T)) { T2->SetForceMipLevelsToBeResident(600.f); }
					}
				}
			}
			IStreamingManager::Get().StreamAllResources(10.f);
			if (Me)
			{
				const UCameraComponent* View = EyeOf(Me);
				Eye->SetWorldLocationAndRotation(View->GetComponentLocation(), View->GetComponentRotation());
			}
			else
			{
				Eye->SetWorldLocationAndRotation(From, (To - From).Rotation());
			}
			const ASeatedGameTable* At = ASeatedGameTable::SatOn(Me);
			Eye->FOVAngle = At ? At->GetSeatFov() : Me ? 90.f : Fov;
			for (int32 i = 0; i < 10; ++i)
			{
				Eye->CaptureScene();
				if (i < 2) // the first pictures only ask for the materials
				{
					FlushRenderingCommands();
					FAssetCompilingManager::Get().FinishAllCompilation();
					if (GShaderCompilingManager) { GShaderCompilingManager->FinishAllCompilation(); }
				}
			}
			FlushRenderingCommands();
			FImage Picture;
			if (FImageUtils::GetRenderTargetImage(Target, Picture))
			{
				for (FColor& C : Picture.AsBGRA8()) { C.A = 255; }
				FImageUtils::SaveImageByExtension(*(Folder / Name + TEXT(".png")), Picture);
			}
		}
	};
}

bool FRYPistiTableTest::RunTest(const FString& Parameters)
{
	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYPistiTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it: actors begin when they are spawned
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 60.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 60.f);
			for (TActorIterator<ACH_Prisoner> It(World); It; ++It) // what the player camera manager does: the camera follows the view
			{
				FMinimalViewInfo View;
				RYPistiTestLocal::EyeOf(*It)->GetCameraView(1.f / 60.f, View);
			}
		}
	};
	AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(12.0, 12.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));

	APistiTable* Table = World->SpawnActor<APistiTable>(APistiTable::StaticClass(), FTransform::Identity, Always);
	APC_PrisonerController* PC[4] = {};
	ACH_Prisoner* P[4] = {};
	for (int32 i = 0; i < 4; ++i)
	{
		const FTransform Frame = APistiTable::SeatFrame(i);
		PC[i] = World->SpawnActor<APC_PrisonerController>(APC_PrisonerController::StaticClass(), FTransform::Identity, Always);
		P[i] = World->SpawnActor<ACH_Prisoner>(ACH_Prisoner::StaticClass(), FTransform(Frame.GetRotation(), Frame.TransformPosition(FVector(-150.0, 0.0, 100.0))), Always);
		if (!TestTrue(TEXT("table, prisoner and controller"), Table && PC[i] && P[i]))
		{
			return false;
		}
		if (i == 0) { PC[i]->SetAsLocalPlayerController(); } // the player of this machine; the others are far away
		PC[i]->Possess(P[i]);
		P[i]->GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPoseAndRefreshBones; // nobody looks at them between the pictures
	}
	Wait(0.4f);
	RYPistiTestLocal::FTableCamera Camera;
	Camera.Open(World, Always);
	TestTrue(TEXT("models: table, stool, card, clip"), Table->TableMesh->GetStaticMesh() && Table->Stools[0]->GetStaticMesh() && Table->CardMesh->GetStaticMesh() && Table->PlayAnim);
	TestTrue(TEXT("sounds"), Table->PlaySounds.Num() == 3 && Table->DealSounds.Num() == 2 && Table->ShuffleSound && Table->TakeSound && Table->PistiSound);
	TestFalse(TEXT("an empty table does not tick"), Table->IsActorTickEnabled());
	Camera.Shoot(World, TEXT("1_empty"), nullptr, FVector(-150.0, 110.0, 150.0), FVector(0.0, 0.0, 45.0));

	const FPistiShown& Shown = Table->Shown;
	auto Private = [&](int32 i) -> const TArray<uint8>& { return P[i]->GetTactileComponent()->GetStationPrivate(); };
	auto Sit = [&](int32 i)
	{
		IInteractableInterface::Execute_Interact(Table, PC[i]);
		return Table->SeatOf(P[i]);
	};
	auto Choose = [&](int32 i, int32 Choice) { P[i]->GetTactileComponent()->Server_StationChoice_Implementation(Table, Choice); };
	auto Ready = [&]() { Wait(FMath::Max(0.f, Shown.ReadyAt - Table->ServerNow()) + 0.05f); };
	/** The seat whose turn it is plays what the server would play for it */
	auto PlayOne = [&]() { const int32 Seat = Shown.Turn; Choose(Seat, Table->Rules.PickFor(Table->Rules.GetTurn())); };
	/** What the others' machines get to know must not say what somebody holds or which cards lie closed */
	auto Secret = [&]()
	{
		bool bSecret = true;
		TSet<uint8> Hidden;
		for (int32 i = 0; i < 4; ++i)
		{
			const int32 Player = Table->PlayerOfSeat(i);
			if (Player != INDEX_NONE)
			{
				bSecret &= Private(i) == Table->Rules.GetHand(Player) && Private(i).Num() == Shown.InHand[i];
				Hidden.Append(Table->Rules.GetHand(Player));
			}
			else
			{
				bSecret &= Private(i).Num() == 0;
			}
		}
		for (int32 i = 0; i < Table->Rules.GetClosed(); ++i) { bSecret &= Shown.Pile[i] == RYPisti::Closed; }
		for (const uint8 Card : Shown.Pile) { bSecret &= !Hidden.Contains(Card); }
		return bSecret && !Hidden.Contains(Shown.MoveCard);
	};

	// ---- two players
	TestEqual(TEXT("the nearest stool"), Sit(0), 0);
	Wait(1.2f);
	TestTrue(TEXT("seated with the cards' pose"), P[0]->IsSeated());
	Choose(0, APistiTable::DealChoice);
	TestTrue(TEXT("alone there is no game"), Shown.Phase == EPistiPhase::Open);
	TestEqual(TEXT("the other side of the table"), Sit(2), 2);
	Wait(0.5f);
	Choose(1, APistiTable::DealChoice);
	TestTrue(TEXT("somebody who does not sit here cannot deal"), Shown.Phase == EPistiPhase::Open);
	Choose(0, APistiTable::DealChoice);
	TestTrue(TEXT("dealt: four each, three closed cards and an open one"), Shown.Phase == EPistiPhase::Play && Shown.InHand[0] == 4 && Shown.InHand[2] == 4 && Shown.InHand[1] == 0
		&& Shown.Stock == 40 && Shown.Pile.Num() == 4 && Shown.Pile[2] == RYPisti::Closed && Shown.Pile[3] != RYPisti::Closed);
	TestTrue(TEXT("whoever did not deal begins"), Shown.Turn == 2);
	TestTrue(TEXT("each hand only at its owner"), Secret());
	PlayOne();
	TestTrue(TEXT("no card before all have landed"), Shown.Move == 0);
	TestEqual(TEXT("no third player in the middle of a deck"), Sit(1), static_cast<int32>(INDEX_NONE));
	Wait(1.0f);
	Camera.Shoot(World, TEXT("2_shuffle"), P[0]);
	Ready();
	TestTrue(TEXT("the cards lie where the state says"), Table->CardsMatch());
	if (!TestTrue(TEXT("a hand"), Private(0).Num() == 4))
	{
		return false;
	}
	Choose(0, Private(0)[0]);
	TestTrue(TEXT("not his turn"), Shown.Move == 0);
	Choose(2, Private(0)[0]);
	TestTrue(TEXT("not a card of another hand"), Shown.Move == 0);
	Choose(2, 77);
	TestTrue(TEXT("no such card"), Shown.Move == 0);
	PlayOne();
	TestTrue(TEXT("a card is played"), Shown.Move == 1 && Shown.MoveSeat == 2);
	Ready();
	P[0]->SetActorRotation(FRotator::ZeroRotator);
	Wait(0.6f);
	{
		// The own hand: the server's cards, seen from the seat; he looks at one of them
		const TArray<int32>& Hand = Table->HandZone[0];
		bool bFaces = Hand.Num() == 4;
		for (int32 i = 0; i < Hand.Num(); ++i) { bFaces &= Table->Cards[Hand[i]].Id == Private(0)[i]; }
		TestTrue(TEXT("his cards show their faces to him"), bFaces);
		bool bOthers = true;
		for (const int32 i : Table->HandZone[2]) { bOthers &= Table->Cards[i].Id == RYPisti::Closed; }
		TestTrue(TEXT("the other hand shows nothing"), bOthers);
		Camera.Shoot(World, TEXT("3_turn"), P[0]);
		// The mouse moves the pointer, never the view (G-128)
		const FRotator Seat = PC[0]->GetControlRotation();
		const FVector Eyes = RYPistiTestLocal::EyeOf(P[0])->GetComponentLocation();
		URYTactileComponent* Mouse = P[0]->GetTactileComponent();
		bool bTook = Mouse->LocalTakeLook(FVector2D(3.0, 2.0)) && Mouse->LocalTakeLook(FVector2D(-2.0, -5.0));
		Wait(0.3f);
		TestTrue(TEXT("the view stands still when the mouse moves"), bTook && PC[0]->GetControlRotation().Equals(Seat, 0.01f)
			&& RYPistiTestLocal::EyeOf(P[0])->GetComponentLocation().Equals(Eyes, 0.05f) && FMath::IsNearlyEqual(FRotator::NormalizeAxis(Seat.Pitch), Table->GetSeatViewPitch(), 0.5f));
		/** The pointer over a point of the world, as the mouse would bring it there */
		auto PointAt = [&](const FVector& Spot)
		{
			const FVector To = Seat.UnrotateVector(Spot - Table->PointerAim().ViewLoc);
			const FVector2D Way = FVector2D(To.Y / To.X, To.Z / To.X) - Table->Pointer;
			const FVector2D Old = Table->Pointer;
			Mouse->LocalTakeLook(FVector2D(1.0, 0.0));
			const double Unit = Table->Pointer.X - Old.X;
			Mouse->LocalTakeLook(FVector2D(Way.X / Unit - 1.0, Way.Y / Unit));
			Wait(0.1f);
		};
		TSet<int32> Reached;
		bool bRight = true;
		const FTransform Fan = Table->FanOf(0) * Table->GetActorTransform();
		for (int32 i = 0; i < Hand.Num(); ++i)
		{
			PointAt(Table->FanCard(Fan, i, Hand.Num(), true, 0.f).TransformPosition(FVector(3.0, -2.0, 0.0)));
			bRight &= Table->Pointed == Hand[i];
			Reached.Add(Table->Pointed);
		}
		TestTrue(TEXT("the pointer reaches each of the four cards"), bRight && Reached.Num() == 4);
		PointAt(Table->GetActorTransform().TransformPosition(FVector(0.0, 0.0, 58.0)));
		TestEqual(TEXT("beside the cards it chooses none"), Table->Pointed, static_cast<int32>(INDEX_NONE));
		{
			// G-207: from above and back; his cards stay where they are
			const FVector Low = Table->PointerAim().ViewLoc, FanAt = Fan.GetLocation();
			Table->LocalToggleInfo();
			Wait(0.25f);
			TestTrue(TEXT("he sees the table from above"), Table->IsFromAbove() && Table->PointerAim().ViewLoc.Z > Low.Z + 20.0 && (Table->FanOf(0) * Table->GetActorTransform()).GetLocation().Equals(FanAt, 0.01));
			Table->LocalToggleInfo();
			Wait(0.25f);
			TestTrue(TEXT("and as before"), Table->PointerAim().ViewLoc.Equals(Low, 0.01));
			// G-209: the card he points at rises 1.5 cm and leans towards him. No card beside the table, the rules open with [H]
			const FTransform Rest = Table->FanCard(Fan, 1, Hand.Num(), true, 0.f), Chosen = Table->FanCard(Fan, 1, Hand.Num(), true, 1.f);
			const double Lean = FVector::DotProduct(Chosen.GetUnitAxis(EAxis::X), Rest.GetUnitAxis(EAxis::Z));
			TestTrue(TEXT("the card under the pointer"), FMath::IsNearlyEqual(FVector::DotProduct(Chosen.GetLocation() - Rest.GetLocation(), Rest.GetUnitAxis(EAxis::X)), 1.5, 0.05) && Lean > 0.1 && Lean < 0.2);
			FRYTactileHudState Line, Rules;
			TestTrue(TEXT("one line"), Table->TactileHudState(P[0], Line) && Line.bThin && !Line.bPanelAside);
			Table->LocalToggleRules();
			TestTrue(TEXT("the rules"), Table->TactileHudState(P[0], Rules) && Rules.bPanelAside && Rules.Subtitle.ToString().Contains(Table->RulesText()) && Table->RulesText().Len() > 50);
			Table->LocalToggleRules();
		}
		PointAt(Table->FanCard(Fan, 2, Hand.Num(), true, 0.f).TransformPosition(FVector(3.0, -2.0, 0.0)));
		Wait(0.5f);
		Camera.Shoot(World, TEXT("4_look_at_card"), P[0]);
		const int32 Looked = Table->Pointed;
		if (TestTrue(TEXT("he points at a card and it is his turn"), Looked != INDEX_NONE && Table->IsMyTurn()))
		{
			const uint8 Card = Table->Cards[Looked].Id;
			P[0]->GetTactileComponent()->Debug_LocalInput(0);
			TestTrue(TEXT("a click plays the card he points at"), Shown.Move == 2 && Shown.MoveCard == Card);
		}
		Wait(0.12f);
		Camera.Shoot(World, TEXT("5_card_flies"), P[0]);
	}
	Camera.Shoot(World, TEXT("6_two_players"), nullptr, FVector(-60.0, 210.0, 160.0), FVector(0.0, 0.0, 62.0), 55.f);

	int32 Guard = 0;
	bool bSecret = true, bMatch = true, bPisti = false;
	while (Shown.Phase == EPistiPhase::Play && Guard++ < 60)
	{
		Ready();
		bMatch &= Table->CardsMatch();
		if (Shown.Phase == EPistiPhase::Play) { PlayOne(); }
		bSecret &= Secret();
		if (!bPisti && Shown.MoveTake >= static_cast<uint8>(ERYPistiTake::Pisti)) { bPisti = true; Wait(0.3f); Camera.Shoot(World, TEXT("7_pisti"), P[0]); }
		if (Guard == 14) { Ready(); Camera.Shoot(World, TEXT("8_middle"), P[0]); }
	}
	Ready();
	TestTrue(TEXT("a whole deck"), Shown.Phase == EPistiPhase::Result && Shown.Move == 48 && Shown.Taken[0] + Shown.Taken[1] == 52);
	TestTrue(TEXT("no hand ever became known"), bSecret);
	TestTrue(TEXT("the cards on the table followed every move"), bMatch && Table->CardsMatch());
	TestTrue(TEXT("points"), Shown.Points[0] == Table->Rules.GetPoints(0) && Shown.Points[1] == Table->Rules.GetPoints(1) && Shown.Total[0] == Shown.Points[0]);
	AddInfo(FString::Printf(TEXT("result %d : %d, cards %d : %d, pistis %d : %d"), Shown.Points[0], Shown.Points[1], Shown.Taken[0], Shown.Taken[1], Shown.Pistis[0], Shown.Pistis[1]));
	FRYTactileHudState Hud;
	TestTrue(TEXT("the panel tells the result"), Table->TactileHudState(P[0], Hud) && Hud.Controls.Num() <= 3);
	const int32 FirstDeck = Shown.Total[0];
	AddInfo(FString::Printf(TEXT("panel: %s | %s | %s"), *Hud.Title.ToString(), *Hud.Subtitle.ToString(), *Hud.Status.ToString()));
	Camera.Shoot(World, TEXT("9_result"), P[0]);

	// ---- the next deck: the deal goes round; nobody can hold the table up
	Choose(2, APistiTable::DealChoice);
	TestTrue(TEXT("the next deck, the other one deals"), Shown.Phase == EPistiPhase::Play && Shown.Dealer == 2 && Shown.Turn == 0);
	Ready();
	const uint8 Before = Shown.Move;
	Wait(Table->TurnSeconds + 1.f);
	TestTrue(TEXT("the server plays for whoever does nothing"), static_cast<uint8>(Before + 1) == Shown.Move && Shown.MoveSeat == 0);
	Wait(Table->TurnSeconds + 2.5f);
	Wait(Table->AwayTurnSeconds + 2.f);
	TestTrue(TEXT("and does not wait as long the next time"), static_cast<uint8>(Before + 3) == Shown.Move);

	// ---- getting up in the middle of a deck
	P[2]->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Cancelled);
	Wait(0.7f);
	TestTrue(TEXT("one of two gets up: the deck is over without points, the other one stays and keeps what he had (G-153)"), Shown.Phase == EPistiPhase::Open && !P[2]->IsSeated()
		&& Table->SeatOf(P[0]) == 0 && !Table->Sitters[2] && Shown.Stock == 52 && Private(0).Num() == 0 && Private(2).Num() == 0 && Shown.Total[0] == FirstDeck && Table->CardsMatch());
	TestTrue(TEXT("he stands on the floor beside the table"), FVector::Dist2D(P[2]->GetActorLocation(), Table->GetActorLocation()) > 60.0 && P[2]->GetActorLocation().Z > 60.0);

	// ---- four players, two against two
	bool bSeated = true;
	for (int32 i = 1; i < 4; ++i) { bSeated &= Sit(i) != INDEX_NONE; }
	TestTrue(TEXT("four seats"), bSeated && Table->NumSeated() == 4);
	Wait(1.f);
	TestTrue(TEXT("others who sit down take nobody's points away"), Shown.Total[0] == FirstDeck && Shown.Total[1] == 0);

	// ---- another game: never by one alone (G-153)
	const int32 ToBatak = APistiTable::KindChoice + static_cast<int32>(ERYCardGame::Batak), ToPisti = APistiTable::KindChoice + static_cast<int32>(ERYCardGame::Pisti);
	Choose(1, ToBatak);
	Choose(2, ToBatak);
	TestTrue(TEXT("he asks, one says yes: the others are still to answer"), Table->Ask.IsOpen() && !Table->Ask.bFirst && Shown.Kind == ERYCardGame::Pisti);
	TestTrue(TEXT("the panel asks him"), Table->TactileHudState(P[0], Hud) && Hud.Controls.Num() == 3 && Hud.Status.ToString().Contains(TEXT("Batak")));
	AddInfo(FString::Printf(TEXT("panel: %s"), *Hud.Status.ToString()));
	Choose(0, APistiTable::DealChoice);
	TestTrue(TEXT("nobody deals over a question"), Shown.Phase == EPistiPhase::Open);
	Choose(3, APistiTable::NoChoice);
	Choose(1, ToBatak);
	TestTrue(TEXT("one no is enough, and he does not ask again at once"), !Table->Ask.IsOpen() && Shown.Kind == ERYCardGame::Pisti && Shown.Total[0] == FirstDeck);
	Choose(0, ToBatak);
	TestTrue(TEXT("the first one at the table asks"), Table->Ask.IsOpen() && Table->Ask.bFirst && Shown.Kind == ERYCardGame::Pisti);
	Wait(Table->AskSeconds + 0.2f);
	TestTrue(TEXT("nobody minds: another game, everybody starts again"), !Table->Ask.IsOpen() && Shown.Kind == ERYCardGame::Batak && Shown.Total[0] == 0);
	Ready();
	Choose(0, ToPisti);
	for (int32 i = 1; i < 4; ++i) { Choose(i, ToPisti); }
	TestTrue(TEXT("everybody wants it: at once"), !Table->Ask.IsOpen() && Shown.Kind == ERYCardGame::Pisti);
	Ready();

	Choose(1, APistiTable::DealChoice);
	TestTrue(TEXT("four hands"), Shown.Phase == EPistiPhase::Play && Shown.Seats == 15 && Shown.Stock == 32 && Table->SideOf(0) == Table->SideOf(2) && Table->SideOf(1) == Table->SideOf(3)
		&& Table->SideOf(0) != Table->SideOf(1));
	Ready();
	TestTrue(TEXT("each hand only at its owner, with four"), Secret());
	Wait(0.8f);
	Camera.Shoot(World, TEXT("a_four"), nullptr, FVector(-150.0, 150.0, 185.0), FVector(0.0, 0.0, 70.0), 62.f);
	Camera.Shoot(World, TEXT("b_four_seat"), P[0]);
	Camera.Shoot(World, TEXT("c_hand_close"), nullptr, FVector(-2.0, 22.0, 100.0), FVector(37.0, 4.0, 86.0), 50.f);
	for (int32 n = 0; n < 9 && Shown.Phase == EPistiPhase::Play; ++n)
	{
		PlayOne();
		if (n == 5) { Wait(0.26f); Camera.Shoot(World, TEXT("d_four_plays"), nullptr, FVector(-150.0, 150.0, 185.0), FVector(0.0, 0.0, 70.0), 62.f); }
		Ready();
	}
	TestTrue(TEXT("nine moves with four"), Table->CardsMatch() && Secret() && Table->HandZone[Shown.Turn].Num() == Shown.InHand[Shown.Turn]);

	// ---- knocked out, and gone altogether
	P[1]->ApplyTaserStun(1.f);
	Wait(0.8f);
	TestTrue(TEXT("knocked out: off the stool, the others play on (G-153)"), Table->SeatOf(P[1]) == INDEX_NONE && !Table->Sitters[1] && Shown.Phase == EPistiPhase::Play);
	P[3]->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Cancelled);
	Wait(0.2f);
	TestTrue(TEXT("another one gets up: his cards stay in the game, nobody else gets them"), Shown.Phase == EPistiPhase::Play && !Table->Sitters[3] && Private(3).Num() == 0);
	Wait(1.f);
	TestEqual(TEXT("he may have his place back until the deck ends"), Sit(3), 3);
	Wait(0.3f);
	// Not Secret(): stool 1 is empty since the stun, nobody holds the hand that the server plays for it
	AddInfo(FString::Printf(TEXT("back on his stool: %d cards here, %d in the rules, %d shown; stool 1: %d here, %d in the rules"), Private(3).Num(),
		Table->Rules.GetHand(Table->PlayerOfSeat(3)).Num(), Shown.InHand[3], Private(1).Num(), Table->Rules.GetHand(Table->PlayerOfSeat(1)).Num()));
	TestTrue(TEXT("with his own cards"), Private(3) == Table->Rules.GetHand(Table->PlayerOfSeat(3)) && Private(3).Num() == Shown.InHand[3] && Private(1).Num() == 0);
	P[3]->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Cancelled);
	Table->PistiTarget = 1;
	for (Guard = 0; Shown.Phase == EPistiPhase::Play && Guard < 90; ++Guard)
	{
		Ready();
		if (Shown.Phase != EPistiPhase::Play) { break; }
		if (Table->Sitters[Shown.Turn]) { PlayOne(); }
		else { Wait(Table->GoneTurnSeconds + 0.6f); }
	}
	TestTrue(TEXT("the server plays the empty places to the end"), Shown.Phase == EPistiPhase::Result && Shown.Taken[0] + Shown.Taken[1] == 52);
	TestTrue(TEXT("points for whoever still sits there, both partners the same"), Shown.Total[0] == Shown.Points[0] && Shown.Total[2] == Shown.Points[0] && Shown.Total[1] == 0 && Shown.Total[3] == 0);
	TestTrue(TEXT("the first ones at the target win the match"), Shown.Champion == (Shown.Total[0] >= 1 ? 5 : 0));
	Choose(0, APistiTable::DealChoice);
	TestTrue(TEXT("the result stands for a moment"), Shown.Phase == EPistiPhase::Result && Shown.ReadyAt - Shown.LandedAt >= Table->ResultSeconds - 0.01f);
	Ready();
	TestTrue(TEXT("the cards lie with whoever took them"), Table->CardsMatch());
	Choose(0, APistiTable::DealChoice);
	TestTrue(TEXT("the two that are left play on, in a new match"), Shown.Phase == EPistiPhase::Play && Shown.Seats == 5 && Shown.Champion == 0 && Shown.Total[0] == 0);
	Table->PistiTarget = 51;

	// ---- whoever is away for good does not keep the table busy
	Ready();
	Wait(2.f * Table->TurnSeconds + 3.f * Table->AwayTurnSeconds + 14.f);
	TestTrue(TEXT("three moves of the server for him: he is off his stool, the deck is over"), !Table->Sitters[2] && !P[2]->IsSeated() && Table->SeatOf(P[0]) == 0 && Shown.Phase == EPistiPhase::Open);
	Ready();
	TestEqual(TEXT("he may sit down again"), Sit(2), 2);
	Wait(0.3f);
	Choose(0, APistiTable::DealChoice);
	Ready();
	P[2]->Destroy(); // the connection is gone: so is the prisoner
	Wait(1.f);
	TestTrue(TEXT("one is gone: his stool is free, nobody hangs"), !Table->Sitters[2] && Shown.Phase == EPistiPhase::Open && Table->NumSeated() == 1);
	P[0]->GetTactileComponent()->ServerEndSession(ERYTactileEndReason::Cancelled);
	Wait(3.f);
	AddInfo(FString::Printf(TEXT("seated %d, ticks %d, steps %d, local %d"), Table->NumSeated(), Table->IsActorTickEnabled() ? 1 : 0, Table->Steps.Num(), Table->LocalPlayer() ? 1 : 0));
	TestTrue(TEXT("the empty table rests again"), Table->NumSeated() == 0 && !Table->IsActorTickEnabled() && !World->GetTimerManager().IsTimerActive(Table->WatchTimer)
		&& !World->GetTimerManager().IsTimerActive(Table->TurnTimer));

	World->EndPlay(EEndPlayReason::Quit); // this world has begun play: without it the water plugin falls over at the next garbage collection
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
