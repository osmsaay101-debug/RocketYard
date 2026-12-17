#include "WorkStations/RYRockChips.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"

ARYRockChips::ARYRockChips()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = false;
	SetCanBeDamaged(false);
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
}

void ARYRockChips::Spawn(UObject* WorldContext, const FVector& WorldLoc, UMaterialInterface* Mat, int32 Count)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	if (ARYRockChips* Chips = World->SpawnActor<ARYRockChips>(ARYRockChips::StaticClass(), WorldLoc, FRotator::ZeroRotator, Params))
	{
		Chips->Throw(Mat, FMath::Clamp(Count, 4, 12));
	}
}

void ARYRockChips::Throw(UMaterialInterface* Mat, int32 Count)
{
	static UStaticMesh* Cube = nullptr;
	if (!Cube)
	{
		Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	}
	if (!Cube)
	{
		Destroy();
		return;
	}
	for (int32 i = 0; i < Count; ++i)
	{
		UStaticMeshComponent* Mesh = NewObject<UStaticMeshComponent>(this);
		Mesh->SetStaticMesh(Cube);
		Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mesh->SetCastShadow(false);
		Mesh->SetGenerateOverlapEvents(false);
		Mesh->bReceivesDecals = false;
		if (Mat)
		{
			Mesh->SetMaterial(0, Mat);
		}
		Mesh->SetupAttachment(RootComponent);
		Mesh->RegisterComponent();

		FChip Chip;
		Chip.Mesh = Mesh;
		Chip.StartScale = FMath::FRandRange(0.03f, 0.075f);
		// Up and out in a cone, the way grit leaves a pick blow
		const FVector Dir = (FVector(FMath::FRandRange(-1.f, 1.f), FMath::FRandRange(-1.f, 1.f), 0.f).GetSafeNormal() * 0.8f + FVector::UpVector).GetSafeNormal();
		Chip.Velocity = Dir * FMath::FRandRange(180.f, 360.f);
		Chip.Spin = FRotator(FMath::FRandRange(-720.f, 720.f), FMath::FRandRange(-720.f, 720.f), FMath::FRandRange(-720.f, 720.f));
		Mesh->SetRelativeScale3D(FVector(Chip.StartScale));
		Mesh->SetRelativeRotation(FRotator(FMath::FRandRange(0.f, 90.f), FMath::FRandRange(0.f, 90.f), 0.f));
		Chips.Add(Chip);
	}
}

void ARYRockChips::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Age += DeltaSeconds;
	if (Age >= LifeSeconds)
	{
		Destroy();
		return;
	}
	const float Shrink = 1.f - FMath::Square(Age / LifeSeconds);
	for (FChip& Chip : Chips)
	{
		if (!Chip.Mesh)
		{
			continue;
		}
		Chip.Velocity.Z -= 980.f * DeltaSeconds;
		Chip.Mesh->SetRelativeLocation(Chip.Mesh->GetRelativeLocation() + Chip.Velocity * DeltaSeconds);
		Chip.Mesh->AddRelativeRotation(Chip.Spin * DeltaSeconds);
		Chip.Mesh->SetRelativeScale3D(FVector(Chip.StartScale * Shrink));
	}
}
