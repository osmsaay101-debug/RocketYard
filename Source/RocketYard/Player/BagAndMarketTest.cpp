// G-238, G-239, G-240, G-241 without starting the game: the depth of the bag, what the smuggler refuses and why, what his new things do,
// and the way of the golden toilet from the mine to the scale.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.BagAndMarket; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/SmokeCloud.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYTrade.h"
#include "Core/TestIsland.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/ItemPickupActor.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/ToolBench.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYBagAndMarketTest, "RocketYard.BagAndMarket", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace BagAndMarketTest
{
	template <typename T>
	T* Put(UWorld* World, const FVector& At)
	{
		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		return World->SpawnActor<T>(T::StaticClass(), At, FRotator::ZeroRotator, Always);
	}

	void Wait(UWorld* World, float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter;
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	}

	FInventoryItemData Leaf(FName Id, int32 Quantity)
	{
		FInventoryItemData Item;
		Item.ItemId = Id;
		Item.Category = EItemCategory::Contraband;
		Item.Quantity = Quantity;
		return Item;
	}

	int32 Held(const UCOMP_PrisonerStash* Bag, FName Id)
	{
		int32 Sum = 0;
		for (const FInventoryItemData& It : Bag->SecretStash)
		{
			Sum += It.ItemId == Id ? It.Quantity : 0;
		}
		return Sum;
	}
}

bool FRYBagAndMarketTest::RunTest(const FString& Parameters)
{
	using namespace BagAndMarketTest;
	const TCHAR* const Prefix = TEXT("RYBagAndMarket");
	FRYTestIsland::Clean(Prefix);
	{
		FRYTestIsland Island(Prefix, false);
		UWorld* World = Island.World;
		if (!TestNotNull(TEXT("the island state"), Island.State))
		{
			return false;
		}
		AStaticMeshActor* Floor = Put<AStaticMeshActor>(World, FVector(0.0, 0.0, -50.0));
		Floor->SetMobility(EComponentMobility::Movable);
		Floor->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
		Floor->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		Floor->SetActorScale3D(FVector(80.0, 80.0, 1.0));
		APC_PrisonerController* PC = Put<APC_PrisonerController>(World, FVector::ZeroVector);
		ACH_Prisoner* P = Put<ACH_Prisoner>(World, FVector(0.0, 0.0, 100.0));
		PC->Possess(P);
		ARocketSiteBase* Site = Put<ARocketSiteBase>(World, FVector(-9000.0, 0.0, 0.0));
		ABlackMarketShipBase* Ship = Put<ABlackMarketShipBase>(World, FVector(9000.0, 0.0, 0.0));
		ADailyCave* Cave = Put<ADailyCave>(World, FVector(0.0, 40000.0, 0.0));
		for (int32 i = 0; i < 40; ++i)
		{
			FPlatformProcess::Sleep(0.05f); // the rock is worked out on other threads
			Wait(World, 0.05f);
		}
		UCOMP_PrisonerStash* Bag = P->GetStashComponent();
		UCOMP_PrisonerTools* Tools = P->GetToolsComponent();
		const FName A(TEXT("Weed_Green")), B(TEXT("Weed_Purple"));

		// ---- G-305: three slots, one piece each; a better bag has more, the last one seven, and the X-ray proof one makes eight of them
		TestEqual(TEXT("three slots"), Bag->GetBagSlots(), 3);
		for (int32 i = 0; i < 3; ++i)
		{
			TestTrue(TEXT("one of the three fits"), Bag->HasRoomFor(Leaf(i % 2 ? A : B, 1)));
			Bag->AddContrabandItem(Leaf(i % 2 ? A : B, 1));
		}
		TestEqual(TEXT("three pieces in three slots"), Bag->SecretStash.Num(), 3);
		TestFalse(TEXT("no fourth"), Bag->HasRoomFor(Leaf(A, 1)));
		Bag->AddContrabandItem(Leaf(A, 1));
		TestTrue(TEXT("it fell down"), Held(Bag, B) == 2 && Held(Bag, A) == 1);
		for (const TPair<int32, int32>& Level : { TPair<int32, int32>(2, 4), TPair<int32, int32>(3, 5), TPair<int32, int32>(4, 7) })
		{
			Tools->RestoreLevels({ 1, 1, 1, 1, 1 }, Level.Key);
			TestEqual(FString::Printf(TEXT("the slots of level %d"), Level.Key), Bag->GetBagSlots(), Level.Value);
			Bag->AddContrabandItem(Leaf(A, 9)); // the rest falls down
			TestEqual(TEXT("a slot for every piece"), Bag->SecretStash.Num(), Level.Value);
			TestFalse(TEXT("then it is full"), Bag->HasRoomFor(Leaf(A, 1)));
		}
		Bag->bHasXRayProofBag = true;
		TestTrue(TEXT("the X-ray proof one: eight"), Bag->GetBagSlots() == 8 && Bag->HasRoomFor(Leaf(A, 1)) && !Bag->HasRoomFor(Leaf(A, 2)));
		Bag->bHasXRayProofBag = false;
		Bag->Server_MoveOrSplitItem_Implementation(0, 1, 0);
		TestEqual(TEXT("moved about nothing gets lost"), Bag->SecretStash.Num(), 7);
		for (TActorIterator<AItemPickupActor> It(World); It; ++It)
		{
			It->Destroy(); // what fell down is a heap by now, as high as he is
		}
		FRYPrisonerRecord Old;
		Old.SecretStash = { Leaf(A, 9), Leaf(B, 7), Leaf(TEXT("Weed_Gold"), 1), Leaf(TEXT("RawGold"), 3), Leaf(TEXT("Diamond"), 2) };
		Tools->RestoreLevels({ 1, 1, 1, 1, 1 });
		Bag->RestoreFromRecord(Old);
		TestTrue(TEXT("an old save keeps everything"), Bag->SecretStash.Num() == 5 && Held(Bag, A) == 9 && Held(Bag, B) == 7);
		TestFalse(TEXT("but nothing new fits"), Bag->HasRoomFor(Leaf(A, 1)));
		Bag->SecretStash.Reset();

		// ---- G-244: everybody has the bag from the start and pays for the next one at the bench
		TestTrue(TEXT("the bag is his"), Tools->HasTool(UCOMP_PrisonerTools::Bag));
		AToolBench* Bench = Put<AToolBench>(World, P->GetActorLocation());
		Wait(World, 0.1f);
		Bag->PersonalBlackMarketCoins = 160;
		Tools->Server_UpgradeTool(UCOMP_PrisonerTools::Bag);
		TestEqual(TEXT("the next bag"), Tools->GetToolLevel(UCOMP_PrisonerTools::Bag), 2);
		TestEqual(TEXT("paid with his money"), Bag->PersonalBlackMarketCoins, 160 - UCOMP_PrisonerTools::GetUpgradePrice(1));
		TestEqual(TEXT("has four slots"), Bag->GetBagSlots(), 4);
		Tools->Server_UpgradeTool(UCOMP_PrisonerTools::Bag);
		TestEqual(TEXT("no money, no bag"), Tools->GetToolLevel(UCOMP_PrisonerTools::Bag), 2);
		Bench->Destroy();
		Bag->PersonalBlackMarketCoins = 0;
		Tools->RestoreLevels({ 1, 1, 1, 1, 1 });

		// ---- G-243: what the weeds are called at the plant, in the bag and where they are sold
		const TPair<EWeedStrainType, const TCHAR*> Weeds[] = { { EWeedStrainType::GreenBud, TEXT("Şifalı Bitki") }, { EWeedStrainType::PurpleBud, TEXT("Adaçayı") }, { EWeedStrainType::GoldenBud, TEXT("Tütün") } };
		for (const TPair<EWeedStrainType, const TCHAR*>& Weed : Weeds)
		{
			AContrabandWeedPickup* Plant = Put<AContrabandWeedPickup>(World, P->GetActorLocation() + FVector(100.0, 0.0, -60.0));
			Plant->StrainType = Weed.Key;
			TestTrue(FString::Printf(TEXT("%s at the plant"), Weed.Value), IInteractableInterface::Execute_GetInteractPrompt(Plant).ToString().Contains(Weed.Value));
			for (int32 Try = 0; Try < 25 && Bag->SecretStash.Num() == 0; ++Try) // one plant in three has a thief under it who takes it at once
			{
				Plant->bIsHarvested = false;
				IInteractableInterface::Execute_Interact(Plant, PC);
			}
			TestTrue(FString::Printf(TEXT("%s in the bag"), Weed.Value), Bag->SecretStash.Num() == 1 && Bag->SecretStash[0].DisplayName.ToString() == Weed.Value);
			const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(AContrabandWeedPickup::MakeWeedItemData(Weed.Key).ItemId);
			TestTrue(FString::Printf(TEXT("%s on the counter"), Weed.Value), Row && Row->DisplayName.ToString() == Weed.Value);
			Bag->SecretStash.Reset();
			Plant->Destroy();
			for (TActorIterator<AFarmMole> It(World); It; ++It)
			{
				It->Destroy();
			}
			Wait(World, 0.2f);
		}

		// ---- G-239: the smuggler's conditions
		Bag->AddPersonalCoins(10000);
		Ship->bIsDocked = true;
		Island.State->CurrentPhase = EDayPhase::Night;
		const TPair<FName, int32> Wants[] = { { ABlackMarketShipBase::SoilVacuumId, UCOMP_PrisonerTools::Pick }, { ABlackMarketShipBase::ChainSawId, UCOMP_PrisonerTools::Axe },
			{ ABlackMarketShipBase::FishingNetId, UCOMP_PrisonerTools::Rod }, { FName(TEXT("XRayProofBag")), UCOMP_PrisonerTools::Bag } };
		for (const TPair<FName, int32>& Want : Wants)
		{
			TArray<int32> Levels = { 4, 4, 4, 4, 4 };
			const bool bBag = Want.Value == UCOMP_PrisonerTools::Bag;
			if (!bBag)
			{
				Levels[Want.Value] = 3;
			}
			Tools->RestoreLevels(Levels, bBag ? 3 : 4);
			const int32 Before = Bag->PersonalBlackMarketCoins;
			TestFalse(FString::Printf(TEXT("%s: refused one level below"), *Want.Key.ToString()), Ship->PurchaseFromBlackMarket(PC, Want.Key, false));
			TestTrue(TEXT("for nothing"), Bag->PersonalBlackMarketCoins == Before);
			TestFalse(TEXT("and he says why"), Ship->GetLockReason(Bag, Want.Key).IsEmpty());
			Tools->RestoreLevels({ 4, 4, 4, 4, 4 }, 4);
			TestTrue(FString::Printf(TEXT("%s: sold at the best level"), *Want.Key.ToString()), Ship->PurchaseFromBlackMarket(PC, Want.Key, false));
		}
		Ship->OfferStage = 0;
		Ship->OfferStages = 4;
		Island.State->SharedVaultCoins = 100000;
		int32 Bought = 0;
		for (int32 Number = 1; Number <= 4; ++Number)
		{
			Bought += Ship->PurchaseFromBlackMarket(PC, ARocketSiteBase::GetPartAt(Number), true) ? 1 : 0;
		}
		TestEqual(TEXT("three parts in one night"), Bought, 3);
		TestFalse(TEXT("he says why there is no fourth"), Ship->GetLockReason(Bag, ARocketSiteBase::GetPartAt(4)).IsEmpty());
		Island.State->CurrentDay += 1;
		TestTrue(TEXT("the fourth the next night"), Ship->PurchaseFromBlackMarket(PC, ARocketSiteBase::GetPartAt(4), true));

		// ---- G-240: the four new things
		Tools->RestoreLevels({ 1, 1, 1, 1, 1 });
		for (const FName Id : { ABlackMarketShipBase::SmokeBombId, ABlackMarketShipBase::AlarmClockId, ABlackMarketShipBase::FeltSolesId, ABlackMarketShipBase::PassId })
		{
			TestTrue(FString::Printf(TEXT("%s is sold"), *Id.ToString()), Ship->PurchaseFromBlackMarket(PC, Id, false));
		}
		TestEqual(TEXT("two of them lie in the bag"), Bag->SecretStash.Num(), 2);
		TestTrue(TEXT("the others he has on him"), Bag->bHasFeltSoles && Bag->bHasPass);
		TestFalse(TEXT("no second pass"), Ship->PurchaseFromBlackMarket(PC, ABlackMarketShipBase::PassId, false));
		AAI_GuardPatrol* Guard = Put<AAI_GuardPatrol>(World, P->GetActorLocation() + FVector(700.0, 0.0, 0.0));
		Guard->SetActorRotation(FRotator(0.f, 180.f, 0.f));
		Guard->SetActorTickEnabled(false);
		TestTrue(TEXT("the guard sees him"), Guard->CanSeePrisoner(P));
		ACaveOddity* Bomb = ACaveOddity::Pop(World, TEXT("Shop_SmokeBomb"), P->GetActorLocation() + FVector(110.0, 0.0, -20.0), FVector::ZeroVector);
		Wait(World, 0.6f);
		IInteractableInterface::Execute_Interact(Bomb, PC);
		TestTrue(TEXT("the bomb is in his hands"), ACaveOddity::CarriedBy(P) == Bomb);
		ACaveOddity::HandleThrow(P, 0.2f);
		Wait(World, 3.f);
		ASmokeCloud* Smoke = nullptr;
		for (TActorIterator<ASmokeCloud> It(World); It; ++It)
		{
			Smoke = *It;
		}
		if (TestNotNull(TEXT("it has burst"), Smoke))
		{
			Smoke->SetActorLocation(P->GetActorLocation() + FVector(350.0, 0.0, 0.0));
			TestFalse(TEXT("nobody sees through it"), Guard->CanSeePrisoner(P));
			Wait(World, 19.f);
			TestTrue(TEXT("and when it is gone he is seen again"), Guard->CanSeePrisoner(P));
		}
		// felt soles: he runs by behind the guard's back, with and without them
		int32 Heard[2] = { 0, 0 };
		for (int32 Felt = 0; Felt < 2; ++Felt)
		{
			Bag->bHasFeltSoles = Felt == 1;
			for (double Off = 100.0; Off < 2500.0; Off += 100.0)
			{
				Guard->SetActorLocation(P->GetActorLocation() + FVector(Off, 0.0, 0.0), false, nullptr, ETeleportType::TeleportPhysics);
				P->GetCharacterMovement()->Velocity = FVector(0.0, 600.0, 0.0);
				Heard[Felt] += Guard->HearStepsOf(P) != ERYSteps::None ? 1 : 0;
			}
		}
		P->GetCharacterMovement()->Velocity = FVector::ZeroVector;
		TestTrue(FString::Printf(TEXT("felt soles are heard half as far (%d and %d m)"), Heard[0], Heard[1]), Heard[1] > 0 && Heard[1] * 2 <= Heard[0] + 1);
		// the pass: the guard who finds him at night reads it and leaves him alone
		Island.State->CurrentPhase = EDayPhase::Night;
		P->SetActorLocation(FVector(3000.0, 3000.0, 100.0), false, nullptr, ETeleportType::TeleportPhysics); // the cellblock is off limits for him
		Guard->SetActorTickEnabled(true);
		for (int32 i = 0; i < 180 && Bag->bHasPass; ++i)
		{
			Island.State->CurrentPhase = EDayPhase::Night;
			Guard->SetActorLocationAndRotation(P->GetActorLocation() + FVector(400.0, 0.0, 0.0), FRotator(0.f, 180.f, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
			Wait(World, 1.f / 30.f);
		}
		Wait(World, 2.f);
		AddInfo(FString::Printf(TEXT("sees him %d, tased %d"), Guard->CanSeePrisoner(P), P->IsTased()));
		TestTrue(TEXT("the pass is used up and holds for a while"), !Bag->bHasPass && Bag->PassGoodUntil > World->GetTimeSeconds() + 30.0);
		TestTrue(TEXT("and nobody has touched him"), !P->IsTased());
		Guard->SetActorTickEnabled(false);
		ACaveOddity* Clock = ACaveOddity::Pop(World, TEXT("Shop_AlarmClock"), P->GetActorLocation() + FVector(110.0, 0.0, -20.0), FVector::ZeroVector);
		Wait(World, 1.f);
		IInteractableInterface::Execute_Interact(Clock, PC);
		ACaveOddity::HandleUse(P, 0.f);
		TestTrue(TEXT("the clock is wound up"), Clock && Clock->GetRingsAt() > 0.f);
		Wait(World, 21.f);
		TestTrue(TEXT("it has rung and stands still"), IsValid(Clock) && Clock->GetRingsAt() <= 0.f && Clock->GetTimesCalled() == 2);
		Clock->Destroy();
		Wait(World, 0.1f);

		// ---- G-241: the golden toilet, into the tub, up the track and onto the scale
		ABrakeCart* Cart = Cave->GetCart();
		if (TestTrue(TEXT("a cart with a tub"), Cart && Cave->GetHopper() && Cave->GetPlan()))
		{
			Cart->Debug_PlaceCart(1500.f, true);
			Wait(World, 0.5f);
			P->SetActorLocation(Cart->GetPushPlace(true, 60.f), false, nullptr, ETeleportType::TeleportPhysics);
			PC->SetControlRotation((Cart->GetActorLocation() - P->GetActorLocation()).GetSafeNormal2D().Rotation());
			ACaveOddity* Toilet = ACaveOddity::Pop(World, TEXT("GoldToilet"), P->GetActorLocation(), FVector::ZeroVector);
			IInteractableInterface::Execute_Interact(Toilet, PC);
			Wait(World, 0.4f);
			TestTrue(TEXT("he carries it"), ACaveOddity::CarriedBy(P) == Toilet);
			P->SetActorLocation(Cart->GetPushPlace(true, 60.f), false, nullptr, ETeleportType::TeleportPhysics);
			TestTrue(TEXT("the cart takes it"), ACaveOddity::CartForToilet(P) == Cart);
			ACaveOddity::HandleInteract(P);
			TestTrue(TEXT("it stands in the tub"), Cart->GetToilet() == Toilet && !ACaveOddity::CarriedBy(P));
			P->SetActorLocation(FVector(0.0, 0.0, 100.0), false, nullptr, ETeleportType::TeleportPhysics);
			Cart->Debug_PlaceCart(500.f, true);
			Wait(World, 3.f);
			TestTrue(TEXT("it went along with the cart"), Cart->GetToilet() == Toilet && FVector::Dist2D(Toilet->GetActorLocation(), Cart->GetActorLocation()) < 40.0);
			P->SetActorLocation(Toilet->GetActorLocation() + FVector(0.0, 0.0, 60.0), false, nullptr, ETeleportType::TeleportPhysics);
			IInteractableInterface::Execute_Interact(Toilet, PC);
			TestTrue(TEXT("he takes it out again"), ACaveOddity::CarriedBy(P) == Toilet && !Cart->GetToilet());
			Wait(World, 0.4f); // no two presses at once
			// G-265: it is sold at the quota stand outside, there is no scale in the mine any more
			AQuotaDropoffActor* Stand = World->SpawnActor<AQuotaDropoffActor>(P->GetActorLocation() + FVector(0.0, 0.0, 4000.0), FRotator::ZeroRotator);
			P->SetActorLocation(Stand->GetActorLocation() + FVector(170.0, 60.0, 90.0), false, nullptr, ETeleportType::TeleportPhysics);
			PC->SetControlRotation((Stand->GetActorLocation() + FVector(0.0, 0.0, 25.0) - P->GetPawnViewLocation()).Rotation());
			Wait(World, 0.05f);
			const int32 Vault = Island.State->SharedVaultCoins;
			TestTrue(TEXT("he stands at the quota stand"), ADailyCave::IsAtQuotaStand(P));
			ACaveOddity::HandleInteract(P);
			TestTrue(TEXT("it is sold"), Island.State->SharedVaultCoins > Vault && !ACaveOddity::CarriedBy(P));
		}
		(void)Site;
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
