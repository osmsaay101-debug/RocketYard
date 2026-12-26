// Rocket Yard — G-174: nobody climbs over the bridge checkpoint, and nothing is thrown over it; the way through is its door.

#pragma once

#include "CoreMinimal.h"

class AActor;
class UBoxComponent;

/**
 * Invisible shapes, built when the game starts and on every machine (a guest's own body walks against them too). They stop bodies and
 * thrown things only: no camera, no sight, no light, no use key. The numbers were measured in the map (Tools/UE5/measure_checkpoint_g174.py).
 */
namespace RYCheckpointWall
{
	/** Lower than whoever stands on the lowest roof there (648), higher than the head of whoever jumps on the ground below it (693). World Z, cm */
	constexpr double Under = 720.0;
	constexpr double Top = 1400.0;

	/** World boxes over the hall, along both sides of the bridge's cage, and over the frame of the yard's gate */
	ROCKETYARD_API TArray<FBox> GetBoxes();

	/** A box in Owner's own axes */
	ROCKETYARD_API UBoxComponent* Add(AActor* Owner, const FBox& Local);

	/** All of GetBoxes, wherever Owner stands */
	ROCKETYARD_API void Build(AActor* Owner);

	/** The bars of the cage or the walls of the hall are between these two: nothing is handed through there */
	ROCKETYARD_API bool IsBetween(const FVector& A, const FVector& B);
}
