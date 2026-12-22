#pragma once

#include "CoreMinimal.h"
#include "Core/InteractableInterface.h"
#include "GameFramework/Actor.h"
#include "CaveDiggableGrid.generated.h"

class ACaveMinecart;
class ACaveNoiseManager;
class UInstancedStaticMeshComponent;
class UMaterialInterface;
class UStaticMesh;

UENUM(BlueprintType)
enum class ECaveBlockType : uint8
{
	Empty		UMETA(DisplayName = "Bos"),
	Dirt		UMETA(DisplayName = "Kazilabilir Toprak"),
	Rock		UMETA(DisplayName = "Maden Kayasi"),
	Bedrock		UMETA(DisplayName = "Katman Kayasi (Kazilamaz)")
};

/**
 * Replicated 3D voxel-style diggable mine wall grid powered by InstancedStaticMeshComponents.
 * Outer boundary shell is unbreakable Bedrock; digging Dirt/Rock opens real walkable tunnels
 * and rolls depth-scaled loot (Stone, Iron, Gold, 3D Diamond Vein, or absurd multiplayer props).
 */
UCLASS(Blueprintable)
class ROCKETYARD_API ACaveDiggableGrid : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ACaveDiggableGrid();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DigGrid")
	TObjectPtr<USceneComponent> GridRoot;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DigGrid")
	TObjectPtr<UInstancedStaticMeshComponent> DirtISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DigGrid")
	TObjectPtr<UInstancedStaticMeshComponent> RockISM;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "RocketYard|DigGrid")
	TObjectPtr<UInstancedStaticMeshComponent> BedrockISM;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	int32 GridSizeX = 24;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	int32 GridSizeY = 16;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	int32 GridSizeZ = 3;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	float BlockSize = 150.f;

	/** Deterministic seed so all clients build the exact same initial Dirt/Rock/Bedrock grid. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	int32 LayoutSeed = 2026;

	/** If true, carves the full starter mine corridor + hidden left Rocket Silo alcove inside this single grid. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	bool bFullCavernMode = true;

	/** If true, builds a thin 2-layer breakable secret wall (stays permanently open once dug through!). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	bool bIsSecretPassageWall = false;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	float MaxDigDistance = 380.f;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	TObjectPtr<ACaveNoiseManager> LinkedNoiseManager;

	UPROPERTY(EditInstanceOnly, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	TObjectPtr<ACaveMinecart> LinkedMinecart;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|DigGrid")
	TObjectPtr<UStaticMesh> CrystalVeinMesh;

	/** Flat indices of permanently broken cells replicated to all clients. */
	UPROPERTY(ReplicatedUsing = OnRep_BrokenCells, BlueprintReadOnly, Category = "RocketYard|DigGrid")
	TArray<int32> BrokenCellIndices;

	/** Called by CH_Prisoner::Server_PickaxeSwing when the player swings their pickaxe at a side wall block. */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|DigGrid")
	void HandlePickaxeHit(AController* Interactor, const FVector& ImpactPoint, const FVector& ImpactNormal);

	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override;
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override { return ERYHandGesture::None; }

protected:
	UFUNCTION()
	void OnRep_BrokenCells();

private:
	int32 CellIndex(int32 X, int32 Y, int32 Z) const;
	bool IndexToCoords(int32 FlatIndex, int32& OutX, int32& OutY, int32& OutZ) const;
	FVector CoordsToLocalCenter(int32 X, int32 Y, int32 Z) const;
	bool WorldToCoords(const FVector& WorldPos, int32& OutX, int32& OutY, int32& OutZ) const;

	void BuildInitialGrid();
	void RebuildISMVisuals();
	void ResolveMaterials();
	void SpawnBlockLoot(AController* Interactor, const FVector& BreakWorldPos, const FVector& ImpactNormal, float DepthRatio);

	TArray<ECaveBlockType> Cells;
	TArray<int32> CellHealth;
};
