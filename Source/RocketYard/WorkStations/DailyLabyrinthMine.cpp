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

	constexpr uint8 LabAllPieces = 7;

	/** Deterministic multi-octave organic wave displacement (0..1) so adjacent seam vertices always match. */
	float LabWaves(const FVector& P, float Scale)
	{
		const FVector Q = P / Scale;
		const float A = FMath::Sin(Q.X * 1.17f + Q.Y * 0.83f + 1.4f * FMath::Sin(Q.Z * 0.91f))
			+ FMath::Cos(Q.Y * 1.07f - Q.Z * 1.31f + 0.5f * FMath::Sin(Q.X * 0.77f));
		const float B = FMath::Sin(Q.X * 2.71f - Q.Z * 2.13f + 1.9f)
			+ FMath::Cos(Q.Y * 2.89f + Q.X * 1.63f);
		return FMath::Clamp(0.5f + 0.19f * A + 0.08f * B, 0.f, 1.f);
	}

	/** Consistent 3D rock surface offset based solely on world-local position. */
	FVector LabDisplace(const FVector& P, float AmpXY, float AmpZ)
	{
		const float N1 = LabWaves(P, 185.f) - 0.5f;
		const float N2 = LabWaves(P + FVector(317.f, -211.f, 97.f), 88.f) - 0.5f;
		const float DX = (N1 * 0.75f + N2 * 0.35f) * 2.f * AmpXY;
		const float DY = ((LabWaves(P + FVector(91.f, 403.f, -155.f), 175.f) - 0.5f) * 1.5f) * AmpXY;
		const float DZ = (LabWaves(P + FVector(-240.f, 113.f, 270.f), 195.f) - 0.5f) * 2.f * AmpZ;
		return FVector(DX, DY, DZ);
	}

	struct FLabMeshBuf
	{
		TArray<FVector> Verts;
		TArray<int32> Tris;
		TArray<FVector> Normals;
		TArray<FVector2D> UVs;
		TArray<FLinearColor> Colors;
		TArray<FProcMeshTangent> Tangents;

		void AddQuad(const FVector& A, const FVector& B, const FVector& C, const FVector& D,
			const FVector2D& UVA, const FVector2D& UVB, const FVector2D& UVC, const FVector2D& UVD,
			const FVector& DesiredNormal, const FVector& TangentDir)
		{
			const int32 I0 = Verts.Add(A);
			const int32 I1 = Verts.Add(B);
			const int32 I2 = Verts.Add(C);
			const int32 I3 = Verts.Add(D);

			const FVector Face = FVector::CrossProduct(B - A, C - A);
			const bool bFlip = FVector::DotProduct(Face, DesiredNormal) > 0.f;
			const FVector N = DesiredNormal.GetSafeNormal();
			const FProcMeshTangent Tan(TangentDir.GetSafeNormal(), false);

			Normals.Add(N); Normals.Add(N); Normals.Add(N); Normals.Add(N);
			UVs.Add(UVA); UVs.Add(UVB); UVs.Add(UVC); UVs.Add(UVD);
			Colors.Add(FLinearColor::White); Colors.Add(FLinearColor::White);
			Colors.Add(FLinearColor::White); Colors.Add(FLinearColor::White);
			Tangents.Add(Tan); Tangents.Add(Tan); Tangents.Add(Tan); Tangents.Add(Tan);

			Tris.Add(I0); Tris.Add(bFlip ? I2 : I1); Tris.Add(bFlip ? I1 : I2);
			Tris.Add(I0); Tris.Add(bFlip ? I3 : I2); Tris.Add(bFlip ? I2 : I3);
		}

		/** Smooth-ish face-normal accumulation after building quads. */
		void RecomputeSmoothNormals()
		{
			TArray<FVector> Smooth;
			Smooth.Init(FVector::ZeroVector, Verts.Num());
			for (int32 i = 0; i + 2 < Tris.Num(); i += 3)
			{
				const int32 A = Tris[i], B = Tris[i + 1], C = Tris[i + 2];
				FVector FN = FVector::CrossProduct(Verts[B] - Verts[A], Verts[C] - Verts[A]);
				if (FVector::DotProduct(FN, Normals[A]) < 0.f)
				{
					FN = -FN;
				}
				Smooth[A] += FN;
				Smooth[B] += FN;
				Smooth[C] += FN;
			}
			for (int32 i = 0; i < Verts.Num(); ++i)
			{
				Normals[i] = Smooth[i].IsNearlyZero() ? Normals[i] : Smooth[i].GetSafeNormal();
			}
		}
	};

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

	// Reuse authored 2K cave PBR textures via clean two-sided materials (with fallback to M_Cave_PBR*)
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RockAsset(TEXT("/Game/Art/Cave/Materials/M_LabCave_Rock.M_LabCave_Rock"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> RockFallback(TEXT("/Game/Art/Cave/Materials/M_Cave_PBRRock.M_Cave_PBRRock"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BedrockAsset(TEXT("/Game/Art/Cave/Materials/M_LabCave_Floor.M_LabCave_Floor"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BedrockFallback(TEXT("/Game/Art/Cave/Materials/M_Cave_PBRBedrock.M_Cave_PBRBedrock"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilAsset(TEXT("/Game/Art/MineElevator/M_MineSoil_PBR.M_MineSoil_PBR"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> GhostAsset(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CageAsset(TEXT("/Game/Art/MineElevator/SM_MineElevator_Cage.SM_MineElevator_Cage"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DigRockAsset(TEXT("/Game/Art/Cave/SM_Cave_FloorBoulders.SM_Cave_FloorBoulders"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PostAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BeamAsset(TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"));

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StalagAsset(TEXT("/Game/Art/Cave/SM_Cave_StalagmiteCluster.SM_Cave_StalagmiteCluster"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BoulderAsset(TEXT("/Game/Art/Cave/SM_Cave_FloorBoulders.SM_Cave_FloorBoulders"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PillarAsset(TEXT("/Game/Art/Cave/SM_Cave_RockPillar.SM_Cave_RockPillar"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ArchAsset(TEXT("/Game/Art/Cave/SM_Cave_TimberArch.SM_Cave_TimberArch"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LanternAsset(TEXT("/Game/Art/Cave/SM_Cave_LanternPost.SM_Cave_LanternPost"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CartAsset(TEXT("/Game/Art/Cave/SM_Cave_Minecart.SM_Cave_Minecart"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RailAsset(TEXT("/Game/Art/Cave/SM_Cave_RailStraight.SM_Cave_RailStraight"));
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
	BedrockMat = BedrockAsset.Object ? BedrockAsset.Object : BedrockFallback.Object;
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

	RockShellMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("RockShellMesh"));
	RockShellMesh->SetupAttachment(RootScene);
	RockShellMesh->bUseComplexAsSimpleCollision = true;
	RockShellMesh->SetCollisionProfileName(TEXT("BlockAll"));

	FloorMesh = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("FloorMesh"));
	FloorMesh->SetupAttachment(RootScene);
	FloorMesh->bUseComplexAsSimpleCollision = true;
	FloorMesh->SetCollisionProfileName(TEXT("BlockAll"));

	Stalagmites = MakeLabISM(this, RootScene, TEXT("Stalagmites"), StalagAsset.Object, false);
	Boulders = MakeLabISM(this, RootScene, TEXT("Boulders"), BoulderAsset.Object, false);
	Pillars = MakeLabISM(this, RootScene, TEXT("Pillars"), PillarAsset.Object, true);
	TimberArches = MakeLabISM(this, RootScene, TEXT("TimberArches"), ArchAsset.Object, false);
	LanternPosts = MakeLabISM(this, RootScene, TEXT("LanternPosts"), LanternAsset.Object, false);
	LanternPosts->SetCastShadow(false);
	Minecarts = MakeLabISM(this, RootScene, TEXT("Minecarts"), CartAsset.Object, true);
	Rails = MakeLabISM(this, RootScene, TEXT("Rails"), RailAsset.Object, false);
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

	// Clean up previous day's loose loot drops/props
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
		// Unique seed per day & per session (avoids repeating the same seed if regenerated on the same day)
		const int32 Salt = FMath::RandRange(1, 999999);
		NewSeed = (Day * 73856093) ^ (Salt * 19349663);
		if (NewSeed == 0 || NewSeed == CaveSeed)
		{
			NewSeed = CaveSeed + 7919;
		}
	}

	CaveSeed = NewSeed;
	BuildFromSeed(CaveSeed, true);

	// Reposition any players deep in the maze safely back into the central hall
	if (UWorld* World = GetWorld())
	{
		const FVector Wake = GetHallWakeLocation();
		int32 Idx = 0;
		for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
		{
			if (ACH_Prisoner* P = *It)
			{
				const FVector Offset(FMath::Cos(Idx * 1.1f) * 90.f, FMath::Sin(Idx * 1.1f) * 90.f, 0.f);
				if (FVector::Dist2D(P->GetActorLocation(), GetActorLocation()) > CellSize * 0.9f)
				{
					P->SetActorLocation(Wake + Offset, false, nullptr, ETeleportType::TeleportPhysics);
				}
				const TCHAR* ThemeName = ActiveTheme == ELabyrinthTheme::DampMoss ? TEXT("Nemli Magara")
					: (ActiveTheme == ELabyrinthTheme::DryDusty ? TEXT("Kuru Tozlu Maden") : TEXT("Derin Bazalt Labirent"));
				TellLabPlayer(P, FString::Printf(TEXT("Yeni gunun magarasi acildi! Tema: %s (Canavar yok - sadece tas & surpriz!)"), ThemeName), ENotifySeverity::Success);
				Idx++;
			}
		}
	}
}

FVector ADailyLabyrinthMine::GetHallWakeLocation() const
{
	return GetActorTransform().TransformPosition(FVector(-180.f, 0.f, 105.f));
}

int32 ADailyLabyrinthMine::GetNumUnstablePockets() const
{
	int32 Count = 0;
	for (const FLabyrinthPocketState& P : Pockets)
	{
		if (P.bRequiresSupport)
		{
			Count++;
		}
	}
	return Count;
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
	return GetActorTransform().TransformPosition(Pos + OutN * 140.f);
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
	OutOutwardNormal = -ToWall; // Points back into the open corridor
	// Placed tucked slightly inside the wall boundary so it reads clearly as a diggable pocket
	OutPos = C + ToWall * (CellSize * 0.43f) + FVector(0.f, 0.f, 0.f);
	OutRot = OutOutwardNormal.Rotation();
}

void ADailyLabyrinthMine::ClearDynamicVisuals()
{
	RockShellMesh->ClearAllMeshSections();
	FloorMesh->ClearAllMeshSections();

	auto ClearISM = [](UInstancedStaticMeshComponent* C) { if (C) C->ClearInstances(); };
	ClearISM(Stalagmites);
	ClearISM(Boulders);
	ClearISM(Pillars);
	ClearISM(TimberArches);
	ClearISM(LanternPosts);
	ClearISM(Minecarts);
	ClearISM(Rails);
	ClearISM(Crates);
	ClearISM(Crystals);
	ClearISM(SupportSolidPosts);
	ClearISM(SupportSolidBeams);
	ClearISM(RubbleOverhangs);

	for (UStaticMeshComponent* Comp : PocketMeshes)
	{
		if (Comp) Comp->DestroyComponent();
	}
	PocketMeshes.Empty();
	PocketCompToIndex.Empty();

	for (UStaticMeshComponent* Comp : GhostMeshes)
	{
		if (Comp) Comp->DestroyComponent();
	}
	GhostMeshes.Empty();
	GhostCompToKey.Empty();

	for (UPointLightComponent* Light : SpawnedLights)
	{
		if (Light) Light->DestroyComponent();
	}
	SpawnedLights.Empty();
}

void ADailyLabyrinthMine::BuildFromSeed(int32 Seed, bool bGenerateServerPockets)
{
	const FLabyrinthMineRow& Set = Settings();
	GridN = FMath::Clamp(Set.GridSize | 1, 7, 15); // ensure odd
	CellSize = FMath::Clamp(Set.CellSizeCm, 380.f, 620.f);
	CorridorH = FMath::Clamp(Set.CorridorHeightCm, 280.f, 480.f);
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

	// Ensure all 4 directions exit the central hall so the hub feels wide and inviting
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

	// 3. Carve extra loops (co-op friendly: reduces frustrating single-file bottlenecks)
	for (int32 Y = 0; Y < GridN; ++Y)
	{
		for (int32 X = 0; X < GridN; ++X)
		{
			for (int32 d = 0; d < 2; ++d) // only +X and +Y to test each wall once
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

	// 4. Open 3 small 2x2 irregular caverns for memorable room variety & pillars
	for (int32 Rm = 0; Rm < 3; ++Rm)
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

	// 6. Build sculpted organic cave floor + vaulted rock walls/ceiling (seam-free world-space displacement)
	FLabMeshBuf FloorBuf;
	FLabMeshBuf RockBuf;
	const float Half = CellSize * 0.5f;
	const int32 FloorSub = 3;
	const int32 WallSubU = 5;
	const int32 WallSubZ = 5;
	const float UVScale = 1.f / 260.f;

	for (int32 Y = 0; Y < GridN; ++Y)
	{
		for (int32 X = 0; X < GridN; ++X)
		{
			const FCellData& CD = Cells[CellIdx(X, Y)];
			if (CD.Depth < 0) continue;
			const FVector C = CellCenterLocal(X, Y);
			const float CellH = CD.bIsHall ? (CorridorH + 100.f) : (CD.bIsCavern ? CorridorH + 45.f : CorridorH);

			// Sculpted uneven floor (flat near central elevator cage so players never snag)
			for (int32 j = 0; j < FloorSub; ++j)
			{
				for (int32 i = 0; i < FloorSub; ++i)
				{
					auto FloorPt = [&](int32 ix, int32 iy)
					{
						const float U = -Half + (CellSize * ix) / FloorSub;
						const float V = -Half + (CellSize * iy) / FloorSub;
						FVector P = C + FVector(U, V, 0.f);
						const float DistHall = P.Size2D();
						const float FlatBlend = FMath::Clamp((DistHall - 230.f) / 190.f, 0.f, 1.f);
						P.Z += (LabWaves(P, 210.f) - 0.5f) * 14.f * FlatBlend;
						return P;
					};
					const FVector P00 = FloorPt(i, j);
					const FVector P10 = FloorPt(i + 1, j);
					const FVector P11 = FloorPt(i + 1, j + 1);
					const FVector P01 = FloorPt(i, j + 1);
					FloorBuf.AddQuad(P00, P10, P11, P01,
						FVector2D(P00.X * UVScale, P00.Y * UVScale),
						FVector2D(P10.X * UVScale, P10.Y * UVScale),
						FVector2D(P11.X * UVScale, P11.Y * UVScale),
						FVector2D(P01.X * UVScale, P01.Y * UVScale),
						FVector::UpVector, FVector::XAxisVector);
				}
			}

			// Sculpted vaulted ceiling (facing downward)
			for (int32 j = 0; j < FloorSub; ++j)
			{
				for (int32 i = 0; i < FloorSub; ++i)
				{
					auto CeilPt = [&](int32 ix, int32 iy)
					{
						const float U = -Half + (CellSize * ix) / FloorSub;
						const float V = -Half + (CellSize * iy) / FloorSub;
						const float EdgeX = FMath::Abs(U) / Half;
						const float EdgeY = FMath::Abs(V) / Half;
						const float Arch = 1.f - 0.14f * (EdgeX * EdgeX + EdgeY * EdgeY);
						FVector P = C + FVector(U, V, CellH * Arch);
						P.Z += (LabWaves(P, 170.f) - 0.5f) * 44.f;
						return P;
					};
					const FVector P00 = CeilPt(i, j);
					const FVector P10 = CeilPt(i + 1, j);
					const FVector P11 = CeilPt(i + 1, j + 1);
					const FVector P01 = CeilPt(i, j + 1);
					RockBuf.AddQuad(P00, P10, P11, P01,
						FVector2D(P00.X * UVScale, P00.Y * UVScale),
						FVector2D(P10.X * UVScale, P10.Y * UVScale),
						FVector2D(P11.X * UVScale, P11.Y * UVScale),
						FVector2D(P01.X * UVScale, P01.Y * UVScale),
						FVector::DownVector, FVector::XAxisVector);
				}
			}

			// Closed walls: organic rock walls curving inward slightly near ceiling for cave-vault feel
			for (int32 d = 0; d < 4; ++d)
			{
				if ((CD.OpenMask & (1 << d)) != 0) continue;
				const FVector Normal(LabDirX[d], LabDirY[d], 0.f);
				const FVector Right(-Normal.Y, Normal.X, 0.f);

				auto WallPt = [&](int32 iu, int32 iz)
				{
					const float T = static_cast<float>(iu) / WallSubU;
					const float S = static_cast<float>(iz) / WallSubZ;
					const float U = -Half + CellSize * T;
					// Slight natural overhang/inward arch as Z rises
					const float VaultIn = FMath::Pow(S, 1.8f) * 42.f;
					// Slight vertical flare near floor so walls feel anchored in rock
					const float BaseOut = FMath::Pow(1.f - S, 2.2f) * 26.f;
					const float Z = -10.f + (CellH + 22.f) * S;
					FVector P = C + Normal * (Half - VaultIn - BaseOut) + Right * U + FVector(0.f, 0.f, Z);
					// Smooth rock undulation kept zero on outer edges for tighter sealing
					const float EdgeFade = FMath::Sin(T * PI);
					const FVector Disp = LabDisplace(P, 26.f * EdgeFade + 8.f, 10.f);
					P += Normal * (Disp.X * 0.65f + Disp.Y * 0.65f) + FVector(0.f, 0.f, Disp.Z * 0.4f);
					return P;
				};

				for (int32 iz = 0; iz < WallSubZ; ++iz)
				{
					for (int32 iu = 0; iu < WallSubU; ++iu)
					{
						const FVector P00 = WallPt(iu, iz);
						const FVector P10 = WallPt(iu + 1, iz);
						const FVector P11 = WallPt(iu + 1, iz + 1);
						const FVector P01 = WallPt(iu, iz + 1);
						const float U0 = (-Half + CellSize * (static_cast<float>(iu) / WallSubU)) * UVScale;
						const float U1 = (-Half + CellSize * (static_cast<float>(iu + 1) / WallSubU)) * UVScale;
						const float V0 = P00.Z * UVScale;
						const float V1 = P01.Z * UVScale;
						RockBuf.AddQuad(P00, P10, P11, P01,
							FVector2D(U0, V0), FVector2D(U1, V0), FVector2D(U1, V1), FVector2D(U0, V1),
							-Normal, Right);
					}
				}
			}
		}
	}

	FloorBuf.RecomputeSmoothNormals();
	RockBuf.RecomputeSmoothNormals();

	FloorMesh->CreateMeshSection_LinearColor(0, FloorBuf.Verts, FloorBuf.Tris, FloorBuf.Normals, FloorBuf.UVs, FloorBuf.Colors, FloorBuf.Tangents, true);
	RockShellMesh->CreateMeshSection_LinearColor(0, RockBuf.Verts, RockBuf.Tris, RockBuf.Normals, RockBuf.UVs, RockBuf.Colors, RockBuf.Tangents, true);

	// Apply daily theme material tints (matching Map_Island_Main PBR cave shaders)
	FLinearColor RockTint(1.0f, 1.0f, 1.0f, 1.f);
	FLinearColor LanternColor(1.0f, 0.72f, 0.36f, 1.f);
	FLinearColor CrystalColor(0.28f, 0.78f, 0.96f, 1.f);
	switch (ActiveTheme)
	{
	case ELabyrinthTheme::DampMoss:
		RockTint = FLinearColor(0.84f, 0.94f, 0.88f, 1.f);
		LanternColor = FLinearColor(0.98f, 0.76f, 0.42f, 1.f);
		CrystalColor = FLinearColor(0.25f, 0.88f, 0.76f, 1.f);
		break;
	case ELabyrinthTheme::DryDusty:
		RockTint = FLinearColor(1.08f, 0.92f, 0.76f, 1.f);
		LanternColor = FLinearColor(1.0f, 0.66f, 0.28f, 1.f);
		CrystalColor = FLinearColor(0.95f, 0.68f, 0.24f, 1.f);
		break;
	case ELabyrinthTheme::DeepBasalt:
		RockTint = FLinearColor(0.76f, 0.74f, 0.88f, 1.f);
		LanternColor = FLinearColor(0.92f, 0.62f, 0.38f, 1.f);
		CrystalColor = FLinearColor(0.62f, 0.42f, 0.98f, 1.f);
		break;
	}

	if (RockMat)
	{
		RockMID = UMaterialInstanceDynamic::Create(RockMat, this);
		RockMID->SetVectorParameterValue(TEXT("Tint"), RockTint);
		RockShellMesh->SetMaterial(0, RockMID);
	}
	if (BedrockMat)
	{
		FloorMID = UMaterialInstanceDynamic::Create(BedrockMat, this);
		FloorMID->SetVectorParameterValue(TEXT("Tint"), RockTint * 0.92f);
		FloorMesh->SetMaterial(0, FloorMID);
	}
	else if (RockMID)
	{
		FloorMesh->SetMaterial(0, RockMID);
	}

	// 7. Helper to spawn atmospheric point lights (Candelas to match TunnelMine & Map_Island_Main exposure!)
	auto AddCaveLight = [&](const FVector& LocalPos, const FLinearColor& Color, float IntensityCd, float Radius, bool bCastShadow = false)
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(RootScene);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetRelativeLocation(LocalPos);
		L->SetLightColor(Color);
		L->SetIntensity(IntensityCd);
		L->SetAttenuationRadius(Radius);
		L->SetCastShadows(bCastShadow);
		L->MaxDrawDistance = 3200.f;
		L->RegisterComponent();
		SpawnedLights.Add(L);
	};

	// Central elevator hall lighting (warm, welcoming hub)
	AddCaveLight(FVector(0.f, 0.f, 295.f), LanternColor, 32.f, 1050.f, false);
	AddCaveLight(FVector(175.f, 175.f, 200.f), LanternColor, 18.f, 750.f, false);
	AddCaveLight(FVector(-175.f, -175.f, 200.f), LanternColor, 18.f, 750.f, false);

	// 8. Rich instanced cave dressing (stalagmites, stalactites, boulders, timber arches, lanterns, carts, crates, crystals)
	for (int32 Y = 0; Y < GridN; ++Y)
	{
		for (int32 X = 0; X < GridN; ++X)
		{
			const FCellData& CD = Cells[CellIdx(X, Y)];
			if (CD.Depth < 0) continue;
			const FVector C = CellCenterLocal(X, Y);
			const float CellH = CD.bIsHall ? (CorridorH + 100.f) : (CD.bIsCavern ? CorridorH + 45.f : CorridorH);

			// Timber arches framing central hall exits
			if (CD.bIsHall)
			{
				for (int32 d = 0; d < 4; ++d)
				{
					const FVector Dir(LabDirX[d], LabDirY[d], 0.f);
					const FTransform T(Dir.Rotation() + FRotator(0.f, 90.f, 0.f), C + Dir * (Half - 25.f), FVector(0.95f, 0.95f, 0.95f));
					TimberArches->AddInstance(T);
				}
				// Starter rails and a minecart heading north out of the hub
				Rails->AddInstance(FTransform(FRotator(0.f, 0.f, 0.f), C + FVector(Half - 60.f, 0.f, 2.f), FVector(0.9f)));
				Minecarts->AddInstance(FTransform(FRotator(0.f, 12.f, 0.f), C + FVector(165.f, -155.f, 2.f), FVector(0.85f)));
				Crates->AddInstance(FTransform(FRotator(0.f, 35.f, 0.f), C + FVector(-175.f, 165.f, 0.f), FVector(0.9f)));
				LanternPosts->AddInstance(FTransform(FRotator(0.f, 45.f, 0.f), C + FVector(175.f, 175.f, 0.f), FVector(0.95f)));
				LanternPosts->AddInstance(FTransform(FRotator(0.f, -135.f, 0.f), C + FVector(-175.f, -175.f, 0.f), FVector(0.95f)));
				continue;
			}

			// Floor boulders & stalagmites tucked along closed walls
			for (int32 d = 0; d < 4; ++d)
			{
				if ((CD.OpenMask & (1 << d)) != 0) continue;
				const FVector Normal(LabDirX[d], LabDirY[d], 0.f);
				const FVector Right(-Normal.Y, Normal.X, 0.f);

				if (Rng.FRand() < 0.55f)
				{
					const float Side = Rng.FRandRange(-Half * 0.65f, Half * 0.65f);
					const float Sc = Rng.FRandRange(0.55f, 0.95f);
					const FVector P = C + Normal * (Half - 68.f) + Right * Side + FVector(0.f, 0.f, -4.f);
					Boulders->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc)));
				}
				if (Rng.FRand() < 0.42f)
				{
					const float Side = Rng.FRandRange(-Half * 0.6f, Half * 0.6f);
					const float Sc = Rng.FRandRange(0.45f, 0.85f);
					const FVector P = C + Normal * (Half - 58.f) + Right * Side + FVector(0.f, 0.f, -2.f);
					Stalagmites->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc)));
				}
			}

			// Ceiling stalactites (inverted stalagmite clusters)
			if (Rng.FRand() < 0.55f)
			{
				const FVector P = C + FVector(Rng.FRandRange(-Half * 0.45f, Half * 0.45f), Rng.FRandRange(-Half * 0.45f, Half * 0.45f), CellH - 12.f);
				const float Sc = Rng.FRandRange(0.45f, 0.80f);
				Stalagmites->AddInstance(FTransform(FRotator(180.f, Rng.FRandRange(0.f, 360.f), 0.f), P, FVector(Sc, Sc, Sc * 1.1f)));
			}

			// Cavern pillar landmarks
			if (CD.bIsCavern && Rng.FRand() < 0.35f)
			{
				const float Sc = Rng.FRandRange(0.70f, 0.92f);
				Pillars->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), C + FVector(0.f, 0.f, -5.f), FVector(Sc, Sc, CellH / 380.f)));
			}

			// Occasional timber arch at corridor intersections for mining-site authenticity
			int32 OpenCount = 0;
			for (int32 d = 0; d < 4; ++d) { if (CD.OpenMask & (1 << d)) OpenCount++; }
			if (OpenCount == 2 && ((CD.OpenMask == 5) || (CD.OpenMask == 10)) && Rng.FRand() < 0.38f)
			{
				const float Yaw = (CD.OpenMask == 5) ? 90.f : 0.f;
				TimberArches->AddInstance(FTransform(FRotator(0.f, Yaw, 0.f), C, FVector(0.92f)));
			}

			// Natural environmental storytelling landmarks (pure sense of direction!)
			if (CD.Depth >= 2 && OpenCount == 1 && Rng.FRand() < 0.40f)
			{
				Crates->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), C + FVector(Rng.FRandRange(-70.f, 70.f), Rng.FRandRange(-70.f, 70.f), 0.f), FVector(0.8f)));
			}
			else if (CD.Depth == 1 && Rng.FRand() < 0.35f)
			{
				Minecarts->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), C + FVector(80.f, 80.f, 2.f), FVector(0.8f)));
			}

			// Shallow corridors get sparse warm lanterns; Depth >= 3 stays DARK so flashlights & navigation matter!
			if (CD.Depth <= 2 && Rng.FRand() < 0.42f)
			{
				const FVector LP = C + FVector(Rng.FRandRange(-90.f, 90.f), Rng.FRandRange(-90.f, 90.f), 0.f);
				LanternPosts->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), LP, FVector(0.85f)));
				AddCaveLight(LP + FVector(0.f, 0.f, 195.f), LanternColor, 22.f, 720.f, false);
			}
			else if (CD.Depth >= 3 && OpenCount == 1 && Rng.FRand() < 0.45f)
			{
				// Subtle dim crystal cluster in selected deep dead-ends as natural landmarks
				const FVector CP = C + FVector(Rng.FRandRange(-60.f, 60.f), Rng.FRandRange(-60.f, 60.f), 0.f);
				Crystals->AddInstance(FTransform(FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f), CP, FVector(0.65f)));
				AddCaveLight(CP + FVector(0.f, 0.f, 85.f), CrystalColor, 8.f, 450.f, false);
			}
		}
	}

	// 9. Server chooses diggable stone pockets (biased toward dead-ends & deeper cells)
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
					if ((CD.OpenMask & (1 << d)) != 0) continue; // only on solid rock walls
					FPocketCand PC;
					PC.X = static_cast<uint8>(X);
					PC.Y = static_cast<uint8>(Y);
					PC.Dir = static_cast<uint8>(d);
					PC.Depth = static_cast<uint8>(CD.Depth);
					// Bias slightly toward dead-ends and mid-to-deep cells
					PC.Score = Rng.RandRange(0, 100) + (OpenCount == 1 ? 35 : 0) + CD.Depth * 8;
					Cands.Add(PC);
				}
			}
		}
		Cands.Sort([](const FPocketCand& A, const FPocketCand& B) { return A.Score > B.Score; });

		TSet<FIntPoint> UsedCells;
		const int32 Target = FMath::Clamp(Set.NumDigPockets, 6, 40);
		for (const FPocketCand& PC : Cands)
		{
			if (Pockets.Num() >= Target) break;
			const FIntPoint Key(PC.X, PC.Y);
			if (UsedCells.Contains(Key) && Pockets.Num() < Target - 4) continue;
			UsedCells.Add(Key);

			FLabyrinthPocketState S;
			S.CellX = PC.X;
			S.CellY = PC.Y;
			S.WallDir = PC.Dir;
			S.Depth = PC.Depth;
			S.HitsTaken = 0;
			S.MaxHits = static_cast<uint8>(FMath::Clamp(Set.HitsPerPocket, 1, 10));
			// Deep pockets occasionally require timber support framing before digging!
			S.bRequiresSupport = (PC.Depth >= 3) && (Rng.FRand() < Set.UnstablePocketChance);
			S.SupportMask = S.bRequiresSupport ? 0 : LabAllPieces;
			S.bBroken = false;
			Pockets.Add(S);
		}
		// Guarantee at least 2 unstable pockets exist when cave is large enough so players can experience support framing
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
	}

	RefreshPocketVisuals();
}

void ADailyLabyrinthMine::RefreshPocketVisuals()
{
	// Destroy old dynamic pocket & ghost components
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

		// Diggable stone pocket mesh (natural boulder mound sitting flush on floor, shrinks as hit)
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
		Rock->SetRelativeLocation(Pos + OutN * (38.f * RemainFrac) + FVector(0.f, 0.f, -4.f));
		Rock->SetRelativeRotation(Rot);
		Rock->SetRelativeScale3D(FVector(1.05f * RemainFrac, 1.05f * RemainFrac, 1.35f * RemainFrac));
		Rock->SetCollisionProfileName(P.bBroken ? TEXT("NoCollision") : TEXT("BlockAll"));
		Rock->SetVisibility(!P.bBroken);
		Rock->RegisterComponent();
		PocketMeshes.Add(Rock);
		PocketCompToIndex.Add(Rock, i);

		// Optional timber support frame for unstable deep pockets (2 posts + 1 beam)
		if (P.bRequiresSupport)
		{
			const FVector FrameBase = Pos + OutN * 88.f;
			// Ceiling loose rubble overhang hinting visually that this pocket needs support
			RubbleOverhangs->AddInstance(FTransform(Rot, FrameBase + FVector(0.f, 0.f, 248.f), FVector(0.75f, 0.75f, 0.45f)));

			const FVector PieceLocs[3] = {
				FrameBase - Right * 112.f,
				FrameBase + Right * 112.f,
				FrameBase + FVector(0.f, 0.f, 215.f)
			};
			const FRotator PieceRots[3] = {
				Rot,
				Rot,
				Rot + FRotator(0.f, 90.f, 0.f)
			};
			const FVector PieceScales[3] = {
				FVector(0.95f, 0.95f, 0.88f),
				FVector(0.95f, 0.95f, 0.88f),
				FVector(0.95f, 0.95f, 0.95f)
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
	if (!HitComp)
	{
		return FText::GetEmpty();
	}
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

void ADailyLabyrinthMine::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner)
	{
		return;
	}

	// Trace what the player is looking at
	FVector ViewLoc;
	FRotator ViewRot;
	Interactor->GetPlayerViewPoint(ViewLoc, ViewRot);
	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, ViewLoc, ViewLoc + ViewRot.Vector() * 420.f, ECC_Visibility, Params) || Hit.GetActor() != this)
	{
		return;
	}

	// Elevator cage bell: regenerate a brand-new unique daily cave!
	if (Hit.GetComponent() == CageMesh)
	{
		Multicast_FX(CageMesh->GetComponentLocation() + FVector(0.f, 0.f, 120.f), 4);
		StartNewDayCave(0);
		return;
	}

	// Optional support frame piece installation
	if (const int32* KeyPtr = GhostCompToKey.Find(Hit.GetComponent()))
	{
		const int32 PocketIdx = (*KeyPtr) / 3;
		const int32 PieceIdx = (*KeyPtr) % 3;
		TryInstallSupportPiece(Interactor, PocketIdx, PieceIdx);
	}
}

bool ADailyLabyrinthMine::TryInstallSupportPiece(AController* Builder, int32 PocketIdx, int32 PieceIdx)
{
	if (!HasAuthority() || !Pockets.IsValidIndex(PocketIdx) || PieceIdx < 0 || PieceIdx > 2)
	{
		return false;
	}
	FLabyrinthPocketState& P = Pockets[PocketIdx];
	if (!P.bRequiresSupport)
	{
		return false;
	}
	const uint8 Bit = static_cast<uint8>(1 << PieceIdx);
	if ((P.SupportMask & Bit) != 0)
	{
		return false;
	}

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
	const FVector FXLoc = GetPocketFrontWorldLocation(PocketIdx);
	Multicast_FX(FXLoc, 3);
	RefreshPocketVisuals();

	if (P.SupportMask == LabAllPieces)
	{
		TellLabPlayer(Prisoner, TEXT("Iskelet tamam! Artik bu gevsek tas cebini guvenle kazabilirsin."), ENotifySeverity::Success);
	}
	return true;
}

void ADailyLabyrinthMine::HandlePickaxeHit(ACH_Prisoner* Miner, UPrimitiveComponent* HitComp, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || !HitComp)
	{
		return;
	}
	const int32* IdxPtr = PocketCompToIndex.Find(HitComp);
	if (!IdxPtr || !Pockets.IsValidIndex(*IdxPtr))
	{
		return;
	}

	const int32 PocketIdx = *IdxPtr;
	FLabyrinthPocketState& P = Pockets[PocketIdx];
	if (P.bBroken)
	{
		return;
	}

	// Server-authoritative distance validation
	if (FVector::Dist(Miner->GetActorLocation(), HitWorldLoc) > 360.f)
	{
		return;
	}

	// Enforce optional support frame on unstable deep pockets
	if (P.bRequiresSupport && P.SupportMask != LabAllPieces)
	{
		Multicast_FX(HitWorldLoc, 5);
		TellLabPlayer(Miner, TEXT("Tavan gevsek! Kazmadan once onundeki iskeleti kur ([E] ile 2 direk + 1 kiris)."), ENotifySeverity::Warning);
		return;
	}

	const FLabyrinthMineRow& Set = Settings();
	P.HitsTaken = static_cast<uint8>(FMath::Min<int32>(P.MaxHits, P.HitsTaken + 1));

	// Every blow yields plain stone (no ore veins!)
	AwardStone(Miner, FMath::Max(1, Set.StonePerHit), HitWorldLoc);

	if (P.HitsTaken >= P.MaxHits)
	{
		P.bBroken = true;
		Multicast_FX(HitWorldLoc, 2);
		if (Set.StoneBonusOnBreak > 0)
		{
			AwardStone(Miner, Set.StoneBonusOnBreak, HitWorldLoc);
		}

		// Compute depth-scaled chance for a valuable or absurd surprise drop
		const float DepthAlpha = MaxDepthFound > 1 ? static_cast<float>(P.Depth - 1) / static_cast<float>(MaxDepthFound - 1) : 0.f;
		const float LootChance = FMath::Clamp(Set.BaseLootChance + Set.DeepLootChanceBonus * DepthAlpha, 0.f, 0.96f);

		if (FMath::FRand() <= LootChance)
		{
			FVector LocalPos, LocalOutN;
			FRotator LocalRot;
			ComputePocketTransform(P, LocalPos, LocalOutN, LocalRot);
			const FVector WorldOutN = GetActorTransform().TransformVectorNoScale(LocalOutN).GetSafeNormal();
			const FVector SpawnLoc = GetActorTransform().TransformPosition(LocalPos + LocalOutN * 115.f + FVector(0.f, 0.f, 60.f));
			SpawnRewardForPocket(P, Miner, SpawnLoc, WorldOutN);
		}
		else
		{
			TellLabPlayer(Miner, TEXT("Tas kirildi — bu sefer icinden sadece bolca moloz cikti."), ENotifySeverity::Info);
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
	if (!Miner || Amount <= 0)
	{
		return;
	}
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
	// Fallback: drop physical stone pickup if stash is full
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
	if (!LootTable)
	{
		return;
	}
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
	if (Eligible.Num() == 0 || TotalWeight <= 0.f)
	{
		return;
	}

	float Pick = FMath::FRandRange(0.f, TotalWeight);
	const FLabyrinthLootRow* Chosen = Eligible.Last();
	for (const FLabyrinthLootRow* R : Eligible)
	{
		Pick -= R->Weight;
		if (Pick <= 0.f)
		{
			Chosen = R;
			break;
		}
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;

	if (Chosen->LootKind == ELabyrinthLootKind::AbsurdProp)
	{
		// Place interactive absurd prop (SnareDrum, Airhorn, Radio, etc.) on the cave floor in front of the broken pocket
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
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	switch (Kind)
	{
	case 0: // pick hit
		ARYRockChips::Spawn(this, WorldLoc, SoilMat ? SoilMat.Get() : RockMat.Get(), 7);
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, WorldLoc, 1.f, FMath::FRandRange(0.92f, 1.1f));
		break;
	case 2: // pocket broken
		ARYRockChips::Spawn(this, WorldLoc, SoilMat ? SoilMat.Get() : RockMat.Get(), 14);
		URYTactileFX::Puff(this, WorldLoc, FVector::UpVector, FLinearColor(0.32f, 0.28f, 0.24f), 1.8f);
		UGameplayStatics::PlaySoundAtLocation(this, BreakSound, WorldLoc, 1.f, FMath::FRandRange(0.9f, 1.08f));
		break;
	case 3: // support timber installed
		UGameplayStatics::PlaySoundAtLocation(this, HammerSound, WorldLoc, 1.f, FMath::FRandRange(0.95f, 1.05f));
		break;
	case 4: // elevator bell (new day cave)
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, WorldLoc, 1.f, 1.f);
		break;
	case 5: // blocked unstable ceiling warning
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
	if (!HasAuthority() || !Miner || !PocketMeshes.IsValidIndex(PocketIdx) || !Pockets.IsValidIndex(PocketIdx))
	{
		return false;
	}
	UStaticMeshComponent* Comp = PocketMeshes[PocketIdx].Get();
	if (!Comp)
	{
		return false;
	}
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
