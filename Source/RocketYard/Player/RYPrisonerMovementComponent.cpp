#include "Player/RYPrisonerMovementComponent.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/Character.h"
#include "GameFramework/PhysicsVolume.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Escape/RocketChair.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "Player/COMP_Stamina.h"
#include "Animation/RYRagdoll.h"

const FName URYPrisonerMovementComponent::LadderTag(TEXT("Ladder"));

URYPrisonerMovementComponent::URYPrisonerMovementComponent()
{
	NavAgentProps.bCanSwim = true;
	MaxSwimSpeed = 300.f;
	// Floats with about 70% of the body under water: the head and the camera stay above the surface
	Buoyancy = 1.42f;
	BrakingDecelerationSwimming = 600.f;
}

float URYPrisonerMovementComponent::ImmersionDepth() const
{
	const APhysicsVolume* Volume = GetPhysicsVolume();
	if (!CharacterOwner || !UpdatedComponent || !Volume || !Volume->bWaterVolume)
	{
		return 0.f;
	}
	const float HalfHeight = CharacterOwner->GetSimpleCollisionHalfHeight();
	const FVector Center = UpdatedComponent->GetComponentLocation();
	float SurfaceZ = 0.f;
	if (HalfHeight <= 0.f || !USeaWaterLibrary::GetWaterSurfaceAt(this, Center, SurfaceZ))
	{
		return 1.f;
	}
	return FMath::Clamp((SurfaceZ - (Center.Z - HalfHeight)) / (2.f * HalfHeight), 0.f, 1.f);
}

float URYPrisonerMovementComponent::GetMaxSpeed() const
{
	const float Base = Super::GetMaxSpeed();
	if (IsSwimming())
	{
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(CharacterOwner);
		if (Prisoner && Prisoner->IsStaminaExhausted())
		{
			return Base * ExhaustedSwimSpeedScale;
		}
	}
	else if (MovementMode == MOVE_Walking || MovementMode == MOVE_Falling)
	{
		if (MovementMode == MOVE_Walking && CurrentFloor.bBlockingHit)
		{
			// The floor is found by the same moves on the server and the owning client
			const UPrimitiveComponent* Floor = CurrentFloor.HitResult.GetComponent();
			if (Floor && Floor->ComponentHasTag(LadderTag))
			{
				return FMath::Min(Base, LadderSpeed);
			}
		}
		// G-43: cave gas makes the body quick or heavy
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(CharacterOwner);
		const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		// G-45: the hopper of the mine cart is heavy
		const ACaveHopper* Hopper = Prisoner ? Cast<ACaveHopper>(Prisoner->GetCarriedActor()) : nullptr;
		return Base * (Stash ? Stash->BodyPace : 1.f) * (Hopper ? Hopper->CarryPace() : 1.f) * ACaveOddity::PaceOf(Prisoner) // G-52: heavy finds
			* ARocketChair::PaceOf(Prisoner); // G-53
	}
	return Base;
}

bool URYPrisonerMovementComponent::CanAttemptJump() const
{
	if (IsSwimming())
	{
		return IsJumpAllowed() && ImmersionDepth() <= MaxImmersionToJumpOut;
	}
	return Super::CanAttemptJump();
}

bool URYPrisonerMovementComponent::DoJump(bool bReplayingMoves, float DeltaTime)
{
	const bool bFromWater = IsSwimming();
	if (!Super::DoJump(bReplayingMoves, DeltaTime))
	{
		return false;
	}
	if (bFromWater)
	{
		Velocity.Z = FMath::Max<FVector::FReal>(Velocity.Z, WaterJumpZVelocity);
		if (!IsFalling())
		{
			SetMovementMode(MOVE_Falling);
		}
		TimeSinceWaterJump = 0.f;
	}
	return true;
}

void URYPrisonerMovementComponent::SmoothCorrection(const FVector& OldLocation, const FQuat& OldRotation, const FVector& NewLocation, const FQuat& NewRotation)
{
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(CharacterOwner); Prisoner && Prisoner->IsSeated())
	{
		return; // the prisoner puts his capsule back on the seat himself (ACH_Prisoner::Tick)
	}
	Super::SmoothCorrection(OldLocation, OldRotation, NewLocation, NewRotation);
}

void URYPrisonerMovementComponent::EndGlide()
{
	USkeletalMeshComponent* Body = CharacterOwner ? CharacterOwner->GetMesh() : nullptr;
	if (!Body || RYRagdoll::IsActive(CharacterOwner))
	{
		return; // a limp body lies where it fell
	}
	if (HasPredictionData_Client())
	{
		FNetworkPredictionData_Client_Character* Data = GetPredictionData_Client_Character();
		Data->OriginalMeshTranslationOffset = Data->MeshTranslationOffset = FVector::ZeroVector;
		if (NetworkSmoothingMode != ENetworkSmoothingMode::Linear) // there these are the capsule's own turn in the world
		{
			Data->OriginalMeshRotationOffset = Data->MeshRotationOffset = Data->MeshRotationTarget = FQuat::Identity;
		}
	}
	bNetworkSmoothingComplete = true;
	Body->SetRelativeLocationAndRotation(CharacterOwner->GetBaseTranslationOffset(), CharacterOwner->GetBaseRotationOffset());
}

void URYPrisonerMovementComponent::OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity)
{
	Super::OnMovementUpdated(DeltaSeconds, OldLocation, OldVelocity);
	TimeSinceWaterJump += DeltaSeconds;

	// Fell back into the water without leaving it (a short jump out that did not reach the edge): swim again
	const APhysicsVolume* Volume = GetPhysicsVolume();
	if (IsFalling() && Volume && Volume->bWaterVolume && TimeSinceWaterJump > 0.6f && Velocity.Z <= 0.f && CanEverSwim())
	{
		SetMovementMode(MOVE_Swimming);
	}
}
