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
class AVoxelMineGrid;
class ACH_Prisoner;

/**
 * Diggable Volcanic Rock Layer matching the EXACT elevator cage hitbox footprint (259cm x 259cm).
 * Stacked vertically straight down beneath the elevator base; ONLY diggable within this exact width
 * using [1] Pickaxe mode (!bPickAxeInAxeMode). Breaking a layer drops Stone (+ deeper rare gems)
 * and deepens the linked elevator's DugDepthCm!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AMineShaftRockLayer : public AActor
{
	GENERATED_BODY()

public:
	AMineShaftRockLayer();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineShaft")
	void ApplyPickaxeHit(ACH_Prisoner* Miner, const FVector& HitLocation);

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineShaft")
	bool IsBroken() const { return bIsBroken; }

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayRockHitFX(const FVector& HitLocation, bool bShattered);

	/** Vertical layer index (0 = directly under elevator base, 1 = next 125cm down, etc.). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	int32 LayerIndex = 0;

	/** Vertical thickness of this rock slab (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	float SlabThicknessCm = 125.f;

	/** Exact half-width/half-depth matching elevator cage footprint (129.5cm -> 259cm wide). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	FVector2D FootprintHalfExtentCm = FVector2D(129.5f, 129.5f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	int32 MaxHealth = 6;

	UPROPERTY(ReplicatedUsing = OnRep_RockState, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	int32 CurrentHealth = 6;

	UPROPERTY(ReplicatedUsing = OnRep_RockState, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	bool bIsBroken = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineShaft")
	TObjectPtr<AMineElevator> LinkedElevator;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<UStaticMeshComponent> RockMesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineShaft")
	TObjectPtr<UBoxComponent> DigBoundsBox;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineShaft|Audio")
	TObjectPtr<USoundBase> PickHitSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineShaft|Audio")
	TObjectPtr<USoundBase> RockBreakSound;

	UFUNCTION()
	void OnRep_RockState();

	void RefreshRockVisuals();
};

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

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	bool IsFloorHatchOpen() const { return bIsHatchOpen; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	bool IsFloorHatchComponent(const UPrimitiveComponent* Comp) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	FText GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const;

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	void UnlockFloor(int32 NewFloorIndex);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	void AddDugDepthCm(float ExtraDepthCm);

	/** Routes a downward pickaxe swing inside the elevator cage directly to the top unbroken rock slab beneath the cage. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	bool DigRockUnderCage(ACH_Prisoner* Miner, const FVector& HitLocation);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|MineElevator")
	void CommandMoveToFloor(int32 DesiredFloor);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayWinchSFX(bool bArrivedBell);

	/** Vertical distance between consecutive mine floors (cm): one voxel block of the mine grid.
	 *  G-05: the floor stops and CommandMoveToFloor both use it (was 500 here, 520 in the stops) */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	float FloorSpacingCm = 520.f;

	/** G-05 (server): a move waits until the floor hatch is shut and solid under the riders */
	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	bool IsCageMovePending() const { return bMovePending; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	bool IsHatchCollisionSolid() const { return bHatchCollisionSolid; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|MineElevator")
	float GetCurrentCageZ() const { return CurrentCageZ; }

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

	/** Total vertical depth (cm) excavated straight down beneath the elevator's exact footprint. */
	UPROPERTY(Replicated, EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	float DugDepthCm = 0.f;

	/** Target Z offset (0 = top, -DugDepthCm = deepest excavated bottom). */
	UPROPERTY(Replicated, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	float TargetCageZ = 0.f;

	/** Openable floor trapdoor state; when open players can look down and dig directly beneath the cage. */
	UPROPERTY(ReplicatedUsing = OnRep_HatchState, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	bool bIsHatchOpen = false;

	/** Linked 9x9x3 Voxel Mine Grid beneath this elevator. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|MineElevator")
	TObjectPtr<AVoxelMineGrid> LinkedVoxelMine;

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
	TObjectPtr<UStaticMeshComponent> FloorHatchMesh;

	UFUNCTION()
	void OnRep_HatchState();

	/** G-05: a player who joins late sees the cage where it is, not travelling there from the top */
	UFUNCTION()
	void OnRep_InitialCageZ();

	UFUNCTION()
	void OnRep_HatchCollision();

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UPointLightComponent> CageWorkLamp;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator")
	TObjectPtr<UBoxComponent> CageInteractBox;

	/** 4 Control Panel Buttons inside the cage: Top-Left (^ Up 1), Bot-Left (v Down 1), Top-Right (^^^ Top), Bot-Right (vvv Bottom) */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator|Buttons")
	TObjectPtr<UStaticMeshComponent> Btn_Up1;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator|Buttons")
	TObjectPtr<UStaticMeshComponent> Btn_Down1;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator|Buttons")
	TObjectPtr<UStaticMeshComponent> Btn_UpTop;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|MineElevator|Buttons")
	TObjectPtr<UStaticMeshComponent> Btn_DownBot;

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PressButtonAnim(int32 ButtonIdx);

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineElevator|Audio")
	TObjectPtr<USoundBase> WinchMoveSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|MineElevator|Audio")
	TObjectPtr<USoundBase> ElevatorBellSound;

private:
	void UpdateCableAndPulleyVisuals(float DeltaZ);
	void BuildValidFloorStops(TArray<float>& OutStops) const;
	int32 ResolveAimedButton(AController* Interactor) const;
	bool IsAimingAtFloorHatch(AController* Interactor) const;
	void SetHatchPawnCollisionSolid(bool bSolid);

	/** G-05 (server): closes the hatch if needed; the cage starts only once the hatch is shut and solid */
	void RequestCageMove(float NewCageZ, int32 NewFloor);
	void StartCageMove(float NewCageZ, int32 NewFloor);

	/** Pawns standing in the hatch opening (they keep the hatch from turning solid) */
	void FindPawnsInHatchOpening(TArray<APawn*>& OutPawns) const;

	/** G-05 (server): a move has waited long enough; step whoever stands in the opening onto the cage floor */
	void NudgePawnsOffHatch();
	/** G-05 (every machine): while the cage travels, the people standing in it pass through the shaft rock. The shaft
	 *  is carved as a round hole down the middle, so the corners of the square cage still have rock in them, and a
	 *  rider in a corner would be held back by it and left behind as the cage moves on. */
	void UpdateRiderRockPassThrough(bool bCageMoving);
	TArray<TWeakObjectPtr<APawn>> RidersPassingRock;

	/** Half width of the hatch opening (the hatch is 128 cm square, its pivot on one edge) */
	static constexpr float HatchOpeningHalfCm = 64.f;
	/** Where a nudged rider goes, from the centre of the opening: on the solid ring of the 259 cm cage floor */
	static constexpr float NudgedRiderOffsetCm = 94.f;

	bool bMovePending = false;
	float PendingCageZ = 0.f;
	int32 PendingFloor = 0;
	double PendingSince = 0.0;

	float CurrentCageZ = 0.f;
	float PulleySpinAngleDeg = 0.f;
	bool bWasMovingLastTick = false;
	/** G-05: where the server's cage is when this client's channel opens (sent once): a late joiner starts there */
	UPROPERTY(ReplicatedUsing = OnRep_InitialCageZ)
	float InitialCageZ = 0.f;

	/** G-05: decided by the server and sent, so the hatch is a floor on every machine at the same moment */
	UPROPERTY(ReplicatedUsing = OnRep_HatchCollision)
	bool bHatchCollisionSolid = true;
	float HatchOpenAlpha = 0.f;
	float ButtonPressTimers[4] = { 0.f, 0.f, 0.f, 0.f };
	FVector ButtonBaseLocs[4];
};
