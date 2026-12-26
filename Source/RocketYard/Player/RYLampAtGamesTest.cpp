// G-168 without starting the game: a game keeps the headlamp dark and gives it back however it ends (he gets up, is stunned, the table is
// gone, the player is gone, he is too far away). T changes nothing meanwhile, and work at a station that is no game keeps its light.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.LampAtGames; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Activities/ArmWrestleTable.h"
#include "Activities/BlackjackTable.h"
#include "Activities/DiceDealer.h"
#include "Activities/OkeyTable.h"
#include "Activities/PistiTable.h"
#include "Activities/RouletteTable.h"
#include "Activities/SlotMachine.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileTestStation.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYLampAtGamesTest, "RocketYard.LampAtGames", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

namespace LampAtGamesTest
{
	struct FYard
	{
		UGameInstance* Game = nullptr;
		UWorld* World = nullptr;
		APC_PrisonerController* PC = nullptr;
		ACH_Prisoner* Prisoner = nullptr;

		FYard()
		{
			Game = NewObject<UGameInstance>(GEngine);
			Game->AddToRoot();
			Game->InitializeStandalone(TEXT("RYLampWorld"));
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
			PC = Spawn<APC_PrisonerController>(FVector::ZeroVector);
			Prisoner = Spawn<ACH_Prisoner>(FVector(0.0, 0.0, 100.0));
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
	};
}

bool FRYLampAtGamesTest::RunTest(const FString& Parameters)
{
	// ---- 1. Every game says so, plain work does not
	UClass* const Games[] = { ABlackjackTable::StaticClass(), ARouletteTable::StaticClass(), ASlotMachine::StaticClass(), ADiceDealer::StaticClass(),
		APistiTable::StaticClass(), AOkeyTable::StaticClass(), AArmWrestleTable::StaticClass() };
	for (const UClass* Class : Games)
	{
		const IRYTactileStation* Station = Cast<IRYTactileStation>(Class->GetDefaultObject());
		TestTrue(FString::Printf(TEXT("%s keeps the lamp dark"), *Class->GetName()), Station && Station->TactileDarkensLamp());
	}
	TestFalse(TEXT("another station does not"), GetDefault<ARYTactileTestStation>()->TactileDarkensLamp());

	LampAtGamesTest::FYard Yard;
	APC_PrisonerController* PC = Yard.PC;
	ACH_Prisoner* P = Yard.Prisoner;
	if (!TestTrue(TEXT("prisoner and controller"), PC && P && P->GetToolsComponent() && P->GetTactileComponent()))
	{
		return false;
	}
	UCOMP_PrisonerTools* Tools = P->GetToolsComponent();
	URYTactileComponent* Tactile = P->GetTactileComponent();
	Tools->GiveTools(UCOMP_PrisonerTools::AllTools);
	auto PressT = [&]() { Tools->HandleToggleFlashlight(); Yard.Wait(0.3f); };
	APistiTable* Table = Yard.Spawn<APistiTable>(FVector(400.0, 0.0, 0.0));
	auto SitDown = [&]()
	{
		P->TeleportTo(FVector(250.0, 0.0, 95.0), FRotator::ZeroRotator, false, true);
		Yard.Wait(0.3f);
		IInteractableInterface::Execute_Interact(Table, PC);
		Yard.Wait(0.3f);
		return P->IsSeated() && Tactile->GetActiveStation() == Table;
	};

	// ---- 2. Dark before, dark afterwards, whatever he presses in between
	TestFalse(TEXT("the lamp is off at first"), P->IsFlashlightOn());
	if (!TestTrue(TEXT("he sits down at the card table"), Table && SitDown()))
	{
		return false;
	}
	PressT();
	TestFalse(TEXT("T does not light it at the table"), P->IsFlashlightOn());
	Tactile->ServerEndSession(ERYTactileEndReason::Cancelled);
	Yard.Wait(0.5f);
	TestTrue(TEXT("he gets up, it stays off"), !P->IsSeated() && !P->IsFlashlightOn());

	// ---- 3. Lit before, lit afterwards
	PressT();
	TestTrue(TEXT("T lights it"), P->IsFlashlightOn());
	TestTrue(TEXT("he sits down again"), SitDown());
	TestFalse(TEXT("it goes out"), P->IsFlashlightOn() || Tools->IsFlashlightLit());
	PressT();
	PressT();
	PressT();
	TestFalse(TEXT("T does not light it"), P->IsFlashlightOn());
	Tactile->ServerEndSession(ERYTactileEndReason::Cancelled);
	TestTrue(TEXT("he gets up, it burns at once"), P->IsFlashlightOn());
	Yard.Wait(0.5f);

	// ---- 4. The other ways out
	TestTrue(TEXT("he sits down a third time"), SitDown() && !P->IsFlashlightOn());
	P->ApplyTaserStun(1.f);
	Yard.Wait(0.3f);
	TestTrue(TEXT("stunned: out of the game, the lamp is back"), !Tactile->GetActiveStation() && P->IsFlashlightOn());
	Yard.Wait(6.f);
	TestTrue(TEXT("he sits down a fourth time"), SitDown() && !P->IsFlashlightOn());
	Table->Destroy();
	Yard.Wait(0.5f);
	TestTrue(TEXT("the table is gone, the lamp is back"), P->IsFlashlightOn());

	AArmWrestleTable* Arms = Yard.Spawn<AArmWrestleTable>(FVector(-400.0, 0.0, 0.0));
	P->LeaveSeat();
	P->TeleportTo(FVector(-300.0, 0.0, 95.0), FRotator::ZeroRotator, false, true);
	Yard.Wait(0.3f);
	TestTrue(TEXT("dark at the arm wrestling table"), Tactile->ServerBeginSession(Arms) && !P->IsFlashlightOn());
	P->TeleportTo(FVector(2500.0, 0.0, 95.0), FRotator::ZeroRotator, false, true);
	Yard.Wait(0.5f);
	TestTrue(TEXT("carried off: the lamp is back"), !Tactile->GetActiveStation() && P->IsFlashlightOn());

	// ---- 5. Work keeps its light, and T works there
	ARYTactileTestStation* Work = Yard.Spawn<ARYTactileTestStation>(FVector(2650.0, 0.0, 50.0));
	TestTrue(TEXT("lit at a workplace"), Tactile->ServerBeginSession(Work) && P->IsFlashlightOn());
	PressT();
	TestFalse(TEXT("T puts it out there"), P->IsFlashlightOn());
	PressT();
	Tactile->ServerEndSession(ERYTactileEndReason::Finished);
	TestTrue(TEXT("and lights it"), P->IsFlashlightOn());

	// ---- 6. The wheel of fortune has no session, only a time
	Tools->ServerDarkenLampFor(1.f);
	TestFalse(TEXT("dark while the wheel turns"), P->IsFlashlightOn());
	Yard.Wait(0.5f);
	TestFalse(TEXT("still"), P->IsFlashlightOn());
	Yard.Wait(0.7f);
	TestTrue(TEXT("and lit after it"), P->IsFlashlightOn());
	Tools->ServerDarkenLampFor(5.f);
	Tools->ServerDarkenLampFor(0.f);
	TestTrue(TEXT("he walks off: lit at once"), P->IsFlashlightOn());

	// ---- 7. The player leaves his body at a table
	P->TeleportTo(FVector(-300.0, 0.0, 95.0), FRotator::ZeroRotator, false, true);
	Yard.Wait(0.3f);
	TestTrue(TEXT("dark at a game"), Tactile->ServerBeginSession(Arms) && !P->IsFlashlightOn());
	PC->UnPossess();
	Yard.Wait(0.5f);
	TestTrue(TEXT("nobody plays any more: the lamp is as he left it"), !Tactile->GetActiveStation() && P->IsFlashlightOn());
	return true;
}

#endif
