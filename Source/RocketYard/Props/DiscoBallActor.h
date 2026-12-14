#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "DiscoBallActor.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class USpotLightComponent;

UCLASS()
class ROCKETYARD_API ADiscoBallActor : public AActor
{
	GENERATED_BODY()

public:
	ADiscoBallActor();

	virtual void Tick(float DeltaTime) override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "DiscoBall")
	TObjectPtr<USceneComponent> RootPivot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "DiscoBall")
	TObjectPtr<UStaticMeshComponent> BallMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "DiscoBall")
	TObjectPtr<USpotLightComponent> SpotPink;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "DiscoBall")
	TObjectPtr<USpotLightComponent> SpotPurple;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "DiscoBall")
	TObjectPtr<USpotLightComponent> SpotGold;

	/** Continuous rotation speed around Z axis in degrees/sec */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "DiscoBall")
	float SpinSpeedDegPerSec = 42.f;
};
