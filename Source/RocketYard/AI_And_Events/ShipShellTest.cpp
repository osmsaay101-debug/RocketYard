// G-169: the ships are closed: nobody jumps through a ceiling, falls through a roof or swims through a hull, and the lamps keep their rules.
//   UnrealEditor-Cmd.exe RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.ShipShell; Quit" -unattended -nullrhi
// The measured list of every hole: Tools/Blender/check_ship_collision_g169.py
#include "CoreMinimal.h"
#include "Misc/AutomationTest.h"

#if WITH_EDITOR && WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/DataTable.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"

namespace
{
	/** Where a prisoner can stand under a roof: cm along the hull, without the actor's scale */
	struct FShellSpot
	{
		const TCHAR* Name;
		double X;
		double Y;
		double Floor;
		double Ceiling;
	};

	struct FShellShip
	{
		const TCHAR* Row;
		const TCHAR* Hull;
		double Scale;
		double Sea;
		TArray<FShellSpot> Spots;
	};

	// The prisoner: capsule 34 / 88, and how far his feet leave the floor in a jump
	constexpr float BodyRadius = 34.f;
	constexpr float BodyHalf = 88.f;
	constexpr double JumpRise = 113.0;
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYShipShellTest, "RocketYard.ShipShell", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYShipShellTest::RunTest(const FString& Parameters)
{
	const FShellShip Ships[] = {
		{ TEXT("Casino"), TEXT("/Game/Art/Ships/Boat_Casino/SM_Boat_Casino.SM_Boat_Casino"), 3.2, 27.0,
			{ { TEXT("hall"), 60, 150, 163, 412 }, { TEXT("cash desk"), -700, 0, 163, 412 }, { TEXT("lounge"), -500, 100, 430, 720 } } },
		{ TEXT("Club"), TEXT("/Game/Art/Ships/Boat_StripClub/SM_Boat_StripClub_Hull.SM_Boat_StripClub_Hull"), 1.0, 123.0,
			{ { TEXT("saloon"), -72, 0, 274, 597 }, { TEXT("lounge"), 0, 100, 615, 856 } } },
		{ TEXT("BlackMarket"), TEXT("/Game/Art/Ships/Boat_BlackMarket/SM_Boat_BlackMarket.SM_Boat_BlackMarket"), 1.55, 27.0,
			{ { TEXT("shop"), 60, -330, 136, 393 }, { TEXT("wheelhouse"), -560, -150, 410, 650 } } },
		{ TEXT("Drunkard"), TEXT("/Game/Art/Ships/Boat_Antique/SM_Boat_Antique.SM_Boat_Antique"), 2.0, 25.0,
			{ { TEXT("tavern"), -360, 60, 85, 336 } } },
		{ TEXT("GuardShip"), TEXT("/Game/Art/Ships/GuardShip/SM_Boat_GuardShip.SM_Boat_GuardShip"), 1.25, 41.0,
			{ { TEXT("store"), -455, -125, 175, 427 }, { TEXT("bridge"), -560, -110, 445, 689 } } },
		{ TEXT("Mafia"), TEXT("/Game/Art/Ships/Boat_Rich/SM_Boat_Rich.SM_Boat_Rich"), 2.1, 75.0,
			{ { TEXT("salon"), 0, 100, 145, 387 } } },
		{ TEXT("Stoner"), TEXT("/Game/Art/Ships/Boat_Weed/SM_Boat_Weed.SM_Boat_Weed"), 1.8, 25.0,
			{ { TEXT("cabin"), -430, 60, 80, 313 }, { TEXT("counter"), 365, 0, 80, 351 }, { TEXT("terrace"), -430, 60, 342, 571 } } },
	};
	const UDataTable* Fits = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_ShipFits.DT_ShipFits"));
	if (!TestNotNull(TEXT("DT_ShipFits"), Fits))
	{
		return true;
	}

	UWorld* World = UWorld::CreateWorld(EWorldType::Game, false, TEXT("RYShipShellTestWorld"));
	FWorldContext& Context = GEngine->CreateNewWorldContext(EWorldType::Game);
	Context.SetCurrentWorld(World);
	World->InitializeActorsForPlay(FURL());
	World->BeginPlay();
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	auto Place = [World, &Always](UStaticMesh* Mesh, const FTransform& At) -> UStaticMeshComponent*
	{
		AStaticMeshActor* A = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), At, Always);
		A->SetMobility(EComponentMobility::Movable);
		A->GetStaticMeshComponent()->SetStaticMesh(Mesh);
		A->SetActorTransform(At);
		A->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
		return A->GetStaticMeshComponent();
	};

	int32 Index = 0;
	for (const FShellShip& Ship : Ships)
	{
		const FRYShipFitRow* Fit = Fits->FindRow<FRYShipFitRow>(Ship.Row, TEXT("ShipShell"), false);
		UStaticMesh* Hull = LoadObject<UStaticMesh>(nullptr, Ship.Hull);
		if (!TestTrue(FString::Printf(TEXT("%s: hull and row"), Ship.Row), Fit && Hull))
		{
			continue;
		}
		const FTransform At(FRotator::ZeroRotator, FVector(10000.0 * Index++, 0.0, 0.0), FVector(Ship.Scale));
		const FVector O = At.GetLocation();
		const UStaticMeshComponent* Shell = Place(Hull, At);
		for (const FRYShipPart& Part : Fit->Parts)
		{
			if (Part.Mesh && Part.bCollision)
			{
				Place(Part.Mesh, At);
			}
		}

		for (const FShellSpot& Spot : Ship.Spots)
		{
			const FString Where = FString::Printf(TEXT("%s, %s: "), Ship.Row, Spot.Name);
			const FVector Feet = O + FVector(Spot.X, Spot.Y, Spot.Floor);
			FHitResult Hit;
			const bool bUp = World->LineTraceSingleByChannel(Hit, Feet + FVector(0, 0, 100), Feet + FVector(0, 0, 700), ECC_Pawn);
			TestTrue(Where + FString::Printf(TEXT("the ceiling is where it is seen (%.0f, wanted %.0f)"), bUp ? Hit.ImpactPoint.Z : -1.0, Spot.Ceiling), bUp && FMath::Abs(Hit.ImpactPoint.Z - Spot.Ceiling) < 15.0);

			const FCollisionShape Body = FCollisionShape::MakeCapsule(BodyRadius, BodyHalf);
			const FVector Stand = Feet + FVector(0, 0, BodyHalf + 4);
			const bool bBump = World->SweepSingleByChannel(Hit, Stand, Stand + FVector(0, 0, JumpRise), FQuat::Identity, ECC_Pawn, Body);
			TestFalse(Where + TEXT("a prisoner has room to stand"), bBump && Hit.bStartPenetrating);
			if (Spot.Ceiling - Spot.Floor < 2 * BodyHalf + JumpRise - 5.0)
			{
				TestTrue(Where + TEXT("a jump ends at the ceiling"), bBump);
			}

			const bool bRoof = World->LineTraceSingleByChannel(Hit, FVector(Feet.X, Feet.Y, 1500), Feet, ECC_Pawn);
			TestTrue(Where + FString::Printf(TEXT("nobody falls through the roof (%.0f)"), bRoof ? Hit.ImpactPoint.Z : -1.0), bRoof && Hit.ImpactPoint.Z > Spot.Ceiling - 5.0);

			// as UCOMP_BoatVoyage::IsStuckInHull looks for a swimmer the ship came in over
			TestFalse(Where + TEXT("who stands aboard is not stuck in the hull"), Shell->OverlapComponent(Stand, FQuat::Identity, FCollisionShape::MakeCapsule(BodyRadius * 0.3f, BodyHalf * 0.5f)));

			for (const double Side : { -1.0, 1.0 })
			{
				TestTrue(Where + TEXT("a wall on each side"), World->LineTraceSingleByChannel(Hit, Feet + FVector(0, 0, 110), Feet + FVector(0, Side * 500.0, 110), ECC_Pawn));
			}
		}
		for (const double Side : { -1.0, 1.0 })
		{
			FHitResult Hit;
			const FVector Swimmer = O + FVector(0, Side * 900.0, Ship.Sea + 40.0);
			TestTrue(FString::Printf(TEXT("%s: nobody swims into the hull"), Ship.Row), World->LineTraceSingleByChannel(Hit, Swimmer, O + FVector(0, 0, Ship.Sea + 40.0), ECC_Pawn));
		}

		TestTrue(FString::Printf(TEXT("%s: a swimmer under the deck is found"), Ship.Row), Shell->OverlapComponent(O + FVector(0, 0, Ship.Sea - 20.0), FQuat::Identity, FCollisionShape::MakeCapsule(BodyRadius * 0.3f, BodyHalf * 0.5f)));

		int32 Shadows = 0;
		for (const FRYShipLight& Lamp : Fit->Lights)
		{
			Shadows += Lamp.bCastShadows ? 1 : 0;
			TestTrue(FString::Printf(TEXT("%s: a lamp inside ends at the hull (%.0f)"), Ship.Row, Lamp.Radius), Lamp.Radius <= 600.f || (Lamp.Cone > 0.f && Lamp.Cone <= 60.f));
			if (FName(Ship.Row) == FName(TEXT("Casino")))
			{
				TestTrue(FString::Printf(TEXT("the casino's lamps have a weak mirror image (%.2f)"), Lamp.SpecularScale), Lamp.SpecularScale > 0.045f && Lamp.SpecularScale < 0.125f);
			}
		}
		TestEqual(FString::Printf(TEXT("%s: one lamp casts shadows"), Ship.Row), Shadows, 1);
	}

	TestTrue(TEXT("shadows start when somebody is near"), UCOMP_BoatVoyage::WantsLampShadow(false, 1000.0) && !UCOMP_BoatVoyage::WantsLampShadow(false, 1700.0));
	TestTrue(TEXT("and stop a little farther out"), UCOMP_BoatVoyage::WantsLampShadow(true, 1700.0) && !UCOMP_BoatVoyage::WantsLampShadow(true, 2000.0));

	World->EndPlay(EEndPlayReason::Quit);
	GEngine->DestroyWorldContext(World);
	World->DestroyWorld(false);
	return true;
}

#endif
