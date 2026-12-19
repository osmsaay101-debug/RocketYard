#include "AI_And_Events/BoatRouteActor.h"
#include "Components/ArrowComponent.h"
#include "Components/SplineComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"

ABoatRouteActor::ABoatRouteActor()
{
	PrimaryActorTick.bCanEverTick = false;
	bReplicates = false; // placed on the map: every machine loads the same route
	SetHidden(true);

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	ArrivalPath = CreateDefaultSubobject<USplineComponent>(TEXT("ArrivalPath"));
	ArrivalPath->SetupAttachment(Root);
	ArrivalPath->SetHiddenInGame(true);
	ArrivalPath->SetUnselectedSplineSegmentColor(FLinearColor(0.1f, 0.6f, 1.f));

	DeparturePath = CreateDefaultSubobject<USplineComponent>(TEXT("DeparturePath"));
	DeparturePath->SetupAttachment(Root);
	DeparturePath->SetHiddenInGame(true);
	DeparturePath->SetUnselectedSplineSegmentColor(FLinearColor(1.f, 0.45f, 0.1f));

	StallPoint = CreateDefaultSubobject<USceneComponent>(TEXT("StallPoint"));
	StallPoint->SetupAttachment(Root);

#if WITH_EDITORONLY_DATA
	AnchorArrow = CreateEditorOnlyDefaultSubobject<UArrowComponent>(TEXT("AnchorArrow"));
	if (AnchorArrow)
	{
		AnchorArrow->SetupAttachment(Root);
		AnchorArrow->ArrowSize = 4.f;
		AnchorArrow->ArrowColor = FColor(40, 220, 255);
	}
#endif
}

ABoatRouteActor* ABoatRouteActor::FindFor(const UWorld* World, FName MeshName, const FVector& Near, float MaxDistance)
{
	if (!World)
	{
		return nullptr;
	}
	ABoatRouteActor* Best = nullptr;
	float BestDist = MaxDistance;
	for (TActorIterator<ABoatRouteActor> It(World); It; ++It)
	{
		if (!MeshName.IsNone() && It->BoatMesh == MeshName)
		{
			return *It;
		}
		if (It->Berth != INDEX_NONE)
		{
			continue;
		}
		const float D = FVector::Dist2D(It->GetActorLocation(), Near);
		if (It->BoatMesh.IsNone() && D < BestDist)
		{
			BestDist = D;
			Best = *It;
		}
	}
	return Best;
}

ABoatRouteActor* ABoatRouteActor::FindBerth(const UWorld* World, int32 BerthIndex)
{
	if (World && BerthIndex != INDEX_NONE)
	{
		for (TActorIterator<ABoatRouteActor> It(World); It; ++It)
		{
			if (It->Berth == BerthIndex)
			{
				return *It;
			}
		}
	}
	return nullptr;
}

FVector ABoatRouteActor::GetSeaSide() const
{
	const FVector Side = FVector::CrossProduct(FVector::UpVector, GetActorForwardVector()).GetSafeNormal2D();
	return Side * (((StallPoint->GetComponentLocation() - GetActorLocation()) | Side) < 0.f ? -1.f : 1.f);
}
