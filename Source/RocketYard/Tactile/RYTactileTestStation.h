// Rocket Yard - G-15: a bare tactile station for the tests of the shared base (session, range, rate, aim, FX).
// Not placed in any map; tests spawn it.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Tactile/RYTactileStation.h"
#include "RYTactileTestStation.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

UCLASS(NotPlaceable)
class ROCKETYARD_API ARYTactileTestStation : public AActor, public IInteractableInterface, public IRYTactileStation
{
	GENERATED_BODY()

public:
	ARYTactileTestStation();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	virtual void TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason) override;
	virtual void TactileLocalBegin(ACH_Prisoner* Prisoner) override;
	virtual void TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim) override;
	virtual void TactileLocalEnd(ACH_Prisoner* Prisoner) override;
	virtual float TactileRange() const override { return 400.f; }
	virtual FText TactileHint() const override;

	/** Where the target sits in the world (the aim is measured to it) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	FVector GetAimTarget() const;

	// Server records, read by the tests
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 ServerPresses = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 ServerReleases = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 ServerAltPresses = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 ServerEnds = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") uint8 LastEndReason = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") float LastAimDistance = -1.f;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") float LastHoldSeconds = 0.f;

	// Local records on each machine
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 LocalBegins = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 LocalEnds = 0;
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Test") int32 LocalInputs = 0;

	/** Seen by everyone: how many presses the server counted (each press bursts sparks on every machine) */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Test") int32 RepPresses = 0;

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

protected:
	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_Hit(FVector Loc);

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Test")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Test")
	TObjectPtr<UStaticMeshComponent> Target;
};
