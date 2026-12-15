#pragma once

#include "CoreMinimal.h"
#include "Activities/PrisonMiniGameActor.h"
#include "DiceDealer.generated.h"

class UBoxComponent;
class UPointLightComponent;
class USkeletalMeshComponent;
class UStaticMeshComponent;

/** Night-time dice against the house at the casino boat gangway, for in-game cash */
UCLASS()
class ROCKETYARD_API ADiceDealer : public APrisonMiniGameActor
{
	GENERATED_BODY()

public:
	ADiceDealer();

	virtual void BeginPlay() override;
	virtual EPrisonMiniGame GetMiniGame() const override { return EPrisonMiniGame::Dice; }
	virtual void HandleInput(APC_PrisonerController* Player, int32 Value) override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	bool IsOpen() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USkeletalMeshComponent> DealerMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> TableMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> TableLight;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	/** The roll animation on the client takes about this long; no second bet before it ends */
	TMap<TWeakObjectPtr<const APC_PrisonerController>, double> NextRollTime;
};
