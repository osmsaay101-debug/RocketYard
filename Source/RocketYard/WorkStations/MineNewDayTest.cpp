// G-H3 without starting the game: on the host the rock of the mine belongs to the day it is, not to the day before.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.MineNewDay; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Core/GS_IslandState.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/PlatformProcess.h"
#include "ProceduralMeshComponent.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/DailyCaveLayout.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYMineNewDayTest, "RocketYard.MineNewDay", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace MineNewDayTestLocal
{
	struct FMine
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		ADailyCave* Cave = nullptr;

		FMine()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYMineNewDayWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			World->BeginPlay();
			FActorSpawnParameters Always;
			Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
			Cave = World->SpawnActor<ADailyCave>(ADailyCave::StaticClass(), FVector(0.0, 40000.0, 0.0), FRotator::ZeroRotator, Always);
			Wait(0.5f);
		}

		~FMine()
		{
			World->EndPlay(EEndPlayReason::Quit); // a world that is deleted while it plays brought the next test down
			Game->Shutdown();
			GEngine->DestroyWorldContext(World);
			World->DestroyWorld(false);
			Game->RemoveFromRoot();
		}

		void Wait(float Seconds) const
		{
			for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 30.f);
			}
		}

		/** Along the middle of the track, outside the hall, a little above the rails */
		TArray<FVector> Way() const
		{
			TArray<FVector> Out;
			const FDailyCaveLayout* Plan = Cave->GetPlan();
			for (float Along = FDailyCaveLayout::HallRadius + 160.f; Along < Plan->TrackLength - 200.f; Along += 100.f)
			{
				Out.Add(Cave->GetActorTransform().TransformPosition(Plan->OnTrack(Along) + FVector(0.0, 0.0, 110.0)));
			}
			return Out;
		}

		/** So many steps of this way run into rock (the soil and walls alone, not what stands before them) */
		int32 Blocked(const TArray<FVector>& Points) const
		{
			TInlineComponentArray<UProceduralMeshComponent*> Rock(Cave);
			int32 Num = 0;
			for (int32 i = 1; i < Points.Num(); ++i)
			{
				for (UProceduralMeshComponent* C : Rock)
				{
					FHitResult Hit;
					FCollisionQueryParams Params(SCENE_QUERY_STAT(MineNewDay), true);
					if (C->LineTraceComponent(Hit, Points[i - 1], Points[i], Params))
					{
						++Num;
						break;
					}
				}
			}
			return Num;
		}

		AAI_GuardPatrol* Guard() const
		{
			for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
			{
				if (It->GetPost() == EGuardPost::Mine)
				{
					return *It;
				}
			}
			return nullptr;
		}
	};
}

bool FRYMineNewDayTest::RunTest(const FString& Parameters)
{
	MineNewDayTestLocal::FMine Mine;
	if (!TestTrue(TEXT("a mine with a plan, on the server"), Mine.Cave && Mine.Cave->HasAuthority() && Mine.Cave->GetPlan() && Mine.World->GetGameState<AGS_IslandState>()))
	{
		return true;
	}
	TArray<FVector> Old = Mine.Way();
	TestTrue(TEXT("day 1 has a way to walk"), Old.Num() > 10);
	TestEqual(TEXT("day 1: its way is open"), Mine.Blocked(Old), 0);

	int32 OldClosed = 0;
	for (int32 Day = 2; Day <= 5; ++Day)
	{
		const FString Name = FString::Printf(TEXT("day %d: "), Day);
		AAI_GuardPatrol* Guard = Mine.Guard();
		if (!TestNotNull(*(Name + TEXT("the mine has its guard")), Guard))
		{
			return true;
		}
		// Deep in yesterday's tunnel, where the new rock would close round him
		Guard->TeleportTo(Old[Old.Num() / 2], FRotator::ZeroRotator, false, true);
		TestTrue(Name + TEXT("the guard stands in the tunnel"), Mine.Cave->IsInCave(Guard->GetActorLocation(), true));

		// The island's day turns, the mine finds out by itself
		Mine.World->GetGameState<AGS_IslandState>()->CurrentDay = Day;
		Mine.Wait(0.4f);
		TestTrue(Name + TEXT("the guard is brought to the hall"), Mine.Cave->IsInCave(Guard->GetActorLocation(), false) && !Mine.Cave->IsInCave(Guard->GetActorLocation(), true));

		// The rock is worked out on other threads: real time has to pass too
		const TArray<FVector> New = Mine.Way();
		const double Start = FPlatformTime::Seconds();
		int32 InTheWay = 1;
		for (int32 i = 0; i < 10 || (InTheWay > 0 && FPlatformTime::Seconds() - Start < 30.0); ++i)
		{
			FPlatformProcess::Sleep(0.02f);
			Mine.Wait(0.1f);
			InTheWay = Mine.Blocked(New);
		}
		const int32 Closed = Mine.Blocked(Old);
		OldClosed += Closed;
		AddInfo(FString::Printf(TEXT("%srock done after %.1f s; %d of %d steps of today's way blocked, %d of %d of yesterday's"), *Name, FPlatformTime::Seconds() - Start, InTheWay, New.Num(), Closed, Old.Num()));
		TestEqual(Name + TEXT("today's way is open"), InTheWay, 0);

		// And he can go on his round
		const FVector From = Guard->GetActorLocation();
		Mine.Wait(15.f);
		AddInfo(FString::Printf(TEXT("%sthe guard has walked %.0f cm"), *Name, FVector::Dist2D(From, Guard->GetActorLocation())));
		TestTrue(Name + TEXT("the guard walks his round in the tunnel"), Mine.Cave->IsInCave(Guard->GetActorLocation(), true));
		Old = New;
	}
	// Two days can have nearly the same way by chance, but not all of them
	TestTrue(TEXT("yesterday's ways have closed"), OldClosed > 0);
	return true;
}

#endif
