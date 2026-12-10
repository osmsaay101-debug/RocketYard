#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Net/UnrealNetwork.h"

AAI_GuardPatrol::AAI_GuardPatrol()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
	AutoPossessAI = EAutoPossessAI::PlacedInWorldOrSpawned;
	bUseControllerRotationYaw = false;

	if (UCapsuleComponent* Capsule = GetCapsuleComponent())
	{
		Capsule->InitCapsuleSize(44.f, 90.f);
	}

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = PatrolMoveSpeed;
		MoveComp->bRunPhysicsWithNoController = true;
		MoveComp->MaxStepHeight = 55.f;
		MoveComp->SetWalkableFloorAngle(52.f);
		MoveComp->bOrientRotationToMovement = false;
	}

	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		GuardMesh->SetRelativeLocation(FVector(0.f, 0.f, -90.f));
		GuardMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> GuardMeshFinder(TEXT("/Game/Art/Characters/AccuRIG/SK_Guard_AccuRIG.SK_Guard_AccuRIG"));
		if (GuardMeshFinder.Succeeded())
		{
			GuardMesh->SetSkeletalMesh(GuardMeshFinder.Object);
		}
		static ConstructorHelpers::FObjectFinder<UMaterialInterface> GuardMatFinder(TEXT("/Game/Art/Characters/Rigged/M_SK_Guard_V2.M_SK_Guard_V2"));
		if (GuardMatFinder.Succeeded())
		{
			GuardMesh->SetMaterial(0, GuardMatFinder.Object);
		}
	}

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Idle.Anim_Guard_AccuRIG_Idle"));
	if (IdleFinder.Succeeded()) { IdleAnim = IdleFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFinder(TEXT("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Walk.Anim_Guard_AccuRIG_Walk"));
	if (WalkFinder.Succeeded()) { WalkAnim = WalkFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFinder(TEXT("/Game/Art/Characters/AccuRIG/Anim_Guard_AccuRIG_Run.Anim_Guard_AccuRIG_Run"));
	if (RunFinder.Succeeded()) { RunAnim = RunFinder.Object; }
}

void AAI_GuardPatrol::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority())
	{
		SnapToGroundSafe();
		LastProgressLocation = GetActorLocation();
	}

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
	const FVector TraceStart(CurLoc.X, CurLoc.Y, CurLoc.Z + 1200.f);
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
}

void AAI_GuardPatrol::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	bMovedThisTick = false;

	if (HasAuthority() && GetWorld())
	{
		if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
		{
			MoveComp->MaxWalkSpeed = bIsAlerted ? ChaseMoveSpeed : PatrolMoveSpeed;
		}

		if (PatrolWaypoints.Num() > 0)
		{
			if (WaypointPauseTimer > 0.f)
			{
				WaypointPauseTimer -= DeltaSeconds;
			}
			else
			{
				const FVector CurLoc = GetActorLocation();
				const FVector TargetPoint = PatrolWaypoints[CurrentWaypointIndex];
				FVector ToTarget = TargetPoint - CurLoc;
				ToTarget.Z = 0.f;

				if (ToTarget.SizeSquared() <= FMath::Square(120.f))
				{
					CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
					WaypointPauseTimer = WaypointPauseSeconds;
					StuckTimer = 0.f;
					LastProgressLocation = CurLoc;
				}
				else
				{
					const FVector Dir = ToTarget.GetSafeNormal();
					if (Controller)
					{
						AddMovementInput(Dir, 1.f);
						bMovedThisTick = true;
					}
					else
					{
						const FVector Step = Dir * ((bIsAlerted ? ChaseMoveSpeed : PatrolMoveSpeed) * DeltaSeconds);
						FHitResult SweepHit;
						AddActorWorldOffset(Step, true, &SweepHit);
						bMovedThisTick = !SweepHit.bBlockingHit;
					}
					SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 6.f));

					// Stuck detection: if blocked for >2.5s, skip to next waypoint
					if (FVector::DistSquared2D(CurLoc, LastProgressLocation) > FMath::Square(30.f))
					{
						LastProgressLocation = CurLoc;
						StuckTimer = 0.f;
					}
					else
					{
						StuckTimer += DeltaSeconds;
						if (StuckTimer >= 2.5f)
						{
							CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
							StuckTimer = 0.f;
							LastProgressLocation = CurLoc;
						}
					}
				}
			}
		}

		if (const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>())
		{
			if (IslandState->CurrentPhase == EDayPhase::Night)
			{
				bool bSpottedAny = false;
				for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
				{
					if (const APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
					{
						if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
						{
							if (CanSeePrisoner(Prisoner))
							{
								bSpottedAny = true;
								if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
								{
									Stash->AddSuspicion(NightSpotSuspicionPerSecond * DeltaSeconds);
								}
							}
						}
					}
				}
				bIsAlerted = bSpottedAny;
			}
		}
	}

	UpdateLocomotionAnimation();
}

void AAI_GuardPatrol::UpdateLocomotionAnimation()
{
	USkeletalMeshComponent* GuardMesh = GetMesh();
	if (!GuardMesh || !GuardMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	const float Speed2D = GetVelocity().Size2D();
	const bool bIsMovingFallback = (!Controller && bMovedThisTick);
	UAnimSequence* DesiredAnim = IdleAnim;
	if ((Speed2D >= 320.f || (bIsAlerted && bIsMovingFallback)) && RunAnim)
	{
		DesiredAnim = RunAnim;
	}
	else if ((Speed2D >= 15.f || bIsMovingFallback) && WalkAnim)
	{
		DesiredAnim = WalkAnim;
	}

	if (DesiredAnim && DesiredAnim != ActiveLocomotionAnim)
	{
		ActiveLocomotionAnim = DesiredAnim;
		GuardMesh->PlayAnimation(DesiredAnim, true);
	}
}

bool AAI_GuardPatrol::CanSeePrisoner(const ACH_Prisoner* TargetPrisoner) const
{
	if (!TargetPrisoner || !GetWorld())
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

	UCOMP_PrisonerStash* Stash = TargetPrisoner->GetStashComponent();
	const int32 ConfiscatedCount = Stash->ConfiscateContraband();

	if (ConfiscatedCount > 0)
	{
		Stash->bIsInSolitaryCell = true;
		bIsAlerted = true;

		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Üst aramasında kaçak mal yakalandı! Hücre cezası.")));
		}
		return true;
	}

	return false;
}
