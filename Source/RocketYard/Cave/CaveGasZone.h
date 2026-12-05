#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "CaveGasZone.generated.h"

class UBoxComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveGasZone : public AActor
{
	GENERATED_BODY()

public:
	ACaveGasZone();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UBoxComponent> GasVolume;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bGasActive = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float GasActiveDuration = 18.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	float GasCooldownDuration = 22.f;

private:
	float CycleTimer = 0.f;
	float DamageTickAccum = 0.f;
};
