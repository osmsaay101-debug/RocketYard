#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "VoxelMineGrid.generated.h"

class UInstancedStaticMeshComponent;
class UProceduralMeshComponent;
class UStaticMeshComponent;
class UTextRenderComponent;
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

USTRUCT()
struct FVoxelCarveOp
{
	GENERATED_BODY()

	UPROPERTY()
	FVector_NetQuantize LocalCenter = FVector::ZeroVector;

	UPROPERTY()
	float RadiusCm = 86.f;

	UPROPERTY()
	bool bRefill = false;
};

/**
 * 9X x 9X x X Layered Smooth-Sculptable Voxel Mine Grid (Marching Tetrahedra + 3D Density Field).
 * - Striking soil with [1] Pickaxe carves a smooth organic spherical pit at the EXACT impact point (zero blocky deletion!).
 * - Once a 260cm logical cell is >65% excavated, it reveals the 12-piece (8 Wood + 4 MetalSupport) The Forest ghost shoring frame.
 * - Digging past an unsupported cell triggers an immediate cave-in (refills the smooth soil + -25 Health damage).
 * - Embedded Ore blocks take 5 hits and physically drop raw Ore pickups onto the cave floor.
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

	/** Called by CH_Prisoner when swinging [1] Pickaxe at this grid (either smooth soil chunk or ore block). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|VoxelMine")
	void HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitInstanceIndex, const FVector& HitWorldLoc);

	/** Called by AMineElevator when swinging Pickaxe downward inside the cage to carve the shaft beneath. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|VoxelMine")
	bool DigNextShaftBlockUnderElevator(ACH_Prisoner* Miner);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_ApplyCarveSphere(const FVector& LocalCenter, float RadiusCm, bool bRefill);

	UFUNCTION(NetMulticast, Reliable)
	void Multicast_ApplyCarveBatch(const TArray<FVoxelCarveOp>& Ops);

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_PlayMineFX(const FVector& WorldLoc, uint8 FXType);
	// FXType: 0 = PickHit, 1 = BlockBreak, 2 = TimberInstall, 3 = CaveInCollapse!

	/** Block size X in cm (260cm matches elevator cage width). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	float BlockSizeCm = 260.f;

	/** Smooth spherical carve radius per pickaxe hit (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	float PickaxeCarveRadiusCm = 86.f;

	static constexpr int32 GridXY = 9;
	static constexpr int32 CenterIdx = 4;
	static constexpr int32 NumSlices = 6;
	static constexpr int32 TotalCells = NumSlices * GridXY * GridXY; // 486 logical cells
	static constexpr int32 WoodPiecesPerCell = 8;  // 4 corner posts + 4 overhead crossbeams (1 Wood each)
	static constexpr int32 MetalPiecesPerCell = 4; // 4 diagonal riveted steel braces (1 MetalSupport each)
	static constexpr int32 TallowPiecesPerCell = 1; // 1 hanging oil lantern (1 Tallow / Ic Yagi)
	static constexpr int32 PiecesPerCell = WoodPiecesPerCell + MetalPiecesPerCell + TallowPiecesPerCell; // 13 total pieces!

	// Smooth 3D Scalar Density Field resolution: 5 voxels per 260cm cell -> 52cm smooth Marching Tetrahedra grid!
	static constexpr int32 SubPerBlock = 5;
	static constexpr int32 DensNX = GridXY * SubPerBlock + 1;    // 46
	static constexpr int32 DensNY = GridXY * SubPerBlock + 1;    // 46
	static constexpr int32 DensNZ = NumSlices * SubPerBlock + 1; // 31
	static constexpr int32 ChunkCellsXY = 3; // 3x3 logical cells per ProceduralMesh chunk (15x15x5 voxels)
	static constexpr int32 NumChunksXY = GridXY / ChunkCellsXY; // 3

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	TObjectPtr<AMineElevator> LinkedElevator;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bRequireWoodForSupport = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bStartEmptyHollow = false;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	bool IsGhostSupportComponent(const UPrimitiveComponent* Comp) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	FText GetGhostInteractPromptForLocation(const FVector& ViewerWorldLoc) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	bool GetClosestGhostCellProgress(const FVector& ViewerWorldLoc, int32& OutWoodDone, int32& OutMetalDone, int32& OutTallowDone) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	int32 CountCompletedCellsInLayer(int32 LayerNum) const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	bool IsLayerCompleted(int32 LayerNum) const;

protected:
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<USceneComponent> RootScene;

	/** Legacy ISM kept for compatibility (unused in smooth density mode). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> DirtBlockISM;

	/** Solid glowing ore-veined diggable boulders embedded inside the smooth soil (5 hits -> drops physical Ore!). */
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

	/** Installed solid hanging oil lanterns (1 per completed cell, requires 1 Tallow). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> TimberLampISM;

	/** Translucent The Forest-style ghost corner posts (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostSupportISM;

	/** Translucent The Forest-style ghost overhead beams (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostBeamISM;

	/** Translucent The Forest-style ghost steel braces (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostMetalISM;

	/** Translucent The Forest-style ghost hanging lantern (interactable with [E]). */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> GhostLampISM;

	/** Warm point lights attached inside every completed shoring frame with a lit oil lantern. */
	UPROPERTY(Transient)
	TMap<int32, TObjectPtr<UPointLightComponent>> CompletedCellLights;

	/** Solid outer bedrock enclosure around the 9x9 mine + layer separators + bottom floor. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> BedrockWallISM;

	/** Translucent red shaft barriers blocking vertical digging below Layer 1 / Layer 2 until 81/81 cells complete. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UStaticMeshComponent> ShaftBarrierLayer1Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UTextRenderComponent> ShaftBarrierLayer1Text;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UStaticMeshComponent> ShaftBarrierLayer2Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UTextRenderComponent> ShaftBarrierLayer2Text;

	/** Smooth Marching Tetrahedra soil chunks (27 layer chunks + 1 center shaft chunk = 28 fast chunks). */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> SoilChunks;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> PickHitSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> RockBreakSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine|Audio")
	TObjectPtr<USoundBase> TimberHammerSound;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UMaterialInterface> GhostMaterial;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UMaterialInterface> SoilMaterial;

	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UMaterialInterface> BarrierMaterial;

	UPROPERTY(ReplicatedUsing = OnRep_CellStates)
	TArray<uint8> CellStates;

	UPROPERTY(ReplicatedUsing = OnRep_CellStates)
	TArray<uint8> CellTimberCount;

	UPROPERTY(Replicated)
	TArray<uint8> CellIsOre;

	TArray<uint8> CellHealth;

	/** 3D smooth scalar density field: > 0 = solid soil, < 0 = excavated air! */
	TArray<float> DensityField;

	UFUNCTION()
	void OnRep_CellStates();

private:
	FORCEINLINE int32 CellIdx(int32 Slice, int32 X, int32 Y) const { return (Slice * GridXY * GridXY) + (Y * GridXY) + X; }
	FORCEINLINE int32 DensIdx(int32 ix, int32 iy, int32 iz) const { return (iz * DensNY + iy) * DensNX + ix; }
	FORCEINLINE float VoxelStepCm() const { return BlockSizeCm / static_cast<float>(SubPerBlock); }
	FVector VoxelLocalPos(int32 ix, int32 iy, int32 iz) const;
	void IndexToCoords(int32 Idx, int32& OutSlice, int32& OutX, int32& OutY) const;
	FVector CellLocalCenter(int32 Slice, int32 X, int32 Y) const;
	bool IsMineLayerSlice(int32 Slice) const { return (Slice == 1 || Slice == 3 || Slice == 5); }
	bool IsCellDiggable(int32 Slice, int32 X, int32 Y) const;
	bool HasAdjacentSupport(int32 Slice, int32 X, int32 Y) const;

	void InitializeGridData();
	void InitializeDensityField();
	void CreateSoilChunkComponents();
	void RebuildAllSoilChunks();
	void RebuildSoilChunk(int32 ChunkIndex);
	void RebuildChunksOverlappingLocalBounds(const FVector& LocalMin, const FVector& LocalMax);
	void ApplyCarveSphereLocal(const FVector& LocalCenter, float RadiusCm, bool bRefill, bool bRebuildChunks = true);
	void QueueCarveSphere(const FVector& LocalCenter, float RadiusCm, bool bRefill);
	void FlushPendingCarveBatch();
	float ComputeCellExcavatedFraction(int32 Slice, int32 X, int32 Y) const;
	float ComputeCellCoreExcavatedFraction(int32 Slice, int32 X, int32 Y) const;
	void EvaluateCellsInCarveRadius(ACH_Prisoner* Miner, const FVector& LocalCenter, float RadiusCm, const FVector& HitWorldLoc);
	void HandleOreBlockHit(ACH_Prisoner* Miner, int32 Idx, const FVector& HitWorldLoc);

	void RebuildVisualInstances();
	void RefreshShaftBarriers();
	void BuildBedrockShell();
	void SyncElevatorDepthFromShaft();
	int32 FindClosestUnsupportedCell(const FVector& WorldLoc, float MaxDistCm) const;

	TArray<int32> OreInstanceToCell;
	TArray<int32> GhostInstanceToCell;

	TArray<FVoxelCarveOp> PendingCarveBatch;
	bool bCarveFlushScheduled = false;
};
