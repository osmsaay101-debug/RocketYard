#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "DormBridgeGate.generated.h"

class UBoxComponent;
class UStaticMeshComponent;
class USoundBase;

/**
 * Heavy iron prison gate on the Dormitory Island side of the bridge.
 * At the end of Evening (before Night), guards walk up, shut the double iron doors,
 * and wrap heavy iron chains + brass padlock across them until Day resumes.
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

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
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

private:
	void ApplyLockCollisionAndChains();
	float DoorOpenAlpha = 1.f; // 1 = open, 0 = shut
	bool bDispatchedEveningGuard = false;
};
