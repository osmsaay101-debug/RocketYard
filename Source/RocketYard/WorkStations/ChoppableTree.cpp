#include "WorkStations/ChoppableTree.h"
#include "WorkStations/TreeDebris.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_SeaJunk.h"
#include "Player/COMP_Stamina.h"
#include "WorkStations/RYWorkCoopSubsystem.h"
#include "WorkStations/CaveOddity.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYMatchStats.h"
#include "Core/RYEconomy.h"
#include "Core/RYTrade.h"
#include "Environment/SeaWaterVolume.h"
#include "Tactile/RYTactileFX.h"
#include "Components/StaticMeshComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SphereComponent.h"
#include "Components/MaterialBillboardComponent.h"
#include "ProceduralMeshComponent.h"
#include "Materials/Material.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInterface.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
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

	// it lies along X, 115 cm long
	static ConstructorHelpers::FObjectFinder<UStaticMesh> LogFinder(TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Log.SM_Nature_Log"));
	LogMesh->SetStaticMesh(LogFinder.Object);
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
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	const float ServerNowSec = GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : (GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f);
	if (HasAuthority())
	{
		// G-15: only the server ends the log's life (it replicates the end); the clients blink by its clock
		SetLifeSpan(LifeSpanSeconds);
		ExpireServerTime = ServerNowSec + LifeSpanSeconds;
	}
	// G-03: no ticking while the log just lies there; only its last seconds blink (only where it is drawn)
	SetActorTickEnabled(false);
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const float BlinkIn = (ExpireServerTime > 0.f ? ExpireServerTime - ServerNowSec : LifeSpanSeconds) - BlinkLeadSeconds;
	if (BlinkIn > 0.f)
	{
		GetWorldTimerManager().SetTimer(BlinkTimer, this, &AFallenLogPickup::StartBlinking, BlinkIn, false);
	}
	else
	{
		StartBlinking();
	}
}

void AFallenLogPickup::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFallenLogPickup, ExpireServerTime);
}

void AFallenLogPickup::StartBlinking()
{
	SetActorTickEnabled(true);
}

void AFallenLogPickup::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	const float Remaining = (ExpireServerTime > 0.f && GS) ? ExpireServerTime - static_cast<float>(GS->GetServerWorldTimeSeconds()) : GetLifeSpan();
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
	return FText::FromString(TEXT("[E] Kütüğü Al (+1 Odun)"));
}

void AFallenLogPickup::CollectByPrisoner(ACH_Prisoner* Prisoner)
{
	// G-03: a fallen log is anyone's (the F4-11 ten-second claim of the feller is gone)
	// G-15: a knocked-down prisoner or an admin watching as a spectator picks nothing up
	if (!IsValid(Prisoner) || bCollected || Prisoner->IsTased() || Prisoner->IsAdminSpectating())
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
	RYStats::Add(Prisoner, ERYStat::Wood, WoodItem.Quantity); // G-173

	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("+%d Odun toplandı!"), WoodItem.Quantity)), ENotifySeverity::Success);
	}

	Destroy();
}

// ============================================================================
// AChoppableTree
// ============================================================================

namespace
{
	/** The tree shakes this long after a blow */
	constexpr float WobbleSeconds = 0.55f;
	/** The part of the fall in which the trunk comes down; the rest of the time it lies there */
	constexpr float FallTouchDown = 0.8f;
}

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
	StumpMesh->SetCollisionProfileName(TEXT("BlockAll"));
	StumpMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	StumpMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> StumpFinder(TEXT("/Game/Art/MainIsland/Nature/SM_Nature_Stump.SM_Nature_Stump"));
	StumpMesh->SetStaticMesh(StumpFinder.Object);

	static ConstructorHelpers::FObjectFinder<USoundBase> ChopSfx(TEXT("/Game/Audio/Environment/SC_Wood_Chop.SC_Wood_Chop"));
	if (ChopSfx.Succeeded())
	{
		ChopHitSound = ChopSfx.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> FallSfx(TEXT("/Game/Audio/Environment/SC_Tree_Fall.SC_Tree_Fall"));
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
	DOREPLIFETIME(AChoppableTree, NotchHeight);
	DOREPLIFETIME(AChoppableTree, NotchYaw);
	DOREPLIFETIME(AChoppableTree, bSawn);
	DOREPLIFETIME(AChoppableTree, SparkAt);
}

void AChoppableTree::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		CurrentHealth = MaxHealth; // G-15: a late joiner keeps the replicated damage (and its notch)
	}
	SavedInitialLoc = TreeMesh ? TreeMesh->GetRelativeLocation() : FVector::ZeroVector;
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
	if (TreeMesh && TreeMesh->GetStaticMesh())
	{
		TreeHeightCm = FMath::Max(200.f, TreeMesh->Bounds.BoxExtent.Z * 2.f);
	}

	// A late joiner may already have a felled tree's state here (replicated before BeginPlay)
	bVisualsReady = true;
	LoadChopArt();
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
		StumpMesh->SetRelativeScale3D(FVector(TrunkRadius / 30.f, TrunkRadius / 30.f, S.Z));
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
			PrepareFall();
			const FVector LocalFall = GetActorTransform().InverseTransformVectorNoScale(FallDirWorld).GetSafeNormal2D();
			const FQuat Tilt(FVector::CrossProduct(FVector::UpVector, LocalFall), FMath::DegreesToRadians(FallAngle(Elapsed)));
			TreeMesh->SetRelativeLocationAndRotation(FallHinge + Tilt.RotateVector(SavedInitialLoc - FallHinge), Tilt * SavedInitialRot.Quaternion());
			TreeMesh->SetRelativeScale3D(SavedInitialScale);
		}
		else if (TreeState == ETreeState::Regrowing)
		{
			TreeMesh->SetRelativeLocationAndRotation(SavedInitialLoc, SavedInitialRot);
			const float A = FMath::Clamp(0.05f + Elapsed / RegrowDuration, 0.05f, 1.f);
			TreeMesh->SetRelativeScale3D(SavedInitialScale * A);
		}
		else if (bStanding)
		{
			TreeMesh->SetRelativeLocationAndRotation(SavedInitialLoc, SavedInitialRot);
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
	if (bPlayEffects && TreeState == ETreeState::Falling && TreeFallSound && URYTactileFX::ShowsCosmetics(this))
	{
		UGameplayStatics::PlaySoundAtLocation(this, TreeFallSound, GetActorLocation(), 1.0f);
	}
	if (TreeState == ETreeState::Standing)
	{
		bFallThudDone = false;
		bFallPrepared = false;
	}
	// the crown has hit the ground (Tick plays it at the moment it lands; here only if that was missed)
	if (bPlayEffects && TreeState == ETreeState::Stump && !bFallThudDone)
	{
		bFallThudDone = true;
		PlayFallImpactFx();
	}
	UpdateNotchVisual();
	UpdateSparkVisual();
}

void AChoppableTree::ServerFallFinished()
{
	SweepTrunk(FallDuration); // G-212: a server that stood still for a moment has missed the end of the fall
	SetTreeState(ETreeState::Stump);
	SpawnFallenLogs();
	GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerStartRegrow, RespawnDelaySeconds, false);
}

void AChoppableTree::ServerStartRegrow()
{
	CurrentHealth = MaxHealth;
	SawnHealth = 0.f;
	BlowSum = FVector::ZeroVector;
	SetTreeState(ETreeState::Regrowing);
	GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerRegrowFinished, RegrowDuration, false);
}

void AChoppableTree::ServerRegrowFinished()
{
	NotchHeight = 0.f; // a young tree has no notch
	SetTreeState(ETreeState::Standing);
}

void AChoppableTree::ApplyAxeHit(ACH_Prisoner* Chopper, const FVector& ImpactPoint, const FVector& SwingDir)
{
	// Who: the server only (BlueprintAuthorityOnly), for an upright prisoner. How far: the swing hits from the server's
	// own camera trace (range-limited); tests call this straight with a hit point.
	if (!HasAuthority() || TreeState != ETreeState::Standing || !IsValid(Chopper) || Chopper->IsTased())
	{
		return;
	}
	NoteChopper(Chopper);

	// G-68: a blow on the sparkle counts for two; the server judges it from its own camera ray
	const bool bSpark = IsSparkHit(ImpactPoint, SwingDir);
	// G-82: a better axe bites deeper; the level is the server's own
	const float Bite = (bSpark ? FMath::Max(1, SparkBlows) : 1) * UCOMP_PrisonerTools::GetChopPower(Chopper->GetToolLevel(UCOMP_PrisonerTools::Axe));
	NoteBlow(SwingDir, FMath::Min(Bite, CurrentHealth));
	CurrentHealth -= Bite;
	CurrentHealth = CurrentHealth < 0.01f ? 0.f : CurrentHealth;
	StartNotch(ImpactPoint, Chopper, false);
	UpdateNotchVisual(); // the host gets no OnRep

	// The first blow brings the sparkle out beside the cut; a blow on it, or the cut growing over it, moves it along the lip
	if (CurrentHealth <= 0 || SparkAt.IsZero() || bSpark || IsSparkCutAway())
	{
		PlaceSpark(); // a felled tree has none
	}

	Multicast_OnTreeHit(ImpactPoint, CurrentHealth <= 0 ? 3 : (bSpark ? 1 : 0), Chopper);
	if (CurrentHealth <= 0)
	{
		Fell(SwingDir);
	}
}

void AChoppableTree::NoteChopper(ACH_Prisoner* Chopper)
{
	LastChopper = Chopper;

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
}

float AChoppableTree::CutHeight(const FVector& At, bool bSaw) const
{
	// A saw is held with both arms: not so low and not so high that they no longer reach
	return FMath::Clamp(static_cast<float>(At.Z - GetActorLocation().Z), bSaw ? 74.f : 55.f, bSaw ? 104.f : 130.f);
}

void AChoppableTree::StartNotch(const FVector& ImpactPoint, const ACH_Prisoner* Chopper, bool bSaw)
{
	// G-15: the first chop that counts sets where the notch is cut: at the blow's height, on the chopper's side
	if (NotchHeight <= 0.f)
	{
		NotchHeight = CutHeight(ImpactPoint, bSaw);
		const FVector LocalToChopper = GetActorTransform().InverseTransformVectorNoScale(Chopper->GetActorLocation() - GetActorLocation());
		NotchYaw = FMath::RadiansToDegrees(FMath::Atan2(LocalToChopper.Y, LocalToChopper.X));
		bSawn = bSaw;
	}
}

void AChoppableTree::NoteBlow(const FVector& Dir, float Wood)
{
	BlowSum += Dir.GetSafeNormal2D() * FMath::Max(0.f, Wood);
}

void AChoppableTree::Fell(const FVector& Dir)
{
	FallDirWorld = FRYTrunkFall::Weigh(BlowSum, Dir, LastBlowWeight); // G-212
	SweptTo = 0.f;
	bSwept = false;
	Struck.Reset();
	SetTreeState(ETreeState::Falling);
	GetWorldTimerManager().SetTimer(StateTimer, this, &AChoppableTree::ServerFallFinished, FallDuration, false);
}

void AChoppableTree::Multicast_OnTreeHit_Implementation(const FVector& ImpactPoint, uint8 Kind, ACH_Prisoner* Chopper)
{
	const bool bShow = URYTactileFX::ShowsCosmetics(this);
	if (bShow)
	{
		HitWobbleTimer = WobbleSeconds; // the shake is only for eyes
		const FVector Away = Chopper ? GetActorTransform().InverseTransformVectorNoScale(GetActorLocation() - Chopper->GetActorLocation()).GetSafeNormal2D() : FVector::ForwardVector;
		WobbleAxis = FVector::CrossProduct(FVector::UpVector, Away).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
		WobbleSize = (Kind == 1 ? 1.5f : 1.f) * (0.7f + 0.9f * GetNotchDepth());
		UpdateTickNeed();
	}
	LastHitFXTime = GetWorld() ? GetWorld()->GetTimeSeconds() : -1.f;
	if (!bShow)
	{
		return;
	}
	if (ChopHitSound && Kind != 4)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ChopHitSound, ImpactPoint, 1.f, FMath::FRandRange(0.94f, 1.04f));
	}
	PlayChopFx(ImpactPoint, Kind, Chopper);
}

// ---------------------------------------------------------------- G-212: who is under it

FVector FRYTrunkFall::Weigh(const FVector& Blows, const FVector& Last, double LastWeight)
{
	const FVector Late = Last.GetSafeNormal2D();
	const FVector All = FVector(Blows.X, Blows.Y, 0.0) + Late * FMath::Max(0.0, LastWeight);
	return All.SizeSquared() > 0.0625 ? All.GetSafeNormal() : Late.IsZero() ? FVector::ForwardVector : Late;
}

void FRYTrunkFall::At(double Degrees, FVector& OutRoot, FVector& OutTip) const
{
	double Sin, Cos;
	FMath::SinCos(&Sin, &Cos, FMath::DegreesToRadians(Degrees));
	OutRoot = Hinge + (FVector::UpVector * Sin - Dir * Cos) * Back;
	OutTip = OutRoot + (FVector::UpVector * Cos + Dir * Sin) * Length;
}

bool FRYTrunkFall::Meets(double FromDegrees, double ToDegrees, const FVector& Middle, double HalfHeight, double BodyRadius) const
{
	const FVector Upright(0.0, 0.0, FMath::Max(0.0, HalfHeight - BodyRadius));
	const int32 Pieces = FMath::Clamp(FMath::CeilToInt32(FMath::Abs(ToDegrees - FromDegrees) / 2.0), 1, 60); // the thin end moves less than its own thickness in one
	for (int32 i = 0; i <= Pieces; ++i)
	{
		FVector RootEnd, TipEnd, OnTrunk, OnBody;
		At(FMath::Lerp(FromDegrees, ToDegrees, static_cast<double>(i) / Pieces), RootEnd, TipEnd);
		FMath::SegmentDistToSegmentSafe(RootEnd, TipEnd, Middle - Upright, Middle + Upright, OnTrunk, OnBody);
		const double Thick = Radius * (1.0 - 0.5 * FVector::Dist(RootEnd, OnTrunk) / FMath::Max(1.0, Length));
		if (FVector::DistSquared(OnTrunk, OnBody) <= FMath::Square(Thick + BodyRadius))
		{
			return true;
		}
	}
	return false;
}

FVector FRYTrunkFall::SideOf(const FVector& Point) const
{
	const FVector Right = FVector::CrossProduct(FVector::UpVector, Dir);
	return FVector::DotProduct(Point - Hinge, Right) < 0.0 ? -Right : Right;
}

FRYTrunkFall AChoppableTree::TrunkNow() const
{
	// The same hinge, side and size as the tree everybody sees (ApplyStateVisuals)
	const bool bCut = NotchHeight > 0.f && bTrunkMeasured;
	FRYTrunkFall Out;
	Out.Hinge = GetActorTransform().TransformPosition(FallHinge);
	Out.Dir = FVector(FallDirWorld).GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	Out.Back = bCut ? CutRadius * 0.9 : 0.0;
	Out.Radius = bCut ? FMath::Min(CutRadius * (TreeRest() * GetActorTransform()).GetScale3D().X, 45.0) : TrunkSurfaceRadius;
	Out.Length = FMath::Max(100.0, TreeHeightCm - (Out.Hinge.Z - GetActorLocation().Z)) * TrunkPart;
	return Out;
}

void AChoppableTree::SweepTrunk(float Elapsed)
{
	if (!HasAuthority() || bSwept || TreeState != ETreeState::Falling || !GetWorld())
	{
		return;
	}
	constexpr float Down = FallDuration * FallTouchDown;
	const float From = SweptTo;
	SweptTo = FMath::Max(From, FallAngle(FMath::Min(Elapsed, Down)));
	bSwept = Elapsed >= Down; // it lies: nobody stumbles over it any more

	const FRYTrunkFall Trunk = TrunkNow();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// The one who felled it is a prisoner like the others: only the trunk's own way counts
		ACH_Prisoner* Who = *It;
		const UCapsuleComponent* Body = Who->GetCapsuleComponent();
		if (Struck.Contains(Who) || !Body || !Trunk.Meets(From, SweptTo, Who->GetActorLocation(), Body->GetScaledCapsuleHalfHeight(), Body->GetScaledCapsuleRadius()))
		{
			continue;
		}
		Struck.Add(Who);
		if (UCOMP_SeaJunk* Knock = Who->GetSeaJunk())
		{
			Knock->Fling(PushOut(*Who, Trunk.SideOf(Who->GetActorLocation())), KnockSeconds, TEXT("AĞAÇ ÜSTÜNE DÜŞTÜ!")); // refuses who sits, lies already or flies as an admin
		}
	}
}

FVector AChoppableTree::PushOut(const ACH_Prisoner& Who, const FVector& Aside) const
{
	const UWorld* World = GetWorld();
	const float Radius = Who.GetCapsuleComponent()->GetScaledCapsuleRadius();
	const float Half = Who.GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const float Pull = FMath::Max(100.f, -Who.GetCharacterMovement()->GetGravityZ());
	const float InAir = 2.f * PushUp / Pull;
	const FVector From = Who.GetActorLocation();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(TreePush), false, &Who);

	auto IsSafe = [&](const FVector& Push)
	{
		// The way there, from the knees up: what is lower he stumbles over, and a gentle slope is no wall
		const FVector End = From + Push * InAir + Push.GetSafeNormal() * 40.0; // he slides a little
		const FVector Knees(0.0, 0.0, Half * 0.4f);
		FHitResult Hit;
		if (World->SweepSingleByChannel(Hit, From + Knees, End + Knees, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius, FMath::Max(Radius, Half * 0.6f)), Params))
		{
			return false;
		}
		// Ground about as high as here, dry, with room for him
		if (!ARYTreeDebris::FindGround(World, End, Half * 0.5f, Half + 150.f, Hit, this) || USeaWaterLibrary::IsPointInWater(this, Hit.ImpactPoint + FVector(0.0, 0.0, 20.0)))
		{
			return false;
		}
		const FVector Lies = Hit.ImpactPoint + FVector(0.0, 0.0, Half + 12.f);
		return !World->OverlapBlockingTestByChannel(Lies, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(Radius * 0.9f, FMath::Max(Radius * 0.9f, Half * 0.8f)), Params);
	};
	for (const float Part : { 1.f, 0.6f })
	{
		for (const float Way : { 1.f, -1.f }) // his own side of the trunk first
		{
			const FVector Push = Aside * (PushSide * Part * Way);
			if (IsSafe(Push))
			{
				return Push + FVector(0.0, 0.0, PushUp);
			}
		}
	}
	return FVector(0.0, 0.0, PushUp); // hemmed in: he goes down where he stood
}

int32 AChoppableTree::CountLogs() const
{
	const int32 Coop = bCoopFell ? FMath::Max(0, CoopExtraLogs) : 0;
	const int32 Saw = SawnHealth >= 0.5f * MaxHealth ? FMath::Max(0, SawExtraLogs) : 0; // G-84: the saw wastes less
	return FMath::Clamp(LogsToSpawn + Coop + Saw, 1, 6);
}

void AChoppableTree::SpawnFallenLogs()
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	const FVector BaseLoc = GetActorLocation();
	const int32 Extra = bCoopFell ? FMath::Max(0, CoopExtraLogs) : 0;
	const int32 Count = CountLogs();
	LastLogsDropped = Count;
	if (Extra > 0)
	{
		for (const TWeakObjectPtr<ACH_Prisoner>& Who : CoopChoppers)
		{
			if (APC_PrisonerController* WhoPC = Who.IsValid() ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
			{
				WhoPC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
					TEXT("Ağacı birlikte devirdiniz! %d kütük düştü [CO-OP BONUSU! +%d kütük]"), Count, Extra)), ENotifySeverity::Success);
			}
		}
	}
	bCoopFell = false;
	CoopChoppers.Reset();

	// G-03: the logs lie apart, along the fallen trunk and a little to either side of it in turn
	for (int32 i = 0; i < Count; ++i)
	{
		const FTransform Place = LogPlace(FallDirWorld, i, ((i % 2 == 0) ? 1.f : -1.f) * FMath::FRandRange(35.f, 70.f), FMath::FRandRange(-20.f, 20.f));
		FInventoryItemData Log;
		Log.ItemId = FName(TEXT("Wood"));
		Log.DisplayName = FText::FromString(TEXT("Odun"));
		Log.QuotaValue = 1;
		// G-89: a piece of goods. Its long side is Y, the place is along X
		if (ACaveOddity* Piece = ACaveOddity::PopGoods(GetWorld(), Log, Place.GetLocation(), FVector::ZeroVector))
		{
			Piece->LayDown(FTransform(Place.GetRotation() * FQuat(FVector::UpVector, UE_HALF_PI), Place.GetLocation()), nullptr);
		}
	}
}

FTransform AChoppableTree::LogPlace(const FVector& Dir, int32 Index, float Offset, float Turn) const
{
	// the log's middle is this high when it lies on flat ground, and its ends are this far out
	constexpr float Radius = 15.5f;
	constexpr float HalfLength = 46.f;
	const FVector Along = Dir.GetSafeNormal2D(UE_SMALL_NUMBER, FVector::ForwardVector);
	const FVector Side = FVector::CrossProduct(FVector::UpVector, Along);
	const FVector Axis = FRotator(0.f, Turn, 0.f).RotateVector(Along);

	// A cliff edge, a boulder or a bush is no place for a log: it looks beside it and nearer to the stump
	const FVector2D Shifts[] = { FVector2D(0.f, 1.f), FVector2D(0.f, -1.f), FVector2D(-55.f, 1.f), FVector2D(-55.f, -1.f), FVector2D(50.f, 1.f), FVector2D(0.f, 2.6f),
		FVector2D(0.f, -2.6f), FVector2D(-110.f, 1.6f), FVector2D(-110.f, -1.6f), FVector2D(-190.f, 2.2f), FVector2D(-190.f, -2.2f), FVector2D(-300.f, 3.f), FVector2D(-300.f, -3.f) };
	FTransform Best(Axis.Rotation(), GetActorLocation() + Along * 140.f + Side * Offset + FVector(0.f, 0.f, Radius));
	float BestFault = TNumericLimits<float>::Max();
	for (const FVector2D& Shift : Shifts)
	{
		const FVector Middle = GetActorLocation() + Along * FMath::Max(95.f, 140.f + Index * 125.f + static_cast<float>(Shift.X)) + Side * Offset * Shift.Y;
		FVector Points[3];
		FVector Normal = FVector::ZeroVector;
		float Fault = 0.f;
		for (int32 p = 0; p < 3; ++p)
		{
			Points[p] = Middle + Axis * HalfLength * (p - 1);
			FHitResult Hit;
			if (!ARYTreeDebris::FindGround(GetWorld(), Points[p], 300.f, 900.f, Hit, this))
			{
				Fault += 1000.f;
				continue;
			}
			Points[p].Z = Hit.ImpactPoint.Z;
			Normal += FVector(Hit.ImpactNormal);
			// a small thing lies there (the ground itself is one big mesh)
			Fault += Hit.GetComponent()->Bounds.SphereRadius < 600.f ? 60.f : 0.f;
			Fault += FMath::Max(0.f, FMath::Abs(static_cast<float>(Points[p].Z - GetActorLocation().Z)) - 260.f);
		}
		const float Bend = static_cast<float>(Points[1].Z - 0.5 * (Points[0].Z + Points[2].Z));
		const float Rise = FMath::Abs(static_cast<float>(Points[2].Z - Points[0].Z));
		Fault += FMath::Max(0.f, FMath::Abs(Bend) - 5.f) * 4.f + FMath::Max(0.f, Rise - 60.f);
		if (Fault < BestFault)
		{
			BestFault = Fault;
			const FVector Lie = (Points[2] - Points[0]).GetSafeNormal(UE_SMALL_NUMBER, Axis);
			const FMatrix Pose = FRotationMatrix::MakeFromXZ(Lie, Normal.GetSafeNormal(UE_SMALL_NUMBER, FVector::UpVector));
			// on a hump the middle carries it
			const FVector Foot = (Points[0] + Points[2]) * 0.5f + FVector(0.f, 0.f, FMath::Max(0.f, Bend));
			Best = FTransform(Pose.ToQuat(), Foot + Pose.GetUnitAxis(EAxis::Z) * Radius);
		}
		if (Fault <= 0.f)
		{
			break;
		}
	}
	return Best;
}

TArray<FTransform> AChoppableTree::Debug_LogPlaces(float Yaw) const
{
	TArray<FTransform> Out;
	for (int32 i = 0; i < LogsToSpawn; ++i)
	{
		Out.Add(LogPlace(FRotator(0.f, Yaw, 0.f).Vector(), i, (i % 2 == 0) ? 52.f : -52.f, 0.f));
	}
	return Out;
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
			const float Left = HitWobbleTimer / WobbleSeconds;
			const float Shake = FMath::Sin((WobbleSeconds - HitWobbleTimer) * 34.f) * Left * Left * WobbleSize;
			TreeMesh->SetRelativeRotation(FQuat(WobbleAxis, FMath::DegreesToRadians(Shake)) * SavedInitialRot.Quaternion());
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
		if (TreeState == ETreeState::Falling)
		{
			SweepTrunk(Elapsed); // G-212, server
			if (!bFallThudDone && Elapsed >= FallDuration * FallTouchDown)
			{
				bFallThudDone = true;
				PlayFallImpactFx();
			}
		}
	}

	UpdateTickNeed();
}

// ============================================================================
// G-68: the cut (a real hole in the trunk), the marks, the sparkle, the chips and the fall
// ============================================================================

namespace
{
	const TCHAR* const CutTreeMaterialPath = TEXT("/Game/Art/MainIsland/Nature/Chop/M_Chop_TreeCut.M_Chop_TreeCut");
	const TCHAR* const FreshWoodPath = TEXT("/Game/Art/MainIsland/Nature/Chop/M_Chop_FreshWood.M_Chop_FreshWood");
	const TCHAR* const SparkMaterialPath = TEXT("/Game/Art/MainIsland/Nature/Chop/M_Chop_Spark.M_Chop_Spark");
	const TCHAR* const ScarMeshPath = TEXT("/Game/Art/MainIsland/Nature/Chop/SM_Chop_Scar.SM_Chop_Scar");
	const TCHAR* const PileMeshPath = TEXT("/Game/Art/Tools/ChainSaw/SM_ChainSaw_Pile.SM_ChainSaw_Pile");
	const TCHAR* const CuttableParent = TEXT("M_Dorm_Foliage");

	/** The upper face of the cut slopes steeply, the lower one is nearly flat */
	constexpr float CutTanU = 0.72f;
	constexpr float CutTanL = 0.24f;
	/** G-84: a saw leaves a slit that hardly opens */
	constexpr float SawTanU = 0.085f;
	constexpr float SawTanL = 0.02f;
	/** The tree goes over with this much of the way through (the rest tears) */
	constexpr float BreakDepth = 0.875f;
	constexpr int32 MaxScars = 10;

	/** The trunk mesh has no collision (no canopy walls): queries are on only while this lives; it blocks nothing */
	struct FTrunkQuery
	{
		UStaticMeshComponent* Mesh = nullptr;
		bool bToggled = false;
		explicit FTrunkQuery(UStaticMeshComponent* InMesh) : Mesh(InMesh)
		{
			if (Mesh && Mesh->GetStaticMesh() && Mesh->GetCollisionEnabled() == ECollisionEnabled::NoCollision)
			{
				bToggled = true;
				Mesh->SetCanEverAffectNavigation(false);
				Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
				Mesh->SetGenerateOverlapEvents(false);
				Mesh->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			}
		}
		~FTrunkQuery()
		{
			if (bToggled)
			{
				Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			}
		}
		/** A ray in the mesh's own space */
		bool Ray(const FVector& From, const FVector& To, FVector& OutAt, FVector* OutNormal = nullptr) const
		{
			if (!Mesh || !Mesh->GetStaticMesh())
			{
				return false;
			}
			const FTransform& Xf = Mesh->GetComponentTransform();
			FHitResult Hit;
			FCollisionQueryParams Params(SCENE_QUERY_STAT(TreeBark), true);
			if (!Mesh->LineTraceComponent(Hit, Xf.TransformPosition(From), Xf.TransformPosition(To), Params))
			{
				return false;
			}
			OutAt = Xf.InverseTransformPosition(Hit.ImpactPoint);
			if (OutNormal)
			{
				*OutNormal = Xf.InverseTransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal();
			}
			return true;
		}
	};

	/** Gathers flat-shaded pieces for one procedural section */
	struct FCutMesh
	{
		TArray<FVector> V;
		TArray<int32> I;
		TArray<FVector> N;
		TArray<FVector2D> UV;
		TArray<FLinearColor> C;
		TArray<FProcMeshTangent> T;

		/** One triangle that is seen from the side Out points to */
		void Tri(FVector A, FVector B, FVector D, const FVector& Out, const FLinearColor& Color, const FVector& Across, const FVector& Along, float FibreScale)
		{
			FVector Normal = FVector::CrossProduct(D - A, B - A);
			if (FVector::DotProduct(Normal, Out) < 0.f)
			{
				Swap(B, D);
				Normal = -Normal;
			}
			if (!Normal.Normalize(1.e-6f))
			{
				return;
			}
			const int32 Base = V.Num();
			for (const FVector& P : { A, B, D })
			{
				V.Add(P);
				N.Add(Normal);
				UV.Emplace(FVector::DotProduct(P, Across) / 25.f, FVector::DotProduct(P, Along) / FibreScale);
				C.Add(Color);
				T.Emplace((Across - Normal * FVector::DotProduct(Across, Normal)).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector), false);
			}
			I.Append({ Base, Base + 1, Base + 2 });
		}
		void Quad(const FVector& A, const FVector& B, const FVector& D, const FVector& E, const FVector& Out, const FLinearColor& Color, const FVector& Across, const FVector& Along, float FibreScale)
		{
			Tri(A, B, D, Out, Color, Across, Along, FibreScale);
			Tri(A, D, E, Out, Color, Across, Along, FibreScale);
		}
	};
}

void AChoppableTree::LoadChopArt()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	ChopArt.Reset();
	for (const TCHAR* Path : { CutTreeMaterialPath, FreshWoodPath, SparkMaterialPath, ScarMeshPath, PileMeshPath })
	{
		ChopArt.Add(LoadObject<UObject>(nullptr, Path));
	}
	ARYTreeDebris::LoadArt(ChopArt);
}

float AChoppableTree::GetNotchDepth() const
{
	if (NotchHeight <= 0.f || MaxHealth <= 0)
	{
		return 0.f;
	}
	return FMath::Clamp(1.f - CurrentHealth / static_cast<float>(MaxHealth), 0.f, 1.f);
}

void AChoppableTree::OnRep_Notch()
{
	if (bVisualsReady)
	{
		UpdateNotchVisual();
	}
}

void AChoppableTree::OnRep_Spark()
{
	if (bVisualsReady)
	{
		UpdateSparkVisual();
	}
}

FVector AChoppableTree::TrunkAxisPoint(float Height) const
{
	return GetActorLocation() + GetActorUpVector() * Height;
}

FTransform AChoppableTree::TreeRest() const
{
	return FTransform(SavedInitialRot, SavedInitialLoc, SavedInitialScale);
}

bool AChoppableTree::PrepareCutMaterials()
{
	if (CutMids.Num() > 0)
	{
		return true;
	}
	UMaterialInterface* Master = TreeMesh ? LoadObject<UMaterialInterface>(nullptr, CutTreeMaterialPath) : nullptr;
	const int32 Slots = TreeMesh ? TreeMesh->GetNumMaterials() : 0;
	if (!Master || Slots == 0)
	{
		return false;
	}
	for (int32 i = 0; i < Slots; ++i)
	{
		UMaterialInterface* Mat = TreeMesh->GetMaterial(i);
		if (!Mat || !Mat->GetBaseMaterial() || Mat->GetBaseMaterial()->GetName() != CuttableParent)
		{
			return false;
		}
	}
	for (int32 i = 0; i < Slots; ++i)
	{
		UMaterialInterface* Mat = TreeMesh->GetMaterial(i);
		TreeMaterials.Add(Mat);
		for (TArray<TObjectPtr<UMaterialInstanceDynamic>>* Mids : { &CutMids, &LowerMids })
		{
			UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Master, this);
			Mid->K2_CopyMaterialInstanceParameters(Mat, false);
			Mids->Add(Mid);
		}
	}
	LowerTrunk = NewObject<UStaticMeshComponent>(this, TEXT("LowerTrunk"));
	LowerTrunk->SetStaticMesh(TreeMesh->GetStaticMesh());
	LowerTrunk->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LowerTrunk->SetCanEverAffectNavigation(false);
	LowerTrunk->SetupAttachment(RootPivot);
	LowerTrunk->SetRelativeTransform(TreeRest());
	LowerTrunk->SetVisibility(false);
	LowerTrunk->RegisterComponent();
	UMaterialInterface* Wood = LoadObject<UMaterialInterface>(nullptr, FreshWoodPath);
	auto MakeCut = [this, Wood](USceneComponent* Parent, const TCHAR* Name)
	{
		UProceduralMeshComponent* C = NewObject<UProceduralMeshComponent>(this, Name);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->bUseAsyncCooking = false;
		C->SetupAttachment(Parent);
		C->RegisterComponent();
		C->SetMaterial(0, Wood);
		return C;
	};
	CutOnTree = MakeCut(TreeMesh, TEXT("CutOnTree"));
	CutOnStump = MakeCut(LowerTrunk, TEXT("CutOnStump"));
	for (int32 i = 0; i < Slots; ++i)
	{
		LowerTrunk->SetMaterial(i, LowerMids[i]);
	}
	return true;
}

bool AChoppableTree::MeasureTrunk()
{
	const FVector Key(NotchHeight, NotchYaw, 1.f);
	if (Key.Equals(TrunkKey, 0.01f))
	{
		return bTrunkMeasured;
	}
	TrunkKey = Key;
	bTrunkMeasured = false;
	const FTransform Rest = TreeRest();
	const float A0 = FMath::DegreesToRadians(NotchYaw);
	CutFront = Rest.InverseTransformVectorNoScale(FVector(FMath::Cos(A0), FMath::Sin(A0), 0.f)).GetSafeNormal2D();
	const FVector Side = FVector::CrossProduct(FVector::UpVector, CutFront);
	const FVector Axis = Rest.InverseTransformPosition(FVector(0.f, 0.f, NotchHeight));
	const FTrunkQuery Trunk(TreeMesh);

	// The trunk leans and bulges: rays across it from the front find where it stands at this height
	float MinOff = 1.e6f, MaxOff = -1.e6f, FrontAtMid = 0.f, BestErr = 1.e6f;
	TArray<TPair<float, float>> Hits;
	for (float Off = -90.f; Off <= 90.f; Off += 4.f)
	{
		FVector At;
		const FVector O = Axis + Side * Off;
		if (Trunk.Ray(O + CutFront * 200.f, O - CutFront * 120.f, At))
		{
			Hits.Emplace(Off, FVector::DotProduct(At - Axis, CutFront));
			MinOff = FMath::Min(MinOff, Off);
			MaxOff = FMath::Max(MaxOff, Off);
		}
	}
	if (Hits.Num() < 3)
	{
		return false;
	}
	CutRadius = FMath::Clamp(0.5f * (MaxOff - MinOff) + 2.f, 7.f, 80.f);
	const float Mid = 0.5f * (MinOff + MaxOff);
	for (const TPair<float, float>& H : Hits)
	{
		if (FMath::Abs(H.Key - Mid) < BestErr)
		{
			BestErr = FMath::Abs(H.Key - Mid);
			FrontAtMid = H.Value;
		}
	}
	CutCentre = Axis + Side * Mid + CutFront * (FrontAtMid - CutRadius);
	bTrunkMeasured = true;
	return true;
}

void AChoppableTree::BuildCut(float Depth, bool bBroken)
{
	// how far the blade is in: a good bite at the first blow, well past the middle at the last
	const float DepthCm = CutDepthCm(Depth);
	LocalNotchDrawnDepthCm = DepthCm;
	const FVector F = CutFront;
	const FVector S = FVector::CrossProduct(FVector::UpVector, F);
	const FVector O = CutCentre + F * (CutRadius - DepthCm);
	const FTrunkQuery Trunk(TreeMesh);
	const float Reach = CutRadius * 3.f + 40.f;

	for (int32 Half = 0; Half < 2; ++Half)
	{
		const bool bUpper = Half == 0;
		UProceduralMeshComponent* Target = bBroken && !bUpper ? CutOnStump.Get() : CutOnTree.Get();
		const int32 Section = bBroken ? 0 : Half;
		if (!Target)
		{
			continue;
		}
		const FVector Out = bUpper ? FVector::DownVector : FVector::UpVector;
		const float Tan = bUpper ? CutOpenUp() : -CutOpenDown();
		FRandomStream Rand(GetTypeHash(GetFName()) + Half * 977);

		// the bites of the blade: shallow scallops, each blow adds some (the older ones stay where they were)
		TArray<FVector4f> Bites;
		const int32 NumBites = bSawn ? 0 : 9 + FMath::RoundToInt(Depth * 22.f);
		for (int32 i = 0; i < NumBites; ++i)
		{
			const float R = Rand.FRandRange(-0.1f, 1.7f) * CutRadius;
			Bites.Emplace(static_cast<float>(CutRadius - R), Rand.FRandRange(-1.f, 1.f) * CutRadius, Rand.FRandRange(5.f, 9.5f), Rand.FRandRange(0.9f, 2.2f));
		}

		const int32 Cols = bBroken ? 64 : 34;
		constexpr int32 Rows = 12;
		const float From = bBroken ? -180.f : -90.f;
		const float Sweep = bBroken ? 360.f : 180.f;
		TArray<FVector> Grid;
		TArray<float> Rim;
		Grid.SetNum((Cols + 1) * (Rows + 1));
		Rim.SetNum(Cols + 1);
		for (int32 c = 0; c <= Cols; ++c)
		{
			const float A = FMath::DegreesToRadians(From + Sweep * c / Cols);
			const float Fwd = FMath::Cos(A);
			const FVector Dir = F * Fwd + S * FMath::Sin(A) + FVector(0.f, 0.f, FMath::Max(0.f, Fwd) * Tan);
			FVector At;
			float Dist = Trunk.Ray(O + Dir * Reach, O, At) ? static_cast<float>((At - O).Size() / Dir.Size()) : -1.f;
			if (Dist <= 0.5f)
			{
				// the ring the trunk would have here
				const FVector2D P(FVector::DotProduct(O - CutCentre, F), 0.f);
				const FVector2D D(Fwd, FMath::Sin(A));
				const float B = FVector2D::DotProduct(P, D);
				Dist = -B + FMath::Sqrt(FMath::Max(1.f, B * B - P.SizeSquared() + CutRadius * CutRadius));
			}
			Rim[c] = Dist;
			for (int32 r = 0; r <= Rows; ++r)
			{
				// the outermost ring is the bark, about two centimetres
				const float Inner = FMath::Max(Dist * 0.6f, Dist - 2.1f);
				const float K = r == Rows ? Dist : Inner * r / (Rows - 1);
				FVector P = O + Dir * K;
				const float Edge = FMath::Clamp((Dist - K) / 3.f, 0.f, 1.f);
				const FVector Rel = P - CutCentre;
				const float X = FVector::DotProduct(Rel, F);
				const float Y = FVector::DotProduct(Rel, S);
				float Dip = 0.f;
				if (Fwd * K > 0.2f)
				{
					for (const FVector4f& B : Bites)
					{
						const float Q = 1.f - (FMath::Square(X - B.X) + FMath::Square(Y - B.Y)) / FMath::Square(B.Z);
						Dip = FMath::Max(Dip, Q * B.W);
					}
				}
				else if (bBroken)
				{
					// torn, not cut: the fibres stand up on the stump and leave holes in the trunk
					const float Tear = FMath::PerlinNoise2D(FVector2D(X * 0.21f + 7.3f, Y * 0.21f + 1.7f)) + 0.5f * FMath::PerlinNoise2D(FVector2D(X * 0.55f, Y * 0.55f + 9.1f));
					Dip = -(2.2f + Tear * 5.5f);
				}
				// into the wood (the fibres of the tear stand out of it)
				P -= Out * Dip * Edge;
				Grid[c * (Rows + 1) + r] = P;
			}
		}

		FCutMesh M;
		for (int32 c = 0; c < Cols; ++c)
		{
			const float A = FMath::DegreesToRadians(From + Sweep * (c + 0.5f) / Cols);
			const bool bTorn = bBroken && FMath::Cos(A) < 0.f;
			for (int32 r = 0; r < Rows; ++r)
			{
				const FVector& P00 = Grid[c * (Rows + 1) + r];
				const FVector& P01 = Grid[c * (Rows + 1) + r + 1];
				const FVector& P10 = Grid[(c + 1) * (Rows + 1) + r];
				const FVector& P11 = Grid[(c + 1) * (Rows + 1) + r + 1];
				const bool bBark = r == Rows - 1;
				const FVector Mid = (P00 + P11) * 0.5f;
				const float FromMiddle = static_cast<float>((Mid - CutCentre).Size2D()) / CutRadius;
				// dark deep in the crease, lighter towards the open side
				const float Deep = bTorn ? 0.8f : FMath::Clamp(0.34f + 0.9f * static_cast<float>(FVector::DotProduct(Mid - O, F)) / FMath::Max(4.f, DepthCm * 0.6f), 0.34f, 1.f);
				// the saw's teeth leave bands across the way it went
				const float Bands = bSawn && !bTorn ? 0.9f + 0.1f * FMath::PerlinNoise1D(static_cast<float>(FVector::DotProduct(Mid, F)) * 0.45f) : 1.f;
				const float Light = Deep * Bands * Rand.FRandRange(0.95f, 1.f);
				const FLinearColor Color(bBark ? 1.f : 0.f, bBark ? FMath::Max(0.6f, Light) : Light, 0.6f * FMath::Clamp(1.4f - FromMiddle * 1.5f, 0.1f, 1.f), 1.f);
				// the grain runs up the trunk: the blade lays it open lengthwise, a tear shows its ends
				M.Quad(P00, P01, P11, P10, Out, Color, S, F, bTorn ? 60.f : 30.f);
			}
		}

		// torn fibres: on the tear they stand up, on the bladed faces thin curls lie along the grain, at the lip some hang loose
		const int32 Splinters = bBroken ? 70 : bSawn ? 6 + FMath::RoundToInt(Depth * 10.f) : 12 + FMath::RoundToInt(Depth * 20.f);
		for (int32 i = 0; i < Splinters; ++i)
		{
			const int32 c = Rand.RandRange(1, Cols - 1);
			const float A = FMath::DegreesToRadians(From + Sweep * c / Cols);
			const float Fwd = FMath::Cos(A);
			const bool bTorn = bBroken && Fwd < 0.05f;
			const bool bLip = !bTorn && (bSawn || Rand.FRand() < 0.55f);
			const float K = Rim[c] * (bLip ? Rand.FRandRange(0.95f, 0.99f) : Rand.FRandRange(bTorn ? 0.05f : 0.3f, 0.85f));
			const FVector Dir = F * Fwd + S * FMath::Sin(A) + FVector(0.f, 0.f, FMath::Max(0.f, Fwd) * Tan);
			const FVector Slope = FVector(F.X, F.Y, Tan).GetSafeNormal();
			const FVector Root = O + Dir * K - Out * (bTorn ? 1.2f : (bLip ? 0.4f : 1.5f));
			FVector Lean;
			float Len;
			if (bTorn)
			{
				Lean = (Out + F * Rand.FRandRange(-0.1f, 0.35f) + S * Rand.FRandRange(-0.2f, 0.2f)).GetSafeNormal();
				Len = Rand.FRandRange(4.f, 11.f);
			}
			else if (bLip)
			{
				// it follows the bark over the edge of the opening
				Lean = (Out * Rand.FRandRange(0.5f, 1.f) + S * Rand.FRandRange(-0.9f, 0.9f) + Dir.GetSafeNormal2D() * 0.25f).GetSafeNormal();
				Len = Rand.FRandRange(1.2f, 3.2f);
			}
			else
			{
				Lean = (Slope * (Rand.FRand() < 0.5f ? 1.f : -1.f) + Out * Rand.FRandRange(0.3f, 0.5f) + S * Rand.FRandRange(-0.3f, 0.3f)).GetSafeNormal();
				Len = Rand.FRandRange(3.f, 6.5f);
			}
			const float Wide = bTorn ? Rand.FRandRange(0.3f, 0.8f) : Rand.FRandRange(0.18f, 0.42f);
			const FVector Tip = Root + Lean * Len;
			const FVector Wing = FVector::CrossProduct(Lean, Out).GetSafeNormal(UE_SMALL_NUMBER, S);
			const FVector Thick = FVector::CrossProduct(Wing, Lean);
			const FVector Foot[3] = { Root + Wing * Wide * 1.5f, Root - Wing * Wide * 1.5f, Root + Thick * Wide * 0.7f };
			const FLinearColor Color(bLip ? Rand.FRandRange(0.f, 1.f) : 0.f, Rand.FRandRange(0.8f, 1.f), 0.1f, 1.f);
			const FVector Heart = (Foot[0] + Foot[1] + Foot[2]) / 3.f;
			for (int32 k = 0; k < 3; ++k)
			{
				const FVector& P = Foot[k];
				const FVector& Q = Foot[(k + 1) % 3];
				M.Tri(P, Q, Tip, (P + Q) * 0.5f - Heart, Color, Wing, Lean, 25.f);
			}
		}
		Target->CreateMeshSection_LinearColor(Section, M.V, M.I, M.N, M.UV, M.C, M.T, false);
		Target->SetMaterial(Section, LoadObject<UMaterialInterface>(nullptr, FreshWoodPath));
	}
	if (bBroken)
	{
		CutOnTree->ClearMeshSection(1);
	}

	const auto Aim = [&](const TArray<TObjectPtr<UMaterialInstanceDynamic>>& Mids, float Mode)
	{
		for (UMaterialInstanceDynamic* Mid : Mids)
		{
			Mid->SetVectorParameterValue(TEXT("CutO"), FLinearColor(O.X, O.Y, O.Z, 0.f));
			Mid->SetVectorParameterValue(TEXT("CutF"), FLinearColor(F.X, F.Y, F.Z, 0.f));
			Mid->SetScalarParameterValue(TEXT("CutTanU"), CutOpenUp());
			Mid->SetScalarParameterValue(TEXT("CutTanL"), CutOpenDown());
			Mid->SetScalarParameterValue(TEXT("CutMode"), Mode);
		}
	};
	Aim(CutMids, bBroken ? 2.f : 1.f);
	Aim(LowerMids, 3.f);
}

void AChoppableTree::ShowWholeTree()
{
	for (int32 i = 0; i < TreeMaterials.Num(); ++i)
	{
		if (TreeMesh && TreeMesh->GetMaterial(i) != TreeMaterials[i])
		{
			TreeMesh->SetMaterial(i, TreeMaterials[i]);
		}
	}
	for (UProceduralMeshComponent* C : { CutOnTree.Get(), CutOnStump.Get() })
	{
		if (C)
		{
			C->ClearAllMeshSections();
		}
	}
	if (LowerTrunk)
	{
		LowerTrunk->SetVisibility(false);
	}
	for (UStaticMeshComponent* Scar : Scars)
	{
		if (Scar)
		{
			Scar->DestroyComponent();
		}
	}
	Scars.Reset();
	if (Pile)
	{
		Pile->DestroyComponent();
		Pile = nullptr;
	}
	DrawnCut = FVector(-1.f);
	LocalNotchDrawnDepthCm = 0.f;
}

void AChoppableTree::UpdateNotchVisual()
{
	if (!URYTactileFX::ShowsCosmetics(this) || !RootPivot || !TreeMesh)
	{
		return;
	}
	const bool bBroken = TreeState == ETreeState::Falling || TreeState == ETreeState::Stump || TreeState == ETreeState::Regrowing;
	const float Depth = bBroken ? BreakDepth : FMath::Min(GetNotchDepth(), BreakDepth);
	if (NotchHeight <= 0.f || Depth <= 0.f)
	{
		if (DrawnCut.X >= 0.f || Scars.Num() > 0)
		{
			ShowWholeTree();
		}
		return;
	}
	const FVector Want(NotchHeight, NotchYaw, Depth + (bBroken ? 10.f : 0.f));
	if (!Want.Equals(DrawnCut, 0.001f) && PrepareCutMaterials() && MeasureTrunk())
	{
		DrawnCut = Want;
		BuildCut(Depth, bBroken);
		for (int32 i = 0; i < CutMids.Num(); ++i)
		{
			TreeMesh->SetMaterial(i, CutMids[i]);
		}
	}
	if (DrawnCut.X < 0.f)
	{
		return;
	}
	UpdatePile();
	// a growing tree is whole again; what is left of the old one stands until it is taller
	const bool bGrowing = TreeState == ETreeState::Regrowing;
	const bool bLowerShown = StumpMesh && bBroken && (!bGrowing || StateElapsed() < RegrowDuration * 0.48f);
	LowerTrunk->SetVisibility(bLowerShown);
	CutOnStump->SetVisibility(bLowerShown);
	StumpMesh->SetVisibility(false); // its collision stays
	CutOnTree->SetVisibility(TreeMesh->GetVisibleFlag() && !bGrowing);
	if (bGrowing)
	{
		for (int32 i = 0; i < TreeMaterials.Num(); ++i)
		{
			TreeMesh->SetMaterial(i, TreeMaterials[i]);
		}
	}
	for (UStaticMeshComponent* Scar : Scars)
	{
		if (Scar)
		{
			Scar->SetVisibility(Scar->GetAttachParent() == LowerTrunk ? (!bBroken || bLowerShown) : (TreeMesh->GetVisibleFlag() && !bGrowing));
		}
	}
}

void AChoppableTree::AddScar(const FVector& ImpactPoint)
{
	// a blow outside the cut leaves its own mark in the bark
	if (DrawnCut.X < 0.f || Scars.Num() >= MaxScars || TreeState != ETreeState::Standing)
	{
		return;
	}
	UStaticMesh* ScarMesh = LoadObject<UStaticMesh>(nullptr, ScarMeshPath);
	const FVector Local = TreeRest().InverseTransformPosition(GetActorTransform().InverseTransformPosition(ImpactPoint));
	const FVector Rel = Local - CutCentre;
	const FVector Radial = Rel.GetSafeNormal2D();
	const float Ahead = static_cast<float>(FVector::DotProduct(Radial, CutFront));
	if (!ScarMesh || Radial.IsNearlyZero() || (Ahead > 0.1f && Rel.Z > -9.f && Rel.Z < CutRadius * CutOpenUp() + 12.f))
	{
		return;
	}
	const FVector Axis = CutCentre + FVector(0.f, 0.f, Rel.Z);
	FVector At, Normal;
	if (!FTrunkQuery(TreeMesh).Ray(Axis + Radial * (CutRadius * 2.f + 40.f), Axis, At, &Normal))
	{
		return;
	}
	const bool bBelow = Rel.Z < 0.f && LowerTrunk;
	UStaticMeshComponent* Scar = NewObject<UStaticMeshComponent>(this);
	Scar->SetStaticMesh(ScarMesh);
	Scar->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Scar->SetCanEverAffectNavigation(false);
	Scar->SetCastShadow(false); // a shadow ring would make it look glued on
	Scar->SetupAttachment(bBelow ? LowerTrunk.Get() : TreeMesh.Get());
	const FQuat Face = FRotationMatrix::MakeFromXZ(FVector(Normal.X, Normal.Y, Normal.Z * 0.5f).GetSafeNormal(), FVector::UpVector).ToQuat();
	Scar->SetRelativeTransform(FTransform(Face * FQuat(FVector::ForwardVector, FMath::FRandRange(-0.35f, 0.35f)), At, FVector(FMath::FRandRange(0.85f, 1.15f))));
	Scar->RegisterComponent();
	Scars.Add(Scar);
}

// ---------------------------------------------------------------- G-84: the saw

float AChoppableTree::CutDepthCm(float Depth) const
{
	// the axe takes a good bite at the first blow; both end at the same depth, where the rest tears
	return CutRadius * (bSawn ? 0.06f + 1.326f * Depth : 0.24f + 1.12f * Depth);
}

float AChoppableTree::CutOpenUp() const
{
	return bSawn ? SawTanU : CutTanU;
}

float AChoppableTree::CutOpenDown() const
{
	return bSawn ? SawTanL : CutTanL;
}

bool AChoppableTree::IsInSawReach(const ACH_Prisoner* Sawyer, const FVector& At) const
{
	return TreeState == ETreeState::Standing && Sawyer && FVector::DistSquared2D(Sawyer->GetActorLocation(), At) <= FMath::Square(SawReach);
}

void AChoppableTree::ApplySawCut(ACH_Prisoner* Sawyer, const FVector& ImpactPoint, float Seconds)
{
	// Who, how far and how often: UCOMP_ChainSaw::Work, on the server's own clock and with its own look along his eyes
	if (!HasAuthority() || TreeState != ETreeState::Standing || !IsValid(Sawyer))
	{
		return;
	}
	NoteChopper(Sawyer);
	const float Part = FMath::Min(CurrentHealth, MaxHealth * Seconds / FMath::Max(0.2f, SawSeconds));
	SawnHealth += Part;
	NoteBlow(GetActorLocation() - Sawyer->GetActorLocation(), Part);
	CurrentHealth -= Part;
	CurrentHealth = CurrentHealth < 0.01f ? 0.f : CurrentHealth;
	StartNotch(ImpactPoint, Sawyer, true);
	UpdateNotchVisual();
	if (!SparkAt.IsZero() && (CurrentHealth <= 0.f || IsSparkCutAway()))
	{
		PlaceSpark(); // an axe was here before
	}
	if (CurrentHealth <= 0.f)
	{
		Multicast_OnTreeHit(ImpactPoint, 4, Sawyer);
		Fell(GetActorLocation() - Sawyer->GetActorLocation());
	}
	else
	{
		ForceNetUpdate(); // the slit deepens in small steps, everybody should see them all
	}
}

bool AChoppableTree::GetSawCut(const ACH_Prisoner* Sawyer, const FVector& AimedAt, FRYSawCut& Out)
{
	if (TreeState != ETreeState::Standing || !Sawyer || !TreeMesh)
	{
		return false;
	}
	const FTransform ToWorld = TreeRest() * GetActorTransform();
	const bool bCut = NotchHeight > 0.f && MeasureTrunk();
	if (bCut)
	{
		Out.Middle = ToWorld.TransformPosition(CutCentre);
		Out.Radius = CutRadius * static_cast<float>(ToWorld.GetScale3D().X);
	}
	else
	{
		// Not cut yet: where StartNotch will put it
		Out.Middle = GetActorLocation() + FVector(0.0, 0.0, CutHeight(AimedAt, true));
		Out.Radius = TrunkSurfaceRadius;
	}
	Out.Into = (Out.Middle - Sawyer->GetActorLocation()).GetSafeNormal2D(UE_SMALL_NUMBER, Sawyer->GetActorForwardVector());
	Out.Depth = 0.f;
	if (bCut)
	{
		// From another side the bark is still whole
		const FVector Front = ToWorld.TransformVectorNoScale(CutFront);
		Out.Depth = CutDepthCm(FMath::Min(GetNotchDepth(), BreakDepth)) * static_cast<float>(ToWorld.GetScale3D().X * FMath::Max(0.0, -(Front | Out.Into)));
	}
	return true;
}

void AChoppableTree::ShakeFromSaw(const FVector& Into, float Strength, bool bLeaves)
{
	if (!URYTactileFX::ShowsCosmetics(this) || TreeState != ETreeState::Standing)
	{
		return;
	}
	HitWobbleTimer = WobbleSeconds;
	WobbleAxis = FVector::CrossProduct(FVector::UpVector, GetActorTransform().InverseTransformVectorNoScale(Into)).GetSafeNormal(UE_SMALL_NUMBER, FVector::RightVector);
	WobbleSize = (0.12f + 0.4f * GetNotchDepth()) * Strength;
	UpdateTickNeed();
	if (bLeaves)
	{
		FRYTreeDebrisThrow D;
		D.Loc = TrunkAxisPoint(NotchHeight) - Into * TrunkSurfaceRadius;
		D.Dir = -Into;
		D.Leaves = 3;
		D.Bark = 1;
		D.LeafAt = TrunkAxisPoint(TreeHeightCm * 0.5f);
		D.LeafSpread = FVector(170.f, 170.f, 70.f);
		ARYTreeDebris::Throw(this, D);
		// close to the end the wood begins to give way
		if (GetNotchDepth() > 0.6f)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, TrunkAxisPoint(180.f), 0.55f, 0.85f);
		}
	}
}

void AChoppableTree::UpdatePile()
{
	if (!bSawn || TreeState != ETreeState::Standing)
	{
		return; // it stays as it was when the tree fell
	}
	if (!Pile)
	{
		UStaticMesh* Mesh = LoadObject<UStaticMesh>(nullptr, PileMeshPath);
		const FVector Front = GetActorTransform().TransformVectorNoScale(TreeRest().TransformVectorNoScale(CutFront)).GetSafeNormal2D();
		// a little to the sawyer's right, where the chain throws it
		const FVector At = GetActorLocation() + Front.RotateAngleAxis(-32.0, FVector::UpVector) * (TrunkSurfaceRadius + 20.f);
		FHitResult Ground;
		if (!Mesh || !ARYTreeDebris::FindGround(GetWorld(), At, 120.f, 260.f, Ground, this))
		{
			return;
		}
		Pile = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		Pile->SetStaticMesh(Mesh);
		Pile->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Pile->SetCanEverAffectNavigation(false);
		Pile->SetCastShadow(false);
		Pile->SetupAttachment(RootPivot);
		Pile->RegisterComponent();
		Pile->SetWorldLocationAndRotation(Ground.ImpactPoint, FRotationMatrix::MakeFromZX(Ground.ImpactNormal, Front).ToQuat());
	}
	const double Size = FMath::Sqrt(FMath::Clamp(GetNotchDepth(), 0.f, 1.f));
	Pile->SetWorldScale3D(FVector(0.25 + 0.75 * Size, 0.25 + 0.75 * Size, 0.15 + 0.85 * Size));
}

// ---------------------------------------------------------------- the sparkle (picked by the server, shown to everyone)

void AChoppableTree::CutLips(float YawFromCut, float& OutLow, float& OutHigh) const
{
	// the same wedge BuildCut draws, seen on the bark this far round from its middle
	const float DepthCm = CutDepthCm(FMath::Min(GetNotchDepth(), BreakDepth));
	const float Open = FMath::Max(0.f, CutRadius * FMath::Cos(FMath::DegreesToRadians(YawFromCut)) - (CutRadius - DepthCm));
	OutLow = -CutOpenDown() * Open;
	OutHigh = CutOpenUp() * Open;
}

bool AChoppableTree::IsSparkCutAway()
{
	if (SparkAt.IsZero() || !MeasureTrunk())
	{
		return false;
	}
	const FVector Rel = TreeRest().InverseTransformPosition(SparkAt) - CutCentre;
	const FVector Side = FVector::CrossProduct(FVector::UpVector, CutFront);
	float Low, High;
	CutLips(FMath::RadiansToDegrees(FMath::Atan2(static_cast<float>(FVector::DotProduct(Rel, Side)), static_cast<float>(FVector::DotProduct(Rel, CutFront)))), Low, High);
	return Rel.Z > Low - 1.5f && Rel.Z < High + 1.5f;
}

void AChoppableTree::PlaceSpark()
{
	if (!HasAuthority())
	{
		return;
	}
	const FVector Old = SparkAt;
	SparkAt = FVector::ZeroVector;
	if (TreeState == ETreeState::Standing && CurrentHealth > 0 && TreeMesh && MeasureTrunk())
	{
		// It stays on the bark right at the lip of the cut, so it never leaves the place of the first blow
		const FTransform Rest = TreeRest();
		const FTrunkQuery Trunk(TreeMesh);
		const float MaxYaw = FMath::RadiansToDegrees(FMath::Min(SparkSideCm / FMath::Max(CutRadius, 1.f), 0.6f));
		float BestHop = -1.f;
		for (int32 Try = 0; Try < 10; ++Try)
		{
			const float Yaw = FMath::FRandRange(-MaxYaw, MaxYaw);
			float Low, High;
			CutLips(Yaw, Low, High);
			// above the cut only while that is still close by
			const bool bAbove = High < 9.f && FMath::RandBool();
			const float Gap = FMath::FRandRange(3.5f, 6.f);
			const FVector Dir = CutFront.RotateAngleAxis(Yaw, FVector::UpVector);
			const FVector Axis = CutCentre + FVector(0.f, 0.f, bAbove ? High + Gap : Low - Gap);
			FVector At, Normal;
			if (!Trunk.Ray(Axis + Dir * (CutRadius * 2.f + 40.f), Axis, At, &Normal))
			{
				continue;
			}
			const FVector Found = Rest.TransformPosition(At) + Rest.TransformVectorNoScale(Normal) * 1.5f;
			// a short hop, but one that is seen
			const float Hop = Old.IsZero() ? 100.f : static_cast<float>(FVector::Dist(Found, Old));
			if (Hop > BestHop)
			{
				BestHop = Hop;
				SparkAt = Found;
			}
			if (Hop >= 9.f)
			{
				break;
			}
		}
	}
	UpdateSparkVisual();
	ForceNetUpdate();
}

bool AChoppableTree::IsSparkHit(const FVector& ImpactPoint, const FVector& SwingDir) const
{
	if (SparkAt.IsZero())
	{
		return false;
	}
	// how close the line of sight passes by the point (the trunk's collision stands a little off the bark)
	const FVector Spark = GetActorTransform().TransformPosition(SparkAt);
	const FVector Dir = SwingDir.GetSafeNormal();
	const FVector ToSpark = Spark - ImpactPoint;
	return ToSpark.SizeSquared() < FMath::Square(60.f)
		&& (ToSpark - Dir * FVector::DotProduct(ToSpark, Dir)).SizeSquared() <= FMath::Square(SparkRadius);
}

void AChoppableTree::UpdateSparkVisual()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const bool bShow = !SparkAt.IsZero() && TreeState == ETreeState::Standing;
	if (bShow && !SparkSprite)
	{
		if (UMaterialInterface* Mat = LoadObject<UMaterialInterface>(nullptr, SparkMaterialPath))
		{
			SparkSprite = NewObject<UMaterialBillboardComponent>(this, TEXT("SparkSprite"));
			SparkSprite->SetupAttachment(RootPivot);
			SparkSprite->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			SparkSprite->SetCastShadow(false);
			SparkSprite->AddElement(Mat, nullptr, false, SparkSizeCm, SparkSizeCm, nullptr);
			SparkSprite->RegisterComponent();
		}
	}
	if (SparkSprite)
	{
		const FVector Outward = SparkAt.GetSafeNormal2D();
		SparkSprite->SetRelativeLocation(SparkAt + Outward * 3.f);
		SparkSprite->SetVisibility(bShow);
	}
}

// ---------------------------------------------------------------- the fall

float AChoppableTree::FallAngle(float Elapsed) const
{
	// it leans slowly, then comes down faster and faster, and rocks once where it lands
	const float T = Elapsed / (FallDuration * FallTouchDown);
	if (T < 1.f)
	{
		return FallEndDeg * FMath::Pow(FMath::Clamp(T, 0.f, 1.f), 2.7f);
	}
	const float After = Elapsed - FallDuration * FallTouchDown;
	return FallEndDeg - 3.2f * FMath::Abs(FMath::Sin(After * 17.f)) * FMath::Exp(-After * 9.f);
}

void AChoppableTree::PrepareFall()
{
	if (bFallPrepared)
	{
		return;
	}
	bFallPrepared = true;
	const FVector Base = GetActorLocation();
	FVector Dir(FallDirWorld);
	Dir.Z = 0.f;
	Dir.Normalize();
	// it hangs on the far edge of the cut until it lies on the ground
	const FTransform Rest = TreeRest();
	const bool bMeasured = NotchHeight > 0.f && MeasureTrunk();
	const FVector LocalDir = GetActorTransform().InverseTransformVectorNoScale(Dir);
	FallHinge = bMeasured ? Rest.TransformPosition(CutCentre) + LocalDir * CutRadius * 0.9f : FVector::ZeroVector;
	FHitResult Ground;
	const float Out = 430.f;
	const float HingeZ = static_cast<float>(Base.Z + FallHinge.Z);
	FallEndDeg = 86.f;
	if (ARYTreeDebris::FindGround(GetWorld(), Base + Dir * Out, 260.f, 500.f, Ground, this))
	{
		FallEndDeg = FMath::Clamp(90.f + FMath::RadiansToDegrees(FMath::Atan2(HingeZ - static_cast<float>(Ground.ImpactPoint.Z) - 35.f, Out)), 66.f, 112.f);
	}
}

void AChoppableTree::PlayChopFx(const FVector& ImpactPoint, uint8 Kind, ACH_Prisoner* Chopper)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	++LocalChipBursts;
	const bool bMine = Chopper && Chopper->IsLocallyControlled();
	FVector Out = Chopper ? (Chopper->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() : FVector::ZeroVector;
	if (Out.IsNearlyZero())
	{
		Out = (ImpactPoint - TrunkAxisPoint(static_cast<float>(ImpactPoint.Z - GetActorLocation().Z))).GetSafeNormal2D();
	}
	const FVector Across = FVector::CrossProduct(FVector::UpVector, Out);
	const bool bFell = Kind >= 3;
	const bool bSpark = Kind == 1;
	// the chips fly off to one side of the blade, not into the chopper's face
	const FVector Throw = (Out * 0.75f + Across * (FMath::RandBool() ? 0.75f : -0.75f) + FVector(0.f, 0.f, 0.45f)).GetSafeNormal();

	FRYTreeDebrisThrow D;
	D.Loc = ImpactPoint + Out * 3.f;
	D.Dir = Throw;
	D.Chips = bFell ? 34 : (bSpark ? 24 : 14);
	D.Bark = bFell ? 12 : (bSpark ? 7 : 5);
	D.Dust = bFell ? 9 : (bSpark ? 6 : 4);
	D.DustSize = bFell ? 26.f : 13.f;
	D.Speed = bSpark || bFell ? 400.f : 320.f;
	D.Leaves = bFell ? 22 : (bSpark ? 7 : 4);
	D.LeafAt = TrunkAxisPoint(TreeHeightCm * 0.5f);
	D.LeafSpread = FVector(170.f, 170.f, 70.f);
	ARYTreeDebris::Throw(this, D);
	if (Kind != 4)
	{
		AddScar(ImpactPoint);
	}

	if (bSpark)
	{
		FRYBurstParams Glint;
		Glint.Count = 9;
		Glint.Color = FLinearColor(1.f, 0.78f, 0.35f);
		Glint.Glow = 14.f;
		Glint.Speed = 230.f;
		Glint.ConeDegrees = 75.f;
		Glint.Gravity = 260.f;
		Glint.Drag = 2.f;
		Glint.Life = 0.45f;
		Glint.SizeCm = 0.8f;
		Glint.EndSizeScale = 0.1f;
		Glint.LightIntensity = 260.f;
		Glint.LightRadius = 130.f;
		URYTactileFX::Burst(this, ImpactPoint + Out * 2.f, Out, Glint);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, ImpactPoint, 0.55f, 1.25f);
	}
	if (bFell)
	{
		URYTactileFX::Sound(this, TrunkCrackSound, ERYProcSfx::Crack, TrunkAxisPoint(NotchHeight > 0.f ? NotchHeight : 80.f), 1.35f, 0.62f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, TrunkAxisPoint(200.f), 1.f, 0.7f);
	}
	if (bMine)
	{
		URYTactileFX::HitStop(Chopper, bFell ? 0.08f : (bSpark ? 0.06f : 0.035f), bFell ? 0.7f : (bSpark ? 0.4f : 0.2f));
	}
}

void AChoppableTree::PlayFallImpactFx()
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	++LocalFallThuds;
	const FVector Base = GetActorLocation();
	const FVector Dir(FallDirWorld);
	FVector Land = Base + Dir * (TreeHeightCm * 0.62f);
	FHitResult Ground;
	if (ARYTreeDebris::FindGround(GetWorld(), Land, 260.f, 500.f, Ground, this))
	{
		Land = Ground.ImpactPoint;
	}
	URYTactileFX::Sound(this, FallThudSound, ERYProcSfx::Thud, Land, 1.5f, 0.55f);
	// dust all along the trunk, leaves thrown up round the crown
	FRYTreeDebrisThrow Crown;
	Crown.Loc = Land + FVector(0.f, 0.f, 25.f);
	Crown.Dir = FVector::UpVector;
	Crown.Spread = FVector(150.f, 150.f, 10.f);
	Crown.Speed = 420.f;
	Crown.Dust = 16;
	Crown.DustSize = 90.f;
	Crown.DustColor = FLinearColor(0.42f, 0.35f, 0.25f);
	Crown.Leaves = 46;
	Crown.LeafAt = Land + FVector(0.f, 0.f, 130.f);
	Crown.LeafSpread = FVector(230.f, 230.f, 90.f);
	ARYTreeDebris::Throw(this, Crown);
	FRYTreeDebrisThrow Trunk;
	Trunk.Loc = Base + Dir * (TreeHeightCm * 0.28f) + FVector(0.f, 0.f, 30.f);
	Trunk.Dir = FVector::UpVector;
	Trunk.Spread = FVector(110.f, 110.f, 8.f);
	Trunk.Speed = 240.f;
	Trunk.Bark = 14;
	Trunk.Chips = 6;
	Trunk.Dust = 8;
	Trunk.DustSize = 55.f;
	Trunk.DustColor = Crown.DustColor;
	ARYTreeDebris::Throw(this, Trunk);
	// everyone near feels it (the shake only touches the local player's own camera)
	const APlayerController* LocalPC = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	if (ACH_Prisoner* Local = (LocalPC && LocalPC->IsLocalController()) ? Cast<ACH_Prisoner>(LocalPC->GetPawn()) : nullptr)
	{
		const float D = FVector::Dist(Local->GetActorLocation(), Land);
		if (D < FallShakeRadius)
		{
			URYTactileFX::Kick(Local, FMath::Lerp(1.1f, 0.2f, D / FMath::Max(1.f, FallShakeRadius)));
		}
	}
}

FString AChoppableTree::Debug_ShowForEditorPicture(int32 Blows, float Height, float Yaw, float FallSeconds, bool bSaw)
{
#if WITH_EDITOR
	UWorld* World = GetWorld();
	if (!World || World->IsGameWorld())
	{
		return TEXT("only in the editor");
	}
	if (!bVisualsReady)
	{
		SavedInitialScale = TreeMesh->GetRelativeScale3D();
		SavedInitialRot = TreeMesh->GetRelativeRotation();
		SavedInitialLoc = TreeMesh->GetRelativeLocation();
		TrunkSurfaceRadius = FMath::Clamp(13.5f * (SavedInitialScale.X + SavedInitialScale.Y), 18.f, 40.f);
		TreeHeightCm = FMath::Max(200.f, TreeMesh->Bounds.BoxExtent.Z * 2.f);
		bVisualsReady = true;
	}
	NotchHeight = Blows > 0 ? Height : 0.f;
	NotchYaw = Yaw;
	bSawn = bSaw;
	CurrentHealth = static_cast<float>(FMath::Max(0, MaxHealth - Blows));
	TreeState = FallSeconds < 0.f ? ETreeState::Standing : (FallSeconds >= FallDuration ? ETreeState::Stump : ETreeState::Falling);
	const float A = FMath::DegreesToRadians(Yaw);
	FallDirWorld = GetActorTransform().TransformVectorNoScale(FVector(-FMath::Cos(A), -FMath::Sin(A), 0.f));
	bFallPrepared = false;
	bFallThudDone = true;
	const double Start = FPlatformTime::Seconds();
	ApplyStateVisuals(FMath::Max(0.f, FallSeconds), false);
	SparkAt = FVector::ZeroVector;
	if (TreeState == ETreeState::Standing && bTrunkMeasured && Blows > 0 && !bSaw)
	{
		// one sparkle, two axe marks and a throw of chips a tenth of a second old
		const FTransform Rest = TreeRest();
		auto Bark = [&](float H, float Turn)
		{
			const FVector D = CutFront.RotateAngleAxis(Turn, FVector::UpVector);
			const FVector Axis = CutCentre + FVector(0.f, 0.f, H);
			FVector At = Axis + D * CutRadius;
			FTrunkQuery(TreeMesh).Ray(Axis + D * 150.f, Axis, At);
			return Rest.TransformPosition(At + D * 1.5f);
		};
		PlaceSpark();
		AddScar(GetActorTransform().TransformPosition(Bark(39.f, -24.f)));
		AddScar(GetActorTransform().TransformPosition(Bark(-26.f, 12.f)));
		FRYTreeDebrisThrow D;
		D.Loc = GetActorTransform().TransformPosition(Bark(4.f, 0.f));
		D.Dir = GetActorTransform().TransformVectorNoScale(Rest.TransformVectorNoScale(CutFront + FVector::CrossProduct(FVector::UpVector, CutFront) + FVector(0.f, 0.f, 0.45f)));
		D.Chips = 24;
		D.Bark = 7;
		D.Dust = 6;
		D.DustSize = 13.f;
		D.Leaves = 5;
		D.LeafAt = D.Loc + FVector(0.f, 0.f, 60.f);
		D.LeafSpread = FVector(60.f, 60.f, 40.f);
		ARYTreeDebris::Throw(this, D);
		for (TActorIterator<ARYTreeDebris> It(World); It; ++It)
		{
			for (int32 i = 0; i < 6; ++i)
			{
				It->Tick(0.02f);
			}
		}
	}
	UpdateSparkVisual();
	return FString::Printf(TEXT("cut %d measured %d radius %.1f depth %.1f end %.0f deg, %.2f ms"), DrawnCut.X >= 0.f, bTrunkMeasured, CutRadius, LocalNotchDrawnDepthCm,
		FallEndDeg, (FPlatformTime::Seconds() - Start) * 1000.0);
#else
	return FString();
#endif
}
