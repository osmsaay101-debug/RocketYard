#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;
class UAnimSequence;

UCLASS(Blueprintable)
class ROCKETYARD_API AAI_GuardPatrol : public ACharacter
{
	GENERATED_BODY()

public:
	AAI_GuardPatrol();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Guard")
	bool bIsAlerted = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightConeHalfAngleDegrees = 35.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightDistance = 1200.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	TArray<FVector> PatrolWaypoints;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float PatrolMoveSpeed = 250.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float NightSpotSuspicionPerSecond = 15.f;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Guard")
	bool CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	bool PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> IdleAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> WalkAnim;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Guard|Animation")
	TObjectPtr<UAnimSequence> RunAnim;

private:
	void UpdateLocomotionAnimation();

	UPROPERTY(Transient)
	TObjectPtr<UAnimSequence> ActiveLocomotionAnim;

	int32 CurrentWaypointIndex = 0;
};
