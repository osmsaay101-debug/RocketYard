// Rocket Yard - F3-09 movement feel: coyote time, crouching and the crouch camera.
// Air control, jump speed and the crouched capsule are set in the ACH_Prisoner constructor.
#include "Player/CH_Prisoner.h"
#include "Camera/CameraComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"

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
	if (bIsTased || IsAdminFlying() || IsSeated())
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
	if (FMath::IsNearlyZero(CrouchCameraLag, 0.01f))
	{
		CrouchCameraLag = 0.f;
		return;
	}
	CrouchCameraLag = FMath::FInterpTo(CrouchCameraLag, 0.f, DeltaSeconds, 12.f);
	// While tased the knockdown camera owns the view
	if (FirstPersonCamera && TaseCameraAlpha < 0.01f)
	{
		FirstPersonCamera->SetRelativeLocation(FVector(0.f, 0.f, 64.f + CrouchCameraLag));
	}
}
