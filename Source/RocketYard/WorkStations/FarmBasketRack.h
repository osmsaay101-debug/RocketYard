// Rocket Yard - G-78: the bench in the farm shed with the piles of empty corn baskets. [F] takes one, [F] with an empty one puts it back.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "FarmBasketRack.generated.h"

class UBoxComponent;
class UInstancedStaticMeshComponent;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API AFarmBasketRack : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AFarmBasketRack();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Hold; }

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UStaticMeshComponent> Bench;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UInstancedStaticMeshComponent> Piles;
	/** What the use key finds: bench and piles */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Farming") TObjectPtr<UBoxComponent> Block;

	/** So many baskets exist on the island, in the piles and outside together */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Farming", meta = (ClampMin = "1", ClampMax = "16")) int32 Baskets = 8;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Farming") float Reach = 330.f;

	/** Baskets in the piles */
	UPROPERTY(ReplicatedUsing = OnRep_Left) uint8 Left = 8;
	UFUNCTION() void OnRep_Left();

private:
	/** Server: some are carried off in a save or come back by themselves; looked at once a second */
	void Count();
	void ShowPiles();

	FTimerHandle CountTimer;
	double NextInteract = 0.0;
};
