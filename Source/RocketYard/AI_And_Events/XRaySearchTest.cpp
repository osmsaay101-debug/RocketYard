// G-205, G-224 without starting the game: the rules of the search (a good hand gets through, an idle one does not), and the search itself at a
// gate: guard, shut way, what one lost pocket costs and what two, and every way it can be broken off.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.XRaySearch; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "AI_And_Events/XRaySearchRules.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/PlatformProcess.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYXRaySearchRulesTest, "RocketYard.XRaySearch.Rules", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)
IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYXRaySearchTest, "RocketYard.XRaySearch.Gate", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace XRaySearchTest
{
	/** Plays one search. Good: a good hand; else he never touches anything. Out: how many pockets he lost */
	int32 Play(uint32 Seed, int32 Pieces, bool bGood, int32& OutLost, double& OutSeconds, bool bLearns = false)
	{
		const FGuardRulesRow& R = FGuardRulesRow::Get();
		RYSearch::FLogic L;
		L.Start(Seed, { static_cast<float>(Pieces), R.PocketSeconds, R.PocketSpeed, R.PocketFaster, R.PocketAlarm, bLearns ? 1.f : 0.f });
		std::vector<FRYTaskInput> Hand;
		for (int32 i = 0; i < 60 * 70 && L.Outcome == 0; ++i)
		{
			L.Step();
			if (bGood && L.Outcome == 0)
			{
				Hand.clear();
				L.Bot(Hand);
				for (const FRYTaskInput& In : Hand) { L.Input(In); }
			}
		}
		OutLost = L.Lost;
		OutSeconds = L.Time();
		return L.Outcome;
	}

	struct FGateYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;
		AAI_GuardPatrol* Guard = nullptr;
		ABridgeDetectorGate* Gate = nullptr;

		FGateYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYXRayWorld"));
			World = Game->GetWorld();
			const FURL Url;
			World->SetGameMode(Url);
			World->InitializeActorsForPlay(Url);
			AStaticMeshActor* Ground = Spawn<AStaticMeshActor>(FVector(0.0, 0.0, -50.0));
			Ground->SetMobility(EComponentMobility::Movable);
			Ground->GetStaticMeshComponent()->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube")));
			Ground->SetActorScale3D(FVector(100.f, 60.f, 1.f));
			Ground->GetStaticMeshComponent()->SetCollisionProfileName(TEXT("BlockAll"));
			World->BeginPlay();
			Gate = Spawn<ABridgeDetectorGate>(FVector(0.0, 0.0, 60.0));
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			PC->SetAsLocalPlayerController();
			Prisoner = Spawn<ACH_Prisoner>(FVector(-400.0, 110.0, 100.0));
			PC->Possess(Prisoner);
			Guard = Spawn<AAI_GuardPatrol>(FVector(-800.0, 110.0, 100.0));
			Run(0.5f);
		}

		~FGateYard()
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

		/** At the real clock's pace: hand games go by it */
		void Run(float Seconds, TFunctionRef<bool()> Until = [] { return false; }) const
		{
			for (float t = 0.f; t < Seconds && !Until(); t += 1.f / 60.f)
			{
				++GFrameCounter; // an actor ticks once per frame number
				World->Tick(LEVELTICK_All, 1.f / 60.f);
				FPlatformProcess::Sleep(1.f / 60.f);
			}
		}

		AXRaySearch* Search() const { return AXRaySearch::Of(Prisoner); }
		int32 Carried() const
		{
			int32 N = 0;
			for (const FInventoryItemData& It : Prisoner->GetStashComponent()->SecretStash) { N += It.Quantity; }
			return N;
		}
		/** A body on its way through the arch: is something in the way? */
		bool IsShut() const
		{
			FCollisionQueryParams Params(SCENE_QUERY_STAT(XRaySearch), false);
			Params.AddIgnoredActor(Prisoner);
			Params.AddIgnoredActor(Guard);
			FHitResult Hit;
			return World->SweepSingleByChannel(Hit, FVector(-60.0, 110.0, 100.0), FVector(130.0, 110.0, 100.0), FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(34.f, 88.f), Params);
		}

		/** Everybody back to his place, with so many diamonds; then he walks into the arch */
		void Go(int32 Pieces)
		{
			Run(4.f, [this] { TActorIterator<AXRaySearch> It(World); return !It; });
			Guard->Destroy();
			Run(10.f, [this] { return !Prisoner->IsTased() && !Prisoner->IsGettingUp(); }); // the last one may have got him
			Guard = Spawn<AAI_GuardPatrol>(FVector(-600.0, 110.0, 100.0));
			UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
			Stash->ConfiscateContraband();
			Gate->ResetDailyChecks();
			Prisoner->TeleportTo(FVector(-400.0, 110.0, 95.0), FRotator::ZeroRotator, false, true);
			Run(0.3f);
			FInventoryItemData Gem;
			Gem.ItemId = TEXT("Diamond");
			Gem.DisplayName = INVTEXT("Elmas");
			Gem.Category = EItemCategory::Contraband;
			Gem.Quantity = Pieces;
			Stash->AddContrabandItem(Gem);
			Prisoner->TeleportTo(FVector(-130.0, 110.0, 95.0), FRotator::ZeroRotator, false, true);
			Run(0.1f);
		}
	};
}

bool FRYXRaySearchRulesTest::RunTest(const FString& Parameters)
{
	using namespace XRaySearchTest;
	double Longest = 0.0, Seconds = 0.0;
	int32 Lost = 0;
	for (int32 Pieces = 1; Pieces <= 6; ++Pieces)
	{
		int32 Good = 0, Learner = 0, Idle = 0, Both = 0;
		constexpr int32 Games = 300;
		for (int32 Seed = 1; Seed <= Games; ++Seed)
		{
			Good += Play(Seed, Pieces, true, Lost, Seconds) == 1 && Lost == 0;
			Longest = FMath::Max(Longest, Seconds);
			Learner += Play(Seed, Pieces, true, Lost, Seconds, true) == 1 && Lost == 0;
			const int32 End = Play(Seed, Pieces, false, Lost, Seconds);
			Idle += Lost == 0;
			Both += End == (Pieces > 1 ? 2 : 1);
			Longest = FMath::Max(Longest, Seconds);
			Play(Seed, Pieces, false, Lost, Seconds, true);
			Longest = FMath::Max(Longest, Seconds);
		}
		AddInfo(FString::Printf(TEXT("%d pieces, of %d games: good hand %d, learns %d, idle and kept all %d; the longest %.1f s"), Pieces, Games, Good, Learner, Idle, Longest));
		TestTrue(TEXT("a good hand gets through"), Good >= Games * (Pieces < 5 ? 0.95 : 0.5));
		TestTrue(TEXT("whoever is searched for the first time too"), Learner >= Games * (Pieces < 5 ? 0.95 : 0.5));
		TestTrue(TEXT("whoever does nothing is caught"), Idle < Games * 0.03);
		TestTrue(TEXT("with one piece that is one pocket, with more the second ends it"), Both > Games * 0.97);
	}
	TestTrue(TEXT("no search is longer than the gate allows"), Longest < 50.0);
	return true;
}

bool FRYXRaySearchTest::RunTest(const FString& Parameters)
{
	XRaySearchTest::FGateYard Yard;
	URYTactileComponent* Tactile = Yard.Prisoner ? Yard.Prisoner->GetTactileComponent() : nullptr;
	if (!TestTrue(TEXT("gate, guard and prisoner"), Yard.Gate && Yard.Guard && Tactile && Yard.PC && Yard.PC->PlayerState))
	{
		return false;
	}
	UCOMP_PrisonerStash* Stash = Yard.Prisoner->GetStashComponent();
	TestFalse(TEXT("the way is open at first"), Yard.IsShut());

	// ---- 1. He gets through: three pieces, a good hand
	Yard.Go(3);
	if (!TestNotNull(TEXT("he is stopped"), Yard.Search()))
	{
		return false;
	}
	TestTrue(TEXT("the way is shut, his hands are up, he keeps everything for now"), Yard.IsShut() && Yard.Prisoner->IsHandsUp() && Yard.Carried() == 3);
	Tactile->Debug_SetTaskBot(true);
	Yard.Run(12.f, [&] { return Tactile->GetServerTask() != nullptr; });
	TestTrue(TEXT("the guard has come and searches"), Tactile->GetServerTask() && Yard.Search() && Yard.Search()->GetState() == EXRaySearch::Scanning);
	FTransform Place;
	Yard.Run(1.f);
	TestTrue(TEXT("his detector is at the prisoner"), Yard.Search() && Yard.Search()->GetDetectorPlace(Place) && FVector::Dist(Place.GetLocation(), Yard.Prisoner->GetActorLocation()) < 130.0);
	Yard.Run(40.f, [&] { return !Yard.Search(); });
	TestTrue(TEXT("he keeps them, the way is open, nobody runs after him"), Yard.Carried() == 3 && !Yard.IsShut() && !Yard.Guard->bIsAlerted);
	TestFalse(TEXT("his hands are down"), Yard.Prisoner->IsHandsUp());
	Yard.Run(1.5f);
	TestTrue(TEXT("and he can walk"), !Tactile->GetActiveStation() && !Yard.PC->IsMoveInputIgnored());
	Tactile->Debug_SetTaskBot(false);

	// ---- 2. He does nothing: with one piece it is only that one, with three everything, the shock and the cell
	Yard.Go(1);
	TestNotNull(TEXT("stopped again"), Yard.Search());
	Yard.Run(40.f, [&] { return !Yard.Search(); });
	TestTrue(TEXT("one pocket: it is gone, the way is open"), Yard.Carried() == 0 && !Yard.IsShut());
	Yard.Run(1.6f);
	TestTrue(TEXT("no shock for one"), !Yard.Guard->bIsAlerted && !Yard.Prisoner->IsTased());
	Yard.Go(3);
	Yard.Run(40.f, [&] { return !Yard.Search() || Yard.Carried() < 3; });
	TestTrue(TEXT("the first of three: only what was in it, and the search goes on"), Yard.Carried() == 2 && Yard.Search() && !Yard.Prisoner->IsTased());
	Yard.Run(40.f, [&] { return !Yard.Search(); });
	TestTrue(TEXT("the second: everything"), Yard.Carried() == 0 && !Yard.IsShut());
	Yard.Run(1.2f);
	TestTrue(TEXT("the shock, and then the cell"), Yard.Prisoner->IsTased() && Yard.Prisoner->IsArrestPending());
	Yard.Run(8.f, [&] { return !Yard.Prisoner->IsTased() && !Yard.Prisoner->IsGettingUp(); });

	// ---- 3. [E] is a hand like the left button, not a step back
	Yard.Go(1);
	Yard.Prisoner->GetInteractionComponent()->HandleInteract();
	Yard.Prisoner->GetInteractionComponent()->HandleInteractRelease();
	TestNotNull(TEXT("[E] does not end the search"), Yard.Search());

	// ---- 4. Every way it can be broken off leaves the way open. His fault: everything is gone; the guard's: he keeps it
	struct FBreak { const TCHAR* Name; TFunction<void()> Do; int32 Keeps; };
	const FBreak Breaks[] = {
		{ TEXT("he steps back"), [&] { Tactile->LocalRequestEnd(); }, 0 },
		{ TEXT("his player is gone"), [&] { Yard.PC->UnPossess(); }, 0 },
		{ TEXT("he is stunned"), [&] { Yard.Prisoner->ApplyTaserStun(0.5f); }, 0 },
		{ TEXT("he is carried off"), [&] { Yard.Prisoner->TeleportTo(FVector(-3000.0, 110.0, 95.0), FRotator::ZeroRotator, false, true); }, 0 },
		{ TEXT("the guard is thrown over"), [&] { Yard.Guard->Fling(FVector(-300.0, 0.0, 200.0)); }, 1 },
		{ TEXT("the guard is blinded"), [&] { Yard.Guard->BlindWithUndies(); }, 1 },
		{ TEXT("the guard is gone"), [&] { Yard.Guard->Destroy(); }, 1 },
		{ TEXT("the search is taken away"), [&] { Yard.Search()->Destroy(); }, 1 },
	};
	for (const FBreak& It : Breaks)
	{
		for (const bool bScanning : { false, true })
		{
			if (!Yard.Search())
			{
				Yard.Run(8.f, [&] { return !Yard.Prisoner->IsTased() && !Yard.Prisoner->IsGettingUp(); });
				Yard.Go(1);
			}
			const FString Name = FString::Printf(TEXT("%s, %s"), It.Name, bScanning ? TEXT("while he is searched") : TEXT("while the guard comes"));
			if (!TestNotNull(*(Name + TEXT(": a search")), Yard.Search()))
			{
				continue;
			}
			if (bScanning)
			{
				Yard.Run(12.f, [&] { return Tactile->GetServerTask() != nullptr; });
				if (!TestTrue(*(Name + TEXT(": he is being searched")), Yard.Search() && Tactile->GetServerTask()))
				{
					continue;
				}
			}
			It.Do();
			Yard.Run(0.6f);
			TestTrue(*(Name + TEXT(": the way is open")), !Yard.Search() && !Yard.IsShut());
			TestTrue(*(Name + TEXT(": what he keeps, and his hands are free")), Yard.Carried() == It.Keeps && !Yard.Prisoner->IsHandsUp() && !Tactile->GetActiveStation());
			if (!Yard.Prisoner->GetController())
			{
				Yard.PC->Possess(Yard.Prisoner);
			}
			if (!IsValid(Yard.Guard))
			{
				Yard.Guard = Yard.Spawn<AAI_GuardPatrol>(FVector(-600.0, 110.0, 100.0));
			}
		}
	}

	// ---- 5. The guard cannot get to him
	Yard.Run(8.f, [&] { return !Yard.Prisoner->IsTased() && !Yard.Prisoner->IsGettingUp(); });
	Yard.Go(1);
	TestNotNull(TEXT("a search for the last time"), Yard.Search());
	for (int32 i = 0; i < 20 && Yard.Search(); ++i)
	{
		Yard.Guard->SetActorLocation(FVector(-900.0, 110.0, 95.0));
		Yard.Run(1.f, [&] { return !Yard.Search(); });
	}
	TestTrue(TEXT("it ends by itself"), !Yard.Search() && !Yard.IsShut());

	TestTrue(TEXT("and he keeps it"), Yard.Carried() == 1);

	// ---- 6. Nobody at the gate: it sounds, nothing else
	Yard.Go(2);
	if (AXRaySearch* Left = Yard.Search())
	{
		Left->LoseAll();
	}
	Yard.Run(4.f);
	Yard.Guard->Destroy();
	Yard.Gate->ResetDailyChecks();
	Yard.Prisoner->TeleportTo(FVector(-400.0, 110.0, 95.0), FRotator::ZeroRotator, false, true);
	Yard.Run(0.3f);
	FInventoryItemData Gem;
	Gem.ItemId = TEXT("Diamond");
	Gem.Category = EItemCategory::Contraband;
	Stash->AddContrabandItem(Gem);
	Yard.Prisoner->TeleportTo(FVector(-130.0, 110.0, 95.0), FRotator::ZeroRotator, false, true);
	Yard.Run(0.2f);
	TestTrue(TEXT("without a guard he keeps it and the way stays open"), !Yard.Search() && Yard.Carried() == 1 && !Yard.IsShut());
	return true;
}

#endif
