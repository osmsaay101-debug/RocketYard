#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "ItemPickupActor.generated.h"

class USphereComponent;
class UStaticMeshComponent;
class UStaticMesh;
class UMaterialInterface;
struct FStreamableHandle;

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

	// F7-08: placeholder shapes load with the class, not on spawn
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> CubeMesh;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> CylinderMesh;
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> SphereMesh;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> BasicShapeMaterial;

	/** F7-08: authored drop meshes stream in; the placeholder shows until they arrive. */
	TSharedPtr<FStreamableHandle> MeshLoadHandle;
	int32 VisualGeneration = 0;

public:
	/** F7-08: starts streaming every authored drop mesh once per run (called when the first prisoner spawns),
	 *  so the first drop during play neither waits on disk nor loads anything. */
	static void PreloadAuthoredMeshes();
};
