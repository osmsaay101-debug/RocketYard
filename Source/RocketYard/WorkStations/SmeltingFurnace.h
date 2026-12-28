#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "SmeltingFurnace.generated.h"

class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/**
 * The old stone furnace in the corner of the mine's first hall. G-263: nobody uses it any more and nothing is melted here;
 * its fire burns, roars and smokes on every machine by itself.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ASmeltingFurnace : public AActor
{
	GENERATED_BODY()

public:
	ASmeltingFurnace();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** How hot the fire looks, 0 (out) .. 1 (white hot) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Furnace", meta = (ClampMin = "0", ClampMax = "1"))
	float Heat = 0.55f;

	/** The glowing coals in the furnace mouth (null: a flat glowing engine sphere) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UStaticMesh> EmberGlowMesh;

	/** Smoke from the chimney (null: code smoke) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<UNiagaraSystem> ChimneySmokeNiagara;

	/** The fire's roar (null: procedural) */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|FX")
	TObjectPtr<USoundBase> FireRoarSound;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Furnace")
	TObjectPtr<UStaticMeshComponent> FurnaceMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Furnace")
	TObjectPtr<UPointLightComponent> FireLight;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Furnace")
	TObjectPtr<UStaticMeshComponent> EmberGlow;

private:
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> EmberMID;

	float SmokeClock = 0.f;
	float RoarClock = 0.f;
	float EmberClock = 0.f;
};
