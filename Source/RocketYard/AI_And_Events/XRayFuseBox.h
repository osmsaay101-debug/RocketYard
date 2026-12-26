#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "XRayFuseBox.generated.h"

class ACH_Prisoner;

class UPointLightComponent;
class UStaticMeshComponent;
class USoundBase;

/**
 * Wall-mounted X-Ray electrical breaker box outside the bridge Guard Checkpoint.
 * Flipping it disables the X-Ray detector gate for a few seconds. G-143: that alone gets nobody through any more. The nearest guard
 * runs to the gate and searches by hand, one prisoner at a time, so somebody has to keep him busy; and after a few pulls
 * a day the guards put a padlock on the box. G-174: the numbers come from DT_GuardRules (Fuse...), the second pull of a day lasts
 * shorter, and whoever is seen still standing at the box is suspected.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AXRayFuseBox : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AXRayFuseBox();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float PowerDisableDuration = 6.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float SabotageCooldownDuration = 90.f;

	/** G-143: after this many pulls the box is shut until the next day (0 = never) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	int32 PullsPerDay = 2;

	/** G-143: the last pull this day allows was made; read on every machine */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	bool IsShutForToday() const;

	/** F5-10: suspicion the saboteur always gets */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float SabotageSuspicion = 12.f;

	/** F5-10: extra suspicion when a guard is within NearGuardRadius of the saboteur */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float NearGuardExtraSuspicion = 15.f;

	/** F5-10: extra suspicion on top when a guard can actually see the saboteur */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float SeenByGuardExtraSuspicion = 15.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float NearGuardRadius = 2500.f;

	/** F5-10 (server): how much suspicion pulling the fuse costs this prisoner right now */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	float ComputeSabotageSuspicion(const ACH_Prisoner* Saboteur, bool& bOutGuardNear, bool& bOutSeen) const;

	UPROPERTY(ReplicatedUsing = OnRep_FuseState, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsSabotaged = false;

	/** F6-04: Server timestamp when fuse box sabotage cooldown ends (replaces per-tick CooldownRemaining replication). */
	UPROPERTY(ReplicatedUsing = OnRep_CooldownEnd, BlueprintReadOnly, Category = "RocketYard|Security")
	double CooldownEndServerTime = 0.0;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "RocketYard|Security")
	int32 CooldownRepCount = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Security")
	float GetCooldownRemaining() const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void SetCooldownRemaining(float Seconds);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayBreakerFX(bool bTrippedOff);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Press; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> BoxMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LeverMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> StatusLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> SparkSound;

	UFUNCTION()
	void OnRep_FuseState();

	UFUNCTION()
	void OnRep_CooldownEnd();

private:
	void RefreshVisuals();
	int32 GetDay() const;
	float PowerRestoreTimer = 0.f;

	/** G-174, server: who pulled it just now and has not been seen yet; looked for as long as the power is off */
	UPROPERTY(Transient)
	TWeakObjectPtr<ACH_Prisoner> PulledBy;
	float SeenCheckTimer = 0.f;
	void LookForSaboteur(float DeltaSeconds);

	/** The day PullsMade counts for */
	UPROPERTY(Replicated)
	int32 PullDay = 0;

	UPROPERTY(Replicated)
	int32 PullsMade = 0;
};
