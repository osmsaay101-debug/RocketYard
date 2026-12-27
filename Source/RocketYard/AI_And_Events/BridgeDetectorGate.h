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
 * - Powered ON: alarms if a prisoner carries exposed contraband in SecretStash. The guard of the X-ray shuts the way and searches him
 *   (AXRaySearch, G-205, G-224). Nothing is taken without that: with no guard who has his hands free it only sounds.
 * - G-174, G-224: contraband thrown through it sets it off too and stays where it falls; a guard walks to it and takes it, if nobody is
 *   faster. The walls over and beside the checkpoint (RYCheckpointWall) leave no other way for bodies and thrown things.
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

	/** G-205, server: the search is over and the way open */
	void SearchOver(ACH_Prisoner* Prisoner);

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
