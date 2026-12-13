#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "SmeltingFurnace.generated.h"

class UStaticMeshComponent;
class UPointLightComponent;
class USoundBase;

/**
 * Cave Stone Smelting Furnace with natural rock chimney (placed in Room 1 corner next to Mine Elevator).
 * - [E] with IronOre in basket loads 1 IronOre into the furnace (takes SmeltDurationSec to smelt -> 1 MetalSupport).
 * - [E] when MetalSupport(s) are ready collects all smelted MetalSupports into LegalBasket!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingFurnace : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ASmeltingFurnace();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Smelting")
	float SmeltDurationSec = 5.0f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 QueuedIronOre = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	int32 ReadyMetalSupports = 0;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Smelting")
	float SmeltProgress = 0.f;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UStaticMeshComponent> FurnaceMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Smelting")
	TObjectPtr<UPointLightComponent> FireLight;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Smelting|Audio")
	TObjectPtr<USoundBase> SmeltCompleteSound;
};
