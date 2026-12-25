// Rocket Yard — G-158: the fishing rod under load. The straight model of the held rod steps aside and this one, the same mesh along a
// curve, takes its place while something pulls on the line. Looks only, on every machine for itself.

#pragma once

#include "CoreMinimal.h"
#include "Components/SplineMeshComponent.h"
#include "Tactile/RYTactileFX.h"
#include "RYBentRod.generated.h"

class AFishingBobber;

UCLASS()
class ROCKETYARD_API URYBentRod : public USplineMeshComponent
{
	GENERATED_BODY()

public:
	URYBentRod();

	/** The rod's model stands on its handle: +Z, this long (cm); the hands and the reel are in the lower third */
	static constexpr float Length = 160.f;

	/** Where the tip goes and which way it points (the length of the curve stays Length) when the line pulls towards Way with Load 0..1.
	 *  It bends with the third power of the height: the handle stays straight, the tip gives */
	static void CurveFor(const FVector2D& Way, float Load, FVector& OutTip, FVector& OutTangent);

	/** Every material of this model may be drawn along a curve ("Used with Spline Meshes") */
	static bool CanBend(const UStaticMesh* RodMesh);

	/** Once a frame. Rod: the held tool with the straight model; Bobber: what hangs on the line, null = nothing.
	 *  Swaps the two models as needed. Load is felt with a spring: it swings back when the line tears */
	void UpdateRod(float DeltaSeconds, UStaticMeshComponent* Rod, UStaticMesh* RodMesh, const AFishingBobber* Bobber, bool bShadow);

	bool IsBent() const { return bBent; }
	/** The tip in the rod's own space */
	const FVector& GetTip() const { return TipNow; }

private:
	static float LoadOf(const AFishingBobber* Bobber, float Seconds);
	FRYSpring Side;    // across the rod, along its X and Y, as shares of the full load
	FRYSpring Front;
	FVector TipNow = FVector(0.0, 0.0, Length);
	FVector2D Drawn = FVector2D::ZeroVector;
	bool bBent = false;
	/** The model Bends speaks of */
	TWeakObjectPtr<UStaticMesh> Checked;
	bool bBends = false;
};
