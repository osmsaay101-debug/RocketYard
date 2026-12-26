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
	/** G-174: "falling" by the engine's word, but something under or beside him holds him up (wedged between two rocks, on the edges of two
	 *  crates): this counts as a floor to jump from. A precaution: RocketYard.Jump.Wedged jumps out of its three traps without it */
	bool IsHeldUp() const;

	virtual bool CanAttemptJump() const override;
	virtual bool DoJump(bool bReplayingMoves, float DeltaTime) override;
	/** G-136: under water the way down gets slower and ends at MaxDiveDepth. Only place and speed count, so the server, the owning client
	 *  and a replayed move all get the same. */
	virtual void CalcVelocity(float DeltaTime, float Friction, bool bFluid, float BrakingDeceleration) override;

	/** Upward speed of a jump out of the water (higher than on land: a kick and a pull onto the edge) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float WaterJumpZVelocity = 640.f;

	/** Swim speed multiplier while stamina is exhausted */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float ExhaustedSwimSpeedScale = 0.55f;

	/** A jump out of the water is possible while at most this much of the body is under water */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming")
	float MaxImmersionToJumpOut = 0.92f;

	/** G-136: how far under the surface the middle of the body can get, in cm (about two body heights). 0: no limit. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming", meta = (ClampMin = "0.0"))
	float MaxDiveDepth = 360.f;

	/** G-136: over the last so many cm the way down fades from the full swimming speed to nothing. A fall from a height is caught by the same
	 *  rule: the less water is left below, the slower he sinks. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Swimming", meta = (ClampMin = "1.0"))
	float DiveFadeDistance = 60.f;

	/** G-99: on other players' screens the drawn body glides after its capsule. A seat holds the body still, so there is
	 *  nothing to glide after: a late move must not turn it on the seat. */
	virtual void SmoothCorrection(const FVector& OldLocation, const FQuat& OldRotation, const FVector& NewLocation, const FQuat& NewRotation) override;

	/** G-99: ends a glide at once: the drawn body stands exactly in its capsule again */
	void EndGlide();

	/** G-110: a guest sends no moves from a seat. The engine takes such a silence for lost time: it steps his body on by the whole of
	 *  it at once, and then refuses every move he sends until as much time has gone by again. */
	virtual bool ForcePositionUpdate(float DeltaTime) override;
	/** G-110: a move that a guest sent before he knew that he sits: only its time counts, the seat holds the body */
	virtual void ServerMove_PerformMovement(const FCharacterNetworkMoveData& MoveData) override;
	/** G-110: he sits down: the moves that wait for an answer, and an answer that waits to be sent, are history */
	void ForgetMoves();
	/** G-110, server: a guest got up: his time runs on from here, and his body waits for his first move */
	void ResumeMoves();

protected:
	virtual void OnMovementUpdated(float DeltaSeconds, const FVector& OldLocation, const FVector& OldVelocity) override;

private:
	/** G-174: so long he has not come down although he falls, and from where */
	float HeldUpSeconds = 0.f;
	double HeldUpZ = 0.0;

	float TimeSinceWaterJump = 10.f;
	/** Server: he got up then and has not sent a move since */
	double GotUpAt = 0.0;
	bool bAwaitsMove = false;
};
