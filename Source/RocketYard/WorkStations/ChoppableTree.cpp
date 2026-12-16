#include "WorkStations/ChoppableTree.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Components/StaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"

// ============================================================================
// AFallenLogPickup
// ============================================================================

AFallenLogPickup::AFallenLogPickup()
{
	bReplicates = true;

	PickupSphere = CreateDefaultSubobject<USphereComponent>(TEXT("PickupSphere"));
	PickupSphere->InitSphereRadius(95.f);
	PickupSphere->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
	PickupSphere->SetGenerateOverlapEvents(true);
	RootComponent = PickupSphere;

	LogMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LogMesh"));
	LogMesh->SetupAttachment(PickupSphere);
	LogMesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	LogMesh->SetCollisionResponseToAllChannels(ECR_Ignore);
	LogMesh->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> CylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (CylFinder.Succeeded())
	{
		LogMesh->SetStaticMesh(CylFinder.Object);
		LogMesh->SetRelativeRotation(FRotator(90.f, 0.f, 0.f));
		LogMesh->SetRelativeScale3D(FVector(0.32f, 0.32f, 1.15f));
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BarkMatFinder(TEXT("/Game/Art/Materials/M_Bark_Tex.M_Bark_Tex"));
	if (BarkMatFinder.Succeeded())
	{
		LogMesh->SetMaterial(0, BarkMatFinder.Object);
	}
}

void AFallenLogPickup::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority() && PickupSphere)
	{
		PickupSphere->OnComponentBeginOverlap.AddDynamic(this, &AFallenLogPickup::OnPickupOverlap);
	}
	SetLifeSpan(120.f);
}

void AFallenLogPickup::OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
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

void AFallenLogPickup::Interact_Implementation(AController* Interactor)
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

FText AFallenLogPickup::GetInteractPrompt_Implementation() const
{
	return FText::FromString(TEXT("[E] Kutugu Al (+1 Odun)"));
}

void AFallenLogPickup::CollectByPrisoner(ACH_Prisoner* Prisoner)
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

	FInventoryItemData WoodItem;
	WoodItem.ItemId = FName(TEXT("Wood"));
	WoodItem.DisplayName = FText::FromString(TEXT("Odun"));
	WoodItem.Quantity = FMath::Max(1, WoodAmount);
	WoodItem.QuotaValue = 1;
	Stash->AddLegalItem(WoodItem);

	int32 TotalLegal = 0;
	for (const FInventoryItemData& Entry : Stash->LegalBasket)
	{
		TotalLegal += FMath::Max(1, Entry.Quantity);
	}

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d Odun toplandi! (Sepet: %d)"), WoodItem.Quantity, TotalLegal)), ENotifySeverity::Success);
	}

	Destroy();
}

// ============================================================================
// AChoppableTree
// ============================================================================

AChoppableTree::AChoppableTree()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	RootPivot = CreateDefaultSubobject<USceneComponent>(TEXT("RootPivot"));
	SetRootComponent(RootPivot);

	// Solid trunk capsule — ONLY trunk blocks player & catches axe swings (zero canopy invisible walls!)
	TrunkCollider = CreateDefaultSubobject<UCapsuleComponent>(TEXT("TrunkCollider"));
	TrunkCollider->SetupAttachment(RootPivot);
	TrunkCollider->InitCapsuleSize(34.f, 220.f);
	TrunkCollider->SetRelativeLocation(FVector(0.f, 0.f, 210.f));
	TrunkCollider->SetCollisionProfileName(TEXT("BlockAll"));
	TrunkCollider->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);

	TreeMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TreeMesh"));
	TreeMesh->SetupAttachment(RootPivot);
	TreeMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	StumpMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StumpMesh"));
	StumpMesh->SetupAttachment(RootPivot);
	StumpMesh->SetRelativeLocation(FVector(0.f, 0.f, 26.f));
	StumpMesh->SetRelativeScale3D(FVector(0.95f, 0.95f, 0.54f));
	StumpMesh->SetCollisionProfileName(TEXT("BlockAll"));
	StumpMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StumpMesh->SetVisibility(false);

	StumpTopMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StumpTopMesh"));
	StumpTopMesh->SetupAttachment(RootPivot);
	StumpTopMesh->SetRelativeLocation(FVector(0.f, 0.f, 53.5f));
	StumpTopMesh->SetRelativeScale3D(FVector(0.90f, 0.90f, 0.03f));
	StumpTopMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StumpTopMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StumpCylFinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	if (StumpCylFinder.Succeeded())
	{
		StumpMesh->SetStaticMesh(StumpCylFinder.Object);
		StumpTopMesh->SetStaticMesh(StumpCylFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> StumpBarkFinder(TEXT("/Game/Art/Materials/M_Bark_Tex.M_Bark_Tex"));
	if (StumpBarkFinder.Succeeded())
	{
		StumpMesh->SetMaterial(0, StumpBarkFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> StumpCutFinder(TEXT("/Game/Art/WorkZones/Materials/M_Work_CutLogEnd.M_Work_CutLogEnd"));
	if (StumpCutFinder.Succeeded())
	{
		StumpTopMesh->SetMaterial(0, StumpCutFinder.Object);
	}
	else if (StumpBarkFinder.Succeeded())
	{
		StumpTopMesh->SetMaterial(0, StumpBarkFinder.Object);
	}

	WeakSpotMarker = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WeakSpotMarker"));
	WeakSpotMarker->SetupAttachment(RootPivot);
	WeakSpotMarker->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WeakSpotMarker->SetCastShadow(false);
	WeakSpotMarker->SetVisibility(false);

	WeakSpotInner = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("WeakSpotInner"));
	WeakSpotInner->SetupAttachment(WeakSpotMarker);
	WeakSpotInner->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	WeakSpotInner->SetCastShadow(false);
	WeakSpotInner->SetRelativeLocation(FVector(0.f, 0.f, 0.65f));
	WeakSpotInner->SetRelativeScale3D(FVector(0.52f, 0.52f, 1.05f));
	WeakSpotInner->SetVisibility(false);

	if (StumpCylFinder.Succeeded())
	{
		WeakSpotMarker->SetStaticMesh(StumpCylFinder.Object);
		WeakSpotMarker->SetRelativeScale3D(FVector(0.24f, 0.24f, 0.03f));
		WeakSpotInner->SetStaticMesh(StumpCylFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<UMaterialInterface> BasicShapeMatFinder(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	if (BasicShapeMatFinder.Succeeded())
	{
		WeakSpotMarker->SetMaterial(0, BasicShapeMatFinder.Object);
		WeakSpotInner->SetMaterial(0, BasicShapeMatFinder.Object);
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> ChopSfx(TEXT("/Game/Audio/Environment/SFX_Wood_Chop.SFX_Wood_Chop"));
	if (ChopSfx.Succeeded())
	{
		ChopHitSound = ChopSfx.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> FallSfx(TEXT("/Game/Audio/Environment/SFX_Tree_Fall.SFX_Tree_Fall"));
	if (FallSfx.Succeeded())
	{
		TreeFallSound = FallSfx.Object;
	}
}

void AChoppableTree::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AChoppableTree, CurrentHealth);
}

void AChoppableTree::BeginPlay()
{
	Super::BeginPlay();

	CurrentHealth = MaxHealth;
	SavedInitialScale = TreeMesh ? TreeMesh->GetRelativeScale3D() : FVector::OneVector;
	SavedInitialRot = TreeMesh ? TreeMesh->GetRelativeRotation() : FRotator::ZeroRotator;

	// Compute tight trunk radius matching this tree's scale so target sits flush ON the bark!
	const float ScaleXY = 0.5f * (SavedInitialScale.X + SavedInitialScale.Y);
	TrunkSurfaceRadius = FMath::Clamp(27.f * ScaleXY, 18.f, 40.f);
	if (TrunkCollider)
	{
		TrunkCollider->SetCapsuleRadius(TrunkSurfaceRadius + 4.f, true);
	}

	// Matte Hurda-Pop bullseye colors (Mustard Yellow outer + Faded Red inner, zero blinding bloom!)
	if (WeakSpotMarker)
	{
		if (UMaterialInstanceDynamic* OuterMID = WeakSpotMarker->CreateAndSetMaterialInstanceDynamic(0))
		{
			OuterMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.89f, 0.70f, 0.14f, 1.f));
		}
	}
	if (WeakSpotInner)
	{
		if (UMaterialInstanceDynamic* InnerMID = WeakSpotInner->CreateAndSetMaterialInstanceDynamic(0))
		{
			InnerMID->SetVectorParameterValue(TEXT("Color"), FLinearColor(0.78f, 0.18f, 0.14f, 1.f));
		}
	}

	if (HasAuthority())
	{
		RandomizeWeakSpot();
	}
	ApplyWeakSpotTransform();
}

void AChoppableTree::ApplyWeakSpotTransform()
{
	if (WeakSpotMarker)
	{
		WeakSpotMarker->SetRelativeLocation(WeakSpotRelLoc);
		WeakSpotMarker->SetRelativeRotation(WeakSpotRelRot);
	}
}

void AChoppableTree::RandomizeWeakSpot(const FVector& PreferredWorldDir)
{
	float BaseAngle = FMath::FRandRange(0.f, 2.f * PI);
	if (!PreferredWorldDir.IsNearlyZero())
	{
		const FVector LocalDir = GetActorTransform().InverseTransformVectorNoScale(PreferredWorldDir).GetSafeNormal2D();
		if (!LocalDir.IsNearlyZero())
		{
			// Place on the chopper's side of the trunk (+/- 65 deg) so it stays reachable & fun to aim at
			BaseAngle = FMath::Atan2(LocalDir.Y, LocalDir.X) + FMath::FRandRange(-1.12f, 1.12f);
		}
	}

	const float Height = FMath::FRandRange(92.f, 152.f);
	const float R = TrunkSurfaceRadius + 1.0f;
	const FVector OutNormal(FMath::Cos(BaseAngle), FMath::Sin(BaseAngle), 0.f);

	WeakSpotRelLoc = FVector(OutNormal.X * R, OutNormal.Y * R, Height);
	// Orient cylinder's +Z axis outward along trunk normal so bullseye lies flat on the bark
	WeakSpotRelRot = FRotationMatrix::MakeFromZ(OutNormal).Rotator();
}

void AChoppableTree::ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir)
{
	if (!HasAuthority() || bIsFalling || bIsDown || !Chopper)
	{
		return;
	}

	const FVector WeakWorld = RootPivot->GetComponentTransform().TransformPosition(WeakSpotRelLoc);
	const bool bIsCritical = WeakSpotMarker && WeakSpotMarker->IsVisible() && FVector::Dist(ImpactPoint, WeakWorld) <= WeakSpotRadius;
	const int32 Damage = bIsCritical ? 2 : 1;

	CurrentHealth = FMath::Max(0, CurrentHealth - Damage);

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Chopper->GetController()))
	{
		if (CurrentHealth <= 0)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("AGAC DEVRILIYOR! Kutukleri topla!")));
		}
		else if (bIsCritical)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("KRITIK VURUS (2x)! Kalan: %d/%d"), CurrentHealth, MaxHealth)));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kut! Kalan: %d/%d (Sari noktaya vur = 2x!)"), CurrentHealth, MaxHealth)));
		}
	}

	const FVector ToChopper = Chopper->GetActorLocation() - GetActorLocation();
	RandomizeWeakSpot(ToChopper);
	Multicast_OnTreeHit(ImpactPoint, bIsCritical, WeakSpotRelLoc, WeakSpotRelRot);

	if (CurrentHealth <= 0)
	{
		FVector FallDir = SwingDir;
		FallDir.Z = 0.f;
		if (FallDir.IsNearlyZero())
		{
			FallDir = FVector(1.f, 0.f, 0.f);
		}
		FallDir.Normalize();
		Multicast_StartTreeFall(FallDir);

		// 18% chance to discover a hidden contraband Gold Watch inside the hollow trunk
		if (FMath::FRand() <= 0.18f)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Chopper->GetController()))
			{
				FInventoryItemData HiddenWatch;
				HiddenWatch.ItemId = FName(TEXT("GoldWatch"));
				HiddenWatch.DisplayName = FText::FromString(TEXT("Kacak Altin Saat"));
				HiddenWatch.Category = EItemCategory::Contraband;
				HiddenWatch.BaseValue = 180;
				HiddenWatch.QuotaValue = 1;
				HiddenWatch.Quantity = 1;
				PC->OfferContrabandFind(HiddenWatch, this);
			}
		}
	}
}

void AChoppableTree::Multicast_OnTreeHit_Implementation(const FVector& ImpactPoint, bool bWasCritical, const FVector& NewWeakSpotRelLoc, const FRotator& NewWeakSpotRelRot)
{
	HitWobbleTimer = 0.28f;
	WeakSpotRelLoc = NewWeakSpotRelLoc;
	WeakSpotRelRot = NewWeakSpotRelRot;
	ApplyWeakSpotTransform();
	if (WeakSpotMarker)
	{
		WeakSpotMarker->SetVisibility(true);
	}
	if (WeakSpotInner)
	{
		WeakSpotInner->SetVisibility(true);
	}
	LastHitFXTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.f;
	if (ChopHitSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ChopHitSound, ImpactPoint, bWasCritical ? 1.15f : 0.90f, bWasCritical ? 1.22f : 0.96f);
	}
}

void AChoppableTree::Multicast_StartTreeFall_Implementation(const FVector& FallDirection)
{
	bIsFalling = true;
	bKnockbackApplied = false;
	FallElapsed = 0.f;
	FallDirWorld = FallDirection.GetSafeNormal();

	if (WeakSpotMarker)
	{
		WeakSpotMarker->SetVisibility(false);
	}
	if (WeakSpotInner)
	{
		WeakSpotInner->SetVisibility(false);
	}
	if (TrunkCollider)
	{
		TrunkCollider->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	// Reveal freshly cut stump at the base while the tree tips over and waits to regrow
	if (StumpMesh)
	{
		StumpMesh->SetVisibility(true);
		StumpMesh->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	if (StumpTopMesh)
	{
		StumpTopMesh->SetVisibility(true);
	}
	if (TreeFallSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, TreeFallSound, GetActorLocation(), 1.0f);
	}
}

void AChoppableTree::Multicast_RespawnTree_Implementation()
{
	bIsFalling = false;
	bIsDown = false;
	CurrentHealth = MaxHealth;
	RegrowScaleAlpha = 0.05f;

	if (TreeMesh)
	{
		TreeMesh->SetVisibility(true);
		TreeMesh->SetRelativeRotation(SavedInitialRot);
		TreeMesh->SetRelativeScale3D(SavedInitialScale * 0.05f);
	}
	if (TrunkCollider)
	{
		TrunkCollider->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	}
	if (WeakSpotMarker)
	{
		WeakSpotMarker->SetVisibility(false);
	}
	if (WeakSpotInner)
	{
		WeakSpotInner->SetVisibility(false);
	}
}

void AChoppableTree::CheckFallingTreeKnockback()
{
	if (!HasAuthority() || bKnockbackApplied || !GetWorld())
	{
		return;
	}
	bKnockbackApplied = true;

	const FVector BaseLoc = GetActorLocation();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!Prisoner)
		{
			continue;
		}
		const FVector ToP = Prisoner->GetActorLocation() - BaseLoc;
		const float Along = FVector::DotProduct(ToP, FallDirWorld);
		const float SideDist = (ToP - FallDirWorld * Along).Size2D();
		if (Along > 120.f && Along < 580.f && SideDist < 150.f)
		{
			const FVector LaunchVel = (FallDirWorld * 520.f) + FVector(0.f, 0.f, 340.f);
			Prisoner->LaunchCharacter(LaunchVel, true, true);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("AGAC USTUNE DUSTU!")), ENotifySeverity::Danger);
			}
		}
	}
}

void AChoppableTree::SpawnFallenLogs()
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	const FVector BaseLoc = GetActorLocation();
	const int32 Count = FMath::Clamp(LogsToSpawn, 1, 5);
	for (int32 i = 0; i < Count; ++i)
	{
		const float Dist = 140.f + static_cast<float>(i) * 125.f;
		const FVector SpawnLoc = BaseLoc + FallDirWorld * Dist + FVector(0.f, 0.f, 45.f);
		const FRotator SpawnRot = FallDirWorld.Rotation() + FRotator(0.f, FMath::FRandRange(-20.f, 20.f), 0.f);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		GetWorld()->SpawnActor<AFallenLogPickup>(AFallenLogPickup::StaticClass(), SpawnLoc, SpawnRot, Params);
	}
}

void AChoppableTree::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	// 1) Hit wobble shake
	if (HitWobbleTimer > 0.f && TreeMesh && !bIsFalling && !bIsDown)
	{
		HitWobbleTimer = FMath::Max(0.f, HitWobbleTimer - DeltaTime);
		const float Wobble = FMath::Sin(HitWobbleTimer * 55.f) * (HitWobbleTimer / 0.28f) * 4.5f;
		TreeMesh->SetRelativeRotation(SavedInitialRot + FRotator(Wobble, 0.f, Wobble * 0.7f));
		if (HitWobbleTimer <= 0.f)
		{
			TreeMesh->SetRelativeRotation(SavedInitialRot);
		}
	}

	// 2) Springy regrowth pop-in (sprouts right out of the stump, then hides stump once trunk covers it)
	if (RegrowScaleAlpha < 1.f && TreeMesh && !bIsFalling && !bIsDown)
	{
		RegrowScaleAlpha = FMath::Min(1.f, RegrowScaleAlpha + DeltaTime * 1.1f);
		TreeMesh->SetRelativeScale3D(SavedInitialScale * RegrowScaleAlpha);
		if (RegrowScaleAlpha >= 0.48f)
		{
			if (StumpMesh && StumpMesh->IsVisible())
			{
				StumpMesh->SetVisibility(false);
				StumpMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			}
			if (StumpTopMesh && StumpTopMesh->IsVisible())
			{
				StumpTopMesh->SetVisibility(false);
			}
		}
	}

	// 3) Accelerating physical timber fall (0 -> 86 deg over 1.25s!)
	if (bIsFalling && TreeMesh)
	{
		FallElapsed += DeltaTime;
		const float T = FMath::Clamp(FallElapsed / 1.25f, 0.f, 1.f);
		const float FallDeg = T * T * 86.f;

		// Tilt tree toward FallDirWorld
		const FVector LocalFall = GetActorTransform().InverseTransformVectorNoScale(FallDirWorld);
		const FRotator TiltRot(-LocalFall.X * FallDeg, 0.f, LocalFall.Y * FallDeg);
		TreeMesh->SetRelativeRotation(SavedInitialRot + TiltRot);

		if (FallDeg >= 42.f && !bKnockbackApplied)
		{
			CheckFallingTreeKnockback();
		}

		if (T >= 1.f)
		{
			bIsFalling = false;
			bIsDown = true;
			RespawnTimer = RespawnDelaySeconds;
			TreeMesh->SetVisibility(false);
			SpawnFallenLogs();
		}
	}

	// 4) Respawn timer on server
	if (HasAuthority() && bIsDown)
	{
		RespawnTimer -= DeltaTime;
		if (RespawnTimer <= 0.f)
		{
			Multicast_RespawnTree();
		}
	}
}
