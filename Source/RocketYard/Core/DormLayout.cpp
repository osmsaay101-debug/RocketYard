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

FVector RYDormLayout::Spot(FName Row, const FVector& Default)
{
	const FRYDormPlaceRow* Place = FindPlace(Row);
	return Place ? Place->Location : Default;
}

FVector RYDormLayout::DormShift()
{
	return Spot(TEXT("Dorm"), MeasuredDorm) - MeasuredDorm;
}
