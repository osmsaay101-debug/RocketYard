// Rocket Yard - F3-09 movement feel: coyote time, crouching and the crouch camera.
// Air control, jump speed and the crouched capsule are set in the ACH_Prisoner constructor.
#include "Player/CH_Prisoner.h"
#include "Player/COMP_ChainSaw.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "InputCoreTypes.h"
#include "Tactile/RYTactileComponent.h"

void ACH_Prisoner::OnMovementModeChanged(EMovementMode PrevMovementMode, uint8 PreviousCustomMode)
{
	Super::OnMovementModeChanged(PrevMovementMode, PreviousCustomMode);

	const UCharacterMovementComponent* MoveComp = GetCharacterMovement();
	const bool bWalkedOff = MoveComp && MoveComp->IsFalling() && !bPressedJump
		&& (PrevMovementMode == MOVE_Walking || PrevMovementMode == MOVE_NavWalking);
	// Coyote time starts when the floor goes away under the feet, not on a jump
	LeftGroundTime = bWalkedOff && GetWorld() ? GetWorld()->GetTimeSeconds() : -100.0;
}

void ACH_Prisoner::OnStartCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnStartCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	// The capsule (and the camera on it) just dropped; start the view where it was and let it sink
	CrouchCameraLag += ScaledHalfHeightAdjust;
}

void ACH_Prisoner::OnEndCrouch(float HalfHeightAdjust, float ScaledHalfHeightAdjust)
{
	Super::OnEndCrouch(HalfHeightAdjust, ScaledHalfHeightAdjust);
	CrouchCameraLag -= ScaledHalfHeightAdjust;
}

void ACH_Prisoner::HandleCrouchStart()
{
	if (bIsTased || IsAdminFlying() || IsSeated() || (TactileComponent && TactileComponent->LocalKey(EKeys::LeftControl)))
	{
		return; // G-21: no crouch queued on a seat (it would fire on getting up)
	}
	// The movement component sends the wish to the server with the next move; bIsCrouched replicates to everyone
	Crouch();
}

void ACH_Prisoner::HandleCrouchStop()
{
	UnCrouch();
}

void ACH_Prisoner::UpdateCrouchCamera(float DeltaSeconds)
{
	// G-73: leaning into a mine cart; the frame in which that ends puts the eyes back
	const bool bLeant = ToolsComponent && !ToolsComponent->GetPushLean().IsZero();
	const FVector Lean = (ToolsComponent ? ToolsComponent->UpdatePushLean(DeltaSeconds) : FVector::ZeroVector) + SawComponent->GetEyeLean(); // G-84: bent over the saw
	if (FMath::IsNearlyZero(CrouchCameraLag, 0.01f))
	{
		CrouchCameraLag = 0.f;
		if (!bLeant && !bEyesLeant && Lean.IsZero())
		{
			return;
		}
	}
	bEyesLeant = !Lean.IsZero();
	CrouchCameraLag = FMath::FInterpTo(CrouchCameraLag, 0.f, DeltaSeconds, 12.f);
	// While tased the knockdown camera owns the view, on a dorm bed or in the tuktuk the seat does
	if (FirstPersonCamera && TaseCameraAlpha < 0.01f && !(bDormEye && CrouchCameraLag == 0.f))
	{
		FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f + CrouchCameraLag) + Lean);
	}
}
