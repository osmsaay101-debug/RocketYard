#include "Player/RYBentRod.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "WorkStations/FishingBobber.h"

URYBentRod::URYBentRod()
{
	SetMobility(EComponentMobility::Movable);
	SetCollisionEnabled(ECollisionEnabled::NoCollision);
	SetCanEverAffectNavigation(false);
	ForwardAxis = ESplineMeshAxis::Z;
	SplineUpDir = FVector::YAxisVector; // straight, it lies exactly where the model does
	SplineBoundaryMin = 0.f;
	SplineBoundaryMax = Length;
	bAllowSplineEditingPerInstance = false;
}

void URYBentRod::CurveFor(const FVector2D& Way, float Load, FVector& OutTip, FVector& OutTangent)
{
	// Aside: Out * t^3. Up: what keeps every piece as long as it was
	const double Out = 48.0 * FMath::Clamp(Load, 0.f, 1.f);
	const double Slope = 3.0 * Out / Length;
	const double Slope2 = Slope * Slope;
	const FVector2D To = Way.GetSafeNormal() * Out;
	OutTip = FVector(To.X, To.Y, Length * (1.0 - Slope2 / 10.0 - Slope2 * Slope2 / 72.0));
	OutTangent = FVector(3.0 * To.X, 3.0 * To.Y, Length * FMath::Sqrt(FMath::Max(0.05, 1.0 - Slope2)));
}

bool URYBentRod::CanBend(const UStaticMesh* RodMesh)
{
	if (!RodMesh)
	{
		return false;
	}
	for (const FStaticMaterial& Slot : RodMesh->GetStaticMaterials())
	{
		if (!Slot.MaterialInterface || !Slot.MaterialInterface->GetUsageByFlag(MATUSAGE_SplineMesh))
		{
			return false;
		}
	}
	return true;
}

float URYBentRod::LoadOf(const AFishingBobber* Bobber, float Seconds)
{
	if (!Bobber)
	{
		return 0.f;
	}
	if (!Bobber->IsReelingForDisplay())
	{
		// A nibble taps on the tip, the bite pulls it down
		return Bobber->BobberState == EFishingBobberState::Biting ? 0.4f : Bobber->Nibble > 0 ? 0.16f * FMath::Abs(FMath::Sin(Seconds * 11.f)) : 0.f;
	}
	const FFishFight& Fight = Bobber->GetFight();
	if (Fight.GetRow().bStraightReel)
	{
		return Bobber->ReelSpeed > 0.1f ? 0.3f + 0.35f * Fight.GetRow().Pull : 0.2f; // G-177: a dead weight, the heavier the more
	}
	float Load = 0.f;
	switch (Fight.GetPhase())
	{
	case EFishPhase::Slack: Load = Bobber->ReelSpeed > 0.1f ? 0.26f : 0.08f; break;
	case EFishPhase::Run:   Load = 0.32f + 0.2f * Fight.GetRow().Pull; break;
	case EFishPhase::Tell:  Load = 0.34f; break;
	case EFishPhase::Shore: Load = 0.55f + 0.2f * Fight.GetLift() + 0.06f * FMath::Sin(Seconds * 13.f); break;
	default:                Load = Bobber->ReelSpeed > 0.1f ? 0.32f : 0.2f; break;
	}
	Load += 0.45f * Bobber->LineTension;
	return FMath::Min(1.f, Load + FMath::Max(0.f, Bobber->LineTension - 0.6f) * 0.12f * FMath::Sin(Seconds * 60.f)); // it trembles near the end
}

void URYBentRod::UpdateRod(float DeltaSeconds, UStaticMeshComponent* Rod, UStaticMesh* RodMesh, const AFishingBobber* Bobber, bool bShadow)
{
	const UWorld* World = GetWorld();
	if (!World || !Rod)
	{
		return;
	}
	FVector2D Want = FVector2D::ZeroVector;
	if (IsValid(Bobber) && !Bobber->IsHidden() && RodMesh && Rod->IsVisible())
	{
		// Only what pulls across the rod bends it: held straight at the fish it stays straight
		const FVector To = Rod->GetComponentTransform().InverseTransformPosition(Bobber->GetActorLocation()) - FVector(0.0, 0.0, Length);
		const double Across = FVector2D(To.X, To.Y).Size() / FMath::Max(1.0, To.Size());
		Want = FVector2D(To.X, To.Y).GetSafeNormal() * (LoadOf(Bobber, World->GetTimeSeconds()) * FMath::Min(1.0, 1.5 * Across));
	}
	const FVector2D Now(Side.Update(static_cast<float>(Want.X), DeltaSeconds, 5.f, 0.4f), Front.Update(static_cast<float>(Want.Y), DeltaSeconds, 5.f, 0.4f));

	if (Checked != RodMesh)
	{
		Checked = RodMesh;
		bBends = CanBend(RodMesh);
	}
	const bool bWant = bBends && Rod->IsVisible() && (Now.Size() > 0.015 || !Want.IsNearlyZero());
	if (bWant)
	{
		if (!bBent || FVector2D::DistSquared(Now, Drawn) > FMath::Square(0.003))
		{
			Drawn = Now;
			FVector Tip, Tangent;
			CurveFor(Now, static_cast<float>(Now.Size()), Tip, Tangent);
			TipNow = Tip;
			SetStartAndEnd(FVector::ZeroVector, FVector(0.0, 0.0, Length), Tip, Tangent, true);
		}
		if (GetStaticMesh() != RodMesh)
		{
			SetStaticMesh(RodMesh);
		}
		if (Rod->GetStaticMesh())
		{
			Rod->SetStaticMesh(nullptr); // its transform goes on carrying the reel, the hooks and the hands
		}
		if (CastShadow != bShadow)
		{
			SetCastShadow(bShadow);
		}
	}
	else if (bBent && RodMesh && !Rod->GetStaticMesh())
	{
		Rod->SetStaticMesh(RodMesh);
	}
	if (bWant != bBent)
	{
		bBent = bWant;
		SetVisibility(bBent);
		if (!bBent)
		{
			TipNow = FVector(0.0, 0.0, Length);
		}
	}
}
