#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "BoatRouteActor.generated.h"

class USplineComponent;
class UArrowComponent;

/**
 * F5-12: a boat's placed route on the map: the arrival path from the open sea to the mooring (the anchor point,
 * the actor's own place and heading) and the departure path back out. A voyaging boat (UCOMP_BoatVoyage) follows
 * the route whose BoatMesh is its hull's mesh; without one it falls back to the F5-01 curve.
 * Both splines are in world space and flat (the boat keeps its moored height); they are only read, never shown.
 */
UCLASS()
class ROCKETYARD_API ABoatRouteActor : public AActor
{
	GENERATED_BODY()

public:
	ABoatRouteActor();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Voyage")
	TObjectPtr<USplineComponent> ArrivalPath;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Voyage")
	TObjectPtr<USplineComponent> DeparturePath;

	/** The hull mesh of the boat this route belongs to (the voyage's lead piece) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	FName BoatMesh;

	/** The route for this hull mesh, or the nearest route within MaxDistance of Near */
	static ABoatRouteActor* FindFor(const UWorld* World, FName MeshName, const FVector& Near, float MaxDistance = 1500.f);

#if WITH_EDITORONLY_DATA
	UPROPERTY()
	TObjectPtr<UArrowComponent> AnchorArrow;
#endif
};
