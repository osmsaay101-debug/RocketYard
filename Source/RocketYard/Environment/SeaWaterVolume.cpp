#include "Environment/SeaWaterVolume.h"
#include "Components/BoxComponent.h"
#include "Components/BrushComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"

ASeaWaterVolume::ASeaWaterVolume()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false; // placed in the map, so every machine has the same boxes
	bWaterVolume = true; // F4-07: characters swim in it
	FluidFriction = 0.3f;

	WaterBox = CreateDefaultSubobject<UBoxComponent>(TEXT("WaterBox"));
	SetRootComponent(WaterBox);
	WaterBox->SetBoxExtent(FVector(1000.f, 1000.f, 500.f));
	// Overlaps pawns only, so a character's physics volume query finds it (the query reads the capsule's
	// overlaps when the capsule generates overlap events); blocks and hides nothing
	WaterBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	WaterBox->SetCollisionObjectType(ECC_WorldStatic);
	WaterBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	WaterBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
	WaterBox->SetGenerateOverlapEvents(true);
	if (UBrushComponent* BrushComp = GetBrushComponent())
	{
		BrushComp->SetupAttachment(WaterBox);
		BrushComp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	WaterBox->SetHiddenInGame(true);
	WaterBox->ShapeColor = FColor(40, 120, 255);
	SetActorHiddenInGame(true);
}

bool ASeaWaterVolume::IsOverlapInVolume(const USceneComponent& TestComponent) const
{
	return ContainsPoint(TestComponent.GetComponentLocation());
}

bool ASeaWaterVolume::ContainsPoint(const FVector& Location) const
{
	if (!WaterBox)
	{
		return false;
	}
	const FVector Local = WaterBox->GetComponentTransform().InverseTransformPosition(Location);
	const FVector Ext = WaterBox->GetUnscaledBoxExtent();
	return FMath::Abs(Local.X) <= Ext.X && FMath::Abs(Local.Y) <= Ext.Y && FMath::Abs(Local.Z) <= Ext.Z;
}

bool ASeaWaterVolume::CoversXY(const FVector& Location, float& OutSurfaceZ) const
{
	if (!WaterBox)
	{
		return false;
	}
	const FTransform& Xf = WaterBox->GetComponentTransform();
	const FVector Local = Xf.InverseTransformPosition(Location);
	const FVector Ext = WaterBox->GetUnscaledBoxExtent();
	if (FMath::Abs(Local.X) > Ext.X || FMath::Abs(Local.Y) > Ext.Y)
	{
		return false;
	}
	OutSurfaceZ = Xf.TransformPosition(FVector(Local.X, Local.Y, Ext.Z)).Z;
	return true;
}

bool USeaWaterLibrary::IsPointInWater(const UObject* WorldContext, FVector Location)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World)
	{
		return false;
	}
	for (TActorIterator<ASeaWaterVolume> It(World); It; ++It)
	{
		if (It->ContainsPoint(Location))
		{
			return true;
		}
	}
	return false;
}

bool USeaWaterLibrary::GetWaterSurfaceAt(const UObject* WorldContext, FVector Location, float& OutSurfaceZ)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	if (!World)
	{
		return false;
	}
	for (TActorIterator<ASeaWaterVolume> It(World); It; ++It)
	{
		if (It->CoversXY(Location, OutSurfaceZ))
		{
			return true;
		}
	}
	return false;
}

float USeaWaterLibrary::GetSeaLevelZ(const UObject* WorldContext)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	float Best = -BIG_NUMBER;
	if (World)
	{
		for (TActorIterator<ASeaWaterVolume> It(World); It; ++It)
		{
			if (It->WaterBox)
			{
				Best = FMath::Max(Best, It->WaterBox->Bounds.GetBox().Max.Z);
			}
		}
	}
	return Best > -BIG_NUMBER ? Best : 65.f;
}
