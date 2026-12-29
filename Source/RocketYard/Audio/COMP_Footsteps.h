// Rocket Yard - F3-10: plays a footstep when the animation plants a foot (URYCharacterAnimInstance::OnFootPlant).
// Cosmetic only: every machine runs the walk cycle of every character, so each plays its own steps; nothing is replicated.
// G-07: also the push-off of a jump and the feet hitting the ground on landing (from the movement mode, which every
// machine sees change for every character).
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Engine/EngineTypes.h"
#include "Engine/TimerHandle.h"
#include "COMP_Footsteps.generated.h"

class ACharacter;
class URYFootstepSet;
class URYCharacterAnimInstance;
class USoundAttenuation;
struct FHitResult;

UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_Footsteps : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_Footsteps();

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	TObjectPtr<URYFootstepSet> FootstepSet;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	FName LeftFootSocket = TEXT("LeftFoot");

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	FName RightFootSocket = TEXT("RightFoot");

	/** G-171: heavy boots that are heard from far (the guard of the mine). As they are for everybody else */
	UPROPERTY(Transient)
	float StepVolume = 1.f;

	UPROPERTY(Transient)
	float StepPitch = 1.f;

	/** Instead of the set's own */
	UPROPERTY(Transient)
	TObjectPtr<USoundAttenuation> StepAttenuation;

	/** G-309: a step of somebody without a character's movement (a figure in a film scene) */
	void PlayStep(const FVector& At, float Speed);

	/** The ground under a point: one of FootstepSet's surface names */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Footsteps")
	FName GetSurfaceAt(const FVector& WorldLocation) const;

	// What the last step was (read by tests and debugging)
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	int32 StepCount = 0;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	float LastStepTime = -1.f;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	bool bLastStepLeft = false;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	FName LastSurface;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	FString LastHitDescription;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	float LastVolume = 0.f;

	// Jump and landing sounds (not counted in StepCount)
	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	int32 JumpSoundCount = 0;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	int32 LandSoundCount = 0;

	/** A fall shorter than this (stepping off a curb) makes no landing sound */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Footsteps")
	float MinAirTimeForLandSound = 0.18f;

private:
	UFUNCTION()
	void HandleMovementModeChanged(ACharacter* Character, EMovementMode PrevMovementMode, uint8 PreviousCustomMode);

	/** Plays one step of the ground under Location; returns the sound's surface */
	const struct FRYFootstepSurface* PlaySurfaceStep(const FVector& Location, float Volume, float Pitch, FString* OutDescription = nullptr);

	void BindToAnimInstance();
	void HandleFootPlant(bool bLeftFoot);
	bool TraceGround(const FVector& From, FHitResult& OutHit) const;
	FName ResolveSurface(const FHitResult& Hit, FString* OutDescription) const;

	TWeakObjectPtr<URYCharacterAnimInstance> BoundInstance;
	FDelegateHandle PlantHandle;
	float FallStartTime = -1.f;
	float LastJumpLandSoundTime = -10.f;
	FTimerHandle LandSecondFootTimer;
};
