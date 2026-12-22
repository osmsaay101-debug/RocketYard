#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RocketCabinDoor.generated.h"

class ARocketSiteBase;
class UBoxComponent;

/** G-14: what pressing [E] on a cabin spot does */
UENUM(BlueprintType)
enum class ERocketCabinSpot : uint8
{
	/** At the finished rocket: go into the cabin room */
	Enter,
	/** The cabin's door: back out next to the rocket */
	Exit,
	/** A chair in the cabin: sit down (board); stand up again when already seated */
	Seat,
	/** The cabin console's launch button: asks "are you sure?", then the rocket takes off */
	Launch
};

/**
 * G-14: one [E] spot of the rocket's cabin room. The rocket site spawns these on every machine
 * (they are not replicated: the server's own copy takes the [E], each client's copy only shows the prompt).
 * All the rules (distance, rate, seats) live in ARocketSiteBase::UseCabinSpot.
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketCabinDoor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketCabinDoor();

	void Setup(ARocketSiteBase* InSite, ERocketCabinSpot InSpot, int32 InSeatIndex, const FVector& Extent);

	/** On every machine: the spot takes [E] only while the cabin can be used */
	void SetUsable(bool bUsable);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	ERocketCabinSpot GetSpot() const { return Spot; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	int32 GetSeatIndex() const { return SeatIndex; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Escape")
	bool IsUsable() const;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(Transient)
	TWeakObjectPtr<ARocketSiteBase> Site;

	ERocketCabinSpot Spot = ERocketCabinSpot::Enter;
	int32 SeatIndex = INDEX_NONE;
};
