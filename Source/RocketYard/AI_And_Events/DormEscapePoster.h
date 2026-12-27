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
 * G-60: the big poster that hides the hole in the back wall of the dorm. [E], from either side of the wall,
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
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Pull; }

	bool IsCovered() const { return bCovered; }

	/** Server. False = somebody is in the hole, the poster stays up. */
	bool SetCovered(bool bNewCovered);

protected:
	/** Shows how far the way is open: 0 = covered, 1 = free. */
	virtual void ShowRoll(float InRoll);

	/** Told to whoever wants to cover the hole while somebody is in it. */
	virtual FText GetBusyMessage() const;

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
	float RollSeconds = 0.95f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float UseCooldown = 0.8f;

	/** From the middle of the hole to the body of whoever uses it. */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float UseRange = 330.f;

	UPROPERTY(ReplicatedUsing = OnRep_Covered)
	bool bCovered = true;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> Paper;

	/** The wall behind it, cm: how deep somebody can be in the hole. */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float WallDepth = 24.f;

private:
	double NextUseTime = 0.0;
	/** 0 = hangs, 1 = rolled up. */
	float Roll = 0.f;
};

/**
 * G-70: the same for the hole in the concrete wall round the island: two sheets of old roofing that lean over it.
 * [E], from either side, drags them aside or back. Origin: on the yard side of the wall, on the ground, in the middle of the hole; +X looks into the yard.
 */
UCLASS()
class ROCKETYARD_API ADormWallSheet : public ADormEscapePoster
{
	GENERATED_BODY()

public:
	ADormWallSheet();

	/** Where it leans, in the coordinates of the wall piece SM_Dorm_Wall_Hole. */
	static FTransform SpotOnWall();

	virtual FText GetInteractPrompt_Implementation() const override;

protected:
	virtual void ShowRoll(float InRoll) override;
	virtual FText GetBusyMessage() const override;

	/** How far it goes aside, cm. */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Poster")
	float SlideDistance = 155.f;
};
