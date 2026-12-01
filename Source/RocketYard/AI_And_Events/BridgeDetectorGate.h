#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BridgeDetectorGate.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class UPrimitiveComponent;
class APlayerState;

UCLASS(Blueprintable)
class ROCKETYARD_API ABridgeDetectorGate : public AActor
{
	GENERATED_BODY()

public:
	ABridgeDetectorGate();

	virtual void BeginPlay() override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void ResetDailyChecks();

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> DetectorTrigger;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> GateMesh;

	UPROPERTY(Transient)
	TArray<TObjectPtr<APlayerState>> CheckedPlayersToday;

	UFUNCTION()
	void OnDetectorBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};
