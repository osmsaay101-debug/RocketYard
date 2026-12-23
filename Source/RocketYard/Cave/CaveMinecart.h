#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "CaveMinecart.generated.h"

class UStaticMeshComponent;

UCLASS(Blueprintable)
class ROCKETYARD_API ACaveMinecart : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveMinecart();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cave")
	TObjectPtr<UStaticMeshComponent> CartMesh;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|Cave")
	int32 StoredOreCount = 0;

	UPROPERTY(ReplicatedUsing = OnRep_TrackProgress, BlueprintReadOnly, Category = "RocketYard|Cave")
	float TrackProgress = 0.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|Cave")
	int32 MaxOreCapacity = 20;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	FVector TrackStartLocation = FVector::ZeroVector;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	FVector TrackEndLocation = FVector::ZeroVector;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Cave")
	void AddOre(int32 Amount);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Hold; }

	/** F4-05: key of this cart in the cave state memory (its level and name; level actors keep their names) */
	FName GetSaveKey() const;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

	UFUNCTION()
	void OnRep_TrackProgress();

private:
	double LastPushServerTime = -10.0;
	TWeakObjectPtr<AController> LastPusher;

	void UpdateCartTransform();
};
