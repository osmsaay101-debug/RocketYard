#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "RYLightBudgetSubsystem.generated.h"

class ULocalLightComponent;

/**
 * F7-07: keeps the number of point and spot lights the renderer draws at once low. The project has no baked lighting
 * (r.AllowStaticLighting=False), so every light costs the same as a movable one; the saving has to come from drawing
 * fewer of them. Every local light without its own MaxDrawDistance gets one from its attenuation radius, so a light is
 * only drawn near the camera and fades out over FadeRange. Runs on every machine (rendering is local) at BeginPlay and
 * then every RescanSeconds for lights that game actors add later (boat night look, spawned actors).
 * Distances come from DefaultGame.ini [/Script/RocketYard.RYLightBudgetSubsystem].
 */
UCLASS(Config = Game)
class ROCKETYARD_API URYLightBudgetSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	/** draw distance = attenuation radius x this, kept between MinDrawDistance and MaxDrawDistance (cm) */
	UPROPERTY(Config)
	float RadiusToDrawDistance = 5.f;

	UPROPERTY(Config)
	float MinDrawDistance = 4500.f;

	UPROPERTY(Config)
	float MaxDrawDistance = 12000.f;

	/** the light fades out over this distance before its draw distance (cm) */
	UPROPERTY(Config)
	float FadeRange = 1000.f;

	UPROPERTY(Config)
	float RescanSeconds = 2.f;

	/** the draw distance this budget gives a light with this attenuation radius */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Lights")
	float DrawDistanceForRadius(float AttenuationRadius) const;

	/** gives every local light of the world that has no draw distance one; returns how many were changed */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lights")
	int32 ApplyBudget();

	virtual bool ShouldCreateSubsystem(UObject* Outer) const override;
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;
	virtual void OnWorldBeginPlay(UWorld& InWorld) override;
	virtual void Deinitialize() override;

private:
	FTimerHandle RescanTimer;
};
