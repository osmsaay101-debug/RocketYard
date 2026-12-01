#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"

AGM_PrisonIsland::AGM_PrisonIsland()
{
	PrimaryActorTick.bCanEverTick = true;
	GameStateClass = AGS_IslandState::StaticClass();
	PlayerControllerClass = APC_PrisonerController::StaticClass();
	DefaultPawnClass = ACH_Prisoner::StaticClass();
}

void AGM_PrisonIsland::BeginPlay()
{
	Super::BeginPlay();
	ApplyPhaseState(EDayPhase::Day);
}

void AGM_PrisonIsland::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	IslandState->PhaseTimeRemaining = FMath::Max(0.f, IslandState->PhaseTimeRemaining - DeltaSeconds);
	if (IslandState->PhaseTimeRemaining <= 0.f)
	{
		AdvancePhase();
	}
}

void AGM_PrisonIsland::AdvancePhase()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	switch (IslandState->CurrentPhase)
	{
	case EDayPhase::Day:
		ApplyPhaseState(EDayPhase::EveningRollCall);
		TriggerEveningInspection();
		break;
	case EDayPhase::EveningRollCall:
		ApplyPhaseState(EDayPhase::Night);
		break;
	case EDayPhase::Night:
		ApplyPhaseState(EDayPhase::LateNight);
		break;
	case EDayPhase::LateNight:
		StartNewDay();
		break;
	}
}

void AGM_PrisonIsland::StartNewDay()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	IslandState->CurrentDay += 1;
	IslandState->DailyQuotaCurrent = 0;
	IslandState->DailyQuotaTarget = 30 + (IslandState->CurrentDay - 1) * 10;
	ApplyPhaseState(EDayPhase::Day);
}

void AGM_PrisonIsland::AddDailyQuotaProgress(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->DailyQuotaCurrent += Amount;
		IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);
	}
}

void AGM_PrisonIsland::ContributeToSharedVault(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->SharedVaultCoins += Amount;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
	}
}

void AGM_PrisonIsland::TriggerEveningInspection()
{
	BP_OnEveningInspectionTriggered();
}

float AGM_PrisonIsland::GetDurationForPhase(EDayPhase Phase) const
{
	switch (Phase)
	{
	case EDayPhase::Day:
		return DayDuration;
	case EDayPhase::EveningRollCall:
		return EveningDuration;
	case EDayPhase::Night:
		return NightDuration;
	case EDayPhase::LateNight:
		return LateNightDuration;
	default:
		return DayDuration;
	}
}

void AGM_PrisonIsland::ApplyPhaseState(EDayPhase NewPhase)
{
	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->CurrentPhase = NewPhase;
		IslandState->PhaseTimeRemaining = GetDurationForPhase(NewPhase);
		IslandState->bPirateBoatPresent = (NewPhase == EDayPhase::Night);
		IslandState->bBlackMarketShipDocked = (NewPhase == EDayPhase::Night);
		IslandState->OnPhaseChanged.Broadcast(NewPhase);
	}

	BP_OnPhaseStarted(NewPhase);
}
