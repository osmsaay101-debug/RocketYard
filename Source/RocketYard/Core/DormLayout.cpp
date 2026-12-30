#include "Core/DormLayout.h"

namespace
{
	const FVector MeasuredDorm(12150.f, -17500.f, 445.f); // SM_Dorm_Cellblock when the positions in the code were written

	const FRYDormPlaceRow* FindPlace(FName Row)
	{
		static TWeakObjectPtr<const UDataTable> Kept;
		if (!Kept.IsValid())
		{
			UDataTable* Loaded = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_DormLayout.DT_DormLayout"));
			if (Loaded)
			{
				Loaded->AddToRoot(); // G-316: without it every garbage collection meant a new blocking load
			}
			Kept = Loaded;
		}
		const UDataTable* Table = Kept.Get();
		return Table && Table->GetRowStruct() == FRYDormPlaceRow::StaticStruct() ? Table->FindRow<FRYDormPlaceRow>(Row, TEXT("DormLayout"), false) : nullptr;
	}
}

FTransform RYDormLayout::Place(FName Row, const FTransform& Default)
{
	const FRYDormPlaceRow* At = FindPlace(Row);
	return At ? FTransform(FRotator(0.f, At->Turn, 0.f).Quaternion() * Default.GetRotation(), At->Location) : Default;
}

FTransform RYDormLayout::Dorm()
{
	return FTransform(-MeasuredDorm) * Place(TEXT("Dorm"), FTransform(MeasuredDorm));
}

bool RYDormLayout::IsInsideDorm(const FVector& Location)
{
	// Measured in the map (Tools/UE5/check_dorm_inside_g138.py), from the building's middle: the outside walls end at 540 across
	// and 880 along, where the door is, the awning reaches 170 further; the corridor's roof is at 466
	const FVector In = Dorm().InverseTransformPosition(Location) - MeasuredDorm;
	return FMath::Abs(In.X) < 530.0 && FMath::Abs(In.Y) < 868.0 && In.Z < 466.0;
}

FVector RYDormLayout::InYard(const FVector& At)
{
	// the middle of the wall (Tools/UE5/place_dorm_wall_g70.py), 120 cm further in
	return FVector(FMath::Clamp(At.X, 8900.0, 13430.0), FMath::Clamp(At.Y, -18430.0, -14240.0), At.Z);
}
