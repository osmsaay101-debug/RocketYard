#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "WorkStations/FarmCropPlot.h"
#include "MaterialDomain.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/GuardRules.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/COMP_SeaJunk.h"
#include "WorkStations/CaveOddity.h"
#include "Core/DormLayout.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/RYAvatarTypes.h"
#include "Engine/DataTable.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Animation/AnimSequence.h"
#include "Animation/ABP_Guard.h"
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
#include "Audio/COMP_Footsteps.h"

namespace
{
	constexpr float FriskSuspicion = 50.f;          // From here on a guard takes an interest
	constexpr float FriskNoticeDistance = 900.f;
	constexpr float FriskReach = 150.f;
	constexpr float FriskCooldownSeconds = 45.f;
	constexpr float OrderGraceSeconds = 2.5f;       // Time to stop after being told to
	constexpr float SearchSeconds = 3.f;

	const FVector BridgeCheckpoint(3730.f, -14345.f, 490.f);
	const FVector DormGateSpot(8960.f, -14270.f, 490.f);
	const FVector FreeNightSpot(4600.f, -14520.f, 490.f); // G-127: the far end of the bridge, where the dorm's guard spends a night without a watch
	constexpr float GatePatience = 90.f;
	constexpr float GateReach = 100.f; // wide enough that a prisoner on the spot does not keep him from it

	// RightHand bone in the aiming pose of Anim_Av_Guard_Tase (component space, the skeleton carries a x100 scale)
	const FTransform AimingHand(FQuat(0.64668f, -0.05960f, -0.75994f, -0.02729f), FVector(-8.77f, 42.10f, 107.14f), FVector(100.f));
	// Where the taser belongs in that pose: barrel forward, grip in the fist
	const FTransform AimedTaser(FRotator(0.f, 90.f, 0.f), FVector(-5.8f, 53.8f, 111.3f), FVector(1.3f));
}

AAI_GuardPatrol::AAI_GuardPatrol()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	bUseControllerRotationYaw = false;
	FootstepsComponent = CreateDefaultSubobject<UCOMP_Footsteps>(TEXT("FootstepsComponent"));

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

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> GuardMeshFinder(TEXT("/Game/Art/Characters/Avatar/SK_Av_Body.SK_Av_Body"));
		if (GuardMeshFinder.Succeeded())
		{
			GuardMesh->SetSkeletalMesh(GuardMeshFinder.Object); // G-161: dressed in OnRep_Look
		}
		GuardMesh->SetAnimationMode(EAnimationMode::AnimationBlueprint);
		GuardMesh->AnimClass = UABP_Guard::StaticClass();
		GuardMesh->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	}

	static ConstructorHelpers::FObjectFinder<UDataTable> RulesFinder(TEXT("/Game/Data/DT_GuardRules.DT_GuardRules"));
	RulesTable = RulesFinder.Object;

	static ConstructorHelpers::FObjectFinder<UAnimSequence> TaseFinder(TEXT("/Game/Art/Characters/Avatar/Anim_Av_Guard_Tase.Anim_Av_Guard_Tase"));
	TaseAnim = TaseFinder.Object;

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
	ChestLamp->SetCastShadows(false); // F7-07: three moving shadowed lamps were a large part of the night cost
	ChestLamp->SetVisibility(false);

	// Taser in the guard's right hand, shown when alerted / chasing
	TaserMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TaserMesh"));
	TaserMesh->SetupAttachment(GetMesh(), TEXT("RightHand"));
	TaserMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TaserMesh->SetRelativeTransform(AimedTaser.GetRelativeTransform(AimingHand));
	TaserMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> WhistleFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_RefWhistle.SM_Dorm_RefWhistle"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> YellowFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_RefCard_Yellow.SM_Dorm_RefCard_Yellow"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> RedFinder(TEXT("/Game/Art/DormIsland/SM_Dorm_RefCard_Red.SM_Dorm_RefCard_Red"));
	WhistleMesh = WhistleFinder.Succeeded() ? WhistleFinder.Object : nullptr; // G-179
	CardMeshes[0] = YellowFinder.Succeeded() ? YellowFinder.Object : nullptr;
	CardMeshes[1] = RedFinder.Succeeded() ? RedFinder.Object : nullptr;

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
	TaserSparkLight->SetCastShadows(false); // F7-07: a 2.4 m spark needs no shadow
	TaserSparkLight->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<USoundBase> TaserSfxFinder(TEXT("/Game/Audio/Environment/SC_Guard_Taser.SC_Guard_Taser"));
	if (TaserSfxFinder.Succeeded())
	{
		TaserSound = TaserSfxFinder.Object;
	}
}

void AAI_GuardPatrol::BeginPlay()
{
	Super::BeginPlay();

	// F7-08: spread the guards' sight scans over different frames
	SightScanTimer = FMath::FRandRange(0.f, SightScanInterval);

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
		// G-50: the looks in turn, in the order the guards come
		const int32 NumLooks = FRYAvatarTables::PresetsOf(TEXT("Guard")).Num();
		int32 Before = 0;
		for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
		{
			Before += *It != this && It->HasActorBegunPlay() && It->Post != EGuardPost::Dorm ? 1 : 0;
		}
		// G-179: Guard_2 is the referee's, with a cap: his raised arm would go through the brim of a hat
		Before += Before >= 1 ? 1 : 0;
		Look = NumLooks > 0 ? Before % NumLooks : 0;
		if (AGM_PrisonIsland::IsOnDormIsland(HomeLocation))
		{
			Look = NumLooks > 1 ? 1 : 0;
			Post = EGuardPost::Dorm;
			// The placed route cuts through the cellblock; walk the yard, pass between the door and the gym (G-27) and look
			// down the east side instead
			const auto AtDorm = [Dorm = RYDormLayout::Dorm()](const FVector& At) { return RYDormLayout::InYard(Dorm.TransformPosition(At)); }; // G-129: the points along the building go where it goes
			PatrolWaypoints = { FVector(11300.f, -14700.f, 540.f), FVector(11300.f, -15900.f, 540.f), AtDorm(FVector(12400.f, -16330.f, 540.f)), AtDorm(FVector(13000.f, -16345.f, 540.f)),
				AtDorm(FVector(13000.f, -17300.f, 540.f)), AtDorm(FVector(13000.f, -16345.f, 540.f)), AtDorm(FVector(12400.f, -16330.f, 540.f)), FVector(11300.f, -15900.f, 540.f) };
		}
		else if (FVector::Dist2D(HomeLocation, BridgeCheckpoint) < 2500.f)
		{
			Post = EGuardPost::Bridge;
		}
	}

	OnRep_Look();
	RefreshTaserVisuals();
	// Guards placed in the map before F3-02 saved the old single-clip mode
	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		if (GuardMesh->GetAnimationMode() != EAnimationMode::AnimationBlueprint || GuardMesh->GetAnimClass() != UABP_Guard::StaticClass())
		{
			GuardMesh->SetAnimInstanceClass(UABP_Guard::StaticClass());
		}
	}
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
	DOREPLIFETIME(AAI_GuardPatrol, Look);
	DOREPLIFETIME(AAI_GuardPatrol, FriskTarget);
	DOREPLIFETIME(AAI_GuardPatrol, bBlind);
	DOREPLIFETIME(AAI_GuardPatrol, bShowsEarly);
}

void AAI_GuardPatrol::OnRep_Look()
{
	const TArray<FName> Looks = FRYAvatarTables::PresetsOf(TEXT("Guard"));
	if (Looks.IsValidIndex(Look))
	{
		UCOMP_Avatar::Dress(GetMesh(), Looks[Look], true); // G-161
	}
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
	WatchTarget.Reset();
	StopFollowing(0.f);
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
	// G-106: at night the dorm pier and docked boats are a safe zone. G-127: so is the free yard, and nobody walks through the locked gate.
	if (GetPhase() == EDayPhase::Night && ((Post != EGuardPost::Mine && AGM_PrisonIsland::IsOnDormPier(TargetLoc)) || AGM_PrisonIsland::IsInFreeYard(GetWorld(), TargetLoc)))
	{
		return;
	}
	if (IsShutOff(TargetLoc))
	{
		return;
	}
	DirectedTargetLocation = TargetLoc;
	DirectedLookAt = LookAt;
	DirectedAct = ArrivalAct;
	DirectedTimer = FMath::Max(2.f, HoldSeconds);
	DirectedTravelTimer = FMath::Max(20.f, PatienceTo(TargetLoc)); // G-171: long enough to get there (G-132)
	WaypointPauseTimer = 0.f;
	NoProgressTimer = 0.f;
	bDirectedByNoise = false;
	bDirectedInHaste = false;
	NoiseListenTimer = 0.f;
	SuspiciousTarget.Reset();
}

void AAI_GuardPatrol::ConfigureAsMineGuard(const TArray<FVector>& InWaypoints)
{
	if (!HasAuthority())
	{
		return;
	}
	Post = EGuardPost::Mine;
	PatrolWaypoints = InWaypoints;
	CurrentWaypointIndex = 0;
	if (InWaypoints.Num() > 0)
	{
		HomeLocation = InWaypoints[0];
	}
}

void AAI_GuardPatrol::InvestigateSuspiciousPrisoner(ACH_Prisoner* Target)
{
	if (!HasAuthority() || !Target || GetDownPhase() != 0 || bIsAlerted)
	{
		return;
	}
	const FVector TargetLoc = Target->GetActorLocation();
	if ((GetPhase() == EDayPhase::Night && Post != EGuardPost::Mine && AGM_PrisonIsland::IsOnDormPier(TargetLoc))
		|| AGM_PrisonIsland::IsInFreeYard(GetWorld(), TargetLoc) || IsShutOff(TargetLoc))
	{
		return;
	}
	DirectToLocation(TargetLoc, 6.f, TargetLoc, EGuardAct::Search);
	SuspiciousTarget = Target;
	NoiseListenTimer = 0.9f;
}

bool AAI_GuardPatrol::CanAcceptDirectorWatch() const
{
	return !bIsAlerted && !RefereeOf.IsValid()
		&& !FriskTarget.IsValid()
		&& !SuspiciousTarget.IsValid()
		&& !FollowTarget.IsValid()
		&& GetDownPhase() == 0
		&& DirectedTravelTimer <= 0.f
		&& (Post == EGuardPost::Road || Post == EGuardPost::Bridge);
}

int32 AAI_GuardPatrol::CallToNoise(UWorld* World, const FVector& Where, float Range, int32 Most)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return 0;
	}
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	const bool bNightSafePier = GS && GS->CurrentPhase == EDayPhase::Night && AGM_PrisonIsland::IsOnDormPier(Where);
	if (bNightSafePier || AGM_PrisonIsland::IsInFreeYard(World, Where))
	{
		return 0;
	}
	TArray<AAI_GuardPatrol*> Ears;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const FVector Off = It->GetActorLocation() - Where;
		const bool bBusy = It->bIsAlerted || It->FriskTarget.IsValid() || It->FollowTarget.IsValid() || It->GetDownPhase() != 0 || (It->DirectedTravelTimer > 0.f && !It->bDirectedByNoise)
			|| (It->Post != EGuardPost::Road && It->Post != EGuardPost::Mine && It->GetPhase() == EDayPhase::EveningBridgeCheck); // the evening check stays manned
		// They walk straight over the ground: nobody comes down the shaft or up a cliff
		if (!bBusy && Off.Size() < Range && FMath::Abs(Off.Z) < 500.0 && !It->IsShutOff(Where))
		{
			Ears.Add(*It);
		}
	}
	Ears.Sort([&Where](const AAI_GuardPatrol& A, const AAI_GuardPatrol& B)
	{
		return FVector::DistSquared(A.GetActorLocation(), Where) < FVector::DistSquared(B.GetActorLocation(), Where);
	});
	const int32 Going = FMath::Clamp(Most, 0, Ears.Num());
	for (int32 i = 0; i < Going; ++i)
	{
		Ears[i]->DirectToLocation(Where + (Ears[i]->GetActorLocation() - Where).GetSafeNormal2D() * 160.0, 5.f, Where);
		Ears[i]->bDirectedByNoise = true;
		Ears[i]->NoiseListenTimer = 1.5f; // G-106: pause and shine chest lamp toward noise before walking over
		Ears[i]->VisitNoise(Where); // G-171: and then he leaves again
	}
	return Going;
}

void AAI_GuardPatrol::CallToGate(UWorld* World, const FVector& Gate, float Seconds)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	AAI_GuardPatrol* Runner = nullptr;
	double Best = Rules.GateCallRange;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const double Away = FVector::Dist(It->GetActorLocation(), Gate);
		if (Away < Best && It->Post != EGuardPost::Mine && !It->bIsAlerted && !It->FriskTarget.IsValid() && !It->XRaySearch.IsValid() && !It->FollowTarget.IsValid()
			&& It->GetDownPhase() == 0 && !It->IsShutOff(Gate))
		{
			Best = Away;
			Runner = *It;
		}
	}
	if (Runner)
	{
		// Where the evening check stands: beside the way through, everyone with something to hide comes from the main island
		Runner->DirectToLocation(BridgeCheckpoint, Seconds + Rules.GateStaySeconds, BridgeCheckpoint - FVector(1000.f, 0.f, 0.f), EGuardAct::Watch);
		Runner->bDirectedInHaste = true;
	}
}

bool AAI_GuardPatrol::SearchAtGate(UWorld* World, const FVector& Gate, ACH_Prisoner* Prisoner)
{
	if (!World || World->GetNetMode() == NM_Client || !Prisoner || Prisoner->IsTased())
	{
		return false;
	}
	const AGS_IslandState* GS = World->GetGameState<AGS_IslandState>();
	if (GS && GS->CurrentPhase == EDayPhase::Night)
	{
		return false; // nobody is searched at night: whoever is seen is chased
	}
	const float Range = FGuardRulesRow::Get().HandSearchRange;
	AAI_GuardPatrol* Searcher = nullptr;
	double Best = Range;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		if (It->FriskTarget == Prisoner)
		{
			return true; // already at it
		}
		const FVector Off = It->GetActorLocation() - Gate;
		if (Off.Size() < Best && FMath::Abs(Off.Z) < 300.0 && !It->bIsAlerted && !It->FriskTarget.IsValid() && !It->XRaySearch.IsValid() && It->GetDownPhase() == 0
			&& It->IsFairGame(Prisoner) && !It->IsShutOff(Prisoner->GetActorLocation()))
		{
			Best = Off.Size();
			Searcher = *It;
		}
	}
	if (!Searcher)
	{
		return false;
	}
	Searcher->BeginFrisk(Prisoner);
	Searcher->bGateSearch = true;
	return true;
}

void AAI_GuardPatrol::Multicast_PlayTaserZap_Implementation()
{
	TaserFlashTimer = 1.15f;
	RefreshTaserVisuals();
	if (TaseAnim && TripPhaseTimer <= 0.f && StandUpPhaseTimer <= 0.f)
	{
		if (URYCharacterAnimInstance* Anim = Cast<URYCharacterAnimInstance>(GetMesh()->GetAnimInstance()))
		{
			Anim->PlayUpperBody(TaseAnim);
		}
	}

	if (TaserSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, TaserSound, GetActorLocation(), 1.0f, 1.0f);
	}
}

void AAI_GuardPatrol::Multicast_PlayTripAndFall_Implementation()
{
	// The animation graph plays the trip while the timer runs (GetDownPhase)
	TripPhaseTimer = 2.60f;
	StandUpPhaseTimer = 0.f;
}

void AAI_GuardPatrol::Multicast_PlayStandUp_Implementation()
{
	// The graph plays the shortened stand-up; the guard stays down exactly as long as it takes
	TripPhaseTimer = 0.f;
	StandUpPhaseTimer = UABP_Guard::GetStandUpSeconds();
}

bool AAI_GuardPatrol::BlindWithUndies()
{
	if (!HasAuthority() || bBlind)
	{
		return false;
	}
	if (bIsAlerted)
	{
		StopChase();
	}
	if (FriskTarget.IsValid())
	{
		EndFrisk(10.f);
	}
	StopFollowing(10.f);
	DirectedTravelTimer = 0.f;
	GetCharacterMovement()->StopMovementImmediately();
	BlindTimer = 5.f;
	bFellBlind = false;
	bBlind = true;
	OnRep_Blind();
	ForceNetUpdate();
	return true;
}

void AAI_GuardPatrol::OnRep_Blind()
{
	if (BlindMesh)
	{
		BlindMesh->DestroyComponent();
		BlindMesh = nullptr;
	}
	if (bBlind)
	{
		BlindMesh = UCOMP_SeaJunk::DrawUndiesOn(this);
	}
}

void AAI_GuardPatrol::TickBlind(float DeltaSeconds)
{
	BlindTimer -= DeltaSeconds;
	if (BlindTimer <= 0.f)
	{
		bBlind = false;
		OnRep_Blind();
		ForceNetUpdate();
		const FVector Ahead = GetActorForwardVector();
		ACaveOddity::Pop(GetWorld(), ACaveOddity::JunkRow(ECaveOddity::Undies), GetActorLocation() + Ahead * 45.0 + FVector(0.0, 0.0, 40.0), Ahead * 120.0 + FVector(0.0, 0.0, 80.0));
	}
	else if (!bFellBlind && BlindTimer < 2.9f)
	{
		bFellBlind = true;
		if (GetDownPhase() == 0)
		{
			Multicast_PlayTripAndFall();
		}
	}
	else if (GetDownPhase() == 0)
	{
		Act = EGuardAct::Search;
		AddActorWorldRotation(FRotator(0.f, 95.f * FMath::Sin(BlindTimer * 4.2f) * DeltaSeconds, 0.f));
	}
}

void AAI_GuardPatrol::Fling(const FVector& Velocity)
{
	if (!HasAuthority())
	{
		return;
	}
	if (bIsAlerted)
	{
		StopChase();
	}
	if (FriskTarget.IsValid())
	{
		EndFrisk(10.f);
	}
	if (GetDownPhase() != 1)
	{
		Multicast_PlayTripAndFall();
	}
	LaunchCharacter(Velocity, true, true);
}

void AAI_GuardPatrol::Tick(float DeltaSeconds)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(RY_GuardTick); // F7-08: shows the guard's own tick work in Insights
	Super::Tick(DeltaSeconds);

	ChestLamp->SetVisibility(bShowsEarly || GetPhase() == EDayPhase::Night);
	HoldTorch(); // G-171
	ShowSign(); // G-179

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

	const bool bWasBlind = bBlind; // G-165
	if (HasAuthority() && bBlind)
	{
		TickBlind(DeltaSeconds);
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
		}
		return;
	}

	if (HasAuthority() && !bWasBlind)
	{
		TaseCooldownTimer = FMath::Max(0.f, TaseCooldownTimer - DeltaSeconds);
		FriskCooldown = FMath::Max(0.f, FriskCooldown - DeltaSeconds);
		ShoutCooldown = FMath::Max(0.f, ShoutCooldown - DeltaSeconds);
		FollowRestTimer = FMath::Max(0.f, FollowRestTimer - DeltaSeconds);

		Act = EGuardAct::None;
		PassTurn(DeltaSeconds); // G-171
		if (bIsAlerted)
		{
			TickChase(DeltaSeconds);
		}
		else if (XRaySearch.IsValid() || XRayTimer > 0.f)
		{
			TickXRaySearch(DeltaSeconds); // G-205
		}
		else if (FriskTarget.IsValid())
		{
			TickFrisk(DeltaSeconds);
		}
		else
		{
			const bool bReferee = TickReferee(DeltaSeconds);
			if (bReferee)
			{
				// G-179: he has eyes for the ball only
			}
			else if (TickGate(DeltaSeconds))
			{
				// G-127: on the way to the other side of the bridge gate
			}
			else if (TickTrick(DeltaSeconds))
			{
				// G-171: somebody keeps him busy
			}
			else if (DirectedTravelTimer > 0.f)
			{
				TickDirected(DeltaSeconds);
			}
			else if (!TickFollow(DeltaSeconds))
			{
				TickDuty(DeltaSeconds);
			}
			// F7-08: scan for prisoners every SightScanInterval; the elapsed time keeps suspicion per second the same
			SightScanTimer += DeltaSeconds;
			if (SightScanTimer >= SightScanInterval)
			{
				const float Elapsed = SightScanTimer;
				SightScanTimer = 0.f;
				if (!bReferee)
				{
					LookForPrisoners(Elapsed);
				}
			}
		}
	}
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

AAI_GuardPatrol* AAI_GuardPatrol::FindDormGuard(const UWorld* World)
{
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		if (It->Post == EGuardPost::Dorm)
		{
			return *It;
		}
	}
	return nullptr;
}

bool AAI_GuardPatrol::IsLeftAlone(const FVector& Where) const
{
	return AGM_PrisonIsland::IsInsideCellblock(Where) || (Post != EGuardPost::Mine && AGM_PrisonIsland::IsOnDormPier(Where))
		|| AGM_PrisonIsland::IsInFreeYard(GetWorld(), Where);
}

bool AAI_GuardPatrol::IsShutOff(const FVector& Where) const
{
	const ADormBridgeGate* Gate = Post == EGuardPost::Mine ? nullptr : ADormBridgeGate::Find(GetWorld());
	return Gate && Gate->bIsLocked && Gate->IsInside(Where) != Gate->IsInside(GetActorLocation());
}

bool AAI_GuardPatrol::IsWatched(const FVector& Where) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (FVector::Dist(It->GetActorLocation(), GetActorLocation()) < 2500.0 || FVector::Dist(It->GetActorLocation(), Where) < 1500.0)
		{
			return true;
		}
	}
	return false;
}

void AAI_GuardPatrol::Reappear(const FVector& Where)
{
	TeleportTo(Where, GetActorRotation(), false, true);
	SnapToGroundSafe();
	NoProgressTimer = 0.f;
}

bool AAI_GuardPatrol::TickGate(float DeltaSeconds)
{
	const EDayPhase Phase = GetPhase();
	ADormBridgeGate* Gate = Post == EGuardPost::Dorm && Phase != EDayPhase::EveningBridgeCheck ? ADormBridgeGate::Find(GetWorld()) : nullptr;
	if (!Gate)
	{
		bInGate = false;
		return false;
	}
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	const bool bInside = !(GS && GS->bYardFree); // where he belongs now
	const FVector Near = Gate->GetSpot(!bInside), Far = Gate->GetSpot(bInside);
	if (bInGate && FVector::Dist2D(GetActorLocation(), Gate->GetActorLocation()) > 450.0)
	{
		bInGate = false; // called away on the way through
	}
	const bool bSentOut = !Gate->bIsLocked && DirectedTravelTimer > 0.f; // by day: he comes home once he has seen to it
	if (!bInGate && (bSentOut || Gate->IsInside(GetActorLocation()) == bInside))
	{
		GateTimer = 0.f;
		return false;
	}

	GateTimer += DeltaSeconds;
	if (!bInGate)
	{
		if (WalkAround(Near, PatrolMoveSpeed * 1.2f, GateReach, DeltaSeconds))
		{
			bInGate = true;
			GateTimer = 0.f;
			return true;
		}
		// Fell down somewhere, or stuck behind a wall: he still has to be gone, or there
		const bool bLost = GetActorLocation().Z < -100.f || GateTimer > GatePatience
			|| (NoProgressTimer > 5.f && FVector::Dist2D(GetActorLocation(), Gate->GetActorLocation()) > 700.0);
		if (bLost && (GateTimer > GatePatience * 1.5f || !IsWatched(Far)))
		{
			Reappear(Far);
			GateTimer = 0.f;
		}
		return true;
	}
	if (!Gate->LetThrough(this))
	{
		FaceTowards(Far, DeltaSeconds);
		GateTimer = 0.f;
		return true;
	}
	const bool bThrough = WalkTo(Far, PatrolMoveSpeed, GateReach, DeltaSeconds);
	if (bThrough || GateTimer > 8.f)
	{
		if (!bThrough)
		{
			Reappear(Far);
		}
		Gate->ShutBehind(this);
		bInGate = false;
		GateTimer = 0.f;
		WaypointPauseTimer = 0.f;
	}
	return true;
}

bool AAI_GuardPatrol::WalkAround(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds)
{
	WayTimer -= DeltaSeconds;
	if (WayTimer <= 0.f || FVector::DistSquared2D(Goal, WayGoal) > FMath::Square(60.f) || FVector::Dist2D(GetActorLocation(), WayNext) < 70.f)
	{
		WayTimer = 1.5f;
		WayGoal = Goal;
		const FVector Here = GetActorLocation();
		WayNext = FindNextOnWay(FVector::Dist2D(Here, WayNext) < 70.f ? WayNext : Here, Goal);
	}
	if (FVector::DistSquared2D(WayNext, Goal) > 1.f)
	{
		WalkTo(WayNext, Speed, 40.f, DeltaSeconds);
		return FVector::Dist2D(GetActorLocation(), Goal) <= AcceptRadius;
	}
	return WalkTo(Goal, Speed, AcceptRadius, DeltaSeconds);
}

FVector AAI_GuardPatrol::FindNextOnWay(const FVector& From, const FVector& Goal) const
{
	// The shortest way over the points of his round, from each to every other that can be reached in a straight line
	const double Z = GetActorLocation().Z + 25.0;
	TArray<FVector, TInlineAllocator<16>> At;
	At.Add(FVector(From.X, From.Y, Z));
	At.Add(FVector(Goal.X, Goal.Y, Z));
	for (const FVector& P : PatrolWaypoints)
	{
		const FVector Flat(P.X, P.Y, Z);
		if (!At.ContainsByPredicate([&Flat](const FVector& Q) { return FVector::DistSquared2D(Flat, Q) < 1.0; }))
		{
			At.Add(Flat);
		}
	}
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardWay), false, this);
	FCollisionResponseParams Solid(ECR_Block);
	Solid.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	Solid.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
	const FCollisionShape Body = FCollisionShape::MakeCapsule(42.f, 60.f); // what is lower than his knees he steps over
	auto IsOpen = [&](int32 A, int32 B)
	{
		return !GetWorld()->SweepTestByChannel(At[A], At[B], FQuat::Identity, ECC_Pawn, Body, Params, Solid);
	};
	TArray<double, TInlineAllocator<16>> Far;
	TArray<int32, TInlineAllocator<16>> Before;
	TArray<bool, TInlineAllocator<16>> Done;
	Far.Init(TNumericLimits<double>::Max(), At.Num());
	Before.Init(INDEX_NONE, At.Num());
	Done.Init(false, At.Num());
	Far[0] = 0.0;
	for (;;)
	{
		int32 Here = INDEX_NONE;
		for (int32 i = 0; i < At.Num(); ++i)
		{
			if (!Done[i] && Far[i] < TNumericLimits<double>::Max() && (Here == INDEX_NONE || Far[i] < Far[Here]))
			{
				Here = i;
			}
		}
		if (Here == INDEX_NONE)
		{
			return Goal; // no way known: straight ahead, WalkTo feels its way along what is there
		}
		if (Here == 1)
		{
			break;
		}
		Done[Here] = true;
		for (int32 i = 1; i < At.Num(); ++i)
		{
			const double Way = Far[Here] + FVector::Dist2D(At[Here], At[i]);
			if (!Done[i] && Way < Far[i] && IsOpen(Here, i))
			{
				Far[i] = Way;
				Before[i] = Here;
			}
		}
	}
	int32 Next = 1;
	while (Before[Next] != 0)
	{
		Next = Before[Next];
	}
	return Next == 1 ? Goal : At[Next];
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
	if (bNight && IsLeftAlone(Target->GetActorLocation()))
	{
		if (AGM_PrisonIsland::IsInsideCellblock(Target->GetActorLocation()))
		{
			Tell(Target, TEXT("Yatağına yetiştin! Gardiyan seni uyuyor sandı."), ENotifySeverity::Success);
		}
		StopChase();
		return;
	}
	if (Dist2D < TaseRange + 65.f && UCOMP_SeaJunk::Stinks(Target)) // G-165: just out of his arm's reach
	{
		Tell(Target, TEXT("Öğğ! Gardiyan kokuna dayanamadı."), ENotifySeverity::Success);
		StopChase();
		WaypointPauseTimer = 2.f;
		FriskCooldown = FMath::Max(FriskCooldown, 10.f);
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
	if (NextTripCheckTimer <= 0.f && Dist2D > TaseRange + 40.f)
	{
		if (!bHasTrippedThisChase || FMath::FRand() < 0.45f)
		{
			bHasTrippedThisChase = true;
			NextTripCheckTimer = FMath::FRandRange(6.0f, 9.0f);
			GetCharacterMovement()->StopMovementImmediately();
			Multicast_PlayTripAndFall();
			Tell(Target, TEXT("Gardiyan ayağına takılıp düştü! Şimdi kaç!"), ENotifySeverity::Success);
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
	bGateSearch = false;
	FriskTimer = 0.f;
	Tell(Prisoner, TEXT("DUR! Üst araması, kımıldama! (Rüşvet için gardiyana [E])"), ENotifySeverity::Danger);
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

AAI_GuardPatrol* AAI_GuardPatrol::FindXRaySearcher(UWorld* World, const FVector& Gate, const ACH_Prisoner* Prisoner)
{
	AAI_GuardPatrol* Searcher = nullptr;
	double Best = FGuardRulesRow::Get().XRayCallRange;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const FVector Off = It->GetActorLocation() - Gate;
		if (Off.Size() < Best && FMath::Abs(Off.Z) < 300.0 && It->Post != EGuardPost::Mine && !It->bIsAlerted && !It->bBlind && It->GetDownPhase() == 0
			&& !It->FriskTarget.IsValid() && !It->XRaySearch.IsValid() && !It->RefereeOf.IsValid() && It->IsFairGame(Prisoner) && !It->IsShutOff(Prisoner->GetActorLocation()))
		{
			Best = Off.Size();
			Searcher = *It;
		}
	}
	return Searcher;
}

void AAI_GuardPatrol::BeginXRaySearch(AXRaySearch* Search)
{
	XRaySearch = Search;
	XRayDone.Reset();
	XRayTimer = 0.f;
	WatchTarget.Reset();
	NoProgressTimer = 0.f;
}

void AAI_GuardPatrol::EndXRaySearch(ACH_Prisoner* Prisoner, bool bClean)
{
	XRaySearch.Reset();
	XRayDone = Prisoner;
	bXRayClean = bClean;
	XRayTimer = bIsAlerted || GetDownPhase() != 0 || bBlind ? 0.f : bClean ? 1.8f : 1.2f;
	FriskCooldown = FMath::Max(FriskCooldown, FriskCooldownSeconds); // he has just looked
	WaypointPauseTimer = 1.f;
}

bool AAI_GuardPatrol::IsAtXRaySearch(const AXRaySearch* Search) const
{
	return Search && XRaySearch == Search && !bIsAlerted && !bBlind && GetDownPhase() == 0;
}

void AAI_GuardPatrol::TickXRaySearch(float DeltaSeconds)
{
	if (AXRaySearch* Search = XRaySearch.Get())
	{
		const ACH_Prisoner* Who = Search->GetPrisoner();
		if (!Who)
		{
			return; // the search ends itself
		}
		XRayTimer += DeltaSeconds;
		if (Search->GetState() == EXRaySearch::Scanning)
		{
			Act = EGuardAct::Scan;
			FaceTowards(Who->GetActorLocation(), DeltaSeconds);
		}
		else if (XRayTimer < 0.9f)
		{
			Act = EGuardAct::Point;
			FaceTowards(Who->GetActorLocation(), DeltaSeconds);
		}
		else if (WalkTo(Who->GetActorLocation(), PatrolMoveSpeed * 1.4f, FGuardRulesRow::Get().XRayStand, DeltaSeconds))
		{
			FaceTowards(Who->GetActorLocation(), DeltaSeconds);
			Search->GuardArrived();
		}
		return;
	}
	ACH_Prisoner* Who = XRayDone.Get();
	if (!Who || (XRayTimer -= DeltaSeconds) <= 0.f)
	{
		XRayTimer = 0.f;
		XRayDone.Reset();
		if (Who && !bXRayClean)
		{
			ProvokeByPrisoner(Who); // as ever
		}
		return;
	}
	Act = bXRayClean ? EGuardAct::Pass : EGuardAct::Take;
	FaceTowards(Who->GetActorLocation(), DeltaSeconds);
}

void AAI_GuardPatrol::TickFrisk(float DeltaSeconds)
{
	ACH_Prisoner* Target = FriskTarget.Get();
	if (Target->IsTased() || Target->IsAdminSpectating() || Target->GetStashComponent()->bIsInSolitaryCell
		|| UCOMP_SeaJunk::Stinks(Target) // G-165
		|| AGM_PrisonIsland::IsInFreeYard(GetWorld(), Target->GetActorLocation()))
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
		Tell(Target, TEXT("GARDİYANDAN KAÇIYORSUN! (+%20 şüphe)"), ENotifySeverity::Danger);
		ProvokeByPrisoner(Target);
		return;
	}

	FaceTowards(Target->GetActorLocation(), DeltaSeconds);
	if (bSearching)
	{
		Act = EGuardAct::Search;
		if (FriskTimer >= SearchSeconds)
		{
			const bool bAtGate = bGateSearch && Target->GetStashComponent()->SuspicionLevel < FriskSuspicion;
			EndFrisk(bAtGate ? 2.f : FriskCooldownSeconds); // G-143: the next one is already coming through
			if (PerformInspectionOnPrisoner(Target))
			{
				return;
			}
			if (bAtGate)
			{
				Tell(Target, TEXT("Gardiyan: Temizsin, geç."), ENotifySeverity::Success);
			}
			else
			{
				const float Relief = FGuardRulesRow::Get().CleanRelief;
				Target->GetStashComponent()->ReduceSuspicion(Relief);
				Tell(Target, *FString::Printf(TEXT("Temiz çıktın. (-%%%.0f şüphe) Yoluna devam et."), Relief), ENotifySeverity::Success);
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
	if (IsShutOff(DirectedTargetLocation))
	{
		DirectedTravelTimer = 0.f; // G-127: the gate was locked meanwhile
		SuspiciousTarget.Reset();
		return;
	}

	// G-106: pause briefly and turn chest lamp toward the noise/suspicion before walking over.
	if (NoiseListenTimer > 0.f)
	{
		NoiseListenTimer -= DeltaSeconds;
		Act = EGuardAct::Watch;
		FaceTowards(DirectedLookAt, DeltaSeconds);
		return;
	}

	if (ACH_Prisoner* Suspect = SuspiciousTarget.Get())
	{
		const float DistToSuspect = FVector::Dist2D(GetActorLocation(), Suspect->GetActorLocation());
		const bool bValidSuspect = !Suspect->IsTased() && !Suspect->IsAdminSpectating()
			&& (!Suspect->GetStashComponent() || !Suspect->GetStashComponent()->bIsInSolitaryCell);
		if (bValidSuspect && DistToSuspect <= 320.f && FMath::Abs(GetActorLocation().Z - Suspect->GetActorLocation().Z) <= 220.f)
		{
			SuspiciousTarget.Reset();
			DirectedTravelTimer = 0.f;
			BeginFrisk(Suspect);
			return;
		}
	}

	const float DirectedSpeed = bDirectedInHaste ? ChaseMoveSpeed : PatrolMoveSpeed * 1.15f;
	if (WalkFar(DirectedTargetLocation, DirectedSpeed, 110.f, DeltaSeconds))
	{
		if (ACH_Prisoner* Suspect = SuspiciousTarget.Get())
		{
			SuspiciousTarget.Reset();
			if (!Suspect->IsTased() && !Suspect->IsAdminSpectating()
				&& FVector::Dist2D(GetActorLocation(), Suspect->GetActorLocation()) <= 420.f)
			{
				DirectedTravelTimer = 0.f;
				BeginFrisk(Suspect);
				return;
			}
		}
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
		DirectedTravelTimer -= NoProgressTimer > 12.f ? 1000.f : DeltaSeconds; // G-171: there is no way there
		if (DirectedTravelTimer <= 0.f)
		{
			SuspiciousTarget.Reset();
		}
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

bool AAI_GuardPatrol::IsFairGame(const ACH_Prisoner* Prisoner) const
{
	if (!IsValid(Prisoner) || Prisoner->IsAdminSpectating() || Prisoner->IsTased() || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return false;
	}
	if (AXRaySearch::Of(Prisoner))
	{
		return false; // G-205: somebody has him already
	}
	return !AGM_PrisonIsland::IsInFreeYard(GetWorld(), Prisoner->GetActorLocation()) && (GetPhase() != EDayPhase::Night || !IsLeftAlone(Prisoner->GetActorLocation()));
}

ACH_Prisoner* AAI_GuardPatrol::PickSuspect() const
{
	// Everyone in sight in turn, but whoever is twice as suspicious comes up four times as often
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	ACH_Prisoner* Picked = nullptr;
	float Sum = 0.f;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!IsFairGame(*It))
		{
			continue;
		}
		const float Suspicion = It->GetStashComponent()->SuspicionLevel;
		const FVector Off = It->GetActorLocation() - GetActorLocation();
		if (Suspicion < Rules.WatchFrom || FMath::Abs(Off.Z) > 500.0
			|| Off.Size2D() > FMath::Lerp(Rules.WatchDistance.X, Rules.WatchDistance.Y, static_cast<double>(Rules.GetHeat(Suspicion))) || !HasLineTo(*It))
		{
			continue;
		}
		const float Weight = FMath::Max(1.f, FMath::Square(Suspicion));
		Sum += Weight;
		if (FMath::FRand() * Sum <= Weight)
		{
			Picked = *It;
		}
	}
	return Picked;
}

bool AAI_GuardPatrol::TickWatch(float DeltaSeconds)
{
	if (GetPhase() == EDayPhase::Night)
	{
		WatchTarget.Reset(); // whoever is seen at night is chased
		return false;
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	WatchTimer -= DeltaSeconds;
	if (!WatchTarget.IsValid())
	{
		if (WatchTimer > 0.f)
		{
			return false;
		}
		WatchTarget = PickSuspect();
		if (!WatchTarget.IsValid())
		{
			WatchTimer = 0.7f;
			return false;
		}
		const double Heat = Rules.GetHeat(WatchTarget->GetStashComponent()->SuspicionLevel);
		WatchTimer = FMath::Lerp(Rules.LookSeconds.X, Rules.LookSeconds.Y, Heat);
	}

	const ACH_Prisoner* Suspect = WatchTarget.Get();
	const float Suspicion = IsFairGame(Suspect) ? Suspect->GetStashComponent()->SuspicionLevel : 0.f;
	if (WatchTimer <= 0.f || Suspicion < Rules.WatchFrom || FVector::Dist(Suspect->GetActorLocation(), GetActorLocation()) > Rules.WatchDistance.Y * 1.2)
	{
		WatchTarget.Reset();
		WatchTimer = FMath::Lerp(Rules.RestSeconds.X, Rules.RestSeconds.Y, static_cast<double>(Rules.GetHeat(Suspicion)));
		return false;
	}
	Act = EGuardAct::Watch;
	FaceTowards(Suspect->GetActorLocation(), DeltaSeconds);
	return true;
}

bool AAI_GuardPatrol::CanFollow(const ACH_Prisoner* Prisoner) const
{
	const EDayPhase Phase = GetPhase();
	if (Phase == EDayPhase::Night || (Phase == EDayPhase::EveningBridgeCheck && (Post == EGuardPost::Bridge || Post == EGuardPost::Dorm)) || !IsFairGame(Prisoner) || UCOMP_SeaJunk::Stinks(Prisoner))
	{
		return false; // the evening check stays manned
	}
	const FVector Where = Prisoner->GetActorLocation();
	if (AGM_PrisonIsland::IsInsideCellblock(Where))
	{
		return false; // G-174: behind the dorm's walls; under the awning before its door he stays with him
	}
	const double Height = FMath::Abs(Where.Z - GetActorLocation().Z);
	if (Post == EGuardPost::Mine)
	{
		return Height < 600.0 && FVector::Dist2D(Where, GetActorLocation()) < 2000.0 && HasLineTo(Prisoner); // not into the side tunnels, he would not find back
	}
	// The dorm's guard and the others hand him over to each other at the bridge gate. Nobody climbs down the shaft or dives
	const ADormBridgeGate* Gate = ADormBridgeGate::Find(GetWorld());
	return Height < 1500.0 && Where.Z > -100.0 && (!Gate || Gate->IsInside(Where) == (Post == EGuardPost::Dorm))
		&& FVector::Dist2D(Where, GetActorLocation()) < FGuardRulesRow::Get().FollowRange;
}

bool AAI_GuardPatrol::IsAnyoneAfter(const ACH_Prisoner* Prisoner)
{
	for (TActorIterator<AAI_GuardPatrol> It(Prisoner->GetWorld()); It; ++It)
	{
		if (It->bIsAlerted && It->ChaseTarget == Prisoner)
		{
			return true;
		}
	}
	return false;
}

bool AAI_GuardPatrol::CallToFollow(UWorld* World, ACH_Prisoner* Prisoner)
{
	if (!World || World->GetNetMode() == NM_Client || !Prisoner)
	{
		return false;
	}
	AAI_GuardPatrol* Nearest = nullptr;
	double Best = TNumericLimits<double>::Max();
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		if (It->FollowTarget == Prisoner || (It->bIsAlerted && It->ChaseTarget == Prisoner))
		{
			// G-171: he was only here for a visit; from now on he stays
			const bool bStays = It->bShadowing && It->FollowTarget == Prisoner;
			It->FollowTimer = bStays ? 0.f : It->FollowTimer;
			It->bShadowing &= !bStays;
			return bStays;
		}
		const double Away = FVector::DistSquared(It->GetActorLocation(), Prisoner->GetActorLocation());
		if (Away < Best && !It->bIsAlerted && !It->FollowTarget.IsValid() && It->FollowRestTimer <= 0.f && It->GetDownPhase() == 0 && It->CanFollow(Prisoner))
		{
			Best = Away;
			Nearest = *It;
		}
	}
	if (Nearest)
	{
		Nearest->FollowTarget = Prisoner;
		Nearest->FollowTimer = 0.f;
		Nearest->FollowStuckTimer = 0.f;
		Nearest->NoProgressTimer = 0.f;
		Nearest->WatchTarget.Reset();
	}
	return Nearest != nullptr;
}

bool AAI_GuardPatrol::IsGivenTime(const ACH_Prisoner* Prisoner) const
{
	const float Grace = FGuardRulesRow::Get().FollowGrace;
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
	{
		if (It->FollowTarget == Prisoner && It->FollowTimer < Grace)
		{
			return true;
		}
	}
	return false;
}

void AAI_GuardPatrol::StopFollowing(float Rest)
{
	if (FollowTarget.IsValid())
	{
		NoProgressTimer = 0.f; // or he would take himself for lost on the way back
	}
	FollowTarget.Reset();
	bShadowing = false;
	FollowStuckTimer = 0.f;
	FollowRestTimer = FMath::Max(FollowRestTimer, Rest);
}

bool AAI_GuardPatrol::TickFollow(float DeltaSeconds)
{
	const ACH_Prisoner* Target = FollowTarget.Get();
	if (!Target)
	{
		return false;
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	if (!CanFollow(Target))
	{
		StopFollowing(0.f);
		return false;
	}
	if (Target->GetStashComponent()->SuspicionLevel <= Rules.FollowUntil)
	{
		Tell(Target, TEXT("Gardiyan peşini bıraktı."), ENotifySeverity::Success);
		StopFollowing(0.f);
		LeaveNow(); // G-171: and he does not hang around
		return false;
	}

	const FVector Where = Target->GetActorLocation();
	const double Away = FVector::Dist2D(Where, GetActorLocation());
	FollowTimer += Away < 1000.0 ? DeltaSeconds : 0.f;
	// A step to the side does not make him move: he starts again when the prisoner is really leaving
	const bool bStanding = GetVelocity().SizeSquared2D() < 100.0;
	if (Away <= Rules.FollowDistance * (bStanding ? 1.6 : 1.0))
	{
		FollowStuckTimer = 0.f;
		NoProgressTimer = 0.f;
		BestGoalDistance = TNumericLimits<float>::Max();
		Act = EGuardAct::Watch;
		FaceTowards(Where, DeltaSeconds);
		return true;
	}

	// Something is between them (a wall, a cliff): he feels his way along it for a while, then waits and looks, then tries again.
	// In the end somebody else has to go
	if (NoProgressTimer > 6.f)
	{
		FollowStuckTimer += DeltaSeconds;
		if (FollowStuckTimer > 25.f)
		{
			StopFollowing(30.f);
			return false;
		}
		if (FMath::Fmod(FollowStuckTimer, 8.f) < 5.f)
		{
			Act = EGuardAct::Watch;
			FaceTowards(Where, DeltaSeconds);
			return true;
		}
	}
	const float Speed = Away > 700.0 ? ChaseMoveSpeed : FMath::Clamp(static_cast<float>(Target->GetVelocity().Size2D()) + 80.f, PatrolMoveSpeed, ChaseMoveSpeed);
	if (FVector::DotProduct(GetVelocity(), (Where - GetActorLocation()).GetSafeNormal2D()) > Speed * 0.5)
	{
		// On somebody who walks away he hardly gains, on a runner he loses: as long as he gets on that way nothing is blocking him
		NoProgressTimer = 0.f;
		BestGoalDistance = TNumericLimits<float>::Max();
	}
	if (Post == EGuardPost::Dorm)
	{
		WalkAround(Where, Speed, Rules.FollowDistance, DeltaSeconds);
	}
	else
	{
		WalkTo(Where, Speed, Rules.FollowDistance, DeltaSeconds);
	}
	return true;
}

void AAI_GuardPatrol::TickDuty(float DeltaSeconds)
{
	const bool bHoldsCheck = GetPhase() == EDayPhase::EveningBridgeCheck && (Post == EGuardPost::Bridge || Post == EGuardPost::Dorm);
	const bool bMayWatch = Turn.Step == FGuardTurn::EStep::Duty || Turn.Step == FGuardTurn::EStep::Looking; // G-171: not on the way, not on his break
	if (bMayWatch && (!bHoldsCheck || FVector::Dist2D(GetActorLocation(), Post == EGuardPost::Bridge ? BridgeCheckpoint : DormGateSpot) < 250.0) && TickWatch(DeltaSeconds))
	{
		return; // G-143
	}

	if (WaypointPauseTimer > 0.f)
	{
		WaypointPauseTimer -= DeltaSeconds;
		PauseLookElapsed += DeltaSeconds;
		Act = EGuardAct::Watch;
		const float SweepYaw = PauseLookBaseYaw + FMath::Sin(PauseLookElapsed * 1.4f) * 40.f;
		SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, SweepYaw, 0.f), DeltaSeconds, 3.0f));
		return;
	}

	if (TickTurn(DeltaSeconds))
	{
		return; // G-171
	}

	if (GetPhase() == EDayPhase::EveningBridgeCheck && Post != EGuardPost::Road && Post != EGuardPost::Mine)
	{
		const FVector& Spot = Post == EGuardPost::Bridge ? BridgeCheckpoint : DormGateSpot;
		HoldPost(Spot, Spot - FVector(1000.f, 0.f, 0.f), DeltaSeconds); // Everyone comes from the main island, -X
		return;
	}

	// G-127: no watch in the yard tonight
	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	const bool bNoWatch = Post == EGuardPost::Dorm && GS && GS->bYardFree;
	const FVector& Home = bNoWatch ? FreeNightSpot : HomeLocation;

	// Lost after a chase (fell down somewhere, or behind a wall with no way back): reappear at the post once nobody watches
	if (Post != EGuardPost::Mine && (GetActorLocation().Z < -100.f || (NoProgressTimer > 5.f && FVector::Dist2D(GetActorLocation(), Home) > 4500.f)))
	{
		if (!IsWatched(Home))
		{
			Reappear(Home);
			return;
		}
	}

	if (bNoWatch)
	{
		HoldPost(FreeNightSpot, FreeNightSpot - FVector(1000.f, 0.f, 0.f), DeltaSeconds);
		return;
	}

	if (PatrolWaypoints.Num() == 0)
	{
		HoldPost(HomeLocation, HomeLocation + GetActorForwardVector() * 1000.f, DeltaSeconds);
		return;
	}

	const bool bOnRoad = Post == EGuardPost::Road;
	if (bOnRoad && GetPhase() == EDayPhase::Day)
	{
		SkipWorkPlaces(); // G-171: there he comes on a visit, and only then
	}
	const bool bArrived = bOnRoad ? WalkFar(PatrolWaypoints[CurrentWaypointIndex], PatrolMoveSpeed, 120.f, DeltaSeconds)
		: WalkTo(PatrolWaypoints[CurrentWaypointIndex], PatrolMoveSpeed, 120.f, DeltaSeconds);
	if (bArrived || NoProgressTimer > 7.f)
	{
		CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
		WaypointPauseTimer = bArrived ? FMath::Max(WaypointPauseSeconds, 3.f) : 0.f;
		PauseLookBaseYaw = GetActorRotation().Yaw;
		PauseLookElapsed = 0.f;
	}
}

void AAI_GuardPatrol::LookForPrisoners(float DeltaSeconds)
{
	const EDayPhase Phase = GetPhase();
	const FVector MyLoc = GetActorLocation();
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!IsValid(Prisoner) || Prisoner->IsAdminSpectating())
		{
			continue;
		}
		const FVector PLoc = Prisoner->GetActorLocation();
		const float DistSq = FVector::DistSquared(PLoc, MyLoc);
		if (DistSq > FMath::Square(SightDistance + 100.f))
		{
			continue; // F7-08: far prisoners cost no trace
		}
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		if (!Stash || Stash->bIsInSolitaryCell || Prisoner->IsTased())
		{
			continue;
		}
		if (UCOMP_SeaJunk::Stinks(Prisoner) && (Phase != EDayPhase::Night || DistSq < FMath::Square(500.f)))
		{
			continue; // G-165: nobody wants to go near him
		}
		const bool bInNightSafeZone = (Phase == EDayPhase::Night)
			&& (IsLeftAlone(PLoc) || AGM_PrisonIsland::IsInsideCellblock(PLoc) || (Post != EGuardPost::Mine && AGM_PrisonIsland::IsOnDormPier(PLoc)));
		if (bInNightSafeZone)
		{
			continue;
		}

		const float Dist = FMath::Sqrt(DistSq);
		const float AbsDZ = FMath::Abs(PLoc.Z - MyLoc.Z);
		const bool bCrouched = Prisoner->bIsCrouched;
		const bool bCanSee = CanSeePrisoner(Prisoner);

		if (!bCanSee)
		{
			if (TrickTimer > 0.f)
			{
				continue; // G-171: what he is looking at keeps him busy
			}
			// G-130: close-proximity sense (right behind/beside while standing — crouching stays silent!)
			if (!bCrouched && Dist <= 220.f && AbsDZ <= 160.f)
			{
				FaceTowards(PLoc, FMath::Max(DeltaSeconds, 0.25f) * 2.f);
				if (Phase == EDayPhase::Night)
				{
					Stash->AddSuspicion(NightSpotSuspicionPerSecond * 3.5f * DeltaSeconds);
					if (Stash->SuspicionLevel >= FriskSuspicion)
					{
						Tell(Prisoner, TEXT("GARDİYAN SENİ HİSSETTİ! Koğuşa kaç!"), ENotifySeverity::Danger);
						ProvokeByPrisoner(Prisoner);
						return;
					}
				}
				else if (Stash->SuspicionLevel >= FriskSuspicion && FriskCooldown <= 0.f && !Prisoner->IsHandsUp() && !IsGivenTime(Prisoner) && !IsOffGuard())
				{
					BeginFrisk(Prisoner);
					return;
				}
				continue;
			}

			// G-130: sprint hearing (running nearby without crouching makes the guard turn and check!)
			if (!bCrouched && Dist <= 750.f && AbsDZ <= 260.f && Prisoner->GetVelocity().Size2D() > 420.f)
			{
				if (Phase != EDayPhase::Night) // G-171: by day it is a noise like any other; a few times
				{
					if (!Turn.IsAway() && (DirectedTravelTimer <= 0.f || bDirectedByNoise))
					{
						FallForTrick(EGuardTrick::Run, Prisoner, PLoc);
					}
				}
				else if (!bIsAlerted && !FriskTarget.IsValid() && !FollowTarget.IsValid() && GetDownPhase() == 0 && (DirectedTravelTimer <= 0.f || bDirectedByNoise))
				{
					DirectToLocation(PLoc, 4.f, PLoc, EGuardAct::Watch);
					bDirectedByNoise = true;
					NoiseListenTimer = 0.35f;
				}
			}
			continue;
		}

		if (Phase == EDayPhase::Night)
		{
			if (ShoutCooldown <= 0.f)
			{
				ShoutCooldown = 10.f;
				Tell(Prisoner, TEXT("Fener ışığı üstünde! Saklan, yoksa yakalanırsın."), ENotifySeverity::Warning);
			}
			// G-130: faster spotting when the prisoner is close to the guard
			const float Mult = Dist < 450.f ? 3.5f : (Dist < 850.f ? 1.8f : 1.0f);
			Stash->AddSuspicion(NightSpotSuspicionPerSecond * Mult * DeltaSeconds);
			if (Stash->SuspicionLevel >= FriskSuspicion)
			{
				Tell(Prisoner, TEXT("GARDİYAN SENİ GÖRDÜ! Koğuşa kaç!"), ENotifySeverity::Danger);
				ProvokeByPrisoner(Prisoner);
				return;
			}
			continue;
		}

		const bool bAlreadyFrisked = Prisoner->IsHandsUp();
		if (Stash->SuspicionLevel >= FriskSuspicion && FriskCooldown <= 0.f && !bAlreadyFrisked
			&& Dist < FriskNoticeDistance && !IsGivenTime(Prisoner) && !IsOffGuard())
		{
			BeginFrisk(Prisoner);
			return;
		}
		if (Phase == EDayPhase::EveningBridgeCheck && ShoutCooldown <= 0.f && !AGM_PrisonIsland::IsOnDormIsland(PLoc))
		{
			ShoutCooldown = 12.f;
			Tell(Prisoner, TEXT("Gardiyan: Herkes koğuşa! Kapı kapanmak üzere!"), ENotifySeverity::Warning);
			WaypointPauseTimer = FMath::Max(WaypointPauseTimer, 1.5f);
			FaceTowards(PLoc, 1.f);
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
		Tell(Prisoner, TEXT("Şu an seni dinleyecek halde değil!"), ENotifySeverity::Warning);
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	const bool bMyFrisk = FriskTarget == Prisoner;
	if (bMyFrisk || Stash->SuspicionLevel >= Rules.BribeFrom)
	{
		const int32 Price = GetBribePrice(Prisoner);
		if (!Stash->SpendPersonalCoins(Price))
		{
			Tell(Prisoner, *FString::Printf(TEXT("Gardiyan: Boş cep konuşmaz. ($%d lazım)"), Price), ENotifySeverity::Warning);
			return;
		}
		Stash->ReduceSuspicion(Rules.BribeRelief);
		if (bMyFrisk)
		{
			EndFrisk(FriskCooldownSeconds);
		}
		Tell(Prisoner, *FString::Printf(TEXT("Gardiyan parayı cebe attı: Ben bir şey görmedim. (-%%%.0f şüphe)"), Rules.BribeRelief), ENotifySeverity::Success);
		return;
	}

	static const TCHAR* const Lines[] = {
		TEXT("Gardiyan: Kotanı doldur, akşam rahat edersin."),
		TEXT("Gardiyan: Balıkların içi kontrol edilmiyor... Yani, ediliyor! İşine bak."),
		TEXT("Gardiyan: Gece yoklama var. Yatağından kaçanı hücreye atarım."),
		TEXT("Gardiyan: O sigorta kutusu yine atarsa ben tamir edeceğim. Of."),
		TEXT("Gardiyan: Bilek güreşi platformunda kimin kolu daha sağlam, göreceğiz."),
	};
	const bool bChats = FallForTrick(EGuardTrick::Talk, Prisoner, Prisoner->GetActorLocation()); // G-171
	const bool bHadEnough = !bChats && TrickTimer <= 0.f && TrickPause <= 0.f && !FriskTarget.IsValid();
	Tell(Prisoner, bHadEnough ? TEXT("Gardiyan: Yeter bu kadar laf, işine dön.") : Lines[FMath::RandHelper(UE_ARRAY_COUNT(Lines))]);
	if (DirectedTravelTimer <= 0.f && TrickTimer <= 0.f)
	{
		FaceTowards(Prisoner->GetActorLocation(), 1.f);
		WaypointPauseTimer = FMath::Max(WaypointPauseTimer, 2.f);
	}
}

int32 AAI_GuardPatrol::GetBribePrice(const ACH_Prisoner* Prisoner) const
{
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	int32 Pieces = 0;
	if (Prisoner && Prisoner->GetStashComponent() && FriskTarget == Prisoner)
	{
		for (const FInventoryItemData& Item : Prisoner->GetStashComponent()->SecretStash)
		{
			Pieces += FMath::Max(1, Item.Quantity);
		}
	}
	return Rules.BribePrice + Rules.BribePerPiece * Pieces;
}

FText AAI_GuardPatrol::GetInteractPrompt_Implementation() const
{
	if (bIsAlerted)
	{
		return FText::GetEmpty();
	}
	const APlayerController* LocalPlayer = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const ACH_Prisoner* Prisoner = LocalPlayer ? Cast<ACH_Prisoner>(LocalPlayer->GetPawn()) : nullptr;
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	const bool bBribe = Prisoner && (FriskTarget == Prisoner || Prisoner->GetStashComponent()->SuspicionLevel >= Rules.BribeFrom);
	return FText::FromString(bBribe ? FString::Printf(TEXT("[E] Rüşvet Ver ($%d, -%%%.0f Şüphe)"), GetBribePrice(Prisoner), Rules.BribeRelief) : TEXT("[E] Gardiyanla Konuş"));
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
	if (!TargetPrisoner || TargetPrisoner->IsAdminSpectating() || !GetWorld() || bBlind)
	{
		return false;
	}

	const FVector EyeLoc = GetActorLocation() + FVector(0.f, 0.f, 62.f);
	const FVector TargetHead = TargetPrisoner->GetActorLocation() + FVector(0.f, 0.f, 68.f);
	const FVector ToTarget = TargetHead - EyeLoc;
	const float DistSq = ToTarget.SizeSquared();

	if (DistSq > FMath::Square(SightDistance) || DistSq <= KINDA_SMALL_NUMBER)
	{
		return false;
	}

	// G-130: 2-tier sight cone (wider peripheral angle at close range)
	const FVector Dir = ToTarget.GetSafeNormal();
	const float HalfAngle = (DistSq <= FMath::Square(PeripheralSightDistance))
		? PeripheralConeHalfAngleDegrees
		: SightConeHalfAngleDegrees;
	if (FVector::DotProduct(GetActorForwardVector(), Dir) < FMath::Cos(FMath::DegreesToRadians(HalfAngle)))
	{
		return false;
	}

	return HasLineTo(TargetPrisoner);
}

bool AAI_GuardPatrol::HasLineTo(const ACH_Prisoner* TargetPrisoner) const
{
	if (UCOMP_PrisonerWatch::IsCoveredFrom(TargetPrisoner, GetActorLocation()))
	{
		return false; // G-155: the corn has no collision, but it hides whoever moves slowly in it
	}
	// G-130: 2-point LoS (head OR chest) so low fences/crates/slopes don't make prisoners invisible
	const FVector EyeLoc = GetActorLocation() + FVector(0.f, 0.f, 62.f);
	const FVector TargetHead = TargetPrisoner->GetActorLocation() + FVector(0.f, 0.f, 68.f);
	const FVector TargetChest = TargetPrisoner->GetActorLocation() + FVector(0.f, 0.f, 22.f);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardSightLoS), false);
	Params.AddIgnoredActor(this);
	auto HasClearLine = [&](const FVector& Point) -> bool
	{
		// G-159: the balls round the cobs and weeds, there for the use key, are no wall
		FCollisionQueryParams Through = Params;
		FHitResult HitResult;
		for (int32 Plants = 0; Plants < 24 && GetWorld()->LineTraceSingleByChannel(HitResult, EyeLoc, Point, ECC_Visibility, Through); ++Plants)
		{
			if (!ADenseCornfieldManager::IsSeeThrough(HitResult.GetActor()))
			{
				return HitResult.GetActor() == TargetPrisoner;
			}
			Through.AddIgnoredActor(HitResult.GetActor());
			HitResult = FHitResult();
		}
		return !HitResult.bBlockingHit;
	};

	return HasClearLine(TargetHead) || HasClearLine(TargetChest);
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
