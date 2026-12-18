// Rocket Yard - G-15: feedback for hands-on work, safe without any art asset.
// Every call is cosmetic, local to the machine that calls it (multicasts call it on each machine) and a no-op on a
// dedicated server. An optional Niagara system / sound asset is used when given; otherwise a code fallback runs:
// small glowing cubes for sparks, soft spheres for dust / steam / smoke, a fading point light for flashes and a
// procedurally generated sound (ratchet, hiss, arc, sizzle...).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RYTactileFX.generated.h"

class ACH_Prisoner;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMeshComponent;

/** The procedural fallback sounds */
UENUM(BlueprintType)
enum class ERYProcSfx : uint8
{
	None,
	Ratchet,   // a wrench's ratchet: a short train of clicks
	Click,     // one metal click / pin
	Hiss,      // gas / steam hiss
	Arc,       // welding arc crackle and buzz
	Sizzle,    // frying pan
	Crack,     // stone / lock crack
	Thud,      // heavy knock
	Squeak,    // a small animal squeak
	Rustle,    // dry leaves / corn rustle
	Splash,    // water splash
	Pump,      // a hand pump stroke / bellows whoosh
	Strain     // creaking wood / straining line
};

/** A burst of small cosmetic bits */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYBurstParams
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") int32 Count = 8;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") FLinearColor Color = FLinearColor::White;
	/** >0: glowing bits (emissive), 0: plain painted bits */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float Glow = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") bool bSpheres = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float Speed = 300.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float SpeedJitter = 0.5f;
	/** Half-angle of the cone around the normal (degrees) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float ConeDegrees = 45.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float Gravity = 980.f;
	/** Velocity lost per second (0..1 per second-ish) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float Drag = 0.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float Life = 0.6f;
	/** Size of one bit (cm) at birth, and how many times bigger it is at death (smoke grows, sparks shrink) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float SizeCm = 2.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float EndSizeScale = 0.2f;
	/** A flash of light at the burst (0 = none) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float LightIntensity = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") FLinearColor LightColor = FLinearColor(1.f, 0.7f, 0.4f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Burst") float LightRadius = 250.f;

	static FRYBurstParams Sparks(int32 Count = 10);
	static FRYBurstParams WeldSparks(int32 Count = 14);
	static FRYBurstParams Dust(const FLinearColor& Color = FLinearColor(0.32f, 0.24f, 0.16f), int32 Count = 8);
	static FRYBurstParams Steam(int32 Count = 8);
	static FRYBurstParams Smoke(const FLinearColor& Color = FLinearColor(0.18f, 0.18f, 0.18f), int32 Count = 6);
	static FRYBurstParams Chips(const FLinearColor& Color, int32 Count = 8);
	static FRYBurstParams Splash(int32 Count = 10);
	static FRYBurstParams Embers(int32 Count = 6);
};

/** The fallback burst: a handful of meshes thrown out, then fading. Not replicated. */
UCLASS(NotBlueprintable, NotPlaceable)
class ROCKETYARD_API ARYCosmeticBurst : public AActor
{
	GENERATED_BODY()

public:
	ARYCosmeticBurst();
	virtual void Tick(float DeltaSeconds) override;
	void Start(const FRYBurstParams& InParams, const FVector& Normal);

private:
	struct FBit
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		FVector Velocity = FVector::ZeroVector;
		FRotator Spin = FRotator::ZeroRotator;
		float LifeScale = 1.f;
	};
	TArray<FBit> Bits;
	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> Light;
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> MID;
	FRYBurstParams Params;
	float Age = 0.f;
};

/** A point light that flashes and fades (welding arc, a spark, a strike) */
UCLASS(NotBlueprintable, NotPlaceable)
class ROCKETYARD_API ARYLightFlash : public AActor
{
	GENERATED_BODY()

public:
	ARYLightFlash();
	virtual void Tick(float DeltaSeconds) override;
	void Start(const FLinearColor& Color, float Intensity, float Radius, float Duration, float Flicker);

private:
	UPROPERTY(Transient)
	TObjectPtr<UPointLightComponent> Light;
	float PeakIntensity = 0.f;
	float Duration = 0.1f;
	float Flicker = 0.f;
	float Age = 0.f;
};

UCLASS()
class ROCKETYARD_API URYTactileFX : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Spawns Niagara if given, else the code fallback burst. Normal = the main throw direction. */
	static void Burst(const UObject* WorldContext, const FVector& Loc, const FVector& Normal, const FRYBurstParams& Params, UNiagaraSystem* Niagara = nullptr);

	/** A short flash of light */
	static void Flash(const UObject* WorldContext, const FVector& Loc, const FLinearColor& Color, float Intensity, float Radius, float Duration, float Flicker = 0.f);

	/** Plays Sound if given, else the procedural fallback (None = silent) */
	static void Sound(const UObject* WorldContext, USoundBase* Asset, ERYProcSfx Fallback, const FVector& Loc, float Volume = 1.f, float Pitch = 1.f);

	/** The impact camera shake on Prisoner's camera, only if it is the local player */
	static void Kick(ACH_Prisoner* Prisoner, float Scale);

	/** A tiny freeze of the held tool / prop on the local player (hit-stop) plus a kick */
	static void HitStop(ACH_Prisoner* Prisoner, float Seconds, float KickScale = 0.25f);

	/** The shared glowing material (Color + Glow) and the plain painted one (Color); may be null if missing */
	static class UMaterialInterface* GlowMaterial();
	static class UMaterialInterface* PaintMaterial();

	/** A dynamic material on Mesh (slot 0) from the glow or paint material, with Color / Glow set; null-safe */
	static UMaterialInstanceDynamic* Paint(UStaticMeshComponent* Mesh, const FLinearColor& Color, float Glow = 0.f);

	/** Is this machine one that shows things (not a dedicated server) */
	static bool ShowsCosmetics(const UObject* WorldContext);
};
