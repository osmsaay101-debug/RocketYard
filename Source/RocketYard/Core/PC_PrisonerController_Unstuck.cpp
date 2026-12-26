// Rocket Yard - G-175: "Sıkıştım" in the pause menu. Whoever is wedged somewhere stands still for a few seconds and the server puts him on free
// ground beside it. It must never pay off: not with a guard after him, not out of the cell, and he stays on his side of the bridge gate and in the
// mine; what he carries stays where he was. The numbers are in DT_IslandSafety.
#include "Core/PC_PrisonerController.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Environment/IslandSafety.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "TimerManager.h"
#include "WorkStations/DailyCave.h"

FText APC_PrisonerController::GetUnstuckRefusal() const
{
	const ACH_Prisoner* Who = Cast<ACH_Prisoner>(GetPawn());
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	const TCHAR* Why = nullptr;
	if (!Who || !Who->GetStashComponent() || (GS && GS->bMatchLost) || Who->IsAdminFlying())
	{
		Why = TEXT("Şu an olmaz.");
	}
	else if (Who->GetStashComponent()->bIsInSolitaryCell)
	{
		Why = TEXT("Hücredeyken olmaz.");
	}
	else if (Who->IsTased() || Who->IsArrestPending() || Who->IsGettingUp() || Who->IsFlung() || Who->IsHandsUp())
	{
		Why = TEXT("Önce kendine gel.");
	}
	else if (AAI_GuardPatrol::IsAnyoneAfter(Who))
	{
		Why = TEXT("Gardiyan peşindeyken olmaz.");
	}
	return Why ? FText::FromString(Why) : FText::GetEmpty();
}

void APC_PrisonerController::Server_Unstuck_Implementation()
{
	if (GetWorldTimerManager().IsTimerActive(UnstuckTimer))
	{
		return; // already on it
	}
	const float Wait = GetUnstuckWait();
	const FText Refusal = GetUnstuckRefusal();
	if (Wait > 0.f || !Refusal.IsEmpty())
	{
		Client_UnstuckWait(Wait);
		Client_ShowStatusMessage(Wait > 0.f ? FText::FromString(FString::Printf(TEXT("Biraz bekle: %d sn."), FMath::CeilToInt32(Wait))) : Refusal, ENotifySeverity::Warning);
		return;
	}
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	StuckAt = GetPawn()->GetActorLocation();
	Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("%d saniye yerinde kal."), FMath::CeilToInt32(Rules.UnstuckWait))));
	GetWorldTimerManager().SetTimer(UnstuckTimer, this, &APC_PrisonerController::FinishUnstuck, FMath::Max(0.1f, Rules.UnstuckWait), false);
}

void APC_PrisonerController::FinishUnstuck()
{
	const FIslandSafetyRow& Rules = FIslandSafetyRow::Get();
	const FText Refusal = GetUnstuckRefusal();
	if (!Refusal.IsEmpty())
	{
		Client_ShowStatusMessage(Refusal, ENotifySeverity::Warning);
		return;
	}
	ACH_Prisoner* Who = CastChecked<ACH_Prisoner>(GetPawn());
	if (!Who->IsSeated() && FVector::Dist2D(Who->GetActorLocation(), StuckAt) > Rules.UnstuckLeave)
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Yerinde kalmadın.")), ENotifySeverity::Warning);
		return;
	}
	const FVector From = Who->GetActorLocation();
	const FVector To = FindUnstuckPlace(*Who);
	Who->LeaveSeat();
	Who->GetCarryComponent()->EmptyHands();
	Who->GetCharacterMovement()->StopMovementImmediately();
	Who->TeleportTo(To, FRotator(0.f, Who->GetActorRotation().Yaw, 0.f), false, true);
	NextUnstuckAt = GetWorld()->GetTimeSeconds() + Rules.UnstuckEvery;
	Client_UnstuckWait(Rules.UnstuckEvery);
	UE_LOG(LogTemp, Log, TEXT("RY unstuck: %s from %s to %s"), *GetNameSafe(PlayerState), *From.ToCompactString(), *To.ToCompactString());
}

FVector APC_PrisonerController::FindUnstuckPlace(const ACH_Prisoner& Who) const
{
	const UWorld* World = GetWorld();
	const FVector At = Who.GetActorLocation();
	if (const ADailyCave* Cave = ADailyCave::Get(World); Cave && Cave->IsInCave(At, false))
	{
		return Cave->GetHallWakeLocation();
	}
	const ADormBridgeGate* Gate = ADormBridgeGate::Find(World);
	const URYIslandSafety* Safety = URYIslandSafety::Get(World);
	FVector Feet;
	if (Gate && !Gate->IsInside(At) && Safety && Safety->FindGroundNear(At, Feet, FIslandSafetyRow::Get().UnstuckAway) && !Gate->IsInside(Feet))
	{
		return Feet + FVector(0.0, 0.0, Who.GetSimpleCollisionHalfHeight() + 2.0);
	}
	const AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>();
	return GM ? GM->GetDormWakeLocation() : At;
}

void APC_PrisonerController::Client_UnstuckWait_Implementation(float Seconds)
{
	NextUnstuckAt = GetWorld()->GetTimeSeconds() + Seconds;
}

float APC_PrisonerController::GetUnstuckWait() const
{
	return FMath::Max(0.f, static_cast<float>(NextUnstuckAt - GetWorld()->GetTimeSeconds()));
}
