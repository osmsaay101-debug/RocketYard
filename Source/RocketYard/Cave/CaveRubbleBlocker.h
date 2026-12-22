#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "CaveRubbleBlocker.generated.h"

class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveRubbleBlocker : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveRubbleBlocker();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> RubbleMesh;

	UPROPERTY(ReplicatedUsing = OnRep_RubbleState, BlueprintReadOnly, Category = "RocketYard|Cave")
	bool bIsBlocking = false;

	UPROPERTY(ReplicatedUsing = OnRep_RubbleState, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 HitsRemaining = 5;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 HitsToClear = 5;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Cave")
	void SetCollapsed(bool bCollapsed);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

protected:
	virtual void BeginPlay() override;

	UFUNCTION()
	void OnRep_RubbleState();

private:
	void ApplyRubbleVisuals();
};
