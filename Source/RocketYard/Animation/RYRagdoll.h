#pragma once

#include "CoreMinimal.h"

class ACharacter;

/**
 * F3-05: ragdoll on a character's mesh using its physics asset (PHYS_*_V3). Purely visual: the capsule stays where it
 * is and keeps the gameplay position; Stop puts the mesh back on the capsule exactly as it was.
 */
namespace RYRagdoll
{
	ROCKETYARD_API void Start(ACharacter* Character);
	ROCKETYARD_API void Stop(ACharacter* Character);
	ROCKETYARD_API bool IsActive(const ACharacter* Character);
}
