#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "MineElevator.generated.h"

class UStaticMeshComponent;
class UBoxComponent;
class UPointLightComponent;
class USoundBase;
class UMaterialInterface;
class AMineElevator;

/**
 * 1-Floor Modular Wooden Mine Shaft Skeleton.
 * Composed of 12 separate timber pieces (4 Corner Posts, 4 Horizontal Beams, 3 X-Braces, 1 Safety Ladder).
 * Unbuilt pieces render as translucent ghost previews; inmates attach them one-by-one with [E] using Wood.
 * Completing all 12 pieces unlocks the linked Mine Elevator to descend to this floor!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AMineShaftFloorModule : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AMineShaftFloorModule();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** 1-based underground floor index this module supports (Floor 1, Floor 2, ...). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	int32 FloorIndex = 1;

	/** If true, each timber piece costs 1 Wood from the prisoner's LegalBasket. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	bool bRequireWoodFromBasket = true;

	/** Elevator notified when all 12 wooden pieces of this floor are installed. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	TObjectPtr<AMineElevator> LinkedElevator;

	UPROPERTY(ReplicatedUsing = OnRep_BuiltPieceCount, EditAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	int32 BuiltPieceCount = 0;

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineShaft")
	bool IsCompleted() const { return BuiltPieceCount >= TimberPieces.Num(); }

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayTimberInstallFX(bool bFloorCompleted);

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<UBoxComponent> InteractBox;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TArray<TObjectPtr<UStaticMeshComponent>> TimberPieces;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<UMaterialInterface> GhostPreviewMaterial;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<USoundBase> TimberHammerSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<USoundBase> FloorCompleteBellSound;

	UFUNCTION()
	void OnRep_BuiltPieceCount();

	void RefreshPieceVisuals();

private:
	/** Cached default solid materials per piece so switching Ghost -> Solid restores original Hurda-Pop wood/iron. */
	TArray<TArray<TObjectPtr<UMaterialInterface>>> CachedSolidMaterials;
};

/**
 * Concept A Suspended Hurda-Pop Mine Shaft Elevator.
 * - Overhead Winch A-Frame + Turquoise Oil-Barrel Counterweight
 * - Separate Spinning Pulley Wheel (rotates dynamically with cage travel!)
 * - Separate Stretching Steel Cable (connects top pulley axle to cage hook)
 * - Walkable Concept A Cage (ComplexAsSimple) with warm work lamp & [E] Floor Control
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AMineElevator : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AMineElevator();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	void UnlockFloor(int32 NewFloorIndex);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	void CommandMoveToFloor(int32 DesiredFloor);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayWinchSFX(bool bArrivedBell);

	/** Vertical distance between consecutive mine floors (cm). Matches 5.0m shaft module! */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	float FloorSpacingCm = 500.f;

	/** Height of overhead winch frame base relative to Floor 0 (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	float WinchBaseOffsetZ = 390.f;

	/** Travel speed in cm/s. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	float TravelSpeedCmPerSec = 175.f;

	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	int32 TargetFloor = 0;

	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	int32 MaxUnlockedFloor = 1;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UStaticMeshComponent> WinchFrameMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UStaticMeshComponent> WinchPulleyMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UStaticMeshComponent> WinchCableMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UStaticMeshComponent> CageMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UPointLightComponent> CageWorkLamp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UBoxComponent> CageInteractBox;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineElevator|Audio")
	TObjectPtr<USoundBase> WinchMoveSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineElevator|Audio")
	TObjectPtr<USoundBase> ElevatorBellSound;

private:
	void UpdateCableAndPulleyVisuals(float DeltaZ);

	float CurrentCageZ = 0.f;
	float PulleySpinAngleDeg = 0.f;
	bool bWasMovingLastTick = false;
};
