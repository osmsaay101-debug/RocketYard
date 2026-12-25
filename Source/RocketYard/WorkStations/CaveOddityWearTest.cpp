// G-156 without starting the game: what cracks leave of a price, what never cracks, that the cart and a saved game keep them, and a throw
// and a catch between two prisoners. Needs the columns BreakSpeed and ThrowSpeed in DT_CaveOddities (Tools/UE5/import_tables_g153.py).
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.FindWear; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_SaveGame.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYFindWearTest, "RocketYard.FindWear", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace FindWearTestLocal
{
	/** A flat ground, two prisoners, and the mine far away */
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC[2] = {};
		ACH_Prisoner* P[2] = {};
		ADailyCave* Cave = nullptr;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYFindWearWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			AStaticMeshActor* Ground = Spawn<AStaticMeshActor>(FVector(0.0, 0.0, -50.0));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(80.0, 80.0, 1.0));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			World->BeginPlay();
			for (int32 i = 0; i < 2; ++i)
			{
				PC[i] = Spawn<APC_PrisonerController>(FVector::ZeroVector);
				P[i] = Spawn<ACH_Prisoner>(FVector(i * 500.0, 0.0, 100.0));
				PC[i]->Possess(P[i]);
			}
			Cave = Spawn<ADailyCave>(FVector(0.0, 40000.0, 0.0));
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

		void Face(int32 i, float Yaw, float Pitch) const
		{
			P[i]->SetActorRotation(FRotator(0.f, Yaw, 0.f));
			PC[i]->SetControlRotation(FRotator(Pitch, Yaw, 0.f));
		}
	};
}

bool FRYFindWearTest::RunTest(const FString& Parameters)
{
	using namespace FindWearTestLocal;

	// ---- 1. The price
	const int32 Left[] = { 400, 300, 200, 100 };
	for (int32 Wear = 0; Wear <= ACaveOddity::MaxWear; ++Wear)
	{
		TestEqual(FString::Printf(TEXT("$400 with %d cracks"), Wear), ACaveOddity::WornValue(400, Wear), Left[Wear]);
	}
	TestEqual(TEXT("more cracks than there are"), ACaveOddity::WornValue(400, 9), 100);
	TestEqual(TEXT("fewer than none"), ACaveOddity::WornValue(400, -1), 400);
	TestTrue(TEXT("the words"), FString(ACaveOddity::WearWords(0)).IsEmpty() && FString(ACaveOddity::WearWords(1)) == TEXT(", çatlak") && FString(ACaveOddity::WearWords(3)) == TEXT(", kırık dökük"));
	TestEqual(TEXT("Turkish capitals"), ACaveOddity::Upper(TEXT("Balık, çok kırık iğde")), FString(TEXT("BALIK, ÇOK KIRIK İĞDE")));

	FYard Yard;
	UWorld* World = Yard.World;
	ACaveHopper* Hopper = Yard.Cave ? Yard.Cave->GetHopper() : nullptr;
	if (!TestTrue(TEXT("two prisoners and a mine with a cart"), Yard.P[0] && Yard.P[1] && Hopper))
	{
		return false;
	}

	// ---- 2. Goods never wear, dear finds do
	FInventoryItemData Corn;
	Corn.ItemId = TEXT("Hay");
	Corn.DisplayName = FText::FromString(TEXT("Mısır"));
	Corn.Category = EItemCategory::LegalQuota;
	Corn.QuotaValue = 1;
	Corn.Quantity = 1;
	const FVector Aside(0.0, 2500.0, 40.0);
	ACaveOddity* const Whole[] = { ACaveOddity::PopGoods(World, Corn, Aside, FVector::ZeroVector), ACaveOddity::PopLoot(World, 5, 255, Aside, FVector::ZeroVector, Aside),
		ACaveOddity::Pop(World, TEXT("Duck"), Aside, FVector::ZeroVector), ACaveOddity::PopEmptyBasket(World, TEXT("Hay"), Aside) };
	for (ACaveOddity* Piece : Whole)
	{
		if (TestNotNull(TEXT("corn, stone, the rubber duck, a basket"), Piece))
		{
			Piece->SetWear(2);
			TestEqual(Piece->GetFindName() + TEXT(" never cracks"), Piece->GetWear(), 0);
			Piece->Destroy();
		}
	}
	ACaveOddity* Drum = ACaveOddity::Pop(World, TEXT("Drum"), Aside, FVector::ZeroVector);
	if (TestNotNull(TEXT("a drum"), Drum))
	{
		const int32 New = Drum->GetValue();
		Drum->SetWear(2);
		TestTrue(TEXT("two cracks: half the price"), Drum->GetWear() == 2 && Drum->GetValue() == ACaveOddity::WornValue(New, 2) && Drum->GetValue() < New);
		TestTrue(TEXT("and its name says so"), Drum->GetFindName().EndsWith(TEXT(", çok çatlak")));
		Drum->SetWear(7);
		TestEqual(TEXT("three is the most"), Drum->GetWear(), ACaveOddity::MaxWear);
		Drum->Destroy();
	}

	// ---- 3. The cart keeps the cracks of every find
	constexpr uint8 Gold = 1; // rows of DT_CaveLuck: silver, gold, ...
	FInventoryItemData Silver, Nugget;
	TestTrue(TEXT("ores"), Yard.Cave->MakeFind(0, Silver) && Yard.Cave->MakeFind(Gold, Nugget));
	int32 None = 0;
	TestTrue(TEXT("whole silver"), Hopper->Fill(None, 0));
	TestTrue(TEXT("gold with two cracks"), Hopper->Fill(None, Gold, 2));
	TestTrue(TEXT("both as they were"), Hopper->Finds.Num() == 2 && Hopper->GetFindWear(0) == 0 && Hopper->GetFindWear(1) == 2);
	const int32 Worth = Silver.BaseValue + ACaveOddity::WornValue(Nugget.BaseValue, 2);
	TestEqual(TEXT("what they are worth"), Hopper->FindsWorth(), Worth);

	// ---- 4. A saved game too, and one from before knows of no cracks
	URY_SaveGame* Save = NewObject<URY_SaveGame>();
	Save->CartFinds = Hopper->Finds;
	Save->CartFindWear = Hopper->FindWear;
	TArray<uint8> Bytes;
	URY_SaveGame* Loaded = UGameplayStatics::SaveGameToMemory(Save, Bytes) ? Cast<URY_SaveGame>(UGameplayStatics::LoadGameFromMemory(Bytes)) : nullptr;
	if (TestNotNull(TEXT("saved and loaded"), Loaded))
	{
		Hopper->PutBack(0, Loaded->CartFinds, Loaded->CartFindWear);
		TestTrue(TEXT("the cracks are in the save"), Hopper->GetFindWear(1) == 2 && Hopper->FindsWorth() == Worth);
		Hopper->PutBack(0, Loaded->CartFinds);
		TestTrue(TEXT("an old save loads whole"), Hopper->Finds.Num() == 2 && Hopper->GetFindWear(1) == 0 && Hopper->FindsWorth() == Silver.BaseValue + Nugget.BaseValue);
	}
	Hopper->PutBack(0, TArray<uint8>());
	TestTrue(TEXT("empty again"), Hopper->Finds.Num() == 0 && Hopper->FindWear.Num() == 0);

	// ---- 5. Thrown: caught it stays whole, on the ground it cracks
	Yard.Face(0, 0.f, 0.f);
	Yard.Face(1, 180.f, 0.f);
	Yard.Wait(0.3f);
	ACaveOddity* Ore = ACaveOddity::PopLoot(World, 0, Gold, FVector(90.0, 0.0, 30.0), FVector::ZeroVector, FVector(90.0, 0.0, 30.0));
	Yard.Wait(1.f);
	IInteractableInterface::Execute_Interact(Ore, Yard.PC[0]);
	Yard.Wait(1.f);
	if (!TestTrue(TEXT("he has the gold"), ACaveOddity::CarriedBy(Yard.P[0]) == Ore))
	{
		return false;
	}
	Yard.P[0]->GetCarryComponent()->Server_ThrowHeld(0.8f);
	TestTrue(TEXT("it is out of his hands"), !Yard.P[0]->GetCarriedActor() && IsValid(Ore));
	bool bCaught = false;
	for (int32 Frame = 0; Frame < 30 && !bCaught; ++Frame)
	{
		Yard.Wait(0.02f);
		TestTrue(TEXT("not by himself at once"), Frame > 8 || ACaveOddity::CatchInReach(Yard.P[0]) != Ore);
		if (ACaveOddity::CatchInReach(Yard.P[1]) == Ore)
		{
			bCaught = ACaveOddity::HandleInteract(Yard.P[1]) && ACaveOddity::CarriedBy(Yard.P[1]) == Ore;
		}
	}
	TestTrue(TEXT("his friend catches it"), bCaught);
	TestEqual(TEXT("caught, it is whole"), Ore->GetWear(), 0);
	if (bCaught)
	{
		Yard.Wait(1.f);
		Yard.Face(1, 90.f, 20.f); // away from everybody
		Yard.P[1]->GetCarryComponent()->Server_ThrowHeld(0.8f);
		Yard.Wait(4.f);
		TestTrue(TEXT("thrown onto the ground it has cracks"), IsValid(Ore) && Ore->GetWear() > 0 && Ore->GetWear() <= ACaveOddity::MaxWear);
		AddInfo(FString::Printf(TEXT("%s: $%d of $%d"), *Ore->GetFindName(), Ore->GetValue(), Nugget.BaseValue));
		TestEqual(TEXT("its price goes with them"), Ore->GetValue(), ACaveOddity::WornValue(Nugget.BaseValue, Ore->GetWear()));
	}
	return true;
}

#endif
