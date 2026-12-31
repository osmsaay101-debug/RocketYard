#include "WorkStations/DailyCave.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Core/RocketYardScaling.h"
#include "Core/RYEconomy.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/QuotaDropoffActor.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/RockDrill.h"
#include "Async/ParallelFor.h"
#include "Components/AudioComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Async/Async.h"
#include "HAL/IConsoleManager.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/PostProcessComponent.h"
#include "Camera/PlayerCameraManager.h"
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
	const FLinearColor SoilDust(0.42f, 0.28f, 0.16f);
	/** A place opened before this machine knew the mine */
	constexpr float LongAgo = -5.0e4f;
	constexpr float NotYet = -1.0e6f;
	/** G-227: what a prisoner's stone quota is about, before the day's own numbers are there */
	constexpr int32 UsualQuotaEach = 10;
	/** G-227: an old lantern on the wall: candela, how far (cm), and the glow of its flame */
	constexpr float OldLampLight = 1.7f;
	constexpr float OldLampReach = 420.f;
	constexpr float OldLampGlow = 3.2f;
	/** G-228: a crystal flashes and rings again when the headlamp has been away from it for so many seconds */
	constexpr double GlintRests = 7.0;
	/** G-229: thickness of the cloud, and of its core: yellow gas gathers under the ceiling, purple gas on the floor */
	constexpr float GasThick = 1.05f;
	constexpr float GasCoreThick = 1.5f;
	/** Its billows: how far along the way the gas streams and to the side (parts of the cloud's radius), height (cm), size (part of the radius) */
	const FVector4f GasBillowAt[] = { FVector4f(0.08f, 0.f, 0.f, 0.17f), FVector4f(0.24f, 0.05f, 30.f, 0.20f), FVector4f(0.40f, -0.05f, -25.f, 0.21f), FVector4f(0.58f, 0.04f, 25.f, 0.20f), FVector4f(0.74f, -0.02f, -5.f, 0.17f), FVector4f(0.36f, 0.32f, 5.f, 0.19f), FVector4f(0.36f, -0.32f, 15.f, 0.19f) };
	constexpr float GasBillowWidest = 115.f;
	constexpr float GasBillowThick = 0.55f;
	constexpr float GasHoleZ = 118.f;
	/** One wisp in front of a closed pocket: seconds, size (1 = the jet of an open hole), strength */
	constexpr float SeepLasts = 1.9f;
	constexpr float SeepSize = 0.36f;
	constexpr float SeepStrength = 0.75f;
	const FLinearColor PaleDust(0.62f, 0.55f, 0.43f);
	const FLinearColor QuickGasColor(0.92f, 0.82f, 0.05f); // yellow
	const FLinearColor HeavyGasColor(0.55f, 0.16f, 0.95f); // purple

	/** Candela. G-66: lanterns of the mine only show the way, the headlamp gives the light; the rooms over the mine stay lit. */
	float SteadyLight(const FDailyCaveLayout::FLight& L, const FDailyCaveRow& Set)
	{
		if (L.Kind >= FDailyCaveLayout::ELight::QuickVent)
		{
			return Set.VentLight * (L.Kind == FDailyCaveLayout::ELight::HeavyVent ? 1.7f : 1.f); // purple looks darker to the eye
		}
		if (L.Kind == FDailyCaveLayout::ELight::Old)
		{
			return OldLampLight;
		}
		return L.At.Z > 600.0 ? 22.f : Set.LampLight;
	}

	/** FString::ToUpper leaves the Turkish letters small */
	FString CaveCapitals(const FString& Text)
	{
		static const FString Small(TEXT("çğıiöşü"));
		static const FString Capital(TEXT("ÇĞIİÖŞÜ"));
		FString Out = Text;
		for (TCHAR& C : Out)
		{
			int32 At = INDEX_NONE;
			C = Small.FindChar(C, At) ? Capital[At] : FChar::ToUpper(C);
		}
		return Out;
	}

	const FLinearColor& GasColorOf(ECaveRoom Kind) { return Kind == ECaveRoom::HeavyGas ? HeavyGasColor : QuickGasColor; }
	constexpr float FallSeconds = 0.55f;
	constexpr float ShardSeconds = 9.f;
	/** The falling stones come this long after the tremor began */
	constexpr float StonesAfter = 1.4f;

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

	WallMaterial = Look(TEXT("/Game/Art/DailyCave/M_CaveDig.M_CaveDig"));
	RockMaterial = Look(TEXT("/Game/Art/DailyCave/M_BreakRock.M_BreakRock"));
	FlameMaterial = Look(TEXT("/Game/Art/DailyCave/M_CaveGas_Glow.M_CaveGas_Glow"));
	CrackMaterial = Look(TEXT("/Game/Art/DailyCave/M_RockVein.M_RockVein"));
	SoilChipMaterial = Look(TEXT("/Game/Art/DailyCave/M_SoilChip.M_SoilChip"));
	CartAsset = Mesh(TEXT("/Game/Art/Cave/SM_Cave_Minecart.SM_Cave_Minecart"));
	ChestAsset = Mesh(TEXT("/Game/Art/CaveFinds/SM_CaveChest_Closed.SM_CaveChest_Closed"));
	OpenChestAsset = Mesh(TEXT("/Game/Art/CaveFinds/SM_CaveChest_Open.SM_CaveChest_Open"));
	GemVeinMaterial = Look(TEXT("/Game/Art/DailyCave/M_RockVein_Gem.M_RockVein_Gem"));
	for (const TCHAR* Name : { TEXT("S1"), TEXT("S2"), TEXT("M1"), TEXT("M2"), TEXT("L1"), TEXT("L2") })
	{
		StripAssets.Add(Mesh(*FString::Printf(TEXT("/Game/Art/DailyCave/SM_CaveBed_Vein_%s.SM_CaveBed_Vein_%s"), Name, Name)));
	}
	GlintSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_CrystalGlint.SFX_Mine_CrystalGlint"));
	GemCrackSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_CrystalCrack.SFX_Mine_CrystalCrack"));
	GemPeelSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_CrystalPeel.SFX_Mine_CrystalPeel"));
	GasJetMesh = Mesh(TEXT("/Game/Art/DailyCave/SM_CaveGasJet.SM_CaveGasJet"));
	GasBillowMesh = Mesh(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Billow(TEXT("/Game/Art/DailyCave/M_CaveGasBillow.M_CaveGasBillow"));
	GasBillowMaterial = Billow.Object;
	GasLeakSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_GasLeak_Loop.SFX_Mine_GasLeak_Loop"));
	ShardsMesh = Mesh(TEXT("/Game/Art/DailyCave/SM_BreakRock_Shards.SM_BreakRock_Shards"));
	WallLanternAsset = Mesh(TEXT("/Game/Art/DailyCave/SM_CaveWallLantern.SM_CaveWallLantern"));
	PickSound = Sound(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	BreakSound = Sound(TEXT("/Game/Audio/Environment/SC_Mine_RockBreak.SC_Mine_RockBreak"));
	BellSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_ElevatorBell.SFX_Mine_ElevatorBell"));
	WinchSound = Sound(TEXT("/Game/Audio/Environment/SFX_Mine_WinchMove.SFX_Mine_WinchMove"));
	SettingsTable = Table(TEXT("/Game/Data/DT_DailyCave.DT_DailyCave"));
	DaysTable = Table(TEXT("/Game/Data/DT_CaveDays.DT_CaveDays"));
	LuckTable = Table(TEXT("/Game/Data/DT_CaveLuck.DT_CaveLuck"));
	TeamTable = Table(TEXT("/Game/Data/DT_CaveTeam.DT_CaveTeam"));

	CageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CageMesh"));
	CageMesh->SetupAttachment(RootScene);
	CageMesh->SetStaticMesh(Mesh(TEXT("/Game/Art/DailyCave/SM_CaveCage.SM_CaveCage")));
	CageMesh->SetRelativeLocation(FVector(0.f, 0.f, FDailyCaveLayout::StationZ));
	CageMesh->SetCollisionProfileName(TEXT("BlockAll"));
	CageLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CageLight"));
	CageLight->SetupAttachment(CageMesh);
	CageLight->SetRelativeLocation(FVector(-40.f, 0.f, 225.f));
	CageLight->SetIntensityUnits(ELightUnits::Candelas);
	CageLight->SetIntensity(8.f);
	CageLight->SetAttenuationRadius(620.f);
	CageLight->SetLightColor(FLinearColor(1.f, 0.66f, 0.36f));
	CageLight->SetCastShadows(false);
	SteadyEye = CreateDefaultSubobject<UPostProcessComponent>(TEXT("SteadyEye"));
	SteadyEye->SetupAttachment(RootScene);
	SteadyEye->bUnbound = true;
	SteadyEye->BlendWeight = 0.f;
	SteadyEye->Priority = 10.f;
	SteadyEye->Settings.bOverride_AutoExposureMinBrightness = true;
	SteadyEye->Settings.bOverride_AutoExposureMaxBrightness = true;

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
	LeverMeshes.Add(Fixed(TEXT("LeverInCage"), TEXT("SM_CaveCage_Lever"), CageMesh, FVector(119.4f, 288.1f, 143.f), -90.f));
	LeverMeshes.Add(Fixed(TEXT("LeverInHall"), TEXT("SM_CaveCage_Lever"), RootScene, FDailyCaveLayout::CallPost + FVector(13.f, 0.f, 128.f), 0.f));
	LeverMeshes.Add(Fixed(TEXT("LeverAtStation"), TEXT("SM_CaveCage_Lever"), RootScene, FDailyCaveLayout::CallPost + FVector(13.f, 0.f, Station + 136.f), 0.f));
	DeckMesh = Fixed(TEXT("StationDeck"), TEXT("SM_CaveStation_Deck"), RootScene, FVector(0.f, 0.f, Station), 0.f);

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

const FCaveTeamRow& ADailyCave::TeamRow(int32 Players) const
{
	static const FCaveTeamRow Fallback;
	const FCaveTeamRow* Best = nullptr;
	if (TeamTable)
	{
		TArray<FCaveTeamRow*> Rows;
		TeamTable->GetAllRows<FCaveTeamRow>(TEXT("DailyCave"), Rows);
		for (const FCaveTeamRow* Row : Rows)
		{
			if (!Best || (Row->Players <= Players && (Row->Players > Best->Players || Best->Players > Players)))
			{
				Best = Row;
			}
		}
	}
	return Best ? *Best : Fallback;
}

FDailyCaveOrder ADailyCave::OrderFor(int32 Day, int32 Seed, int32 Team, int32 Entrance) const
{
	const FCaveDayRow& Kind = DayRow(Day);
	const FCaveTeamRow& Size = TeamRow(Team);
	FDailyCaveOrder Order;
	Order.Seed = Seed;
	Order.LineLength = FMath::Clamp(Size.LineLength, 2600.f, 7400.f); // what the chunks reach
	Order.SoilDepth = FMath::Clamp(Size.SoilDepth, 450.f, 1000.f);
	TArray<FString> Names;
	Kind.HiddenRooms.ParseIntoArray(Names, TEXT(","));
	int32 Fogs = 0;
	for (const FString& Raw : Names)
	{
		if (Order.HiddenRooms.Num() >= Size.HiddenRooms)
		{
			break;
		}
		const FString Name = Raw.TrimStartAndEnd();
		const ECaveRoom Room = Name == TEXT("Old") ? ECaveRoom::Old : (Name == TEXT("QuickGas") ? ECaveRoom::QuickGas : (Name == TEXT("HeavyGas") ? ECaveRoom::HeavyGas : ECaveRoom::Loot));
		if (!IsGasRoom(Room) || Fogs++ < MaxFogs)
		{
			Order.HiddenRooms.Add(Room);
		}
	}
	Order.ClosedWays = FMath::Clamp(FMath::Min(Kind.ClosedWays, Size.MostClosedWays), 0, 4);
	Order.BuriedRocks = FMath::Clamp(FMath::RoundToInt(Kind.BuriedRocks * Size.Stones), 0, 200);
	Order.BuriedFinds = FMath::Clamp(Size.BuriedFinds, 0, 6);
	Order.bOldRails = Kind.bOldRails;
	Order.TimberEveryCm = Kind.TimberEveryCm;
	Order.LooseStones = FMath::Clamp(FMath::RoundToInt(Kind.LooseStones * Size.Stones), 0, 60);
	Order.bStationInRoom = bStationInRoom;
	Order.HardStones = Team > 2 ? 3 : 2; // G-354
	const FDailyCaveRow& Set = Settings();
	Order.MiddleFrom = FMath::Clamp(Set.MiddleFrom, 0.1f, 0.5f);
	Order.DeepFrom = FMath::Clamp(Set.DeepFrom, Order.MiddleFrom + 0.1f, 0.85f);
	Order.RichRoom = Set.RichRoom;
	Order.StoneBySize[0] = Set.SmallStone;
	Order.StoneBySize[1] = Set.MediumStone;
	Order.StoneBySize[2] = Set.LargeStone;
	Order.EntranceStone = Entrance >= 0 ? Entrance : EntranceStoneFor(UsualQuotaEach * Team);
	for (const FCaveLuckRow* Row : LuckRows())
	{
		Order.Beds.Add({ { Row->ChanceEntrance, Row->ChanceMiddle, Row->ChanceDeep }, Row->bPeel });
	}
	return Order;
}

int32 ADailyCave::PlayersNow() const
{
	return URocketYardScalingLibrary::GetActivePlayerCount(this);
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
			LoadCart(SavedStone, SavedFinds, SavedWear);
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
	if (State.Seed != BuiltSeed || State.Day != BuiltDay || State.Team != BuiltTeam || State.EntranceStone != BuiltEntrance)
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

void ADailyCave::NewDay(int32 Day, bool bQuiet)
{
	State = FDailyCaveState();
	State.Day = FMath::Max(1, Day);
	State.Team = static_cast<uint8>(FMath::Clamp(PlayersNow(), 1, 250));
	State.Seed = static_cast<int32>(HashCombine(GetTypeHash(RunSeed), GetTypeHash(State.Day * 7919)) & 0x7fffffff) | 1;
	const int32 Quota = StoneQuota();
	State.EntranceStone = EntranceStoneFor(Quota > 0 ? Quota : UsualQuotaEach * State.Team);
	StoneWorks.Reset();
	Landing.Reset();
	InGas.Reset();
	StonesFallAt = 0.f;
	const float Every = DayRow(State.Day).TremorEverySeconds;
	NextTremorAt = Every > 0.f ? Now() + 0.4f * Every : 0.f;

	const bool bFirst = BuiltSeed == 0;
	Build(bFirst);
	State.Broken.Init(0, (Layout->Rocks.Num() + 7) / 8);
	State.Fallen.Init(0, (Layout->Rocks.Num() + 7) / 8);
	const FIntPoint Grid = DigGrid();
	State.Digs.Init(0, (Grid.X * Grid.Y + 31) / 32);
	ShownDigs = State.Digs;
	State.Cracks.Init(0, Layout->Rocks.Num());
	State.Veins.Init(0, Layout->Rocks.Num());
	State.Gems.Init(0, Layout->Rocks.Num());
	ServerVeins({}, 0.f);
	CountSoil();
	bTouched = false;
	StoneGiven = 0;
	bLastPrizeOut = false;
	FindTaken.Init(false, Layout->Finds.Num());
	OddBag.Reset();
	ACaveOddity::AllRows(this, OddBag);
	for (int32 i = OddBag.Num() - 1; i > 0; --i)
	{
		OddBag.Swap(i, FMath::RandRange(0, i));
	}
	ShownBroken = State.Broken;
	ShownFallen = State.Fallen;
	if (MineCart && !bQuiet) // a quiet change finds it in the cage, maybe with a load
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
			if (!bQuiet && PC && PC->GetPawn() && IsInCave(PC->GetPawn()->GetActorLocation(), false))
			{
				const FCaveDayRow& Kind = DayRow(State.Day);
				TellMiner(PC->GetPawn(), FString::Printf(TEXT("%s! %s"), *Kind.DisplayName, *Kind.Notice), ENotifySeverity::Info);
			}
		}
	}
	PutHardStones();
	UE_LOG(LogTemp, Log, TEXT("[G-52] day %d seed %d for %d: %d hidden places, %d stones, %d finds, %.0f m2 of soil"), State.Day, State.Seed, State.Team, Layout->Places.Num(), Layout->Rocks.Num(), Layout->Finds.Num(), SoilTotal * FMath::Square(DigCell / 100.f));
}

void ADailyCave::PutHardStones()
{
	for (TActorIterator<AHardStone> It(GetWorld()); It; ++It)
	{
		It->Destroy();
	}
	for (const FCaveBay& Bay : Layout->Bays)
	{
		GetWorld()->SpawnActor<AHardStone>(AHardStone::StaticClass(), Bay.Stone * GetActorTransform());
	}
	if (Layout->Bays.Num() > 0)
	{
		ARockDrill::PutInBay(this, Layout->Bays[0].Drill * GetActorTransform());
	}
}

void ADailyCave::DropHardStone(const FTransform& Stone, ACH_Prisoner* Who, int32 Count, int32 Finds)
{
	if (!HasAuthority())
	{
		return;
	}
	const FVector Where = Stone.TransformPosition(FVector(52.0, 0.0, 70.0)), Out = Stone.GetRotation().GetForwardVector();
	const FVector Home = Stone.TransformPosition(FVector(190.0, 0.0, 40.0));
	const FVector Toss = Out * 150.0 + FVector(0.0, 0.0, 210.0);
	DropPieces(Where, Toss, Home, FMath::Max(0, Count), NoFind);
	const FVector2D At(GetActorTransform().InverseTransformPosition(Stone.GetLocation()));
	for (int32 i = 0; i < Finds; ++i)
	{
		uint8 Luck = NoFind;
		for (int32 Try = 0; Try < 40 && Luck == NoFind; ++Try)
		{
			Luck = DrawLuck(At); // there is something in it for certain
		}
		DropPieces(Where + FVector(0.0, 0.0, 34.0 * (i + 1)), Toss, Home, 0, Luck);
	}
	RYStats::Add(Who, ERYStat::Stone, Count);
}

bool ADailyCave::IsAboveMine(const AActor* Thing)
{
	const ADailyCave* Cave = Thing && !Thing->IsA<ADailyCave>() ? Get(Thing->GetWorld()) : nullptr;
	if (!Cave)
	{
		return false; // a trial map with another kind of mine
	}
	const FVector At = Thing->GetActorLocation();
	return !Cave->IsInCave(At, false) || Cave->GetActorTransform().InverseTransformPosition(At).Z > 520.0; // the shaft and the upper station
}

bool ADailyCave::IsInCave(const FVector& WorldLoc, bool bOutsideHall) const
{
	const FVector P = GetActorTransform().InverseTransformPosition(WorldLoc);
	const bool bInside = P.X > -760.0 && P.X < 9000.0 && FMath::Abs(P.Y) < 3560.0 && P.Z > -1600.0 && P.Z < FDailyCaveLayout::StationZ + 520.0;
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
		return GetActorTransform().TransformPosition(FVector(FMath::Cos(Angle) * 400.f, FMath::Sin(Angle) * 400.f, 108.f + 5.f * (i / 8)));
	};
	int32 Next = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (IsInCave(It->GetActorLocation(), true))
		{
			It->TeleportTo(Spot(Next++), It->GetActorRotation(), false, true);
		}
	}
	// G-H3: the guard would stand in the new rock, and nothing frees the one of the mine from there
	if (AAI_GuardPatrol* Guard = MineGuard.Get(); Guard && IsInCave(Guard->GetActorLocation(), true))
	{
		Guard->TeleportTo(Spot(Next++), Guard->GetActorRotation(), false, true);
	}
	// What lay on the old floor would be inside the new rock
	for (TActorIterator<AItemPickupActor> It(GetWorld()); It; ++It)
	{
		if (IsInCave(It->GetActorLocation(), true))
		{
			It->SetActorLocation(Spot(Next++) - FVector(0.0, 0.0, 70.0), false, nullptr, ETeleportType::TeleportPhysics);
		}
	}
	for (TActorIterator<ACaveOddity> It(GetWorld()); It; ++It)
	{
		// Also what is carried or stands in the cage may have its last safe place in a tunnel of yesterday
		const bool bLiesBelow = !It->GetAttachParentActor() && IsInCave(It->GetActorLocation(), true);
		if (bLiesBelow && It->IsLoot())
		{
			It->Destroy(); // G-75: stone nobody carried off stays in the old tunnels
			continue;
		}
		if (bLiesBelow || IsInCave(It->GetSafeSpot(), true))
		{
			It->NewSafeSpot(Spot(Next++) - FVector(0.0, 0.0, 40.0), bLiesBelow || (!It->GetAttachParentActor() && It->GetActorLocation().Z < GetActorLocation().Z - 1000.0));
		}
	}
}

FVector ADailyCave::GetHallWakeLocation() const
{
	return GetActorTransform().TransformPosition(FVector(-270.f, FMath::FRandRange(-60.f, 60.f), 110.f));
}

void ADailyCave::EnsureMineGuard()
{
	if (!HasAuthority() || !GetWorld() || !Layout.IsValid() || Layout->TrackLength < 600.f)
	{
		return;
	}

	TArray<FVector> Waypoints;
	const FTransform& Xf = GetActorTransform();
	const float MaxAlong = FMath::Min(Layout->TrackLength - 300.f, 5200.f);
	for (float Along = FDailyCaveLayout::HallRadius + 60.f; Along <= MaxAlong; Along += 400.f) // G-171: he goes there and back along it
	{
		Waypoints.Add(Xf.TransformPosition(Layout->OnTrack(Along) + FVector(0.f, 0.f, 96.f)));
	}
	if (Waypoints.Num() < 2)
	{
		Waypoints.Add(Xf.TransformPosition(Layout->OnTrack(600.f) + FVector(0.f, 0.f, 96.f)));
		Waypoints.Add(Xf.TransformPosition(Layout->OnTrack(FMath::Max(800.f, Layout->TrackLength * 0.5f)) + FVector(0.f, 0.f, 96.f)));
	}

	// G-171: his break is in the hall, his back to the tunnel; G-359: in the open corner before the cage, not squeezed in between it and the rock
	const FVector BreakSpot = Xf.TransformPosition(FVector(300.0, -355.0, 96.0));
	const FVector BreakLook = Xf.TransformPosition(FVector(0.0, -900.0, 96.0));
	// G-359: round the cage, from the lever over the freight's side and his break to the mouth of the tunnel; between the lever and the wall he does not fit
	TArray<FVector> HallWay;
	for (const FVector2D& P : { FVector2D(130.0, 435.0), FVector2D(0.0, 420.0), FVector2D(-240.0, 385.0), FVector2D(-243.0, 200.0), FVector2D(-243.0, 0.0), FVector2D(-243.0, -250.0),
		FVector2D(-240.0, -395.0), FVector2D(-40.0, -410.0), FVector2D(255.0, -385.0), FVector2D(420.0, -150.0) })
	{
		HallWay.Add(Xf.TransformPosition(FVector(P, 96.0)));
	}
	if (AAI_GuardPatrol* Existing = MineGuard.Get())
	{
		Existing->GiveHallWay(HallWay);
		Existing->GiveMineTour(Waypoints, BreakSpot, BreakLook);
		return;
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (AAI_GuardPatrol* Guard = GetWorld()->SpawnActor<AAI_GuardPatrol>(AAI_GuardPatrol::StaticClass(), FTransform(Waypoints[0]), Params))
	{
		Guard->GiveHallWay(HallWay);
		Guard->GiveMineTour(Waypoints, BreakSpot, BreakLook);
		MineGuard = Guard;
	}
}

// =====================================================================================================================
// Rock meshes
// =====================================================================================================================

namespace
{
	constexpr float CaveStep = 35.f;
	constexpr int32 ChunkCells = 12;
	constexpr int32 ChunksX = 23;
	constexpr int32 ChunksY = 11;
	constexpr int32 FirstCellX = -22;
	constexpr int32 FirstCellY = -66;
	constexpr float ChunkSide = ChunkCells * CaveStep;

	FBox2D ChunkArea(int32 Chunk)
	{
		const FVector2D From(FirstCellX * CaveStep + (Chunk % ChunksX) * ChunkSide, FirstCellY * CaveStep + (Chunk / ChunksX) * ChunkSide);
		return FBox2D(From, From + FVector2D(ChunkSide));
	}

	const FIntVector CaveCorners[8] = { {0,0,0}, {1,0,0}, {1,1,0}, {0,1,0}, {0,0,1}, {1,0,1}, {1,1,1}, {0,1,1} };
	/** One cell as six tetrahedra round the same diagonal */
	const int32 CaveTets[6][4] = { {0,5,1,6}, {0,1,2,6}, {0,2,3,6}, {0,3,7,6}, {0,7,4,6}, {0,4,5,6} };
}

void ADailyCave::ShapeChunk(const FDailyCaveLayout& Plan, int32 Chunk, const TArray<FCaveDig>& Digs, FChunkShape& Out)
{
	const int32 FromX = FirstCellX + (Chunk % ChunksX) * ChunkCells;
	const int32 FromY = FirstCellY + (Chunk / ChunksX) * ChunkCells;
	TArray<int32> Segments, Rooms;
	Plan.Gather(ChunkArea(Chunk).ExpandBy(CaveStep), Segments, Rooms);
	if (Segments.Num() + Rooms.Num() + Digs.Num() == 0)
	{
		return;
	}

	// One node more on every side, for the normals. Everything that does not depend on the height is worked out once per column.
	constexpr int32 Side = ChunkCells + 3;
	TArray<FCaveColumn> NodeColumns;
	NodeColumns.SetNum(Side * Side);
	float Low = TNumericLimits<float>::Max();
	float High = TNumericLimits<float>::Lowest();
	for (int32 Y = 0; Y < Side; ++Y)
	{
		for (int32 X = 0; X < Side; ++X)
		{
			FCaveColumn& C = NodeColumns[Y * Side + X];
			Plan.MakeColumn(FVector2D(FromX + X - 1, FromY + Y - 1) * CaveStep, Segments, Rooms, Digs, C);
			if (C.Open.Num() > 0 || C.Dig < 120.f)
			{
				Low = FMath::Min(Low, C.Floor);
				High = FMath::Max(High, C.Floor + FDailyCaveLayout::DigHeight);
				for (const FCaveColumn::FOpen& O : C.Open)
				{
					High = FMath::Max(High, C.Floor + O.Height);
				}
			}
			if (C.bStation)
			{
				Low = FMath::Min(Low, C.Floor);
				High = FMath::Max(High, FDailyCaveLayout::StationZ + 430.f);
			}
		}
	}
	if (High < Low)
	{
		return;
	}
	const FIntVector From(FromX, FromY, FMath::FloorToInt((Low - 40.f) / CaveStep));
	int32 TopCell = FMath::CeilToInt((High + 130.f) / CaveStep);
	if (Plan.bStationInRoom)
	{
		TopCell = FMath::Min(TopCell, FMath::FloorToInt((FDailyCaveLayout::StationZ - 24.f) / CaveStep)); // the shaft stays open: it ends inside the floor of the room above
	}
	const FIntVector Size(Side, Side, TopCell - From.Z + 3);
	TArray<float> Rock;
	Rock.SetNumUninitialized(Size.X * Size.Y * Size.Z);
	auto Index = [&Size](int32 X, int32 Y, int32 Z) { return (Z * Size.Y + Y) * Size.X + X; };
	for (int32 Y = 0; Y < Size.Y; ++Y)
	{
		for (int32 X = 0; X < Size.X; ++X)
		{
			const FCaveColumn& C = NodeColumns[Y * Side + X];
			const bool bSolid = C.IsSolid();
			for (int32 Z = 0; Z < Size.Z; ++Z)
			{
				Rock[Index(X, Y, Z)] = bSolid ? 400.f : Plan.RockIn(C, (From.Z + Z - 1) * CaveStep);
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
		/** Column of the nearer end */
		int32 Column = 0;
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
		const FIntVector& Near = T < 0.5f ? NA : NB;
		E.Column = Near.Y * Side + Near.X;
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
			// Red: soil (1) or black rock (0). Green: the pick was here. Blue: height over the floor / 4 m.
			{
				const FCaveColumn& C = NodeColumns[E.Column];
				bool bCut = false;
				Plan.RockIn(C, static_cast<float>(E.P.Z), &bCut);
				Out.Colors.Add(FLinearColor(Plan.SoilPart(C, static_cast<float>(E.P.Z)), bCut ? 1.f : 0.f, FMath::Clamp((static_cast<float>(E.P.Z) - C.Floor) / 400.f, 0.f, 1.f)).ToFColor(false));
			}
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
	C->CreateMeshSection(0, Shape.Vertices, Shape.Triangles, Shape.Normals, Shape.UVs, Shape.Colors, Shape.Tangents, true);
	C->SetMaterial(0, WallLook ? static_cast<UMaterialInterface*>(WallLook) : WallMaterial.Get());
}

void ADailyCave::Build(bool bAtOnce)
{
	BuiltDay = State.Day;
	BuiltSeed = State.Seed;
	BuiltTeam = State.Team;
	BuiltEntrance = State.EntranceStone;
	HideAllCracks();
	StoneMarks.Reset();
	Layout = MakeShared<FDailyCaveLayout>();
	Layout->Make(OrderFor(State.Day, State.Seed, State.Team, State.EntranceStone));
	PlanNests();
	// What has been dug before this machine came is in the first meshes already
	ChunkDigs.Reset();
	ChunkDigs.SetNum(ChunksX * ChunksY);
	OpenedAt.Init(NotYet, Layout->Places.Num());
	ShownDigs.Reset();
	DirtyChunks.Reset();
	DigJobs.Reset();
	for (int32 i = 0; i < Layout->NumFixedRocks; ++i)
	{
		if (Bit(State.Broken, i))
		{
			AddDig(FCaveDig(FVector2f(FVector2D(Layout->Rocks[i].At)), Layout->Rocks[i].Radius() + 18.f), false);
		}
	}
	ApplyDigs(false);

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
	auto Work = [Job = Shaping, Plan = Layout, Digs = ChunkDigs]()
	{
		const double Start = FPlatformTime::Seconds();
		ParallelFor(Job->Shapes.Num(), [&Job, &Plan, &Digs](int32 i)
		{
			Job->Shapes[i] = MakeShared<FChunkShape>();
			ShapeChunk(*Plan, i, Digs[i], *Job->Shapes[i]);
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
	if (HasAuthority())
	{
		EnsureMineGuard();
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
			auto Far = [](int32 i) { return FMath::Square((i % ChunksX) - 1.3f) + FMath::Square((i / ChunksX) - 5.f); };
			return Far(A.Key) > Far(B.Key); // taken from the end
		});
	}
	UE_LOG(LogTemp, Log, TEXT("[G-52] mine of day %d worked out in %.0f ms, %d triangles"), State.Day, Shaping->Milliseconds, Triangles);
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
	StandingRocks.Add(Rock);
	bBedsDirty = true;
}

void ADailyCave::RemoveRock(int32 Rock)
{
	const FCaveRock& R = Layout->Rocks[Rock];
	StandingRocks.Remove(Rock);
	bBedsDirty = true;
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
		for (const TWeakObjectPtr<UStaticMeshComponent>& Bed : M.Bed)
		{
			if (Bed.IsValid()) { Bed->DestroyComponent(); }
		}
	}
	Moving.Reset();
	StandingRocks.Reset();
	GlintedAt.Reset();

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
	ShowBeds();

	for (int32 i = 0; i < PropMeshes.Num(); ++i)
	{
		PropMeshes[i]->ClearInstances();
		PropMeshes[i]->AddInstances(Layout->Props[i], false);
	}

	// G-227: the old lanterns on the timber of the deeper corridor
	if (!WallLanternMeshes && WallLanternAsset)
	{
		WallLanternMeshes = NewObject<UInstancedStaticMeshComponent>(this);
		WallLanternMeshes->SetupAttachment(RootScene);
		WallLanternMeshes->SetStaticMesh(WallLanternAsset);
		WallLanternMeshes->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		WallLanternMeshes->SetCastShadow(false);
		WallLanternMeshes->RegisterComponent();
	}
	if (WallLanternMeshes)
	{
		WallLanternMeshes->ClearInstances();
		WallLanternMeshes->AddInstances(Layout->WallLanterns, false);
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
	if (!OldFlame && FlameMaterial)
	{
		OldFlame = UMaterialInstanceDynamic::Create(FlameMaterial, this);
		OldFlame->SetScalarParameterValue(TEXT("Glow"), OldLampGlow);
	}
	if (OldFlame && WallLanternMeshes)
	{
		OldFlame->SetVectorParameterValue(TEXT("Color"), bAllBlue ? Blue : FLinearColor(1.f, 0.42f, 0.10f));
		WallLanternMeshes->SetMaterial(1, OldFlame);
	}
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
	ShowLights();

	// The engine leaves out this kind of fog within 10 m of the eye unless told otherwise
	static IConsoleVariable* FogStart = IConsoleManager::Get().FindConsoleVariable(TEXT("r.LocalFogVolume.GlobalStartDistance"));
	if (FogStart && FogStart->GetFloat() > 0.f)
	{
		FogStart->Set(0.f, ECVF_SetByCode);
	}

	for (ULocalFogVolumeComponent* F : GasFogs)
	{
		F->SetVisibility(false); // TickGas shows those of open pockets
	}

	WinchMesh->SetVisibility(bStationInRoom);
	PulleyMesh->SetVisibility(bStationInRoom);
	// G-264: in the hall of the island the rails run over its own floor up to the cage
	DeckMesh->SetVisibility(!bStationInRoom);
	DeckMesh->SetCollisionEnabled(bStationInRoom ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	ShowRope(GetLiftZ());

	ShowCarts();
}

void ADailyCave::ShowCarts()
{
	for (int32 i = 0; i < CartMeshes.Num(); ++i)
	{
		const bool bUsed = Layout->Carts.IsValidIndex(i);
		CartMeshes[i]->SetVisibility(bUsed);
		CartMeshes[i]->SetCollisionEnabled(bUsed ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		if (bUsed)
		{
			const FCaveCart& Cart = Layout->Carts[i];
			CartMeshes[i]->SetStaticMesh(!Cart.bChest ? CartAsset : ((State.Searched & (1 << i)) ? OpenChestAsset : ChestAsset));
			CartMeshes[i]->SetRelativeLocationAndRotation(Cart.At, Cart.Rotation);
		}
	}
}

void ADailyCave::ShowLights()
{
	SteadyEye->Settings.AutoExposureMinBrightness = SteadyEye->Settings.AutoExposureMaxBrightness = FMath::Max(0.05f, Settings().EyeSetTo);
	const FCaveDayRow& Kind = DayRow(State.Day);
	const FLinearColor Blue = Kind.LampColor.B > Kind.LampColor.R ? Kind.LampColor : FLinearColor(0.22f, 0.48f, 1.f);
	for (int32 i = 0; i < CaveLights.Num(); ++i)
	{
		// Light without shadows would shine through the soil: a hidden place stays dark until somebody digs into it
		const bool bUsed = Layout->Lights.IsValidIndex(i) && (Layout->Lights[i].Place == INDEX_NONE || IsOpen(Layout->Lights[i].Place));
		CaveLights[i]->SetVisibility(bUsed);
		if (bUsed)
		{
			const FDailyCaveLayout::FLight& L = Layout->Lights[i];
			const bool bVent = L.Kind >= FDailyCaveLayout::ELight::QuickVent;
			CaveLights[i]->SetRelativeLocation(L.At);
			CaveLights[i]->SetIntensity(SteadyLight(L, Settings()));
			CaveLights[i]->SetAttenuationRadius(bVent ? 620.f : (L.Kind == FDailyCaveLayout::ELight::Old ? OldLampReach : (L.At.Z > 600.0 ? 950.f : Settings().LampReach)));
			CaveLights[i]->SetLightColor(bVent ? (L.Kind == FDailyCaveLayout::ELight::HeavyVent ? HeavyGasColor : QuickGasColor) : (L.Kind == FDailyCaveLayout::ELight::Blue ? Blue : Kind.LampColor));
		}
	}
}

void ADailyCave::ShowChanges()
{
	if (!Layout)
	{
		return;
	}
	ApplyDigs(true);
	ShowCarts();
	bBedsDirty |= ShownGems != State.Gems;
	for (int32 i = 0; i < Layout->Rocks.Num(); ++i)
	{
		const bool bLoose = Layout->Rocks[i].bLoose;
		const bool bWasThere = !Bit(ShownBroken, i) && (!bLoose || Bit(ShownFallen, i));
		const bool bIsThere = !Bit(State.Broken, i) && (!bLoose || Bit(State.Fallen, i));
		if (bWasThere && !bIsThere)
		{
			HideCracks(i);
			StoneMarks.Remove(i);
			if (!bLoose)
			{
				// Where the stone was there is no soil left
				AddDig(FCaveDig(FVector2f(FVector2D(Layout->Rocks[i].At)), Layout->Rocks[i].Radius() + 18.f), true);
			}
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
	CableMesh->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(20.f, Top - LiftZ - CageSocket) / 100.f));
	PulleyMesh->SetRelativeRotation(FRotator(FMath::RadiansToDegrees(LiftZ / 55.f), 0.f, 0.f));
}

void ADailyCave::TickWorks(float Time)
{
	const float Z = GetLiftZ();
	if (!FMath::IsNearlyEqual(static_cast<float>(CageMesh->GetRelativeLocation().Z), Z, 0.01f))
	{
		CageMesh->SetRelativeLocation(FVector(0.f, 0.f, Z));
	}
	ShowRope(Z);
	const bool bMoving = IsLiftMoving();
	if (HasAuthority() && bMoving)
	{
		ServerLift();
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const FVector At = CageMesh->GetComponentLocation() + FVector(0.0, 0.0, 250.0);
		if (bMoving && !bWasLiftMoving && WinchSound && GetWorld()->IsGameWorld())
		{
			if (!WinchAudio)
			{
				WinchAudio = NewObject<UAudioComponent>(this);
				WinchAudio->SetupAttachment(CageMesh);
				WinchAudio->SetRelativeLocation(FVector(0.0, 0.0, 250.0));
				WinchAudio->bAutoActivate = false;
				WinchAudio->SetSound(WinchSound);
				WinchAudio->RegisterComponent();
			}
			WinchAudio->FadeIn(0.3f, 0.45f);
		}
		if (bWasLiftMoving && !bMoving && WinchAudio)
		{
			WinchAudio->FadeOut(0.25f, 0.f);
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
	Item.DisplayName = FText::FromString(TEXT("Taş"));
	Item.Category = EItemCategory::LegalQuota;
	Item.BaseValue = FRYEconomyRow::Get().CaveStoneCoins; // G-172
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

UStaticMesh* ADailyCave::GetFindMesh(uint8 Luck)
{
	const TArray<const FCaveLuckRow*>& Rows = GetDefault<ADailyCave>()->LuckRows();
	return Rows.IsValidIndex(Luck) ? Rows[Luck]->Mesh.Get() : nullptr;
}

bool ADailyCave::HasCaveLoot(const UCOMP_PrisonerStash* Stash) const
{
	for (const FCaveLuckRow* Row : LuckRows())
	{
		if (Row->Category != EItemCategory::LegalQuota && Stash->CountItem(true, Row->ItemId) > 0) // G-89: stone and plain ore are never in the bag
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
// G-52: digging
// =====================================================================================================================

FIntPoint ADailyCave::DigGrid() const
{
	const FVector2D Size = (Layout->SoilMax - Layout->SoilMin) / DigCell;
	return FIntPoint(FMath::CeilToInt(Size.X), FMath::CeilToInt(Size.Y));
}

FVector2D ADailyCave::DigPoint(int32 Index) const
{
	const int32 Wide = DigGrid().X;
	return Layout->SoilMin + FVector2D(Index % Wide + 0.5, Index / Wide + 0.5) * DigCell;
}

void ADailyCave::ApplyDigs(bool bNow)
{
	if (ShownDigs.Num() != State.Digs.Num())
	{
		ShownDigs.Init(0, State.Digs.Num());
	}
	const float Radius = TeamRow(State.Team).DigRadius;
	const FIntPoint Grid = DigGrid();
	for (int32 Word = 0; Word < State.Digs.Num(); ++Word)
	{
		uint32 New = State.Digs[Word] & ~ShownDigs[Word];
		while (New)
		{
			const int32 Index = Word * 32 + FMath::CountTrailingZeros(New);
			New &= New - 1;
			if (Index < Grid.X * Grid.Y)
			{
				AddDig(FCaveDig(FVector2f(DigPoint(Index)), Radius), bNow);
			}
		}
		ShownDigs[Word] |= State.Digs[Word];
	}
}

void ADailyCave::AddDig(const FCaveDig& Dig, bool bNow)
{
	const FVector2D At(Dig.X, Dig.Y);
	const FBox2D Reach = FBox2D(At, At).ExpandBy(Dig.Z + 120.f + 2.f * CaveStep);
	const FVector2D First = (Reach.Min - ChunkArea(0).Min) / ChunkSide;
	const FVector2D Last = (Reach.Max - ChunkArea(0).Min) / ChunkSide;
	for (int32 Y = FMath::Max(0, FMath::FloorToInt(First.Y)); Y <= FMath::Min(ChunksY - 1, FMath::FloorToInt(Last.Y)); ++Y)
	{
		for (int32 X = FMath::Max(0, FMath::FloorToInt(First.X)); X <= FMath::Min(ChunksX - 1, FMath::FloorToInt(Last.X)); ++X)
		{
			const int32 Chunk = Y * ChunksX + X;
			ChunkDigs[Chunk].Add(Dig);
			// Its surface moves only where the column can come through: less far than what its slope looks at
			if (bNow && ChunkArea(Chunk).ExpandBy(Dig.Z + 30.f + CaveStep).IsInside(At))
			{
				DirtyChunks.Add(Chunk);
			}
		}
	}
	for (int32 i = 0; i < Layout->Places.Num(); ++i)
	{
		if (!IsOpen(i) && Layout->PlaceDistance(i, At) < Dig.Z + 35.f) // both walls are rough outwards: they meet a little before their planned lines do
		{
			OpenPlace(i, At, bNow);
		}
	}
}

void ADailyCave::OpenPlace(int32 Place, const FVector2D& From, bool bNow)
{
	OpenedAt[Place] = bNow ? Now() : LongAgo;
	if (!bNow)
	{
		return; // ShowDay comes next
	}
	ShowLights();
	const FCavePlace& P = Layout->Places[Place];
	const ECaveRoom Kind = P.Room != INDEX_NONE ? Layout->Rooms[P.Room].Kind : ECaveRoom::Hall;
	if (HasAuthority() && IsGasRoom(Kind))
	{
		// G-229: it streams out of the hole the pick has made
		const FCaveRoom& Room = Layout->Rooms[P.Room];
		const FVector2D Way = (From - FVector2D(Room.At)).GetSafeNormal();
		const FVector2D Hole = FVector2D(Room.At) + Way * Room.Radius;
		FCaveLeak& Leak = State.Leaks.AddDefaulted_GetRef();
		Leak.Place = static_cast<uint8>(Place);
		Leak.At = FVector(Hole, Layout->FloorZ(Hole) + GasHoleZ);
		Leak.Yaw = static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Way.Y, Way.X)));
		Leak.Start = Now();
		ForceNetUpdate();
	}
	if (HasAuthority() && SoilLeft.Num() > 0)
	{
		// The room itself was never soil to dig
		const FIntPoint Grid = DigGrid();
		for (TConstSetBitIterator<> It(SoilLeft); It; ++It)
		{
			if (Layout->PlaceDistance(Place, DigPoint(It.GetIndex())) <= 0.f)
			{
				SoilLeft[It.GetIndex()] = false;
			}
		}
		bVeinsEverywhere = true;
		if (GetWorld()->IsGameWorld())
		{
			TellCave(P.Corridor != INDEX_NONE ? TEXT("KAPALI KORİDOR BULUNDU! İçinden başka yerlere doğru kazabilirsin.")
				: (Kind == ECaveRoom::Treasure ? TEXT("EN DİPTEKİ GİZLİ ODA BULUNDU! Büyük ödül içeride.")
				: Kind == ECaveRoom::Loot ? TEXT("GANİMET ODASI BULUNDU! Taşlar yan yana dizilmiş.")
				: (Kind == ECaveRoom::Old ? TEXT("ESKİ ODA BULUNDU! Sandığı ve vagonu karıştır.") : TEXT("GAZ CEBİ AÇILDI! Gaz tünele doluyor!"))), IsGasRoom(Kind) ? ENotifySeverity::Danger : ENotifySeverity::Success);
			if (Kind == ECaveRoom::Treasure)
			{
				PutLastPrize(Place);
			}
		}
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const FVector Middle = GetActorTransform().TransformPosition(Layout->PlaceMiddle(Place) + FVector(0.0, 0.0, 120.0));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Middle, 1.f, 0.6f);
		URYTactileFX::Sound(this, nullptr, IsGasRoom(Kind) ? ERYProcSfx::Hiss : ERYProcSfx::Rustle, Middle, 1.f, 0.6f);
		if (!IsGasRoom(Kind)) // the gas makes its own cloud
		{
			URYTactileFX::Puff(this, Middle, FVector::UpVector, SoilDust, 3.f);
		}
		URYTactileFX::ShakeNearby(this, Middle, 900.f, 0.4f);
	}
}

void ADailyCave::TickDigs()
{
	if (Shaping || Waiting.Num() > 0)
	{
		return; // the day itself comes first
	}
	int32 Shown = 0;
	for (int32 i = DigJobs.Num() - 1; i >= 0 && Shown < 2; --i) // the rest in the next frame
	{
		if (DigJobs[i]->bDone)
		{
			++Shown;
			ShowChunk(DigJobs[i]->Chunk, DigJobs[i]->Shape, true);
			DigJobs.RemoveAt(i);
		}
	}
	for (auto It = DirtyChunks.CreateIterator(); It; ++It)
	{
		const int32 Chunk = *It;
		if (DigJobs.ContainsByPredicate([Chunk](const TSharedPtr<FDigJob>& J) { return J->Chunk == Chunk; }))
		{
			continue; // one after the other, so an older shape never replaces a newer one
		}
		TSharedPtr<FDigJob> Job = MakeShared<FDigJob>();
		Job->Chunk = Chunk;
		DigJobs.Add(Job);
		Async(EAsyncExecution::ThreadPool, [Job, Plan = Layout, Digs = ChunkDigs[Chunk]]()
		{
			ShapeChunk(*Plan, Job->Chunk, Digs, Job->Shape);
			Job->bDone = true;
		});
		It.RemoveCurrent();
	}
}

FCaveGasLeak ADailyCave::GasRules() const
{
	const FDailyCaveRow& Set = Settings();
	FCaveGasLeak Rules;
	Rules.Reach = Set.GasReach;
	Rules.GrowSeconds = Set.GasGrowSeconds;
	Rules.LeakSeconds = Set.GasLeakSeconds;
	Rules.FadeSeconds = Set.GasFadeSeconds;
	return Rules;
}

void ADailyCave::TickGas(float Time)
{
	const FCaveGasLeak Rules = GasRules();
	const bool bCosmetic = URYTactileFX::ShowsCosmetics(this) || !GetWorld()->IsGameWorld();
	float Quick = 0.f;
	float Heavy = 0.f;
	bool bSlotUsed[MaxLeaks] = {};
	for (int32 n = FMath::Max(0, State.Leaks.Num() - MaxLeaks); bCosmetic && n < State.Leaks.Num(); ++n)
	{
		const FCaveLeak& Leak = State.Leaks[n];
		const float Age = Time - Leak.Start;
		if (!Layout->Places.IsValidIndex(Leak.Place) || Layout->Places[Leak.Place].Room == INDEX_NONE || Rules.IsOver(Age))
		{
			continue;
		}
		const ECaveRoom Kind = Layout->Rooms[Layout->Places[Leak.Place].Room].Kind;
		const bool bHeavy = Kind == ECaveRoom::HeavyGas;
		const FLinearColor& Color = GasColorOf(Kind);
		const float Radius = Rules.Radius(Age);
		const float Dense = Rules.Density(Age);
		const float Jet = Rules.Jet(Age);
		const int32 Slot = n % MaxLeaks;
		bSlotUsed[Slot] = true;
		(bHeavy ? Heavy : Quick) = FMath::Max(bHeavy ? Heavy : Quick, Dense);

		// The cloud, and its denser core that rolls slowly
		const FVector Out = FRotator(0.f, Leak.Yaw, 0.f).Vector();
		for (int32 k = 0; k < 2; ++k)
		{
			ULocalFogVolumeComponent* F = GasFogs[2 * Slot + k];
			const float Size = k == 0 ? Radius : 0.55f * Radius;
			const FVector Roll(0.06 * Radius * FMath::Sin(0.7f * Time + n), 0.06 * Radius * FMath::Cos(0.53f * Time), 0.0);
			const FVector At = Leak.At + (k == 0 ? FVector::ZeroVector : Out * (0.22 * Radius) + Roll + FVector(0.0, 0.0, bHeavy ? -70.0 : 75.0));
			const FTransform Wanted(FQuat::Identity, At, FVector(FMath::Max(0.02f, Size / ULocalFogVolumeComponent::GetBaseVolumeSize())));
			F->SetRelativeTransform(Wanted);
			F->SetFogAlbedo(FLinearColor(0.12f, 0.12f, 0.12f) + Color * 0.8f);
			F->SetFogEmissive(Color * (bHeavy ? 0.22f : 0.085f));
			F->SetRadialFogExtinction((k == 0 ? GasThick : GasCoreThick) * Dense);
			F->SetHeightFogExtinction((k == 0 ? 0.6f : 0.f) * GasThick * Dense);
			F->SetVisibility(Dense > 0.005f);
		}

		// The jet, its hiss and the billows
		while (GasJets.Num() < MaxLeaks)
		{
			UMaterialInstanceDynamic* Rolling = GasBillowMaterial ? UMaterialInstanceDynamic::Create(GasBillowMaterial, this) : nullptr;
			GasBillowLooks.Add(Rolling);
			for (int32 k = 0; k < BillowsEach; ++k)
			{
				UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(this);
				B->SetupAttachment(RootScene);
				B->SetStaticMesh(GasBillowMesh);
				B->SetMaterial(0, Rolling);
				B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				B->SetCastShadow(false);
				B->SetVisibility(false);
				B->RegisterComponent();
				GasBillows.Add(B);
			}
			UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
			C->SetupAttachment(RootScene);
			C->SetStaticMesh(GasJetMesh);
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->SetVisibility(false);
			C->RegisterComponent();
			GasJets.Add(C);
			GasJetLooks.Add(GasJetMesh ? C->CreateDynamicMaterialInstance(0) : nullptr);
			UAudioComponent* A = NewObject<UAudioComponent>(this);
			A->SetupAttachment(RootScene);
			A->bAutoActivate = false;
			A->SetSound(GasLeakSound);
			A->RegisterComponent();
			GasHisses.Add(A);
		}
		GasJets[Slot]->SetRelativeTransform(FTransform(FRotator(0.f, Leak.Yaw, 0.f), Leak.At, FVector(0.4f + 0.6f * Jet)));
		GasJets[Slot]->SetVisibility(Jet > 0.01f);
		if (UMaterialInstanceDynamic* Look = GasJetLooks[Slot])
		{
			Look->SetVectorParameterValue(TEXT("Color"), Color);
			Look->SetScalarParameterValue(TEXT("Strength"), Jet);
		}
		const FVector Side(-Out.Y, Out.X, 0.0);
		for (int32 k = 0; k < BillowsEach; ++k)
		{
			const FVector4f& B = GasBillowAt[k];
			const float Turn = 0.35f * Time + 1.9f * k;
			const FVector Roll(12.0 * FMath::Sin(Turn), 12.0 * FMath::Cos(1.3f * Turn), 14.0 * FMath::Sin(0.8f * Turn));
			const FVector At = Leak.At + Out * (B.X * Radius) + Side * (B.Y * Radius) + FVector(0.0, 0.0, FMath::Min(1.f, Radius / 300.f) * (B.Z + (bHeavy ? -35.f : 30.f))) + Roll;
			const float Size = FMath::Min(GasBillowWidest, FMath::Max(14.f, B.W * Radius * 1.25f)) / 50.f; // the sphere has a radius of 50
			GasBillows[Slot * BillowsEach + k]->SetRelativeTransform(FTransform(FRotator(0.f, 20.f * Turn, 0.f), At, FVector(Size, Size * 1.15f, Size * 0.85f)));
			GasBillows[Slot * BillowsEach + k]->SetVisibility(GasBillowLooks[Slot] && Dense > 0.01f);
		}
		if (UMaterialInstanceDynamic* Rolling = GasBillowLooks[Slot])
		{
			Rolling->SetVectorParameterValue(TEXT("Color"), Color);
			Rolling->SetScalarParameterValue(TEXT("Strength"), GasBillowThick * Dense);
		}
		UAudioComponent* Hiss = GasHisses[Slot];
		if (Jet > 0.01f && GetWorld()->IsGameWorld())
		{
			Hiss->SetRelativeLocation(Leak.At);
			Hiss->SetVolumeMultiplier(0.9f * Jet);
			Hiss->SetPitchMultiplier(bHeavy ? 0.72f : 1.12f);
			if (!Hiss->IsPlaying())
			{
				Hiss->Play();
			}
		}
		else if (Hiss->IsPlaying())
		{
			Hiss->Stop();
		}
	}
	for (int32 Slot = 0; Slot < MaxLeaks; ++Slot)
	{
		if (!bSlotUsed[Slot] && GasFogs[2 * Slot]->IsVisible())
		{
			GasFogs[2 * Slot]->SetVisibility(false);
			GasFogs[2 * Slot + 1]->SetVisibility(false);
		}
		if (!bSlotUsed[Slot] && GasJets.IsValidIndex(Slot))
		{
			GasJets[Slot]->SetVisibility(false);
			for (int32 k = 0; k < BillowsEach; ++k)
			{
				GasBillows[Slot * BillowsEach + k]->SetVisibility(false);
			}
			if (GasHisses[Slot]->IsPlaying())
			{
				GasHisses[Slot]->Stop();
			}
		}
	}
	// The vent in the pocket glows only while gas comes out of it
	for (int32 i = 0; i < Layout->Lights.Num() && i < CaveLights.Num(); ++i)
	{
		const FDailyCaveLayout::FLight& L = Layout->Lights[i];
		if (L.Kind >= FDailyCaveLayout::ELight::QuickVent && IsOpen(L.Place))
		{
			const FCaveLeak* Leak = State.Leaks.FindByPredicate([&L](const FCaveLeak& K) { return K.Place == L.Place; });
			CaveLights[i]->SetIntensity(Leak ? SteadyLight(L, Settings()) * Rules.Density(Time - Leak->Start) * FMath::Clamp(Rules.Radius(Time - Leak->Start) / Rules.Reach, 0.15f, 1.f) : 0.f);
		}
	}
	if (QuickGlow)
	{
		QuickGlow->SetScalarParameterValue(TEXT("Glow"), 5.f * Quick);
	}
	if (HeavyGlow)
	{
		HeavyGlow->SetScalarParameterValue(TEXT("Glow"), 5.f * Heavy);
	}
}

void ADailyCave::TickSeep(float Time)
{
	if (SeepJet && SeepLook)
	{
		const float Part = (Time - SeepStart) / SeepLasts;
		SeepJet->SetVisibility(Part > 0.f && Part < 1.f);
		SeepLook->SetScalarParameterValue(TEXT("Strength"), SeepStrength * FMath::Sin(UE_PI * FMath::Clamp(Part, 0.f, 1.f)));
	}
	if (Time < NextSeep)
	{
		return;
	}
	NextSeep = Time + SeepLasts + FMath::FRandRange(0.1f, 0.8f);
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Camera || !IsInCave(Camera->GetCameraLocation(), true))
	{
		return;
	}
	const FVector Eye = Camera->GetCameraLocation();
	const FVector2D Here(GetActorTransform().InverseTransformPosition(Eye));
	for (int32 i = 0; i < Layout->Places.Num(); ++i)
	{
		const int32 Room = Layout->Places[i].Room;
		const float Far = Room != INDEX_NONE && IsGasRoom(Layout->Rooms[Room].Kind) && !IsOpen(i) ? Layout->PlaceDistance(i, Here) : 1.0e6f;
		if (Far > Settings().GasSeepReach)
		{
			continue;
		}
		const ECaveRoom Kind = Layout->Rooms[Room].Kind;
		const FVector Middle = GetActorTransform().TransformPosition(Layout->PlaceMiddle(i) + FVector(FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(60.f, 165.f)));
		FHitResult Hit;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveSeep), false, UGameplayStatics::GetPlayerPawn(this, 0));
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, Middle, ECC_Visibility, Params) || !Cast<UProceduralMeshComponent>(Hit.GetComponent()))
		{
			continue;
		}
		const float Near = 1.f - FMath::Clamp(Far / Settings().GasSeepReach, 0.f, 1.f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Hiss, Hit.ImpactPoint, FMath::Lerp(0.05f, 0.26f, Near), Kind == ECaveRoom::HeavyGas ? 0.65f : 1.25f);
		if (!SeepJet && GasJetMesh)
		{
			SeepJet = NewObject<UStaticMeshComponent>(this);
			SeepJet->SetupAttachment(RootScene);
			SeepJet->SetStaticMesh(GasJetMesh);
			SeepJet->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			SeepJet->SetCastShadow(false);
			SeepJet->SetVisibility(false);
			SeepJet->RegisterComponent();
			SeepLook = SeepJet->CreateDynamicMaterialInstance(0);
		}
		if (SeepJet && SeepLook)
		{
			// yellow gas rises, purple gas sinks
			const FVector Way = (Hit.ImpactNormal + FVector(0.0, 0.0, Kind == ECaveRoom::HeavyGas ? -0.9 : 0.9)).GetSafeNormal();
			SeepJet->SetWorldTransform(FTransform(Way.Rotation(), Hit.ImpactPoint, FVector(SeepSize * (0.75f + 0.5f * Near))));
			SeepLook->SetVectorParameterValue(TEXT("Color"), GasColorOf(Kind));
			SeepStart = Time;
			return; // one at a time
		}
	}
}

float ADailyCave::Hollow(const FVector2D& At, FVector2D* OutTo) const
{
	const float Hearing = FMath::Max(50.f, Settings().HollowHearing);
	float Near = Hearing;
	int32 Nearest = INDEX_NONE;
	for (int32 i = 0; i < Layout->Places.Num(); ++i)
	{
		const float Far = IsOpen(i) ? Hearing : Layout->PlaceDistance(i, At) - TeamRow(State.Team).DigRadius;
		if (Far < Near)
		{
			Near = Far;
			Nearest = i;
		}
	}
	if (Nearest == INDEX_NONE)
	{
		return 0.f;
	}
	if (OutTo)
	{
		float Best = 1.0e6f;
		for (int32 k = 0; k < 16; ++k)
		{
			const FVector2D Way(FMath::Cos(k * UE_TWO_PI / 16.f), FMath::Sin(k * UE_TWO_PI / 16.f));
			const float Far = Layout->PlaceDistance(Nearest, At + Way * 60.0);
			if (Far < Best)
			{
				Best = Far;
				*OutTo = Way;
			}
		}
	}
	return FMath::Clamp(1.f - Near / Hearing, 0.f, 1.f);
}

void ADailyCave::Multicast_Dig_Implementation(FVector_NetQuantize Loc)
{
	if (!Layout || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	ARYRockChips::Spawn(this, Loc, SoilChipMaterial, 9);
	URYTactileFX::Puff(this, Loc, FVector::UpVector, SoilDust, 0.9f);
	const FVector P = GetActorTransform().InverseTransformPosition(Loc);
	FVector2D To = FVector2D::ZeroVector;
	const float Empty = Hollow(FVector2D(P), &To);
	// Full soil answers short and dull; the nearer a hidden place, the deeper and longer the blow rings
	UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 0.55f, FMath::FRandRange(0.62f, 0.7f));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Loc, 0.5f, FMath::FRandRange(0.7f, 0.85f));
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, FMath::Lerp(0.3f, 1.f, Empty), FMath::Lerp(1.35f, 0.5f, Empty));
	if (Empty > 0.05f)
	{
		// Dust is blown out of the cracks on the side where the hollow is
		const FVector Side = GetActorTransform().TransformVectorNoScale(FVector(To, 0.0));
		FHitResult Hit;
		const FVector From = Loc - Side * 60.0;
		const FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveHollow), false);
		const bool bWall = GetWorld()->LineTraceSingleByChannel(Hit, From, From + Side * 320.0, ECC_Visibility, Params) && Hit.GetActor() == this;
		const FVector At = bWall ? Hit.ImpactPoint : Loc + Side * 70.0;
		FRYBurstParams Dust = FRYBurstParams::Dust(PaleDust, FMath::RoundToInt(3.f + 11.f * Empty));
		Dust.Speed *= 0.6f + Empty;
		URYTactileFX::Burst(this, At + FVector(0.0, 0.0, 15.0), -Side, Dust);
	}
}

void ADailyCave::Multicast_Prize_Implementation(FVector_NetQuantize Loc, bool bLast)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		FRYBurstParams Sparks = FRYBurstParams::Sparks(bLast ? 40 : 22);
		Sparks.Color = Sparks.LightColor = FLinearColor(1.f, 0.72f, 0.15f);
		URYTactileFX::Burst(this, Loc, FVector::UpVector, Sparks);
		URYTactileFX::Flash(this, Loc, FLinearColor(1.f, 0.7f, 0.2f), bLast ? 9000.f : 5000.f, 1200.f, bLast ? 1.6f : 0.9f);
		URYTactileFX::Puff(this, Loc, FVector::UpVector, SoilDust, 2.f);
		UGameplayStatics::PlaySoundAtLocation(this, BellSound, Loc, 0.8f, bLast ? 1.f : 1.5f);
	}
}

void ADailyCave::CountSoil()
{
	const FIntPoint Grid = DigGrid();
	SoilLeft.Init(false, Grid.X * Grid.Y);
	SoilTotal = 0;
	SoilGone = 0;
	for (int32 i = 0; i < Grid.X * Grid.Y; ++i)
	{
		const FVector2D At = DigPoint(i);
		if (Layout->SoilEdge(At) < 0.f && Layout->OpenDistance(At, false) > 0.f)
		{
			SoilLeft[i] = true;
			++SoilTotal;
		}
	}
}

int32 ADailyCave::SoilCount(const FVector2D& At, float Radius) const
{
	return const_cast<ADailyCave*>(this)->SoilIn(At, Radius, false); // only counts
}

int32 ADailyCave::SoilIn(const FVector2D& At, float Radius, bool bTake)
{
	const FIntPoint Grid = DigGrid();
	const FVector2D Mid = (At - Layout->SoilMin) / DigCell - FVector2D(0.5);
	const float Cells = Radius / DigCell;
	int32 Count = 0;
	for (int32 Y = FMath::Max(0, FMath::CeilToInt(Mid.Y - Cells)); Y <= FMath::Min(Grid.Y - 1, FMath::FloorToInt(Mid.Y + Cells)); ++Y)
	{
		for (int32 X = FMath::Max(0, FMath::CeilToInt(Mid.X - Cells)); X <= FMath::Min(Grid.X - 1, FMath::FloorToInt(Mid.X + Cells)); ++X)
		{
			const int32 Index = Y * Grid.X + X;
			if (SoilLeft[Index] && FVector2D::DistSquared(FVector2D(X, Y), Mid) <= FMath::Square(Cells))
			{
				++Count;
				if (bTake)
				{
					SoilLeft[Index] = false;
					SoilGone += Layout->ZoneAt(DigPoint(Index)) != ECaveZone::Entrance ? 1 : 0;
				}
			}
		}
	}
	return Count;
}

TArray<int32> ADailyCave::BlowCells(const FVector2D& Hit, const FVector2D& Way, float Wider) const
{
	const float Radius = TeamRow(State.Team).DigRadius;
	const FIntPoint Grid = DigGrid();
	auto Dug = [this](int32 Index) { return (State.Digs[Index / 32] & (1u << (Index % 32))) != 0; };

	// The place that takes most soil out ahead of the pick; the pick bites a little deeper where the wall is nearly gone
	int32 Best = INDEX_NONE;
	int32 BestGain = 0;
	const float Bite = Radius * (1.f - FMath::Clamp(Settings().DigBite, 0.2f, 1.f));
	for (float Push = 0.f; Push <= 90.f && BestGain < 3; Push += 15.f)
	{
		const FVector2D At = Hit + Way * (Push - Bite);
		const FIntPoint C(FMath::FloorToInt((At.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((At.Y - Layout->SoilMin.Y) / DigCell));
		if (C.X < 0 || C.Y < 0 || C.X >= Grid.X || C.Y >= Grid.Y || Layout->SoilEdge(Hit + Way * FMath::Min(Push, 45.f)) > -4.f)
		{
			continue;
		}
		const int32 Index = C.Y * Grid.X + C.X;
		const int32 Gain = Dug(Index) ? 0 : SoilCount(DigPoint(Index), Radius);
		if (Gain > BestGain)
		{
			Best = Index;
			BestGain = Gain;
		}
	}
	TArray<int32> Cells;
	if (Best == INDEX_NONE)
	{
		return Cells;
	}
	Cells.Add(Best);

	// G-72: a wider pick opens the wall to both sides of it as well; the places overlap, so nothing is left standing between them
	const FVector2D Side(-Way.Y, Way.X);
	const int32 Steps = FMath::Max(0, FMath::RoundToInt(Wider / DigCell)); // digs lie on the grid: whole steps, or two levels would dig alike
	for (const int32 Step : { -(Steps / 2), Steps - Steps / 2 })
	{
		const FVector2D At = DigPoint(Best) + Side * (Step * DigCell);
		const FIntPoint C(FMath::FloorToInt((At.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((At.Y - Layout->SoilMin.Y) / DigCell));
		if (C.X < 0 || C.Y < 0 || C.X >= Grid.X || C.Y >= Grid.Y || Layout->SoilEdge(At) > -4.f)
		{
			continue;
		}
		const int32 Index = C.Y * Grid.X + C.X;
		if (Index != Best && !Dug(Index) && SoilCount(DigPoint(Index), Radius) > 0)
		{
			Cells.AddUnique(Index);
		}
	}
	return Cells;
}

float ADailyCave::GetFirstDigWidth() const
{
	return 2.f * TeamRow(State.Team).DigRadius;
}

void ADailyCave::ServerDig(ACH_Prisoner* Miner, const FVector& HitWorld)
{
	// Who, how far, how often: the server's own trace from the miner's eyes after a swing it has allowed (UCOMP_PrisonerTools)
	const FVector P = GetActorTransform().InverseTransformPosition(HitWorld);
	const FVector2D Hit(P);
	const FVector Look = GetActorTransform().InverseTransformVectorNoScale(FRotator(0.f, Miner->GetControlRotation().Yaw, 0.f).Vector());
	const FVector2D Way = FVector2D(Look).GetSafeNormal();
	const float Up = static_cast<float>(P.Z) - Layout->FloorZ(Hit);

	auto Refuse = [&](const TCHAR* Why)
	{
		Multicast_Blow(HitWorld, 255);
		TellMiner(Miner, Why, ENotifySeverity::Warning);
	};
	if (Up > FDailyCaveLayout::DigHeight + 25.f)
	{
		Refuse(TEXT("Tavan kara kaya, kazılmaz. Kahverengi toprağı yana doğru kaz!"));
		return;
	}
	const TArray<int32> Cells = BlowCells(Hit, Way, UCOMP_PrisonerTools::GetDigWider(Miner->GetToolLevel(0)));
	if (Cells.Num() == 0)
	{
		Refuse(Up < 14.f ? TEXT("Zemin kara kaya, kazılmaz. Kahverengi duvarı kaz!") : TEXT("Kara kaya kazılmaz. Kahverengi toprağı kaz!"));
		return;
	}
	Multicast_Dig(HitWorld);
	TakeOut(Miner, Cells, HitWorld);
}

bool ADailyCave::ServerSuck(ACH_Prisoner* Miner, const UPrimitiveComponent* HitComp, const FVector& HitWorldLoc)
{
	// Who, how far, how often: UCOMP_SoilVacuum, which runs on the server's own clock and trace
	if (!HasAuthority() || !Miner || !Layout || !Cast<UProceduralMeshComponent>(HitComp))
	{
		return false;
	}
	const FVector P = GetActorTransform().InverseTransformPosition(HitWorldLoc);
	const FVector Look = GetActorTransform().InverseTransformVectorNoScale(FRotator(0.f, Miner->GetControlRotation().Yaw, 0.f).Vector());
	if (P.Z - Layout->FloorZ(FVector2D(P)) > FDailyCaveLayout::DigHeight + 25.f)
	{
		return false;
	}
	const TArray<int32> Cells = BlowCells(FVector2D(P), FVector2D(Look).GetSafeNormal(), UCOMP_PrisonerTools::GetDigWider(Miner->GetToolLevel(0)) + Settings().VacuumWider);
	if (Cells.Num() == 0)
	{
		return false;
	}
	TakeOut(Miner, Cells, HitWorldLoc);
	return true;
}

bool ADailyCave::IsDug(const FVector2D& At, float Radius) const
{
	const FIntPoint Grid = DigGrid();
	const int32 Around = FMath::CeilToInt(Radius / DigCell);
	const FIntPoint C(FMath::FloorToInt((At.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((At.Y - Layout->SoilMin.Y) / DigCell));
	for (int32 Y = FMath::Max(0, C.Y - Around); Y <= FMath::Min(Grid.Y - 1, C.Y + Around); ++Y)
	{
		for (int32 X = FMath::Max(0, C.X - Around); X <= FMath::Min(Grid.X - 1, C.X + Around); ++X)
		{
			const int32 Index = Y * Grid.X + X;
			if (State.Digs.IsValidIndex(Index / 32) && (State.Digs[Index / 32] & (1u << (Index % 32))) != 0 && FVector2D::DistSquared(DigPoint(Index), At) < FMath::Square(Radius))
			{
				return true;
			}
		}
	}
	return false;
}

bool ADailyCave::IsSoil(const UPrimitiveComponent* HitComp, const FVector& HitWorldLoc, const FVector& Way) const
{
	if (!Layout || !Cast<UProceduralMeshComponent>(HitComp))
	{
		return false;
	}
	const FVector P = GetActorTransform().InverseTransformPosition(HitWorldLoc);
	if (P.Z - Layout->FloorZ(FVector2D(P)) > FDailyCaveLayout::DigHeight + 25.f)
	{
		return false;
	}
	const FVector2D Ahead = FVector2D(GetActorTransform().InverseTransformVectorNoScale(Way)).GetSafeNormal();
	const float Radius = TeamRow(State.Team).DigRadius;
	for (const float Push : { 20.f, 45.f, 70.f }) // as far as BlowCells looks into the wall
	{
		const FVector2D At = FVector2D(P) + Ahead * Push;
		if (Layout->SoilEdge(At) > -4.f || Layout->OpenDistance(At) < 0.f)
		{
			continue;
		}
		if (!IsDug(At, Radius))
		{
			return true;
		}
	}
	return false;
}

float ADailyCave::HollowNear(const FVector& WorldLoc) const
{
	return Layout ? Hollow(FVector2D(GetActorTransform().InverseTransformPosition(WorldLoc))) : 0.f;
}

void ADailyCave::TakeOut(ACH_Prisoner* Miner, const TArray<int32>& Cells, const FVector& HitWorld)
{
	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Miner->GetController(), EWorkJobType::Mining, HitWorld);
	}
	bTouched = true;
	TArray<FVector2D> Places;
	for (const int32 Cell : Cells)
	{
		State.Digs[Cell / 32] |= 1u << (Cell % 32);
		Places.Add(DigPoint(Cell));
		SoilIn(Places.Last(), TeamRow(State.Team).DigRadius, true);
	}
	Changed();
	ServerVeins(Places, TeamRow(State.Team).DigRadius); // a stone may have come to light
	ServerRewards(Miner, Places);
}

int32 ADailyCave::StoneQuota() const
{
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	const FName Stone(TEXT("Stone"));
	const FResourceQuotaEntry* Entry = GS ? GS->DailyQuotas.FindByPredicate([Stone](const FResourceQuotaEntry& E) { return E.ResourceId == Stone; }) : nullptr;
	return Entry ? Entry->TargetAmount : 0;
}

int32 ADailyCave::EntranceStoneFor(int32 Quota) const
{
	return FMath::Max(1, FMath::FloorToInt(Quota * FMath::Clamp(Settings().EntranceQuota, 0.f, 0.4f)));
}

void ADailyCave::ServerRewards(ACH_Prisoner* Miner, const TArray<FVector2D>& Places)
{
	const FVector2D At = Places[0];
	const FDailyCaveRow& Set = Settings();
	const FVector Front = Miner->GetActorLocation() + FRotator(0.f, Miner->GetControlRotation().Yaw, 0.f).Vector() * 75.f + FVector(0.0, 0.0, 30.0);
	const FVector Toss = (Miner->GetActorLocation() - Front).GetSafeNormal2D() * 60.f + FVector(0.0, 0.0, 260.0);

	// Beyond the entrance the stone for the quota keeps step with the digging: nobody goes up without it
	const float SquareMetres = SoilGone * FMath::Square(DigCell / 100.f);
	const int32 Due = FMath::Min(StoneQuota(), FMath::FloorToInt(SquareMetres / FMath::Max(1.f, Set.SoilPerStone)));
	const FVector Dug = GetActorTransform().TransformPosition(FVector(At, Layout->FloorZ(At) + 70.f)); // where the soil is surely gone
	if (Due - StoneGiven >= FMath::Max(1, Set.PieceStone) || (StoneGiven < Due && Due == StoneQuota()))
	{
		const int32 Missing = Due - StoneGiven;
		StoneGiven = Due;
		DropFind(Miner, Dug, Missing, NoFind, true);
	}

	// An absurd find lay here
	for (int32 i = 0; i < FindTaken.Num(); ++i)
	{
		const float Reach = TeamRow(State.Team).DigRadius + 25.f;
		if (!FindTaken[i] && Places.ContainsByPredicate([&](const FVector2D& Place) { return FVector2D::Distance(FVector2D(Layout->Finds[i]), Place) < Reach; }))
		{
			FindTaken[i] = true;
			if (OddBag.Num() > 0)
			{
				if (const ACaveOddity* Odd = ACaveOddity::Pop(GetWorld(), OddBag.Pop(), Dug, Toss))
				{
					Multicast_Prize(Dug, false);
					TellCave(FString::Printf(TEXT("Topraktan %s çıktı!"), *CaveCapitals(Odd->GetFindName())), ENotifySeverity::Success);
				}
			}
		}
	}

}

void ADailyCave::PutLastPrize(int32 Place)
{
	if (bLastPrizeOut || Settings().LastPrize.IsNone())
	{
		return;
	}
	bLastPrizeOut = true;
	const FCaveRoom& Room = Layout->Rooms[Layout->Places[Place].Room];
	const FVector Where = GetActorTransform().TransformPosition(Room.At + FVector(0.0, 0.0, 55.0));
	if (ACaveOddity::Pop(GetWorld(), Settings().LastPrize, Where, FVector::ZeroVector))
	{
		Multicast_Prize(Where, true);
	}
}

bool ADailyCave::IsAtQuotaStand(const ACH_Prisoner* Who)
{
	if (!Who || !Who->GetWorld())
	{
		return false;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(QuotaStandAim), false, Who);
	Params.AddIgnoredActor(Who->GetCarriedActor());
	FHitResult Hit;
	return Who->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) && Cast<AQuotaDropoffActor>(Hit.GetActor());
}

namespace
{
	/** G-265: who stands round the quota stand hears what came out */
	void TellRound(const UWorld* World, const FVector& Where, const FString& Text, ENotifySeverity Severity)
	{
		for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
		{
			if (FVector::Dist(It->GetActorLocation(), Where) < 3000.0)
			{
				TellMiner(*It, Text, Severity);
			}
		}
	}
}

void ADailyCave::SellOddity(ACaveOddity* What, ACH_Prisoner* Who)
{
	if (!HasAuthority() || !IsValid(What))
	{
		return;
	}
	const int32 Coins = What->GetValue();
	const FString Name = What->GetFindName();
	if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
	{
		GM->ContributeToSharedVault(Coins);
	}
	What->Destroy();
	RYStats::Add(Who, ERYStat::Earned, Coins); // G-173
	TellRound(GetWorld(), Who->GetActorLocation(), FString::Printf(TEXT("KASAYA +%d! %s satıldı."), Coins, *CaveCapitals(Name)), ENotifySeverity::Success);
	Multicast_Paid(Who->GetActorLocation());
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
	if (Rock == INDEX_NONE && Cast<UProceduralMeshComponent>(HitComp))
	{
		ServerDig(Miner, HitWorldLoc);
		return;
	}
	if (Rock == INDEX_NONE || Bit(State.Broken, Rock))
	{
		Multicast_Blow(HitWorldLoc, 255);
		return;
	}

	if (URYWorkCoopSubsystem* Coop = URYWorkCoopSubsystem::Get(this))
	{
		Coop->NoteWork(Miner->GetController(), EWorkJobType::Mining, HitWorldLoc);
	}
	const FDailyCaveRow& Set = Settings();
	const uint8 Size = FMath::Min<uint8>(Layout->Rocks[Rock].Size, 2);
	const bool bGem = HasCrystals(Rock);
	const int32 Full = bGem ? Set.GemHits : (Size == 0 ? Set.SmallHits : (Size == 1 ? Set.MediumHits : Set.LargeHits));
	const int32 Players = GetWorld()->GetGameState() ? GetWorld()->GetGameState()->PlayerArray.Num() : 1;
	const int32 Needed = FMath::Max(1, Players <= 2 ? FMath::RoundToInt(Full * Set.FewPlayersHitFactor) : Full);
	// G-157. Who, how far, how often: the server's own trace from the miner's eyes after a swing it has allowed (UCOMP_PrisonerTools)
	FStoneWork& Work = StoneWorks.FindOrAdd(Rock);
	const FRockShape* Shape = ShapeOf(Rock);
	const int32 Slot = VeinOf(Rock);
	const bool bHasVein = Shape && Shape->HasSlot(Slot);
	FVector Met = HitWorldLoc;
	bool bVein = false;
	bool bCrystal = false;
	bool bPair = false;
	if (Shape)
	{
		// The trace ends at the hull; what the miner aims at is the drawn stone behind it
		const FTransform Stone = RockTransform(Rock) * GetActorTransform();
		const FVector Along = Miner->GetController() ? Miner->GetControlRotation().Vector() : Miner->GetActorForwardVector(); // none: only in a test
		Met = Stone.TransformPosition(Shape->Meet(Stone.InverseTransformPosition(HitWorldLoc), Stone.InverseTransformVectorNoScale(Along)));
		const FVector VeinSpot = bHasVein ? Stone.TransformPosition(Shape->GetSlot(Slot).Spot) : FVector::ZeroVector;
		bVein = bHasVein && FVector::Dist(Met, VeinSpot) <= Set.VeinReach;
		if (bGem)
		{
			// G-228: only the glowing crack frees the crystals; a blow on them leaves its mark, everywhere else it is only stone
			TArray<FVector> Points;
			for (const int32 Nest : Nests.FindChecked(Rock))
			{
				Points.Add(Stone.TransformPosition(NestSpot(Rock, Nest)));
			}
			int32 Struck = INDEX_NONE;
			const FRockVein::EPeel What = FRockVein::Peel(Met, Along, bHasVein ? &VeinSpot : nullptr, Set.GemVeinReach, Points, Set.GemReach * NestScale(Rock), Struck);
			bVein = What == FRockVein::EPeel::Crack;
			bCrystal = What == FRockVein::EPeel::Crystal;
			if (bCrystal)
			{
				++Work.OnCrystal;
				if (State.Gems.IsValidIndex(Rock))
				{
					State.Gems[Rock] = static_cast<uint8>((State.Gems[Rock] & ~(3 << (2 * Struck))) | (FMath::Min(3, StruckNest(Rock, Struck) + 1) << (2 * Struck)));
					bBedsDirty = true;
				}
			}
		}
		const ACH_Prisoner* Other = Work.LastBy.Get();
		bPair = Other && Other != Miner && GetWorld()->GetTimeSeconds() - Work.LastAt <= Set.PairSeconds;
		Work.LastBy = Miner;
		Work.LastAt = GetWorld()->GetTimeSeconds();
		if (bPair)
		{
			for (const ACH_Prisoner* P : { Other, static_cast<const ACH_Prisoner*>(Miner) })
			{
				if (P->GetController() && !ToldPair.Contains(P->GetController()))
				{
					ToldPair.Add(P->GetController());
					TellMiner(P, TEXT("Çift vuruş! Art arda vurursanız taş daha çabuk kırılır."), ENotifySeverity::Success);
				}
			}
		}
	}
	const int32 Points = Shape ? FRockVein::Points(bVein, bPair, Set.VeinBlows) : 1;
	Work.All += Points;
	Work.FromVein += bVein ? Points : 0;
	const int32 Taken = Work.All;
	const int32 Left = FMath::Max(0, Needed - Taken);
	if (Shape && Left > 0 && State.Veins.IsValidIndex(Rock))
	{
		// Struck: it opens somewhere else. None yet, but he can reach the stone: whatever he sees of it
		Work.Stage += bVein ? 1 : 0;
		if (bVein || !bHasVein)
		{
			const int32 Next = FindVein(Rock, Work.Stage, Slot, Miner);
			State.Veins[Rock] = static_cast<uint8>((Next != INDEX_NONE ? Next : Slot) + 1);
		}
		State.Cracks[Rock] = static_cast<uint8>(FMath::Min(Taken, 250));
		ForceNetUpdate();
	}
	if (Shape)
	{
		const uint8 How = static_cast<uint8>((bVein ? EStoneBlow::OnVein : 0) | (bPair ? EStoneBlow::Pair : 0) | (Left == 1 ? EStoneBlow::OneLeft : 0) | (bCrystal ? EStoneBlow::OnCrystal : 0));
		Multicast_StoneBlow(Miner, Rock, Met, How, static_cast<uint8>((bHasVein ? Slot : VeinOf(Rock)) + 1));
	}
	else
	{
		Multicast_Blow(HitWorldLoc, static_cast<uint8>(FMath::Min(Left, 200)));
	}
	UCOMP_PrisonerWatch::MakeNoise(this, Miner, NoisePlace(Miner), bVein || !Shape ? ERYNoise::MineHit : ERYNoise::MineMiss);
	if (Left > 0)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Miner->GetController()))
		{
			if (bCrystal && !ToldGem.Contains(PC))
			{
				ToldGem.Add(PC);
				TellMiner(Miner, TEXT("Kristale vurma, çatlıyor! Yanındaki parlayan çatlağa vur."), ENotifySeverity::Warning);
			}
			else if (bHasVein && !bVein && !bGem && !ToldVein.Contains(PC))
			{
				ToldVein.Add(PC);
				TellMiner(Miner, FString::Printf(TEXT("Parlayan çatlağa vur: %d vuruş sayılır!"), Set.VeinBlows), ENotifySeverity::Info);
			}
		}
		return;
	}

	// 0 = the find comes out whole, everything above costs a part of its worth (ACaveOddity::WornValue)
	const int32 Wear = !Shape ? 0 : FRockVein::PeelWear(Work.OnCrystal, Work.FromVein, Work.All, Set.CleanShare, ACaveOddity::MaxWear);
	const EBreak How = !Shape ? EBreak::Plain : (Wear == 0 ? EBreak::Clean : EBreak::Rough);
	StoneWorks.Remove(Rock);
	bTouched = true;
	SetBit(State.Broken, Rock);
	const uint8 Luck = Layout->Rocks[Rock].Bed; // G-227: known since the morning, everybody could see it
	Multicast_Reveal(State.Seed, Rock, Luck);
	if (!Layout->Rocks[Rock].bLoose)
	{
		SoilIn(FVector2D(Layout->Rocks[Rock].At), Layout->Rocks[Rock].Radius() + 18.f, true);
	}
	Changed();
	const FVector2D Hole(Layout->Rocks[Rock].At);
	ServerVeins(MakeArrayView(&Hole, 1), Layout->Rocks[Rock].Radius() + 18.f); // its neighbour may lie open now

	// The find is told when the rock has shown it
	const int32 Stone = Size == 0 ? Set.SmallStone : (Size == 1 ? Set.MediumStone : Set.LargeStone);
	StoneGiven += Stone; // on its way: the soil does not give it once more
	FTimerHandle Handle;
	const FVector Where = GetActorTransform().TransformPosition(Layout->Rocks[Rock].At + FVector(0.0, 0.0, 45.0));
	GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, [this, Who = TWeakObjectPtr<ACH_Prisoner>(Miner), Where, Stone, Luck, How, Wear, Seed = State.Seed]()
	{
		if (State.Seed == Seed) // else a new day has begun and another rock may stand there
		{
			DropFind(Who, Where, Stone, Luck, false, How, Wear);
		}
	}), FMath::Max(0.05f, Set.RevealSeconds), false);
	ServerRewards(Miner, { FVector2D(Layout->Rocks[Rock].At) });
}

uint8 ADailyCave::DrawLuck(const FVector2D& At) const
{
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	const ECaveZone Zone = Layout->ZoneAt(At);
	float Roll = FMath::FRand() * 100.f;
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		if (Rows[i]->bPeel)
		{
			continue;
		}
		Roll -= Settings().RichRoom * (Zone == ECaveZone::Entrance ? Rows[i]->ChanceEntrance : (Zone == ECaveZone::Middle ? Rows[i]->ChanceMiddle : Rows[i]->ChanceDeep));
		if (Roll < 0.f)
		{
			return static_cast<uint8>(i);
		}
	}
	return NoFind;
}

ACaveHopper* ADailyCave::GetHopper() const { return MineCart ? MineCart->GetHopper() : nullptr; }

ACaveOddity* ADailyCave::DropPieces(const FVector& Where, const FVector& Toss, const FVector& SafeSpot, int32 Stone, uint8 Luck)
{
	if (!HasAuthority())
	{
		return nullptr;
	}
	const int32 Most = FMath::Clamp(Settings().PieceStone, 1, 250);
	auto Spread = [&Toss]() { return Toss + FVector(FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(-30.f, 30.f)); };
	double Up = 0.0; // one over the other, so that two do not start inside each other
	for (int32 Left = Stone; Left > 0; Left -= Most, Up += 32.0)
	{
		ACaveOddity::PopLoot(GetWorld(), FMath::Min(Left, Most), NoFind, Where + FVector(0.0, 0.0, Up), Spread(), SafeSpot);
	}
	return LuckRows().IsValidIndex(Luck) ? ACaveOddity::PopLoot(GetWorld(), 0, Luck, Where + FVector(0.0, 0.0, Up), Spread(), SafeSpot) : nullptr;
}

void ADailyCave::DropFind(TWeakObjectPtr<ACH_Prisoner> Miner, FVector Where, int32 Stone, uint8 Luck, bool bFromSoil, EBreak How, int32 Wear)
{
	ACH_Prisoner* Who = Miner.Get();
	const FVector Home = Who ? Who->GetActorLocation() : Where;
	const FVector Toss = (Home - Where).GetSafeNormal2D() * 110.0 + FVector(0.0, 0.0, 190.0);
	ACaveOddity* Find = DropPieces(Where, Toss, Home, Stone, Luck);
	RYStats::Add(Who, ERYStat::Stone, Stone); // G-173
	// G-157: hammered open anywhere but on the veins: what was in it has a crack
	if (Find && How == EBreak::Rough)
	{
		Find->SetWear(FMath::Max(1, Wear));
	}
	FString Text;
	if (Stone > 0)
	{
		Text = FString::Printf(TEXT("%s%d taş yere düştü"), bFromSoil ? TEXT("Topraktan ") : TEXT(""), Stone);
	}
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	if (!Rows.IsValidIndex(Luck))
	{
		TellMiner(Who, Text, ENotifySeverity::Info);
		return;
	}
	const FCaveLuckRow& Row = *Rows[Luck];
	const FString Name = CaveCapitals(Row.DisplayName);
	if (How == EBreak::Clean)
	{
		Text = Row.bPeel ? FString::Printf(TEXT("Temiz soyuldu! Kusursuz %s!"), *Name) : FString::Printf(TEXT("Temiz kırıldı! Kayadan %s çıktı!"), *Name);
	}
	else if (Row.bPeel && Find && Find->GetWear() > 0)
	{
		Text = FString::Printf(TEXT("%s çatladı, değeri düştü."), *Name);
	}
	else if (Find && Find->GetWear() > 0)
	{
		Text = FString::Printf(TEXT("Kayadan %s çıktı ama çatladı."), *Name);
	}
	else
	{
		Text += FString::Printf(TEXT("%s%s %s çıktı!"), Text.IsEmpty() ? TEXT("") : TEXT(" - "), bFromSoil ? TEXT("Topraktan") : TEXT("Kayadan"), *Name);
	}
	TellMiner(Who, Text, ENotifySeverity::Success);
	if (Row.bTellEverybody)
	{
		const FString Finder = Who && Who->GetPlayerState() ? Who->GetPlayerState()->GetPlayerName() : FString(TEXT("Biri"));
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			if (*It != Who && IsInCave(It->GetActorLocation(), false))
			{
				TellMiner(*It, FString::Printf(TEXT("%s %s buldu!"), *Finder, *Name), ENotifySeverity::Warning);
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
	const int32 Quota = StoneQuota();
	if (!bTouched && StepCount % 8 == 0 && MineCart && MineCart->IsInCage() && !IsLiftMoving()
		&& (&TeamRow(PlayersNow()) != &TeamRow(State.Team) || (Quota > 0 && EntranceStoneFor(Quota) != State.EntranceStone)))
	{
		// Prisoners joined or left before anybody went in, or the day's quota is known only now: the mine gets their size
		NewDay(State.Day, true);
		return;
	}
	const float Time = Now();
	ServerTremor(Time);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// Fell out of the cave: must not happen, must not last. A fall crosses any band of heights in a moment, so there is no lower end
		const FVector P = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (P.Z < -1000.0 && P.X > -760.0 && P.X < 9000.0 && FMath::Abs(P.Y) < 3560.0)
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
		bTouched |= bInCave && IsInCave(P->GetActorLocation(), true);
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
		const FCaveRoom* Gas = nullptr;
		const FCaveGasLeak Rules = GasRules();
		for (int32 i = State.Leaks.Num() - 1; bInCave && !Gas && i >= 0; --i) // the youngest first
		{
			const FCaveLeak& Leak = State.Leaks[i];
			if (!Rules.Reaches(static_cast<float>(FVector::Dist2D(Leak.At, At)), Now() - Leak.Start) || FMath::Abs(At.Z - Leak.At.Z) > 330.0)
			{
				continue;
			}
			// It floods what is open to the hole, not the tunnel behind a wall of soil. Round one corner it still gets
			const FCaveRoom* Room = &Layout->Rooms[Layout->Places[Leak.Place].Room];
			const FVector Out = FRotator(0.f, Leak.Yaw, 0.f).Vector();
			const FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveGas), false, P);
			for (const FVector& From : { FVector(Leak.At) + Out * 40.0, FVector(Leak.At) + Out * 150.0, Room->At + FVector(0.0, 0.0, 130.0) })
			{
				FHitResult Hit;
				if (!GetWorld()->LineTraceSingleByChannel(Hit, GetActorTransform().TransformPosition(From), P->GetActorLocation() + FVector(0.0, 0.0, 40.0), ECC_Visibility, Params) || !Cast<UProceduralMeshComponent>(Hit.GetComponent()))
				{
					Gas = Room;
					break;
				}
			}
		}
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
			TellMiner(P, bQuick ? TEXT("SARI GAZ! Sesin inceldi, elin ayağın hızlandı!") : TEXT("MOR GAZ! Sesin kalınlaştı, elin ayağın ağırlaştı..."), ENotifySeverity::Warning);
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
				TellMiner(*It, TEXT("Kafana taş düştü! Kır, belki içinden bir şey çıkar."), ENotifySeverity::Danger);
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
		TellMiner(Who->GetPawn(), TEXT("Vagon kapıda kalmış. Tam içeri it ya da dışarı al."), ENotifySeverity::Warning);
		return;
	}
	// What lies still in the cage rides along; it would stay hanging in the shaft
	for (TActorIterator<AItemPickupActor> It(GetWorld()); It; ++It)
	{
		const FVector P = CageMesh->GetComponentTransform().InverseTransformPosition(It->GetActorLocation());
		UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(It->GetRootComponent());
		if (FMath::Abs(P.X) < 168.0 && FMath::Abs(P.Y) < 298.0 && P.Z > 0.0 && P.Z < 270.0 && Body && !Body->GetAttachParent())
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
		if (FMath::Abs(P.X) < 205.0 && FMath::Abs(P.Y) < 340.0 && P.Z < Floor && Floor - P.Z < 230.f && P.Z < 330.0 && !It->IsSeated())
		{
			const FVector Out = GetActorTransform().TransformVectorNoScale(FVector(P.X < -60.0 ? -1.0 : 1.0, 0.0, 0.0));
			It->LaunchCharacter(Out * 620.0 + FVector(0.0, 0.0, 60.0), true, true);
		}
	}
	if (AAI_GuardPatrol* Guard = MineGuard.Get()) // G-359
	{
		const FVector P = GetActorTransform().InverseTransformPosition(Guard->GetActorLocation());
		if (FMath::Abs(P.X) < 205.0 && FMath::Abs(P.Y) < 340.0 && P.Z < Floor && Floor - P.Z < 230.f && P.Z < 330.0)
		{
			Guard->LaunchCharacter(GetActorTransform().TransformVectorNoScale(FVector(620.0, 0.0, 60.0)), true, true);
		}
	}
}

void ADailyCave::LoadCart(int32 Stone, const TArray<uint8>& Finds, const TArray<uint8>& Wear)
{
	SavedStone = Stone;
	SavedFinds = Finds;
	SavedWear = Wear;
	if (ACaveHopper* Hopper = GetHopper())
	{
		Hopper->PutBack(SavedStone, SavedFinds, SavedWear);
	}
}

namespace
{
	/** G-80: so much of this stone counts today, the rest waits for tomorrow's quota */
	int32 StoneDue(const UWorld* World, int32 Stone)
	{
		const AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>();
		return GM ? FMath::Min(Stone, GM->GetRemainingQuota(TEXT("Stone"))) : Stone;
	}

	FString StoneRests(int32 Stone)
	{
		return FString::Printf(TEXT("Bugünün taş kotası kapandı: %d taş haznede yarına kalıyor."), Stone);
	}
}

int32 ADailyCave::TipOut(ACaveHopper* Hopper, ACH_Prisoner* Who, const FVector& Where)
{
	if (!HasAuthority() || !Hopper)
	{
		return 0;
	}
	if (Hopper->LoadNow() == 0)
	{
		TellMiner(Who, TEXT("Hazne boş."), ENotifySeverity::Info);
		return 0;
	}
	const int32 Counted = StoneDue(GetWorld(), Hopper->Stone);
	const int32 Rest = Hopper->Stone - Counted;
	const int32 Pieces = Hopper->Finds.Num();
	if (Counted == 0 && Pieces == 0)
	{
		TellMiner(Who, StoneRests(Rest), ENotifySeverity::Info);
		return 0;
	}
	const int32 Worth = Counted * MakeStone(1).BaseValue + Hopper->FindsWorth(); // a cracked find is worth less (G-156)
	const int32 Coins = FMath::RoundToInt(Worth * FMath::Max(1.f, Settings().CartValueFactor));
	Hopper->TakeCounted(Counted); // first of all: it counts once
	if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
	{
		GM->ContributeToSharedVault(Coins);
		GM->AddResourceToQuota(MakeStone(1).ItemId, Counted);
	}
	RYStats::Add(Who, ERYStat::Earned, Coins); // G-173: he who brought it here
	TellRound(GetWorld(), Where, FString::Printf(TEXT("KASAYA +%d! %d taş, %d değerli parça (vagon primi yüzde %d)"), Coins, Counted, Pieces, FMath::RoundToInt((Settings().CartValueFactor - 1.f) * 100.f)), ENotifySeverity::Success);
	if (Rest > 0)
	{
		TellRound(GetWorld(), Where, StoneRests(Rest), ENotifySeverity::Info);
	}
	Multicast_Paid(Hopper->GetActorLocation());
	return Coins;
}

void ADailyCave::Multicast_Paid_Implementation(FVector_NetQuantize Where)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const FVector At = Where;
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
		return FText::FromString(!bHere ? TEXT("[E] Asansörü Çağır") : (Works.bUp ? TEXT("[E] Aşağı İn") : TEXT("[E] Yukarı Çık")));
	}
	if (HitComp && HitComp == CageMesh && bElevatorSkipsDay)
	{
		return FText::FromString(TEXT("[E] Sonraki Günün Mağarası (deneme)"));
	}
	const int32 Cart = CartMeshes.IndexOfByPredicate([HitComp](const TObjectPtr<UStaticMeshComponent>& C) { return HitComp && C.Get() == HitComp; });
	if (Cart != INDEX_NONE && !(State.Searched & (1 << Cart)))
	{
		return FText::FromString(Layout && Layout->Carts.IsValidIndex(Cart) && Layout->Carts[Cart].bChest ? TEXT("[E] Sandığı Aç") : TEXT("[E] Vagonu Karıştır"));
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

ERYHandGesture ADailyCave::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	const UPrimitiveComponent* Part = Hit.GetComponent();
	if (Part && (LeverMeshes.Contains(Part) || CartMeshes.Contains(Part)))
	{
		return ERYHandGesture::Pull;
	}
	return Part && Part == CageMesh && bElevatorSkipsDay ? ERYHandGesture::Press : ERYHandGesture::None; // bare rock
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
		TellMiner(Interactor->GetPawn(), FString::Printf(TEXT("Asansör daha yeni geldi. %d sn bekle."), FMath::CeilToInt(NextSkipAt - Time)), ENotifySeverity::Info);
		return;
	}
	if (ConfirmBy.Get() != Interactor || Time > ConfirmUntil)
	{
		ConfirmBy = Interactor;
		ConfirmUntil = Time + 5.0;
		TellMiner(Interactor->GetPawn(), TEXT("Mağara baştan kurulur, herkes buraya gelir. Eminsen tekrar [E] bas."), ENotifySeverity::Warning);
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
	bTouched = true;
	State.Searched |= static_cast<uint8>(1 << Cart);
	Multicast_Blow(CartMeshes[Cart]->GetComponentLocation() + FVector(0.0, 0.0, 95.0), 254);
	const int32 Stone = FMath::RandRange(1, 3);
	StoneGiven += Stone;
	DropFind(Who, CartMeshes[Cart]->GetComponentLocation() + FVector(0.0, 0.0, 125.0), Stone, DrawLuck(FVector2D(Layout->Carts[Cart].At)), false);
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
	TickDigs();
	if (bBedsDirty)
	{
		ShowBeds();
	}
	const float Time = Now();
	TickWorks(Time);
	TickGas(Time);
	TickMoving(DeltaSeconds);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	TickTremor(Time);
	TickCracks();
	TickGlints();
	if (const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0))
	{
		SteadyEye->BlendWeight = FMath::FInterpConstantTo(SteadyEye->BlendWeight, IsInCave(Camera->GetCameraLocation(), false) ? 1.f : 0.f, DeltaSeconds, 1.5f);
	}

	TickSeep(Time);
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
			const float Steady = SteadyLight(Layout->Lights[i], Settings());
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
	auto Dress = [this, C, &M](UStaticMesh* Mesh, UMaterialInterface* Look, const FTransform& On)
	{
		if (!Mesh)
		{
			return;
		}
		UStaticMeshComponent* B = NewObject<UStaticMeshComponent>(this);
		B->SetupAttachment(C);
		B->SetStaticMesh(Mesh);
		B->SetRelativeTransform(On);
		B->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		B->SetCastShadow(false);
		if (Look)
		{
			B->SetMaterial(0, Look);
		}
		B->RegisterComponent();
		M.Bed.Add(B);
	};
	if (const TArray<const FCaveLuckRow*>& Rows = LuckRows(); Rows.IsValidIndex(Luck))
	{
		if (const TArray<int32>* On = Nests.Find(Rock))
		{
			for (const int32 Slot : *On)
			{
				Dress(Rows[Luck]->Nest, nullptr, NestTransform(Rock, Slot).GetRelativeTransform(M.At));
			}
		}
		else if (Rows[Luck]->Strips && StripAssets.IsValidIndex(R.Size * 2 + R.Variant))
		{
			Dress(StripAssets[R.Size * 2 + R.Variant], Rows[Luck]->Strips, FTransform::Identity);
		}
	}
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
			// It was to be seen from outside: the light only swells in its colour
			const FLinearColor Color = bFound ? Rows[M.Luck]->Color : FLinearColor(0.45f, 0.42f, 0.38f);
			const float Glow = (bFound ? 1.f : 0.12f) * (0.4f + 0.6f * Part);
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
			for (const TWeakObjectPtr<UStaticMeshComponent>& Bed : M.Bed)
			{
				if (Bed.IsValid()) { Bed->DestroyComponent(); }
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
	if (const float Empty = Layout ? Hollow(FVector2D(GetActorTransform().InverseTransformPosition(Loc))) : 0.f; Empty > 0.05f)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, FMath::Lerp(0.3f, 1.f, Empty), FMath::Lerp(1.35f, 0.5f, Empty)); // a hidden place is near
	}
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
// G-157: veins
// =====================================================================================================================

const FRockShape* ADailyCave::ShapeOf(int32 Rock) const
{
	return Layout && Layout->Rocks.IsValidIndex(Rock) ? FRockShape::Of(Layout->Rocks[Rock].Size, Layout->Rocks[Rock].Variant) : nullptr;
}

int32 ADailyCave::VeinSeed(int32 Rock, int32 Slot) const
{
	return static_cast<int32>(HashCombine(GetTypeHash(State.Seed), GetTypeHash(Rock * 211 + Slot)) & 0xffff);
}

bool ADailyCave::GetVein(int32 Rock, FVector& OutSpot, FVector& OutWay) const
{
	const FRockShape* Shape = ShapeOf(Rock);
	const int32 Slot = VeinOf(Rock);
	if (!Shape || !Shape->HasSlot(Slot) || Bit(State.Broken, Rock))
	{
		return false;
	}
	const FTransform Stone = RockTransform(Rock) * GetActorTransform();
	OutSpot = Stone.TransformPosition(Shape->GetSlot(Slot).Spot);
	OutWay = Stone.TransformVectorNoScale(Shape->GetSlot(Slot).Normal).GetSafeNormal2D();
	return true;
}

bool ADailyCave::IsOpenGround(const FVector2D& At, float Room) const
{
	if (Layout->OpenDistance(At, false) < -Room || IsDug(At, TeamRow(State.Team).DigRadius - Room))
	{
		return true;
	}
	for (int32 i = 0; i < Layout->Places.Num(); ++i)
	{
		if (IsOpen(i) && Layout->PlaceDistance(i, At) < -Room)
		{
			return true;
		}
	}
	for (int32 i = 0; i < Layout->NumFixedRocks; ++i) // the hole a broken stone has left
	{
		if (Bit(State.Broken, i) && FVector2D::Distance(FVector2D(Layout->Rocks[i].At), At) < Layout->Rocks[i].Radius() + 18.f - Room)
		{
			return true;
		}
	}
	return false;
}

int32 ADailyCave::FindVein(int32 Rock, int32 Stage, int32 Last, const ACH_Prisoner* Miner) const
{
	const FRockShape* Shape = ShapeOf(Rock);
	if (!Shape)
	{
		return INDEX_NONE;
	}
	const FTransform Stone = RockTransform(Rock);
	FRockVeinAsk Ask;
	Ask.Seed = State.Seed;
	Ask.Rock = Rock;
	Ask.Stage = Stage;
	Ask.Last = Last;
	Ask.Move = Layout->Rocks[Rock].Size == 2 ? 65.f : 42.f; // always out of reach of the last place, so that one has to look
	if (const TArray<int32>* On = Nests.Find(Rock))
	{
		for (const int32 Slot : *On)
		{
			Ask.Nests.Add(Shape->GetSlot(Slot).Spot);
		}
		Ask.NestClear = Settings().GemVeinReach + Settings().GemReach * NestScale(Rock) + 1.f;
	}
	if (Miner)
	{
		Ask.bEye = true;
		Ask.Eye = GetActorTransform().InverseTransformPosition(Miner->GetPawnViewLocation());
	}
	auto IsFree = [this, Rock](const FVector2D& At, float Room)
	{
		for (int32 i = 0; i < Layout->Rocks.Num(); ++i)
		{
			const FCaveRock& R = Layout->Rocks[i];
			if (i != Rock && !Bit(State.Broken, i) && (!R.bLoose || Bit(State.Fallen, i)) && FVector2D::DistSquared(FVector2D(R.At), At) < FMath::Square(R.Radius() + Room))
			{
				return false;
			}
		}
		return !Layout->Carts.ContainsByPredicate([&At, Room](const FCaveCart& C) { return FVector2D::DistSquared(FVector2D(C.At), At) < FMath::Square(60.f + Room); });
	};
	// A wooden post right before it would cover it
	auto IsBehindPost = [this](const FVector& Spot, const FVector& Out)
	{
		const FVector2D From(Spot), To(Spot + Out * 120.0);
		for (const ECaveProp Kind : { ECaveProp::Post, ECaveProp::LanternPost, ECaveProp::BlueLanternPost })
		{
			for (const FTransform& Post : Layout->Props[static_cast<int32>(Kind)])
			{
				const FVector2D At(Post.GetLocation());
				if (FVector2D::DistSquared(FMath::ClosestPointOnSegment2D(At, From, To), At) < FMath::Square(30.0) && FMath::Abs(Post.GetLocation().Z - Spot.Z) < 400.0)
				{
					return true;
				}
			}
		}
		return false;
	};
	// Where one can stand before it; in a narrow tunnel a little nearer will do, and at last a place behind a post
	for (const FVector2f& Way : { FVector2f(75.f, 1.f), FVector2f(45.f, 1.f), FVector2f(75.f, 0.f), FVector2f(45.f, 0.f) })
	{
		const float Feet = Way.X;
		const int32 Slot = FRockVein::Choose(*Shape, Stone, Ask, [&](const FVector& Spot, const FVector& Out)
		{
			if (Way.Y > 0.f && IsBehindPost(Spot, Out))
			{
				return false;
			}
			const FVector2D Front(Spot + Out * 12.0);
			const FVector2D Stand(Spot + Out * Feet);
			return IsFree(Front, 4.f) && IsFree(Stand, 12.f) && IsOpenGround(Front, 6.f) && IsOpenGround(Stand, Feet > 60.f ? 22.f : 12.f);
		});
		if (Slot != INDEX_NONE)
		{
			return Slot;
		}
	}
	if (!Miner)
	{
		return INDEX_NONE;
	}
	// Only a corner looks out of the soil, but he has struck it: whatever he sees of it from where he stands
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RockVeinSeen), false, Miner);
	ACaveOddity::IgnoreLoot(GetWorld(), Params);
	return FRockVein::Choose(*Shape, Stone, Ask, [&](const FVector& Spot, const FVector& Out)
	{
		const FVector To = Spot - Ask.Eye;
		FHitResult Hit;
		return To.Size() < 330.0 && FVector::DotProduct(To.GetSafeNormal2D(), Out) < -0.25
			&& (!GetWorld()->LineTraceSingleByChannel(Hit, Miner->GetPawnViewLocation(), GetActorTransform().TransformPosition(Spot), ECC_Visibility, Params) || Hit.Distance > To.Size() - 25.0);
	});
}

void ADailyCave::ServerVeins(TConstArrayView<FVector2D> Near, float Reach)
{
	if (!HasAuthority() || !Layout)
	{
		return;
	}
	const bool bAll = bVeinsEverywhere || Near.Num() == 0;
	bVeinsEverywhere = false;
	bool bNew = false;
	for (int32 i = 0; i < Layout->NumFixedRocks && i < State.Veins.Num(); ++i)
	{
		const FCaveRock& R = Layout->Rocks[i];
		if (State.Veins[i] != 0 || R.Size == 0 || Bit(State.Broken, i)
			|| (!bAll && !Near.ContainsByPredicate([&R, Reach](const FVector2D& P) { return FVector2D::DistSquared(P, FVector2D(R.At)) < FMath::Square(R.Radius() + Reach + 30.f); })))
		{
			continue;
		}
		const FStoneWork* Begun = StoneWorks.Find(i);
		State.Veins[i] = static_cast<uint8>(FindVein(i, Begun ? Begun->Stage : 0, INDEX_NONE, nullptr) + 1);
		bNew |= State.Veins[i] != 0;
	}
	if (bNew)
	{
		ForceNetUpdate();
	}
}

FVector ADailyCave::NoisePlace(const ACH_Prisoner* Miner) const
{
	const FVector2D At(GetActorTransform().InverseTransformPosition(Miner->GetActorLocation()));
	return Layout->NearTrack(At, 120.f) ? Miner->GetActorLocation() : GetActorTransform().TransformPosition(Layout->NearestOnTrack(At) + FVector(0.0, 0.0, 96.0));
}

void ADailyCave::HideCracks(int32 Rock)
{
	const int32 i = CrackedStones.IndexOfByPredicate([Rock](const FCrackedStone& C) { return C.Rock == Rock; });
	if (i != INDEX_NONE)
	{
		if (UProceduralMeshComponent* Mesh = CrackedStones[i].Mesh.Get())
		{
			Mesh->ClearAllMeshSections();
			Mesh->SetVisibility(false);
		}
		CrackedStones.RemoveAtSwap(i);
	}
}

void ADailyCave::HideAllCracks()
{
	while (CrackedStones.Num() > 0)
	{
		HideCracks(CrackedStones.Last().Rock);
	}
}

void ADailyCave::TickCracks()
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time >= NextCrackLook)
	{
		NextCrackLook = Time + 0.2;
		const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
		if (Camera && IsInCave(Camera->GetCameraLocation(), false))
		{
			LookForCracks(GetActorTransform().InverseTransformPosition(Camera->GetCameraLocation()), 800.f);
		}
		else
		{
			HideAllCracks();
		}
	}
	for (FCrackedStone& C : CrackedStones)
	{
		if (C.bDraw)
		{
			DrawCracks(C);
		}
	}
}

void ADailyCave::LookForCracks(const FVector& Eye, float Around)
{
	const double Time = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < Layout->NumFixedRocks; ++i)
	{
		const FRockShape* Shape = Layout->Rocks[i].Size > 0 ? ShapeOf(i) : nullptr;
		if (!Shape)
		{
			continue;
		}
		FCrackedStone* Shown = CrackedStones.FindByPredicate([i](const FCrackedStone& C) { return C.Rock == i; });
		const int32 Vein = VeinOf(i);
		// A stone without a vein lies in the soil, or this machine does not know better yet
		if (!Shape->HasSlot(Vein) || Bit(State.Broken, i) || FVector::Dist(Layout->Rocks[i].At + Shape->Middle, Eye) > (Shown ? Around + 150.f : Around))
		{
			if (Shown)
			{
				HideCracks(i);
			}
			continue;
		}
		if (!Shown)
		{
			if (!StoneMarks.Contains(i) && State.Cracks.IsValidIndex(i) && State.Cracks[i] > 0)
			{
				// Somebody has worked here before this machine came: a few cracks that run towards the vein
				TArray<FRockMark>& Marks = StoneMarks.Add(i);
				const FVector To = Shape->WayTo(Shape->GetSlot(Vein).Spot);
				for (int32 k = 0; k < FMath::Clamp((State.Cracks[i] + 1) / 2, 1, 3); ++k)
				{
					FRandomStream Rand(VeinSeed(i, 1000 + k));
					FRockMark& M = Marks.AddDefaulted_GetRef();
					M.Seed = Rand.RandRange(0, 0xffff);
					M.To = To;
					M.From = To.RotateAngleAxis((k % 2 == 0 ? 1.f : -1.f) * Rand.FRandRange(28.f, 55.f), FVector::UpVector) + FVector(0.0, 0.0, Rand.FRandRange(-0.25f, 0.3f));
				}
			}
			Shown = &CrackedStones.AddDefaulted_GetRef();
			Shown->Rock = i;
			Shown->Vein = Vein;
			for (const TObjectPtr<UProceduralMeshComponent>& C : CrackMeshes)
			{
				if (C && !CrackedStones.ContainsByPredicate([&C](const FCrackedStone& S) { return S.Mesh.Get() == C.Get(); }))
				{
					Shown->Mesh = C.Get();
					break;
				}
			}
			if (!Shown->Mesh.IsValid())
			{
				UProceduralMeshComponent* C = NewObject<UProceduralMeshComponent>(this);
				C->SetupAttachment(RootScene);
				C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
				C->SetCastShadow(false);
				C->SetCanEverAffectNavigation(false);
				C->RegisterComponent();
				CrackMeshes.Add(C);
				Shown->Mesh = C;
			}
			Shown->Mesh->SetRelativeTransform(RockTransform(i));
			Shown->Mesh->SetVisibility(true);
			continue;
		}
		const int32 Glows = Vein == Shown->Struck && Time < Shown->StruckUntil ? INDEX_NONE : Vein;
		if (Glows != Shown->Vein)
		{
			Shown->Vein = Glows;
			Shown->VeinBorn = Time;
			Shown->bDraw = true;
		}
	}
}

void ADailyCave::DrawCracks(FCrackedStone& Stone)
{
	Stone.bDraw = false;
	const FRockShape* Shape = ShapeOf(Stone.Rock);
	UProceduralMeshComponent* Mesh = Stone.Mesh.Get();
	if (!Shape || !Mesh)
	{
		return;
	}
	const double Time = GetWorld()->GetTimeSeconds();
	const float Vein = FMath::Clamp(static_cast<float>(Time - Stone.VeinBorn) / 0.35f, 0.f, 1.f);
	const float Mark = FMath::Clamp(static_cast<float>(Time - Stone.MarkBorn) / 0.16f, 0.f, 1.f);
	Stone.bDraw = Vein < 1.f || Mark < 1.f; // it still grows
	UMaterialInterface* Look = CrackMaterial;
	if (!Look)
	{
		// Without its own material only the vein shows, in the glow the lamps have
		if (!CrackGlow && URYTactileFX::GlowMaterial())
		{
			CrackGlow = UMaterialInstanceDynamic::Create(URYTactileFX::GlowMaterial(), this);
			CrackGlow->SetVectorParameterValue(TEXT("Color"), FLinearColor(1.f, 0.5f, 0.12f));
			CrackGlow->SetScalarParameterValue(TEXT("Glow"), 5.f);
		}
		Look = CrackGlow;
	}
	if (GemVeinMaterial && HasCrystals(Stone.Rock))
	{
		// G-228: the crack glows in the colour of the crystals it frees
		TObjectPtr<UMaterialInstanceDynamic>& Own = GemVeins.FindOrAdd(Layout->Rocks[Stone.Rock].Bed);
		if (!Own)
		{
			Own = UMaterialInstanceDynamic::Create(GemVeinMaterial, this);
			Own->SetVectorParameterValue(TEXT("GlowColor"), BedColor(Stone.Rock));
		}
		Look = Own;
	}
	const TArray<FRockMark>* Marks = CrackMaterial ? StoneMarks.Find(Stone.Rock) : nullptr;
	FRockCracks Lines;
	FRockVein::Draw(*Shape, Stone.Vein, VeinSeed(Stone.Rock, Stone.Vein), 0.25f + 0.75f * Vein, Marks ? TConstArrayView<FRockMark>(*Marks) : TConstArrayView<FRockMark>(), Mark, Lines);
	Mesh->CreateMeshSection(0, Lines.Vertices, Lines.Triangles, Lines.Normals, Lines.UVs, Lines.Colors, TArray<FProcMeshTangent>(), false);
	Mesh->SetMaterial(0, Look);
}

void ADailyCave::Multicast_StoneBlow_Implementation(ACH_Prisoner* Who, int32 Rock, FVector_NetQuantize Loc, uint8 How, uint8 Vein)
{
	const FRockShape* Shape = ShapeOf(Rock);
	if (!Shape || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const bool bVein = (How & EStoneBlow::OnVein) != 0;
	const int32 Slot = Vein - 1;
	const FTransform Stone = RockTransform(Rock) * GetActorTransform();
	const FVector Way = Shape->WayTo(Stone.InverseTransformPosition(Loc));
	const FVector Out = Stone.TransformVectorNoScale(Shape->Normal(Way));
	const double Time = GetWorld()->GetTimeSeconds();

	float Beside = 1.f; // 0 = at the edge of the vein, 1 = far off
	if (Shape->HasSlot(Slot))
	{
		const float Reach = FMath::Max(1.f, Settings().VeinReach);
		Beside = FMath::Clamp((static_cast<float>(FVector::Dist(Loc, Stone.TransformPosition(Shape->GetSlot(Slot).Spot))) - Reach) / 110.f, 0.f, 1.f);
		TArray<FRockMark>& Marks = StoneMarks.FindOrAdd(Rock);
		if (Marks.Num() >= 8)
		{
			Marks.RemoveAt(0);
		}
		FRockMark& M = Marks.AddDefaulted_GetRef();
		M.To = Shape->WayTo(Shape->GetSlot(Slot).Spot);
		M.From = bVein ? M.To : Way;
		M.bSpent = bVein;
		M.Seed = bVein ? VeinSeed(Rock, Slot) : static_cast<int32>(GetTypeHash(FIntVector(FVector(Loc))) & 0xffff);
		if (FCrackedStone* Shown = CrackedStones.FindByPredicate([Rock](const FCrackedStone& C) { return C.Rock == Rock; }))
		{
			Shown->bDraw = true;
			if (bVein)
			{
				Shown->Struck = Slot;
				Shown->StruckUntil = Time + 0.6;
				NextCrackLook = 0.0; // the new one may be known already
			}
			else
			{
				Shown->MarkBorn = Time;
			}
		}
	}

	const bool bGem = HasCrystals(Rock);
	const FLinearColor Color = bGem ? BedColor(Rock) : FLinearColor::White;
	ARYRockChips::Spawn(this, Loc, RockMaterial, bVein ? 12 : 5);
	if ((How & EStoneBlow::OnCrystal) != 0)
	{
		// G-228: glass, not stone: splinters fly in its colour
		UGameplayStatics::PlaySoundAtLocation(this, GemCrackSound, Loc, 1.f, FMath::FRandRange(0.92f, 1.08f));
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 0.45f, FMath::FRandRange(1.5f, 1.65f));
		FRYBurstParams Splinters = FRYBurstParams::Chips(FMath::Lerp(Color, FLinearColor::White, 0.35f), 16);
		Splinters.Glow = 2.f;
		Splinters.SizeCm *= 0.7f;
		URYTactileFX::Burst(this, Loc, Out, Splinters);
		URYTactileFX::Flash(this, Loc + Out * 20.0, FMath::Lerp(Color, FLinearColor::White, 0.5f), 130.f, 220.f, 0.16f);
		URYTactileFX::HitStop(Who, 0.05f, 0.5f);
	}
	else if (bVein && bGem)
	{
		// The stone lets go of them
		UGameplayStatics::PlaySoundAtLocation(this, GemPeelSound, Loc, 1.f, FMath::FRandRange(0.94f, 1.06f));
		URYTactileFX::Burst(this, Loc, Out, FRYBurstParams::Chips(FLinearColor(0.34f, 0.33f, 0.32f), 12));
		FRYBurstParams Motes = FRYBurstParams::Sparks(8);
		Motes.Color = Motes.LightColor = Color;
		Motes.LightIntensity = 0.f;
		URYTactileFX::Burst(this, Loc, Out, Motes);
		URYTactileFX::Puff(this, Loc, Out, PaleDust, 0.8f);
		URYTactileFX::HitStop(Who, 0.08f, 0.6f);
	}
	else if (bVein)
	{
		// Deep and heavy: the stone gives way
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 1.f, FMath::FRandRange(0.58f, 0.66f));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, 0.9f, 0.7f);
		URYTactileFX::Burst(this, Loc, Out, FRYBurstParams::Chips(FLinearColor(0.34f, 0.3f, 0.26f), 14));
		URYTactileFX::Puff(this, Loc, Out, PaleDust, 1.1f);
		URYTactileFX::HitStop(Who, 0.08f, 0.6f);
	}
	else
	{
		// It rings, and the nearer the vein the lower
		UGameplayStatics::PlaySoundAtLocation(this, PickSound, Loc, 0.75f, FMath::Lerp(1.08f, 1.75f, Beside));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Loc, 0.4f, FMath::Lerp(0.8f, 1.7f, Beside));
		URYTactileFX::Puff(this, Loc, Out, PaleDust, 0.5f);
	}
	if (bVein || (How & EStoneBlow::Pair) != 0)
	{
		const bool bPair = (How & EStoneBlow::Pair) != 0;
		FRYBurstParams Sparks = FRYBurstParams::Sparks(bPair ? 24 : 9);
		Sparks.LightIntensity = 0.f;
		if (bPair)
		{
			Sparks.Color = FLinearColor(1.f, 0.88f, 0.6f);
			Sparks.Glow = 30.f;
			Sparks.Speed = 700.f;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Loc, 0.7f, 1.35f);
		}
		URYTactileFX::Burst(this, Loc, Out, Sparks);
	}
	if ((How & EStoneBlow::OneLeft) != 0)
	{
		// One more: something is about to show
		URYTactileFX::Flash(this, Loc, FLinearColor(1.f, 0.85f, 0.5f), 700.f, 350.f, 0.7f, 0.5f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Loc, 1.f, 0.8f);
	}
}

// =====================================================================================================================
// G-228: beds
// =====================================================================================================================

bool ADailyCave::HasCrystals(int32 Rock) const { return Nests.Contains(Rock); }

void ADailyCave::PlanNests()
{
	Nests.Reset();
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	for (int32 i = 0; i < Layout->NumFixedRocks; ++i)
	{
		const FCaveRock& R = Layout->Rocks[i];
		const FRockShape* Shape = Rows.IsValidIndex(R.Bed) && Rows[R.Bed]->bPeel ? ShapeOf(i) : nullptr;
		if (Shape)
		{
			Nests.Add(i, FRockVein::Nests(*Shape, RockTransform(i), R.Size, Layout->Rocks.Num() * 131 + State.Seed, i));
		}
	}
}

float ADailyCave::NestScale(int32 Rock) const { return Layout->Rocks[Rock].Size == 2 ? 1.25f : 0.9f; }

FVector ADailyCave::NestSpot(int32 Rock, int32 Slot) const
{
	const FRockShape::FSlot& S = ShapeOf(Rock)->GetSlot(Slot);
	return S.Spot + S.Normal * (5.0 * NestScale(Rock));
}

FTransform ADailyCave::NestTransform(int32 Rock, int32 Slot) const
{
	const FRockShape::FSlot& S = ShapeOf(Rock)->GetSlot(Slot);
	const float Scale = NestScale(Rock);
	const FQuat Turn = FQuat::FindBetweenNormals(FVector::UpVector, S.Normal) * FQuat(FVector::UpVector, 0.7 * Slot + Rock);
	const FTransform Stone = RockTransform(Rock);
	// Of the same size on every stone; its rim lies in the stone
	return FTransform(Stone.GetRotation() * Turn, Stone.TransformPosition(S.Spot - S.Normal * (2.5 * Scale)), FVector(Scale));
}

FLinearColor ADailyCave::BedColor(int32 Rock) const { return GetFindColor(Layout->Rocks[Rock].Bed); }

bool ADailyCave::GetNest(int32 Rock, int32 Nest, FVector& OutSpot, FVector& OutWay, int32& OutStruck) const
{
	const TArray<int32>* On = Nests.Find(Rock);
	if (!On || !On->IsValidIndex(Nest) || Bit(State.Broken, Rock))
	{
		return false;
	}
	const FTransform Stone = RockTransform(Rock) * GetActorTransform();
	OutSpot = Stone.TransformPosition(NestSpot(Rock, (*On)[Nest]));
	OutWay = Stone.TransformVectorNoScale(ShapeOf(Rock)->GetSlot((*On)[Nest]).Normal);
	OutStruck = StruckNest(Rock, Nest);
	return true;
}

void ADailyCave::ShowBeds()
{
	bBedsDirty = false;
	ShownGems = State.Gems;
	for (const TPair<int32, TObjectPtr<UInstancedStaticMeshComponent>>& C : BedMeshes)
	{
		C.Value->ClearInstances();
	}
	const TArray<const FCaveLuckRow*>& Rows = LuckRows();
	auto MeshOf = [this](int32 Key, UStaticMesh* Mesh, UMaterialInterface* Look)
	{
		TObjectPtr<UInstancedStaticMeshComponent>& C = BedMeshes.FindOrAdd(Key);
		if (!C)
		{
			C = NewObject<UInstancedStaticMeshComponent>(this);
			C->SetupAttachment(RootScene);
			C->SetNumCustomDataFloats(1);
			C->SetStaticMesh(Mesh);
			if (Look)
			{
				C->SetMaterial(0, Look);
			}
			C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			C->SetCastShadow(false);
			C->SetCanEverAffectNavigation(false);
			C->RegisterComponent();
		}
		return C.Get();
	};
	for (const int32 i : StandingRocks)
	{
		const FCaveRock& R = Layout->Rocks[i];
		if (!Rows.IsValidIndex(R.Bed))
		{
			continue;
		}
		const FCaveLuckRow& Row = *Rows[R.Bed];
		if (const TArray<int32>* On = Nests.Find(i))
		{
			for (int32 k = 0; Row.Nest && k < On->Num(); ++k)
			{
				UInstancedStaticMeshComponent* C = MeshOf(1000 + R.Bed, Row.Nest, nullptr);
				C->SetCustomDataValue(C->AddInstance(NestTransform(i, (*On)[k]), false), 0, StruckNest(i, k) / 3.f, false);
			}
		}
		else if (const int32 Shape = R.Size * 2 + R.Variant; Row.Strips && StripAssets.IsValidIndex(Shape) && StripAssets[Shape])
		{
			MeshOf(Shape * 16 + R.Bed, StripAssets[Shape], Row.Strips)->AddInstance(RockTransform(i), false);
		}
	}
	for (const TPair<int32, TObjectPtr<UInstancedStaticMeshComponent>>& C : BedMeshes)
	{
		C.Value->MarkRenderStateDirty();
	}
}

void ADailyCave::TickGlints()
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (Time < NextGlintLook || Nests.Num() == 0)
	{
		return;
	}
	NextGlintLook = Time + 0.15;
	const ACH_Prisoner* Me = Cast<ACH_Prisoner>(UGameplayStatics::GetPlayerPawn(this, 0));
	const APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
	if (!Me || !Camera || !Me->GetToolsComponent() || !Me->GetToolsComponent()->IsFlashlightLit() || !IsInCave(Camera->GetCameraLocation(), false))
	{
		return;
	}
	const FVector Eye = Camera->GetCameraLocation();
	const FVector Look = Camera->GetCameraRotation().Vector();
	for (const TPair<int32, TArray<int32>>& Stone : Nests)
	{
		FVector Spot;
		FVector Way;
		int32 Struck = 0;
		for (int32 k = 0; k < Stone.Value.Num() && GetNest(Stone.Key, k, Spot, Way, Struck); ++k)
		{
			const FVector To = Spot - Eye;
			const double Far = To.Size();
			if (Far > Settings().GlintReach || FVector::DotProduct(To, Look) < Far * 0.93 || FVector::DotProduct(To, Way) > -0.15 * Far)
			{
				continue;
			}
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(CaveGlint), false, Me);
			ACaveOddity::IgnoreLoot(GetWorld(), Params);
			if (GetWorld()->LineTraceSingleByChannel(Hit, Eye, Spot + Way * 12.0, ECC_Visibility, Params) && Hit.Distance < Far - 45.0)
			{
				continue;
			}
			double& Last = GlintedAt.FindOrAdd(Stone.Key, -100.0);
			if (Time - Last > GlintRests)
			{
				const FLinearColor Color = FMath::Lerp(BedColor(Stone.Key), FLinearColor::White, 0.3f);
				UGameplayStatics::PlaySoundAtLocation(this, GlintSound, Spot, Struck > 0 ? 0.35f : 0.7f, (Struck > 0 ? 0.8f : 1.f) * FMath::FRandRange(0.96f, 1.05f));
				URYTactileFX::Flash(this, Spot + Way * 25.0, Color, 260.f, 240.f, 0.5f);
				FRYBurstParams Stars = FRYBurstParams::Sparks(6);
				Stars.Color = Color;
				Stars.LightIntensity = 0.f;
				Stars.Gravity = 0.f;
				Stars.Speed = 55.f;
				Stars.Life = 0.7f;
				Stars.SizeCm = 0.9f;
				URYTactileFX::Burst(this, Spot + Way * 14.0, Way, Stars);
			}
			Last = Time; // it rings again only after the lamp has been away from it
			break;
		}
	}
}

// =====================================================================================================================
// Pictures
// =====================================================================================================================

void ADailyCave::Debug_LineUpBeds(const FVector& Middle, const FVector& Right, float Yaw, int32 Size)
{
	const int32 Num = LuckRows().Num() + 1;
	if (!HasAuthority() || !Layout || Layout->NumFixedRocks < Num)
	{
		return;
	}
	HideAllCracks();
	for (int32 i = Num; i < Layout->Rocks.Num(); ++i)
	{
		if (FVector::Dist2D(Layout->Rocks[i].At, Middle) < 700.0) // nothing else stands between them
		{
			SetBit(State.Broken, i);
		}
	}
	for (int32 i = 0; i < Num; ++i)
	{
		FCaveRock& R = Layout->Rocks[i];
		R.Size = static_cast<uint8>(FMath::Clamp(Size, 0, 2));
		R.Variant = static_cast<uint8>(i % 2);
		R.Scale = 1.f;
		R.Yaw = Yaw + 50.f * i;
		R.Bed = i == 0 ? FCaveRock::Plain : static_cast<uint8>(i - 1);
		R.At = Middle + Right * ((i - 0.5 * (Num - 1)) * (Size == 2 ? 270.0 : (Size == 1 ? 138.0 : 85.0)));
		R.At.Z = Layout->FloorZ(FVector2D(R.At)) - 3.f;
		State.Veins[i] = State.Cracks[i] = State.Gems[i] = 0;
	}
	PlanNests();
	ServerVeins({}, 0.f);
	ShowDay();
}

FVector ADailyCave::Debug_StrikeGas(ACH_Prisoner* Miner, FVector& OutWay)
{
	OutWay = FVector::ForwardVector;
	if (!HasAuthority() || !Miner || !Layout || SoilLeft.Num() == 0)
	{
		return FVector::ZeroVector;
	}
	const FVector2D Here(GetActorTransform().InverseTransformPosition(Miner->GetActorLocation()));
	int32 Place = INDEX_NONE;
	for (int32 i = 0; i < Layout->Places.Num(); ++i)
	{
		if (!IsOpen(i) && Layout->Places[i].Room != INDEX_NONE && IsGasRoom(Layout->Rooms[Layout->Places[i].Room].Kind)
			&& (Place == INDEX_NONE || Layout->PlaceDistance(i, Here) < Layout->PlaceDistance(Place, Here)))
		{
			Place = i;
		}
	}
	if (Place == INDEX_NONE)
	{
		return FVector::ZeroVector;
	}
	const FVector2D To(Layout->PlaceMiddle(Place));
	const FVector2D From(Layout->NearestOnTrack(To));
	for (double Along = 0.0; Along < FVector2D::Distance(From, To) && !IsOpen(Place); Along += 12.0)
	{
		const FVector2D At = From + (To - From).GetSafeNormal() * Along;
		const FIntPoint C(FMath::FloorToInt((At.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((At.Y - Layout->SoilMin.Y) / DigCell));
		const int32 Cell = C.Y * DigGrid().X + C.X;
		if (SoilLeft.IsValidIndex(Cell) && SoilLeft[Cell])
		{
			TakeOut(Miner, { Cell }, GetActorTransform().TransformPosition(FVector(At, Layout->FloorZ(At) + 110.0)));
		}
	}
	if (State.Leaks.Num() == 0 || State.Leaks.Last().Place != Place)
	{
		return FVector::ZeroVector;
	}
	OutWay = GetActorTransform().TransformVectorNoScale(FRotator(0.f, State.Leaks.Last().Yaw, 0.f).Vector());
	return GetActorTransform().TransformPosition(State.Leaks.Last().At);
}

FString ADailyCave::Debug_Peel(ACH_Prisoner* Miner, int32 Blows, bool bOnCrystal)
{
	if (!HasAuthority() || !Miner || !Layout)
	{
		return FString();
	}
	int32 Rock = INDEX_NONE;
	const FVector From = GetActorTransform().InverseTransformPosition(Miner->GetActorLocation());
	for (const TPair<int32, TArray<int32>>& N : Nests)
	{
		if (!Bit(State.Broken, N.Key) && VeinOf(N.Key) != INDEX_NONE && (Rock == INDEX_NONE || FVector::DistSquared(Layout->Rocks[N.Key].At, From) < FVector::DistSquared(Layout->Rocks[Rock].At, From)))
		{
			Rock = N.Key;
		}
	}
	if (Rock == INDEX_NONE)
	{
		return TEXT("no crystals to strike");
	}
	UInstancedStaticMeshComponent* C = RockMeshes[Layout->Rocks[Rock].Size * 2 + Layout->Rocks[Rock].Variant];
	int32 Done = 0;
	for (; Done < Blows && !Bit(State.Broken, Rock); ++Done)
	{
		FVector Spot;
		FVector Way;
		int32 Struck = 0;
		if (!(bOnCrystal ? GetNest(Rock, 0, Spot, Way, Struck) : GetVein(Rock, Spot, Way)))
		{
			break;
		}
		if (!bOnCrystal)
		{
			Way = (RockTransform(Rock) * GetActorTransform()).TransformVectorNoScale(ShapeOf(Rock)->GetSlot(VeinOf(Rock)).Normal).GetSafeNormal();
		}
		Miner->SetActorRotation((-Way).Rotation()); // he looks at what he strikes, and the blow comes from outside
		if (AController* Eyes = Miner->GetController())
		{
			Eyes->SetControlRotation((-Way).Rotation());
		}
		for (int32 i = 0; i < C->GetInstanceCount(); ++i)
		{
			FTransform At;
			if (C->GetInstanceTransform(i, At, false) && FVector::DistSquared(At.GetLocation(), Layout->Rocks[Rock].At) < 4.0)
			{
				HandlePickaxeHit(Miner, C, i, Spot + Way * 30.0);
				break;
			}
		}
	}
	return FString::Printf(TEXT("rock %d size %d bed %d: %d blows, broken %d, nests %d"), Rock, Layout->Rocks[Rock].Size, Layout->Rocks[Rock].Bed, Done, Bit(State.Broken, Rock) ? 1 : 0, State.Gems.IsValidIndex(Rock) ? State.Gems[Rock] : 0);
}

void ADailyCave::Debug_BuildForEditorPicture(int32 Day, int32 Seed, int32 Team)
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		State = FDailyCaveState();
		State.Day = FMath::Max(1, Day);
		State.Seed = Seed;
		State.Team = static_cast<uint8>(FMath::Clamp(Team, 1, 8));
		State.EntranceStone = EntranceStoneFor(UsualQuotaEach * State.Team);
		Build(true);
		State.Broken.Init(0, (Layout->Rocks.Num() + 7) / 8);
		State.Fallen.Init(0, (Layout->Rocks.Num() + 7) / 8);
		const FIntPoint Grid = DigGrid();
		State.Digs.Init(0, (Grid.X * Grid.Y + 31) / 32);
		State.Cracks.Init(0, Layout->Rocks.Num());
		State.Veins.Init(0, Layout->Rocks.Num());
		State.Gems.Init(0, Layout->Rocks.Num());
		StoneWorks.Reset();
		ServerVeins({}, 0.f);
		CountSoil();
	}
}

TArray<FString> ADailyCave::Debug_ShowVeins(const FVector& Near, float Around, int32 Blows)
{
	TArray<FString> Out;
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout)
	{
		return Out;
	}
	HideAllCracks();
	StoneMarks.Reset();
	for (int32 i = 0; i < Layout->NumFixedRocks; ++i)
	{
		const FRockShape* Shape = ShapeOf(i);
		if (!Shape || !Shape->HasSlot(VeinOf(i)) || FVector::Dist(Layout->Rocks[i].At + Shape->Middle, Near) > Around)
		{
			continue;
		}
		for (int32 n = 0; n < Blows; ++n)
		{
			// Beside the vein, further round the stone each time; the last one on it
			const int32 Slot = VeinOf(i);
			const FVector To = Shape->WayTo(Shape->GetSlot(Slot).Spot);
			FRockMark& M = StoneMarks.FindOrAdd(i).AddDefaulted_GetRef();
			M.To = To;
			M.bSpent = n + 1 == Blows;
			M.From = M.bSpent ? To : To.RotateAngleAxis((n % 2 == 0 ? 1.0 : -1.0) * (32.0 + 9.0 * n), FVector::UpVector);
			M.Seed = M.bSpent ? VeinSeed(i, Slot) : 77 * n + i;
			if (M.bSpent)
			{
				const int32 Next = FindVein(i, 1, Slot, nullptr);
				State.Veins[i] = static_cast<uint8>((Next != INDEX_NONE ? Next : Slot) + 1);
			}
		}
		FVector Spot;
		FVector Way;
		GetVein(i, Spot, Way);
		Out.Add(FString::Printf(TEXT("%d %.1f %.1f %.1f %.3f %.3f"), Layout->Rocks[i].Size, Spot.X, Spot.Y, Spot.Z, Way.X, Way.Y));
	}
	LookForCracks(Near, Around);
	for (FCrackedStone& C : CrackedStones)
	{
		DrawCracks(C);
	}
	return Out;
}

FString ADailyCave::Debug_Tunnel(int32 Level, const FVector& From, const FVector& Way, float Length)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout)
	{
		return FString();
	}
	const FVector2D Ahead = FVector2D(Way).GetSafeNormal();
	const FVector2D Side(-Ahead.Y, Ahead.X);
	const TBitArray<> Before = SoilLeft;
	int32 Blows = 0;
	float First = -1.f;
	float Last = 0.f;
	for (float Along = 0.f; Along < Length && Blows < 200;)
	{
		// the wall straight ahead, as the player's aim finds it
		const FVector2D Hit = FVector2D(From) + Ahead * Along;
		const FIntPoint C(FMath::FloorToInt((Hit.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((Hit.Y - Layout->SoilMin.Y) / DigCell));
		const int32 Here = C.Y * DigGrid().X + C.X;
		if (!SoilLeft.IsValidIndex(Here) || !SoilLeft[Here])
		{
			Along += 5.f;
			continue;
		}
		const float Wider = Level > 100 ? UCOMP_PrisonerTools::GetDigWider(Level - 100) + Settings().VacuumWider : UCOMP_PrisonerTools::GetDigWider(Level);
		const TArray<int32> Cells = BlowCells(Hit, Ahead, Wider);
		if (Cells.Num() == 0)
		{
			break;
		}
		for (const int32 Cell : Cells)
		{
			State.Digs[Cell / 32] |= 1u << (Cell % 32);
			SoilIn(DigPoint(Cell), TeamRow(State.Team).DigRadius, true);
		}
		First = First < 0.f ? Along : First;
		Last = Along;
		++Blows;
	}
	// how wide the soil is gone across the tunnel, over its middle part
	int32 Gone = 0;
	double Wide = 0.0;
	int32 Rows = 0;
	for (int32 i = 0; i < SoilLeft.Num(); ++i)
	{
		Gone += Before[i] && !SoilLeft[i] ? 1 : 0;
	}
	for (float Along = First + 90.f; First >= 0.f && Along <= Last - 20.f; Along += 10.f)
	{
		double Row = 0.0;
		for (float Out = -200.f; Out <= 200.f; Out += 5.f)
		{
			const FVector2D At = FVector2D(From) + Ahead * Along + Side * Out;
			const FIntPoint C(FMath::FloorToInt((At.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((At.Y - Layout->SoilMin.Y) / DigCell));
			const int32 Index = C.Y * DigGrid().X + C.X;
			Row += SoilLeft.IsValidIndex(Index) && Before[Index] && !SoilLeft[Index] ? 5.0 : 0.0;
		}
		Wide += Row;
		++Rows;
	}
	return FString::Printf(TEXT("%d / %d / %.0f"), Blows, Gone, Wide / FMath::Max(1, Rows));
}

FString ADailyCave::Debug_DigCost(int32 Level, const FVector& From, const FVector& Way, float Seconds, float Every)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout)
	{
		return FString();
	}
	const FVector2D Ahead = FVector2D(Way).GetSafeNormal();
	const FVector2D Side(-Ahead.Y, Ahead.X);
	const float Wider = Level > 100 ? UCOMP_PrisonerTools::GetDigWider(Level - 100) + Settings().VacuumWider : UCOMP_PrisonerTools::GetDigWider(Level);
	const int32 Frames = FMath::RoundToInt(FMath::Clamp(Seconds, 1.f, 60.f) * 60.f);
	double Along = 0.0, Next = 0.0, Sum = 0.0, Worst = 0.0, BiteSum = 0.0, ShowSum = 0.0, BackSum = 0.0;
	int32 Shows = 0;
	TArray<TPair<double, FString>> Slow; // the slowest frames and where their time went
	int32 Lane = 0, Bites = 0, Over1 = 0;
	// A wall cooks its collision on another thread only in a game's world: this one counts as one for as long as the measuring takes
	TGuardValue<TEnumAsByte<EWorldType::Type>> AsGame(GetWorld()->WorldType, EWorldType::Game);
	GetWorld()->SendAllEndOfFrameUpdates();
	for (int32 Frame = 0; Frame < Frames; ++Frame)
	{
		const double Start = FPlatformTime::Seconds();
		const bool bBite = Frame / 60.0 >= Next;
		if (bBite)
		{
			Next += Every;
			for (int32 Try = 0; Try < 400; ++Try)
			{
				const FVector2D Hit = FVector2D(From) + Ahead * Along + Side * (Lane * 150.0);
				const FIntPoint C(FMath::FloorToInt((Hit.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((Hit.Y - Layout->SoilMin.Y) / DigCell));
				const int32 Here = C.Y * DigGrid().X + C.X;
				const TArray<int32> Cells = C.X >= 0 && C.Y >= 0 && C.X < DigGrid().X && C.Y < DigGrid().Y && SoilLeft.IsValidIndex(Here) && SoilLeft[Here] ? BlowCells(Hit, Ahead, Wider) : TArray<int32>();
				if (Cells.Num() > 0)
				{
					for (const int32 Cell : Cells)
					{
						State.Digs[Cell / 32] |= 1u << (Cell % 32);
						SoilIn(DigPoint(Cell), TeamRow(State.Team).DigRadius, true);
					}
					++Bites;
					break;
				}
				Along += 5.0;
				if (Along > 1200.0)
				{
					Along = 0.0;
					++Lane;
				}
			}
			ApplyDigs(true);
		}
		const double Dug = FPlatformTime::Seconds();
		const int32 Jobs = DigJobs.Num() + DirtyChunks.Num();
		TickDigs();
		Shows += Jobs - DigJobs.Num() - DirtyChunks.Num();
		const double Shown = FPlatformTime::Seconds();
		FTaskGraphInterface::Get().ProcessThreadUntilIdle(ENamedThreads::GameThread); // the cooked collision comes back here
		ShowSum += Shown - Dug;
		BackSum += FPlatformTime::Seconds() - Shown;
		const double Back = FPlatformTime::Seconds();
		GetWorld()->SendAllEndOfFrameUpdates(); // the new wall goes to the renderer
		const double Took = FPlatformTime::Seconds() - Start;
		Sum += Took;
		BiteSum += bBite ? Took : 0.0;
		Worst = FMath::Max(Worst, Took);
		Over1 += Took > 0.001 ? 1 : 0;
		if (Took > 0.002)
		{
			Slow.Emplace(Took, FString::Printf(TEXT("#%d %.1f (dig %.1f show %.1f collision %.1f send %.1f)"), Frame, 1000.0 * Took, 1000.0 * (Dug - Start), 1000.0 * (Shown - Dug), 1000.0 * (Back - Shown), 1000.0 * (Start + Took - Back)));
		}
		FPlatformProcess::Sleep(FMath::Max(0.f, static_cast<float>(1.0 / 60.0 - Took)));
	}
	Slow.Sort([](const TPair<double, FString>& A, const TPair<double, FString>& B) { return A.Key > B.Key; });
	FString Slowest;
	for (int32 i = 0; i < FMath::Min(5, Slow.Num()); ++i)
	{
		Slowest += TEXT(" ") + Slow[i].Value;
	}
	return FString::Printf(TEXT("%d bites in %d frames: %.3f ms per frame on average, %.3f ms in a frame with a bite, worst %.2f ms, %d frames over 1 ms; %d walls shown, %.2f ms each, %.2f ms when the collision comes back; slowest:%s"), Bites, Frames, 1000.0 * Sum / Frames, 1000.0 * BiteSum / FMath::Max(1, Bites), 1000.0 * Worst, Over1, Shows, 1000.0 * ShowSum / FMath::Max(1, Shows), 1000.0 * BackSum / FMath::Max(1, Shows), *Slowest);
}

FString ADailyCave::Debug_DigLine(const TArray<FVector>& Line)
{
	if (!GetWorld() || GetWorld()->IsGameWorld() || !Layout)
	{
		return FString();
	}
	const float R = TeamRow(State.Team).DigRadius;
	const FIntPoint Grid = DigGrid();
	int32 Blows = 0;
	for (int32 i = 0; i + 1 < Line.Num(); ++i)
	{
		const double Length = FVector::Dist2D(Line[i], Line[i + 1]);
		for (double Along = 0.0; Along <= Length; Along += R * Settings().DigBite)
		{
			const FVector2D P = FMath::Lerp(FVector2D(Line[i]), FVector2D(Line[i + 1]), Along / FMath::Max(1.0, Length));
			const FIntPoint C(FMath::FloorToInt((P.X - Layout->SoilMin.X) / DigCell), FMath::FloorToInt((P.Y - Layout->SoilMin.Y) / DigCell));
			if (C.X >= 0 && C.Y >= 0 && C.X < Grid.X && C.Y < Grid.Y && Layout->SoilEdge(P) < 20.f)
			{
				const int32 Index = C.Y * Grid.X + C.X;
				State.Digs[Index / 32] |= 1u << (Index % 32);
				SoilIn(DigPoint(Index), R, true);
				++Blows;
			}
		}
	}
	ApplyDigs(true);
	double Shaping0 = 0.0, Showing = 0.0;
	int32 Most = 0;
	const int32 Num = DirtyChunks.Num();
	for (const int32 Chunk : DirtyChunks)
	{
		FChunkShape Shape;
		const double A = FPlatformTime::Seconds();
		ShapeChunk(*Layout, Chunk, ChunkDigs[Chunk], Shape);
		const double B = FPlatformTime::Seconds();
		ShowChunk(Chunk, Shape, false);
		Shaping0 += B - A;
		Showing += FPlatformTime::Seconds() - B;
		Most = FMath::Max(Most, Shape.Triangles.Num() / 3);
	}
	DirtyChunks.Reset();
	TickGas(Now() + 10.f);
	return FString::Printf(TEXT("%d blows, %d of %d cells, %d chunks: shape %.2f ms, show with collision %.2f ms each, most triangles %d"), Blows, SoilGone, SoilTotal, Num, 1000.0 * Shaping0 / FMath::Max(1, Num), 1000.0 * Showing / FMath::Max(1, Num), Most);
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

bool ADailyCave::Debug_BreakRock(ACH_Prisoner* Miner)
{
	if (!HasAuthority() || !Miner || !Layout)
	{
		return false;
	}
	const FVector From = GetActorTransform().InverseTransformPosition(Miner->GetActorLocation());
	int32 Rock = INDEX_NONE;
	for (int32 i = 0; i < Layout->Rocks.Num(); ++i)
	{
		if (!Bit(State.Broken, i) && !Layout->Rocks[i].bLoose && (Rock == INDEX_NONE || FVector::DistSquared(Layout->Rocks[i].At, From) < FVector::DistSquared(Layout->Rocks[Rock].At, From)))
		{
			Rock = i;
		}
	}
	if (Rock == INDEX_NONE)
	{
		return false;
	}
	for (const TObjectPtr<UInstancedStaticMeshComponent>& C : RockMeshes)
	{
		for (int32 i = 0; i < C->GetInstanceCount(); ++i)
		{
			FTransform At;
			if (C->GetInstanceTransform(i, At, false) && FVector::DistSquared(At.GetLocation(), Layout->Rocks[Rock].At) < 4.0)
			{
				const FVector World = GetActorTransform().TransformPosition(Layout->Rocks[Rock].At);
				for (int32 n = 0; n < 50 && !Bit(State.Broken, Rock); ++n)
				{
					HandlePickaxeHit(Miner, C, i, World);
				}
				return Bit(State.Broken, Rock);
			}
		}
	}
	return false;
}

FString ADailyCave::Debug_LootState() const
{
	int32 Pieces = 0, Held = 0, Stone = 0, Finds = 0, InBags = 0;
	for (TActorIterator<ACaveOddity> It(GetWorld()); It; ++It)
	{
		if (It->IsLoot())
		{
			++Pieces;
			Held += Cast<ACH_Prisoner>(It->GetAttachParentActor()) ? 1 : 0;
			Stone += It->GetLootStone();
			Finds += It->GetLootStone() == 0 ? 1 : 0;
		}
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCOMP_PrisonerStash* Stash = It->GetStashComponent();
		for (const FCaveLuckRow* Row : LuckRows())
		{
			InBags += Stash && Row->Category != EItemCategory::LegalQuota ? Stash->CountItem(true, Row->ItemId) : 0;
		}
	}
	const ACaveHopper* Hopper = GetHopper();
	return FString::Printf(TEXT("pieces=%d held=%d stone=%d finds=%d bags=%d hopperstone=%d hopperfinds=%d"), Pieces, Held, Stone, Finds, InBags, Hopper ? Hopper->Stone : -1, Hopper ? Hopper->Finds.Num() : -1);
}

void ADailyCave::Debug_DropPieces(FVector Where, int32 Pieces, int32 Stone, int32 Luck)
{
	for (int32 i = 0; i < Pieces; ++i)
	{
		const float Turn = 2.39996f * i;
		const FVector At = Where + FVector(FMath::Cos(Turn), FMath::Sin(Turn), 0.0) * (24.0 * FMath::Sqrt(static_cast<float>(i)));
		DropPieces(At, FVector::ZeroVector, At, Stone, static_cast<uint8>(FMath::Clamp(Luck, 0, 255)));
	}
}

FString ADailyCave::Debug_PlanAsJson(int32 Day, int32 Seed, int32 Team) const
{
	FDailyCaveLayout Plan;
	const bool bToday = Day <= 0 && Layout.IsValid();
	Day = bToday ? State.Day : Day;
	Seed = bToday ? State.Seed : Seed;
	const FDailyCaveOrder Order = bToday ? OrderFor(State.Day, State.Seed, State.Team, State.EntranceStone) : OrderFor(Day, Seed, Team);
	Plan.Make(Order);
	auto P = [](const FVector& V) { return FString::Printf(TEXT("[%.0f,%.0f,%.0f]"), V.X, V.Y, V.Z); };
	auto List = [](const TArray<FString>& Parts) { return TEXT("[") + FString::Join(Parts, TEXT(",")) + TEXT("]"); };
	TArray<FString> Rooms, Corridors, Rocks, Carts, Lights, Track, Finds, Edge;
	for (const FCaveRoom& R : Plan.Rooms)
	{
		Rooms.Add(FString::Printf(TEXT("{\"p\":%s,\"r\":%.0f,\"k\":%d}"), *P(R.At), R.Radius, static_cast<int32>(R.Kind)));
	}
	for (const FCaveCorridor& C : Plan.Corridors)
	{
		TArray<FString> Points;
		for (const FVector& V : C.Points) { Points.Add(P(V)); }
		Corridors.Add(FString::Printf(TEXT("{\"w\":%.0f,\"main\":%d,\"pts\":%s}"), C.HalfWidth, C.bMain ? 1 : 0, *List(Points)));
	}
	for (const FCaveRock& R : Plan.Rocks)
	{
		Rocks.Add(FString::Printf(TEXT("{\"p\":%s,\"s\":%d,\"r\":%.0f,\"loose\":%d,\"up\":%.0f,\"bed\":%d}"), *P(R.At), R.Size, R.Radius(), R.bLoose ? 1 : 0, R.CeilingZ, R.Bed == FCaveRock::Plain ? -1 : R.Bed));
	}
	for (const FCaveCart& C : Plan.Carts) { Carts.Add(P(C.At)); }
	for (const FVector& V : Plan.Finds) { Finds.Add(P(V)); }
	for (const FDailyCaveLayout::FLight& L : Plan.Lights) { Lights.Add(FString::Printf(TEXT("{\"p\":%s,\"k\":%d,\"place\":%d}"), *P(L.At), static_cast<int32>(L.Kind), L.Place)); }
	for (const FVector& V : Plan.Track) { Track.Add(P(V)); }
	// The soil in rows of 50 cm: how much of the mine is brown
	for (double Y = Plan.SoilMin.Y + 25.0; Y < Plan.SoilMax.Y; Y += 50.0)
	{
		FString Row;
		for (double X = Plan.SoilMin.X + 25.0; X < Plan.SoilMax.X; X += 50.0)
		{
			const FVector2D At(X, Y);
			Row += Plan.OpenDistance(At) < 0.f ? TEXT("o") : (Plan.SoilEdge(At) < 0.f ? TEXT("s") : TEXT("."));
		}
		Edge.Add(TEXT("\"") + Row + TEXT("\""));
	}
	int32 TightCount = 0;
	for (const int8 Side : Plan.TightPlaces()) { TightCount += Side != 0; }
	return FString::Printf(TEXT("{\"tight\":%d,\"day\":%d,\"seed\":%d,\"wantrooms\":%d,\"wantways\":%d,\"wantrocks\":%d,\"wantfinds\":%d,\"min\":%s,\"rooms\":%s,\"corridors\":%s,\"rocks\":%s,\"carts\":%s,\"lights\":%s,\"track\":%s,\"finds\":%s,\"soil\":%s}"), TightCount,
		Day, Seed, Order.HiddenRooms.Num(), Order.ClosedWays, Order.BuriedRocks, Order.BuriedFinds, *P(FVector(Plan.SoilMin, 0.0)), *List(Rooms), *List(Corridors), *List(Rocks), *List(Carts), *List(Lights), *List(Track), *List(Finds), *List(Edge));
}
