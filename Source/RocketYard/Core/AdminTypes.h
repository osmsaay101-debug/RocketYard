#pragma once

#include "CoreMinimal.h"
#include "AdminTypes.generated.h"

/** Play styles picked from the admin panel (F10) */
UENUM(BlueprintType)
enum class EAdminGameMode : uint8
{
	Normal,		// Regular gameplay
	Creative,	// Flies, never tires
	Spectator	// Creative + noclip, hidden from players and guards
};

/** Bit index inside ACH_Prisoner::AdminCheatFlags */
UENUM(BlueprintType)
enum class EAdminCheat : uint8
{
	InfiniteStamina,
	TaserImmunity,
	InfiniteOxygen,
	Unseen,	// G-225: no guard sees him
	DoubleSpeed,
	InfiniteItems	// G-13: acts as if every item is held in unlimited amounts; nothing is used up
};

UENUM(BlueprintType)
enum class EAdminAction : uint8
{
	RefillVitals,
	GiveCash,
	NextPhase,
	ToggleTimeFreeze,
	CompleteRocket,	// G-16: the rocket jumps to its finished state (ready to board and launch)
	CompleteQuota,	// G-131: everything that is asked for today counts as delivered
	GiveTools		// G-150: pick, axe, rod and headlamp without the way to their stands
};
