#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Materials/Material.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "EngineUtils.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
#include "NavigationSystem.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

namespace
{
	constexpr float FriskSuspicion = 50.f;          // From here on a guard takes an interest
	constexpr float BribeWorthSuspicion = 20.f;
	constexpr int32 BribePrice = 75;
	constexpr float FriskNoticeDistance = 900.f;
	constexpr float FriskReach = 150.f;
	constexpr float FriskCooldownSeconds = 45.f;
	constexpr float OrderGraceSeconds = 2.5f;       // Time to stop after being told to
	constexpr float SearchSeconds = 3.f;

	const FVector BridgeCheckpoint(3730.f, -14345.f, 490.f);
	const FVector DormGateSpot(8960.f, -14270.f, 490.f);

	// RightHand bone in the aiming pose of Anim_Guard_V3_Tase (component space, the skeleton carries a x100 scale)
	const FTransform AimingHand(FQuat(-0.15959f, -0.01785f, -0.985f, -0.06308f), FVector(-29.8f, 48.5f, 100.5f), FVector(100.f));
	// Where the taser belongs in that pose: barrel forward, grip in the fist
	const FTransform AimedTaser(FRotator(0.f, 90.f, 0.f), FVector(-29.f, 57.f, 105.f), FVector(1.3f));
}

AAI_GuardPatrol::AAI_GuardPatrol()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	bUseControllerRotationYaw = false;

	if (UCapsuleComponent* Capsule = GetCapsuleComponent())
	{
		Capsule->InitCapsuleSize(44.f, 90.f);
		Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	}

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = PatrolMoveSpeed;
		MoveComp->bRunPhysicsWithNoController = true;
		MoveComp->MaxStepHeight = 55.f;
		MoveComp->SetWalkableFloorAngle(52.f);
		MoveComp->bOrientRotationToMovement = false;
		MoveComp->bCanWalkOffLedges = false; // Straight-line walking must not end in the sea
	}

	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		GuardMesh->SetRelativeLocation(FVector(0.f, 0.f, -90.f));
		GuardMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> GuardMeshFinder(TEXT("/Game/Art/Characters/Rigged/SK_Guard_V3_Clean.SK_Guard_V3_Clean"));
		if (GuardMeshFinder.Succeeded())
		{
			GuardMesh->SetSkeletalMesh(GuardMeshFinder.Object);
		}
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> GuardMatFinder(TEXT("/Game/Art/Characters/Rigged/M_SK_Guard_V3.M_SK_Guard_V3"));
		if (GuardMatFinder.Succeeded())
		{
			GuardMesh->SetMaterial(0, GuardMatFinder.Object);
		}
	}

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Idle.Anim_Guard_V3_Idle"));
	if (IdleFinder.Succeeded()) { IdleAnim = IdleFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Walk.Anim_Guard_V3_Walk"));
	if (WalkFinder.Succeeded()) { WalkAnim = WalkFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Run.Anim_Guard_V3_Run"));
	if (RunFinder.Succeeded()) { RunAnim = RunFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> TripFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Trip.Anim_Guard_V3_Trip"));
	if (TripFinder.Succeeded()) { TripAnim = TripFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> StandUpFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_StandUp.Anim_Guard_V3_StandUp"));
	if (StandUpFinder.Succeeded()) { StandUpAnim = StandUpFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> TaseFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Tase.Anim_Guard_V3_Tase"));
	TaseAnim = TaseFinder.Object;
	static ConstructorHelpers::FObjectFinder<UAnimSequence> WatchFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Watch.Anim_Guard_V3_Watch"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> PointFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Point.Anim_Guard_V3_Point"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> SearchFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Search.Anim_Guard_V3_Search"));
	static ConstructorHelpers::FObjectFinder<UAnimSequence> InspectFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V3_Inspect.Anim_Guard_V3_Inspect"));
	ActAnims = { nullptr, WatchFinder.Object, PointFinder.Object, SearchFinder.Object, InspectFinder.Object };

	ChestLamp = CreateDefaultSubobject<USpotLightComponent>(TEXT("ChestLamp"));
	ChestLamp->SetupAttachment(GetCapsuleComponent());
	ChestLamp->SetRelativeLocation(FVector(48.f, 0.f, 34.f));
	ChestLamp->SetRelativeRotation(FRotator(-9.f, 0.f, 0.f));
	ChestLamp->SetLightColor(FLinearColor(1.f, 0.90f, 0.70f));
	ChestLamp->SetIntensityUnits(ELightUnits::Lumens);
	ChestLamp->SetIntensity(9000.f);
	ChestLamp->SetAttenuationRadius(1500.f);
	ChestLamp->SetInnerConeAngle(14.f);
	ChestLamp->SetOuterConeAngle(32.f);
	ChestLamp->SetVisibility(false);

	// Taser in the guard's right hand, shown when alerted / chasing
	TaserMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TaserMesh"));
	TaserMesh->SetupAttachment(GetMesh(), TEXT("RightHand"));
	TaserMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TaserMesh->SetRelativeTransform(AimedTaser.GetRelativeTransform(AimingHand));
	TaserMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> TaserFinder(TEXT("/Game/Art/Tools/SM_Tool_Taser.SM_Tool_Taser"));
	if (TaserFinder.Succeeded())
	{
		TaserMesh->SetStaticMesh(TaserFinder.Object);
	}
	// The taser's own materials never made it into the project, so tint the engine's basic shape material per slot
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> TaserShapeMat(TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	TaserBaseMaterial = TaserShapeMat.Object;

	TaserSparkLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("TaserSparkLight"));
	TaserSparkLight->SetupAttachment(TaserMesh);
	TaserSparkLight->SetRelativeLocation(FVector(22.f, 0.f, 3.f));
	TaserSparkLight->SetLightColor(FLinearColor(0.25f, 0.78f, 1.0f));
	TaserSparkLight->SetIntensity(0.f);
	TaserSparkLight->SetAttenuationRadius(240.f);
	TaserSparkLight->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<USoundBase> TaserSfxFinder(TEXT("/Game/Audio/Environment/SFX_Guard_Taser.SFX_Guard_Taser"));
	if (TaserSfxFinder.Succeeded())
	{
		TaserSound = TaserSfxFinder.Object;
	}
}

void AAI_GuardPatrol::BeginPlay()
{
	Super::BeginPlay();

	// Enforce exact upright forward orientation (clears any stale map-instance rotation)
	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		GuardMesh->SetRelativeLocation(FVector(0.f, 0.f, -90.f));
		GuardMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	}

	if (TaserMesh && TaserBaseMaterial)
	{
		// Body, hazard stripe, grip, prongs: the slot order of SM_Tool_Taser
		const FLinearColor SlotColors[] = {
			FLinearColor(0.035f, 0.035f, 0.04f), FLinearColor(0.95f, 0.72f, 0.05f),
			FLinearColor(0.012f, 0.012f, 0.012f), FLinearColor(0.55f, 0.58f, 0.62f) };
		for (int32 Slot = 0; Slot < TaserMesh->GetNumMaterials() && Slot < UE_ARRAY_COUNT(SlotColors); ++Slot)
		{
			const UMaterialInterface* Current = TaserMesh->GetMaterial(Slot);
			if (Current == nullptr || Current->GetMaterial() == UMaterial::GetDefaultMaterial(MD_Surface))
			{
				UMaterialInstanceDynamic* Tint = UMaterialInstanceDynamic::Create(TaserBaseMaterial, this);
				Tint->SetVectorParameterValue(TEXT("Color"), SlotColors[Slot]);
				TaserMesh->SetMaterial(Slot, Tint);
			}
		}
	}

	if (HasAuthority())
	{
		SnapToGroundSafe();
		HomeLocation = GetActorLocation();
		if (AGM_PrisonIsland::IsOnDormIsland(HomeLocation))
		{
			Post = EGuardPost::Dorm;
			// The placed route cuts through the cellblock; walk the yard and its east side instead
			PatrolWaypoints = { FVector(11600.f, -15800.f, 540.f), FVector(13000.f, -15800.f, 540.f), FVector(13000.f, -17000.f, 540.f), FVector(13000.f, -15800.f, 540.f) };
		}
		else if (FVector::Dist2D(HomeLocation, BridgeCheckpoint) < 2500.f)
		{
			Post = EGuardPost::Bridge;
		}
	}

	RefreshTaserVisuals();
	UpdateLocomotionAnimation();
}

void AAI_GuardPatrol::SnapToGroundSafe()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const FVector CurLoc = GetActorLocation();
	const FVector TraceStart(CurLoc.X, CurLoc.Y, CurLoc.Z + 60.f); // From higher up it would find the roof above the checkpoint
	const FVector TraceEnd(CurLoc.X, CurLoc.Y, CurLoc.Z - 2000.f);

	FHitResult Hit;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);

	if (World->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_WorldStatic, Params))
	{
		const float HalfHeight = GetCapsuleComponent() ? GetCapsuleComponent()->GetScaledCapsuleHalfHeight() : 90.f;
		const FVector SafeLoc(CurLoc.X, CurLoc.Y, Hit.ImpactPoint.Z + HalfHeight + 4.f);
		SetActorLocation(SafeLoc, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

void AAI_GuardPatrol::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AAI_GuardPatrol, bIsAlerted);
	DOREPLIFETIME(AAI_GuardPatrol, Act);
}

void AAI_GuardPatrol::OnRep_IsAlerted()
{
	RefreshTaserVisuals();
}

void AAI_GuardPatrol::RefreshTaserVisuals()
{
	if (TaserMesh)
	{
		TaserMesh->SetVisibility(bIsAlerted || TaserFlashTimer > 0.f);
	}
	if (TaserSparkLight && !bIsAlerted && TaserFlashTimer <= 0.f)
	{
		TaserSparkLight->SetIntensity(0.f);
		TaserSparkLight->SetVisibility(false);
	}
}

void AAI_GuardPatrol::ProvokeByPrisoner(ACH_Prisoner* Offender)
{
	if (!HasAuthority() || !Offender || Offender->IsAdminSpectating())
	{
		return;
	}

	const bool bWasAlreadyAlerted = bIsAlerted;
	if (FriskTarget.IsValid())
	{
		EndFrisk(FriskCooldownSeconds);
	}
	DirectedTravelTimer = 0.f;
	bIsAlerted = true;
	ChaseTarget = Offender;
	ChaseGiveUpTimer = 22.f;
	WaypointPauseTimer = 0.f;
	if (!bWasAlreadyAlerted)
	{
		bHasTrippedThisChase = false;
		NextTripCheckTimer = 3.5f;
	}
	RefreshTaserVisuals();
}

void AAI_GuardPatrol::DirectToLocation(const FVector& TargetLoc, float HoldSeconds, const FVector& LookAt, EGuardAct ArrivalAct)
{
	if (!HasAuthority())
	{
		return;
	}
	DirectedTargetLocation = TargetLoc;
	DirectedLookAt = LookAt;
	DirectedAct = ArrivalAct;
	DirectedTimer = FMath::Max(2.f, HoldSeconds);
	DirectedTravelTimer = 20.f;
	WaypointPauseTimer = 0.f;
}

void AAI_GuardPatrol::Multicast_PlayTaserZap_Implementation()
{
	TaserFlashTimer = 1.15f;
	RefreshTaserVisuals();
	if (TaseAnim && TripPhaseTimer <= 0.f && StandUpPhaseTimer <= 0.f)
	{
		AttackAnimTimer = 1.1f;
		ActiveLocomotionAnim = TaseAnim;
		GetMesh()->SetPlayRate(1.f);
		GetMesh()->PlayAnimation(TaseAnim, false);
	}

	if (TaserSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, TaserSound, GetActorLocation(), 1.0f, 1.0f);
	}
}

void AAI_GuardPatrol::Multicast_PlayTripAndFall_Implementation()
{
	TripPhaseTimer = 2.60f;
	StandUpPhaseTimer = 0.f;

	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		if (TripAnim)
		{
			ActiveLocomotionAnim = TripAnim;
			GuardMesh->PlayAnimation(TripAnim, false);
			GuardMesh->SetPlayRate(1.05f);
		}
	}
}

void AAI_GuardPatrol::Multicast_PlayStandUp_Implementation()
{
	TripPhaseTimer = 0.f;
	StandUpPhaseTimer = 3.90f;

	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		if (StandUpAnim)
		{
			ActiveLocomotionAnim = StandUpAnim;
			GuardMesh->PlayAnimation(StandUpAnim, false);
			GuardMesh->SetPlayRate(2.85f);
		}
	}
}

void AAI_GuardPatrol::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	AttackAnimTimer = FMath::Max(0.f, AttackAnimTimer - DeltaSeconds);
	ChestLamp->SetVisibility(GetPhase() == EDayPhase::Night);

	// Electric blue spark flicker on taser when chasing or firing
	if (TaserFlashTimer > 0.f)
	{
		TaserFlashTimer = FMath::Max(0.f, TaserFlashTimer - DeltaSeconds);
		const float Flicker = (FMath::Sin(GetWorld()->GetTimeSeconds() * 65.f) > 0.f) ? 9500.f : 2500.f;
		TaserSparkLight->SetVisibility(true);
		TaserSparkLight->SetIntensity(Flicker);
		if (TaserFlashTimer <= 0.f)
		{
			RefreshTaserVisuals();
		}
	}
	else if (bIsAlerted)
	{
		const float IdleSpark = (FMath::Sin(GetWorld()->GetTimeSeconds() * 28.f) > 0.4f) ? 2400.f : 400.f;
		TaserSparkLight->SetVisibility(true);
		TaserSparkLight->SetIntensity(IdleSpark);
	}

	// Handle Trip -> StandUp comedic stumble sequence on both server & clients
	if (TripPhaseTimer > 0.f)
	{
		TripPhaseTimer -= DeltaSeconds;
		if (HasAuthority() && TripPhaseTimer > 2.10f)
		{
			// Slight forward tumble momentum at the start of the trip (with sweep collision)
			FHitResult SlideHit;
			AddActorWorldOffset(GetActorForwardVector() * (140.f * DeltaSeconds), true, &SlideHit);
		}
		if (TripPhaseTimer <= 0.f)
		{
			TripPhaseTimer = 0.f;
			if (HasAuthority())
			{
				Multicast_PlayStandUp();
			}
		}
		return;
	}

	if (StandUpPhaseTimer > 0.f)
	{
		StandUpPhaseTimer -= DeltaSeconds;
		if (StandUpPhaseTimer <= 0.f)
		{
			StandUpPhaseTimer = 0.f;
			GetMesh()->SetPlayRate(1.0f);
			ActiveLocomotionAnim = nullptr;
		}
		return;
	}

	if (HasAuthority())
	{
		TaseCooldownTimer = FMath::Max(0.f, TaseCooldownTimer - DeltaSeconds);
		FriskCooldown = FMath::Max(0.f, FriskCooldown - DeltaSeconds);
		ShoutCooldown = FMath::Max(0.f, ShoutCooldown - DeltaSeconds);

		Act = EGuardAct::None;
		if (bIsAlerted)
		{
			TickChase(DeltaSeconds);
		}
		else if (FriskTarget.IsValid())
		{
			TickFrisk(DeltaSeconds);
		}
		else
		{
			if (DirectedTravelTimer > 0.f)
			{
				TickDirected(DeltaSeconds);
			}
			else
			{
				TickDuty(DeltaSeconds);
			}
			LookForPrisoners(DeltaSeconds);
		}
	}

	UpdateLocomotionAnimation();
}

EDayPhase AAI_GuardPatrol::GetPhase() const
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return IslandState ? IslandState->CurrentPhase : EDayPhase::Day;
}

void AAI_GuardPatrol::Tell(const ACH_Prisoner* Prisoner, const TCHAR* Message, ENotifySeverity Severity)
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
	}
}

AAI_GuardPatrol* AAI_GuardPatrol::FindNearest(const UWorld* World, const FVector& Location, float MaxDistance)
{
	if (!World)
	{
		return nullptr;
	}

	// F2-09: Prefer actual NavMesh path length so alarm calls do not pull a guard blocked by walls or a long detour.
	UNavigationSystemV1* NavSys = FNavigationSystem::GetCurrent<UNavigationSystemV1>(const_cast<UWorld*>(World));
	const bool bHasNavMesh = NavSys && NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate) != nullptr;

	AAI_GuardPatrol* Nearest = nullptr;
	double BestCost = static_cast<double>(MaxDistance);

	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const FVector GuardLoc = It->GetActorLocation();
		const double DirectDist = FVector::Dist(Location, GuardLoc);
		if (DirectDist > static_cast<double>(MaxDistance))
		{
			continue;
		}

		if (bHasNavMesh)
		{
			FNavPathSharedPtr Path;
			FPathFindingQuery Query(nullptr, *NavSys->GetDefaultNavDataInstance(FNavigationSystem::DontCreate), GuardLoc, Location);
			const FPathFindingResult PathRes = NavSys->FindPathSync(Query);
			if (PathRes.IsSuccessful() && PathRes.Path.IsValid() && !PathRes.Path->IsPartial())
			{
				const double PathLen = static_cast<double>(PathRes.Path->GetLength());
				if (PathLen <= static_cast<double>(MaxDistance) && PathLen < BestCost)
				{
					BestCost = PathLen;
					Nearest = *It;
				}
			}
			continue;
		}

		// Fallback when no NavMesh exists: require line-of-sight or shorter open-area proximity.
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardAlarmLoS), false);
		Params.AddIgnoredActor(*It);
		const bool bBlocked = World->LineTraceSingleByChannel(
			Hit,
			GuardLoc + FVector(0.f, 0.f, 60.f),
			Location + FVector(0.f, 0.f, 60.f),
			ECC_Visibility,
			Params);
		if (!bBlocked && DirectDist < BestCost)
		{
			BestCost = DirectDist;
			Nearest = *It;
		}
	}
	return Nearest;
}

bool AAI_GuardPatrol::WalkTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds)
{
	const float Distance = FVector::Dist2D(Goal, GetActorLocation());
	if (Distance <= AcceptRadius)
	{
		NoProgressTimer = 0.f;
		return true;
	}

	if (FVector::DistSquared2D(Goal, MoveGoal) > FMath::Square(200.f))
	{
		BestGoalDistance = Distance;
		NoProgressTimer = 0.f;
	}
	MoveGoal = Goal;
	if (Distance < BestGoalDistance - 30.f)
	{
		BestGoalDistance = Distance;
		NoProgressTimer = 0.f;
	}
	else
	{
		NoProgressTimer += DeltaSeconds;
	}

	FVector Dir = (Goal - GetActorLocation()).GetSafeNormal2D();
	// There is no navmesh: when something blocks the way, slide along it, first on one side and then on the other
	const float Attempt = NoProgressTimer / 2.4f;
	if (FMath::Frac(Attempt) > 0.4f)
	{
		Dir = Dir.RotateAngleAxis(FMath::FloorToInt(Attempt) % 2 ? -80.f : 80.f, FVector::UpVector);
	}

	GetCharacterMovement()->MaxWalkSpeed = Speed;
	AddMovementInput(Dir, 1.f);
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 7.f));
	return false;
}

void AAI_GuardPatrol::FaceTowards(const FVector& Location, float DeltaSeconds)
{
	const FVector Dir = (Location - GetActorLocation()).GetSafeNormal2D();
	if (!Dir.IsNearlyZero())
	{
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 7.f));
	}
}

void AAI_GuardPatrol::StopChase()
{
	bIsAlerted = false;
	ChaseTarget = nullptr;
	RefreshTaserVisuals();
}

void AAI_GuardPatrol::TickChase(float DeltaSeconds)
{
	ACH_Prisoner* Target = ChaseTarget.Get();
	ChaseGiveUpTimer -= DeltaSeconds;
	const bool bNight = GetPhase() == EDayPhase::Night;
	const float Dist2D = Target ? FVector::Dist2D(Target->GetActorLocation(), GetActorLocation()) : 0.f;

	if (!Target || Target->IsTased() || Target->IsAdminSpectating() || Target->GetStashComponent()->bIsInSolitaryCell
		|| ChaseGiveUpTimer <= 0.f || Dist2D > 2800.f)
	{
		StopChase();
		return;
	}
	if (bNight && AGM_PrisonIsland::IsInsideCellblock(Target->GetActorLocation()))
	{
		Tell(Target, TEXT("Yatagina yetistin! Gardiyan seni uyuyor sandi."), ENotifySeverity::Success);
		StopChase();
		return;
	}

	if (TaseCooldownTimer <= 0.f && CanTasePrisoner(Target))
	{
		const UCOMP_PrisonerStash* Stash = Target->GetStashComponent();
		const bool bCaughtRedHanded = (Stash->HasContraband() && !Stash->bHasXRayProofBag) || Stash->SuspicionLevel >= FriskSuspicion;

		SetActorRotation((Target->GetActorLocation() - GetActorLocation()).GetSafeNormal2D().Rotation());
		Target->ApplyTaserStun(TaseStunDuration);
		if (bNight || bCaughtRedHanded)
		{
			Target->ArrestAfterStun();
		}
		Multicast_PlayTaserZap();
		TaseCooldownTimer = 5.0f;
		WaypointPauseTimer = TaseStunDuration;
		StopChase();
		return;
	}

	// Check if the chubby guard trips over his own feet while sprinting!
	NextTripCheckTimer -= DeltaSeconds;
	if (NextTripCheckTimer <= 0.f && Dist2D > TaseRange + 40.f && TripAnim)
	{
		if (!bHasTrippedThisChase || FMath::FRand() < 0.45f)
		{
			bHasTrippedThisChase = true;
			NextTripCheckTimer = FMath::FRandRange(6.0f, 9.0f);
			GetCharacterMovement()->StopMovementImmediately();
			Multicast_PlayTripAndFall();
			Tell(Target, TEXT("Gardiyan ayagina takilip dustu! Simdi kac!"), ENotifySeverity::Success);
			return;
		}
		NextTripCheckTimer = FMath::FRandRange(4.5f, 7.0f);
	}

	WalkTo(Target->GetActorLocation(), ChaseMoveSpeed, TaseRange * 0.6f, DeltaSeconds);
}

void AAI_GuardPatrol::BeginFrisk(ACH_Prisoner* Prisoner)
{
	FriskTarget = Prisoner;
	bSearching = false;
	FriskTimer = 0.f;
	Tell(Prisoner, TEXT("DUR! Ust aramasi, kimildama! (Rusvet icin gardiyana [E])"), ENotifySeverity::Danger);
}

void AAI_GuardPatrol::EndFrisk(float Cooldown)
{
	if (FriskTarget.IsValid())
	{
		FriskTarget->SetHandsUp(false);
	}
	FriskTarget = nullptr;
	bSearching = false;
	FriskCooldown = Cooldown;
	WaypointPauseTimer = 2.f;
}

void AAI_GuardPatrol::TickFrisk(float DeltaSeconds)
{
	ACH_Prisoner* Target = FriskTarget.Get();
	if (Target->IsTased() || Target->IsAdminSpectating() || Target->GetStashComponent()->bIsInSolitaryCell)
	{
		EndFrisk(10.f);
		return;
	}

	FriskTimer += DeltaSeconds;
	const float Distance = FVector::Dist2D(Target->GetActorLocation(), GetActorLocation());
	const bool bRunsAway = bSearching
		? FVector::Dist2D(Target->GetActorLocation(), FriskSpot) > 70.f
		: Distance > 1300.f || (FriskTimer > OrderGraceSeconds && Target->GetVelocity().SizeSquared2D() > FMath::Square(60.f));
	if (bRunsAway)
	{
		EndFrisk(FriskCooldownSeconds);
		Target->GetStashComponent()->AddSuspicion(20.f);
		Tell(Target, TEXT("GARDIYANDAN KACIYORSUN! (+%20 suphe)"), ENotifySeverity::Danger);
		ProvokeByPrisoner(Target);
		return;
	}

	FaceTowards(Target->GetActorLocation(), DeltaSeconds);
	if (bSearching)
	{
		Act = EGuardAct::Search;
		if (FriskTimer >= SearchSeconds)
		{
			EndFrisk(FriskCooldownSeconds);
			if (!PerformInspectionOnPrisoner(Target))
			{
				Target->GetStashComponent()->ReduceSuspicion(25.f);
				Tell(Target, TEXT("Temiz ciktin. (-%25 suphe) Yoluna devam et."), ENotifySeverity::Success);
			}
		}
		return;
	}

	if (FriskTimer < 1.2f)
	{
		Act = EGuardAct::Point;
	}
	else if (WalkTo(Target->GetActorLocation(), PatrolMoveSpeed * 1.2f, FriskReach, DeltaSeconds) && FriskTimer > OrderGraceSeconds)
	{
		bSearching = true;
		FriskTimer = 0.f;
		FriskSpot = Target->GetActorLocation();
		Target->SetHandsUp(true);
	}
	else if (FriskTimer > 12.f)
	{
		EndFrisk(10.f); // Cannot reach this prisoner
	}
}

void AAI_GuardPatrol::TickDirected(float DeltaSeconds)
{
	if (WalkTo(DirectedTargetLocation, PatrolMoveSpeed * 1.15f, 110.f, DeltaSeconds))
	{
		Act = DirectedAct;
		FaceTowards(DirectedLookAt, DeltaSeconds);
		DirectedTimer -= DeltaSeconds;
		if (DirectedTimer <= 0.f)
		{
			DirectedTravelTimer = 0.f;
		}
	}
	else
	{
		DirectedTravelTimer -= DeltaSeconds;
	}
}

void AAI_GuardPatrol::HoldPost(const FVector& Spot, const FVector& LookAt, float DeltaSeconds)
{
	// After a while without getting closer, the guard keeps watch from where they are
	if (NoProgressTimer > 12.f || WalkTo(Spot, PatrolMoveSpeed * 1.2f, 100.f, DeltaSeconds))
	{
		Act = EGuardAct::Watch;
		FaceTowards(LookAt, DeltaSeconds);
	}
}

void AAI_GuardPatrol::TickDuty(float DeltaSeconds)
{
	if (WaypointPauseTimer > 0.f)
	{
		WaypointPauseTimer -= DeltaSeconds;
		Act = EGuardAct::Watch;
		return;
	}

	if (GetPhase() == EDayPhase::EveningBridgeCheck && Post != EGuardPost::Road)
	{
		const FVector& Spot = Post == EGuardPost::Bridge ? BridgeCheckpoint : DormGateSpot;
		HoldPost(Spot, Spot - FVector(1000.f, 0.f, 0.f), DeltaSeconds); // Everyone comes from the main island, -X
		return;
	}

	// Lost after a chase (fell down somewhere, or behind a wall with no way back): reappear at the post once nobody watches
	if (GetActorLocation().Z < -100.f || (NoProgressTimer > 5.f && FVector::Dist2D(GetActorLocation(), HomeLocation) > 4500.f))
	{
		bool bSeen = false;
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			bSeen |= FVector::Dist(It->GetActorLocation(), GetActorLocation()) < 2500.f || FVector::Dist(It->GetActorLocation(), HomeLocation) < 1500.f;
		}
		if (!bSeen)
		{
			TeleportTo(HomeLocation, GetActorRotation(), false, true);
			NoProgressTimer = 0.f;
			return;
		}
	}

	if (PatrolWaypoints.Num() == 0)
	{
		HoldPost(HomeLocation, HomeLocation + GetActorForwardVector() * 1000.f, DeltaSeconds);
		return;
	}

	const bool bArrived = WalkTo(PatrolWaypoints[CurrentWaypointIndex], PatrolMoveSpeed, 120.f, DeltaSeconds);
	if (bArrived || NoProgressTimer > 7.f)
	{
		CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
		WaypointPauseTimer = bArrived ? FMath::Max(WaypointPauseSeconds, 3.f) : 0.f;
	}
}

void AAI_GuardPatrol::LookForPrisoners(float DeltaSeconds)
{
	const EDayPhase Phase = GetPhase();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		if (!Stash || Stash->bIsInSolitaryCell || Prisoner->IsTased() || !CanSeePrisoner(Prisoner))
		{
			continue;
		}

		if (Phase == EDayPhase::Night)
		{
			if (AGM_PrisonIsland::IsInsideCellblock(Prisoner->GetActorLocation()))
			{
				continue;
			}
			if (ShoutCooldown <= 0.f)
			{
				ShoutCooldown = 10.f;
				Tell(Prisoner, TEXT("Fener isigi ustunde! Saklan, yoksa yakalanirsin."), ENotifySeverity::Warning);
			}
			Stash->AddSuspicion(NightSpotSuspicionPerSecond * DeltaSeconds);
			if (Stash->SuspicionLevel >= FriskSuspicion)
			{
				Tell(Prisoner, TEXT("GARDIYAN SENI GORDU! Kogusa kac!"), ENotifySeverity::Danger);
				ProvokeByPrisoner(Prisoner);
				return;
			}
			continue;
		}

		const bool bAlreadyFrisked = Prisoner->IsHandsUp();
		if (Stash->SuspicionLevel >= FriskSuspicion && FriskCooldown <= 0.f && !bAlreadyFrisked && DirectedTravelTimer <= 0.f
			&& FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) < FriskNoticeDistance)
		{
			BeginFrisk(Prisoner);
			return;
		}
		if (Phase == EDayPhase::EveningBridgeCheck && ShoutCooldown <= 0.f && !AGM_PrisonIsland::IsOnDormIsland(Prisoner->GetActorLocation()))
		{
			ShoutCooldown = 12.f;
			Tell(Prisoner, TEXT("Gardiyan: Herkes kogusa! Kapi kapanmak uzere!"), ENotifySeverity::Warning);
			WaypointPauseTimer = FMath::Max(WaypointPauseTimer, 1.5f);
			FaceTowards(Prisoner->GetActorLocation(), 1.f);
		}
	}
}

void AAI_GuardPatrol::Interact_Implementation(AController* Interactor)
{
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || Prisoner->IsAdminSpectating())
	{
		return;
	}
	if (bIsAlerted || TripPhaseTimer > 0.f || StandUpPhaseTimer > 0.f)
	{
		Tell(Prisoner, TEXT("Su an seni dinleyecek halde degil!"), ENotifySeverity::Warning);
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const bool bMyFrisk = FriskTarget == Prisoner;
	if (bMyFrisk || Stash->SuspicionLevel >= BribeWorthSuspicion)
	{
		if (!Stash->SpendPersonalCoins(BribePrice))
		{
			Tell(Prisoner, TEXT("Gardiyan: Bos cep konusmaz. ($75 lazim)"), ENotifySeverity::Warning);
			return;
		}
		Stash->ReduceSuspicion(30.f);
		if (bMyFrisk)
		{
			EndFrisk(FriskCooldownSeconds);
		}
		Tell(Prisoner, TEXT("Gardiyan parayi cebe atti: Ben bir sey gormedim. (-%30 suphe)"), ENotifySeverity::Success);
		return;
	}

	static const TCHAR* const Lines[] = {
		TEXT("Gardiyan: Kotani doldur, aksam rahat edersin."),
		TEXT("Gardiyan: Baliklarin ici kontrol edilmiyor... Yani, ediliyor! Isine bak."),
		TEXT("Gardiyan: Gece yoklama var. Yatagindan kacani hucreye atarim."),
		TEXT("Gardiyan: O sigorta kutusu yine atarsa ben tamir edecegim. Of."),
		TEXT("Gardiyan: Iri Kemal'i bilek guresinde yenen cikmadi daha."),
	};
	Tell(Prisoner, Lines[FMath::RandHelper(UE_ARRAY_COUNT(Lines))]);
	if (DirectedTravelTimer <= 0.f)
	{
		FaceTowards(Prisoner->GetActorLocation(), 1.f);
		WaypointPauseTimer = FMath::Max(WaypointPauseTimer, 2.f);
	}
}

FText AAI_GuardPatrol::GetInteractPrompt_Implementation() const
{
	if (bIsAlerted)
	{
		return FText::GetEmpty();
	}
	const APlayerController* LocalPlayer = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Prisoner = LocalPlayer ? Cast<ACH_Prisoner>(LocalPlayer->GetPawn()) : nullptr;
	const bool bBribe = Prisoner && (Prisoner->IsHandsUp() || Prisoner->GetStashComponent()->SuspicionLevel >= BribeWorthSuspicion);
	return FText::FromString(bBribe ? FString::Printf(TEXT("[E] Rusvet Ver ($%d)"), BribePrice) : TEXT("[E] Gardiyanla Konus"));
}

void AAI_GuardPatrol::UpdateLocomotionAnimation()
{
	if (TripPhaseTimer > 0.f || StandUpPhaseTimer > 0.f || AttackAnimTimer > 0.f)
	{
		return;
	}

	USkeletalMeshComponent* GuardMesh = GetMesh();
	if (!GuardMesh || !GuardMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	const float Speed2D = GetVelocity().Size2D();
	UAnimSequence* DesiredAnim = IdleAnim;
	if (Speed2D >= 320.f && RunAnim)
	{
		DesiredAnim = RunAnim;
	}
	else if (Speed2D >= 15.f && WalkAnim)
	{
		DesiredAnim = WalkAnim;
	}
	else if (UAnimSequence* ActAnim = ActAnims[static_cast<int32>(Act)])
	{
		DesiredAnim = ActAnim;
	}

	if (DesiredAnim && DesiredAnim != ActiveLocomotionAnim)
	{
		ActiveLocomotionAnim = DesiredAnim;
		GuardMesh->SetPlayRate(1.0f);
		GuardMesh->PlayAnimation(DesiredAnim, true);
	}
}

bool AAI_GuardPatrol::CanTasePrisoner(const ACH_Prisoner* TargetPrisoner) const
{
	if (!TargetPrisoner || TargetPrisoner->IsAdminSpectating() || !GetWorld())
	{
		return false;
	}

	const FVector MyLoc = GetActorLocation();
	const FVector TargetLoc = TargetPrisoner->GetActorLocation();
	if (FMath::Abs(TargetLoc.Z - MyLoc.Z) > TaseMaxHeightDiff)
	{
		return false;
	}
	if (FVector::Dist(MyLoc, TargetLoc) > TaseRange)
	{
		return false;
	}

	const FVector EyeLoc = MyLoc + FVector(0.f, 0.f, 60.f);
	const FVector TargetBodyLoc = TargetLoc + FVector(0.f, 0.f, 40.f);
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardTaseLoS), false);
	Params.AddIgnoredActor(this);
	Params.AddIgnoredActor(TargetPrisoner);

	if (GetWorld()->LineTraceSingleByChannel(Hit, EyeLoc, TargetBodyLoc, ECC_Visibility, Params))
	{
		return Hit.GetActor() == TargetPrisoner;
	}
	return true;
}

bool AAI_GuardPatrol::CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const
{
	if (!TargetPrisoner || TargetPrisoner->IsAdminSpectating() || !GetWorld())
	{
		return false;
	}

	const FVector EyeLoc = GetActorLocation() + FVector(0.f, 0.f, 60.f);
	const FVector TargetLoc = TargetPrisoner->GetActorLocation() + FVector(0.f, 0.f, 40.f);
	const FVector ToTarget = TargetLoc - EyeLoc;
	const float DistSq = ToTarget.SizeSquared();

	if (DistSq > FMath::Square(SightDistance) || DistSq <= KINDA_SMALL_NUMBER)
	{
		return false;
	}

	const FVector Dir = ToTarget.GetSafeNormal();
	const float CosThreshold = FMath::Cos(FMath::DegreesToRadians(SightConeHalfAngleDegrees));
	if (FVector::DotProduct(GetActorForwardVector(), Dir) < CosThreshold)
	{
		return false;
	}

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(this);
	if (GetWorld()->LineTraceSingleByChannel(HitResult, EyeLoc, TargetLoc, ECC_Visibility, Params))
	{
		return HitResult.GetActor() == TargetPrisoner;
	}

	return true;
}

bool AAI_GuardPatrol::PerformInspectionOnPrisoner(ACH_Prisoner* TargetPrisoner)
{
	if (!HasAuthority() || !TargetPrisoner || !TargetPrisoner->GetStashComponent())
	{
		return false;
	}

	const UCOMP_PrisonerStash* Stash = TargetPrisoner->GetStashComponent();
	AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>();
	if (!GM || !Stash->HasContraband() || Stash->bHasXRayProofBag)
	{
		return false;
	}

	GM->SendToSolitary(TargetPrisoner); // Takes the contraband as well
	return true;
}
