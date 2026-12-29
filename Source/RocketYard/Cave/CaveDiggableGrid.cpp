#include "Cave/CaveDiggableGrid.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Cave/CaveEmbeddedFindActor.h"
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
#include "Player/COMP_PrisonerTools.h"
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

				const int32 CenterY = GridSizeY / 2;
				const bool bIsEntryMouth = (X == 0 && (Y == CenterY - 1 || Y == CenterY));

				// Outer boundary shell = unbreakable Bedrock (Katman Kayasi) so players can never dig forever!
				const bool bIsOuterBoundary = (Y == 0 || Y == GridSizeY - 1 || X == GridSizeX - 1 || (X == 0 && !bIsEntryMouth));
				if (bIsOuterBoundary)
				{
					Cells[Idx] = ECaveBlockType::Bedrock;
					CellHealth[Idx] = 9999;
					continue;
				}

				if (bFullCavernMode)
				{
					// Pre-carved main entry corridor (X=0..6, Y=CenterY-1..CenterY) — all side walls around it are 100% diggable!
					const bool bInStarterCorridor = (X <= 6 && (Y == CenterY - 1 || Y == CenterY));
					// Pre-carved hidden Rocket Silo alcove on the Left side (X=4..6, Y=1..2), separated by 4 layers of diggable walls!
					const bool bInHiddenSiloAlcove = (X >= 4 && X <= 6 && Y >= 1 && Y <= 2);
					if (bInStarterCorridor || bInHiddenSiloAlcove)
					{
						Cells[Idx] = ECaveBlockType::Empty;
						CellHealth[Idx] = 0;
						continue;
					}
				}
				else if (X == 0 && FMath::Abs(Y - CenterY) <= 1 && Z <= 1)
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
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (Prisoner && !Prisoner->GetToolsComponent()->RequireTool(UCOMP_PrisonerTools::Pick))
	{
		return; // G-150
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kazmak için [SOL TIK] ile elindeki kazmayı duvara vur!")));
	}
}

void ACaveDiggableGrid::HandlePickaxeHit(AController* Interactor, const FVector& ImpactPoint, const FVector& ImpactNormal)
{
	if (!HasAuthority() || !Interactor || !GetWorld())
	{
		return;
	}

	// Reject floor/ceiling hits — only side walls can be dug!
	if (FMath::Abs(ImpactNormal.Z) > 0.65f)
	{
		return;
	}

	// Step slightly inside the hit block along the inward normal to get its exact grid coordinates
	const FVector SampleWorld = ImpactPoint - ImpactNormal * (BlockSize * 0.25f);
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
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("KATMAN KAYASI! Buradan ötesi kazılamaz.")), ENotifySeverity::Warning);
		}
		return;
	}

	CellHealth[Idx]--;
	if (CellHealth[Idx] > 0)
	{
		RebuildISMVisuals();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaya çatladı! Bir kazma darbesi daha!")));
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
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gizli geçit duvarını kazdın! Arkasında bir şey var...")), ENotifySeverity::Success);
		}
		return;
	}

	SpawnBlockLoot(Interactor, BreakWorldPos, ImpactNormal, DepthRatio);
}

void ACaveDiggableGrid::SpawnBlockLoot(AController* Interactor, const FVector& BreakWorldPos, const FVector& ImpactNormal, float DepthRatio)
{
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);

	const float Roll = FMath::FRand();
	const float DiamondChance = FMath::Lerp(0.06f, 0.16f, DepthRatio);
	const float AbsurdPropChance = 0.12f;
	const float GoldChance = FMath::Lerp(0.10f, 0.16f, DepthRatio);
	const float IronChance = 0.22f;

	// Helper: spawn a HALF-BURIED / EMBEDDED object peeking out of the freshly excavated wall face!
	auto SpawnEmbedded = [this, &BreakWorldPos, &ImpactNormal](ECaveEmbeddedFindKind Kind, ECaveAbsurdPropType PropType = ECaveAbsurdPropType::OldPrisonRadio)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		// Slightly recessed toward the newly exposed cavity face, tilted naturally like stuck in soil
		const FVector EmbeddedPos = BreakWorldPos - ImpactNormal * 24.f - FVector(0.f, 0.f, 18.f);
		FRotator EmbeddedRot = ImpactNormal.Rotation();
		EmbeddedRot.Pitch += FMath::FRandRange(-18.f, 18.f);
		EmbeddedRot.Roll += FMath::FRandRange(-20.f, 20.f);

		if (ACaveEmbeddedFindActor* Find = GetWorld()->SpawnActor<ACaveEmbeddedFindActor>(ACaveEmbeddedFindActor::StaticClass(), EmbeddedPos, EmbeddedRot, Params))
		{
			Find->FindKind = Kind;
			Find->EmbeddedPropType = PropType;
			Find->LinkedNoiseManager = LinkedNoiseManager;
			Find->LinkedMinecart = LinkedMinecart;
		}
	};

	// 1. Half-buried Diamond Cluster -> it comes out with plain pickaxe blows (G-25)
	if (Roll < DiamondChance)
	{
		SpawnEmbedded(ECaveEmbeddedFindKind::DiamondCluster);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprakta PARLAYAN ELMAS göründü! Kazmayla vurup çıkar!")), ENotifySeverity::Success);
		}
		return;
	}

	// 2. Half-buried Absurd Multiplayer Prop -> player plays extraction minigame to pull it out and use it!
	if (Roll < DiamondChance + AbsurdPropChance)
	{
		const ECaveAbsurdPropType Pick = static_cast<ECaveAbsurdPropType>(FMath::RandRange(0, 5));
		SpawnEmbedded(ECaveEmbeddedFindKind::AbsurdProp, Pick);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprağa gömülü GARİP BİR CİSİM çıktı! [E] ile çıkar!")), ENotifySeverity::Success);
		}
		return;
	}

	// 3. Half-buried Raw Gold Nugget -> player plays extraction minigame, then chooses Deliver vs Stash!
	if (Roll < DiamondChance + AbsurdPropChance + GoldChance)
	{
		SpawnEmbedded(ECaveEmbeddedFindKind::GoldNugget);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprağa gömülü ALTIN KÜLÇESİ buldun! [E] ile çıkar!")), ENotifySeverity::Success);
		}
		return;
	}

	// 4. Half-buried Iron Ore -> player plays extraction minigame for quota + minecart!
	if (Roll < DiamondChance + AbsurdPropChance + GoldChance + IronChance)
	{
		SpawnEmbedded(ECaveEmbeddedFindKind::IronOre);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprağa gömülü DEMİR CEVHERİ çıktı! [E] ile çıkar!")), ENotifySeverity::Success);
		}
		return;
	}

	// 5. Common Dirt/Stone -> breaks cleanly without interrupting flow!
	if (Stash)
	{
		FInventoryItemData Stone;
		Stone.ItemId = FName(TEXT("Stone"));
		Stone.DisplayName = FText::FromString(TEXT("Taş"));
		Stone.Category = EItemCategory::LegalQuota;
		Stone.QuotaValue = 1;
		Stone.Quantity = 1;
		Stash->AddLegalItem(Stone);
	}
	if (LinkedMinecart)
	{
		LinkedMinecart->AddOre(1);
	}
}

FText ACaveDiggableGrid::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[SOL TIK] Kazma ile Yan Duvarı Kaz"));
}
