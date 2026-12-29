// G-170, the preparation before the first day on the player's own screen: its window opens once by itself, [Enter] opens it again, and
// a small line under the clock says so meanwhile. Who is ready and when the day begins is up to the server (UCOMP_PreGame).

#include "UI/PC_PrisonerController_K2.h"
#include "Core/COMP_PreGame.h"
#include "Engine/World.h"
#include "Intro/COMP_Intro.h"
#include "Player/CH_Prisoner.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_PreGame.h"

void APC_PrisonerController_K2::TogglePreGame()
{
	const UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	if (!IsLocalController() || !PreGame || !PreGame->IsWaiting())
	{
		return;
	}
	if (PreGameWindow && PreGameWindow->IsInViewport())
	{
		PreGameWindow->CloseWindow(ERYWindowCloseReason::Escape);
		return;
	}
	// Only one window at a time (F2-04)
	if (IsWindowOpen() || (ActiveHUD && ActiveHUD->IsAnyPanelOpen()))
	{
		return;
	}
	if (!PreGameWindow)
	{
		PreGameWindow = CreateWidget<UWBP_PreGame>(this, UWBP_PreGame::StaticClass());
	}
	if (OpenWindow(PreGameWindow, 20))
	{
		bPreGameShown = true;
	}
}

void APC_PrisonerController_K2::UpdatePreGame()
{
	const UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	if (!PreGame || !PreGame->IsWaiting())
	{
		if (PreGameHint) // it was here until now: the day begins
		{
			if (PreGameWindow && PreGameWindow->IsInViewport())
			{
				PreGameWindow->CloseWindow(ERYWindowCloseReason::Forced);
			}
			PreGameHint->RemoveFromParent();
			PreGameHint = nullptr;
			PreGameWindow = nullptr;
			bPreGameShown = false;
		}
		return;
	}

	if (!PreGameHint)
	{
		PreGameHint = CreateWidget<UWBP_PreGameHint>(this, UWBP_PreGameHint::StaticClass());
		if (PreGameHint)
		{
			PreGameHint->AddToViewport(1);
		}
	}
	// Not before his body has its keys: setting them up gives mouse and keyboard back to the game
	const APawn* Body = GetPawn();
	if (!bPreGameShown && !bWasStunned && Body && Body->InputComponent)
	{
		TogglePreGame();
	}
	if (PreGameWindow && PreGameWindow->IsInViewport() && !bShowMouseCursor)
	{
		RefreshWindowInput();
	}
}

void APC_PrisonerController_K2::Server_SetReady_Implementation(bool bReady)
{
	// Who: every player, only for himself. From how far: it is a menu, there is no place. How often: every quarter of a second
	const double Now = FPlatformTime::Seconds();
	UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	if (!PreGame || !PreGame->IsWaiting() || Now < NextReadyTime)
	{
		return;
	}
	NextReadyTime = Now + 0.25;
	PreGame->SetReady(PlayerState, bReady);
}

void APC_PrisonerController_K2::Server_SkipIntro_Implementation()
{
	// Who: a passenger, only for himself (UCOMP_Intro::Vote looks). From how far: no place. How often: his second word changes nothing
	if (UCOMP_Intro* Intro = UCOMP_Intro::Get(GetWorld()))
	{
		Intro->Vote(PlayerState);
	}
}
