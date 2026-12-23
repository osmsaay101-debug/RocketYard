// Shared by CaveOddity.cpp and CaveOddityGoods.cpp only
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
	/** Something that can move and carry a find along: the elevator's cage, the cart's hopper, the tuktuk's bed */
	bool CarriesThings(const UPrimitiveComponent* Floor);
}
