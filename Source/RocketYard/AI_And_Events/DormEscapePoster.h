#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "DormEscapePoster.generated.h"

class ACH_Prisoner;
class UBoxComponent;
class UMaterialInstanceDynamic;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/**
 * G-60: the big poster under SESSİZLİK that hides the hole in the back wall of the dorm. [E], from either side of the wall,
 * rolls it up or lets it down again. While it hangs nobody gets through. The server keeps the state, so everybody and
 * whoever joins later sees the same. Origin: on the wall, at floor level, +X looks into the corridor.
 */
UCLASS()
class ROCKETYARD_API ADormEscapePoster : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADormEscapePoster();

	/** Where it hangs, in the building's coordinates. */
	static const FVector HouseSpot;

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

	bool IsCovered() const { return bCovered; }

	/** Server. False = somebody is in the hole, the poster stays up. */
	bool SetCovered(bool bNewCovered);

private:
	UFUNCTION()
	void OnRep_Covered();

	void ApplyCovered();
	bool IsHoleBusy() const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> Mesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> Blocker;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> PaperSound;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundAttenuation> SoundReach;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float RollSeconds = 0.75f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float UseCooldown = 0.8f;

	/** From the middle of the hole to the body of whoever uses it. */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float UseRange = 330.f;

	UPROPERTY(ReplicatedUsing = OnRep_Covered)
	bool bCovered = true;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Paper;

	double NextUseTime = 0.0;
	/** 0 = hangs, 1 = rolled up. */
	float Roll = 0.f;
};
