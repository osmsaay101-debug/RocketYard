#include "Core/GS_IslandState.h"
#include "Core/COMP_PreGame.h"
#include "Intro/COMP_Intro.h"
#include "Core/RocketYardScaling.h"
#include "Net/UnrealNetwork.h"

AGS_IslandState::AGS_IslandState()
{
	bReplicates = true;
	PreGame = CreateDefaultSubobject<UCOMP_PreGame>(TEXT("PreGame")); // G-170
	Intro = CreateDefaultSubobject<UCOMP_Intro>(TEXT("Intro")); // G-309
}

bool AGS_IslandState::IsPreGame() const
{
	return (PreGame && PreGame->IsWaiting()) || (Intro && Intro->IsPlaying());
}

void AGS_IslandState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AGS_IslandState, CurrentDay);
	DOREPLIFETIME(AGS_IslandState, CurrentPhase);
	DOREPLIFETIME(AGS_IslandState, PhaseEndServerTime);
	DOREPLIFETIME(AGS_IslandState, bPhaseTimerFrozen);
	DOREPLIFETIME(AGS_IslandState, FrozenPhaseRemaining);
	DOREPLIFETIME(AGS_IslandState, DayDuration);
	DOREPLIFETIME(AGS_IslandState, EveningBridgeDuration);
	DOREPLIFETIME(AGS_IslandState, NightDuration);
	DOREPLIFETIME(AGS_IslandState, DailyQuotaCurrent);
	DOREPLIFETIME(AGS_IslandState, DailyQuotaTarget);
	DOREPLIFETIME(AGS_IslandState, DailyQuotas);
	DOREPLIFETIME(AGS_IslandState, ActiveNightBoatId);
	DOREPLIFETIME(AGS_IslandState, ActiveNightBoatIds);
	DOREPLIFETIME(AGS_IslandState, ActiveNightBoatName);
	DOREPLIFETIME(AGS_IslandState, SharedVaultCoins);
	DOREPLIFETIME(AGS_IslandState, RocketPartsBuilt);
	DOREPLIFETIME(AGS_IslandState, RocketProgressPercent);
	DOREPLIFETIME(AGS_IslandState, PeakPlayers);
	DOREPLIFETIME(AGS_IslandState, RocketPartsOwned);
	DOREPLIFETIME(AGS_IslandState, RocketPartsOrdered);
	DOREPLIFETIME(AGS_IslandState, bBlackMarketShipDocked);
	DOREPLIFETIME(AGS_IslandState, bPirateBoatPresent);
	DOREPLIFETIME(AGS_IslandState, QuotaFailStreak);
	DOREPLIFETIME(AGS_IslandState, NightBoatPayMultiplier);
	DOREPLIFETIME(AGS_IslandState, bMatchLost);
}

void AGS_IslandState::OrderRocketPart(FName PartId)
{
	FRocketOrder& Order = RocketPartsOrdered.AddDefaulted_GetRef();
	Order.PartId = PartId;
	Order.DueDay = CurrentDay + (CurrentPhase == EDayPhase::Night ? 1 : 0);
	OnRep_RocketProgress(); // the listen-server host gets no OnRep
	ForceNetUpdate();
}

int32 AGS_IslandState::CountPartsOrderedTonight() const
{
	const int32 Due = CurrentDay + (CurrentPhase == EDayPhase::Night ? 1 : 0);
	int32 Count = 0;
	for (const FRocketOrder& Order : RocketPartsOrdered)
	{
		Count += Order.DueDay == Due ? 1 : 0;
	}
	return Count;
}

void AGS_IslandState::OnRep_CurrentPhase()
{
	OnPhaseChanged.Broadcast(CurrentPhase);
}

void AGS_IslandState::OnRep_PhaseTimer()
{
	++PhaseTimerRepCount;
}

float AGS_IslandState::GetPhaseTimeRemaining() const
{
	if (bPhaseTimerFrozen)
	{
		return FMath::Max(0.f, FrozenPhaseRemaining);
	}
	if (PhaseEndServerTime <= 0.0)
	{
		return FMath::Max(0.f, FrozenPhaseRemaining);
	}
	return FMath::Max(0.f, static_cast<float>(PhaseEndServerTime - GetServerWorldTimeSeconds()));
}

void AGS_IslandState::SetPhaseTimeRemaining(float NewRemainingSeconds)
{
	if (!HasAuthority())
	{
		return;
	}
	const float Clamped = FMath::Max(0.f, NewRemainingSeconds);
	FrozenPhaseRemaining = Clamped;
	PhaseEndServerTime = GetServerWorldTimeSeconds() + static_cast<double>(Clamped);
}

void AGS_IslandState::SetPhaseTimerFrozen(bool bFreeze)
{
	if (!HasAuthority() || bPhaseTimerFrozen == bFreeze || (!bFreeze && IsPreGame())) // G-170: only the start of the game lets it run
	{
		return;
	}
	if (bFreeze)
	{
		FrozenPhaseRemaining = GetPhaseTimeRemaining();
		bPhaseTimerFrozen = true;
	}
	else
	{
		PhaseEndServerTime = GetServerWorldTimeSeconds() + static_cast<double>(FMath::Max(0.f, FrozenPhaseRemaining));
		bPhaseTimerFrozen = false;
	}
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
	OnRocketProgressUpdated.Broadcast(RocketPartsBuilt, RocketProgressPercent);
}

bool AGS_IslandState::RaisePeakPlayers(int32 Players)
{
	const int32 Wanted = FMath::Min(Players, URocketYardScalingLibrary::MaxPlayers);
	if (!HasAuthority() || Wanted <= PeakPlayers)
	{
		return false;
	}
	PeakPlayers = Wanted;
	OnRep_PeakPlayers();
	return true;
}

void AGS_IslandState::OnRep_PeakPlayers()
{
	OnRep_RocketProgress(); // the price of the next part is shown with it
}
