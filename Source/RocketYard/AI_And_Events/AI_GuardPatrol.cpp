#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/SmokeCloud.h"
#include "AI_And_Events/WatchRules.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "WorkStations/FarmCropPlot.h"
#include "MaterialDomain.h"
#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/GuardRules.h"
#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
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
#include "Camera/PlayerCameraManager.h"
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
	constexpr float FriskReach = 150.f;
	constexpr float OrderGraceSeconds = 2.5f;       // Time to stop after being told to
	constexpr float SearchSeconds = 3.f;
	constexpr float StepLook = 1.8f, StepPause = 2.5f; // G-233: how long he looks where he heard somebody walk, and until he does so again
	constexpr float DayCheckPause = 15.f;             // by day he goes after running feet only so often

	const FVector BridgeCheckpoint(3730.f, -14345.f, 490.f);
	const FVector BridgeFarEnd(5600.f, -14400.f, 490.f); // G-224: he walks from the X-ray to here and back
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
	ChestLamp->SetRelativeLocation(FVector(40.f, 0.f, 34.f)); // G-336: inside the capsule, or it stands behind the wall he leans on
	ChestLamp->SetRelativeRotation(FRotator(-9.f, 0.f, 0.f));
	ChestLamp->SetLightColor(FLinearColor(1.f, 0.90f, 0.70f));
	ChestLamp->SetIntensityUnits(ELightUnits::Lumens);
	ChestLamp->SetIntensity(3200.f);
	ChestLamp->SetAttenuationRadius(1500.f);
	ChestLamp->SetInnerConeAngle(14.f);
	ChestLamp->SetOuterConeAngle(32.f);
	ChestLamp->SetCastShadows(false); // F7-07: three moving shadowed lamps were a large part of the night cost; ShieldLamp gives one of them shadows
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
			Post = EGuardPost::Bridge; // G-224: he never leaves it
			PatrolWaypoints = { BridgeFarEnd, BridgeCheckpoint };
			HomeLocation = BridgeCheckpoint;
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

	if (FriskTarget.IsValid())
	{
		EndFrisk();
	}
	DirectedTravelTimer = 0.f;
	bIsAlerted = true;
	PieceTarget.Reset();
	Spotted.Reset();
	ChaseTarget = Offender;
	ChaseGiveUpTimer = 22.f;
	ChaseSeenAt = Offender->GetActorLocation();
	ChaseUnseen = 0.f;
	bChaseLooks = false;
	SuspectTimer = 0.f;
	WaypointPauseTimer = 0.f;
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
	StepLookTimer = 0.f; // where he is sent now comes first
	DirectedTravelTimer = FMath::Max(20.f, PatienceTo(TargetLoc)); // G-171: long enough to get there (G-132)
	WaypointPauseTimer = 0.f;
	NoProgressTimer = 0.f;
	bDirectedByNoise = false;
	bDirectedInHaste = false;
	NoiseListenTimer = 0.f;
	SuspiciousTarget.Reset();
	PieceTarget.Reset();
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
		&& GetDownPhase() == 0
		&& DirectedTravelTimer <= 0.f
		&& Post == EGuardPost::Road;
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
		const bool bBusy = It->bIsAlerted || It->FriskTarget.IsValid() || It->Post == EGuardPost::Bridge || It->GetDownPhase() != 0 || (It->DirectedTravelTimer > 0.f && !It->bDirectedByNoise)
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
		if (Away < Best && It->Post != EGuardPost::Mine && !It->bIsAlerted && !It->FriskTarget.IsValid() && !It->XRaySearch.IsValid()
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
			&& !It->IsOffGuard() && It->IsFairGame(Prisoner) && !It->IsShutOff(Prisoner->GetActorLocation())) // G-224: whoever is kept busy sees nothing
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
	return true;
}

bool AAI_GuardPatrol::CallToPiece(UWorld* World, const FVector& Gate, AItemPickupActor* Piece)
{
	if (!World || World->GetNetMode() == NM_Client || !Piece)
	{
		return false;
	}
	AAI_GuardPatrol* Taker = nullptr;
	double Best = FGuardRulesRow::Get().XRayCallRange;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const FVector Off = It->GetActorLocation() - Gate;
		if (Off.Size() < Best && FMath::Abs(Off.Z) < 300.0 && It->Post != EGuardPost::Mine && !It->bIsAlerted && !It->bBlind && It->GetDownPhase() == 0 && !It->FriskTarget.IsValid()
			&& !It->XRaySearch.IsValid() && !It->RefereeOf.IsValid() && !It->PieceTarget.IsValid() && !It->IsShutOff(Piece->GetActorLocation()))
		{
			Best = Off.Size();
			Taker = *It;
		}
	}
	if (Taker)
	{
		Taker->TrickTimer = 0.f;
		Taker->DirectToLocation(Piece->GetActorLocation(), 2.f, Piece->GetActorLocation(), EGuardAct::Take);
		Taker->PieceTarget = Piece;
	}
	return Taker != nullptr;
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
		EndFrisk();
	}
	Spotted.Reset();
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
		EndFrisk();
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
	ShieldLamp(DeltaSeconds); // G-336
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
		ShoutCooldown = FMath::Max(0.f, ShoutCooldown - DeltaSeconds);
		StepLookRest = FMath::Max(0.f, StepLookRest - DeltaSeconds);
		StepCheckRest = FMath::Max(0.f, StepCheckRest - DeltaSeconds);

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
			else if (SuspectTimer > 0.f)
			{
				TickSuspect(DeltaSeconds); // G-337
			}
			else if (StepLookTimer > 0.f)
			{
				StepLookTimer -= DeltaSeconds; // G-233
				StepLookRest = StepPause;
				Act = EGuardAct::Watch;
				FaceTowards(StepLookAt, DeltaSeconds);
			}
			else if (DirectedTravelTimer > 0.f)
			{
				TickDirected(DeltaSeconds);
			}
			else
			{
				TickDuty(DeltaSeconds);
			}
			// F7-08: scan for prisoners every SightScanInterval; the elapsed time keeps what he sees per second the same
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

	if (NoProgressTimer <= 0.f)
	{
		FeelFlip = 6.f;
	}
	const FVector Dir = FeelWay((Goal - GetActorLocation()).GetSafeNormal2D(), Distance, DeltaSeconds);

	GetCharacterMovement()->MaxWalkSpeed = Speed;
	AddMovementInput(Dir, 1.f);
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 7.f));
	return false;
}

bool AAI_GuardPatrol::IsFreeAhead(const FVector& Dir, float Reach, bool bNeedsFloor) const
{
	const FVector Here = GetActorLocation();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardFeel), false, this);
	FCollisionResponseParams Solid(ECR_Block);
	Solid.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	Solid.CollisionResponse.SetResponse(ECC_PhysicsBody, ECR_Ignore);
	// From just above what he steps over up to his shoulders
	const FVector From = Here + FVector(0.0, 0.0, 14.0);
	FHitResult Hit;
	if (GetWorld()->SweepSingleByChannel(Hit, From, From + Dir * Reach, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(38.f, 60.f), Params, Solid)
		&& !(Hit.bStartPenetrating && FVector::DotProduct(Hit.Normal, Dir) > 0.1) // out of what he leans on
		&& Hit.ImpactNormal.Z < 0.62) // a slope he walks up
	{
		return false;
	}
	if (!bNeedsFloor)
	{
		return true;
	}
	const FVector Next = Here + Dir * FMath::Min(Reach, 130.f);
	return GetWorld()->LineTraceTestByChannel(Next + FVector(0.0, 0.0, 40.0), Next - FVector(0.0, 0.0, 300.0), ECC_Pawn, Params, Solid);
}

FVector AAI_GuardPatrol::FeelWay(const FVector& Straight, float Distance, float DeltaSeconds)
{
	FeelTimer -= DeltaSeconds;
	if (FeelTimer <= 0.f)
	{
		FeelTimer = 0.12f;
		const auto Way = [&Straight](float Degrees) { return Straight.RotateAngleAxis(Degrees, FVector::UpVector); };
		// Once he goes round something the straight way has to be free for a good bit before he takes it again
		if (IsFreeAhead(Straight, FMath::Min(Distance, FeelSide ? 210.f : 130.f), false))
		{
			FeelSide = 0;
			FeelTurn = 0.f;
		}
		else
		{
			if (FeelSide && NoProgressTimer > FeelFlip)
			{
				FeelSide = -FeelSide;
				FeelFlip = NoProgressTimer + 8.f;
			}
			const auto Least = [&](int32 Side)
			{
				for (float Degrees = 20.f; Degrees <= 160.f; Degrees += 20.f)
				{
					if (IsFreeAhead(Way(Side * Degrees), 130.f, true))
					{
						return Degrees;
					}
				}
				return 999.f;
			};
			if (!FeelSide)
			{
				const float Left = Least(-1), Right = Least(1);
				// The same on both sides: where he looks already
				const bool bLooksRight = FVector::CrossProduct(Straight, GetActorForwardVector()).Z >= 0.0;
				FeelSide = FMath::IsNearlyEqual(Left, Right) ? (bLooksRight ? 1 : -1) : (Left < Right ? -1 : 1);
				FeelFlip = NoProgressTimer + 6.f;
			}
			float Degrees = Least(FeelSide);
			if (Degrees > 180.f)
			{
				FeelSide = -FeelSide;
				Degrees = Least(FeelSide);
			}
			FeelTurn = Degrees > 180.f ? 0.f : FeelSide * Degrees;
		}
	}
	return Straight.RotateAngleAxis(FeelTurn, FVector::UpVector);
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

void AAI_GuardPatrol::GiveUpChase(ACH_Prisoner* Target, const TCHAR* Message)
{
	StopChase();
	WaypointPauseTimer = 2.5f;
	PauseLookBaseYaw = GetActorRotation().Yaw;
	PauseLookElapsed = 0.f;
	Tell(Target, Message, ENotifySeverity::Success);
}

void AAI_GuardPatrol::TickChase(float DeltaSeconds)
{
	ACH_Prisoner* Target = ChaseTarget.Get();
	ChaseGiveUpTimer -= DeltaSeconds;
	const bool bNight = GetPhase() == EDayPhase::Night;
	const float Dist2D = Target ? FVector::Dist2D(Target->GetActorLocation(), GetActorLocation()) : 0.f;

	if (!Target || Target->IsTased() || Target->IsAdminSpectating() || Target->GetStashComponent()->bIsInSolitaryCell)
	{
		StopChase();
		return;
	}
	if (ChaseGiveUpTimer <= 0.f || Dist2D > 2800.f)
	{
		GiveUpChase(Target, TEXT("Gardiyan peşini bıraktı."));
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
	if (ASmokeCloud::Hides(GetWorld(), GetActorLocation() + FVector(0.f, 0.f, 62.f), Target->GetActorLocation() + FVector(0.f, 0.f, 40.f))) // G-240
	{
		Tell(Target, TEXT("Duman! Gardiyan izini kaybetti."), ENotifySeverity::Success);
		StopChase();
		WaypointPauseTimer = 3.f;
		return;
	}
	if (Dist2D < TaseRange + 65.f && UCOMP_SeaJunk::Stinks(Target)) // G-165: just out of his arm's reach
	{
		Tell(Target, TEXT("Öğğ! Gardiyan kokuna dayanamadı."), ENotifySeverity::Success);
		StopChase();
		WaypointPauseTimer = 2.f;
		return;
	}

	if (TaseCooldownTimer <= 0.f && CanTasePrisoner(Target))
	{
		const UCOMP_PrisonerStash* Stash = Target->GetStashComponent();
		const bool bCaughtRedHanded = Stash->HasContraband() && !Stash->bHasXRayProofBag;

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

	// G-337: he runs after what he sees. For a moment he still guesses where somebody went behind the corner; then he runs to where he saw
	// him last, looks round there, and gives up
	constexpr float Guesses = 1.f, Forgets = 7.f;
	const bool bSees = ChaseUnseen < Guesses ? HasLineTo(Target) : (CanSeePrisoner(Target) || (Dist2D < 220.f && HasLineTo(Target)));
	ChaseUnseen = bSees ? 0.f : ChaseUnseen + DeltaSeconds;
	if (ChaseUnseen < Guesses)
	{
		ChaseSeenAt = Target->GetActorLocation();
		bChaseLooks = false;
		WalkTo(ChaseSeenAt, ChaseMoveSpeed, TaseRange * 0.6f, DeltaSeconds);
		return;
	}
	if (ChaseUnseen > Forgets)
	{
		GiveUpChase(Target, TEXT("Gardiyan izini kaybetti."));
		return;
	}
	if (!bChaseLooks)
	{
		if (!WalkFar(ChaseSeenAt, ChaseMoveSpeed, 90.f, DeltaSeconds) && NoProgressTimer < 2.5f)
		{
			ChaseUnseen = FMath::Min(ChaseUnseen, Forgets - 3.f); // the way there does not count against the look round
			return;
		}
		bChaseLooks = true;
		PauseLookBaseYaw = GetActorRotation().Yaw;
		PauseLookElapsed = 0.f;
	}
	PauseLookElapsed += DeltaSeconds;
	Act = EGuardAct::Search;
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), FRotator(0.f, PauseLookBaseYaw + FMath::Sin(PauseLookElapsed * 1.7f) * 75.f, 0.f), DeltaSeconds, 4.f));
}

void AAI_GuardPatrol::TickSuspect(float DeltaSeconds)
{
	SuspectTimer -= DeltaSeconds;
	Act = EGuardAct::Watch;
	SetActorRotation(FMath::RInterpTo(GetActorRotation(), (SuspectAt - GetActorLocation()).GetSafeNormal2D().Rotation(), DeltaSeconds, 4.f));
	if (SuspectTimer > 0.f)
	{
		return;
	}
	SuspectTimer = 0.f;
	const float* Seen = Spotted.Find(NightSuspect);
	if (Seen && *Seen > 0.35f && (DirectedTravelTimer <= 0.f || bDirectedByNoise))
	{
		GoAndCheck(SuspectAt);
	}
	NightSuspect.Reset();
}

void AAI_GuardPatrol::ShieldLamp(float DeltaSeconds)
{
	LampTimer -= DeltaSeconds;
	if (LampTimer > 0.f || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	LampTimer = 0.25f;
	const APlayerController* Local = GetWorld()->GetFirstPlayerController();
	bool bShadows = false;
	if (Local && Local->PlayerCameraManager && ChestLamp->IsVisible())
	{
		const FVector Eye = Local->PlayerCameraManager->GetCameraLocation();
		const double Mine = FVector::Dist(GetActorLocation(), Eye);
		bShadows = Mine < LampReach + (ChestLamp->CastShadows ? 1700.f : 1400.f);
		for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It && bShadows; ++It)
		{
			bShadows = *It == this || !It->ChestLamp->IsVisible() || FVector::Dist(It->GetActorLocation(), Eye) >= Mine;
		}
	}
	if (bShadows != static_cast<bool>(ChestLamp->CastShadows))
	{
		ChestLamp->SetCastShadows(bShadows);
	}
	float Reach = LampReach;
	if (!bShadows && ChestLamp->IsVisible())
	{
		const FVector From = GetActorLocation() + FVector(0.0, 0.0, 34.0);
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardLamp), false, this);
		if (GetWorld()->LineTraceSingleByObjectType(Hit, From, From + GetActorForwardVector() * LampReach, FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			Reach = FMath::Clamp(Hit.Distance + 40.f, 80.f, LampReach);
		}
	}
	if (!FMath::IsNearlyEqual(Reach, ChestLamp->AttenuationRadius, 15.f))
	{
		ChestLamp->SetAttenuationRadius(Reach);
	}
}

void AAI_GuardPatrol::BeginFrisk(ACH_Prisoner* Prisoner)
{
	FriskTarget = Prisoner;
	bSearching = false;
	FriskTimer = 0.f;
	Tell(Prisoner, TEXT("DUR! Üst araması, kımıldama! (Rüşvet için gardiyana [E])"), ENotifySeverity::Danger);
}

void AAI_GuardPatrol::EndFrisk()
{
	if (FriskTarget.IsValid())
	{
		FriskTarget->SetHandsUp(false);
	}
	FriskTarget = nullptr;
	bSearching = false;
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
	TrickTimer = 0.f;
	PieceTarget.Reset();
	NoProgressTimer = 0.f;
}

void AAI_GuardPatrol::EndXRaySearch(ACH_Prisoner* Prisoner, int32 Taken)
{
	XRaySearch.Reset();
	XRayDone = Prisoner;
	XRayTaken = Taken;
	XRayTimer = bIsAlerted || GetDownPhase() != 0 || bBlind ? 0.f : 1.8f;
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
		else if (WalkTo(Who->GetActorLocation(), FVector::Dist2D(Who->GetActorLocation(), GetActorLocation()) > 500.0 ? ChaseMoveSpeed : PatrolMoveSpeed * 1.4f, FGuardRulesRow::Get().XRayStand, DeltaSeconds))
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
		return;
	}
	Act = XRayTaken == 0 ? EGuardAct::Pass : XRayTaken == 1 ? EGuardAct::Take : EGuardAct::None; // (at 2 he has the taser in his hand)
	FaceTowards(Who->GetActorLocation(), DeltaSeconds);
}

void AAI_GuardPatrol::TickFrisk(float DeltaSeconds)
{
	ACH_Prisoner* Target = FriskTarget.Get();
	if (Target->IsTased() || Target->IsAdminSpectating() || Target->GetStashComponent()->bIsInSolitaryCell
		|| UCOMP_SeaJunk::Stinks(Target) // G-165
		|| AGM_PrisonIsland::IsInFreeYard(GetWorld(), Target->GetActorLocation()))
	{
		EndFrisk();
		return;
	}

	FriskTimer += DeltaSeconds;
	const float Distance = FVector::Dist2D(Target->GetActorLocation(), GetActorLocation());
	const bool bRunsAway = bSearching
		? FVector::Dist2D(Target->GetActorLocation(), FriskSpot) > 70.f
		: Distance > 1300.f || (FriskTimer > OrderGraceSeconds && Target->GetVelocity().SizeSquared2D() > FMath::Square(60.f));
	if (bRunsAway)
	{
		EndFrisk();
		Tell(Target, TEXT("GARDİYANDAN KAÇIYORSUN!"), ENotifySeverity::Danger);
		ProvokeByPrisoner(Target);
		return;
	}

	FaceTowards(Target->GetActorLocation(), DeltaSeconds);
	if (bSearching)
	{
		Act = EGuardAct::Search;
		if (FriskTimer >= SearchSeconds)
		{
			const UCOMP_PrisonerStash* Stash = Target->GetStashComponent();
			const bool bFound = Stash->HasContraband() && !Stash->bHasXRayProofBag;
			EndFrisk(); // G-143: the next one may already be coming through
			if (!bFound)
			{
				Tell(Target, TEXT("Gardiyan: Temizsin, geç."), ENotifySeverity::Success);
			}
			else
			{
				AXRaySearch::BeginBy(this, Target); // G-224: pocket by pocket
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
		EndFrisk(); // Cannot reach this prisoner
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

	// G-106: pause briefly and turn chest lamp toward the noise before walking over.
	if (NoiseListenTimer > 0.f)
	{
		NoiseListenTimer -= DeltaSeconds;
		Act = EGuardAct::Watch;
		FaceTowards(DirectedLookAt, DeltaSeconds);
		return;
	}

	if (DirectedAct == EGuardAct::Take)
	{
		AItemPickupActor* Piece = PieceTarget.Get(); // G-224: whoever is there first has it
		if (Piece && !Piece->IsActorBeingDestroyed())
		{
			const FVector At = Piece->GetActorLocation();
			if (FMath::Abs(At.Z - GetActorLocation().Z) > 250.0 || IsShutOff(At))
			{
				DirectedTravelTimer = 0.f; // into the water
				PieceTarget.Reset();
				return;
			}
			DirectedTargetLocation = DirectedLookAt = At;
			if (FVector::Dist2D(At, GetActorLocation()) < 130.0)
			{
				const FString Label = Piece->ItemData.DisplayName.IsEmpty() ? Piece->ItemData.ItemId.ToString() : Piece->ItemData.DisplayName.ToString();
				Piece->Destroy();
				PieceTarget.Reset();
				DirectedTimer = 1.4f;
				for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
				{
					if (FVector::Dist(It->GetActorLocation(), At) < 2000.0)
					{
						Tell(*It, *FString::Printf(TEXT("Gardiyan yerdeki kaçağı aldı: %s"), *Label), ENotifySeverity::Danger);
					}
				}
			}
		}
		else if (FVector::Dist2D(DirectedTargetLocation, GetActorLocation()) > 160.0)
		{
			DirectedTravelTimer = 0.f; // somebody was faster
			return;
		}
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

bool AAI_GuardPatrol::Spot(ACH_Prisoner* Prisoner, float Seconds)
{
	float& Seen = Spotted.FindOrAdd(Prisoner);
	Seen += Seconds / FMath::Max(0.1f, NightSpotSeconds);
	if (Seen < 1.f)
	{
		return false;
	}
	Spotted.Reset();
	if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent(); Stash && Stash->bHasPass) // G-240
	{
		const float Good = FWatchRulesRow::Get().PassSeconds;
		Stash->bHasPass = false;
		Stash->PassGoodUntil = GetWorld()->GetTimeSeconds() + Good;
		Tell(Prisoner, *FString::Printf(TEXT("Gardiyan geçiş kâğıdını okudu ve cebine attı: %d saniye serbestsin."), FMath::RoundToInt(Good)), ENotifySeverity::Success);
		WaypointPauseTimer = 2.f;
		return false;
	}
	return true;
}

bool AAI_GuardPatrol::TickArch(float DeltaSeconds)
{
	if (Post != EGuardPost::Bridge)
	{
		return false;
	}
	const float Range = FGuardRulesRow::Get().ArchRange;
	const ACH_Prisoner* Comer = nullptr;
	double Best = Range;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector At = It->GetActorLocation();
		const double Away = FVector::Dist2D(At, BridgeCheckpoint);
		if (Away < Best && FMath::Abs(At.Z - BridgeCheckpoint.Z) < 500.0 && IsFairGame(*It))
		{
			Best = Away;
			Comer = *It;
		}
	}
	if (!Comer)
	{
		return false;
	}
	WaypointPauseTimer = 0.f;
	CurrentWaypointIndex = 0;
	const bool bThere = FVector::Dist2D(GetActorLocation(), BridgeCheckpoint) < 160.0 || WalkTo(BridgeCheckpoint, ChaseMoveSpeed * 0.85f, 100.f, DeltaSeconds);
	if (bThere || NoProgressTimer > 6.f)
	{
		Act = EGuardAct::Watch;
		FaceTowards(Comer->GetActorLocation(), DeltaSeconds);
	}
	return true;
}

void AAI_GuardPatrol::TickDuty(float DeltaSeconds)
{
	if (TickArch(DeltaSeconds))
	{
		return; // G-224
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
	const bool bArrived = Post != EGuardPost::Bridge ? WalkFar(PatrolWaypoints[CurrentWaypointIndex], PatrolMoveSpeed, 120.f, DeltaSeconds)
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
	for (auto It = Spotted.CreateIterator(); It; ++It) // out of his light he slowly forgets him
	{
		It.Value() -= DeltaSeconds / 8.f;
		if (It.Value() <= 0.f || !It.Key().IsValid())
		{
			It.RemoveCurrent();
		}
	}
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		ACH_Prisoner* Prisoner = *It;
		if (!IsValid(Prisoner) || Prisoner->IsAdminSpectating())
		{
			continue;
		}
		const FVector PLoc = Prisoner->GetActorLocation();
		const float DistSq = FVector::DistSquared(PLoc, MyLoc);
		if (DistSq > FMath::Square(FMath::Max(SightDistance + 100.f, FWatchRulesRow::Get().RunHeard)))
		{
			continue; // F7-08: far prisoners cost no trace
		}
		const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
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

		if (Phase == EDayPhase::Night && Prisoner->GetStashComponent()->PassGoodUntil > GetWorld()->GetTimeSeconds())
		{
			continue; // G-240: he has shown his pass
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
			if (!bCrouched && Dist <= 220.f && AbsDZ <= 160.f && HasLineTo(Prisoner)) // G-336: not through a wall
			{
				FaceTowards(PLoc, FMath::Max(DeltaSeconds, 0.25f) * 2.f);
				if (Phase == EDayPhase::Night && Spot(Prisoner, 3.5f * DeltaSeconds))
				{
					Tell(Prisoner, TEXT("GARDİYAN SENİ HİSSETTİ! Koğuşa kaç!"), ENotifySeverity::Danger);
					ProvokeByPrisoner(Prisoner);
					return;
				}
				continue;
			}

			ReactToSteps(HearStepsOf(Prisoner), Prisoner); // G-233
			continue;
		}

		if (Phase == EDayPhase::Night)
		{
			const double Now = GetWorld()->GetTimeSeconds();
			if (double& Until = NightWarned.FindOrAdd(Prisoner); Now >= Until)
			{
				Until = Now + 10.0;
				Tell(Prisoner, TEXT("Fener ışığı üstünde! Saklan, yoksa yakalanırsın."), ENotifySeverity::Warning);
			}
			// G-130: faster spotting when the prisoner is close to the guard
			const float Mult = Dist < 450.f ? 3.5f : (Dist < 850.f ? 1.8f : 1.0f);
			if (Spot(Prisoner, Mult * DeltaSeconds))
			{
				Tell(Prisoner, TEXT("GARDİYAN SENİ GÖRDÜ! Koğuşa kaç!"), ENotifySeverity::Danger);
				ProvokeByPrisoner(Prisoner);
				return;
			}
			if (Stash->PassGoodUntil <= Now && (!NightSuspect.IsValid() || NightSuspect == Prisoner || SuspectTimer <= 0.f))
			{
				NightSuspect = Prisoner;
				SuspectAt = PLoc;
				SuspectTimer = 0.9f;
			}
			continue;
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

ERYSteps AAI_GuardPatrol::HearStepsOf(const ACH_Prisoner* Prisoner) const
{
	const UCharacterMovementComponent* Move = Prisoner ? Prisoner->GetCharacterMovement() : nullptr;
	if (!Move || Move->IsSwimming() || Prisoner->IsAdminSpectating() || GetDownPhase() != 0 || bBlind || bIsAlerted || TrickTimer > 0.f
		|| FriskTarget.IsValid() || XRaySearch.IsValid() || RefereeOf.IsValid())
	{
		return ERYSteps::None; // whoever keeps him busy covers for the others
	}
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const FVector At = Prisoner->GetActorLocation(), Off = At - GetActorLocation();
	const ERYSteps Steps = Rules.StepsAt(Prisoner->bIsCrouched, Prisoner->GetVelocity().Size2D());
	const bool bFelt = Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->bHasFeltSoles; // G-240
	const float Reach = FMath::Min(Rules.HeardFrom(Steps) * (bFelt ? Rules.FeltHeard : 1.f), Turn.IsAway() ? FGuardRulesRow::Get().BreakHearing : UE_BIG_NUMBER); // on his break only what is close
	if (Steps == ERYSteps::None || FMath::Abs(Off.Z) > 260.0 || Off.SizeSquared() > FMath::Square(Reach))
	{
		return ERYSteps::None;
	}
	// G-336: not through a wall. Down in the mine the steps come round the corner, but not from as far
	if (IsWalledOff(Prisoner) && (Post != EGuardPost::Mine || Off.SizeSquared() > FMath::Square(Reach * 0.5f)))
	{
		return ERYSteps::None;
	}
	return GetPhase() == EDayPhase::Night && IsLeftAlone(At) ? ERYSteps::None : Steps;
}

void AAI_GuardPatrol::ReactToSteps(ERYSteps Steps, ACH_Prisoner* Prisoner)
{
	const bool bOnErrand = DirectedTravelTimer > 0.f && !bDirectedByNoise;
	if (Steps == ERYSteps::None || (bOnErrand && (bDirectedInHaste || SuspiciousTarget.IsValid() || PieceTarget.IsValid())))
	{
		return;
	}
	const FVector At = Prisoner->GetActorLocation();
	const EDayPhase Phase = GetPhase();
	const bool bNight = Phase == EDayPhase::Night;
	const bool bStays = bOnErrand || Turn.IsAway() || (!bNight && (Post == EGuardPost::Bridge || (Post == EGuardPost::Dorm && Phase == EDayPhase::EveningBridgeCheck))); // G-224: the bridge is never left; nor does he get up from his break
	if (Steps == ERYSteps::Run && !bStays)
	{
		if (!bNight && FallForTrick(EGuardTrick::Run, Prisoner, At)) // G-171: a few times it draws him off for long
		{
			return;
		}
		if (bNight || (Post != EGuardPost::Mine && StepCheckRest <= 0.f && TrickPause <= 0.f))
		{
			if (GoAndCheck(At))
			{
				StepCheckRest = bNight ? 0.f : DayCheckPause;
				return;
			}
		}
	}
	ListenTo(At);
}

void AAI_GuardPatrol::ListenTo(const FVector& Where)
{
	if (StepLookTimer <= 0.f && StepLookRest <= 0.f)
	{
		StepLookTimer = StepLook;
	}
	StepLookAt = Where;
}

bool AAI_GuardPatrol::GoAndCheck(const FVector& Where)
{
	const bool bOnTheWay = bDirectedByNoise && DirectedTravelTimer > 0.f;
	const float Listens = bOnTheWay ? NoiseListenTimer : 0.7f; // he stops short first, once
	DirectToLocation(Where, 4.f, Where, EGuardAct::Watch);
	if (DirectedTravelTimer <= 0.f)
	{
		return false; // not a place he goes to
	}
	bDirectedByNoise = true;
	NoiseListenTimer = Listens;
	return true;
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
	if (FriskTarget == Prisoner)
	{
		const int32 Price = GetBribePrice(Prisoner);
		if (!Stash->SpendPersonalCoins(Price))
		{
			Tell(Prisoner, *FString::Printf(TEXT("Gardiyan: Boş cep konuşmaz. ($%d lazım)"), Price), ENotifySeverity::Warning);
			return;
		}
		EndFrisk();
		Tell(Prisoner, TEXT("Gardiyan parayı cebe attı: Ben bir şey görmedim."), ENotifySeverity::Success);
		return;
	}

	static const TCHAR* const Lines[] = {
		TEXT("Gardiyan: Kotanı doldur, akşam rahat edersin."),
		TEXT("Gardiyan: Balıkların içi kontrol edilmiyor... Yani, ediliyor! İşine bak."),
		TEXT("Gardiyan: Gece yoklama var. Yatağından kaçanı hücreye atarım."),
		TEXT("Gardiyan: X-ray öterse kıpırdama, üstünü ben ararım."),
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
	const bool bBribe = Prisoner && FriskTarget == Prisoner;
	return FText::FromString(bBribe ? FString::Printf(TEXT("[E] Rüşvet Ver ($%d)"), GetBribePrice(Prisoner)) : TEXT("[E] Gardiyanla Konuş"));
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
	if (!TargetPrisoner || TargetPrisoner->IsAdminSpectating() || TargetPrisoner->HasAdminCheat(EAdminCheat::Unseen) || !GetWorld() || bBlind)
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
	if (ASmokeCloud::Hides(GetWorld(), GetActorLocation() + FVector(0.f, 0.f, 62.f), TargetPrisoner->GetActorLocation() + FVector(0.f, 0.f, 40.f)))
	{
		return false; // G-240
	}
	return !IsWalledOff(TargetPrisoner);
}

bool AAI_GuardPatrol::IsWalledOff(const ACH_Prisoner* TargetPrisoner) const
{
	// G-130: 2-point LoS (head OR chest) so low fences/crates/slopes don't make prisoners invisible
	const FVector At = TargetPrisoner->GetActorLocation();
	return !HasClearLine(At + FVector(0.f, 0.f, 68.f), TargetPrisoner) && !HasClearLine(At + FVector(0.f, 0.f, 22.f), TargetPrisoner);
}

bool AAI_GuardPatrol::HasClearLine(const FVector& Point, const AActor* To) const
{
	const FVector EyeLoc = GetActorLocation() + FVector(0.f, 0.f, 62.f);
	// G-159: the balls round the cobs and weeds, there for the use key, are no wall
	FCollisionQueryParams Through(SCENE_QUERY_STAT(GuardSightLoS), false, this);
	FHitResult HitResult;
	for (int32 Plants = 0; Plants < 24 && GetWorld()->LineTraceSingleByChannel(HitResult, EyeLoc, Point, ECC_Visibility, Through); ++Plants)
	{
		if (!ADenseCornfieldManager::IsSeeThrough(HitResult.GetActor()))
		{
			return HitResult.GetActor() == To;
		}
		Through.AddIgnoredActor(HitResult.GetActor());
		HitResult = FHitResult();
	}
	return !HitResult.bBlockingHit;
}
