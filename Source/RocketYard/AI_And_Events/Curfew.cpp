#include "AI_And_Events/Curfew.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/GuardPosts.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

namespace CurfewLocal
{
	void Tell(const ACH_Prisoner* Prisoner, const FString& Message, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
		}
	}
}

URYCurfewSubsystem* URYCurfewSubsystem::Get(const UWorld* World)
{
	return World ? World->GetSubsystem<URYCurfewSubsystem>() : nullptr;
}

bool URYCurfewSubsystem::IsOut(const ACH_Prisoner* Prisoner)
{
	const UCOMP_PrisonerStash* Stash = IsValid(Prisoner) ? Prisoner->GetStashComponent() : nullptr;
	const ADormBridgeGate* Gate = Stash ? ADormBridgeGate::Find(Prisoner->GetWorld()) : nullptr;
	if (!Gate || Stash->bIsInSolitaryCell || !Prisoner->GetController() || Prisoner->IsAdminSpectating() || Prisoner->HasAdminCheat(EAdminCheat::Unseen)
		|| Prisoner->HasAdminCheat(EAdminCheat::TaserImmunity))
	{
		return false;
	}
	for (TActorIterator<ARocketSiteBase> It(Prisoner->GetWorld()); It; ++It)
	{
		if (It->bHasLaunched)
		{
			return false; // it is over
		}
	}
	const FVector At = Prisoner->GetActorLocation();
	return !AGM_PrisonIsland::IsOnDormIsland(At) || !Gate->IsInside(At);
}

bool URYCurfewSubsystem::IsAnyoneOut(const UWorld* World)
{
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		if (IsOut(*It))
		{
			return true;
		}
	}
	return false;
}

bool URYCurfewSubsystem::IsLate(const ACH_Prisoner* Prisoner) const
{
	const double* Until = Back.Find(Prisoner);
	return (SecondsLeft > 0.f && Late.Contains(Prisoner)) || (Until && *Until > GetWorld()->GetTimeSeconds() && !IsOut(Prisoner));
}

void URYCurfewSubsystem::Begin()
{
	Back.Reset();
	Late.Reset();
	SecondsLeft = FMath::Max(1.f, FGuardHuntRow::Get().CurfewSeconds);
	LastSecond = 0;
	SendTimer = 0.f;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (IsOut(*It))
		{
			Late.Add(*It);
			CurfewLocal::Tell(*It, FString::Printf(TEXT("Gece oldu! %d saniye içinde koğuş adasına geç, yoksa gardiyan seni yakalar."), FMath::RoundToInt(SecondsLeft)), ENotifySeverity::Danger);
		}
	}
	bRunning = Late.Num() > 0;
	if (!bRunning)
	{
		Finish();
	}
}

void URYCurfewSubsystem::Finish()
{
	bRunning = false;
	Late.Reset();
	SecondsLeft = 0.f;
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	ADormBridgeGate* Gate = ADormBridgeGate::Find(GetWorld());
	if (Gate && GS && GS->CurrentPhase == EDayPhase::Night)
	{
		Gate->SetGateLocked(true);
	}
}

void URYCurfewSubsystem::Tick(float DeltaSeconds)
{
	const UWorld* World = GetWorld();
	if (Taken.Num() > 0 && World && (TakenTimer -= DeltaSeconds) <= 0.f)
	{
		for (const TWeakObjectPtr<ACH_Prisoner>& Who : Taken)
		{
			AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>();
			if (Who.IsValid() && GM && !Who->GetStashComponent()->bIsInSolitaryCell)
			{
				UE_LOG(LogTemp, Log, TEXT("[G-346] %s was still not in his cell, at %s"), *Who->GetName(), *Who->GetActorLocation().ToCompactString());
				Who->LeaveSeat(); // whatever kept him there
				GM->SendToSolitary(Who.Get());
			}
		}
		Taken.Reset();
	}
	if (!bRunning || !World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	if (!GS || GS->CurrentPhase != EDayPhase::Night)
	{
		bRunning = false;
		Late.Reset();
		return;
	}
	if (GS->bPhaseTimerFrozen)
	{
		return;
	}
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It) // whoever walks out through the open gate meanwhile is out too
	{
		if (IsOut(*It))
		{
			Late.AddUnique(*It);
		}
	}
	Late.RemoveAll([this](const TWeakObjectPtr<ACH_Prisoner>& Who)
	{
		if (IsOut(Who.Get()))
		{
			return false;
		}
		if (Who.IsValid() && !Who->GetStashComponent()->bIsInSolitaryCell)
		{
			CurfewLocal::Tell(Who.Get(), TEXT("Yetiştin! Şimdi koğuşuna gir."), ENotifySeverity::Success);
			Back.Add(Who.Get(), GetWorld()->GetTimeSeconds() + FGuardHuntRow::Get().WalkHomeSeconds);
		}
		return true;
	});
	SecondsLeft -= DeltaSeconds;
	if (Late.Num() == 0 || SecondsLeft <= 0.f)
	{
		SeizeAll();
		Finish();
		return;
	}
	const int32 Second = FMath::CeilToInt(SecondsLeft);
	if (Second != LastSecond)
	{
		LastSecond = Second;
		const FText Label = FText::FromString(FString::Printf(TEXT("KOĞUŞ ADASINA DÖN: %d"), Second));
		for (const TWeakObjectPtr<ACH_Prisoner>& Who : Late)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who->GetController()))
			{
				PC->Client_ShowWorkProgress(Label, SecondsLeft / FMath::Max(1.f, FGuardHuntRow::Get().CurfewSeconds));
			}
		}
	}
	SendTimer -= DeltaSeconds;
	if (SendTimer <= 0.f)
	{
		SendTimer = 2.f;
		Send();
	}
}

void URYCurfewSubsystem::Send()
{
	// Meanwhile the ones who are near run to them
	TArray<AAI_GuardPatrol*> Sent;
	for (const TWeakObjectPtr<ACH_Prisoner>& Who : Late)
	{
		if (AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindSeizer(Who.Get(), Sent, false))
		{
			Sent.Add(Guard);
			Guard->DriveHome(Who.Get());
		}
	}
}

void URYCurfewSubsystem::SeizeAll()
{
	TArray<AAI_GuardPatrol*> Sent;
	Taken = Late;
	TakenTimer = FGuardHuntRow::Get().SeizeSeconds + 7.f;
	for (const TWeakObjectPtr<ACH_Prisoner>& Who : Late)
	{
		ACH_Prisoner* Prisoner = Who.Get();
		if (!Prisoner)
		{
			continue;
		}
		CurfewLocal::Tell(Prisoner, TEXT("Süre doldu! Gardiyan seni almaya geldi."), ENotifySeverity::Danger);
		AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindSeizer(Prisoner, Sent, true);
		if (Guard)
		{
			Sent.Add(Guard);
			Guard->Seize(Prisoner);
		}
		else
		{
			AAI_GuardPatrol::TakeAway(Prisoner); // more of them than guards
		}
	}
}
