// Rocket Yard - G-218: one part of the rocket as it came from the helicopter: a load for two arms.
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "RocketCargo.generated.h"

class ACH_Prisoner;
class ARocketFitSpot;
class ARocketSiteBase;
class UBoxComponent;
class UStaticMesh;
class UStaticMeshComponent;

USTRUCT()
struct FRocketCargoPlace
{
	GENERATED_BODY()

	/** Null: it lies At */
	UPROPERTY() TObjectPtr<ACH_Prisoner> Carrier;
	UPROPERTY() FVector At = FVector::ZeroVector;
	UPROPERTY() float Yaw = 0.f;
};

/**
 * [E] takes it in both hands, [E] at its place on the rocket hangs it there and begins the work, [E] elsewhere and [Q] put it down.
 * Lost or carried too far away it lies at the pallet again. Place is all that is replicated; the server decides (like ARocketChair).
 */
UCLASS(NotPlaceable)
class ROCKETYARD_API ARocketCargo : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ARocketCargo();

	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYUse GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYUse::Take; }
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::Grab; }

	/** Server, once: it lies beside the pallet */
	void ServerSetup(ARocketSiteBase* InSite, int32 InNumber);
	/** Server: out of the hands of whoever has it and gone */
	void ServerRemove();
	/** Server: beside the pallet again */
	void PutBeside();

	int32 GetNumber() const { return Number; }
	bool IsCarried() const { return Place.Carrier != nullptr; }

	static UStaticMesh* ModelOf(int32 Number);
	static ARocketCargo* CarriedBy(const ACH_Prisoner* Prisoner);
	/** HUD: what the key does for the one who carries it */
	static FText HandsPrompt(const ACH_Prisoner* Prisoner);
	/** G-220: the place on the rocket the part goes to, when he stands at it */
	static bool HandsPlace(const ACH_Prisoner* Prisoner, FVector& OutPlace);
	static float PaceOf(const ACH_Prisoner* Prisoner);
	/** Server: [E] of the one who carries it; false = he carries none */
	static bool HandleInteract(ACH_Prisoner* Prisoner);
	/** Server: [Q]: always down */
	static bool HandleDrop(ACH_Prisoner* Prisoner);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cargo") TObjectPtr<UStaticMeshComponent> Body;
	/** The models have no collision: as big as the part, this is what [E] finds, what one bumps into and what keeps the place taken */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cargo") TObjectPtr<UBoxComponent> SolidBox;
	/** Only for the one who carries it: its place on the rocket */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|Cargo") TObjectPtr<UStaticMeshComponent> Ghost;
	UPROPERTY() TArray<TObjectPtr<UStaticMesh>> Models;
	UPROPERTY() TObjectPtr<class UMaterialInterface> GhostMaterial;

	UPROPERTY(Replicated) TObjectPtr<ARocketSiteBase> Site;
	UPROPERTY(ReplicatedUsing = OnRep_Number) uint8 Number = 0;
	UPROPERTY(Replicated) FRocketCargoPlace Place;

	UFUNCTION() void OnRep_Number();
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Sound(bool bUp);

private:
	void ApplyPlace();
	void UpdateGhost();
	void TakeUp(ACH_Prisoner* Who);
	void Release();
	bool PutDown(bool bMust);
	void UseWhileCarried();
};
