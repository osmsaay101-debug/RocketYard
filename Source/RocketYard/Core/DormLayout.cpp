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
