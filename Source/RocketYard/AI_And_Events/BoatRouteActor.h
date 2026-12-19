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
 * G-28: a route with a Berth is a mooring of the dorm pier instead of one boat's: every night boat can use it. It stands on
 * the pier's centre line beside the mooring with the moored heading; StallPoint is where the trader's stall stands.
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

	/** G-28: the dorm pier has this many moorings, one on each side */
	static constexpr int32 NumBerths = 2;

	/** G-28: which mooring of the pier this is (0..NumBerths-1), or INDEX_NONE for a route of one boat (BoatMesh) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Voyage")
	int32 Berth = INDEX_NONE;

	/** G-28: the trader's stall on the pier, on the boat's side of it */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Voyage")
	TObjectPtr<USceneComponent> StallPoint;

	/** G-28: this mooring of the pier, or null when the map has none */
	static ABoatRouteActor* FindBerth(const UWorld* World, int32 BerthIndex);

	/** G-28: from the pier to the water on the mooring's side */
	FVector GetSeaSide() const;

	/** The route for this hull mesh, or the nearest route within MaxDistance of Near */
	static ABoatRouteActor* FindFor(const UWorld* World, FName MeshName, const FVector& Near, float MaxDistance = 1500.f);

#if WITH_EDITORONLY_DATA
	UPROPERTY()
	TObjectPtr<UArrowComponent> AnchorArrow;
#endif
};
