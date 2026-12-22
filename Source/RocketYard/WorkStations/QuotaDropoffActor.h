#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "QuotaDropoffActor.generated.h"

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
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Give; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DropoffMesh;

	UPROPERTY(Transient)
	TObjectPtr<UStaticMesh> BinMesh;
};
