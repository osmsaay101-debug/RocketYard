#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/RocketYardTypes.h"
#include "IslandAtmosphereController.generated.h"

class ADirectionalLight;
class ASkyLight;
class AExponentialHeightFog;
class ASpotLight;
class APointLight;
class AStaticMeshActor;
class ULightComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EIslandAtmospherePreset : uint8
{
	AutoRuntime    UMETA(DisplayName = "Auto (GS_IslandState 12m/8m Sync)"),
	Day_Morning    UMETA(DisplayName = "Preview: 1. Sabah (Dogan Gunes)"),
	Day_Noon       UMETA(DisplayName = "Preview: 2. Ogle (Yuksek Gunes)"),
	Evening_Sunset UMETA(DisplayName = "Preview: 3. Gun Batimi (Batan Gunes)"),
	Night_Moon     UMETA(DisplayName = "Preview: 4. Gece (Dolunay + Yildizlar)")
};

UCLASS(Blueprintable)
class ROCKETYARD_API AIslandAtmosphereController : public AActor
{
	GENERATED_BODY()

public:
	AIslandAtmosphereController();

	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaTime) override;

	/** Switch in Editor Details panel to preview Morning / Noon / Sunset / Night live! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere")
	EIslandAtmospherePreset PreviewPreset = EIslandAtmospherePreset::AutoRuntime;

	/** Tick this & press Play (Alt+P) to watch the full Day -> Sunset -> Night cycle in fast-forward! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Test")
	bool bFastForwardTestCycle = false;

	/** Full Day+Night loop duration in seconds when bFastForwardTestCycle is enabled (default: 30s) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Test", meta = (ClampMin = "8.0", ClampMax = "180.0"))
	float FastForwardCycleSeconds = 30.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere", meta = (ClampMin = "0.1", ClampMax = "5.0"))
	float TransitionSpeed = 1.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Celestial")
	float CelestialOrbitDistance = 38000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightSweepAngle = 42.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightSweepSpeed = 0.48f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightNightIntensity = 9000.0f;

	/** Degrees per second of the wind turbine */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Wind")
	float WindRotorSpeed = 62.0f;

	/** G-279: how wide the disc of the sun is in the sky, in degrees (the real one: 0.54) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Celestial")
	float SunSize = 1.5f;

	/** G-278: how far the shadows of sun and moon reach, how much bigger each of the four slices is than the one before, how long the short ones at the feet are (cm) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Shadows")
	float ShadowDistance = 32000.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Shadows")
	float ShadowSliceGrowth = 2.8f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Shadows")
	float ContactShadow = 14.0f;

	/** The night alpha (0 noon .. 1 night) at which the lamps with the tag "NightLamp" start to glow and burn fully */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|NightLamps")
	FVector2D NightLampRange = FVector2D(0.40f, 0.80f);

	/** Level references (auto-wired by setup_day_night_atmosphere.py) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<ADirectionalLight> SunLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<ADirectionalLight> MoonLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<ASkyLight> SkyLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<AExponentialHeightFog> HeightFog;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<AStaticMeshActor> CelestialSun;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<AStaticMeshActor> CelestialMoon;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<AStaticMeshActor> NightStarDome;

	/** G-309: a film scene has a sky of its own, at once and for as long as it wants; AutoRuntime gives the sky back to the clock, at once too */
	void SetSceneSky(EIslandAtmospherePreset Preset);

	/** 0 no stars in the sky .. 1 all of them */
	float GetStarLight() const { return StarLight; }

private:
	struct FAtmosphereTarget
	{
		FRotator SunRot = FRotator(-46.f, -52.f, 0.f);
		float SunIntensity = 4.8f;
		FLinearColor SunColor = FLinearColor(1.0f, 0.94f, 0.84f);

		FRotator MoonRot = FRotator(15.f, 130.f, 0.f);
		float MoonIntensity = 0.0f;
		FLinearColor MoonColor = FLinearColor(0.45f, 0.65f, 1.0f);

		float SkyIntensity = 1.05f;
		/** G-187: the sky light has no walls to stop it: what is left of it in the mine, so that the mine stays as dark as it was */
		float CaveSkyScale = 0.8f;
		FLinearColor SkyTint = FLinearColor(0.88f, 0.95f, 1.0f);
		float FogDensity = 0.008f;
		FLinearColor FogColor = FLinearColor(0.45f, 0.65f, 0.85f);
		float NightLightAlpha = 0.15f;
		bool bShowSun = true;
		bool bShowMoon = false;
		bool bShowStars = false;
	};

	EIslandAtmospherePreset SceneSky = EIslandAtmospherePreset::AutoRuntime;
	bool bSkyJumps = false;

	void CacheLevelActors();
	FAtmosphereTarget ComputeTargetForState(EDayPhase Phase, float TimeRemaining) const;
	FAtmosphereTarget ComputeTargetForPreset(EIslandAtmospherePreset Preset) const;
	void ApplyAtmosphere(const FAtmosphereTarget& Target, float DeltaTime, bool bInstant);
	void UpdateSearchlights(float DeltaTime, float NightAlpha);
	void UpdateNightLamps(float NightAlpha);

	UPROPERTY(Transient)
	TArray<TObjectPtr<ASpotLight>> WatchtowerSpotLights;
	TArray<FRotator> SearchlightBaseRots;

	/** G-325: the wheel of the wind turbine (actor tag "WindRotor"), turns round its own X */
	TWeakObjectPtr<AActor> WindRotor;
	FQuat WindRotorBase = FQuat::Identity;
	double WindRotorAngle = 0.0;

	UPROPERTY(Transient)
	TArray<TObjectPtr<APointLight>> NightPointLights;
	TArray<float> NightLightBaseIntensities;

	/** G-122: lamps that are off by day, tag "NightLamp": the light, the glass (custom primitive data 0 = brightness) and the beams under it ("NightLampBeam" too) */
	struct FNightLampLight
	{
		TWeakObjectPtr<ULightComponent> Light;
		float BaseIntensity = 0.0f;
	};
	TArray<FNightLampLight> NightLampLights;
	TArray<TWeakObjectPtr<UStaticMeshComponent>> NightLampMeshes;
	float NightLampPower = -1.0f;

	FAtmosphereTarget CurrentState;
	bool bStateInitialized = false;
	/** 0 no stars .. 1 all of them */
	float StarLight = 0.0f;

	bool bMoonOnSea = true;
	float SweepClock = 0.0f;
	float FastForwardClock = 0.0f;
};
