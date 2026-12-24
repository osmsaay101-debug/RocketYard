#include "Core/DormLayout.h"

namespace
{
	const FVector MeasuredDorm(12150.f, -17500.f, 445.f); // SM_Dorm_Cellblock when the positions in the code were written

	const FRYDormPlaceRow* FindPlace(FName Row)
	{
		static TWeakObjectPtr<const UDataTable> Kept;
		if (!Kept.IsValid())
		{
			Kept = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_DormLayout.DT_DormLayout"));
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

FVector RYDormLayout::InYard(const FVector& At)
{
	// the middle of the wall (Tools/UE5/place_dorm_wall_g70.py), 120 cm further in
	return FVector(FMath::Clamp(At.X, 8900.0, 13430.0), FMath::Clamp(At.Y, -18430.0, -14240.0), At.Z);
}
