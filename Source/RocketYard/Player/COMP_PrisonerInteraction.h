#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PrisonerInteraction.generated.h"

class ACH_Prisoner;
class UAnimSequence;

/** F3-08: the prisoner's use key (interactables in front of the camera) and the shove. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerInteraction : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerInteraction();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Interaction")
	void Server_TryInteract();

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Chaos")
	void Server_MeleeShove();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayShoveAnim();

	/** The line the use key traces along (camera forward, InteractRange long). */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Interaction")
	void GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const;

	// Input (owning client)
	void HandleInteract();
	void HandleShove();

protected:
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Interaction")
	float InteractRange = 250.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Chaos")
	float ShoveRange = 180.f;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Animation")
	TObjectPtr<UAnimSequence> ShoveAnim;

private:
	ACH_Prisoner* Prisoner() const;
	double NextShoveTime = 0.0;
};
