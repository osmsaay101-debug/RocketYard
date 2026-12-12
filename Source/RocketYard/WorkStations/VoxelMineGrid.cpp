#include "WorkStations/VoxelMineGrid.h"
#include "WorkStations/MineElevator.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

AVoxelMineGrid::AVoxelMineGrid()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = false;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	static ConstructorHelpers::FObjectFinder<UStaticMesh> DirtMesh(TEXT("/Game/Art/MineElevator/SM_MineBlock_Dirt.SM_MineBlock_Dirt"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> OreMesh(TEXT("/Game/Art/MineElevator/SM_MineBlock_Ore.SM_MineBlock_Ore"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamMesh(TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostMat(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));
	if (GhostMat.Succeeded()) { GhostMaterial = GhostMat.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> HitSfx(TEXT("/Game/Audio/Environment/SFX_Mine_PickHit.SFX_Mine_PickHit"));
	if (HitSfx.Succeeded()) { PickHitSound = HitSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> BreakSfx(TEXT("/Game/Audio/Environment/SFX_Mine_RockBreak.SFX_Mine_RockBreak"));
	if (BreakSfx.Succeeded()) { RockBreakSound = BreakSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> HammerSfx(TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
	if (HammerSfx.Succeeded()) { TimberHammerSound = HammerSfx.Object; }

	DirtBlockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DirtBlockISM"));
	DirtBlockISM->SetupAttachment(RootScene);
	DirtBlockISM->SetCollisionProfileName(TEXT("BlockAll"));
	if (DirtMesh.Succeeded()) { DirtBlockISM->SetStaticMesh(DirtMesh.Object); }

	OreBlockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("OreBlockISM"));
	OreBlockISM->SetupAttachment(RootScene);
	OreBlockISM->SetCollisionProfileName(TEXT("BlockAll"));
	if (OreMesh.Succeeded()) { OreBlockISM->SetStaticMesh(OreMesh.Object); }

	TimberSupportISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberSupportISM"));
	TimberSupportISM->SetupAttachment(RootScene);
	TimberSupportISM->SetCollisionEnabled(ECollisionEnabled::NoCollision); // Walkable open frame, zero snagging!
	if (PostMesh.Succeeded()) { TimberSupportISM->SetStaticMesh(PostMesh.Object); }

	TimberBeamISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("TimberBeamISM"));
	TimberBeamISM->SetupAttachment(RootScene);
	TimberBeamISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	if (BeamMesh.Succeeded()) { TimberBeamISM->SetStaticMesh(BeamMesh.Object); }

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

	BedrockWallISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("BedrockWallISM"));
	BedrockWallISM->SetupAttachment(RootScene);
	BedrockWallISM->SetCollisionProfileName(TEXT("BlockAll"));
	if (DirtMesh.Succeeded()) { BedrockWallISM->SetStaticMesh(DirtMesh.Object); }
}

void AVoxelMineGrid::BeginPlay()
{
	Super::BeginPlay();

	// Apply translucent The Forest-style ghost preview material to all slots of GhostSupportISM & GhostBeamISM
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

	if (HasAuthority())
	{
		InitializeGridData();
	}

	BuildBedrockShell();
	RebuildVisualInstances();
	SyncElevatorDepthFromShaft();
}

void AVoxelMineGrid::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AVoxelMineGrid, CellStates);
	DOREPLIFETIME(AVoxelMineGrid, CellTimberCount);
	DOREPLIFETIME(AVoxelMineGrid, CellIsOre);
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
	// X, Y centered around CenterIdx (4,4) = (0,0); Z goes downward: Slice 0 top at Z=0 -> center at -130cm
	const float LX = static_cast<float>(X - CenterIdx) * BlockSizeCm;
	const float LY = static_cast<float>(Y - CenterIdx) * BlockSizeCm;
	const float LZ = -(static_cast<float>(Slice) * BlockSizeCm) - (BlockSizeCm * 0.5f);
	return FVector(LX, LY, LZ);
}

bool AVoxelMineGrid::IsCellDiggable(int32 Slice, int32 X, int32 Y) const
{
	if (Slice < 0 || Slice >= NumSlices || X < 0 || X >= GridXY || Y < 0 || Y >= GridXY)
	{
		return false;
	}
	// Center elevator shaft column (4,4) is ALWAYS diggable on every slice!
	if (X == CenterIdx && Y == CenterIdx)
	{
		return true;
	}
	// Horizontal 9x9 mine layers are Slices 1, 3, 5 (Slices 0, 2, 4 are solid rock separators between layers!)
	return IsMineLayerSlice(Slice);
}

bool AVoxelMineGrid::HasAdjacentSupport(int32 Slice, int32 X, int32 Y) const
{
	// Center shaft column (4,4) is always anchored vertically to the elevator frame above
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
		// Deeper mine layers have much higher glowing ore-block probability!
		const float OreChance = (s == 1) ? 0.14f : (s == 3) ? 0.30f : (s == 5) ? 0.48f : 0.08f;
		const uint8 BaseHP = static_cast<uint8>(3 + (s / 2)); // 3..5 pickaxe hits per block!

		for (int32 y = 0; y < GridXY; ++y)
		{
			for (int32 x = 0; x < GridXY; ++x)
			{
				const int32 Idx = CellIdx(s, x, y);
				const bool bCenter = (x == CenterIdx && y == CenterIdx);
				if (bStartEmptyHollow)
				{
					// Leave all 3 9x9 mine layers and center elevator shaft completely EMPTY/OPEN; keep separator rock slices solid!
					const bool bOpen = bCenter || IsMineLayerSlice(s);
					CellStates[Idx] = static_cast<uint8>(bOpen ? EVoxelCellState::DugSupported : EVoxelCellState::Solid);
					CellIsOre[Idx] = 0;
				}
				else
				{
					CellStates[Idx] = static_cast<uint8>(EVoxelCellState::Solid);
					CellIsOre[Idx] = (!bCenter && IsMineLayerSlice(s) && Rng.FRand() < OreChance) ? 1 : 0;
				}
				CellHealth[Idx] = BaseHP;
			}
		}
	}
}

void AVoxelMineGrid::BuildBedrockShell()
{
	if (!BedrockWallISM)
	{
		return;
	}
	BedrockWallISM->ClearInstances();

	// Helper: deterministic organic 90-deg rock rotation per grid coord so adjacent cave blocks never look repetitive!
	auto OrganicRockXform = [this](int32 Slice, int32 X, int32 Y) -> FTransform
	{
		const uint32 Hash = static_cast<uint32>((Slice + 7) * 73856093u ^ (X + 19) * 19349663u ^ (Y + 31) * 83492791u);
		const float Yaw = static_cast<float>((Hash % 4u) * 90u);
		const float Roll = ((Hash >> 2u) & 1u) ? 180.f : 0.f;
		const float SclXY = 1.0f + static_cast<float>((Hash >> 4u) % 5u) * 0.01f;
		return FTransform(FRotator(0.f, Yaw, Roll), CellLocalCenter(Slice, X, Y), FVector(SclXY, SclXY, 1.0f));
	};

	// 1) Solid bedrock floor underneath Layer 3 (Slice 6) so players can never fall into the void!
	for (int32 y = 0; y < GridXY; ++y)
	{
		for (int32 x = 0; x < GridXY; ++x)
		{
			BedrockWallISM->AddInstance(OrganicRockXform(NumSlices, x, y));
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
}

void AVoxelMineGrid::OnRep_CellStates()
{
	RebuildVisualInstances();
}

void AVoxelMineGrid::RebuildVisualInstances()
{
	if (!DirtBlockISM || !OreBlockISM || !TimberSupportISM || !TimberBeamISM || !GhostSupportISM || !GhostBeamISM)
	{
		return;
	}

	DirtBlockISM->ClearInstances();
	OreBlockISM->ClearInstances();
	TimberSupportISM->ClearInstances();
	TimberBeamISM->ClearInstances();
	GhostSupportISM->ClearInstances();
	GhostBeamISM->ClearInstances();

	DirtInstanceToCell.Reset();
	OreInstanceToCell.Reset();
	GhostInstanceToCell.Reset();

	if (CellStates.Num() != TotalCells || CellIsOre.Num() != TotalCells)
	{
		return;
	}

	// Local offsets (cm) inside each 260cm cell matching build_mine_timber_parts.py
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

	for (int32 Idx = 0; Idx < TotalCells; ++Idx)
	{
		int32 s, x, y;
		IndexToCoords(Idx, s, x, y);
		const FVector Center = CellLocalCenter(s, x, y);
		const EVoxelCellState State = static_cast<EVoxelCellState>(CellStates[Idx]);

		if (State == EVoxelCellState::Solid)
		{
			const uint32 Hash = static_cast<uint32>((s + 7) * 73856093u ^ (x + 19) * 19349663u ^ (y + 31) * 83492791u);
			const float Yaw = static_cast<float>((Hash % 4u) * 90u);
			const float Roll = ((Hash >> 2u) & 1u) ? 180.f : 0.f;
			const FTransform RockXform(FRotator(0.f, Yaw, Roll), Center, FVector::OneVector);
			if (CellIsOre[Idx] != 0)
			{
				OreBlockISM->AddInstance(RockXform);
				OreInstanceToCell.Add(Idx);
			}
			else
			{
				DirtBlockISM->AddInstance(RockXform);
				DirtInstanceToCell.Add(Idx);
			}
		}
		else if (State == EVoxelCellState::DugSupported)
		{
			if (!bStartEmptyHollow)
			{
				for (int32 p = 0; p < 4; ++p)
				{
					TimberSupportISM->AddInstance(FTransform(FRotator::ZeroRotator, Center + PostOffsets[p], FVector::OneVector));
				}
				for (int32 b = 0; b < 4; ++b)
				{
					TimberBeamISM->AddInstance(FTransform(FRotator(0.f, BeamYaws[b], 0.f), Center + BeamOffsets[b], FVector::OneVector));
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
				if (p < BuiltCount)
				{
					TimberSupportISM->AddInstance(PXform);
				}
				else
				{
					GhostSupportISM->AddInstance(PXform);
				}
			}
			for (int32 b = 0; b < 4; ++b)
			{
				const FTransform BXform(FRotator(0.f, BeamYaws[b], 0.f), Center + BeamOffsets[b], FVector::OneVector);
				if ((4 + b) < BuiltCount)
				{
					TimberBeamISM->AddInstance(BXform);
				}
				else
				{
					GhostBeamISM->AddInstance(BXform);
				}
			}
		}
	}
}

void AVoxelMineGrid::SyncElevatorDepthFromShaft()
{
	if (!HasAuthority() || !LinkedElevator || CellStates.Num() != TotalCells)
	{
		return;
	}

	// Count contiguous dug cells down the center elevator shaft column (4,4)
	int32 ContiguousShaftDug = 0;
	for (int32 s = 0; s < NumSlices; ++s)
	{
		const int32 Idx = CellIdx(s, CenterIdx, CenterIdx);
		if (CellStates[Idx] != static_cast<uint8>(EVoxelCellState::Solid))
		{
			ContiguousShaftDug = s + 1;
		}
		else
		{
			break;
		}
	}

	const float NewDugDepth = static_cast<float>(ContiguousShaftDug) * BlockSizeCm;
	if (NewDugDepth > LinkedElevator->DugDepthCm + 1.f)
	{
		if (bStartEmptyHollow)
		{
			// Unlock all 3 floors immediately without auto-dropping the elevator at BeginPlay!
			LinkedElevator->DugDepthCm = NewDugDepth;
		}
		else
		{
			LinkedElevator->AddDugDepthCm(NewDugDepth - LinkedElevator->DugDepthCm);
		}
	}
}

bool AVoxelMineGrid::DigNextShaftBlockUnderElevator(ACH_Prisoner* Miner)
{
	if (!HasAuthority() || !Miner || CellStates.Num() != TotalCells)
	{
		return false;
	}

	for (int32 s = 0; s < NumSlices; ++s)
	{
		const int32 Idx = CellIdx(s, CenterIdx, CenterIdx);
		if (CellStates[Idx] == static_cast<uint8>(EVoxelCellState::Solid))
		{
			const FVector WorldPos = GetActorTransform().TransformPosition(CellLocalCenter(s, CenterIdx, CenterIdx));
			ApplyDamageToCell(Miner, Idx, WorldPos);
			return true;
		}
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("En derin 3. katmana ulastin! Artik yanlara dogru 9x9 kazabilirsin!")));
	}
	return false;
}

void AVoxelMineGrid::HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, int32 HitInstanceIndex, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || CellStates.Num() != TotalCells)
	{
		return;
	}

	int32 TargetCell = INDEX_NONE;
	if (HitComp == DirtBlockISM && DirtInstanceToCell.IsValidIndex(HitInstanceIndex))
	{
		TargetCell = DirtInstanceToCell[HitInstanceIndex];
	}
	else if (HitComp == OreBlockISM && OreInstanceToCell.IsValidIndex(HitInstanceIndex))
	{
		TargetCell = OreInstanceToCell[HitInstanceIndex];
	}
	else if (HitComp == BedrockWallISM)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu kaya cok sert (maden siniri)! 9x9 alan icinde kaz.")));
		}
		return;
	}

	if (TargetCell == INDEX_NONE)
	{
		return;
	}

	int32 s, x, y;
	IndexToCoords(TargetCell, s, x, y);
	if (!IsCellDiggable(s, x, y))
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Katlar arasi tavan kayasi kazilmaz! Asagi inmek icin asansor tabanini kaz.")));
		}
		return;
	}

	ApplyDamageToCell(Miner, TargetCell, HitWorldLoc);
}

void AVoxelMineGrid::ApplyDamageToCell(ACH_Prisoner* Miner, int32 Idx, const FVector& HitWorldLoc)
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
		Multicast_PlayMineFX(HitWorldLoc, 0);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Blok kaziliyor... (Kalan vurus: %d)"), CellHealth[Idx])));
		}
		return;
	}

	// Block is broken! Check TIMBER SUPPORT / CAVE-IN RULE!
	if (!HasAdjacentSupport(s, x, y))
	{
		// CAVE-IN (GOCUK)! Refill block back to Solid, knock back & briefly stun/injure miner!
		CellHealth[Idx] = static_cast<uint8>(3 + (s / 2));
		Multicast_PlayMineFX(HitWorldLoc, 3);

		const FVector PushDir = (Miner->GetActorLocation() - HitWorldLoc).GetSafeNormal2D();
		Miner->LaunchCharacter(PushDir * 420.f + FVector(0.f, 0.f, 220.f), true, true);
		Miner->ApplyHealthDamage(25.f);
		Miner->ApplyTaserStun(1.2f); // Brief cave-in stun / collapse impact!

		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("GOCUK OLDU (-25 Can)! Desteksiz bloktan sonra yeni blok actin! Once [E] ile TAHTA DESTEK koy!")));
		}
		return;
	}

	// Safe excavation! Center shaft (4,4) auto-supports with wooden shaft timber; tunnel blocks become DugUnsupported (0/8)!
	const bool bCenterShaft = (x == CenterIdx && y == CenterIdx);
	CellStates[Idx] = static_cast<uint8>(bCenterShaft ? EVoxelCellState::DugSupported : EVoxelCellState::DugUnsupported);
	if (CellTimberCount.IsValidIndex(Idx))
	{
		CellTimberCount[Idx] = bCenterShaft ? static_cast<uint8>(PiecesPerCell) : 0;
	}
	RebuildVisualInstances();
	Multicast_PlayMineFX(HitWorldLoc, 1);

	// Award Stone + escalating Contraband Gems based on depth layer & ore block!
	if (UCOMP_PrisonerStash* Stash = Miner->GetStashComponent())
	{
		const bool bOre = (CellIsOre[Idx] != 0);
		const int32 LayerNum = (s <= 1) ? 1 : (s <= 3) ? 2 : 3;

		FInventoryItemData StoneItem;
		StoneItem.ItemId = FName(TEXT("Stone"));
		StoneItem.DisplayName = FText::FromString(TEXT("Tas"));
		StoneItem.Category = EItemCategory::LegalQuota;
		StoneItem.BaseValue = 12;
		StoneItem.QuotaValue = 1;
		StoneItem.Quantity = bOre ? (2 + LayerNum) : 2;
		Stash->AddLegalItem(StoneItem);

		const float GemChance = bOre ? (0.30f + LayerNum * 0.22f) : (LayerNum * 0.06f);
		if (FMath::FRand() < GemChance)
		{
			const bool bDiamond = (LayerNum >= 3 || (LayerNum == 2 && bOre && FMath::FRand() < 0.45f));
			FInventoryItemData Gem;
			Gem.ItemId = bDiamond ? FName(TEXT("VolcanoDiamond")) : FName(TEXT("MineRuby"));
			Gem.DisplayName = FText::FromString(bDiamond ? TEXT("Volkan Elmasi") : TEXT("Maden Yakutu"));
			Gem.Category = EItemCategory::Contraband;
			Gem.BaseValue = bDiamond ? 380 : 195;
			Gem.QuotaValue = 0;
			Gem.Quantity = 1;
			Stash->AddContrabandItem(Gem);

			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d Tas + KACAK %s! Simdi [E] ile tahta destek koy!"), StoneItem.Quantity, bDiamond ? TEXT("VOLKAN ELMASI") : TEXT("MADEN YAKUTU"))));
			}
		}
		else if (PC)
		{
			if (bCenterShaft)
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Saft acildi! +%d Tas! Asansor asagi iniyor..."), StoneItem.Quantity)));
			}
			else
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Blok kazildi (+%d Tas)! Ilerlemeden once [E] ile TAHTA DESTEK koy!"), StoneItem.Quantity)));
			}
		}
	}

	if (bCenterShaft)
	{
		SyncElevatorDepthFromShaft();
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

	// Consume 1 Wood from LegalBasket
	if (bRequireWoodForSupport)
	{
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		bool bHasWood = false;
		if (Stash)
		{
			for (int32 i = 0; i < Stash->LegalBasket.Num(); ++i)
			{
				if (Stash->LegalBasket[i].ItemId == FName(TEXT("Wood")) && Stash->LegalBasket[i].Quantity > 0)
				{
					Stash->LegalBasket[i].Quantity -= 1;
					if (Stash->LegalBasket[i].Quantity <= 0)
					{
						Stash->LegalBasket.RemoveAt(i);
					}
					bHasWood = true;
					break;
				}
			}
		}
		if (!bHasWood)
		{
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tahta destek icin 1 ODUN lazim! Ormandan agac kes.")));
			}
			return;
		}
	}

	if (CellTimberCount.Num() != TotalCells)
	{
		CellTimberCount.SetNumZeroed(TotalCells);
	}
	CellTimberCount[TargetCell] = static_cast<uint8>(FMath::Min(PiecesPerCell, static_cast<int32>(CellTimberCount[TargetCell]) + 1));
	const int32 NewCount = static_cast<int32>(CellTimberCount[TargetCell]);
	const bool bCompleted = (NewCount >= PiecesPerCell);
	if (bCompleted)
	{
		CellStates[TargetCell] = static_cast<uint8>(EVoxelCellState::DugSupported);
	}
	RebuildVisualInstances();

	int32 s, x, y;
	IndexToCoords(TargetCell, s, x, y);
	Multicast_PlayMineFX(GetActorTransform().TransformPosition(CellLocalCenter(s, x, y)), 2);

	if (PC)
	{
		if (bCompleted)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tahta destek TAMAMLANDI (8/8)! Artik bu blogun ilerisini guvenle kazabilirsin.")));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Tahta parca yerlestirildi (%d/%d Odun)!"), NewCount, PiecesPerCell)));
		}
	}
}

FText AVoxelMineGrid::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Tahta Destek Ekle [1 Odun] (8 Parca)"));
}

bool AVoxelMineGrid::IsGhostSupportComponent(const UPrimitiveComponent* Comp) const
{
	return Comp != nullptr && (Comp == GhostSupportISM.Get() || Comp == GhostBeamISM.Get());
}

FText AVoxelMineGrid::GetGhostInteractPromptForLocation(const FVector& ViewerWorldLoc) const
{
	const int32 Closest = FindClosestUnsupportedCell(ViewerWorldLoc, 400.f);
	const int32 Built = (Closest != INDEX_NONE && CellTimberCount.IsValidIndex(Closest)) ? static_cast<int32>(CellTimberCount[Closest]) : 0;
	return FText::FromString(FString::Printf(TEXT("[E] Tahta Destek Ekle (%d/%d Odun)"), Built, PiecesPerCell));
}

void AVoxelMineGrid::Multicast_PlayMineFX_Implementation(const FVector& WorldLoc, uint8 FXType)
{
	if (!GetWorld())
	{
		return;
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
