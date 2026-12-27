#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RocketLaunchButton.generated.h"

class UBoxComponent;

/**
 * G-53: the [E] spot over the red button at the rocket's helm. The site (its owner) spawns one on every machine; it is not
 * replicated: the server's own copy takes the [E], each client's copy only shows the prompt.
 * The rules (distance, rate, who sits) live in ARocketSiteBase::UseLaunchButton.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketLaunchButton : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketLaunchButton();

	/** On every machine: takes [E] only while the helm is there and the rocket on the pad */
	void SetUsable(bool bUsable);
	bool IsUsable() const;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Press; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;
};
