#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Core/InteractableInterface.h"
#include "Net/Serialization/FastArraySerializer.h"
#include "VoxelMineGrid.generated.h"

class UInstancedStaticMeshComponent;
class UProceduralMeshComponent;
class UStaticMeshComponent;
class UTextRenderComponent;
class USoundBase;
class UMaterialInterface;
class AMineElevator;
class ACH_Prisoner;
class UDataTable;
struct FMineCostRow;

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

	/** F4-01: the server's layer lock when it made this carve: voxels from this slice down are left alone (0 = no lock) */
	UPROPERTY()
	uint8 LockFromSlice = 0;
};

/** F4-01: a page of the mine's carve history (ops are applied in order: page index * OpsPerPage + position) */
USTRUCT()
struct FVoxelCarvePage : public FFastArraySerializerItem
{
	GENERATED_BODY()

	UPROPERTY()
	int32 PageIndex = 0;

	UPROPERTY()
	TArray<FVoxelCarveOp> Ops;

	void PostReplicatedAdd(const struct FVoxelCarveHistory& InArray);
	void PostReplicatedChange(const struct FVoxelCarveHistory& InArray);
};

/**
 * F4-01: every carve the server made, replicated as a fast array of pages.
 * A late joiner receives all pages and replays them on the same starting density; afterwards only the changed
 * (last) page is sent. The mine's shape is the starting noise plus these ops, so both sides end up identical.
 */
USTRUCT()
struct FVoxelCarveHistory : public FFastArraySerializer
{
	GENERATED_BODY()

	UPROPERTY()
	TArray<FVoxelCarvePage> Pages;

	/** Not replicated: set by the owning grid */
	class AVoxelMineGrid* Owner = nullptr;

	static constexpr int32 OpsPerPage = 32;

	bool NetDeltaSerialize(FNetDeltaSerializeInfo& DeltaParms)
	{
		return FFastArraySerializer::FastArrayDeltaSerialize<FVoxelCarvePage, FVoxelCarveHistory>(Pages, DeltaParms, *this);
	}
};

template<>
struct TStructOpsTypeTraits<FVoxelCarveHistory> : public TStructOpsTypeTraitsBase2<FVoxelCarveHistory>
{
	enum { WithNetDeltaSerializer = true };
};

/**
 * 9X x 9X x X Layered Smooth-Sculptable Voxel Mine Grid (Marching Tetrahedra + 3D Density Field).
 * - G-38: the elevator's column (the centre cell) has no soil: it is open to the bottom from the start and no carve or
 *   cave-in touches it. A floor still opens only when enough cells of the floor above are shored (GIRILMEZ barrier).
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
	virtual void PostInitProperties() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;

	/** Called by CH_Prisoner when swinging [1] Pickaxe at this grid (either smooth soil chunk or ore block). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|VoxelMine")
	void HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitInstanceIndex, const FVector& HitWorldLoc);

	/** G-38: the shaft's soil and rock, which people riding the cage pass through. The GIRILMEZ barriers are not in it. */
	void GetShaftWallComponents(TArray<UPrimitiveComponent*>& OutWalls) const;

	/** F4-01: a client replays carve pages that arrived (next tick, so a late join rebuilds the mesh once) */
	void OnCarvePagesReplicated();

	/** Test: the server-side pickaxe dig at a local point of the grid (same path as a real soil hit, without the trace) */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Test")
	void Debug_PickaxeCarveAtLocal(ACH_Prisoner* Miner, FVector LocalCenter);

	/** Test: CRC of the density field quantized to 1/100; equal on two machines = same mine shape */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	int32 GetDensityChecksum() const;

	/** Test: density at the voxel nearest a local point (> 0 solid, < 0 dug) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	float GetDensityAtLocal(FVector LocalPos) const;

	/** Test: whether a logical cell holds an ore boulder */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	bool IsCellOreAt(int32 Slice, int32 X, int32 Y) const;

	/** F4-14: current visual scale of an ore instance at (Slice,X,Y), or 0 if not present */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	float GetOreInstanceScaleAt(int32 Slice, int32 X, int32 Y) const;

	/** Test: a logical cell's state (0 solid, 1 dug unsupported, 2 dug supported) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	int32 GetCellStateAt(int32 Slice, int32 X, int32 Y) const;

	/** Builds the mine in an editor world (no play session), so the editor can take pictures of it and trace it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_BuildForEditorPicture();

	/** Test: carve ops made (server) or replayed (client) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Test")
	int32 GetCarveOpCount() const;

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
	static constexpr int32 NumFloorChunks = 3 * NumChunksXY * NumChunksXY; // 27

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	TObjectPtr<AMineElevator> LinkedElevator;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bRequireWoodForSupport = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|VoxelMine")
	bool bStartEmptyHollow = false;

	/** F4-08: DataTable driving per-layer unlock cell count and wood/metal/tallow shoring costs (no recompile needed). */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> MineCostsTable;

	/** F4-17: work drops (DT_WorkDrops); the stone a broken mine cell gives comes from its MineStone row. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|DataTables")
	TObjectPtr<UDataTable> WorkDropsTable;

	UFUNCTION(BlueprintPure, Category = "RocketYard|VoxelMine")
	int32 GetRequiredCellsForLayer(int32 LayerNum) const;

	void GetCellShoringCostsForLayer(int32 LayerNum, int32& OutWood, int32& OutMetal, int32& OutTallow) const;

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

	/** Solid outer bedrock enclosure around the 9x9 mine + layer separators + bottom floor. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UInstancedStaticMeshComponent> BedrockWallISM;

	/** Translucent red barriers across the shaft under floor 1 / floor 2 until enough cells of that floor are shored. */
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UStaticMeshComponent> ShaftBarrierLayer1Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UTextRenderComponent> ShaftBarrierLayer1Text;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UStaticMeshComponent> ShaftBarrierLayer2Mesh;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|VoxelMine")
	TObjectPtr<UTextRenderComponent> ShaftBarrierLayer2Text;

	/** Smooth Marching Tetrahedra soil chunks (3x3 chunks for each of the 3 floors, plus the shaft's walls between them). */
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

	/** F4-01: replicated carve history (full state to a joiner, then only changes) */
	UPROPERTY(Replicated)
	FVoxelCarveHistory CarveHistory;

	/** F4-14: replicated ore cell health (1..5) so clients see ore shrink on every hit */
	UPROPERTY(ReplicatedUsing = OnRep_CellHealth)
	TArray<uint8> CellHealth;

	/** 3D smooth scalar density field: > 0 = solid soil, < 0 = excavated air! */
	TArray<float> DensityField;

	UFUNCTION()
	void OnRep_CellStates();

	UFUNCTION()
	void OnRep_CellHealth();

private:
	FORCEINLINE int32 CellIdx(int32 Slice, int32 X, int32 Y) const { return (Slice * GridXY * GridXY) + (Y * GridXY) + X; }
	FORCEINLINE int32 DensIdx(int32 ix, int32 iy, int32 iz) const { return (iz * DensNY + iy) * DensNX + ix; }
	FORCEINLINE float VoxelStepCm() const { return BlockSizeCm / static_cast<float>(SubPerBlock); }
	FVector VoxelLocalPos(int32 ix, int32 iy, int32 iz) const;
	void IndexToCoords(int32 Idx, int32& OutSlice, int32& OutX, int32& OutY) const;
	FVector CellLocalCenter(int32 Slice, int32 X, int32 Y) const;
	bool IsMineLayerSlice(int32 Slice) const { return (Slice == 1 || Slice == 3 || Slice == 5); }
	bool IsShaftCell(int32 X, int32 Y) const { return X == CenterIdx && Y == CenterIdx; }
	/** G-38: voxels of the elevator's column; no carve or cave-in ever touches them */
	bool IsShaftVoxel(int32 ix, int32 iy) const;
	bool IsCellDiggable(int32 Slice, int32 X, int32 Y) const;
	bool HasAdjacentSupport(int32 Slice, int32 X, int32 Y) const;

	void BuildMine();
	void InitializeGridData();
	void InitializeDensityField();
	void CreateSoilChunkComponents();
	void RebuildAllSoilChunks();
	void RebuildSoilChunk(int32 ChunkIndex);
	void RebuildChunksOverlappingLocalBounds(const FVector& LocalMin, const FVector& LocalMax);
	void ApplyCarveSphereLocal(const FVoxelCarveOp& Op, bool bRebuildChunks = true);
	void QueueCarveSphere(const FVector& LocalCenter, float RadiusCm, bool bRefill);
	void AppendCarveOp(const FVoxelCarveOp& Op);
	/** Client: applies the ops after the last applied one, in order, as far as the pages received allow */
	void ApplyReplicatedCarveHistory(bool bRebuildChunks);
	float ComputeCellExcavatedFraction(int32 Slice, int32 X, int32 Y) const;
	float ComputeCellCoreExcavatedFraction(int32 Slice, int32 X, int32 Y) const;
	void EvaluateCellsInCarveRadius(ACH_Prisoner* Miner, const FVector& LocalCenter, float RadiusCm, const FVector& HitWorldLoc);
	void HandleOreBlockHit(ACH_Prisoner* Miner, int32 Idx, const FVector& HitWorldLoc);

	void RebuildVisualInstances();
	void RebuildOreInstances();
	/** F4-17: the stone a broken cell (soil or ore) puts in the miner's stash, from DT_WorkDrops "MineStone". */
	void GiveMineStone(ACH_Prisoner* Miner) const;
	void RefreshShaftBarriers();
	void BuildBedrockShell();
	/** Server: the elevator may go down to the lowest floor that is open (a floor opens when the one above is done) */
	void SyncElevatorDepth();
	int32 FindClosestUnsupportedCell(const FVector& WorldLoc, float MaxDistCm) const;

	TArray<int32> OreInstanceToCell;
	TArray<int32> GhostInstanceToCell;

	/** F4-02: chunks touched by this frame's carves are rebuilt once, at the start of the next frame */
	void MarkChunksDirty(const FBox& LocalBounds);
	void FlushDirtyChunks();
	FBox PendingChunkBounds = FBox(ForceInit);
	bool bChunkFlushScheduled = false;

	int32 ServerCarveOpCount = 0;
	int32 AppliedCarveOpCount = 0;
	bool bDensityReady = false;
	bool bCarveApplyScheduled = false;
};
