#include "WorkStations/DailyLabyrinthMine.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/RYRockChips.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Direction deltas: 0=+X, 1=+Y, 2=-X, 3=-Y
	const int32 LabDirX[4] = { 1, 0, -1, 0 };
	const int32 LabDirY[4] = { 0, 1, 0, -1 };
	const int32 LabOppDir[4] = { 2, 3, 0, 1 };

	// Volumetric Marching-Tetrahedra constants (unique names to avoid Unity-build shadowing)
	constexpr float LabVoxelStep = 45.f;
	constexpr float LabHallHalf = 430.f;
	constexpr float LabHallHeight = 420.f;
	constexpr float LabCorridorHalfW = 152.f;
	constexpr float LabCavernHalfW = 215.f;
	constexpr uint8 LabAllPieces = 7;

	const FIntVector LabCorners[8] = { {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0}, {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1} };
	const int32 LabTets[6][4] = { {0,5,1,6}, {0,1,2,6}, {0,2,3,6}, {0,3,7,6}, {0,7,4,6}, {0,4,5,6} };

	/** Cheap deterministic 2-octave 3D organic rock waves (0..1). */
	float LabWaves(const FVector& P, float Scale)
	{
		const FVector Q = P / Scale;
		const float A = FMath::Sin(Q.X * 1.23f + Q.Y * 0.87f + 1.55f * FMath::Sin(Q.Z * 0.93f))
			+ FMath::Cos(Q.Y * 1.11f - Q.Z * 1.37f + 0.58f * FMath::Sin(Q.X * 0.79f));
		const float B = FMath::Sin(Q.X * 2.83f - Q.Z * 2.21f + 1.85f)
			+ FMath::Cos(Q.Y * 3.07f + Q.X * 1.67f);
		return FMath::Clamp(0.5f + 0.18f * A + 0.08f * B, 0.f, 1.f);
	}

	/** Rounded vaulted passage cross-section SDF (< 0 = air inside, > 0 = solid rock). */
	float LabPassageSDF(float SideDist, float Z, float HalfWidth, float Height, float Corner)
	{
		const float QX = SideDist - (HalfWidth - Corner);
		const float QZ = Z - (Height - Corner);
		return FMath::Sqrt(FMath::Square(FMath::Max(QX, 0.f)) + FMath::Square(FMath::Max(QZ, 0.f)))
			+ FMath::Min(FMath::Max(QX, QZ), 0.f) - Corner;
	}

	/** Distance from 2D point P to line segment [A, B]. */
	float LabSegDist2D(float PX, float PY, float AX, float AY, float BX, float BY)
	{
		const float VX = BX - AX;
		const float VY = BY - AY;
		const float LenSq = VX * VX + VY * VY;
		if (LenSq < 1e-4f)
		{
			return FMath::Sqrt(FMath::Square(PX - AX) + FMath::Square(PY - AY));
		}
		const float T = FMath::Clamp(((PX - AX) * VX + (PY - AY) * VY) / LenSq, 0.f, 1.f);
		const float DX = PX - (AX + VX * T);
		const float DY = PY - (AY + VY * T);
		return FMath::Sqrt(DX * DX + DY * DY);
	}

	UInstancedStaticMeshComponent* MakeLabISM(AActor* Owner, USceneComponent* Root, const TCHAR* Name, UStaticMesh* Mesh, bool bBlock = false)
	{
		UInstancedStaticMeshComponent* C = Owner->CreateDefaultSubobject<UInstancedStaticMeshComponent>(Name);
		C->SetupAttachment(Root);
		C->SetStaticMesh(Mesh);
		if (bBlock)
		{
			C->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		return C;
	}

	void TellLabPlayer(const ACH_Prisoner* Prisoner, const FString& Text, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

ADailyLabyrinthMine::ADailyLabyrinthMine()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RockAsset(TEXT("/Game/Art/Cave/Materials/M_LabCave_Rock.M_LabCave_Rock"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RockFallback(TEXT("/Game/Art/MineElevator/M_MineSoil_PBR.M_MineSoil_PBR"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilAsset(TEXT("/Game/Art/MineElevator/M_MineSoil_PBR.M_MineSoil_PBR"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostAsset(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CageAsset(TEXT("/Game/Art/MineElevator/SM_MineElevator_Cage.SM_MineElevator_Cage"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DigRockAsset(TEXT("/Game/Art/Cave/SM_Cave_FloorBoulders.SM_Cave_FloorBoulders"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StalagAsset(TEXT("/Game/Art/Cave/SM_Cave_StalagmiteCluster.SM_Cave_StalagmiteCluster"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BoulderAsset(TEXT("/Game/Art/Cave/SM_Cave_FloorBoulders.SM_Cave_FloorBoulders"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ArchAsset(TEXT("/Game/Art/Cave/SM_Cave_TimberArch.SM_Cave_TimberArch"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LanternAsset(TEXT("/Game/Art/Cave/SM_Cave_LanternPost.SM_Cave_LanternPost"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CartAsset(TEXT("/Game/Art/Cave/SM_Cave_Minecart.SM_Cave_Minecart"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrateAsset(TEXT("/Game/Art/Cave/SM_Cave_CrateStack.SM_Cave_CrateStack"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrystalAsset(TEXT("/Game/Art/Cave/SM_Cave_CrystalVein.SM_Cave_CrystalVein"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RubbleAsset(TEXT("/Game/Art/Cave/SM_Cave_RubbleCollapse.SM_Cave_RubbleCollapse"));

	static ConstructorHelpers::FObjectFinder<USoundBase> PickAsset(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BreakAsset(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	static ConstructorHelpers::FObjectFinder<USoundBase> HammerAsset(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	static ConstructorHelpers::FObjectFinder<USoundBase> BellAsset(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	static ConstructorHelpers::FObjectFinder<UDataTable> SetTableAsset(TEXT("/Game/Data/DT_LabyrinthMine.DT_LabyrinthMine"));
	static ConstructorHelpers::FObjectFinder<UDataTable> LootTableAsset(TEXT("/Game/Data/DT_LabyrinthLoot.DT_LabyrinthLoot"));

	RockMat = RockAsset.Object ? RockAsset.Object : RockFallback.Object;
	SoilMat = SoilAsset.Object;
	GhostMat = GhostAsset.Object;
	DigRockMesh = DigRockAsset.Object;
	PostMesh = PostAsset.Object;
	BeamMesh = BeamAsset.Object;
	PickSound = PickAsset.Object;
	BreakSound = BreakAsset.Object;
	HammerSound = HammerAsset.Object;
	BellSound = BellAsset.Object;
	WarningSound = BreakAsset.Object;
	SettingsTable = SetTableAsset.Object;
	LootTable = LootTableAsset.Object;

	// Central elevator cage (ringing it generates a fresh new day's labyrinth on the test map)
	CageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CageMesh"));
	CageMesh->SetupAttachment(RootScene);
	CageMesh->SetStaticMesh(CageAsset.Object);
	CageMesh->SetRelativeLocation(FVector(0.f, 0.f, -6.f));
	CageMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	CageMesh->SetCollisionProfileName(TEXT("BlockAll"));

	Stalagmites = MakeLabISM(this, RootScene, TEXT("Stalagmites"), StalagAsset.Object, false);
	Boulders = MakeLabISM(this, RootScene, TEXT("Boulders"), BoulderAsset.Object, false);
	TimberArches = MakeLabISM(this, RootScene, TEXT("TimberArches"), ArchAsset.Object, false);
	LanternPosts = MakeLabISM(this, RootScene, TEXT("LanternPosts"), LanternAsset.Object, false);
	LanternPosts->SetCastShadow(false);
	Minecarts = MakeLabISM(this, RootScene, TEXT("Minecarts"), CartAsset.Object, true);
	Crates = MakeLabISM(this, RootScene, TEXT("Crates"), CrateAsset.Object, true);
	Crystals = MakeLabISM(this, RootScene, TEXT("Crystals"), CrystalAsset.Object, false);
	Crystals->SetCastShadow(false);
	SupportSolidPosts = MakeLabISM(this, RootScene, TEXT("SupportSolidPosts"), PostAsset.Object, true);
	SupportSolidBeams = MakeLabISM(this, RootScene, TEXT("SupportSolidBeams"), BeamAsset.Object, true);
	RubbleOverhangs = MakeLabISM(this, RootScene, TEXT("RubbleOverhangs"), RubbleAsset.Object, false);
}

void ADailyLabyrinthMine::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADailyLabyrinthMine, CaveSeed);
	DOREPLIFETIME(ADailyLabyrinthMine, Pockets);
}

ADailyLabyrinthMine* ADailyLabyrinthMine::Get(const UWorld* World)
{
	if (World)
	{
		for (TActorIterator<ADailyLabyrinthMine> It(World); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

const FLabyrinthMineRow& ADailyLabyrinthMine::Settings() const
{
	static const FLabyrinthMineRow Fallback;
	const FLabyrinthMineRow* Found = SettingsTable ? SettingsTable->FindRow<FLabyrinthMineRow>(TEXT("Default"), TEXT("DailyLabyrinthMine"), false) : nullptr;
	return Found ? *Found : Fallback;
}

int32 ADailyLabyrinthMine::ComputeTodayStoneQuota() const
{
	if (const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		for (const FResourceQuotaEntry& Entry : GS->DailyQuotas)
		{
			if (Entry.ResourceId == FName(TEXT("Stone")) && Entry.TargetAmount > 0)
			{
				return Entry.TargetAmount;
			}
		}
		// Fallback if DailyQuotas hasn't been populated yet: DT_DailyQuotas Stone formula (20 + (Day - 1) * 5)
		return 20 + FMath::Max(0, GS->CurrentDay - 1) * 5;
	}
	return 20;
}

void ADailyLabyrinthMine::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		StartNewDayCave(0);
	}
	else if (CaveSeed != 0 && BuiltSeed != CaveSeed)
	{
		BuildFromSeed(CaveSeed, false);
	}
}

void ADailyLabyrinthMine::OnRep_CaveSeed()
{
	if (CaveSeed != 0 && CaveSeed != BuiltSeed && HasActorBegunPlay())
	{
		BuildFromSeed(CaveSeed, false);
	}
}

void ADailyLabyrinthMine::OnRep_Pockets()
{
	if (BuiltSeed != 0)
	{
		RefreshPocketVisuals();
	}
}

void ADailyLabyrinthMine::StartNewDayCave(int32 OptionalForcedSeed)
{
	if (!HasAuthority())
	{
		return;
	}

	for (TWeakObjectPtr<AActor>& WeakA : SpawnedLootActors)
	{
		if (WeakA.IsValid())
		{
			WeakA->Destroy();
		}
	}
	SpawnedLootActors.Empty();

	int32 NewSeed = OptionalForcedSeed;
	if (NewSeed == 0)
	{
		const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
		const int32 Day = GS ? GS->CurrentDay : 1;
		const int32 Salt = FMath::RandRange(1, 999999);
		NewSeed = (Day * 73856093) ^ (Salt * 19349663);
		if (NewSeed == 0 || NewSeed == CaveSeed)
		{
			NewSeed = CaveSeed + 7919;
		}
	}

	CaveSeed = NewSeed;
	BuildFromSeed(CaveSeed, true);

	if (UWorld* World = GetWorld())
	{
		const FVector Wake = GetHallWakeLocation();
		const int32 TotalStock = GetTotalCaveStoneStock();
		const int32 TodayQuota = ComputeTodayStoneQuota();
		int32 Idx = 0;
		for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
		{
			if (ACH_Prisoner* P = *It)
			{
				const FVector Offset(0.f, (Idx - 1) * 85.f, 0.f);
				if (FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) > LabHallHalf * 0.9f)
				{
					P->SetActorLocation(Wake + Offset, false, nullptr, ETeleportType::TeleportPhysics);
				}
				const TCHAR* ThemeName = ActiveTheme == ELabyrinthTheme::DampMoss ? TEXT("Nemli Magara")
					: (ActiveTheme == ELabyrinthTheme::DryDusty ? TEXT("Kuru Tozlu Maden") : TEXT("Derin Bazalt Labirent"));
				TellLabPlayer(P, FString::Printf(TEXT("Yeni gun magarasi! Tema: %s | Tas Stogu: %d (Kota: %d -> %%120)"), ThemeName, TotalStock, TodayQuota), ENotifySeverity::Success);
				Idx++;
			}
		}
	}
}

FVector ADailyLabyrinthMine::GetHallWakeLocation() const
{
	return GetActorTransform().TransformPosition(FVector(-300.f, 0.f, 105.f));
}

int32 ADailyLabyrinthMine::GetNumUnstablePockets() const
{
	int32 Count = 0;
	for (const FLabyrinthPocketState& P : Pockets)
	{
		if (P.bRequiresSupport) Count++;
	}
	return Count;
}

int32 ADailyLabyrinthMine::GetTotalCaveStoneStock() const
{
	int32 Sum = 0;
	for (const FLabyrinthPocketState& P : Pockets)
	{
		Sum += P.StoneYield;
	}
	return Sum;
}

int32 ADailyLabyrinthMine::GetRemainingCaveStoneStock() const
{
	int32 Sum = 0;
	for (const FLabyrinthPocketState& P : Pockets)
	{
		if (!P.bBroken)
		{
			Sum += FMath::Max(0, static_cast<int32>(P.StoneYield) - static_cast<int32>(P.StoneAwarded));
		}
	}
	return Sum;
}

bool ADailyLabyrinthMine::GetPocketState(int32 Index, FLabyrinthPocketState& OutState) const
{
	if (Pockets.IsValidIndex(Index))
	{
		OutState = Pockets[Index];
		return true;
	}
	return false;
}

UPrimitiveComponent* ADailyLabyrinthMine::GetPocketMeshComponent(int32 Index) const
{
	return PocketMeshes.IsValidIndex(Index) ? PocketMeshes[Index].Get() : nullptr;
}

FVector ADailyLabyrinthMine::GetPocketFrontWorldLocation(int32 Index) const
{
	if (!Pockets.IsValidIndex(Index))
	{
		return GetActorLocation();
	}
	FVector Pos, OutN;
	FRotator Rot;
	ComputePocketTransform(Pockets[Index], Pos, OutN, Rot);
	return GetActorTransform().TransformPosition(Pos + OutN * 145.f);
}

FVector ADailyLabyrinthMine::CellCenterLocal(int32 X, int32 Y) const
{
	const int32 Mid = GridN / 2;
	return FVector((X - Mid) * CellSize, (Y - Mid) * CellSize, 0.f);
}

void ADailyLabyrinthMine::ComputePocketTransform(const FLabyrinthPocketState& P, FVector& OutPos, FVector& OutOutwardNormal, FRotator& OutRot) const
{
	const FVector C = CellCenterLocal(P.CellX, P.CellY);
	const int32 Dir = P.WallDir & 3;
	const FVector ToWall(LabDirX[Dir], LabDirY[Dir], 0.f);
	OutOutwardNormal = -ToWall;
	const bool bCavern = InBounds(P.CellX, P.CellY) && Cells.IsValidIndex(CellIdx(P.CellX, P.CellY)) && Cells[CellIdx(P.CellX, P.CellY)].bIsCavern;
	const float WallOffset = (bCavern ? LabCavernHalfW : LabCorridorHalfW) - 18.f;
	OutPos = C + ToWall * WallOffset;
	OutRot = OutOutwardNormal.Rotation();
}

void ADailyLabyrinthMine::ClearDynamicVisuals()
{
	for (UProceduralMeshComponent* Chunk : RockChunks)
	{
		if (Chunk) Chunk->DestroyComponent();
	}
	RockChunks.Empty();

	auto ClearISM = [](UInstancedStaticMeshComponent* C) { if (C) C->ClearInstances(); };
	ClearISM(Stalagmites);
	ClearISM(Boulders);
	ClearISM(TimberArches);
	ClearISM(LanternPosts);
	ClearISM(Minecarts);
	ClearISM(Crates);
	ClearISM(Crystals);
	ClearISM(SupportSolidPosts);
	ClearISM(SupportSolidBeams);
	ClearISM(RubbleOverhangs);

	for (UStaticMeshComponent* Comp : PocketMeshes) { if (Comp) Comp->DestroyComponent(); }
	PocketMeshes.Empty();
	PocketCompToIndex.Empty();

	for (UStaticMeshComponent* Comp : GhostMeshes) { if (Comp) Comp->DestroyComponent(); }
	GhostMeshes.Empty();
	GhostCompToKey.Empty();

	for (UPointLightComponent* Light : SpawnedLights) { if (Light) Light->DestroyComponent(); }
	SpawnedLights.Empty();
}

float ADailyLabyrinthMine::SampleCaveSDF(const FVector& P) const
{
	// Positive = solid rock, Negative = open cave air
	const int32 Mid = GridN / 2;

	// 1. Spacious central elevator hall (960 x 960 cm rounded vaulted chamber, zero crowding around cage)
	const float HallSide = FMath::Max(FMath::Abs(P.X), FMath::Abs(P.Y));
	float D = LabPassageSDF(HallSide, P.Z, LabHallHalf, LabHallHeight, 130.f);

	// 2. Local labyrinth cells & open passages (check only the 3x3 grid cells nearest to P for O(1) speed!)
	const int32 GX = FMath::Clamp(FMath::RoundToInt(P.X / CellSize) + Mid, 0, GridN - 1);
	const int32 GY = FMath::Clamp(FMath::RoundToInt(P.Y / CellSize) + Mid, 0, GridN - 1);

	for (int32 Y = FMath::Max(0, GY - 1); Y <= FMath::Min(GridN - 1, GY + 1); ++Y)
	{
		for (int32 X = FMath::Max(0, GX - 1); X <= FMath::Min(GridN - 1, GX + 1); ++X)
		{
			const FCellData& CD = Cells[CellIdx(X, Y)];
			if (CD.Depth < 0) continue;

			const FVector C = CellCenterLocal(X, Y);
			const float HalfW = CD.bIsCavern ? LabCavernHalfW : LabCorridorHalfW;
			const float CellH = CD.bIsCavern ? (CorridorH + 45.f) : CorridorH;
			const float Corner = CD.bIsCavern ? 110.f : 90.f;

			// Rounded chamber around cell center
			const float DistToCenter = FMath::Sqrt(FMath::Square(P.X - C.X) + FMath::Square(P.Y - C.Y));
			D = FMath::Min(D, LabPassageSDF(DistToCenter, P.Z, HalfW + 10.f, CellH, Corner));

			// Open passages to neighbors (+X and +Y so each edge is evaluated once)
			for (int32 dir = 0; dir < 2; ++dir)
			{
				if ((CD.OpenMask & (1 << dir)) == 0) continue;
				const int32 NX = X + LabDirX[dir];
				const int32 NY = Y + LabDirY[dir];
				if (!InBounds(NX, NY)) continue;
				const FVector NC = CellCenterLocal(NX, NY);
				const float SegDist = LabSegDist2D(P.X, P.Y, C.X, C.Y, NC.X, NC.Y);
				const bool bBothCavern = CD.bIsCavern && Cells[CellIdx(NX, NY)].bIsCavern;
				const float PassW = bBothCavern ? LabCavernHalfW : LabCorridorHalfW;
				const float PassH = bBothCavern ? (CorridorH + 45.f) : CorridorH;
				D = FMath::Min(D, LabPassageSDF(SegDist, P.Z, PassW, PassH, 92.f));
			}
		}
	}

	// 3. Organic 3D rock sculpting on walls & ceiling (smooth, watertight, zero seams!)
	const float DistFromHall = P.Size2D();
	const float WallSculptMask = FMath::Clamp(P.Z / 70.f, 0.f, 1.f);
	const float Organic = (LabWaves(P, 210.f) - 0.5f) * 52.f * WallSculptMask;
	D += Organic;

	// 4. Solid walkable floor at Z = 0 (perfectly flat around elevator cage, gentle +-5 cm organic wave elsewhere)
	const float FloorWave = FMath::Clamp((DistFromHall - 340.f) / 180.f, 0.f, 1.f) * ((LabWaves(P, 240.f) - 0.5f) * 10.f);
	const float FloorRock = FloorWave - P.Z; // > 0 below floor, < 0 above floor
	return FMath::Max(D, FloorRock);
}

void ADailyLabyrinthMine::BuildVolumetricCaveChunks()
{
	// Total world bounds covering the entire GridN x GridN labyrinth + 1 solid rock margin
	const float HalfSpan = (GridN * 0.5f) * CellSize + 240.f;
	const int32 MinCellX = FMath::FloorToInt(-HalfSpan / LabVoxelStep);
	const int32 MaxCellX = FMath::CeilToInt(HalfSpan / LabVoxelStep);
	const int32 MinCellY = MinCellX;
	const int32 MaxCellY = MaxCellX;
	const int32 MinCellZ = -2;
	const int32 MaxCellZ = FMath::CeilToInt((LabHallHeight + 110.f) / LabVoxelStep);

	constexpr int32 NumChunksPerAxis = 3;
	const int32 SpanX = MaxCellX - MinCellX;
	const int32 SpanY = MaxCellY - MinCellY;
	const int32 ChunkStepX = (SpanX + NumChunksPerAxis - 1) / NumChunksPerAxis;
	const int32 ChunkStepY = (SpanY + NumChunksPerAxis - 1) / NumChunksPerAxis;

	// Build each 3x3 chunk via proven Marching Tetrahedra (watertight, zero transparent walls!)
	for (int32 CY = 0; CY < NumChunksPerAxis; ++CY)
	{
		for (int32 CX = 0; CX < NumChunksPerAxis; ++CX)
		{
			const int32 FromX = MinCellX + CX * ChunkStepX;
			const int32 ToX = FMath::Min(MaxCellX, FromX + ChunkStepX);
			const int32 FromY = MinCellY + CY * ChunkStepY;
			const int32 ToY = FMath::Min(MaxCellY, FromY + ChunkStepY);
			const int32 FromZ = MinCellZ;
			const int32 ToZ = MaxCellZ;

			const FIntVector Size((ToX - FromX) + 3, (ToY - FromY) + 3, (ToZ - FromZ) + 3);
			TArray<float> Rock;
			Rock.SetNumUninitialized(Size.X * Size.Y * Size.Z);
			auto Index = [&](int32 X, int32 Y, int32 Z) { return (Z * Size.Y + Y) * Size.X + X; };

			for (int32 Z = 0; Z < Size.Z; ++Z)
			{
				for (int32 Y = 0; Y < Size.Y; ++Y)
				{
					for (int32 X = 0; X < Size.X; ++X)
					{
						const FVector P(
							(FromX + X - 1) * LabVoxelStep,
							(FromY + Y - 1) * LabVoxelStep,
							(FromZ + Z - 1) * LabVoxelStep);
						Rock[Index(X, Y, Z)] = SampleCaveSDF(P);
					}
				}
			}

			auto Gradient = [&](const FIntVector& N)
			{
				return FVector(
					Rock[Index(N.X + 1, N.Y, N.Z)] - Rock[Index(N.X - 1, N.Y, N.Z)],
					Rock[Index(N.X, N.Y + 1, N.Z)] - Rock[Index(N.X, N.Y - 1, N.Z)],
					Rock[Index(N.X, N.Y, N.Z + 1)] - Rock[Index(N.X, N.Y, N.Z - 1)]);
			};

			TArray<FVector> Vertices;
			TArray<int32> Triangles;
			TArray<FVector> Normals;
			TArray<FVector2D> UVs;
			TArray<FLinearColor> Colors;
			TArray<FProcMeshTangent> Tangents;
			TMap<uint64, int32> Known;

			struct FLabEdgePt { FVector P; FVector N; uint32 A = 0; uint32 B = 0; };
			auto Cut = [&](const FIntVector& NA, const FIntVector& NB)
			{
				const int32 IA = Index(NA.X, NA.Y, NA.Z);
				const int32 IB = Index(NB.X, NB.Y, NB.Z);
				const float RA = Rock[IA];
				const float RB = Rock[IB];
				const float T = FMath::IsNearlyEqual(RA, RB) ? 0.5f : FMath::Clamp(RA / (RA - RB), 0.02f, 0.98f);
				FLabEdgePt E;
				E.P = FVector(
					(FromX - 1 + FMath::Lerp(static_cast<float>(NA.X), static_cast<float>(NB.X), T)) * LabVoxelStep,
					(FromY - 1 + FMath::Lerp(static_cast<float>(NA.Y), static_cast<float>(NB.Y), T)) * LabVoxelStep,
					(FromZ - 1 + FMath::Lerp(static_cast<float>(NA.Z), static_cast<float>(NB.Z), T)) * LabVoxelStep);
				E.N = -FMath::Lerp(Gradient(NA), Gradient(NB), T).GetSafeNormal();
				E.A = FMath::Min(IA, IB);
				E.B = FMath::Max(IA, IB);
				return E;
			};

			auto Emit = [&](const FLabEdgePt& A, const FLabEdgePt& B, const FLabEdgePt& C)
			{
				const FVector Face = FVector::CrossProduct(B.P - A.P, C.P - A.P);
				if (Face.SizeSquared() < 1e-3f) return;
				const FVector Mean = A.N + B.N + C.N;
				// UE5 LHS front-face winding: (B-A)x(C-A) points opposite to outward normal
				const bool bFlip = FVector::DotProduct(Face, Mean) > 0.f;
				const FVector AbsN = Mean.GetAbs();
				const int32 Axis = AbsN.Z >= AbsN.X && AbsN.Z >= AbsN.Y ? 2 : (AbsN.X >= AbsN.Y ? 0 : 1);

				auto Vertex = [&](const FLabEdgePt& E)
				{
					const bool bNeg = Mean[Axis] < 0.f;
					const uint64 Key = (static_cast<uint64>(E.A) << 34) | (static_cast<uint64>(E.B) << 4) | (Axis * 2 + (bNeg ? 1 : 0));
					if (const int32* Found = Known.Find(Key)) return *Found;
					const int32 New = Vertices.Add(E.P);
					Normals.Add(E.N);
					Colors.Add(FLinearColor::White);
					switch (Axis)
					{
					case 0:
						UVs.Add(FVector2D(E.P.Y, E.P.Z) / 240.f);
						Tangents.Add(FProcMeshTangent(FVector::YAxisVector, bNeg));
						break;
					case 1:
						UVs.Add(FVector2D(E.P.X, E.P.Z) / 240.f);
						Tangents.Add(FProcMeshTangent(FVector::XAxisVector, !bNeg));
						break;
					default:
						UVs.Add(FVector2D(E.P.X, E.P.Y) / 240.f);
						Tangents.Add(FProcMeshTangent(FVector::XAxisVector, bNeg));
						break;
					}
					Known.Add(Key, New);
					return New;
				};
				Triangles.Add(Vertex(A));
				Triangles.Add(Vertex(bFlip ? C : B));
				Triangles.Add(Vertex(bFlip ? B : C));
			};

			for (int32 Z = 1; Z < Size.Z - 2; ++Z)
			{
				for (int32 Y = 1; Y < Size.Y - 2; ++Y)
				{
					for (int32 X = 1; X < Size.X - 2; ++X)
					{
						const FIntVector Cell(X, Y, Z);
						float Val[8];
						int32 NumRock = 0;
						for (int32 C = 0; C < 8; ++C)
						{
							Val[C] = Rock[Index(X + LabCorners[C].X, Y + LabCorners[C].Y, Z + LabCorners[C].Z)];
							if (Val[C] >= 0.f) NumRock++;
						}
						if (NumRock == 0 || NumRock == 8) continue;

						for (const int32(&Tet)[4] : LabTets)
						{
							int32 In[4], Out[4], NumIn = 0, NumOut = 0;
							for (const int32 C : Tet)
							{
								if (Val[C] >= 0.f) In[NumIn++] = C;
								else Out[NumOut++] = C;
							}
							auto On = [&](int32 A, int32 B) { return Cut(Cell + LabCorners[A], Cell + LabCorners[B]); };
							if (NumIn == 1)
							{
								Emit(On(In[0], Out[0]), On(In[0], Out[1]), On(In[0], Out[2]));
							}
							else if (NumIn == 3)
							{
								Emit(On(Out[0], In[0]), On(Out[0], In[1]), On(Out[0], In[2]));
							}
							else if (NumIn == 2)
							{
								const FLabEdgePt P00 = On(In[0], Out[0]);
								const FLabEdgePt P01 = On(In[0], Out[1]);
								const FLabEdgePt P10 = On(In[1], Out[0]);
								const FLabEdgePt P11 = On(In[1], Out[1]);
								Emit(P00, P01, P11);
								Emit(P00, P11, P10);
							}
						}
					}
				}
			}

			if (Triangles.Num() == 0) continue;

			UProceduralMeshComponent* Chunk = NewObject<UProceduralMeshComponent>(this);
			Chunk->SetupAttachment(RootScene);
			Chunk->bUseComplexAsSimpleCollision = true;
			Chunk->SetCollisionProfileName(TEXT("BlockAll"));
			Chunk->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, Colors, Tangents, true);
			if (RockMID)
			{
				Chunk->SetMaterial(0, RockMID);
			}
			else if (RockMat)
			{
				Chunk->SetMaterial(0, RockMat);
			}
			Chunk->RegisterComponent();
			RockChunks.Add(Chunk);
		}
	}
}

void ADailyLabyrinthMine::BuildFromSeed(int32 Seed, bool bGenerateServerPockets)
{
	const FLabyrinthMineRow& Set = Settings();
	GridN = FMath::Clamp(Set.GridSize | 1, 7, 11);
	CellSize = FMath::Clamp(Set.CellSizeCm, 400.f, 560.f);
	CorridorH = FMath::Clamp(Set.CorridorHeightCm, 280.f, 420.f);
	const int32 Mid = GridN / 2;

	ClearDynamicVisuals();
	BuiltSeed = Seed;

	FRandomStream Rng(Seed);
	ActiveTheme = static_cast<ELabyrinthTheme>(Rng.RandRange(0, 2));

	// 1. Initialize grid
	Cells.Init(FCellData(), GridN * GridN);
	Cells[CellIdx(Mid, Mid)].bIsHall = true;

	// 2. Carve labyrinth via deterministic randomized DFS starting at the elevator hall
	TArray<FIntPoint> Stack;
	Stack.Push(FIntPoint(Mid, Mid));
	Cells[CellIdx(Mid, Mid)].bVisited = true;

	while (Stack.Num() > 0)
	{
		const FIntPoint Cur = Stack.Last();
		int32 Candidates[4];
		int32 NumCand = 0;
		for (int32 d = 0; d < 4; ++d)
		{
			const int32 NX = Cur.X + LabDirX[d];
			const int32 NY = Cur.Y + LabDirY[d];
			if (InBounds(NX, NY) && !Cells[CellIdx(NX, NY)].bVisited)
			{
				Candidates[NumCand++] = d;
			}
		}
		if (NumCand == 0)
		{
			Stack.Pop();
			continue;
		}
		const int32 Dir = Candidates[Rng.RandRange(0, NumCand - 1)];
		const int32 NX = Cur.X + LabDirX[Dir];
		const int32 NY = Cur.Y + LabDirY[Dir];
		Cells[CellIdx(Cur.X, Cur.Y)].OpenMask |= (1 << Dir);
		Cells[CellIdx(NX, NY)].OpenMask |= (1 << LabOppDir[Dir]);
		Cells[CellIdx(NX, NY)].bVisited = true;
		Stack.Push(FIntPoint(NX, NY));
	}

	// Ensure all 4 cardinal corridors exit the central elevator hall cleanly
	for (int32 d = 0; d < 4; ++d)
	{
		const int32 NX = Mid + LabDirX[d];
		const int32 NY = Mid + LabDirY[d];
		if (InBounds(NX, NY))
		{
			Cells[CellIdx(Mid, Mid)].OpenMask |= (1 << d);
			Cells[CellIdx(NX, NY)].OpenMask |= (1 << LabOppDir[d]);
		}
	}

	// 3. Carve extra loops for co-op flow
	for (int32 Y = 0; Y < GridN; ++Y)
	{
		for (int32 X = 0; X < GridN; ++X)
		{
			for (int32 d = 0; d < 2; ++d)
			{
				const int32 NX = X + LabDirX[d];
				const int32 NY = Y + LabDirY[d];
				if (!InBounds(NX, NY)) continue;
				if ((Cells[CellIdx(X, Y)].OpenMask & (1 << d)) != 0) continue;
				if (Rng.FRand() < Set.ExtraLoopChance)
				{
					Cells[CellIdx(X, Y)].OpenMask |= (1 << d);
					Cells[CellIdx(NX, NY)].OpenMask |= (1 << LabOppDir[d]);
				}
			}
		}
	}

	// 4. Open 2 small 2x2 irregular caverns away from the central hall
	for (int32 Rm = 0; Rm < 2; ++Rm)
	{
		const int32 RX = Rng.RandRange(1, GridN - 3);
		const int32 RY = Rng.RandRange(1, GridN - 3);
		if (FMath::Abs(RX - Mid) <= 1 && FMath::Abs(RY - Mid) <= 1) continue;
		const int32 C00 = CellIdx(RX, RY);
		const int32 C10 = CellIdx(RX + 1, RY);
		const int32 C01 = CellIdx(RX, RY + 1);
		const int32 C11 = CellIdx(RX + 1, RY + 1);
		Cells[C00].OpenMask |= (1 << 0) | (1 << 1);
		Cells[C10].OpenMask |= (1 << 2) | (1 << 1);
		Cells[C01].OpenMask |= (1 << 0) | (1 << 3);
		Cells[C11].OpenMask |= (1 << 2) | (1 << 3);
		Cells[C00].bIsCavern = Cells[C10].bIsCavern = Cells[C01].bIsCavern = Cells[C11].bIsCavern = true;
	}

	// 5. BFS Depth from central elevator hall
	MaxDepthFound = 1;
	TArray<FIntPoint> Queue;
	Queue.Add(FIntPoint(Mid, Mid));
	Cells[CellIdx(Mid, Mid)].Depth = 0;
	for (int32 QIdx = 0; QIdx < Queue.Num(); ++QIdx)
	{
		const FIntPoint Cur = Queue[QIdx];
		const FCellData& CD = Cells[CellIdx(Cur.X, Cur.Y)];
		for (int32 d = 0; d < 4; ++d)
		{
			if ((CD.OpenMask & (1 << d)) == 0) continue;
			const int32 NX = Cur.X + LabDirX[d];
			const int32 NY = Cur.Y + LabDirY[d];
			if (!InBounds(NX, NY)) continue;
			FCellData& ND = Cells[CellIdx(NX, NY)];
			if (ND.Depth < 0)
			{
				ND.Depth = CD.Depth + 1;
				MaxDepthFound = FMath::Max(MaxDepthFound, ND.Depth);
				Queue.Add(FIntPoint(NX, NY));
			}
		}
	}

	// 6. Theme colors & dynamic rock material
	FLinearColor RockTint(1.0f, 1.0f, 1.0f, 1.f);
	FLinearColor LanternColor(1.0f, 0.72f, 0.36f, 1.f);
	FLinearColor CrystalColor(0.28f, 0.78f, 0.96f, 1.f);
	switch (ActiveTheme)
	{
	case ELabyrinthTheme::DampMoss:
		RockTint = FLinearColor(0.86f, 0.94f, 0.88f, 1.f);
		LanternColor = FLinearColor(0.98f, 0.76f, 0.42f, 1.f);
		CrystalColor = FLinearColor(0.25f, 0.88f, 0.76f, 1.f);
		break;
	case ELabyrinthTheme::DryDusty:
		RockTint = FLinearColor(1.06f, 0.92f, 0.78f, 1.f);
		LanternColor = FLinearColor(1.0f, 0.66f, 0.28f, 1.f);
		CrystalColor = FLinearColor(0.95f, 0.68f, 0.24f, 1.f);
		break;
	case ELabyrinthTheme::DeepBasalt:
		RockTint = FLinearColor(0.78f, 0.76f, 0.90f, 1.f);
		LanternColor = FLinearColor(0.92f, 0.62f, 0.38f, 1.f);
		CrystalColor = FLinearColor(0.62f, 0.42f, 0.98f, 1.f);
		break;
	}
	if (RockMat)
	{
		RockMID = UMaterialInstanceDynamic::Create(RockMat, this);
		RockMID->SetVectorParameterValue(TEXT("Tint"), RockTint);
	}

	// 7. Build 100% solid, watertight volumetric Marching-Tetrahedra cave geometry!
	BuildVolumetricCaveChunks();

	// 8. Atmospheric lighting (Candelas to match TunnelMine & Map_Island_Main)
	auto AddCaveLight = [&](const FVector& LocalPos, const FLinearColor& Color, float IntensityCd, float Radius)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(RootScene);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetRelativeLocation(LocalPos);
		L->SetLightColor(Color);
		L->SetIntensity(IntensityCd);
		L->SetAttenuationRadius(Radius);
		L->SetCastShadows(false);
		L->MaxDrawDistance = 3200.f;
		L->RegisterComponent();
		SpawnedLights.Add(L);
	};

	// Spacious central hall lighting: overhead + 4 outer corner lanterns (zero overlap with cage!)
	AddCaveLight(FVector(0.f, 0.f, 340.f), LanternColor, 30.f, 1150.f);
	const FVector HallCorners[4] = {
		FVector(330.f, 330.f, 0.f),
		FVector(-330.f, 330.f, 0.f),
		FVector(330.f, -330.f, 0.f),
		FVector(-330.f, -330.f, 0.f)
	};
	for (int32 k = 0; k < 4; ++k)
	{
		LanternPosts->AddInstance(FTransform(FRotator(0.f, 45.f + k * 90.f, 0.f), HallCorners[k], FVector(0.88f)));
		AddCaveLight(HallCorners[k] + FVector(0.f, 0.f, 195.f), LanternColor, 16.f, 760.f);
	}

	// 4 clean timber arches ONLY at the 4 outer hall tunnel exits (+-435 cm away from center, zero cage overlap!)
	for (int32 d = 0; d < 4; ++d)
	{
		const FVector Dir(LabDirX[d], LabDirY[d], 0.f);
		const FRotator ArchRot = (d == 0 || d == 2) ? FRotator(0.f, 90.f, 0.f) : FRotator(0.f, 0.f, 0.f);
		TimberArches->AddInstance(FTransform(ArchRot, Dir * (LabHallHalf - 5.f), FVector(0.92f)));
	}
	// Clean non-clipping hall props tucked near outer hall walls
	Minecarts->AddInstance(FTransform(FRotator(0.f, 22.f, 0.f), FVector(285.f, -265.f, 2.f), FVector(0.82f)));
	Crates->AddInstance(FTransform(FRotator(0.f, -18.f, 0.f), FVector(-295.f, 265.f, 0.f), FVector(0.85f)));

	// 9. Clean, conservative cave prop dressing in corridors & caverns (never blocks paths or clips!)
	for (int32 Y = 0; Y < GridN; ++Y)
	{
		for (int32 X = 0; X < GridN; ++X)
		{
			const FCellData& CD = Cells[CellIdx(X, Y)];
			if (CD.Depth <= 0 || CD.bIsHall) continue;
			const FVector C = CellCenterLocal(X, Y);
			const float HalfW = CD.bIsCavern ? LabCavernHalfW : LabCorridorHalfW;
			const float CellH = CD.bIsCavern ? (CorridorH + 45.f) : CorridorH;

			// Subtle boulders & stalagmites tucked close to closed walls
			for (int32 d = 0; d < 4; ++d)
			{
				if ((CD.OpenMask & (1 << d)) != 0) continue;
				const FVector Normal(LabDirX[d], LabDirY[d], 0.f);
				const FVector Right(-Normal.Y, Normal.X, 0.f);

				if (Rng.FRand() < 0.42f)
				{
					const float Side = Rng.FRandRange(-HalfW * 0.55f, HalfW * 0.55f);
					const float Sc = Rng.FRandRange(0.42f, 0.65f);
					const FVector P = C + Normal * (HalfW - 22.f) + Right * Side + FVector(0.f, 0.f, -6.f);
					Boulders->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc)));
				}
				if (Rng.FRand() < 0.34f)
				{
					const float Side = Rng.FRandRange(-HalfW * 0.50f, HalfW * 0.50f);
					const float Sc = Rng.FRandRange(0.38f, 0.62f);
					const FVector P = C + Normal * (HalfW - 20.f) + Right * Side + FVector(0.f, 0.f, -4.f);
					Stalagmites->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc)));
				}
			}

			// Ceiling stalactites
			if (Rng.FRand() < 0.45f)
			{
				const FVector P = C + FVector(Rng.FRandRange(-55.f, 55.f), Rng.FRandRange(-55.f, 55.f), CellH - 12.f);
				const float Sc = Rng.FRandRange(0.38f, 0.62f);
				Stalagmites->AddInstance(FTransform(FRotator(180.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc, Sc, Sc * 1.05f)));
			}

			int32 OpenCount = 0;
			for (int32 d = 0; d < 4; ++d) { if (CD.OpenMask & (1 << d)) OpenCount++; }

			// Shallow corridors get sparse warm lanterns; Depth >= 3 stays DARK for pure sense of direction!
			if (CD.Depth <= 2 && Rng.FRand() < 0.38f)
			{
				const FVector LP = C + FVector(Rng.FRandRange(-55.f, 55.f), Rng.FRandRange(-55.f, 55.f), 0.f);
				LanternPosts->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), LP, FVector(0.82f)));
				AddCaveLight(LP + FVector(0.f, 0.f, 190.f), LanternColor, 18.f, 680.f);
			}
			else if (CD.Depth >= 3 && OpenCount == 1 && Rng.FRand() < 0.45f)
			{
				const FVector CP = C + FVector(Rng.FRandRange(-45.f, 45.f), Rng.FRandRange(-45.f, 45.f), 0.f);
				Crystals->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), CP, FVector(0.58f)));
				AddCaveLight(CP + FVector(0.f, 0.f, 80.f), CrystalColor, 8.f, 420.f);
			}
		}
	}

	// 10. Server chooses diggable stone pockets & distributes EXACTLY 120% of today's Stone quota across them
	if (bGenerateServerPockets)
	{
		Pockets.Empty();
		struct FPocketCand { uint8 X, Y, Dir, Depth; int32 Score; };
		TArray<FPocketCand> Cands;
		for (int32 Y = 0; Y < GridN; ++Y)
		{
			for (int32 X = 0; X < GridN; ++X)
			{
				const FCellData& CD = Cells[CellIdx(X, Y)];
				if (CD.Depth <= 0 || CD.bIsHall) continue;
				int32 OpenCount = 0;
				for (int32 d = 0; d < 4; ++d) { if (CD.OpenMask & (1 << d)) OpenCount++; }
				for (int32 d = 0; d < 4; ++d)
				{
					if ((CD.OpenMask & (1 << d)) != 0) continue;
					FPocketCand PC;
					PC.X = static_cast<uint8>(X);
					PC.Y = static_cast<uint8>(Y);
					PC.Dir = static_cast<uint8>(d);
					PC.Depth = static_cast<uint8>(CD.Depth);
					PC.Score = Rng.RandRange(0, 100) + (OpenCount == 1 ? 40 : 0) + CD.Depth * 8;
					Cands.Add(PC);
				}
			}
		}
		Cands.Sort([](const FPocketCand& A, const FPocketCand& B) { return A.Score > B.Score; });

		const int32 StoneQuota = ComputeTodayStoneQuota();
		const float Mult = FMath::Clamp(Set.QuotaStockMultiplier, 0.5f, 3.0f);
		const int32 TotalStock = FMath::Max(1, FMath::CeilToInt(static_cast<float>(StoneQuota) * Mult));

		TSet<FIntPoint> UsedCells;
		// Never spawn more pockets than TotalStock so total cave stone ALWAYS equals exact 120% of today's Stone quota!
		const int32 Target = FMath::Min(TotalStock, FMath::Clamp(Set.NumDigPockets, 6, 32));
		for (const FPocketCand& PC : Cands)
		{
			if (Pockets.Num() >= Target) break;
			const FIntPoint Key(PC.X, PC.Y);
			if (UsedCells.Contains(Key) && Pockets.Num() < Target - 3) continue;
			UsedCells.Add(Key);

			FLabyrinthPocketState S;
			S.CellX = PC.X;
			S.CellY = PC.Y;
			S.WallDir = PC.Dir;
			S.Depth = PC.Depth;
			S.HitsTaken = 0;
			S.MaxHits = static_cast<uint8>(FMath::Clamp(Set.HitsPerPocket, 1, 10));
			S.StoneYield = 1;
			S.StoneAwarded = 0;
			S.bRequiresSupport = (PC.Depth >= 3) && (Rng.FRand() < Set.UnstablePocketChance);
			S.SupportMask = S.bRequiresSupport ? 0 : LabAllPieces;
			S.bBroken = false;
			Pockets.Add(S);
		}
		if (GetNumUnstablePockets() < 2)
		{
			int32 Added = 0;
			for (FLabyrinthPocketState& S : Pockets)
			{
				if (!S.bRequiresSupport && S.Depth >= 2)
				{
					S.bRequiresSupport = true;
					S.SupportMask = 0;
					Added++;
					if (Added >= 2) break;
				}
			}
		}

		// Distribute EXACTLY 120% of today's Stone quota across all pockets!
		if (Pockets.Num() > 0)
		{
			const int32 BasePerPocket = TotalStock / Pockets.Num();
			int32 Remainder = TotalStock % Pockets.Num();

			// Sort indices by Depth descending so deeper pockets receive the +1 remainder first
			TArray<int32> Order;
			Order.Reserve(Pockets.Num());
			for (int32 i = 0; i < Pockets.Num(); ++i) Order.Add(i);
			Order.Sort([&](int32 A, int32 B) { return Pockets[A].Depth > Pockets[B].Depth; });

			for (int32 Idx : Order)
			{
				const int32 Extra = (Remainder > 0) ? 1 : 0;
				if (Remainder > 0) Remainder--;
				Pockets[Idx].StoneYield = static_cast<uint8>(FMath::Clamp(BasePerPocket + Extra, 1, 255));
				Pockets[Idx].StoneAwarded = 0;
			}
		}
	}

	RefreshPocketVisuals();
}

void ADailyLabyrinthMine::RefreshPocketVisuals()
{
	for (UStaticMeshComponent* Comp : PocketMeshes) { if (Comp) Comp->DestroyComponent(); }
	PocketMeshes.Empty();
	PocketCompToIndex.Empty();

	for (UStaticMeshComponent* Comp : GhostMeshes) { if (Comp) Comp->DestroyComponent(); }
	GhostMeshes.Empty();
	GhostCompToKey.Empty();

	SupportSolidPosts->ClearInstances();
	SupportSolidBeams->ClearInstances();
	RubbleOverhangs->ClearInstances();

	for (int32 i = 0; i < Pockets.Num(); ++i)
	{
		const FLabyrinthPocketState& P = Pockets[i];
		FVector Pos, OutN;
		FRotator Rot;
		ComputePocketTransform(P, Pos, OutN, Rot);
		const FVector Right = FVector::CrossProduct(FVector::UpVector, OutN).GetSafeNormal();

		UStaticMeshComponent* Rock = NewObject<UStaticMeshComponent>(this);
		Rock->SetupAttachment(RootScene);
		Rock->SetStaticMesh(DigRockMesh);
		if (SoilMat)
		{
			for (int32 M = 0; M < Rock->GetNumMaterials(); ++M)
			{
				Rock->SetMaterial(M, SoilMat);
			}
		}
		const float RemainFrac = P.bBroken ? 0.f : (1.f - 0.55f * (static_cast<float>(P.HitsTaken) / FMath::Max(1, static_cast<int32>(P.MaxHits))));
		Rock->SetRelativeLocation(Pos + OutN * (28.f * RemainFrac) + FVector(0.f, 0.f, -4.f));
		Rock->SetRelativeRotation(Rot);
		Rock->SetRelativeScale3D(FVector(0.95f * RemainFrac, 0.95f * RemainFrac, 1.25f * RemainFrac));
		Rock->SetCollisionProfileName(P.bBroken ? TEXT("NoCollision") : TEXT("BlockAll"));
		Rock->SetVisibility(!P.bBroken);
		Rock->RegisterComponent();
		PocketMeshes.Add(Rock);
		PocketCompToIndex.Add(Rock, i);

		if (P.bRequiresSupport)
		{
			const FVector FrameBase = Pos + OutN * 82.f;
			RubbleOverhangs->AddInstance(FTransform(Rot, FrameBase + FVector(0.f, 0.f, 240.f), FVector(0.70f, 0.70f, 0.40f)));

			// Flush timber frame: posts meet the top beam cleanly with zero vertical gap
			const FVector PieceLocs[3] = {
				FrameBase - Right * 105.f,
				FrameBase + Right * 105.f,
				FrameBase + FVector(0.f, 0.f, 205.f)
			};
			const FRotator PieceRots[3] = {
				Rot,
				Rot,
				Rot + FRotator(0.f, 90.f, 0.f)
			};
			const FVector PieceScales[3] = {
				FVector(0.95f, 0.95f, 1.15f),
				FVector(0.95f, 0.95f, 1.15f),
				FVector(0.92f, 0.92f, 0.95f)
			};

			for (int32 Piece = 0; Piece < 3; ++Piece)
			{
				const bool bBuiltPiece = (P.SupportMask & (1 << Piece)) != 0;
				if (bBuiltPiece)
				{
					UInstancedStaticMeshComponent* Target = (Piece == 2) ? SupportSolidBeams.Get() : SupportSolidPosts.Get();
					Target->AddInstance(FTransform(PieceRots[Piece], PieceLocs[Piece], PieceScales[Piece]));
				}
				else
				{
					UStaticMeshComponent* Ghost = NewObject<UStaticMeshComponent>(this);
					Ghost->SetupAttachment(RootScene);
					Ghost->SetStaticMesh(Piece == 2 ? BeamMesh.Get() : PostMesh.Get());
					if (GhostMat)
					{
						for (int32 M = 0; M < Ghost->GetNumMaterials(); ++M)
						{
							Ghost->SetMaterial(M, GhostMat);
						}
					}
					Ghost->SetRelativeLocation(PieceLocs[Piece]);
					Ghost->SetRelativeRotation(PieceRots[Piece]);
					Ghost->SetRelativeScale3D(PieceScales[Piece]);
					Ghost->SetCastShadow(false);
					Ghost->SetCollisionResponseToAllChannels(ECR_Ignore);
					Ghost->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
					Ghost->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
					Ghost->RegisterComponent();
					GhostMeshes.Add(Ghost);
					GhostCompToKey.Add(Ghost, i * 3 + Piece);
				}
			}
		}
	}
}

FText ADailyLabyrinthMine::GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const
{
	if (!HitComp) return FText::GetEmpty();
	if (HitComp == CageMesh)
	{
		return FText::FromString(TEXT("[E] Yeni Gun Magarasi Olustur (Test)"));
	}
	if (const int32* KeyPtr = GhostCompToKey.Find(HitComp))
	{
		const int32 Piece = (*KeyPtr) % 3;
		const int32 Wood = Settings().WoodPerSupportPiece;
		const FString Cost = Wood > 0 ? FString::Printf(TEXT(" (%d Odun)"), Wood) : FString();
		return FText::FromString((Piece == 2 ? TEXT("[E] Tavan Kirisi Kur") : TEXT("[E] Destek Diregi Kur")) + Cost);
	}
	return FText::GetEmpty();
}

ERYHandGesture ADailyLabyrinthMine::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const UPrimitiveComponent* Part = Hit.GetComponent();
	if (Part && Part == CageMesh)
	{
		return ERYHandGesture::Press;
	}
	return GhostCompToKey.Contains(Part) ? ERYHandGesture::Push : ERYHandGesture::None; // a beam goes in, bare rock
}

void ADailyLabyrinthMine::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor) return;
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner) return;

	FVector ViewLoc;
	FRotator ViewRot;
	Interactor->GetPlayerViewPoint(ViewLoc, ViewRot);
	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, ViewLoc, ViewLoc + ViewRot.Vector() * 440.f, ECC_Visibility, Params) || Hit.GetActor() != this)
	{
		return;
	}

	if (Hit.GetComponent() == CageMesh)
	{
		Multicast_FX(CageMesh->GetComponentLocation() + FVector(0.f, 0.f, 120.f), 4);
		StartNewDayCave(0);
		return;
	}

	if (const int32* KeyPtr = GhostCompToKey.Find(Hit.GetComponent()))
	{
		TryInstallSupportPiece(Interactor, (*KeyPtr) / 3, (*KeyPtr) % 3);
	}
}

bool ADailyLabyrinthMine::TryInstallSupportPiece(AController* Builder, int32 PocketIdx, int32 PieceIdx)
{
	if (!HasAuthority() || !Pockets.IsValidIndex(PocketIdx) || PieceIdx < 0 || PieceIdx > 2) return false;
	FLabyrinthPocketState& P = Pockets[PocketIdx];
	if (!P.bRequiresSupport) return false;
	const uint8 Bit = static_cast<uint8>(1 << PieceIdx);
	if ((P.SupportMask & Bit) != 0) return false;

	ACH_Prisoner* Prisoner = Builder ? Cast<ACH_Prisoner>(Builder->GetPawn()) : nullptr;
	const int32 Wood = Settings().WoodPerSupportPiece;
	if (Wood > 0)
	{
		UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		if (!Stash || !Stash->TryConsumeItem(false, FName(TEXT("Wood")), Wood))
		{
			TellLabPlayer(Prisoner, FString::Printf(TEXT("Odun yetmiyor! Destek parcasi basina %d odun lazim."), Wood), ENotifySeverity::Warning);
			return false;
		}
	}

	P.SupportMask |= Bit;
	Multicast_FX(GetPocketFrontWorldLocation(PocketIdx), 3);
	RefreshPocketVisuals();

	if (P.SupportMask == LabAllPieces)
	{
		TellLabPlayer(Prisoner, TEXT("Iskelet tamam! Artik bu gevsek tas cebini guvenle kazabilirsin."), ENotifySeverity::Success);
	}
	return true;
}

void ADailyLabyrinthMine::HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || !HitComp) return;
	const int32* IdxPtr = PocketCompToIndex.Find(HitComp);
	if (!IdxPtr || !Pockets.IsValidIndex(*IdxPtr)) return;

	const int32 PocketIdx = *IdxPtr;
	FLabyrinthPocketState& P = Pockets[PocketIdx];
	if (P.bBroken) return;

	if (FVector::Dist(Miner->GetActorLocation(), HitWorldLoc) > 360.f) return;

	if (P.bRequiresSupport && P.SupportMask != LabAllPieces)
	{
		Multicast_FX(HitWorldLoc, 5);
		TellLabPlayer(Miner, TEXT("Tavan gevsek! Kazmadan once onundeki iskeleti kur ([E] ile 2 direk + 1 kiris)."), ENotifySeverity::Warning);
		return;
	}

	const FLabyrinthMineRow& Set = Settings();
	P.HitsTaken = static_cast<uint8>(FMath::Min<int32>(P.MaxHits, P.HitsTaken + 1));

	// Award proportional stone from this pocket's quota-backed StoneYield (exact total across cave == 120% of Stone quota!)
	const int32 TargetAwarded = (P.HitsTaken >= P.MaxHits)
		? static_cast<int32>(P.StoneYield)
		: FMath::FloorToInt(static_cast<float>(P.StoneYield) * static_cast<float>(P.HitsTaken) / static_cast<float>(FMath::Max<int32>(1, P.MaxHits)));
	const int32 GiveNow = FMath::Max(0, TargetAwarded - static_cast<int32>(P.StoneAwarded));
	if (GiveNow > 0)
	{
		P.StoneAwarded = static_cast<uint8>(FMath::Min<int32>(255, P.StoneAwarded + GiveNow));
		AwardStone(Miner, GiveNow, HitWorldLoc);
	}

	if (P.HitsTaken >= P.MaxHits)
	{
		P.bBroken = true;
		Multicast_FX(HitWorldLoc, 2);

		const float DepthAlpha = MaxDepthFound > 1 ? static_cast<float>(P.Depth - 1) / static_cast<float>(MaxDepthFound - 1) : 0.f;
		const float LootChance = FMath::Clamp(Set.BaseLootChance + Set.DeepLootChanceBonus * DepthAlpha, 0.f, 0.96f);

		if (FMath::FRand() <= LootChance)
		{
			FVector LocalPos, LocalOutN;
			FRotator LocalRot;
			ComputePocketTransform(P, LocalPos, LocalOutN, LocalRot);
			const FVector WorldOutN = GetActorTransform().TransformVectorNoScale(LocalOutN).GetSafeNormal();
			const FVector SpawnLoc = GetActorTransform().TransformPosition(LocalPos + LocalOutN * 110.f + FVector(0.f, 0.f, 60.f));
			SpawnRewardForPocket(P, Miner, SpawnLoc, WorldOutN);
		}
		else
		{
			TellLabPlayer(Miner, TEXT("Tas kirildi — bu sefer icinden sadece moloz cikti."), ENotifySeverity::Info);
		}
	}
	else
	{
		Multicast_FX(HitWorldLoc, 0);
	}

	RefreshPocketVisuals();
}

void ADailyLabyrinthMine::AwardStone(ACH_Prisoner* Miner, int32 Amount, const FVector& NearLoc)
{
	if (!Miner || Amount <= 0) return;
	FInventoryItemData Stone;
	Stone.ItemId = FName(TEXT("Stone"));
	Stone.DisplayName = FText::FromString(TEXT("Tas"));
	Stone.Category = EItemCategory::LegalQuota;
	Stone.BaseValue = 12;
	Stone.QuotaValue = 1;
	Stone.Quantity = Amount;

	if (UCOMP_PrisonerStash* Stash = Miner->GetStashComponent())
	{
		Stash->AddLegalItem(Stone);
		return;
	}
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), NearLoc, FRotator::ZeroRotator, Params))
	{
		Pickup->InitDroppedItem(Stone, false, FVector(0.f, 0.f, 140.f));
		SpawnedLootActors.Add(Pickup);
	}
}

void ADailyLabyrinthMine::SpawnRewardForPocket(const FLabyrinthPocketState& Pocket, ACH_Prisoner* Miner, const FVector& SpawnWorldLoc, const FVector& OutNormal)
{
	if (!LootTable) return;
	TArray<FLabyrinthLootRow*> Eligible;
	float TotalWeight = 0.f;
	TArray<FLabyrinthLootRow*> AllRows;
	LootTable->GetAllRows(TEXT("LabyrinthLoot"), AllRows);
	for (FLabyrinthLootRow* R : AllRows)
	{
		if (R && R->Weight > 0.f && R->MinDepth <= Pocket.Depth)
		{
			Eligible.Add(R);
			TotalWeight += R->Weight;
		}
	}
	if (Eligible.Num() == 0 || TotalWeight <= 0.f) return;

	float Pick = FMath::FRandRange(0.f, TotalWeight);
	const FLabyrinthLootRow* Chosen = Eligible.Last();
	for (const FLabyrinthLootRow* R : Eligible)
	{
		Pick -= R->Weight;
		if (Pick <= 0.f) { Chosen = R; break; }
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	if (Chosen->LootKind == ELabyrinthLootKind::AbsurdProp)
	{
		const FVector PropLoc = FVector(SpawnWorldLoc.X, SpawnWorldLoc.Y, GetActorLocation().Z + 8.f);
		if (ACaveAbsurdPropActor* Prop = GetWorld()->SpawnActorDeferred<ACaveAbsurdPropActor>(ACaveAbsurdPropActor::StaticClass(), FTransform(OutNormal.Rotation(), PropLoc), this, nullptr, ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn))
		{
			Prop->PropType = Chosen->AbsurdPropType;
			Prop->FinishSpawning(FTransform(OutNormal.Rotation(), PropLoc));
			SpawnedLootActors.Add(Prop);
		}
		TellLabPlayer(Miner, FString::Printf(TEXT("Tasin icinden [%s] cikti! ([E] ile dene!)"), *Chosen->DisplayName.ToString()), ENotifySeverity::Success);
	}
	else
	{
		FInventoryItemData Item;
		Item.ItemId = Chosen->ItemId;
		Item.DisplayName = Chosen->DisplayName;
		Item.Category = (Chosen->LootKind == ELabyrinthLootKind::Contraband) ? EItemCategory::Contraband : EItemCategory::ChaosItem;
		Item.BaseValue = Chosen->BaseValue;
		Item.QuotaValue = 0;
		Item.Quantity = 1;

		if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), SpawnWorldLoc, FRotator::ZeroRotator, Params))
		{
			const FVector Toss = OutNormal * 130.f + FVector(0.f, 0.f, 165.f);
			Pickup->InitDroppedItem(Item, Chosen->LootKind == ELabyrinthLootKind::Contraband, Toss);
			SpawnedLootActors.Add(Pickup);
		}
		TellLabPlayer(Miner, FString::Printf(TEXT("SURPRIZ! Tasin icinden %s ($%d) dustu!"), *Chosen->DisplayName.ToString(), Chosen->BaseValue), ENotifySeverity::Success);
	}
}

void ADailyLabyrinthMine::Multicast_FX_Implementation(const FVector& WorldLoc, uint8 Kind)
{
	if (GetNetMode() == NM_DedicatedServer) return;
	switch (Kind)
	{
	case 0:
		ARYRockChips::Spawn(this, WorldLoc, SoilMat ? SoilMat.Get() : RockMat.Get(), 7);
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, WorldLoc, 1.f, FMath::FRandRange(0.92f, 1.1f));
		break;
	case 2:
		ARYRockChips::Spawn(this, WorldLoc, SoilMat ? SoilMat.Get() : RockMat.Get(), 14);
		URYTactileFX::Puff(this, WorldLoc, FVector::UpVector, FLinearColor(0.32f, 0.28f, 0.24f), 1.8f);
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, WorldLoc, 1.f, FMath::FRandRange(0.9f, 1.08f));
		break;
	case 3:
		UGameplayStatics::PlaySoundAtLocation(this, HammerSound, WorldLoc, 1.f, FMath::FRandRange(0.95f, 1.05f));
		break;
	case 4:
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, WorldLoc, 1.f, 1.f);
		break;
	case 5:
		ARYRockChips::Spawn(this, WorldLoc + FVector(0.f, 0.f, 95.f), RockMat.Get(), 6);
		UGameplayStatics::PlaySoundAtLocation(this, WarningSound, WorldLoc, 0.7f, 0.65f);
		break;
	}
}

void ADailyLabyrinthMine::Debug_BuildForEditorPicture(int32 Seed)
{
	CaveSeed = Seed;
	BuildFromSeed(Seed, true);
}

bool ADailyLabyrinthMine::Debug_HitPocketByIndex(ACH_Prisoner* Miner, int32 PocketIdx)
{
	if (!HasAuthority() || !Miner || !PocketMeshes.IsValidIndex(PocketIdx) || !Pockets.IsValidIndex(PocketIdx)) return false;
	UStaticMeshComponent* Comp = PocketMeshes[PocketIdx].Get();
	if (!Comp) return false;
	const bool bWasBroken = Pockets[PocketIdx].bBroken;
	const uint8 PrevHits = Pockets[PocketIdx].HitsTaken;
	HandlePickaxeHit(Miner, Comp, Comp->GetComponentLocation());
	return Pockets[PocketIdx].bBroken != bWasBroken || Pockets[PocketIdx].HitsTaken != PrevHits;
}

bool ADailyLabyrinthMine::Debug_IsPocketBroken(int32 PocketIdx) const
{
	return Pockets.IsValidIndex(PocketIdx) && Pockets[PocketIdx].bBroken;
}

bool ADailyLabyrinthMine::Debug_IsPocketUnstable(int32 PocketIdx) const
{
	return Pockets.IsValidIndex(PocketIdx) && Pockets[PocketIdx].bRequiresSupport;
}
