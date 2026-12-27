// G-H3 without starting the game: on the host the rock of the mine belongs to the day it is, not to the day before.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.MineNewDay; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/PlatformProcess.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "ProceduralMeshComponent.h"
#include "WorkStations/CaveOddity.h"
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

// G-157: the stones of a real mine: a vein only where one can stand before it, and the blows it saves
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYMineVeinTest, "RocketYard.MineVein", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYMineVeinTest::RunTest(const FString& Parameters)
{
	MineNewDayTestLocal::FMine Mine;
	if (!TestTrue(TEXT("a mine with a plan"), Mine.Cave && Mine.Cave->GetPlan()))
	{
		return true;
	}
	const FDailyCaveLayout& Plan = *Mine.Cave->GetPlan();
	const FTransform Place = Mine.Cave->GetActorTransform();
	int32 Open[3] = { 0, 0, 0 };
	int32 Buried = 0;
	int32 First[3] = { INDEX_NONE, INDEX_NONE, INDEX_NONE };
	for (int32 i = 0; i < Plan.Rocks.Num(); ++i)
	{
		const FCaveRock& R = Plan.Rocks[i];
		FVector Spot;
		FVector Way;
		if (!Mine.Cave->GetVein(i, Spot, Way))
		{
			Buried += R.Size > 0 ? 1 : 0;
			continue;
		}
		++Open[R.Size];
		First[R.Size] = First[R.Size] == INDEX_NONE && !Mine.Cave->HasCrystals(i) ? i : First[R.Size];
		const FVector Local = Place.InverseTransformPosition(Spot);
		const FVector2D Feet(Local + Place.InverseTransformVectorNoScale(Way) * 45.0);
		TestTrue(FString::Printf(TEXT("stone %d: one can stand before its vein"), i), Plan.OpenDistance(Feet, false) < 0.f);
		TestTrue(FString::Printf(TEXT("stone %d: its vein is at a height to strike (%.0f cm)"), i, Local.Z - R.At.Z), Local.Z - R.At.Z > 20.0 && Local.Z - R.At.Z < 180.0);
	}
	AddInfo(FString::Printf(TEXT("%d medium and %d large stones with a vein, %d still in the soil"), Open[1], Open[2], Buried));
	TestEqual(TEXT("small stones have none"), Open[0], 0);
	TestTrue(TEXT("some look out of the walls"), Open[1] + Open[2] > 0);
	TestTrue(TEXT("what lies in the soil has none yet"), Buried > 0);

	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACH_Prisoner* Miner = Mine.World->SpawnActor<ACH_Prisoner>(Mine.Cave->GetHallWakeLocation(), FRotator::ZeroRotator, Always);
	if (!TestNotNull(TEXT("a miner"), Miner))
	{
		return true;
	}
	TInlineComponentArray<UInstancedStaticMeshComponent*> Stones(Mine.Cave);
	for (int32 Size = 1; Size <= 2; ++Size)
	{
		if (First[Size] == INDEX_NONE)
		{
			continue;
		}
		for (UInstancedStaticMeshComponent* C : Stones)
		{
			if (C->GetCollisionEnabled() == ECollisionEnabled::NoCollision)
			{
				continue; // the metal in the stone lies at the same place
			}
			for (int32 k = 0; k < C->GetInstanceCount(); ++k)
			{
				FTransform At;
				if (!C->GetInstanceTransform(k, At, false) || FVector::DistSquared(At.GetLocation(), Plan.Rocks[First[Size]].At) > 4.0)
				{
					continue;
				}
				// Every blow exactly on the vein, wherever it has gone
				int32 Blows = 0;
				FVector Spot;
				FVector Way;
				FVector Last = FVector::ZeroVector;
				while (Blows < 20 && Mine.Cave->GetVein(First[Size], Spot, Way))
				{
					TestTrue(TEXT("a struck vein opens somewhere else"), FVector::Dist(Spot, Last) > 20.0);
					Last = Spot;
					Miner->SetActorRotation((-Way).Rotation());
					Mine.Cave->HandlePickaxeHit(Miner, C, k, Spot - Way);
					++Blows;
				}
				const FDailyCaveRow& Set = Mine.Cave->GetSettings();
				const int32 Needed = FMath::RoundToInt((Size == 1 ? Set.MediumHits : Set.LargeHits) * Set.FewPlayersHitFactor);
				TestEqual(FString::Printf(TEXT("size %d: only as many blows as the veins make of it"), Size), Blows, FMath::DivideAndRoundUp(Needed, FMath::Max(1, Set.VeinBlows)));
				k = C->GetInstanceCount();
			}
		}
	}
	TestTrue(TEXT("a stone also breaks without ever meeting the vein"), Mine.Cave->Debug_BreakRock(Miner));

	// G-228: two stones with crystals: one peeled with precise blows only, one beaten onto the crystals
	Mine.Cave->Debug_LineUpBeds(FVector(Plan.OnTrack(Plan.TrackLength * 0.5f)), FVector::ForwardVector, 0.f, 1);
	for (const bool bRough : { false, true })
	{
		int32 Rock = INDEX_NONE;
		for (int32 i = 0; i < Plan.Rocks.Num() && Rock == INDEX_NONE; ++i)
		{
			FVector Spot;
			FVector Way;
			Rock = Mine.Cave->HasCrystals(i) && Mine.Cave->GetVein(i, Spot, Way) ? i : INDEX_NONE;
		}
		if (!TestTrue(TEXT("a stone with crystals and a glowing crack"), Rock != INDEX_NONE))
		{
			break;
		}
		Miner->SetActorLocation(Place.TransformPosition(Plan.Rocks[Rock].At + FVector(0.0, 0.0, 100.0)), false, nullptr, ETeleportType::TeleportPhysics);
		const uint8 Bed = Plan.Rocks[Rock].Bed;
		const FString First3 = Mine.Cave->Debug_Peel(Miner, bRough ? 3 : 1, bRough);
		int32 Struck = 0;
		for (int32 k = 0; k < 3; ++k)
		{
			FVector Spot;
			FVector Way;
			int32 Num = 0;
			Struck += Mine.Cave->GetNest(Rock, k, Spot, Way, Num) ? Num : 0;
		}
		TestEqual(bRough ? TEXT("every blow on the crystals is to be seen on them") : TEXT("a precise blow leaves them whole"), Struck, bRough ? 3 : 0);
		const FString Rest = Mine.Cave->Debug_Peel(Miner, 30, bRough);
		AddInfo(First3 + TEXT(" | ") + Rest);
		FVector Gone;
		TestFalse(TEXT("the stone gives way"), Mine.Cave->GetNest(Rock, 0, Gone, Gone, Struck));
		Mine.Wait(1.2f);
		int32 Wear = -1;
		for (TActorIterator<ACaveOddity> It(Mine.World); It; ++It)
		{
			if (It->IsLoot() && It->GetLootLuck() == Bed && Wear < 0)
			{
				Wear = It->GetWear();
				AddInfo(FString::Printf(TEXT("%s blows: wear %d, worth %d"), bRough ? TEXT("rough") : TEXT("precise"), Wear, It->GetValue()));
				It->Destroy();
			}
		}
		TestEqual(bRough ? TEXT("beaten: the crystal has all its cracks") : TEXT("peeled: the crystal is perfect"), Wear, bRough ? static_cast<int32>(ACaveOddity::MaxWear) : 0);
	}
	return true;
}

// G-229: a pocket of gas leaks, its cloud grows by the clock alone, changes who stands in it, and is over
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYMineGasTest, "RocketYard.MineGas", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYMineGasTest::RunTest(const FString& Parameters)
{
	const FCaveGasLeak Rules = GetDefault<ADailyCave>()->GasRules();
	TestTrue(TEXT("it spreads for 6 to 10 seconds"), Rules.GrowSeconds >= 6.f && Rules.GrowSeconds <= 10.f);
	TestTrue(TEXT("5 to 7 metres"), Rules.Reach >= 500.f && Rules.Reach <= 700.f);
	TestTrue(TEXT("it leaks for 25 to 35 seconds"), Rules.LeakSeconds >= 25.f && Rules.LeakSeconds <= 35.f);
	const float Effect = GetDefault<ADailyCave>()->GetSettings().GasEffectSeconds;
	TestTrue(TEXT("the voice stays changed for 35 to 45 seconds"), Effect >= 35.f && Effect <= 45.f);
	float Before = Rules.Radius(0.001f);
	TestTrue(TEXT("it begins as big as the hole and not yet to be seen"), Before < 60.f && Rules.Density(0.001f) < 0.01f);
	for (float Age = 0.1f; Age <= Rules.GrowSeconds; Age += 0.1f)
	{
		const float Now = Rules.Radius(Age);
		TestTrue(TEXT("it only grows, without a jump"), Now >= Before && Now - Before < 0.1f * Rules.Reach);
		Before = Now;
	}
	TestTrue(TEXT("after a second it is still small"), Rules.Radius(1.f) < 0.4f * Rules.Reach);
	TestEqual(TEXT("then it is full"), Rules.Radius(Rules.GrowSeconds), Rules.Reach, 1.f);
	const float End = Rules.LeakSeconds + Rules.FadeSeconds;
	TestTrue(TEXT("it thins out"), Rules.Density(Rules.LeakSeconds + 0.5f * Rules.FadeSeconds) < 0.6f && Rules.Density(Rules.LeakSeconds) > 0.95f);
	TestTrue(TEXT("and nothing is left"), Rules.IsOver(End) && Rules.Density(End) == 0.f && Rules.Radius(End) == 0.f && Rules.Jet(End) == 0.f && !Rules.Reaches(0.f, End));

	MineNewDayTestLocal::FMine Mine;
	if (!TestTrue(TEXT("a mine with a plan"), Mine.Cave && Mine.Cave->GetPlan() && Mine.World->GetGameState<AGS_IslandState>()))
	{
		return true;
	}
	Mine.World->GetGameState<AGS_IslandState>()->CurrentDay = 3; // the day of the gas
	const double Start = FPlatformTime::Seconds();
	for (int32 i = 0; i < 12 || (Mine.Blocked(Mine.Way()) > 0 && FPlatformTime::Seconds() - Start < 30.0); ++i)
	{
		FPlatformProcess::Sleep(0.02f);
		Mine.Wait(0.1f);
	}
	FActorSpawnParameters Always;
	Always.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ACH_Prisoner* Miner = Mine.World->SpawnActor<ACH_Prisoner>(Mine.Cave->GetHallWakeLocation(), FRotator::ZeroRotator, Always);
	ACH_Prisoner* Other = Mine.World->SpawnActor<ACH_Prisoner>(Mine.Cave->GetHallWakeLocation() + FVector(0.0, 120.0, 0.0), FRotator::ZeroRotator, Always);
	if (!TestTrue(TEXT("two prisoners"), Miner && Other))
	{
		return true;
	}
	TestEqual(TEXT("no gas in the morning"), Mine.Cave->GetLeaks().Num(), 0);
	FVector Way;
	const FVector Hole = Mine.Cave->Debug_StrikeGas(Miner, Way);
	if (!TestTrue(TEXT("a pocket is struck open"), !Hole.IsZero() && Mine.Cave->GetLeaks().Num() == 1))
	{
		return true;
	}
	// The dug tunnel has to be cut out of the rock first; then he stands two metres before the hole
	for (int32 i = 0; i < 10; ++i)
	{
		FPlatformProcess::Sleep(0.03f);
		Mine.Wait(0.03f);
	}
	auto Hold = [&](float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 0.25f)
		{
			Miner->SetActorLocation(Hole + Way * 200.0, false, nullptr, ETeleportType::TeleportPhysics);
			Mine.Wait(0.25f);
		}
	};
	const UCOMP_PrisonerStash* Voice = Miner->GetStashComponent();
	Hold(0.5f);
	TestEqual(TEXT("at first it has not come to him"), Voice->VoicePitchSemitones, 0.f);
	Hold(4.f);
	AddInfo(FString::Printf(TEXT("after 5 s: %.1f half tones, pace %.2f"), Voice->VoicePitchSemitones, Voice->BodyPace));
	TestTrue(TEXT("then his voice and his pace change"), FMath::Abs(Voice->VoicePitchSemitones) > 5.f && !FMath::IsNearlyEqual(Voice->BodyPace, 1.f, 0.05f));
	TestEqual(TEXT("whoever is far away breathes nothing"), Other->GetStashComponent()->VoicePitchSemitones, 0.f);
	Hold(End);
	TestTrue(TEXT("the leak is over"), Rules.IsOver(Mine.World->GetTimeSeconds() - Mine.Cave->GetLeaks()[0].Start));
	Hold(Effect + 1.f);
	TestEqual(TEXT("and where the cloud was his voice comes back"), Voice->VoicePitchSemitones, 0.f);
	TestEqual(TEXT("and his pace"), Voice->BodyPace, 1.f, 0.01f);
	return true;
}

#endif
