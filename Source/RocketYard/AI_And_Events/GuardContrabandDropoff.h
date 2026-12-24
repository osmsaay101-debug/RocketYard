#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "GuardContrabandDropoff.generated.h"

class UStaticMeshComponent;
class USoundAttenuation;
class USoundBase;

/**
 * Physical Contraband Surrender Drop-Box beside the bridge Guard Checkpoint.
 * Prisoners can press [E] to hand over stolen contraband items: less suspicion (BoxRelief of DT_GuardRules, more than any bribe) and quota.
 * G-143: its flap swings open for each piece and falls shut again.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AGuardContrabandDropoff : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AGuardContrabandDropoff();

	virtual void Tick(float DeltaSeconds) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

	/** How far the flap is up (degrees) this long after a piece was put in */
	static float GetFlapAngle(float Seconds);

protected:
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayDrop();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> BoxMesh;

	/** Its pivot lies on the hinge */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> FlapMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> DropoffSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> FlapSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundAttenuation> HeardFrom;

private:
	float FlapTime = 0.f;
};
