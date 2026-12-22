#pragma once

#include "CoreMinimal.h"
#include "Engine/HitResult.h"
#include "UObject/Interface.h"
#include "InteractableInterface.generated.h"

class APawn;

/** G-55: what a prisoner's hand does when he uses something (looks only). Grab has to stay the first one: it is what an
 *  interactable that says nothing about it gets. */
UENUM(BlueprintType)
enum class ERYHandGesture : uint8
{
	/** closes on it and pulls it in */
	Grab,
	/** the forefinger, a button */
	Press,
	/** a lever, a cord, a handle: hooks on and pulls */
	Pull,
	/** the flat hand */
	Push,
	/** a knob, a tap, a key */
	Turn,
	/** holds something out, palm up */
	Give,
	/** lets go of a ball */
	Throw,
	/** the hand stays where it is (sitting down, a wall that wants a tool) */
	None
};

UINTERFACE(MinimalAPI, Blueprintable)
class UInteractableInterface : public UInterface
{
	GENERATED_BODY()
};

class ROCKETYARD_API IInteractableInterface
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	void Interact(AController* Interactor);

	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	FText GetInteractPrompt() const;

	/** G-55: the hand movement for this use: who presses the key and what his look hits, for things with several parts.
	 *  Asked on the player's own machine (his hands) and on the server (what the others see); it must not change anything. */
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	ERYHandGesture GetHandGesture(APawn* Who, const FHitResult& Hit) const;
};
