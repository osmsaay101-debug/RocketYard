#pragma once

#include "CoreMinimal.h"
#include "AdminTypes.generated.h"

/** Host-only play styles picked from the admin panel */
UENUM(BlueprintType)
enum class EAdminGameMode : uint8
{
	Normal,		// Regular gameplay
	Creative,	// Flies, takes no damage, never tires
	Spectator	// Creative + noclip, hidden from players and guards
};

/** Bit index inside ACH_Prisoner::AdminCheatFlags */
UENUM(BlueprintType)
enum class EAdminCheat : uint8
{
	GodMode,
	InfiniteStamina,
	TaserImmunity,
	InfiniteOxygen,
	NoSuspicion,
	DoubleSpeed,
	InfiniteItems	// G-13: acts as if every item is held in unlimited amounts; nothing is used up
};

UENUM(BlueprintType)
enum class EAdminAction : uint8
{
	RefillVitals,
	ResetSuspicion,
	GiveCash,
	NextPhase,
	ToggleTimeFreeze,
	CompleteRocket	// G-16: the rocket jumps to its finished state (ready to board and launch)
};
