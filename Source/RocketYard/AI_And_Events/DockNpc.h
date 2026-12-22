#pragma once

#include "CoreMinimal.h"

class AActor;
class UBoxComponent;
class USceneComponent;
class USkeletalMeshComponent;
class USkeletalMesh;
class UAnimSequence;

/** Shared setup for the standing NPCs that trade or play with prisoners (boat captains, smuggler, croupier, arm wrestler) */
struct FDockNpc
{
	/** Constructor only. The mesh origin is at the feet and the character faces +X of its parent. */
	static USkeletalMeshComponent* Create(AActor* Owner, USceneComponent* Parent, const FVector& FeetOffset);

	/** Constructor only. Invisible box that the [E] trace can hit */
	static UBoxComponent* CreateInteractBox(AActor* Owner, USceneComponent* Parent, const FVector& Center, const FVector& Extent);

	/** G-50: gives the NPC his own body and idle (DT_ShipFits); keeps the old ones when a pointer is null. Any time. */
	static void Dress(USkeletalMeshComponent* Mesh, USkeletalMesh* Body, UAnimSequence* Idle);

	/** Starts the looping idle; safe to call again after the mesh was hidden */
	static void PlayIdle(USkeletalMeshComponent* Mesh);
};
