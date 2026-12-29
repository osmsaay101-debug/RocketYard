#include "Environment/RYSmokeQuads.h"

#include "Components/InstancedStaticMeshComponent.h"

void RYSmokeQuads::Draw(UInstancedStaticMeshComponent* Quads, TArray<FRYPuff>& Puffs, const FVector& Eye, const FVector& EyeUp, FRYPuffStore& Store)
{
	constexpr double QuadSize = 100.0; // SM_SmokePuff, cm
	// The far ones first, so that the near ones lie over them
	Puffs.Sort([](const FRYPuff& A, const FRYPuff& B) { return A.Far > B.Far; });
	const int32 Shown = Quads ? FMath::Max(Quads->GetInstanceCount(), Puffs.Num()) : 0;
	if (Shown == 0)
	{
		return;
	}
	const FTransform Waits(FQuat::Identity, Puffs.Num() > 0 ? Puffs[0].At : Quads->GetComponentLocation(), FVector::ZeroVector);
	Store.Places.SetNumUninitialized(Shown, EAllowShrinking::No);
	Store.Data.SetNumZeroed(Shown * Numbers, EAllowShrinking::No);
	for (int32 i = 0; i < Shown; ++i)
	{
		float* Its = &Store.Data[i * Numbers];
		if (i >= Puffs.Num())
		{
			// A quad without a puff waits for the next one, too small to be seen
			Store.Places[i] = Waits;
			FMemory::Memzero(Its, sizeof(float) * Numbers);
			continue;
		}
		const FRYPuff& P = Puffs[i];
		const FVector To = (Eye - P.At).GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector);
		const bool bLong = P.Long > 1.05;
		const FVector Top = bLong ? P.Along : FQuat(To, P.Roll).RotateVector(EyeUp);
		// Shorter where one looks along it
		const double Stretch = bLong ? FMath::Lerp(1.0, P.Long, FMath::Max(FVector::CrossProduct(P.Along, To).Size(), 0.2)) : 1.0;
		Store.Places[i] = FTransform(FRotationMatrix::MakeFromXZ(To, Top).ToQuat(), P.At, FVector(1.0, P.Size / QuadSize, P.Size * Stretch / QuadSize));
		Its[0] = P.Opacity;
		Its[1] = P.Look;
		Its[2] = P.Age;
		Its[3] = P.Colour.R;
		Its[4] = P.Colour.G;
		Its[5] = P.Colour.B;
	}
	if (const int32 Missing = Shown - Quads->GetInstanceCount(); Missing > 0)
	{
		TArray<FTransform> New;
		New.Init(Waits, Missing);
		Quads->AddInstances(New, false, true, false);
	}
	Quads->SetCustomData(0, Shown - 1, Store.Data, false);
	Quads->BatchUpdateInstancesTransforms(0, Store.Places, true, true, true);
}
