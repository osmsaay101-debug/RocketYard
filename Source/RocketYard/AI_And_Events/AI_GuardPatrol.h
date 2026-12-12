#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;
class UAnimSequence;
class UStaticMeshComponent;
class UPointLightComponent;
class USoundBase;

UCLASS(Blueprintable)
class ROCKETYARD_API AAI_GuardPatrol : public ACharacter
{
	GENERATED_BODY()

public:
	AAI_GuardPatrol();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_IsAlerted, BlueprintReadOnly, Category = "RocketYard|Guard")
	bool bIsAlerted = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightConeHalfAngleDegrees = 35.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightDistance = 1200.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	TArray<FVector> PatrolWaypoints;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PatrolMoveSpeed = 240.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float ChaseMoveSpeed = 410.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float WaypointPauseSeconds = 1.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseRange = 195.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float TaseStunDuration = 3.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float NightSpotSuspicionPerSecond = 15.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	bool PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	void ProvokeByPrisoner(ACH_Prisoner* Offender);

	/** Server: Send guard to inspect a specific location (e.g. sabotaged fuse box or evening bridge gate) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	void DirectToLocation(const FVector& TargetLoc, float HoldSeconds = 6.f);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTaserZap();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayTripAndFall();

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayStandUp();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UStaticMeshComponent> TaserMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Guard|Equipment")
	TObjectPtr<UPointLightComponent> TaserSparkLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Audio")
	TObjectPtr<USoundBase> TaserSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> IdleAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> WalkAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> RunAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> TripAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> StandUpAnim;

private:
	UFUNCTION()
	void OnRep_IsAlerted();

	FVector DirectedTargetLocation = FVector::ZeroVector;
	float DirectedTimer = 0.f;

	void RefreshTaserVisuals();
	void UpdateLocomotionAnimation();
	void SnapToGroundSafe();

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ActiveLocomotionAnim;

	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> ChaseTarget;

	int32 CurrentWaypointIndex = 0;
	float WaypointPauseTimer = 0.f;
	float StuckTimer = 0.f;
	float ChaseGiveUpTimer = 0.f;
	float TaseCooldownTimer = 0.f;
	float TaserFlashTimer = 0.f;
	float NextTripCheckTimer = 4.2f;
	float TripPhaseTimer = 0.f;
	float StandUpPhaseTimer = 0.f;
	bool bHasTrippedThisChase = false;
	FVector LastProgressLocation = FVector::ZeroVector;
	bool bMovedThisTick = false;
};
