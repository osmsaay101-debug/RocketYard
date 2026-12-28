// Rocket Yard - G-174: every absurd find of the mine that is small enough goes into the belt bag and comes out as itself; the rocks above
// the mine cannot be broken; the air of the cave comes little by little.
//
//   -ExecCmds="Automation RunTests RocketYard.FindBag"

#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Cave/CaveEntrancePortalActor.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/DataTable.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/ItemPickupActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/MineOreNode.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYFindBagTest, "RocketYard.FindBag", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace FindBagTestLocal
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
			++GFrameCounter; // an actor ticks once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	}

	TArray<ACaveOddity*> Lying(UWorld* World, FName Row)
	{
		TArray<ACaveOddity*> Out;
		for (TActorIterator<ACaveOddity> It(World); It; ++It)
		{
			if (It->GetRow() == Row)
			{
				Out.Add(*It);
			}
		}
		return Out;
	}
}

bool FRYFindBagTest::RunTest(const FString& Parameters)
{
	using namespace FindBagTestLocal;
	UGameInstance* Game = NewObject<UGameInstance>(GEngine);
	Game->AddToRoot();
	Game->InitializeStandalone(TEXT("RYFindBagWorld"));
	UWorld* World = Game->GetWorld();
	const FURL Url;
	World->SetGameMode(Url);
	World->InitializeActorsForPlay(Url);
	AStaticMeshActor* Ground = Put<AStaticMeshActor>(World, FVector(0.0, 0.0, -50.0));
	Ground->SetMobility(EComponentMobility::Movable);
	Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
	Ground->SetActorScale3D(FVector(80.0, 80.0, 1.0));
	Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
	World->BeginPlay();
	APC_PrisonerController* PC = Put<APC_PrisonerController>(World, FVector::ZeroVector);
	ACH_Prisoner* P = Put<ACH_Prisoner>(World, FVector(0.0, 0.0, 100.0));
	PC->Possess(P);
	const FVector CaveAt(0.0, 40000.0, 0.0);
	ADailyCave* Cave = Put<ADailyCave>(World, CaveAt);
	Wait(World, 0.5f);
	UCOMP_PrisonerStash* Bag = P->GetStashComponent();

	// ---- 1. Every row of the table: what goes in, what does not
	const UDataTable* Table = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_CaveOddities.DT_CaveOddities"));
	const TSet<FName> Small = { TEXT("Drum"), TEXT("Horn"), TEXT("Megaphone"), TEXT("Duck"), TEXT("Bowling"), TEXT("Shop_SmokeBomb"), TEXT("Shop_AlarmClock") };
	int32 Rows = 0, Went = 0;
	if (TestNotNull(TEXT("the table"), Table))
	{
		for (const FName& Row : Table->GetRowNames())
		{
			++Rows;
			FInventoryItemData Item;
			const bool bFits = ACaveOddity::AsBagItem(Row, 0, Item);
			TestEqual(FString::Printf(TEXT("%s fits the bag"), *Row.ToString()), bFits, Small.Contains(Row));
			TestEqual(FString::Printf(TEXT("%s is known again"), *Row.ToString()), ACaveOddity::BagRow(Item), bFits ? Row : FName());
			const FCaveOddityRow* Info = ACaveOddity::RowOf(Row);
			if (!Info || Info->Kind >= ECaveOddity::Loot)
			{
				continue; // stone, goods, tools and what the sea gives never go this way
			}

			// ---- 2. By hand: picked up, right mouse button, out again
			ACaveOddity* Find = ACaveOddity::Pop(World, Row, P->GetActorLocation() + FVector(110.0, 0.0, -20.0), FVector::ZeroVector);
			Wait(World, 1.f);
			if (!TestNotNull(FString::Printf(TEXT("%s"), *Row.ToString()), Find))
			{
				continue;
			}
			IInteractableInterface::Execute_Interact(Find, PC);
			TestTrue(FString::Printf(TEXT("%s is in his hands"), *Row.ToString()), ACaveOddity::CarriedBy(P) == Find);
			Find->SetWear(1);
			const int32 Wear = Find->GetWear();
			const int32 Worth = Find->GetValue();
			ACaveOddity::HandleStow(P);
			Wait(World, 0.1f);
			TestEqual(FString::Printf(TEXT("%s is in the bag"), *Row.ToString()), Bag->SecretStash.Num(), bFits ? 1 : 0);
			TestEqual(FString::Printf(TEXT("%s has left his hands"), *Row.ToString()), ACaveOddity::CarriedBy(P) == nullptr, bFits);
			if (!bFits)
			{
				Find->Destroy();
				Wait(World, 0.1f);
				continue;
			}
			++Went;
			TestEqual(TEXT("nothing of it stays behind"), Lying(World, Row).Num(), 0);
			Bag->Server_DropItemFromSlot(0, 1);
			const TArray<ACaveOddity*> Back = Lying(World, Row);
			TestTrue(FString::Printf(TEXT("%s comes out as itself, with its cracks and its price"), *Row.ToString()), Back.Num() == 1 && Back[0]->GetWear() == Wear && Back[0]->GetValue() == Worth);
			TestEqual(TEXT("the bag is empty"), Bag->SecretStash.Num(), 0);
			for (ACaveOddity* One : Back)
			{
				One->Destroy();
			}
			Wait(World, 0.1f);
		}
	}
	int32 Boxes = 0;
	for (TActorIterator<AItemPickupActor> It(World); It; ++It)
	{
		Boxes += IsValid(*It) ? 1 : 0;
	}
	TestEqual(TEXT("no nameless box lies about"), Boxes, 0);
	TestEqual(TEXT("five small finds"), Went, 5);
	AddInfo(FString::Printf(TEXT("%d rows, %d go into the bag"), Rows, Went));

	// ---- 3. Two ducks of the same kind lie in two places (G-238) and both come out
	FInventoryItemData Ducks;
	if (TestTrue(TEXT("a duck"), ACaveOddity::AsBagItem(TEXT("Duck"), 0, Ducks)))
	{
		Bag->AddContrabandItem(Ducks);
		Bag->AddContrabandItem(Ducks);
		TestTrue(TEXT("two places, one duck in each"), Bag->SecretStash.Num() == 2 && Bag->SecretStash[0].Quantity == 1);
		Bag->Server_DropItemFromSlot(0, 0);
		Wait(World, 1.f);
		Bag->Server_DropItemFromSlot(1, 0);
		TestEqual(TEXT("two ducks"), Lying(World, TEXT("Duck")).Num(), 2);
	}

	// ---- 4. Rocks: only below is mined
	AMineOreNode* Above = Put<AMineOreNode>(World, CaveAt + FVector(-2780.0, 0.0, 660.0)); // where those of the crystal room stand
	AMineOreNode* Station = Put<AMineOreNode>(World, CaveAt + FVector(300.0, 0.0, 660.0));
	AMineOreNode* Below = Put<AMineOreNode>(World, CaveAt + FVector(2000.0, 0.0, 60.0));
	TestTrue(TEXT("on the way to the rocket: scenery"), ADailyCave::IsAboveMine(Above) && ADailyCave::IsAboveMine(Station));
	TestFalse(TEXT("below: rock"), ADailyCave::IsAboveMine(Below));
	TestFalse(TEXT("the mine itself"), ADailyCave::IsAboveMine(Cave));

	// ---- 5. The way in: no step anywhere, the island's air at the mouth, the cave's in the hall, the island's again at the silo
	ACaveEntrancePortalActor* Mouth = Put<ACaveEntrancePortalActor>(World, FVector(0.0, -30000.0, 540.0));
	auto Air = [Mouth](double Along) { return Mouth->GetCaveAir(Mouth->GetActorLocation() + FVector(Along, 0.0, -100.0)); };
	TestTrue(TEXT("both ends"), Air(-250.0) == 0.f && Air(3000.0) == 1.f && Air(7000.0) == 1.f && Air(9360.0) == 0.f);
	float Step = 0.f;
	for (double Along = -500.0; Along < 9500.0; Along += 20.0)
	{
		Step = FMath::Max(Step, FMath::Abs(Air(Along + 20.0) - Air(Along)));
	}
	TestTrue(FString::Printf(TEXT("the biggest change over 20 cm is %.3f"), Step), Step < 0.04f);
	TestEqual(TEXT("somebody on the mountain"), Mouth->GetCaveAir(Mouth->GetActorLocation() + FVector(3000.0, 0.0, 900.0)), 0.f);

	World->EndPlay(EEndPlayReason::Quit);
	Game->Shutdown();
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	Game->RemoveFromRoot();
	return true;
}

#endif
