#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "ItemPickupActor.generated.h"

class USphereComponent;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API AItemPickupActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AItemPickupActor();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Item")
	float LifeSpanSeconds = 300.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Item")
	float BlinkLeadSeconds = 10.f;

	UPROPERTY(ReplicatedUsing = OnRep_ItemData, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	FInventoryItemData ItemData;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Item")
	bool bIsContraband = false;

	void InitDroppedItem(const FInventoryItemData& InItem, bool bInIsContraband, const FVector& TossVelocity);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	UFUNCTION()
	void OnRep_ItemData();

	void RefreshVisuals();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<USphereComponent> PickupCollision;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ItemMesh;

	float SpawnAge = 0.f;
	bool bPhysicsSettled = false;
	bool bBlinkVisible = true;
};
