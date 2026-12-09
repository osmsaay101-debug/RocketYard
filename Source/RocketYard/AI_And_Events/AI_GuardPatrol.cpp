#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "GameFramework/CharacterMovementComponent.h"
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

	if (UCharacterMovementComponent* MoveComp = GetCharacterMovement())
	{
		MoveComp->MaxWalkSpeed = PatrolMoveSpeed;
		MoveComp->bRunPhysicsWithNoController = true;
	}

	if (USkeletalMeshComponent* GuardMesh = GetMesh())
	{
		GuardMesh->SetRelativeLocation(FVector(0.f, 0.f, -88.f));
		GuardMesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

		static ConstructorHelpers::FObjectFinder<USkeletalMesh> GuardMeshFinder(TEXT("/Game/Art/Characters/Rigged/SK_Guard_V2.SK_Guard_V2"));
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

	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V2_Idle.Anim_Guard_V2_Idle"));
	if (IdleFinder.Succeeded()) { IdleAnim = IdleFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> WalkFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V2_Walk.Anim_Guard_V2_Walk"));
	if (WalkFinder.Succeeded()) { WalkAnim = WalkFinder.Object; }

	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Guard_V2_Run.Anim_Guard_V2_Run"));
	if (RunFinder.Succeeded()) { RunAnim = RunFinder.Object; }
}

void AAI_GuardPatrol::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AAI_GuardPatrol, bIsAlerted);
}

void AAI_GuardPatrol::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UpdateLocomotionAnimation();

	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	if (PatrolWaypoints.Num() > 0)
	{
		const FVector TargetPoint = PatrolWaypoints[CurrentWaypointIndex];
		FVector ToTarget = TargetPoint - GetActorLocation();
		ToTarget.Z = 0.f;

		if (ToTarget.SizeSquared() <= FMath::Square(100.f))
		{
			CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
		}
		else
		{
			const FVector Dir = ToTarget.GetSafeNormal();
			if (Controller)
			{
				AddMovementInput(Dir, 1.f);
			}
			else
			{
				// Guaranteed smooth ground movement even if no AIController is spawned
				const FVector Step = Dir * (PatrolMoveSpeed * DeltaSeconds);
				FHitResult SweepHit;
				AddActorWorldOffset(Step, true, &SweepHit);
			}
			SetActorRotation(FMath::RInterpTo(GetActorRotation(), Dir.Rotation(), DeltaSeconds, 6.f));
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

void AAI_GuardPatrol::UpdateLocomotionAnimation()
{
	USkeletalMeshComponent* GuardMesh = GetMesh();
	if (!GuardMesh || !GuardMesh->GetSkeletalMeshAsset())
	{
		return;
	}

	const float Speed2D = GetVelocity().Size2D();
	const bool bIsPatrollingFallback = (!Controller && PatrolWaypoints.Num() > 0);
	UAnimSequence* DesiredAnim = IdleAnim;
	if (Speed2D >= 340.f && RunAnim)
	{
		DesiredAnim = RunAnim;
	}
	else if ((Speed2D >= 15.f || bIsPatrollingFallback) && WalkAnim)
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
