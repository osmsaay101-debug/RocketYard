#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "ClubGlass.generated.h"

class AClubStage;
class UBoxComponent;
class UStaticMeshComponent;

/**
 * G-103: a drink of the club ship that somebody let go of with the drop key. It stands where it was put, with as many sips in it
 * as it had, until somebody takes it; the ship takes the glasses along when it leaves (AClubStage::ServerWatch).
 */
UCLASS()
class ROCKETYARD_API AClubGlass : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AClubGlass();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }

	UPROPERTY(Replicated)
	TObjectPtr<AClubStage> Stage;

	/** Index into the ship's DrinkKinds */
	UPROPERTY(Replicated)
	uint8 Kind = 0;

	UPROPERTY(Replicated)
	uint8 SipsLeft = 0;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<USceneComponent> Bottom;
	/** Only to be looked at: nobody stumbles over a glass */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UBoxComponent> Box;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Glass;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components") TObjectPtr<UStaticMeshComponent> Liquid;
};
