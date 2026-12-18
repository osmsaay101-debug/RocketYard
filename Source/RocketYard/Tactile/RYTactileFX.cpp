#include "Tactile/RYTactileFX.h"

#include "Camera/PlayerCameraManager.h"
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
#include "Sound/SoundWaveProcedural.h"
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

namespace RYProcSfx
{
	constexpr int32 Rate = 22050;

	static float Noise(FRandomStream& R) { return R.FRandRange(-1.f, 1.f); }

	/** A one-pole low-pass state for coloured noise */
	struct FLowPass
	{
		float Y = 0.f;
		float Run(float X, float K) { Y += K * (X - Y); return Y; }
	};

	static TArray<int16> Make(ERYProcSfx Type)
	{
		FRandomStream R(static_cast<int32>(Type) * 7919 + 13);
		float Seconds = 0.4f;
		switch (Type)
		{
		case ERYProcSfx::Ratchet: Seconds = 0.32f; break;
		case ERYProcSfx::Click: Seconds = 0.07f; break;
		case ERYProcSfx::Hiss: Seconds = 1.1f; break;
		case ERYProcSfx::Arc: Seconds = 0.6f; break;
		case ERYProcSfx::Sizzle: Seconds = 1.2f; break;
		case ERYProcSfx::Crack: Seconds = 0.28f; break;
		case ERYProcSfx::Thud: Seconds = 0.3f; break;
		case ERYProcSfx::Squeak: Seconds = 0.22f; break;
		case ERYProcSfx::Rustle: Seconds = 0.55f; break;
		case ERYProcSfx::Splash: Seconds = 0.5f; break;
		case ERYProcSfx::Pump: Seconds = 0.5f; break;
		case ERYProcSfx::Strain: Seconds = 0.6f; break;
		default: break;
		}
		const int32 N = FMath::RoundToInt(Seconds * Rate);
		TArray<int16> Out;
		Out.SetNumZeroed(N);
		FLowPass LP, LP2;
		float Phase = 0.f;
		float CrackleGate = 0.f;
		for (int32 i = 0; i < N; ++i)
		{
			const float T = static_cast<float>(i) / Rate;
			const float A = T / Seconds; // 0..1
			float S = 0.f;
			switch (Type)
			{
			case ERYProcSfx::Ratchet:
			{
				// 5 sharp clicks, each a ringing noise burst
				const float ClickLen = Seconds / 5.f;
				const float Local = FMath::Fmod(T, ClickLen);
				const float Env = FMath::Exp(-Local * 160.f);
				S = (Noise(R) * 0.6f + FMath::Sin(Local * 2.f * PI * 3100.f) * 0.5f) * Env;
				break;
			}
			case ERYProcSfx::Click:
				S = (Noise(R) * 0.5f + FMath::Sin(T * 2.f * PI * 2600.f) * 0.6f) * FMath::Exp(-T * 90.f);
				break;
			case ERYProcSfx::Hiss:
			{
				const float Env = FMath::Min(1.f, A * 8.f) * (1.f - FMath::Pow(A, 3.f));
				const float W = Noise(R);
				S = (W - LP.Run(W, 0.35f)) * 0.9f * Env; // high-passed noise
				break;
			}
			case ERYProcSfx::Arc:
			{
				if (R.FRand() < 0.002f) { CrackleGate = 1.f; }
				CrackleGate *= 0.992f;
				const float Buzz = FMath::Sin(T * 2.f * PI * 120.f) * 0.25f + FMath::Sin(T * 2.f * PI * 240.f) * 0.12f;
				const float W = Noise(R);
				S = (Buzz + (W - LP.Run(W, 0.5f)) * (0.35f + CrackleGate * 0.8f)) * FMath::Min(1.f, A * 20.f) * (1.f - FMath::Pow(A, 6.f));
				break;
			}
			case ERYProcSfx::Sizzle:
			{
				if (R.FRand() < 0.004f) { CrackleGate = 1.f; }
				CrackleGate *= 0.985f;
				const float W = Noise(R);
				const float HiNoise = W - LP.Run(W, 0.25f);
				S = (HiNoise * 0.25f + HiNoise * CrackleGate * 0.9f) * FMath::Min(1.f, A * 6.f) * (1.f - FMath::Pow(A, 4.f));
				break;
			}
			case ERYProcSfx::Crack:
			{
				const float W = Noise(R);
				S = W * FMath::Exp(-T * 45.f) * 0.9f + FMath::Sin(T * 2.f * PI * 70.f) * FMath::Exp(-T * 18.f) * 0.6f;
				break;
			}
			case ERYProcSfx::Thud:
				S = (FMath::Sin(T * 2.f * PI * (95.f - T * 120.f)) * 0.9f + LP.Run(Noise(R), 0.1f) * 0.5f) * FMath::Exp(-T * 16.f);
				break;
			case ERYProcSfx::Squeak:
			{
				const float F = FMath::Lerp(1700.f, 2700.f, FMath::Sin(A * PI));
				Phase += 2.f * PI * F / Rate;
				S = FMath::Sin(Phase) * 0.55f * FMath::Sin(A * PI) * (0.8f + 0.2f * FMath::Sin(T * 2.f * PI * 38.f));
				break;
			}
			case ERYProcSfx::Rustle:
			{
				if (R.FRand() < 0.01f) { CrackleGate = 1.f; }
				CrackleGate *= 0.97f;
				const float W = Noise(R);
				S = LP.Run(W, 0.45f) * (0.25f + CrackleGate * 0.7f) * FMath::Sin(A * PI);
				break;
			}
			case ERYProcSfx::Splash:
			{
				const float W = Noise(R);
				S = LP2.Run(LP.Run(W, 0.4f), 0.6f) * 1.4f * FMath::Exp(-T * 7.f) * FMath::Min(1.f, A * 30.f);
				break;
			}
			case ERYProcSfx::Pump:
			{
				const float W = Noise(R);
				S = LP.Run(W, 0.08f) * 2.2f * FMath::Sin(A * PI) + FMath::Sin(T * 2.f * PI * 55.f) * 0.15f * FMath::Sin(A * PI);
				break;
			}
			case ERYProcSfx::Strain:
			{
				const float F = 140.f + 40.f * FMath::Sin(T * 2.f * PI * 3.f);
				Phase += 2.f * PI * F / Rate;
				const float Saw = FMath::Fmod(Phase / (2.f * PI), 1.f) * 2.f - 1.f;
				S = LP.Run(Saw, 0.3f) * 0.5f * FMath::Sin(A * PI);
				break;
			}
			default:
				break;
			}
			Out[i] = static_cast<int16>(FMath::Clamp(S, -1.f, 1.f) * 26000.f);
		}
		return Out;
	}

	static const TArray<int16>& Get(ERYProcSfx Type)
	{
		static TMap<uint8, TArray<int16>> Cache;
		TArray<int16>* Found = Cache.Find(static_cast<uint8>(Type));
		if (!Found)
		{
			Found = &Cache.Add(static_cast<uint8>(Type), Make(Type));
		}
		return *Found;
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
		return;
	}
	if (Fallback == ERYProcSfx::None)
	{
		return;
	}
	const TArray<int16>& Samples = RYProcSfx::Get(Fallback);
	if (Samples.Num() == 0)
	{
		return;
	}
	// The pitch is applied by resampling into a new buffer (procedural waves ignore the play pitch)
	const float P = FMath::Clamp(Pitch, 0.4f, 2.5f);
	TArray<int16> Play;
	const int32 OutN = FMath::Max(1, FMath::RoundToInt(Samples.Num() / P));
	Play.SetNumUninitialized(OutN);
	for (int32 i = 0; i < OutN; ++i)
	{
		Play[i] = Samples[FMath::Min(Samples.Num() - 1, FMath::FloorToInt(i * P))];
	}
	USoundWaveProcedural* Wave = NewObject<USoundWaveProcedural>(GetTransientPackage());
	Wave->SetSampleRate(RYProcSfx::Rate);
	Wave->NumChannels = 1;
	Wave->Duration = static_cast<float>(OutN) / RYProcSfx::Rate;
	Wave->SoundGroup = SOUNDGROUP_Default;
	Wave->bLooping = false;
	Wave->QueueAudio(reinterpret_cast<const uint8*>(Play.GetData()), Play.Num() * sizeof(int16));
	UGameplayStatics::PlaySoundAtLocation(World, Wave, Loc, Volume, 1.f, 0.f, Attenuation.Get());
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
