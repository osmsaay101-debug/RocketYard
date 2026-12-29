#include "Core/COMP_PreGame.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Intro/COMP_Intro.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "HAL/IConsoleManager.h"
#include "Misc/App.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"

static TAutoConsoleVariable<int32> CVarPreGame(
	TEXT("ry.PreGame"),
	-1,
	TEXT("The preparation before the first day. -1 = on the island, but not when the game runs unattended (tests); 0 = never, the day starts at once; 1 = always. Read by the server when the map starts."),
	ECVF_Default);

bool FRYPreGameRules::Waits(int32 Mode, bool bUnattended, bool bIsland)
{
	return Mode >= 0 ? Mode > 0 : bIsland && !bUnattended;
}

float FRYPreGameRules::DelayWhen(int32 Ready, int32 Players, float Countdown)
{
	if (Players <= 0 || Ready < Players)
	{
		return -1.f;
	}
	return Players == 1 ? 0.f : FMath::Max(0.f, Countdown);
}

UCOMP_PreGame::UCOMP_PreGame()
{
	SetIsReplicatedByDefault(true);
}

void UCOMP_PreGame::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PreGame, bWaiting);
	DOREPLIFETIME(UCOMP_PreGame, ReadyPlayers);
	DOREPLIFETIME(UCOMP_PreGame, Host);
	DOREPLIFETIME(UCOMP_PreGame, StartsAt);
}

void UCOMP_PreGame::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(LookTimer);
	}
	Super::EndPlay(EndPlayReason);
}

UCOMP_PreGame* UCOMP_PreGame::Get(const UWorld* World)
{
	const AGS_IslandState* State = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	return State ? State->PreGame.Get() : nullptr;
}

AGS_IslandState* UCOMP_PreGame::Island() const
{
	return Cast<AGS_IslandState>(GetOwner());
}

TArray<APlayerState*> UCOMP_PreGame::GetPlayers() const
{
	TArray<APlayerState*> Here;
	if (const AGS_IslandState* State = Island())
	{
		for (APlayerState* Who : State->PlayerArray)
		{
			if (IsValid(Who) && !Who->IsInactive() && !Who->IsOnlyASpectator())
			{
				Here.Add(Who);
			}
		}
	}
	// the array has another order on every machine
	Here.StableSort([this](const APlayerState& A, const APlayerState& B)
	{
		return IsHost(&A) != IsHost(&B) ? IsHost(&A) : A.GetPlayerId() < B.GetPlayerId();
	});
	return Here;
}

float UCOMP_PreGame::GetCountdown() const
{
	const AGS_IslandState* State = Island();
	return bWaiting && StartsAt > 0.0 && State ? FMath::Max(0.f, static_cast<float>(StartsAt - State->GetServerWorldTimeSeconds())) : -1.f;
}

void UCOMP_PreGame::Begin(bool bIsland)
{
	AGS_IslandState* State = Island();
	if (!State || !State->HasAuthority() || !FRYPreGameRules::Waits(CVarPreGame.GetValueOnGameThread(), FApp::IsUnattended(), bIsland))
	{
		return;
	}
	bWaiting = true;
	State->SetPhaseTimerFrozen(true);
	State->ForceNetUpdate();
	GetWorld()->GetTimerManager().SetTimer(LookTimer, this, &UCOMP_PreGame::Look, 0.2f, true);
}

void UCOMP_PreGame::SetReady(APlayerState* Who, bool bReady)
{
	if (!bWaiting || !Who || !GetOwner()->HasAuthority() || IsReady(Who) == bReady)
	{
		return;
	}
	if (bReady)
	{
		ReadyPlayers.Add(Who);
	}
	else
	{
		ReadyPlayers.Remove(Who);
	}
	Look();
	GetOwner()->ForceNetUpdate();
}

void UCOMP_PreGame::Look()
{
	if (!bWaiting)
	{
		return;
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (const APlayerController* PC = It->Get(); PC && PC->IsLocalController())
		{
			Host = PC->PlayerState;
			break;
		}
	}
	const TArray<APlayerState*> Here = GetPlayers();
	ReadyPlayers.RemoveAll([&Here](const TObjectPtr<APlayerState>& Who) { return !Here.Contains(Who.Get()); });

	const float Delay = FRYPreGameRules::DelayWhen(ReadyPlayers.Num(), Here.Num(), CountdownSeconds);
	const double Now = Island()->GetServerWorldTimeSeconds();
	if (Delay < 0.f)
	{
		StartsAt = 0.0; // one took it back, or somebody new has come
	}
	else if (StartsAt <= 0.0)
	{
		StartsAt = Now + Delay;
	}
	if (Delay >= 0.f && Now >= StartsAt)
	{
		StartGame();
	}
}

void UCOMP_PreGame::StartGame()
{
	AGS_IslandState* State = Island();
	if (!bWaiting || !State || !State->HasAuthority())
	{
		return;
	}
	bWaiting = false;
	StartsAt = 0.0;
	ReadyPlayers.Reset();
	GetWorld()->GetTimerManager().ClearTimer(LookTimer);
	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (GM && !State->Intro->Begin()) // G-309: a new game begins with the ship; the day starts when that is over
	{
		GM->StartFirstDay();
	}
	State->ForceNetUpdate();
}

void UCOMP_PreGame::OnRep_Waiting()
{
	// the clock's label goes by it (the server broadcasts the phase itself when the day begins)
	if (AGS_IslandState* State = Island())
	{
		State->OnPhaseChanged.Broadcast(State->CurrentPhase);
	}
}
