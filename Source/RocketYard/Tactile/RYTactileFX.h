// Rocket Yard - G-15: feedback for hands-on work, safe without any art asset.
// Every call is cosmetic, local to the machine that calls it (multicasts call it on each machine) and a no-op on a
// dedicated server. An optional Niagara system / sound asset is used when given; otherwise a code fallback runs:
// small glowing cubes for sparks, soft spheres for dust / steam / smoke, a fading point light for flashes and a
// procedurally generated sound (ratchet, hiss, arc, sizzle...).
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraShakeBase.h"
#include "GameFramework/Actor.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "RYTactileFX.generated.h"

class ACH_Prisoner;
class APlayerController;
class UMaterialInstanceDynamic;
class UNiagaraSystem;
class UPointLightComponent;
class USoundBase;
class UStaticMeshComponent;

/** The stock sounds for what has no asset of its own: recordings in /Game/Audio/Tactile (G-345) */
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
	/** G-19: a low ring of dust thrown sideways along the surface (a slam, a heavy drop) */
	static FRYBurstParams DustRing(const FLinearColor& Color = FLinearColor(0.62f, 0.52f, 0.40f), int32 Count = 14);
};

// ---------------------------------------------------------------------------------------------------------------
// G-19: "game feel" building blocks for every minigame. All cosmetic and local.
// ---------------------------------------------------------------------------------------------------------------

/**
 * A damped spring for one cosmetic value (an arm angle, a lean, a camera offset). Unlike FInterpTo it keeps a
 * velocity, so a target that jumps in network steps is followed smoothly, and a Kick (velocity impulse) gives the
 * "impact -> overshoot -> settle" follow-through. Damping 1 = critically damped (no overshoot from target changes),
 * below 1 = bouncy. Stable for any frame time (sub-stepped).
 */
struct ROCKETYARD_API FRYSpring
{
	float Value = 0.f;
	float Velocity = 0.f;

	/** Moves Value towards Target; returns Value */
	float Update(float Target, float DeltaSeconds, float FrequencyHz = 4.f, float Damping = 1.f);
	/** Adds speed (units per second) */
	void Kick(float Speed) { Velocity += Speed; }
	void Snap(float NewValue) { Value = NewValue; Velocity = 0.f; }
};

/** FRYSpring for vectors (a camera offset, a hand position) */
struct ROCKETYARD_API FRYSpringVector
{
	FVector Value = FVector::ZeroVector;
	FVector Velocity = FVector::ZeroVector;

	FVector Update(const FVector& Target, float DeltaSeconds, float FrequencyHz = 4.f, float Damping = 1.f);
	void Kick(const FVector& Speed) { Velocity += Speed; }
	void Snap(const FVector& NewValue) { Value = NewValue; Velocity = FVector::ZeroVector; }
};

/** Lets a repeated sound (a press, a creak) play at most every MinInterval seconds */
struct ROCKETYARD_API FRYSoundThrottle
{
	double LastTime = -100.0;
	/** True (and remembers Now) when MinInterval has passed since the last accepted call */
	bool TryPlay(double Now, float MinInterval)
	{
		if (Now - LastTime < MinInterval)
		{
			return false;
		}
		LastTime = Now;
		return true;
	}
};

/**
 * G-19: the local player's "feel" camera layer: a camera shake whose pattern sums spring-driven kicks (location in
 * camera space, rotation), an FOV punch, a sustained tremor and a coloured screen flash (post process).
 * Use it through URYTactileFX::CameraKick / FovPunch / CameraTremor / ScreenFlash; one instance per camera.
 * It finishes by itself once everything has settled (the next kick starts it again), follows the shake scale the
 * camera manager passes down, keeps the FOV offset within +-MaxFovOffset and blends out on a non-immediate stop.
 */
UCLASS()
class ROCKETYARD_API URYFeelShakePattern : public UCameraShakePattern
{
	GENERATED_BODY()

public:
	/** Camera-space offset (X forward, Y right, Z up, cm) and view rotation, as spring impulses: the view moves out by
	 *  roughly this much and springs back with a little overshoot */
	void AddKick(const FVector& LocCm, const FRotator& RotDeg);
	/** Degrees added to the FOV for a moment (negative = zoom in, a "punch" towards the action) */
	void AddFovPunch(float Degrees);
	/** A trembling view (0..1); hold it by calling every frame, it fades by itself */
	void HoldTremor(float Amount);
	/** Tints the screen for a moment (Strength 0..1) */
	void Flash(const FLinearColor& Color, float Strength, float Seconds);
	/** Read back for tests / debug: the summed offsets right now */
	float GetFovOffset() const { return Fov.Value; }
	FVector GetLocOffset() const { return Loc.Value; }

	/** The FOV offset never goes past this (degrees, either way), however many punches stack */
	static constexpr float MaxFovOffset = 8.f;
	/** Blending out after a non-immediate stop (URYTactileFX::Feel starts it again on new use) */
	bool IsStopping() const { return bStopping; }

private:
	virtual void GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const override;
	virtual void StartShakePatternImpl(const FCameraShakePatternStartParams& Params) override;
	virtual void UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult) override;
	virtual bool IsFinishedImpl() const override;
	virtual void StopShakePatternImpl(const FCameraShakePatternStopParams& Params) override;
	void ResetFeel();
	bool IsSettled() const;

	/** Seconds everything has been at rest (finishes after a moment), and a non-immediate stop asked for */
	float IdleSeconds = 0.f;
	bool bStopping = false;
	FRYSpringVector Loc;
	FRYSpringVector Rot; // X pitch, Y yaw, Z roll
	FRYSpring Fov;
	float Tremor = 0.f;
	float Time = 0.f;
	FLinearColor FlashColor = FLinearColor::White;
	float FlashStrength = 0.f;
	float FlashSeconds = 0.3f;
	float FlashAge = 10.f;
};

/** The camera shake that carries URYFeelShakePattern (started on demand by URYTactileFX::Feel, ends when idle) */
UCLASS()
class ROCKETYARD_API URYFeelCameraShake : public UCameraShakeBase
{
	GENERATED_BODY()

public:
	URYFeelCameraShake(const FObjectInitializer& ObjectInitializer);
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

	/** Plays Asset if given, else the stock recording (None = silent) */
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

	// ---- G-19: game feel (all local, all null-safe; the prisoner calls do nothing unless it is the local player) ----

	/** The feel layer on the local player's camera (started on first use); null if Prisoner is not the local player */
	static URYFeelShakePattern* Feel(ACH_Prisoner* Prisoner);

	/** Ends the local player's feel layer (blends out unless bImmediately); for a station's session end */
	static void StopFeel(ACH_Prisoner* Prisoner, bool bImmediately = false);

	/** Tests: whether the local player's feel layer is running right now (it ends by itself when idle) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Tactile")
	static bool IsFeelRunning(ACH_Prisoner* Prisoner);

	/** A small view jolt: camera-space offset (X forward = towards what you look at) and rotation, sprung back */
	static void CameraKick(ACH_Prisoner* Prisoner, const FVector& LocCm, const FRotator& RotDeg = FRotator::ZeroRotator);

	/** FOV punch in degrees (negative = zoom in) */
	static void FovPunch(ACH_Prisoner* Prisoner, float Degrees);

	/** Sustained view tremor 0..1 (call every frame while it should last) */
	static void CameraTremor(ACH_Prisoner* Prisoner, float Amount);

	/** A coloured screen flash (red = hurt / cramp, white = impact, gold = win) */
	static void ScreenFlash(ACH_Prisoner* Prisoner, const FLinearColor& Color, float Strength = 0.5f, float Seconds = 0.3f);

	/** The impact shake (Kick) on every local player within Radius of Loc, weaker with distance; Except is skipped */
	static void ShakeNearby(const UObject* WorldContext, const FVector& Loc, float Radius, float Scale, const AActor* Except = nullptr);

	/** Smooth pseudo-random tremor offset (3 sines per axis), amplitude ~Amount cm; Seed separates two trembling things */
	static FVector Tremor(float Time, float Amount, float Seed = 0.f);

	/** Sound() at most every MinInterval seconds per Throttle */
	static void SoundThrottled(const UObject* WorldContext, FRYSoundThrottle& Throttle, float MinInterval, USoundBase* Asset, ERYProcSfx Fallback, const FVector& Loc, float Volume = 1.f, float Pitch = 1.f);

	/** A dust puff where something heavy hit a surface: a ring of dust along the surface + a few rising puffs */
	static void Puff(const UObject* WorldContext, const FVector& Loc, const FVector& SurfaceNormal, const FLinearColor& Color = FLinearColor(0.62f, 0.52f, 0.40f), float Scale = 1.f);

	/** Owning client: puts away (bStow) / brings back what hangs in front of the first-person camera (the tool, the
	 *  first-person arm, the reel) while the hands work at a station without a held prop. The station's held prop
	 *  (URYTactileComponent) is left alone. Returns the number of meshes hidden. */
	static int32 StowViewTools(ACH_Prisoner* Prisoner, bool bStow);

	/** The sound asset at Path (cached, misses too; null if Path is empty or the asset is missing) */
	static USoundBase* FindSound(const TCHAR* Path);
};
