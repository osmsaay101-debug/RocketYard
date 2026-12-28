#include "WorkStations/SmeltingFurnace.h"

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FVector FurnaceMouth(55.f, 0.f, 100.f); // the fire light sits at the furnace mouth
	const FLinearColor HeatCold(1.0f, 0.22f, 0.04f);
	const FLinearColor HeatBand(1.0f, 0.50f, 0.12f);
	const FLinearColor HeatHot(1.0f, 0.86f, 0.62f);

	FLinearColor FurnaceColor(float Heat)
	{
		return Heat < 0.6f ? FLinearColor::LerpUsingHSV(HeatCold, HeatBand, FMath::Clamp(Heat / 0.6f, 0.f, 1.f))
		                   : FLinearColor::LerpUsingHSV(HeatBand, HeatHot, FMath::Clamp((Heat - 0.6f) / 0.4f, 0.f, 1.f));
	}
}

ASmeltingFurnace::ASmeltingFurnace()
{
	PrimaryActorTick.bCanEverTick = true;

	FurnaceMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("FurnaceMesh"));
	FurnaceMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = FurnaceMesh;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MeshFinder(TEXT("/Game/Art/MineElevator/SM_MineFurnace.SM_MineFurnace"));
	FurnaceMesh->SetStaticMesh(MeshFinder.Object);

	FireLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("FireLight"));
	FireLight->SetupAttachment(FurnaceMesh);
	FireLight->SetRelativeLocation(FVector(55.f, 0.f, 115.f));
	FireLight->SetIntensityUnits(ELightUnits::Lumens);
	FireLight->SetIntensity(600.f);
	FireLight->SetAttenuationRadius(560.f);
	FireLight->SetLightColor(FLinearColor(1.0f, 0.46f, 0.12f));
	FireLight->SetCastShadows(false);

	// G-15: the coals in the mouth
	EmberGlow = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("EmberGlow"));
	EmberGlow->SetupAttachment(FurnaceMesh);
	EmberGlow->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	EmberGlow->SetCastShadow(false);
	EmberGlow->SetRelativeLocation(FurnaceMouth + FVector(-6.f, 0.f, -8.f));
	EmberGlow->SetRelativeScale3D(FVector(0.18f, 0.42f, 0.10f));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Sphere(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	EmberGlow->SetStaticMesh(Sphere.Object);
}

void ASmeltingFurnace::BeginPlay()
{
	Super::BeginPlay();
	const bool bSeen = URYTactileFX::ShowsCosmetics(this);
	if (EmberGlowMesh)
	{
		// an art ember piece is sized by its artist (the sphere scale is for the stand-in) and glows through its own material
		EmberGlow->SetStaticMesh(EmberGlowMesh);
		EmberGlow->SetRelativeScale3D(FVector::OneVector);
		EmberMID = bSeen ? EmberGlow->CreateAndSetMaterialInstanceDynamic(0) : nullptr;
	}
	else if (bSeen)
	{
		EmberMID = URYTactileFX::Paint(EmberGlow, FurnaceColor(Heat), 2.f);
	}
	FireLight->SetLightColor(FurnaceColor(Heat));
	FireLight->SetAttenuationRadius(380.f + 320.f * Heat);
	if (EmberMID)
	{
		EmberMID->SetVectorParameterValue(TEXT("Color"), FurnaceColor(Heat));
	}
	SetActorTickEnabled(bSeen); // the tick only draws the fire
}

void ASmeltingFurnace::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Time = GetWorld()->GetTimeSeconds();
	const float Flicker = FMath::Sin(Time * 12.f) * 0.6f + FMath::Cos(Time * 19.f) * 0.4f;
	FireLight->SetIntensity((110.f + 1500.f * FMath::Pow(Heat, 1.6f)) * (1.f + 0.12f * Flicker));
	if (EmberMID)
	{
		EmberMID->SetScalarParameterValue(TEXT("Glow"), 1.5f + 14.f * Heat * Heat + 0.8f * Flicker * Heat);
	}

	const FVector Mouth = GetActorTransform().TransformPosition(FurnaceMouth);
	SmokeClock -= DeltaSeconds;
	RoarClock -= DeltaSeconds;
	EmberClock -= DeltaSeconds;
	if (SmokeClock <= 0.f)
	{
		SmokeClock = 1.2f;
		const FBoxSphereBounds B = FurnaceMesh->Bounds;
		URYTactileFX::Burst(this, B.Origin + FVector(0.0, 0.0, B.BoxExtent.Z), FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.3f, 0.29f, 0.28f), 4), ChimneySmokeNiagara);
	}
	if (EmberClock <= 0.f)
	{
		EmberClock = 0.6f;
		URYTactileFX::Burst(this, Mouth, (GetActorForwardVector() * 0.4f + FVector::UpVector).GetSafeNormal(), FRYBurstParams::Embers(3));
	}
	if (RoarClock <= 0.f)
	{
		RoarClock = 1.1f;
		URYTactileFX::Sound(this, FireRoarSound, ERYProcSfx::Hiss, Mouth, 0.12f + 0.3f * Heat, 0.40f + 0.35f * Heat);
	}
}
