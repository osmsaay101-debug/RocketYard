#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveMinecart.h"
#include "Cave/CaveNoiseManager.h"
#include "Cave/CaveWorkNode.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"

ACaveDiggableGrid::ACaveDiggableGrid()
{
	bReplicates = true;

	GridRoot = CreateDefaultSubobject<USceneComponent>(TEXT("GridRoot"));
	RootComponent = GridRoot;

	DirtISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DirtISM"));
	DirtISM->SetupAttachment(RootComponent);
	DirtISM->SetCollisionProfileName(TEXT("BlockAll"));

	RockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("RockISM"));
	RockISM->SetupAttachment(RootComponent);
	RockISM->SetCollisionProfileName(TEXT("BlockAll"));

	BedrockISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("BedrockISM"));
	BedrockISM->SetupAttachment(RootComponent);
	BedrockISM->SetCollisionProfileName(TEXT("BlockAll"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CubeMesh(TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (CubeMesh.Succeeded())
	{
		DirtISM->SetStaticMesh(CubeMesh.Object);
		RockISM->SetStaticMesh(CubeMesh.Object);
		BedrockISM->SetStaticMesh(CubeMesh.Object);
	}
}

void ACaveDiggableGrid::BeginPlay()
{
	Super::BeginPlay();
	ResolveMaterials();
	BuildInitialGrid();
	RebuildISMVisuals();
}

void ACaveDiggableGrid::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveDiggableGrid, BrokenCellIndices);
}

void ACaveDiggableGrid::ResolveMaterials()
{
	// Prefer K3's custom 150cm dig-block meshes (which already carry their own Hurda-Pop PBR materials!)
	bool bHasCustomDirt = false;
	bool bHasCustomRock = false;
	bool bHasCustomBedrock = false;

	if (UStaticMesh* CustomDirt = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/CaveProps/SM_Cave_DigBlock_Dirt.SM_Cave_DigBlock_Dirt")))
	{
		DirtISM->SetStaticMesh(CustomDirt);
		bHasCustomDirt = true;
	}
	if (UStaticMesh* CustomRock = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/CaveProps/SM_Cave_DigBlock_Rock.SM_Cave_DigBlock_Rock")))
	{
		RockISM->SetStaticMesh(CustomRock);
		bHasCustomRock = true;
	}
	if (UStaticMesh* CustomBedrock = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/CaveProps/SM_Cave_DigBlock_Bedrock.SM_Cave_DigBlock_Bedrock")))
	{
		BedrockISM->SetStaticMesh(CustomBedrock);
		bHasCustomBedrock = true;
	}

	if (!bHasCustomDirt)
	{
		if (UMaterialInterface* DirtMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/WorkZones/Materials/M_Work_TilledSoil.M_Work_TilledSoil")))
		{
			DirtISM->SetMaterial(0, DirtMat);
		}
	}
	if (!bHasCustomRock)
	{
		if (UMaterialInterface* RockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/Materials/M_Nature_CliffRock.M_Nature_CliffRock")))
		{
			RockISM->SetMaterial(0, RockMat);
		}
	}
	if (!bHasCustomBedrock)
	{
		if (UMaterialInterface* BedrockMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/DormIsland/Materials/M_Dorm_ConcreteDark.M_Dorm_ConcreteDark")))
		{
			BedrockISM->SetMaterial(0, BedrockMat);
		}
	}

	if (!CrystalVeinMesh)
	{
		CrystalVeinMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/CaveProps/SM_Ore_DiamondCluster.SM_Ore_DiamondCluster"));
		if (!CrystalVeinMesh)
		{
			CrystalVeinMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/Cave/SM_Cave_CrystalVein.SM_Cave_CrystalVein"));
		}
	}
}

int32 ACaveDiggableGrid::CellIndex(int32 X, int32 Y, int32 Z) const
{
	return (Z * GridSizeY + Y) * GridSizeX + X;
}

bool ACaveDiggableGrid::IndexToCoords(int32 FlatIndex, int32& OutX, int32& OutY, int32& OutZ) const
{
	const int32 Total = GridSizeX * GridSizeY * GridSizeZ;
	if (FlatIndex < 0 || FlatIndex >= Total)
	{
		return false;
	}
	OutX = FlatIndex % GridSizeX;
	const int32 Rem = FlatIndex / GridSizeX;
	OutY = Rem % GridSizeY;
	OutZ = Rem / GridSizeY;
	return true;
}

FVector ACaveDiggableGrid::CoordsToLocalCenter(int32 X, int32 Y, int32 Z) const
{
	const float HalfY = (static_cast<float>(GridSizeY) - 1.f) * 0.5f;
	return FVector(
		(static_cast<float>(X) + 0.5f) * BlockSize,
		(static_cast<float>(Y) - HalfY) * BlockSize,
		(static_cast<float>(Z) + 0.5f) * BlockSize);
}

bool ACaveDiggableGrid::WorldToCoords(const FVector& WorldPos, int32& OutX, int32& OutY, int32& OutZ) const
{
	const FVector Local = GetActorTransform().InverseTransformPosition(WorldPos);
	const float HalfY = (static_cast<float>(GridSizeY) - 1.f) * 0.5f;

	OutX = FMath::FloorToInt(Local.X / BlockSize);
	OutY = FMath::RoundToInt((Local.Y / BlockSize) + HalfY);
	OutZ = FMath::FloorToInt(Local.Z / BlockSize);

	return (OutX >= 0 && OutX < GridSizeX && OutY >= 0 && OutY < GridSizeY && OutZ >= 0 && OutZ < GridSizeZ);
}

void ACaveDiggableGrid::BuildInitialGrid()
{
	const int32 Total = GridSizeX * GridSizeY * GridSizeZ;
	Cells.SetNum(Total);
	CellHealth.SetNum(Total);

	FRandomStream Rng(LayoutSeed);

	for (int32 Z = 0; Z < GridSizeZ; ++Z)
	{
		for (int32 Y = 0; Y < GridSizeY; ++Y)
		{
			for (int32 X = 0; X < GridSizeX; ++X)
			{
				const int32 Idx = CellIndex(X, Y, Z);

				if (bIsSecretPassageWall)
				{
					// Breakable hidden dirt/rock wall blocking the Rocket Silo branch (stays permanently open once dug!)
					Cells[Idx] = (Rng.FRand() < 0.65f) ? ECaveBlockType::Dirt : ECaveBlockType::Rock;
					CellHealth[Idx] = (Cells[Idx] == ECaveBlockType::Dirt) ? 1 : 2;
					continue;
				}

				// Outer boundary shell = unbreakable Bedrock (Katman Kayasi) so players can never dig forever!
				const bool bIsOuterBoundary = (Y == 0 || Y == GridSizeY - 1 || X == GridSizeX - 1);
				if (bIsOuterBoundary)
				{
					Cells[Idx] = ECaveBlockType::Bedrock;
					CellHealth[Idx] = 9999;
					continue;
				}

				// Carve a small starting entry pocket at X == 0 center so players immediately see diggable walls
				const int32 CenterY = GridSizeY / 2;
				if (X == 0 && FMath::Abs(Y - CenterY) <= 1 && Z <= 1)
				{
					Cells[Idx] = ECaveBlockType::Empty;
					CellHealth[Idx] = 0;
					continue;
				}

				const float DepthFrac = static_cast<float>(X) / FMath::Max(1.f, static_cast<float>(GridSizeX - 1));
				const float RockChance = FMath::Lerp(0.30f, 0.78f, DepthFrac);
				if (Rng.FRand() < RockChance)
				{
					Cells[Idx] = ECaveBlockType::Rock;
					CellHealth[Idx] = 2;
				}
				else
				{
					Cells[Idx] = ECaveBlockType::Dirt;
					CellHealth[Idx] = 1;
				}
			}
		}
	}

	// Apply any already-replicated broken cells (late joiners)
	for (int32 BrokenIdx : BrokenCellIndices)
	{
		if (Cells.IsValidIndex(BrokenIdx) && Cells[BrokenIdx] != ECaveBlockType::Bedrock)
		{
			Cells[BrokenIdx] = ECaveBlockType::Empty;
			CellHealth[BrokenIdx] = 0;
		}
	}
}

void ACaveDiggableGrid::RebuildISMVisuals()
{
	if (!DirtISM || !RockISM || !BedrockISM)
	{
		return;
	}

	DirtISM->ClearInstances();
	RockISM->ClearInstances();
	BedrockISM->ClearInstances();

	// Compute scale dynamically from each mesh's actual bounding box so both 100cm Cube and K3's 150cm custom blocks fit BlockSize cleanly!
	auto ComputeUnitScale = [this](UInstancedStaticMeshComponent* ISM) -> float
	{
		if (ISM && ISM->GetStaticMesh())
		{
			const FVector Size = ISM->GetStaticMesh()->GetBoundingBox().GetSize();
			const float MaxDim = FMath::Max(1.f, FMath::Max3(Size.X, Size.Y, Size.Z));
			return BlockSize / MaxDim;
		}
		return BlockSize / 100.f;
	};
	const float DirtScale = ComputeUnitScale(DirtISM);
	const float RockScale = ComputeUnitScale(RockISM);
	const float BedrockScale = ComputeUnitScale(BedrockISM);

	for (int32 Z = 0; Z < GridSizeZ; ++Z)
	{
		for (int32 Y = 0; Y < GridSizeY; ++Y)
		{
			for (int32 X = 0; X < GridSizeX; ++X)
			{
				const int32 Idx = CellIndex(X, Y, Z);
				const ECaveBlockType Type = Cells[Idx];
				if (Type == ECaveBlockType::Empty)
				{
					continue;
				}

				const FVector LocalCenter = CoordsToLocalCenter(X, Y, Z);
				const float DamageShrink = (Type == ECaveBlockType::Rock && CellHealth[Idx] == 1) ? 0.90f : 1.0f;
				const float BaseS = (Type == ECaveBlockType::Dirt) ? DirtScale : ((Type == ECaveBlockType::Rock) ? RockScale : BedrockScale);
				const FTransform Xf(FRotator::ZeroRotator, LocalCenter, FVector(BaseS * DamageShrink));

				if (Type == ECaveBlockType::Dirt)
				{
					DirtISM->AddInstance(Xf);
				}
				else if (Type == ECaveBlockType::Rock)
				{
					RockISM->AddInstance(Xf);
				}
				else if (Type == ECaveBlockType::Bedrock)
				{
					BedrockISM->AddInstance(Xf);
				}
			}
		}
	}
}

void ACaveDiggableGrid::OnRep_BrokenCells()
{
	for (int32 BrokenIdx : BrokenCellIndices)
	{
		if (Cells.IsValidIndex(BrokenIdx) && Cells[BrokenIdx] != ECaveBlockType::Bedrock)
		{
			Cells[BrokenIdx] = ECaveBlockType::Empty;
			CellHealth[BrokenIdx] = 0;
		}
	}
	RebuildISMVisuals();
}

void ACaveDiggableGrid::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor || !GetWorld())
	{
		return;
	}

	FVector ViewLoc = FVector::ZeroVector;
	FRotator ViewRot = FRotator::ZeroRotator;
	Interactor->GetPlayerViewPoint(ViewLoc, ViewRot);

	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveDigTrace), false);
	if (APawn* P = Interactor->GetPawn())
	{
		Params.AddIgnoredActor(P);
	}

	const FVector TraceEnd = ViewLoc + ViewRot.Vector() * MaxDigDistance;
	if (!GetWorld()->LineTraceSingleByChannel(Hit, ViewLoc, TraceEnd, ECC_Visibility, Params) || Hit.GetActor() != this)
	{
		return;
	}

	// Step slightly inside the hit block along the inward normal to get its exact grid coordinates
	const FVector SampleWorld = Hit.ImpactPoint - Hit.ImpactNormal * (BlockSize * 0.25f);
	int32 GX = 0, GY = 0, GZ = 0;
	if (!WorldToCoords(SampleWorld, GX, GY, GZ))
	{
		return;
	}

	const int32 Idx = CellIndex(GX, GY, GZ);
	if (!Cells.IsValidIndex(Idx) || Cells[Idx] == ECaveBlockType::Empty)
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	if (Cells[Idx] == ECaveBlockType::Bedrock)
	{
		if (LinkedNoiseManager)
		{
			LinkedNoiseManager->AddNoise(4.f, Interactor);
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("KATMAN KAYASI! Buradan otesi kazilamaz.")));
		}
		return;
	}

	CellHealth[Idx]--;
	if (CellHealth[Idx] > 0)
	{
		RebuildISMVisuals();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaya catladi! Bir vurus daha!")));
		}
		return;
	}

	// Block broken permanently!
	Cells[Idx] = ECaveBlockType::Empty;
	BrokenCellIndices.AddUnique(Idx);
	RebuildISMVisuals();

	const FVector BreakWorldPos = GetActorTransform().TransformPosition(CoordsToLocalCenter(GX, GY, GZ));
	const float DepthRatio = static_cast<float>(GX) / FMath::Max(1.f, static_cast<float>(GridSizeX - 1));

	if (bIsSecretPassageWall)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gizli gecit duvarini kazdin! Arkasinda bir sey var...")));
		}
		return;
	}

	SpawnBlockLoot(Interactor, BreakWorldPos, DepthRatio);
}

void ACaveDiggableGrid::SpawnBlockLoot(AController* Interactor, const FVector& BreakWorldPos, float DepthRatio)
{
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	const float Roll = FMath::FRand();
	const float DiamondChance = FMath::Lerp(0.05f, 0.14f, DepthRatio);
	const float AbsurdPropChance = 0.10f;
	const float GoldChance = FMath::Lerp(0.08f, 0.14f, DepthRatio);
	const float IronChance = 0.22f;

	// 1. Rare 3D Diamond Vein uncovered right inside the wall -> triggers Precision Diamond minigame on [E]!
	if (Roll < DiamondChance)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (ACaveWorkNode* Vein = GetWorld()->SpawnActor<ACaveWorkNode>(ACaveWorkNode::StaticClass(), BreakWorldPos - FVector(0.f, 0.f, BlockSize * 0.35f), FRotator::ZeroRotator, Params))
		{
			Vein->VeinMode = ECaveVeinMode::PrecisionDiamond;
			Vein->LinkedNoiseManager = LinkedNoiseManager;
			Vein->LinkedMinecart = LinkedMinecart;
			if (CrystalVeinMesh && Vein->StationMesh)
			{
				Vein->StationMesh->SetStaticMesh(CrystalVeinMesh);
			}
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("NADIR BULUNTU! Duvarda PARLAYAN ELMAS DAMARI cikti! ([E] ile hassas sok)")));
		}
		return;
	}

	// 2. Goofy / Absurd Multiplayer Prop unearthed right in the dirt!
	if (Roll < DiamondChance + AbsurdPropChance)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (ACaveAbsurdPropActor* Prop = GetWorld()->SpawnActor<ACaveAbsurdPropActor>(ACaveAbsurdPropActor::StaticClass(), BreakWorldPos - FVector(0.f, 0.f, BlockSize * 0.25f), FRotator::ZeroRotator, Params))
		{
			const int32 Pick = FMath::RandRange(0, 5);
			Prop->PropType = static_cast<ECaveAbsurdPropType>(Pick);
			Prop->LinkedNoiseManager = LinkedNoiseManager;
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Topragin icinden garip bir cisim cikti! ([E] ile incele)")));
		}
		return;
	}

	// 3. Raw Gold Nugget (Deliver to Guard vs Steal to Stash)
	if (Roll < DiamondChance + AbsurdPropChance + GoldChance)
	{
		if (PC)
		{
			FInventoryItemData Gold;
			Gold.ItemId = FName(TEXT("GoldNugget"));
			Gold.DisplayName = FText::FromString(TEXT("Ham Altin Kulcesi"));
			Gold.Category = EItemCategory::Contraband;
			Gold.BaseValue = 220;
			Gold.QuotaValue = 3;
			Gold.Quantity = 1;
			PC->Client_OpenContrabandChoiceUI(Gold);
		}
		return;
	}

	// 4. Iron Ore (Legal Quota + Minecart)
	if (Roll < DiamondChance + AbsurdPropChance + GoldChance + IronChance)
	{
		if (Stash)
		{
			FInventoryItemData Iron;
			Iron.ItemId = FName(TEXT("Iron"));
			Iron.DisplayName = FText::FromString(TEXT("Demir Cevheri"));
			Iron.Category = EItemCategory::LegalQuota;
			Iron.QuotaValue = 3;
			Iron.Quantity = 1;
			Stash->AddLegalItem(Iron);
		}
		if (LinkedMinecart)
		{
			LinkedMinecart->AddOre(2);
		}
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Demir cevheri cikti! (+3 Kota & +2 Cevher Arabaya)")));
		}
		return;
	}

	// 5. Common Stone/Dirt
	if (Stash)
	{
		FInventoryItemData Stone;
		Stone.ItemId = FName(TEXT("Stone"));
		Stone.DisplayName = FText::FromString(TEXT("Tas"));
		Stone.Category = EItemCategory::LegalQuota;
		Stone.QuotaValue = 1;
		Stone.Quantity = 1;
		Stash->AddLegalItem(Stone);
	}
	if (LinkedMinecart)
	{
		LinkedMinecart->AddOre(1);
	}
	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Duvar kazildi (+Tas)")));
	}
}

FText ACaveDiggableGrid::GetInteractPrompt_Implementation() const
{
	return bIsSecretPassageWall
		? FText::FromString(TEXT("[E] Gevsek Toprak Duvari Kaz"))
		: FText::FromString(TEXT("[E] Duvari / Topragi Kaz"));
}
