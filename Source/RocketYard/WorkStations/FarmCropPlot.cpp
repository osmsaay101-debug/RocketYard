#include "WorkStations/FarmCropPlot.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/BoxComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"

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
	return FText::FromString(TEXT("[E] Saman Demetini Al (+1 Saman)"));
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

	FInventoryItemData HayItem;
	HayItem.ItemId = FName(TEXT("Hay"));
	HayItem.DisplayName = FText::FromString(TEXT("Saman"));
	HayItem.Category = EItemCategory::LegalQuota;
	HayItem.Quantity = FMath::Max(1, HayAmount);
	HayItem.QuotaValue = 1;
	Stash->AddLegalItem(HayItem);

	// Somebody has been growing more than hay here
	const bool bFoundHerb = FMath::FRand() < 0.12f;
	if (bFoundHerb)
	{
		FInventoryItemData Herb;
		Herb.ItemId = FName(TEXT("ContrabandHerb"));
		Herb.DisplayName = FText::FromString(TEXT("Kacak Ot"));
		Herb.Category = EItemCategory::Contraband;
		Herb.BaseValue = 60;
		Herb.QuotaValue = 1;
		Stash->AddContrabandItem(Herb);
	}

	int32 TotalLegal = 0;
	for (const FInventoryItemData& Entry : Stash->LegalBasket)
	{
		TotalLegal += FMath::Max(1, Entry.Quantity);
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(bFoundHerb
			? FString::Printf(TEXT("+%d Saman (Sepet: %d) ve arasinda KACAK OT! Gizli zulaya eklendi."), HayItem.Quantity, TotalLegal)
			: FString::Printf(TEXT("+%d Saman toplandi! (Sepet: %d)"), HayItem.Quantity, TotalLegal)));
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

void AFarmMole::ApplyHoeWhack(ACH_Prisoner* Whacker)
{
	if (!HasAuthority() || bWhacked)
	{
		return;
	}
	bWhacked = true;

	const FVector Loc = GetActorLocation();
	Multicast_PlayMoleSFX(true, Loc);

	// Pure legal bonus: burst 3 Saman bundles into the air!
	if (UWorld* World = GetWorld())
	{
		for (int32 i = 0; i < 3; ++i)
		{
			const float Ang = (static_cast<float>(i) / 3.f) * 2.f * PI + FMath::FRandRange(-0.35f, 0.35f);
			const FVector SpawnLoc = Loc + FVector(FMath::Cos(Ang) * 35.f, FMath::Sin(Ang) * 35.f, 38.f);
			FActorSpawnParameters Params;
			Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
			if (AHarvestBundlePickup* Bundle = World->SpawnActor<AHarvestBundlePickup>(AHarvestBundlePickup::StaticClass(), SpawnLoc, FRotator(0.f, FMath::FRandRange(0.f, 360.f), 0.f), Params))
			{
				Bundle->LaunchPopVelocity(FVector(FMath::Cos(Ang) * 185.f, FMath::Sin(Ang) * 185.f, 320.f));
			}
		}
	}

	if (Whacker)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Whacker->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("KOSTEBEGI YAKALADIN! +3 Bonus Saman firladi!")));
		}
	}

	Destroy();
}

void AFarmMole::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	LifeTimer += DeltaTime;

	// Cute peeking bob animation on all clients
	if (MoleHeadMesh)
	{
		const float Bob = FMath::Sin(LifeTimer * 12.f) * 6.f;
		MoleHeadMesh->SetRelativeLocation(FVector(0.f, 0.f, 32.f + Bob));
	}

	if (!HasAuthority() || bWhacked)
	{
		return;
	}

	if (LifeTimer >= MaxLifeSeconds)
	{
		Destroy();
		return;
	}

	// Scurry around the farm soil, gently steering back toward farm center if wandering too far
	TurnTimer -= DeltaTime;
	if (TurnTimer <= 0.f)
	{
		TurnTimer = FMath::FRandRange(1.2f, 2.4f);
		const FVector FarmCenter(-5300.f, -10400.f, BaseZ);
		const FVector ToCenter = (FarmCenter - GetActorLocation());
		if (ToCenter.Size2D() > 750.f)
		{
			MoveDir = ToCenter.GetSafeNormal2D();
		}
		else
		{
			const float Ang = FMath::FRandRange(0.f, 2.f * PI);
			MoveDir = FVector(FMath::Cos(Ang), FMath::Sin(Ang), 0.f);
		}
	}

	const FVector NewLoc = GetActorLocation() + MoveDir * 175.f * DeltaTime;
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
		const float Alpha = FMath::Clamp(GrowthElapsed / FMath::Max(1.f, GrowthDurationSeconds), 0.f, 1.f);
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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ekin bicildi (+2 Saman dustu)! Topragi [CAPA] ile tekrar sur!")));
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
		GrowthElapsed = 0.f;
		RemainingHits = HitsToHarvest;
		RefreshVisualState();
		TrySpawnFarmMole();
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Toprak capalandi! Yeni ekin buyuyor... (48 sn)")));
		}
	}
	else if (PlotState == EFarmPlotState::Growing)
	{
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(GrowthDurationSeconds - GrowthElapsed));
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Ekin hala buyuyor... (~%d sn kaldi)"), SecLeft)));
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
		GrowthElapsed += DeltaTime;
		const float Alpha = FMath::Clamp(GrowthElapsed / FMath::Max(1.f, GrowthDurationSeconds), 0.f, 1.f);
		if (CropMesh)
		{
			CropMesh->SetRelativeScale3D(SavedCropScale * FMath::Lerp(0.22f, 1.0f, Alpha));
		}

		if (HasAuthority() && GrowthElapsed >= GrowthDurationSeconds)
		{
			PlotState = EFarmPlotState::ReadyToHarvest;
			RemainingHits = HitsToHarvest;
			RefreshVisualState();
		}
	}
}
