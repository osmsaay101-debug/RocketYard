#include "Core/GS_IslandState.h"
#include "Net/UnrealNetwork.h"

AGS_IslandState::AGS_IslandState()
{
	bReplicates = true;
}

void AGS_IslandState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AGS_IslandState, CurrentDay);
	DOREPLIFETIME(AGS_IslandState, CurrentPhase);
	DOREPLIFETIME(AGS_IslandState, PhaseTimeRemaining);
	DOREPLIFETIME(AGS_IslandState, DayDuration);
	DOREPLIFETIME(AGS_IslandState, EveningBridgeDuration);
	DOREPLIFETIME(AGS_IslandState, NightDuration);
	DOREPLIFETIME(AGS_IslandState, DailyQuotaCurrent);
	DOREPLIFETIME(AGS_IslandState, DailyQuotaTarget);
	DOREPLIFETIME(AGS_IslandState, DailyQuotas);
	DOREPLIFETIME(AGS_IslandState, ActiveNightBoatId);
	DOREPLIFETIME(AGS_IslandState, ActiveNightBoatName);
	DOREPLIFETIME(AGS_IslandState, SharedVaultCoins);
	DOREPLIFETIME(AGS_IslandState, RocketStage);
	DOREPLIFETIME(AGS_IslandState, RocketProgressPercent);
	DOREPLIFETIME(AGS_IslandState, RocketPartsOwned);
	DOREPLIFETIME(AGS_IslandState, bBlackMarketShipDocked);
	DOREPLIFETIME(AGS_IslandState, bPirateBoatPresent);
}

void AGS_IslandState::OnRep_CurrentPhase()
{
	OnPhaseChanged.Broadcast(CurrentPhase);
}

void AGS_IslandState::OnRep_DailyQuota()
{
	OnQuotaUpdated.Broadcast(DailyQuotaCurrent, DailyQuotaTarget);
}

void AGS_IslandState::OnRep_DailyQuotas()
{
	OnDailyQuotasUpdated.Broadcast(DailyQuotas);
}

void AGS_IslandState::OnRep_ActiveNightBoat()
{
	OnNightBoatChanged.Broadcast(ActiveNightBoatId, ActiveNightBoatName);
}

void AGS_IslandState::OnRep_SharedVaultCoins()
{
	OnVaultUpdated.Broadcast(SharedVaultCoins);
}

void AGS_IslandState::OnRep_RocketProgress()
{
	OnRocketProgressUpdated.Broadcast(RocketStage, RocketProgressPercent);
}
