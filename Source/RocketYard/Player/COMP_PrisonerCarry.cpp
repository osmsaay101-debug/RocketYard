#include "Player/COMP_PrisonerCarry.h"

#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Components/PrimitiveComponent.h"
#include "Net/UnrealNetwork.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/FarmCropPlot.h"

UCOMP_PrisonerCarry::UCOMP_PrisonerCarry()
{
	SetIsReplicatedByDefault(true);
}

ACH_Prisoner* UCOMP_PrisonerCarry::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_PrisonerCarry::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PrisonerCarry, CarriedActor);
}

void UCOMP_PrisonerCarry::Server_AttachCarriedActor_Implementation(AActor* TargetActor)
{
	// F1-08: Server-authoritative validation: class whitelist, distance <= 250cm, and not already carried
	if (!TargetActor || TargetActor == Prisoner() || CarriedActor || !Prisoner()->CarryAttachPoint)
	{
		return;
	}

	if (TargetActor->GetAttachParentActor() != nullptr)
	{
		return;
	}

	const bool bAllowedCarryable =
		TargetActor->IsA<AItemPickupActor>()
		|| TargetActor->IsA<AHarvestBundlePickup>()
		|| TargetActor->IsA<ACaveAbsurdPropActor>()
		|| TargetActor->IsA<ACaughtSeaActor>()
		|| TargetActor->ActorHasTag(FName(TEXT("Carryable")));
	if (!bAllowedCarryable)
	{
		return;
	}

	if (FVector::DistSquared(Prisoner()->GetActorLocation(), TargetActor->GetActorLocation()) > FMath::Square(250.f))
	{
		return;
	}

	AttachCheckedActor(TargetActor);
}

void UCOMP_PrisonerCarry::AttachCheckedActor(AActor* TargetActor)
{
	if (!TargetActor || !GetOwner()->HasAuthority() || CarriedActor || TargetActor->GetAttachParentActor() || !Prisoner()->CarryAttachPoint)
	{
		return;
	}
	CarriedActor = TargetActor;
	// Movement replication stays on: for an attached root it sends the attachment, so every client sees the carry
	SetCarriedPhysics(TargetActor, true);
	TargetActor->AttachToComponent(Prisoner()->CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
}

void UCOMP_PrisonerCarry::SetCarriedPhysics(AActor* Actor, bool bCarried)
{
	static const FName SimulatedTag(TEXT("RY_SimulatesWhenDropped"));
	UPrimitiveComponent* Root = Actor ? Cast<UPrimitiveComponent>(Actor->GetRootComponent()) : nullptr;
	if (!Root)
	{
		return;
	}
	if (bCarried && Root->IsSimulatingPhysics())
	{
		Root->SetSimulatePhysics(false);
		Actor->Tags.AddUnique(SimulatedTag);
	}
	else if (!bCarried && Actor->Tags.Remove(SimulatedTag) > 0)
	{
		Root->SetSimulatePhysics(true);
		Root->WakeAllRigidBodies();
	}
}

void UCOMP_PrisonerCarry::OnRep_CarriedActor(AActor* PreviousCarried)
{
	if (PreviousCarried && PreviousCarried != CarriedActor)
	{
		if (PreviousCarried->GetAttachParentActor() == Prisoner())
		{
			PreviousCarried->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		}
		SetCarriedPhysics(PreviousCarried, false);
	}
	if (CarriedActor && Prisoner()->CarryAttachPoint)
	{
		SetCarriedPhysics(CarriedActor, true);
		CarriedActor->AttachToComponent(Prisoner()->CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	}
}

void UCOMP_PrisonerCarry::Server_DropCarriedActor_Implementation()
{
	if (!CarriedActor)
	{
		return;
	}

	AActor* Dropped = CarriedActor;
	CarriedActor = nullptr;
	Dropped->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Dropped->SetReplicateMovement(true);
	SetCarriedPhysics(Dropped, false);
}
