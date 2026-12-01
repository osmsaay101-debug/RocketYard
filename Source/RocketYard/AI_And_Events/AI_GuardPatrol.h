#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "AI_GuardPatrol.generated.h"

class ACH_Prisoner;

UCLASS(Blueprintable)
class ROCKETYARD_API AAI_GuardPatrol : public ACharacter
{
	GENERATED_BODY()

public:
	AAI_GuardPatrol();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Guard")
	bool bIsAlerted = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightConeHalfAngleDegrees = 35.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Guard")
	float SightDistance = 1200.f;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Guard")
	bool PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner);
};
