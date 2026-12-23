#include "WorkStations/VoxelMineGrid.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/MineElevator.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/ItemPickupActor.h"
#include "Core/PC_PrisonerController.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "ProceduralMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"
#include "Engine/DataTable.h"
#include "Core/RocketYardTypes.h"
#include "Misc/Crc.h"
#include "TimerManager.h"

namespace
{
	FORCEINLINE float OrganicNoise3(float X, float Y, float Z)
	{
		return FMath::Sin(X * 0.65f + Y * 0.43f) * 0.45f
		     + FMath::Cos(Y * 0.72f - Z * 0.58f) * 0.35f
		     + FMath::Sin(Z * 0.61f + X * 0.49f) * 0.20f;
	}
}

AVoxelMineGrid::AVoxelMineGrid()
{
	bReplicates = true;
	CarveHistory.Owner = this;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> DirtMesh(TEXT("/Game/Art/MineElevator/SM_MineBlock_Dirt.SM_MineBlock_Dirt"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> OreMesh(TEXT("/Game/Art/MineElevator/SM_MineOreNode_Iron.SM_MineOreNode_Iron"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MetalMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_MetalBrace.SM_MineTimber_MetalBrace"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LampMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_Lamp.SM_MineTimber_Lamp"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostMat(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));
	if (GhostMat.Succeeded()) { GhostMaterial = GhostMat.Object; }

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilMat(TEXT("/Game/Art/MineElevator/M_MineSoil_PBR.M_MineSoil_PBR"));
	if (SoilMat.Succeeded()) { SoilMaterial = SoilMat.Object; }

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BarrierMat(TEXT("/Game/Art/MineElevator/M_Shaft_NoEntryBarrier.M_Shaft_NoEntryBarrier"));
	if (BarrierMat.Succeeded()) { BarrierMaterial = BarrierMat.Object; }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));

	static ConstructorHelpers::FObjectFinder<USoundBase> HitSfx(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	if (HitSfx.Succeeded()) { PickHitSound = HitSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	if (BreakSfx.Succeeded()) { RockBreakSound = BreakSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> HammerSfx(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	if (HammerSfx.Succeeded()) { TimberHammerSound = HammerSfx.Object; }

	// Legacy DirtBlockISM kept empty for map serialization compatibility
	DirtBlockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DirtBlockISM"));
	DirtBlockISM->SetupAttachment(RootScene);
	DirtBlockISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	OreBlockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("OreBlockISM"));
	OreBlockISM->SetupAttachment(RootScene);
	OreBlockISM->SetCollisionProfileName(TEXT("BlockAll"));
	if (OreMesh.Succeeded()) { OreBlockISM->SetStaticMesh(OreMesh.Object); }

	TimberSupportISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberSupportISM"));
	TimberSupportISM->SetupAttachment(RootScene);
	TimberSupportISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (PostMesh.Succeeded()) { TimberSupportISM->SetStaticMesh(PostMesh.Object); }

	TimberBeamISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberBeamISM"));
	TimberBeamISM->SetupAttachment(RootScene);
	TimberBeamISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (BeamMesh.Succeeded()) { TimberBeamISM->SetStaticMesh(BeamMesh.Object); }

	TimberMetalISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberMetalISM"));
	TimberMetalISM->SetupAttachment(RootScene);
	TimberMetalISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (MetalMesh.Succeeded()) { TimberMetalISM->SetStaticMesh(MetalMesh.Object); }

	TimberLampISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberLampISM"));
	TimberLampISM->SetupAttachment(RootScene);
	TimberLampISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (LampMesh.Succeeded()) { TimberLampISM->SetStaticMesh(LampMesh.Object); }

	GhostSupportISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("GhostSupportISM"));
	GhostSupportISM->SetupAttachment(RootScene);
	GhostSupportISM->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GhostSupportISM->SetCollisionResponseToAllChannels(ECR_Ignore);
	GhostSupportISM->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GhostSupportISM->SetCastShadow(false);
	if (PostMesh.Succeeded()) { GhostSupportISM->SetStaticMesh(PostMesh.Object); }

	GhostBeamISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("GhostBeamISM"));
	GhostBeamISM->SetupAttachment(RootScene);
	GhostBeamISM->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GhostBeamISM->SetCollisionResponseToAllChannels(ECR_Ignore);
	GhostBeamISM->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GhostBeamISM->SetCastShadow(false);
	if (BeamMesh.Succeeded()) { GhostBeamISM->SetStaticMesh(BeamMesh.Object); }

	GhostMetalISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("GhostMetalISM"));
	GhostMetalISM->SetupAttachment(RootScene);
	GhostMetalISM->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GhostMetalISM->SetCollisionResponseToAllChannels(ECR_Ignore);
	GhostMetalISM->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GhostMetalISM->SetCastShadow(false);
	if (MetalMesh.Succeeded()) { GhostMetalISM->SetStaticMesh(MetalMesh.Object); }

	GhostLampISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("GhostLampISM"));
	GhostLampISM->SetupAttachment(RootScene);
	GhostLampISM->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	GhostLampISM->SetCollisionResponseToAllChannels(ECR_Ignore);
	GhostLampISM->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	GhostLampISM->SetCastShadow(false);
	if (LampMesh.Succeeded()) { GhostLampISM->SetStaticMesh(LampMesh.Object); }

	BedrockWallISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("BedrockWallISM"));
	BedrockWallISM->SetupAttachment(RootScene);
	BedrockWallISM->SetCollisionProfileName(TEXT("BlockAll"));
	if (DirtMesh.Succeeded()) { BedrockWallISM->SetStaticMesh(DirtMesh.Object); }

	auto CreateBarrierMesh = [this](const TCHAR* Name, float LocZ) -> UStaticMeshComponent*
	{
		UStaticMeshComponent* M = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(RootScene);
		M->SetRelativeLocation(FVector(0.f, 0.f, LocZ));
		M->SetRelativeScale3D(FVector(2.56f, 2.56f, 0.08f));
		M->SetCollisionProfileName(TEXT("BlockAll"));
		M->SetCastShadow(false);
		if (CubeMesh.Succeeded()) { M->SetStaticMesh(CubeMesh.Object); }
		if (BarrierMaterial) { M->SetMaterial(0, BarrierMaterial); }
		return M;
	};

	auto CreateBarrierText = [this](const TCHAR* Name, float LocZ, const TCHAR* InitialTxt) -> UTextRenderComponent*
	{
		UTextRenderComponent* T = CreateDefaultSubobject<UTextRenderComponent>(Name);
		T->SetupAttachment(RootScene);
		T->SetRelativeLocation(FVector(0.f, 0.f, LocZ));
		T->SetRelativeRotation(FRotator(90.f, 0.f, 0.f));
		T->SetHorizontalAlignment(EHTA_Center);
		T->SetVerticalAlignment(EVRTA_TextCenter);
		T->SetWorldSize(34.f);
		T->SetTextRenderColor(FColor(255, 225, 220));
		T->SetText(FText::FromString(InitialTxt));
		return T;
	};

	// Floor of -1. Kat (top of 3rd shaft cell Slice 2) and Floor of -2. Kat (top of Slice 4)
	ShaftBarrierLayer1Mesh = CreateBarrierMesh(TEXT("ShaftBarrierLayer1Mesh"), -518.f);
	ShaftBarrierLayer1Text = CreateBarrierText(TEXT("ShaftBarrierLayer1Text"), -512.f, TEXT("GIRILMEZ\n-1. KAT: 0 / 81"));
	ShaftBarrierLayer2Mesh = CreateBarrierMesh(TEXT("ShaftBarrierLayer2Mesh"), -1038.f);
	ShaftBarrierLayer2Text = CreateBarrierText(TEXT("ShaftBarrierLayer2Text"), -1032.f, TEXT("GIRILMEZ\n-2. KAT: 0 / 81"));
}

void AVoxelMineGrid::PostInitProperties()
{
	Super::PostInitProperties();
	CarveHistory.Owner = this; // the copy from the archetype would point at the template
}

void AVoxelMineGrid::BeginPlay()
{
	Super::BeginPlay();
	CarveHistory.Owner = this;
	BuildMine();
}

void AVoxelMineGrid::GetShaftWallComponents(TArray<UPrimitiveComponent*>& OutWalls) const
{
	OutWalls.Reset();
	for (UProceduralMeshComponent* Chunk : SoilChunks)
	{
		if (Chunk)
		{
			OutWalls.Add(Chunk);
		}
	}
	if (BedrockWallISM)
	{
		OutWalls.Add(BedrockWallISM);
	}
}

void AVoxelMineGrid::Debug_BuildForEditorPicture()
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		BuildMine();
	}
}

void AVoxelMineGrid::BuildMine()
{
	auto ApplyGhostMat = [this](UInstancedStaticMeshComponent* Comp)
	{
		if (Comp && GhostMaterial)
		{
			const int32 NumMats = FMath::Max(1, Comp->GetNumMaterials());
			for (int32 m = 0; m < NumMats; ++m)
			{
				Comp->SetMaterial(m, GhostMaterial);
			}
		}
	};
	ApplyGhostMat(GhostSupportISM);
	ApplyGhostMat(GhostBeamISM);
	ApplyGhostMat(GhostMetalISM);
	ApplyGhostMat(GhostLampISM);

	if (!MineCostsTable)
	{
		MineCostsTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_MineCosts.DT_MineCosts"));
	}
	if (!WorkDropsTable)
	{
		WorkDropsTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_WorkDrops.DT_WorkDrops"));
	}

	if (HasAuthority())
	{
		InitializeGridData();
	}

	InitializeDensityField();
	bDensityReady = true;
	// F4-01: a late joiner replays the server's carve history on the same starting density before the first mesh build
	ApplyReplicatedCarveHistory(false);
	CreateSoilChunkComponents();
	BuildBedrockShell();
	RebuildAllSoilChunks();
	RebuildVisualInstances();
	RefreshShaftBarriers();
	SyncElevatorDepth();
}

void AVoxelMineGrid::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AVoxelMineGrid, CellStates);
	DOREPLIFETIME(AVoxelMineGrid, CellTimberCount);
	DOREPLIFETIME(AVoxelMineGrid, CellIsOre);
	DOREPLIFETIME(AVoxelMineGrid, CellHealth);
	DOREPLIFETIME(AVoxelMineGrid, CarveHistory);
}

void FVoxelCarvePage::PostReplicatedAdd(const FVoxelCarveHistory& InArray)
{
	if (InArray.Owner)
	{
		InArray.Owner->OnCarvePagesReplicated();
	}
}

void FVoxelCarvePage::PostReplicatedChange(const FVoxelCarveHistory& InArray)
{
	if (InArray.Owner)
	{
		InArray.Owner->OnCarvePagesReplicated();
	}
}

void AVoxelMineGrid::OnCarvePagesReplicated()
{
	if (HasAuthority() || bCarveApplyScheduled)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		bCarveApplyScheduled = true;
		World->GetTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this]()
		{
			bCarveApplyScheduled = false;
			ApplyReplicatedCarveHistory(true);
		}));
	}
}

void AVoxelMineGrid::ApplyReplicatedCarveHistory(bool bRebuildChunks)
{
	if (HasAuthority() || !bDensityReady)
	{
		return;
	}

	TMap<int32, const FVoxelCarvePage*> ByIndex;
	for (const FVoxelCarvePage& Page : CarveHistory.Pages)
	{
		ByIndex.Add(Page.PageIndex, &Page);
	}

	const float Step = VoxelStepCm();
	FBox Bounds(ForceInit);
	int32 Applied = 0;
	for (;;)
	{
		const int32 PageIdx = AppliedCarveOpCount / FVoxelCarveHistory::OpsPerPage;
		const int32 Within = AppliedCarveOpCount % FVoxelCarveHistory::OpsPerPage;
		const FVoxelCarvePage* const* Found = ByIndex.Find(PageIdx);
		if (!Found || !*Found || (*Found)->Ops.Num() <= Within)
		{
			break; // wait for the next op (a page may still be on its way)
		}
		const FVoxelCarveOp& Op = (*Found)->Ops[Within];
		ApplyCarveSphereLocal(Op, false);
		const FVector Pad(Op.RadiusCm + Step * 1.5f);
		Bounds += FBox(FVector(Op.LocalCenter) - Pad, FVector(Op.LocalCenter) + Pad);
		++AppliedCarveOpCount;
		++Applied;
	}

	if (Applied > 0 && bRebuildChunks && Bounds.IsValid)
	{
		MarkChunksDirty(Bounds);
	}
}

void AVoxelMineGrid::AppendCarveOp(const FVoxelCarveOp& Op)
{
	const int32 PageIdx = ServerCarveOpCount / FVoxelCarveHistory::OpsPerPage;
	FVoxelCarvePage* Page = CarveHistory.Pages.Num() > 0 && CarveHistory.Pages.Last().PageIndex == PageIdx ? &CarveHistory.Pages.Last() : nullptr;
	if (!Page)
	{
		FVoxelCarvePage& NewPage = CarveHistory.Pages.AddDefaulted_GetRef();
		NewPage.PageIndex = PageIdx;
		NewPage.Ops.Reserve(FVoxelCarveHistory::OpsPerPage);
		Page = &NewPage;
	}
	Page->Ops.Add(Op);
	CarveHistory.MarkItemDirty(*Page);
	++ServerCarveOpCount;
	ForceNetUpdate();
}

void AVoxelMineGrid::Debug_PickaxeCarveAtLocal(ACH_Prisoner* Miner, FVector LocalCenter)
{
	if (!HasAuthority() || !Miner || CellStates.Num() != TotalCells)
	{
		return;
	}
	const FVector HitWorldLoc = GetActorTransform().TransformPosition(LocalCenter);
	QueueCarveSphere(LocalCenter, PickaxeCarveRadiusCm, false);
	EvaluateCellsInCarveRadius(Miner, LocalCenter, PickaxeCarveRadiusCm, HitWorldLoc);
}

int32 AVoxelMineGrid::GetDensityChecksum() const
{
	TArray<int8> Q;
	Q.SetNumUninitialized(DensityField.Num());
	for (int32 i = 0; i < DensityField.Num(); ++i)
	{
		Q[i] = static_cast<int8>(FMath::Clamp(FMath::RoundToInt(DensityField[i] * 100.f), -127, 127));
	}
	return static_cast<int32>(FCrc::MemCrc32(Q.GetData(), Q.Num()));
}

float AVoxelMineGrid::GetDensityAtLocal(FVector LocalPos) const
{
	if (DensityField.Num() != (DensNX * DensNY * DensNZ))
	{
		return 0.f;
	}
	const float HalfWidth = (static_cast<float>(GridXY) * 0.5f) * BlockSizeCm;
	const float Step = VoxelStepCm();
	const int32 ix = FMath::Clamp(FMath::RoundToInt((LocalPos.X + HalfWidth) / Step), 0, DensNX - 1);
	const int32 iy = FMath::Clamp(FMath::RoundToInt((LocalPos.Y + HalfWidth) / Step), 0, DensNY - 1);
	const int32 iz = FMath::Clamp(FMath::RoundToInt(-LocalPos.Z / Step), 0, DensNZ - 1);
	return DensityField[DensIdx(ix, iy, iz)];
}

bool AVoxelMineGrid::IsCellOreAt(int32 Slice, int32 X, int32 Y) const
{
	const int32 Idx = CellIdx(Slice, X, Y);
	return CellIsOre.IsValidIndex(Idx) && CellIsOre[Idx] != 0;
}

float AVoxelMineGrid::GetOreInstanceScaleAt(int32 Slice, int32 X, int32 Y) const
{
	if (!OreBlockISM)
	{
		return 0.f;
	}
	const int32 TargetIdx = CellIdx(Slice, X, Y);
	for (int32 i = 0; i < OreInstanceToCell.Num(); ++i)
	{
		if (OreInstanceToCell[i] == TargetIdx)
		{
			FTransform Xf;
			if (OreBlockISM->GetInstanceTransform(i, Xf, false))
			{
				return Xf.GetScale3D().X;
			}
		}
	}
	return 0.f;
}

int32 AVoxelMineGrid::GetCellStateAt(int32 Slice, int32 X, int32 Y) const
{
	const int32 Idx = CellIdx(Slice, X, Y);
	return CellStates.IsValidIndex(Idx) ? static_cast<int32>(CellStates[Idx]) : -1;
}

int32 AVoxelMineGrid::GetCarveOpCount() const
{
	return HasAuthority() ? ServerCarveOpCount : AppliedCarveOpCount;
}

void AVoxelMineGrid::IndexToCoords(int32 Idx, int32& OutSlice, int32& OutX, int32& OutY) const
{
	const int32 LayerArea = GridXY * GridXY;
	OutSlice = Idx / LayerArea;
	const int32 Rem = Idx % LayerArea;
	OutY = Rem / GridXY;
	OutX = Rem % GridXY;
}

FVector AVoxelMineGrid::CellLocalCenter(int32 Slice, int32 X, int32 Y) const
{
	const float LX = static_cast<float>(X - CenterIdx) * BlockSizeCm;
	const float LY = static_cast<float>(Y - CenterIdx) * BlockSizeCm;
	const float LZ = -(static_cast<float>(Slice) * BlockSizeCm) - (BlockSizeCm * 0.5f);
	return FVector(LX, LY, LZ);
}

FVector AVoxelMineGrid::VoxelLocalPos(int32 ix, int32 iy, int32 iz) const
{
	const float HalfWidth = (static_cast<float>(GridXY) * 0.5f) * BlockSizeCm; // 4.5 * 260 = 1170cm
	const float Step = VoxelStepCm();
	return FVector(-HalfWidth + static_cast<float>(ix) * Step,
	               -HalfWidth + static_cast<float>(iy) * Step,
	               -static_cast<float>(iz) * Step);
}

bool AVoxelMineGrid::IsCellDiggable(int32 Slice, int32 X, int32 Y) const
{
	if (Slice < 0 || Slice >= NumSlices || X < 0 || X >= GridXY || Y < 0 || Y >= GridXY)
	{
		return false;
	}
	return IsMineLayerSlice(Slice) && !IsShaftCell(X, Y);
}

bool AVoxelMineGrid::IsShaftVoxel(int32 ix, int32 iy) const
{
	const int32 First = CenterIdx * SubPerBlock;
	const int32 Last = First + SubPerBlock;
	return ix >= First && ix <= Last && iy >= First && iy <= Last;
}

bool AVoxelMineGrid::HasAdjacentSupport(int32 Slice, int32 X, int32 Y) const
{
	if (X == CenterIdx && Y == CenterIdx)
	{
		return true;
	}

	const int32 DX[4] = { 1, -1, 0, 0 };
	const int32 DY[4] = { 0, 0, 1, -1 };
	for (int32 i = 0; i < 4; ++i)
	{
		const int32 NX = X + DX[i];
		const int32 NY = Y + DY[i];
		if (NX >= 0 && NX < GridXY && NY >= 0 && NY < GridXY)
		{
			const int32 NIdx = CellIdx(Slice, NX, NY);
			if (CellStates.IsValidIndex(NIdx) && CellStates[NIdx] == static_cast<uint8>(EVoxelCellState::DugSupported))
			{
				return true;
			}
		}
	}
	return false;
}

void AVoxelMineGrid::InitializeGridData()
{
	CellStates.SetNum(TotalCells);
	CellTimberCount.SetNumZeroed(TotalCells);
	CellIsOre.SetNum(TotalCells);
	CellHealth.SetNum(TotalCells);

	FRandomStream Rng(4277);
	for (int32 s = 0; s < NumSlices; ++s)
	{
		const float OreChance = (s == 1) ? 0.14f : (s == 3) ? 0.30f : (s == 5) ? 0.48f : 0.08f;

		for (int32 y = 0; y < GridXY; ++y)
		{
			for (int32 x = 0; x < GridXY; ++x)
			{
				const int32 Idx = CellIdx(s, x, y);
				const bool bCenter = IsShaftCell(x, y);
				if (bStartEmptyHollow)
				{
					const bool bOpen = bCenter || IsMineLayerSlice(s);
					CellStates[Idx] = static_cast<uint8>(bOpen ? EVoxelCellState::DugSupported : EVoxelCellState::Solid);
					CellIsOre[Idx] = 0;
					CellHealth[Idx] = 5;
				}
				else
				{
					// G-38: the elevator's column is open to the bottom from the start
					CellStates[Idx] = static_cast<uint8>(bCenter ? EVoxelCellState::DugSupported : EVoxelCellState::Solid);
					CellTimberCount[Idx] = bCenter ? static_cast<uint8>(PiecesPerCell) : 0;
					const bool bIsOre = (!bCenter && IsMineLayerSlice(s) && Rng.FRand() < OreChance);
					CellIsOre[Idx] = bIsOre ? 1 : 0;
					CellHealth[Idx] = bIsOre ? 5 : 1;
				}
			}
		}
	}
}

void AVoxelMineGrid::InitializeDensityField()
{
	const int32 TotalVoxels = DensNX * DensNY * DensNZ;
	DensityField.SetNum(TotalVoxels);

	for (int32 iz = 0; iz < DensNZ; ++iz)
	{
		for (int32 iy = 0; iy < DensNY; ++iy)
		{
			for (int32 ix = 0; ix < DensNX; ++ix)
			{
				const int32 DIdx = DensIdx(ix, iy, iz);
				if (IsShaftVoxel(ix, iy))
				{
					// G-38: open from the hall to the bottom. The weak value on the edge puts the soil wall about 10 cm
					// outside the cage (a full -1 would leave a gap of 30 cm around it).
					const int32 First = CenterIdx * SubPerBlock;
					const int32 Last = First + SubPerBlock;
					const bool bEdge = (ix == First || ix == Last || iy == First || iy == Last);
					DensityField[DIdx] = bEdge ? -0.15f : -1.0f;
					continue;
				}
				if (iz == 0)
				{
					DensityField[DIdx] = -1.0f;
					continue;
				}

				if (bStartEmptyHollow)
				{
					const int32 sz = FMath::Clamp(iz / SubPerBlock, 0, NumSlices - 1);
					DensityField[DIdx] = IsMineLayerSlice(sz) ? -1.0f : 1.0f;
					continue;
				}

				if (ix == 0 || ix == DensNX - 1 || iy == 0 || iy == DensNY - 1 || iz == DensNZ - 1)
				{
					DensityField[DIdx] = 1.0f;
				}
				else
				{
					const float NoiseVal = OrganicNoise3(static_cast<float>(ix), static_cast<float>(iy), static_cast<float>(iz));
					DensityField[DIdx] = 0.85f + NoiseVal * 0.25f;
				}
			}
		}
	}
}

void AVoxelMineGrid::CreateSoilChunkComponents()
{
	for (UProceduralMeshComponent* Existing : SoilChunks)
	{
		if (Existing)
		{
			Existing->DestroyComponent();
		}
	}
	SoilChunks.Reset();

	// 3x3 chunks for each of the 3 mine floors + one for the shaft's walls between the floors
	for (int32 i = 0; i <= NumFloorChunks; ++i)
	{
		const FName CompName(*FString::Printf(TEXT("SoilChunk_%d"), i));
		UProceduralMeshComponent* PMC = NewObject<UProceduralMeshComponent>(this, CompName);
		PMC->SetupAttachment(RootScene);
		PMC->bUseComplexAsSimpleCollision = true;
		// F4-02: cook the collision off the game thread; the old collision stays until the new one is ready
		PMC->bUseAsyncCooking = true;
		PMC->SetCollisionProfileName(TEXT("BlockAll"));
		if (SoilMaterial)
		{
			PMC->SetMaterial(0, SoilMaterial);
		}
		PMC->RegisterComponent();
		SoilChunks.Add(PMC);
	}
}

void AVoxelMineGrid::RebuildAllSoilChunks()
{
	for (int32 i = 0; i < SoilChunks.Num(); ++i)
	{
		RebuildSoilChunk(i);
	}
}

void AVoxelMineGrid::RebuildSoilChunk(int32 ChunkIndex)
{
	if (!SoilChunks.IsValidIndex(ChunkIndex) || !SoilChunks[ChunkIndex] || DensityField.Num() != (DensNX * DensNY * DensNZ))
	{
		return;
	}

	UProceduralMeshComponent* PMC = SoilChunks[ChunkIndex];
	TArray<FVector> Vertices;
	TArray<int32> Triangles;
	TArray<FVector> Normals;
	TArray<FVector2D> UVs;
	TArray<FLinearColor> VertexColors;
	TArray<FProcMeshTangent> Tangents;

	const float Step = VoxelStepCm();
	auto SampleD = [this](int32 ix, int32 iy, int32 iz) -> float
	{
		const int32 cx = FMath::Clamp(ix, 0, DensNX - 1);
		const int32 cy = FMath::Clamp(iy, 0, DensNY - 1);
		const int32 cz = FMath::Clamp(iz, 0, DensNZ - 1);
		return DensityField[DensIdx(cx, cy, cz)];
	};

	auto SampleNormal = [&SampleD](int32 ix, int32 iy, int32 iz) -> FVector
	{
		// Gradient points from air (-) into solid (+), so outward surface normal is -Grad!
		const float GX = SampleD(ix + 1, iy, iz) - SampleD(ix - 1, iy, iz);
		const float GY = SampleD(ix, iy + 1, iz) - SampleD(ix, iy - 1, iz);
		const float GZ = SampleD(ix, iy, iz + 1) - SampleD(ix, iy, iz - 1);
		FVector N(-GX, -GY, -GZ);
		return N.Normalize() ? N : FVector::UpVector;
	};

	auto AddVoxelCube = [&](int32 ix, int32 iy, int32 iz)
	{
		static const int32 OffX[8] = { 0, 1, 1, 0, 0, 1, 1, 0 };
		static const int32 OffY[8] = { 0, 0, 1, 1, 0, 0, 1, 1 };
		static const int32 OffZ[8] = { 0, 0, 0, 0, 1, 1, 1, 1 };

		FVector P[8];
		FVector GN[8];
		float Val[8];
		bool bHasPos = false;
		bool bHasNeg = false;

		for (int32 c = 0; c < 8; ++c)
		{
			const int32 vx = ix + OffX[c];
			const int32 vy = iy + OffY[c];
			const int32 vz = iz + OffZ[c];
			Val[c] = DensityField[DensIdx(vx, vy, vz)];
			if (Val[c] >= 0.f) bHasPos = true;
			else               bHasNeg = true;
			P[c] = VoxelLocalPos(vx, vy, vz);
			GN[c] = SampleNormal(vx, vy, vz);
		}

		// Quick reject if cube is completely solid or completely empty
		if (!bHasPos || !bHasNeg)
		{
			return;
		}

		// Kuhn 6-tetrahedra decomposition sharing main diagonal 0 -> 6
		static const int32 Tets[6][4] = {
			{ 0, 5, 1, 6 },
			{ 0, 1, 2, 6 },
			{ 0, 2, 3, 6 },
			{ 0, 3, 7, 6 },
			{ 0, 7, 4, 6 },
			{ 0, 4, 5, 6 }
		};

		auto InterpVert = [&](int32 A, int32 B, FVector& OutPos, FVector& OutNorm)
		{
			const float DA = Val[A];
			const float DB = Val[B];
			const float Denom = DB - DA;
			const float T = FMath::IsNearlyZero(Denom) ? 0.5f : FMath::Clamp(-DA / Denom, 0.f, 1.f);
			OutPos = FMath::Lerp(P[A], P[B], T);
			OutNorm = FMath::Lerp(GN[A], GN[B], T).GetSafeNormal();
			if (OutNorm.IsNearlyZero()) { OutNorm = FVector::UpVector; }
		};

		auto EmitTri = [&](const FVector& A, const FVector& B, const FVector& C,
		                   const FVector& NA, const FVector& NB, const FVector& NC)
		{
			FVector FaceCross = FVector::CrossProduct(B - A, C - A);
			if (FaceCross.SizeSquared() < 1e-4f)
			{
				return; // Degenerate sliver
			}
			const FVector AvgN = (NA + NB + NC).GetSafeNormal();
			const bool bFlip = (FVector::DotProduct(FaceCross, AvgN) < 0.f);

			const int32 Base = Vertices.Num();
			Vertices.Add(A); Vertices.Add(bFlip ? C : B); Vertices.Add(bFlip ? B : C);
			Normals.Add(NA); Normals.Add(bFlip ? NC : NB); Normals.Add(bFlip ? NB : NC);

			// Triplanar-style UVs so volcanic dirt texture maps cleanly on walls, floor, and ceiling!
			auto MakeUV = [](const FVector& V, const FVector& N) -> FVector2D
			{
				const FVector AN(FMath::Abs(N.X), FMath::Abs(N.Y), FMath::Abs(N.Z));
				if (AN.Z >= AN.X && AN.Z >= AN.Y) return FVector2D(V.X, V.Y) / 220.f;
				if (AN.X >= AN.Y)                 return FVector2D(V.Y, V.Z) / 220.f;
				return FVector2D(V.X, V.Z) / 220.f;
			};

			UVs.Add(MakeUV(A, NA));
			UVs.Add(MakeUV(bFlip ? C : B, bFlip ? NC : NB));
			UVs.Add(MakeUV(bFlip ? B : C, bFlip ? NB : NC));

			VertexColors.Add(FLinearColor::White);
			VertexColors.Add(FLinearColor::White);
			VertexColors.Add(FLinearColor::White);

			Triangles.Add(Base);
			Triangles.Add(Base + 1);
			Triangles.Add(Base + 2);
		};

		for (int32 t = 0; t < 6; ++t)
		{
			int32 In[4], Out[4];
			int32 InCnt = 0, OutCnt = 0;
			for (int32 k = 0; k < 4; ++k)
			{
				const int32 ci = Tets[t][k];
				if (Val[ci] >= 0.f) In[InCnt++] = ci;
				else                Out[OutCnt++] = ci;
			}

			if (InCnt == 0 || OutCnt == 0)
			{
				continue;
			}

			if (InCnt == 1 && OutCnt == 3)
			{
				FVector V0, V1, V2, N0, N1, N2;
				InterpVert(In[0], Out[0], V0, N0);
				InterpVert(In[0], Out[1], V1, N1);
				InterpVert(In[0], Out[2], V2, N2);
				EmitTri(V0, V1, V2, N0, N1, N2);
			}
			else if (InCnt == 3 && OutCnt == 1)
			{
				FVector V0, V1, V2, N0, N1, N2;
				InterpVert(Out[0], In[0], V0, N0);
				InterpVert(Out[0], In[1], V1, N1);
				InterpVert(Out[0], In[2], V2, N2);
				EmitTri(V0, V1, V2, N0, N1, N2);
			}
			else if (InCnt == 2 && OutCnt == 2)
			{
				FVector V0, V1, V2, V3, N0, N1, N2, N3;
				InterpVert(In[0], Out[0], V0, N0);
				InterpVert(In[0], Out[1], V1, N1);
				InterpVert(In[1], Out[1], V2, N2);
				InterpVert(In[1], Out[0], V3, N3);
				EmitTri(V0, V1, V2, N0, N1, N2);
				EmitTri(V0, V2, V3, N0, N2, N3);
			}
		}
	};

	if (ChunkIndex < NumFloorChunks)
	{
		const int32 LayerIdx = ChunkIndex / 9; // 0, 1, 2
		const int32 Slice = 1 + LayerIdx * 2;  // 1, 3, 5
		const int32 Sub = ChunkIndex % 9;
		const int32 CX = Sub % NumChunksXY;
		const int32 CY = Sub / NumChunksXY;

		const int32 XStart = CX * ChunkCellsXY * SubPerBlock;
		const int32 XEnd   = XStart + ChunkCellsXY * SubPerBlock;
		const int32 YStart = CY * ChunkCellsXY * SubPerBlock;
		const int32 YEnd   = YStart + ChunkCellsXY * SubPerBlock;
		const int32 ZStart = Slice * SubPerBlock;
		const int32 ZEnd   = ZStart + SubPerBlock;

		for (int32 iz = ZStart; iz < ZEnd; ++iz)
		{
			for (int32 iy = YStart; iy < YEnd; ++iy)
			{
				for (int32 ix = XStart; ix < XEnd; ++ix)
				{
					AddVoxelCube(ix, iy, iz);
				}
			}
		}
	}
	else
	{
		// G-38: the shaft is open, so only its soil wall is left to draw where it passes the rock between the floors
		const int32 First = CenterIdx * SubPerBlock - 1;
		const int32 Last = First + SubPerBlock + 1;
		for (int32 Slice : { 0, 2, 4 })
		{
			for (int32 iz = Slice * SubPerBlock; iz < (Slice + 1) * SubPerBlock; ++iz)
			{
				for (int32 iy = First; iy <= Last; ++iy)
				{
					for (int32 ix = First; ix <= Last; ++ix)
					{
						AddVoxelCube(ix, iy, iz);
					}
				}
			}
		}
	}

	if (Vertices.Num() > 0 && Triangles.Num() > 0)
	{
		PMC->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UVs, VertexColors, Tangents, true);
		if (SoilMaterial)
		{
			PMC->SetMaterial(0, SoilMaterial);
		}
		PMC->SetVisibility(true);
		PMC->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	else
	{
		PMC->ClearAllMeshSections();
		PMC->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
}

void AVoxelMineGrid::RebuildChunksOverlappingLocalBounds(const FVector& LocalMin, const FVector& LocalMax)
{
	const float HalfWidth = (static_cast<float>(GridXY) * 0.5f) * BlockSizeCm;
	const float ChunkSpan = static_cast<float>(ChunkCellsXY) * BlockSizeCm; // 780cm

	for (int32 ChunkIdx = 0; ChunkIdx < NumFloorChunks; ++ChunkIdx)
	{
		const int32 LayerIdx = ChunkIdx / 9;
		const int32 Slice = 1 + LayerIdx * 2;
		const int32 Sub = ChunkIdx % 9;
		const int32 CX = Sub % NumChunksXY;
		const int32 CY = Sub / NumChunksXY;

		const float CMinX = -HalfWidth + CX * ChunkSpan;
		const float CMaxX = CMinX + ChunkSpan;
		const float CMinY = -HalfWidth + CY * ChunkSpan;
		const float CMaxY = CMinY + ChunkSpan;
		const float CMaxZ = -static_cast<float>(Slice) * BlockSizeCm;
		const float CMinZ = CMaxZ - BlockSizeCm;

		const bool bOverlaps = !(LocalMax.X < CMinX || LocalMin.X > CMaxX ||
		                         LocalMax.Y < CMinY || LocalMin.Y > CMaxY ||
		                         LocalMax.Z < CMinZ || LocalMin.Z > CMaxZ);
		if (bOverlaps)
		{
			RebuildSoilChunk(ChunkIdx);
		}
	}

	// The shaft's walls between the floors
	const float WallHalf = BlockSizeCm * 0.5f + VoxelStepCm();
	if (LocalMax.X >= -WallHalf && LocalMin.X <= WallHalf && LocalMax.Y >= -WallHalf && LocalMin.Y <= WallHalf)
	{
		RebuildSoilChunk(NumFloorChunks);
	}
}

void AVoxelMineGrid::ApplyCarveSphereLocal(const FVoxelCarveOp& Op, bool bRebuildChunks)
{
	const FVector LocalCenter = Op.LocalCenter;
	const float RadiusCm = Op.RadiusCm;
	const bool bRefill = Op.bRefill;
	if (DensityField.Num() != (DensNX * DensNY * DensNZ))
	{
		return;
	}

	const float HalfWidth = (static_cast<float>(GridXY) * 0.5f) * BlockSizeCm;
	const float Step = VoxelStepCm();

	const int32 IXMin = FMath::Clamp(FMath::FloorToInt((LocalCenter.X - RadiusCm + HalfWidth) / Step), 1, DensNX - 2);
	const int32 IXMax = FMath::Clamp(FMath::CeilToInt((LocalCenter.X + RadiusCm + HalfWidth) / Step),  1, DensNX - 2);
	const int32 IYMin = FMath::Clamp(FMath::FloorToInt((LocalCenter.Y - RadiusCm + HalfWidth) / Step), 1, DensNY - 2);
	const int32 IYMax = FMath::Clamp(FMath::CeilToInt((LocalCenter.Y + RadiusCm + HalfWidth) / Step),  1, DensNY - 2);
	const int32 IZMin = FMath::Clamp(FMath::FloorToInt((-LocalCenter.Z - RadiusCm) / Step),             1, DensNZ - 2);
	const int32 IZMax = FMath::Clamp(FMath::CeilToInt((-LocalCenter.Z + RadiusCm) / Step),              1, DensNZ - 2);

	// F4-01: the lock comes from the server inside the op; no machine decides it on its own
	const int32 LockFromIz = Op.LockFromSlice > 0 ? static_cast<int32>(Op.LockFromSlice) * SubPerBlock : MAX_int32;

	for (int32 iz = IZMin; iz <= IZMax; ++iz)
	{
		if (iz >= LockFromIz)
		{
			continue;
		}
		for (int32 iy = IYMin; iy <= IYMax; ++iy)
		{
			for (int32 ix = IXMin; ix <= IXMax; ++ix)
			{
				if (IsShaftVoxel(ix, iy))
				{
					continue; // the elevator's column stays as it is, also when a cave-in refills the soil beside it
				}
				const FVector VPos = VoxelLocalPos(ix, iy, iz);
				const float Dist = FVector::Dist(VPos, LocalCenter);
				if (Dist > RadiusCm)
				{
					continue;
				}

				const float Strength = FMath::Clamp(1.f - (Dist / FMath::Max(1.f, RadiusCm)), 0.f, 1.f);
				float& D = DensityField[DensIdx(ix, iy, iz)];
				if (!bRefill)
				{
					D = FMath::Max(-1.0f, D - Strength * 1.45f);
				}
				else
				{
					D = FMath::Min(1.0f, D + Strength * 2.2f);
				}
			}
		}
	}

	if (bRebuildChunks)
	{
		const FVector Pad(RadiusCm + Step * 1.5f);
		RebuildChunksOverlappingLocalBounds(LocalCenter - Pad, LocalCenter + Pad);
	}
}

void AVoxelMineGrid::QueueCarveSphere(const FVector& LocalCenter, float RadiusCm, bool bRefill)
{
	if (!HasAuthority())
	{
		return;
	}

	FVoxelCarveOp Op;
	// Rounded the way FVector_NetQuantize sends it, so the server carves exactly what clients replay
	Op.LocalCenter = FVector(FMath::RoundToFloat(LocalCenter.X), FMath::RoundToFloat(LocalCenter.Y), FMath::RoundToFloat(LocalCenter.Z));
	Op.RadiusCm = RadiusCm;
	Op.bRefill = bRefill;
	Op.LockFromSlice = bRefill ? 0 : (!IsLayerCompleted(1) ? 2 : (!IsLayerCompleted(2) ? 4 : 0));

	// Apply the density immediately on the server so cell-breach evaluation in the same frame reads it;
	// the mesh of all of this frame's carves is rebuilt once, next frame (F4-02).
	ApplyCarveSphereLocal(Op, false);
	const FVector Pad(Op.RadiusCm + VoxelStepCm() * 1.5f);
	MarkChunksDirty(FBox(FVector(Op.LocalCenter) - Pad, FVector(Op.LocalCenter) + Pad));
	AppendCarveOp(Op);
}

float AVoxelMineGrid::ComputeCellExcavatedFraction(int32 Slice, int32 X, int32 Y) const
{
	if (DensityField.Num() != (DensNX * DensNY * DensNZ))
	{
		return 0.f;
	}

	const int32 XStart = X * SubPerBlock;
	const int32 YStart = Y * SubPerBlock;
	const int32 ZStart = Slice * SubPerBlock;

	int32 TotalPts = 0;
	int32 AirPts = 0;
	for (int32 dz = 0; dz <= SubPerBlock; ++dz)
	{
		for (int32 dy = 0; dy <= SubPerBlock; ++dy)
		{
			for (int32 dx = 0; dx <= SubPerBlock; ++dx)
			{
				++TotalPts;
				if (DensityField[DensIdx(XStart + dx, YStart + dy, ZStart + dz)] < 0.f)
				{
					++AirPts;
				}
			}
		}
	}
	return TotalPts > 0 ? (static_cast<float>(AirPts) / static_cast<float>(TotalPts)) : 0.f;
}

float AVoxelMineGrid::ComputeCellCoreExcavatedFraction(int32 Slice, int32 X, int32 Y) const
{
	if (DensityField.Num() != (DensNX * DensNY * DensNZ))
	{
		return 0.f;
	}

	const int32 XStart = X * SubPerBlock;
	const int32 YStart = Y * SubPerBlock;
	const int32 ZStart = Slice * SubPerBlock;

	int32 CoreTotal = 0;
	int32 CoreAir = 0;
	for (int32 dz = 1; dz <= SubPerBlock - 1; ++dz)
	{
		for (int32 dy = 1; dy <= SubPerBlock - 1; ++dy)
		{
			for (int32 dx = 1; dx <= SubPerBlock - 1; ++dx)
			{
				++CoreTotal;
				if (DensityField[DensIdx(XStart + dx, YStart + dy, ZStart + dz)] < 0.f)
				{
					++CoreAir;
				}
			}
		}
	}
	return CoreTotal > 0 ? (static_cast<float>(CoreAir) / static_cast<float>(CoreTotal)) : 0.f;
}

void AVoxelMineGrid::BuildBedrockShell()
{
	if (!BedrockWallISM)
	{
		return;
	}
	BedrockWallISM->ClearInstances();

	// G-38: the blocks bulge past their 260 cm cell, so the ones around the shaft stand back until their face clears the
	// elevator's column (the cage is 253 cm wide)
	const FBox BlockBox = BedrockWallISM->GetStaticMesh() ? BedrockWallISM->GetStaticMesh()->GetBoundingBox() : FBox(FVector(-130.f), FVector(130.f));
	auto KeepShaftClear = [this, &BlockBox](FTransform Xform, int32 X, int32 Y) -> FTransform
	{
		const int32 DX = X - CenterIdx;
		const int32 DY = Y - CenterIdx;
		if (FMath::Abs(DX) > 1 || FMath::Abs(DY) > 1)
		{
			return Xform;
		}
		constexpr float ClearHalf = 133.f;
		const FBox Placed = BlockBox.TransformBy(Xform);
		FVector Push = FVector::ZeroVector;
		if (DX != 0) { Push.X = DX > 0 ? FMath::Max(0.f, ClearHalf - Placed.Min.X) : FMath::Min(0.f, -ClearHalf - Placed.Max.X); }
		if (DY != 0) { Push.Y = DY > 0 ? FMath::Max(0.f, ClearHalf - Placed.Min.Y) : FMath::Min(0.f, -ClearHalf - Placed.Max.Y); }
		Xform.AddToTranslation(Push);
		return Xform;
	};

	auto OrganicRockXform = [this](int32 Slice, int32 X, int32 Y) -> FTransform
	{
		const uint32 Hash = static_cast<uint32>((Slice + 7) * 73856093u ^ (X + 19) * 19349663u ^ (Y + 31) * 83492791u);
		const float Yaw = static_cast<float>((Hash % 4u) * 90u);
		const float Roll = ((Hash >> 2u) & 1u) ? 180.f : 0.f;
		const float SclXY = 1.0f + static_cast<float>((Hash >> 4u) % 5u) * 0.01f;
		return FTransform(FRotator(0.f, Yaw, Roll), CellLocalCenter(Slice, X, Y), FVector(SclXY, SclXY, 1.0f));
	};

	// 1) Solid bedrock floor underneath Layer 3 (Slice 6)
	for (int32 y = 0; y < GridXY; ++y)
	{
		for (int32 x = 0; x < GridXY; ++x)
		{
			FTransform Xform = OrganicRockXform(NumSlices, x, y);
			if (IsShaftCell(x, y))
			{
				Xform.AddToTranslation(FVector(0.f, 0.f, -30.f)); // its bulge would stick into the cage at the lowest stop
			}
			BedrockWallISM->AddInstance(Xform);
		}
	}

	// 2) Solid outer perimeter walls framing the 9x9 mine layers (Slices 1, 3, 5)
	for (int32 s : { 1, 3, 5 })
	{
		for (int32 i = -1; i <= GridXY; ++i)
		{
			BedrockWallISM->AddInstance(OrganicRockXform(s, i, -1));
			BedrockWallISM->AddInstance(OrganicRockXform(s, i, GridXY));
		}
		for (int32 j = 0; j < GridXY; ++j)
		{
			BedrockWallISM->AddInstance(OrganicRockXform(s, -1, j));
			BedrockWallISM->AddInstance(OrganicRockXform(s, GridXY, j));
		}
	}

	// 3) Solid separator slabs between layers (Slices 0, 2, 4, excluding center shaft 4,4)
	for (int32 s : { 0, 2, 4 })
	{
		for (int32 y = 0; y < GridXY; ++y)
		{
			for (int32 x = 0; x < GridXY; ++x)
			{
				if (x == CenterIdx && y == CenterIdx)
				{
					continue;
				}
				BedrockWallISM->AddInstance(KeepShaftClear(OrganicRockXform(s, x, y), x, y));
			}
		}
	}
}

void AVoxelMineGrid::OnRep_CellStates()
{
	// F4-02: cell states only drive the shoring frames and barriers. The soil mesh comes from the carve history
	// (each replayed carve rebuilds just the chunks it touches), so nothing here rebuilds soil.
	RebuildVisualInstances();
	RefreshShaftBarriers();
}

void AVoxelMineGrid::OnRep_CellHealth()
{
	RebuildOreInstances();
}

void AVoxelMineGrid::RebuildOreInstances()
{
	if (!OreBlockISM || CellStates.Num() != TotalCells || CellIsOre.Num() != TotalCells)
	{
		return;
	}

	OreBlockISM->ClearInstances();
	OreInstanceToCell.Reset();

	TArray<FTransform> OreX;
	for (int32 Idx = 0; Idx < TotalCells; ++Idx)
	{
		int32 s, x, y;
		IndexToCoords(Idx, s, x, y);
		if (static_cast<EVoxelCellState>(CellStates[Idx]) == EVoxelCellState::Solid &&
			CellIsOre[Idx] != 0 && IsCellDiggable(s, x, y))
		{
			const FVector Center = CellLocalCenter(s, x, y);
			const uint32 Hash = static_cast<uint32>((s + 7) * 73856093u ^ (x + 19) * 19349663u ^ (y + 31) * 83492791u);
			const float Yaw = static_cast<float>(Hash % 360u);
			const float HpRatio = CellHealth.IsValidIndex(Idx) ? FMath::Clamp(static_cast<float>(CellHealth[Idx]) / 5.f, 0.f, 1.0f) : 1.0f;
			const FTransform RockXform(FRotator(0.f, Yaw, 0.f), Center - FVector(0.f, 0.f, 118.f), FVector(FMath::Lerp(0.55f, 1.15f, HpRatio)));
			OreX.Add(RockXform);
			OreInstanceToCell.Add(Idx);
		}
	}
	if (OreX.Num() > 0)
	{
		OreBlockISM->AddInstances(OreX, false, false, false);
	}
}

void AVoxelMineGrid::MarkChunksDirty(const FBox& LocalBounds)
{
	if (!LocalBounds.IsValid)
	{
		return;
	}
	PendingChunkBounds += LocalBounds;
	if (bChunkFlushScheduled)
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		bChunkFlushScheduled = true;
		World->GetTimerManager().SetTimerForNextTick(this, &AVoxelMineGrid::FlushDirtyChunks);
	}
	else
	{
		FlushDirtyChunks();
	}
}

void AVoxelMineGrid::FlushDirtyChunks()
{
	bChunkFlushScheduled = false;
	if (PendingChunkBounds.IsValid)
	{
		const FBox Bounds = PendingChunkBounds;
		PendingChunkBounds = FBox(ForceInit);
		RebuildChunksOverlappingLocalBounds(Bounds.Min, Bounds.Max);
	}
}

int32 AVoxelMineGrid::CountCompletedCellsInLayer(int32 LayerNum) const
{
	const int32 TargetSlice = (LayerNum == 1) ? 1 : (LayerNum == 2) ? 3 : -1;
	if (TargetSlice < 0 || CellStates.Num() != TotalCells)
	{
		return GridXY * GridXY;
	}

	int32 Done = 0;
	for (int32 y = 0; y < GridXY; ++y)
	{
		for (int32 x = 0; x < GridXY; ++x)
		{
			const int32 Idx = CellIdx(TargetSlice, x, y);
			if (CellStates.IsValidIndex(Idx) && CellStates[Idx] == static_cast<uint8>(EVoxelCellState::DugSupported))
			{
				++Done;
			}
		}
	}
	return Done;
}

int32 AVoxelMineGrid::GetRequiredCellsForLayer(int32 LayerNum) const
{
	if (MineCostsTable)
	{
		TArray<FMineCostRow*> Rows;
		MineCostsTable->GetAllRows<FMineCostRow>(TEXT("GetRequiredCellsForLayer"), Rows);
		for (const FMineCostRow* Row : Rows)
		{
			if (Row && Row->LayerNum == LayerNum)
			{
				return FMath::Clamp(Row->CellsRequiredToUnlockNext, 1, GridXY * GridXY);
			}
		}
	}
	return (LayerNum == 1) ? 12 : (LayerNum == 2) ? 16 : 20;
}

void AVoxelMineGrid::GetCellShoringCostsForLayer(int32 LayerNum, int32& OutWood, int32& OutMetal, int32& OutTallow) const
{
	if (MineCostsTable)
	{
		TArray<FMineCostRow*> Rows;
		MineCostsTable->GetAllRows<FMineCostRow>(TEXT("GetCellShoringCostsForLayer"), Rows);
		for (const FMineCostRow* Row : Rows)
		{
			if (Row && Row->LayerNum == LayerNum)
			{
				OutWood = FMath::Clamp(Row->WoodPerCell, 1, WoodPiecesPerCell);
				OutMetal = FMath::Clamp(Row->MetalPerCell, 0, MetalPiecesPerCell);
				OutTallow = FMath::Clamp(Row->TallowPerCell, 0, TallowPiecesPerCell);
				return;
			}
		}
	}
	OutWood = 4;
	OutMetal = (LayerNum <= 1) ? 1 : 2;
	OutTallow = 1;
}

bool AVoxelMineGrid::IsLayerCompleted(int32 LayerNum) const
{
	return bStartEmptyHollow || CountCompletedCellsInLayer(LayerNum) >= GetRequiredCellsForLayer(LayerNum);
}

void AVoxelMineGrid::RefreshShaftBarriers()
{
	auto UpdateBarrierPair = [](UStaticMeshComponent* Mesh, UTextRenderComponent* Text, int32 LayerNum, int32 DoneCount, int32 ReqCount, bool bLocked, bool bShowText)
	{
		if (Mesh)
		{
			Mesh->SetVisibility(bLocked);
			Mesh->SetCollisionEnabled(bLocked ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		}
		if (Text)
		{
			Text->SetVisibility(bLocked && bShowText);
			Text->SetText(FText::FromString(FString::Printf(TEXT("GIRILMEZ\n-%d. KAT: %d / %d"), LayerNum, DoneCount, ReqCount)));
		}
	};

	const int32 Done1 = CountCompletedCellsInLayer(1);
	const int32 Req1 = GetRequiredCellsForLayer(1);
	const bool bLocked1 = !IsLayerCompleted(1);
	UpdateBarrierPair(ShaftBarrierLayer1Mesh.Get(), ShaftBarrierLayer1Text.Get(), 1, Done1, Req1, bLocked1, true);

	const int32 Done2 = CountCompletedCellsInLayer(2);
	const int32 Req2 = GetRequiredCellsForLayer(2);
	const bool bLocked2 = !IsLayerCompleted(2);
	UpdateBarrierPair(ShaftBarrierLayer2Mesh.Get(), ShaftBarrierLayer2Text.Get(), 2, Done2, Req2, bLocked2, !bLocked1); // one text at a time: both are seen down the open shaft
}

void AVoxelMineGrid::RebuildVisualInstances()
{
	if (!OreBlockISM || !TimberSupportISM || !TimberBeamISM || !TimberMetalISM || !GhostSupportISM || !GhostBeamISM || !GhostMetalISM)
	{
		return;
	}

	if (DirtBlockISM) { DirtBlockISM->ClearInstances(); }
	OreBlockISM->ClearInstances();
	TimberSupportISM->ClearInstances();
	TimberBeamISM->ClearInstances();
	TimberMetalISM->ClearInstances();
	if (TimberLampISM) { TimberLampISM->ClearInstances(); }
	GhostSupportISM->ClearInstances();
	GhostBeamISM->ClearInstances();
	GhostMetalISM->ClearInstances();
	if (GhostLampISM) { GhostLampISM->ClearInstances(); }

	OreInstanceToCell.Reset();
	GhostInstanceToCell.Reset();

	// F4-02: transforms are gathered first and added with one call per component (one render/physics update each)
	TArray<FTransform> OreX, PostX, BeamX, MetalX, LampX, GPostX, GBeamX, GMetalX, GLampX;

	if (CellStates.Num() != TotalCells || CellIsOre.Num() != TotalCells)
	{
		return;
	}

	static const FVector PostOffsets[4] = {
		FVector(-94.f, -94.f, -12.f),
		FVector( 94.f, -94.f, -12.f),
		FVector(-94.f,  94.f, -12.f),
		FVector( 94.f,  94.f, -12.f)
	};
	static const FVector BeamOffsets[4] = {
		FVector(  0.f, -94.f,  94.f),
		FVector(  0.f,  94.f,  94.f),
		FVector(-94.f,   0.f,  94.f),
		FVector( 94.f,   0.f,  94.f)
	};
	static const float BeamYaws[4] = { 0.f, 0.f, 90.f, 90.f };
	static const FVector MetalOffsets[4] = {
		FVector(-60.f, -94.f,  58.f),
		FVector( 60.f, -94.f,  58.f),
		FVector(-60.f,  94.f,  58.f),
		FVector( 60.f,  94.f,  58.f)
	};
	static const float MetalYaws[4] = { 0.f, 180.f, 0.f, 180.f };

	for (int32 Idx = 0; Idx < TotalCells; ++Idx)
	{
		int32 s, x, y;
		IndexToCoords(Idx, s, x, y);
		const FVector Center = CellLocalCenter(s, x, y);
		const EVoxelCellState State = static_cast<EVoxelCellState>(CellStates[Idx]);

		if (State == EVoxelCellState::Solid)
		{
			if (CellIsOre[Idx] != 0 && IsCellDiggable(s, x, y))
			{
				const uint32 Hash = static_cast<uint32>((s + 7) * 73856093u ^ (x + 19) * 19349663u ^ (y + 31) * 83492791u);
				const float Yaw = static_cast<float>(Hash % 360u);
				const float HpRatio = CellHealth.IsValidIndex(Idx) ? FMath::Clamp(static_cast<float>(CellHealth[Idx]) / 5.f, 0.f, 1.0f) : 1.0f;
				const FTransform RockXform(FRotator(0.f, Yaw, 0.f), Center - FVector(0.f, 0.f, 118.f), FVector(FMath::Lerp(0.55f, 1.15f, HpRatio)));
				OreX.Add(RockXform);
				OreInstanceToCell.Add(Idx);
			}
		}
		else if (IsShaftCell(x, y))
		{
			// G-38: the shaft's frame stands in its wall, just outside the cage (half width 127 cm): a post in every corner,
			// a ring of beams at every cell and two lanterns on each floor
			if (s > 0)
			{
				const float Edge = 142.f;
				for (int32 p = 0; p < 4; ++p)
				{
					PostX.Add(FTransform(FRotator::ZeroRotator, Center + FVector((p & 1) ? Edge : -Edge, (p & 2) ? Edge : -Edge, 0.f), FVector(1.f, 1.f, 1.25f)));
				}
				for (int32 b = 0; b < 4; ++b)
				{
					BeamX.Add(FTransform(FRotator(0.f, BeamYaws[b], 0.f), Center + BeamOffsets[b].GetSignVector() * FVector(b >= 2 ? Edge : 0.f, b < 2 ? Edge : 0.f, 118.f), FVector(1.27f, 1.f, 1.f)));
				}
				if (IsMineLayerSlice(s))
				{
					LampX.Add(FTransform(FRotator::ZeroRotator, Center + FVector(0.f, -Edge, 108.f), FVector::OneVector));
					LampX.Add(FTransform(FRotator::ZeroRotator, Center + FVector(0.f, Edge, 108.f), FVector::OneVector));
				}
			}
		}
		else if (State == EVoxelCellState::DugSupported)
		{
			if (!bStartEmptyHollow)
			{
				for (int32 p = 0; p < 4; ++p)
				{
					PostX.Add(FTransform(FRotator::ZeroRotator, Center + PostOffsets[p], FVector::OneVector));
				}
				for (int32 b = 0; b < 4; ++b)
				{
					BeamX.Add(FTransform(FRotator(0.f, BeamYaws[b], 0.f), Center + BeamOffsets[b], FVector::OneVector));
				}
				for (int32 m = 0; m < 4; ++m)
				{
					MetalX.Add(FTransform(FRotator(0.f, MetalYaws[m], 0.f), Center + MetalOffsets[m], FVector::OneVector));
				}

				const FVector LampOffset(0.f, -86.f, 88.f);
				if (TimberLampISM)
				{
					LampX.Add(FTransform(FRotator::ZeroRotator, Center + LampOffset, FVector::OneVector));
				}
			}
		}
		else if (State == EVoxelCellState::DugUnsupported)
		{
			const int32 BuiltCount = CellTimberCount.IsValidIndex(Idx) ? static_cast<int32>(CellTimberCount[Idx]) : 0;
			GhostInstanceToCell.Add(Idx);

			for (int32 p = 0; p < 4; ++p)
			{
				const FTransform PXform(FRotator::ZeroRotator, Center + PostOffsets[p], FVector::OneVector);
				if (p < BuiltCount) PostX.Add(PXform);
				else                GPostX.Add(PXform);
			}
			for (int32 b = 0; b < 4; ++b)
			{
				const FTransform BXform(FRotator(0.f, BeamYaws[b], 0.f), Center + BeamOffsets[b], FVector::OneVector);
				if ((4 + b) < BuiltCount) BeamX.Add(BXform);
				else                      GBeamX.Add(BXform);
			}
			for (int32 m = 0; m < 4; ++m)
			{
				const FTransform MXform(FRotator(0.f, MetalYaws[m], 0.f), Center + MetalOffsets[m], FVector::OneVector);
				if ((8 + m) < BuiltCount) MetalX.Add(MXform);
				else                      GMetalX.Add(MXform);
			}
			const FTransform LXform(FRotator::ZeroRotator, Center + FVector(0.f, -86.f, 88.f), FVector::OneVector);
			if (12 < BuiltCount) { LampX.Add(LXform); }
			else                 { GLampX.Add(LXform); }
		}
	}

	auto AddAll = [](UInstancedStaticMeshComponent* Comp, const TArray<FTransform>& Xforms)
	{
		if (Comp && Xforms.Num() > 0)
		{
			Comp->AddInstances(Xforms, false, false, false);
		}
	};
	AddAll(OreBlockISM, OreX);
	AddAll(TimberSupportISM, PostX);
	AddAll(TimberBeamISM, BeamX);
	AddAll(TimberMetalISM, MetalX);
	AddAll(TimberLampISM, LampX);
	AddAll(GhostSupportISM, GPostX);
	AddAll(GhostBeamISM, GBeamX);
	AddAll(GhostMetalISM, GMetalX);
	AddAll(GhostLampISM, GLampX);

	RefreshShaftBarriers();
}

void AVoxelMineGrid::SyncElevatorDepth()
{
	if (!HasAuthority() || !LinkedElevator)
	{
		return;
	}
	// The shaft is open, but the cage stops above the GIRILMEZ barrier: floor 2 opens when floor 1 is done, 3 after 2
	const int32 OpenFloors = !IsLayerCompleted(1) ? 1 : !IsLayerCompleted(2) ? 2 : 3;
	LinkedElevator->DugDepthCm = FMath::Max(LinkedElevator->DugDepthCm, static_cast<float>(OpenFloors) * 2.f * BlockSizeCm);
	LinkedElevator->UnlockFloor(OpenFloors);
}

void AVoxelMineGrid::HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitInstanceIndex, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || CellStates.Num() != TotalCells)
	{
		return;
	}

	// F5-06: note the dig for the co-op check (server)
	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Miner->GetController(), EWorkJobType::Mining, HitWorldLoc);
	}

	if (HitComp == OreBlockISM && OreInstanceToCell.IsValidIndex(HitInstanceIndex))
	{
		HandleOreBlockHit(Miner, OreInstanceToCell[HitInstanceIndex], HitWorldLoc);
		return;
	}

	if (HitComp == ShaftBarrierLayer1Mesh || HitComp == ShaftBarrierLayer2Mesh)
	{
		const int32 LockedLayer = (HitComp == ShaftBarrierLayer1Mesh) ? 1 : 2;
		const int32 Done = CountCompletedCellsInLayer(LockedLayer);
		Multicast_PlayMineFX(HitWorldLoc, 0);
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("GIRILMEZ! -%d. kat tamamlanmadan alt kata inilmez! (%d / %d)"),
				LockedLayer, Done, GetRequiredCellsForLayer(LockedLayer))), ENotifySeverity::Warning);
		}
		return;
	}

	if (HitComp == BedrockWallISM)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu kaya cok sert (maden siniri)! Yumusak toprak veya cevheri kaz.")), ENotifySeverity::Warning);
		}
		return;
	}

	if (UProceduralMeshComponent* HitPMC = Cast<UProceduralMeshComponent>(HitComp))
	{
		if (SoilChunks.Contains(HitPMC))
		{
			const FVector AimDir = (HitWorldLoc - Miner->GetPawnViewLocation()).GetSafeNormal();
			const FVector LocalHit = GetActorTransform().InverseTransformPosition(HitWorldLoc);
			const FVector LocalDir = GetActorTransform().InverseTransformVectorNoScale(AimDir).GetSafeNormal();
			const FVector LocalCarveCenter = LocalHit + LocalDir * 24.f;

			QueueCarveSphere(LocalCarveCenter, PickaxeCarveRadiusCm, false);
			Multicast_PlayMineFX(HitWorldLoc, 0);
			EvaluateCellsInCarveRadius(Miner, LocalCarveCenter, PickaxeCarveRadiusCm, HitWorldLoc);
		}
	}
}

void AVoxelMineGrid::HandleOreBlockHit(ACH_Prisoner* Miner, int32 Idx, const FVector& HitWorldLoc)
{
	if (!CellStates.IsValidIndex(Idx) || CellStates[Idx] != static_cast<uint8>(EVoxelCellState::Solid))
	{
		return;
	}

	int32 s, x, y;
	IndexToCoords(Idx, s, x, y);
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController());

	if (CellHealth[Idx] > 1)
	{
		CellHealth[Idx] -= 1;
		RebuildOreInstances();
		ForceNetUpdate();
		Multicast_PlayMineFX(HitWorldLoc, 0);
		if (PC)
		{
			const int32 OreHits = 5 - CellHealth[Idx];
			PC->Client_ShowWorkProgress(FText::FromString(FString::Printf(TEXT("CEVHER %d / 5"), OreHits)), OreHits / 5.f);
		}
		return;
	}

	if (!HasAdjacentSupport(s, x, y))
	{
		CellHealth[Idx] = 5;
		RebuildVisualInstances();
		Multicast_PlayMineFX(HitWorldLoc, 3);

		const FVector PushDir = (Miner->GetActorLocation() - HitWorldLoc).GetSafeNormal2D();
		Miner->LaunchCharacter(PushDir * 420.f + FVector(0.f, 0.f, 220.f), true, true);
		Miner->ApplyTaserStun(1.2f);

		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("GOCUK OLDU! Desteksiz bolgeden sonra cevher kirdin! Once [E] ile iskeleti kur!")), ENotifySeverity::Danger);
		}
		return;
	}

	CellStates[Idx] = static_cast<uint8>(EVoxelCellState::DugUnsupported);
	if (CellTimberCount.IsValidIndex(Idx)) { CellTimberCount[Idx] = 0; }
	// Carve out density inside this broken ore cell cleanly
	QueueCarveSphere(CellLocalCenter(s, x, y), 185.f, false);
	RebuildVisualInstances();
	Multicast_PlayMineFX(HitWorldLoc, 1);

	// F4-17: the rock around the ore is stone too (otherwise ore cells next to the shaft leave the day-1 stone quota short)
	GiveMineStone(Miner);

	const int32 LayerNum = (s <= 1) ? 1 : (s <= 3) ? 2 : 3;
	if (GetWorld())
	{
		FInventoryItemData OreDrop;
		bool bContraband = false;
		if (LayerNum == 1)
		{
			OreDrop.ItemId = FName(TEXT("IronOre"));
			OreDrop.DisplayName = FText::FromString(TEXT("Demir Cevheri"));
			OreDrop.Category = EItemCategory::LegalQuota;
			OreDrop.BaseValue = 35;
			OreDrop.Quantity = 2;
		}
		else if (LayerNum == 2)
		{
			OreDrop.ItemId = FName(TEXT("MineRuby"));
			OreDrop.DisplayName = FText::FromString(TEXT("Maden Yakutu Cevheri"));
			OreDrop.Category = EItemCategory::Contraband;
			OreDrop.BaseValue = 210;
			OreDrop.Quantity = 1;
			bContraband = true;
		}
		else
		{
			OreDrop.ItemId = FName(TEXT("VolcanoDiamond"));
			OreDrop.DisplayName = FText::FromString(TEXT("Volkan Elmasi Cevheri"));
			OreDrop.Category = EItemCategory::Contraband;
			OreDrop.BaseValue = 400;
			OreDrop.Quantity = 1;
			bContraband = true;
		}
		// F5-06 co-op (server): legal ore drops one more when someone else digs here too
		FString CoopText;
		if (!bContraband)
		{
			const URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this);
			if (const AController* Partner = Coop ? Coop->FindPartner(Miner->GetController(), EWorkJobType::Mining, Miner->GetActorLocation(),
				URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Mining), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Mining)) : nullptr)
			{
				OreDrop.Quantity += 1;
				CoopText = URYWorkCoopSubsystem::CoopSuffix(1, Partner);
			}
		}

		const FVector DropLoc = GetActorTransform().TransformPosition(CellLocalCenter(s, x, y));
		const FVector TossDir = (Miner->GetActorLocation() - DropLoc).GetSafeNormal2D();
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), DropLoc, FRotator::ZeroRotator, Params))
		{
			Pickup->InitDroppedItem(OreDrop, bContraband, TossDir * 120.f + FVector(0.f, 0.f, 140.f));
		}

		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Cevher kirildi! Yere %s x%d dustu! ([E] ile al; iskelet: 8 Odun + 4 Metal)"), *OreDrop.DisplayName.ToString(), OreDrop.Quantity) + CoopText), ENotifySeverity::Success);
		}
	}
}

void AVoxelMineGrid::GiveMineStone(ACH_Prisoner* Miner) const
{
	UCOMP_PrisonerStash* Stash = Miner ? Miner->GetStashComponent() : nullptr;
	if (!HasAuthority() || !Stash)
	{
		return;
	}

	FInventoryItemData StoneItem;
	StoneItem.ItemId = FName(TEXT("Stone"));
	StoneItem.DisplayName = FText::FromString(TEXT("Tas"));
	StoneItem.Category = EItemCategory::LegalQuota;
	StoneItem.BaseValue = 12;
	StoneItem.QuotaValue = 1;
	StoneItem.Quantity = 3;
	if (WorkDropsTable)
	{
		if (const FWorkDropRow* Row = WorkDropsTable->FindRow<FWorkDropRow>(FName(TEXT("MineStone")), TEXT("GiveMineStone"), false))
		{
			StoneItem.ItemId = Row->ItemId;
			StoneItem.DisplayName = Row->DisplayName;
			StoneItem.Category = Row->Category;
			StoneItem.BaseValue = Row->BaseValue;
			StoneItem.QuotaValue = Row->QuotaValue;
			StoneItem.Quantity = FMath::Max(1, Row->Quantity);
		}
	}
	// F5-06 co-op (server): another prisoner digging this shaft right now -> one more stone, shown on screen
	const URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this);
	const AController* Partner = Coop ? Coop->FindPartner(Miner->GetController(), EWorkJobType::Mining, Miner->GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Mining), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Mining)) : nullptr;
	if (Partner)
	{
		StoneItem.Quantity += 1;
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d %s"), StoneItem.Quantity, *StoneItem.DisplayName.ToString())
				+ URYWorkCoopSubsystem::CoopSuffix(1, Partner)), ENotifySeverity::Success);
		}
	}
	Stash->AddLegalItem(StoneItem);
}

void AVoxelMineGrid::EvaluateCellsInCarveRadius(ACH_Prisoner* Miner, const FVector& LocalCenter, float RadiusCm, const FVector& HitWorldLoc)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController());
	const float HalfWidth = (static_cast<float>(GridXY) * 0.5f) * BlockSizeCm;

	const int32 XMin = FMath::Clamp(FMath::FloorToInt((LocalCenter.X - RadiusCm + HalfWidth) / BlockSizeCm), 0, GridXY - 1);
	const int32 XMax = FMath::Clamp(FMath::FloorToInt((LocalCenter.X + RadiusCm + HalfWidth) / BlockSizeCm), 0, GridXY - 1);
	const int32 YMin = FMath::Clamp(FMath::FloorToInt((LocalCenter.Y - RadiusCm + HalfWidth) / BlockSizeCm), 0, GridXY - 1);
	const int32 YMax = FMath::Clamp(FMath::FloorToInt((LocalCenter.Y + RadiusCm + HalfWidth) / BlockSizeCm), 0, GridXY - 1);
	const int32 SMin = FMath::Clamp(FMath::FloorToInt((-LocalCenter.Z - RadiusCm) / BlockSizeCm),             0, NumSlices - 1);
	const int32 SMax = FMath::Clamp(FMath::FloorToInt((-LocalCenter.Z + RadiusCm) / BlockSizeCm),             0, NumSlices - 1);

	bool bVisualsDirty = false;

	for (int32 s = SMin; s <= SMax; ++s)
	{
		for (int32 y = YMin; y <= YMax; ++y)
		{
			for (int32 x = XMin; x <= XMax; ++x)
			{
				if (!IsCellDiggable(s, x, y))
				{
					continue;
				}
				const int32 Idx = CellIdx(s, x, y);
				if (CellStates[Idx] != static_cast<uint8>(EVoxelCellState::Solid) || CellIsOre[Idx] != 0)
				{
					continue;
				}

				const float CoreFrac = ComputeCellCoreExcavatedFraction(s, x, y);
				const float WholeFrac = ComputeCellExcavatedFraction(s, x, y);
				if (CoreFrac < 0.13f && WholeFrac < 0.25f)
				{
					continue;
				}

				// Cell breached -> IMMEDIATELY show ghost shoring or trigger Cave-In if previous cell lacks support!
				if (!HasAdjacentSupport(s, x, y))
				{
					QueueCarveSphere(CellLocalCenter(s, x, y), 210.f, true);
					Multicast_PlayMineFX(HitWorldLoc, 3);

					const FVector PushDir = (Miner->GetActorLocation() - HitWorldLoc).GetSafeNormal2D();
					Miner->LaunchCharacter(PushDir * 420.f + FVector(0.f, 0.f, 220.f), true, true);
					Miner->ApplyTaserStun(1.2f);

					if (PC)
					{
						PC->Client_ShowStatusMessage(FText::FromString(TEXT("GOCUK OLDU! Desteksiz bloktan sonra ilerledin! Once [E] ile iskeleti kur (8 Odun + 4 Metal)!")), ENotifySeverity::Danger);
					}
					continue;
				}

				CellStates[Idx] = static_cast<uint8>(EVoxelCellState::DugUnsupported);
				if (CellTimberCount.IsValidIndex(Idx))
				{
					CellTimberCount[Idx] = 0;
				}
				bVisualsDirty = true;
				Multicast_PlayMineFX(HitWorldLoc, 1);

				GiveMineStone(Miner);

				if (PC)
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bolum acildi (+Tas)! Ilerlemeden once [E] ile iskeleti kur (8 Odun + 4 Metal)!")), ENotifySeverity::Success);
				}
			}
		}
	}

	if (bVisualsDirty)
	{
		RebuildVisualInstances();
	}
}

int32 AVoxelMineGrid::FindClosestUnsupportedCell(const FVector& WorldLoc, float MaxDistCm) const
{
	int32 BestIdx = INDEX_NONE;
	float BestDistSq = FMath::Square(MaxDistCm);
	for (int32 Cell : GhostInstanceToCell)
	{
		int32 s, x, y;
		IndexToCoords(Cell, s, x, y);
		const FVector CellWorld = GetActorTransform().TransformPosition(CellLocalCenter(s, x, y));
		const float DistSq = FVector::DistSquared(WorldLoc, CellWorld);
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			BestIdx = Cell;
		}
	}
	return BestIdx;
}

void AVoxelMineGrid::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!Prisoner)
	{
		return;
	}

	const int32 TargetCell = FindClosestUnsupportedCell(Prisoner->GetActorLocation(), 340.f);
	if (TargetCell == INDEX_NONE)
	{
		return;
	}

	if (CellTimberCount.Num() != TotalCells)
	{
		CellTimberCount.SetNumZeroed(TotalCells);
	}
	int32 s, x, y;
	IndexToCoords(TargetCell, s, x, y);
	const int32 CellLayerNum = (s <= 1) ? 1 : (s <= 3) ? 2 : 3;
	int32 ReqWood = 4, ReqMetal = 1, ReqTallow = 1;
	GetCellShoringCostsForLayer(CellLayerNum, ReqWood, ReqMetal, ReqTallow);
	const int32 TotalReqPieces = ReqWood + ReqMetal + ReqTallow;

	const int32 CurCount = static_cast<int32>(CellTimberCount[TargetCell]);
	const bool bNeedsTallow = (ReqTallow > 0 && CurCount >= ReqWood + ReqMetal);
	const bool bNeedsMetal = (!bNeedsTallow && ReqMetal > 0 && CurCount >= ReqWood);
	const FName RequiredItemId = bNeedsTallow ? FName(TEXT("Tallow")) : (bNeedsMetal ? FName(TEXT("MetalSupport")) : FName(TEXT("Wood")));

	if (bRequireWoodForSupport)
	{
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		const bool bHasItem = Stash && Stash->TryConsumeItem(false, RequiredItemId, 1);
		if (!bHasItem)
		{
			if (PC)
			{
				const FString Msg = bNeedsTallow
					? TEXT("Maden feneri icin 1 IC YAGI lazim!")
					: bNeedsMetal
						? TEXT("Metal iskelet destegi icin 1 METAL DESTEK lazim!")
						: TEXT("Tahta destek icin 1 ODUN lazim!");
				PC->Client_ShowStatusMessage(FText::FromString(Msg), ENotifySeverity::Warning);
			}
			return;
		}
	}

	const int32 NextStep = CurCount + 1;
	const bool bCompleted = (NextStep >= TotalReqPieces);
	CellTimberCount[TargetCell] = static_cast<uint8>(bCompleted ? PiecesPerCell : FMath::Min(PiecesPerCell, NextStep));
	if (bCompleted)
	{
		CellStates[TargetCell] = static_cast<uint8>(EVoxelCellState::DugSupported);
	}
	RebuildVisualInstances();
	SyncElevatorDepth();

	Multicast_PlayMineFX(GetActorTransform().TransformPosition(CellLocalCenter(s, x, y)), 2);

	if (PC)
	{
		if (bCompleted)
		{
			const int32 LayerNum = (s == 1) ? 1 : (s == 3) ? 2 : 0;
			const int32 LayerReq = LayerNum > 0 ? GetRequiredCellsForLayer(LayerNum) : 0;
			if (LayerNum > 0 && IsLayerCompleted(LayerNum))
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
					TEXT("-%d. Kat acilis hedefi tamamlandi (%d/%d)! GIRILMEZ bariyeri acildi, asansor alt kata iniyor artik!"),
					LayerNum, CountCompletedCellsInLayer(LayerNum), LayerReq)), ENotifySeverity::Success);
			}
			else
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
					TEXT("Iskelet TAMAMLANDI (%d Odun + %d Metal + %d Ic Yagi)!"), ReqWood, ReqMetal, ReqTallow)), ENotifySeverity::Success);
			}
		}
		else
		{
			const int32 WoodDone = FMath::Min(NextStep, ReqWood);
			const int32 MetalDone = FMath::Clamp(NextStep - ReqWood, 0, ReqMetal);
			const int32 TallowDone = FMath::Max(0, NextStep - ReqWood - ReqMetal);
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("%s yerlestirildi! (Odun: %d/%d | Metal: %d/%d | Ic Yagi: %d/%d)"),
				bNeedsTallow ? TEXT("Yag feneri") : (bNeedsMetal ? TEXT("Metal destek") : TEXT("Tahta parca")),
				WoodDone, ReqWood, MetalDone, ReqMetal, TallowDone, ReqTallow)));
		}
	}
}

ERYHandGesture AVoxelMineGrid::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Who && FindClosestUnsupportedCell(Who->GetActorLocation(), 340.f) != INDEX_NONE ? ERYHandGesture::Push : ERYHandGesture::None; // a beam goes in, bare rock
}

FText AVoxelMineGrid::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] ISKELET KUR"));
}

bool AVoxelMineGrid::IsGhostSupportComponent(const UPrimitiveComponent* Comp) const
{
	return Comp != nullptr && (Comp == GhostSupportISM.Get() || Comp == GhostBeamISM.Get() || Comp == GhostMetalISM.Get() || Comp == GhostLampISM.Get());
}

bool AVoxelMineGrid::GetClosestGhostCellProgress(const FVector& ViewerWorldLoc, int32& OutWoodDone, int32& OutMetalDone, int32& OutTallowDone) const
{
	const int32 Closest = FindClosestUnsupportedCell(ViewerWorldLoc, 400.f);
	if (Closest == INDEX_NONE)
	{
		OutWoodDone = 0; OutMetalDone = 0; OutTallowDone = 0;
		return false;
	}
	const int32 Built = CellTimberCount.IsValidIndex(Closest) ? static_cast<int32>(CellTimberCount[Closest]) : 0;
	OutWoodDone = FMath::Min(Built, WoodPiecesPerCell);
	OutMetalDone = FMath::Clamp(Built - WoodPiecesPerCell, 0, MetalPiecesPerCell);
	OutTallowDone = FMath::Clamp(Built - WoodPiecesPerCell - MetalPiecesPerCell, 0, TallowPiecesPerCell);
	return true;
}

FText AVoxelMineGrid::GetGhostInteractPromptForLocation(const FVector& ViewerWorldLoc) const
{
	int32 WoodDone = 0, MetalDone = 0, TallowDone = 0;
	GetClosestGhostCellProgress(ViewerWorldLoc, WoodDone, MetalDone, TallowDone);
	return FText::FromString(FString::Printf(TEXT("[E] ISKELET KUR (Odun: %d/8 | Metal: %d/4 | Ic Yagi: %d/1)"), WoodDone, MetalDone, TallowDone));
}

void AVoxelMineGrid::Multicast_PlayMineFX_Implementation(const FVector& WorldLoc, uint8 FXType)
{
	if (!GetWorld())
	{
		return;
	}
	if (FXType == 0)
	{
		// G-05: grit off the rock face where the pick bites
		ARYRockChips::Spawn(this, WorldLoc, SoilMaterial, 6);
	}
	if (FXType == 0 && PickHitSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, PickHitSound, WorldLoc, 1.0f, FMath::FRandRange(0.9f, 1.12f));
	}
	else if ((FXType == 1 || FXType == 3) && RockBreakSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, RockBreakSound, WorldLoc, (FXType == 3) ? 1.35f : 1.0f, (FXType == 3) ? 0.78f : 1.0f);
	}
	else if (FXType == 2 && TimberHammerSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, TimberHammerSound, WorldLoc, 1.0f, FMath::FRandRange(0.94f, 1.08f));
	}
}
