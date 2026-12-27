#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "DormMainDoor.generated.h"

class AAI_GuardPatrol;
class UBoxComponent;
class USoundAttenuation;
class USoundBase;
class UStaticMeshComponent;

/**
 * G-60: the two iron leaves in the front doorway of the dorm. When night falls a guard walks up, shuts and locks them and
 * goes back to the patrol; in the morning they open. G-127: only after a missed quota, else they stay open all night. The cells inside have nothing to do with it. Whoever wants out at night
 * takes the hole behind the big poster (ADormEscapePoster).
 * Stands at the house's own transform, so all places below are in the building's coordinates (cm, +X = the front).
 */
UCLASS()
class ROCKETYARD_API ADormMainDoor : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADormMainDoor();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

	bool IsLocked() const { return bLocked; }

	/** Server: shuts and locks, or opens. */
	void SetLocked(bool bNewLocked);

	/** Server: night falls. Sends the dorm's guard; the door shuts once they stand in front of it. */
	void SendGuard();

private:
	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	UFUNCTION()
	void OnRep_Locked();

	void ApplyLocked();
	void PlaceLeaves();
	bool TickGuard(float DeltaSeconds);
	/** Pushes whoever stands between the leaves to the side they are on. True = the way is clear. */
	bool ClearDoorway();
	void PlaySound(USoundBase* Sound) const;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<USceneComponent> Root;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LeafL;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LeafR;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> LockMesh;

	UPROPERTY(VisibleAnywhere, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> Blocker;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> ShutSound;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> OpenSound;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundAttenuation> SoundReach;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Door")
	float OpenAngle = 95.f;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Door")
	float SwingSeconds = 1.1f;

	/** Where the guard stands while locking, clear of the swinging leaves. */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Door")
	FVector GuardSpot = FVector(1090.f, 0.f, 0.f);

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Door")
	float GuardReach = 170.f;

	/** The lock turns by itself after this long, when the guard was held up on the way (a chase, a fall). */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Door")
	float GuardPatience = 45.f;

	UPROPERTY(ReplicatedUsing = OnRep_Locked)
	bool bLocked = false;

	TWeakObjectPtr<AAI_GuardPatrol> Guard;
	/** Seconds until the door shuts without the guard; below zero = nobody is on the way. */
	float GuardTimeLeft = -1.f;
	/** Seconds the doorway may stay occupied once the guard is there. */
	float ClearTimeLeft = 4.f;
	float NextPushIn = 0.f;
	/** G-127: until the guard is told again (he may still be on the bridge, or was held up) */
	float NextCallIn = 0.f;
	/** 0 = shut, 1 = open. */
	float Open = 1.f;
};
