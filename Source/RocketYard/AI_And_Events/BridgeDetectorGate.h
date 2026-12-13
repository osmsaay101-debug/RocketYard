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

/**
 * Physical X-Ray Detector Gate at the Main Island bridge checkpoint.
 * - Powered ON: Instantly alarms if prisoner carries exposed contraband in SecretStash
 *   (confiscates + +25% Suspicion + alerts nearest guard with taser).
 *   Contraband hidden inside a StuffedFish (LegalBasket) or tossed over the railing passes clean!
 * - Powered OFF (via XRayFuseBox sabotage): Any prisoner crosses undetected for ~6.5s.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ABridgeDetectorGate : public AActor
{
	GENERATED_BODY()

public:
	ABridgeDetectorGate();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsPowerDisabled = false;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void ResetDailyChecks();

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void DisablePowerForSeconds(float Duration);

	/** Server: Optional external feedback hook */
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

	float PowerRestoreTimer = 0.f;
	float BeaconFeedbackTimer = 0.f;
	bool bBeaconAlarmActive = false;

	UFUNCTION()
	void OnDetectorBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};
