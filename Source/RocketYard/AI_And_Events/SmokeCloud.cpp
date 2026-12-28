// Rocket Yard - G-240: smoke that hides from the guards
#include "AI_And_Events/SmokeCloud.h"
#include "AI_And_Events/WatchRules.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float Opens = 1.4f;  // seconds until it is as wide as it gets
	constexpr float Thins = 4.f;   // the last seconds
	constexpr int32 NumBillows = 16;
	const FLinearColor SmokeColor(0.62f, 0.64f, 0.66f);

	TArray<TWeakObjectPtr<ASmokeCloud>> Clouds;
}

ASmokeCloud::ASmokeCloud()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;
	Middle = CreateDefaultSubobject<USceneComponent>(TEXT("Middle"));
	RootComponent = Middle;
	Fog = CreateDefaultSubobject<ULocalFogVolumeComponent>(TEXT("Fog"));
	Fog->SetupAttachment(Middle);
	Fog->SetVisibility(false);
	BillowMesh = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Sphere.Sphere")).Object;
	BillowMaterial = ConstructorHelpers::FObjectFinder<UMaterialInterface>(TEXT("/Game/Art/DailyCave/M_CaveGasBillow.M_CaveGasBillow")).Object;
}

void ASmokeCloud::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASmokeCloud, OpenedAt);
}

ASmokeCloud* ASmokeCloud::Open(UWorld* World, const FVector& Where)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return nullptr;
	}
	const FTransform At(Where + FVector(0.0, 0.0, 90.0));
	ASmokeCloud* Cloud = World->SpawnActorDeferred<ASmokeCloud>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Cloud)
	{
		Cloud->OpenedAt = World->GetGameState() ? static_cast<float>(World->GetGameState()->GetServerWorldTimeSeconds()) : World->GetTimeSeconds();
		Cloud->FinishSpawning(At);
		Cloud->SetLifeSpan(FWatchRulesRow::Get().SmokeSeconds);
	}
	return Cloud;
}

void ASmokeCloud::BeginPlay()
{
	Super::BeginPlay();
	Clouds.AddUnique(this);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		SetActorTickEnabled(false);
		return;
	}
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, GetActorLocation(), 0.8f, 0.7f);
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, GetActorLocation(), 1.f, 0.7f);
	Look = BillowMaterial ? UMaterialInstanceDynamic::Create(BillowMaterial, this) : nullptr;
	for (int32 i = 0; Look && i < NumBillows; ++i)
	{
		UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(this);
		B->SetupAttachment(Middle);
		B->SetStaticMesh(BillowMesh);
		B->SetMaterial(0, Look);
		B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		B->SetCastShadow(false);
		B->RegisterComponent();
		Billows.Add(B);
	}
	Fog->SetFogAlbedo(SmokeColor);
	Fog->SetVisibility(true);
	Tick(0.f);
}

void ASmokeCloud::EndPlay(const EEndPlayReason::Type Reason)
{
	Clouds.Remove(this);
	Super::EndPlay(Reason);
}

float ASmokeCloud::Age() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? FMath::Max(0.f, static_cast<float>(GS->GetServerWorldTimeSeconds()) - OpenedAt) : 0.f;
}

float ASmokeCloud::GetRadius() const
{
	const float Share = FMath::Clamp(Age() / Opens, 0.f, 1.f);
	return FWatchRulesRow::Get().SmokeRadius * (0.15f + 0.85f * (1.f - FMath::Square(1.f - Share)));
}

float ASmokeCloud::GetThick() const
{
	return FMath::Clamp((FWatchRulesRow::Get().SmokeSeconds - Age()) / Thins, 0.f, 1.f);
}

bool ASmokeCloud::Hides(const UWorld* World, const FVector& From, const FVector& To)
{
	for (const TWeakObjectPtr<ASmokeCloud>& Weak : Clouds)
	{
		const ASmokeCloud* Cloud = Weak.Get();
		if (Cloud && Cloud->GetWorld() == World && Cloud->GetThick() > 0.35f && FMath::PointDistToSegment(Cloud->GetActorLocation(), From, To) < 0.8f * Cloud->GetRadius())
		{
			return true;
		}
	}
	return false;
}

void ASmokeCloud::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const float Radius = GetRadius(), Thick = GetThick(), Time = Age();
	Fog->SetRelativeScale3D(FVector(FMath::Max(0.02f, Radius / ULocalFogVolumeComponent::GetBaseVolumeSize())));
	Fog->SetRadialFogExtinction(2.4f * Thick);
	Fog->SetHeightFogExtinction(0.6f * Thick);
	if (Look)
	{
		Look->SetVectorParameterValue(TEXT("Color"), SmokeColor);
		Look->SetScalarParameterValue(TEXT("Strength"), 0.75f * Thick);
	}
	for (int32 i = 0; i < Billows.Num(); ++i)
	{
		// spread like the seeds of a sunflower, the outer ones lower, each rolling at its own pace
		const float Out = FMath::Sqrt((i + 0.5f) / Billows.Num());
		const float Turn = 2.39996f * i + 0.12f * Time, Roll = 0.6f * Time + 1.7f * i;
		const FVector At(FMath::Cos(Turn) * Out * 0.72f * Radius, FMath::Sin(Turn) * Out * 0.72f * Radius,
			(0.42f * (1.f - Out) + 0.10f * FMath::Sin(Roll)) * Radius - 25.f + 5.f * Time);
		const float Size = Radius * (0.42f - 0.14f * Out) / 50.f; // the sphere has a radius of 50
		Billows[i]->SetRelativeTransform(FTransform(FRotator(0.f, 25.f * Roll, 0.f), At, FVector(Size, 1.12f * Size, 0.86f * Size)));
	}
}
