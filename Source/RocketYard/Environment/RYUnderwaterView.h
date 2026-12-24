#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RYUnderwaterView.generated.h"

class AIslandAtmosphereController;
class APostProcessVolume;
class UMaterialInstanceDynamic;
class UMaterialInterface;

/**
 * G-136: the sea seen from inside. The sea surface is a thin sheet that can only be seen from above; from below there was the bare
 * island and the sky. While the camera of this machine's player is under water, a post process (M_UnderwaterView) draws the water:
 * everything far away goes blue, and the under side of the surface closes the view upwards.
 * Runs on every machine for itself (only a picture), and costs nothing while the camera is dry.
 */
UCLASS(Config = Game)
class ROCKETYARD_API URYUnderwaterView : public UTickableWorldSubsystem
{
	GENERATED_BODY()

public:
	URYUnderwaterView();

	/** The sun strength at which the water has its full light (AIslandAtmosphereController: 3.8 in the morning, 0 at night) */
	UPROPERTY(Config)
	float FullSunIntensity = 3.8f;

	/** On when the camera comes this near to the surface from above (cm): that close it looks through the sheet already */
	UPROPERTY(Config)
	float SwitchOnAbove = 1.f;

	/** Off when it is this far above again; the gap to SwitchOnAbove keeps a camera on the surface from flickering */
	UPROPERTY(Config)
	float SwitchOffAbove = 5.f;

	/** True while this machine's player sees the world from under water */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Water")
	bool IsUnderwater() const { return bUnder; }

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Tick(float DeltaTime) override;
	virtual TStatId GetStatId() const override;

private:
	bool IsEyeUnder(const FVector& Eye, float& OutSurfaceZ) const;
	float DayLight();
	void SetUnder(bool bNewUnder);

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> ViewMaterial;

	/** Takes the see-through things (light beams, foam, smoke) out of the picture: they are drawn after ViewMaterial and would shine through the water */
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> HushMaterial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> ViewInstance;

	UPROPERTY(Transient)
	TObjectPtr<APostProcessVolume> Volume;

	TWeakObjectPtr<AIslandAtmosphereController> Atmosphere;
	double LastEyeZ = 0.0;
	bool bUnder = false;
};
