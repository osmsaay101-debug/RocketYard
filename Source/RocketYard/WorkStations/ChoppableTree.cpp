#include "WorkStations/ChoppableTree.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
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
#include "GameFramework/GameStateBase.h"
#include "TimerManager.h"

// ============================================================================
// AFallenLogPickup
// ============================================================================

AFallenLogPickup::AFallenLogPickup()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickInterval = 0.25f;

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
		if (TouchPickupDelaySeconds > 0.f)
		{
			GetWorldTimerManager().SetTimer(TouchTimer, this, &AFallenLogPickup::EnableTouchPickup, TouchPickupDelaySeconds, false);
		}
		else
		{
			EnableTouchPickup();
		}
	}
	SetLifeSpan(LifeSpanSeconds);
	// G-03: no ticking while the log just lies there; only its last seconds blink
	SetActorTickEnabled(false);
	const float BlinkIn = LifeSpanSeconds - BlinkLeadSeconds;
	if (BlinkIn > 0.f)
	{
		GetWorldTimerManager().SetTimer(BlinkTimer, this, &AFallenLogPickup::StartBlinking, BlinkIn, false);
	}
	else
	{
		StartBlinking();
	}
}

void AFallenLogPickup::StartBlinking()
{
	SetActorTickEnabled(true);
}

void AFallenLogPickup::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const float Remaining = GetLifeSpan();
	if (LogMesh && Remaining > 0.f && Remaining <= BlinkLeadSeconds)
	{
		bBlinkVisible = !bBlinkVisible;
		LogMesh->SetVisibility(bBlinkVisible);
	}
}

void AFallenLogPickup::EnableTouchPickup()
{
	bTouchPickupOn = true;
	if (!HasAuthority() || bCollected || !PickupSphere)
	{
		return;
	}
	// Someone who was already standing here when the log appeared gets no new overlap event: hand it to the nearest
	TArray<AActor*> Touching;
	PickupSphere->GetOverlappingActors(Touching, ACH_Prisoner::StaticClass());
	ACH_Prisoner* Nearest = nullptr;
	float BestDistSq = TNumericLimits<float>::Max();
	for (AActor* A : Touching)
	{
		const float DistSq = FVector::DistSquared(A->GetActorLocation(), GetActorLocation());
		if (DistSq < BestDistSq)
		{
			BestDistSq = DistSq;
			Nearest = Cast<ACH_Prisoner>(A);
		}
	}
	if (Nearest)
	{
		CollectByPrisoner(Nearest);
	}
}

void AFallenLogPickup::OnPickupOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (!HasAuthority() || bCollected || !bTouchPickupOn)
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
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Interactor->GetPawn());
	// [E] is a deliberate pick, so it needs no delay; the server still checks the log is within reach
	if (Prisoner && FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) <= 400.f)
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
	// G-03: a fallen log is anyone's (the F4-11 ten-second claim of the feller is gone)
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
	// F4-03: idle trees do not tick; Tick is switched on only while falling, wobbling or regrowing
	PrimaryActorTick.bStartWithTickEnabled = false;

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
	DOREPLIFETIME(AChoppableTree, TreeState);
	DOREPLIFETIME(AChoppableTree, StateStartServerTime);
	DOREPLIFETIME(AChoppableTree, FallDirWorld);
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
	FitStumpToTrunk();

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

	// A late joiner may already have a felled tree's state here (replicated before BeginPlay)
	bVisualsReady = true;
	ApplyStateVisuals(StateElapsed(), false);
	UpdateTickNeed();
}

void AChoppableTree::FitStumpToTrunk()
{
	// The engine cylinder is 100 cm across: scale 1 = 50 cm radius. The stump takes the trunk collider's radius,
	// the cut ring sits just inside it.
	const float TrunkRadius = TrunkCollider ? TrunkCollider->GetUnscaledCapsuleRadius() : TrunkSurfaceRadius + 4.f;
	if (StumpMesh)
	{
		const FVector S = StumpMesh->GetRelativeScale3D();
		StumpMesh->SetRelativeScale3D(FVector(TrunkRadius / 50.f, TrunkRadius / 50.f, S.Z));
	}
	if (StumpTopMesh)
	{
		const FVector S = StumpTopMesh->GetRelativeScale3D();
		StumpTopMesh->SetRelativeScale3D(FVector((TrunkRadius - 2.f) / 50.f, (TrunkRadius - 2.f) / 50.f, S.Z));
	}
}

float AChoppableTree::ServerNow() const
{
	const UWorld* World = GetWorld();
	if (!World)
	{
		return 0.f;
	}
	if (const AGameStateBase* GS = World->GetGameState())
	{
		return static_cast<float>(GS->GetServerWorldTimeSeconds());
	}
	return World->GetTimeSeconds();
}

float AChoppableTree::StateElapsed() const
{
	return FMath::Max(0.f, ServerNow() - StateStartServerTime);
}

void AChoppableTree::SetTreeState(ETreeState NewState)
{
	if (!HasAuthority())
	{
		return;
	}
	TreeState = NewState;
	StateStartServerTime = ServerNow();
	ApplyStateVisuals(0.f, true);
	UpdateTickNeed();
	ForceNetUpdate();
}

void AChoppableTree::OnRep_TreeState()
{
	if (!bVisualsReady)
	{
		return; // BeginPlay applies it
	}
	// Effects (fall sound) only when we are seeing the change as it happens, not when joining late
	const float Elapsed = StateElapsed();
	ApplyStateVisuals(Elapsed, Elapsed < 1.f);
	UpdateTickNeed();
}

void AChoppableTree::UpdateTickNeed()
{
	const bool bNeed = TreeState == ETreeState::Falling || TreeState == ETreeState::Regrowing || HitWobbleTimer > 0.f;
	SetActorTickEnabled(bNeed);
}

void AChoppableTree::ApplyStateVisuals(float Elapsed, bool bPlayEffects)
{
	const bool bStanding = TreeState == ETreeState::Standing;
	const bool bStumpShown = TreeState == ETreeState::Falling || TreeState == ETreeState::Stump
		|| (TreeState == ETreeState::Regrowing && Elapsed < RegrowDuration * 0.48f);

	if (TreeMesh)
	{
		TreeMesh->SetVisibility(TreeState != ETreeState::Stump);
		if (TreeState == ETreeState::Falling)
		{
			const float T = FMath::Clamp(Elapsed / FallDuration, 0.f, 1.f);
			const float FallDeg = T * T * 86.f;
			const FVector LocalFall = GetActorTransform().InverseTransformVectorNoScale(FallDirWorld);
			TreeMesh->SetRelativeRotation(SavedInitialRot + FRotator(-LocalFall.X * FallDeg, 0.f, LocalFall.Y * FallDeg));
			TreeMesh->SetRelativeScale3D(SavedInitialScale);
		}
		else if (TreeState == ETreeState::Regrowing)
		{
			TreeMesh->SetRelativeRotation(SavedInitialRot);
			const float A = FMath::Clamp(0.05f + Elapsed / RegrowDuration, 0.05f, 1.f);
			TreeMesh->SetRelativeScale3D(SavedInitialScale * A);
		}
		else if (bStanding)
		{
			TreeMesh->SetRelativeRotation(SavedInitialRot);
			TreeMesh->SetRelativeScale3D(SavedInitialScale);
		}
	}
	if (TrunkCollider)
	{
		TrunkCollider->SetCollisionEnabled(bStanding || TreeState == ETreeState::Regrowing ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	if (StumpMesh)
	{
		StumpMesh->SetVisibility(bStumpShown);
		StumpMesh->SetCollisionEnabled(bStumpShown ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	if (StumpTopMesh)
	{
		StumpTopMesh->SetVisibility(bStumpShown);
	}
	if (!bStanding)
	{
		if (WeakSpotMarker)
		{
			WeakSpotMarker->SetVisibility(false);
		}
		if (WeakSpotInner)
		{
			WeakSpotInner->SetVisibility(false);
		}
	}
	if (bPlayEffects && TreeState == ETreeState::Falling && TreeFallSound)
	{
		UGameplayStatics::PlaySoundAtLocation(this, TreeFallSound, GetActorLocation(), 1.0f);
	}
}

void AChoppableTree::ServerFallFinished()
{
	SetTreeState(ETreeState::Stump);
	SpawnFallenLogs();
	GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerStartRegrow, RespawnDelaySeconds, false);
}

void AChoppableTree::ServerStartRegrow()
{
	CurrentHealth = MaxHealth;
	SetTreeState(ETreeState::Regrowing);
	GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerRegrowFinished, RegrowDuration, false);
}

void AChoppableTree::ServerRegrowFinished()
{
	SetTreeState(ETreeState::Standing);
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

int32 AChoppableTree::GetRhythmComboFor(ACH_Prisoner* Chopper) const
{
	const FChopRhythm* R = Rhythm.Find(Chopper);
	return R ? R->Combo : 0;
}

void AChoppableTree::ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir)
{
	if (!HasAuthority() || TreeState != ETreeState::Standing || !Chopper)
	{
		return;
	}
	LastChopper = Chopper;
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Chopper->GetController());

	// F5-06 rhythm, timed on the server clock: rushed swings glance off and cost stamina; swings on the beat stack up
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	// G-03: drop the beats of prisoners who left the game
	for (auto It = Rhythm.CreateIterator(); It; ++It)
	{
		if (!It->Key.IsValid())
		{
			It.RemoveCurrent();
		}
	}
	FChopRhythm& Beat = Rhythm.FindOrAdd(Chopper);
	const double Gap = Now - Beat.LastHit;
	Beat.LastHit = Now;
	if (Gap < RhythmMinGap)
	{
		Beat.Combo = 0;
		float Lost = 0.f;
		if (UCOMP_Stamina* Stamina = Chopper->GetStaminaComponent())
		{
			Lost = Stamina->DrainStamina(RushStaminaPenalty);
		}
		Multicast_OnTreeHit(ImpactPoint, false, WeakSpotRelLoc, WeakSpotRelRot);
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("RITIM BOZULDU! Cok acele vurdun, balta kaydi (-%d dayaniklilik). Tempoyla vur!"), FMath::RoundToInt(Lost > 0.f ? Lost : RushStaminaPenalty))), ENotifySeverity::Warning);
		}
		return;
	}
	Beat.Combo = (Gap <= RhythmMaxGap) ? Beat.Combo + 1 : 0;
	const bool bOnBeat = Beat.Combo >= 2;

	// F5-06 co-op (server): another prisoner chopping this same tree right now -> the fall drops an extra log
	AController* Partner = nullptr;
	const bool bCoop = URYWorkCoopSubsystem::NoteAndCheck(this, Chopper->GetController(), EWorkJobType::Woodcutting, GetActorLocation(),
		URYWorkCoopSubsystem::CoopRadius(EWorkJobType::Woodcutting), URYWorkCoopSubsystem::CoopWindow(EWorkJobType::Woodcutting), &Partner);
	if (bCoop)
	{
		bCoopFell = true;
		CoopChoppers.AddUnique(Chopper);
		if (ACH_Prisoner* PartnerPawn = Partner ? Cast<ACH_Prisoner>(Partner->GetPawn()) : nullptr)
		{
			CoopChoppers.AddUnique(PartnerPawn);
		}
	}

	const FVector WeakWorld = RootPivot->GetComponentTransform().TransformPosition(WeakSpotRelLoc);
	const bool bIsCritical = WeakSpotMarker && WeakSpotMarker->IsVisible() && FVector::Dist(ImpactPoint, WeakWorld) <= WeakSpotRadius;
	const int32 Damage = (bIsCritical ? 2 : 1) + (bOnBeat ? 1 : 0);

	CurrentHealth = FMath::Max(0, CurrentHealth - Damage);

	if (PC)
	{
		const FString BeatText = bOnBeat ? FString::Printf(TEXT(" RITIM x%d (+1)"), Beat.Combo) : FString();
		const FString CoopText = bCoop ? URYWorkCoopSubsystem::CoopSuffix(CoopExtraLogs, Partner) + TEXT(" devrilince kutuk") : FString();
		if (CurrentHealth <= 0)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("AGAC DEVRILIYOR! Kutukleri topla!") + CoopText));
		}
		else if (bIsCritical)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("KRITIK VURUS (2x)! Kalan: %d/%d"), CurrentHealth, MaxHealth) + BeatText + CoopText));
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Kut! Kalan: %d/%d (Sari nokta = 2x, tempolu vur = +1)"), CurrentHealth, MaxHealth) + BeatText + CoopText));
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
		FallDirWorld = FallDir;
		bKnockbackApplied = false;
		Rhythm.Reset(); // nobody keeps a beat on a falling tree
		SetTreeState(ETreeState::Falling);
		GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerFallFinished, FallDuration, false);

		// 18% chance to discover a hidden contraband Gold Watch inside the hollow trunk
		if (FMath::FRand() <= 0.18f)
		{
			if (PC)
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
	UpdateTickNeed();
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
	const int32 Extra = bCoopFell ? FMath::Max(0, CoopExtraLogs) : 0;
	const int32 Count = FMath::Clamp(LogsToSpawn + Extra, 1, 6);
	LastLogsDropped = Count;
	if (Extra > 0)
	{
		for (const TWeakObjectPtr<ACH_Prisoner>& Who : CoopChoppers)
		{
			if (APC_PrisonerController* WhoPC = Who.IsValid() ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
			{
				WhoPC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
					TEXT("Agaci birlikte devirdiniz! %d kutuk dustu [CO-OP BONUSU! +%d kutuk]"), Count, Extra)), ENotifySeverity::Success);
			}
		}
	}
	bCoopFell = false;
	CoopChoppers.Reset();
	Rhythm.Reset();
	FCollisionQueryParams TraceParams(SCENE_QUERY_STAT(FallenLogGroundTrace), false);
	TraceParams.AddIgnoredActor(this);
	FCollisionObjectQueryParams ObjParams;
	ObjParams.AddObjectTypesToQuery(ECC_WorldStatic);
	ObjParams.AddObjectTypesToQuery(ECC_WorldDynamic);

	// G-03: the logs lie apart, along the fallen trunk and a little to either side of it in turn
	const FVector Side = FVector::CrossProduct(FVector::UpVector, FallDirWorld).GetSafeNormal();
	for (int32 i = 0; i < Count; ++i)
	{
		const float Dist = 140.f + static_cast<float>(i) * 125.f;
		const float Offset = ((i % 2 == 0) ? 1.f : -1.f) * FMath::FRandRange(35.f, 70.f);
		const FVector ProbeXY = BaseLoc + FallDirWorld * Dist + Side * Offset;
		FVector SpawnLoc = ProbeXY + FVector(0.f, 0.f, 45.f);
		FRotator SpawnRot = FallDirWorld.Rotation() + FRotator(0.f, FMath::FRandRange(-20.f, 20.f), 0.f);

		// F4-11: Trace onto terrain so logs sit flush on slopes instead of floating/clipping in a flat line.
		FHitResult GroundHit;
		if (GetWorld()->LineTraceSingleByObjectType(GroundHit, ProbeXY + FVector(0.f, 0.f, 300.f), ProbeXY - FVector(0.f, 0.f, 600.f), ObjParams, TraceParams))
		{
			SpawnLoc = GroundHit.ImpactPoint + GroundHit.ImpactNormal * 18.f;
			const FVector YawDir = FRotator(0.f, FMath::FRandRange(-20.f, 20.f), 0.f).RotateVector(FallDirWorld);
			SpawnRot = FRotationMatrix::MakeFromZX(GroundHit.ImpactNormal, YawDir).Rotator();
		}

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		GetWorld()->SpawnActor<AFallenLogPickup>(AFallenLogPickup::StaticClass(), SpawnLoc, SpawnRot, Params);
	}
}

void AChoppableTree::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	// 1) Hit wobble shake (standing only)
	if (HitWobbleTimer > 0.f)
	{
		HitWobbleTimer = FMath::Max(0.f, HitWobbleTimer - DeltaTime);
		if (TreeMesh && TreeState == ETreeState::Standing)
		{
			const float Wobble = FMath::Sin(HitWobbleTimer * 55.f) * (HitWobbleTimer / 0.28f) * 4.5f;
			TreeMesh->SetRelativeRotation(SavedInitialRot + FRotator(Wobble, 0.f, Wobble * 0.7f));
			if (HitWobbleTimer <= 0.f)
			{
				TreeMesh->SetRelativeRotation(SavedInitialRot);
			}
		}
	}

	// 2) Fall and regrowth follow the replicated state clock, so every machine shows the same moment
	if (TreeState == ETreeState::Falling || TreeState == ETreeState::Regrowing)
	{
		const float Elapsed = StateElapsed();
		ApplyStateVisuals(Elapsed, false);
		if (TreeState == ETreeState::Falling && HasAuthority() && !bKnockbackApplied)
		{
			const float T = FMath::Clamp(Elapsed / FallDuration, 0.f, 1.f);
			if (T * T * 86.f >= 42.f)
			{
				CheckFallingTreeKnockback();
			}
		}
	}

	UpdateTickNeed();
}
