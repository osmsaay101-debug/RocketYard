// G-170 without starting the game: when the preparation is there, what waits meanwhile, and when the first day begins.
//   UnrealEditor-Cmd RocketYard.uproject -ExecCmds="Automation RunTests RocketYard.PreGame; Quit" -unattended -nosplash -nullrhi
#include "Misc/AutomationTest.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Core/COMP_PreGame.h"
#include "Core/PS_Prisoner.h"
#include "Core/TestIsland.h"
#include "HAL/IConsoleManager.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(FRYPreGameTest, "RocketYard.PreGame", EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FRYPreGameTest::RunTest(const FString& Parameters)
{
	using R = FRYPreGameRules;
	TestTrue(TEXT("a game on the island waits"), R::Waits(-1, false, true));
	TestFalse(TEXT("a test does not: nobody is there to press the button"), R::Waits(-1, true, true));
	TestFalse(TEXT("nor does a map without the island"), R::Waits(-1, false, false));
	TestTrue(TEXT("ry.PreGame 1: always"), R::Waits(1, true, false));
	TestFalse(TEXT("ry.PreGame 0: never"), R::Waits(0, false, true));
	TestTrue(TEXT("nobody is here: no start"), R::DelayWhen(0, 0, 3.f) < 0.f);
	TestTrue(TEXT("one of two is ready: no start"), R::DelayWhen(1, 2, 3.f) < 0.f);
	TestEqual(TEXT("both are ready: the countdown"), R::DelayWhen(2, 2, 3.f), 3.f);
	TestEqual(TEXT("one alone waits for nobody"), R::DelayWhen(1, 1, 3.f), 0.f);

	IConsoleVariable* Mode = IConsoleManager::Get().FindConsoleVariable(TEXT("ry.PreGame"));
	if (!TestNotNull(TEXT("ry.PreGame"), Mode))
	{
		return false;
	}
	const int32 Before = Mode->GetInt();
	const TCHAR* const Prefix = TEXT("RYPreGameTest");
	FRYTestIsland::Clean(Prefix);
	auto Wait = [](UWorld* World, float Seconds)
	{
		for (float t = 0.f; t < Seconds; t += 1.f / 30.f)
		{
			++GFrameCounter; // timers and actors tick once per frame number
			World->Tick(LEVELTICK_All, 1.f / 30.f);
		}
	};

	Mode->Set(1);
	{
		FRYTestIsland Island(Prefix, false);
		UCOMP_PreGame* PreGame = Island.State ? Island.State->PreGame.Get() : nullptr;
		if (TestTrue(TEXT("the island and its preparation"), Island.GM && PreGame && Island.State->DailyQuotas.Num() > 0))
		{
			const FName Item = Island.State->DailyQuotas[0].ResourceId;
			APS_Prisoner* A = Island.World->SpawnActor<APS_Prisoner>();
			APS_Prisoner* B = Island.World->SpawnActor<APS_Prisoner>();
			const float Clock = Island.State->GetPhaseTimeRemaining();
			TestTrue(TEXT("it waits"), PreGame->IsWaiting() && Island.State->IsPreGame());
			TestEqual(TEXT("both players are on the list"), PreGame->GetPlayers().Num(), 2);
			Wait(Island.World, 3.f);
			TestEqual(TEXT("the clock stands still"), Island.State->GetPhaseTimeRemaining(), Clock);
			Island.State->SetPhaseTimerFrozen(false);
			Wait(Island.World, 1.f);
			TestEqual(TEXT("and nothing but the start lets it run"), Island.State->GetPhaseTimeRemaining(), Clock);
			TestEqual(TEXT("the quota takes nothing yet"), Island.GM->GetRemainingQuota(Item), 0);

			PreGame->SetReady(A, true);
			Wait(Island.World, 4.f);
			TestTrue(TEXT("one is ready: it still waits"), PreGame->IsWaiting() && PreGame->IsReady(A) && !PreGame->IsReady(B) && PreGame->GetCountdown() < 0.f);
			PreGame->SetReady(B, true);
			Wait(Island.World, 1.f);
			TestTrue(TEXT("both are ready: the countdown runs"), PreGame->IsWaiting() && PreGame->GetCountdown() > 1.f && PreGame->GetCountdown() < 2.5f);
			PreGame->SetReady(A, false);
			Wait(Island.World, 4.f);
			TestTrue(TEXT("one takes it back: it waits again"), PreGame->IsWaiting() && PreGame->GetCountdown() < 0.f);
			PreGame->SetReady(A, true);
			Wait(Island.World, 3.5f);
			TestFalse(TEXT("both again: the day begins after the countdown"), PreGame->IsWaiting());
			const float Morning = Island.State->GetPhaseTimeRemaining();
			TestTrue(TEXT("with the whole day before it"), Morning > Clock - 2.f && Morning <= Clock);
			Wait(Island.World, 2.f);
			TestTrue(TEXT("and the clock runs"), Island.State->GetPhaseTimeRemaining() < Morning - 1.f);
			TestTrue(TEXT("the quota takes the day's work"), Island.GM->GetRemainingQuota(Item) > 0);
			TestEqual(TEXT("it is day 1"), Island.State->CurrentDay, 1);
			PreGame->SetReady(A, false);
			TestFalse(TEXT("a running game has no preparation any more"), PreGame->IsWaiting());
		}
	}
	{
		// alone: at once
		FRYTestIsland Island(Prefix, false);
		UCOMP_PreGame* PreGame = Island.State->PreGame;
		APS_Prisoner* A = Island.World->SpawnActor<APS_Prisoner>();
		TestTrue(TEXT("alone: it waits for him"), PreGame->IsWaiting());
		PreGame->SetReady(A, true);
		TestFalse(TEXT("alone: his word is enough, without a countdown"), PreGame->IsWaiting());
	}
	{
		// one leaves who was not ready
		FRYTestIsland Island(Prefix, false);
		UCOMP_PreGame* PreGame = Island.State->PreGame;
		APS_Prisoner* A = Island.World->SpawnActor<APS_Prisoner>();
		APS_Prisoner* B = Island.World->SpawnActor<APS_Prisoner>();
		PreGame->SetReady(A, true);
		Wait(Island.World, 1.f);
		TestTrue(TEXT("he waits for the other one"), PreGame->IsWaiting());
		B->Destroy();
		Wait(Island.World, 1.f);
		TestFalse(TEXT("who has left: no more"), PreGame->IsWaiting());
	}
	{
		// the host's button and the admin's "next phase"
		FRYTestIsland Island(Prefix, false);
		Island.GM->AdvancePhase();
		TestTrue(TEXT("what comes after the preparation is the first day"), !Island.State->IsPreGame() && Island.State->CurrentPhase == EDayPhase::Day && Island.State->CurrentDay == 1);
		Island.GM->AdvancePhase();
		TestTrue(TEXT("and then the evening"), Island.State->CurrentPhase == EDayPhase::EveningBridgeCheck);
	}

	Mode->Set(-1);
	{
		FRYTestIsland Island(Prefix, false);
		const float Clock = Island.State->GetPhaseTimeRemaining();
		Wait(Island.World, 2.f);
		TestTrue(TEXT("a test without the switch starts at once"), !Island.State->IsPreGame() && Island.State->GetPhaseTimeRemaining() < Clock - 1.f);
	}
	Mode->Set(Before);
	FRYTestIsland::Clean(Prefix);
	return true;
}

#endif
