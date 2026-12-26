// Shared by CaveOddity.cpp, CaveOddityGoods.cpp and BrakeCart.cpp only
#pragma once

#include "CoreMinimal.h"
#include "Core/RocketYardTypes.h"

class ACaveOddity;
class ACH_Prisoner;
class APawn;
class UPrimitiveComponent;

namespace OddLocal
{
	/** Every find of every world in this process, in the order they came */
	extern TArray<TWeakObjectPtr<ACaveOddity>> All;

	void Tell(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info);
	/** Both hands are his own and he is on his feet */
	bool HandsFree(const ACH_Prisoner* Who);
	/** Can go on holding what he has in his hands */
	bool CanHold(const ACH_Prisoner* Who);
	/** Something that can move and carry a find along: the elevator's cage, the cart's hopper, the tuktuk's bed */
	bool CarriesThings(const UPrimitiveComponent* Floor);

	// G-156: a stack in the belt bag knows its cracks only as a sum (FInventoryItemData::Cracks), one piece of it has the average.
	// Templates, so that this builds with and without that field.
	template <typename ItemType>
	int32 WearOf(const ItemType& Item)
	{
		if constexpr (requires { Item.Cracks; })
		{
			return FMath::Clamp(FMath::RoundToInt(static_cast<float>(Item.Cracks) / FMath::Max(1, Item.Quantity)), 0, 3);
		}
		else
		{
			return 0;
		}
	}

	template <typename ItemType>
	void GiveWear(ItemType& Item, int32 Wear)
	{
		if constexpr (requires { Item.Cracks; })
		{
			Item.Cracks = Wear * FMath::Max(1, Item.Quantity);
		}
	}
}
