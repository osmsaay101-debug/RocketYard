// Rocket Yard - G-15: the rocket assembly worked with the hands at a rig next to the console.
// ARocketSiteBase's tactile station: the bolt panel, the weld seam, the fuel tank with its gauge, the server's
// judging (its own aim and clock) and the drawing every machine does from the replicated progress.
#include "Escape/RocketSiteBase.h"

#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SplineComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketRig
{
	// Rig space (cm): the boards face +X (toward the player), Y runs sideways, Z up from the ground.
	// Seen by a player in front of the rig, +Y is on the left: the bolt panel left, the seam in the middle, the fuel right.
	const FVector BoltPanelCenter(1.5f, 62.f, 112.f);
	constexpr float BoltSpread = 14.f;
	constexpr float BoltOutX = 9.f;     // head centre with the bolt out
	constexpr float BoltInX = 4.75f;    // head centre screwed in
	constexpr float ShaftBehind = 5.25f;

	constexpr float SeamZ = 115.f;
	constexpr float SeamHalfLength = 26.f;
	constexpr float BeadX = 3.4f;
	constexpr float BeadSize = 5.f;
	constexpr int32 SeamPieces = 18;
	constexpr float GrooveX = 3.2f; // the groove's centre, just proud of the plate's face (x 3)

	const FVector TankCenter(18.f, -64.f, 30.f);
	const FVector NozzleCenter(18.f, -64.f, 66.f);
	const FVector NozzleTop(18.f, -64.f, 72.f);
	const FVector HoseCenter(10.f, -64.f, 92.f);
	const FVector DialCenter(3.5f, -64.f, 134.f);
	constexpr float DialRadius = 13.f;
	constexpr float NeedleMinDeg = -120.f;
	constexpr float NeedleMaxDeg = 120.f;

	const FLinearColor FrameColor(0.07f, 0.08f, 0.095f);
	const FLinearColor SteelColor(0.36f, 0.37f, 0.39f);
	const FLinearColor BoltColor(0.58f, 0.57f, 0.55f);
	const FLinearColor PlateColor(0.42f, 0.44f, 0.47f);
	const FLinearColor GrooveColor(0.02f, 0.02f, 0.02f);
	const FLinearColor CooledBead(0.17f, 0.16f, 0.155f);
	const FLinearColor TankColor(0.72f, 0.2f, 0.06f);
	const FLinearColor DarkColor(0.05f, 0.05f, 0.05f);
	const FLinearColor DialColor(0.9f, 0.9f, 0.86f);
	const FLinearColor NeedleColor(0.85f, 0.08f, 0.04f);
	const FLinearColor GreenColor(0.1f, 0.75f, 0.15f);

	FVector BoltLocal(int32 Index, float X)
	{
		// top-left, top-right, bottom-right, bottom-left as the player sees the panel
		static const float SY[] = { 1.f, -1.f, -1.f, 1.f };
		static const float SZ[] = { 1.f, 1.f, -1.f, -1.f };
		const int32 I = FMath::Clamp(Index, 0, 3);
		return FVector(X, BoltPanelCenter.Y + SY[I] * BoltSpread, BoltPanelCenter.Z + SZ[I] * BoltSpread);
	}

	FVector DialPoint(float AngleDeg, float Radius, float X)
	{
		// Angle from straight up, clockwise as the player sees the dial (toward -Y)
		const float A = FMath::DegreesToRadians(AngleDeg);
		return FVector(X, DialCenter.Y - FMath::Sin(A) * Radius, DialCenter.Z + FMath::Cos(A) * Radius);
	}

	UStaticMeshComponent* MakeMesh(AActor* Owner, const TCHAR* Name, USceneComponent* Parent, UStaticMesh* Mesh,
		const FVector& Loc, const FRotator& Rot, const FVector& SizeCm, bool bCollide)
	{
		UStaticMeshComponent* C = Owner->CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Mesh);
		C->SetRelativeLocationAndRotation(Loc, Rot);
		C->SetRelativeScale3D(SizeCm / 100.f);
		C->SetMobility(EComponentMobility::Movable);
		if (bCollide)
		{
			C->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		C->SetCanEverAffectNavigation(bCollide);
		C->SetGenerateOverlapEvents(false);
		return C;
	}
}

// ---------------------------------------------------------------------------------------------------------- build

void ARocketSiteBase::BuildRig()
{
	using namespace RocketRig;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeFinder(TEXT("/Engine/BasicShapes/Cube.Cube"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	UStaticMesh* Cube = CubeFinder.Object;
	UStaticMesh* Cyl = CylFinder.Object;
	UStaticMesh* Sphere = SphereFinder.Object;
	const FRotator AlongX(90.f, 0.f, 0.f); // a cylinder's axis turned to point at the player

	RigRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RigRoot"));
	RigRoot->SetupAttachment(RootComponent);
	RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));

	RigFrame = MakeMesh(this, TEXT("RigFrame"), RigRoot, Cube, FVector(-3.f, 0.f, 108.f), FRotator::ZeroRotator, FVector(4.f, 196.f, 104.f), true);
	for (int32 i = 0; i < 2; ++i)
	{
		RigLegs.Add(MakeMesh(this, i == 0 ? TEXT("RigLeg_0") : TEXT("RigLeg_1"), RigRoot, Cube, FVector(-3.f, i == 0 ? 92.f : -92.f, 28.f),
			FRotator::ZeroRotator, FVector(6.f, 8.f, 56.f), true));
	}

	// [E] on the rig itself (the console's own box is the other way in)
	RigInteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("RigInteractBox"));
	RigInteractBox->SetupAttachment(RigRoot);
	RigInteractBox->SetRelativeLocation(FVector(16.f, 0.f, 100.f));
	RigInteractBox->SetBoxExtent(FVector(22.f, 100.f, 62.f));
	RigInteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	RigInteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	RigInteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	RigInteractBox->SetCanEverAffectNavigation(false);

	// Bolts: a plate with four bolts standing out; each is screwed in on its own
	BoltPanel = MakeMesh(this, TEXT("BoltPanel"), RigRoot, Cube, BoltPanelCenter, FRotator::ZeroRotator, FVector(3.f, 46.f, 46.f), false);
	for (int32 i = 0; i < RigBolts; ++i)
	{
		BoltHeads.Add(MakeMesh(this, *FString::Printf(TEXT("BoltHead_%d"), i), RigRoot, Cube, BoltLocal(i, BoltOutX), FRotator::ZeroRotator,
			FVector(3.5f, 6.f, 6.f), false));
		BoltShafts.Add(MakeMesh(this, *FString::Printf(TEXT("BoltShaft_%d"), i), RigRoot, Cyl, BoltLocal(i, BoltOutX - ShaftBehind), AlongX,
			FVector(2.6f, 2.6f, 7.f), false));
	}

	// Weld: two hull plates with the seam between them, the beads laid along it
	WeldPlates.Add(MakeMesh(this, TEXT("WeldPlate_0"), RigRoot, Cube, FVector(1.5f, 0.f, SeamZ + 12.5f), FRotator::ZeroRotator, FVector(3.f, 60.f, 25.f), false));
	WeldPlates.Add(MakeMesh(this, TEXT("WeldPlate_1"), RigRoot, Cube, FVector(1.5f, 0.f, SeamZ - 12.5f), FRotator::ZeroRotator, FVector(3.f, 60.f, 25.f), false));
	// The straight groove: only shown when the seam spline is unusable (no points / no length)
	WeldSeam = MakeMesh(this, TEXT("WeldSeam"), RigRoot, Cube, FVector(GrooveX, 0.f, SeamZ), FRotator::ZeroRotator, FVector(1.f, 54.f, 1.6f), false);

	// The seam line on the hull plate: a gentle arch across the plate, on its face. The designer moves the points.
	WeldSeamSpline = CreateDefaultSubobject<USplineComponent>(TEXT("WeldSeamSpline"));
	WeldSeamSpline->SetupAttachment(RigRoot);
	WeldSeamSpline->ClearSplinePoints(false);
	const FVector SeamPoints[] = {
		FVector(BeadX, SeamHalfLength, SeamZ - 4.f),
		FVector(BeadX, SeamHalfLength / 3.f, SeamZ + 4.f),
		FVector(BeadX, -SeamHalfLength / 3.f, SeamZ + 4.f),
		FVector(BeadX, -SeamHalfLength, SeamZ - 4.f) };
	for (const FVector& P : SeamPoints)
	{
		WeldSeamSpline->AddSplinePoint(P, ESplineCoordinateSpace::Local, false);
	}
	WeldSeamSpline->UpdateSpline();
	// The groove is drawn as short pieces laid along the spline (LayoutWeldSeam)
	for (int32 i = 0; i < SeamPieces; ++i)
	{
		WeldSeamPieces.Add(MakeMesh(this, *FString::Printf(TEXT("WeldSeamPiece_%d"), i), RigRoot, Cube, FVector(GrooveX, 0.f, SeamZ),
			FRotator::ZeroRotator, FVector(1.f, 3.4f, 1.6f), false));
	}
	for (int32 i = 0; i < MaxWeldBeads; ++i)
	{
		UStaticMeshComponent* Bead = MakeMesh(this, *FString::Printf(TEXT("WeldBead_%d"), i), RigRoot, Sphere, FVector(BeadX, 0.f, SeamZ),
			FRotator::ZeroRotator, FVector(BeadSize), false);
		Bead->SetVisibility(false);
		Bead->SetCastShadow(false);
		WeldBeadMeshes.Add(Bead);
	}
	WeldLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("WeldLight"));
	WeldLight->SetupAttachment(RigRoot);
	WeldLight->SetRelativeLocation(FVector(14.f, 0.f, SeamZ));
	WeldLight->SetIntensityUnits(ELightUnits::Lumens);
	WeldLight->SetIntensity(0.f);
	WeldLight->SetAttenuationRadius(320.f);
	WeldLight->SetLightColor(FLinearColor(0.62f, 0.78f, 1.f));
	WeldLight->SetCastShadows(false);
	WeldLight->SetVisibility(false);

	// Fuel: a tank on the ground with its filler neck, the hose, and a gauge on the board
	FuelTank = MakeMesh(this, TEXT("FuelTank"), RigRoot, Cyl, TankCenter, FRotator::ZeroRotator, FVector(32.f, 32.f, 60.f), true);
	FuelNozzle = MakeMesh(this, TEXT("FuelNozzle"), RigRoot, Cyl, NozzleCenter, FRotator::ZeroRotator, FVector(9.f, 9.f, 12.f), false);
	FuelHose = MakeMesh(this, TEXT("FuelHose"), RigRoot, Cyl, HoseCenter, FRotator(18.f, 0.f, 0.f), FVector(3.5f, 3.5f, 44.f), false);
	HoseBaseLoc = HoseCenter;
	GaugeDial = MakeMesh(this, TEXT("GaugeDial"), RigRoot, Cyl, DialCenter, AlongX, FVector(DialRadius * 2.f, DialRadius * 2.f, 2.f), false);
	// Marks on the dial: empty (white), the green band (FuelMin..FuelMax), the red overflow
	const float MarkAngles[] = { NeedleMinDeg, 0.f, 0.f, 0.f, NeedleMaxDeg };
	for (int32 i = 0; i < 5; ++i)
	{
		GaugeMarks.Add(MakeMesh(this, *FString::Printf(TEXT("GaugeMark_%d"), i), RigRoot, Cube, DialPoint(MarkAngles[i], DialRadius - 2.f, DialCenter.X + 1.3f),
			FRotator::ZeroRotator, FVector(0.8f, 2.4f, 2.4f), false));
	}
	GaugeNeedlePivot = CreateDefaultSubobject<USceneComponent>(TEXT("GaugeNeedlePivot"));
	GaugeNeedlePivot->SetupAttachment(RigRoot);
	GaugeNeedlePivot->SetRelativeLocation(FVector(DialCenter.X + 1.8f, DialCenter.Y, DialCenter.Z));
	GaugeNeedle = MakeMesh(this, TEXT("GaugeNeedle"), GaugeNeedlePivot, Cube, FVector(0.f, 0.f, 5.f), FRotator::ZeroRotator, FVector(0.8f, 1.2f, 11.f), false);
}

void ARocketSiteBase::ApplyRigArt()
{
	using namespace RocketRig;
	// The art team's meshes replace the shapes as they are authored (1 unit = 1 cm, pivot where the shape's centre is)
	auto Use = [](UStaticMeshComponent* C, UStaticMesh* Mesh)
	{
		if (C && Mesh)
		{
			C->SetStaticMesh(Mesh);
			C->SetRelativeScale3D(FVector::OneVector);
		}
	};
	Use(RigFrame, RigFrameMesh);
	Use(BoltPanel, BoltPanelMesh);
	for (UStaticMeshComponent* C : BoltHeads)
	{
		Use(C, BoltHeadMesh);
	}
	for (UStaticMeshComponent* C : WeldPlates)
	{
		Use(C, WeldPlateMesh);
	}
	for (UStaticMeshComponent* C : WeldBeadMeshes)
	{
		Use(C, WeldBeadMesh);
	}
	Use(FuelTank, FuelTankMesh);
	Use(GaugeDial, GaugeDialMesh);
	Use(GaugeNeedle, GaugeNeedleMesh);
	// The engine shapes need turning / centring; an art mesh is authored in place (dial facing +X, needle pivot at the hub)
	if (GaugeDial && GaugeDialMesh)
	{
		GaugeDial->SetRelativeRotation(FRotator::ZeroRotator);
	}
	if (GaugeNeedle && GaugeNeedleMesh)
	{
		GaugeNeedle->SetRelativeLocation(FVector::ZeroVector);
	}
	// An art frame brings its own legs
	for (UStaticMeshComponent* Leg : RigLegs)
	{
		if (Leg)
		{
			Leg->SetVisibility(!RigFrameMesh);
			Leg->SetCollisionEnabled(RigFrameMesh ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
		}
	}

	// The rig stands where the level designer put it (RigOffset / RigYaw may be edited on the instance)
	if (RigRoot)
	{
		RigRoot->SetRelativeLocationAndRotation(RigOffset, FRotator(0.f, RigYaw, 0.f));
	}
	LayoutWeldSeam();

	// The green band follows FuelMin / FuelMax
	for (int32 i = 1; i <= 3 && i < GaugeMarks.Num(); ++i)
	{
		if (GaugeMarks[i])
		{
			const float F = FMath::Lerp(FuelMin, FMath::Min(FuelMax, 1.f), (i - 1) / 2.f);
			GaugeMarks[i]->SetRelativeLocation(DialPoint(FMath::Lerp(NeedleMinDeg, NeedleMaxDeg, F), DialRadius - 2.f, DialCenter.X + 1.3f));
		}
	}
}

void ARocketSiteBase::PaintRig()
{
	using namespace RocketRig;
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	// Only the code shapes are painted; an art mesh keeps its own materials
	auto PaintShape = [](UStaticMeshComponent* C, UStaticMesh* ArtSlot, const FLinearColor& Color, float Glow = 0.f)
	{
		if (C && !ArtSlot)
		{
			URYTactileFX::Paint(C, Color, Glow);
		}
	};
	PaintShape(RigFrame, RigFrameMesh, FrameColor);
	for (UStaticMeshComponent* Leg : RigLegs)
	{
		PaintShape(Leg, nullptr, FrameColor);
	}
	PaintShape(BoltPanel, BoltPanelMesh, SteelColor);
	for (UStaticMeshComponent* Shaft : BoltShafts)
	{
		PaintShape(Shaft, nullptr, FLinearColor(0.3f, 0.3f, 0.3f));
	}
	for (UStaticMeshComponent* Plate : WeldPlates)
	{
		PaintShape(Plate, WeldPlateMesh, PlateColor);
	}
	PaintShape(WeldSeam, nullptr, GrooveColor);
	for (UStaticMeshComponent* Piece : WeldSeamPieces)
	{
		PaintShape(Piece, nullptr, GrooveColor);
	}
	PaintShape(FuelTank, FuelTankMesh, TankColor);
	PaintShape(FuelNozzle, nullptr, DarkColor);
	PaintShape(FuelHose, nullptr, DarkColor);
	PaintShape(GaugeDial, GaugeDialMesh, DialColor);
	PaintShape(GaugeNeedle, GaugeNeedleMesh, NeedleColor, 3.f);
	for (int32 i = 0; i < GaugeMarks.Num(); ++i)
	{
		const FLinearColor C = i == 0 ? FLinearColor(0.85f, 0.85f, 0.85f) : (i == 4 ? NeedleColor : GreenColor);
		PaintShape(GaugeMarks[i], nullptr, C, i == 0 ? 0.f : 2.5f);
	}

	// Two looks per bolt (steel, glowing target) and per bead (glowing hot, cooled metal); swapped as they change
	BoltPaintMIDs.SetNum(BoltHeads.Num());
	BoltGlowMIDs.SetNum(BoltHeads.Num());
	for (int32 i = 0; i < BoltHeads.Num(); ++i)
	{
		if (UStaticMeshComponent* Head = BoltHeads[i])
		{
			BoltGlowMIDs[i] = BoltHeadMesh ? nullptr : URYTactileFX::Paint(Head, FLinearColor(1.f, 0.75f, 0.25f), 3.f);
			BoltPaintMIDs[i] = BoltHeadMesh ? nullptr : URYTactileFX::Paint(Head, BoltColor, 0.f);
		}
	}
	BeadGlowMIDs.SetNum(WeldBeadMeshes.Num());
	BeadPaintMIDs.SetNum(WeldBeadMeshes.Num());
	for (int32 i = 0; i < WeldBeadMeshes.Num(); ++i)
	{
		if (UStaticMeshComponent* Bead = WeldBeadMeshes[i])
		{
			BeadGlowMIDs[i] = URYTactileFX::Paint(Bead, FLinearColor(1.f, 0.85f, 0.6f), 30.f);
			// An art bead keeps its own material once cooled (SetBeadLook clears the override then)
			BeadPaintMIDs[i] = WeldBeadMesh ? nullptr : URYTactileFX::Paint(Bead, CooledBead, 0.f);
			if (WeldBeadMesh)
			{
				Bead->EmptyOverrideMaterials();
			}
		}
	}
	VisBoltGlowIndex = -2;
	for (int32& Look : VisBeadLook)
	{
		Look = -1;
	}
}

// ---------------------------------------------------------------------------------------------------------- geometry

FVector ARocketSiteBase::GetBoltLocation(int32 Index) const
{
	const FTransform T = RigRoot ? RigRoot->GetComponentTransform() : GetActorTransform();
	const FVector Local = RocketRig::BoltLocal(Index, RocketRig::BoltOutX);
	return T.TransformPosition(Local);
}

int32 ARocketSiteBase::GetWeldBeadCount() const
{
	return FMath::Clamp(WeldBeads, 2, MaxWeldBeads);
}

bool ARocketSiteBase::HasSeamSpline() const
{
	return WeldSeamSpline && WeldSeamSpline->GetNumberOfSplinePoints() >= 2 && WeldSeamSpline->GetSplineLength() > 1.f;
}

float ARocketSiteBase::GetWeldSeamLength() const
{
	return HasSeamSpline() ? WeldSeamSpline->GetSplineLength() : RocketRig::SeamHalfLength * 2.f;
}

FVector ARocketSiteBase::GetWeldSeamPointAtDistance(float Distance) const
{
	const float L = GetWeldSeamLength();
	const float D = FMath::Clamp(Distance, 0.f, L);
	if (HasSeamSpline())
	{
		return WeldSeamSpline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World);
	}
	// The straight fallback: from the player's left (+Y) to the right (-Y)
	const FVector Local(RocketRig::BeadX, RocketRig::SeamHalfLength - D, RocketRig::SeamZ);
	const FTransform T = RigRoot ? RigRoot->GetComponentTransform() : GetActorTransform();
	return T.TransformPosition(Local);
}

FVector ARocketSiteBase::GetWeldBeadLocation(int32 Index) const
{
	// The beads sit evenly along the seam, bead 0 at its start
	const int32 N = GetWeldBeadCount();
	const float A = FMath::Clamp(Index, 0, N - 1) / static_cast<float>(N - 1);
	return GetWeldSeamPointAtDistance(A * GetWeldSeamLength());
}

void ARocketSiteBase::ProjectOntoSeam(const FVector& WorldPoint, float& OutAlong, float& OutOff) const
{
	if (HasSeamSpline())
	{
		// The nearest point of the seam line: how far along the seam it is and how far the point is from it
		const float Key = WeldSeamSpline->FindInputKeyClosestToWorldLocation(WorldPoint);
		OutAlong = WeldSeamSpline->GetDistanceAlongSplineAtSplineInputKey(Key);
		OutOff = FVector::Dist(WorldPoint, WeldSeamSpline->GetLocationAtSplineInputKey(Key, ESplineCoordinateSpace::World));
		return;
	}
	const FVector First = GetWeldSeamPointAtDistance(0.f);
	const FVector Dir = (GetWeldSeamPointAtDistance(GetWeldSeamLength()) - First).GetSafeNormal();
	OutAlong = FVector::DotProduct(WorldPoint - First, Dir);
	OutOff = (WorldPoint - First - Dir * OutAlong).Size();
}

void ARocketSiteBase::LayoutWeldSeam()
{
	using namespace RocketRig;
	const bool bSpline = HasSeamSpline() && RigRoot;
	if (WeldSeam)
	{
		WeldSeam->SetVisibility(!bSpline);
	}
	const float L = GetWeldSeamLength();
	const int32 Count = WeldSeamPieces.Num();
	for (int32 i = 0; i < Count; ++i)
	{
		UStaticMeshComponent* Piece = WeldSeamPieces[i];
		if (!Piece)
		{
			continue;
		}
		Piece->SetVisibility(bSpline);
		if (!bSpline)
		{
			continue;
		}
		// Piece i covers its share of the seam, turned along the seam's direction there, lying on the plate
		const float D = (i + 0.5f) * L / Count;
		const FTransform Rig = RigRoot->GetComponentTransform();
		const FVector Mid = Rig.InverseTransformPosition(WeldSeamSpline->GetLocationAtDistanceAlongSpline(D, ESplineCoordinateSpace::World));
		const FVector Tan = Rig.InverseTransformVectorNoScale(WeldSeamSpline->GetDirectionAtDistanceAlongSpline(D, ESplineCoordinateSpace::World));
		const FRotator Rot = FRotationMatrix::MakeFromXY(FVector::ForwardVector, Tan).Rotator();
		Piece->SetRelativeLocationAndRotation(FVector(GrooveX, Mid.Y, Mid.Z), Rot);
		Piece->SetRelativeScale3D(FVector(1.f, L / Count + 0.6f, 1.6f) / 100.f);
	}
}

FVector ARocketSiteBase::GetFuelNozzleLocation() const
{
	const FTransform T = RigRoot ? RigRoot->GetComponentTransform() : GetActorTransform();
	return T.TransformPosition(RocketRig::NozzleTop);
}

float ARocketSiteBase::GetBoltSinkVisual(int32 Index) const
{
	return (Index >= 0 && Index < RigBolts) ? VisBoltSink[Index] : 0.f;
}

bool ARocketSiteBase::IsWeldArcVisual() const
{
	return bVisArc;
}

// ---------------------------------------------------------------------------------------------------------- server

bool ARocketSiteBase::PlayerHasPart(APC_PrisonerController* Player, FName PartId) const
{
	if (PartId.IsNone())
	{
		return false;
	}
	if (HasPartReady(PartId))
	{
		return true;
	}
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && (Stash->CountItem(true, PartId) > 0 || Stash->HasInfiniteItems());
}

bool ARocketSiteBase::CanUseRig(APC_PrisonerController* Player) const
{
	// One pair of hands at the rig at a time
	const APC_PrisonerController* Worker = RigWorker.Get();
	if (!Worker || Worker == Player)
	{
		return true;
	}
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Worker);
	return !(Tactile && Tactile->IsWorkingAt(this));
}

FRocketAssemblyProgress* ARocketSiteBase::ServerEntryFor(APC_PrisonerController* Player)
{
	APlayerState* PS = Player ? Player->PlayerState.Get() : nullptr;
	const FName PartId = GetNextPartId();
	if (!HasAuthority() || !PS || PartId.IsNone())
	{
		return nullptr;
	}
	FRocketAssemblyProgress* Entry = AssemblyProgress.FindByPredicate([PS](const FRocketAssemblyProgress& E) { return E.Player == PS; });
	if (!Entry)
	{
		Entry = &AssemblyProgress.AddDefaulted_GetRef();
		Entry->Player = PS;
	}
	if (Entry->PartId != PartId)
	{
		*Entry = FRocketAssemblyProgress();
		Entry->Player = PS;
		Entry->PartId = PartId;
	}
	return Entry;
}

FString ARocketSiteBase::StepHint(ERocketAssemblyStep Kind)
{
	switch (Kind)
	{
	case ERocketAssemblyStep::Bolt:
		return TEXT("CIVATA: parlayan civataya bak, [Sol Tik] ile birer birer sik (cok hizli = yalama).");
	case ERocketAssemblyStep::Weld:
		return TEXT("KAYNAK: dikisin soluna bak, [Sol Tik] basili tut ve torcu dikis boyunca saga gezdir (bir yerde durursan isinir).");
	case ERocketAssemblyStep::Fuel:
		return TEXT("YAKIT: deponun agzina bak, [Sol Tik] basili tutup pompala, ibre yesildeyken birak (tasarsa dokulur).");
	}
	return FString();
}

FText ARocketSiteBase::TactileHint() const
{
	// Empty on purpose: the server sends the step's own instruction when the session starts (Interact), and a hint
	// from here would cover it on whichever machine runs the session's start last
	return FText::GetEmpty();
}

bool ARocketSiteBase::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const UWorld* World = GetWorld();
	const APlayerState* PS = Local ? Local->GetPlayerState() : nullptr;
	FRocketAssemblyProgress E;
	const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps();
	if (!World || !PS || Steps.Num() == 0 || !GetAssemblyProgressFor(PS, E))
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	const int32 StepIdx = FMath::Clamp(E.StepIndex, 0, Steps.Num() - 1);
	const ERocketAssemblyStep Kind = Steps[StepIdx];

	// ---- what changed since the last frame, for this player's own progress (one-off events become a short status)
	FRigHudMemory& M = HudMemory;
	if (!M.bInit || M.PartId != E.PartId || M.Player.Get() != PS)
	{
		M = FRigHudMemory();
		M.bInit = true;
		M.Player = PS;
		M.PartId = E.PartId;
		M.PartLabel = FText::FromString(GetPartLabel(E.PartId)); // looked up once per part, not every frame
		M.LastTime = Now;
		M.Step = E.StepIndex;
		M.Bolts = E.BoltsDone;
		M.Beads = E.WeldBead;
		M.Strips = E.StripCount;
		M.Overflows = E.OverflowCount;
		M.Overheats = E.OverheatCount;
		M.Misses = E.MissCount;
		M.WeldHeat = E.WeldState == ERocketWeldState::Overheated ? 1.f : 0.f;
	}
	// the real time since the last look: a long gap cools the estimate as long as the server's seam cooled
	const float Dt = FMath::Max(0.f, static_cast<float>(Now - M.LastTime));
	M.LastTime = Now;
	if (E.StepIndex != M.Step) { M.Step = E.StepIndex; M.StepTime = Now; M.WeldHeat = 0.f; }
	if (E.BoltsDone > M.Bolts) { M.BoltTime = Now; }
	M.Bolts = E.BoltsDone;
	if (E.StripCount != M.Strips) { M.Strips = E.StripCount; M.StripTime = Now; }
	if (E.OverflowCount != M.Overflows) { M.Overflows = E.OverflowCount; M.OverflowTime = Now; }
	if (E.MissCount != M.Misses) { M.Misses = E.MissCount; M.MissTime = Now; }
	// The seam's heat, followed with the server's rates: the arc heats it, a new bead takes most of it away, off cools it
	if (E.WeldBead > M.Beads) { M.WeldHeat *= 0.25f; }
	M.Beads = E.WeldBead;
	switch (E.WeldState)
	{
	case ERocketWeldState::Arc:
		M.WeldHeat = FMath::Min(0.99f, M.WeldHeat + Dt / FMath::Max(0.1f, WeldOverheatTime));
		break;
	case ERocketWeldState::Overheated:
		M.WeldHeat = bLocalHeld ? 1.f : FMath::Max(0.05f, M.WeldHeat - Dt / FMath::Max(0.1f, WeldCoolTime));
		break;
	default:
		M.WeldHeat = FMath::Max(0.f, M.WeldHeat - Dt / FMath::Max(0.1f, WeldCoolTime));
		break;
	}
	if (E.OverheatCount != M.Overheats)
	{
		// the server says it overheated: the seam is at full heat now, whatever the estimate lagged at
		M.Overheats = E.OverheatCount;
		M.OverheatTime = Now;
		M.WeldHeat = 1.f;
	}

	auto Recent = [Now](double T, double Window) { return Now - T < Window; };
	auto AddMeter = [&Out](const FText& Label, float Value, ERYTactileHudTone Tone, float ZoneMin, float ZoneMax, const FText& ValueText)
	{
		FRYTactileHudMeter& Meter = Out.Meters.AddDefaulted_GetRef();
		Meter.Label = Label;
		Meter.Value = FMath::Clamp(Value, 0.f, 1.f);
		Meter.ZoneMin = ZoneMin;
		Meter.ZoneMax = ZoneMax;
		Meter.Tone = Tone;
		Meter.ValueText = ValueText;
	};
	auto SetStatus = [&Out](const FText& S, ERYTactileHudTone Tone)
	{
		Out.Status = S;
		Out.StatusTone = Tone;
	};
	auto AddControl = [&Out](const FText& Key, const FText& Action, bool bHighlight)
	{
		Out.Controls.Emplace(Key, Action, bHighlight);
	};
	auto Percent = [](float V) { return FText::FromString(FString::Printf(TEXT("%d%%"), FMath::RoundToInt(V * 100.f))); };

	Out.Meters.Reserve(2);
	Out.Controls.Reserve(3);
	Out.Subtitle = FText::FromString(FString::Printf(TEXT("%s - adim %d/%d"), *M.PartLabel.ToString(), StepIdx + 1, Steps.Num()));
	const bool bStepJustDone = Recent(M.StepTime, 1.2);

	switch (Kind)
	{
	case ERocketAssemblyStep::Bolt:
	{
		const int32 Need = FMath::Max(1, BoltsPerStep);
		const int32 Done = FMath::Clamp(E.BoltsDone, 0, Need);
		const FText Count = FText::FromString(FString::Printf(TEXT("%d/%d"), Done, Need));
		Out.Title = INVTEXT("ROKET - CIVATA");
		Out.Progress = static_cast<float>(Done) / Need;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d/%d civata"), Done, Need));
		// Since the last turn this machine saw (later than the server's, so it errs on the safe side)
		const float Since = static_cast<float>(Now - M.BoltTime);
		const float Ready = BoltMinInterval > 0.f ? FMath::Clamp(Since / BoltMinInterval, 0.f, 1.f) : 1.f;
		const bool bWait = Done > 0 && Ready < 1.f;
		AddMeter(INVTEXT("SIKMA"), Out.Progress, ERYTactileHudTone::Good, -1.f, -1.f, Count);
		AddMeter(INVTEXT("DIS (YAVAS SIK)"), Ready, bWait ? ERYTactileHudTone::Bad : ERYTactileHudTone::Good, -1.f, -1.f, bWait ? INVTEXT("BEKLE") : INVTEXT("HAZIR"));
		// errors first: a step that just finished does not hide them
		if (Recent(M.StripTime, 1.6))
		{
			SetStatus(INVTEXT("Yalama oldu! Bastan, yavas sik"), ERYTactileHudTone::Bad);
		}
		else if (Recent(M.MissTime, 1.0))
		{
			SetStatus(INVTEXT("Iska! Parlayan civataya nisan al"), ERYTactileHudTone::Warn);
		}
		else if (bStepJustDone)
		{
			SetStatus(INVTEXT("Adim tamam!"), ERYTactileHudTone::Good);
		}
		else if (bWait)
		{
			SetStatus(INVTEXT("Yavas... dis yalanmasin"), ERYTactileHudTone::Warn);
		}
		else if (Recent(M.BoltTime, 0.8))
		{
			SetStatus(INVTEXT("Civata oturdu!"), ERYTactileHudTone::Good);
		}
		else
		{
			SetStatus(INVTEXT("Parlayan civatayi sik"), ERYTactileHudTone::Neutral);
		}
		AddControl(INVTEXT("LMB"), INVTEXT("Civatayi cevir"), !bWait);
		AddControl(INVTEXT("Mouse"), INVTEXT("Parlayan civataya nisan al"), false);
		break;
	}
	case ERocketAssemblyStep::Weld:
	{
		const int32 N = FMath::Max(1, GetWeldBeadCount());
		const int32 Beads = FMath::Clamp(E.WeldBead, 0, N);
		const float Heat = M.WeldHeat;
		const bool bOverheated = E.WeldState == ERocketWeldState::Overheated;
		Out.Title = INVTEXT("ROKET - KAYNAK");
		Out.Progress = static_cast<float>(Beads) / N;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("Dikis %d%%"), FMath::RoundToInt(Out.Progress * 100.f)));
		AddMeter(INVTEXT("DIKIS"), Out.Progress, ERYTactileHudTone::Good, -1.f, -1.f, FText::FromString(FString::Printf(TEXT("%d/%d"), Beads, N)));
		const ERYTactileHudTone HeatTone = (bOverheated || Heat > 0.85f) ? ERYTactileHudTone::Bad
			: (Heat > 0.6f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good);
		AddMeter(INVTEXT("TORC ISISI"), Heat, HeatTone, 0.f, 0.6f, bOverheated ? INVTEXT("ASIRI") : Percent(Heat));
		const bool bTorchOff = E.WeldState == ERocketWeldState::Idle;
		switch (E.WeldState)
		{
		case ERocketWeldState::Overheated:
			SetStatus(INVTEXT("Asiri isindi! Birak, sogusun"), ERYTactileHudTone::Bad);
			break;
		case ERocketWeldState::Cut:
			SetStatus(INVTEXT("Ark kesildi! Dikise geri don"), ERYTactileHudTone::Bad);
			break;
		case ERocketWeldState::Arc:
			if (Heat > 0.6f)
			{
				SetStatus(INVTEXT("Dikkat: isiniyor! Ilerle!"), ERYTactileHudTone::Warn);
			}
			else
			{
				SetStatus(INVTEXT("Dikiste! Saga dogru gezdir"), ERYTactileHudTone::Good);
			}
			break;
		default:
			if (bStepJustDone)
			{
				SetStatus(INVTEXT("Adim tamam!"), ERYTactileHudTone::Good);
			}
			else
			{
				SetStatus(Recent(M.OverheatTime, 3.0) && Heat > 0.05f ? INVTEXT("Soguyor...") : INVTEXT("Dikisin soluna nisan al, bas"), ERYTactileHudTone::Neutral);
			}
			break;
		}
		// the torch is off and the seam is not too hot: pressing is what to do now (also right as the step begins)
		AddControl(INVTEXT("LMB"), INVTEXT("Basili tut: ark"), bTorchOff);
		AddControl(INVTEXT("Mouse"), INVTEXT("Torcu dikis boyunca gezdir"), E.WeldState == ERocketWeldState::Arc || E.WeldState == ERocketWeldState::Cut);
		break;
	}
	case ERocketAssemblyStep::Fuel:
	{
		const float Fuel = FMath::Clamp(E.Fuel, 0.f, 1.f);
		const bool bInBand = Fuel >= FuelMin && Fuel <= FuelMax;
		Out.Title = INVTEXT("ROKET - YAKIT");
		Out.Progress = FuelMin > 0.f ? FMath::Clamp(Fuel / FuelMin, 0.f, 1.f) : 1.f;
		Out.ProgressText = FText::FromString(FString::Printf(TEXT("Depo %d%%"), FMath::RoundToInt(Fuel * 100.f)));
		const ERYTactileHudTone GaugeTone = bInBand ? ERYTactileHudTone::Good
			: (Fuel > FuelMax - 0.001f ? ERYTactileHudTone::Bad : (Fuel >= FuelMin - 0.12f ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral));
		AddMeter(INVTEXT("BASINC"), Fuel, GaugeTone, FuelMin, FuelMax, Percent(Fuel));
		if (Recent(M.OverflowTime, 2.0))
		{
			SetStatus(INVTEXT("Tasti! Yakit dokuldu, bastan"), ERYTactileHudTone::Bad);
		}
		else if (E.bPumping && bInBand)
		{
			SetStatus(INVTEXT("Yesilde! Simdi birak!"), ERYTactileHudTone::Good);
		}
		else if (E.bPumping && Fuel >= FuelMin - 0.12f)
		{
			SetStatus(INVTEXT("Dikkat: yaklasiyor!"), ERYTactileHudTone::Warn);
		}
		else if (E.bPumping)
		{
			SetStatus(INVTEXT("Pompaliyor..."), ERYTactileHudTone::Neutral);
		}
		else if (Recent(M.MissTime, 1.2))
		{
			SetStatus(INVTEXT("Hortumu deponun agzina tut"), ERYTactileHudTone::Warn);
		}
		else if (bStepJustDone)
		{
			SetStatus(INVTEXT("Adim tamam!"), ERYTactileHudTone::Good); // the step before this one just finished
		}
		else
		{
			SetStatus(INVTEXT("Deponun agzina nisan al, bas"), ERYTactileHudTone::Neutral);
		}
		AddControl(INVTEXT("LMB"), E.bPumping ? INVTEXT("Yesilde birak") : INVTEXT("Basili tut: pompala"), E.bPumping ? bInBand : true);
		AddControl(INVTEXT("Mouse"), INVTEXT("Hortumu deponun agzinda tut"), false);
		break;
	}
	}
	AddControl(INVTEXT("E"), INVTEXT("Tezgahtan ayril"), false);
	return true;
}

FVector ARocketSiteBase::TactileAnchor() const
{
	return RigRoot ? RigRoot->GetComponentLocation() : GetActorLocation();
}

bool ARocketSiteBase::IsFrontView(const FRYTactileAim& Aim) const
{
	// The boards face the rig's +X: the view must come at them from the front
	const FVector Normal = RigRoot ? RigRoot->GetForwardVector() : GetActorForwardVector();
	return FVector::DotProduct(Aim.ViewDir, Normal) < -0.1f;
}

void ARocketSiteBase::ServerEndRigSession(ERYTactileEndReason Reason)
{
	APC_PrisonerController* PC = RigWorker.Get();
	if (URYTactileComponent* Tactile = PC ? URYTactileComponent::FindFor(PC) : nullptr; Tactile && Tactile->IsWorkingAt(this))
	{
		Tactile->ServerEndSession(Reason); // TactileServerEnded clears the worker and his holds
	}
	if (RigWorker.Get() == PC)
	{
		RigWorker = nullptr;
		RigWorkerPS = nullptr;
	}
}

void ARocketSiteBase::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!HasAuthority() || !PC)
	{
		return;
	}
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC);
	auto Refuse = [Tactile]()
	{
		if (Tactile)
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Interrupted);
		}
	};
	// Who: only the one worker of the rig (sessions start in Interact, which takes the rig for him)
	if (RigWorker.IsValid() && RigWorker.Get() != PC)
	{
		Refuse();
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn());
	FRocketAssemblyProgress* Entry = ServerEntryFor(PC);
	if (!Entry || !PlayerHasPart(PC, Entry->PartId) || !Prisoner || Prisoner->IsTased() || bHasLaunched)
	{
		Refuse(); // the part is gone (fitted by a teammate), or the worker was stunned
		return;
	}
	RigWorker = PC;
	RigWorkerPS = PC->PlayerState;
	RigPlayer = PC->PlayerState;

	auto Tell = [PC](const FString& Msg, ENotifySeverity Severity)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Msg), Severity);
	};
	const double Now = GetWorld()->GetTimeSeconds();
	LastRigActivityTime = Now;
	if (Action == ERYTactileAction::Press || Action == ERYTactileAction::Release)
	{
		// A fresh press means the button went up: the hold that finished the last step is over
		Entry->bWaitForRelease = false;
	}
	const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps();
	const ERocketAssemblyStep Kind = Steps[FMath::Clamp(Entry->StepIndex, 0, Steps.Num() - 1)];

	switch (Kind)
	{
	case ERocketAssemblyStep::Bolt:
		if (Action == ERYTactileAction::Press)
		{
			ServerBoltPress(PC, *Entry, Aim); // may finish the step: Entry is not used after this
		}
		break;

	case ERocketAssemblyStep::Weld:
		if (Action == ERYTactileAction::Press)
		{
			if (Entry->WeldState == ERocketWeldState::Overheated)
			{
				Tell(TEXT("Dikis hala kizgin, biraz sogusun."), ENotifySeverity::Warning);
				break;
			}
			// The arc strikes; the tick decides from here on what the torch does at the seam (the heat stays)
			Entry->WeldState = ERocketWeldState::Arc;
		}
		else if (Action == ERYTactileAction::Release && Entry->WeldState != ERocketWeldState::Overheated)
		{
			Entry->WeldState = ERocketWeldState::Idle; // an overheated seam cools in the tick
		}
		break;

	case ERocketAssemblyStep::Fuel:
		if (Action == ERYTactileAction::Press)
		{
			// Where: the hose goes in only when the server sees the player look at the filler neck from the front
			if (IsFrontView(Aim) && Aim.DistanceToRay(GetFuelNozzleLocation()) <= NozzleAimTolerance)
			{
				Entry->bPumping = true;
			}
			else
			{
				++Entry->MissCount;
				Tell(TEXT("Hortumu deponun agzina tut."), ENotifySeverity::Info);
			}
		}
		else if (Action == ERYTactileAction::Release && Entry->bPumping)
		{
			Entry->bPumping = false;
			if (Entry->Fuel >= FuelMin && Entry->Fuel <= FuelMax)
			{
				ServerFinishStep(PC, *Entry);
				return;
			}
			Tell(FString::Printf(TEXT("Depo %%%d dolu. Yesile kadar doldur."), FMath::RoundToInt(Entry->Fuel * 100.f)), ENotifySeverity::Info);
		}
		break;
	}
	ForceNetUpdate();
}

void ARocketSiteBase::ServerBoltPress(APC_PrisonerController* PC, FRocketAssemblyProgress& Entry, const FRYTactileAim& Aim)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const int32 Target = FMath::Clamp(Entry.BoltsDone, 0, RigBolts - 1);
	// Where: the server's own view ray must pass the head of the bolt in turn, seen from the front of the panel
	if (!IsFrontView(Aim) || Aim.DistanceToRay(GetBoltLocation(Target)) > BoltAimTolerance)
	{
		++Entry.MissCount; // a clank on the plate, no turn
		return;
	}
	// How often: a turn sooner than BoltMinInterval after the last one strips the thread (server clock)
	if (Entry.BoltsDone > 0 && Now - Entry.LastBoltTime < BoltMinInterval)
	{
		Entry.BoltsDone = 0;
		++Entry.StripCount;
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Civata yalama oldu! Bastan, tek tek ve yavas sik.")), ENotifySeverity::Warning);
		return;
	}
	++Entry.BoltsDone;
	Entry.LastBoltTime = Now;
	if (Entry.BoltsDone >= BoltsPerStep)
	{
		ServerFinishStep(PC, Entry);
	}
}

void ARocketSiteBase::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (!HasAuthority())
	{
		return;
	}
	const APlayerState* PS = PC ? PC->PlayerState.Get() : nullptr;
	if (!PC && !RigWorker.IsValid())
	{
		PS = RigWorkerPS.Get(); // the worker's controller went first (he left the game): his state from the start
	}
	if (RigWorker.Get() == PC)
	{
		RigWorker = nullptr;
		RigWorkerPS = nullptr;
	}
	for (FRocketAssemblyProgress& Entry : AssemblyProgress)
	{
		if (PS && Entry.Player == PS)
		{
			Entry.bPumping = false;
			Entry.bWaitForRelease = false;
			if (Entry.WeldState != ERocketWeldState::Overheated)
			{
				Entry.WeldState = ERocketWeldState::Idle; // an overheated seam cools in the tick
			}
		}
	}
	ForceNetUpdate();
}

void ARocketSiteBase::ServerTickRig(float DeltaSeconds)
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	const double Now = World->GetTimeSeconds();

	// A player who left: his progress goes (nobody can finish it)
	if (AssemblyProgress.RemoveAll([](const FRocketAssemblyProgress& E) { return !IsValid(E.Player); }) > 0)
	{
		ForceNetUpdate();
	}

	// ---- the worker
	const FRocketAssemblyProgress* Heated = nullptr; // the seam under a burning arc this tick (it does not cool)
	bool bWorkerHolding = false;
	APC_PrisonerController* PC = RigWorker.Get();
	URYTactileComponent* Tactile = PC ? URYTactileComponent::FindFor(PC) : nullptr;
	if (PC && !(Tactile && Tactile->IsWorkingAt(this)))
	{
		RigWorker = nullptr; // the session ended somewhere else
		RigWorkerPS = nullptr;
		PC = nullptr;
	}
	if (PC)
	{
		APlayerState* PS = PC->PlayerState.Get();
		const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn());
		const FName PartId = GetNextPartId();
		FRocketAssemblyProgress* Entry = (PS && !PartId.IsNone())
			? AssemblyProgress.FindByPredicate([PS, PartId](const FRocketAssemblyProgress& E) { return E.Player == PS && E.PartId == PartId; })
			: nullptr;
		if (!Entry || !Prisoner || Prisoner->IsTased() || !PlayerHasPart(PC, PartId) || bHasLaunched)
		{
			// The part was fitted by a teammate / is gone, or the worker was stunned: he steps back from the rig
			ServerEndRigSession(ERYTactileEndReason::Interrupted);
			PC = nullptr;
		}
		else if (Now - LastRigActivityTime > RigIdleTimeout)
		{
			// Nobody blocks the rig for the team by standing at it doing nothing
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tezgahta uzun sure bir sey yapmadin; tezgah serbest birakildi.")), ENotifySeverity::Info);
			ServerEndRigSession(ERYTactileEndReason::Interrupted);
			PC = nullptr;
		}
		else
		{
			const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps();
			const ERocketAssemblyStep Kind = Steps[FMath::Clamp(Entry->StepIndex, 0, Steps.Num() - 1)];
			bWorkerHolding = Tactile->IsPrimaryHeld();
			// The hold that finished the last step does not work the next one
			const bool bHeld = bWorkerHolding && !Entry->bWaitForRelease;
			if (!bWorkerHolding)
			{
				Entry->bWaitForRelease = false;
			}

			if (Kind == ERocketAssemblyStep::Weld && Entry->WeldState != ERocketWeldState::Overheated)
			{
				if (!bHeld)
				{
					if (Entry->WeldState != ERocketWeldState::Idle)
					{
						Entry->WeldState = ERocketWeldState::Idle; // torch off
						ForceNetUpdate();
					}
				}
				else
				{
					// The torch's tip: where the server's own view of the player meets the plate (from the front)
					const FRYTactileAim Aim = Tactile->GetAim();
					const int32 N = GetWeldBeadCount();
					const FVector First = GetWeldBeadLocation(0);
					const float SeamLength = GetWeldSeamLength();
					const float Spacing = SeamLength / (N - 1);
					const FVector PlateNormal = RigRoot ? RigRoot->GetForwardVector() : GetActorForwardVector();
					FVector Hit;
					const bool bHit = IsFrontView(Aim) && Aim.HitPlane(First, PlateNormal, Hit) && FVector::Dist(Hit, Aim.ViewLoc) < 600.f;
					// Along the seam line (the spline): the nearest point of the seam, its distance from the start, how far off
					float Along = -1.0e6f;
					float Off = 1.0e6f;
					if (bHit)
					{
						ProjectOntoSeam(Hit, Along, Off);
					}
					const float SeamBand = WeldAimTolerance * 1.5f;
					const bool bOnSeam = bHit && Off <= SeamBand && Along >= -SeamBand && Along <= SeamLength + SeamBand;
					if (!bOnSeam)
					{
						// The arc breaks off; the seam cools while it is off (below)
						if (Entry->WeldState != ERocketWeldState::Cut)
						{
							Entry->WeldState = ERocketWeldState::Cut;
							ForceNetUpdate();
						}
					}
					else
					{
						if (Entry->WeldState != ERocketWeldState::Arc)
						{
							Entry->WeldState = ERocketWeldState::Arc;
							ForceNetUpdate();
						}
						Heated = Entry;
						// The arc on the seam heats it; only moving on to fresh metal (a new bead) takes the heat away
						Entry->WeldHeat += DeltaSeconds / FMath::Max(0.1f, WeldOverheatTime);
						const int32 Next = FMath::Clamp(Entry->WeldBead, 0, N - 1);
						const bool bNearNext = Aim.DistanceToRay(GetWeldBeadLocation(Next)) <= WeldAimTolerance;
						// Forward only: the torch must have come up to the next bead's spot (not stay on the last one)
						const bool bForward = Along >= Next * Spacing - 2.f;
						if (bNearNext && bForward && Now - Entry->LastBeadTime >= WeldBeadMinTime)
						{
							++Entry->WeldBead;
							Entry->LastBeadTime = Now;
							Entry->WeldHeat *= 0.25f;
							LastRigActivityTime = Now;
							ForceNetUpdate();
							if (Entry->WeldBead >= N)
							{
								Heated = nullptr;
								ServerFinishStep(PC, *Entry); // Entry is not used after this
								Entry = nullptr;
							}
						}
						else if (Entry->WeldHeat >= 1.f)
						{
							Entry->WeldState = ERocketWeldState::Overheated;
							Entry->WeldHeat = 1.f;
							++Entry->OverheatCount;
							PC->Client_ShowStatusMessage(FText::FromString(TEXT("Dikis asiri isindi! Birak, sogusun; torcu dikis boyunca gezdir.")), ENotifySeverity::Warning);
							ForceNetUpdate();
						}
					}
				}
			}
			else if (Kind == ERocketAssemblyStep::Fuel && Entry->bPumping)
			{
				if (!bHeld)
				{
					Entry->bPumping = false;
					ForceNetUpdate();
				}
				// The hose slips out when the player turns right away from the tank (the server's own view)
				else if (!IsFrontView(Tactile->GetAim()) || Tactile->GetAim().DistanceToRay(GetFuelNozzleLocation()) > NozzleAimTolerance * 3.f)
				{
					Entry->bPumping = false;
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Hortum depodan kaydi! Tekrar deponun agzina tut.")), ENotifySeverity::Warning);
					ForceNetUpdate();
				}
				else
				{
					Entry->Fuel += DeltaSeconds * FuelPerSecond;
					LastRigActivityTime = Now;
					if (Entry->Fuel > FuelMax)
					{
						Entry->Fuel = 0.f;
						Entry->bPumping = false;
						++Entry->OverflowCount;
						PC->Client_ShowStatusMessage(FText::FromString(TEXT("Depo tasti, yakit dokuldu! Bastan doldur.")), ENotifySeverity::Warning);
						ForceNetUpdate();
					}
				}
			}
		}
	}

	// ---- every progress: holds of anyone not at the rig with the button down are off; seams cool with the torch off
	const APlayerState* WorkerPS = PC ? PC->PlayerState.Get() : nullptr;
	for (FRocketAssemblyProgress& Entry : AssemblyProgress)
	{
		const bool bIsWorkerHolding = WorkerPS && Entry.Player == WorkerPS && bWorkerHolding;
		if (!bIsWorkerHolding && (Entry.bPumping || Entry.WeldState == ERocketWeldState::Arc || Entry.WeldState == ERocketWeldState::Cut))
		{
			Entry.bPumping = false;
			Entry.WeldState = ERocketWeldState::Idle;
			ForceNetUpdate();
		}
		if (&Entry == Heated || Entry.WeldHeat <= 0.f)
		{
			continue;
		}
		if (Entry.WeldState == ERocketWeldState::Overheated && bIsWorkerHolding)
		{
			continue; // still on it: no cooling until released
		}
		Entry.WeldHeat = FMath::Max(0.f, Entry.WeldHeat - DeltaSeconds / FMath::Max(0.1f, WeldCoolTime));
		if (Entry.WeldHeat <= 0.f && Entry.WeldState == ERocketWeldState::Overheated)
		{
			Entry.WeldState = ERocketWeldState::Idle; // cooled: the arc strikes again
			ForceNetUpdate();
		}
	}
}

// ---------------------------------------------------------------------------------------------------------- drawing

int32 ARocketSiteBase::RigStepPhase(ERocketAssemblyStep Kind, const TArray<ERocketAssemblyStep>& Steps, int32 StepIndex) const
{
	if (Steps.Num() == 0)
	{
		return -1; // the finished rocket: everything on the rig is done
	}
	const int32 Index = Steps.IndexOfByKey(Kind);
	if (Index == INDEX_NONE)
	{
		return 1;
	}
	return Index < StepIndex ? -1 : (Index == StepIndex ? 0 : 1);
}

void ARocketSiteBase::SetBeadLook(int32 Index, int32 Look, float Heat)
{
	UStaticMeshComponent* Bead = WeldBeadMeshes.IsValidIndex(Index) ? WeldBeadMeshes[Index].Get() : nullptr;
	if (!Bead)
	{
		return;
	}
	UMaterialInstanceDynamic* Glow = BeadGlowMIDs.IsValidIndex(Index) ? BeadGlowMIDs[Index].Get() : nullptr;
	UMaterialInstanceDynamic* Plain = BeadPaintMIDs.IsValidIndex(Index) ? BeadPaintMIDs[Index].Get() : nullptr;
	const FVector BaseScale = WeldBeadMesh ? FVector::OneVector : FVector(RocketRig::BeadSize / 100.f);
	// 0 hidden, 1 hot (Heat 1 white-hot .. 0 dull red), 2 cooled metal, 3 the next bead's mark, 4 red-hot overheated blob
	if (Look != VisBeadLook[Index])
	{
		Bead->SetVisibility(Look != 0);
		if (Look == 2 && Plain)
		{
			Bead->SetMaterial(0, Plain);
		}
		else if (Look == 2 && WeldBeadMesh)
		{
			Bead->EmptyOverrideMaterials(); // the art bead's own cooled metal
		}
		else if (Look != 0 && Look != 2 && Glow)
		{
			Bead->SetMaterial(0, Glow);
		}
		Bead->SetRelativeScale3D(BaseScale * (Look == 3 ? 0.45f : (Look == 4 ? 1.35f : 1.f)));
		VisBeadLook[Index] = Look;
	}
	if (Glow && (Look == 1 || Look == 3 || Look == 4))
	{
		FLinearColor C;
		float G;
		if (Look == 1)
		{
			const float H = FMath::Clamp(Heat, 0.f, 1.f);
			C = FMath::Lerp(FLinearColor(0.45f, 0.06f, 0.02f), FLinearColor(1.f, 0.86f, 0.62f), H * H);
			G = FMath::Lerp(1.2f, 40.f, H * H * H);
		}
		else if (Look == 3)
		{
			C = FLinearColor(1.f, 0.8f, 0.3f);
			G = 1.f + 0.6f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 5.f);
		}
		else
		{
			C = FLinearColor(1.f, 0.22f, 0.04f);
			G = 14.f + 4.f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 17.f);
		}
		Glow->SetVectorParameterValue(TEXT("Color"), C);
		Glow->SetScalarParameterValue(TEXT("Glow"), G);
	}
}

void ARocketSiteBase::TickRigVisuals(float DeltaSeconds)
{
	using namespace RocketRig;
	if (!URYTactileFX::ShowsCosmetics(this) || !RigRoot || BoltHeads.Num() < RigBolts)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	const FName Part = GetNextPartId();
	const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps(); // empty once the rocket is complete
	FRocketAssemblyProgress E;
	APlayerState* ShownPlayer = IsValid(RigPlayer) ? RigPlayer.Get() : nullptr;
	const bool bHas = ShownPlayer && GetAssemblyProgressFor(ShownPlayer, E);
	if (!bHas)
	{
		E = FRocketAssemblyProgress();
	}
	const int32 StepIdx = E.StepIndex;
	const int32 N = GetWeldBeadCount();
	const FVector Normal = RigRoot->GetForwardVector();

	// A new part / another player at the rig: draw it as it stands, no one-off FX
	// (also when the worker's progress arrives after the worker: its counters are not news)
	// The part was just fitted (the stage moved on): the last step's knock still plays
	const bool bPartFitted = bRigVisInit && !VisPart.IsNone() && Part != VisPart;
	const bool bReset = !bRigVisInit || Part != VisPart || VisPlayer.Get() != ShownPlayer || bHas != bVisHas;
	bVisHas = bHas;
	if (bReset)
	{
		bRigVisInit = true;
		VisPart = Part;
		VisPlayer = ShownPlayer;
		for (int32 i = 0; i < RigBolts; ++i)
		{
			VisBoltTurn[i] = 0.f;
			VisBoltTurnTarget[i] = 0.f;
		}
		VisStep = StepIdx;
		VisBolts = E.BoltsDone;
		VisStrip = E.StripCount;
		VisOverflow = E.OverflowCount;
		VisOverheat = E.OverheatCount;
		VisMiss = E.MissCount;
		for (double& T : VisBeadLitAt)
		{
			T = -1000.0;
		}
	}
	const bool bStepAdvanced = StepIdx > VisStep;
	const ERocketAssemblyStep PrevKind = (Steps.Num() > 0 && VisStep >= 0) ? Steps[FMath::Clamp(VisStep, 0, Steps.Num() - 1)] : ERocketAssemblyStep::Bolt;

	// ---- bolts
	const int32 BoltPhase = RigStepPhase(ERocketAssemblyStep::Bolt, Steps, StepIdx);
	const int32 Sunk = BoltPhase < 0 ? RigBolts : (BoltPhase == 0 ? FMath::Clamp(E.BoltsDone, 0, RigBolts) : 0);
	if (!bReset)
	{
		int32 TurnFrom = -1, TurnTo = -1;
		if (BoltPhase == 0 && E.BoltsDone > VisBolts)
		{
			TurnFrom = VisBolts;
			TurnTo = E.BoltsDone;
		}
		else if (bStepAdvanced && PrevKind == ERocketAssemblyStep::Bolt)
		{
			TurnFrom = VisBolts;
			TurnTo = RigBolts; // the last turn finished the step
		}
		for (int32 i = FMath::Max(0, TurnFrom); i < FMath::Min(TurnTo, RigBolts); ++i)
		{
			VisBoltTurnTarget[i] += 270.f;
			URYTactileFX::Sound(this, RatchetSound, ERYProcSfx::Ratchet, GetBoltLocation(i), 0.8f, 0.95f + 0.05f * i);
		}
		if (E.StripCount > VisStrip)
		{
			// The thread strips: sparks, every bolt pops back out
			const FVector At = GetBoltLocation(FMath::Clamp(VisBolts, 0, RigBolts - 1));
			URYTactileFX::Burst(this, At, Normal, FRYBurstParams::Sparks(14), BoltStripFX);
			URYTactileFX::Sound(this, BoltStripSound, ERYProcSfx::Crack, At, 0.9f, 1.3f);
			for (int32 i = 0; i < RigBolts; ++i)
			{
				if (VisBoltSink[i] > 0.1f)
				{
					VisBoltSink[i] = -0.7f; // overshoots outward, springs back
					VisBoltTurnTarget[i] -= 180.f;
				}
			}
		}
		if (E.MissCount > VisMiss)
		{
			const int32 FuelPhaseNow = RigStepPhase(ERocketAssemblyStep::Fuel, Steps, StepIdx);
			const FVector At = (FuelPhaseNow == 0) ? GetFuelNozzleLocation() : GetBoltLocation(FMath::Clamp(E.BoltsDone, 0, RigBolts - 1));
			URYTactileFX::Sound(this, MissClankSound, ERYProcSfx::Click, At, 0.35f, 0.6f);
		}
	}
	const int32 GlowBolt = BoltPhase == 0 ? FMath::Clamp(E.BoltsDone, 0, RigBolts - 1) : -1;
	for (int32 i = 0; i < RigBolts; ++i)
	{
		const float Target = i < Sunk ? 1.f : 0.f;
		const float OldSink = VisBoltSink[i];
		const float OldTurn = VisBoltTurn[i];
		VisBoltSink[i] = FMath::FInterpTo(VisBoltSink[i], Target, DeltaSeconds, VisBoltSink[i] < 0.f ? 5.f : 8.f);
		if (bReset)
		{
			VisBoltSink[i] = Target;
		}
		VisBoltTurn[i] = FMath::FInterpTo(VisBoltTurn[i], VisBoltTurnTarget[i], DeltaSeconds, 9.f);
		if (!bReset && FMath::Abs(VisBoltSink[i] - OldSink) < 1.0e-4f && FMath::Abs(VisBoltTurn[i] - OldTurn) < 0.01f)
		{
			continue; // at rest: no transform update
		}
		const float X = FMath::Lerp(BoltOutX, BoltInX, VisBoltSink[i]);
		if (UStaticMeshComponent* Head = BoltHeads[i])
		{
			Head->SetRelativeLocationAndRotation(BoltLocal(i, X), FRotator(0.f, 0.f, VisBoltTurn[i]));
		}
		if (BoltShafts.IsValidIndex(i) && BoltShafts[i])
		{
			BoltShafts[i]->SetRelativeLocation(BoltLocal(i, X - ShaftBehind));
		}
	}
	if (GlowBolt != VisBoltGlowIndex)
	{
		for (int32 i = 0; i < RigBolts; ++i)
		{
			UMaterialInstanceDynamic* M = (i == GlowBolt) ? (BoltGlowMIDs.IsValidIndex(i) ? BoltGlowMIDs[i].Get() : nullptr)
				: (BoltPaintMIDs.IsValidIndex(i) ? BoltPaintMIDs[i].Get() : nullptr);
			if (M && BoltHeads[i])
			{
				BoltHeads[i]->SetMaterial(0, M);
			}
		}
		VisBoltGlowIndex = GlowBolt;
	}
	if (GlowBolt >= 0 && BoltGlowMIDs.IsValidIndex(GlowBolt) && BoltGlowMIDs[GlowBolt])
	{
		BoltGlowMIDs[GlowBolt]->SetScalarParameterValue(TEXT("Glow"), 2.2f + 1.6f * FMath::Sin(static_cast<float>(Now) * 6.f));
	}
	if (BoltHeadMesh)
	{
		// An art bolt head keeps its own material: the bolt to turn pulses in size instead of glowing
		for (int32 i = 0; i < RigBolts; ++i)
		{
			if (UStaticMeshComponent* Head = BoltHeads[i])
			{
				const float Pulse = (i == GlowBolt) ? 1.12f + 0.1f * FMath::Sin(static_cast<float>(Now) * 6.f) : 1.f;
				if (!FMath::IsNearlyEqual(static_cast<float>(Head->GetRelativeScale3D().X), Pulse, 1.0e-3f))
				{
					Head->SetRelativeScale3D(FVector(Pulse));
				}
			}
		}
	}

	// ---- weld
	const int32 WeldPhase = RigStepPhase(ERocketAssemblyStep::Weld, Steps, StepIdx);
	const int32 Shown = WeldPhase < 0 ? N : (WeldPhase == 0 ? FMath::Clamp(E.WeldBead, 0, N) : 0);
	if (!bReset && Shown > VisBeadsShown)
	{
		for (int32 i = VisBeadsShown; i < Shown; ++i)
		{
			VisBeadLitAt[i] = Now;
		}
	}
	const bool bWelding = WeldPhase == 0 && bHas;
	const bool bOverheated = bWelding && E.WeldState == ERocketWeldState::Overheated;
	const int32 TipIndex = FMath::Clamp(Shown, 0, N - 1);
	for (int32 i = 0; i < MaxWeldBeads; ++i)
	{
		int32 Look = 0;
		float Heat = 0.f;
		if (i < N)
		{
			if (i < Shown)
			{
				const float Age = static_cast<float>(Now - VisBeadLitAt[i]);
				Look = Age < WeldGlowSeconds ? 1 : 2;
				Heat = 1.f - Age / FMath::Max(0.1f, WeldGlowSeconds);
			}
			else if (i == Shown && WeldPhase == 0)
			{
				Look = bOverheated ? 4 : 3;
			}
		}
		if (WeldBeadMeshes.IsValidIndex(i) && WeldBeadMeshes[i] && Look != 0 && Look != VisBeadLook[i])
		{
			WeldBeadMeshes[i]->SetWorldLocation(GetWeldBeadLocation(i)); // on the seam line
		}
		SetBeadLook(i, Look, Heat);
	}
	VisBeadsShown = Shown;

	const bool bArc = bWelding && E.WeldState == ERocketWeldState::Arc;
	const FVector Tip = GetWeldBeadLocation(TipIndex) + Normal * 1.5f;
	if (WeldLight)
	{
		WeldLight->SetVisibility(bArc);
		if (bArc)
		{
			// A little off the plate so the arc lights the rig and the welder, not one white spot
			WeldLight->SetWorldLocation(Tip + Normal * 28.f);
			WeldLight->SetIntensity(420.f * FMath::FRandRange(0.45f, 1.35f));
		}
	}
	if (bArc)
	{
		WeldFxTimer -= DeltaSeconds;
		if (WeldFxTimer <= 0.f)
		{
			WeldFxTimer = FMath::FRandRange(0.12f, 0.19f);
			URYTactileFX::Burst(this, Tip, (Normal + FVector(0.f, 0.f, 0.4f)).GetSafeNormal(), FRYBurstParams::WeldSparks(5), WeldSparksFX);
		}
		WeldSoundTimer -= DeltaSeconds;
		if (WeldSoundTimer <= 0.f)
		{
			WeldSoundTimer = 0.32f;
			URYTactileFX::Sound(this, WeldArcSound, ERYProcSfx::Arc, Tip, 0.55f, FMath::FRandRange(0.9f, 1.1f));
		}
	}
	else
	{
		WeldFxTimer = 0.f;
		WeldSoundTimer = 0.f;
	}
	if (!bReset && E.OverheatCount > VisOverheat)
	{
		URYTactileFX::Sound(this, WeldOverheatSound, ERYProcSfx::Hiss, Tip, 0.85f, 1.25f);
		URYTactileFX::Burst(this, Tip, FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.2f, 0.2f, 0.2f), 10), WeldSmokeFX);
	}
	if (bOverheated)
	{
		SmokeTimer -= DeltaSeconds;
		if (SmokeTimer <= 0.f)
		{
			SmokeTimer = 0.35f;
			URYTactileFX::Burst(this, Tip, FVector::UpVector, FRYBurstParams::Smoke(FLinearColor(0.22f, 0.21f, 0.2f), 3), WeldSmokeFX);
		}
	}
	bVisArc = bArc;

	// ---- fuel
	const int32 FuelPhase = RigStepPhase(ERocketAssemblyStep::Fuel, Steps, StepIdx);
	const bool bPumping = FuelPhase == 0 && bHas && E.bPumping;
	const float Fill = FuelPhase < 0 ? (FuelMin + FuelMax) * 0.5f : (FuelPhase == 0 ? E.Fuel : 0.f);
	float NeedleTarget = FMath::Lerp(NeedleMinDeg, NeedleMaxDeg, FMath::Clamp(Fill, 0.f, 1.f));
	if (bPumping)
	{
		NeedleTarget += 1.6f * FMath::Sin(static_cast<float>(Now) * 41.f);
	}
	const float OldNeedle = VisNeedleAngle;
	VisNeedleAngle = bReset ? NeedleTarget : FMath::FInterpTo(VisNeedleAngle, NeedleTarget, DeltaSeconds, 9.f);
	if (GaugeNeedlePivot && (bReset || FMath::Abs(VisNeedleAngle - OldNeedle) > 1.0e-3f))
	{
		GaugeNeedlePivot->SetRelativeRotation(FQuat(FVector::ForwardVector, FMath::DegreesToRadians(VisNeedleAngle)));
	}
	if (FuelHose && (bPumping || !bHoseAtRest))
	{
		// Shakes while the pump runs; put back once when it stops, then left alone
		const float Shake = bPumping ? 0.7f : 0.f;
		FuelHose->SetRelativeLocation(HoseBaseLoc + FVector(FMath::Sin(Now * 53.0), FMath::Sin(Now * 61.0 + 1.0), FMath::Sin(Now * 47.0 + 2.0)) * Shake);
		bHoseAtRest = !bPumping;
	}
	bVisPumping = bPumping;
	if (bPumping)
	{
		PumpSoundTimer -= DeltaSeconds;
		if (PumpSoundTimer <= 0.f)
		{
			PumpSoundTimer = 0.42f;
			URYTactileFX::Sound(this, FuelPumpSound, ERYProcSfx::Pump, GetFuelNozzleLocation(), 0.6f, 0.85f + 0.5f * FMath::Clamp(Fill, 0.f, 1.f));
		}
	}
	else
	{
		PumpSoundTimer = 0.f;
	}
	if (!bReset && E.OverflowCount > VisOverflow)
	{
		const FVector At = GetFuelNozzleLocation();
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Steam(18), FuelSteamFX);
		URYTactileFX::Sound(this, FuelOverflowSound, ERYProcSfx::Hiss, At, 1.f, 0.8f);
	}

	// ---- a step done: a solid knock at the rig
	if ((!bReset && bStepAdvanced) || bPartFitted)
	{
		URYTactileFX::Sound(this, StepDoneSound, ERYProcSfx::Thud, RigRoot->GetComponentLocation() + FVector(0.f, 0.f, 110.f), 0.7f, 1.1f);
	}

	VisStep = StepIdx;
	VisBolts = E.BoltsDone;
	VisStrip = E.StripCount;
	VisOverflow = E.OverflowCount;
	VisOverheat = E.OverheatCount;
	VisMiss = E.MissCount;
}

// ---------------------------------------------------------------------------------------------------------- local (the worker)

ERocketAssemblyStep ARocketSiteBase::LocalStepKind(const APlayerState* PS) const
{
	const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps();
	if (Steps.Num() == 0)
	{
		return ERocketAssemblyStep::Bolt;
	}
	FRocketAssemblyProgress E;
	const int32 Index = GetAssemblyProgressFor(PS, E) ? E.StepIndex : 0;
	return Steps[FMath::Clamp(Index, 0, Steps.Num() - 1)];
}

void ARocketSiteBase::LocalShowPropFor(ACH_Prisoner* Prisoner, ERocketAssemblyStep Kind)
{
	URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!T)
	{
		return;
	}
	switch (Kind)
	{
	case ERocketAssemblyStep::Bolt:
		// A ratchet wrench
		T->LocalShowHeldProp(WrenchPropMesh, WrenchPropMesh ? nullptr : URYTactileFX::PaintMaterial(), FVector(44.f, 17.f, -17.f), FRotator(0.f, -10.f, 25.f), FVector(3.f, 2.f, 24.f));
		if (!WrenchPropMesh)
		{
			URYTactileFX::Paint(T->GetHeldProp(), FLinearColor(0.6f, 0.6f, 0.62f));
		}
		break;
	case ERocketAssemblyStep::Weld:
		// The torch, pointing at the seam
		T->LocalShowHeldProp(TorchPropMesh, TorchPropMesh ? nullptr : URYTactileFX::PaintMaterial(), FVector(40.f, 15.f, -15.f), FRotator(0.f, -12.f, 0.f), FVector(20.f, 3.5f, 3.5f));
		if (!TorchPropMesh)
		{
			URYTactileFX::Paint(T->GetHeldProp(), FLinearColor(0.25f, 0.3f, 0.45f));
		}
		break;
	case ERocketAssemblyStep::Fuel:
		// The hose's nozzle
		T->LocalShowHeldProp(HosePropMesh, HosePropMesh ? nullptr : URYTactileFX::PaintMaterial(), FVector(40.f, 15.f, -17.f), FRotator(-8.f, -12.f, 0.f), FVector(18.f, 3.f, 3.f));
		if (!HosePropMesh)
		{
			URYTactileFX::Paint(T->GetHeldProp(), FLinearColor(0.06f, 0.06f, 0.06f));
		}
		break;
	}
	LocalPropKind = Kind;
	bLocalPropShown = true;
}

void ARocketSiteBase::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	bLocalHeld = false;
	HudMemory = FRigHudMemory(); // G-18: the HUD resyncs from the replicated progress on its next look
	LocalShowPropFor(Prisoner, LocalStepKind(Prisoner ? Prisoner->GetPlayerState() : nullptr));
}

void ARocketSiteBase::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (Action == ERYTactileAction::Press)
	{
		bLocalHeld = true;
		if (T && LocalPropKind == ERocketAssemblyStep::Bolt)
		{
			T->LocalKickProp(0.7f); // the wrench swings round
			URYTactileFX::HitStop(Prisoner, 0.04f, 0.12f);
		}
	}
	else if (Action == ERYTactileAction::Release)
	{
		bLocalHeld = false;
	}
}

void ARocketSiteBase::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!T)
	{
		return;
	}
	const ERocketAssemblyStep Kind = LocalStepKind(Prisoner->GetPlayerState());
	if (!bLocalPropShown || Kind != LocalPropKind)
	{
		LocalShowPropFor(Prisoner, Kind);
	}
	float Jiggle = 0.1f;
	if (bLocalHeld && Kind == ERocketAssemblyStep::Weld)
	{
		Jiggle = bVisArc ? 0.75f : 0.35f;
	}
	else if (Kind == ERocketAssemblyStep::Fuel && bVisPumping)
	{
		Jiggle = 0.5f; // the pump runs (the server's word): a hold that missed the neck or slipped out does not shake
	}
	T->LocalSetPropJiggle(Jiggle);
}

void ARocketSiteBase::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	bLocalHeld = false;
	bLocalPropShown = false;
}
