// G-116, G-118 without starting the game: the baskets for corn and for fish. How much goes in by level, full is full, one press in the
// field fills it, every fish keeps its own worth, the save keeps what is inside, and it counts at the quota box.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Baskets; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/InteractableInterface.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Player/CH_Prisoner.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/CornPull.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/QuotaDropoffActor.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYBasketTest, "RocketYard.Baskets", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace BasketTest
{
	/** A flat ground with the quota box and one prisoner */
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		AGS_IslandState* State = nullptr;
		AQuotaDropoffActor* Box = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYBasketsWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			AStaticMeshActor* Ground = Spawn<AStaticMeshActor>(FVector(0.0, 0.0, -50.0));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(80.0, 80.0, 1.0));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			Box = Spawn<AQuotaDropoffActor>(FVector::ZeroVector);
			World->BeginPlay();
			State = World->GetGameState<AGS_IslandState>();
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			Prisoner = Spawn<ACH_Prisoner>(FVector(3000.0, 0.0, 100.0));
			PC->Possess(Prisoner);
			Wait(0.5f);
		}

		~FYard()
		{
			World->EndPlay(EEndPlayReason::Quit);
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

		FResourceQuotaEntry* Quota(FName Id) const { return State->DailyQuotas.FindByPredicate([Id](const FResourceQuotaEntry& E) { return E.ResourceId == Id; }); }

		ACaveOddity* Basket(FName For, const FVector& At, int32 Level = 1) const
		{
			ACaveOddity* Out = ACaveOddity::PopEmptyBasket(World, For, At, Level);
			if (Out)
			{
				Out->LayDown(FTransform(At), nullptr);
			}
			return Out;
		}
	};

	FInventoryItemData Corn(int32 Count)
	{
		FInventoryItemData Item;
		Item.ItemId = TEXT("Hay");
		Item.DisplayName = FText::FromString(TEXT("Misir"));
		Item.Category = EItemCategory::LegalQuota;
		Item.QuotaValue = 1;
		Item.Quantity = Count;
		return Item;
	}
}

bool FRYBasketTest::RunTest(const FString& Parameters)
{
	using namespace BasketTest;
	const FName Hay(TEXT("Hay")), Fish(TEXT("Fish"));
	FYard Yard;
	if (!TestTrue(TEXT("the yard is there"), Yard.State && Yard.Box && Yard.Prisoner && Yard.Quota(Hay) && Yard.Quota(Fish)))
	{
		return false;
	}

	// ---- 1. So much goes in by level, and not one more
	const int32 Holds[2][UCOMP_PrisonerTools::MaxToolLevel] = { { 6, 12, 20, 30 }, { 5, 10, 16, 24 } };
	for (int32 Kind = 0; Kind < 2; ++Kind)
	{
		FInventoryItemData One = Kind == 0 ? Corn(1) : ACaughtSeaActor::FishItem(ESeaCatchType::Mackerel);
		FInventoryItemData Other = Kind == 0 ? ACaughtSeaActor::FishItem(ESeaCatchType::Mackerel) : Corn(1);
		for (int32 Level = 1; Level <= UCOMP_PrisonerTools::MaxToolLevel; ++Level)
		{
			const FString Name = FString::Printf(TEXT("%s, level %d"), *One.ItemId.ToString(), Level);
			ACaveOddity* Basket = Yard.Basket(One.ItemId, FVector(-3000.0, 200.0 * Level, 25.0), Level);
			if (!TestNotNull(Name + TEXT(": the basket"), Basket))
			{
				return false;
			}
			TestEqual(Name + TEXT(": holds"), Basket->GetBasketMost(), Holds[Kind][Level - 1]);
			TestEqual(Name + TEXT(": nothing else goes in"), Basket->PutIn(Other), 0);
			int32 In = 0;
			for (int32 i = 0; i < 40; ++i)
			{
				In += Basket->PutIn(One);
			}
			TestEqual(Name + TEXT(": went in one by one"), In, Holds[Kind][Level - 1]);
			TestTrue(Name + TEXT(": full"), Basket->GetBasketRoom() == 0 && Basket->GetInside() == In && Basket->PutIn(One) == 0);
			Basket->Destroy();
		}
	}

	// ---- 2. In the field: one press picks what his arms reach and what fits
	// G-133: by chance a mole comes after a pull and takes three cobs out of the basket at once. Not here
	TGuardValue<float> NoMole(const_cast<FCornPullRow&>(FCornPullRow::Get()).MoleQuiet, 0.f);
	for (int32 i = 0; i < 8; ++i)
	{
		Yard.Spawn<ACornStalkHarvestActor>(FVector(3100.0, -140.0 + 40.0 * i, 0.0));
	}
	auto Ripe = [&]
	{
		int32 Sum = 0;
		for (TActorIterator<ACornStalkHarvestActor> It(Yard.World); It; ++It)
		{
			Sum += It->bHasRipeCob ? 1 : 0;
		}
		return Sum;
	};
	auto Pick = [&]
	{
		for (TActorIterator<ACornStalkHarvestActor> It(Yard.World); It; ++It)
		{
			if (It->bHasRipeCob)
			{
				IInteractableInterface::Execute_Interact(*It, Yard.PC);
				return;
			}
		}
	};
	TestTrue(TEXT("a corn basket from the rack"), ACaveOddity::GiveBasket(Yard.Prisoner, Hay, 8));
	ACaveOddity* Held = ACaveOddity::CarriedBy(Yard.Prisoner);
	if (!TestNotNull(TEXT("he holds it"), Held))
	{
		return false;
	}
	TestEqual(TEXT("eight ripe stalks"), Ripe(), 8);
	Pick();
	TestTrue(TEXT("one press: six cobs are in the basket"), Held->GetInside() == 6 && Ripe() == 2);
	Pick();
	TestTrue(TEXT("full: the last two stay on their stalks"), Held->GetInside() == 6 && Ripe() == 2);
	Held->LayDown(FTransform(FVector(-150.0, 250.0, 25.0)), nullptr);

	// ---- 3. Fish: into the basket that stands near him, every one with its own name and worth
	ACaveOddity* Cage = Yard.Basket(Fish, FVector(3000.0, -150.0, 25.0));
	ACaveOddity* Far = Yard.Basket(Fish, FVector(3000.0, -900.0, 25.0));
	FInventoryItemData Big = ACaughtSeaActor::FishItem(ESeaCatchType::Snapper);
	Big.QuotaValue = 2;
	int32 In = 0;
	for (int32 i = 0; i < 3; ++i)
	{
		In += ACaveOddity::GiveToBaskets(Yard.Prisoner, ACaughtSeaActor::FishItem(ESeaCatchType::Mackerel));
	}
	In += ACaveOddity::GiveToBaskets(Yard.Prisoner, Big);
	In += ACaveOddity::GiveToBaskets(Yard.Prisoner, Big);
	TestTrue(TEXT("five fish went into the near basket"), In == 5 && Cage && Cage->GetInside() == 5 && Far && Far->GetInside() == 0);
	TestEqual(TEXT("the sixth finds no room"), ACaveOddity::GiveToBaskets(Yard.Prisoner, Big), 0);

	// ---- 4. The save keeps what is inside, and what an older game had in a basket that holds less today
	TArray<FRYSavedGoods> Saved;
	ACaveOddity::SaveGoods(Yard.World, Saved);
	for (TActorIterator<ACaveOddity> It(Yard.World); It; ++It)
	{
		It->Destroy();
	}
	FRYSavedGoods& Old = Saved.AddDefaulted_GetRef();
	Old.bBasket = true;
	Old.Item = Corn(20);
	Old.At = FTransform(FVector(-3000.0, 0.0, 25.0));
	ACaveOddity::LoadGoods(Yard.World, Saved);
	Yard.Wait(0.5f);
	ACaveOddity *CornBasket = nullptr, *OldBasket = nullptr;
	Cage = nullptr;
	for (TActorIterator<ACaveOddity> It(Yard.World); It; ++It)
	{
		CornBasket = It->GetBasketFor() == Hay && It->GetInside() == 6 ? *It : CornBasket;
		OldBasket = It->GetInside() == 20 ? *It : OldBasket;
		Cage = It->GetBasketFor() == Fish && It->GetInside() == 5 ? *It : Cage;
	}
	if (!TestTrue(TEXT("all of them are there again"), CornBasket && OldBasket && Cage))
	{
		return false;
	}
	TestEqual(TEXT("nothing more goes into the old one"), OldBasket->GetBasketRoom(), 0);

	// ---- 5. The quota box
	for (FResourceQuotaEntry& E : Yard.State->DailyQuotas)
	{
		E.TargetAmount = 50;
		E.CurrentAmount = 0;
	}
	Yard.State->DailyQuotaTarget = 50 * Yard.State->DailyQuotas.Num();
	CornBasket->LayDown(FTransform(FVector(-150.0, 250.0, 25.0)), nullptr);
	Cage->LayDown(FTransform(FVector(150.0, 250.0, 25.0)), nullptr);
	Yard.Prisoner->SetActorLocation(FVector(0.0, 330.0, 100.0));
	Yard.Wait(0.3f);
	IInteractableInterface::Execute_Interact(Yard.Box, Yard.PC);
	TestEqual(TEXT("six cobs count"), Yard.Quota(Hay)->CurrentAmount, 6);
	TestEqual(TEXT("three small fish and two big ones count 7"), Yard.Quota(Fish)->CurrentAmount, 7);
	TestTrue(TEXT("both baskets stay, empty"), IsValid(CornBasket) && CornBasket->GetInside() == 0 && IsValid(Cage) && Cage->GetInside() == 0);
	return true;
}

#endif
