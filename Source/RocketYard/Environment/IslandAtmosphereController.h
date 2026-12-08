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

UENUM(BlueprintType)
enum class EIslandAtmospherePreset : uint8
{
	AutoRuntime    UMETA(DisplayName = "Auto (GS_IslandState 12m/8m Sync)"),
	Day_Morning    UMETA(DisplayName = "Preview: Sabah (Morning)"),
	Day_Noon       UMETA(DisplayName = "Preview: Ogle (Tropical Noon)"),
	Evening_Sunset UMETA(DisplayName = "Preview: Gun Batimi (Evening Bridge)"),
	Night_Moon     UMETA(DisplayName = "Preview: Gece (Moonlight & Searchlights)")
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

	/** Switch this in the Editor Details panel to preview Morning / Noon / Sunset / Night live! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere")
	EIslandAtmospherePreset PreviewPreset = EIslandAtmospherePreset::AutoRuntime;

	/** Blend speed between lighting states during runtime (higher = snappier transition) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere", meta = (ClampMin = "0.1", ClampMax = "5.0"))
	float TransitionSpeed = 0.85f;

	/** Watchtower searchlight horizontal sweep angle (degrees +/-) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightSweepAngle = 42.0f;

	/** Watchtower searchlight sweep speed (radians/sec) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightSweepSpeed = 0.48f;

	/** Peak lumens for Watchtower searchlights at Night */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Searchlights")
	float SearchlightNightIntensity = 18000.0f;

	/** Auto-discovered or manually assigned level references */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<ADirectionalLight> SunLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<ASkyLight> SkyLight;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Atmosphere|Refs")
	TObjectPtr<AExponentialHeightFog> HeightFog;

private:
	struct FAtmosphereTarget
	{
		FRotator SunRot = FRotator(-34.f, -52.f, 0.f);
		float SunIntensity = 4.6f;
		FLinearColor SunColor = FLinearColor(1.0f, 0.92f, 0.80f);
		float SkyIntensity = 1.05f;
		FLinearColor SkyTint = FLinearColor(0.85f, 0.92f, 1.0f);
		float FogDensity = 0.008f;
		FLinearColor FogColor = FLinearColor(0.45f, 0.65f, 0.85f);
		float NightLightAlpha = 0.20f; // 0.20 = dim daytime, 1.0 = full night glow
	};

	void CacheLevelActors();
	FAtmosphereTarget ComputeTargetForState(EDayPhase Phase, float TimeRemaining) const;
	FAtmosphereTarget ComputeTargetForPreset(EIslandAtmospherePreset Preset) const;
	void ApplyAtmosphere(const FAtmosphereTarget& Target, float DeltaTime, bool bInstant);
	void UpdateSearchlights(float DeltaTime, float NightAlpha);

	UPROPERTY(Transient)
	TArray<TObjectPtr<ASpotLight>> WatchtowerSpotLights;

	TArray<FRotator> SearchlightBaseRots;

	UPROPERTY(Transient)
	TArray<TObjectPtr<APointLight>> NightPointLights;

	TArray<float> NightLightBaseIntensities;

	FAtmosphereTarget CurrentState;
	bool bStateInitialized = false;
	float SweepClock = 0.0f;
};
