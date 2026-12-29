// G-80 and G-88 without starting the game: a quota of 29 and 40 of each product. 29 count, 11 stay where they are: over the night, in the
// save, and they count the next day. The real game mode, quota box, scale of the mine, tuktuk and save file, in worlds of their own.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.QuotaSurplus; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_SaveSubsystem.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Core/InteractableInterface.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/ToolBench.h"
#include "WorkStations/Tuktuk.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYQuotaSurplusTest, "RocketYard.QuotaSurplus", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace QuotaSurplus
{
	const FName Wood(TEXT("Wood")), Stone(TEXT("Stone")), Hay(TEXT("Hay")), Fish(TEXT("Fish"));

	/** The host's island: a flat ground with the quota box, the mine, a tuktuk and one prisoner */
	struct FIsland
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		AGM_PrisonIsland* GM = nullptr;
		AGS_IslandState* State = nullptr;
		ADailyCave* Cave = nullptr;
		AQuotaDropoffActor* Box = nullptr;
		ATuktuk* Tuktuk = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;

		/** bCaveFirst: the mine begins before the game mode reads the save, as on the map; else after it */
		FIsland(bool bLoad, bool bCaveFirst)
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYQuotaSurplusWorld"));
			World = Game->GetWorld();
			Game->GetSubsystem<URY_SaveSubsystem>()->SetLoadOnNextHost(bLoad);
			if (bCaveFirst)
			{
				Cave = Spawn<ADailyCave>(FVector(60000.f, 0.f, 0.f));
			}
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			GM = World->GetAuthGameMode<AGM_PrisonIsland>();
			AStaticMeshActor* Ground = Spawn<AStaticMeshActor>(FVector(0.f, 0.f, -50.f));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(60.f, 60.f, 1.f));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			Box = Spawn<AQuotaDropoffActor>(FVector::ZeroVector);
			Tuktuk = Spawn<ATuktuk>(FVector(665.f, 990.f, 60.f)); // as far from the box as its parking place is on the island
			if (!bCaveFirst)
			{
				Cave = Spawn<ADailyCave>(FVector(60000.f, 0.f, 0.f));
			}
			World->BeginPlay();
			State = World->GetGameState<AGS_IslandState>();
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			Prisoner = Spawn<ACH_Prisoner>(FVector(0.f, 600.f, 100.f));
			PC->Possess(Prisoner);
			Wait(0.5f);
		}

		~FIsland()
		{
			World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
			Game->Shutdown();
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			Game->RemoveFromRoot();
		}

		template <typename T>
		T* Spawn(const FVector& At) const
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			return World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		bool IsReady() const { return GM && State && Cave && Cave->GetHopper() && Box && Tuktuk && PC && Prisoner && State->DailyQuotas.Num() == 4; }

		const FResourceQuotaEntry& Quota(FName Id) const { return *State->DailyQuotas.FindByPredicate([Id](const FResourceQuotaEntry& E) { return E.ResourceId == Id; }); }

		/** Everything of this kind on the island; stone: in the tub */
		int32 Count(FName Id) const
		{
			if (Id == Stone)
			{
				return Cave->GetHopper()->Stone;
			}
			int32 Sum = 0;
			for (TActorIterator<ACaveOddity> It(World); It; ++It)
			{
				FInventoryItemData Item;
				Sum += It->AsGoods(Item) && Item.ItemId == Id ? FMath::Max(1, Item.Quantity) : 0;
			}
			return Sum;
		}

		void Lay(FName Id, const TCHAR* Name, int32 Pieces, float Y) const
		{
			FInventoryItemData Item;
			Item.ItemId = Id;
			Item.DisplayName = FText::FromString(Name);
			Item.Category = EItemCategory::LegalQuota;
			Item.QuotaValue = 1;
			Item.Quantity = 1;
			for (int32 i = 0; i < Pieces; ++i)
			{
				const FVector At(-150.f + 30.f * (i % 10), Y + 30.f * (i / 10), 20.f);
				if (ACaveOddity* Piece = ACaveOddity::PopGoods(World, Item, At, FVector::ZeroVector))
				{
					Piece->LayDown(FTransform(At), nullptr);
				}
			}
		}

		void GiveToBox() const { IInteractableInterface::Execute_Interact(Box, PC); }

		/** The tub is emptied at the stand; returns the coins */
		int32 Weigh() const
		{
			const int32 Before = State->SharedVaultCoins;
			Cave->TipOut(Cave->GetHopper(), Prisoner, Box->GetActorLocation());
			Wait(0.2f);
			return State->SharedVaultCoins - Before;
		}

		FString Tell() const
		{
			FString Out = FString::Printf(TEXT("day %d phase %d vault %d:"), State->CurrentDay, static_cast<int32>(State->CurrentPhase), State->SharedVaultCoins);
			for (const FResourceQuotaEntry& E : State->DailyQuotas)
			{
				Out += FString::Printf(TEXT(" %s %d/%d (%d left)"), *E.ResourceId.ToString(), E.CurrentAmount, E.TargetAmount, Count(E.ResourceId));
			}
			return Out + FString::Printf(TEXT(", finds in the tub %d, load of the tuktuk %d"), Cave->GetHopper()->Finds.Num(), Tuktuk->CountLoad());
		}
	};
}

bool FRYQuotaSurplusTest::RunTest(const FString& Parameters)
{
	using namespace QuotaSurplus;
	{
		const URY_SaveSubsystem* Saves = NewObject<URY_SaveSubsystem>(NewObject<UGameInstance>(GEngine));
		if (Saves->HasSave())
		{
			AddError(TEXT("There is a saved game in this folder. This trial writes its own: run it in a work folder"));
			return false;
		}
	}
	const FName All[] = { Wood, Stone, Hay, Fish };
	auto EachIs = [&](const TCHAR* What, TFunctionRef<bool(FName)> Good)
	{
		for (const FName Id : All)
		{
			TestTrue(FString::Printf(TEXT("%s: %s"), What, *Id.ToString()), Good(Id));
		}
	};
	{
		FIsland Day(false, true);
		if (!TestTrue(TEXT("the island is there"), Day.IsReady()))
		{
			return false;
		}
		AddInfo(TEXT("table: ") + Day.Tell());
		Day.State->DailyQuotaTarget = 0;
		for (FResourceQuotaEntry& E : Day.State->DailyQuotas)
		{
			E.TargetAmount = 29;
			Day.State->DailyQuotaTarget += 29;
		}

		// 40 of each: a log in his hands, ten on the tuktuk, the rest round the box; corn in baskets; stone in the tub
		Day.Lay(Wood, TEXT("Odun"), 29, -300.f);
		Day.Lay(Fish, TEXT("Hamsi"), 40, 120.f);
		for (int32 Corn = 40, i = 0; Corn > 0 && i < 20; ++i)
		{
			const FVector At(-320.f, -180.f + 60.f * i, 25.f);
			ACaveOddity* Basket = ACaveOddity::PopBasket(Day.World, Corn, At);
			Basket->LayDown(FTransform(At), nullptr);
			Corn -= Basket->GetInside();
		}
		FInventoryItemData Log;
		Log.ItemId = Wood;
		Log.Category = EItemCategory::LegalQuota;
		Log.QuotaValue = 1;
		Day.Wait(1.f); // the tuktuk stands on its wheels
		TArray<FInventoryItemData> Load;
		Load.Init(Log, 10);
		Day.Tuktuk->SetLoad(Load); // side by side, as the game stows them
		ACaveOddity::GiveGoods(Day.Prisoner, Log, true);
		int32 Rock = 40;
		Day.Cave->GetHopper()->Fill(Rock, 255);
		Day.Wait(0.3f);
		AddInfo(TEXT("brought: ") + Day.Tell());
		EachIs(TEXT("40 are there"), [&](FName Id) { return Day.Count(Id) == 40; });
		TestNotNull(TEXT("a log in his hands"), ACaveOddity::CarriedBy(Day.Prisoner));

		Day.GiveToBox();
		const int32 Coins = Day.Weigh();
		AddInfo(FString::Printf(TEXT("handed in, stone paid %d: "), Coins) + Day.Tell());
		EachIs(TEXT("29 of 29 counted, in its own row"), [&](FName Id) { return Day.Quota(Id).CurrentAmount == 29 && Day.Quota(Id).TargetAmount == 29; });
		TestEqual(TEXT("ten of the logs on the tuktuk"), Day.Tuktuk->CountLoad(), 10);
		EachIs(TEXT("11 stay"), [&](FName Id) { return Day.Count(Id) == 11; });
		const float StoneWorth = Day.Cave->MakeStone(1).BaseValue * FMath::Max(1.f, Day.Cave->GetSettings().CartValueFactor);
		TestEqual(TEXT("29 stones are paid, not 40"), Coins, FMath::RoundToInt(29 * StoneWorth));

		Day.GiveToBox();
		TestEqual(TEXT("a second time on the scale pays nothing"), Day.Weigh(), 0);
		EachIs(TEXT("and nothing is swallowed"), [&](FName Id) { return Day.Quota(Id).CurrentAmount == 29 && Day.Count(Id) == 11; });

		Day.GM->AdvancePhase(); // the evening
		Day.Wait(0.3f);
		Day.GM->AdvancePhase(); // the night: the day is counted
		Day.Wait(0.3f);
		TestTrue(TEXT("night, the quota was met"), Day.State->CurrentPhase == EDayPhase::Night && Day.State->QuotaFailStreak == 0);
		Day.GiveToBox();
		TestEqual(TEXT("the scale takes no stone at night"), Day.Weigh(), 0);
		AddInfo(TEXT("night: ") + Day.Tell());
		EachIs(TEXT("11 stay at night"), [&](FName Id) { return Day.Count(Id) == 11; });

		int32 None = 0;
		Day.Cave->GetHopper()->Fill(None, 0); // one find goes along into the save
		Day.GM->AdvancePhase(); // the morning, saves
		Day.Wait(1.f);          // the mine digs its new tunnels
		AddInfo(TEXT("morning: ") + Day.Tell());
		TestEqual(TEXT("none fell off the tuktuk"), Day.Tuktuk->CountLoad(), 10);
		TestEqual(TEXT("day 2"), Day.State->CurrentDay, 2);
		EachIs(TEXT("11 are still there in the morning"), [&](FName Id) { return Day.Count(Id) == 11 && Day.Quota(Id).CurrentAmount == 0; });

		int32 Due[4];
		for (int32 i = 0; i < 4; ++i)
		{
			Due[i] = FMath::Min(11, Day.Quota(All[i]).TargetAmount);
		}
		Day.GiveToBox();
		FInventoryItemData Find;
		Day.Cave->MakeFind(0, Find);
		TestEqual(TEXT("yesterday's stone is paid today, and the find"), Day.Weigh(), FMath::RoundToInt((Due[1] + static_cast<float>(Find.BaseValue) / Day.Cave->MakeStone(1).BaseValue) * StoneWorth));
		AddInfo(TEXT("handed in on day 2: ") + Day.Tell());
		for (int32 i = 0; i < 4; ++i)
		{
			TestEqual(FString::Printf(TEXT("yesterday's surplus counts today: %s"), *All[i].ToString()), Day.Quota(All[i]).CurrentAmount, Due[i]);
			TestEqual(FString::Printf(TEXT("and is used up: %s"), *All[i].ToString()), Day.Count(All[i]), 11 - Due[i]);
		}
	}

	// The save of that morning, opened twice: the mine begins before and after the game mode reads it
	for (const bool bCaveFirst : { true, false })
	{
		FIsland Again(true, bCaveFirst);
		if (!TestTrue(TEXT("the saved island is there"), Again.IsReady()))
		{
			break;
		}
		AddInfo(FString::Printf(TEXT("opened from the save (%s): "), bCaveFirst ? TEXT("mine first") : TEXT("mine later")) + Again.Tell());
		TestEqual(TEXT("opened on day 2"), Again.State->CurrentDay, 2);
		EachIs(TEXT("11 are in the save"), [&](FName Id) { return Again.Count(Id) == 11; });
		TestEqual(TEXT("ten logs on the tuktuk"), Again.Tuktuk->CountLoad(), 10);
		TestEqual(TEXT("the find is in the tub"), Again.Cave->GetHopper()->Finds.Num(), 1);
		Again.GiveToBox();
		Again.Weigh();
		AddInfo(TEXT("handed in after opening: ") + Again.Tell());
		EachIs(TEXT("the saved surplus counts"), [&](FName Id) { return Again.Quota(Id).CurrentAmount == FMath::Min(11, Again.Quota(Id).TargetAmount); });
	}
	NewObject<URY_SaveSubsystem>(NewObject<UGameInstance>(GEngine))->DeleteSave(); // there was none before
	return true;
}

// G-105: tools get better only beside the bench
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYToolBenchTest, "RocketYard.ToolBench", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYToolBenchTest::RunTest(const FString& Parameters)
{
	QuotaSurplus::FIsland Day(false, true);
	if (!TestTrue(TEXT("the island is there"), Day.IsReady()))
	{
		return false;
	}
	const AToolBench* Bench = Day.Spawn<AToolBench>(FVector(-2000.f, -2000.f, 0.f)); // the game mode puts it down only where the boats are (SetupIslandActivities)
	UCOMP_PrisonerTools* Tools = Day.Prisoner->FindComponentByClass<UCOMP_PrisonerTools>();
	Day.Prisoner->FindComponentByClass<UCOMP_PrisonerStash>()->AddPersonalCoins(5000);
	auto BuyAt = [&](const FVector& At)
	{
		Day.Prisoner->SetActorLocation(At, false, nullptr, ETeleportType::TeleportPhysics);
		const int32 Before = Tools->GetToolLevel(0);
		Tools->Server_UpgradeTool(0);
		return Tools->GetToolLevel(0) - Before;
	};
	const FTransform Place = Bench->GetActorTransform();
	TestEqual(TEXT("nothing in the cave, where the bench once stood"), BuyAt(Day.Cave->GetActorTransform().TransformPosition(FVector(-190.f, 270.f, 95.f))), 0);
	TestEqual(TEXT("nothing ten metres before the bench"), BuyAt(Place.TransformPosition(FVector(1000.f, 0.f, 100.f))), 0);
	TestEqual(TEXT("nothing four and a half metres before it"), BuyAt(Place.TransformPosition(FVector(450.f, 0.f, 100.f))), 0);
	TestEqual(TEXT("one step beside it"), BuyAt(Place.TransformPosition(FVector(60.f, 0.f, 110.f))), 1);
	TestEqual(TEXT("and one from two steps before it"), BuyAt(Place.TransformPosition(FVector(180.f, 0.f, 95.f))), 1);

	// G-203: three upgrades and no more
	TestEqual(TEXT("the third"), BuyAt(Place.TransformPosition(FVector(60.f, 0.f, 110.f))), 1);
	TestEqual(TEXT("there is no fourth"), BuyAt(Place.TransformPosition(FVector(60.f, 0.f, 110.f))), 0);
	TestEqual(TEXT("and it cost 150, 350 and 650"), Day.Prisoner->FindComponentByClass<UCOMP_PrisonerStash>()->PersonalBlackMarketCoins, 5000 - 150 - 350 - 650);
	for (int32 Level = 2; Level <= UCOMP_PrisonerTools::MaxToolLevel; ++Level)
	{
		TestTrue(TEXT("every step is felt"), UCOMP_PrisonerTools::GetDigWider(Level) >= UCOMP_PrisonerTools::GetDigWider(Level - 1) + 25.f
			&& UCOMP_PrisonerTools::GetChopPower(Level) >= 1.15f * UCOMP_PrisonerTools::GetChopPower(Level - 1) && UCOMP_PrisonerTools::GetReelPace(Level) >= UCOMP_PrisonerTools::GetReelPace(Level - 1) + 0.2f
			&& UCOMP_PrisonerTools::GetBasketHolds(TEXT("Hay"), Level) >= UCOMP_PrisonerTools::GetBasketHolds(TEXT("Hay"), Level - 1) + 6);
	}
	// Saves from before: the fifth level becomes the best one of today, the others stay; six levels are pick, hoe, rod, lamp, axe, basket
	Tools->RestoreLevels({ 5, 4, 3, 1, 5 });
	TestTrue(TEXT("a save from before G-203"), Tools->GetToolLevels() == TArray<int32>({ 4, 4, 3, 1, 4, 1 }));
	Tools->RestoreLevels({ 5, 2, 3, 1, 4, 2 });
	TestTrue(TEXT("a save from before G-91"), Tools->GetToolLevels() == TArray<int32>({ 4, 4, 3, 1, 2, 1 }));
	return true;
}

#endif
