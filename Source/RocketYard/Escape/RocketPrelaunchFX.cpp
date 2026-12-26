#include "Escape/RocketPrelaunchFX.h"

#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketSiteBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/RYSmokeField.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketPrelaunch
{
	// Rocket coordinates (cm, z 0 = top of the pad), as Tools/Blender/build_rocket_detail_g173.py prints them ("[LAMP]"): the dark lamps of the
	// details, and the one on the nose. From the ground up: in this order they come on
	struct FLamp { FVector At, Faces; float Scale = 1.f; };
	const FLamp LampPlaces[] = {
		{ FVector(182.8, -182.8, 230.0), FVector(0.632, -0.632, 0.447) }, { FVector(-182.8, -182.8, 230.0), FVector(-0.632, -0.632, 0.447) },
		{ FVector(-182.8, 182.8, 230.0), FVector(-0.632, 0.632, 0.447) }, { FVector(182.8, 182.8, 230.0), FVector(0.632, 0.632, 0.447) },
		{ FVector(-60.5, 208.5, 305.5), FVector(0.0, 0.451, 0.892) }, { FVector(60.5, 208.5, 305.5), FVector(0.0, 0.451, 0.892) },
		{ FVector(184.8, 73.9, 366.0), FVector(0.924, 0.383, 0.0) }, { FVector(79.0, -181.6, 366.0), FVector(0.383, -0.924, 0.0) },
		{ FVector(-70.6, -181.6, 366.0), FVector(-0.383, -0.924, 0.0) }, { FVector(-176.4, 73.9, 366.0), FVector(-0.924, 0.383, 0.0) },
		{ FVector(4.5, 192.7, 427.5), FVector(0.0, 1.0, 0.0) },
		{ FVector(149.3, 109.2, 570.0), FVector(0.799, 0.571, 0.190) }, { FVector(19.4, -176.8, 570.0), FVector(0.095, -0.977, 0.190) }, { FVector(-163.4, 78.8, 570.0), FVector(-0.894, 0.406, 0.190) },
		{ FVector(0.0, 0.0, 850.0), FVector(0.0, 0.0, 1.0), 1.5f } };
	constexpr float LampEvery = 0.12f; // s

	struct FLight { FVector At; float Lumens, Reach; FLinearColor Color; };
	const FLight LightPlaces[] = {
		{ FVector(30.0, 215.0, 48.0), 260.f, 480.f, FLinearColor(1.f, 0.62f, 0.32f) },   // under the skirt in front: engine and pumps
		{ FVector(-60.0, -215.0, 55.0), 260.f, 480.f, FLinearColor(1.f, 0.62f, 0.32f) },
		{ FVector(0.0, 300.0, 470.0), 200.f, 520.f, FLinearColor(1.f, 0.84f, 0.6f) } };  // the lamps on hull and nose

	// the vent pipes on the tanks, and which way they blow
	const FVector Vents[] = { FVector(259.0, 0.0, 512.0), FVector(0.0, -259.0, 533.0), FVector(-259.0, 0.0, 533.0) };
	constexpr float VentFor = 1.1f, VentGap = 0.35f; // s
}

ARocketPrelaunchFX::ARocketPrelaunchFX()
{
	bReplicates = false;
	SetCanBeDamaged(false);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent->SetMobility(EComponentMobility::Movable);

	UStaticMesh* const Model = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Rocket/Detail/SM_RocketDetail_Lamp.SM_RocketDetail_Lamp")).Object;
	for (const RocketPrelaunch::FLamp& Place : RocketPrelaunch::LampPlaces)
	{
		UStaticMeshComponent* Lamp = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Lamp_%d"), Lamps.Num()));
		Lamp->SetupAttachment(RootComponent);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetStaticMesh(Model);
		Lamp->SetRelativeTransform(FTransform(FQuat::FindBetweenVectors(FVector::UpVector, Place.Faces), Place.At, FVector(Place.Scale)));
		Lamp->SetCollisionProfileName(TEXT("NoCollision"));
		Lamp->SetGenerateOverlapEvents(false);
		Lamp->SetCanEverAffectNavigation(false);
		Lamp->SetCastShadow(false);
		Lamp->SetVisibility(false);
		Lamps.Add(Lamp);
	}
	for (const RocketPrelaunch::FLight& Place : RocketPrelaunch::LightPlaces)
	{
		UPointLightComponent* Light = CreateDefaultSubobject<UPointLightComponent>(*FString::Printf(TEXT("Light_%d"), Lights.Num()));
		Light->SetupAttachment(RootComponent);
		Light->SetMobility(EComponentMobility::Movable);
		Light->SetRelativeLocation(Place.At);
		Light->SetIntensityUnits(ELightUnits::Lumens);
		Light->SetIntensity(0.f);
		Light->SetAttenuationRadius(Place.Reach);
		Light->SetSourceRadius(12.f);
		Light->SetLightColor(Place.Color);
		Light->SetCastShadows(false);
		Light->MaxDrawDistance = 4500.f;
		Light->MaxDistanceFadeRange = 800.f;
		Light->SetVisibility(false);
		Lights.Add(Light);
	}
}

void ARocketPrelaunchFX::Switch(bool bOn, bool bLeaves)
{
	if (bOn && !bIsOn)
	{
		Age = 0.f;
		LampsOn = 0;
		Jet = -1;
		if (UMaterialInterface* Glow = URYTactileFX::GlowMaterial())
		{
			// one instance for all of them: they are drawn together
			UMaterialInstanceDynamic* Lit = UMaterialInstanceDynamic::Create(Glow, this);
			Lit->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.f, 0.72f, 0.36f));
			Lit->SetScalarParameterValue(TEXT("Glow"), 4.f);
			for (UStaticMeshComponent* Lamp : Lamps)
			{
				Lamp->SetMaterial(0, Lit);
			}
		}
	}
	bIsOn = bOn;
	bKeepsLamps = bLeaves;
	SetActorTickEnabled(true);
}

void ARocketPrelaunchFX::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	Bright = FMath::FInterpConstantTo(Bright, bIsOn ? 1.f : 0.f, DeltaSeconds, 0.8f);
	for (int32 i = 0; i < Lights.Num(); ++i)
	{
		Lights[i]->SetIntensity(RocketPrelaunch::LightPlaces[i].Lumens * FMath::SmoothStep(0.f, 1.f, Bright));
		Lights[i]->SetVisibility(Bright > 0.f);
	}
	if (bIsOn)
	{
		while (LampsOn < Lamps.Num() && Age > (LampsOn + 1) * RocketPrelaunch::LampEvery)
		{
			UStaticMeshComponent* Lamp = Lamps[LampsOn++];
			Lamp->SetVisibility(true);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Lamp->GetComponentLocation(), 0.5f, 0.7f);
		}
		Steam(DeltaSeconds);
		Vent(DeltaSeconds);
		return;
	}
	if (Bright <= 0.f)
	{
		for (UStaticMeshComponent* Lamp : Lamps)
		{
			Lamp->SetVisibility(bKeepsLamps && Lamp->IsVisible());
		}
		SetActorTickEnabled(false);
	}
}

void ARocketPrelaunchFX::Debug_Advance(float Seconds, FVector Eye)
{
	constexpr float Step = 1.f / 30.f;
	for (; GetWorld() && !GetWorld()->IsGameWorld() && Seconds > 0.f; Seconds -= Step)
	{
		Tick(Step);
		if (ARYSmokeField* Field = ARYSmokeField::Get(this))
		{
			Field->Debug_Step(Step, Eye);
		}
	}
}

void ARocketPrelaunchFX::Steam(float DeltaSeconds)
{
	ARYSmokeField* Field = ARYSmokeField::Get(this);
	if (!Field)
	{
		return;
	}
	const FTransform& Rocket = GetActorTransform();
	const float More = FMath::Clamp(Age / 2.5f, 0.15f, 1.f); // it wells up
	SteamDue = FMath::Min(4.f, SteamDue + DeltaSeconds * 15.f * More);
	SmokeDue = FMath::Min(2.f, SmokeDue + DeltaSeconds * 5.f * More);
	for (; SteamDue >= 1.f; SteamDue -= 1.f)
	{
		const float Turn = FMath::FRandRange(0.f, UE_TWO_PI);
		const FVector Out(FMath::Cos(Turn), FMath::Sin(Turn), 0.0);
		FRYSmokePuff Puff;
		Puff.At = Rocket.TransformPosition(Out * FMath::FRandRange(95.f, 200.f) + FVector(0.0, 0.0, FMath::FRandRange(8.f, 34.f)));
		Puff.Speed = Rocket.TransformVector(Out * FMath::FRandRange(80.f, 170.f) + FVector(0.0, 0.0, 10.0));
		Puff.Drag = 1.1f;
		Puff.Rise = 16.f;
		Puff.Waver = 8.f;
		Puff.Size = 34.f;
		Puff.EndSize = FMath::FRandRange(130.f, 210.f);
		Puff.Life = FMath::FRandRange(2.2f, 3.2f);
		Puff.Opacity = 0.34f;
		Puff.Tint = FLinearColor(0.86f, 0.87f, 0.9f);
		Field->Add(Puff);
	}
	for (; SmokeDue >= 1.f; SmokeDue -= 1.f)
	{
		const float Turn = FMath::FRandRange(0.f, UE_TWO_PI);
		const FVector Out(FMath::Cos(Turn), FMath::Sin(Turn), 0.0);
		FRYSmokePuff Puff;
		Puff.At = Rocket.TransformPosition(Out * FMath::FRandRange(10.f, 60.f) + FVector(0.0, 0.0, 10.0));
		Puff.Speed = Rocket.TransformVector(Out * FMath::FRandRange(110.f, 190.f) + FVector(0.0, 0.0, 6.0));
		Puff.Drag = 1.2f;
		Puff.Rise = 22.f;
		Puff.Size = 30.f;
		Puff.EndSize = 150.f;
		Puff.LookFrom = 8;
		Puff.LookTo = 9;
		Puff.Life = FMath::FRandRange(1.8f, 2.6f);
		Puff.Opacity = 0.3f;
		Puff.Tint = FLinearColor(0.3f, 0.28f, 0.27f);
		Field->Add(Puff);
	}
}

void ARocketPrelaunchFX::Vent(float DeltaSeconds)
{
	using namespace RocketPrelaunch;
	const float Turn = VentFor + VentGap;
	const float Since = Age - 0.6f;
	if (Since < 0.f)
	{
		return;
	}
	const int32 Now = FMath::FloorToInt32(Since / Turn) % UE_ARRAY_COUNT(Vents);
	const FTransform& Rocket = GetActorTransform();
	const FVector Mouth = Rocket.TransformPosition(Vents[Now]);
	if (Now != Jet)
	{
		Jet = Now;
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, Mouth, 1.f, 0.7f);
	}
	ARYSmokeField* Field = FMath::Fmod(Since, Turn) < VentFor ? ARYSmokeField::Get(this) : nullptr;
	JetDue = Field ? FMath::Min(3.f, JetDue + DeltaSeconds * 26.f) : 0.f;
	for (; JetDue >= 1.f; JetDue -= 1.f)
	{
		const FVector Out = FVector(Vents[Now].X, Vents[Now].Y, 0.0).GetSafeNormal();
		FRYSmokePuff Puff;
		Puff.At = Mouth;
		Puff.Speed = Rocket.TransformVector(Out * FMath::FRandRange(230.f, 330.f) + FVector(0.0, 0.0, -90.0)) + FMath::VRand() * 26.0;
		Puff.Drag = 2.6f;
		Puff.Rise = 12.f;
		Puff.Size = 8.f;
		Puff.EndSize = 85.f;
		Puff.Life = FMath::FRandRange(0.8f, 1.3f);
		Puff.Opacity = 0.42f;
		Puff.Tint = FLinearColor(0.92f, 0.93f, 0.95f);
		Field->Add(Puff);
	}
}

void ARocketSiteBase::SwitchPrelaunch(bool bOn)
{
	if (bOn && !IsValid(PrelaunchFX) && GetWorld() && RocketRoot && URYTactileFX::ShowsCosmetics(this))
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Params.ObjectFlags |= RF_Transient;
		PrelaunchFX = GetWorld()->SpawnActor<ARocketPrelaunchFX>(ARocketPrelaunchFX::StaticClass(), RocketRoot->GetComponentTransform(), Params);
		if (PrelaunchFX)
		{
			PrelaunchFX->AttachToComponent(RocketRoot, FAttachmentTransformRules::KeepWorldTransform);
		}
	}
	if (IsValid(PrelaunchFX) && PrelaunchFX->IsOn() != bOn)
	{
		PrelaunchFX->Switch(bOn, bHasLaunched);
	}
}
