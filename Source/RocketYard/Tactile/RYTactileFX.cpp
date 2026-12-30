#include "Tactile/RYTactileFX.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/MeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"

// ---------------------------------------------------------------------------------------------------------- presets

FRYBurstParams FRYBurstParams::Sparks(int32 InCount)
{
	FRYBurstParams P;
	P.Count = InCount; P.Color = FLinearColor(1.f, 0.62f, 0.22f); P.Glow = 18.f; P.Speed = 520.f; P.SpeedJitter = 0.6f;
	P.ConeDegrees = 55.f; P.Gravity = 900.f; P.Drag = 0.6f; P.Life = 0.45f; P.SizeCm = 1.1f; P.EndSizeScale = 0.15f;
	P.LightIntensity = 2200.f; P.LightColor = FLinearColor(1.f, 0.65f, 0.3f); P.LightRadius = 260.f;
	return P;
}

FRYBurstParams FRYBurstParams::WeldSparks(int32 InCount)
{
	FRYBurstParams P = Sparks(InCount);
	P.Color = FLinearColor(1.f, 0.85f, 0.55f); P.Glow = 26.f; P.Speed = 420.f; P.ConeDegrees = 70.f; P.Life = 0.55f;
	P.SizeCm = 0.9f; P.LightIntensity = 0.f; // the torch keeps its own blue-white arc light
	return P;
}

FRYBurstParams FRYBurstParams::Dust(const FLinearColor& Color, int32 InCount)
{
	FRYBurstParams P;
	P.Count = InCount; P.Color = Color; P.bSpheres = true; P.Speed = 140.f; P.SpeedJitter = 0.7f; P.ConeDegrees = 70.f;
	P.Gravity = -40.f; P.Drag = 2.2f; P.Life = 1.1f; P.SizeCm = 9.f; P.EndSizeScale = 2.4f;
	return P;
}

FRYBurstParams FRYBurstParams::Steam(int32 InCount)
{
	FRYBurstParams P;
	P.Count = InCount; P.Color = FLinearColor(0.92f, 0.94f, 0.96f); P.bSpheres = true; P.Speed = 260.f; P.SpeedJitter = 0.5f;
	P.ConeDegrees = 22.f; P.Gravity = -160.f; P.Drag = 2.4f; P.Life = 0.95f; P.SizeCm = 5.f; P.EndSizeScale = 4.f;
	return P;
}

FRYBurstParams FRYBurstParams::Smoke(const FLinearColor& Color, int32 InCount)
{
	FRYBurstParams P = Steam(InCount);
	P.Color = Color; P.Speed = 70.f; P.ConeDegrees = 25.f; P.Gravity = -90.f; P.Drag = 1.2f; P.Life = 1.8f; P.SizeCm = 7.f; P.EndSizeScale = 3.5f;
	return P;
}

FRYBurstParams FRYBurstParams::Chips(const FLinearColor& Color, int32 InCount)
{
	FRYBurstParams P;
	P.Count = InCount; P.Color = Color; P.Speed = 360.f; P.SpeedJitter = 0.5f; P.ConeDegrees = 60.f; P.Gravity = 980.f;
	P.Drag = 0.3f; P.Life = 0.75f; P.SizeCm = 3.2f; P.EndSizeScale = 0.35f;
	return P;
}

FRYBurstParams FRYBurstParams::Splash(int32 InCount)
{
	FRYBurstParams P;
	P.Count = InCount; P.Color = FLinearColor(0.75f, 0.88f, 0.95f); P.bSpheres = true; P.Speed = 330.f; P.SpeedJitter = 0.5f;
	P.ConeDegrees = 35.f; P.Gravity = 980.f; P.Drag = 0.4f; P.Life = 0.6f; P.SizeCm = 3.f; P.EndSizeScale = 0.4f;
	return P;
}

FRYBurstParams FRYBurstParams::Embers(int32 InCount)
{
	FRYBurstParams P = Sparks(InCount);
	P.Color = FLinearColor(1.f, 0.35f, 0.08f); P.Glow = 12.f; P.Speed = 110.f; P.ConeDegrees = 30.f; P.Gravity = -60.f;
	P.Drag = 0.8f; P.Life = 1.4f; P.SizeCm = 1.2f; P.EndSizeScale = 0.3f; P.LightIntensity = 0.f;
	return P;
}

FRYBurstParams FRYBurstParams::DustRing(const FLinearColor& Color, int32 InCount)
{
	FRYBurstParams P = Dust(Color, InCount);
	// grit thrown out along the surface (the cone is almost flat); the fallback bits are opaque, so they stay small and
	// shrink away rather than grow into balls
	P.ConeDegrees = 86.f; P.Speed = 340.f; P.SpeedJitter = 0.45f; P.Drag = 2.6f; P.Gravity = 200.f; P.Life = 0.55f;
	P.SizeCm = 2.2f; P.EndSizeScale = 0.2f;
	return P;
}

// ---------------------------------------------------------------------------------------------------------- springs

namespace
{
	template <typename T>
	void StepSpring(T& Value, T& Velocity, const T& Target, float DeltaSeconds, float FrequencyHz, float Damping)
	{
		// semi-implicit Euler, sub-stepped so a long frame (hitch, hit-stop) cannot blow it up
		const float Omega = 2.f * PI * FMath::Max(0.05f, FrequencyHz);
		const float K = Omega * Omega;
		const float C = 2.f * FMath::Max(0.f, Damping) * Omega;
		float Left = FMath::Clamp(DeltaSeconds, 0.f, 0.25f);
		while (Left > 0.f)
		{
			const float H = FMath::Min(Left, 1.f / 240.f);
			Velocity += ((Target - Value) * K - Velocity * C) * H;
			Value += Velocity * H;
			Left -= H;
		}
	}
}

float FRYSpring::Update(float Target, float DeltaSeconds, float FrequencyHz, float Damping)
{
	StepSpring(Value, Velocity, Target, DeltaSeconds, FrequencyHz, Damping);
	return Value;
}

FVector FRYSpringVector::Update(const FVector& Target, float DeltaSeconds, float FrequencyHz, float Damping)
{
	StepSpring(Value, Velocity, Target, DeltaSeconds, FrequencyHz, Damping);
	return Value;
}

// ---------------------------------------------------------------------------------------------------------- feel camera

namespace
{
	// kicks are tuned so the view reaches about the asked offset: the impulse is the offset times this per Hz
	constexpr float FeelFrequency = 7.f;
	constexpr float FeelDamping = 0.55f;
	constexpr float KickToSpeed = 2.f * PI * FeelFrequency * 1.25f;
}

void URYFeelShakePattern::AddKick(const FVector& LocCm, const FRotator& RotDeg)
{
	IdleSeconds = 0.f; // new activity: it does not end this frame
	Loc.Kick(LocCm * KickToSpeed);
	Rot.Kick(FVector(RotDeg.Pitch, RotDeg.Yaw, RotDeg.Roll) * KickToSpeed);
}

void URYFeelShakePattern::AddFovPunch(float Degrees)
{
	IdleSeconds = 0.f;
	Fov.Kick(Degrees * KickToSpeed * 0.8f);
	// stacked punches (a key held, a scroll wheel) cannot throw the FOV further than one full punch can
	const float MaxSpeed = MaxFovOffset * KickToSpeed * 0.8f;
	Fov.Velocity = FMath::Clamp(Fov.Velocity, -MaxSpeed, MaxSpeed);
}

void URYFeelShakePattern::HoldTremor(float Amount)
{
	if (bStopping)
	{
		return; // blending out: no new tremor
	}
	IdleSeconds = 0.f;
	Tremor = FMath::Max(Tremor, FMath::Clamp(Amount, 0.f, 1.f));
}

void URYFeelShakePattern::Flash(const FLinearColor& Color, float Strength, float Seconds)
{
	IdleSeconds = 0.f;
	FlashColor = Color;
	FlashStrength = FMath::Clamp(Strength, 0.f, 1.f);
	FlashSeconds = FMath::Max(0.05f, Seconds);
	FlashAge = 0.f;
}

void URYFeelShakePattern::GetShakePatternInfoImpl(FCameraShakeInfo& OutInfo) const
{
	// open-ended: it lives while kicks keep coming and ends itself when everything has settled (IsFinishedImpl)
	OutInfo.Duration = FCameraShakeDuration::Infinite();
}

void URYFeelShakePattern::ResetFeel()
{
	Loc.Snap(FVector::ZeroVector);
	Rot.Snap(FVector::ZeroVector);
	Fov.Snap(0.f);
	Tremor = 0.f;
	FlashStrength = 0.f;
	FlashAge = 10.f;
	IdleSeconds = 0.f;
	bStopping = false;
}

void URYFeelShakePattern::StartShakePatternImpl(const FCameraShakePatternStartParams& Params)
{
	// a pooled instance may come back with the last run's springs: start from rest (unless it is restarted while
	// still running: then the kick that restarted it keeps going)
	if (!Params.bIsRestarting)
	{
		ResetFeel();
	}
	bStopping = false;
}

bool URYFeelShakePattern::IsSettled() const
{
	return Loc.Value.SizeSquared() < 1e-4f && Loc.Velocity.SizeSquared() < 1e-2f
		&& Rot.Value.SizeSquared() < 1e-4f && Rot.Velocity.SizeSquared() < 1e-2f
		&& FMath::Abs(Fov.Value) < 0.01f && FMath::Abs(Fov.Velocity) < 0.1f
		&& Tremor <= 0.f && FlashAge >= FlashSeconds;
}

bool URYFeelShakePattern::IsFinishedImpl() const
{
	// a moment at rest ends it (no shake ticking for nothing); a stop ends it as soon as it has settled
	return bStopping ? IsSettled() : IdleSeconds > 0.3f;
}

void URYFeelShakePattern::StopShakePatternImpl(const FCameraShakePatternStopParams& Params)
{
	if (Params.bImmediately)
	{
		ResetFeel();
		return;
	}
	// blend out: no new tremor, the springs settle, the flash fades on its own curve
	bStopping = true;
	Tremor = 0.f;
}

void URYFeelShakePattern::UpdateShakePatternImpl(const FCameraShakePatternUpdateParams& Params, FCameraShakePatternUpdateResult& OutResult)
{
	const float Dt = Params.DeltaTime;
	Time += Dt;
	Loc.Update(FVector::ZeroVector, Dt, FeelFrequency, FeelDamping);
	Rot.Update(FVector::ZeroVector, Dt, FeelFrequency, FeelDamping);
	Fov.Update(0.f, Dt, FeelFrequency * 0.6f, 0.7f);
	// the tremor fades unless it is held every frame
	const FVector Shiver = URYTactileFX::Tremor(Time * 1.6f, Tremor, 3.f);
	Tremor = FMath::Max(0.f, Tremor - Dt * 3.f);

	// the scale is applied here (the camera manager's shake scale, an accessibility setting), then the FOV is bounded
	const float Scale = Params.GetTotalScale();
	OutResult.Flags |= ECameraShakePatternUpdateResultFlags::SkipAutoScale;
	OutResult.Location = (Loc.Value + FVector(0.f, Shiver.Y * 0.35f, Shiver.Z * 0.35f)) * Scale;
	OutResult.Rotation = FRotator(Rot.Value.X + Shiver.X * 0.35f, Rot.Value.Y, Rot.Value.Z + Shiver.Y * 0.25f) * Scale;
	OutResult.FOV = FMath::Clamp(Fov.Value * Scale, -MaxFovOffset, MaxFovOffset);

	FlashAge += Dt;
	if (FlashAge < FlashSeconds && FlashStrength > 0.f)
	{
		// the whole flash (tint and vignette) blends in and out with one weight: no pop when it ends
		const float A = 1.f - FlashAge / FlashSeconds;
		const float W = FMath::Clamp(FlashStrength * A * A * Scale, 0.f, 1.f);
		OutResult.PostProcessSettings.bOverride_SceneColorTint = true;
		OutResult.PostProcessSettings.SceneColorTint = FlashColor;
		OutResult.PostProcessSettings.bOverride_VignetteIntensity = true;
		OutResult.PostProcessSettings.VignetteIntensity = 1.3f;
		OutResult.PostProcessBlendWeight = W;
	}

	IdleSeconds = IsSettled() ? IdleSeconds + Dt : 0.f;
}

URYFeelCameraShake::URYFeelCameraShake(const FObjectInitializer& ObjectInitializer)
	: Super(ObjectInitializer)
{
	bSingleInstance = true;
	SetRootShakePattern(CreateDefaultSubobject<URYFeelShakePattern>(TEXT("FeelPattern")));
}

// ---------------------------------------------------------------------------------------------------------- burst

ARYCosmeticBurst::ARYCosmeticBurst()
{
	PrimaryActorTick.bCanEverTick = true;
	SetReplicates(false);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ARYCosmeticBurst::Start(const FRYBurstParams& InParams, const FVector& Normal)
{
	Params = InParams;
	UStaticMesh* Shape = LoadObject<UStaticMesh>(nullptr, Params.bSpheres ? TEXT("/Engine/BasicShapes/Sphere.Sphere") : TEXT("/Engine/BasicShapes/Cube.Cube"));
	UMaterialInterface* Base = Params.Glow > 0.f ? URYTactileFX::GlowMaterial() : URYTactileFX::PaintMaterial();
	if (Base)
	{
		MID = UMaterialInstanceDynamic::Create(Base, this);
		if (MID)
		{
			MID->SetVectorParameterValue(TEXT("Color"), Params.Color);
			MID->SetScalarParameterValue(TEXT("Glow"), Params.Glow);
		}
	}
	const FVector N = Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	const int32 N_Bits = FMath::Clamp(Params.Count, 1, 32);
	for (int32 i = 0; i < N_Bits; ++i)
	{
		FBit Bit;
		Bit.Mesh = NewObject<UStaticMeshComponent>(this);
		Bit.Mesh->SetStaticMesh(Shape);
		Bit.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Bit.Mesh->SetCastShadow(false);
		if (MID)
		{
			Bit.Mesh->SetMaterial(0, MID);
		}
		Bit.Mesh->SetupAttachment(RootComponent);
		Bit.Mesh->RegisterComponent();
		Bit.Mesh->SetWorldLocation(GetActorLocation() + FMath::VRand() * Params.SizeCm * 0.5f);
		Bit.Mesh->SetWorldScale3D(FVector(Params.SizeCm / 100.f));
		const FVector Dir = FMath::VRandCone(N, FMath::DegreesToRadians(FMath::Clamp(Params.ConeDegrees, 1.f, 179.f)));
		Bit.Velocity = Dir * Params.Speed * (1.f + FMath::FRandRange(-Params.SpeedJitter, Params.SpeedJitter));
		Bit.Spin = FRotator(FMath::FRandRange(-720.f, 720.f), FMath::FRandRange(-720.f, 720.f), 0.f);
		Bit.LifeScale = FMath::FRandRange(0.7f, 1.15f);
		Bits.Add(Bit);
	}
	if (Params.LightIntensity > 0.f)
	{
		Light = NewObject<UPointLightComponent>(this);
		Light->SetupAttachment(RootComponent);
		Light->RegisterComponent();
		Light->SetIntensityUnits(ELightUnits::Lumens);
		Light->SetIntensity(Params.LightIntensity);
		Light->SetLightColor(Params.LightColor);
		Light->SetAttenuationRadius(Params.LightRadius);
		Light->SetCastShadows(false);
	}
	SetLifeSpan(Params.Life * 1.3f + 0.2f);
}

void ARYCosmeticBurst::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	const float DragK = FMath::Clamp(1.f - Params.Drag * DeltaSeconds, 0.f, 1.f);
	for (FBit& Bit : Bits)
	{
		if (!Bit.Mesh)
		{
			continue;
		}
		const float A = FMath::Clamp(Age / FMath::Max(0.05f, Params.Life * Bit.LifeScale), 0.f, 1.f);
		if (A >= 1.f)
		{
			Bit.Mesh->SetVisibility(false);
			continue;
		}
		Bit.Velocity.Z -= Params.Gravity * DeltaSeconds;
		Bit.Velocity *= DragK;
		Bit.Mesh->AddWorldOffset(Bit.Velocity * DeltaSeconds);
		Bit.Mesh->AddLocalRotation(Bit.Spin * DeltaSeconds);
		Bit.Mesh->SetWorldScale3D(FVector(Params.SizeCm / 100.f * FMath::Lerp(1.f, Params.EndSizeScale, A)));
	}
	if (Light)
	{
		const float LA = FMath::Clamp(Age / 0.12f, 0.f, 1.f);
		Light->SetIntensity(Params.LightIntensity * (1.f - LA));
	}
	if (MID && Params.Glow > 0.f)
	{
		MID->SetScalarParameterValue(TEXT("Glow"), Params.Glow * FMath::Clamp(1.f - Age / FMath::Max(0.05f, Params.Life), 0.f, 1.f));
	}
}

// ---------------------------------------------------------------------------------------------------------- flash

ARYLightFlash::ARYLightFlash()
{
	PrimaryActorTick.bCanEverTick = true;
	SetReplicates(false);
	Light = CreateDefaultSubobject<UPointLightComponent>(TEXT("Light"));
	RootComponent = Light;
	Light->SetIntensityUnits(ELightUnits::Lumens);
	Light->SetCastShadows(false);
}

void ARYLightFlash::Start(const FLinearColor& Color, float Intensity, float Radius, float InDuration, float InFlicker)
{
	PeakIntensity = Intensity;
	Duration = FMath::Max(0.03f, InDuration);
	Flicker = FMath::Clamp(InFlicker, 0.f, 1.f);
	Light->SetLightColor(Color);
	Light->SetAttenuationRadius(Radius);
	Light->SetIntensity(Intensity);
	SetLifeSpan(Duration + 0.1f);
}

void ARYLightFlash::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	const float A = FMath::Clamp(Age / Duration, 0.f, 1.f);
	const float F = 1.f - Flicker * FMath::FRand();
	Light->SetIntensity(PeakIntensity * (1.f - A * A) * F);
}

// ---------------------------------------------------------------------------------------------------------- sound

namespace RYStockSfx
{
	/** G-345: the recordings behind ERYProcSfx, /Game/Audio/Tactile/SFX_Tactile_<name>_<01..Num>; one of them at random */
	USoundBase* Pick(ERYProcSfx Type)
	{
		struct FStock
		{
			const TCHAR* Name;
			int32 Num;
		};
		static const FStock Stock[] = {
			{ nullptr, 0 }, // None
			{ TEXT("Ratchet"), 2 }, { TEXT("Click"), 3 }, { TEXT("Hiss"), 1 }, { TEXT("Arc"), 3 }, { TEXT("Sizzle"), 2 }, { TEXT("Crack"), 3 },
			{ TEXT("Thud"), 3 }, { TEXT("Squeak"), 2 }, { TEXT("Rustle"), 2 }, { TEXT("Splash"), 2 }, { TEXT("Pump"), 2 }, { TEXT("Strain"), 2 } };
		static_assert(UE_ARRAY_COUNT(Stock) == static_cast<int32>(ERYProcSfx::Strain) + 1, "every ERYProcSfx needs its recordings");
		const FStock& Of = Stock[FMath::Clamp(static_cast<int32>(Type), 0, static_cast<int32>(UE_ARRAY_COUNT(Stock)) - 1)];
		if (Of.Num == 0)
		{
			return nullptr;
		}
		const FString Asset = FString::Printf(TEXT("SFX_Tactile_%s_%02d"), Of.Name, FMath::RandRange(1, Of.Num));
		return URYTactileFX::FindSound(*FString::Printf(TEXT("/Game/Audio/Tactile/%s.%s"), *Asset, *Asset));
	}
}

// ---------------------------------------------------------------------------------------------------------- library

bool URYTactileFX::ShowsCosmetics(const UObject* WorldContext)
{
	const UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	return World && World->GetNetMode() != NM_DedicatedServer;
}

UMaterialInterface* URYTactileFX::GlowMaterial()
{
	static TWeakObjectPtr<UMaterialInterface> Cached;
	if (!Cached.IsValid())
	{
		Cached = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Ships/Shared/M_BoatGlow.M_BoatGlow"));
	}
	return Cached.Get();
}

UMaterialInterface* URYTactileFX::PaintMaterial()
{
	static TWeakObjectPtr<UMaterialInterface> Cached;
	if (!Cached.IsValid())
	{
		Cached = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	}
	return Cached.Get();
}

UMaterialInstanceDynamic* URYTactileFX::Paint(UStaticMeshComponent* Mesh, const FLinearColor& Color, float Glow)
{
	if (!Mesh)
	{
		return nullptr;
	}
	UMaterialInterface* Base = Glow > 0.f ? GlowMaterial() : PaintMaterial();
	if (!Base)
	{
		return nullptr;
	}
	UMaterialInstanceDynamic* M = UMaterialInstanceDynamic::Create(Base, Mesh);
	if (M)
	{
		M->SetVectorParameterValue(TEXT("Color"), Color);
		M->SetScalarParameterValue(TEXT("Glow"), Glow);
		Mesh->SetMaterial(0, M);
	}
	return M;
}

void URYTactileFX::Burst(const UObject* WorldContext, const FVector& Loc, const FVector& Normal, const FRYBurstParams& Params, UNiagaraSystem* Niagara)
{
	if (!ShowsCosmetics(WorldContext))
	{
		return;
	}
	UWorld* World = WorldContext->GetWorld();
	if (Niagara)
	{
		UNiagaraFunctionLibrary::SpawnSystemAtLocation(World, Niagara, Loc, Normal.Rotation());
		return;
	}
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ARYCosmeticBurst* B = World->SpawnActor<ARYCosmeticBurst>(ARYCosmeticBurst::StaticClass(), Loc, FRotator::ZeroRotator, SP))
	{
		B->Start(Params, Normal);
	}
}

void URYTactileFX::Flash(const UObject* WorldContext, const FVector& Loc, const FLinearColor& Color, float Intensity, float Radius, float Duration, float Flicker)
{
	if (!ShowsCosmetics(WorldContext))
	{
		return;
	}
	FActorSpawnParameters SP;
	SP.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	if (ARYLightFlash* F = WorldContext->GetWorld()->SpawnActor<ARYLightFlash>(ARYLightFlash::StaticClass(), Loc, FRotator::ZeroRotator, SP))
	{
		F->Start(Color, Intensity, Radius, Duration, Flicker);
	}
}

void URYTactileFX::Sound(const UObject* WorldContext, USoundBase* Asset, ERYProcSfx Fallback, const FVector& Loc, float Volume, float Pitch)
{
	if (!ShowsCosmetics(WorldContext))
	{
		return;
	}
	UWorld* World = WorldContext->GetWorld();
	static TWeakObjectPtr<USoundAttenuation> Attenuation;
	if (!Attenuation.IsValid())
	{
		Attenuation = LoadObject<USoundAttenuation>(nullptr, TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
	}
	if (Asset)
	{
		UGameplayStatics::PlaySoundAtLocation(World, Asset, Loc, Volume, Pitch, 0.f, Attenuation.Get());
	}
	else if (USoundBase* Stock = RYStockSfx::Pick(Fallback))
	{
		UGameplayStatics::PlaySoundAtLocation(World, Stock, Loc, Volume, FMath::Clamp(Pitch, 0.4f, 2.5f), 0.f, Attenuation.Get());
	}
}

void URYTactileFX::Kick(ACH_Prisoner* Prisoner, float Scale)
{
	if (!Prisoner || !Prisoner->IsLocallyControlled() || Scale <= 0.f)
	{
		return;
	}
	if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
	{
		if (PC->PlayerCameraManager)
		{
			PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), Scale);
		}
	}
}

void URYTactileFX::HitStop(ACH_Prisoner* Prisoner, float Seconds, float KickScale)
{
	if (!Prisoner || !Prisoner->IsLocallyControlled())
	{
		return;
	}
	if (URYTactileComponent* T = Prisoner->FindComponentByClass<URYTactileComponent>())
	{
		T->LocalHitStop(Seconds);
	}
	Kick(Prisoner, KickScale);
}

// ---------------------------------------------------------------------------------------------------------- G-19 feel

namespace
{
	// one feel shake per camera (it ends itself when idle; Feel starts it again)
	TMap<TWeakObjectPtr<APlayerCameraManager>, TWeakObjectPtr<UCameraShakeBase>> GFeelShakes;

	APlayerCameraManager* LocalCameraOf(const ACH_Prisoner* Prisoner)
	{
		if (!Prisoner || !Prisoner->IsLocallyControlled())
		{
			return nullptr;
		}
		const APlayerController* PC = Cast<APlayerController>(Prisoner->GetController());
		return PC ? PC->PlayerCameraManager.Get() : nullptr;
	}

	UCameraShakeBase* RunningFeel(APlayerCameraManager* PCM)
	{
		const TWeakObjectPtr<UCameraShakeBase>* Found = PCM ? GFeelShakes.Find(PCM) : nullptr;
		UCameraShakeBase* Shake = Found ? Found->Get() : nullptr;
		return Shake && Shake->IsActive() ? Shake : nullptr;
	}
}

URYFeelShakePattern* URYTactileFX::Feel(ACH_Prisoner* Prisoner)
{
	APlayerCameraManager* PCM = ShowsCosmetics(Prisoner) ? LocalCameraOf(Prisoner) : nullptr;
	if (!PCM)
	{
		return nullptr;
	}
	if (UCameraShakeBase* Shake = RunningFeel(PCM))
	{
		URYFeelShakePattern* F = Cast<URYFeelShakePattern>(Shake->GetRootShakePattern());
		if (!F || !F->IsStopping())
		{
			return F;
		}
		// blending out after a stop and wanted again: restart it in place (the springs carry on)
	}
	for (auto It = GFeelShakes.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid() || !It.Value().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	UCameraShakeBase* Shake = PCM->StartCameraShake(URYFeelCameraShake::StaticClass(), 1.f);
	if (!Shake)
	{
		return nullptr;
	}
	GFeelShakes.Add(PCM, Shake);
	return Cast<URYFeelShakePattern>(Shake->GetRootShakePattern());
}

void URYTactileFX::StopFeel(ACH_Prisoner* Prisoner, bool bImmediately)
{
	APlayerCameraManager* PCM = LocalCameraOf(Prisoner);
	if (UCameraShakeBase* Shake = RunningFeel(PCM))
	{
		PCM->StopCameraShake(Shake, bImmediately);
	}
}

bool URYTactileFX::IsFeelRunning(ACH_Prisoner* Prisoner)
{
	return RunningFeel(LocalCameraOf(Prisoner)) != nullptr;
}

void URYTactileFX::CameraKick(ACH_Prisoner* Prisoner, const FVector& LocCm, const FRotator& RotDeg)
{
	if (URYFeelShakePattern* F = Feel(Prisoner))
	{
		F->AddKick(LocCm, RotDeg);
	}
}

void URYTactileFX::FovPunch(ACH_Prisoner* Prisoner, float Degrees)
{
	if (URYFeelShakePattern* F = Feel(Prisoner))
	{
		F->AddFovPunch(Degrees);
	}
}

void URYTactileFX::CameraTremor(ACH_Prisoner* Prisoner, float Amount)
{
	if (Amount <= 0.f)
	{
		return;
	}
	if (URYFeelShakePattern* F = Feel(Prisoner))
	{
		F->HoldTremor(Amount);
	}
}

void URYTactileFX::ScreenFlash(ACH_Prisoner* Prisoner, const FLinearColor& Color, float Strength, float Seconds)
{
	if (URYFeelShakePattern* F = Feel(Prisoner))
	{
		F->Flash(Color, Strength, Seconds);
	}
}

void URYTactileFX::ShakeNearby(const UObject* WorldContext, const FVector& Loc, float Radius, float Scale, const AActor* Except)
{
	if (!ShowsCosmetics(WorldContext) || Radius <= 0.f || Scale <= 0.f)
	{
		return;
	}
	for (FConstPlayerControllerIterator It = WorldContext->GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APlayerController* PC = It->Get();
		ACH_Prisoner* P = PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (!P || P == Except)
		{
			continue;
		}
		const float D = FVector::Dist(P->GetActorLocation(), Loc);
		if (D < Radius)
		{
			Kick(P, Scale * FMath::Square(1.f - D / Radius));
		}
	}
}

FVector URYTactileFX::Tremor(float Time, float Amount, float Seed)
{
	if (Amount <= 0.f)
	{
		return FVector::ZeroVector;
	}
	// incommensurate frequencies: never visibly repeats, stays smooth
	const float T = Time + Seed * 7.31f;
	return FVector(
		FMath::Sin(T * 37.f) * 0.55f + FMath::Sin(T * 23.3f + 1.1f) * 0.3f + FMath::Sin(T * 61.7f + 2.3f) * 0.15f,
		FMath::Sin(T * 41.f + 0.7f) * 0.55f + FMath::Sin(T * 19.1f + 2.9f) * 0.3f + FMath::Sin(T * 67.3f + 0.4f) * 0.15f,
		FMath::Sin(T * 33.f + 1.9f) * 0.55f + FMath::Sin(T * 27.7f + 0.2f) * 0.3f + FMath::Sin(T * 53.9f + 1.6f) * 0.15f) * Amount;
}

void URYTactileFX::SoundThrottled(const UObject* WorldContext, FRYSoundThrottle& Throttle, float MinInterval, USoundBase* Asset, ERYProcSfx Fallback, const FVector& Loc, float Volume, float Pitch)
{
	if (!ShowsCosmetics(WorldContext))
	{
		return;
	}
	if (Throttle.TryPlay(WorldContext->GetWorld()->GetTimeSeconds(), MinInterval))
	{
		Sound(WorldContext, Asset, Fallback, Loc, Volume, Pitch);
	}
}

void URYTactileFX::Puff(const UObject* WorldContext, const FVector& Loc, const FVector& SurfaceNormal, const FLinearColor& Color, float Scale)
{
	if (!ShowsCosmetics(WorldContext))
	{
		return;
	}
	const FVector N = SurfaceNormal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector);
	FRYBurstParams Ring = FRYBurstParams::DustRing(Color, FMath::Clamp(FMath::RoundToInt(14.f * Scale), 4, 28));
	Ring.SizeCm *= Scale;
	Ring.Speed *= FMath::Sqrt(Scale);
	Burst(WorldContext, Loc, N, Ring);
	FRYBurstParams Rise = FRYBurstParams::Dust(Color * 1.1f, FMath::Clamp(FMath::RoundToInt(5.f * Scale), 2, 12));
	Rise.ConeDegrees = 30.f;
	Rise.SizeCm = 2.5f * Scale; // small, shrinking: a puff of grit, not opaque balls
	Rise.EndSizeScale = 0.3f;
	Rise.Life = 0.7f;
	Burst(WorldContext, Loc, N, Rise);
}

int32 URYTactileFX::StowViewTools(ACH_Prisoner* Prisoner, bool bStow)
{
	// what this module hid, per prisoner: exactly those (and only those) are shown again. Entries of pawns that are
	// gone are dropped on every call, so the map never keeps a destroyed pawn.
	static TMap<TWeakObjectPtr<ACH_Prisoner>, TArray<TWeakObjectPtr<USceneComponent>>> Stowed;
	for (auto It = Stowed.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	if (!IsValid(Prisoner))
	{
		return 0;
	}
	if (!bStow)
	{
		TArray<TWeakObjectPtr<USceneComponent>> Hidden;
		Stowed.RemoveAndCopyValue(Prisoner, Hidden);
		for (const TWeakObjectPtr<USceneComponent>& C : Hidden)
		{
			if (C.IsValid())
			{
				C->SetHiddenInGame(false);
			}
		}
		return 0;
	}
	if (const TArray<TWeakObjectPtr<USceneComponent>>* Already = Stowed.Find(Prisoner))
	{
		return Already->Num(); // stowed already: nothing hidden twice
	}
	if (!Prisoner->IsLocallyControlled())
	{
		return 0;
	}
	USceneComponent* ViewCamera = nullptr;
	TInlineComponentArray<USceneComponent*> Scene(Prisoner);
	for (USceneComponent* C : Scene)
	{
		if (C && C->GetFName() == TEXT("FirstPersonCamera"))
		{
			ViewCamera = C;
			break;
		}
	}
	if (!ViewCamera)
	{
		return 0;
	}
	const URYTactileComponent* T = Prisoner->FindComponentByClass<URYTactileComponent>();
	const UStaticMeshComponent* HeldProp = T ? T->GetHeldProp() : nullptr;
	TArray<USceneComponent*> Children;
	ViewCamera->GetChildrenComponents(true, Children);
	TArray<TWeakObjectPtr<USceneComponent>>& Hidden = Stowed.Add(Prisoner);
	for (USceneComponent* C : Children)
	{
		// only the prisoner's own meshes (a carried actor and the flashlight beam are left alone), never the
		// station's own prop, and nothing already hidden; one by one (no propagation), so restoring is exact
		if (Cast<UMeshComponent>(C) && C->GetOwner() == Prisoner && C != HeldProp && !C->bHiddenInGame)
		{
			C->SetHiddenInGame(true);
			Hidden.Add(C);
		}
	}
	return Hidden.Num();
}

USoundBase* URYTactileFX::FindSound(const TCHAR* Path)
{
	if (!Path || !*Path)
	{
		return nullptr;
	}
	// found assets are kept weakly (loaded again if unloaded); a missing asset is remembered and not looked up again
	static TMap<FString, TWeakObjectPtr<USoundBase>> Cache;
	static TSet<FString> Missing;
	const FString Key(Path);
	if (const TWeakObjectPtr<USoundBase>* Found = Cache.Find(Key); Found && Found->IsValid())
	{
		return Found->Get();
	}
	if (Missing.Contains(Key))
	{
		return nullptr;
	}
	USoundBase* S = LoadObject<USoundBase>(nullptr, Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
	if (S)
	{
		Cache.Add(Key, S);
	}
	else
	{
		Missing.Add(Key);
	}
	return S;
}
