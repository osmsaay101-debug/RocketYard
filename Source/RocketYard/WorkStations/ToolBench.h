#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "ToolBench.generated.h"

class UPointLightComponent;
class UStaticMeshComponent;

/** G-105: the bench where tools are upgraded, the only place for it (G-91). It stands under its own roof in front of the x-ray building, beside the
 *  place where the quota is handed in; before that it stood in the mine (G-72). The game mode puts it there. */
UCLASS()
class ROCKETYARD_API AToolBench : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AToolBench();

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Press; }

	/** Near enough to a bench to upgrade a tool there (the server asks before it sells, the screen before it sends) */
	static bool IsAtBench(const AActor* Who);

	/** Where it stands on the island */
	static const FVector Spot;
	static constexpr float SpotYaw = 160.f;

protected:
	/** The planks it stands on and the tin roof */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolBench") TObjectPtr<UStaticMeshComponent> ShelterMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolBench") TObjectPtr<UStaticMeshComponent> BenchMesh;
	/** The lantern on it */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|ToolBench") TObjectPtr<UPointLightComponent> BenchLight;
	/** cm from the bench; a bit more than the use key reaches (UCOMP_PrisonerInteraction::InteractRange) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|ToolBench") float BenchReach = 320.f;

private:
	bool IsNear(const AActor* Who) const;

	/** Server: when each player opened it last */
	TMap<TWeakObjectPtr<AController>, double> LastUse;
};
