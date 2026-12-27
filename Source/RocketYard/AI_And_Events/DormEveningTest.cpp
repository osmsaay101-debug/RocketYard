// G-127 without starting the game: whole evenings on the map's own yard and bridge (its static meshes), with a complete and with a missed
// quota: which doors are shut, where the dorm's guard is, who is troubled.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.DormEvening; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/DormFixture.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/DormMainDoor.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Components/BoxComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/DormLayout.h"
#include "Core/TestIsland.h"
#include "Engine/Level.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYDormEveningTest, "RocketYard.DormEvening", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace DormEveningTestLocal
{
	struct FYard : FRYTestIsland
	{
		ADormBridgeGate* Gate = nullptr;
		ADormMainDoor* Door = nullptr;
		AAI_GuardPatrol* Guard = nullptr;
		int32 Pieces = 0;

		explicit FYard(const TCHAR* Prefix) : FRYTestIsland(Prefix, false)
		{
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			UPackage* Package = LoadPackage(nullptr, TEXT("/Game/Maps/Main/Map_Island_Main"), LOAD_None);
			const UWorld* Map = Package ? UWorld::FindWorldInPackage(Package) : nullptr;
			if (!Map || !Map->PersistentLevel)
			{
				return;
			}
			const FBox Part(FVector(3000.0, -19500.0, 0.0), FVector(15000.0, -12000.0, 2500.0));
			for (const AActor* A : Map->PersistentLevel->Actors)
			{
				if (!A || !A->GetRootComponent())
				{
					continue;
				}
				const FTransform At = A->GetRootComponent()->GetRelativeTransform();
				if (A->IsA<ADormBridgeGate>())
				{
					Gate = World->SpawnActor<ADormBridgeGate>(A->GetClass(), At, Always);
					continue;
				}
				if (A->IsA<ABridgeDetectorGate>())
				{
					World->SpawnActor<ABridgeDetectorGate>(A->GetClass(), At, Always); // G-174: with the invisible walls, no guard may feel them
					continue;
				}
				if (const AAI_GuardPatrol* G = Cast<AAI_GuardPatrol>(A))
				{
					AAI_GuardPatrol* Copy = World->SpawnActorDeferred<AAI_GuardPatrol>(A->GetClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
					Copy->PatrolWaypoints = G->PatrolWaypoints;
					Copy->FinishSpawning(At);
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
				++Pieces;
			}
			ADormFixture::SpawnForCellblock(World);
			for (TActorIterator<ADormMainDoor> It(World); It; ++It)
			{
				Door = *It;
			}
			Guard = AAI_GuardPatrol::FindDormGuard(World);
			Wait(0.5f);
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		/** The rest of the day's quota by the admin menu's button (G-131), or none of it. Returns whether the button did anything */
		bool Bring(bool bEnough) const
		{
			if (bEnough)
			{
				return GM->AdminCompleteQuota();
			}
			State->DailyQuotaCurrent = 0;
			return false;
		}

		bool IsGuardInYard() const { return Gate->IsInside(Guard->GetActorLocation()); }

		int32 GuardsInYard() const
		{
			int32 Num = 0;
			for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
			{
				Num += It->GetPost() != EGuardPost::Mine && Gate->IsInside(It->GetActorLocation()) ? 1 : 0;
			}
			return Num;
		}

		/** Seconds until this holds, at most Limit; below zero = it never did */
		float Until(float Limit, TFunctionRef<bool()> Holds) const
		{
			for (float t = 0.f; t < Limit; t += 0.25f)
			{
				if (Holds())
				{
					return t;
				}
				Wait(0.25f);
			}
			return Holds() ? Limit : -1.f;
		}

		/** A prisoner's body does not get through the bridge gate */
		bool IsBridgeShut() const
		{
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(DormEvening), false);
			for (TActorIterator<ACharacter> It(World); It; ++It)
			{
				Params.AddIgnoredActor(*It);
			}
			return World->SweepSingleByChannel(Hit, Gate->GetSpot(true) + FVector(0.0, 0.0, 45.0), Gate->GetSpot(false) + FVector(0.0, 0.0, 45.0), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(34.f, 88.f), Params);
		}
	};
}

bool FRYDormEveningTest::RunTest(const FString& Parameters)
{
	const TCHAR* const Prefix = TEXT("RYDormEveningTest");
	FRYTestIsland::Clean(Prefix);
	{
		DormEveningTestLocal::FYard Yard(Prefix);
		if (!TestNotNull(TEXT("the game mode"), Yard.GM) || !TestNotNull(TEXT("the bridge gate"), Yard.Gate) || !TestNotNull(TEXT("the dorm door"), Yard.Door)
			|| !TestNotNull(TEXT("the dorm's guard"), Yard.Guard))
		{
			return true;
		}
		AddInfo(FString::Printf(TEXT("%d pieces of the map; %d guard(s) on the dorm island"), Yard.Pieces, Yard.GuardsInYard()));
		TestEqual(TEXT("one guard on the dorm island by day"), Yard.GuardsInYard(), 1);
		TestFalse(TEXT("by day the bridge is open"), Yard.IsBridgeShut());

		FActorSpawnParameters Always;
		Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		ACH_Prisoner* Inmate = nullptr;
		const auto Troubled = [&]
		{
			return Yard.Guard->bIsAlerted || Inmate->IsTased() ? 1.f : 0.f;
		};

		for (int32 Evening = 0; Evening < 5; ++Evening)
		{
			const bool bEnough = Evening % 2 == 0;
			const bool bRushed = Evening >= 2; // the phases switched by hand, as from the test menu: he can be anywhere
			const FString Name = FString::Printf(TEXT("evening %d (%s, %s): "), Evening + 1, bEnough ? TEXT("quota complete") : TEXT("quota missed"), bRushed ? TEXT("rushed") : TEXT("in full"));
			if (!TestTrue(Name + TEXT("it is day and not lost"), Yard.State->CurrentPhase == EDayPhase::Day && !Yard.State->bMatchLost))
			{
				return true;
			}
			TestTrue(Name + TEXT("the button fills the quota"), Yard.Bring(bEnough) == bEnough && Yard.State->IsQuotaComplete() == bEnough);
			Yard.GM->AdvancePhase();
			if (bRushed)
			{
				if (Evening == 4)
				{
					// The far corner behind the house. It was moved with G-129: the old fixed place lay in one of its cells
					Yard.Guard->TeleportTo(RYDormLayout::InYard(FVector(99999.0, -17300.0, 545.0)), FRotator::ZeroRotator, false, true);
					TestFalse(Name + TEXT("he stands behind the house, not in it"), RYDormLayout::IsInsideDorm(Yard.Guard->GetActorLocation()));
				}
				Yard.GM->AdvancePhase();
			}
			else
			{
				Yard.State->SetPhaseTimeRemaining(30.f);
				Yard.Until(60.f, [&] { return Yard.State->CurrentPhase == EDayPhase::Night; });
			}
			Yard.State->SetPhaseTimeRemaining(400.f);
			AddInfo(FString::Printf(TEXT("%snight falls, the guard at %s"), *Name, *Yard.Guard->GetActorLocation().ToCompactString()));
			TestTrue(Name + TEXT("night"), Yard.State->CurrentPhase == EDayPhase::Night);
			TestFalse(Name + TEXT("too late for the button"), Yard.GM->AdminCompleteQuota());
			Yard.Wait(0.1f);
			TestTrue(Name + TEXT("the bridge is shut"), Yard.Gate->bIsLocked && Yard.IsBridgeShut());

			// Someone stands about in the yard
			if (Inmate)
			{
				Inmate->Destroy();
			}
			Inmate = Yard.World->SpawnActor<ACH_Prisoner>(FVector(11300.0, -15300.0, 545.0), FRotator::ZeroRotator, Always);
			Yard.Wait(0.1f);
			const float Before = Troubled();
			if (bEnough)
			{
				// Something forbidden goes into a pocket right beside him
				Inmate->SetActorLocation(Yard.Gate->GetSpot(true) + FVector(300.0, 0.0, 0.0));
				TestTrue(Name + TEXT("pockets are nobody's business in the yard"), URYGuardDirectorSubsystem::EvaluateContrabandPocket(Yard.World, Inmate, FInventoryItemData()) == EContrabandPocketResult::Clean);
				Inmate->SetActorLocation(FVector(11300.0, -15300.0, 545.0));
			}
			bool bEverOpen = false;
			const auto Watching = [&](bool bHolds)
			{
				bEverOpen |= !Yard.IsBridgeShut();
				return bHolds;
			};
			if (bEnough)
			{
				const float Gone = Yard.Until(120.f, [&] { return Watching(Yard.GuardsInYard() == 0); });
				Yard.Until(40.f, [&] { return Watching(false); });
				AddInfo(FString::Printf(TEXT("%sthe yard was without a guard after %.1f s; later he stands at %s"), *Name, Gone, *Yard.Guard->GetActorLocation().ToCompactString()));
				TestTrue(Name + TEXT("the guard leaves the yard"), Gone >= 0.f && Gone < 60.f);
				TestEqual(Name + TEXT("no guard in the yard"), Yard.GuardsInYard(), 0);
				TestFalse(Name + TEXT("the dorm is open"), Yard.Door->IsLocked());
				TestEqual(Name + TEXT("nobody is suspected in the yard"), Troubled(), Before);
				Yard.Guard->ProvokeByPrisoner(Inmate);
				Yard.Wait(0.2f);
				TestFalse(Name + TEXT("nor chased"), Yard.Guard->bIsAlerted);
				Yard.Until(60.f, [&] { return Watching(false); });
				TestEqual(Name + TEXT("still no guard in the yard"), Yard.GuardsInYard(), 0);
			}
			else
			{
				const float Locked = Yard.Until(60.f, [&] { return Watching(Yard.Door->IsLocked()); });
				const FVector At = Yard.Door->GetActorTransform().InverseTransformPosition(Yard.Guard->GetActorLocation());
				AddInfo(FString::Printf(TEXT("%sthe dorm was locked after %.1f s, the guard %.0f cm from the door"), *Name, Locked, FVector::Dist2D(At, FVector(1090.0, 0.0, 0.0))));
				TestTrue(Name + TEXT("the dorm is locked by the guard"), Locked >= 0.f && FVector::Dist2D(At, FVector(1090.0, 0.0, 0.0)) < 200.0);
				Inmate->SetActorLocation(FVector(11300.0, -15300.0, 545.0));
				double Walked = 0.0;
				FVector Was = Yard.Guard->GetActorLocation();
				int32 Alone = 0, Looks = 0;
				float Worst = 0.f;
				Yard.Until(150.f, [&]
				{
					Walked += FVector::Dist2D(Was, Yard.Guard->GetActorLocation());
					Was = Yard.Guard->GetActorLocation();
					Alone += Yard.GuardsInYard() == 1 ? 1 : 0;
					++Looks;
					Worst = FMath::Max(Worst, Troubled() - Before);
					return Watching(false);
				});
				AddInfo(FString::Printf(TEXT("%sone guard in the yard at %d of %d looks, he walked %.0f m; after the one outside: %.0f"), *Name, Alone, Looks, Walked / 100.0, Worst));
				TestEqual(Name + TEXT("one guard in the yard all the time"), Alone, Looks);
				TestTrue(Name + TEXT("he walks his round"), Walked > 5000.0);
				TestTrue(Name + TEXT("whoever is outside is chased"), Worst > 0.f);
				TestTrue(Name + TEXT("the dorm stays locked"), Yard.Door->IsLocked());
			}
			TestFalse(Name + TEXT("the bridge was never open for a prisoner"), bEverOpen);

			Inmate->SetActorLocation(FVector(14500.0, -14000.0, 545.0));
			Yard.GM->AdvancePhase();
			Yard.State->SetPhaseTimeRemaining(700.f);
			Yard.Wait(3.f);
			TestTrue(Name + TEXT("in the morning both doors are open"), !Yard.Gate->bIsLocked && !Yard.IsBridgeShut() && !Yard.Door->IsLocked());
			if (Evening != 2) // the next evening after that one finds him still out on the bridge
			{
				const float Back = Yard.Until(90.f, [&] { return Yard.IsGuardInYard(); });
				AddInfo(FString::Printf(TEXT("%sin the morning the guard was in the yard after %.1f s"), *Name, Back));
				TestTrue(Name + TEXT("the guard comes back in the morning"), Back >= 0.f);
				Yard.Wait(Evening == 0 ? 45.f : 5.f);
			}
		}

		// By day he is sent over the bridge: once out, once back
		AddInfo(FString::Printf(TEXT("sent over the bridge from %s"), *Yard.Guard->GetActorLocation().ToCompactString()));
		Yard.Guard->DirectToLocation(FVector(6000.0, -14400.0, 490.0), 3.f, FVector(5000.0, -14400.0, 490.0));
		int32 Crossed = 0;
		double West = TNumericLimits<double>::Max();
		bool bWasIn = Yard.IsGuardInYard();
		Yard.Until(90.f, [&]
		{
			Crossed += Yard.IsGuardInYard() != bWasIn ? 1 : 0;
			bWasIn = Yard.IsGuardInYard();
			West = FMath::Min(West, Yard.Guard->GetActorLocation().X);
			return false;
		});
		AddInfo(FString::Printf(TEXT("sent over the bridge by day: he came as far as x %.0f and went through the gate %d times"), West, Crossed));
		TestTrue(TEXT("by day he goes where he is sent"), West < 6300.0);
		TestTrue(TEXT("and comes home without pacing in the gate"), Crossed == 2 && Yard.IsGuardInYard());

		// He falls into the sea beyond the bridge
		Yard.Guard->TeleportTo(FVector(6000.0, -19000.0, -150.0), FRotator::ZeroRotator, false, true);
		const float Found = Yard.Until(60.f, [&] { return Yard.IsGuardInYard() && Yard.Guard->GetActorLocation().Z > 300.0; });
		AddInfo(FString::Printf(TEXT("fallen into the sea: back in the yard after %.1f s"), Found));
		TestTrue(TEXT("a lost guard is soon back"), Found >= 0.f && Found < 10.f);
	}
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
