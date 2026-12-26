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
 * - Powered ON: alarms if a prisoner carries exposed contraband in SecretStash. G-205: a guard who is near shuts the way and searches him
 *   (AXRaySearch); without one, or when he is caught: confiscates, +25% suspicion, the guard comes with the taser.
 * - G-174: contraband thrown through it is seen and taken as well, and the walls over and beside the checkpoint (RYCheckpointWall)
 *   leave no other way for bodies and thrown things.
 * - Powered OFF (via XRayFuseBox sabotage): no alarm for a few seconds (DT_GuardRules), but a guard searches by hand.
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

	/** G-205, server: the search is over and the way open. By: who searched him (he runs after him himself); null: he got lost meanwhile */
	void SearchOver(ACH_Prisoner* Prisoner, class AAI_GuardPatrol* By, bool bClean);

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

	void ScanPrisoner(class ACH_Prisoner* Prisoner);

	/** Takes everything he carries openly; By: the guard who knows already */
	void TakeEverything(ACH_Prisoner* Prisoner, class AAI_GuardPatrol* By);
	TWeakObjectPtr<class AXRaySearch> Search;

	/** G-174: a dropped or thrown piece flew into the arch */
	void ScanPiece(class AItemPickupActor* Piece);

	/** G-174: who got through with goods while nobody had his hands free: a guard who comes within GateMemory still stops him */
	TMap<TWeakObjectPtr<ACH_Prisoner>, float> SlippedThrough;
	float SlipCheckTimer = 0.f;
	void TickSlippedThrough(float DeltaSeconds);

	UFUNCTION()
	void OnDetectorBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};
