#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "QuotaDropoffActor.generated.h"

class AGS_IslandState;
class UPointLightComponent;
class UStaticMesh;
class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API AQuotaDropoffActor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AQuotaDropoffActor();

	virtual void BeginPlay() override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DropoffMesh;

	/** G-105: the stand with a place for each of the four products */
	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> StandMesh;

	/** G-105: what lies in the four places (wood, stone, corn, fish), as much of it as of today's quota has been handed in */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TArray<TObjectPtr<UStaticMeshComponent>> HeapMeshes;

	/** G-105: the lamp under the roof */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UPointLightComponent> LampLight;

	/** G-105: a standing tuktuk this near is unloaded as well, cm. Its parking place (DT_Tuktuk: Park) is 12 m from the stand */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Quota")
	float TuktukReach = 1300.f;

	/** The three sizes of each heap, one after the other */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMesh>> HeapSteps;

private:
	/** Looks only, on every machine: the counts come with the replicated island state */
	void ShowHeaps();

	/** 0 = nothing, 3 = all that today's quota asks for */
	int32 ShownSteps[4] = { 0, 0, 0, 0 };
	FTimerHandle HeapTimer;
};
