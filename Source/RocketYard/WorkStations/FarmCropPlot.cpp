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
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/GameStateBase.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"
#include "Materials/MaterialParameterCollection.h"
#include "Materials/MaterialParameterCollectionInstance.h"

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
// AFarmMole (Secenek B — Whack-a-Mole Bonus Saman!)
// ============================================================================

AFarmMole::AFarmMole()
{
	bReplicates = true;
	SetReplicateMovement(true);
	PrimaryActorTick.bCanEverTick = true;

	MoleRoot = CreateDefaultSubobject<USceneComponent>(TEXT("MoleRoot"));
	SetRootComponent(MoleRoot);

	// Generous sphere collider so whacking a moving mole with [2] Hoe feels snappy!
	HitSphere = CreateDefaultSubobject<USphereComponent>(TEXT("HitSphere"));
	HitSphere->SetupAttachment(MoleRoot);
	HitSphere->InitSphereRadius(68.f);
	HitSphere->SetRelativeLocation(FVector(0.f, 0.f, 28.f));
	HitSphere->SetCollisionProfileName(TEXT("BlockAllDynamic"));
	HitSphere->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	HitSphere->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	DirtMoundMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DirtMoundMesh"));
	DirtMoundMesh->SetupAttachment(MoleRoot);
	DirtMoundMesh->SetRelativeLocation(FVector(0.f, 0.f, 4.f));
	DirtMoundMesh->SetRelativeScale3D(FVector(0.85f, 0.85f, 0.34f));
	DirtMoundMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	MoleHeadMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MoleHeadMesh"));
	MoleHeadMesh->SetupAttachment(MoleRoot);
	MoleHeadMesh->SetRelativeLocation(FVector(0.f, 0.f, 34.f));
	MoleHeadMesh->SetRelativeScale3D(FVector(0.42f, 0.42f, 0.48f));
	MoleHeadMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	MoleNoseMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("MoleNoseMesh"));
	MoleNoseMesh->SetupAttachment(MoleHeadMesh);
	MoleNoseMesh->SetRelativeLocation(FVector(46.f, 0.f, 4.f));
	MoleNoseMesh->SetRelativeScale3D(FVector(0.28f, 0.34f, 0.24f));
	MoleNoseMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	CarriedLootMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CarriedLootMesh"));
	CarriedLootMesh->SetupAttachment(MoleHeadMesh);
	CarriedLootMesh->SetRelativeLocation(FVector(58.f, 0.f, -8.f));
	CarriedLootMesh->SetRelativeScale3D(FVector(0.75f));
	CarriedLootMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	CarriedLootMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> SphereFinder(TEXT("/Engine/BasicShapes/Sphere.Sphere"));
	if (SphereFinder.Succeeded())
	{
		DirtMoundMesh->SetStaticMesh(SphereFinder.Object);
		MoleHeadMesh->SetStaticMesh(SphereFinder.Object);
		MoleNoseMesh->SetStaticMesh(SphereFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> SoilMatFinder(TEXT("/Game/Art/MapOverhaul/Farm/Materials/M_Farm_SoilFurrow.M_Farm_SoilFurrow"));
	if (SoilMatFinder.Succeeded())
	{
		DirtMoundMesh->SetMaterial(0, SoilMatFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BasicMatFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (BasicMatFinder.Succeeded())
	{
		MoleHeadMesh->SetMaterial(0, BasicMatFinder.Object);
		MoleNoseMesh->SetMaterial(0, BasicMatFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> PopSfx(TEXT("/Game/Audio/Environment/SFX_Mole_Pop.SFX_Mole_Pop"));
	if (PopSfx.Succeeded()) { PopSound = PopSfx.Object; }

	static ConstructorHelpers::FObjectFinder<USoundBase> WhackSfx(TEXT("/Game/Audio/Environment/SFX_Mole_Whack.SFX_Mole_Whack"));
	if (WhackSfx.Succeeded()) { WhackSound = WhackSfx.Object; }
}

void AFarmMole::BeginPlay()
{
	Super::BeginPlay();
	BaseZ = GetActorLocation().Z;

	if (MoleHeadMesh)
	{
		if (UMaterialInstanceDynamic* FurMID = MoleHeadMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			FurMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.22f, 0.14f, 0.10f, 1.f));
		}
	}
	if (MoleNoseMesh)
	{
		if (UMaterialInstanceDynamic* NoseMID = MoleNoseMesh->CreateAndSetMaterialInstanceDynamic(0))
		{
			NoseMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.95f, 0.45f, 0.52f, 1.f));
		}
	}

	if (HasAuthority())
	{
		const float Angle = FMath::FRandRange(0.f, 2.f * PI);
		MoveDir = FVector(FMath::Cos(Angle), FMath::Sin(Angle), 0.f);
		Multicast_PlayMoleSFX(false, GetActorLocation());
	}
}

void AFarmMole::Multicast_PlayMoleSFX_Implementation(bool bInWhacked, const FVector& Location)
{
	USoundBase* Sfx = bInWhacked ? WhackSound : PopSound;
	if (Sfx)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sfx, Location, 1.0f);
	}
}

void AFarmMole::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFarmMole, bHasStolenLoot);
	DOREPLIFETIME(AFarmMole, StolenItem);
}

void AFarmMole::OnRep_StolenLoot()
{
	RefreshCarriedLootVisual();
}

void AFarmMole::RefreshCarriedLootVisual()
{
	if (!CarriedLootMesh)
	{
		return;
	}
	if (!bHasStolenLoot)
	{
		CarriedLootMesh->SetVisibility(false);
		return;
	}

	const FString IdStr = StolenItem.ItemId.ToString();
	const TCHAR* MeshPath = ResolveWeedMeshPathFromId(IdStr);

	if (UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, MeshPath))
	{
		ApplyNormalizedPlantMesh(CarriedLootMesh, Mesh, 38.f, FVector(56.f, 0.f, -14.f));
	}
	CarriedLootMesh->SetVisibility(true);
}

void AFarmMole::InitializeThiefTarget(ACH_Prisoner* Victim)
{
	if (!HasAuthority() || !Victim)
	{
		return;
	}

	VictimPrisoner = Victim;
	UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	if (!Stash)
	{
		return;
	}

	// Priority 1: Steal highest-value contraband weed from SecretStash!
	int32 BestSecretIdx = INDEX_NONE;
	int32 BestValue = -1;
	for (int32 i = 0; i < Stash->SecretStash.Num(); ++i)
	{
		const FInventoryItemData& Entry = Stash->SecretStash[i];
		const FString IdStr = Entry.ItemId.ToString();
		if (IdStr.Contains(TEXT("Weed")) || IdStr.Contains(TEXT("Herb")))
		{
			if (Entry.BaseValue > BestValue)
			{
				BestValue = Entry.BaseValue;
				BestSecretIdx = i;
			}
		}
	}

	if (BestSecretIdx != INDEX_NONE)
	{
		FInventoryItemData& Source = Stash->SecretStash[BestSecretIdx];
		StolenItem = Source;
		StolenItem.Quantity = 1;
		bHasStolenLoot = true;
		if (Source.Quantity > 1)
		{
			Source.Quantity -= 1;
		}
		else
		{
			Stash->SecretStash.RemoveAt(BestSecretIdx);
		}
	}
	else
	{
		// Priority 2: Steal 1 Corn (Misir / ItemId="Hay") from LegalBasket!
		for (int32 i = 0; i < Stash->LegalBasket.Num(); ++i)
		{
			FInventoryItemData& Source = Stash->LegalBasket[i];
			if (Source.ItemId == FName(TEXT("Hay")))
			{
				StolenItem = Source;
				StolenItem.Quantity = 1;
				bHasStolenLoot = true;
				if (Source.Quantity > 1)
				{
					Source.Quantity -= 1;
				}
				else
				{
					Stash->LegalBasket.RemoveAt(i);
				}
				break;
			}
		}
	}

	// Sprint AWAY from the victim into the dense cornfield!
	const FVector Away = (GetActorLocation() - Victim->GetActorLocation()).GetSafeNormal2D();
	if (!Away.IsNearlyZero())
	{
		MoveDir = Away;
	}

	RefreshCarriedLootVisual();

	if (bHasStolenLoot)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Victim->GetController()))
		{
			const FString Label = StolenItem.DisplayName.IsEmpty() ? StolenItem.ItemId.ToString() : StolenItem.DisplayName.ToString();
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("KOSTEBEK AYAGININ DIBINDEN CIKTI! [%s] calip misirlara kacti! Yakalayip OLDUR!"), *Label)), ENotifySeverity::Warning);
		}
	}
}

void AFarmMole::TryAmbushPrisoner(UWorld* World, ACH_Prisoner* Victim, float Chance)
{
	if (!World || !Victim || !Victim->HasAuthority())
	{
		return;
	}
	if (FMath::FRand() > Chance)
	{
		return;
	}

	// Cap at 2 active thief moles at once
	int32 ActiveMoles = 0;
	for (TActorIterator<AFarmMole> It(World); It; ++It)
	{
		++ActiveMoles;
	}
	if (ActiveMoles >= 2)
	{
		return;
	}

	// Only ambush if the prisoner actually has something harvested to steal!
	UCOMP_PrisonerStash* Stash = Victim->GetStashComponent();
	if (!Stash)
	{
		return;
	}
	bool bHasLoot = false;
	for (const FInventoryItemData& E : Stash->SecretStash)
	{
		const FString IdStr = E.ItemId.ToString();
		if (IdStr.Contains(TEXT("Weed")) || IdStr.Contains(TEXT("Herb"))) { bHasLoot = true; break; }
	}
	if (!bHasLoot)
	{
		for (const FInventoryItemData& E : Stash->LegalBasket)
		{
			if (E.ItemId == FName(TEXT("Hay"))) { bHasLoot = true; break; }
		}
	}
	if (!bHasLoot)
	{
		return;
	}

	// Burst out right near the prisoner's feet (~105cm in front/side)
	const FVector Fwd = Victim->GetActorForwardVector().GetSafeNormal2D();
	const FVector Right = Victim->GetActorRightVector().GetSafeNormal2D();
	const FVector SpawnOffset = Fwd * FMath::FRandRange(65.f, 115.f) + Right * FMath::FRandRange(-85.f, 85.f);
	const FVector FeetLoc = Victim->GetActorLocation() + SpawnOffset - FVector(0.f, 0.f, 86.f);

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
	if (AFarmMole* Mole = World->SpawnActor<AFarmMole>(AFarmMole::StaticClass(), FeetLoc, FRotator::ZeroRotator, Params))
	{
		Mole->InitializeThiefTarget(Victim);
	}
}

void AFarmMole::ApplyHoeWhack(ACH_Prisoner* Whacker)
{
	if (!HasAuthority() || bWhacked)
	{
		return;
	}
	bWhacked = true;

	const FVector Loc = GetActorLocation();
	Multicast_PlayMoleSFX(true, Loc);

	// NO extra bonus drops! Drop ONLY the exact stolen item back onto the ground!
	if (bHasStolenLoot && GetWorld())
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AHarvestBundlePickup* Drop = GetWorld()->SpawnActor<AHarvestBundlePickup>(AHarvestBundlePickup::StaticClass(), Loc + FVector(0.f, 0.f, 34.f), FRotator::ZeroRotator, Params))
		{
			Drop->ConfigureCustomItem(StolenItem);
			Drop->LaunchPopVelocity(FVector(FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(-70.f, 70.f), 260.f));
		}
	}

	if (Whacker)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Whacker->GetController()))
		{
			if (bHasStolenLoot)
			{
				const FString Label = StolenItem.DisplayName.IsEmpty() ? StolenItem.ItemId.ToString() : StolenItem.DisplayName.ToString();
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("KOSTEBEGI OLDURDUN! Caldigi [%s] yere dustu!"), *Label)), ENotifySeverity::Success);
			}
			else
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kostebegi oldurdun!")), ENotifySeverity::Success);
			}
		}
	}

	Destroy();
}

void AFarmMole::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	LifeTimer += DeltaTime;

	// Cute scurrying bob animation on all clients
	if (MoleHeadMesh)
	{
		const float Bob = FMath::Sin(LifeTimer * 14.f) * 6.f;
		MoleHeadMesh->SetRelativeLocation(FVector(0.f, 0.f, 32.f + Bob));
	}

	if (!HasAuthority() || bWhacked)
	{
		return;
	}

	if (LifeTimer >= MaxLifeSeconds)
	{
		if (bHasStolenLoot && VictimPrisoner.IsValid())
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(VictimPrisoner->GetController()))
			{
				const FString Label = StolenItem.DisplayName.IsEmpty() ? StolenItem.ItemId.ToString() : StolenItem.DisplayName.ToString();
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kostebek deligine kacti! Caldigi [%s] gitti!"), *Label)), ENotifySeverity::Warning);
			}
		}
		Destroy();
		return;
	}

	// Periodic 3D squeak/rustle so players can track the mole by ear inside the dense corn!
	SqueakTimer -= DeltaTime;
	if (SqueakTimer <= 0.f)
	{
		SqueakTimer = FMath::FRandRange(1.8f, 2.6f);
		Multicast_PlayMoleSFX(false, GetActorLocation());
	}

	// Weave away through the dense cornfield, steering back toward cornfield center if near edges
	TurnTimer -= DeltaTime;
	if (TurnTimer <= 0.f)
	{
		TurnTimer = FMath::FRandRange(0.9f, 1.8f);
		// G-06: the leash comes from the cornfield (its centre and size), not from numbers in the code
		const ADenseCornfieldManager* Field = ADenseCornfieldManager::Find(GetWorld());
		const FVector FarmCenter = Field ? FVector(Field->GetFieldCenter().X, Field->GetFieldCenter().Y, BaseZ) : FVector(-7000.f, -11400.f, BaseZ);
		const float Leash = Field ? Field->GetMoleLeashRadius() : 2600.f;
		const FVector ToCenter = (FarmCenter - GetActorLocation());
		if (ToCenter.Size2D() > Leash)
		{
			MoveDir = ToCenter.GetSafeNormal2D();
		}
		else if (VictimPrisoner.IsValid())
		{
			// Flee roughly away from chasing player with mischievous zigzag!
			const FVector Away = (GetActorLocation() - VictimPrisoner->GetActorLocation()).GetSafeNormal2D();
			const float JitterDeg = FMath::FRandRange(-55.f, 55.f);
			MoveDir = Away.RotateAngleAxis(JitterDeg, FVector::UpVector).GetSafeNormal2D();
		}
		else
		{
			const float Ang = FMath::FRandRange(0.f, 2.f * PI);
			MoveDir = FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
		}
	}

	const FVector NewLoc = GetActorLocation() + MoveDir * 210.f * DeltaTime;
	SetActorLocation(FVector(NewLoc.X, NewLoc.Y, BaseZ));
	SetActorRotation(MoveDir.Rotation());
}

// ============================================================================
// AFarmCropPlot (Secenek A — Harvest -> Bare Soil -> Till -> Regrow!)
// ============================================================================

AFarmCropPlot::AFarmCropPlot()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	PlotRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PlotRoot"));
	SetRootComponent(PlotRoot);

	// Non-blocking box that catches [2] Hoe Visibility traces cleanly without tripping players
	HitBox = CreateDefaultSubobject<UBoxComponent>(TEXT("HitBox"));
	HitBox->SetupAttachment(PlotRoot);
	HitBox->InitBoxExtent(FVector(75.f, 75.f, 65.f));
	HitBox->SetRelativeLocation(FVector(0.f, 0.f, 45.f));
	HitBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	HitBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	HitBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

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

	static ConstructorHelpers::FObjectFinder<USoundBase> HoeSfx(TEXT("/Game/Audio/Environment/SFX_Farm_Hoe.SFX_Farm_Hoe"));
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
	const float Base = FMath::Max(1.f, GrowthDurationSeconds);
	return bIsWatered ? Base : (Base * FMath::Max(1.f, UnwateredGrowthMultiplier));
}

float AFarmCropPlot::GetCurrentGrowthAlpha() const
{
	if (PlotState == EFarmPlotState::ReadyToHarvest)
	{
		return 1.f;
	}
	if (PlotState != EFarmPlotState::Growing)
	{
		return 0.f;
	}
	const float Elapsed = FMath::Max(0.f, GetServerNow() - GrowthStartServerTime);
	return FMath::Clamp(Elapsed / GetEffectiveGrowthDuration(), 0.f, 1.f);
}

void AFarmCropPlot::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor || PlotState != EFarmPlotState::Growing)
	{
		return;
	}
	if (bIsWatered)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Bu ekin zaten sulandi.")));
		}
		return;
	}
	bIsWatered = true;
	RefreshVisualState();
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ekin sulandi! Normal hizda buyuyor.")), ENotifySeverity::Success);
	}
}

FText AFarmCropPlot::GetInteractPrompt_Implementation() const
{
	if (PlotState == EFarmPlotState::Growing && !bIsWatered)
	{
		return FText::FromString(TEXT("[E] Ekini Sula (Hizli Buyur)"));
	}
	return FText::GetEmpty();
}

void AFarmCropPlot::BeginPlay()
{
	Super::BeginPlay();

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
	if (!CropMesh)
	{
		return;
	}

	if (PlotState == EFarmPlotState::ReadyToHarvest)
	{
		CropMesh->SetVisibility(true);
		CropMesh->SetRelativeScale3D(SavedCropScale);
	}
	else if (PlotState == EFarmPlotState::NeedsTilling)
	{
		CropMesh->SetVisibility(false);
	}
	else if (PlotState == EFarmPlotState::Growing)
	{
		CropMesh->SetVisibility(true);
		const float Alpha = GetCurrentGrowthAlpha();
		const float ScaleFactor = FMath::Lerp(0.22f, 1.0f, Alpha);
		CropMesh->SetRelativeScale3D(SavedCropScale * ScaleFactor);
	}
}

void AFarmCropPlot::Multicast_OnHoeHit_Implementation(const FVector& ImpactPoint)
{
	WobbleTimer = 0.25f;
	if (HoeSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, HoeSound, ImpactPoint, 1.0f, FMath::FRandRange(0.92f, 1.08f));
	}
}

void AFarmCropPlot::SpawnHarvestBundles(int32 Count)
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	const FVector BaseLoc = GetActorLocation();
	for (int32 i = 0; i < Count; ++i)
	{
		const float Ang = FMath::FRandRange(0.f, 2.f * PI);
		const FVector SpawnLoc = BaseLoc + FVector(FMath::Cos(Ang) * 55.f, FMath::Sin(Ang) * 55.f, 32.f);
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AHarvestBundlePickup* Bundle = GetWorld()->SpawnActor<AHarvestBundlePickup>(AHarvestBundlePickup::StaticClass(), SpawnLoc, FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f), Params))
		{
			Bundle->LaunchPopVelocity(FVector(FMath::Cos(Ang) * 120.f, FMath::Sin(Ang) * 120.f, 220.f));
		}
	}
}

void AFarmCropPlot::TrySpawnFarmMole()
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	// Cap at 2 active moles in the farm at once
	int32 ActiveMoles = 0;
	for (TActorIterator<AFarmMole> It(GetWorld()); It; ++It)
	{
		++ActiveMoles;
	}
	if (ActiveMoles >= 2)
	{
		return;
	}

	// 25% chance to pop a cheeky mole nearby when harvesting or tilling!
	if (FMath::FRand() < 0.25f)
	{
		const float Ang = FMath::FRandRange(0.f, 2.f * PI);
		const FVector SpawnLoc = GetActorLocation() + FVector(FMath::Cos(Ang) * 210.f, FMath::Sin(Ang) * 210.f, 0.f);
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		GetWorld()->SpawnActor<AFarmMole>(AFarmMole::StaticClass(), SpawnLoc, FRotator::ZeroRotator, Params);
	}
}

void AFarmCropPlot::ApplyHoeHit(ACH_Prisoner* Farmer, const FVector& ImpactPoint)
{
	if (!HasAuthority() || !Farmer)
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Farmer->GetController());
	Multicast_OnHoeHit(ImpactPoint);

	if (PlotState == EFarmPlotState::ReadyToHarvest)
	{
		RemainingHits = FMath::Max(0, RemainingHits - 1);
		if (RemainingHits <= 0)
		{
			PlotState = EFarmPlotState::NeedsTilling;
			RefreshVisualState();
			SpawnHarvestBundles(2);
			TrySpawnFarmMole();
			if (PC)
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ekin bicildi (+2 Saman dustu)! Topragi [CAPA] ile tekrar sur!")), ENotifySeverity::Success);
			}
		}
		else if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Biciliyor... Kalan vurus: %d"), RemainingHits)));
		}
	}
	else if (PlotState == EFarmPlotState::NeedsTilling)
	{
		PlotState = EFarmPlotState::Growing;
		bIsWatered = false;
		GrowthStartServerTime = GetServerNow();
		ReadyStartServerTime = 0.f;
		RemainingHits = HitsToHarvest;
		RefreshVisualState();
		TrySpawnFarmMole();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprak capalandi! [E] ile sularsan daha hizli buyur.")));
		}
	}
	else if (PlotState == EFarmPlotState::Growing)
	{
		const float RemainingSec = GetEffectiveGrowthDuration() * (1.f - GetCurrentGrowthAlpha());
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(RemainingSec));
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Ekin buyuyor (%s)... (~%d sn kaldi)"),
				bIsWatered ? TEXT("sulandi") : TEXT("susuz - [E] sula"), SecLeft)));
		}
	}
}

void AFarmCropPlot::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	if (WobbleTimer > 0.f && CropMesh && CropMesh->IsVisible())
	{
		WobbleTimer = FMath::Max(0.f, WobbleTimer - DeltaTime);
		const float W = FMath::Sin(WobbleTimer * 52.f) * (WobbleTimer / 0.25f) * 8.f;
		CropMesh->SetRelativeRotation(FRotator(W, 0.f, W * 0.6f));
		if (WobbleTimer <= 0.f)
		{
			CropMesh->SetRelativeRotation(FRotator::ZeroRotator);
		}
	}

	if (PlotState == EFarmPlotState::Growing)
	{
		const float Alpha = GetCurrentGrowthAlpha();
		if (CropMesh)
		{
			CropMesh->SetRelativeScale3D(SavedCropScale * FMath::Lerp(0.22f, 1.0f, Alpha));
		}

		if (HasAuthority() && Alpha >= 1.f)
		{
			PlotState = EFarmPlotState::ReadyToHarvest;
			ReadyStartServerTime = GetServerNow();
			RemainingHits = HitsToHarvest;
			RefreshVisualState();
		}
	}
	else if (HasAuthority() && PlotState == EFarmPlotState::ReadyToHarvest && ReadyStartServerTime > 0.f && RotAfterReadySeconds > 0.f)
	{
		if ((GetServerNow() - ReadyStartServerTime) >= RotAfterReadySeconds)
		{
			PlotState = EFarmPlotState::NeedsTilling;
			bIsWatered = false;
			ReadyStartServerTime = 0.f;
			RefreshVisualState();
		}
	}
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
	SetActorTickEnabled(GetNetMode() != NM_DedicatedServer && FarmParams != nullptr);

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
	UMaterialParameterCollectionInstance* Params = (World && FarmParams) ? World->GetParameterCollectionInstance(FarmParams) : nullptr;
	if (!Params)
	{
		return;
	}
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
