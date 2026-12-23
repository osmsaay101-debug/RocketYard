#include "Player/COMP_PrisonerCarry.h"

#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Escape/RocketChair.h"
#include "Net/UnrealNetwork.h"
#include "Props/SportsBall.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FarmCropPlot.h"

UCOMP_PrisonerCarry::UCOMP_PrisonerCarry()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while something is carried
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
	RefreshCarryPoint();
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
	RefreshCarryPoint();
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
	RefreshCarryPoint();
}

// ---------------------------------------------------------------------------------------------------------------------
// G-61: in the hands of the body

bool UCOMP_PrisonerCarry::IsShownOnBody() const
{
	const ACH_Prisoner* P = Prisoner();
	return P && P->GetMesh() && (!P->IsLocallyControlled() || P->IsThirdPerson());
}

FTransform UCOMP_PrisonerCarry::HoldInBodyHands(const FVector& Half)
{
	const ACH_Prisoner* P = Prisoner();
	const FTransform& Body = P->GetMesh()->GetComponentTransform();
	const FQuat Yaw = FRotator(0.f, P->GetActorRotation().Yaw, 0.f).Quaternion();
	const FVector Forward = Body.InverseTransformVectorNoScale(Yaw.GetForwardVector()), Right = Body.InverseTransformVectorNoScale(Yaw.GetRightVector()), Up = Body.InverseTransformVectorNoScale(FVector::UpVector);
	FVector Palms = Forward * 47.0 + Up * 82.0; // until the body has been drawn once
	if (const URYCharacterAnimInstance* Anim = Cast<URYCharacterAnimInstance>(P->GetMesh()->GetAnimInstance()))
	{
		if (const FVector* Shown = Anim->GetCarryPalms())
		{
			Palms = *Shown;
		}
	}
	// Before the belly, between the palms; what is too wide for that lies on the hands, a little lower
	const double Ahead = FMath::Max(Palms | Forward, BellyFront + Half.X);
	const double Height = (Palms | Up) + (Half.Y <= WidestClasp ? 0.39 * Half.Z : Half.Z - 8.0);
	HoldHalf = Half;
	HoldMiddle = Forward * Ahead + Right * ((Palms | Right) * 0.5) + Up * Height;
	HoldFrame = GFrameCounter + 1;
	return FTransform(Yaw, Body.TransformPosition(HoldMiddle));
}

void UCOMP_PrisonerCarry::HoldInBodyHandsAt(const FVector& Half, const FVector& Middle)
{
	HoldHalf = Half;
	HoldMiddle = Prisoner()->GetMesh()->GetComponentTransform().InverseTransformPosition(Middle);
	HoldFrame = GFrameCounter + 1;
}

void UCOMP_PrisonerCarry::HoldMeshInBodyHands(const UStaticMeshComponent* Mesh)
{
	if (!Mesh || !Mesh->GetStaticMesh() || !IsShownOnBody())
	{
		return;
	}
	const FTransform Facing(FRotator(0.f, Prisoner()->GetActorRotation().Yaw, 0.f), Prisoner()->GetActorLocation());
	const FBox Box = Mesh->GetStaticMesh()->GetBoundingBox().TransformBy(Mesh->GetComponentTransform().GetRelativeTransform(Facing));
	HoldInBodyHandsAt(Box.GetExtent(), Facing.TransformPosition(Box.GetCenter()));
}

bool UCOMP_PrisonerCarry::FillBodyHold(FRYAnimInputs& Out) const
{
	if (HoldFrame == 0 || GFrameCounter > HoldFrame || HoldMiddle.ContainsNaN() || !IsShownOnBody())
	{
		return false;
	}
	const FTransform& Body = Prisoner()->GetMesh()->GetComponentTransform();
	const FQuat Yaw = FRotator(0.f, Prisoner()->GetActorRotation().Yaw, 0.f).Quaternion();
	const FVector Forward = Body.InverseTransformVectorNoScale(Yaw.GetForwardVector()), Right = Body.InverseTransformVectorNoScale(Yaw.GetRightVector()), Up = Body.InverseTransformVectorNoScale(FVector::UpVector);
	const double Ahead = HoldMiddle | Forward, Aside = HoldMiddle | Right, Height = HoldMiddle | Up;
	if (Ahead < 10.0)
	{
		return false; // beside or behind him (the other end of something two carry)
	}
	const bool bClasp = HoldHalf.Y <= WidestClasp;
	for (int32 H = 0; H < 2; ++H)
	{
		const double S = H == 0 ? -1.0 : 1.0; // left, right
		// As in the prisoner's own view (URYFirstPersonHands::BetweenGoal)
		const double X = FMath::Max(Ahead - HoldHalf.X + 4.0, FMath::Min(Ahead - (bClasp ? 0.1 : 0.35) * HoldHalf.X, static_cast<double>(PalmReach)));
		const double Y = Aside + S * (bClasp ? 0.92 * FMath::Max(4.0, HoldHalf.Y) : WidestClasp * 0.85);
		const double Z = Height - (bClasp ? 0.39 : 1.0) * HoldHalf.Z;
		Out.HoldAt[H] = Forward * X + Right * Y + Up * Z;
		Out.HoldPalm[H] = (bClasp ? Right * (-S * 0.92) + Up * 0.39 : Right * (-S * 0.25) + Up * 0.97).GetSafeNormal();
		Out.HoldFingers[H] = (bClasp ? Forward * 0.93 + Up * 0.36 : Forward * 0.98 - Right * (S * 0.15) + Up * 0.1).GetSafeNormal();
	}
	Out.bHold = true;
	return true;
}

void UCOMP_PrisonerCarry::RefreshCarryPoint()
{
	const AActor* Thing = CarriedActor.Get();
	const bool bFollows = Thing && !Thing->IsA<ASportsBall>() && !Thing->IsA<ACaveOddity>() && !Thing->IsA<ARocketChair>() && !Thing->IsA<ACaveHopper>();
	SetComponentTickEnabled(bFollows);
	if (!bFollows && bCarryPointMoved)
	{
		bCarryPointMoved = false;
		Prisoner()->CarryAttachPoint->SetRelativeLocationAndRotation(CarryPointRest, FRotator::ZeroRotator);
	}
}

void UCOMP_PrisonerCarry::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	USceneComponent* Point = Prisoner()->CarryAttachPoint;
	AActor* Thing = CarriedActor.Get();
	if (!IsValid(Thing) || !Point)
	{
		return;
	}
	if (!IsShownOnBody())
	{
		if (bCarryPointMoved)
		{
			bCarryPointMoved = false;
			Point->SetRelativeLocationAndRotation(CarryPointRest, FRotator::ZeroRotator);
		}
		return;
	}
	if (!bCarryPointMoved)
	{
		bCarryPointMoved = true;
		CarryPointRest = Point->GetRelativeLocation();
	}
	if (MeasuredActor.Get() != Thing)
	{
		MeasuredActor = Thing;
		MeasuredBox = Thing->CalculateComponentsBoundingBoxInLocalSpace(true);
		MeasuredBox = MeasuredBox.IsValid ? MeasuredBox.TransformBy(FTransform(FQuat::Identity, FVector::ZeroVector, Thing->GetActorScale3D())) : FBox(FVector(-10.0), FVector(10.0));
	}
	const FTransform Hands = HoldInBodyHands(MeasuredBox.GetExtent());
	Point->SetWorldLocationAndRotation(Hands.TransformPosition(-MeasuredBox.GetCenter()), Hands.GetRotation());
}
