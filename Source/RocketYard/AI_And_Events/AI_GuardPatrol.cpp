#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Animation/AnimSequence.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Sound/SoundBase.h"
#include "Kismet/GameplayStatics.h"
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
		Capsule->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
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

	// Taser attached to Guard's right hand (Mixamo bone name, shown when alerted / chasing)
	TaserMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TaserMesh"));
	TaserMesh->SetupAttachment(GetMesh(), TEXT("mixamorig:RightHand"));
	TaserMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	TaserMesh->SetRelativeLocation(FVector(6.f, 4.f, 2.f));
	TaserMesh->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
	TaserMesh->SetRelativeScale3D(FVector(1.3f));
	TaserMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> TaserFinder(TEXT("/Game/Art/Tools/SM_Tool_Taser.SM_Tool_Taser"));
	if (TaserFinder.Succeeded())
	{
		TaserMesh->SetStaticMesh(TaserFinder.Object);
	}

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

	if (HasAuthority())
	{
		SnapToGroundSafe();
		LastProgressLocation = GetActorLocation();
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
	if (!HasAuthority() || !Offender)
	{
		return;
	}

	const bool bWasAlreadyAlerted = bIsAlerted;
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

void AAI_GuardPatrol::DirectToLocation(const FVector& TargetLoc, float HoldSeconds)
{
	if (!HasAuthority())
	{
		return;
	}
	DirectedTargetLocation = TargetLoc;
	DirectedTimer = FMath::Max(2.f, HoldSeconds);
	WaypointPauseTimer = 0.f;
}

void AAI_GuardPatrol::Multicast_PlayTaserZap_Implementation()
{
	TaserFlashTimer = 1.15f;
	RefreshTaserVisuals();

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

	bMovedThisTick = false;

	// Electric blue spark flicker on taser when chasing or firing
	if (TaserFlashTimer > 0.f)
	{
		TaserFlashTimer = FMath::Max(0.f, TaserFlashTimer - DeltaSeconds);
		if (TaserSparkLight)
		{
			const float Flicker = (FMath::Sin((GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f) * 65.f) > 0.f) ? 9500.f : 2500.f;
			TaserSparkLight->SetVisibility(true);
			TaserSparkLight->SetIntensity(Flicker);
		}
		if (TaserFlashTimer <= 0.f)
		{
			RefreshTaserVisuals();
		}
	}
	else if (bIsAlerted && TaserSparkLight)
	{
		const float IdleSpark = (FMath::Sin((GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f) * 28.f) > 0.4f) ? 2400.f : 400.f;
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
			if (USkeletalMeshComponent* GuardMesh = GetMesh())
			{
				GuardMesh->SetPlayRate(1.0f);
			}
			ActiveLocomotionAnim = nullptr;
		}
		return;
	}

	if (HasAuthority() && GetWorld())
	{
		if (TaseCooldownTimer > 0.f)
		{
			TaseCooldownTimer = FMath::Max(0.f, TaseCooldownTimer - DeltaSeconds);
		}

		if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
		{
			MoveComp->MaxWalkSpeed = bIsAlerted ? ChaseMoveSpeed : PatrolMoveSpeed;
		}

		// 1) Angry Chase & Taser mode
		if (bIsAlerted && ChaseTarget.IsValid())
		{
			ACH_Prisoner* Target = ChaseTarget.Get();
			ChaseGiveUpTimer -= DeltaSeconds;

			const FVector CurLoc = GetActorLocation();
			const FVector TargetLoc = Target->GetActorLocation();
			FVector ToTarget = TargetLoc - CurLoc;
			ToTarget.Z = 0.f;
			const float Dist2D = ToTarget.Size();

			if (Target->IsTased() || ChaseGiveUpTimer <= 0.f || Dist2D > 2800.f)
			{
				bIsAlerted = false;
				ChaseTarget = nullptr;
				RefreshTaserVisuals();
			}
			else if (Dist2D <= TaseRange && TaseCooldownTimer <= 0.f)
			{
				// Zap the prisoner!
				const FVector Dir = ToTarget.GetSafeNormal();
				if (!Dir.IsNearlyZero())
				{
					SetActorRotation(Dir.Rotation());
				}
				Target->ApplyTaserStun(TaseStunDuration);
				Multicast_PlayTaserZap();
				TaseCooldownTimer = 5.0f;
				bIsAlerted = false;
				ChaseTarget = nullptr;
				WaypointPauseTimer = 1.6f;
				RefreshTaserVisuals();
			}
			else
			{
				// Check if the chubby guard trips over his own feet while sprinting!
				NextTripCheckTimer -= DeltaSeconds;
				if (NextTripCheckTimer <= 0.f && Dist2D > TaseRange + 40.f && TripAnim)
				{
					const bool bShouldTrip = (!bHasTrippedThisChase) || (FMath::FRand() < 0.45f);
					if (bShouldTrip)
					{
						bHasTrippedThisChase = true;
						NextTripCheckTimer = FMath::FRandRange(6.0f, 9.0f);
						if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
						{
							MoveComp->StopMovementImmediately();
						}
						Multicast_PlayTripAndFall();
						if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Target->GetController()))
						{
							PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyan ayagina takilip dustu! Simdi kac!")));
						}
						return;
					}
					NextTripCheckTimer = FMath::FRandRange(4.5f, 7.0f);
				}

				const FVector Dir = ToTarget.GetSafeNormal();
				if (Controller)
				{
					AddMovementInput(Dir, 1.f);
					bMovedThisTick = true;
				}
				else
				{
					const FVector Step = Dir * (ChaseMoveSpeed * DeltaSeconds);
					FHitResult SweepHit;
					AddActorWorldOffset(Step, true, &SweepHit);
					bMovedThisTick = !SweepHit.bBlockingHit;
				}
				SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 9.f));
			}
		}
		else if (DirectedTimer > 0.f)
		{
			DirectedTimer = FMath::Max(0.f, DirectedTimer - DeltaSeconds);
			const FVector CurLoc = GetActorLocation();
			FVector ToTarget = DirectedTargetLocation - CurLoc;
			ToTarget.Z = 0.f;
			if (ToTarget.SizeSquared() > FMath::Square(110.f))
			{
				const FVector Dir = ToTarget.GetSafeNormal();
				if (Controller)
				{
					AddMovementInput(Dir, 1.f);
					bMovedThisTick = true;
				}
				else
				{
					const FVector Step = Dir * (PatrolMoveSpeed * 1.15f * DeltaSeconds);
					FHitResult SweepHit;
					AddActorWorldOffset(Step, true, &SweepHit);
					bMovedThisTick = !SweepHit.bBlockingHit;
				}
				SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 7.f));
			}
		}
		else if (PatrolWaypoints.Num() > 0)
		{
			if (bIsAlerted && !ChaseTarget.IsValid())
			{
				bIsAlerted = false;
				RefreshTaserVisuals();
			}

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
						const FVector Step = Dir * (PatrolMoveSpeed * DeltaSeconds);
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
	if (TripPhaseTimer > 0.f || StandUpPhaseTimer > 0.f)
	{
		return;
	}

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
		GuardMesh->SetPlayRate(1.0f);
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
