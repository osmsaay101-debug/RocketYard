#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "XRayFuseBox.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;
class USoundBase;

/**
 * Wall-mounted X-Ray electrical breaker box outside the bridge Guard Checkpoint.
 * Flipping it disables the X-Ray detector gate for 6.5s and draws the nearest guard
 * over to inspect/reset it (enabling solo dash or co-op distraction smuggling).
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AXRayFuseBox : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AXRayFuseBox();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float PowerDisableDuration = 6.5f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Security")
	float SabotageCooldownDuration = 22.f;

	UPROPERTY(ReplicatedUsing = OnRep_FuseState, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsSabotaged = false;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Security")
	float CooldownRemaining = 0.f;

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayBreakerFX(bool bTrippedOff);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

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

private:
	void RefreshVisuals();
	float PowerRestoreTimer = 0.f;
};
