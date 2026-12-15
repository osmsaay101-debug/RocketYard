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

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Cooking; }
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	float GetCurrentNeedleSpeed() const { return CurrentNeedleSpeed; }
	float GetCurrentZoneStart() const { return CurrentZoneStart; }
	float GetCurrentZoneWidth() const { return CurrentZoneWidth; }

protected:
	struct FCookingAttempt
	{
		double StartTime = 0.0;
		float NeedleSpeed = 0.35f;
		float ZoneStart = 0.65f;
		float ZoneWidth = 0.14f;
	};

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Replicated)
	float CurrentNeedleSpeed = 0.35f;

	UPROPERTY(Replicated)
	float CurrentZoneStart = 0.65f;

	UPROPERTY(Replicated)
	float CurrentZoneWidth = 0.14f;

	TMap<TWeakObjectPtr<const APC_PrisonerController>, FCookingAttempt> ActiveAttempts;
};
