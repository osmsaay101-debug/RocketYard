#include "Player/COMP_Stamina.h"
#include "Player/CH_Prisoner.h"
#include "Core/RYEconomy.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/CharacterMovementComponent.h"

UCOMP_Stamina::UCOMP_Stamina()
{
	PrimaryComponentTick.bCanEverTick = true;
	SetIsReplicatedByDefault(true);
}

void UCOMP_Stamina::BeginPlay()
{
	Super::BeginPlay();

	if (GetOwner() && GetOwner()->HasAuthority()) // G-316: a guest keeps what the server sent before BeginPlay
	{
		CurrentStamina = MaxStamina;
		bStaminaExhausted = false;
	}
	RegenDelayTimer = 0.f;
	SyncOwnerMirror();
}

void UCOMP_Stamina::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME_CONDITION(UCOMP_Stamina, CurrentStamina, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_Stamina, bStaminaExhausted, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_Stamina, MaxStamina, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(UCOMP_Stamina, BoostUntil, COND_OwnerOnly);
}

void UCOMP_Stamina::SetMaxStaminaScale(float Scale)
{
	if (!GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	if (BaseMaxStamina <= 0.f)
	{
		BaseMaxStamina = MaxStamina;
	}
	MaxStamina = BaseMaxStamina * FMath::Clamp(Scale, 0.1f, 1.f);
	CurrentStamina = FMath::Min(CurrentStamina, MaxStamina);
}

float UCOMP_Stamina::Costs(float Price)
{
	return Price * FMath::Max(0.f, FRYEconomyRow::Get().EnergyUse);
}

ACH_Prisoner* UCOMP_Stamina::GetPrisonerOwner() const
{
	return Cast<ACH_Prisoner>(GetOwner());
}

bool UCOMP_Stamina::HasInfiniteStamina() const
{
	const ACH_Prisoner* Prisoner = GetPrisonerOwner();
	return Prisoner && Prisoner->HasAdminCheat(EAdminCheat::InfiniteStamina);
}

void UCOMP_Stamina::SyncOwnerMirror() const
{
	if (ACH_Prisoner* Prisoner = GetPrisonerOwner())
	{
		Prisoner->SyncStaminaMirror(CurrentStamina, bStaminaExhausted);
	}
}

void UCOMP_Stamina::OnRep_StaminaState()
{
	SyncOwnerMirror();
	if (ACH_Prisoner* Prisoner = GetPrisonerOwner())
	{
		if (bStaminaExhausted)
		{
			Prisoner->SetMoveSpeed(false);
		}
	}
}

void UCOMP_Stamina::SetWantsToSprint(bool bNewWantsToSprint)
{
	bWantsToSprint = bNewWantsToSprint;
}

bool UCOMP_Stamina::CanStartSprint() const
{
	if (HasInfiniteStamina())
	{
		return true;
	}
	return !bStaminaExhausted && CurrentStamina > MinSprintStartStamina;
}

bool UCOMP_Stamina::CanJump() const
{
	if (HasInfiniteStamina())
	{
		return true;
	}
	if (!bStaminaExhausted)
	{
		return CurrentStamina > 0.f;
	}
	// G-174: being out of breath ends at 20 %, and with [Shift] held the next run used that up at once: Space stayed dead for most of the
	// time. A guest's energy is foreseen on his machine, so the server lets him have a little less
	const ACH_Prisoner* Prisoner = GetPrisonerOwner();
	const float Slack = Prisoner && Prisoner->HasAuthority() && !Prisoner->IsLocallyControlled() ? 2.f : 0.f;
	return CurrentStamina > 0.f && CurrentStamina >= Costs(JumpCost) - Slack;
}

bool UCOMP_Stamina::CanSwing() const
{
	if (HasInfiniteStamina())
	{
		return true;
	}
	return !bStaminaExhausted && CurrentStamina > 0.f;
}

bool UCOMP_Stamina::TryConsumeJump()
{
	if (!CanJump())
	{
		return false;
	}

	if (!HasInfiniteStamina())
	{
		CurrentStamina = FMath::Max(0.f, CurrentStamina - Costs(JumpCost));
		RegenDelayTimer = ActionRegenDelay;
		if (CurrentStamina <= 0.f)
		{
			bStaminaExhausted = true;
			if (ACH_Prisoner* Prisoner = GetPrisonerOwner())
			{
				Prisoner->SetMoveSpeed(false);
			}
		}
		SyncOwnerMirror();
	}
	return true;
}

bool UCOMP_Stamina::TryConsumeSwing()
{
	if (!CanSwing())
	{
		return false;
	}

	if (!HasInfiniteStamina())
	{
		CurrentStamina = FMath::Max(0.f, CurrentStamina - Costs(SwingCost));
		RegenDelayTimer = ActionRegenDelay;
		if (CurrentStamina <= 0.f)
		{
			bStaminaExhausted = true;
			if (ACH_Prisoner* Prisoner = GetPrisonerOwner())
			{
				Prisoner->SetMoveSpeed(false);
			}
		}
		SyncOwnerMirror();
	}
	return true;
}

bool UCOMP_Stamina::TryConsumeKick()
{
	if (!CanKick())
	{
		return false;
	}
	DrainStamina(KickCost);
	return true;
}

bool UCOMP_Stamina::TryExert(float Cost)
{
	if (!CanSwing())
	{
		return false;
	}
	DrainStamina(Cost);
	return true;
}

float UCOMP_Stamina::DrainStamina(float Amount)
{
	if (Amount <= 0.f || HasInfiniteStamina())
	{
		return 0.f;
	}
	const float Taken = FMath::Min(CurrentStamina, Costs(Amount));
	CurrentStamina -= Taken;
	RegenDelayTimer = ActionRegenDelay;
	if (CurrentStamina <= 0.f)
	{
		bStaminaExhausted = true;
		if (ACH_Prisoner* Prisoner = GetPrisonerOwner())
		{
			Prisoner->SetMoveSpeed(false);
		}
	}
	SyncOwnerMirror();
	return Taken;
}

void UCOMP_Stamina::RefillFull()
{
	CurrentStamina = MaxStamina;
	bStaminaExhausted = false;
	RegenDelayTimer = 0.f;
	SyncOwnerMirror();
}

void UCOMP_Stamina::AddStamina(float Amount)
{
	if (Amount <= 0.f || !GetOwner() || !GetOwner()->HasAuthority())
	{
		return;
	}
	CurrentStamina = FMath::Min(MaxStamina, CurrentStamina + Amount);
	if (CurrentStamina >= MaxStamina * ExhaustionRecoveryFraction)
	{
		bStaminaExhausted = false;
	}
	SyncOwnerMirror();
}

namespace StaminaLocal
{
	double ServerNow(const UWorld* World)
	{
		const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
		return GS ? GS->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
	}
}

void UCOMP_Stamina::StartBoost(float Seconds)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		BoostUntil = StaminaLocal::ServerNow(GetWorld()) + Seconds;
	}
}

bool UCOMP_Stamina::IsBoosted() const
{
	return BoostUntil > 0.0 && StaminaLocal::ServerNow(GetWorld()) < BoostUntil;
}

void UCOMP_Stamina::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	ACH_Prisoner* Prisoner = GetPrisonerOwner();
	if (!Prisoner)
	{
		return;
	}

	// Only simulate on the authoritative server and the owning client (prediction).
	if (!Prisoner->HasAuthority() && !Prisoner->IsLocallyControlled())
	{
		return;
	}

	const bool bBoosted = IsBoosted();
	if (bBoosted != bBoostApplied && !Prisoner->IsTased())
	{
		bBoostApplied = bBoosted;
		Prisoner->SetMoveSpeed(bWantsToSprint && !bStaminaExhausted);
	}

	if (HasInfiniteStamina())
	{
		CurrentStamina = MaxStamina;
		RegenDelayTimer = 0.f;
		if (bStaminaExhausted)
		{
			bStaminaExhausted = false;
			if (bWantsToSprint && !Prisoner->IsTased())
			{
				Prisoner->SetMoveSpeed(true);
			}
		}
		SyncOwnerMirror();
		return;
	}

	RegenDelayTimer = FMath::Max(0.f, RegenDelayTimer - DeltaTime);
	const float Speed2D = Prisoner->GetVelocity().Size2D();
	const UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement();
	const bool bSwimming = Move && Move->IsSwimming();
	const bool bActivelySprinting = !bSwimming && bWantsToSprint && !bStaminaExhausted && !Prisoner->IsTased() && Speed2D > 80.f;

	if (bSwimming)
	{
		// F4-07: swimming tires; nothing comes back until out of the water
		CurrentStamina = FMath::Max(0.f, CurrentStamina - Costs(Speed2D > 40.f ? SwimDrainRate : TreadWaterDrainRate) * DeltaTime);
		RegenDelayTimer = SprintRegenDelay;
		if (CurrentStamina <= 0.f && !bStaminaExhausted)
		{
			bStaminaExhausted = true;
			Prisoner->SetMoveSpeed(false);
		}
	}
	else if (bActivelySprinting)
	{
		// G-174: running never eats the last jump
		const float LastJump = FMath::Min(Costs(JumpCost), MaxStamina * ExhaustionRecoveryFraction * 0.5f);
		CurrentStamina = FMath::Max(FMath::Min(CurrentStamina, LastJump), CurrentStamina - Costs(SprintDrainRate) * DeltaTime);
		RegenDelayTimer = SprintRegenDelay;
		if (CurrentStamina <= LastJump)
		{
			bStaminaExhausted = true;
			Prisoner->SetMoveSpeed(false);
		}
	}
	else if (RegenDelayTimer <= 0.f)
	{
		const ERYSeatPose Rest = Prisoner->GetSeatPose();
		const float RestScale = Rest == ERYSeatPose::Bed ? BedRegenScale : Rest == ERYSeatPose::Toilet ? ToiletRegenScale : 1.f;
		CurrentStamina = FMath::Min(MaxStamina, CurrentStamina + RegenRate * RestScale * (bBoosted ? BoostRegenScale : 1.f) * DeltaTime);
		if (bStaminaExhausted && CurrentStamina >= MaxStamina * ExhaustionRecoveryFraction)
		{
			bStaminaExhausted = false;
			if (bWantsToSprint && !Prisoner->IsTased())
			{
				Prisoner->SetMoveSpeed(true);
			}
		}
	}

	SyncOwnerMirror();
}
