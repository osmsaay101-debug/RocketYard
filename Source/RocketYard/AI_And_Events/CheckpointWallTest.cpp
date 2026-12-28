// G-174 without starting the game: on the map's own checkpoint, bridge cage and quota stand (their static meshes) no body and no thrown
// thing gets over, and everybody still walks through the door.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.Checkpoint; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/CheckpointWall.h"
#include "AI_And_Events/GuardRules.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/TestIsland.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "Player/ItemPickupActor.h"
#include "WorkStations/QuotaDropoffActor.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYCheckpointWallTest, "RocketYard.Checkpoint", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace CheckpointWallTestLocal
{
	struct FBridge : FRYTestIsland
	{
		ABridgeDetectorGate* Gate = nullptr;
		AQuotaDropoffActor* Stand = nullptr;
		TArray<const UPrimitiveComponent*> Walls;

		explicit FBridge(const TCHAR* Prefix) : FRYTestIsland(Prefix, false)
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			UPackage* Package = LoadPackage(nullptr, TEXT("/Game/Maps/Main/Map_Island_Main"), LOAD_None);
			const UWorld* Map = Package ? UWorld::FindWorldInPackage(Package) : nullptr;
			if (!Map || !Map->PersistentLevel)
			{
				return;
			}
			const FBox Part(FVector(2000.0, -16000.0, 0.0), FVector(9200.0, -13000.0, 2500.0));
			for (const AActor* A : Map->PersistentLevel->Actors)
			{
				if (!A || !A->GetRootComponent())
				{
					continue;
				}
				const FTransform At = A->GetRootComponent()->GetRelativeTransform();
				if (A->IsA<ABridgeDetectorGate>())
				{
					Gate = World->SpawnActor<ABridgeDetectorGate>(A->GetClass(), At, Always);
					continue;
				}
				if (A->IsA<AQuotaDropoffActor>())
				{
					Stand = World->SpawnActor<AQuotaDropoffActor>(A->GetClass(), At, Always);
					continue;
				}
				const UStaticMeshComponent* C = Cast<UStaticMeshComponent>(A->GetRootComponent());
				if (!C || C->IsA<UInstancedStaticMeshComponent>() || !C->GetStaticMesh() || C->GetAttachParent() || C->GetCollisionEnabled() == ECollisionEnabled::NoCollision
					|| !A->IsA<AStaticMeshActor>() || !C->GetStaticMesh()->GetBounds().TransformBy(At).GetBox().Intersect(Part))
				{
					continue;
				}
				AStaticMeshActor* Copy = World->SpawnActorDeferred<AStaticMeshActor>(AStaticMeshActor::StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
				Copy->SetMobility(EComponentMobility::Movable);
				Copy->GetStaticMeshComponent()->SetStaticMesh(C->GetStaticMesh());
				Copy->GetStaticMeshComponent()->SetCollisionProfileName(C->GetCollisionProfileName());
				Copy->FinishSpawning(At);
			}
			for (const AActor* A : { static_cast<const AActor*>(Gate), static_cast<const AActor*>(Stand) })
			{
				TArray<UBoxComponent*> Found;
				if (A)
				{
					A->GetComponents(Found);
				}
				for (const UBoxComponent* Box : Found)
				{
					if (Box->GetCollisionObjectType() == ECC_Destructible)
					{
						Walls.Add(Box);
					}
				}
			}
			Wait(0.2f);
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		/** Is something in the way? bWalls false: as it was before G-174 */
		bool IsShut(const FVector& From, const FVector& To, const FCollisionShape& Shape, ECollisionChannel Channel, bool bWalls, FString* What = nullptr) const
		{
			FCollisionQueryParams Params(SCENE_QUERY_STAT(CheckpointWall), false);
			for (TActorIterator<ACharacter> It(World); It; ++It)
			{
				Params.AddIgnoredActor(*It);
			}
			if (!bWalls)
			{
				for (const UPrimitiveComponent* Wall : Walls)
				{
					Params.AddIgnoredComponent(Wall);
				}
			}
			FHitResult Hit;
			const bool bHit = World->SweepSingleByChannel(Hit, From, To, FQuat::Identity, Channel, Shape, Params);
			if (bHit && What)
			{
				*What = FString::Printf(TEXT("%s at %s"), Hit.GetComponent() ? *Hit.GetComponent()->GetReadableName() : TEXT("?"), *Hit.Location.ToCompactString());
			}
			return bHit;
		}
	};
}

bool FRYCheckpointWallTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYCheckpointWallTest");
	FRYTestIsland::Clean(Prefix);
	{
		CheckpointWallTestLocal::FBridge Bridge(Prefix);
		if (!TestNotNull(TEXT("the x-ray"), Bridge.Gate) || !TestNotNull(TEXT("the quota stand"), Bridge.Stand))
		{
			return true;
		}
		TestEqual(TEXT("the walls at the checkpoint, one over the stand"), Bridge.Walls.Num(), RYCheckpointWall::GetBoxes().Num() + 1);

		const FCollisionShape Man = FCollisionShape::MakeCapsule(34.f, 88.f), GuardBody = FCollisionShape::MakeCapsule(44.f, 90.f), Piece = FCollisionShape::MakeSphere(24.f);
		struct FWay
		{
			const TCHAR* Name;
			FVector From, To;
			double Lowest; // feet
		};
		const FWay Over[] = {
			{ TEXT("from the quota stand over the hall"), FVector(2700.0, -14800.0, 0.0), FVector(4300.0, -14400.0, 0.0), 736.0 },
			{ TEXT("from the parked tuktuk over the hall"), FVector(3400.0, -13700.0, 0.0), FVector(3400.0, -15000.0, 0.0), 736.0 },
			{ TEXT("from the south over the cage's bars"), FVector(4200.0, -15100.0, 0.0), FVector(4200.0, -14400.0, 0.0), 600.0 },
			{ TEXT("from the north over the cage's bars"), FVector(4200.0, -13700.0, 0.0), FVector(4200.0, -14400.0, 0.0), 600.0 },
			{ TEXT("from the cage's roof over the yard's gate"), FVector(8700.0, -14400.0, 0.0), FVector(9000.0, -14400.0, 0.0), 768.0 },
		};
		for (const FWay& Way : Over)
		{
			int32 Tried = 0, Shut = 0, ShutBefore = 0, Things = 0;
			for (double Feet = Way.Lowest; Feet < 1260.0; Feet += 40.0) // the highest place one gets to is 734 here and 855 on the yard's wall; a jump is 113
			{
				const FVector Up(0.0, 0.0, Feet + 90.0);
				++Tried;
				Shut += Bridge.IsShut(Way.From + Up, Way.To + Up, Man, ECC_Pawn, true) ? 1 : 0;
				ShutBefore += Bridge.IsShut(Way.From + Up, Way.To + Up, Man, ECC_Pawn, false) ? 1 : 0;
				Things += Bridge.IsShut(Way.From + Up, Way.To + Up, Piece, ECC_PhysicsBody, true) ? 1 : 0;
			}
			AddInfo(FString::Printf(TEXT("%s: %d heights, shut for a man at %d (before: %d), for a thrown thing at %d"), Way.Name, Tried, Shut, ShutBefore, Things));
			TestEqual(FString(Way.Name) + TEXT(": nobody gets over"), Shut, Tried);
			TestEqual(FString(Way.Name) + TEXT(": nothing is thrown over"), Things, Tried);
			TestTrue(FString(Way.Name) + TEXT(": it was open before"), ShutBefore < Tried);
		}
		TestTrue(TEXT("nobody stands on the hall's roof"), Bridge.IsShut(FVector(3400.0, -14700.0, 908.0), FVector(3400.0, -14700.0, 909.0), Man, ECC_Pawn, true));
		TestTrue(TEXT("nor on the stand's"), Bridge.IsShut(FVector(2800.0, -14800.0, 742.0), FVector(2800.0, -14800.0, 743.0), Man, ECC_Pawn, true));

		// Through the door and along the bridge
		FString What;
		TestFalse(TEXT("a man walks through the door"), Bridge.IsShut(FVector(2950.0, -14300.0, 508.0), FVector(4300.0, -14300.0, 508.0), Man, ECC_Pawn, true, &What));
		TestFalse(TEXT("a guard walks through the door"), Bridge.IsShut(FVector(2950.0, -14300.0, 512.0), FVector(4300.0, -14300.0, 512.0), GuardBody, ECC_Pawn, true, &What));
		if (!What.IsEmpty())
		{
			AddInfo(TEXT("in the way: ") + What);
		}
		const FBox Inside[] = { FBox(FVector(2700.0, -15200.0, 300.0), FVector(3835.0, -13500.0, 695.0)), FBox(FVector(3800.0, -14680.0, 300.0), FVector(8900.0, -14120.0, 700.0)) };
		// G-256: over the table beside the detector, from its top up to the hall's roof
		int32 OverTable = 0;
		bool bTableShut = true, bThingShut = true;
		for (double Feet = 520.0; Feet < 640.0; Feet += 20.0)
		{
			const FVector West(3340.0, -14108.0, Feet + 90.0), East(3690.0, -14108.0, Feet + 90.0);
			++OverTable;
			bTableShut &= Bridge.IsShut(West, East, Man, ECC_Pawn, true) && Bridge.IsShut(East, West, Man, ECC_Pawn, true);
			bThingShut &= Bridge.IsShut(West, East, Piece, ECC_PhysicsBody, true);
		}
		TestTrue(TEXT("nobody gets over the table"), OverTable > 0 && bTableShut);
		TestTrue(TEXT("nothing is thrown over the table"), bThingShut);
		TestTrue(TEXT("nothing is handed over the table"), RYCheckpointWall::IsBetween(FVector(3380.0, -14108.0, 510.0), FVector(3560.0, -14108.0, 520.0)));
		TestFalse(TEXT("through the detector"), RYCheckpointWall::IsBetween(FVector(3380.0, -14300.0, 510.0), FVector(3560.0, -14300.0, 520.0)));
		for (const UPrimitiveComponent* Wall : Bridge.Walls)
		{
			if (Wall->Bounds.GetBox().IsInside(FVector(3515.0, -14108.0, 560.0)))
			{
				continue; // the table's
			}
			TestFalse(TEXT("no wall where somebody walks or jumps"), Wall->Bounds.GetBox().Intersect(Inside[0]) || Wall->Bounds.GetBox().Intersect(Inside[1]));
		}
		for (const ECollisionChannel Channel : { ECC_Camera, ECC_Visibility, ECC_WorldStatic, ECC_WorldDynamic })
		{
			TestFalse(TEXT("neither camera nor sight feels the walls"), Bridge.IsShut(FVector(4200.0, -15100.0, 1000.0), FVector(4200.0, -13700.0, 1000.0), FCollisionShape::MakeSphere(5.f), Channel, true));
		}
		TestTrue(TEXT("nothing is handed through the bars"), RYCheckpointWall::IsBetween(FVector(4200.0, -14600.0, 500.0), FVector(4200.0, -14760.0, 430.0)));
		TestFalse(TEXT("beside each other in the cage"), RYCheckpointWall::IsBetween(FVector(4200.0, -14600.0, 500.0), FVector(4300.0, -14300.0, 430.0)));
		TestFalse(TEXT("through the open door"), RYCheckpointWall::IsBetween(FVector(2900.0, -14300.0, 500.0), FVector(3100.0, -14300.0, 430.0)));

		// Thrown through the arch
		const auto Throw = [&](bool bContraband)
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			AItemPickupActor* One = Bridge.World->SpawnActor<AItemPickupActor>(FVector(3150.0, -14300.0, 470.0), FRotator::ZeroRotator, Always);
			FInventoryItemData Item;
			Item.ItemId = TEXT("TestPiece");
			Item.Category = EItemCategory::RocketPart; // no goods of G-89: a clean one of those turns into a piece of another class
			One->InitDroppedItem(Item, bContraband, FVector::ZeroVector);
			Bridge.Wait(0.05f);
			One->SetActorLocation(FVector(3480.0, -14300.0, 470.0), false, nullptr, ETeleportType::TeleportPhysics);
			Bridge.Wait(0.2f);
			const bool bLeft = IsValid(One) && !One->IsActorBeingDestroyed();
			if (bLeft)
			{
				One->Destroy();
			}
			return bLeft;
		};
		TestTrue(TEXT("G-224: contraband that is thrown through stays where it falls until a guard fetches it"), Throw(true));
		TestTrue(TEXT("it leaves clean things alone"), Throw(false));
		Bridge.Gate->DisablePowerForSeconds(60.f);
		TestTrue(TEXT("without power it sees nothing"), Throw(true));

		const FGuardRulesRow& Rules = FGuardRulesRow::Get();
		AddInfo(FString::Printf(TEXT("the fuse: %.1f s, then %.1f s, %d times a day, every %.0f s"), Rules.GetFuseSeconds(0), Rules.GetFuseSeconds(1), Rules.FusePulls, Rules.FuseRest));
		TestTrue(TEXT("the second pull of a day lasts shorter, but one still gets through"), Rules.GetFuseSeconds(1) < Rules.GetFuseSeconds(0) && Rules.GetFuseSeconds(1) >= 2.f);
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
