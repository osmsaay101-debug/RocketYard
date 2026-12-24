#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "DormLayout.generated.h"

/** G-129: one place of the dorm island as it was set in the layout editor (Tools/DormEditor). Rows: Dorm, Canteen, PistiTable, OkeyTable, ArmWrestleTable, DormHole */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYDormPlaceRow : public FTableRowBase
{
	GENERATED_BODY()

	/** cm, world. DormHole: how far the hole was moved, in the building's own axes */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DormLayout")
	FVector Location = FVector::ZeroVector;

	/** Degrees it was turned from how it stood at first, clockwise seen from above */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DormLayout")
	float Turn = 0.f;
};

/**
 * What stands in the map (pitches, gym, the building, the wall) is moved there by Tools/UE5/dorm_layout_g129.py.
 * What the server spawns, and what the code knows about the building, reads its place here (DT_DormLayout).
 */
namespace RYDormLayout
{
	/** Where a row's thing stands now; Default is where it stands without the table, its turn counts from there */
	ROCKETYARD_API FTransform Place(FName Row, const FTransform& Default);

	/** From where something at the building was when the fixed positions in the code were measured to where it is now */
	ROCKETYARD_API FTransform Dorm();

	/** G-138: between the building's own walls, wherever it stands now. Under the awning before its door is outside. */
	ROCKETYARD_API bool IsInsideDorm(const FVector& Location);

	/** The nearest spot a man can walk on inside the yard's wall: what goes along with the building must not end up in the wall */
	ROCKETYARD_API FVector InYard(const FVector& At);
}
