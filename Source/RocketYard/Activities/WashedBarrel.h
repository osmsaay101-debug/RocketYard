#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "WashedBarrel.generated.h"

class UStaticMeshComponent;

/** One barrel of smuggled goods washes ashore every day; first come, first served */
UCLASS()
class ROCKETYARD_API AWashedBarrel : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AWashedBarrel();

	virtual void BeginPlay() override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> BarrelMesh;
};
