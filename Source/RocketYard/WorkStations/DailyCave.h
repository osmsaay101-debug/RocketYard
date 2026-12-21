// Rocket Yard - G-43: a cave that is another one every day. The server keeps the day's seed; every machine works the same
// cave out of it (FDailyCaveLayout). One rule: every light, cracked rock can be broken, the dark walls never.
// The kinds of day (DT_CaveDays) come round in the order of the table.
#pragma once

#include "CoreMinimal.h"
#include <atomic>
#include "GameFramework/Actor.h"
#include "Engine/DataTable.h"
#include "Core/InteractableInterface.h"
#include "Core/RocketYardTypes.h"
#include "ProceduralMeshComponent.h"
#include "WorkStations/DailyCaveLayout.h"
#include "DailyCave.generated.h"

class ACH_Prisoner;
class APC_PrisonerController;
class UDataTable;
class UInstancedStaticMeshComponent;
class ULocalFogVolumeComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UProceduralMeshComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;

/** Tuning of the daily cave (DT_DailyCave, row "Default") */
USTRUCT(BlueprintType)
struct FDailyCaveRow : public FTableRowBase
{
	GENERATED_BODY()

	/** Rocks that can be broken each day */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 RockCount = 115;
	/** Pickaxe blows by size */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 SmallHits = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 MediumHits = 4;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 LargeHits = 10;
	/** One or two players need only this part of the blows */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") float FewPlayersHitFactor = 0.7f;
	/** Stone every rock gives, by size */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 SmallStone = 1;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 MediumStone = 2;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Rocks") int32 LargeStone = 4;
	/** After this many rocks without a find the next one surely has the row SureFind of DT_CaveLuck */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") int32 EmptyRocksForSureFind = 25;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FName SureFind = TEXT("Silver");
	/** How long the broken rock trembles and flickers before it shows what was in it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float RevealSeconds = 0.8f;
	/** Yellow-green gas: thin voice, quick body */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float QuickGasSemitones = 7.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float QuickGasPace = 1.4f;
	/** Purple gas: deep voice, slow body */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float HeavyGasSemitones = -7.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float HeavyGasPace = 0.6f;
	/** How long both last after the last breath of it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Gas") float GasEffectSeconds = 45.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tremor") float TremorSeconds = 5.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tremor") int32 StonesPerTremor = 4;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tremor") float CartSpeed = 360.f;
};

/** One kind of day (DT_CaveDays); the rows take turns from top to bottom */
USTRUCT(BlueprintType)
struct FCaveDayRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FString DisplayName;
	/** Told to everybody when the day begins */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FString Notice;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 GasRooms = 2;
	/** 0 = the ground keeps still */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float TremorEverySeconds = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 LooseStones = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") int32 OldCarts = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float SideRailChance = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float SideTimberChance = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") float TimberEveryCm = 700.f;
	/** Lanterns with more blue than red in their light also get a blue flame */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FLinearColor LampColor = FLinearColor(1.f, 0.62f, 0.3f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Day") FLinearColor WallTint = FLinearColor(0.55f, 0.55f, 0.6f);
};

/** What can be in a rock besides stone (DT_CaveLuck); what is left to 100 percent is only stone */
USTRUCT(BlueprintType)
struct FCaveLuckRow : public FTableRowBase
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FString DisplayName;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FName ItemId;
	/** Percent */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") float Chance = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") EItemCategory Category = EItemCategory::Contraband;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") int32 BaseValue = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") FLinearColor Color = FLinearColor::White;
	/** Everybody in the cave hears of it */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Luck") bool bTellEverybody = false;
};

/** Everything the server tells about the cave; the rest follows from the seed */
USTRUCT()
struct FDailyCaveState
{
	GENERATED_BODY()

	UPROPERTY() int32 Day = 0;
	UPROPERTY() int32 Seed = 0;
	/** One bit per rock */
	UPROPERTY() TArray<uint8> Broken;
	/** One bit per rock: loose stones that have come down */
	UPROPERTY() TArray<uint8> Fallen;
	/** One bit per cart: already searched */
	UPROPERTY() uint8 Searched = 0;
	/** The rolling cart's way along the track and the server time it starts */
	UPROPERTY() float CartFrom = 0.f;
	UPROPERTY() float CartTo = 0.f;
	UPROPERTY() float CartStart = 0.f;
	/** Server time the last tremor began (0 = none yet) */
	UPROPERTY() float TremorStart = 0.f;
};

UCLASS(Blueprintable)
class ROCKETYARD_API ADailyCave : public AActor, public IInteractableInterface
{
	GENERATED_BODY()

public:
	ADailyCave();

	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;

	/** [E]: search a cart, or (trial map) the elevator that skips to the next day's cave */
	virtual void Interact_Implementation(AController* Interactor) override;
	virtual FText GetInteractPrompt_Implementation() const override { return FText::GetEmpty(); }
	FText GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const;

	/** Server: a pickaxe blow on some part of the cave (the tools component traced it) */
	void HandlePickaxeHit(ACH_Prisoner* Miner, const UPrimitiveComponent* HitComp, int32 HitItem, const FVector& HitWorldLoc);

	/** Where somebody who fainted in the cave wakes up */
	FVector GetHallWakeLocation() const;

	static ADailyCave* Get(const UWorld* World);

	/** Trial map: [E] on the elevator's cage goes on to the next day's cave */
	UPROPERTY(EditAnywhere, Category = "RocketYard|DailyCave") bool bElevatorSkipsDay = false;

	/** Builds a day's cave in an editor world (no play session) for pictures */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_BuildForEditorPicture(int32 Day, int32 Seed);
	/** Editor picture: a rock at the moment it shows what is in it (Luck = row of DT_CaveLuck), or loose stones on the floor */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_ShowReveal(int32 Rock, int32 Luck);
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") void Debug_DropLooseStones();
	/** The plan of a day as text, for a drawn map; builds nothing */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Test") FString Debug_PlanAsJson(int32 Day, int32 Seed) const;

	static constexpr int32 MaxCarts = 6;
	static constexpr int32 MaxFogs = 8;
	static constexpr int32 NumRockMeshes = 6;

protected:
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<USceneComponent> RootScene;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> CageMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMeshComponent> SignMesh;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UTextRenderComponent> SignDay;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TObjectPtr<UTextRenderComponent> SignName;
	/** Breakable rocks: size * 2 + variant */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UInstancedStaticMeshComponent>> RockMeshes;
	/** By ECaveProp */
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UInstancedStaticMeshComponent>> PropMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<UStaticMeshComponent>> CartMeshes;
	UPROPERTY(VisibleAnywhere, Category = "RocketYard|DailyCave") TArray<TObjectPtr<ULocalFogVolumeComponent>> GasFogs;
	UPROPERTY(Transient) TArray<TObjectPtr<UProceduralMeshComponent>> Chunks;
	UPROPERTY(Transient) TArray<TObjectPtr<UPointLightComponent>> CaveLights;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> WallLook;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> BlueFlame;
	/** Glow in the two kinds of vents */
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> QuickGlow;
	UPROPERTY(Transient) TObjectPtr<UMaterialInstanceDynamic> HeavyGlow;

	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> SettingsTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> DaysTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DataTables") TObjectPtr<UDataTable> LuckTable;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> WallMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> RockMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UMaterialInterface> FlameMaterial;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<UStaticMesh> ShardsMesh;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> PickSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> BreakSound;
	UPROPERTY(EditDefaultsOnly, Category = "RocketYard|DailyCave") TObjectPtr<USoundBase> BellSound;

	UPROPERTY(ReplicatedUsing = OnRep_State) FDailyCaveState State;
	UFUNCTION() void OnRep_State();

	/** A blow on a rock; Left = blows it still takes (255 = not a rock) */
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Blow(FVector_NetQuantize Loc, uint8 Left);
	/** The last blow: the rock trembles, flickers through the finds and stops at the one inside (NoFind = only stone) */
	UFUNCTION(NetMulticast, Reliable) void Multicast_Reveal(int32 Seed, int32 Rock, uint8 Luck);
	UFUNCTION(NetMulticast, Unreliable) void Multicast_Bell();

	static constexpr uint8 NoFind = 255;

private:
	struct FChunkShape
	{
		TArray<FVector> Vertices;
		TArray<int32> Triangles;
		TArray<FVector> Normals;
		TArray<FVector2D> UVs;
		TArray<FProcMeshTangent> Tangents;
	};
	/** A rock on its way: falling from the ceiling, trembling before it shows its find, or shards left on the floor */
	struct FMovingRock
	{
		enum class EKind : uint8 { Falling, Reveal, Shards } Kind = EKind::Falling;
		int32 Rock = INDEX_NONE;
		uint8 Luck = NoFind;
		float Age = 0.f;
		FTransform At;
		TWeakObjectPtr<UStaticMeshComponent> Mesh;
		TWeakObjectPtr<UMaterialInstanceDynamic> Look;
		TWeakObjectPtr<UPointLightComponent> Light;
	};

	// ---- tables ----
	const FDailyCaveRow& Settings() const;
	const FCaveDayRow& DayRow(int32 Day) const;
	const TArray<const FCaveLuckRow*>& LuckRows() const;
	FDailyCaveOrder OrderFor(int32 Day, int32 Seed) const;

	// ---- building (every machine) ----
	/** bAtOnce: the whole cave is solid when this returns; otherwise the chunks follow over the next frames */
	void Build(bool bAtOnce);
	static void ShapeChunk(const FDailyCaveLayout& Plan, int32 Index, FChunkShape& Out);
	void ShowChunk(int32 Index, const FChunkShape& Shape, bool bAsync);
	void ShowDay();
	void ShowChanges();
	void ShowCarts();
	void AddRock(int32 Rock);
	void RemoveRock(int32 Rock);
	FTransform RockTransform(int32 Rock) const;
	UStaticMeshComponent* MakeLooseMesh(UStaticMesh* Mesh, const FTransform& At);
	void StartReveal(int32 Rock, uint8 Luck);
	void TickMoving(float DeltaSeconds);
	void TickTremor(float Time);
	float CartAlong(float Time) const;
	bool IsTrembling(float Time) const;

	// ---- server ----
	void NewDay(int32 Day);
	void ServerStep();
	void ServerGas();
	void ServerTremor(float Time);
	void ServerCart(float Time);
	void BringEverybodyToHall();
	bool IsInCave(const FVector& WorldLoc, bool bOutsideHall) const;
	uint8 DrawLuck(AController* Who);
	void GiveFind(TWeakObjectPtr<ACH_Prisoner> Miner, int32 Stone, uint8 Luck);
	void SearchCart(int32 Cart, APC_PrisonerController* PC);
	void Changed();
	float Now() const;
	const UPrimitiveComponent* TraceAimed(const AController* Interactor) const;

	static bool Bit(const TArray<uint8>& Bits, int32 i) { return Bits.IsValidIndex(i / 8) && (Bits[i / 8] & (1 << (i % 8))) != 0; }
	static void SetBit(TArray<uint8>& Bits, int32 i)
	{
		if (Bits.IsValidIndex(i / 8))
		{
			Bits[i / 8] |= static_cast<uint8>(1 << (i % 8));
		}
	}

	TSharedPtr<FDailyCaveLayout> Layout;
	int32 BuiltDay = 0;
	int32 BuiltSeed = 0;
	/** Chunks worked out but not shown yet */
	TArray<TPair<int32, TSharedPtr<FChunkShape>>> Waiting;
	/** The shapes of a new day, worked out on other threads; only read here once bDone is set */
	struct FShaping
	{
		TArray<TSharedPtr<FChunkShape>> Shapes;
		double Milliseconds = 0.0;
		std::atomic<bool> bDone{ false };
	};
	TSharedPtr<FShaping> Shaping;
	void TakeShapes(bool bAtOnce);
	TArray<uint8> ShownBroken;
	TArray<uint8> ShownFallen;
	TArray<FMovingRock> Moving;
	mutable TArray<const FCaveLuckRow*> LuckCache;
	float NextRumble = 0.f;
	float NextDust = 0.f;
	float NextCartSound = 0.f;
	float NextGasPuff = 0.f;
	bool bLampsShaken = false;

	// server only
	FTimerHandle StepTimer;
	int32 StepCount = 0;
	int32 RunSeed = 0;
	int32 SkippedDays = 0;
	TMap<int32, int32> BlowsTaken;
	TMap<TWeakObjectPtr<AController>, int32> EmptyInRow;
	TMap<TWeakObjectPtr<AController>, double> LastUse;
	/** Who is in which kind of gas */
	TMap<TWeakObjectPtr<ACH_Prisoner>, ECaveRoom> InGas;
	/** Whose voice this cave has set to "inside a cave" */
	TSet<TWeakObjectPtr<ACH_Prisoner>> Marked;
	float CartShownAt = -1.f;
	TMap<TWeakObjectPtr<ACH_Prisoner>, float> CartHitAt;
	float NextTremorAt = 0.f;
	float StonesFallAt = 0.f;
	/** Stones on their way down and when they arrive */
	TArray<TPair<int32, float>> Landing;
	double NextSkipAt = 0.0;
	double ConfirmUntil = 0.0;
	TWeakObjectPtr<AController> ConfirmBy;
};
