#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "GuardContrabandDropoff.generated.h"

class UStaticMeshComponent;
class USoundBase;

/**
 * Physical Contraband Surrender Drop-Box beside the bridge Guard Checkpoint.
 * Prisoners can press [E] to hand over stolen contraband items to reduce Suspicion (-20%) & gain Quota.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AGuardContrabandDropoff : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AGuardContrabandDropoff();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> BoxMesh;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> DropoffSound;
};
