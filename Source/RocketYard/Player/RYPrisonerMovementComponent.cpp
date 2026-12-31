#include "Player/RYPrisonerMovementComponent.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/Character.h"
#include "GameFramework/PhysicsVolume.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/CornCart.h"
#include "Player/COMP_Stamina.h"
#include "Animation/RYRagdoll.h"

const FName URYPrisonerMovementComponent::LadderTag(TEXT("Ladder"));

URYPrisonerMovementComponent::URYPrisonerMovementComponent()
{
	NavAgentProps.bCanSwim = true;
	// G-280: a body with weight: a short push to full speed and a short stop, instead of on and off
	MaxAcceleration = 1700.f;
	BrakingDecelerationWalking = 1150.f;
	BrakingFrictionFactor = 1.f;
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
		return FMath::Min(ACornCart::SpeedCap(Prisoner), Base * (Stash ? Stash->BodyPace : 1.f) * (Hopper ? Hopper->CarryPace() : 1.f) * ACaveOddity::PaceOf(Prisoner) // G-52: heavy finds
			* ARocketChair::PaceOf(Prisoner) * ARocketCargo::PaceOf(Prisoner)); // G-53, G-218; G-362: with the corn cart
	}
	return Base;
}

bool URYPrisonerMovementComponent::CanAttemptJump() const
{
	if (IsSwimming())
	{
		return false; // G-183: no jumping in water (prevents bunny-hopping past the open-sea shark)
	}
	if (UpdatedComponent && USeaWaterLibrary::IsPointInWater(this, UpdatedComponent->GetComponentLocation()))
	{
		return false;
	}
	return Super::CanAttemptJump();
}

bool URYPrisonerMovementComponent::IsHeldUp() const
{
	// The server hears a guest's moves in bunches: it asks for a little less than his own machine does
	const bool bGuestHere = CharacterOwner && CharacterOwner->HasAuthority() && !CharacterOwner->IsLocallyControlled();
	return IsFalling() && HeldUpSeconds >= (bGuestHere ? 0.22f : 0.3f);
}

bool URYPrisonerMovementComponent::DoJump(bool bReplayingMoves, float DeltaTime)
{
	const bool bFromWater = IsSwimming();
	if (!Super::DoJump(bReplayingMoves, DeltaTime))
	{
		return false;
	}
	HeldUpSeconds = 0.f;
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

void URYPrisonerMovementComponent::CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration)
{
	Super::CalcVelocity(DeltaTime, Friction, bFluid, BrakingDeceleration);
	if (IsMovingOnGround())
	{
		ABrakeCart::Steady(Cast<ACH_Prisoner>(CharacterOwner), Acceleration, Velocity); // G-230
	}
	if (!IsSwimming() || MaxDiveDepth <= 0.f || DeltaTime <= 0.f || !UpdatedComponent)
	{
		return;
	}
	const FVector Middle = UpdatedComponent->GetComponentLocation();
	float SurfaceZ = 0.f;
	if (!USeaWaterLibrary::GetWaterSurfaceAt(this, Middle, SurfaceZ))
	{
		return;
	}
	// Never pushed up: who is already deeper (an admin who flew there) only stops sinking, and the water lifts him as always
	const double Left = FMath::Max(0.0, MaxDiveDepth - (SurfaceZ - Middle.Z));
	const double PerSecond = FMath::Min(MaxSwimSpeed / FMath::Max(1.f, DiveFadeDistance), 1.f / DeltaTime); // a long step must not go past the end
	Velocity.Z = FMath::Max(Velocity.Z, -Left * PerSecond);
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

bool URYPrisonerMovementComponent::ForcePositionUpdate(float DeltaTime)
{
	constexpr double Patience = 1.5;  // for the way of "you stand" to him and of his first step back
	constexpr float LongestGap = 0.3f; // the engine asks after a quarter of a second without a move
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(CharacterOwner); Prisoner && Prisoner->IsSeated())
	{
		return false;
	}
	if (bAwaitsMove && GetWorld()->GetTimeSeconds() - GotUpAt < Patience)
	{
		return false;
	}
	return Super::ForcePositionUpdate(FMath::Min(DeltaTime, LongestGap));
}

void URYPrisonerMovementComponent::ServerMove_PerformMovement(const FCharacterNetworkMoveData& MoveData)
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(CharacterOwner);
	if (Prisoner && Prisoner->IsSeated())
	{
		FNetworkPredictionData_Server_Character* Data = GetPredictionData_Server_Character();
		if (Data && VerifyClientTimeStamp(MoveData.TimeStamp, *Data))
		{
			Data->CurrentClientTimeStamp = MoveData.TimeStamp;
			Data->ServerTimeStamp = GetWorld()->GetTimeSeconds();
		}
		return;
	}
	const FNetworkPredictionData_Server_Character* Data = GetPredictionData_Server_Character();
	const float Before = Data ? Data->CurrentClientTimeStamp : 0.f;
	Super::ServerMove_PerformMovement(MoveData);
	if (Data && Data->CurrentClientTimeStamp != Before)
	{
		bAwaitsMove = false; // this one counted
	}
}

void URYPrisonerMovementComponent::ForgetMoves()
{
	if (!CharacterOwner)
	{
		return;
	}
	if (CharacterOwner->GetLocalRole() == ROLE_AutonomousProxy && HasPredictionData_Client())
	{
		FNetworkPredictionData_Client_Character* Data = GetPredictionData_Client_Character();
		Data->SavedMoves.Reset();
		Data->PendingMove.Reset();
		Data->LastAckedMove.Reset();
		Data->bUpdatePosition = false;
	}
	else if (CharacterOwner->HasAuthority() && HasPredictionData_Server())
	{
		FNetworkPredictionData_Server_Character* Data = GetPredictionData_Server_Character();
		Data->PendingAdjustment.TimeStamp = 0.f;
		Data->PendingAdjustment.bAckGoodMove = false;
		Data->bForceClientUpdate = false;
	}
}

void URYPrisonerMovementComponent::ResumeMoves()
{
	if (!CharacterOwner || !CharacterOwner->HasAuthority() || CharacterOwner->GetRemoteRole() != ROLE_AutonomousProxy || !HasPredictionData_Server())
	{
		return; // the host walks by himself, and guards never sit
	}
	FNetworkPredictionData_Server_Character* Data = GetPredictionData_Server_Character();
	GotUpAt = GetWorld()->GetTimeSeconds();
	bAwaitsMove = true;
	Data->ServerTimeStamp = static_cast<float>(GotUpAt);
	Data->ResetForcedUpdateState();
}

void URYPrisonerMovementComponent::OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity)
{
	Super::OnMovementUpdated(DeltaSeconds, OldLocation, OldVelocity);
	TimeSinceWaterJump += DeltaSeconds;

	// G-174: a jump is only forgotten when the movement mode changes. A correction from the server puts a guest on the ground and then plays
	// his own moves from the air again, count and all: he stood there with a jump used up, and the next Space did nothing
	if (CharacterOwner && !CharacterOwner->bPressedJump && CharacterOwner->JumpCurrentCount > 0 && IsMovingOnGround())
	{
		CharacterOwner->ResetJumpState();
	}
	if (CharacterOwner && !CharacterOwner->bClientUpdating)
	{
		const double Z = UpdatedComponent ? UpdatedComponent->GetComponentLocation().Z : 0.0;
		constexpr double Still = 3.0; // at the top of a jump he is within these for less than 0.2 s
		if (!IsFalling() || FMath::Abs(Z - HeldUpZ) > Still)
		{
			HeldUpSeconds = 0.f;
			HeldUpZ = Z;
		}
		else
		{
			HeldUpSeconds += DeltaSeconds;
		}
	}

	// Fell back into the water without leaving it (a short jump out that did not reach the edge): swim again
	const APhysicsVolume* Volume = GetPhysicsVolume();
	if (IsFalling() && Volume && Volume->bWaterVolume && TimeSinceWaterJump > 0.6f && Velocity.Z <= 0.f && CanEverSwim())
	{
		SetMovementMode(MOVE_Swimming);
	}
}
