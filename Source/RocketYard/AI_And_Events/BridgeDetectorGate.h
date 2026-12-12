#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BridgeDetectorGate.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class UPointLightComponent;
class UPrimitiveComponent;
class USoundBase;
class APlayerState;
class ACH_Prisoner;

UCLASS(Blueprintable)
class ROCKETYARD_API ABridgeDetectorGate : public AActor
{
	GENERATED_BODY()

public:
	ABridgeDetectorGate();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void ResetDailyChecks();

	/** Server: Called by PC_PrisonerController when a prisoner finishes the X-Ray mini-game */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void NotifyScanResult(ACH_Prisoner* Prisoner, bool bHitGreenSpot);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayGateFeedback(bool bAlarmTriggered);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> DetectorTrigger;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> GateMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> BeaconLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> AlarmSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> PassSound;

	UPROPERTY(Transient)
	TArray<TObjectPtr<APlayerState>> CheckedPlayersToday;

	TMap<TWeakObjectPtr<APlayerState>, float> PlayerCooldownEndTime;

	float BeaconFeedbackTimer = 0.f;
	bool bBeaconAlarmActive = false;

	UFUNCTION()
	void OnDetectorBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};
