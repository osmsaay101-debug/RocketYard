// Rocket Yard - G-163: the fish's belly seen close up while it is opened: the line, the blade, what lies inside. Only on the machine of
// whoever cuts, never replicated. It draws the rules (FishSurgeryRules.h) and decides nothing.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Styling/SlateBrush.h"
#include "Tactile/RYTactileFX.h"
#include "FishBellyView.generated.h"

class ACH_Prisoner;
class SWidget;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTexture2D;
struct FRYTaskEvent;
namespace RYSurgery { class FLogic; }

/** Where and how big. Work: X along the fish, Y across, Z out of the belly */
struct FFishBellySpot
{
	FTransform Work;
	/** cm per unit of the rules */
	float Unit = 1.f;
	/** Units, from the belly's edge down */
	float Depth = 3.f;
	/** Units: the ground beside the fish, below the belly */
	float Ground = -10.f;
	/** Units: how high the closed belly is at this place along it */
	TArray<FVector2D> Height;
	/** +1: he stands on the side of +Y */
	float Side = 1.f;
};

UCLASS(NotBlueprintable, NotPlaceable)
class ROCKETYARD_API AFishBellyView : public AActor
{
	GENERATED_BODY()

public:
	AFishBellyView();
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	void Begin(const FFishBellySpot& InSpot);
	/** Every frame; Hand in the rules' units */
	void Show(const RYSurgery::FLogic& Fish, const FVector2D& Hand, bool bPressing, float DeltaSeconds);
	void React(ACH_Prisoner* Who, const FRYTaskEvent& Event, const RYSurgery::FLogic& Fish);
	void GetView(FVector& OutLocation, FRotator& OutRotation, float& OutFov) const;
	/** A point of the rules in the world, Z in units above the belly's edge */
	FVector World(double X, double Y, double Z) const { return Spot.Work.TransformPosition(FVector(X, Y, Z) * Spot.Unit); }
	/** How high the closed belly is there (units) */
	double BellyAt(double X) const;

	static constexpr float Fov = 50.f;

private:
	struct FPiece
	{
		TObjectPtr<UStaticMeshComponent> Mesh;
		FVector Scale = FVector::OneVector;
		/** The mesh's own middle, scaled (cm) */
		FVector Middle = FVector::ZeroVector;
		FRYSpringVector At;
		FRYSpring Squash;
		FVector Fall = FVector::ZeroVector;
		float Spin = 0.f, Turned = 0.f;
		bool bLoose = false;
		bool bLanded = false;
		bool bShown = false;
		float Gone = 0.f;
	};

	UStaticMeshComponent* Part(UStaticMesh* Mesh);
	void MakeInside(const RYSurgery::FLogic& Fish);
	void Fit(FPiece& Piece, const FVector& Units) const;
	void Sound(ERYProcSfx Sfx, float Volume, float Pitch) const;
	void ShowGoo();
	void HideGoo();

	UPROPERTY() TObjectPtr<UPointLightComponent> WorkLight;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> Scalpel;
	UPROPERTY(Transient) TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY(Transient) TObjectPtr<UTexture2D> GooTexture;

	FFishBellySpot Spot;
	TArray<FPiece> Organs, Gems;
	/** The line: what is still to be cut, and the slit */
	TArray<UStaticMeshComponent*> Dashes, Slit;
	FRYSpringVector Blade;
	FRYSpring BladeSlip;
	float Clock = 0.f;
	float SawTimer = 0.f;
	bool bInside = false;

	FSlateBrush GooBrush;
	TSharedPtr<SWidget> Goo;
	double GooSince = 0.0;
};
