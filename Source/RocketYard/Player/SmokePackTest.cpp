// G-174: a pack of twenty cigarettes without starting the game: one goes for every one that is lit, down to none; a new pack; saved and loaded, also
// from before there were packs; thrown away half smoked, stubbed out in the ashtray of a game table; and the tea before him there.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Smoking; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormCanteen.h"
#include "Activities/OkeyTable.h"
#include "Activities/TableTea.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_SaveGame.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/WorldSettings.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Smoking.h"
#include "Player/RYSmokeField.h"
#include "Tactile/RYTactileComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYSmokePackTest, "RocketYard.Smoking.Pack", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYSmokePackTest::RunTest(const FString& Parameters)
{
	TestTrue(TEXT("what is left in the open pack"), UCOMP_Smoking::LeftInPack(0, 20) == 0 && UCOMP_Smoking::LeftInPack(1, 20) == 1 && UCOMP_Smoking::LeftInPack(20, 20) == 20
		&& UCOMP_Smoking::LeftInPack(21, 20) == 1 && UCOMP_Smoking::LeftInPack(40, 20) == 20);

	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYSmokePackTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	World->GetWorldSettings()->NotifyBeginPlay(); // there is no game mode to do it
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Wait = [World](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};
	auto Until = [&Wait](TFunctionRef<bool()> Done, float Longest)
	{
		for (float t = 0.f; t < Longest && !Done(); t += 1.f / 30.f)
		{
			Wait(0.01f);
		}
		return Done();
	};

	AStaticMeshActor* Ground = World->SpawnActor<AStaticMeshActor>(FVector(0.0, 0.0, -50.0), FRotator::ZeroRotator, Always);
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(60.0, 60.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));

	ADormCanteen* Canteen = World->SpawnActor<ADormCanteen>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	APC_PrisonerController* PC = World->SpawnActor<APC_PrisonerController>(FVector::ZeroVector, FRotator::ZeroRotator, Always);
	ACH_Prisoner* P = World->SpawnActor<ACH_Prisoner>(FVector(170.0, 0.0, 100.0), FRotator(0.f, 180.f, 0.f), Always);
	const FName Brand(TEXT("Samsun"));
	const int32 Product = Canteen ? Canteen->NumberOf(Brand) : INDEX_NONE;
	const FRYCanteenRow* Row = Canteen ? Canteen->RowOf(Product) : nullptr;
	if (TestTrue(TEXT("canteen, its brand, prisoner and controller"), Row && PC && P))
	{
		PC->Possess(P);
		PC->SetAsLocalPlayerController();
		UCOMP_Smoking* Smoking = P->GetSmokingComponent();
		int32& Coins = P->GetStashComponent()->PersonalBlackMarketCoins;
		auto Stand = [&](const FVector& Where, float Yaw)
		{
			P->TeleportTo(FVector(Where.X, Where.Y, P->GetDefaultHalfHeight() + 3.0), FRotator(0.f, Yaw, 0.f), false, true);
			Wait(0.6f);
		};
		auto Light = [&]()
		{
			Smoking->HandleKey();
			Wait(1.3f);
			Smoking->HandlePress();
			return Until([&]() { return Smoking->IsLit(); }, 2.f);
		};

		// ---- one pack, from 20 to 0
		Stand(FVector(170.0, 0.0, 0.0), 180.f);
		Coins = Row->Price;
		Canteen->ServerBuy(P, Product);
		TestTrue(TEXT("a pack of twenty for its price"), Row->Uses == 20 && Smoking->CountInPocket() == 20 && Coins == 0 && Smoking->GetPackText() == TEXT("20/20"));
		Smoking->HandleKey();
		Wait(1.3f);
		TestTrue(TEXT("taken out: it still counts to the pack"), Smoking->IsOut() && Smoking->GetPackText() == TEXT("20/20"));
		Smoking->HandleKey();
		Wait(0.3f);
		TestTrue(TEXT("put back: nothing is lost"), !Smoking->IsOut() && Smoking->GetPackText() == TEXT("20/20"));
		int32 Wrong = 0;
		for (int32 Rest = 19; Rest >= 0; --Rest)
		{
			Wrong += Light() && Smoking->CountInPocket() == Rest && Smoking->GetPackText() == FString::Printf(TEXT("%d/20"), Rest) ? 0 : 1;
			Wait(0.8f);
			Wrong += Smoking->CountInPocket() == Rest ? 0 : 1; // once, not for as long as it burns
			Smoking->HandleFlickKey();
			Wrong += Smoking->IsOut() ? 1 : 0;
			Wait(0.8f);
			if (Wrong > 0)
			{
				AddError(FString::Printf(TEXT("after the cigarette that leaves %d: %s"), Rest, *Smoking->Debug_State()));
				break;
			}
		}
		TestTrue(TEXT("twenty cigarettes, one less for each"), Wrong == 0 && Smoking->CountInPocket() == 0);
		Smoking->HandleKey();
		Wait(0.5f);
		TestTrue(TEXT("the pack is empty and gone"), !Smoking->IsOut() && Smoking->Packs.Num() == 0 && Smoking->GetPackText().IsEmpty());
		const ARYSmokeField* Field = ARYSmokeField::Get(P);
		TestTrue(TEXT("what he threw away does not pile up"), Field && Field->NumThrown() > 0 && Field->NumThrown() <= 24);

		// ---- a new pack on top of three
		FRYPocketPack Three;
		Three.Brand = Brand;
		Three.Count = 3;
		Three.PackSize = 20;
		Smoking->RestorePacks({ Three });
		TestEqual(TEXT("three are left"), Smoking->GetPackText(), FString(TEXT("3/20")));
		Coins = Row->Price;
		Canteen->ServerBuy(P, Product);
		int32 Left = 0, Size = 0, More = 0;
		TestTrue(TEXT("a new pack adds twenty, the old one is smoked first"), Smoking->GetOpenPack(Left, Size, More) && Smoking->CountInPocket() == 23 && Left == 3 && Size == 20 && More == 1);

		// ---- burnt down: it flies off by itself and costs nothing more
		TestTrue(TEXT("he lights one"), Light());
		Wait(0.8f);
		Smoking->PaperLeft = 0.01f;
		TestTrue(TEXT("burnt down he throws it away by himself"), Until([&]() { return !Smoking->IsOut(); }, 4.f) && Smoking->CountInPocket() == 22);
		Wait(1.f);

		// ---- half smoked, in the middle of a draw
		TestTrue(TEXT("he lights the next one"), Light());
		Wait(0.8f);
		Smoking->HandlePress();
		Wait(1.f);
		TestTrue(TEXT("he draws"), Smoking->IsDrawing() && Smoking->PaperLeft > 0.5f);
		Smoking->HandleFlickKey();
		TestTrue(TEXT("and throws it away in the middle of it"), !Smoking->IsOut() && !Smoking->IsDrawing());
		Smoking->HandleRelease();
		Wait(1.f);
		TestTrue(TEXT("it has cost one"), !Smoking->IsOut() && Smoking->CountInPocket() == 21);

		// ---- saved and loaded, with an unlit one in the hand
		Smoking->HandleKey();
		Wait(1.3f);
		URY_SaveGame* Save = NewObject<URY_SaveGame>();
		Save->Players.AddDefaulted_GetRef().Cigarettes = Smoking->GetPacks();
		TArray<uint8> Bytes;
		const URY_SaveGame* Loaded = UGameplayStatics::SaveGameToMemory(Save, Bytes) ? Cast<URY_SaveGame>(UGameplayStatics::LoadGameFromMemory(Bytes)) : nullptr;
		Smoking->HandleKey();
		Wait(0.5f);
		Smoking->RestorePacks(TArray<FRYPocketPack>());
		TestEqual(TEXT("nothing in his pocket"), Smoking->CountInPocket(), 0);
		if (TestTrue(TEXT("saved and loaded"), Loaded && Loaded->Players.Num() == 1))
		{
			Smoking->RestorePacks(Loaded->Players[0].Cigarettes);
			TestTrue(TEXT("as many as before"), Smoking->CountInPocket() == 21 && Smoking->GetPackText() == TEXT("1/20"));
		}
		FRYPocketPack Old;
		Old.Brand = Brand;
		Old.Count = 2; // a pack held four then; the field PackSize was not there
		Smoking->RestorePacks({ Old });
		TestTrue(TEXT("a pack of an old save is a full one"), Smoking->CountInPocket() == 20 && Smoking->GetPackText() == TEXT("20/20"));

		// ---- at a game table: the ashtray and the tea
		const FVector At(-900.0, 0.0, 0.0);
		AOkeyTable* Table = World->SpawnActor<AOkeyTable>(At, FRotator::ZeroRotator, Always);
		Stand(At + FVector(0.0, -130.0, 0.0), 90.f);
		FTransform Tray;
		TestTrue(TEXT("an ashtray is within his reach"), ATableTea::FindAshtray(P, Tray));
		TestTrue(TEXT("what lay on the ground has vanished"), Until([&]() { return Field && Field->NumThrown() == 0; }, 100.f));
		auto Sit = [&]()
		{
			IInteractableInterface::Execute_Interact(Table, PC);
			Wait(0.6f);
			return ASeatedGameTable::SatOn(P) == Table;
		};
		ATableTea* Tea = ATableTea::Of(Table);
		if (TestTrue(TEXT("he sits before a full glass"), Tea && Sit() && ATableTea::SipsBefore(P) == ADormCanteen::SipsOfTea(P)))
		{
			Smoking->HandleKey();
			Smoking->HandleKeyRelease();
			TestTrue(TEXT("the key takes one out and lights it"), Until([&]() { return Smoking->IsLit(); }, 4.f) && Smoking->GetPackText() == TEXT("19/20"));
			Wait(1.f);
			Smoking->HandleAshKey();
			Wait(0.1f);
			Smoking->HandleAshKeyRelease();
			TestTrue(TEXT("a short press taps the ash off"), Smoking->Act == ERYSmokeFx::Ash && Smoking->bTrayKnown);
			Wait(1.4f);
			TestTrue(TEXT("it burns on"), Smoking->IsLit());
			Smoking->HandleAshKey();
			Wait(Smoking->StubHold + 0.1f);
			TestTrue(TEXT("held, it is stubbed out"), Smoking->Act == ERYSmokeFx::Stub && !Smoking->IsOut());
			Smoking->HandleAshKeyRelease();
			Wait(1.6f);
			TestTrue(TEXT("and lies in the ashtray"), !Smoking->IsOut() && Field && Field->NumThrown() == 1 && Smoking->GetPackText() == TEXT("19/20"));

			const int32 Seat = Table->SeatOf(P);
			const uint8 Full = Tea->Levels[Seat];
			Smoking->HandleTeaKey();
			Smoking->HandleTeaKey();
			TestTrue(TEXT("one sip at a time"), Tea->Levels[Seat] == Full - 1);
			Wait(Tea->SipSeconds + 0.3f);
			TestTrue(TEXT("the glass looks emptier"), FMath::IsNearlyEqual(Tea->Shown[Seat].Level, static_cast<float>(Full - 1) / Full, 0.03f));
			for (int32 i = 0; i < Full + 1; ++i)
			{
				Smoking->HandleTeaKey();
				Wait(Tea->SipSeconds + 0.2f);
			}
			TestTrue(TEXT("to the last drop, the others' glasses are full"), Tea->Levels[Seat] == 0 && Tea->Levels[(Seat + 1) % 4] == Full);

			// ---- to the tea stove with it and back
			P->GetTactileComponent()->LocalRequestEnd();
			Wait(1.f);
			const FVector Glass = ATableTea::GlassAt(*Table, Seat).TransformPosition(FVector(0.0, 0.0, 5.6));
			FVector Eye, End;
			P->GetInteractionTrace(Eye, End);
			PC->SetControlRotation((Glass - Eye).Rotation());
			IInteractableInterface::Execute_Interact(Tea, PC);
			TestTrue(TEXT("he takes the empty glass"), !P->IsSeated() && ADormCanteen::HoldsGlass(P) && Tea->Levels[Seat] == ATableTea::Away);
			Stand(FVector(170.0, 0.0, 0.0), 180.f);
			Canteen->ServerBuy(P, Canteen->NumberOf(TEXT("Cay")));
			TestTrue(TEXT("it is filled for nothing"), ADormCanteen::HoldsGlass(P) && ADormCanteen::TreatOf(P)->UsesLeft == Full && Coins == 0);
			Stand(At + FVector(0.0, -130.0, 0.0), 90.f);
			TestTrue(TEXT("he sits down with it and it stands before him"), Sit() && !ADormCanteen::HoldsGlass(P) && Tea->Levels[Table->SeatOf(P)] == Full);

			Tea->Levels[(Seat + 1) % 4] = ATableTea::Away; // whoever had it has left the game
			Wait(16.f);
			TestTrue(TEXT("a lost glass is back, empty"), Tea->Levels[(Seat + 1) % 4] == 0);
		}
	}
	World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
