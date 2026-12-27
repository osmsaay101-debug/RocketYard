// Rocket Yard - G-42: Daily procedural labyrinth mine (monster-free, pure sense of direction,
// watertight 3D volumetric Marching-Tetrahedra cave matching Map_Island_Main, spacious central
// elevator hall, optional timber support frames on unstable deep pockets, diggable stone pockets
// stocked at 120% of today's Stone quota + chance-based contraband/absurd loot).
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/DataTable.h"
#include "Core/InteractableInterface.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "DailyLabyrinthMine.generated.h"

class ACH_Prisoner;
class UDataTable;
class UInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UProceduralMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** Tuning parameters for the daily labyrinth mine (DT_LabyrinthMine, row "Default"). */
USTRUCT(BlueprintType)
struct FLabyrinthMineRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Odd grid size (7..11). Center (GridSize/2, GridSize/2) is the spacious elevator hall. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") int32 GridSize = 9;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float CellSizeCm = 460.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float CorridorHeightCm = 320.f;
	/** Chance to carve extra openings between adjacent cells to create loops and branches. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float ExtraLoopChance = 0.20f;
	/** Number of diggable stone pockets scattered through corridors, dead-ends, and caverns. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") int32 NumDigPockets = 16;
	/** Fraction of deep pockets (Depth >= 3) that require a timber support frame before digging. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float UnstablePocketChance = 0.30f;
	/** Number of pickaxe hits to shatter a stone pocket. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") int32 HitsPerPocket = 4;
	/** Total stone stock inside the cave as a multiplier of today's Stone quota (1.20 = 120%). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float QuotaStockMultiplier = 1.20f;
	/** Wood cost per support piece (0 = free on test map). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") int32 WoodPerSupportPiece = 0;
	/** Chance a broken pocket yields a bonus loot item at Depth 1. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float BaseLootChance = 0.55f;
	/** Additional loot chance added linearly as depth reaches max depth. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Labyrinth") float DeepLootChanceBonus = 0.35f;
};

UENUM(BlueprintType)
enum class ELabyrinthLootKind : uint8
{
	Contraband	UMETA(DisplayName = "Kacak Degerli Esya"),
	AbsurdItem	UMETA(DisplayName = "Absurt Esya"),
	AbsurdProp	UMETA(DisplayName = "Kullanilabilir Absurt Prop")
};

/** Loot table row for diggable stone pockets (DT_LabyrinthLoot). */
USTRUCT(BlueprintType)
struct FLabyrinthLootRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") FName ItemId = NAME_None;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") FText DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") ELabyrinthLootKind LootKind = ELabyrinthLootKind::Contraband;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") ECaveAbsurdPropType AbsurdPropType = ECaveAbsurdPropType::SnareDrum;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") int32 BaseValue = 50;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") float Weight = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Loot") int32 MinDepth = 1;
};

/** Replicated state of a single diggable stone pocket inside the labyrinth. */
USTRUCT()
struct FLabyrinthPocketState
{
	GENERATED_BODY()

	UPROPERTY() uint8 CellX = 0;
	UPROPERTY() uint8 CellY = 0;
	/** 0 = +X (North), 1 = +Y (East), 2 = -X (South), 3 = -Y (West) */
	UPROPERTY() uint8 WallDir = 0;
	UPROPERTY() uint8 Depth = 1;
	UPROPERTY() uint8 HitsTaken = 0;
	UPROPERTY() uint8 MaxHits = 4;
	/** Total stone allocated to this pocket (sum across all pockets == 120% of today's Stone quota). */
	UPROPERTY() uint8 StoneYield = 2;
	UPROPERTY() uint8 StoneAwarded = 0;
	UPROPERTY() bool bRequiresSupport = false;
	/** Support bitmask: 1 = left post, 2 = right post, 4 = top beam. Starts 7 if stable. */
	UPROPERTY() uint8 SupportMask = 7;
	UPROPERTY() bool bBroken = false;
};

/** Daily procedural theme chosen deterministically from CaveSeed. */
UENUM(BlueprintType)
enum class ELabyrinthTheme : uint8
{
	DampMoss	UMETA(DisplayName = "Nemli Magara"),
	DryDusty	UMETA(DisplayName = "Kuru Tozlu Maden"),
	DeepBasalt	UMETA(DisplayName = "Derin Bazalt Labirent")
};

UCLASS(Blueprintable)
class ROCKETYARD_API ADailyLabyrinthMine : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADailyLabyrinthMine();

	virtual void BeginPlay() override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [E]: installs a timber support piece on an unstable pocket, or rings the elevator bell to generate a new day's cave. */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override { return FText::GetEmpty(); }
	virtual bool GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const override; // RYKeyPlaces.cpp
	virtual ERYHandGesture GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const override;
	FText GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const;

	/** Server: pickaxe hit on a diggable stone pocket. */
	void HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, const FVector& HitWorldLoc);

	/** Server: regenerates the labyrinth with a fresh unique seed (called by elevator bell or tests). */
	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Labyrinth")
	void StartNewDayCave(int32 OptionalForcedSeed = 0);

	/** Safe wake location in the central elevator hall (well clear of the cage). */
	FVector GetHallWakeLocation() const;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetCaveSeed() const { return CaveSeed; }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetNumPockets() const { return Pockets.Num(); }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetNumUnstablePockets() const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetTodayStoneQuota() const { return ComputeTodayStoneQuota(); }
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetTotalCaveStoneStock() const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	int32 GetRemainingCaveStoneStock() const;
	ELabyrinthTheme GetCurrentTheme() const { return ActiveTheme; }

	/** Read-only query helpers for testing / HUD. */
	bool GetPocketState(int32 Index, FLabyrinthPocketState& OutState) const;
	UPrimitiveComponent* GetPocketMeshComponent(int32 Index) const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	FVector GetPocketFrontWorldLocation(int32 Index) const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Labyrinth")
	bool TryInstallSupportPiece(AController* Builder, int32 PocketIdx, int32 PieceIdx);

	UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "RocketYard|Test")
	bool Debug_HitPocketByIndex(ACH_Prisoner* Miner, int32 PocketIdx);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	bool Debug_IsPocketBroken(int32 PocketIdx) const;
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	bool Debug_IsPocketUnstable(int32 PocketIdx) const;

	static ADailyLabyrinthMine* Get(const UWorld* World);

	/** Editor helper for capturing screenshots without starting PIE. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test")
	void Debug_BuildForEditorPicture(int32 Seed = 20261220);

protected:
	UFUNCTION()
	void OnRep_CaveSeed();

	UFUNCTION()
	void OnRep_Pockets();

	UFUNCTION(NetMulticast, Unreliable)
	void Multicast_FX(const FVector& WorldLoc, uint8 Kind);

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<USceneComponent> RootScene;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "Components")
	TObjectPtr<UStaticMeshComponent> CageMesh;

	/** 3x3 chunked volumetric Marching-Tetrahedra cave meshes (100% solid & watertight). */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UProceduralMeshComponent>> RockChunks;

	// Detailed instanced cave dressing (Map_Island_Main / Content/Art/Cave aesthetic)
	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> Stalagmites;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> Boulders;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> TimberArches;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> LanternPosts;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> Minecarts;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> Crates;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> Crystals;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> SupportSolidPosts;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> SupportSolidBeams;

	UPROPERTY(VisibleAnywhere, Category = "Components|Dressing")
	TObjectPtr<UInstancedStaticMeshComponent> RubbleOverhangs;

	// Data tables
	UPROPERTY(EditDefaultsOnly, Category = "Data")
	TObjectPtr<UDataTable> SettingsTable;

	UPROPERTY(EditDefaultsOnly, Category = "Data")
	TObjectPtr<UDataTable> LootTable;

	// Replicated state (compact: just seed + pocket array; all clients build identical geometry)
	UPROPERTY(ReplicatedUsing = OnRep_CaveSeed)
	int32 CaveSeed = 0;

	UPROPERTY(ReplicatedUsing = OnRep_Pockets)
	TArray<FLabyrinthPocketState> Pockets;

	UPROPERTY(Transient)
	ELabyrinthTheme ActiveTheme = ELabyrinthTheme::DampMoss;

	UPROPERTY(Transient)
	int32 BuiltSeed = 0;

	UPROPERTY(Transient)
	int32 MaxDepthFound = 1;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> PocketMeshes;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> GhostMeshes;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UPointLightComponent>> SpawnedLights;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> RockMID;

	// Loaded assets
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> RockMat;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> SoilMat;
	UPROPERTY(Transient) TObjectPtr<UMaterialInterface> GhostMat;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> DigRockMesh;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> PostMesh;
	UPROPERTY(Transient) TObjectPtr<UStaticMesh> BeamMesh;
	UPROPERTY(Transient) TObjectPtr<USoundBase> PickSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> BreakSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> HammerSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> BellSound;
	UPROPERTY(Transient) TObjectPtr<USoundBase> WarningSound;

private:
	const FLabyrinthMineRow& Settings() const;
	int32 ComputeTodayStoneQuota() const;
	void BuildFromSeed(int32 Seed, bool bGenerateServerPockets);
	void BuildVolumetricCaveChunks();
	float SampleCaveSDF(const FVector& P) const;
	void ClearDynamicVisuals();
	void RefreshPocketVisuals();
	void SpawnRewardForPocket(const FLabyrinthPocketState& Pocket, ACH_Prisoner* Miner, const FVector& SpawnWorldLoc, const FVector& OutNormal);
	void AwardStone(ACH_Prisoner* Miner, int32 Amount, const FVector& NearLoc);

	struct FCellData
	{
		/** Open walls bitmask: 1=+X, 2=+Y, 4=-X, 8=-Y */
		uint8 OpenMask = 0;
		bool bVisited = false;
		bool bIsHall = false;
		bool bIsCavern = false;
		int32 Depth = -1;
	};
	TArray<FCellData> Cells;
	int32 GridN = 9;
	float CellSize = 460.f;
	float CorridorH = 320.f;

	FORCEINLINE int32 CellIdx(int32 X, int32 Y) const { return Y * GridN + X; }
	FORCEINLINE bool InBounds(int32 X, int32 Y) const { return X >= 0 && X < GridN && Y >= 0 && Y < GridN; }
	FVector CellCenterLocal(int32 X, int32 Y) const;
	void ComputePocketTransform(const FLabyrinthPocketState& P, FVector& OutPos, FVector& OutOutwardNormal, FRotator& OutRot) const;

	TMap<const UPrimitiveComponent*, int32> PocketCompToIndex;
	TMap<const UPrimitiveComponent*, int32> GhostCompToKey;
	TArray<TWeakObjectPtr<AActor>> SpawnedLootActors;
};
