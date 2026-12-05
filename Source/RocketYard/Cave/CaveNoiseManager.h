#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CaveNoiseManager.generated.h"

class ACaveRubbleBlocker;

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveNoiseManager : public AActor
{
	GENERATED_BODY()

public:
	ACaveNoiseManager();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	float CaveInstability = 0.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bCaveInActive = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float NoiseDecayPerSecond = 2.5f;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TArray<TObjectPtr<ACaveRubbleBlocker>> LinkedBlockers;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Cave")
	void AddNoise(float Amount, AController* InstigatorController);
};
