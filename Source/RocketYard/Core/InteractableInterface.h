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
	/** G-124: a fist against the punch bag */
	Punch,
	/** the hand stays where it is (sitting down, a wall that wants a tool) */
	None
};

/** G-94: what using a thing means; Core/RYUseKeys.h says which key that is. Use has to stay the first one: it is what an
 *  interactable that says nothing about it gets. */
UENUM(BlueprintType)
enum class ERYUse : uint8
{
	/** a door, a button, a seller, a station */
	Use,
	/** a thing goes into the hand or the bag, or is put down again */
	Take,
	/** sits down, gets on a vehicle or a cart, and gets up or off again */
	Ride,
	/** pushes a cart, rights one that lies on its side, shoves with the fist */
	Hold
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

	/** G-94: what this use would be, so that it answers to one key only. Asked on the player's own machine (his prompt and
	 *  his keys) and on the server (which does nothing for the wrong key); it must not change anything. */
	UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "RocketYard|Interaction")
	ERYUse GetUseKind(APawn* Who, const FHitResult& Hit) const;

	/** G-220: where the key of what this look hits is drawn, in the world. One fixed place for each thing that can be used: it must
	 *  not depend on the point the look hits, only on which part that is. False: the middle of what is seen of the actor. */
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const { return false; }
};
