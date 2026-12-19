#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "COMP_PrisonerCarry.generated.h"

class ACH_Prisoner;

/** F3-08: what the prisoner carries in front of them (logs, crates, catches); snapped to the carry point, no physics. */
UCLASS(ClassGroup = (RocketYard), meta = (BlueprintSpawnableComponent))
class ROCKETYARD_API UCOMP_PrisonerCarry : public UActorComponent
{
	GENERATED_BODY()

public:
	UCOMP_PrisonerCarry();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_AttachCarriedActor(AActor* TargetActor);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Carry")
	void Server_DropCarriedActor();

	/** Server only, no RPC: the caller has checked that the prisoner may take this actor (G-31: the ball's own rules) */
	void AttachCheckedActor(AActor* TargetActor);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Carry")
	AActor* GetCarriedActor() const { return CarriedActor.Get(); }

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
};
