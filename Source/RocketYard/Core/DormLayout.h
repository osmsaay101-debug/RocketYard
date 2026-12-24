#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "DormLayout.generated.h"

/** G-129: one place of the dorm island as it was set in the layout editor (Tools/DormEditor). Rows: Dorm, Canteen, PistiTable, OkeyTable */
USTRUCT(BlueprintType)
struct ROCKETYARD_API FRYDormPlaceRow : public FTableRowBase
{
	GENERATED_BODY()

	/** cm, world */
	UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "RocketYard|DormLayout")
	FVector Location = FVector::ZeroVector;
};

/**
 * What stands in the map (pitches, gym, the building, the wall) is moved there by Tools/UE5/dorm_layout_g129.py.
 * What the server spawns, and what the code knows about the building, reads its place here (DT_DormLayout).
 */
namespace RYDormLayout
{
	/** The place of a row, or Default when the table does not have it */
	ROCKETYARD_API FVector Spot(FName Row, const FVector& Default);

	/** How far the building was moved from where the fixed positions in the code were measured */
	ROCKETYARD_API FVector DormShift();
}
