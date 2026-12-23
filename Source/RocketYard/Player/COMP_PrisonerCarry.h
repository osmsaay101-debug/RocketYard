#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PrisonerCarry.generated.h"

class ACH_Prisoner;
class UStaticMeshComponent;
struct FRYAnimInputs;

/** F3-08: what the prisoner carries in front of them (logs, crates, catches); snapped to the carry point, no physics. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerCarry : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerCarry();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_AttachCarriedActor(AActor* TargetActor);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_DropCarriedActor();

	/** Server only, no RPC: the caller has checked that the prisoner may take this actor (G-31: the ball's own rules) */
	void AttachCheckedActor(AActor* TargetActor);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Carry")
	AActor* GetCarriedActor() const { return CarriedActor.Get(); }

	// ---- G-61: how everybody else sees it, on every machine: in the hands of the body. No game rule reads any of this.
	/** This machine shows the body, not the prisoner's own view */
	bool IsShownOnBody() const;
	/** Call every frame while something is held. Half its size: along the body's forward, right and up. Returns its middle and the body's yaw (world) */
	FTransform HoldInBodyHands(const FVector& Half);
	/** The same for something that has a place of its own (Middle, world): only the hands go there */
	void HoldInBodyHandsAt(const FVector& Half, const FVector& Middle);
	/** ... measured on a mesh that hangs before him */
	void HoldMeshInBodyHands(const UStaticMeshComponent* Mesh);
	/** For the body's animation; false when nothing was held in this or the last frame */
	bool FillBodyHold(FRYAnimInputs& Out) const;

protected:
	/** Replicated so every client attaches it too (F3-11) */
	UPROPERTY(ReplicatedUsing = OnRep_CarriedActor, BlueprintReadOnly, Category = "RocketYard|Carry")
	TObjectPtr<AActor> CarriedActor;

	UFUNCTION()
	void OnRep_CarriedActor(AActor* PreviousCarried);

private:
	ACH_Prisoner* Prisoner() const;
	/** A carried root that simulates physics would fall out of the hands: off while carried, back on when dropped */
	static void SetCarriedPhysics(AActor* Actor, bool bCarried);
	/** Finds of the cave, balls, chairs and the hopper draw themselves; anything else follows CarryAttachPoint */
	void RefreshCarryPoint();

	/** Half the width the two palms clasp from the sides; wider things lie on both hands */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float WidestClasp = 26.f;

	/** How far before the middle of the body the belly ends (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float BellyFront = 27.f;

	/** Farthest a palm reaches before the middle of the body (cm) */
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|Carry")
	float PalmReach = 58.f;

	FVector HoldHalf = FVector::ZeroVector;
	FVector HoldMiddle = FVector::ZeroVector; // the body mesh's space
	uint64 HoldFrame = 0; // the frame after the last call; 0: never
	FVector CarryPointRest = FVector::ZeroVector;
	bool bCarryPointMoved = false;
	TWeakObjectPtr<AActor> MeasuredActor;
	FBox MeasuredBox = FBox(ForceInit);
};
