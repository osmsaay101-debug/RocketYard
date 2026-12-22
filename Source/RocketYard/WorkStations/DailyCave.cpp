#include "WorkStations/DailyCave.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Async/ParallelFor.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Async/Async.h"
#include "HAL/IConsoleManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	const FLinearColor CaveDust(0.36f, 0.31f, 0.26f);
	const FLinearColor PaleDust(0.62f, 0.55f, 0.43f);
	const FLinearColor QuickGasColor(0.92f, 0.82f, 0.05f); // yellow
	const FLinearColor HeavyGasColor(0.55f, 0.16f, 0.95f); // purple

	float SteadyLight(FDailyCaveLayout::ELight Kind)
	{
		return Kind == FDailyCaveLayout::ELight::HeavyVent ? 38.f : 22.f; // candela; purple looks darker to the eye
	}

	const FLinearColor& GasColorOf(ECaveRoom Kind) { return Kind == ECaveRoom::HeavyGas ? HeavyGasColor : QuickGasColor; }
	constexpr float FallSeconds = 0.55f;
	constexpr float ShardSeconds = 9.f;
	/** The falling stones come this long after the tremor began */
	constexpr float StonesAfter = 1.4f;
	/** The cradle of the scale goes up, waits, comes down */
	constexpr float TipUp = 1.3f;
	constexpr float TipWait = 0.9f;
	constexpr float TipDown = 1.2f;
	constexpr float TipAngle = 58.f;

	void TellMiner(const APawn* Prisoner, const FString& Text, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

ADailyCave::ADailyCave()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;

	auto Mesh = [](const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<UStaticMesh>(Path).Object; };
	auto Look = [](const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<UMaterialInterface>(Path).Object; };
	auto Sound = [](const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<USoundBase>(Path).Object; };
	auto Table = [](const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<UDataTable>(Path).Object; };

	WallMaterial = Look(TEXT("/Game/Art/Cave/Materials/M_LabCave_Rock.M_LabCave_Rock"));
	RockMaterial = Look(TEXT("/Game/Art/DailyCave/M_BreakRock.M_BreakRock"));
	FlameMaterial = Look(TEXT("/Game/Art/DailyCave/M_CaveGas_Glow.M_CaveGas_Glow"));
	ShardsMesh = Mesh(TEXT("/Game/Art/DailyCave/SM_BreakRock_Shards.SM_BreakRock_Shards"));
	PickSound = Sound(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	BreakSound = Sound(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	BellSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	SettingsTable = Table(TEXT("/Game/Data/DT_DailyCave.DT_DailyCave"));
	DaysTable = Table(TEXT("/Game/Data/DT_CaveDays.DT_CaveDays"));
	LuckTable = Table(TEXT("/Game/Data/DT_CaveLuck.DT_CaveLuck"));

	CageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CageMesh"));
	CageMesh->SetupAttachment(RootScene);
	CageMesh->SetStaticMesh(Mesh(TEXT("/Game/Art/DailyCave/SM_CaveCage.SM_CaveCage")));
	CageMesh->SetRelativeLocation(FVector(0.f, 0.f, FDailyCaveLayout::StationZ));
	CageMesh->SetCollisionProfileName(TEXT("BlockAll"));
	CageLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CageLight"));
	CageLight->SetupAttachment(CageMesh);
	CageLight->SetRelativeLocation(FVector(-40.f, 0.f, 225.f));
	CageLight->SetIntensityUnits(ELightUnits::Candelas);
	CageLight->SetIntensity(9.f);
	CageLight->SetAttenuationRadius(520.f);
	CageLight->SetLightColor(FLinearColor(1.f, 0.66f, 0.36f));
	CageLight->SetCastShadows(false);

	auto Fixed = [this, &Mesh](const TCHAR* Name, const TCHAR* Asset, USceneComponent* Parent, const FVector& At, float Yaw)
	{
		UStaticMeshComponent* M = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(Parent);
		M->SetStaticMesh(Mesh(*FString::Printf(TEXT("/Game/Art/DailyCave/%s.%s"), Asset, Asset)));
		M->SetRelativeLocationAndRotation(At, FRotator(0.f, Yaw, 0.f));
		M->SetCollisionProfileName(TEXT("BlockAll"));
		return M;
	};
	constexpr float Station = FDailyCaveLayout::StationZ;
	LeverMeshes.Add(Fixed(TEXT("LeverInCage"), TEXT("SM_CaveCage_Lever"), CageMesh, FVector(119.4f, 138.1f, 143.f), -90.f));
	LeverMeshes.Add(Fixed(TEXT("LeverInHall"), TEXT("SM_CaveCage_Lever"), RootScene, FDailyCaveLayout::CallPost + FVector(13.f, 0.f, 128.f), 0.f));
	LeverMeshes.Add(Fixed(TEXT("LeverAtStation"), TEXT("SM_CaveCage_Lever"), RootScene, FDailyCaveLayout::CallPost + FVector(13.f, 0.f, Station + 136.f), 0.f));
	DeckMesh = Fixed(TEXT("StationDeck"), TEXT("SM_CaveStation_Deck"), RootScene, FVector(0.f, 0.f, Station), 0.f);
	ChuteMesh = Fixed(TEXT("Chute"), TEXT("SM_CaveChute"), RootScene, FVector(470.f, 150.f, Station + 8.f), -90.f);
	CradleMesh = Fixed(TEXT("ChuteCradle"), TEXT("SM_CaveChute_Cradle"), ChuteMesh, FVector(-62.f, 0.f, 62.f), 0.f);

	// G-46: the rope the cage hangs from, and the winch over it where the station stands in a room of the map
	auto Hanging = [this, &Mesh](const TCHAR* Name, const TCHAR* Asset)
	{
		UStaticMeshComponent* M = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		M->SetupAttachment(RootScene);
		M->SetStaticMesh(Mesh(*FString::Printf(TEXT("/Game/Art/MineElevator/%s.%s"), Asset, Asset)));
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		return M;
	};
	CableMesh = Hanging(TEXT("CageRope"), TEXT("SM_MineWinch_Cable"));
	WinchMesh = Hanging(TEXT("WinchFrame"), TEXT("SM_MineWinch_Frame"));
	WinchMesh->SetRelativeLocation(FVector(0.f, 0.f, Station + WinchFoot));
	PulleyMesh = Hanging(TEXT("WinchPulley"), TEXT("SM_MineWinch_Pulley"));
	PulleyMesh->SetRelativeLocation(FVector(0.f, 0.f, Station + WinchFoot + WinchAxle));

	static const TCHAR* RockNames[NumRockMeshes] = { TEXT("S1"), TEXT("S2"), TEXT("M1"), TEXT("M2"), TEXT("L1"), TEXT("L2") };
	for (int32 i = 0; i < NumRockMeshes; ++i)
	{
		UInstancedStaticMeshComponent* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(*FString::Printf(TEXT("Rocks_%s"), RockNames[i]));
		C->SetupAttachment(RootScene);
		C->SetStaticMesh(Mesh(*FString::Printf(TEXT("/Game/Art/DailyCave/SM_BreakRock_%s.SM_BreakRock_%s"), RockNames[i], RockNames[i])));
		C->SetCollisionProfileName(TEXT("BlockAll"));
		RockMeshes.Add(C);
	}

	struct FPropInfo { const TCHAR* Name; const TCHAR* Path; bool bSolid; bool bShadow; };
	static const FPropInfo Infos[static_cast<int32>(ECaveProp::Count)] = {
		{ TEXT("Rails"), TEXT("/Game/Art/DailyCave/SM_CaveRail_Short.SM_CaveRail_Short"), false, false },
		{ TEXT("BrokenRails"), TEXT("/Game/Art/DailyCave/SM_CaveRail_Broken.SM_CaveRail_Broken"), false, false },
		{ TEXT("Arches"), TEXT("/Game/Art/Cave/SM_Cave_TimberArch.SM_Cave_TimberArch"), false, true },
		{ TEXT("Posts"), TEXT("/Game/Art/MineElevator/SM_MineTimber_Post.SM_MineTimber_Post"), false, true },
		{ TEXT("Beams"), TEXT("/Game/Art/MineElevator/SM_MineTimber_Beam.SM_MineTimber_Beam"), false, true },
		{ TEXT("Lamps"), TEXT("/Game/Art/MineElevator/SM_MineTimber_Lamp.SM_MineTimber_Lamp"), false, false },
		{ TEXT("BlueLamps"), TEXT("/Game/Art/MineElevator/SM_MineTimber_Lamp.SM_MineTimber_Lamp"), false, false },
		{ TEXT("LanternPosts"), TEXT("/Game/Art/Cave/SM_Cave_LanternPost.SM_Cave_LanternPost"), false, true },
		{ TEXT("BlueLanternPosts"), TEXT("/Game/Art/Cave/SM_Cave_LanternPost.SM_Cave_LanternPost"), false, true },
		{ TEXT("Stalagmites"), TEXT("/Game/Art/Cave/SM_Cave_StalagmiteCluster.SM_Cave_StalagmiteCluster"), true, true },
		{ TEXT("Pillars"), TEXT("/Game/Art/Cave/SM_Cave_RockPillar.SM_Cave_RockPillar"), true, true },
		{ TEXT("Crates"), TEXT("/Game/Art/Cave/SM_Cave_CrateStack.SM_Cave_CrateStack"), true, true },
		{ TEXT("Sacks"), TEXT("/Game/Art/DailyCave/SM_CaveSack_Pile.SM_CaveSack_Pile"), true, true },
		{ TEXT("QuickVents"), TEXT("/Game/Art/DailyCave/SM_Cave_GasVent.SM_Cave_GasVent"), false, false },
		{ TEXT("HeavyVents"), TEXT("/Game/Art/DailyCave/SM_Cave_GasVent.SM_Cave_GasVent"), false, false },
		{ TEXT("Levers"), TEXT("/Game/Art/DailyCave/SM_CaveSwitch_Lever.SM_CaveSwitch_Lever"), true, true },
	};
	for (const FPropInfo& Info : Infos)
	{
		UInstancedStaticMeshComponent* C = CreateDefaultSubobject<UInstancedStaticMeshComponent>(Info.Name);
		C->SetupAttachment(RootScene);
		C->SetStaticMesh(Mesh(Info.Path));
		if (Info.bSolid)
		{
			C->SetCollisionProfileName(TEXT("BlockAll"));
		}
		else
		{
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
		C->SetCastShadow(Info.bShadow);
		PropMeshes.Add(C);
	}

	UStaticMesh* CartAsset = Mesh(TEXT("/Game/Art/Cave/SM_Cave_Minecart.SM_Cave_Minecart"));
	for (int32 i = 0; i < MaxCarts; ++i)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Cart_%d"), i));
		C->SetupAttachment(RootScene);
		C->SetStaticMesh(CartAsset);
		C->SetCollisionProfileName(TEXT("BlockAll"));
		CartMeshes.Add(C);
	}
	for (int32 i = 0; i < MaxFogs; ++i)
	{
		ULocalFogVolumeComponent* C = CreateDefaultSubobject<ULocalFogVolumeComponent>(*FString::Printf(TEXT("GasFog_%d"), i));
		C->SetupAttachment(RootScene);
		C->RadialFogExtinction = 0.5f;
		C->HeightFogExtinction = 0.6f;
		C->HeightFogFalloff = 500.f;
		C->HeightFogOffset = -0.1f;
		C->SetVisibility(false);
		GasFogs.Add(C);
	}
}

void ADailyCave::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADailyCave, State);
	DOREPLIFETIME(ADailyCave, Works);
	DOREPLIFETIME(ADailyCave, MineCart);
}

ADailyCave* ADailyCave::Get(const UWorld* World)
{
	if (World)
	{
		for (TActorIterator<ADailyCave> It(World); It; ++It)
		{
			return *It;
		}
	}
	return nullptr;
}

// =====================================================================================================================
// Tables
// =====================================================================================================================

const FDailyCaveRow& ADailyCave::Settings() const
{
	static const FDailyCaveRow Fallback;
	const FDailyCaveRow* Found = SettingsTable ? SettingsTable->FindRow<FDailyCaveRow>(TEXT("Default"), TEXT("DailyCave"), false) : nullptr;
	return Found ? *Found : Fallback;
}

const FCaveDayRow& ADailyCave::DayRow(int32 Day) const
{
	static const FCaveDayRow Fallback;
	if (DaysTable)
	{
		TArray<FCaveDayRow*> Rows;
		DaysTable->GetAllRows<FCaveDayRow>(TEXT("DailyCave"), Rows);
		if (Rows.Num() > 0)
		{
			return *Rows[FMath::Max(0, Day - 1) % Rows.Num()];
		}
	}
	return Fallback;
}

const TArray<const FCaveLuckRow*>& ADailyCave::LuckRows() const
{
	LuckCache.Reset();
	if (LuckTable)
	{
		TArray<FCaveLuckRow*> Rows;
		LuckTable->GetAllRows<FCaveLuckRow>(TEXT("DailyCave"), Rows);
		for (const FCaveLuckRow* Row : Rows)
		{
			LuckCache.Add(Row);
		}
	}
	return LuckCache;
}

FDailyCaveOrder ADailyCave::OrderFor(int32 Day, int32 Seed) const
{
	const FCaveDayRow& Kind = DayRow(Day);
	FDailyCaveOrder Order;
	Order.Seed = Seed;
	Order.RockCount = FMath::Clamp(Settings().RockCount, 10, 220);
	Order.GasRooms = FMath::Clamp(Kind.GasRooms, 0, static_cast<int32>(MaxFogs));
	Order.OldCarts = FMath::Clamp(Kind.OldCarts, 0, static_cast<int32>(MaxCarts));
	Order.SideRailChance = Kind.SideRailChance;
	Order.SideTimberChance = Kind.SideTimberChance;
	Order.TimberEveryCm = Kind.TimberEveryCm;
	Order.LooseStones = FMath::Clamp(Kind.LooseStones, 0, 60);
	Order.bStationInRoom = bStationInRoom;
	return Order;
}

float ADailyCave::Now() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : (World ? World->GetTimeSeconds() : 0.f);
}

// =====================================================================================================================
// A new day
// =====================================================================================================================

void ADailyCave::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		RunSeed = FMath::RandRange(1, 1000000);
		const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
		NewDay(GS ? GS->CurrentDay : 1);
		MineCart = GetWorld()->SpawnActor<ABrakeCart>(ABrakeCart::StaticClass(), GetActorTransform());
		if (MineCart)
		{
			MineCart->AddTickPrerequisiteActor(this);
			MineCart->StartIn(this);
		}
		GetWorldTimerManager().SetTimer(StepTimer, this, &ADailyCave::ServerStep, 0.25f, true);
	}
	else if (State.Seed != 0)
	{
		Build(true);
	}
	else
	{
		// The hall is the same every day: something to stand on until the server's seed arrives
		State.Day = 1;
		State.Seed = 1;
		Build(true);
	}
}

void ADailyCave::OnRep_State()
{
	if (!HasActorBegunPlay() || State.Seed == 0)
	{
		return; // BeginPlay builds it
	}
	if (State.Seed != BuiltSeed || State.Day != BuiltDay)
	{
		Build(false);
	}
	else
	{
		ShowChanges();
	}
}

void ADailyCave::Changed()
{
	ForceNetUpdate();
	OnRep_State(); // does not run by itself on the server
}

void ADailyCave::NewDay(int32 Day)
{
	State = FDailyCaveState();
	State.Day = FMath::Max(1, Day);
	State.Seed = static_cast<int32>(HashCombine(GetTypeHash(RunSeed), GetTypeHash(State.Day * 7919)) & 0x7fffffff) | 1;
	BlowsTaken.Reset();
	Landing.Reset();
	InGas.Reset();
	StonesFallAt = 0.f;
	const float Every = DayRow(State.Day).TremorEverySeconds;
	NextTremorAt = Every > 0.f ? Now() + 0.4f * Every : 0.f;

	const bool bFirst = BuiltSeed == 0;
	Build(bFirst);
	State.Broken.Init(0, (Layout->Rocks.Num() + 7) / 8);
	State.Fallen.Init(0, (Layout->Rocks.Num() + 7) / 8);
	ShownBroken = State.Broken;
	ShownFallen = State.Fallen;
	if (MineCart)
	{
		MineCart->ResetForDay();
	}
	ForceNetUpdate();
	if (!bFirst)
	{
		BringEverybodyToHall();
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			const APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
			if (PC && PC->GetPawn() && IsInCave(PC->GetPawn()->GetActorLocation(), false))
			{
				const FCaveDayRow& Kind = DayRow(State.Day);
				TellMiner(PC->GetPawn(), FString::Printf(TEXT("%s! %s"), *Kind.DisplayName, *Kind.Notice), ENotifySeverity::Info);
			}
		}
	}
	UE_LOG(LogTemp, Log, TEXT("[G-43] day %d seed %d: %d rooms, %d corridors, %d rocks"), State.Day, State.Seed, Layout->Rooms.Num(), Layout->Corridors.Num(), Layout->Rocks.Num());
}

bool ADailyCave::IsInCave(const FVector& WorldLoc, bool bOutsideHall) const
{
	const FVector P = GetActorTransform().InverseTransformPosition(WorldLoc);
	const bool bInside = P.X > -760.0 && P.X < 7100.0 && FMath::Abs(P.Y) < 3560.0 && P.Z > -1600.0 && P.Z < FDailyCaveLayout::StationZ + 520.0;
	const bool bStation = P.Z > 520.0; // the shaft and the upper station stay the same like the hall
	if (bInside && bStation && (P.X < -260.0 || P.X > 900.0 || FMath::Abs(P.Y) > 600.0))
	{
		return false; // G-46: over the cave, outside the station: somebody on the island's ground
	}
	return bInside && (!bOutsideHall || (!bStation && (P.Size2D() > FDailyCaveLayout::HallRadius - 70.f || P.Z < -60.0)));
}

void ADailyCave::BringEverybodyToHall()
{
	auto Spot = [this](int32 i)
	{
		// Round the cage, away from the freight behind it
		const float Angle = FMath::DegreesToRadians(-118.f + 34.f * (i % 8));
		return GetActorTransform().TransformPosition(FVector(FMath::Cos(Angle) * 290.f, FMath::Sin(Angle) * 290.f, 108.f + 5.f * (i / 8)));
	};
	int32 Next = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (IsInCave(It->GetActorLocation(), true))
		{
			It->TeleportTo(Spot(Next++), It->GetActorRotation(), false, true);
		}
	}
	// What lay on the old floor would be inside the new rock
	for (TActorIterator<AItemPickupActor> It(GetWorld()); It; ++It)
	{
		if (IsInCave(It->GetActorLocation(), true))
		{
			It->SetActorLocation(Spot(Next++) - FVector(0.0, 0.0, 70.0), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
}

FVector ADailyCave::GetHallWakeLocation() const
{
	return GetActorTransform().TransformPosition(FVector(-270.f, FMath::FRandRange(-60.f, 60.f), 110.f));
}

// =====================================================================================================================
// Rock meshes
// =====================================================================================================================

namespace
{
	constexpr float CaveStep = 35.f;
	constexpr int32 ChunkCells = 20;
	constexpr int32 ChunksX = 11;
	constexpr int32 ChunksY = 10;
	constexpr int32 FirstCellX = -20;
	constexpr int32 FirstCellY = -100;

	const FIntVector CaveCorners[8] = { {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0}, {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1} };
	/** One cell as six tetrahedra round the same diagonal */
	const int32 CaveTets[6][4] = { {0,5,1,6}, {0,1,2,6}, {0,2,3,6}, {0,3,7,6}, {0,7,4,6}, {0,4,5,6} };
}

void ADailyCave::ShapeChunk(const FDailyCaveLayout& Plan, int32 Chunk, FChunkShape& Out)
{
	const int32 FromX = FirstCellX + (Chunk % ChunksX) * ChunkCells;
	const int32 FromY = FirstCellY + (Chunk / ChunksX) * ChunkCells;
	TArray<int32> Segments, Rooms;
	float Low = 0.f;
	float High = 0.f;
	const FBox2D Area(FVector2D(FromX - 1, FromY - 1) * CaveStep, FVector2D(FromX + ChunkCells + 1, FromY + ChunkCells + 1) * CaveStep);
	if (!Plan.Gather(Area, Segments, Rooms, Low, High))
	{
		return;
	}
	const FIntVector From(FromX, FromY, FMath::FloorToInt((Low - 40.f) / CaveStep));
	int32 TopCell = FMath::CeilToInt((High + 130.f) / CaveStep);
	if (Plan.bStationInRoom)
	{
		TopCell = FMath::Min(TopCell, FMath::FloorToInt((FDailyCaveLayout::StationZ - 24.f) / CaveStep)); // the shaft stays open: it ends inside the floor of the room above
	}
	const FIntVector To(FromX + ChunkCells, FromY + ChunkCells, TopCell);

	// One node more on every side, for the normals
	const FIntVector Size(To.X - From.X + 3, To.Y - From.Y + 3, To.Z - From.Z + 3);
	TArray<float> Rock;
	Rock.SetNumUninitialized(Size.X * Size.Y * Size.Z);
	auto Index = [&Size](int32 X, int32 Y, int32 Z) { return (Z * Size.Y + Y) * Size.X + X; };
	for (int32 Z = 0; Z < Size.Z; ++Z)
	{
		for (int32 Y = 0; Y < Size.Y; ++Y)
		{
			for (int32 X = 0; X < Size.X; ++X)
			{
				Rock[Index(X, Y, Z)] = Plan.RockAt(FVector(From.X + X - 1, From.Y + Y - 1, From.Z + Z - 1) * CaveStep, Segments, Rooms);
			}
		}
	}

	TMap<uint64, int32> Known; // vertices shared by triangles that project the texture along the same axis
	auto Gradient = [&](const FIntVector& N)
	{
		return FVector(Rock[Index(N.X + 1, N.Y, N.Z)] - Rock[Index(N.X - 1, N.Y, N.Z)],
			Rock[Index(N.X, N.Y + 1, N.Z)] - Rock[Index(N.X, N.Y - 1, N.Z)],
			Rock[Index(N.X, N.Y, N.Z + 1)] - Rock[Index(N.X, N.Y, N.Z - 1)]);
	};
	struct FEdgePoint
	{
		FVector P;
		FVector N;
		uint32 A = 0;
		uint32 B = 0;
	};
	auto Cut = [&](const FIntVector& NA, const FIntVector& NB)
	{
		const int32 IA = Index(NA.X, NA.Y, NA.Z);
		const int32 IB = Index(NB.X, NB.Y, NB.Z);
		const float RA = Rock[IA];
		const float RB = Rock[IB];
		const float T = FMath::IsNearlyEqual(RA, RB) ? 0.5f : FMath::Clamp(RA / (RA - RB), 0.02f, 0.98f);
		FEdgePoint E;
		E.P = (FVector(From) - FVector::OneVector + FMath::Lerp(FVector(NA), FVector(NB), T)) * CaveStep;
		E.N = -FMath::Lerp(Gradient(NA), Gradient(NB), T).GetSafeNormal(); // out of the rock, into the air
		E.A = FMath::Min(IA, IB);
		E.B = FMath::Max(IA, IB);
		return E;
	};
	auto Emit = [&](const FEdgePoint& A, const FEdgePoint& B, const FEdgePoint& C)
	{
		const FVector Face = FVector::CrossProduct(B.P - A.P, C.P - A.P);
		if (Face.SizeSquared() < 1e-3)
		{
			return;
		}
		const FVector Mean = A.N + B.N + C.N;
		const bool bFlip = FVector::DotProduct(Face, Mean) > 0.0; // the engine sees the front where the corners run clockwise
		const FVector AbsN = Mean.GetAbs();
		const int32 Axis = AbsN.Z >= AbsN.X && AbsN.Z >= AbsN.Y ? 2 : (AbsN.X >= AbsN.Y ? 0 : 1);
		const bool bNegative = Mean[Axis] < 0.0;
		auto Vertex = [&](const FEdgePoint& E)
		{
			const uint64 Key = (static_cast<uint64>(E.A) << 34) | (static_cast<uint64>(E.B) << 4) | (Axis * 2 + (bNegative ? 1 : 0));
			if (const int32* Found = Known.Find(Key))
			{
				return *Found;
			}
			const int32 New = Out.Vertices.Add(E.P);
			Out.Normals.Add(E.N);
			switch (Axis)
			{
			case 0:
				Out.UVs.Add(FVector2D(E.P.Y, E.P.Z) / 260.f);
				Out.Tangents.Add(FProcMeshTangent(FVector::YAxisVector, bNegative));
				break;
			case 1:
				Out.UVs.Add(FVector2D(E.P.X, E.P.Z) / 260.f);
				Out.Tangents.Add(FProcMeshTangent(FVector::XAxisVector, !bNegative));
				break;
			default:
				Out.UVs.Add(FVector2D(E.P.X, E.P.Y) / 260.f);
				Out.Tangents.Add(FProcMeshTangent(FVector::XAxisVector, bNegative));
				break;
			}
			Known.Add(Key, New);
			return New;
		};
		Out.Triangles.Add(Vertex(A));
		Out.Triangles.Add(Vertex(bFlip ? C : B));
		Out.Triangles.Add(Vertex(bFlip ? B : C));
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
					Val[C] = Rock[Index(X + CaveCorners[C].X, Y + CaveCorners[C].Y, Z + CaveCorners[C].Z)];
					NumRock += Val[C] >= 0.f ? 1 : 0;
				}
				if (NumRock == 0 || NumRock == 8)
				{
					continue;
				}
				for (const int32(&Tet)[4] : CaveTets)
				{
					int32 In[4], Air[4], NumIn = 0, NumAir = 0;
					for (const int32 C : Tet)
					{
						if (Val[C] >= 0.f) { In[NumIn++] = C; }
						else { Air[NumAir++] = C; }
					}
					auto On = [&](int32 A, int32 B) { return Cut(Cell + CaveCorners[A], Cell + CaveCorners[B]); };
					if (NumIn == 1)
					{
						Emit(On(In[0], Air[0]), On(In[0], Air[1]), On(In[0], Air[2]));
					}
					else if (NumIn == 3)
					{
						Emit(On(Air[0], In[0]), On(Air[0], In[1]), On(Air[0], In[2]));
					}
					else if (NumIn == 2)
					{
						const FEdgePoint P00 = On(In[0], Air[0]);
						const FEdgePoint P01 = On(In[0], Air[1]);
						const FEdgePoint P10 = On(In[1], Air[0]);
						const FEdgePoint P11 = On(In[1], Air[1]);
						Emit(P00, P01, P11);
						Emit(P00, P11, P10);
					}
				}
			}
		}
	}
}

void ADailyCave::ShowChunk(int32 Index, const FChunkShape& Shape, bool bAsync)
{
	UProceduralMeshComponent* C = Chunks[Index];
	// The old floor stays solid until the new one is cooked; the very first one has to be solid at once
	C->bUseAsyncCooking = bAsync;
	if (Shape.Triangles.Num() == 0)
	{
		C->ClearAllMeshSections();
		return;
	}
	C->CreateMeshSection_LinearColor(0, Shape.Vertices, Shape.Triangles, Shape.Normals, Shape.UVs, {}, Shape.Tangents, true);
	C->SetMaterial(0, WallLook ? static_cast<UMaterialInterface*>(WallLook) : WallMaterial.Get());
}

void ADailyCave::Build(bool bAtOnce)
{
	BuiltDay = State.Day;
	BuiltSeed = State.Seed;
	Layout = MakeShared<FDailyCaveLayout>();
	Layout->Make(OrderFor(State.Day, State.Seed));

	while (Chunks.Num() < ChunksX * ChunksY)
	{
		// Same name on every machine: characters stand on these, and the server's corrections name what they stand on
		UProceduralMeshComponent* C = NewObject<UProceduralMeshComponent>(this, *FString::Printf(TEXT("CaveRock_%d"), Chunks.Num()));
		C->SetNetAddressable();
		C->SetupAttachment(RootScene);
		C->bUseComplexAsSimpleCollision = true;
		C->SetCollisionProfileName(TEXT("BlockAll"));
		C->RegisterComponent();
		Chunks.Add(C);
	}
	if (!WallLook && WallMaterial)
	{
		WallLook = UMaterialInstanceDynamic::Create(WallMaterial, this);
	}
	if (WallLook)
	{
		WallLook->SetVectorParameterValue(TEXT("Tint"), DayRow(State.Day).WallTint);
	}

	Waiting.Reset();
	// Later days are worked out beside the game (about 0.3 s of work), so that nobody's picture stops; a job of an older day is dropped
	Shaping = MakeShared<FShaping>();
	Shaping->Shapes.SetNum(Chunks.Num());
	auto Work = [Job = Shaping, Plan = Layout]()
	{
		const double Start = FPlatformTime::Seconds();
		ParallelFor(Job->Shapes.Num(), [&Job, &Plan](int32 i)
		{
			Job->Shapes[i] = MakeShared<FChunkShape>();
			ShapeChunk(*Plan, i, *Job->Shapes[i]);
		});
		Job->Milliseconds = (FPlatformTime::Seconds() - Start) * 1000.0;
		Job->bDone = true;
	};
	if (bAtOnce)
	{
		Work();
		TakeShapes(true);
	}
	else
	{
		Async(EAsyncExecution::ThreadPool, MoveTemp(Work));
	}
	ShowDay();
}

void ADailyCave::TakeShapes(bool bAtOnce)
{
	int32 Triangles = 0;
	for (int32 i = 0; i < Shaping->Shapes.Num(); ++i)
	{
		Triangles += Shaping->Shapes[i]->Triangles.Num() / 3;
		if (bAtOnce)
		{
			ShowChunk(i, *Shaping->Shapes[i], false);
		}
		else
		{
			Waiting.Add({ i, Shaping->Shapes[i] });
		}
	}
	if (!bAtOnce)
	{
		// The hall first: everybody is there
		Waiting.Sort([](const TPair<int32, TSharedPtr<FChunkShape>>& A, const TPair<int32, TSharedPtr<FChunkShape>>& B)
		{
			auto Far = [](int32 i) { return FMath::Square((i % ChunksX) - 0.5f) + FMath::Square((i / ChunksX) - 4.5f); };
			return Far(A.Key) > Far(B.Key); // taken from the end
		});
	}
	UE_LOG(LogTemp, Log, TEXT("[G-43] cave of day %d worked out in %.0f ms, %d triangles"), State.Day, Shaping->Milliseconds, Triangles);
	Shaping.Reset();
}

// =====================================================================================================================
// What stands in it
// =====================================================================================================================

FTransform ADailyCave::RockTransform(int32 Rock) const
{
	const FCaveRock& R = Layout->Rocks[Rock];
	return FTransform(FRotator(0.f, R.Yaw, 0.f), R.At, FVector(R.Scale));
}

void ADailyCave::AddRock(int32 Rock)
{
	const FCaveRock& R = Layout->Rocks[Rock];
	RockMeshes[R.Size * 2 + R.Variant]->AddInstance(RockTransform(Rock), false);
}

void ADailyCave::RemoveRock(int32 Rock)
{
	const FCaveRock& R = Layout->Rocks[Rock];
	UInstancedStaticMeshComponent* C = RockMeshes[R.Size * 2 + R.Variant];
	for (int32 i = C->GetInstanceCount() - 1; i >= 0; --i)
	{
		FTransform T;
		if (C->GetInstanceTransform(i, T, false) && FVector::DistSquared(T.GetLocation(), R.At) < 4.0)
		{
			C->RemoveInstance(i);
			return;
		}
	}
}

void ADailyCave::ShowDay()
{
	const FCaveDayRow& Kind = DayRow(State.Day);
	for (FMovingRock& M : Moving)
	{
		if (M.Mesh.IsValid()) { M.Mesh->DestroyComponent(); }
		if (M.Light.IsValid()) { M.Light->DestroyComponent(); }
	}
	Moving.Reset();

	for (UInstancedStaticMeshComponent* C : RockMeshes)
	{
		C->ClearInstances();
	}
	for (int32 i = 0; i < Layout->Rocks.Num(); ++i)
	{
		if (!Bit(State.Broken, i) && (!Layout->Rocks[i].bLoose || Bit(State.Fallen, i)))
		{
			AddRock(i);
		}
	}
	ShownBroken = State.Broken;
	ShownFallen = State.Fallen;

	for (int32 i = 0; i < PropMeshes.Num(); ++i)
	{
		PropMeshes[i]->ClearInstances();
		PropMeshes[i]->AddInstances(Layout->Props[i], false);
	}

	// Lanterns: some always burn blue (gas is near), on a day with blue light all of them do
	const bool bAllBlue = Kind.LampColor.B > Kind.LampColor.R;
	const FLinearColor Blue = bAllBlue ? Kind.LampColor : FLinearColor(0.22f, 0.48f, 1.f);
	if (!BlueFlame && FlameMaterial)
	{
		BlueFlame = UMaterialInstanceDynamic::Create(FlameMaterial, this);
		BlueFlame->SetScalarParameterValue(TEXT("Glow"), 9.f);
	}
	if (BlueFlame)
	{
		BlueFlame->SetVectorParameterValue(TEXT("Color"), Blue);
	}
	auto Vents = [this](TObjectPtr<UMaterialInstanceDynamic>& Glow, ECaveProp Prop, const FLinearColor& Color)
	{
		UInstancedStaticMeshComponent* C = PropMeshes[static_cast<int32>(Prop)];
		const int32 Slot = FMath::Max(0, C->GetMaterialIndex(TEXT("M_CaveGas_Glow")));
		if (!Glow && FlameMaterial)
		{
			Glow = UMaterialInstanceDynamic::Create(FlameMaterial, this);
			Glow->SetScalarParameterValue(TEXT("Glow"), 5.f);
			Glow->SetVectorParameterValue(TEXT("Color"), Color);
		}
		C->SetMaterial(Slot, Glow);
	};
	Vents(QuickGlow, ECaveProp::QuickVent, QuickGasColor);
	Vents(HeavyGlow, ECaveProp::HeavyVent, HeavyGasColor);
	auto Flame = [this](ECaveProp Prop, bool bBlue)
	{
		UInstancedStaticMeshComponent* C = PropMeshes[static_cast<int32>(Prop)];
		C->SetMaterial(1, bBlue ? BlueFlame.Get() : nullptr); // null = the mesh's own
	};
	Flame(ECaveProp::BlueLamp, true);
	Flame(ECaveProp::BlueLanternPost, true);
	Flame(ECaveProp::Lamp, bAllBlue);
	Flame(ECaveProp::LanternPost, bAllBlue);

	while (CaveLights.Num() < Layout->Lights.Num())
	{
		UPointLightComponent* L = NewObject<UPointLightComponent>(this);
		L->SetupAttachment(RootScene);
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetCastShadows(false); // many lanterns; the headlamp gives the shadows
		L->MaxDrawDistance = 3200.f;
		L->MaxDistanceFadeRange = 500.f;
		L->RegisterComponent();
		CaveLights.Add(L);
	}
	for (int32 i = 0; i < CaveLights.Num(); ++i)
	{
		const bool bUsed = Layout->Lights.IsValidIndex(i);
		CaveLights[i]->SetVisibility(bUsed);
		if (bUsed)
		{
			const FDailyCaveLayout::FLight& L = Layout->Lights[i];
			const bool bVent = L.Kind >= FDailyCaveLayout::ELight::QuickVent;
			CaveLights[i]->SetRelativeLocation(L.At);
			CaveLights[i]->SetIntensity(SteadyLight(L.Kind));
			CaveLights[i]->SetAttenuationRadius(bVent ? 620.f : 950.f);
			CaveLights[i]->SetLightColor(bVent ? (L.Kind == FDailyCaveLayout::ELight::HeavyVent ? HeavyGasColor : QuickGasColor) : (L.Kind == FDailyCaveLayout::ELight::Blue ? Blue : Kind.LampColor));
		}
	}

	// The engine leaves out this kind of fog within 10 m of the eye unless told otherwise
	static IConsoleVariable* FogStart = IConsoleManager::Get().FindConsoleVariable(TEXT("r.LocalFogVolume.GlobalStartDistance"));
	if (FogStart && FogStart->GetFloat() > 0.f)
	{
		FogStart->Set(0.f, ECVF_SetByCode);
	}

	int32 Fog = 0;
	for (const FCaveRoom& Room : Layout->Rooms)
	{
		if (IsGasRoom(Room.Kind) && GasFogs.IsValidIndex(Fog))
		{
			const FLinearColor& Color = GasColorOf(Room.Kind);
			GasFogs[Fog]->SetFogAlbedo(FLinearColor(0.3f, 0.3f, 0.3f) + Color * 0.65f);
			GasFogs[Fog]->SetFogEmissive(Color * (Room.Kind == ECaveRoom::HeavyGas ? 0.36f : 0.15f));
			GasFogs[Fog]->SetRelativeTransform(FTransform(FQuat::Identity, Room.At + FVector(0.0, 0.0, 90.0), FVector((Room.Radius + 70.f) / ULocalFogVolumeComponent::GetBaseVolumeSize())));
			GasFogs[Fog]->SetVisibility(true);
			++Fog;
		}
	}
	for (; Fog < GasFogs.Num(); ++Fog)
	{
		GasFogs[Fog]->SetVisibility(false);
	}

	WinchMesh->SetVisibility(bStationInRoom);
	PulleyMesh->SetVisibility(bStationInRoom);
	ShowRope(GetLiftZ());

	for (int32 i = 0; i < CartMeshes.Num(); ++i)
	{
		const bool bUsed = Layout->Carts.IsValidIndex(i);
		CartMeshes[i]->SetVisibility(bUsed);
		CartMeshes[i]->SetCollisionEnabled(bUsed ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		if (bUsed)
		{
			CartMeshes[i]->SetRelativeLocationAndRotation(Layout->Carts[i].At, Layout->Carts[i].Rotation);
		}
	}
}

void ADailyCave::ShowChanges()
{
	if (!Layout)
	{
		return;
	}
	for (int32 i = 0; i < Layout->Rocks.Num(); ++i)
	{
		const bool bLoose = Layout->Rocks[i].bLoose;
		const bool bWasThere = !Bit(ShownBroken, i) && (!bLoose || Bit(ShownFallen, i));
		const bool bIsThere = !Bit(State.Broken, i) && (!bLoose || Bit(State.Fallen, i));
		if (bWasThere && !bIsThere)
		{
			const int32 Falling = Moving.IndexOfByPredicate([i](const FMovingRock& M) { return M.Rock == i && M.Kind == FMovingRock::EKind::Falling; });
			if (Falling != INDEX_NONE)
			{
				if (Moving[Falling].Mesh.IsValid()) { Moving[Falling].Mesh->DestroyComponent(); }
				Moving.RemoveAt(Falling);
			}
			else
			{
				RemoveRock(i);
			}
		}
		else if (!bWasThere && bIsThere)
		{
			// A loose stone comes down
			FMovingRock M;
			M.Kind = FMovingRock::EKind::Falling;
			M.Rock = i;
			M.At = RockTransform(i);
			FTransform Start = M.At;
			Start.SetLocation(FVector(FVector2D(M.At.GetLocation()), Layout->Rocks[i].CeilingZ));
			M.Mesh = MakeLooseMesh(RockMeshes[Layout->Rocks[i].Size * 2 + Layout->Rocks[i].Variant]->GetStaticMesh(), Start);
			Moving.Add(M);
		}
	}
	ShownBroken = State.Broken;
	ShownFallen = State.Fallen;
}

UStaticMeshComponent* ADailyCave::MakeLooseMesh(UStaticMesh* Mesh, const FTransform& At)
{
	UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
	C->SetupAttachment(RootScene);
	C->SetMobility(EComponentMobility::Movable);
	C->SetStaticMesh(Mesh);
	C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	C->SetRelativeTransform(At);
	C->RegisterComponent();
	return C;
}

float ADailyCave::GetLiftZ() const
{
	constexpr float Top = FDailyCaveLayout::StationZ;
	const float Seconds = Top / FMath::Max(40.f, Settings().LiftSpeed);
	const float Part = FMath::Clamp((Now() - Works.LiftStart) / Seconds, 0.f, 1.f);
	const float Way = FMath::InterpEaseInOut(0.f, Top, Part, 1.5f);
	return Works.bUp ? Way : Top - Way;
}

bool ADailyCave::IsLiftMoving() const
{
	return Now() - Works.LiftStart < FDailyCaveLayout::StationZ / FMath::Max(40.f, Settings().LiftSpeed);
}

void ADailyCave::ShowRope(float LiftZ)
{
	if (FMath::IsNearlyEqual(LiftZ, ShownRopeAt, 0.01f))
	{
		return;
	}
	ShownRopeAt = LiftZ;
	// The rope's model is 1 m long and hangs down from its origin; without a winch it comes out of the shaft's roof
	const float Top = FDailyCaveLayout::StationZ + (bStationInRoom ? WinchFoot + WinchAxle : 520.f);
	CableMesh->SetRelativeLocation(FVector(0.f, 0.f, Top));
	CableMesh->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(20.f, Top - LiftZ - 374.f) / 100.f));
	PulleyMesh->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(LiftZ / 55.f), 0.f, 0.f));
}

bool ADailyCave::IsChuteTipping() const
{
	return Now() - Works.TipStart < TipUp + TipWait + TipDown;
}

void ADailyCave::TickWorks(float Time)
{
	const float Z = GetLiftZ();
	if (!FMath::IsNearlyEqual(static_cast<float>(CageMesh->GetRelativeLocation().Z), Z, 0.01f))
	{
		CageMesh->SetRelativeLocation(FVector(0.f, 0.f, Z));
	}
	ShowRope(Z);
	const float Tip = Time - Works.TipStart;
	const float Raised = Tip < TipUp ? FMath::InterpEaseInOut(0.f, 1.f, FMath::Clamp(Tip / TipUp, 0.f, 1.f), 2.f) : 1.f - FMath::SmoothStep(TipUp + TipWait, TipUp + TipWait + TipDown, Tip);
	const FRotator Wanted(TipAngle * Raised, 0.f, 0.f);
	if (!CradleMesh->GetRelativeRotation().Equals(Wanted, 0.01f))
	{
		CradleMesh->SetRelativeRotation(Wanted);
	}

	const bool bMoving = IsLiftMoving();
	if (HasAuthority() && bMoving)
	{
		ServerLift();
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const FVector At = CageMesh->GetComponentLocation() + FVector(0.0, 0.0, 250.0);
		if (bMoving && Time >= NextLiftSound)
		{
			NextLiftSound = Time + 0.19f;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, At, 0.5f, FMath::FRandRange(0.38f, 0.44f));
		}
		if (bWasLiftMoving && !bMoving)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.8f, 0.55f);
			URYTactileFX::ShakeNearby(this, CageMesh->GetComponentLocation(), 420.f, 0.3f);
		}
	}
	bWasLiftMoving = bMoving;
}

FInventoryItemData ADailyCave::MakeStone(int32 Count) const
{
	FInventoryItemData Item;
	Item.ItemId = FName(TEXT("Stone"));
	Item.DisplayName = FText::FromString(TEXT("Tas"));
	Item.Category = EItemCategory::LegalQuota;
	Item.BaseValue = 12;
	Item.QuotaValue = 1;
	Item.Quantity = Count;
	return Item;
}

bool ADailyCave::MakeFind(uint8 Luck, FInventoryItemData& Out) const
{
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	if (!Rows.IsValidIndex(Luck))
	{
		return false;
	}
	Out = FInventoryItemData();
	Out.ItemId = Rows[Luck]->ItemId;
	Out.DisplayName = FText::FromString(Rows[Luck]->DisplayName);
	Out.Category = Rows[Luck]->Category;
	Out.BaseValue = Rows[Luck]->BaseValue;
	Out.Quantity = 1;
	return true;
}

FLinearColor ADailyCave::GetFindColor(uint8 Luck) const
{
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	return Rows.IsValidIndex(Luck) ? Rows[Luck]->Color : FLinearColor::White;
}

bool ADailyCave::HasCaveLoot(const UCOMP_PrisonerStash* Stash) const
{
	if (Stash->CountItem(false, FName(TEXT("Stone"))) > 0)
	{
		return true;
	}
	for (const FCaveLuckRow* Row : LuckRows())
	{
		if (Stash->CountItem(Row->Category != EItemCategory::LegalQuota, Row->ItemId) > 0)
		{
			return true;
		}
	}
	return false;
}

void ADailyCave::TellCave(const FString& Text, ENotifySeverity Severity) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (IsInCave(It->GetActorLocation(), false))
		{
			TellMiner(*It, Text, Severity);
		}
	}
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void ADailyCave::HandlePickaxeHit(ACH_Prisoner* Miner, const UPrimitiveComponent* HitComp, int32 HitItem, const FVector& HitWorldLoc)
{
	if (!HasAuthority() || !Miner || !Layout)
	{
		return;
	}
	const int32 MeshIndex = RockMeshes.IndexOfByPredicate([HitComp](const TObjectPtr<UInstancedStaticMeshComponent>& C) { return C.Get() == HitComp; });
	FTransform At;
	int32 Rock = INDEX_NONE;
	if (MeshIndex != INDEX_NONE && RockMeshes[MeshIndex]->GetInstanceTransform(HitItem, At, false))
	{
		Rock = Layout->Rocks.IndexOfByPredicate([&At](const FCaveRock& R) { return FVector::DistSquared(R.At, At.GetLocation()) < 4.0; });
	}
	if (Rock == INDEX_NONE || Bit(State.Broken, Rock))
	{
		Multicast_Blow(HitWorldLoc, 255);
		if (Cast<UProceduralMeshComponent>(HitComp))
		{
			TellMiner(Miner, TEXT("Magaranin koyu duvari kazilmaz. Acik renkli catlak kayalari kir!"), ENotifySeverity::Warning);
		}
		return;
	}

	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Miner->GetController(), EWorkJobType::Mining, HitWorldLoc);
	}
	const FDailyCaveRow& Set = Settings();
	const uint8 Size = FMath::Min<uint8>(Layout->Rocks[Rock].Size, 2);
	const int32 Full = Size == 0 ? Set.SmallHits : (Size == 1 ? Set.MediumHits : Set.LargeHits);
	const int32 Players = GetWorld()->GetGameState() ? GetWorld()->GetGameState()->PlayerArray.Num() : 1;
	const int32 Needed = FMath::Max(1, Players <= 2 ? FMath::RoundToInt(Full * Set.FewPlayersHitFactor) : Full);
	int32& Taken = BlowsTaken.FindOrAdd(Rock);
	Taken += 1;
	const int32 Left = FMath::Max(0, Needed - Taken);
	Multicast_Blow(HitWorldLoc, static_cast<uint8>(FMath::Min(Left, 200)));
	if (Left > 0)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			PC->Client_ShowWorkProgress(FText::FromString(Left == 1 ? FString(TEXT("SON VURUS!")) : FString::Printf(TEXT("KAYA %d / %d"), Taken, Needed)), static_cast<float>(Taken) / Needed);
		}
		return;
	}

	BlowsTaken.Remove(Rock);
	SetBit(State.Broken, Rock);
	const uint8 Luck = DrawLuck(Miner->GetController());
	Multicast_Reveal(State.Seed, Rock, Luck);
	Changed();

	// The find is told when the rock has shown it
	const int32 Stone = Size == 0 ? Set.SmallStone : (Size == 1 ? Set.MediumStone : Set.LargeStone);
	FTimerHandle Handle;
	GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateUObject(this, &ADailyCave::GiveFind, TWeakObjectPtr<ACH_Prisoner>(Miner), Stone, Luck), FMath::Max(0.05f, Set.RevealSeconds), false);
}

uint8 ADailyCave::DrawLuck(AController* Who)
{
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	uint8 Find = NoFind;
	float Roll = FMath::FRand() * 100.f;
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		Roll -= Rows[i]->Chance;
		if (Roll < 0.f)
		{
			Find = static_cast<uint8>(i);
			break;
		}
	}
	int32& Empty = EmptyInRow.FindOrAdd(Who);
	if (Find == NoFind && Settings().EmptyRocksForSureFind > 0 && Empty >= Settings().EmptyRocksForSureFind && LuckTable)
	{
		const FCaveLuckRow* Sure = LuckTable->FindRow<FCaveLuckRow>(Settings().SureFind, TEXT("DailyCave"), false);
		const int32 Row = Rows.IndexOfByKey(Sure);
		Find = Row != INDEX_NONE ? static_cast<uint8>(Row) : NoFind;
	}
	Empty = Find == NoFind ? Empty + 1 : 0;
	return Find;
}

void ADailyCave::GiveFind(TWeakObjectPtr<ACH_Prisoner> Miner, int32 Stone, uint8 Luck)
{
	ACH_Prisoner* Who = Miner.Get();
	UCOMP_PrisonerStash* Stash = Who ? Who->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return;
	}
	FString Text;
	// G-45: near the cart everything lands in its hopper
	ACaveHopper* Hopper = MineCart ? MineCart->GetHopper() : nullptr;
	int32 Rest = Stone; // what finds no room in it
	const bool bIntoCart = Hopper && Hopper->Where() == EHopperPlace::OnCart && !MineCart->IsTipped() && !MineCart->IsInCage()
		&& FVector::Dist(MineCart->GetActorLocation(), Who->GetActorLocation()) < Settings().CartFillRadius && Hopper->Fill(Rest, Luck);
	if (Stone > 0)
	{
		if (Rest > 0)
		{
			Stash->AddLegalItem(MakeStone(Rest));
		}
		Text = FString::Printf(TEXT("+%d Tas%s"), Stone, bIntoCart && Rest < Stone ? TEXT(" vagona") : TEXT(""));
	}
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	if (!Rows.IsValidIndex(Luck))
	{
		TellMiner(Who, Text, ENotifySeverity::Info);
		return;
	}
	const FCaveLuckRow& Row = *Rows[Luck];
	FInventoryItemData Item;
	Item.ItemId = Row.ItemId;
	Item.DisplayName = FText::FromString(Row.DisplayName);
	Item.Category = Row.Category;
	Item.BaseValue = Row.BaseValue;
	Item.Quantity = 1;
	if (bIntoCart)
	{
		Text += Text.IsEmpty() ? TEXT("Vagona") : TEXT("");
	}
	else if (Row.Category == EItemCategory::LegalQuota)
	{
		Stash->AddLegalItem(Item);
	}
	else
	{
		Stash->AddContrabandItem(Item);
	}
	TellMiner(Who, FString::Printf(TEXT("%s%sKayadan %s cikti!"), *Text, Text.IsEmpty() ? TEXT("") : TEXT(" - "), *Row.DisplayName.ToUpper()), ENotifySeverity::Success);
	if (Row.bTellEverybody)
	{
		const FString Name = Who->GetPlayerState() ? Who->GetPlayerState()->GetPlayerName() : FString(TEXT("Biri"));
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			if (*It != Who && IsInCave(It->GetActorLocation(), false))
			{
				TellMiner(*It, FString::Printf(TEXT("%s %s buldu!"), *Name, *Row.DisplayName.ToUpper()), ENotifySeverity::Warning);
			}
		}
	}
}

void ADailyCave::ServerStep()
{
	if (!Layout)
	{
		return;
	}
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	if (GS && GS->CurrentDay + SkippedDays != State.Day)
	{
		NewDay(GS->CurrentDay + SkippedDays);
		return;
	}
	++StepCount;
	const float Time = Now();
	ServerTremor(Time);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// Fell out of the cave: must not happen, must not last. A fall crosses any band of heights in a moment, so there is no lower end
		const FVector P = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (P.Z < -1000.0 && P.X > -760.0 && P.X < 7100.0 && FMath::Abs(P.Y) < 3560.0)
		{
			It->TeleportTo(GetHallWakeLocation(), It->GetActorRotation(), false, true);
			It->GetCharacterMovement()->StopMovementImmediately();
		}
	}
	if (StepCount % 4 == 0)
	{
		ServerGas();
	}
}

void ADailyCave::ServerGas()
{
	const FDailyCaveRow& Set = Settings();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* P = *It;
		const bool bInCave = IsInCave(P->GetActorLocation(), false);
		UCOMP_PrisonerStash* Stash = P->GetStashComponent();
		if (Stash && bInCave && !Stash->bIsInsideCave)
		{
			Stash->SetInsideCave(true);
			Marked.Add(P);
		}
		else if (!bInCave && Marked.Remove(P) > 0 && Stash)
		{
			Stash->SetInsideCave(false);
		}
		const FVector At = GetActorTransform().InverseTransformPosition(P->GetActorLocation());
		const FCaveRoom* Gas = !bInCave ? nullptr : Layout->Rooms.FindByPredicate([&At](const FCaveRoom& R)
		{
			return IsGasRoom(R.Kind) && FVector::Dist2D(R.At, At) < R.Radius + 20.f && At.Z > R.At.Z - 60.0 && At.Z < R.At.Z + R.Height;
		});
		if (!Gas)
		{
			InGas.Remove(P);
			continue;
		}
		const bool bQuick = Gas->Kind == ECaveRoom::QuickGas;
		if (Stash)
		{
			Stash->ApplyGasEffect(bQuick ? Set.QuickGasSemitones : Set.HeavyGasSemitones, bQuick ? Set.QuickGasPace : Set.HeavyGasPace, Set.GasEffectSeconds);
		}
		const ECaveRoom* Before = InGas.Find(P);
		if (!Before || *Before != Gas->Kind)
		{
			InGas.Add(P, Gas->Kind);
			TellMiner(P, bQuick ? TEXT("SARI GAZ! Sesin inceldi, elin ayagin hizlandi!") : TEXT("MOR GAZ! Sesin kalinlasti, elin ayagin agirlasti..."), ENotifySeverity::Warning);
		}
	}
}

void ADailyCave::ServerTremor(float Time)
{
	const FDailyCaveRow& Set = Settings();
	if (NextTremorAt > 0.f && Time >= NextTremorAt)
	{
		NextTremorAt = Time + FMath::Max(20.f, DayRow(State.Day).TremorEverySeconds * FMath::FRandRange(0.75f, 1.25f));
		State.TremorStart = Time;
		StonesFallAt = Time + StonesAfter;
		// The brake of the cart on the main track gives way
		if (MineCart)
		{
			MineCart->Jolt();
		}
		Changed();
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			if (IsInCave(It->GetActorLocation(), false))
			{
				TellMiner(*It, TEXT("YER SARSILIYOR! Raylardan ve tavandan uzak dur!"), ENotifySeverity::Danger);
			}
		}
	}

	if (StonesFallAt > 0.f && Time >= StonesFallAt)
	{
		StonesFallAt = 0.f;
		// Most of them where somebody can see them
		TArray<TPair<float, int32>> Choices;
		for (int32 i = Layout->NumFixedRocks; i < Layout->Rocks.Num(); ++i)
		{
			if (Bit(State.Fallen, i))
			{
				continue;
			}
			float Nearest = 1.0e6f;
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				Nearest = FMath::Min(Nearest, static_cast<float>(FVector::Dist(GetActorTransform().TransformPosition(Layout->Rocks[i].At), It->GetActorLocation())));
			}
			Choices.Add({ Nearest * FMath::FRandRange(0.6f, 1.6f), i });
		}
		Choices.Sort([](const TPair<float, int32>& A, const TPair<float, int32>& B) { return A.Key < B.Key; });
		for (int32 n = 0; n < FMath::Min(Set.StonesPerTremor, Choices.Num()); ++n)
		{
			SetBit(State.Fallen, Choices[n].Value);
			Landing.Add({ Choices[n].Value, Time + FallSeconds });
		}
		Changed();
	}

	for (int32 n = Landing.Num() - 1; n >= 0; --n)
	{
		if (Time < Landing[n].Value)
		{
			continue;
		}
		const FVector At = GetActorTransform().TransformPosition(Layout->Rocks[Landing[n].Key].At);
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			const FVector Off = It->GetActorLocation() - At;
			if (Off.Size2D() < 78.0 && Off.Z > -40.0 && Off.Z < 260.0)
			{
				It->LaunchCharacter((Off.GetSafeNormal2D() + FVector(0.0, 0.0, 0.35)) * 320.f, true, true);
				TellMiner(*It, TEXT("Kafana tas dustu! Kir, belki icinden bir sey cikar."), ENotifySeverity::Danger);
			}
		}
		Landing.RemoveAt(n);
	}
}

void ADailyCave::PullLever(AController* Who)
{
	if (IsLiftMoving())
	{
		return;
	}
	if (!Works.bUp && MineCart && (MineCart->IsInDoor() || (MineCart->IsInCage() && !MineCart->IsStill())))
	{
		TellMiner(Who->GetPawn(), TEXT("Vagon kapida kalmis. Tam iceri it ya da disari al."), ENotifySeverity::Warning);
		return;
	}
	// What lies still in the cage rides along; it would stay hanging in the shaft
	for (TActorIterator<AItemPickupActor> It(GetWorld()); It; ++It)
	{
		const FVector P = CageMesh->GetComponentTransform().InverseTransformPosition(It->GetActorLocation());
		UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(It->GetRootComponent());
		if (FMath::Abs(P.X) < 168.0 && FMath::Abs(P.Y) < 148.0 && P.Z > 0.0 && P.Z < 270.0 && Body && !Body->GetAttachParent())
		{
			Body->SetSimulatePhysics(false);
			It->AttachToComponent(CageMesh, FAttachmentTransformRules::KeepWorldTransform);
		}
	}
	Works.bUp = !Works.bUp;
	Works.LiftStart = Now();
	Multicast_Bell();
	ForceNetUpdate();
}

void ADailyCave::ServerLift()
{
	if (Works.bUp)
	{
		return;
	}
	// The cage comes down: whoever stands under it is pushed out of the shaft
	const float Floor = GetLiftZ();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector P = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (FMath::Abs(P.X) < 205.0 && FMath::Abs(P.Y) < 190.0 && P.Z < Floor && Floor - P.Z < 230.f && P.Z < 330.0 && !It->IsSeated())
		{
			const FVector Out = GetActorTransform().TransformVectorNoScale(FVector(P.X < -60.0 ? -1.0 : 1.0, 0.0, 0.0));
			It->LaunchCharacter(Out * 620.0 + FVector(0.0, 0.0, 60.0), true, true);
		}
	}
}

void ADailyCave::TipOut(ACaveHopper* Hopper, ACH_Prisoner* Who)
{
	if (!HasAuthority() || !Hopper)
	{
		return;
	}
	if (Hopper->LoadNow() == 0)
	{
		TellMiner(Who, TEXT("Hazne bos. Kaldirip vagona geri tak."), ENotifySeverity::Info);
		return;
	}
	Works.TipStart = Now();
	ForceNetUpdate();
	TWeakObjectPtr<ACaveHopper> Weak(Hopper);
	GetWorldTimerManager().SetTimer(PayTimer, FTimerDelegate::CreateWeakLambda(this, [this, Weak]()
	{
		ACaveHopper* From = Weak.Get();
		if (!From || From->LoadNow() == 0)
		{
			return;
		}
		int32 Worth = From->Stone * MakeStone(1).BaseValue;
		for (const uint8 Luck : From->Finds)
		{
			FInventoryItemData Item;
			Worth += MakeFind(Luck, Item) ? Item.BaseValue : 0;
		}
		const int32 Coins = FMath::RoundToInt(Worth * FMath::Max(1.f, Settings().CartValueFactor));
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->ContributeToSharedVault(Coins);
			if (From->Stone > 0)
			{
				GM->AddResourceToQuota(MakeStone(1).ItemId, From->Stone);
			}
		}
		TellCave(FString::Printf(TEXT("KASAYA +%d! %d tas, %d degerli parca (vagon primi yuzde %d)"), Coins, From->Stone, From->Finds.Num(), FMath::RoundToInt((Settings().CartValueFactor - 1.f) * 100.f)), ENotifySeverity::Success);
		From->Empty();
		Multicast_Paid(Coins);
	}), TipUp * 0.8f, false);
}

void ADailyCave::Multicast_Paid_Implementation(int32 Coins)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const FVector At = CradleMesh->GetComponentLocation();
		URYTactileFX::Puff(this, At, FVector::UpVector, PaleDust, 1.8f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, At, 1.f, 0.5f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, At, 0.8f, 0.7f);
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, At, 0.7f, 1.4f);
	}
}

// =====================================================================================================================
// [E]
// =====================================================================================================================

FText ADailyCave::GetDynamicInteractPrompt(const UPrimitiveComponent* HitComp) const
{
	if (HitComp && LeverMeshes.Contains(HitComp))
	{
		if (IsLiftMoving())
		{
			return FText::GetEmpty();
		}
		const bool bHere = HitComp == LeverMeshes[0] || (HitComp == LeverMeshes[2]) == Works.bUp;
		return FText::FromString(!bHere ? TEXT("[E] Asansoru Cagir") : (Works.bUp ? TEXT("[E] Asagi In") : TEXT("[E] Yukari Cik")));
	}
	if (HitComp && HitComp == CageMesh && bElevatorSkipsDay)
	{
		return FText::FromString(TEXT("[E] Sonraki Gunun Magarasi (deneme)"));
	}
	const int32 Cart = CartMeshes.IndexOfByPredicate([HitComp](const TObjectPtr<UStaticMeshComponent>& C) { return HitComp && C.Get() == HitComp; });
	if (Cart != INDEX_NONE && !(State.Searched & (1 << Cart)))
	{
		return FText::FromString(TEXT("[E] Vagonu Karistir"));
	}
	return FText::GetEmpty();
}

const UPrimitiveComponent* ADailyCave::TraceAimed(const AController* Interactor) const
{
	const ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!Prisoner || !GetWorld())
	{
		return nullptr;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(DailyCaveAim), false, Prisoner);
	GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params);
	return Hit.GetActor() == this ? Hit.GetComponent() : nullptr;
}

void ADailyCave::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller (the interaction component's RPC). How far: the server's own trace. How often: LastUse.
	if (!HasAuthority() || !Interactor || !Layout)
	{
		return;
	}
	const UPrimitiveComponent* Aimed = TraceAimed(Interactor);
	const int32 Cart = CartMeshes.IndexOfByPredicate([Aimed](const TObjectPtr<UStaticMeshComponent>& C) { return Aimed && C.Get() == Aimed; });
	const bool bCage = Aimed && Aimed == CageMesh && bElevatorSkipsDay;
	const bool bLever = Aimed && LeverMeshes.Contains(Aimed);
	if (!bCage && !bLever && Cart == INDEX_NONE)
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Interactor, -100.0);
	if (Time - Last < 0.7)
	{
		return;
	}
	Last = Time;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (bLever)
	{
		PullLever(Interactor);
		return;
	}
	if (!bCage)
	{
		SearchCart(Cart, PC);
		return;
	}
	if (Time < NextSkipAt)
	{
		TellMiner(Interactor->GetPawn(), FString::Printf(TEXT("Asansor daha yeni geldi. %d sn bekle."), FMath::CeilToInt(NextSkipAt - Time)), ENotifySeverity::Info);
		return;
	}
	if (ConfirmBy.Get() != Interactor || Time > ConfirmUntil)
	{
		ConfirmBy = Interactor;
		ConfirmUntil = Time + 5.0;
		TellMiner(Interactor->GetPawn(), TEXT("Magara bastan kurulur, herkes buraya gelir. Eminsen tekrar [E] bas."), ENotifySeverity::Warning);
		return;
	}
	ConfirmBy = nullptr;
	NextSkipAt = Time + 8.0;
	SkippedDays += 1;
	Multicast_Bell();
	NewDay(State.Day + 1);
}

void ADailyCave::SearchCart(int32 Cart, APC_PrisonerController* PC)
{
	ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Who || (State.Searched & (1 << Cart)))
	{
		return;
	}
	State.Searched |= static_cast<uint8>(1 << Cart);
	Multicast_Blow(CartMeshes[Cart]->GetComponentLocation() + FVector(0.0, 0.0, 95.0), 254);
	GiveFind(Who, FMath::RandRange(1, 3), DrawLuck(PC));
	Changed();
}

// =====================================================================================================================
// Effects (every machine)
// =====================================================================================================================

bool ADailyCave::IsTrembling(float Time) const
{
	return State.TremorStart > 0.f && Time >= State.TremorStart && Time < State.TremorStart + Settings().TremorSeconds;
}

void ADailyCave::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Layout)
	{
		return;
	}
	if (Shaping && Shaping->bDone)
	{
		TakeShapes(false);
	}
	for (int32 n = 0; n < 6 && Waiting.Num() > 0; ++n)
	{
		const TPair<int32, TSharedPtr<FChunkShape>> Next = Waiting.Pop(EAllowShrinking::No);
		ShowChunk(Next.Key, *Next.Value, true);
	}
	const float Time = Now();
	TickWorks(Time);
	TickMoving(DeltaSeconds);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	TickTremor(Time);

	if (Time >= NextGasPuff)
	{
		NextGasPuff = Time + FMath::FRandRange(1.6f, 3.f);
		const APawn* Me = UGameplayStatics::GetPlayerPawn(this, 0);
		for (const FCaveRoom& Room : Layout->Rooms)
		{
			const FVector Vent = GetActorTransform().TransformPosition(Room.At + FVector(0.0, 0.0, 30.0));
			if (IsGasRoom(Room.Kind) && Me && FVector::Dist(Vent, Me->GetActorLocation()) < 1500.0)
			{
				URYTactileFX::Puff(this, Vent, FVector::UpVector, FMath::Lerp(GasColorOf(Room.Kind), FLinearColor(0.4f, 0.4f, 0.4f), 0.35f), 1.8f);
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, Vent, 0.35f, FMath::FRandRange(0.6f, 0.8f));
			}
		}
	}
}

void ADailyCave::TickTremor(float Time)
{
	const bool bShaking = IsTrembling(Time);
	if (bShaking || bLampsShaken)
	{
		// The lanterns flicker with it
		bLampsShaken = bShaking;
		for (int32 i = 0; i < Layout->Lights.Num() && i < CaveLights.Num(); ++i)
		{
			const float Steady = SteadyLight(Layout->Lights[i].Kind);
			CaveLights[i]->SetIntensity(bShaking ? Steady * (0.55f + 0.45f * FMath::PerlinNoise1D(Time * 9.f + i * 7.3f)) : Steady);
		}
	}
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	ACH_Prisoner* Me = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!bShaking || !Me || !IsInCave(Me->GetActorLocation(), false))
	{
		return;
	}
	const float Part = (Time - State.TremorStart) / FMath::Max(0.5f, Settings().TremorSeconds);
	const float Strength = FMath::Sin(FMath::Clamp(Part, 0.f, 1.f) * UE_PI);
	URYTactileFX::CameraTremor(Me, 0.15f + 0.6f * Strength);
	if (Time >= NextRumble)
	{
		NextRumble = Time + 0.3f;
		URYTactileFX::Sound(this, nullptr, FMath::RandBool() ? ERYProcSfx::Thud : ERYProcSfx::Strain, Me->GetActorLocation() + FMath::VRand() * 500.f, 0.5f + 0.5f * Strength, FMath::FRandRange(0.4f, 0.6f));
	}
	if (Time >= NextDust)
	{
		NextDust = Time + 0.12f;
		// Dust trickles from the ceiling around whoever looks
		FHitResult Hit;
		const FVector From = Me->GetActorLocation() + FVector(FMath::FRandRange(-600.f, 600.f), FMath::FRandRange(-600.f, 600.f), 40.f);
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(DailyCaveDust), false, Me);
		if (GetWorld()->LineTraceSingleByChannel(Hit, From, From + FVector(0.f, 0.f, 700.f), ECC_Visibility, Params) && Hit.GetActor() == this && Hit.Distance > 40.f)
		{
			URYTactileFX::Burst(this, Hit.ImpactPoint, FVector::DownVector, FRYBurstParams::Dust(CaveDust, 7));
			if (FMath::FRand() < 0.4f)
			{
				ARYRockChips::Spawn(this, Hit.ImpactPoint, WallMaterial, 4);
			}
		}
	}
}

void ADailyCave::StartReveal(int32 Rock, uint8 Luck)
{
	const FCaveRock& R = Layout->Rocks[Rock];
	FMovingRock M;
	M.Kind = FMovingRock::EKind::Reveal;
	M.Rock = Rock;
	M.Luck = Luck;
	M.At = RockTransform(Rock);
	UStaticMeshComponent* C = MakeLooseMesh(RockMeshes[R.Size * 2 + R.Variant]->GetStaticMesh(), M.At);
	M.Mesh = C;
	M.Look = C->CreateDynamicMaterialInstance(0);
	UPointLightComponent* L = NewObject<UPointLightComponent>(this);
	L->SetupAttachment(RootScene);
	L->SetMobility(EComponentMobility::Movable);
	L->SetIntensityUnits(ELightUnits::Candelas);
	L->SetCastShadows(false);
	L->SetAttenuationRadius(650.f);
	L->SetIntensity(0.f);
	static const float Up[3] = { 85.f, 145.f, 255.f };
	L->SetRelativeLocation(R.At + FVector(0.0, 0.0, Up[FMath::Min<int32>(R.Size, 2)] * R.Scale));
	L->RegisterComponent();
	M.Light = L;
	Moving.Add(M);
}

void ADailyCave::TickMoving(float DeltaSeconds)
{
	if (Moving.Num() == 0)
	{
		return;
	}
	const bool bCosmetic = URYTactileFX::ShowsCosmetics(this);
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	TArray<FMovingRock> Shards;
	for (int32 n = Moving.Num() - 1; n >= 0; --n)
	{
		FMovingRock& M = Moving[n];
		M.Age += DeltaSeconds;
		const FVector World = GetActorTransform().TransformPosition(M.At.GetLocation());
		if (M.Kind == FMovingRock::EKind::Falling)
		{
			const float Part = FMath::Clamp(M.Age / FallSeconds, 0.f, 1.f);
			if (Part < 1.f)
			{
				if (UStaticMeshComponent* C = M.Mesh.Get())
				{
					const FVector Down(FVector2D(M.At.GetLocation()), FMath::Lerp(static_cast<double>(Layout->Rocks[M.Rock].CeilingZ), M.At.GetLocation().Z, static_cast<double>(Part * Part)));
					C->SetRelativeLocationAndRotation(Down, M.At.GetRotation() * FQuat(FVector(0.6, 0.8, 0.0), (1.f - Part) * 2.4f));
				}
				continue;
			}
			if (M.Mesh.IsValid()) { M.Mesh->DestroyComponent(); }
			AddRock(M.Rock);
			if (bCosmetic)
			{
				URYTactileFX::Puff(this, World, FVector::UpVector, PaleDust, 1.6f);
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, World, 0.9f, FMath::FRandRange(0.7f, 0.9f));
				URYTactileFX::ShakeNearby(this, World, 700.f, 0.35f);
			}
		}
		else if (M.Kind == FMovingRock::EKind::Reveal)
		{
			const float Part = FMath::Clamp(M.Age / FMath::Max(0.05f, Settings().RevealSeconds), 0.f, 1.f);
			const bool bFound = Rows.IsValidIndex(M.Luck);
			// The light runs through the finds, slower and slower, and stops at the one inside
			FLinearColor Color = bFound ? Rows[M.Luck]->Color : FLinearColor(0.45f, 0.42f, 0.38f);
			float Glow = bFound ? 1.f : 0.12f;
			if (Part < 0.72f && Rows.Num() > 0)
			{
				const float Slow = 1.f - FMath::Square(1.f - Part / 0.72f);
				Color = Rows[FMath::FloorToInt(Slow * 11.f) % Rows.Num()]->Color;
				Glow = 0.35f + 0.5f * Part;
			}
			if (Part < 1.f)
			{
				if (UStaticMeshComponent* C = M.Mesh.Get())
				{
					C->SetRelativeLocation(M.At.GetLocation() + URYTactileFX::Tremor(M.Age, 1.f + 3.f * Part, static_cast<float>(M.Rock)));
				}
				if (M.Look.IsValid())
				{
					M.Look->SetVectorParameterValue(TEXT("GlowColor"), Color);
					M.Look->SetScalarParameterValue(TEXT("Glow"), Glow);
				}
				if (M.Light.IsValid())
				{
					M.Light->SetLightColor(Color);
					M.Light->SetIntensity(30.f * Glow);
				}
				continue;
			}
			if (M.Mesh.IsValid()) { M.Mesh->DestroyComponent(); }
			if (M.Light.IsValid()) { M.Light->DestroyComponent(); }
			if (bCosmetic && Layout->Rocks.IsValidIndex(M.Rock))
			{
				const int32 Size = FMath::Min<int32>(Layout->Rocks[M.Rock].Size, 2);
				const FVector Middle = World + FVector(0.0, 0.0, 35.0 + 40.0 * Size);
				for (int32 i = 0; i <= Size; ++i)
				{
					ARYRockChips::Spawn(this, Middle + FMath::VRand() * 35.f * Size, RockMaterial, 12);
				}
				URYTactileFX::Puff(this, Middle, FVector::UpVector, PaleDust, 1.2f + 0.7f * Size);
				UGameplayStatics::PlaySoundAtLocation(this, BreakSound, Middle, 0.7f + 0.2f * Size, FMath::FRandRange(1.15f, 1.25f) - 0.2f * Size);
				if (bFound)
				{
					// The rarer, the bigger
					const float Rare = FMath::Clamp(M.Luck / 3.f, 0.f, 1.f);
					FRYBurstParams Sparks = FRYBurstParams::Sparks(FMath::RoundToInt(10.f + 22.f * Rare));
					Sparks.Color = Color;
					Sparks.LightColor = Color;
					URYTactileFX::Burst(this, Middle, FVector::UpVector, Sparks);
					URYTactileFX::Flash(this, Middle, Color, 1800.f + 5200.f * Rare, 600.f + 900.f * Rare, 0.5f + 0.9f * Rare);
					URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Middle, 1.f, 1.3f + 0.4f * Rare);
					URYTactileFX::ShakeNearby(this, Middle, 500.f, 0.25f + 0.5f * Rare);
				}
				if (ShardsMesh)
				{
					FMovingRock Left;
					Left.Kind = FMovingRock::EKind::Shards;
					Left.Rock = M.Rock;
					Left.At = M.At;
					Left.At.SetScale3D(M.At.GetScale3D() * (0.75f + 0.45f * Size));
					Left.Mesh = MakeLooseMesh(ShardsMesh, Left.At);
					Shards.Add(Left);
				}
			}
		}
		else
		{
			const float Part = M.Age / ShardSeconds;
			if (Part < 1.f)
			{
				if (M.Mesh.IsValid() && Part > 0.85f)
				{
					M.Mesh->SetRelativeScale3D(M.At.GetScale3D() * FMath::Max(0.05f, (1.f - Part) / 0.15f));
				}
				continue;
			}
			if (M.Mesh.IsValid()) { M.Mesh->DestroyComponent(); }
		}
		Moving.RemoveAt(n);
	}
	Moving.Append(Shards);
}

void ADailyCave::Multicast_Blow_Implementation(FVector_NetQuantize Loc, uint8 Left)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (Left == 254)
	{
		URYTactileFX::Puff(this, Loc, FVector::UpVector, CaveDust, 1.1f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Loc, 0.9f, 0.7f);
		return;
	}
	const bool bWall = Left == 255;
	ARYRockChips::Spawn(this, Loc, bWall ? WallMaterial : RockMaterial, bWall ? 4 : 8);
	UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, bWall ? 0.8f : 1.f, bWall ? FMath::FRandRange(1.25f, 1.35f) : FMath::FRandRange(0.9f, 1.1f));
	if (!bWall)
	{
		URYTactileFX::Puff(this, Loc, FVector::UpVector, PaleDust, 0.7f);
		if (Left == 1)
		{
			// One more: something is about to show
			URYTactileFX::Flash(this, Loc, FLinearColor(1.f, 0.85f, 0.5f), 700.f, 350.f, 0.7f, 0.5f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Loc, 1.f, 0.8f);
		}
	}
}

void ADailyCave::Multicast_Reveal_Implementation(int32 Seed, int32 Rock, uint8 Luck)
{
	if (Seed != BuiltSeed || !Layout || !Layout->Rocks.IsValidIndex(Rock) || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	// This call may come before or after the list of broken rocks
	SetBit(State.Broken, Rock);
	ShowChanges();
	StartReveal(Rock, Luck);
}

void ADailyCave::Multicast_Bell_Implementation()
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, CageMesh->GetComponentLocation() + FVector(0.0, 0.0, 200.0));
	}
}

// =====================================================================================================================
// Pictures
// =====================================================================================================================

void ADailyCave::Debug_BuildForEditorPicture(int32 Day, int32 Seed)
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		State = FDailyCaveState();
		State.Day = FMath::Max(1, Day);
		State.Seed = Seed;
		Build(true);
		State.Broken.Init(0, (Layout->Rocks.Num() + 7) / 8);
		State.Fallen.Init(0, (Layout->Rocks.Num() + 7) / 8);
	}
}

void ADailyCave::Debug_ShowCart(bool bLiftUp, float Along, int32 Tipped, int32 HopperPlace, int32 InStone, int32 InFinds)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout)
	{
		return;
	}
	Works.bUp = bLiftUp;
	Works.LiftStart = -1000.f;
	CageMesh->SetRelativeLocation(FVector(0.f, 0.f, bLiftUp ? FDailyCaveLayout::StationZ : 0.f));
	ShowRope(bLiftUp ? FDailyCaveLayout::StationZ : 0.f);
	if (!MineCart)
	{
		MineCart = GetWorld()->SpawnActor<ABrakeCart>(ABrakeCart::StaticClass(), GetActorTransform());
		MineCart->Hopper = GetWorld()->SpawnActor<ACaveHopper>(ACaveHopper::StaticClass(), GetActorTransform());
		MineCart->Hopper->Cart = MineCart;
	}
	MineCart->Debug_Put(this, Along, Tipped);
	MineCart->Hopper->Debug_Put(static_cast<EHopperPlace>(HopperPlace), FVector(250.0, -190.0, bLiftUp ? FDailyCaveLayout::StationZ + 8.0 : 0.0), InStone, InFinds, NumFinds());
}

void ADailyCave::Debug_ShowReveal(int32 Rock, int32 Luck)
{
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout || !Layout->Rocks.IsValidIndex(Rock) || !Rows.IsValidIndex(Luck))
	{
		return;
	}
	RemoveRock(Rock);
	StartReveal(Rock, static_cast<uint8>(Luck));
	FMovingRock& M = Moving.Last();
	M.Look->SetVectorParameterValue(TEXT("GlowColor"), Rows[Luck]->Color);
	M.Look->SetScalarParameterValue(TEXT("Glow"), 1.f);
	M.Light->SetLightColor(Rows[Luck]->Color);
	M.Light->SetIntensity(30.f);
}

void ADailyCave::Debug_DropLooseStones()
{
	if (GetWorld() && !GetWorld()->IsGameWorld() && Layout)
	{
		for (int32 i = Layout->NumFixedRocks; i < Layout->Rocks.Num(); ++i)
		{
			SetBit(State.Fallen, i);
			AddRock(i);
		}
	}
}

FString ADailyCave::Debug_PlanAsJson(int32 Day, int32 Seed) const
{
	FDailyCaveLayout Plan;
	const FDailyCaveOrder Order = OrderFor(Day, Seed);
	Plan.Make(Order);
	auto P = [](const FVector& V) { return FString::Printf(TEXT("[%.0f,%.0f,%.0f]"), V.X, V.Y, V.Z); };
	auto List = [](const TArray<FString>& Parts) { return TEXT("[") + FString::Join(Parts, TEXT(",")) + TEXT("]"); };
	TArray<FString> Rooms, Corridors, Rocks, Carts, Lights, Track;
	for (const FCaveRoom& R : Plan.Rooms)
	{
		Rooms.Add(FString::Printf(TEXT("{\"p\":%s,\"r\":%.0f,\"k\":%d,\"links\":%d,\"main\":%d}"), *P(R.At), R.Radius, static_cast<int32>(R.Kind), R.Links, R.bMain ? 1 : 0));
	}
	for (const FCaveCorridor& C : Plan.Corridors)
	{
		TArray<FString> Points;
		for (const FVector& V : C.Points) { Points.Add(P(V)); }
		Corridors.Add(FString::Printf(TEXT("{\"w\":%.0f,\"main\":%d,\"narrow\":%d,\"rails\":%d,\"plug\":%d,\"pts\":%s}"), C.HalfWidth, C.bMain ? 1 : 0, C.bNarrow ? 1 : 0, C.bRails ? 1 : 0, C.bPlugged ? 1 : 0, *List(Points)));
	}
	for (const FCaveRock& R : Plan.Rocks)
	{
		Rocks.Add(FString::Printf(TEXT("{\"p\":%s,\"s\":%d,\"k\":%.2f,\"loose\":%d,\"up\":%.0f}"), *P(R.At), R.Size, R.Scale, R.bLoose ? 1 : 0, R.CeilingZ));
	}
	for (const FCaveCart& C : Plan.Carts) { Carts.Add(P(C.At)); }
	for (const FDailyCaveLayout::FLight& L : Plan.Lights) { Lights.Add(FString::Printf(TEXT("{\"p\":%s,\"k\":%d}"), *P(L.At), static_cast<int32>(L.Kind))); }
	for (const FVector& V : Plan.Track) { Track.Add(P(V)); }
	int32 TightCount = 0;
	for (const int8 Side : Plan.TightPlaces()) { TightCount += Side != 0; }
	return FString::Printf(TEXT("{\"tight\":%d,\"day\":%d,\"seed\":%d,\"name\":\"%s\",\"rooms\":%s,\"corridors\":%s,\"rocks\":%s,\"carts\":%s,\"lights\":%s,\"track\":%s}"), TightCount,
		Day, Seed, *DayRow(Day).DisplayName, *List(Rooms), *List(Corridors), *List(Rocks), *List(Carts), *List(Lights), *List(Track));
}
