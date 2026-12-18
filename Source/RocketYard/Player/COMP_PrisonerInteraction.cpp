#include "Player/COMP_PrisonerInteraction.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Core/InteractableInterface.h"
#include "Core/PC_PrisonerController.h"
#include "Tactile/RYTactileComponent.h"
#include "Engine/World.h"
#include "UObject/ConstructorHelpers.h"

UCOMP_PrisonerInteraction::UCOMP_PrisonerInteraction()
{
	SetIsReplicatedByDefault(true);
	static ConstructorHelpers::FObjectFinder<UAnimSequence> ShoveFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Shove.Anim_Prisoner_V3_Shove"));
	if (ShoveFinder.Succeeded()) { ShoveAnim = ShoveFinder.Object; }
}

ACH_Prisoner* UCOMP_PrisonerInteraction::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_PrisonerInteraction::HandleInteract()
{
	if (Prisoner()->IsAdminSpectating() || Prisoner()->bIsTased)
	{
		return;
	}
	if (Prisoner()->GetHeldFloppingFish() != nullptr)
	{
		Prisoner()->GetToolsComponent()->Server_SlapHeldFish();
		return;
	}
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->GetActiveStation())
	{
		Tactile->LocalRequestEnd(); // G-15: [E] while working steps back from the station
		return;
	}
	Server_TryInteract();
}

void UCOMP_PrisonerInteraction::HandleShove()
{
	if (Prisoner()->IsAdminSpectating() || Prisoner()->bIsTased)
	{
		return;
	}
	Server_MeleeShove();
}

void UCOMP_PrisonerInteraction::Multicast_PlayShoveAnim_Implementation()
{
	Prisoner()->PlayOneShot(ShoveAnim);
}

void UCOMP_PrisonerInteraction::GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const
{
	OutStart = Prisoner()->FirstPersonCamera ? Prisoner()->FirstPersonCamera->GetComponentLocation() : Prisoner()->GetPawnViewLocation();
	const FVector AimDir = Prisoner()->Controller ? Prisoner()->GetControlRotation().Vector() : Prisoner()->GetBaseAimRotation().Vector();
	OutEnd = OutStart + (AimDir * InteractRange);
}

void UCOMP_PrisonerInteraction::Server_TryInteract_Implementation()
{
	if (!Prisoner()->FirstPersonCamera || Prisoner()->bIsTased)
	{
		return;
	}

	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	GetInteractionTrace(Start, End);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner());

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = HitResult.GetActor();
		// G-21: a seated prisoner only reaches what his seat belongs to (the table to get up, the rocket's seat spot)
		const USceneComponent* Seat = Prisoner()->IsSeated() ? Prisoner()->SeatState.Seat.Get() : nullptr;
		const AActor* SeatOwner = Seat ? Seat->GetOwner() : nullptr;
		if (Seat && (!HitActor || (HitActor != SeatOwner && HitActor->GetOwner() != SeatOwner)))
		{
			return;
		}
		if (HitActor && HitActor->Implements<UInteractableInterface>())
		{
			IInteractableInterface::Execute_Interact(HitActor, Prisoner()->GetController());
		}
	}
}

void UCOMP_PrisonerInteraction::Server_MeleeShove_Implementation()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!Prisoner()->FirstPersonCamera || Prisoner()->bIsTased || Prisoner()->IsSeated() || Now < NextShoveTime)
	{
		return; // G-21: no shoving from a seat
	}
	NextShoveTime = Now + 0.9;
	Multicast_PlayShoveAnim();

	const FVector Start = Prisoner()->FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (Prisoner()->GetControlRotation().Vector() * ShoveRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner());

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Pawn, Params))
	{
		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitResult.GetActor()))
		{
			Guard->ProvokeByPrisoner(Prisoner());
		}
		else if (ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(HitResult.GetActor()))
		{
			// F2-10: Never shove or steal cash from a tased / getting-up prisoner on the ground.
			if (TargetPrisoner->IsTased() || TargetPrisoner->IsGettingUp())
			{
				return;
			}
			TargetPrisoner->LaunchCharacter(Prisoner()->GetActorForwardVector() * 520.f + FVector(0.f, 0.f, 190.f), true, true);
			if (UCOMP_PrisonerStash* TargetStash = TargetPrisoner->GetStashComponent())
			{
				const FVector DropLoc = TargetPrisoner->GetActorLocation() + TargetPrisoner->GetActorForwardVector() * 60.f;
				const int32 Dropped = TargetStash->DropPersonalCash(0.35f, DropLoc);
				if (Dropped > 0)
				{
					if (APC_PrisonerController* TargetPC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
					{
						TargetPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri sana vurdu! Cebinden para düştü!")), ENotifySeverity::Danger);
					}
					if (APC_PrisonerController* MyPC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
					{
						MyPC->Client_ShowStatusMessage(FText::FromString(TEXT("Darbe! Rakibin cebinden para düştü!")), ENotifySeverity::Success);
					}
				}
			}
		}
	}
}
