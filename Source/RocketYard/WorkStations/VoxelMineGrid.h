#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "VoxelMineGrid.generated.h"

class UInstancedStaticMeshComponent;
class UPointLightComponent;
class USoundBase;
class UMaterialInterface;
class AMineElevator;
class ACH_Prisoner;

UENUM(BlueprintType)
enum class EVoxelCellState : uint8
{
	Solid          = 0,
	DugUnsupported = 1,
	DugSupported   = 2
};

/**
 * 9X x 9X x X Layered Voxel Mine Grid (3 underground mine layers + vertical elevator shaft).
 * - Block size X = 260cm (matches Concept A elevator cage footprint!).
 * - Center column (4,4) is the vertical elevator shaft.
 * - Each of the 3 mine layers is a 9x9 grid of diggable dirt/ore blocks.
 * - Timber Support & Cave-In Rule:
 *     Every dug block must be shored up with wooden timber ([E], costs 1 Wood) before digging
 *     past it! If a prisoner digs a new block that has NO adjacent Supported cell (or shaft),
 *     the newly dug block IMMEDIATELY COLLAPSES back with dirt (cave-in!) and injures/knocks back the miner!
 */
UCLASS(Blueprintable)
class ROCKETYARD_API AVoxelMineGrid : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	AVoxelMineGrid();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;

	/** Called by CH_Prisoner when swinging [1] Pickaxe at this grid (either directly on a block ISM or downward from elevator). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|VoxelMine")
	void HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitInstanceIndex, const FVector& HitWorldLoc);

	/** Called by AMineElevator when swinging Pickaxe downward inside the cage to dig the next shaft level down. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|VoxelMine")
	bool DigNextShaftBlockUnderElevator(ACH_Prisoner* Miner);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayMineFX(const FVector& WorldLoc, uint8 FXType);
	// FXType: 0 = PickHit, 1 = BlockBreak, 2 = TimberInstall, 3 = CaveInCollapse!

	/** Block size X in cm (260cm matches elevator cage width). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	float BlockSizeCm = 260.f;

	/** Horizontal grid dimensions (9x9 -> indices 0..8, center elevator shaft at 4,4). */
	static constexpr int32 GridXY = 9;
	static constexpr int32 CenterIdx = 4;

	/**
	 * Vertical slices (Z index 0..5, going downward from Room 1 floor Z=0):
	 *   Slice 0 (Z = -130): Shaft entry plug (only center 4,4 diggable)
	 *   Slice 1 (Z = -390): MINE LAYER 1 (full 9x9 diggable!)
	 *   Slice 2 (Z = -650): Separator 1->2 (only center 4,4 diggable)
	 *   Slice 3 (Z = -910): MINE LAYER 2 (full 9x9 diggable, richer ore!)
	 *   Slice 4 (Z = -1170): Separator 2->3 (only center 4,4 diggable)
	 *   Slice 5 (Z = -1430): MINE LAYER 3 (full 9x9 diggable, highest contraband diamond chance!)
	 */
	static constexpr int32 NumSlices = 6;
	static constexpr int32 TotalCells = NumSlices * GridXY * GridXY; // 486 cells
	static constexpr int32 WoodPiecesPerCell = 8;  // 4 corner posts + 4 overhead crossbeams (1 Wood each)
	static constexpr int32 MetalPiecesPerCell = 4; // 4 diagonal riveted steel braces (1 MetalSupport each)
	static constexpr int32 PiecesPerCell = WoodPiecesPerCell + MetalPiecesPerCell; // 12 total pieces!

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	TObjectPtr<AMineElevator> LinkedElevator;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bRequireWoodForSupport = true;

	/** When true, all 3 9x9xX mine layers and center elevator shaft start completely open/empty (no diggable blocks yet). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bStartEmptyHollow = false;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	bool IsGhostSupportComponent(const UPrimitiveComponent* Comp) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	FText GetGhostInteractPromptForLocation(const FVector& ViewerWorldLoc) const;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<USceneComponent> RootScene;

	/** Solid normal dirt/stone diggable blocks (1 draw call!). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> DirtBlockISM;

	/** Solid glowing ore-veined diggable blocks (1 draw call!). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> OreBlockISM;

	/** Installed solid wooden corner posts (4 per cell). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> TimberSupportISM;

	/** Installed solid wooden overhead beams with knee braces (4 per cell). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> TimberBeamISM;

	/** Installed solid steel diagonal braces (4 per cell, crafted in Stone Furnace). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> TimberMetalISM;

	/** Translucent The Forest-style ghost corner posts (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostSupportISM;

	/** Translucent The Forest-style ghost overhead beams (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostBeamISM;

	/** Translucent The Forest-style ghost steel braces (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostMetalISM;

	/** Solid outer bedrock enclosure around the 9x9 mine + bottom bedrock floor. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> BedrockWallISM;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> PickHitSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> RockBreakSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> TimberHammerSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UMaterialInterface> GhostMaterial;

	/** Compact replicated state array (486 bytes!). */
	UPROPERTY(ReplicatedUsing = OnRep_CellStates)
	TArray<uint8> CellStates;

	/** Replicated installed support piece count per cell (0..12: 0..7 Wood, 8..11 MetalSupport). */
	UPROPERTY(ReplicatedUsing = OnRep_CellStates)
	TArray<uint8> CellTimberCount;

	/** Replicated 2x2x2 sub-voxel bitmask per cell (0xFF = all 8 soil chunks intact; carving removes only hit chunk!). */
	UPROPERTY(ReplicatedUsing = OnRep_CellStates)
	TArray<uint8> CellSubVoxelMask;

	/** Deterministic ore flag per cell (1 = ore-rich block, 0 = normal dirt/stone). */
	UPROPERTY(Replicated)
	TArray<uint8> CellIsOre;

	/** Server-side hit points remaining per cell. */
	TArray<uint8> CellHealth;

	UFUNCTION()
	void OnRep_CellStates();

private:
	FORCEINLINE int32 CellIdx(int32 Slice, int32 X, int32 Y) const { return (Slice * GridXY * GridXY) + (Y * GridXY) + X; }
	void IndexToCoords(int32 Idx, int32& OutSlice, int32& OutX, int32& OutY) const;
	FVector CellLocalCenter(int32 Slice, int32 X, int32 Y) const;
	bool IsMineLayerSlice(int32 Slice) const { return (Slice == 1 || Slice == 3 || Slice == 5); }
	bool IsCellDiggable(int32 Slice, int32 X, int32 Y) const;
	bool HasAdjacentSupport(int32 Slice, int32 X, int32 Y) const;
	void InitializeGridData();
	void RebuildVisualInstances();
	void BuildBedrockShell();
	void SyncElevatorDepthFromShaft();
	int32 FindClosestUnsupportedCell(const FVector& WorldLoc, float MaxDistCm) const;
	void ApplyDamageToCell(ACH_Prisoner* Miner, int32 Idx, const FVector& HitWorldLoc, int32 HitSubBit = -1);

	/** Maps ISM instance index -> flat CellIdx (and sub-voxel bit 0..7 for DirtBlockISM) for O(1) Hit.Item lookup! */
	TArray<int32> DirtInstanceToCell;
	TArray<uint8> DirtInstanceToSubBit;
	TArray<int32> OreInstanceToCell;
	TArray<int32> GhostInstanceToCell;
};
