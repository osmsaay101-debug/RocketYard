#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "Player/COMP_PrisonerTools.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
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
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UI/TaskScreen/RYTaskMole.h"
#include "Engine/Engine.h"

// ============================================================================
// AHarvestBundlePickup
// ============================================================================

AHarvestBundlePickup::AHarvestBundlePickup()
{
	bReplicates = true;
	SetReplicateMovement(true);
	PrimaryActorTick.bCanEverTick = true;

	PickupSphere = CreateDefaultSubobject<USphereComponent>(TEXT("PickupSphere"));
	PickupSphere->InitSphereRadius(95.f);
	PickupSphere->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	PickupSphere->SetGenerateOverlapEvents(true);
	RootComponent = PickupSphere;

	BundleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BundleMesh"));
	BundleMesh->SetupAttachment(PickupSphere);
	BundleMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	BundleMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	BundleMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylFinder.Succeeded())
	{
		BundleMesh->SetStaticMesh(CylFinder.Object);
		BundleMesh->SetRelativeRotation(FRotator(90.f, 0.f, 0.f));
		BundleMesh->SetRelativeScale3D(FVector(0.42f, 0.42f, 0.72f));
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> HayMatFinder(TEXT("/Game/Art/WorkZones/Materials/M_Work_HayStraw.M_Work_HayStraw"));
	if (HayMatFinder.Succeeded())
	{
		BundleMesh->SetMaterial(0, HayMatFinder.Object);
	}
	else
	{
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> CornGoldFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_CornGold.M_Farm_CornGold"));
		if (CornGoldFinder.Succeeded())
		{
			BundleMesh->SetMaterial(0, CornGoldFinder.Object);
		}
	}
}

void AHarvestBundlePickup::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHarvestBundlePickup, bUseCustomDroppedItem);
	DOREPLIFETIME(AHarvestBundlePickup, CustomDroppedItem);
}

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

void AHarvestBundlePickup::ConfigureCustomItem(const FInventoryItemData& InItem)
{
	CustomDroppedItem = InItem;
	CustomDroppedItem.Quantity = FMath::Max(1, CustomDroppedItem.Quantity);
	bUseCustomDroppedItem = true;

	if (BundleMesh)
	{
		const FString IdStr = CustomDroppedItem.ItemId.ToString();
		const TCHAR* MeshPath = ResolveWeedMeshPathFromId(IdStr);
		if (UStaticMesh* LoadedMesh = LoadObject<UStaticMesh>(nullptr, MeshPath))
		{
			BundleMesh->SetRelativeRotation(FRotator::ZeroRotator);
			ApplyNormalizedPlantMesh(BundleMesh, LoadedMesh, 44.f);
		}
	}
}

void AHarvestBundlePickup::BeginPlay()
{
	Super::BeginPlay();
	GroundZ = GetActorLocation().Z;

	if (HasAuthority() && PickupSphere)
	{
		PickupSphere->OnComponentBeginOverlap.AddDynamic(this, &AHarvestBundlePickup::OnPickupOverlap);
	}
	SetLifeSpan(120.f);
}

void AHarvestBundlePickup::LaunchPopVelocity(const FVector& InVel)
{
	PopVel = InVel;
	bIsPopping = true;
}

void AHarvestBundlePickup::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (HasAuthority() && bIsPopping)
	{
		PopVel.Z -= 980.f * DeltaTime;
		FVector Loc = GetActorLocation() + PopVel * DeltaTime;
		if (Loc.Z <= GroundZ)
		{
			Loc.Z = GroundZ;
			bIsPopping = false;
			PopVel = FVector::ZeroVector;
		}
		SetActorLocation(Loc);
	}
}

void AHarvestBundlePickup::OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (!HasAuthority() || bCollected)
	{
		return;
	}
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor))
	{
		CollectByPrisoner(Prisoner);
	}
}

void AHarvestBundlePickup::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || bCollected || !Interactor)
	{
		return;
	}
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn()))
	{
		CollectByPrisoner(Prisoner);
	}
}

FText AHarvestBundlePickup::GetInteractPrompt_Implementation() const
{
	if (bUseCustomDroppedItem)
	{
		const FString Label = CustomDroppedItem.DisplayName.IsEmpty()
			? CustomDroppedItem.ItemId.ToString()
			: CustomDroppedItem.DisplayName.ToString();
		return FText::FromString(FString::Printf(TEXT("[E] Calinan Esyayi Geri Al (%s)"), *Label));
	}
	return FText::FromString(TEXT("[E] Misiri Al (+1 Misir)"));
}

void AHarvestBundlePickup::CollectByPrisoner(ACH_Prisoner* Prisoner)
{
	if (!Prisoner || bCollected)
	{
		return;
	}
	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!Stash)
	{
		return;
	}

	bCollected = true;

	if (bUseCustomDroppedItem)
	{
		if (CustomDroppedItem.Category == EItemCategory::Contraband)
		{
			Stash->AddContrabandItem(CustomDroppedItem);
		}
		else
		{
			Stash->AddLegalItem(CustomDroppedItem);
		}

		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			const FString Label = CustomDroppedItem.DisplayName.IsEmpty()
				? CustomDroppedItem.ItemId.ToString()
				: CustomDroppedItem.DisplayName.ToString();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Geri alindi: %s!"), *Label)), ENotifySeverity::Success);
		}
		Destroy();
		return;
	}

	FInventoryItemData CornItem;
	CornItem.ItemId = FName(TEXT("Hay"));
	CornItem.DisplayName = FText::FromString(TEXT("Misir"));
	CornItem.Category = EItemCategory::LegalQuota;
	CornItem.Quantity = FMath::Max(1, HayAmount);
	CornItem.QuotaValue = 1;
	Stash->AddLegalItem(CornItem);

	int32 TotalLegal = 0;
	for (const FInventoryItemData& Entry : Stash->LegalBasket)
	{
		TotalLegal += FMath::Max(1, Entry.Quantity);
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d Misir toplandi! (Sepet: %d)"), CornItem.Quantity, TotalLegal)), ENotifySeverity::Success);
	}

	Destroy();
}

// ============================================================================
// AFarmMole (G-22: the station of the 2D whack screen; the world mole pops up and down for everybody)
// ============================================================================

namespace
{
	const FLinearColor MoleFurColor(0.20f, 0.13f, 0.09f, 1.f);
	const FLinearColor MoleNoseColor(0.95f, 0.45f, 0.52f, 1.f);
	const FLinearColor MoleSoilColor(0.30f, 0.21f, 0.13f, 1.f);

	/** A session that ends this soon was refused by the player's machine (another window was open) */
	constexpr float MoleRefusedSeconds = 0.6f;
	/** No mound this near the victim's feet (cm) */
	constexpr float MoleFeetClearance = 60.f;

	static_assert(AFarmMole::MaxStolenItems == RYMole::MaxItems, "the task screen has as many slots as the mole takes things");

	FString MoleItemLabel(const FInventoryItemData& Item)
	{
		return Item.DisplayName.IsEmpty() ? Item.ItemId.ToString() : Item.DisplayName.ToString();
	}

	bool IsMoleWeed(const FInventoryItemData& Item)
	{
		const FString IdStr = Item.ItemId.ToString();
		return IdStr.Contains(TEXT("Weed")) || IdStr.Contains(TEXT("Herb"));
	}

	/** What a mole takes first: the most valuable weed of the secret stash, else corn (ItemId "Hay") of the basket */
	int32 FindMoleLoot(const UCOMP_PrisonerStash& Stash, bool& bOutSecret)
	{
		bOutSecret = true;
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
		if (Best != INDEX_NONE)
		{
			return Best;
		}
		bOutSecret = false;
		for (int32 i = 0; i < Stash.LegalBasket.Num(); ++i)
		{
			if (Stash.LegalBasket[i].ItemId == FName(TEXT("Hay")))
			{
				return i;
			}
		}
		return INDEX_NONE;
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
	DirtMoundMesh = MakePart(TEXT("DirtMoundMesh"), BodyRoot, FVector(0.f, 0.f, 2.f), FVector(0.95f, 0.95f, 0.3f));
	MoleBodyMesh = MakePart(TEXT("MoleBodyMesh"), BodyRoot, FVector(-6.f, 0.f, 14.f), FVector(0.62f, 0.46f, 0.34f));
	MoleHeadMesh = MakePart(TEXT("MoleHeadMesh"), BodyRoot, FVector(24.f, 0.f, 20.f), FVector(0.36f, 0.34f, 0.32f));
	MoleNoseMesh = MakePart(TEXT("MoleNoseMesh"), MoleHeadMesh, FVector(46.f, 0.f, 4.f), FVector(0.28f, 0.34f, 0.24f));
	CarriedLootMesh = MakePart(TEXT("CarriedLootMesh"), BodyRoot, LootRestLoc, FVector(0.75f));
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
		DirtMoundMesh->SetStaticMesh(SphereFinder.Object);
		MoleBodyMesh->SetStaticMesh(SphereFinder.Object);
		MoleHeadMesh->SetStaticMesh(SphereFinder.Object);
		MoleNoseMesh->SetStaticMesh(SphereFinder.Object);
		LootBeaconMesh->SetStaticMesh(SphereFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilMatFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_SoilFurrow.M_Farm_SoilFurrow"));
	if (SoilMatFinder.Succeeded())
	{
		DirtMoundMesh->SetMaterial(0, SoilMatFinder.Object);
	}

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
	DOREPLIFETIME(AFarmMole, ItemsWon);
	DOREPLIFETIME(AFarmMole, bHasStolenLoot);
	DOREPLIFETIME(AFarmMole, StolenItem);
	DOREPLIFETIME(AFarmMole, MoleState);
	DOREPLIFETIME(AFarmMole, StateStartServerTime);
	DOREPLIFETIME(AFarmMole, StateDuration);
	DOREPLIFETIME(AFarmMole, StateSeq);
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

bool AFarmMole::LocalPlaysHere() const
{
	const APlayerController* PC = GEngine ? GEngine->GetFirstLocalPlayerController(GetWorld()) : nullptr;
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC);
	return Tactile && Tactile->IsWorkingAt(this);
}

void AFarmMole::BeginPlay()
{
	Super::BeginPlay();

	if (URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Paint(MoleBodyMesh, MoleFurColor);
		URYTactileFX::Paint(MoleHeadMesh, MoleFurColor * 1.15f);
		URYTactileFX::Paint(MoleNoseMesh, MoleNoseColor);
	}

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
		AmbushLoc = HomeLoc = GetActorLocation();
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
}

void AFarmMole::OnRep_StolenLoot()
{
	RefreshCarriedLootVisual();
}

void AFarmMole::OnRep_MoleState()
{
	// a change after BeginPlay is a live one; a late joiner's first look comes through BeginPlay instead
	if (HasActorBegunPlay())
	{
		OnStateEnteredLocal(true);
	}
}

void AFarmMole::OnRep_ItemsWon()
{
	if (HasActorBegunPlay())
	{
		PlayItemWon();
	}
}

void AFarmMole::PlayItemWon()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	// the thing flies out of its mouth (in the colour of what it was showing)
	const FVector Loc = GetVisualLocation() + FVector(0.f, 0.f, 60.f);
	FRYBurstParams Loot = FRYBurstParams::Chips(ShownLootColor, 10);
	Loot.Speed = 420.f;
	URYTactileFX::Burst(this, Loc, FVector::UpVector, Loot);
	URYTactileFX::Flash(this, Loc, ShownLootColor, 2500.f, 320.f, 0.18f);
}

void AFarmMole::Multicast_ShovelMiss_Implementation()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const FVector Loc = GetVisualLocation() + FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f).Vector() * 45.f;
	if (!LocalPlaysHere())
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, 0.9f, 0.8f);
	}
	URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Chips(MoleSoilColor, 6), DustNiagara);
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
		// G-15: big, so it reads from far
		ApplyNormalizedPlantMesh(CarriedLootMesh, Mesh, 62.f, FVector(-12.f, 0.f, 30.f));
		CarriedLootMesh->SetRelativeRotation(FRotator::ZeroRotator);
		LootRestLoc = CarriedLootMesh->GetRelativeLocation();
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
		bool bSecret = false;
		const int32 Index = FindMoleLoot(*Stash, bSecret);
		if (Index == INDEX_NONE)
		{
			break;
		}
		TArray<FInventoryItemData>& From = bSecret ? Stash->SecretStash : Stash->LegalBasket;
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
		StolenFromSecret.Add(bSecret);
		StolenGivenBack.Add(false);
	}

	const float Now = GetServerNow();
	NextTryTime = Now + AmbushSeconds;
	GiveUpTime = NextTryTime + BusyWaitSeconds;
	ServerSettleAt(GetActorLocation());
	ServerShowNextLoot();
	EnterPeek();

	if (StolenItems.Num() > 0)
	{
		TellVictim(FString::Printf(TEXT("KOSTEBEK [%s] caldi! Kuregi kap, deligine kacmadan vur!"), *ServerLootText(false, TEXT(""))), ENotifySeverity::Warning);
	}
}

AFarmMole* AFarmMole::TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance)
{
	if (!World || !Victim || !Victim->HasAuthority())
	{
		return nullptr;
	}
	if (Chance <= 0.f || FMath::FRand() >= Chance)
	{
		return nullptr;
	}

	// At most 2 live thief moles at once (one that is diving in does not count), and one per prisoner: one screen each
	int32 ActiveMoles = 0;
	for (TActorIterator<AFarmMole> It(World); It; ++It)
	{
		if (It->IsLive())
		{
			++ActiveMoles;
			if (It->VictimPrisoner.Get() == Victim)
			{
				return nullptr;
			}
		}
	}
	if (ActiveMoles >= ADenseCornfieldManager::MaxMolePushers)
	{
		return nullptr;
	}

	// Only ambush if the prisoner actually has something harvested to steal!
	const UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	bool bSecret = false;
	if (!Stash || FindMoleLoot(*Stash, bSecret) == INDEX_NONE)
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

AFarmMole* AFarmMole::Debug_ForceAmbush(ACH_Prisoner* Victim)
{
	return Victim ? TryAmbushPrisoner(Victim->GetWorld(), Victim, 2.f) : nullptr;
}

bool AFarmMole::IsVictim(const APC_PrisonerController* PC) const
{
	const ACH_Prisoner* Victim = VictimPrisoner.Get();
	return PC && Victim && Victim->GetController() == PC;
}

void AFarmMole::TellVictim(const FString& Message, ENotifySeverity Severity) const
{
	const ACH_Prisoner* Victim = VictimPrisoner.Get();
	if (APC_PrisonerController* PC = Victim ? Cast<APC_PrisonerController>(Victim->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
	}
}

FString AFarmMole::ServerLootText(bool bWonBack, const TCHAR* Sign) const
{
	TArray<FString> Labels;
	TArray<int32> Counts;
	for (int32 i = 0; i < StolenItems.Num(); ++i)
	{
		if (StolenGivenBack[i] != bWonBack)
		{
			continue;
		}
		const FString Label = MoleItemLabel(StolenItems[i]);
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
		Out += FString::Printf(TEXT("%s%s%d %s"), i > 0 ? TEXT(", ") : TEXT(""), Sign, Counts[i], *Labels[i]);
	}
	return Out;
}

void AFarmMole::ServerShowNextLoot()
{
	const int32 Next = StolenGivenBack.Find(false);
	bHasStolenLoot = Next != INDEX_NONE;
	if (bHasStolenLoot)
	{
		StolenItem = StolenItems[Next];
	}
	RefreshCarriedLootVisual();
}

// ---------------------------------------------------------------------------- server: up and down

void AFarmMole::EnterState(EFarmMoleState NewState, float Duration)
{
	MoleState = NewState;
	StateStartServerTime = GetServerNow();
	StateDuration = Duration;
	++StateSeq;
	ForceNetUpdate();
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
	HomeLoc = Spot;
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

void AFarmMole::ServerTickMole()
{
	const float Elapsed = GetStateElapsed();
	const bool bOver = Elapsed >= StateDuration;

	switch (MoleState)
	{
	case EFarmMoleState::Sneaking:
		SetActorLocation(FMath::Lerp(DashFrom, DashTo, FMath::Clamp(Elapsed / FMath::Max(0.05f, StateDuration), 0.f, 1.f)));
		if (bOver && Phase != EPhase::Leaving)
		{
			EnterPeek();
		}
		break;
	case EFarmMoleState::Peeking:
	case EFarmMoleState::Dazed:
		if (bOver && Phase != EPhase::Leaving)
		{
			if (Mounds.Num() > 1)
			{
				MoundIndex = (MoundIndex + FMath::RandRange(1, Mounds.Num() - 1)) % Mounds.Num();
			}
			DashFrom = GetActorLocation();
			DashTo = Mounds.IsValidIndex(MoundIndex) ? Mounds[MoundIndex] : HomeLoc;
			const FVector Way = (DashTo - DashFrom).GetSafeNormal2D();
			if (!Way.IsNearlyZero())
			{
				SetActorRotation(FRotator(0.f, Way.Rotation().Yaw, 0.f));
			}
			EnterState(EFarmMoleState::Sneaking, FMath::Max(0.3f, (float)FVector::Dist2D(DashFrom, DashTo) / FMath::Max(50.f, SprintSpeed)));
		}
		break;
	case EFarmMoleState::Burrowing:
		if (bOver)
		{
			EnterState(EFarmMoleState::Gone, DiveSeconds);
			SetLifeSpan(DiveSeconds + 0.8f);
		}
		break;
	default:
		break;
	}

	switch (Phase)
	{
	case EPhase::Waiting:
		if (GetServerNow() >= NextTryTime)
		{
			ServerTryBegin();
		}
		break;
	case EPhase::Playing:
	{
		// the session always tells when it ends; this only catches a victim whose pawn went away without a word
		const URYTactileComponent* Tactile = URYTactileComponent::FindFor(VictimPrisoner.Get());
		if (!Tactile || !Tactile->IsWorkingAt(this))
		{
			ServerLeave();
		}
		break;
	}
	case EPhase::Leaving:
		// a last blow is seen to the end, then it digs: long and loud with loot, quick without
		if (IsLive() && MoleState != EFarmMoleState::Burrowing && (MoleState != EFarmMoleState::Dazed || bOver))
		{
			EnterState(EFarmMoleState::Burrowing, bHasStolenLoot ? FMath::FRandRange(BurrowSecondsMin, FMath::Max(BurrowSecondsMin, BurrowSecondsMax)) : 1.f);
		}
		break;
	}
}

// ---------------------------------------------------------------------------- server: the victim's task screen

FVector AFarmMole::TactileAnchor() const
{
	return HasAuthority() ? HomeLoc : GetActorLocation();
}

void AFarmMole::ServerTryBegin()
{
	const float Now = GetServerNow();
	ACH_Prisoner* Victim = VictimPrisoner.Get();
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Victim);
	const UCOMP_PrisonerStash* Stash = Victim ? Victim->GetStashComponent() : nullptr;
	if (StolenItems.Num() == 0 || !Tactile || !Stash || !Victim->GetController() || Stash->bIsInSolitaryCell || Now >= GiveUpTime
		|| FVector::Dist2D(Victim->GetActorLocation(), AmbushLoc) > GiveUpDistance)
	{
		ServerLeave();
		return;
	}
	const UCOMP_PrisonerTools* Tools = Victim->GetToolsComponent();
	if (Victim->IsTased() || Tactile->GetActiveStation() || (Tools && Tools->IsHarvesting()))
	{
		NextTryTime = Now + 0.3f; // busy: it goes on teasing for a while
		return;
	}
	if (FVector::Dist(Victim->GetActorLocation(), HomeLoc) > FollowDistance)
	{
		// the victim walked on: it comes up beside them again and is seen for a moment before the screen opens
		NextTryTime = Now + 0.35f;
		const FVector At = Victim->GetActorLocation() + Victim->GetActorForwardVector().GetSafeNormal2D() * 100.f;
		const ADenseCornfieldManager* Field = GetField();
		float Z = 0.f;
		if (Field && Field->SampleGroundZ(At.X, At.Y, Z) && FMath::Abs(Z - Victim->GetActorLocation().Z) < 200.f)
		{
			SetActorLocation(FVector(At.X, At.Y, Z));
			ServerSettleAt(GetActorLocation());
			EnterPeek();
		}
		return;
	}
	// set before the call: on the host a refusal comes back from inside it
	Phase = EPhase::Playing;
	PlayStartTime = Now;
	if (!Tactile->ServerBeginSession(this) && Phase == EPhase::Playing)
	{
		Phase = EPhase::Waiting;
		NextTryTime = Now + 0.5f;
	}
}

void AFarmMole::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	// RYMole::EParam
	Out = { static_cast<float>(StolenItems.Num()), PlaySeconds };
	for (const FInventoryItemData& Item : StolenItems)
	{
		Out.Add(static_cast<float>(IsMoleWeed(Item) ? RYMole::Pouch : RYMole::Cob));
	}
}

void AFarmMole::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || Phase != EPhase::Playing || !IsVictim(PC))
	{
		return;
	}
	if (Event.Id == RYMole::EvHit)
	{
		EnterState(EFarmMoleState::Dazed, DazedSeconds);
	}
	else if (Event.Id == RYMole::EvMiss)
	{
		Multicast_ShovelMiss();
	}
	else if (Event.Id == RYMole::EvWon)
	{
		// given back at once, each thing once: what is won stays won if the player leaves early
		const int32 Index = static_cast<int32>(Event.A);
		UCOMP_PrisonerStash* Stash = VictimPrisoner->GetStashComponent();
		if (!Stash || !StolenItems.IsValidIndex(Index) || StolenGivenBack[Index])
		{
			return;
		}
		StolenGivenBack[Index] = true;
		if (StolenFromSecret[Index])
		{
			Stash->AddContrabandItem(StolenItems[Index]);
		}
		else
		{
			Stash->AddLegalItem(StolenItems[Index]);
		}
		++ItemsWon;
		PlayItemWon(); // the host gets no OnRep
		ServerShowNextLoot();
		ForceNetUpdate();
	}
}

void AFarmMole::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	if (!HasAuthority() || Phase != EPhase::Playing || !IsVictim(PC))
	{
		return;
	}
	OutReward = ItemsWon > 0 ? ServerLootText(true, TEXT("+")) : ServerLootText(false, TEXT("-"));
	ServerLeave();
}

void AFarmMole::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (!HasAuthority() || Phase != EPhase::Playing)
	{
		return; // finished: the mole is leaving already
	}
	const float Now = GetServerNow();
	const float Ping = PC && PC->PlayerState ? PC->PlayerState->GetPingInMilliseconds() * 0.001f : 0.f;
	if (Reason == ERYTactileEndReason::Cancelled && ItemsWon == 0 && Now - PlayStartTime < MoleRefusedSeconds + Ping)
	{
		// faster than a hand: another window was open on the victim's machine (the find's choice...), so wait a little
		Phase = EPhase::Waiting;
		NextTryTime = Now + 1.f;
		return;
	}
	ServerLeave();
}

void AFarmMole::ServerLeave()
{
	if (Phase == EPhase::Leaving)
	{
		return;
	}
	Phase = EPhase::Leaving;
	if (bHasStolenLoot)
	{
		TellVictim(FString::Printf(TEXT("Kostebek deligine daldi! Caldigi [%s] gitti."), *ServerLootText(false, TEXT(""))), ENotifySeverity::Warning);
	}
	else if (ItemsWon > 0)
	{
		TellVictim(FString::Printf(TEXT("KOSTEBEGI VURDUN! Geri aldin: [%s]"), *ServerLootText(true, TEXT(""))), ENotifySeverity::Success);
	}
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
	const bool bQuiet = LocalPlaysHere();
	switch (MoleState)
	{
	case EFarmMoleState::Peeking:
		if (!bQuiet)
		{
			URYTactileFX::Sound(this, PopSound, ERYProcSfx::Squeak, Loc + FVector(0.f, 0.f, 40.f), bFirst ? 1.1f : 1.f, bFirst ? 1.f : 1.15f);
		}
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
		if (!bQuiet)
		{
			URYTactileFX::Sound(this, WhackSound, ERYProcSfx::Thud, Loc, 1.3f);
			URYTactileFX::Sound(this, SqueakSound, ERYProcSfx::Squeak, Loc + FVector(0.f, 0.f, 30.f), 1.f, 0.75f);
		}
		URYTactileFX::Burst(this, Loc + FVector(0.f, 0.f, 25.f), Up, FRYBurstParams::Dust(MoleSoilColor, 14), WhackNiagara);
		URYTactileFX::Burst(this, Loc + FVector(0.f, 0.f, 25.f), Up, FRYBurstParams::Chips(MoleFurColor, 8));
		URYTactileFX::Flash(this, Loc + FVector(0.f, 0.f, 50.f), FLinearColor(1.f, 0.8f, 0.5f), 2500.f, 320.f, 0.14f);
		UpSpring.Kick(-9.f);
		SquashSpring.Kick(16.f);
		break;
	case EFarmMoleState::Burrowing:
	{
		URYTactileFX::Sound(this, DigSound, ERYProcSfx::Thud, Loc, 1.7f, 0.7f);
		FRYBurstParams P = FRYBurstParams::Chips(MoleSoilColor, 14);
		P.Speed = 600.f;
		P.ConeDegrees = 30.f;
		URYTactileFX::Burst(this, Loc, Up, P, DigFountainNiagara);
		break;
	}
	case EFarmMoleState::Gone:
		URYTactileFX::Sound(this, DigSound, ERYProcSfx::Thud, Loc, 1.4f, 0.6f);
		URYTactileFX::Burst(this, Loc, Up, FRYBurstParams::Dust(MoleSoilColor, 16), DustNiagara);
		break;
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

	// ------------------------------------------------ the pose of the state
	const float E = GetStateElapsed();
	float UpWanted = 0.f, HeadPitch = 0.f, HeadYaw = 0.f, HeadRoll = 0.f, HeadBob = 0.f;
	float LootBob = 0.f, Glow = 3.f, LightLm = 140.f, Mound = 1.f, BeaconScale = 0.15f, Sink = 0.f;
	switch (MoleState)
	{
	case EFarmMoleState::Peeking:
		UpWanted = 1.f;
		HeadYaw = FMath::Sin(E * 5.5f) * 50.f;
		HeadPitch = 14.f;
		HeadBob = FMath::Sin(AnimTime * 7.f) * 1.5f;
		LootBob = FMath::Sin(AnimTime * 4.f) * 4.f;
		Glow = 7.f + 2.5f * FMath::Sin(AnimTime * 10.f);
		LightLm = 420.f;
		BeaconScale = 0.26f;
		break;
	case EFarmMoleState::Sneaking:
		// only its back ploughs through the soil
		UpWanted = 0.12f;
		HeadBob = FMath::Sin(AnimTime * 20.f) * 3.f;
		LightLm = 60.f;
		BeaconScale = 0.08f;
		break;
	case EFarmMoleState::Dazed:
		UpWanted = 0.7f;
		HeadRoll = FMath::Sin(E * 13.f) * 24.f * FMath::Clamp(1.f - E / FMath::Max(0.1f, StateDuration), 0.f, 1.f);
		HeadYaw = FMath::Cos(E * 13.f) * 18.f;
		Glow = 5.f;
		LightLm = 280.f;
		BeaconScale = 0.2f;
		break;
	case EFarmMoleState::Burrowing:
	{
		const float Dig = FMath::Abs(FMath::Sin(AnimTime * 13.f));
		UpWanted = 0.3f;
		HeadBob = Dig * 14.f;
		HeadPitch = -30.f * Dig;
		LootBob = FMath::Sin(AnimTime * 22.f) * 3.f;
		Mound = 1.f + 0.7f * FMath::Clamp(E / FMath::Max(0.1f, StateDuration), 0.f, 1.f);
		Glow = 5.f + 2.f * FMath::Sin(AnimTime * 14.f);
		LightLm = 280.f;
		break;
	}
	case EFarmMoleState::Gone:
	{
		const float A = FMath::Clamp(E / FMath::Max(0.1f, DiveSeconds), 0.f, 1.f);
		Sink = A;
		Mound = 1.7f * (1.f - A); // the hole closes
		Glow = 5.f * (1.f - A);
		LightLm = 280.f * (1.f - A);
		break;
	}
	}
	const float UpNow = UpSpring.Update(UpWanted, DeltaTime, 3.6f, 0.45f);
	const float Squash = FMath::Clamp(SquashSpring.Update(0.f, DeltaTime, 4.5f, 0.35f), -0.4f, 0.6f);
	const float HeadZ = FMath::Lerp(-26.f, 64.f, UpNow) - 60.f * Sink + HeadBob;
	const float BodyZ = FMath::Lerp(-4.f, 34.f, UpNow) - 50.f * Sink;
	const float LootUp = FMath::Lerp(-110.f, 62.f, UpNow) - 110.f * Sink + LootBob;

	if (MoleBodyMesh)
	{
		MoleBodyMesh->SetRelativeLocation(FVector(-6.f, 0.f, BodyZ * (1.f - 0.5f * Squash)));
		MoleBodyMesh->SetRelativeScale3D(FVector(0.62f * (1.f + 0.5f * Squash), 0.46f * (1.f + 0.5f * Squash), 0.34f * (1.f - Squash)));
	}
	if (MoleHeadMesh)
	{
		MoleHeadMesh->SetRelativeLocationAndRotation(FVector(24.f, 0.f, HeadZ * (1.f - 0.5f * Squash)), FRotator(HeadPitch, HeadYaw, HeadRoll));
		MoleHeadMesh->SetRelativeScale3D(FVector(0.36f * (1.f + 0.6f * Squash), 0.34f * (1.f + 0.6f * Squash), 0.32f * (1.f - Squash)));
	}
	if (DirtMoundMesh)
	{
		DirtMoundMesh->SetVisibility(Mound > 0.02f);
		DirtMoundMesh->SetRelativeScale3D(FVector(0.95f, 0.95f, 0.3f) * FMath::Max(Mound, 0.01f));
	}
	if (bHasStolenLoot)
	{
		if (CarriedLootMesh)
		{
			CarriedLootMesh->SetRelativeLocation(LootRestLoc + FVector(0.f, 0.f, LootUp));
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
	const bool bQuiet = LocalPlaysHere();

	if (IsLive())
	{
		SqueakTimer -= DeltaTime;
		if (SqueakTimer <= 0.f)
		{
			SqueakTimer = FMath::FRandRange(1.5f, 2.5f);
			if (!bQuiet)
			{
				URYTactileFX::Sound(this, SqueakSound, ERYProcSfx::Squeak, SmoothLoc + FVector(0.f, 0.f, 30.f), 0.95f, FMath::FRandRange(0.95f, 1.3f));
			}
		}
	}

	if (MoleState == EFarmMoleState::Sneaking)
	{
		RustleTimer -= DeltaTime;
		if (RustleTimer <= 0.f)
		{
			RustleTimer = FMath::FRandRange(0.38f, 0.55f);
			if (!bQuiet)
			{
				URYTactileFX::Sound(this, RustleSound, ERYProcSfx::Rustle, SmoothLoc, 0.8f, FMath::FRandRange(0.85f, 1.15f));
			}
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
// AFarmCropPlot (G-15: scenery - always ready, no hoe work, no watering, no tick)
// ============================================================================

AFarmCropPlot::AFarmCropPlot()
{
	bReplicates = true;
	// G-15: nothing changes on a plot any more: no tick, and it sleeps on the network after the first send
	PrimaryActorTick.bCanEverTick = false;
	NetDormancy = DORM_Initial;

	PlotRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PlotRoot"));
	SetRootComponent(PlotRoot);

	// G-15: no collision at all - a swing, the [E] trace or a mole hunt passes through the plot
	HitBox = CreateDefaultSubobject<UBoxComponent>(TEXT("HitBox"));
	HitBox->SetupAttachment(PlotRoot);
	HitBox->InitBoxExtent(FVector(75.f, 75.f, 65.f));
	HitBox->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
	HitBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	HitBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	HitBox->SetGenerateOverlapEvents(false);

	SoilMoundMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("SoilMoundMesh"));
	SoilMoundMesh->SetupAttachment(PlotRoot);
	SoilMoundMesh->SetRelativeLocation(FVector(0.f, 0.f, 2.f));
	SoilMoundMesh->SetRelativeScale3D(FVector(1.35f, 1.35f, 0.16f));
	SoilMoundMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	CropMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CropMesh"));
	CropMesh->SetupAttachment(PlotRoot);
	CropMesh->SetRelativeLocation(FVector(0.f, 0.f, 6.f));
	CropMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylFinder.Succeeded())
	{
		SoilMoundMesh->SetStaticMesh(CylFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilMatFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_SoilFurrow.M_Farm_SoilFurrow"));
	if (SoilMatFinder.Succeeded())
	{
		SoilMoundMesh->SetMaterial(0, SoilMatFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CropDefaultFinder(TEXT("/Game/Art/MapOverhaul/Farm/SM_Farm_PumpkinPatch.SM_Farm_PumpkinPatch"));
	if (CropDefaultFinder.Succeeded())
	{
		CropMesh->SetStaticMesh(CropDefaultFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> HoeSfx(TEXT("/Game/Audio/Environment/SC_Farm_Hoe.SC_Farm_Hoe"));
	if (HoeSfx.Succeeded()) { HoeSound = HoeSfx.Object; }
}

void AFarmCropPlot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFarmCropPlot, PlotState);
	DOREPLIFETIME(AFarmCropPlot, RemainingHits);
	DOREPLIFETIME(AFarmCropPlot, bIsWatered);
	DOREPLIFETIME(AFarmCropPlot, GrowthStartServerTime);
	DOREPLIFETIME(AFarmCropPlot, ReadyStartServerTime);
}

float AFarmCropPlot::GetServerNow() const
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

float AFarmCropPlot::GetEffectiveGrowthDuration() const
{
	return FMath::Max(1.f, GrowthDurationSeconds);
}

float AFarmCropPlot::GetCurrentGrowthAlpha() const
{
	return 1.f; // G-15: always grown
}

void AFarmCropPlot::Interact_Implementation(AController* Interactor)
{
	// G-15: no watering any more
}

FText AFarmCropPlot::GetInteractPrompt_Implementation() const
{
	return FText::GetEmpty();
}

void AFarmCropPlot::BeginPlay()
{
	Super::BeginPlay();

	PlotState = EFarmPlotState::ReadyToHarvest;
	RemainingHits = HitsToHarvest;
	SavedCropScale = CropMesh ? CropMesh->GetRelativeScale3D() : FVector::OneVector;
	RefreshVisualState();
}

void AFarmCropPlot::OnRep_PlotState()
{
	RefreshVisualState();
}

void AFarmCropPlot::RefreshVisualState()
{
	if (CropMesh)
	{
		CropMesh->SetVisibility(true);
		CropMesh->SetRelativeScale3D(SavedCropScale);
	}
}

void AFarmCropPlot::Multicast_OnHoeHit_Implementation(const FVector& ImpactPoint)
{
	// G-15: nothing hits a plot any more (kept for old Blueprints)
}

void AFarmCropPlot::ApplyHoeHit(ACH_Prisoner* Farmer, const FVector& ImpactPoint)
{
	// G-15: no hoe work on the plots (no harvest / tilling / regrowth loop)
}

void AFarmCropPlot::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);
}

// ============================================================================
// ACornStalkHarvestActor (Dense 2.55m Corn Stalk + Drooping Golden Corn Cob)
// ============================================================================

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
	DroopingCobMesh->SetRelativeLocation(FVector(18.f, 0.f, 152.f));
	DroopingCobMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	CobInteractSphere = CreateDefaultSubobject<USphereComponent>(TEXT("CobInteractSphere"));
	CobInteractSphere->SetupAttachment(RootComp);
	CobInteractSphere->InitSphereRadius(58.f);
	CobInteractSphere->SetRelativeLocation(FVector(24.f, 0.f, 146.f));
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
}

void ACornStalkHarvestActor::BeginPlay()
{
	Super::BeginPlay();
	RefreshCobVisual();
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
	}
	bShownRipe = bHasRipeCob;
	SetActorTickEnabled(HasAuthority() && !bHasRipeCob);
}

void ACornStalkHarvestActor::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (HasAuthority() && !bHasRipeCob)
	{
		RegrowTimer += DeltaTime;
		if (RegrowTimer >= RegrowSeconds)
		{
			RegrowTimer = 0.f;
			bHasRipeCob = true;
			RefreshCobVisual();
		}
	}
}

void ACornStalkHarvestActor::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !bHasRipeCob || !Interactor)
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent() || !Prisoner->GetToolsComponent())
	{
		return;
	}
	if (FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > 340.f)
	{
		return;
	}

	// F5-06: one harvester per cob; the cob is only picked by following its click order
	if (ACH_Prisoner* Other = CurrentHarvester.Get())
	{
		if (Other != Prisoner && Other->GetToolsComponent() && Other->GetToolsComponent()->HarvestStalkIs(this))
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu kocani baskasi kopariyor.")), ENotifySeverity::Warning);
			}
			return;
		}
		if (Other == Prisoner && Other->GetToolsComponent()->HarvestStalkIs(this))
		{
			return; // already on it: the clicks do the work
		}
	}
	if (Prisoner->GetToolsComponent()->BeginCornHarvest(this))
	{
		CurrentHarvester = Prisoner;
	}
}

void ACornStalkHarvestActor::FinishHarvest(ACH_Prisoner* Harvester, bool bSuccess, const FString& FailReason)
{
	if (!HasAuthority() || !Harvester || CurrentHarvester.Get() != Harvester)
	{
		return;
	}
	CurrentHarvester.Reset();
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Harvester->GetController());
	if (!bHasRipeCob)
	{
		return;
	}

	bHasRipeCob = false;
	RegrowTimer = 0.f;
	RefreshCobVisual();

	if (!bSuccess)
	{
		// F5-06 failure: the cob is ruined, no corn, it has to regrow
		LastHarvestYield = -1;
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FailReason + FString::Printf(TEXT(" Misir ziyan oldu (%d sn sonra yeniden olgunlasir)."), FMath::RoundToInt(RegrowSeconds))), ENotifySeverity::Danger);
		}
		return;
	}

	UCOMP_PrisonerStash* Stash = Harvester->GetStashComponent();
	if (!Stash)
	{
		return;
	}

	// F5-06 co-op (server): another prisoner picking these rows right now -> one more corn
	AController* Partner = nullptr;
	const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, Harvester->GetController(), EWorkJobType::Farming, GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Farming), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Farming), &Partner);

	FInventoryItemData CornItem;
	CornItem.ItemId = FName(TEXT("Hay")); // Keeps existing Hay quota slot wired across GS_IslandState & QuotaDropoff!
	CornItem.DisplayName = FText::FromString(TEXT("Misir"));
	CornItem.Category = EItemCategory::LegalQuota;
	CornItem.Quantity = 1 + (bCoop ? FMath::Max(0, CoopExtraCorn) : 0);
	CornItem.QuotaValue = 1;
	Stash->AddLegalItem(CornItem);
	LastHarvestYield = CornItem.Quantity;

	int32 CornCount = 0;
	for (const FInventoryItemData& Entry : Stash->LegalBasket)
	{
		if (Entry.ItemId == FName(TEXT("Hay")))
		{
			CornCount += FMath::Max(1, Entry.Quantity);
		}
	}

	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d Olgun Misir koparildi! (Misir Sepeti: %d)"), CornItem.Quantity, CornCount)
			+ (bCoop ? URYWorkCoopSubsystem::CoopSuffix(CoopExtraCorn, Partner) : FString())), ENotifySeverity::Success);
	}

	// 20% chance a Thief Mole bursts out at your feet!
	AFarmMole::TryAmbushPrisoner(GetWorld(), Harvester, 0.20f);
}

FText ACornStalkHarvestActor::GetInteractPrompt_Implementation() const
{
	return bHasRipeCob
		? FText::FromString(TEXT("[E] Olgun Misiri Kopar (sonra SOL/SAG sirasi)"))
		: FText::GetEmpty();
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
		Item.DisplayName = FText::FromString(TEXT("Yesil Tomurcuk"));
		Item.BaseValue = 35;
		break;
	case EWeedStrainType::PurpleBud:
		Item.ItemId = FName(TEXT("Weed_Purple"));
		Item.DisplayName = FText::FromString(TEXT("Mor Tomurcuk"));
		Item.BaseValue = 110;
		break;
	case EWeedStrainType::GoldenBud:
		Item.ItemId = FName(TEXT("Weed_Gold"));
		Item.DisplayName = FText::FromString(TEXT("Sari Tomurcuk"));
		Item.BaseValue = 240;
		break;
	}
	return Item;
}

EWeedStrainType AContrabandWeedPickup::RollRandomStrain()
{
	const float R = FMath::FRand();
	if (R < 0.15f) return EWeedStrainType::GoldenBud;
	if (R < 0.45f) return EWeedStrainType::PurpleBud;
	return EWeedStrainType::GreenBud;
}

void AContrabandWeedPickup::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (HasAuthority() && bIsHarvested)
	{
		RespawnTimer += DeltaTime;
		if (RespawnTimer >= RespawnSeconds)
		{
			RespawnTimer = 0.f;
			StrainType = RollRandomStrain();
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
	return FText::FromString(FString::Printf(TEXT("[E] %s Topla (Kacak ~$%d)"), *Info.DisplayName.ToString(), Info.BaseValue));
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

	// G-06: the shed, the hay cart, the water tank and the scarecrow stand outside the fence now; only the secret
	// clearing (crates and lamp) stays inside the field. Edit these on the map actor.
	AvoidZones = {
		{ FVector2D(-6800.f, -11800.f), 520.f }, // Secret Clearing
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
	static ConstructorHelpers::FObjectFinder<UStaticMesh> MoundFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (MoundFinder.Succeeded())
	{
		MoleTrailISM->SetStaticMesh(MoundFinder.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MoundMatFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_SoilFurrow.M_Farm_SoilFurrow"));
	if (MoundMatFinder.Succeeded())
	{
		MoleTrailISM->SetMaterial(0, MoundMatFinder.Object);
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

bool ADenseCornfieldManager::IsInsideAvoidZone(float WorldX, float WorldY) const
{
	for (const FFarmAvoidZone& A : AvoidZones)
	{
		if (FMath::Square(WorldX - A.Center.X) + FMath::Square(WorldY - A.Center.Y) < FMath::Square(A.Radius))
		{
			return true;
		}
	}
	return false;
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
		++Slot;
	}
	for (; Slot < MaxPushers; ++Slot)
	{
		Params->SetVectorParameterValue(*FString::Printf(TEXT("Player%d"), Slot), FLinearColor(0.f, 0.f, -100000.f, 0.f));
	}
	Params->SetScalarParameterValue(TEXT("FarmTime"), World->GetTimeSeconds());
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
		// a low dome of soil, half in the ground; it sinks as it fades
		const FVector Scale(0.5f * M.Size, 0.38f * M.Size, 0.2f * M.Size * S);
		Xf[i] = FTransform(FRotator(0.f, M.Yaw, 0.f), M.Loc + FVector(0.f, 0.f, -4.f - (1.f - S) * 6.f), FVector(Scale.X * (0.6f + 0.4f * S), Scale.Y * (0.6f + 0.4f * S), Scale.Z));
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
		if (Hit.ImpactPoint.Z >= 240.f && Hit.ImpactNormal.Z >= 0.72f)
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
			if (IsInsideAvoidZone(PX, PY))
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
		if (IsInsideAvoidZone(PX, PY))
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

	// 2) Spawn ~42 hidden 3-strain Contraband Weed plants COMPLETELY RANDOMLY across the ENTIRE 70m x 70m field!
	int32 SpawnedWeeds = 0;
	for (int32 Attempt = 0; Attempt < ContrabandWeedCount * 5 && SpawnedWeeds < ContrabandWeedCount; ++Attempt)
	{
		const float PX = Center.X + Rng.FRandRange(-HalfExtentX * 0.94f, HalfExtentX * 0.94f);
		const float PY = Center.Y + Rng.FRandRange(-HalfExtentY * 0.94f, HalfExtentY * 0.94f);
		if (IsInsideAvoidZone(PX, PY))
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
			const float R = Rng.FRand();
			Weed->StrainType = (R < 0.15f) ? EWeedStrainType::GoldenBud
				: (R < 0.45f) ? EWeedStrainType::PurpleBud
				: EWeedStrainType::GreenBud;
			Weed->bIsHarvested = false;
			++SpawnedWeeds;
		}
	}
}
