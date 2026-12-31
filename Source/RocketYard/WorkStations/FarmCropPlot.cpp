#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/CaughtMole.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/CornCart.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandPoses.h"
#include "Player/RYHandRig.h"
#include "AI_And_Events/WatchRules.h"
#include "Core/GS_IslandState.h"
#include "Core/RYEconomy.h"
#include "Core/RYTrade.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/GameStateBase.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"
#include "Components/PointLightComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Camera/PlayerCameraManager.h"
#include "NiagaraSystem.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileFX.h"
#include "Engine/Engine.h"
#include "TimerManager.h"

namespace
{
	/** Auto-normalizes any Hunyuan3D FBX mesh so its height equals TargetHeightCm and its base sits flush at Z = 0! */
	void ApplyNormalizedPlantMesh(UStaticMeshComponent* Comp, UStaticMesh* Mesh, float TargetHeightCm, const FVector& BaseOffset = FVector::ZeroVector)
	{
		if (!Comp || !Mesh)
		{
			return;
		}
		Comp->SetStaticMesh(Mesh);
		const FBox Bounds = Mesh->GetBoundingBox();
		const FVector Size = Bounds.GetSize();
		const float RawHeight = FMath::Max(1.f, Size.Z);
		const float UniformScale = FMath::Clamp(TargetHeightCm / RawHeight, 0.02f, 20.f);
		Comp->SetRelativeScale3D(FVector(UniformScale));
		const FVector CenterOffset(
			-0.5f * (Bounds.Min.X + Bounds.Max.X) * UniformScale,
			-0.5f * (Bounds.Min.Y + Bounds.Max.Y) * UniformScale,
			-Bounds.Min.Z * UniformScale);
		Comp->SetRelativeLocation(BaseOffset + CenterOffset);
	}

	const TCHAR* ResolveWeedMeshPathFromId(const FString& IdStr)
	{
		if (IdStr.Contains(TEXT("Gold")))
		{
			return TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Gold.SM_Farm_Weed_Gold");
		}
		if (IdStr.Contains(TEXT("Purple")))
		{
			return TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Purple.SM_Farm_Weed_Purple");
		}
		if (IdStr.Contains(TEXT("Weed")) || IdStr.Contains(TEXT("Herb")) || IdStr.Contains(TEXT("Green")))
		{
			return TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Green.SM_Farm_Weed_Green");
		}
		return TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_DroopingCornCob.SM_Farm_DroopingCornCob");
	}
}

// ============================================================================
// AFarmMole (G-25: one [E] catches it and the robbed prisoner gets everything back)
// ============================================================================

namespace
{
	const FLinearColor MoleFurColor(0.20f, 0.13f, 0.09f, 1.f);
	const FLinearColor MoleSoilColor(0.30f, 0.21f, 0.13f, 1.f);

	/** G-81: where the parts of the model hang on it (cm; the same numbers as in Tools/Blender/build_farm_mole_g81.py) */
	const FVector MoleNeck(4.f, 0.f, 36.f);
	const FVector MoleShoulder(-1.f, 18.5f, 31.f);
	const FVector MoleSnout(29.8f, 0.f, 14.4f);
	/** What it stole: hugged slantwise on its chest, or across its teeth (from the neck) when it needs its paws */
	const FVector MoleChestLoot(30.f, 0.f, 17.f);
	const FRotator MoleChestLootTurn(0.f, 0.f, 52.f);
	const FVector MoleTeethLoot(25.f, 0.f, 6.5f);
	const FRotator MoleTeethLootTurn(0.f, 0.f, 84.f);
	/** Its hips this deep: nothing of it shows */
	constexpr float MoleHiddenLift = -95.f;

	/** No mound this near the victim's feet (cm) */
	constexpr float MoleFeetClearance = 60.f;

	FString MoleItemLabel(const FInventoryItemData& Item)
	{
		return Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
	}

	bool IsMoleWeed(const FInventoryItemData& Item)
	{
		const FString IdStr = Item.ItemId.ToString();
		return IdStr.Contains(TEXT("Weed")) || IdStr.Contains(TEXT("Herb"));
	}

	/** What a mole takes first: the most valuable weed of the belt bag (without any it takes corn: InitializeThiefTarget) */
	int32 FindMoleLoot(const UCOMP_PrisonerStash& Stash)
	{
		int32 Best = INDEX_NONE;
		int32 BestValue = -1;
		for (int32 i = 0; i < Stash.SecretStash.Num(); ++i)
		{
			const FInventoryItemData& Entry = Stash.SecretStash[i];
			if (IsMoleWeed(Entry) && Entry.BaseValue > BestValue)
			{
				BestValue = Entry.BaseValue;
				Best = i;
			}
		}
		return Best;
	}
}

AFarmMole::AFarmMole()
{
	bReplicates = true;
	SetReplicateMovement(true);
	PrimaryActorTick.bCanEverTick = true;
	// G-15: often enough that the client sees a smooth dash (the body is smoothed on top of it)
	SetNetUpdateFrequency(30.f);
	SetMinNetUpdateFrequency(15.f);

	MoleRoot = CreateDefaultSubobject<USceneComponent>(TEXT("MoleRoot"));
	SetRootComponent(MoleRoot);

	BodyRoot = CreateDefaultSubobject<USceneComponent>(TEXT("BodyRoot"));
	BodyRoot->SetupAttachment(MoleRoot);

	// G-25: around the head and the loot. It starts above the ankles: the feet trace the same channel for their ground
	CatchSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CatchSphere"));
	CatchSphere->SetupAttachment(BodyRoot);
	CatchSphere->InitSphereRadius(58.f);
	CatchSphere->SetRelativeLocation(FVector(14.f, 0.f, 96.f));
	CatchSphere->SetCollisionObjectType(ECC_WorldDynamic);
	CatchSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	CatchSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	CatchSphere->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CatchSphere->SetGenerateOverlapEvents(false);

	auto MakePart = [this](const TCHAR* Name, USceneComponent* Parent, const FVector& Loc, const FVector& Scale)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetRelativeLocation(Loc);
		C->SetRelativeScale3D(Scale);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetGenerateOverlapEvents(false);
		return C;
	};
	// G-81: a sculpted mole in five parts; TickCosmetics moves them
	DirtMoundMesh = MakePart(TEXT("DirtMoundMesh"), BodyRoot, FVector::ZeroVector, FVector::OneVector);
	DirtMoundMesh->SetCastShadow(false);
	MolePivot = CreateDefaultSubobject<USceneComponent>(TEXT("MolePivot"));
	MolePivot->SetupAttachment(BodyRoot);
	MolePivot->SetRelativeLocation(FVector(0.f, 0.f, MoleHiddenLift));
	MoleBodyMesh = MakePart(TEXT("MoleBodyMesh"), MolePivot, FVector::ZeroVector, FVector::OneVector);
	MoleHeadMesh = MakePart(TEXT("MoleHeadMesh"), MolePivot, MoleNeck, FVector::OneVector);
	MoleNoseMesh = MakePart(TEXT("MoleNoseMesh"), MoleHeadMesh, MoleSnout, FVector::OneVector);
	MoleNoseMesh->SetCastShadow(false);
	MoleArmLeftMesh = MakePart(TEXT("MoleArmLeftMesh"), MolePivot, MoleShoulder * FVector(1.f, -1.f, 1.f), FVector::OneVector);
	// the same arm, turned round
	MoleArmRightMesh = MakePart(TEXT("MoleArmRightMesh"), MolePivot, MoleShoulder, FVector(1.f, -1.f, 1.f));
	LootPivot = CreateDefaultSubobject<USceneComponent>(TEXT("LootPivot"));
	LootPivot->SetupAttachment(MolePivot);
	CarriedLootMesh = MakePart(TEXT("CarriedLootMesh"), LootPivot, FVector::ZeroVector, FVector(0.75f));
	CarriedLootMesh->SetVisibility(false);
	LootBeaconMesh = MakePart(TEXT("LootBeaconMesh"), BodyRoot, FVector(-12.f, 0.f, 112.f), FVector(0.15f));
	LootBeaconMesh->SetCastShadow(false);
	LootBeaconMesh->SetVisibility(false);

	LootLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("LootLight"));
	LootLight->SetupAttachment(BodyRoot);
	LootLight->SetRelativeLocation(FVector(-12.f, 0.f, 105.f));
	LootLight->SetIntensityUnits(ELightUnits::Lumens);
	LootLight->SetIntensity(0.f);
	LootLight->SetAttenuationRadius(260.f);
	LootLight->SetCastShadows(false);
	LootLight->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereFinder.Succeeded())
	{
		LootBeaconMesh->SetStaticMesh(SphereFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BodyFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Body.SM_FarmMole_Body"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HeadFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Head.SM_FarmMole_Head"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> NoseFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Nose.SM_FarmMole_Nose"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ArmFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Arm.SM_FarmMole_Arm"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HillFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Hill.SM_FarmMole_Hill"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> TrailFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Trail.SM_FarmMole_Trail"));
	MoleBodyMesh->SetStaticMesh(BodyFinder.Object);
	MoleHeadMesh->SetStaticMesh(HeadFinder.Object);
	MoleNoseMesh->SetStaticMesh(NoseFinder.Object);
	MoleArmLeftMesh->SetStaticMesh(ArmFinder.Object);
	MoleArmRightMesh->SetStaticMesh(ArmFinder.Object);
	OpenHillMesh = HillFinder.Object;
	PloughedHillMesh = TrailFinder.Object;
	DirtMoundMesh->SetStaticMesh(OpenHillMesh);

	static ConstructorHelpers::FObjectFinder<USoundBase> PopSfx(TEXT("/Game/Audio/Environment/SFX_Mole_Pop.SFX_Mole_Pop"));
	if (PopSfx.Succeeded()) { PopSound = PopSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> WhackSfx(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack"));
	if (WhackSfx.Succeeded()) { WhackSound = WhackSfx.Object; }

	for (int32 i = 0; i < 3; ++i)
	{
		WakeLoc[i] = FVector(0.f, 0.f, -100000.f);
	}
}

void AFarmMole::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFarmMole, bCatchable);
	DOREPLIFETIME(AFarmMole, bHasStolenLoot);
	DOREPLIFETIME(AFarmMole, StolenItem);
	DOREPLIFETIME(AFarmMole, MoleState);
	DOREPLIFETIME(AFarmMole, StateStartServerTime);
	DOREPLIFETIME(AFarmMole, StateDuration);
	DOREPLIFETIME(AFarmMole, StateSeq);
	DOREPLIFETIME(AFarmMole, HeldCob);
}

ADenseCornfieldManager* AFarmMole::GetField() const
{
	if (!CachedField.IsValid())
	{
		CachedField = ADenseCornfieldManager::Find(GetWorld());
	}
	return CachedField.Get();
}

float AFarmMole::GetServerNow() const
{
	if (const UWorld* World = GetWorld())
	{
		if (const AGameStateBase* GS = World->GetGameState())
		{
			return GS->GetServerWorldTimeSeconds();
		}
		return World->GetTimeSeconds();
	}
	return 0.f;
}

float AFarmMole::GetStateElapsed() const
{
	return FMath::Max(0.f, GetServerNow() - StateStartServerTime);
}

FVector AFarmMole::GetVisualLocation() const
{
	return BodyRoot ? BodyRoot->GetComponentLocation() : GetActorLocation();
}

float AFarmMole::GetPartStrength() const
{
	switch (MoleState)
	{
	case EFarmMoleState::Sneaking: return 1.f;
	case EFarmMoleState::Peeking: return 0.55f;
	case EFarmMoleState::Dazed: return 0.45f;
	case EFarmMoleState::Burrowing: return 0.9f;
	case EFarmMoleState::Tugging: return 0.7f;
	case EFarmMoleState::Gone: return 0.9f * FMath::Clamp(1.f - GetStateElapsed() / FMath::Max(0.1f, DiveSeconds), 0.f, 1.f);
	default: return 0.f;
	}
}

void AFarmMole::GetWakePoints(FVector4f OutPoints[3]) const
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	for (int32 i = 0; i < 3; ++i)
	{
		const float Age = Now - WakeTime[i];
		const float W = FMath::Clamp(1.f - Age / 1.2f, 0.f, 1.f) * 0.8f;
		OutPoints[i] = W > 0.f
			? FVector4f((float)WakeLoc[i].X, (float)WakeLoc[i].Y, (float)WakeLoc[i].Z, W)
			: FVector4f(0.f, 0.f, -100000.f, 0.f);
	}
}

FLinearColor AFarmMole::LootColor() const
{
	const FString IdStr = StolenItem.ItemId.ToString();
	if (IdStr.Contains(TEXT("Gold"))) { return FLinearColor(1.f, 0.78f, 0.12f); }
	if (IdStr.Contains(TEXT("Purple"))) { return FLinearColor(0.72f, 0.3f, 1.f); }
	if (IsMoleWeed(StolenItem) || IdStr.Contains(TEXT("Green"))) { return FLinearColor(0.3f, 1.f, 0.3f); }
	return FLinearColor(1.f, 0.86f, 0.3f); // corn
}

void AFarmMole::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		// Hug the ground from the first frame
		const FVector L = GetActorLocation();
		float Z = 0.f;
		const ADenseCornfieldManager* Field = GetField();
		if (Field && Field->SampleGroundZ(L.X, L.Y, Z))
		{
			SetActorLocation(FVector(L.X, L.Y, Z));
		}
	}
	SmoothLoc = GetActorLocation();
	SmoothRot = GetActorRotation();
	bSmoothInit = true;
	if (!HasAuthority())
	{
		// a late joiner gets the look without the one-off sounds and bursts of a change long ago
		OnStateEnteredLocal(GetWorld() && GetWorld()->GetGameState() && GetStateElapsed() < 0.6f);
	}
	RefreshCarriedLootVisual();
	RefreshCatchSphere();
}

void AFarmMole::OnRep_StolenLoot()
{
	RefreshCarriedLootVisual();
}

void AFarmMole::OnRep_MoleState()
{
	RefreshCatchSphere();
	// a change after BeginPlay is a live one; a late joiner's first look comes through BeginPlay instead
	if (HasActorBegunPlay())
	{
		OnStateEnteredLocal(true);
	}
}

void AFarmMole::OnRep_Catchable()
{
	RefreshCatchSphere();
}

void AFarmMole::RefreshCatchSphere()
{
	if (CatchSphere)
	{
		// G-341: on the cob it is a small target low down: the cob itself stays free
		const bool bTickle = MoleState == EFarmMoleState::Tugging;
		CatchSphere->SetSphereRadius(bTickle ? 34.f : 58.f);
		CatchSphere->SetRelativeLocation(bTickle ? FVector(0.f, 0.f, 48.f) : FVector(14.f, 0.f, 96.f));
		CatchSphere->SetCollisionEnabled(bTickle || CanBeCaught() ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
}

void AFarmMole::RefreshCarriedLootVisual()
{
	if (!CarriedLootMesh)
	{
		return;
	}
	CarriedLootMesh->SetVisibility(bHasStolenLoot);
	if (LootBeaconMesh) { LootBeaconMesh->SetVisibility(bHasStolenLoot); }
	if (LootLight) { LootLight->SetVisibility(bHasStolenLoot); }
	if (!bHasStolenLoot || StolenItem.ItemId == ShownLootId)
	{
		return;
	}
	ShownLootId = StolenItem.ItemId;
	ShownLootColor = LootColor();

	if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, ResolveWeedMeshPathFromId(StolenItem.ItemId.ToString())))
	{
		// G-15: big, so it reads from far. Its middle is what the mole holds
		ApplyNormalizedPlantMesh(CarriedLootMesh, Mesh, 58.f, FVector(0.f, 0.f, -29.f));
	}
	if (LootBeaconMesh && URYTactileFX::ShowsCosmetics(this))
	{
		BeaconMID = URYTactileFX::Paint(LootBeaconMesh, ShownLootColor, 6.f);
	}
	if (LootLight)
	{
		LootLight->SetLightColor(ShownLootColor);
	}
}

// ---------------------------------------------------------------------------- server: the theft

void AFarmMole::InitializeThiefTarget(ACH_Prisoner* Victim)
{
	if (!HasAuthority() || !Victim || VictimPrisoner.IsValid() || StolenItems.Num() > 0)
	{
		return;
	}
	UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	if (!Stash)
	{
		return;
	}
	VictimPrisoner = Victim;

	// Up to 3 units, each time the best there is: the most valuable weed, else corn
	for (int32 n = 0; n < MaxStolenItems; ++n)
	{
		const int32 Index = FindMoleLoot(*Stash);
		if (Index == INDEX_NONE)
		{
			// G-89: the corn he holds or has put down round him
			if (ACaveOddity::TakeGoodsFrom(Victim, FName(TEXT("Hay")), 1, UCOMP_PrisonerStash::GoodsReach) == 0)
			{
				break;
			}
			FInventoryItemData Corn;
			Corn.ItemId = FName(TEXT("Hay"));
			Corn.DisplayName = FText::FromString(TEXT("Mısır"));
			Corn.QuotaValue = 1;
			StolenItems.Add(Corn);
			StolenFromSecret.Add(false);
			continue;
		}
		TArray<FInventoryItemData>& From = Stash->SecretStash;
		FInventoryItemData Unit = From[Index];
		Unit.Quantity = 1;
		if (From[Index].Quantity > 1)
		{
			From[Index].Quantity -= 1;
		}
		else
		{
			From.RemoveAt(Index);
		}
		StolenItems.Add(Unit);
		StolenFromSecret.Add(true);
	}

	CatchFromTime = GetServerNow() + AmbushSeconds;
	FleesLeft = MaxFlees;
	bHasStolenLoot = StolenItems.Num() > 0;
	if (bHasStolenLoot)
	{
		StolenItem = StolenItems[0];
	}
	ServerSettleAt(GetActorLocation());
	EnterPeek();

	if (bHasStolenLoot)
	{
		Tell(Victim, FString::Printf(TEXT("KÖSTEBEK [%s] çaldı! %.0f saniye içinde yakala: [E]"), *ServerLootText(), CatchSeconds), ENotifySeverity::Warning);
	}
}

AFarmMole* AFarmMole::TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance)
{
	if (!World || !Victim || !Victim->HasAuthority())
	{
		return nullptr;
	}
	if (Chance <= 0.f || FMath::FRand() >= Chance || !MayCome(World, Victim))
	{
		return nullptr;
	}

	// Only ambush if the prisoner actually has something harvested to steal!
	const UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	// G-78: corn is no longer in the bag (G-89) but in his hands, in the basket or round him, as InitializeThiefTarget takes it
	if (!Stash || (FindMoleLoot(*Stash) == INDEX_NONE && ACaveOddity::CountGoods(Victim, FName(TEXT("Hay")), UCOMP_PrisonerStash::GoodsReach) == 0))
	{
		return nullptr;
	}

	// Burst out right near the prisoner's feet (~105cm in front/side)
	const FVector Fwd = Victim->GetActorForwardVector().GetSafeNormal2D();
	const FVector Right = Victim->GetActorRightVector().GetSafeNormal2D();
	const FVector SpawnOffset = Fwd * FMath::FRandRange(65.f, 115.f) + Right * FMath::FRandRange(-85.f, 85.f);
	const FVector FeetLoc = Victim->GetActorLocation() + SpawnOffset - FVector(0.f, 0.f, 86.f);

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AFarmMole* Mole = World->SpawnActor<AFarmMole>(AFarmMole::StaticClass(), FeetLoc, FRotator::ZeroRotator, Params);
	if (Mole)
	{
		Mole->InitializeThiefTarget(Victim);
	}
	return Mole;
}

bool AFarmMole::MayCome(const UWorld* World, const ACH_Prisoner* Victim)
{
	// At most 2 live thief moles at once (one that is diving in does not count), and one per prisoner
	int32 ActiveMoles = 0;
	for (TActorIterator<AFarmMole> It(World); It; ++It)
	{
		if (It->IsLive())
		{
			++ActiveMoles;
			if (It->VictimPrisoner.Get() == Victim)
			{
				return false;
			}
		}
	}
	return ActiveMoles < ADenseCornfieldManager::MaxMolePushers;
}

// ---- G-341: at the other end of the cob

AFarmMole* AFarmMole::HoldCob(ACornStalkHarvestActor& Cob, ACH_Prisoner& Puller)
{
	UWorld* World = Cob.GetWorld();
	const FVector Foot = Cob.GetActorLocation();
	const FVector ToHim = (Puller.GetActorLocation() - Foot).GetSafeNormal2D(UE_SMALL_NUMBER, Cob.GetActorForwardVector());
	// Beside the stalk and a little towards him, so that he sees it; on the side where nobody stands
	const FVector Side = FVector::UpVector ^ ToHim;
	const FVector Spot = Foot + ToHim * 22.f + Side * (FMath::RandBool() ? 40.f : -40.f);
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AFarmMole* Mole = World->SpawnActor<AFarmMole>(StaticClass(), Spot, FRotator(0.f, (Foot - Spot).Rotation().Yaw, 0.f), Params);
	if (Mole)
	{
		Mole->VictimPrisoner = &Puller;
		Mole->HeldCob = &Cob;
		Mole->EnterState(EFarmMoleState::Tugging, 60.f);
	}
	return Mole;
}

void AFarmMole::RunWithCob(ACH_Prisoner* Loser, const FInventoryItemData& Item)
{
	HeldCob = nullptr;
	VictimPrisoner = Loser;
	StolenItems = { Item };
	StolenFromSecret = { false };
	StolenItem = Item;
	bHasStolenLoot = true;
	CatchFromTime = GetServerNow() + AmbushSeconds;
	FleesLeft = MaxFlees;
	RefreshCarriedLootVisual(); // the host gets no OnRep
	ServerSettleAt(GetActorLocation());
	// Off with it at once
	if (Mounds.Num() > 1)
	{
		MoundIndex = Mounds.Num() - 1;
		ServerDashTo(Mounds[MoundIndex], SprintSpeed);
	}
	else
	{
		EnterPeek();
	}
}

AFarmMole* AFarmMole::DigInAt(UWorld* World, const FVector& Ground, float Yaw)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AFarmMole* Mole = World ? World->SpawnActor<AFarmMole>(StaticClass(), Ground, FRotator(0.f, Yaw, 0.f), Params) : nullptr;
	if (Mole)
	{
		Mole->SetActorLocation(Ground); // the field's own ground is only right in the field
		Mole->ServerGoDizzy();
	}
	return Mole;
}

void AFarmMole::ServerGoDizzy()
{
	HeldCob = nullptr;
	ServerSetCatchable(false);
	EnterState(EFarmMoleState::Dazed, DazedSeconds);
}

void AFarmMole::SpitOut(ACH_Prisoner& To, const TArray<FInventoryItemData>& Things)
{
	UCOMP_PrisonerStash* Stash = To.GetStashComponent();
	if (!Stash)
	{
		return;
	}
	FInventoryItemData Corn;
	Corn.Quantity = 0;
	for (const FInventoryItemData& Thing : Things)
	{
		if (IsMoleWeed(Thing))
		{
			Stash->AddContrabandItem(Thing);
		}
		else if (Corn.Quantity == 0)
		{
			Corn = Thing;
		}
		else
		{
			Corn.Quantity += Thing.Quantity;
		}
	}
	if (Corn.Quantity > 0)
	{
		Stash->AddLegalItem(Corn);
	}
}

AFarmMole* AFarmMole::Debug_ForceAmbush(ACH_Prisoner* Victim)
{
	return Victim ? TryAmbushPrisoner(Victim->GetWorld(), Victim, 2.f) : nullptr;
}

ACH_Prisoner* AFarmMole::GetVictimInGame() const
{
	ACH_Prisoner* Victim = VictimPrisoner.Get();
	return Victim && Victim->GetController() && Victim->GetStashComponent() ? Victim : nullptr;
}

void AFarmMole::Tell(const ACH_Prisoner* Prisoner, const FString& Message, ENotifySeverity Severity)
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
	}
}

FString AFarmMole::ServerLootText() const
{
	TArray<FString> Labels;
	TArray<int32> Counts;
	for (const FInventoryItemData& Item : StolenItems)
	{
		const FString Label = MoleItemLabel(Item);
		int32 At = Labels.Find(Label);
		if (At == INDEX_NONE)
		{
			At = Labels.Add(Label);
			Counts.Add(0);
		}
		++Counts[At];
	}
	FString Out;
	for (int32 i = 0; i < Labels.Num(); ++i)
	{
		Out += FString::Printf(TEXT("%s%d %s"), i > 0 ? TEXT(", ") : TEXT(""), Counts[i], *Labels[i]);
	}
	return Out;
}

// ---------------------------------------------------------------------------- server: up and down

void AFarmMole::EnterState(EFarmMoleState NewState, float Duration)
{
	MoleState = NewState;
	StateStartServerTime = GetServerNow();
	StateDuration = Duration;
	++StateSeq;
	ForceNetUpdate();
	RefreshCatchSphere(); // the host gets no OnRep
	OnStateEnteredLocal(true);
}

void AFarmMole::EnterPeek()
{
	// up it comes, nose towards the one it robbed
	if (const ACH_Prisoner* Victim = VictimPrisoner.Get())
	{
		const FVector To = (Victim->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		if (!To.IsNearlyZero())
		{
			SetActorRotation(FRotator(0.f, To.Rotation().Yaw, 0.f));
		}
	}
	EnterState(EFarmMoleState::Peeking, FMath::FRandRange(PeekSecondsMin, FMath::Max(PeekSecondsMin, PeekSecondsMax)));
}

void AFarmMole::ServerSettleAt(const FVector& Spot)
{
	Mounds.Reset();
	Mounds.Add(Spot);
	MoundIndex = 0;
	const ACH_Prisoner* Victim = VictimPrisoner.Get();
	const ADenseCornfieldManager* Field = GetField();
	const float First = FMath::FRandRange(0.f, 360.f);
	for (int32 i = 0; i < 5; ++i)
	{
		const float Yaw = First + i * 72.f + FMath::FRandRange(-18.f, 18.f);
		FVector P = Spot + FRotator(0.f, Yaw, 0.f).Vector() * (FMath::FRandRange(0.55f, 1.f) * MoundRadius);
		if (Victim && FVector::Dist2D(P, Victim->GetActorLocation()) < MoleFeetClearance)
		{
			continue;
		}
		if (Field)
		{
			// not onto a crate or a roof, not over an edge, not in the clearings
			float Z = 0.f;
			if (!Field->SampleGroundZ(P.X, P.Y, Z) || FMath::Abs(Z - Spot.Z) > 60.f || Field->IsInsideAvoidZone(P.X, P.Y))
			{
				continue;
			}
			P.Z = Z;
		}
		Mounds.Add(P);
	}
}

bool AFarmMole::ServerTryFlee()
{
	const UWorld* World = GetWorld();
	const float Now = GetServerNow();
	if (!World || !bCatchable || FleesLeft <= 0 || Now < RestUntil)
	{
		ThreatSince = -1.f;
		return false;
	}
	const FVector Here = GetActorLocation();
	const ACH_Prisoner* Near = nullptr;
	float NearDist = FleeDistance;
	for (TActorIterator<ACH_Prisoner> It(World); It; ++It)
	{
		const float D = It->GetPlayerState() ? (float)FVector::Dist2D(It->GetActorLocation(), Here) : FleeDistance;
		if (D < NearDist)
		{
			NearDist = D;
			Near = *It;
		}
	}
	if (!Near)
	{
		ThreatSince = -1.f;
		return false;
	}
	if (ThreatSince < 0.f)
	{
		ThreatSince = Now;
	}
	if (Now - ThreatSince < FleeReactSeconds)
	{
		return false; // whoever is quick catches it now
	}

	FVector Away = (Here - Near->GetActorLocation()).GetSafeNormal2D();
	if (Away.IsNearlyZero())
	{
		Away = GetActorForwardVector();
	}
	const ADenseCornfieldManager* Field = GetField();
	const float Side = FMath::RandBool() ? 1.f : -1.f;
	static const float Turns[] = { 0.f, 30.f, -30.f, 60.f, -60.f, 90.f, -90.f };
	for (const float Turn : Turns)
	{
		const FVector Way = Away.RotateAngleAxis(Turn * Side + FMath::FRandRange(-12.f, 12.f), FVector::UpVector);
		FVector Spot = Here + Way * FMath::FRandRange(FleeStepMin, FMath::Max(FleeStepMin, FleeStepMax));
		if (Field)
		{
			// through the corn only: not into a clearing or out of the field, not up a crate, not over an edge
			bool bFree = true;
			float LastZ = Here.Z;
			for (int32 i = 1; i <= 4 && bFree; ++i)
			{
				const FVector P = FMath::Lerp(Here, Spot, i / 4.f);
				float Z = 0.f;
				bFree = Field->IsInsideField(P.X, P.Y) && !Field->IsInsideAvoidZone(P.X, P.Y) && Field->SampleGroundZ(P.X, P.Y, Z) && FMath::Abs(Z - LastZ) < 60.f;
				LastZ = Z;
			}
			if (!bFree)
			{
				continue;
			}
			Spot.Z = LastZ;
		}
		--FleesLeft;
		ThreatSince = -1.f;
		ServerSettleAt(Spot); // it goes on hopping round the new place
		ServerDashTo(Spot, FleeSpeed);
		RestUntil = Now + StateDuration + FleeRestSeconds;
		return true;
	}
	return false; // cornered
}

void AFarmMole::ServerDashTo(const FVector& Spot, float Speed)
{
	DashFrom = GetActorLocation();
	DashTo = Spot;
	const FVector Way = (DashTo - DashFrom).GetSafeNormal2D();
	if (!Way.IsNearlyZero())
	{
		SetActorRotation(FRotator(0.f, Way.Rotation().Yaw, 0.f));
	}
	EnterState(EFarmMoleState::Sneaking, FMath::Max(0.3f, (float)FVector::Dist2D(DashFrom, DashTo) / FMath::Max(50.f, Speed)));
}

void AFarmMole::ServerSetCatchable(bool bNow)
{
	if (bCatchable != bNow)
	{
		bCatchable = bNow;
		RefreshCatchSphere(); // the host gets no OnRep
		ForceNetUpdate();
	}
}

void AFarmMole::ServerTickMole()
{
	const float Now = GetServerNow();
	const float Elapsed = GetStateElapsed();
	const bool bOver = Elapsed >= StateDuration;

	if (MoleState == EFarmMoleState::Gone)
	{
		return;
	}
	if (MoleState == EFarmMoleState::Tugging)
	{
		if (!IsValid(HeldCob) || HeldCob->GetTug() == ERYTugBeat::None)
		{
			ServerDive(); // nobody pulls at the other end any more
		}
		return;
	}
	if (MoleState == EFarmMoleState::Dazed)
	{
		if (bOver)
		{
			ServerDive(); // caught: the loot is back already
		}
		return;
	}

	if (StolenItems.Num() == 0 || !GetVictimInGame())
	{
		// nobody to give it back to (the victim left the game): it digs away with what it has
		ServerSetCatchable(false);
		const float Soon = Now + BurrowSeconds;
		LeaveTime = LeaveTime > 0.f ? FMath::Min(LeaveTime, Soon) : Soon;
	}
	else if (LeaveTime <= 0.f && Now >= CatchFromTime)
	{
		LeaveTime = Now + CatchSeconds;
		ServerSetCatchable(true);
	}

	switch (MoleState)
	{
	case EFarmMoleState::Sneaking:
	{
		FVector P = FMath::Lerp(DashFrom, DashTo, FMath::Clamp(Elapsed / FMath::Max(0.05f, StateDuration), 0.f, 1.f));
		// over the furrows, not through them
		float Z = 0.f;
		const ADenseCornfieldManager* Field = GetField();
		if (Field && Field->SampleGroundZ(P.X, P.Y, Z) && FMath::Abs(Z - P.Z) < 60.f)
		{
			P.Z = Z;
		}
		SetActorLocation(P);
		if (bOver)
		{
			EnterPeek();
		}
		break;
	}
	case EFarmMoleState::Peeking:
		if (LeaveTime > 0.f && Now >= LeaveTime - BurrowSeconds)
		{
			EnterState(EFarmMoleState::Burrowing, FMath::Max(0.5f, LeaveTime - Now));
		}
		else if (ServerTryFlee())
		{
			break;
		}
		else if (bOver)
		{
			if (Mounds.Num() > 1)
			{
				MoundIndex = (MoundIndex + FMath::RandRange(1, Mounds.Num() - 1)) % Mounds.Num();
			}
			ServerDashTo(Mounds.IsValidIndex(MoundIndex) ? Mounds[MoundIndex] : GetActorLocation(), SprintSpeed);
		}
		break;
	case EFarmMoleState::Burrowing:
		if (bOver)
		{
			ServerDive();
		}
		break;
	default:
		break;
	}
}

void AFarmMole::ServerDive()
{
	ServerSetCatchable(false);
	if (StolenItems.Num() > 0)
	{
		if (ADenseCornfieldManager* Field = GetField())
		{
			for (const FInventoryItemData& Item : StolenItems)
			{
				Field->NoteStolen(Item); // G-341: the next one that is slapped brings it up again
			}
		}
		Tell(VictimPrisoner.Get(), FString::Printf(TEXT("Köstebek deliğine daldı! Çaldığı [%s] gitti."), *ServerLootText()), ENotifySeverity::Warning);
	}
	EnterState(EFarmMoleState::Gone, DiveSeconds);
	SetLifeSpan(DiveSeconds + 0.8f);
}

// ---------------------------------------------------------------------------- server: caught

void AFarmMole::Interact_Implementation(AController* Interactor)
{
	if (HasAuthority() && CanBeTickled() && Interactor)
	{
		// G-341. Who: anybody but the puller himself. How far: measured here. How often: the stalk's own clock
		const ACH_Prisoner* Friend = Cast<ACH_Prisoner>(Interactor->GetPawn());
		if (Friend && !Friend->IsTased() && FVector::Dist(Friend->GetActorLocation(), GetActorLocation()) <= CatchDistance)
		{
			HeldCob->ServerTickle(Friend);
		}
		return;
	}
	if (!HasAuthority() || !CanBeCaught() || !Interactor)
	{
		return;
	}
	ACH_Prisoner* Catcher = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Catcher || Catcher->IsTased() || FVector::Dist(Catcher->GetActorLocation(), GetActorLocation()) > CatchDistance)
	{
		return;
	}
	ACH_Prisoner* Victim = GetVictimInGame();
	if (!Victim)
	{
		return; // the next tick sends it away
	}

	// once only: a second [E] in the same frame finds nothing to catch
	ServerSetCatchable(false);
	const FString Loot = ServerLootText();
	const TArray<FInventoryItemData> Items = MoveTemp(StolenItems);
	StolenItems.Reset();
	UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	for (int32 i = 0; i < Items.Num(); ++i)
	{
		// back to where it came from; what finds no free slot drops at the victim's feet
		if (StolenFromSecret[i])
		{
			Stash->AddContrabandItem(Items[i]);
		}
		else
		{
			Stash->AddLegalItem(Items[i]);
		}
	}
	bHasStolenLoot = false;
	EnterState(EFarmMoleState::Dazed, DazedSeconds);

	if (Catcher == Victim)
	{
		Tell(Victim, FString::Printf(TEXT("KÖSTEBEĞİ YAKALADIN! Geri aldın: [%s]"), *Loot), ENotifySeverity::Success);
		return;
	}
	auto NameOf = [](const ACH_Prisoner* P)
	{
		const APlayerState* PS = P->GetPlayerState();
		const FString Name = PS ? PS->GetPlayerName() : FString();
		return Name.IsEmpty() ? FString(TEXT("Bir mahkûm")) : Name;
	};
	Tell(Victim, FString::Printf(TEXT("%s KÖSTEBEĞİ YAKALADI! Geri aldın: [%s]"), *NameOf(Catcher), *Loot), ENotifySeverity::Success);
	Tell(Catcher, FString::Printf(TEXT("KÖSTEBEĞİ YAKALADIN! [%s] sahibine döndü: %s"), *Loot, *NameOf(Victim)), ENotifySeverity::Success);
}

FText AFarmMole::GetInteractPrompt_Implementation() const
{
	return CanBeCaught() ? FText::FromString(TEXT("[E] Köstebeği yakala")) : CanBeTickled() ? FText::FromString(TEXT("[E] Köstebeği gıdıkla")) : FText::GetEmpty();
}

void AFarmMole::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
	if (HasAuthority())
	{
		ServerTickMole();
	}
	if (URYTactileFX::ShowsCosmetics(this))
	{
		TickCosmetics(DeltaTime);
	}
}

// ---------------------------------------------------------------------------- every machine: looks and sounds

void AFarmMole::OnStateEnteredLocal(bool bFreshChange)
{
	if (StateSeq == ShownStateSeq && bShownAny)
	{
		return; // the same state change (several replicated values arrive with it)
	}
	ShownStateSeq = StateSeq;
	const bool bFirst = !bShownAny;
	bShownAny = true;
	RefreshCarriedLootVisual();
	if (!bFreshChange || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}

	const FVector Loc = GetVisualLocation();
	const FVector Up = FVector::UpVector;
	switch (MoleState)
	{
	case EFarmMoleState::Peeking:
		URYTactileFX::Sound(this, PopSound, ERYProcSfx::Squeak, Loc + FVector(0.f, 0.f, 40.f), bFirst ? 1.1f : 1.f, bFirst ? 1.f : 1.15f);
		if (bFirst)
		{
			// it bursts out at the victim's feet
			FRYBurstParams Fountain = FRYBurstParams::Chips(MoleSoilColor, 14);
			Fountain.Speed = 560.f;
			Fountain.ConeDegrees = 30.f;
			URYTactileFX::Burst(this, Loc, Up, Fountain, DigFountainNiagara);
			URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 14), DustNiagara);
		}
		else
		{
			URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Chips(MoleSoilColor, 6), DigFountainNiagara);
			URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 6), DustNiagara);
		}
		// the mound it comes out of stays for a while
		if (ADenseCornfieldManager* Field = GetField())
		{
			Field->AddMoleTrailMound(Loc, SmoothRot.Yaw);
		}
		break;
	case EFarmMoleState::Sneaking:
		URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 5), DustNiagara);
		RustleTimer = 0.f;
		DustTimer = 0.1f;
		break;
	case EFarmMoleState::Dazed:
	{
		URYTactileFX::Sound(this, WhackSound, ERYProcSfx::Thud, Loc, 1.3f);
		URYTactileFX::Sound(this, SqueakSound, ERYProcSfx::Squeak, Loc + FVector(0.f, 0.f, 30.f), 1.f, 0.75f);
		URYTactileFX::Burst(this, Loc + FVector(0.f, 0.f, 25.f), Up, FRYBurstParams::Dust(MoleSoilColor, 14), WhackNiagara);
		URYTactileFX::Burst(this, Loc + FVector(0.f, 0.f, 25.f), Up, FRYBurstParams::Chips(MoleFurColor, 8));
		// G-25: the loot flies out of its mouth (in the colour of what it was showing)
		FRYBurstParams Loot = FRYBurstParams::Chips(ShownLootColor, 10);
		Loot.Speed = 420.f;
		URYTactileFX::Burst(this, Loc + FVector(0.f, 0.f, 60.f), Up, Loot);
		URYTactileFX::Flash(this, Loc + FVector(0.f, 0.f, 60.f), ShownLootColor, 2500.f, 320.f, 0.18f);
		UpSpring.Kick(-9.f);
		SquashSpring.Kick(16.f);
		break;
	}
	case EFarmMoleState::Burrowing:
	{
		URYTactileFX::Sound(this, DigSound, ERYProcSfx::Thud, Loc, 1.7f, 0.7f);
		FRYBurstParams P = FRYBurstParams::Chips(MoleSoilColor, 14);
		P.Speed = 600.f;
		P.ConeDegrees = 30.f;
		URYTactileFX::Burst(this, Loc, Up, P, DigFountainNiagara);
		break;
	}
	case EFarmMoleState::Tugging:
	{
		// G-341: the ground opens beside the stalk
		URYTactileFX::Sound(this, PopSound, ERYProcSfx::Squeak, Loc + FVector(0.f, 0.f, 40.f), 1.1f, 0.85f);
		FRYBurstParams Fountain = FRYBurstParams::Chips(MoleSoilColor, 12);
		Fountain.Speed = 420.f;
		Fountain.ConeDegrees = 35.f;
		URYTactileFX::Burst(this, Loc, Up, Fountain, DigFountainNiagara);
		URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 8), DustNiagara);
		break;
	}
	case EFarmMoleState::Gone:
		URYTactileFX::Sound(this, DigSound, ERYProcSfx::Thud, Loc, 1.4f, 0.6f);
		URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 16), DustNiagara);
		break;
	}
}

void AFarmMole::PoseMole(float E, float DeltaTime)
{
	// UpWanted: the loot and its light; Lift: how high the hips are; Lean: forwards is negative
	float UpWanted = 0.f, Lift = 0.f, Lean = 0.f, Hug = 0.f, Glow = 3.f, LightLm = 140.f, Mound = 1.f, BeaconScale = 0.15f, Sink = 0.f;
	FRotator Head = FRotator::ZeroRotator;
	// the right arm; the left one is its mirror image. Left/right may differ by ArmSwing (pitch) and ArmSweep (yaw)
	FRotator Arm(-25.f, 25.f, 10.f);
	float ArmSwing = 0.f, ArmSweep = 0.f;
	switch (MoleState)
	{
	case EFarmMoleState::Peeking:
		// it hugs the loot, shows it off and looks round
		UpWanted = 1.f;
		Lift = 23.f + 1.5f * FMath::Sin(AnimTime * 4.f);
		Head = FRotator(6.f + 4.f * FMath::Sin(AnimTime * 7.f), FMath::Sin(E * 2.6f) * 46.f, 4.f * FMath::Sin(AnimTime * 3.1f));
		if (bHasStolenLoot)
		{
			// one paw below, one above
			Arm = FRotator(-24.f + 2.f * FMath::Sin(AnimTime * 4.f), -12.f, 0.f);
			ArmSwing = -11.f;
		}
		Hug = 1.f;
		Glow = 7.f + 2.5f * FMath::Sin(AnimTime * 10.f);
		LightLm = 420.f;
		BeaconScale = 0.26f;
		break;
	case EFarmMoleState::Sneaking:
		// flat in the soil, swimming with its shovels: head and back plough through
		UpWanted = 0.12f;
		Lift = -9.f + 2.f * FMath::Sin(AnimTime * 18.f);
		Lean = -74.f;
		Head = FRotator(62.f + 4.f * FMath::Sin(AnimTime * 18.f), 7.f * FMath::Sin(AnimTime * 9.f), 0.f);
		Arm = FRotator(48.f, 34.f, 12.f);
		ArmSwing = 16.f * FMath::Cos(AnimTime * 18.f);
		ArmSweep = 34.f * FMath::Sin(AnimTime * 18.f);
		LightLm = 60.f;
		BeaconScale = 0.08f;
		break;
	case EFarmMoleState::Dazed:
	{
		const float Dizzy = FMath::Clamp(1.f - E / FMath::Max(0.1f, StateDuration), 0.f, 1.f);
		UpWanted = 0.7f;
		Lift = 6.f;
		Lean = 8.f;
		Head = FRotator(-6.f + 10.f * FMath::Sin(E * 13.f + 1.f), FMath::Cos(E * 13.f) * 18.f, FMath::Sin(E * 13.f) * 26.f * Dizzy);
		Arm = FRotator(-28.f, 36.f, 10.f);
		ArmSwing = 14.f * FMath::Sin(E * 17.f) * Dizzy;
		Glow = 5.f;
		LightLm = 280.f;
		BeaconScale = 0.2f;
		break;
	}
	case EFarmMoleState::Burrowing:
	{
		// one shovel after the other
		const float Dig = FMath::Sin(AnimTime * 13.f);
		UpWanted = 0.6f; // G-25: the loot still shows, it can be caught until it dives
		Lift = 5.f + 3.f * FMath::Abs(Dig);
		Lean = -26.f;
		Head = FRotator(-16.f + 9.f * FMath::Abs(Dig), 9.f * Dig, 0.f);
		Arm = FRotator(-10.f, 12.f, 0.f);
		ArmSwing = 34.f * Dig;
		Mound = 1.f + 0.35f * FMath::Clamp(E / FMath::Max(0.1f, StateDuration), 0.f, 1.f);
		Glow = 5.f + 2.f * FMath::Sin(AnimTime * 14.f);
		LightLm = 280.f;
		break;
	}
	case EFarmMoleState::Tugging:
	{
		// G-341: both paws on the stalk, its feet against the hill. The more the cob is his, the further it comes out of its hole
		const ERYTugBeat Beat = HeldCob ? HeldCob->GetTug() : ERYTugBeat::Heave;
		const float Rope = HeldCob ? HeldCob->GetRope() : 0.5f;
		const bool bHeave = Beat == ERYTugBeat::Heave, bWarn = Beat == ERYTugBeat::Warn;
		const float Shake = bHeave ? FMath::Sin(AnimTime * 34.f) : bWarn ? 0.5f * FMath::Sin(AnimTime * 48.f) : 0.f;
		Lift = -4.f + 30.f * Rope + (bHeave ? -12.f : bWarn ? 6.f : 2.f * FMath::Sin(AnimTime * 9.f));
		Lean = (bHeave ? 26.f : bWarn ? -12.f : 4.f) + 2.f * Shake;
		Head = FRotator(bHeave ? 16.f : bWarn ? -14.f : 5.f + 6.f * FMath::Sin(AnimTime * 9.f), 5.f * Shake, 4.f * Shake);
		Arm = FRotator(bHeave ? 30.f : 42.f, -14.f, 0.f);
		ArmSwing = 9.f + 3.f * Shake;
		Mound = 1.f + 0.12f * FMath::Abs(Shake);
		break;
	}
	case EFarmMoleState::Gone:
	{
		const float A = FMath::Clamp(E / FMath::Max(0.1f, DiveSeconds), 0.f, 1.f);
		Sink = A;
		Lift = -130.f * A;
		Head = FRotator(24.f, 0.f, 0.f);
		Arm = FRotator(84.f, 10.f, -20.f);
		Mound = 1.35f * FMath::Min(1.f, 2.f * (1.f - A)); // gone first, then the hole closes
		Glow = 5.f * (1.f - A);
		LightLm = 280.f * (1.f - A);
		break;
	}
	}
	const float UpNow = UpSpring.Update(UpWanted, DeltaTime, 3.6f, 0.45f);
	// as a share of the way out of the ground, so that the spring starts below it
	const float Out = LiftSpring.Update(1.f - Lift / MoleHiddenLift, DeltaTime, MoleState == EFarmMoleState::Gone ? 6.f : 3.6f, MoleState == EFarmMoleState::Gone ? 1.f : 0.5f);
	const float Squash = FMath::Clamp(SquashSpring.Update(0.f, DeltaTime, 4.5f, 0.35f), -0.4f, 0.6f);
	const float LootUp = FMath::Lerp(-110.f, 62.f, UpNow) - 110.f * Sink; // of the glowing orb and the light
	const float Blend = 1.f - FMath::Exp(-14.f * DeltaTime);
	LeanNow = FMath::Lerp(LeanNow, Lean, Blend);
	HeadNow = FMath::Lerp(HeadNow, Head, Blend);
	ArmNow = FMath::Lerp(ArmNow, Arm, Blend);
	ArmSwingNow = FMath::Lerp(ArmSwingNow, ArmSwing, Blend);
	ArmSweepNow = FMath::Lerp(ArmSweepNow, ArmSweep, Blend);
	HugNow = FMath::Lerp(HugNow, Hug, Blend);

	if (MolePivot)
	{
		MolePivot->SetRelativeLocationAndRotation(FVector(0.f, 0.f, MoleHiddenLift * (1.f - Out)), FRotator(LeanNow, 0.f, 0.f));
		MolePivot->SetRelativeScale3D(FVector(1.f + 0.35f * Squash, 1.f + 0.35f * Squash, 1.f - 0.6f * Squash));
	}
	if (MoleHeadMesh)
	{
		MoleHeadMesh->SetRelativeRotation(HeadNow);
	}
	if (MoleNoseMesh)
	{
		// it sniffs in short fits
		const float Sniff = FMath::Max(0.f, FMath::Sin(AnimTime * 1.7f)) * FMath::Sin(AnimTime * 26.f);
		MoleNoseMesh->SetRelativeRotation(FRotator(7.f * Sniff, 0.f, 0.f));
		MoleNoseMesh->SetRelativeScale3D(FVector(1.f + 0.05f * Sniff, 1.f - 0.05f * Sniff, 1.f + 0.05f * Sniff));
	}
	if (MoleArmRightMesh && MoleArmLeftMesh)
	{
		MoleArmRightMesh->SetRelativeRotation(FRotator(ArmNow.Pitch + ArmSwingNow, ArmNow.Yaw + ArmSweepNow, ArmNow.Roll));
		MoleArmLeftMesh->SetRelativeRotation(FRotator(ArmNow.Pitch - ArmSwingNow, -(ArmNow.Yaw - ArmSweepNow), -ArmNow.Roll));
	}
	if (DirtMoundMesh)
	{
		// an open hill where it stands; on the way a low ridge it pushes along
		const bool bPloughing = MoleState == EFarmMoleState::Sneaking;
		UStaticMesh* Wanted = bPloughing ? PloughedHillMesh : OpenHillMesh;
		if (DirtMoundMesh->GetStaticMesh() != Wanted)
		{
			DirtMoundMesh->SetStaticMesh(Wanted);
		}
		DirtMoundMesh->SetVisibility(Mound > 0.02f);
		DirtMoundMesh->SetRelativeScale3D((bPloughing ? FVector(0.9f, 0.75f, 0.5f) : FVector::OneVector) * FMath::Max(Mound, 0.01f));
	}
	if (bHasStolenLoot)
	{
		if (LootPivot)
		{
			const FVector Teeth = MoleNeck + HeadNow.RotateVector(MoleTeethLoot);
			const FQuat TeethTurn = HeadNow.Quaternion() * MoleTeethLootTurn.Quaternion();
			LootPivot->SetRelativeLocationAndRotation(FMath::Lerp(Teeth, MoleChestLoot, HugNow), FQuat::Slerp(TeethTurn, MoleChestLootTurn.Quaternion(), HugNow));
		}
		if (LootBeaconMesh)
		{
			// the orb rises over the corn tops while it peeks: the others see from afar where it is
			LootBeaconMesh->SetRelativeLocation(FVector(-12.f, 0.f, 112.f + LootUp + 80.f * UpNow + FMath::Sin(AnimTime * 3.f) * 4.f));
			LootBeaconMesh->SetRelativeScale3D(FVector(BeaconScale));
			if (BeaconMID)
			{
				BeaconMID->SetScalarParameterValue(TEXT("Glow"), FMath::Max(0.f, Glow));
			}
		}
		if (LootLight)
		{
			LootLight->SetRelativeLocation(FVector(-12.f, 0.f, FMath::Max(20.f, 105.f + LootUp)));
			LootLight->SetIntensity(FMath::Max(0.f, LightLm));
		}
	}
}

void AFarmMole::Debug_Pose(EFarmMoleState State, float Seconds, FName Loot)
{
	MoleState = State;
	StolenItem.ItemId = Loot;
	bHasStolenLoot = !Loot.IsNone();
	RefreshCarriedLootVisual();
	StateDuration = FMath::Max(StateDuration, 1.f);
	constexpr float Step = 1.f / 60.f;
	for (float T = 0.f; T < Seconds; T += Step)
	{
		AnimTime += Step;
		PoseMole(T, Step);
	}
}

void AFarmMole::TickCosmetics(float DeltaTime)
{
	UWorld* World = GetWorld();
	if (!World || !BodyRoot)
	{
		return;
	}
	AnimTime += DeltaTime;

	// Clients: smooth the body between the server's position updates
	const FVector ActorLoc = GetActorLocation();
	if (!HasAuthority())
	{
		if (!bSmoothInit || FVector::DistSquared(SmoothLoc, ActorLoc) > FMath::Square(400.f))
		{
			SmoothLoc = ActorLoc;
			SmoothRot = GetActorRotation();
			bSmoothInit = true;
		}
		else
		{
			SmoothLoc = FMath::VInterpTo(SmoothLoc, ActorLoc, DeltaTime, 14.f);
			SmoothRot = FMath::RInterpTo(SmoothRot, GetActorRotation(), DeltaTime, 10.f);
		}
		BodyRoot->SetWorldLocationAndRotation(SmoothLoc, SmoothRot);
	}
	else
	{
		SmoothLoc = ActorLoc;
		SmoothRot = GetActorRotation();
	}

	PoseMole(GetStateElapsed(), DeltaTime);

	// ------------------------------------------------ sounds, dust and the trail (local timers)
	FVector ViewLoc = FVector(0.f, 0.f, -1.e9f);
	if (APlayerController* PC = GEngine ? GEngine->GetFirstLocalPlayerController(World) : nullptr)
	{
		if (PC->PlayerCameraManager)
		{
			ViewLoc = PC->PlayerCameraManager->GetCameraLocation();
		}
	}
	const float ViewDist = FVector::Dist(ViewLoc, SmoothLoc);
	const FVector Up = FVector::UpVector;

	if (IsLive())
	{
		SqueakTimer -= DeltaTime;
		if (SqueakTimer <= 0.f)
		{
			SqueakTimer = FMath::FRandRange(1.5f, 2.5f);
			URYTactileFX::Sound(this, SqueakSound, ERYProcSfx::Squeak, SmoothLoc + FVector(0.f, 0.f, 30.f), 0.95f, FMath::FRandRange(0.95f, 1.3f));
		}
	}

	if (MoleState == EFarmMoleState::Sneaking)
	{
		RustleTimer -= DeltaTime;
		if (RustleTimer <= 0.f)
		{
			RustleTimer = FMath::FRandRange(0.38f, 0.55f);
			URYTactileFX::Sound(this, RustleSound, ERYProcSfx::Rustle, SmoothLoc, 0.8f, FMath::FRandRange(0.85f, 1.15f));
		}
		DustTimer -= DeltaTime;
		if (DustTimer <= 0.f)
		{
			if (ViewDist < 1400.f)
			{
				// near: dust at its nose and a tall puff that rises over the corn (where it is right now)
				DustTimer = 0.3f;
				URYTactileFX::Burst(this, SmoothLoc, Up, FRYBurstParams::Dust(MoleSoilColor, 4), DustNiagara);
				FRYBurstParams Marker = FRYBurstParams::Dust(MoleSoilColor * 1.3f, 4);
				Marker.Speed = 560.f;
				Marker.ConeDegrees = 14.f;
				Marker.Life = 1.5f;
				Marker.SizeCm = 13.f;
				URYTactileFX::Burst(this, SmoothLoc + FVector(0.f, 0.f, 20.f), Up, Marker, DustNiagara);
			}
			else if (ViewDist < 4500.f)
			{
				DustTimer = 0.6f;
				URYTactileFX::Burst(this, SmoothLoc, Up, FRYBurstParams::Dust(MoleSoilColor, 4), DustNiagara);
			}
			else
			{
				DustTimer = 1.f;
			}
		}
		if (!bHasMound || FVector::DistSquared2D(SmoothLoc, LastMoundLoc) >= FMath::Square(TrailSpacing))
		{
			if (ADenseCornfieldManager* Field = GetField())
			{
				Field->AddMoleTrailMound(SmoothLoc, SmoothRot.Yaw);
			}
			LastMoundLoc = SmoothLoc;
			bHasMound = true;
		}
	}
	else if (MoleState == EFarmMoleState::Tugging)
	{
		if (const uint8 Beat = static_cast<uint8>(HeldCob ? HeldCob->GetTug() : ERYTugBeat::None); Beat != ShownBeat)
		{
			ShownBeat = Beat;
			if (Beat == static_cast<uint8>(ERYTugBeat::Warn))
			{
				URYTactileFX::Sound(this, SqueakSound, ERYProcSfx::Squeak, SmoothLoc + FVector(0.f, 0.f, 40.f), 1.1f, 0.7f); // a deep breath
			}
			else if (Beat == static_cast<uint8>(ERYTugBeat::Heave))
			{
				URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, SmoothLoc + FVector(0.f, 0.f, 60.f), 0.9f, 0.9f);
				URYTactileFX::Burst(this, SmoothLoc, Up, FRYBurstParams::Chips(MoleSoilColor, 7), DigFountainNiagara);
			}
		}
	}
	else if (MoleState == EFarmMoleState::Burrowing)
	{
		DigTimer -= DeltaTime;
		if (DigTimer <= 0.f)
		{
			DigTimer = 0.22f;
			FRYBurstParams Fountain = FRYBurstParams::Chips(MoleSoilColor, 8);
			Fountain.Speed = 520.f;
			Fountain.ConeDegrees = 28.f;
			URYTactileFX::Burst(this, SmoothLoc + FVector(0.f, 0.f, 10.f), Up, Fountain, DigFountainNiagara);
			URYTactileFX::Burst(this, SmoothLoc, Up, FRYBurstParams::Dust(MoleSoilColor, 5), DustNiagara);
			if (FMath::RandBool())
			{
				URYTactileFX::Sound(this, DigSound, ERYProcSfx::Thud, SmoothLoc, 1.6f, FMath::FRandRange(0.75f, 0.95f));
			}
			else
			{
				URYTactileFX::Sound(this, RustleSound, ERYProcSfx::Rustle, SmoothLoc, 1.4f, 0.7f);
			}
		}
	}

	// its wake for the corn material: the last 3 places, one every 0.3 s
	WakeTimer -= DeltaTime;
	if (WakeTimer <= 0.f)
	{
		WakeTimer = 0.3f;
		WakeLoc[WakeNext] = SmoothLoc;
		WakeTime[WakeNext] = World->GetTimeSeconds();
		WakeNext = (WakeNext + 1) % 3;
	}
}

// ============================================================================
// ACornStalkHarvestActor (Dense 2.55m Corn Stalk + Drooping Golden Corn Cob)
// ============================================================================

namespace
{
	const FVector CornCobHangs(18.f, 0.f, 152.f);
	const FVector CornCobBall(24.f, 0.f, 146.f);
	/** G-159: the golden cob hangs so much higher (cm), at the tips of the corn around it: it is seen across the field */
	constexpr float CornGoldLift = 55.f;
	/** G-159: seconds between two words about a pull, up to the server and out to the others */
	constexpr float CornWordEvery = 0.125f;
	/** G-341 (tests): -1 = the table's chance, 0 = no mole hangs on, 1 = always one */
	int32 CornMoleForTest = -1;

	/** The corn basket in his hands, or null */
	const ACaveOddity* CornBasketOf(const ACH_Prisoner* Prisoner)
	{
		const ACaveOddity* InHands = ACaveOddity::CarriedBy(Prisoner);
		return InHands && InHands->GetBasketFor() == FName(TEXT("Hay")) ? InHands : nullptr;
	}
}

ACornStalkHarvestActor::ACornStalkHarvestActor()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	RootComp = CreateDefaultSubobject<USceneComponent>(TEXT("RootComp"));
	SetRootComponent(RootComp);

	StalkClusterMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StalkClusterMesh"));
	StalkClusterMesh->SetupAttachment(RootComp);
	StalkClusterMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	DroopingCobMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DroopingCobMesh"));
	DroopingCobMesh->SetupAttachment(RootComp);
	DroopingCobMesh->SetRelativeLocation(CornCobHangs);
	DroopingCobMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	CobInteractSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CobInteractSphere"));
	CobInteractSphere->SetupAttachment(RootComp);
	CobInteractSphere->InitSphereRadius(58.f);
	CobInteractSphere->SetRelativeLocation(CornCobBall);
	CobInteractSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	CobInteractSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	CobInteractSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StalkFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_DenseCornCluster.SM_Farm_DenseCornCluster"));
	if (StalkFinder.Succeeded())
	{
		StalkClusterMesh->SetStaticMesh(StalkFinder.Object);
	}
	// G-06: ticks only while a picked cob regrows (server), not every frame for ~85 idle stalks
	PrimaryActorTick.bStartWithTickEnabled = false;
	StalkClusterMesh->SetBoundsScale(1.3f);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CobFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_DroopingCornCob.SM_Farm_DroopingCornCob"));
	if (CobFinder.Succeeded())
	{
		DroopingCobMesh->SetStaticMesh(CobFinder.Object);
	}
	// G-06: the cob hangs 152 cm up the stalk, so it sways with the stalk's top (the same wind, HeightOffset 152)
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CobGreenFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/MI_Farm_CornGreen_Wind_Cob.MI_Farm_CornGreen_Wind_Cob"));
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> CobGoldFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/MI_Farm_CornGold_Wind_Cob.MI_Farm_CornGold_Wind_Cob"));
	if (CobGreenFinder.Succeeded() && CobGoldFinder.Succeeded())
	{
		DroopingCobMesh->SetMaterial(0, CobGreenFinder.Object);
		DroopingCobMesh->SetMaterial(1, CobGoldFinder.Object);
	}
	DroopingCobMesh->SetBoundsScale(1.3f);
}

void ACornStalkHarvestActor::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACornStalkHarvestActor, bHasRipeCob);
	DOREPLIFETIME(ACornStalkHarvestActor, Puller);
	DOREPLIFETIME(ACornStalkHarvestActor, Bend);
	DOREPLIFETIME(ACornStalkHarvestActor, bYanked);
	DOREPLIFETIME(ACornStalkHarvestActor, bGolden);
	DOREPLIFETIME(ACornStalkHarvestActor, Tug);
}

void ACornStalkHarvestActor::BeginPlay()
{
	Super::BeginPlay();
	RefreshCobVisual();
	if (bGolden)
	{
		OnRep_Golden(); // joined while it hangs there
	}
}

void ACornStalkHarvestActor::OnRep_RipeState()
{
	RefreshCobVisual();
}

void ACornStalkHarvestActor::RefreshCobVisual()
{
	if (DroopingCobMesh)
	{
		DroopingCobMesh->SetVisibility(bHasRipeCob, true);
	}
	if (CobInteractSphere)
	{
		CobInteractSphere->SetCollisionEnabled(bHasRipeCob ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
	// G-06: a picked cob shakes the corn around it on every machine; the regrow timer is the only tick
	if (bShownRipe && !bHasRipeCob && HasActorBegunPlay())
	{
		if (ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld()))
		{
			Field->NotifyHarvestPulse(GetActorLocation());
		}
		if (URYTactileFX::ShowsCosmetics(this))
		{
			// G-159: torn off it cracks and leaves fly, pulled off it only snaps; then the stalk whips back
			const FVector At = CobInteractSphere->GetComponentLocation();
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, At, bYanked ? 1.f : 0.45f, bYanked ? 0.9f : 1.15f);
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, At, bYanked ? 1.f : 0.28f, bYanked ? 1.2f : 1.6f);
			if (bYanked)
			{
				URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Chips(FLinearColor(0.30f, 0.42f, 0.10f), 9));
			}
			Lean.Kick(bYanked ? -5.f : Lean.Value < 0.1f ? 2.5f : 0.f); // one the basket took along only shakes
			bLeaning = true;
		}
	}
	bShownRipe = bHasRipeCob;
	RefreshTick();
}

void ACornStalkHarvestActor::RefreshTick()
{
	SetActorTickEnabled((HasAuthority() && (!bHasRipeCob || bGripped)) || bLeaning || !LocalPuller.IsExplicitlyNull());
}

void ACornStalkHarvestActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (HasAuthority() && !bHasRipeCob)
	{
		RegrowTimer += DeltaTime;
		if (RegrowTimer >= RegrowSeconds && StrippedOn != INDEX_NONE)
		{
			const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
			if (Island && Island->CurrentDay == StrippedOn)
			{
				RegrowTimer = 0.f; // G-362: only tomorrow
			}
		}
		if (RegrowTimer >= RegrowSeconds)
		{
			RegrowTimer = 0.f;
			StrippedOn = INDEX_NONE;
			bHasRipeCob = true;
			bYanked = false;
			RefreshCobVisual();
		}
	}
	else if (HasAuthority() && bGripped)
	{
		TickPull(DeltaTime);
	}
	if (!LocalPuller.IsExplicitlyNull())
	{
		TickLocalPull(DeltaTime);
	}
	if (bLeaning)
	{
		TickLean(DeltaTime);
	}
}

void ACornStalkHarvestActor::PickCob()
{
	bHasRipeCob = false;
	RegrowTimer = 0.f;
	Puller = nullptr;
	bGripped = false;
	Bend = 0;
	Tug = 0;
	bMoleBelow = false;
	SetGolden(false);
	RefreshCobVisual();
	ForceNetUpdate();
}

bool ACornStalkHarvestActor::StripUntilTomorrow()
{
	if (!HasAuthority() || !bHasRipeCob || bGripped)
	{
		return false;
	}
	PickCob();
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	StrippedOn = Island ? Island->CurrentDay : INDEX_NONE;
	return true;
}

// G-159: the pull, server ---------------------------------------------------------------------------------------------

ACornStalkHarvestActor* ACornStalkHarvestActor::BeforeHim(const ACH_Prisoner* Prisoner)
{
	if (!Prisoner || Prisoner->IsSeated())
	{
		return nullptr;
	}
	ERYUse Use;
	if (ACaveOddity::CarriedBy(Prisoner) ? !CornBasketOf(Prisoner) : ACaveOddity::FindHandsUse(Prisoner, Use))
	{
		return nullptr; // the key belongs to what he carries, or to the heavy find he can help with
	}
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(CornGrip), false, Prisoner);
	Params.AddIgnoredActor(CornBasketOf(Prisoner));
	FHitResult Hit;
	Prisoner->GetWorld()->LineTraceSingleByChannel(Hit, Eye, End, ECC_Visibility, Params);
	ACornStalkHarvestActor* Stalk = Cast<ACornStalkHarvestActor>(Hit.GetActor());
	return Stalk && Stalk->bHasRipeCob ? Stalk : nullptr;
}

bool ACornStalkHarvestActor::MayPick(const ACH_Prisoner* Prisoner, bool bTell) const
{
	if (!bHasRipeCob || !IsValid(Prisoner) || !Prisoner->GetStashComponent() || Prisoner->IsTased()
		|| FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > ArmReach)
	{
		return false;
	}
	const TCHAR* Why = nullptr;
	const ACaveOddity* Basket = CornBasketOf(Prisoner);
	const UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent();
	if (Basket && Basket->GetBasketRoom() <= 0)
	{
		Why = TEXT("Sepet dolu! Önce kota kutusunda boşalt.");
	}
	else if (Energy && !Energy->CanSwing())
	{
		Why = TEXT("Çok yoruldun. Biraz dinlen, sonra kopar.");
	}
	if (APC_PrisonerController* PC = Why && bTell ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Why), ENotifySeverity::Warning);
	}
	return !Why;
}

int32 ACornStalkHarvestActor::GetWorth() const
{
	return bGolden ? FMath::Max(1, FCornPullRow::Get().GoldWorth) : 1;
}

bool ACornStalkHarvestActor::Grip(ACH_Prisoner* Prisoner)
{
	// Who: the prisoner whose key it was, and nobody else's hand is on it. How far: BeforeHim traced from his eyes, MayPick measures the
	// arm. How often: one stalk at a time (UCOMP_PrisonerInteraction), and a cob comes off at most every PickSeconds.
	if (!HasAuthority() || bGripped || !Prisoner || Prisoner->IsGettingUp() || !MayPick(Prisoner, true))
	{
		return false;
	}
	Pull.Begin(Prisoner->IsLocallyControlled() ? 0.f : 0.05f);
	{
		// G-341: is there a mole at the other end? The golden one is his alone
		const ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld());
		const bool bChance = CornMoleForTest >= 0 ? CornMoleForTest > 0
			: Field && GetWorld()->GetTimeSeconds() >= Field->NextTugAt && FMath::FRand() < FCornPullRow::Get().MoleHolds;
		bMoleBelow = bChance && !bGolden && AFarmMole::MayCome(GetWorld(), Prisoner);
	}
	Tug = 0;
	GripLoad = Prisoner->GetCarriedActor();
	BendWait = SnapWait = 0.f;
	Bend = 0;
	bYanked = false;
	bGripped = true;
	Puller = Prisoner;
	OnRep_Puller();
	ForceNetUpdate();
	return true;
}

void ACornStalkHarvestActor::ServerPull(const ACH_Prisoner* From, uint8 HowFar)
{
	if (HasAuthority() && bGripped && From && From == Puller)
	{
		if (Tug)
		{
			// G-341: a count of half degrees that runs over at 256; the first word after the mole came up is still about the pull before
			if (TugWord >= 0)
			{
				MoleTug.Pull(FCornPullRow::Get(), 0.5f * static_cast<uint8>(HowFar - TugWord));
			}
			TugWord = HowFar;
			return;
		}
		Pull.Tug(HowFar / 255.f);
	}
}

void ACornStalkHarvestActor::ServerLetGo(const ACH_Prisoner* From)
{
	if (HasAuthority() && bGripped && From && From == Puller)
	{
		if (Tug)
		{
			LoseTug(Puller); // the mole does not let go
			return;
		}
		Pull.LetGo();
	}
}

void ACornStalkHarvestActor::Release()
{
	Puller = nullptr;
	bGripped = false;
	bYanked = false;
	bMoleBelow = false;
	Tug = 0;
	Bend = 0;
	OnRep_Puller();
	ForceNetUpdate();
}

void ACornStalkHarvestActor::TickPull(float DeltaTime)
{
	ACH_Prisoner* Who = Puller;
	if (!IsValid(Who) || !Who->GetController() || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated() || Who->GetCarriedActor() != GripLoad.Get()
		|| FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > ArmReach)
	{
		if (Tug)
		{
			LoseTug(IsValid(Who) ? Who : nullptr);
			return;
		}
		Release();
		return;
	}
	const FCornPullRow& Rules = FCornPullRow::Get();
	if (Tug)
	{
		TickTug(*Who, DeltaTime);
		return;
	}
	if (bMoleBelow && Pull.GetLean(Rules) >= Rules.MoleFrom)
	{
		BeginTug(*Who);
		return;
	}
	const ERYCobPull How = Pull.Step(Rules, DeltaTime);
	if (How == ERYCobPull::LetGo)
	{
		Release();
		return;
	}
	if (How == ERYCobPull::Holding)
	{
		BendWait -= DeltaTime;
		if (const uint8 Now = static_cast<uint8>(FMath::RoundToInt32(255.f * Pull.GetLean(Rules))); Now != Bend && BendWait <= 0.f)
		{
			Bend = Now;
			BendWait = CornWordEvery;
		}
		return;
	}
	if (!MayPick(Who, true))
	{
		Release(); // his strength went, or somebody filled the basket
		return;
	}
	bYanked = How == ERYCobPull::Yanked;
	IInteractableInterface::Execute_Interact(this, Who->GetController());
	if (bHasRipeCob && (SnapWait += DeltaTime) > 1.f)
	{
		Release(); // his last piece of work is only a moment ago: every frame tries again, but not for ever
	}
}

// G-341: a mole hangs on, server ---------------------------------------------------------------------------------------

bool ACornStalkHarvestActor::GripForTest(ACH_Prisoner* Prisoner, float HowFar)
{
	const bool bHeld = Grip(Prisoner);
	Pull.Tug(HowFar);
	return bHeld;
}

void ACornStalkHarvestActor::ForceMoleForTest(bool bForce, bool bMole)
{
	CornMoleForTest = bForce ? (bMole ? 1 : 0) : -1;
}

void ACornStalkHarvestActor::BeginTug(ACH_Prisoner& Who)
{
	const FCornPullRow& Rules = FCornPullRow::Get();
	bMoleBelow = false;
	TugMole = AFarmMole::HoldCob(*this, Who);
	if (!TugMole.IsValid())
	{
		return; // it comes off like any other
	}
	MoleTug.Begin(Rules, FMath::Rand(), Who.IsLocallyControlled() ? 0.f : 0.12f);
	TugWord = -1;
	BendWait = 0.f;
	Tug = static_cast<uint8>(MoleTug.GetBeat());
	if (ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld()))
	{
		Field->NextTugAt = GetWorld()->GetTimeSeconds() + Rules.MoleWait;
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who.GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("KÖSTEBEK alttan asıldı! O asılınca dur, soluklanınca çek.")), ENotifySeverity::Warning);
	}
	ForceNetUpdate();
}

void ACornStalkHarvestActor::ServerTickle(const ACH_Prisoner* Friend)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Tug || !Friend || Friend == Puller || Now - LastTickle < 1.0)
	{
		return;
	}
	LastTickle = Now;
	MoleTug.Shove(FCornPullRow::Get().FriendShove);
}

void ACornStalkHarvestActor::TickTug(ACH_Prisoner& Who, float DeltaTime)
{
	const ERYTugEnd End = MoleTug.Step(FCornPullRow::Get(), DeltaTime);
	if (End == ERYTugEnd::Won)
	{
		WinTug(Who);
		return;
	}
	if (End == ERYTugEnd::Lost)
	{
		LoseTug(&Who);
		return;
	}
	Tug = static_cast<uint8>(MoleTug.GetBeat());
	BendWait -= DeltaTime;
	if (const uint8 Now = static_cast<uint8>(FMath::RoundToInt32(255.f * MoleTug.GetRope())); Now != Bend && BendWait <= 0.f)
	{
		Bend = Now;
		BendWait = CornWordEvery;
	}
}

FInventoryItemData ACornStalkHarvestActor::MakeCorn(int32 Quantity) const
{
	FInventoryItemData Corn;
	Corn.ItemId = FName(TEXT("Hay"));
	Corn.DisplayName = FText::FromString(TEXT("Mısır"));
	Corn.Category = EItemCategory::LegalQuota;
	Corn.Quantity = Quantity;
	Corn.QuotaValue = 1;
	return Corn;
}

void ACornStalkHarvestActor::WinTug(ACH_Prisoner& Who)
{
	// The cob comes with the mole on it. What it took today comes up again, at the least a cob of its own
	const FCornPullRow& Rules = FCornPullRow::Get();
	ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld());
	TArray<FInventoryItemData> Loot = Field ? Field->TakeStolen(FMath::Max(0, Rules.SpitMost)) : TArray<FInventoryItemData>();
	Loot.Insert(MakeCorn(1 + FMath::Max(0, Rules.SpitLeast - Loot.Num())), 0);
	RYStats::Add(&Who, ERYStat::Corn, Loot[0].Quantity); // the rest was counted when it was picked
	AFarmMole* Mole = TugMole.Get();
	const FVector At = Mole ? Mole->GetActorLocation() : GetActorLocation();
	bYanked = true; // seen and heard; no guard minds
	PickCob();
	if (UCOMP_Stamina* Energy = Who.GetStaminaComponent())
	{
		Energy->TryExert(PickEnergy);
	}
	if (!Who.GetCarriedActor() && !Who.GetHeldFloppingFish() && ACaughtMole::PutInHands(Who, At, Loot))
	{
		if (Mole)
		{
			Mole->Destroy();
		}
		return;
	}
	// A basket in his hands: it brings everything up where it sits
	AFarmMole::SpitOut(Who, Loot);
	if (Mole)
	{
		Mole->ServerGoDizzy();
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who.GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("KÖSTEBEĞİ SÖKTÜN! Çıkardı: %s"), *ACaughtMole::TextOf(Loot))), ENotifySeverity::Success);
	}
}

void ACornStalkHarvestActor::LoseTug(ACH_Prisoner* Who)
{
	AFarmMole* Mole = TugMole.Get();
	bYanked = true;
	PickCob();
	if (Mole)
	{
		Mole->RunWithCob(Who, MakeCorn(1));
	}
	if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Köstebek koçanı kaptı! Kaçmadan yakala: [E]")), ENotifySeverity::Warning);
	}
}

void ACornStalkHarvestActor::OnRep_Puller()
{
	if (Puller && URYTactileFX::ShowsCosmetics(this))
	{
		bLeaning = true;
		URYTactileFX::SoundThrottled(this, LeanSound, 0.25f, nullptr, ERYProcSfx::Rustle, CobInteractSphere->GetComponentLocation(), 0.3f, 1.25f);
	}
	if (Puller && Puller != LocalPuller.Get() && Puller->IsLocallyControlled() && Puller->GetInteractionComponent())
	{
		Puller->GetInteractionComponent()->CobGripped(this); // the server found another stalk in his line than his own machine
	}
	RefreshTick();
}

// G-159: the pull, his own machine ------------------------------------------------------------------------------------

void ACornStalkHarvestActor::LocalGrip(ACH_Prisoner* Me)
{
	APlayerController* PC = Me ? Cast<APlayerController>(Me->GetController()) : nullptr;
	if (!PC || !PC->IsLocalController() || (Puller && Puller != Me) || !MayPick(Me, false))
	{
		return; // the server says why
	}
	LocalPuller = Me;
	LocalPull.Begin();
	bTugShown = false;
	ViewStart = ViewShown = PC->GetControlRotation();
	Dragged = FVector2D::ZeroVector;
	LocalFar = SendWait = 0.f;
	LocalWait = 1.5f;
	SentFar = 0;
	bServerSaysSo = false;
	bLeaning = true;
	AddTickPrerequisiteActor(PC); // the mouse has turned the view before this looks at it
	RefreshTick();
}

bool ACornStalkHarvestActor::LocalLetGo()
{
	if (LocalPuller.IsExplicitlyNull())
	{
		return false;
	}
	EndLocalPull(true);
	return true;
}

void ACornStalkHarvestActor::EndLocalPull(bool bTell)
{
	ACH_Prisoner* Me = LocalPuller.Get();
	LocalPuller.Reset();
	if (Me && Me->GetController())
	{
		RemoveTickPrerequisiteActor(Me->GetController());
	}
	if (bTell && Me && Me->GetController() && Me->GetInteractionComponent())
	{
		Me->GetInteractionComponent()->Server_CornLetGo();
	}
	RefreshTick();
}

void ACornStalkHarvestActor::TickLocalPull(float DeltaTime)
{
	ACH_Prisoner* Me = LocalPuller.Get();
	APlayerController* PC = Me ? Cast<APlayerController>(Me->GetController()) : nullptr;
	if (!bHasRipeCob)
	{
		if (PC && bServerSaysSo)
		{
			URYTactileFX::CameraKick(Me, FVector(bYanked ? -4.f : -1.2f, 0.f, 0.f), FRotator(bYanked ? -2.2f : -0.6f, 0.f, 0.f));
		}
		EndLocalPull(false);
		return;
	}
	bServerSaysSo |= Me && Puller == Me;
	LocalWait -= DeltaTime;
	// Whatever ends it, from the next frame on nothing holds the view: it is only ever turned back here
	if (!PC || PC->bShowMouseCursor || Me->IsTased() || Me->IsGettingUp() || Me->IsSeated()
		|| FVector::Dist(Me->GetActorLocation(), GetActorLocation()) > ArmReach + 30.f
		|| (bServerSaysSo ? Puller != Me : Puller || LocalWait <= 0.f))
	{
		EndLocalPull(true);
		return;
	}
	const FCornPullRow& Rules = FCornPullRow::Get();
	if (Tug)
	{
		TickLocalTug(*Me, *PC, DeltaTime);
		return;
	}
	if (LocalFar < 1.f)
	{
		const FRotator Now = PC->GetControlRotation();
		const float Up = static_cast<float>(FRotator::NormalizeAxis(Now.Pitch - ViewShown.Pitch));
		const float Side = static_cast<float>(FRotator::NormalizeAxis(Now.Yaw - ViewShown.Yaw));
		LocalFar = FMath::Min(1.f, LocalFar + FRYCobPull::Effort(Rules, Me->GetInvertMouseY() ? Up : -Up, Side));
		Dragged += FVector2D(Up, Side);
		const float Give = Rules.ViewGive / FMath::Max(1.f, Rules.PullDegrees);
		ViewShown = FRotator(FMath::ClampAngle(ViewStart.Pitch + FMath::Clamp(Dragged.X * Give, -Rules.ViewGive, Rules.ViewGive), -89.0, 89.0),
			ViewStart.Yaw + FMath::Clamp(Dragged.Y * Give, -Rules.ViewGive, Rules.ViewGive), ViewStart.Roll);
		PC->SetControlRotation(ViewShown);
		Me->FaceRotation(ViewShown, DeltaTime);
		LocalPull.Tug(LocalFar);

		SendWait -= DeltaTime;
		const uint8 Far = LocalFar >= 1.f ? 255 : static_cast<uint8>(FMath::Min(254, FMath::RoundToInt32(255.f * LocalFar)));
		if (Far != SentFar && (Far == 255 || SendWait <= 0.f) && Me->GetInteractionComponent())
		{
			SentFar = Far;
			SendWait = CornWordEvery;
			Me->GetInteractionComponent()->Server_CornPull(Far);
			if (LocalPuller.IsExplicitlyNull())
			{
				return;
			}
		}
	}
	LocalPull.Step(Rules, DeltaTime); // only for how far it leans: the server has the word
	ShowHand();
}

void ACornStalkHarvestActor::TickLocalTug(ACH_Prisoner& Me, APlayerController& PC, float DeltaTime)
{
	const FCornPullRow& Rules = FCornPullRow::Get();
	const bool bHeave = GetTug() == ERYTugBeat::Heave;
	if (!bTugShown)
	{
		bTugShown = true;
		TugDegrees = 0.f;
		SentFar = 1; // the count begins with a word of its own
		SendWait = 0.f;
		URYTactileFX::CameraKick(&Me, FVector(4.f, 0.f, -2.f), FRotator(-3.f, 0.f, 0.f));
	}
	const FRotator Now = PC.GetControlRotation();
	const float Up = static_cast<float>(FRotator::NormalizeAxis(Now.Pitch - ViewShown.Pitch));
	const float Side = static_cast<float>(FRotator::NormalizeAxis(Now.Yaw - ViewShown.Yaw));
	TugDegrees += Rules.PullDegrees * FRYCobPull::Effort(Rules, Me.GetInvertMouseY() ? Up : -Up, Side);
	// The view gives way to the hand and to the mole, and comes back by itself: the mouse may go on for ever
	Dragged = Dragged * FMath::Exp(-5.f * DeltaTime) + FVector2D(Up, Side);
	const float Give = 0.25f * Rules.ViewGive / FMath::Max(1.f, Rules.PullDegrees) * 4.f;
	const float Shake = bHeave ? 0.35f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 34.f) : 0.f;
	FVector2D To(FMath::Clamp(Dragged.X * Give, -Rules.ViewGive, Rules.ViewGive) + (bHeave ? -2.5f : 0.f) + Shake, FMath::Clamp(Dragged.Y * Give, -Rules.ViewGive, Rules.ViewGive));
	const FRotator Goal(FMath::ClampAngle(ViewStart.Pitch + To.X, -89.0, 89.0), ViewStart.Yaw + To.Y, ViewStart.Roll);
	ViewShown = FMath::RInterpTo(ViewShown, Goal, DeltaTime, 14.f);
	PC.SetControlRotation(ViewShown);
	Me.FaceRotation(ViewShown, DeltaTime);

	SendWait -= DeltaTime;
	const uint8 Count = static_cast<uint8>(FMath::FloorToInt32(2.f * TugDegrees) & 255);
	if (Count != SentFar && SendWait <= 0.f && Me.GetInteractionComponent())
	{
		SentFar = Count;
		SendWait = CornWordEvery;
		Me.GetInteractionComponent()->Server_CornPull(Count);
		if (LocalPuller.IsExplicitlyNull())
		{
			return;
		}
	}
	ShowHand();
}

void ACornStalkHarvestActor::ShowHand() const
{
	const ACH_Prisoner* Me = LocalPuller.Get();
	URYFirstPersonHands* Hands = Me ? Me->GetFirstPersonHands() : nullptr;
	if (!Hands || Me->GetCarriedActor())
	{
		return;
	}
	FVector Eye, End;
	Me->GetInteractionTrace(Eye, End);
	const FTransform View((End - Eye).Rotation(), Eye);
	// On the cob as far as the arm goes, and drawn in with it
	const FVector To = View.InverseTransformPosition(DroopingCobMesh->Bounds.Origin);
	const FVector At = To.GetSafeNormal(UE_SMALL_NUMBER, FVector::ForwardVector) * FMath::Clamp(To.Size(), 30.0, FMath::Lerp(62.0, 42.0, static_cast<double>(FMath::Clamp(Lean.Value, 0.f, 1.f))));
	const int32 Hand = Me->GetEquippedToolSlot() == 0 ? FRYHandRig::Right : FRYHandRig::Left;
	const FVector Palm(0.0, Hand == FRYHandRig::Right ? -1.0 : 1.0, 0.0);
	Hands->HoldSmall(Hand, ERYHandPose::Grip, FTransform(FRotationMatrix::MakeFromZX(FVector(0.25, 0.0, 0.97), Palm).ToQuat(), At));
}

// G-159: what everybody sees ------------------------------------------------------------------------------------------

void ACornStalkHarvestActor::TickLean(float DeltaTime)
{
	const FCornPullRow& Rules = FCornPullRow::Get();
	const ACH_Prisoner* Me = LocalPuller.Get();
	const ACH_Prisoner* By = !bHasRipeCob ? nullptr : Me ? Me : IsValid(Puller) ? Puller.Get() : nullptr;
	if (By)
	{
		if (const FVector To = (By->GetActorLocation() - GetActorLocation()).GetSafeNormal2D(); !To.IsNearlyZero())
		{
			LeanTo = To;
		}
		const float Goal = Tug ? GetRope() : FMath::Max(Bend / 255.f, Me ? LocalPull.GetLean(Rules) : 0.f);
		if (Goal - Lean.Value > 0.05f)
		{
			URYTactileFX::SoundThrottled(this, LeanSound, 0.3f, nullptr, Goal > 0.6f ? ERYProcSfx::Strain : ERYProcSfx::Rustle, CobInteractSphere->GetComponentLocation(),
				0.2f + 0.2f * Goal, 1.1f + 0.3f * Goal);
		}
		Lean.Update(Goal, DeltaTime, 6.f, 1.f);
	}
	else
	{
		Lean.Update(0.f, DeltaTime, 2.3f, 0.2f); // let go: it whips back and swings out
		if (FMath::Abs(Lean.Value) < 0.005f && FMath::Abs(Lean.Velocity) < 0.05f)
		{
			Lean.Snap(0.f);
			bLeaning = false;
			RefreshTick();
		}
	}
	// G-341: the mole has it by the foot: every heave takes the whole stalk down a little, and it trembles
	const float Down = By && Tug ? (GetTug() == ERYTugBeat::Heave ? 15.f + 2.f * FMath::Sin(static_cast<float>(GetWorld()->GetTimeSeconds()) * 34.f) : GetTug() == ERYTugBeat::Warn ? -3.f : 5.f) : 0.f;
	Sink.Update(Down, DeltaTime, 6.f, 0.6f);
	const FVector Axis = GetActorTransform().InverseTransformVectorNoScale(FVector::UpVector ^ LeanTo).GetSafeNormal();
	LeanTurn = FQuat(Axis, FMath::DegreesToRadians(Lean.Value * Rules.LeanDegrees));
	PlaceCob(0.f);
}

void ACornStalkHarvestActor::PlaceCob(float Sway)
{
	const FVector Deep(0.f, 0.f, bLeaning ? -Sink.Value : 0.f);
	StalkClusterMesh->SetRelativeLocationAndRotation(Deep, LeanTurn);
	const FVector Hangs = CornCobHangs + FVector(0.f, 0.f, IsGolden() ? CornGoldLift : 0.f);
	DroopingCobMesh->SetRelativeLocationAndRotation(Deep + LeanTurn.RotateVector(Hangs), LeanTurn * FQuat(FVector::ForwardVector, FMath::DegreesToRadians(Sway)));
}

void ACornStalkHarvestActor::SetGolden(bool bNow)
{
	if (HasAuthority() && bGolden != bNow)
	{
		bGolden = bNow;
		OnRep_Golden();
		ForceNetUpdate();
	}
}

void ACornStalkHarvestActor::OnRep_Golden()
{
	const bool bNow = IsGolden();
	CobInteractSphere->SetRelativeLocation(CornCobBall + FVector(0.f, 0.f, bNow ? CornGoldLift : 0.f));
	if (ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld()))
	{
		Field->NoteGold(this, bNow);
	}
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	PlaceCob(0.f);
	DroopingCobMesh->SetRelativeScale3D(FVector(bNow ? 1.3f : 1.f));
	// Both parts shine by themselves (no light): the corn's own material has nothing that glows. It does not know the wind either, ShowGold sways it
	const ACornStalkHarvestActor* Usual = GetClass()->GetDefaultObject<ACornStalkHarvestActor>();
	UMaterialInterface* Shine = bNow ? URYTactileFX::GlowMaterial() : nullptr;
	for (int32 Slot = 0; Slot < DroopingCobMesh->GetNumMaterials(); ++Slot)
	{
		UMaterialInstanceDynamic* Gold = Shine ? UMaterialInstanceDynamic::Create(Shine, this) : nullptr;
		if (Gold)
		{
			Gold->SetVectorParameterValue(TEXT("Color"), Slot == 0 ? FLinearColor(0.72f, 0.55f, 0.12f) : FLinearColor(1.f, 0.62f, 0.05f));
			Gold->SetScalarParameterValue(TEXT("Glow"), Slot == 0 ? 0.5f : 3.f);
		}
		DroopingCobMesh->SetMaterial(Slot, Gold ? Gold : Usual->DroopingCobMesh->GetMaterial(Slot));
	}
}

void ACornStalkHarvestActor::ShowGold()
{
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	const double Away = PC && PC->PlayerCameraManager ? FVector::Dist(PC->PlayerCameraManager->GetCameraLocation(), GetActorLocation()) : 0.0;
	if (Away > 4000.0)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	PlaceCob(7.f * static_cast<float>(FMath::Sin(Now * 2.2)));
	if (Now >= NextSparkle)
	{
		NextSparkle = Now + FMath::FRandRange(0.45, 0.8);
		FRYBurstParams Sparkle;
		Sparkle.Count = 3;
		Sparkle.Color = FLinearColor(1.f, 0.72f, 0.18f);
		Sparkle.Glow = 5.f;
		Sparkle.bSpheres = true;
		Sparkle.Speed = 55.f;
		Sparkle.ConeDegrees = 40.f;
		Sparkle.Gravity = -15.f; // they rise out of the corn
		Sparkle.Life = 1.2f;
		Sparkle.SizeCm = 3.f;
		URYTactileFX::Burst(this, DroopingCobMesh->GetComponentLocation() + FVector(0.f, 0.f, 25.f), FVector::UpVector, Sparkle);
	}
}

void ACornStalkHarvestActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !bHasRipeCob || !Interactor)
	{
		return;
	}

	// G-159: the harvest itself, once the cob is off its stalk. No key reaches it directly any more: TickPull has asked MayPick first,
	// which also says it if he may not
	const bool bWasGold = bGolden;
	const int32 Worth = GetWorth();

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent() || Prisoner->IsTased())
	{
		return;
	}
	if (FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > ArmReach)
	{
		return;
	}
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACaveOddity* Basket = ACaveOddity::CarriedBy(Prisoner);
	Basket = Basket && Basket->GetBasketFor() == FName(TEXT("Hay")) ? Basket : nullptr;
	const int32 Room = Basket ? Basket->GetBasketRoom() : MAX_int32;
	if (Room <= 0)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Sepet dolu! Önce kota kutusunda boşalt.")), ENotifySeverity::Warning);
		}
		return;
	}

	// G-145, how often: one press per PickSeconds, and only with the energy for it
	if (!Prisoner->GetInteractionComponent() || !Prisoner->GetInteractionComponent()->TakeWorkTurn(PickSeconds))
	{
		return;
	}
	if (UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent(); Energy && !Energy->TryExert(PickEnergy))
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Çok yoruldun. Biraz dinlen, sonra kopar.")), ENotifySeverity::Warning);
		}
		return;
	}

	// G-23: one [E] picks the cob; a picked cob is gone until it regrows
	PickCob();
	int32 Cobs = Worth;
	if (Basket)
	{
		// G-116: and with the basket everything his arms reach from here
		for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It && Cobs < Room; ++It)
		{
			if (It->bHasRipeCob && !It->bGripped && FVector::Dist(Prisoner->GetActorLocation(), It->GetActorLocation()) <= ArmReach)
			{
				Cobs += It->GetWorth();
				It->PickCob();
			}
		}
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();

	// F5-06 co-op (server): another prisoner picking these rows right now -> one more corn
	AController* Partner = nullptr;
	const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, Interactor, EWorkJobType::Farming, GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Farming), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Farming), &Partner);

	FInventoryItemData CornItem;
	CornItem.ItemId = FName(TEXT("Hay")); // Keeps existing Hay quota slot wired across GS_IslandState & QuotaDropoff!
	CornItem.DisplayName = FText::FromString(TEXT("Mısır"));
	CornItem.Category = EItemCategory::LegalQuota;
	// G-159: what is left of a golden cob when the basket is full lands at his feet (GiveGoods)
	CornItem.Quantity = FMath::Max(Cobs, FMath::Min(Room, Cobs + (bCoop ? FMath::Max(0, CoopExtraCorn) : 0)));
	CornItem.QuotaValue = 1;
	Stash->AddLegalItem(CornItem);
	LastHarvestYield = CornItem.Quantity;
	RYStats::Add(Prisoner, ERYStat::Corn, LastHarvestYield); // G-173

	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString((bWasGold ? FString(TEXT("Altın koçan! ")) : FString()) + FString::Printf(TEXT("+%d Olgun Mısır koparıldı!"), CornItem.Quantity)
			+ (bCoop ? URYWorkCoopSubsystem::CoopSuffix(CoopExtraCorn, Partner) : FString())), ENotifySeverity::Success);
	}

	// G-159: torn off, a guard hears it, and the moles feel it
	if (bYanked)
	{
		UCOMP_PrisonerWatch::MakeNoise(this, Prisoner, GetActorLocation(), ERYNoise::CornYank);
	}
	AFarmMole::TryAmbushPrisoner(GetWorld(), Prisoner, bYanked ? FCornPullRow::Get().MoleYank : FCornPullRow::Get().MoleQuiet);
}

FText ACornStalkHarvestActor::GetInteractPrompt_Implementation() const
{
	if (LocalPuller.IsValid())
	{
		if (Tug) // G-341
		{
			return FText::FromString(GetTug() == ERYTugBeat::Rest ? TEXT("Çek! Köstebek soluklanıyor") : TEXT("Dur, bırakma! Köstebek asılıyor"));
		}
		return FText::FromString(TEXT("Kendine çek"));
	}
	if (!bHasRipeCob || Puller)
	{
		return FText::GetEmpty();
	}
	return FText::FromString(bGolden ? TEXT("[E] Tut ve çek: Altın koçan") : TEXT("[E] Tut ve çek: Mısır"));
}

// ============================================================================
// AContrabandWeedPickup (4 Ground Contraband Strains Hidden Between Corn)
// ============================================================================

AContrabandWeedPickup::AContrabandWeedPickup()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	RootComp = CreateDefaultSubobject<USceneComponent>(TEXT("RootComp"));
	SetRootComponent(RootComp);

	WeedMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WeedMesh"));
	WeedMesh->SetupAttachment(RootComp);
	WeedMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	InteractSphere = CreateDefaultSubobject<USphereComponent>(TEXT("InteractSphere"));
	InteractSphere->SetupAttachment(RootComp);
	InteractSphere->InitSphereRadius(68.f);
	InteractSphere->SetRelativeLocation(FVector(0.f, 0.f, 28.f));
	InteractSphere->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractSphere->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	// G-06: the strain models load with the class; the weed ticks only while it regrows (server)
	PrimaryActorTick.bStartWithTickEnabled = false;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> GreenFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Green.SM_Farm_Weed_Green"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> PurpleFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Purple.SM_Farm_Weed_Purple"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> GoldFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_Weed_Gold.SM_Farm_Weed_Gold"));
	StrainMeshes[(uint8)EWeedStrainType::GreenBud] = GreenFinder.Object;
	StrainMeshes[(uint8)EWeedStrainType::PurpleBud] = PurpleFinder.Object;
	StrainMeshes[(uint8)EWeedStrainType::GoldenBud] = GoldFinder.Object;
}

void AContrabandWeedPickup::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AContrabandWeedPickup, StrainType);
	DOREPLIFETIME(AContrabandWeedPickup, bIsHarvested);
}

void AContrabandWeedPickup::BeginPlay()
{
	Super::BeginPlay();
	RefreshWeedVisual();
}

void AContrabandWeedPickup::OnRep_WeedState()
{
	RefreshWeedVisual();
}

void AContrabandWeedPickup::RefreshWeedVisual()
{
	if (WeedMesh)
	{
		const uint8 Strain = FMath::Min<uint8>((uint8)StrainType, 2);
		const float TargetHeight = StrainType == EWeedStrainType::GoldenBud ? 60.f : StrainType == EWeedStrainType::PurpleBud ? 56.f : 50.f;
		// G-06: the model changes only when the strain does
		if (Strain != AppliedStrain && StrainMeshes[Strain])
		{
			ApplyNormalizedPlantMesh(WeedMesh, StrainMeshes[Strain], TargetHeight);
			AppliedStrain = Strain;
		}
		WeedMesh->SetVisibility(!bIsHarvested, true);
	}
	if (InteractSphere)
	{
		InteractSphere->SetCollisionEnabled(!bIsHarvested ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	}
	SetActorTickEnabled(HasAuthority() && bIsHarvested);
}

FInventoryItemData AContrabandWeedPickup::MakeWeedItemData(EWeedStrainType Strain)
{
	FInventoryItemData Item;
	Item.Category = EItemCategory::Contraband;
	Item.Quantity = 1;
	Item.QuotaValue = 1;

	switch (Strain)
	{
	case EWeedStrainType::GreenBud:
		Item.ItemId = FName(TEXT("Weed_Green"));
		Item.DisplayName = FText::FromString(TEXT("Şifalı Bitki"));
		break;
	case EWeedStrainType::PurpleBud:
		Item.ItemId = FName(TEXT("Weed_Purple"));
		Item.DisplayName = FText::FromString(TEXT("Adaçayı"));
		break;
	case EWeedStrainType::GoldenBud:
		Item.ItemId = FName(TEXT("Weed_Gold"));
		Item.DisplayName = FText::FromString(TEXT("Tütün"));
		break;
	}
	Item.BaseValue = FRYTrade::GetPrice(FRYTrade::BlackMarket, Item); // G-172: DT_TradeGoods
	return Item;
}

EWeedStrainType AContrabandWeedPickup::GetStrainFor(float Roll)
{
	const FRYEconomyRow& Economy = FRYEconomyRow::Get();
	return Roll < Economy.WeedGoldShare ? EWeedStrainType::GoldenBud
		: Roll < Economy.WeedGoldShare + Economy.WeedPurpleShare ? EWeedStrainType::PurpleBud
		: EWeedStrainType::GreenBud;
}

void AContrabandWeedPickup::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (HasAuthority() && bIsHarvested)
	{
		RespawnTimer += DeltaTime;
		if (RespawnTimer >= FRYEconomyRow::Get().WeedRegrowSeconds)
		{
			RespawnTimer = 0.f;
			StrainType = GetStrainFor(FMath::FRand());
			bIsHarvested = false;
			RefreshWeedVisual();
		}
	}
}

void AContrabandWeedPickup::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || bIsHarvested || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner)
	{
		return;
	}
	if (FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > 300.f)
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash)
	{
		return;
	}

	const FInventoryItemData WeedItem = MakeWeedItemData(StrainType);
	bIsHarvested = true;
	RespawnTimer = 0.f;
	RefreshWeedVisual();

	// F4-10: Route contraband weed harvest through the server-authoritative guard/stash choice prompt.
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->OfferContrabandFind(WeedItem, this);
	}
	else
	{
		Stash->AddContrabandItem(WeedItem);
	}

	// 32% chance a Thief Mole pops up right at your feet to steal your stash!
	AFarmMole::TryAmbushPrisoner(GetWorld(), Prisoner, 0.32f);
}

FText AContrabandWeedPickup::GetInteractPrompt_Implementation() const
{
	if (bIsHarvested)
	{
		return FText::GetEmpty();
	}
	const FInventoryItemData Info = MakeWeedItemData(StrainType);
	return FText::FromString(FString::Printf(TEXT("[E] Topla: %s (kaçak ~$%d)"), *Info.DisplayName.ToString(), Info.BaseValue));
}

// ============================================================================
// ADenseCornfieldManager (Single-Draw-Call ~70m x 70m Dense Corn Maze!)
// ============================================================================

ADenseCornfieldManager::ADenseCornfieldManager()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	// G-06: ticks on every machine with a screen, to tell the corn material where the players walk
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork;

	// G-252: along the inside of SM_Farm_OrganicFence, which cuts the corner by the cliffs; the whole of it is corn
	FieldOutline = {
		FVector2D(-2290.0f, 2490.0f), FVector2D(-2290.0f, 710.0f), FVector2D(-2110.0f, 690.0f), FVector2D(-1905.0f, 270.0f), FVector2D(-1715.0f, -125.0f),
		FVector2D(-1520.0f, -320.0f), FVector2D(-1130.0f, -710.0f), FVector2D(-745.0f, -900.0f), FVector2D(-540.0f, -1100.0f), FVector2D(245.0f, -1500.0f),
		FVector2D(455.0f, -1690.0f), FVector2D(1230.0f, -1890.0f), FVector2D(1625.0f, -2095.0f), FVector2D(2290.0f, -2290.0f), FVector2D(2290.0f, 2490.0f)
	};
	static ConstructorHelpers::FObjectFinder<UMaterialParameterCollection> ParamsFinder(TEXT("/Game/Art/MapOverhaul/Farm/MPC_Farm.MPC_Farm"));
	FarmParams = ParamsFinder.Object;

	FieldRoot = CreateDefaultSubobject<USceneComponent>(TEXT("FieldRoot"));
	SetRootComponent(FieldRoot);

	DenseCornISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("DenseCornISM"));
	DenseCornISM->SetupAttachment(FieldRoot);
	DenseCornISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DenseCornISM->SetCastShadow(false);
	DenseCornISM->SetBoundsScale(1.3f);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StalkFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_DenseCornCluster.SM_Farm_DenseCornCluster"));
	if (StalkFinder.Succeeded())
	{
		DenseCornISM->SetStaticMesh(StalkFinder.Object);
	}

	// G-15: the moles' dirt trail: one pooled draw call, cosmetic, filled at BeginPlay on machines with a screen
	MoleTrailISM = CreateDefaultSubobject<UInstancedStaticMeshComponent>(TEXT("MoleTrailISM"));
	MoleTrailISM->SetupAttachment(FieldRoot);
	MoleTrailISM->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	MoleTrailISM->SetCastShadow(false);
	MoleTrailISM->SetGenerateOverlapEvents(false);
	MoleTrailISM->SetMobility(EComponentMobility::Movable);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MoundFinder(TEXT("/Game/Art/MapOverhaul/Farm/Mole/SM_FarmMole_Trail.SM_FarmMole_Trail"));
	if (MoundFinder.Succeeded())
	{
		MoleTrailISM->SetStaticMesh(MoundFinder.Object);
	}
}

void ADenseCornfieldManager::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADenseCornfieldManager, FieldSeed);
}

void ADenseCornfieldManager::BeginPlay()
{
	Super::BeginPlay();
	DenseCornISM->SetBoundsScale(CornBoundsScale);
	// G-06/G-15: ticks on every machine with a screen (the corn material's places, the moles' trail)
	SetActorTickEnabled(GetNetMode() != NM_DedicatedServer);

	if (GetNetMode() != NM_DedicatedServer && MoleTrailISM)
	{
		const int32 N = FMath::Clamp(TrailMoundPool, 4, 256);
		TrailMounds.SetNum(N);
		TArray<FTransform> Hidden;
		Hidden.Init(FTransform(FRotator::ZeroRotator, GetActorLocation() - FVector(0.f, 0.f, 100000.f), FVector(0.001f)), N);
		MoleTrailISM->ClearInstances();
		MoleTrailISM->AddInstances(Hidden, false, true);
	}

	if (HasAuthority())
	{
		// Fresh randomized layout every match so players truly explore instead of memorizing spots!
		FieldSeed = FMath::RandRange(10000, 9999999);
		BuildCornfieldInstances();
		SpawnInteractiveFieldActorsServer();
		NextGold = GetWorld()->GetTimeSeconds() + FMath::FRandRange(FCornPullRow::Get().GoldWaitMin, FCornPullRow::Get().GoldWaitMax);
		GetWorldTimerManager().SetTimer(GoldTimer, this, &ADenseCornfieldManager::StepGold, 1.f, true); // G-159: a dedicated server does not tick this
	}
	else if (bSeedReceived && !bBuiltInstances)
	{
		// G-06: only with the server's seed; the map's default seed gave the client another field than the server's
		BuildCornfieldInstances();
	}
}

void ADenseCornfieldManager::OnRep_FieldSeed()
{
	bSeedReceived = true;
	if (!bBuiltInstances)
	{
		BuildCornfieldInstances();
	}
}

bool ADenseCornfieldManager::IsInsideField(float WorldX, float WorldY) const
{
	const FVector Center = GetActorLocation();
	const FVector2D P(WorldX - Center.X, WorldY - Center.Y);
	if (FMath::Abs(P.X) >= HalfExtentX || FMath::Abs(P.Y) >= HalfExtentY)
	{
		return false;
	}
	bool bInside = FieldOutline.Num() < 3;
	for (int32 i = 0, j = FieldOutline.Num() - 1; i < FieldOutline.Num() && FieldOutline.Num() >= 3; j = i++)
	{
		const FVector2D& A = FieldOutline[i];
		const FVector2D& B = FieldOutline[j];
		if ((A.Y > P.Y) != (B.Y > P.Y) && P.X < (B.X - A.X) * (P.Y - A.Y) / (B.Y - A.Y) + A.X)
		{
			bInside = !bInside;
		}
	}
	return bInside;
}

bool ADenseCornfieldManager::IsInsideAvoidZone(float WorldX, float WorldY) const
{
	for (const FFarmAvoidZone& A : AvoidZones)
	{
		if (FMath::Square(WorldX - A.Center.X) + FMath::Square(WorldY - A.Center.Y) < FMath::Square(A.Radius))
		{
			return true;
		}
	}
	// G-362: round the place of the corn cart
	const FRYCornCartRules& Cart = FRYCornCartRules::Get();
	return !Cart.Park.IsZero() && FMath::Square(WorldX - Cart.Park.X) + FMath::Square(WorldY - Cart.Park.Y) < FMath::Square(Cart.ParkClear);
}

ADenseCornfieldManager* ADenseCornfieldManager::Find(const UWorld* World)
{
	if (!World)
	{
		return nullptr;
	}
	for (TActorIterator<ADenseCornfieldManager> It(const_cast<UWorld*>(World)); It; ++It)
	{
		return *It;
	}
	return nullptr;
}

void ADenseCornfieldManager::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UWorld* World = GetWorld();
	UpdateTrailMounds();
	if (ACornStalkHarvestActor* Gold = GoldCob.Get())
	{
		Gold->ShowGold(); // G-159
	}
	UMaterialParameterCollectionInstance* Params = (World && FarmParams) ? World->GetParameterCollectionInstance(FarmParams) : nullptr;
	if (!Params)
	{
		return;
	}
	UpdateMoleParams(Params);
	// G-06: every prisoner this machine knows (all of them, the field actor is always relevant) parts the corn
	int32 Slot = 0;
	for (TActorIterator<ACH_Prisoner> It(World); It && Slot < MaxPushers; ++It)
	{
		const FVector P = It->GetActorLocation();
		Params->SetVectorParameterValue(*FString::Printf(TEXT("Player%d"), Slot), FLinearColor(P.X, P.Y, P.Z, 1.f));
		ShakeFor(*It);
		++Slot;
	}
	// G-362: so does the corn cart, as far as there is room: its mouth and the middle of it
	if (const ACornCart* Cart = CartHere.IsValid() ? CartHere.Get() : (CartHere = ACornCart::Find(World)).Get())
	{
		for (const FVector& P : { Cart->GetMouth(), Cart->GetActorLocation() })
		{
			if (Slot < MaxPushers)
			{
				Params->SetVectorParameterValue(*FString::Printf(TEXT("Player%d"), Slot++), FLinearColor(P.X, P.Y, P.Z + 90.f, 1.f));
			}
		}
	}
	for (; Slot < MaxPushers; ++Slot)
	{
		Params->SetVectorParameterValue(*FString::Printf(TEXT("Player%d"), Slot), FLinearColor(0.f, 0.f, -100000.f, 0.f));
	}
	Params->SetScalarParameterValue(TEXT("FarmTime"), World->GetTimeSeconds());
}

bool ADenseCornfieldManager::IsSeeThrough(const AActor* Actor)
{
	return Actor && (Actor->IsA<ACornStalkHarvestActor>() || Actor->IsA<AContrabandWeedPickup>());
}

void ADenseCornfieldManager::ShakeFor(const ACH_Prisoner* Prisoner)
{
	// Walking through the corn has no sound of its own (G-351): the same rustle again and again was a nuisance
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector P = Prisoner->GetActorLocation();
	if (Now >= NextShake && !Prisoner->IsLocallyControlled() && !Prisoner->IsSeated() && Prisoner->GetVelocity().Size2D() > FWatchRulesRow::Get().HideSpeed // the pace that gives him away to the guards too
		&& IsInsideField(P.X, P.Y) && !IsInsideAvoidZone(P.X, P.Y))
	{
		NextShake = Now + 0.6;
		NotifyHarvestPulse(P); // the others see the corn shake where he runs; round his own eyes it would only be in the way
	}
}

void ADenseCornfieldManager::NoteGold(ACornStalkHarvestActor* Cob, bool bNow)
{
	if (bNow)
	{
		GoldCob = Cob;
	}
	else if (GoldCob == Cob)
	{
		GoldCob = nullptr;
		NextGold = GetWorld()->GetTimeSeconds() + FMath::FRandRange(FCornPullRow::Get().GoldWaitMin, FCornPullRow::Get().GoldWaitMax);
	}
}

void ADenseCornfieldManager::StepGold()
{
	const FCornPullRow& Rules = FCornPullRow::Get();
	const double Now = GetWorld()->GetTimeSeconds();
	const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
	const bool bDay = !Island || Island->CurrentPhase == EDayPhase::Day;
	if (ACornStalkHarvestActor* Cob = GoldCob.Get())
	{
		if (!Cob->GetPuller() && (!bDay || Now >= GoldUntil))
		{
			Cob->SetGolden(false); // not out of somebody's hand
		}
		return;
	}
	if (!bDay)
	{
		NextGold = FMath::Max(NextGold, Now + Rules.GoldWaitMin);
	}
	if (Now < NextGold)
	{
		return;
	}
	TArray<ACornStalkHarvestActor*> Free;
	for (TActorIterator<ACornStalkHarvestActor> It(GetWorld()); It; ++It)
	{
		bool bFree = It->bHasRipeCob && !It->GetPuller();
		for (TActorIterator<ACH_Prisoner> Who(GetWorld()); Who && bFree; ++Who)
		{
			bFree = FVector::Dist2D(Who->GetActorLocation(), It->GetActorLocation()) > Rules.GoldClear;
		}
		if (bFree)
		{
			Free.Add(*It);
		}
	}
	if (Free.Num() == 0)
	{
		return;
	}
	GoldUntil = Now + Rules.GoldStays;
	Free[FMath::RandHelper(Free.Num())]->SetGolden(true);
	for (TActorIterator<ACH_Prisoner> Who(GetWorld()); Who; ++Who)
	{
		const FVector P = Who->GetActorLocation();
		if (APC_PrisonerController* PC = IsInsideField(P.X, P.Y) ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tarlada altın bir koçan parlıyor!")), ENotifySeverity::Info);
		}
	}
}

void ADenseCornfieldManager::UpdateMoleParams(UMaterialParameterCollectionInstance* Params)
{
	// G-15: the live moles (and their last 3 places) part and rustle the corn like the prisoners do
	int32 Slot = 0;
	for (int32 Pass = 0; Pass < 2; ++Pass)
	for (TActorIterator<AFarmMole> It(GetWorld()); It && Slot < MaxMolePushers; ++It)
	{
		const AFarmMole* Mole = *It;
		const float W = Mole->GetPartStrength();
		if (W <= 0.f || Mole->IsLive() != (Pass == 0))
		{
			continue;
		}
		const FVector P = Mole->GetVisualLocation();
		Params->SetVectorParameterValue(*FString::Printf(TEXT("Mole%d"), Slot), FLinearColor(P.X, P.Y, P.Z, W));
		FVector4f Wake[3];
		Mole->GetWakePoints(Wake);
		for (int32 i = 0; i < 3; ++i)
		{
			Params->SetVectorParameterValue(*FString::Printf(TEXT("MoleTrail%d"), Slot * 3 + i), FLinearColor(Wake[i].X, Wake[i].Y, Wake[i].Z, Wake[i].W * W));
		}
		++Slot;
	}
	for (; Slot < MaxMolePushers; ++Slot)
	{
		Params->SetVectorParameterValue(*FString::Printf(TEXT("Mole%d"), Slot), FLinearColor(0.f, 0.f, -100000.f, 0.f));
		for (int32 i = 0; i < 3; ++i)
		{
			Params->SetVectorParameterValue(*FString::Printf(TEXT("MoleTrail%d"), Slot * 3 + i), FLinearColor(0.f, 0.f, -100000.f, 0.f));
		}
	}
}

void ADenseCornfieldManager::AddMoleTrailMound(const FVector& Location, float Yaw)
{
	if (TrailMounds.Num() == 0 || !GetWorld())
	{
		return;
	}
	FTrailMound& M = TrailMounds[NextTrailMound];
	M.Loc = Location;
	M.Yaw = Yaw + FMath::FRandRange(-25.f, 25.f);
	M.Born = GetWorld()->GetTimeSeconds();
	M.Size = FMath::FRandRange(0.85f, 1.15f);
	NextTrailMound = (NextTrailMound + 1) % TrailMounds.Num();
	++TrailMoundsMade;
	bTrailDirty = true;
}

float ADenseCornfieldManager::TrailMoundScale(int32 Index, float Now) const
{
	const float Age = Now - TrailMounds[Index].Born;
	const float Life = FMath::Max(0.5f, TrailMoundLifeSeconds);
	if (Age < 0.f || Age >= Life)
	{
		return 0.f;
	}
	// pops up in 0.15 s, stays until half its life, then sinks away
	const float Grow = FMath::Lerp(0.05f, 1.f, FMath::Clamp(Age / 0.15f, 0.f, 1.f));
	const float Fade = 1.f - FMath::Clamp((Age - Life * 0.5f) / (Life * 0.5f), 0.f, 1.f);
	return Grow * Fade;
}

void ADenseCornfieldManager::UpdateTrailMounds()
{
	if (!MoleTrailISM || TrailMounds.Num() == 0 || !GetWorld() || MoleTrailISM->GetInstanceCount() != TrailMounds.Num())
	{
		return;
	}
	const float Now = GetWorld()->GetTimeSeconds();
	bool bAnyLive = false;
	for (int32 i = 0; i < TrailMounds.Num() && !bAnyLive; ++i)
	{
		bAnyLive = TrailMoundScale(i, Now) > 0.f;
	}
	if (!bAnyLive && !bTrailDirty)
	{
		return; // nothing showing: no instance update at all
	}
	TArray<FTransform> Xf;
	Xf.SetNumUninitialized(TrailMounds.Num());
	for (int32 i = 0; i < TrailMounds.Num(); ++i)
	{
		const FTrailMound& M = TrailMounds[i];
		const float S = TrailMoundScale(i, Now);
		if (S <= 0.f)
		{
			Xf[i] = FTransform(FRotator::ZeroRotator, GetActorLocation() - FVector(0.f, 0.f, 100000.f), FVector(0.001f));
			continue;
		}
		// a low heap of clods (G-81); it sinks as it fades
		const FVector Scale(0.52f * M.Size, 0.40f * M.Size, 0.55f * M.Size * S);
		Xf[i] = FTransform(FRotator(0.f, M.Yaw, 0.f), M.Loc + FVector(0.f, 0.f, -(1.f - S) * 5.f), FVector(Scale.X * (0.6f + 0.4f * S), Scale.Y * (0.6f + 0.4f * S), Scale.Z));
	}
	MoleTrailISM->BatchUpdateInstancesTransforms(0, Xf, true, true, true);
	bTrailDirty = bAnyLive;
}

int32 ADenseCornfieldManager::GetLiveTrailMoundCount() const
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	int32 N = 0;
	for (int32 i = 0; i < TrailMounds.Num(); ++i)
	{
		N += TrailMoundScale(i, Now) > 0.f ? 1 : 0;
	}
	return N;
}

TArray<float> ADenseCornfieldManager::GetTrailMoundScales() const
{
	const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
	TArray<float> Out;
	for (int32 i = 0; i < TrailMounds.Num(); ++i)
	{
		const float S = TrailMoundScale(i, Now);
		if (S > 0.f)
		{
			Out.Add(S);
		}
	}
	return Out;
}

void ADenseCornfieldManager::NotifyHarvestPulse(const FVector& Location)
{
	UWorld* World = GetWorld();
	if (UMaterialParameterCollectionInstance* Params = (World && FarmParams) ? World->GetParameterCollectionInstance(FarmParams) : nullptr)
	{
		Params->SetVectorParameterValue(TEXT("HarvestPulse"), FLinearColor(Location.X, Location.Y, Location.Z, World->GetTimeSeconds()));
	}
}

bool ADenseCornfieldManager::SampleGroundZ(float WorldX, float WorldY, float& OutZ) const
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return false;
	}
	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.bTraceComplex = true;
	Params.AddIgnoredActor(this);
	const FVector Start(WorldX, WorldY, 2600.f);
	const FVector End(WorldX, WorldY, -400.f);
	// G-06: only the ground and other static things: a prisoner, a mole or a stalk standing there must not lift a
	// cluster into the air, nor make the client's field differ from the server's
	if (World->LineTraceSingleByObjectType(Hit, Start, End, FCollisionObjectQueryParams(ECC_WorldStatic), Params))
	{
		// Keep corn strictly on the dry SW farm plateau (avoid ocean/steep cliff edges!)
		// G-252: and never on top of a rock that leans over the fence
		const UStaticMeshComponent* On = Cast<UStaticMeshComponent>(Hit.GetComponent());
		const bool bRock = On && On->GetStaticMesh() && On->GetStaticMesh()->GetName().Contains(TEXT("Rock"));
		if (!bRock && Hit.ImpactPoint.Z >= 240.f && Hit.ImpactNormal.Z >= 0.72f)
		{
			OutZ = Hit.ImpactPoint.Z;
			return true;
		}
	}
	return false;
}

void ADenseCornfieldManager::BuildCornfieldInstances()
{
	if (!DenseCornISM || bBuiltInstances)
	{
		return;
	}
	bBuiltInstances = true;
	DenseCornISM->ClearInstances();

	const FVector Center = GetActorLocation();
	const float MinX = Center.X - HalfExtentX;
	const float MaxX = Center.X + HalfExtentX;
	const float MinY = Center.Y - HalfExtentY;
	const float MaxY = Center.Y + HalfExtentY;
	const float Step = FMath::Max(90.f, StalkSpacing);

	FRandomStream Rng(FieldSeed);
	for (float GX = MinX; GX <= MaxX; GX += Step)
	{
		for (float GY = MinY; GY <= MaxY; GY += Step)
		{
			const float PX = GX + Rng.FRandRange(-Step * 0.28f, Step * 0.28f);
			const float PY = GY + Rng.FRandRange(-Step * 0.28f, Step * 0.28f);
			if (!IsInsideField(PX, PY) || IsInsideAvoidZone(PX, PY))
			{
				continue;
			}
			float GroundZ = 0.f;
			if (!SampleGroundZ(PX, PY, GroundZ))
			{
				continue;
			}

			const FVector WorldPos(PX, PY, GroundZ - 4.f);
			const FRotator WorldRot(0.f, Rng.FRandRange(0.f, 360.f), 0.f);
			const float ScXY = Rng.FRandRange(1.12f, 1.42f);
			const float ScZ = Rng.FRandRange(CornHeightScaleMin, FMath::Max(CornHeightScaleMin, CornHeightScaleMax));
			const FTransform WorldTf(WorldRot, WorldPos, FVector(ScXY, ScXY, ScZ));
			DenseCornISM->AddInstance(WorldTf, true);
		}
	}
}

void ADenseCornfieldManager::SpawnInteractiveFieldActorsServer()
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	ACornCart::Make(this); // G-362
	const FVector Center = GetActorLocation();
	FRandomStream Rng(FieldSeed + 31337);
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	// 1) Spawn ~85 interactive Ripe Corn Stalks (with drooping golden cobs for Mısır Kotası) scattered across the entire field!
	int32 SpawnedCorn = 0;
	for (int32 Attempt = 0; Attempt < RipeCornCount * 4 && SpawnedCorn < RipeCornCount; ++Attempt)
	{
		const float PX = Center.X + Rng.FRandRange(-HalfExtentX * 0.94f, HalfExtentX * 0.94f);
		const float PY = Center.Y + Rng.FRandRange(-HalfExtentY * 0.94f, HalfExtentY * 0.94f);
		if (!IsInsideField(PX, PY) || IsInsideAvoidZone(PX, PY))
		{
			continue;
		}
		float GroundZ = 0.f;
		if (!SampleGroundZ(PX, PY, GroundZ))
		{
			continue;
		}
		if (ACornStalkHarvestActor* Stalk = GetWorld()->SpawnActor<ACornStalkHarvestActor>(
			ACornStalkHarvestActor::StaticClass(),
			FVector(PX, PY, GroundZ - 4.f),
			FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f),
			Params))
		{
			Stalk->bHasRipeCob = true;
			++SpawnedCorn;
		}
	}

	// 2) The hidden contraband plants of three strains, anywhere in the ENTIRE 70m x 70m field (G-172: how many is in DT_Economy)
	const int32 Weeds = FRYEconomyRow::Get().WeedPlants;
	int32 SpawnedWeeds = 0;
	for (int32 Attempt = 0; Attempt < Weeds * 5 && SpawnedWeeds < Weeds; ++Attempt)
	{
		const float PX = Center.X + Rng.FRandRange(-HalfExtentX * 0.94f, HalfExtentX * 0.94f);
		const float PY = Center.Y + Rng.FRandRange(-HalfExtentY * 0.94f, HalfExtentY * 0.94f);
		if (!IsInsideField(PX, PY) || IsInsideAvoidZone(PX, PY))
		{
			continue;
		}
		float GroundZ = 0.f;
		if (!SampleGroundZ(PX, PY, GroundZ))
		{
			continue;
		}
		if (AContrabandWeedPickup* Weed = GetWorld()->SpawnActor<AContrabandWeedPickup>(
			AContrabandWeedPickup::StaticClass(),
			FVector(PX, PY, GroundZ - 1.f),
			FRotator(0.f, Rng.FRandRange(0.f, 360.f), 0.f),
			Params))
		{
			Weed->StrainType = AContrabandWeedPickup::GetStrainFor(Rng.FRand());
			Weed->bIsHarvested = false;
			++SpawnedWeeds;
		}
	}
}

// G-341: what the moles got away with --------------------------------------------------------------------------------

void ADenseCornfieldManager::NoteStolen(const FInventoryItemData& Item)
{
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	const int32 Today = GS ? GS->CurrentDay : 0;
	if (HoardDay != Today)
	{
		HoardDay = Today; // what was left of yesterday is eaten
		Hoard.Reset();
	}
	if (Hoard.Num() < 12)
	{
		Hoard.Add(Item);
	}
}

TArray<FInventoryItemData> ADenseCornfieldManager::TakeStolen(int32 Most)
{
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	TArray<FInventoryItemData> Out;
	if (GS && GS->CurrentDay == HoardDay)
	{
		while (Hoard.Num() > 0 && Out.Num() < Most)
		{
			Out.Add(Hoard.Pop());
		}
	}
	return Out;
}
