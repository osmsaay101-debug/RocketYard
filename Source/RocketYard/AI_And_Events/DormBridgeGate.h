#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "DormBridgeGate.generated.h"

class AAI_GuardPatrol;
class UBoxComponent;
class UStaticMeshComponent;
class USoundBase;

/**
 * Heavy iron prison gate on the Dormitory Island side of the bridge.
 * At the end of Evening (before Night), guards walk up, shut the double iron doors,
 * and wrap heavy iron chains + brass padlock across them until Day resumes.
 * G-127: shut every night, whatever the quota. The dorm's guard can still let himself through.
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ADormBridgeGate : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADormBridgeGate();

	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(ReplicatedUsing = OnRep_LockState, BlueprintReadOnly, Category = "RocketYard|Security")
	bool bIsLocked = false;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Security")
	void SetGateLocked(bool bNewLocked);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_PlayGateSound(bool bLocking);

	static ADormBridgeGate* Find(const UWorld* World);

	/** G-127: on the dorm island's side of it */
	bool IsInside(const FVector& Location) const;

	/** G-127: in front of the leaves on this side, at the height of a guard */
	FVector GetSpot(bool bInside) const;

	/** G-127, server: the locked gate opens for this guard alone, prisoners do not get through. True once he can go. */
	bool LetThrough(AAI_GuardPatrol* Who);

	/** G-127, server: he is through or has turned back */
	void ShutBehind(const AAI_GuardPatrol* Who);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Push; }

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> GateFrameMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DoorLeftMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> DoorRightMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UStaticMeshComponent> ChainsMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Components")
	TObjectPtr<UBoxComponent> GateBlocker;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Audio")
	TObjectPtr<USoundBase> GateClangSound;

	UFUNCTION()
	void OnRep_LockState();

	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	/** G-127: the guard who is going through the locked gate */
	UPROPERTY(ReplicatedUsing = OnRep_Passing)
	TObjectPtr<AAI_GuardPatrol> Passing;

	UFUNCTION()
	void OnRep_Passing(AAI_GuardPatrol* Before);

private:
	/** The dorm lies this way */
	FVector GetInward() const;
	void SetPassing(AAI_GuardPatrol* Who);
	void ApplyLockCollisionAndChains();
	float DoorOpenAlpha = 1.f; // 1 = open, 0 = shut
	bool bDispatchedEveningGuard = false;
};
