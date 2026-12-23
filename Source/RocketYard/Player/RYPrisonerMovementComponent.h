#pragma once

#include "CoreMinimal.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "RYPrisonerMovementComponent.generated.h"

/**
 * F4-07: the prisoners' character movement. Adds swimming in the sea water volumes (ASeaWaterVolume):
 * - the body floats with its head above the surface (immersion depth from the real water surface),
 * - swimming tires: stamina drains (COMP_Stamina) and an exhausted swimmer is slower,
 * - jump at the surface to climb out onto a pier or rocks; beaches can be swum and walked out of.
 * Everything here is plain movement state, so the server and the owning client predict it the same way.
 */
UCLASS()
class ROCKETYARD_API URYPrisonerMovementComponent : public UCharacterMovementComponent
{
	GENERATED_BODY()

public:
	URYPrisonerMovementComponent();

	virtual float ImmersionDepth() const override;
	virtual float GetMaxSpeed() const override;

	/** G-53: a steep plank with this tag is a ladder: walking on it is slow, as on rungs */
	static const FName LadderTag;

	/** Speed along the ground while on a ladder (cm/s); a steep ladder makes much height of it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Ladder")
	float LadderSpeed = 62.f;
	virtual bool CanAttemptJump() const override;
	virtual bool DoJump(bool bReplayingMoves, float DeltaTime) override;

	/** Upward speed of a jump out of the water (higher than on land: a kick and a pull onto the edge) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float WaterJumpZVelocity = 640.f;

	/** Swim speed multiplier while stamina is exhausted */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float ExhaustedSwimSpeedScale = 0.55f;

	/** A jump out of the water is possible while at most this much of the body is under water */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float MaxImmersionToJumpOut = 0.92f;

	/** G-99: on other players' screens the drawn body glides after its capsule. A seat holds the body still, so there is
	 *  nothing to glide after: a late move must not turn it on the seat. */
	virtual void SmoothCorrection(const FVector& OldLocation, const FQuat& OldRotation, const FVector& NewLocation, const FQuat& NewRotation) override;

	/** G-99: ends a glide at once: the drawn body stands exactly in its capsule again */
	void EndGlide();

protected:
	virtual void OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity) override;

private:
	float TimeSinceWaterJump = 10.f;
};
