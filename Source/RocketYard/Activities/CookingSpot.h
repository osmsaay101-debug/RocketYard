#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "CookingSpot.generated.h"

class UBoxComponent;

/** Grill fish meat over a burn barrel: well done heals, burnt barely helps */
UCLASS()
class ROCKETYARD_API ACookingSpot : public APrisonMiniGameActor
{
	GENERATED_BODY()

public:
	ACookingSpot();

	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Cooking; }
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;
};
