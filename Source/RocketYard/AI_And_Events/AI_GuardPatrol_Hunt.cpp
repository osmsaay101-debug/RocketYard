// Rocket Yard — G-336, G-337, G-346: the guard's beat, how he hunts, searches and walks round things, where he looks, and his lamp.
// The numbers are in DT_GuardHunt, the beats in DT_GuardPosts. Server, but for his head and the lamp at the end.

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/GuardPosts.h"
#include "AI_And_Events/WatchRules.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/SpotLightComponent.h"
#include "Core/GS_IslandState.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"

namespace GuardHuntLocal
{
	constexpr double WalkableZ = 0.6;  // of a normal: flatter than this can be walked on
	constexpr double KneeHigh = 58.0;  // he steps over what is lower
	constexpr float Quantum = 3.f;     // degrees of HeadTurn
	constexpr float ProbeEvery = 0.1f;

	bool IsHeld(const ACH_Prisoner* Prisoner)
	{
		const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		return !Stash || Stash->bIsInSolitaryCell;
	}
}

// =====================================================================================================================
// His beat
// =====================================================================================================================

void AAI_GuardPatrol::TakeBeat(FName NewBeat)
{
	const FGuardBeatRow* Row = RYGuardPosts::Find(NewBeat);
	if (!HasAuthority() || !Row || Row->Day.Num() == 0)
	{
		return;
	}
	Post = EGuardPost::Road;
	Beat = NewBeat;
	HomeLocation = Row->Day[0] + FVector(0.0, 0.0, 95.0);
	bBeatFresh = true;
}

void AAI_GuardPatrol::TickBeat()
{
	const FGuardBeatRow* Row = RYGuardPosts::Find(Beat);
	const EDayPhase Phase = GetPhase();
	if (!Row || (!bBeatFresh && Phase == BeatPhase))
	{
		return;
	}
	bBeatFresh = false;
	BeatPhase = Phase;
	PatrolWaypoints = Row->RoundOf(Phase).Num() > 0 ? Row->RoundOf(Phase) : Row->Day;
	CurrentWaypointIndex = 0;
	if (Phase != EDayPhase::EveningBridgeCheck || FVector::Dist2D(PatrolWaypoints[0], GetActorLocation()) > 3500.0)
	{
		for (int32 i = 1; i < PatrolWaypoints.Num(); ++i)
		{
			if (FVector::DistSquared2D(PatrolWaypoints[i], GetActorLocation()) < FVector::DistSquared2D(PatrolWaypoints[CurrentWaypointIndex], GetActorLocation()))
			{
				CurrentWaypointIndex = i;
			}
		}
	}
	WaypointPauseTimer = 0.f;
	NoProgressTimer = 0.f;
}

bool AAI_GuardPatrol::IsAnotherOnBreak(const AAI_GuardPatrol* But)
{
	for (TActorIterator<AAI_GuardPatrol> It(But->GetWorld()); It; ++It)
	{
		if (*It != But && !It->Beat.IsNone() && It->Turn.IsAway())
		{
			return true;
		}
	}
	return false;
}

// =====================================================================================================================
// After somebody
// =====================================================================================================================

void AAI_GuardPatrol::JoinHunt(ACH_Prisoner* Target, const FVector& Where)
{
	const FGuardHuntRow& Hunt = FGuardHuntRow::Get();
	if (FriskTarget.IsValid())
	{
		EndFrisk();
	}
	DirectedTravelTimer = 0.f;
	TrickTimer = 0.f;
	StepLookTimer = 0.f;
	SuspiciousTarget.Reset();
	PieceTarget.Reset();
	Spotted.Reset();
	bIsAlerted = true;
	bSearchesRound = false;
	ChaseTarget = Target;
	LastSeen = Where;
	LastRan = FVector::ZeroVector;
	LostTimer = Hunt.KeepSeconds;
	ChaseGiveUpTimer = Hunt.ChaseSeconds;
	WaypointPauseTimer = 0.f;
	NoProgressTimer = 0.f;
	RefreshTaserVisuals();
}

AAI_GuardPatrol* AAI_GuardPatrol::CallToLight(ACH_Prisoner* Prisoner, float Reach, AAI_GuardPatrol* Before)
{
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World || World->GetNetMode() == NM_Client || IsAnyoneAfter(Prisoner))
	{
		return nullptr;
	}
	const FVector At = Prisoner->GetActorLocation();
	auto CanCome = [&](const AAI_GuardPatrol* Guard)
	{
		return Guard->Post == EGuardPost::Road && !Guard->bIsAlerted && !Guard->bBlind && Guard->GetDownPhase() == 0 && !Guard->FriskTarget.IsValid() && !Guard->XRaySearch.IsValid()
			&& !Guard->RefereeOf.IsValid() && !Guard->SeizeTarget.IsValid() && (Guard->DirectedTravelTimer <= 0.f || Guard->bDirectedByNoise) && !Guard->IsShutOff(At);
	};
	if (Before && CanCome(Before) && Before->DirectedTravelTimer > 0.f)
	{
		Before->DirectedTargetLocation = Before->DirectedLookAt = At;
		return Before;
	}
	AAI_GuardPatrol* Best = nullptr;
	double Least = Reach;
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		const double Away = FVector::Dist(It->GetActorLocation(), At);
		if (Away < Least && CanCome(*It))
		{
			Least = Away;
			Best = *It;
		}
	}
	if (!Best || !Best->GoAndCheck(At))
	{
		return nullptr;
	}
	Best->bDirectedInHaste = true;
	Best->VisitNoise(At); // and then he goes back to his round
	return Best;
}

bool AAI_GuardPatrol::KeepsInSight(const ACH_Prisoner* Target) const
{
	const FVector To = Target->GetActorLocation() - GetActorLocation();
	const double Away = To.Size();
	if (Target->HasAdminCheat(EAdminCheat::Unseen) || Away > FGuardHuntRow::Get().ChaseReach)
	{
		return false;
	}
	if (Away > 450.0 && FVector::DotProduct(GetLookDirection(), To / Away) < -0.17) // whoever got behind him is out of his sight, unless he is right there
	{
		return false;
	}
	return HasLineTo(Target);
}

bool AAI_GuardPatrol::RunTo(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds)
{
	const bool bStraight = (bIsAlerted && LostTimer <= 0.f) || FVector::Dist2D(Goal, GetActorLocation()) < 900.0;
	return bStraight || (bIsAlerted && FVector::DistSquared2D(Goal, RouteGoal) > FMath::Square(150.0) && CanWalkStraight(GetActorLocation(), Goal)) ? WalkTo(Goal, Speed, AcceptRadius, DeltaSeconds) : WalkFar(Goal, Speed, AcceptRadius, DeltaSeconds);
}

void AAI_GuardPatrol::BeginSearch()
{
	const FGuardHuntRow& Hunt = FGuardHuntRow::Get();
	bSearchesRound = true;
	SearchTimer = Hunt.SearchSeconds;
	SearchStand = 1.5f;
	PauseLookBaseYaw = (LastRan.IsNearlyZero() ? GetActorForwardVector() : LastRan).Rotation().Yaw;
	PauseLookElapsed = 0.f;
	NoProgressTimer = 0.f;

	// Where he may have gone: on the way he ran, to either side of it, last of all back
	SearchSpots.Reset();
	const FVector Here = GetActorLocation();
	const FVector Ahead = FRotator(0.f, PauseLookBaseYaw, 0.f).Vector();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardSearch), false, this);
	for (const double Angle : { 0.0, 55.0, -55.0, 110.0, -110.0, 180.0 })
	{
		const FVector Way = Ahead.RotateAngleAxis(Angle, FVector::UpVector);
		const FVector From = Here + FVector(0.0, 0.0, 30.0);
		double Far = Hunt.SearchReach * FMath::FRandRange(0.55, 0.9);
		FHitResult Hit;
		if (GetWorld()->SweepSingleByChannel(Hit, From, From + Way * Far, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeSphere(36.f), Params))
		{
			Far = Hit.Distance - 70.0;
		}
		const FVector Spot = Here + Way * Far;
		if (Far > 260.0 && !IsShutOff(Spot) && GetWorld()->LineTraceTestByChannel(Spot + FVector(0.0, 0.0, 60.0), Spot - FVector(0.0, 0.0, 420.0), ECC_Pawn, Params))
		{
			SearchSpots.Add(Spot);
		}
		if (SearchSpots.Num() >= 3)
		{
			break;
		}
	}
}

void AAI_GuardPatrol::TickSearch(ACH_Prisoner* Target, float DeltaSeconds)
{
	SearchTimer -= DeltaSeconds;
	const FWatchRulesRow& Rules = FWatchRulesRow::Get();
	const FVector At = Target->GetActorLocation();
	const ERYSteps Steps = Rules.StepsAt(Target->bIsCrouched, Target->GetVelocity().Size2D());
	if (Steps == ERYSteps::Run && FVector::Dist(At, GetActorLocation()) < Rules.HeardFrom(Steps) && FMath::Abs(At.Z - GetActorLocation().Z) < 260.0 && HasClearLine(Target))
	{
		LastSeen = At; // he hears him run
		LastRan = Target->GetVelocity().GetSafeNormal2D();
		bSearchesRound = false;
		return;
	}
	if (SearchTimer <= 0.f || (SearchStand <= 0.f && SearchSpots.Num() == 0))
	{
		GiveUp(Target);
		return;
	}
	if (SearchStand > 0.f)
	{
		SearchStand -= DeltaSeconds;
		PauseLookElapsed += DeltaSeconds;
		const float Sweep = FMath::Sin(PauseLookElapsed * 3.2f);
		Act = EGuardAct::Watch;
		bHeadBusy = true;
		HeadGoal = PauseLookBaseYaw + Sweep * 80.f;
		TurnBody(FRotator(0.f, PauseLookBaseYaw + Sweep * 25.f, 0.f).Vector(), DeltaSeconds, 0.6f);
		return;
	}
	if (WalkTo(SearchSpots[0], PatrolMoveSpeed * 1.45f, 90.f, DeltaSeconds) || NoProgressTimer > 1.5f)
	{
		SearchSpots.RemoveAt(0);
		SearchStand = 1.7f;
		PauseLookBaseYaw = GetActorRotation().Yaw;
		PauseLookElapsed = 0.f;
		NoProgressTimer = 0.f;
	}
}

void AAI_GuardPatrol::GiveUp(ACH_Prisoner* Target)
{
	Tell(Target, TEXT("Gardiyan izini kaybetti."), ENotifySeverity::Success);
	StopChase();
	WaypointPauseTimer = 3.f; // one more look round, then he goes back
	PauseLookBaseYaw = GetActorRotation().Yaw;
	PauseLookElapsed = 0.f;
}

void AAI_GuardPatrol::Multicast_Whistle_Implementation()
{
	if (!CallSound || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	static TWeakObjectPtr<USoundAttenuation> Reach;
	if (!Reach.IsValid())
	{
		Reach = NewObject<USoundAttenuation>(this);
		Reach->Attenuation.bAttenuate = true;
		Reach->Attenuation.bSpatialize = true;
		Reach->Attenuation.AttenuationShapeExtents = FVector(500.f);
		Reach->Attenuation.FalloffDistance = 4500.f;
	}
	UGameplayStatics::PlaySoundAtLocation(this, CallSound, GetActorLocation() + FVector(0.0, 0.0, 70.0), 0.45f, 0.94f, 0.f, Reach.Get());
}

// =====================================================================================================================
// G-346: nobody stays out when the night has begun (URYCurfewSubsystem)
// =====================================================================================================================

AAI_GuardPatrol* AAI_GuardPatrol::FindSeizer(const ACH_Prisoner* Prisoner, const TArray<AAI_GuardPatrol*>& Taken, bool bAny)
{
	AAI_GuardPatrol* Best = nullptr;
	double Least = TNumericLimits<double>::Max();
	for (TActorIterator<AAI_GuardPatrol> It(Prisoner ? Prisoner->GetWorld() : nullptr); It; ++It)
	{
		const FVector Off = It->GetActorLocation() - Prisoner->GetActorLocation();
		const bool bUp = It->GetDownPhase() == 0 && !It->bBlind && !It->SeizeTarget.IsValid();
		const bool bFree = !It->bIsAlerted && !It->FriskTarget.IsValid() && !It->XRaySearch.IsValid() && !It->RefereeOf.IsValid() && (It->Post == EGuardPost::Road || It->Post == EGuardPost::Mine);
		const bool bSameFloor = FMath::Abs(Off.Z) < 600.0;
		if (!bUp || Taken.Contains(*It) || (!bAny && (!bFree || !bSameFloor || Off.Size() > 9000.0)))
		{
			continue;
		}
		const double Score = Off.Size() + (bFree ? 0.0 : 20000.0) + (bSameFloor ? 0.0 : 10000.0);
		if (Score < Least)
		{
			Least = Score;
			Best = *It;
		}
	}
	return Best;
}

void AAI_GuardPatrol::DriveHome(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !Prisoner || bIsAlerted)
	{
		return;
	}
	const FVector At = Prisoner->GetActorLocation();
	const FVector Beside = At + (GetActorLocation() - At).GetSafeNormal2D() * 320.0;
	if (DirectedTravelTimer > 0.f && bDirectedInHaste && FVector::Dist2D(Beside, DirectedTargetLocation) < 200.0)
	{
		DirectedLookAt = At;
		DirectedTimer = 2.5f;
		return;
	}
	DirectToLocation(Beside, 2.5f, At, EGuardAct::Point);
	bDirectedInHaste = true;
}

bool AAI_GuardPatrol::AppearBeside(const ACH_Prisoner* Prisoner)
{
	const FVector At = Prisoner->GetActorLocation();
	const FVector Back = -Prisoner->GetActorForwardVector().GetSafeNormal2D();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardAppear), false, this);
	Params.AddIgnoredActor(Prisoner);
	const FCollisionShape Body = FCollisionShape::MakeCapsule(42.f, 84.f);
	for (const double Away : { 260.0, 380.0, 170.0 })
	{
		for (const double Angle : { 0.0, 35.0, -35.0, 75.0, -75.0, 120.0, -120.0, 180.0 })
		{
			const FVector Over = At + Back.RotateAngleAxis(Angle, FVector::UpVector) * Away;
			FHitResult Floor;
			if (!GetWorld()->LineTraceSingleByChannel(Floor, Over + FVector(0.0, 0.0, 60.0), Over - FVector(0.0, 0.0, 280.0), ECC_Pawn, Params)
				|| Floor.bStartPenetrating || Floor.ImpactNormal.Z < GuardHuntLocal::WalkableZ)
			{
				continue;
			}
			const FVector Spot = Floor.ImpactPoint + FVector(0.0, 0.0, 95.0);
			if (USeaWaterLibrary::IsPointInWater(this, Spot) || GetWorld()->OverlapBlockingTestByChannel(Spot + FVector(0.0, 0.0, 4.0), FQuat::Identity, ECC_Pawn, Body, Params)
				|| GetWorld()->LineTraceTestByChannel(Spot + FVector(0.0, 0.0, 40.0), At, ECC_Visibility, Params))
			{
				continue;
			}
			SetActorLocationAndRotation(Spot, FRotator(0.f, (At - Spot).Rotation().Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
			GetCharacterMovement()->StopMovementImmediately();
			NoProgressTimer = 0.f;
			return true;
		}
	}
	return false;
}

void AAI_GuardPatrol::Seize(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !Prisoner)
	{
		return;
	}
	const FGuardHuntRow& Hunt = FGuardHuntRow::Get();
	JoinHunt(Prisoner, Prisoner->GetActorLocation());
	LostTimer = 0.f;
	SeizeTarget = Prisoner;
	SeizeTimer = FMath::Max(0.5f, Hunt.SeizeSeconds);
	SeizeFrom = GetActorLocation();
	bSeizeAway = false;
	const FVector Off = Prisoner->GetActorLocation() - GetActorLocation();
	if (Off.Size2D() > 0.6f * Hunt.SeizeSpeed * Hunt.SeizeSeconds || FMath::Abs(Off.Z) > 200.0 || !HasClearLine(Prisoner))
	{
		bSeizeAway = AppearBeside(Prisoner);
	}
	Multicast_Whistle();
	UE_LOG(LogTemp, Log, TEXT("[G-346] %s takes %s away%s"), *GetName(), *Prisoner->GetName(), bSeizeAway ? TEXT(" (was too far off)") : TEXT(""));
}

void AAI_GuardPatrol::TakeAway(ACH_Prisoner* Prisoner)
{
	if (Prisoner && Prisoner->HasAuthority() && !GuardHuntLocal::IsHeld(Prisoner))
	{
		if (!Prisoner->IsTased())
		{
			Prisoner->ApplyTaserStun(2.5f);
		}
		Prisoner->ArrestAfterStun();
	}
}

void AAI_GuardPatrol::TickSeize(float DeltaSeconds)
{
	ACH_Prisoner* Target = SeizeTarget.Get();
	SeizeTimer -= DeltaSeconds;
	if (Target && !GuardHuntLocal::IsHeld(Target))
	{
		const FVector Off = Target->GetActorLocation() - GetActorLocation();
		if (SeizeTimer <= 0.f || (Off.Size2D() < TaseRange && FMath::Abs(Off.Z) < 200.0))
		{
			TakeAway(Target);
			Multicast_PlayTaserZap();
			SeizeTarget.Reset();
			SeizeTimer = 5.f; // he stands over him until he is gone
			LastSeen = Target->GetActorLocation();
			return;
		}
		RunTo(Target->GetActorLocation(), FGuardHuntRow::Get().SeizeSpeed, TaseRange * 0.6f, DeltaSeconds);
		return;
	}
	if (Target)
	{
		SeizeTarget.Reset();
		SeizeTimer = FMath::Min(SeizeTimer, 0.f);
	}
	FaceTowards(LastSeen, DeltaSeconds);
	if (SeizeTimer <= 0.f)
	{
		SeizeTimer = 0.f;
		StopChase();
		if (bSeizeAway)
		{
			bSeizeAway = false;
			Reappear(SeizeFrom);
		}
	}
}

// =====================================================================================================================
// Walking round things
// =====================================================================================================================

bool AAI_GuardPatrol::IsWayFree(const FVector& Dir, double Far, double Distance) const
{
	const UCharacterMovementComponent* Move = GetCharacterMovement();
	const FVector Here = GetActorLocation();
	const FVector Slope = Move->CurrentFloor.bBlockingHit ? Move->CurrentFloor.HitResult.ImpactNormal : FVector::UpVector;
	const FVector Along = (Dir - Slope * FVector::DotProduct(Dir, Slope)).GetSafeNormal();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardProbe), false, this);
	Params.AddIgnoredActors(GetCapsuleComponent()->GetMoveIgnoreActors()); // the bridge gate, while he goes through it
	FHitResult Hit;
	const FVector From = Here + FVector(0.0, 0.0, 0.5 * GuardHuntLocal::KneeHigh);
	if (GetWorld()->SweepSingleByChannel(Hit, From, From + Along * Far, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(38.f, 90.f - 0.5f * GuardHuntLocal::KneeHigh), Params))
	{
		const bool bAway = Hit.bStartPenetrating && FVector::DotProduct(Hit.Normal, Dir) > 0.1;
		const bool bGoal = Hit.GetActor() && Hit.GetActor()->IsA<APawn>() && FVector::Dist2D(Hit.GetActor()->GetActorLocation(), Here) > Distance - 140.0; // the one he goes to
		if (!bAway && !bGoal && (Hit.bStartPenetrating || Hit.ImpactNormal.Z < GuardHuntLocal::WalkableZ))
		{
			return false;
		}
	}
	// ... and there is ground to stand on: no edge, and not the sea
	const double Feet = Here.Z - 90.0;
	const double Sea = USeaWaterLibrary::GetSeaLevelZ(this);
	for (const double Off : { FMath::Min(70.0, Far), Far })
	{
		const FVector Over = Here + Along * Off;
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Over + FVector(0.0, 0.0, 30.0), Over - FVector(0.0, 0.0, 90.0 + 60.0 + 0.7 * Off), ECC_Pawn, Params)
			|| (Feet > Sea && Hit.ImpactPoint.Z < Sea - 25.0))
		{
			return false;
		}
	}
	return true;
}

bool AAI_GuardPatrol::CanWalkStraight(const FVector& From, const FVector& To) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardStraight), false, this);
	FCollisionResponseParams Solid(ECR_Block);
	Solid.CollisionResponse.SetResponse(ECC_Pawn, ECR_Ignore);
	const FCollisionShape Body = FCollisionShape::MakeCapsule(38.f, 90.f - 0.5f * GuardHuntLocal::KneeHigh);
	const int32 Steps = FMath::Clamp(FMath::CeilToInt32(FVector::Dist2D(From, To) / 110.0), 1, 40);
	FVector Last = From;
	for (int32 i = 1; i <= Steps; ++i)
	{
		FVector At = FMath::Lerp(From, To, static_cast<double>(i) / Steps);
		FHitResult Floor;
		if (!GetWorld()->LineTraceSingleByChannel(Floor, FVector(At.X, At.Y, Last.Z + 70.0), FVector(At.X, At.Y, Last.Z - 260.0), ECC_Pawn, Params, Solid) || Floor.ImpactNormal.Z < GuardHuntLocal::WalkableZ)
		{
			return false;
		}
		At.Z = Floor.ImpactPoint.Z + 92.0;
		const FVector Up(0.0, 0.0, 0.5 * GuardHuntLocal::KneeHigh);
		if (GetWorld()->SweepTestByChannel(Last + Up, At + Up, FQuat::Identity, ECC_Pawn, Body, Params, Solid))
		{
			return false;
		}
		Last = At;
	}
	return true;
}

FVector AAI_GuardPatrol::FindFreeWay(const FVector& Dir, float Speed, double Distance, float DeltaSeconds)
{
	ProbeTimer -= DeltaSeconds;
	if (ProbeTimer <= 0.f)
	{
		ProbeTimer = GuardHuntLocal::ProbeEvery;
		const double Far = FMath::Min(static_cast<double>(FMath::Clamp(0.5f * Speed, 110.f, 230.f)), FMath::Max(40.0, Distance - 30.0));
		if (GetCharacterMovement()->IsFalling() || IsWayFree(Dir, Far, Distance))
		{
			ProbeStraight += GuardHuntLocal::ProbeEvery;
			if (ProbeStraight > 0.15f || ProbeAngle == 0.f)
			{
				ProbeAngle = 0.f;
			}
			if (ProbeStraight > 1.5f)
			{
				ProbeSide = 0.f;
			}
			GetCharacterMovement()->bCanWalkOffLedges = true; // he has looked: there is ground. Else he would never get down from a fence he stepped on
		}
		else
		{
			ProbeStraight = 0.f;
			// Always round the same side, until that gets him nowhere
			const float First = ProbeSide * (FMath::Frac(NoProgressTimer / 7.f) > 0.5f ? -1.f : 1.f);
			float Found = 0.f;
			for (const float Side : { First, -First })
			{
				for (float Angle = 25.f; Angle <= 150.f && Found == 0.f; Angle += 25.f)
				{
					if (First != 0.f)
					{
						Found = IsWayFree(Dir.RotateAngleAxis(Side * Angle, FVector::UpVector), Far, Distance) ? Side * Angle : 0.f;
					}
					else if (IsWayFree(Dir.RotateAngleAxis(Angle, FVector::UpVector), Far, Distance))
					{
						Found = Angle;
					}
					else if (IsWayFree(Dir.RotateAngleAxis(-Angle, FVector::UpVector), Far, Distance))
					{
						Found = -Angle;
					}
				}
			}
			if (Found != 0.f && ProbeSide == 0.f)
			{
				ProbeSide = FMath::Sign(Found);
			}
			ProbeAngle = Found;
			GetCharacterMovement()->bCanWalkOffLedges = Found != 0.f;
		}
	}
	return Dir.RotateAngleAxis(ProbeAngle, FVector::UpVector);
}

// =====================================================================================================================
// Head and body
// =====================================================================================================================

FVector AAI_GuardPatrol::GetLookDirection() const
{
	return FRotator(0.f, GetActorRotation().Yaw + (HasAuthority() ? HeadYaw : ShownHead), 0.f).Vector();
}

void AAI_GuardPatrol::Notice(const FVector& Where, float Seconds)
{
	StepLookAt = Where;
	StepLookTimer = FMath::Max(StepLookTimer, Seconds);
}

void AAI_GuardPatrol::TurnBody(const FVector& Dir, float DeltaSeconds, float Ease)
{
	const FGuardHuntRow& Hunt = FGuardHuntRow::Get();
	const float Now = static_cast<float>(GetActorRotation().Yaw);
	const float Off = FMath::FindDeltaAngleDegrees(Now, static_cast<float>(Dir.Rotation().Yaw));
	if (!bHeadBusy && FMath::Abs(Off) > 12.f)
	{
		bHeadBusy = true;
		HeadGoal = Dir.Rotation().Yaw;
	}
	float Most = (bIsAlerted || (bDirectedInHaste && DirectedTravelTimer > 0.f) ? Hunt.HuntTurnSpeed : Hunt.TurnSpeed) * Ease;
	if (FMath::Abs(Off) > 20.f)
	{
		Most *= FMath::Clamp(0.25f + FMath::Abs(HeadYaw) / 35.f, 0.25f, 1.f); // the head is there first
	}
	const float Step = FMath::Clamp(Off * FMath::Min(1.f, 9.f * DeltaSeconds), -Most * DeltaSeconds, Most * DeltaSeconds);
	SetActorRotation(FRotator(0.f, Now + Step, 0.f));
}

void AAI_GuardPatrol::TickHead(float DeltaSeconds)
{
	const FGuardHuntRow& Hunt = FGuardHuntRow::Get();
	const double Body = GetActorRotation().Yaw;
	HeadClock += DeltaSeconds;
	if (!bHeadBusy)
	{
		// On his way he looks to the left and to the right; at night the lamp goes with it
		const float Range = Turn.Step == FGuardTurn::EStep::Resting ? 22.f : GetPhase() == EDayPhase::Night ? 38.f : 30.f;
		HeadGoal = Body + FMath::Clamp(1.7f * FMath::PerlinNoise1D(0.33f * HeadClock + 17.3f * (GetUniqueID() % 97)), -1.f, 1.f) * Range;
	}
	const float Want = FMath::Clamp(FMath::FindDeltaAngleDegrees(Body, HeadGoal), -Hunt.HeadMost, Hunt.HeadMost);
	const float Rate = (bHeadBusy ? 1.f : 0.3f) * Hunt.HeadSpeed * DeltaSeconds;
	HeadYaw += FMath::Clamp((Want - HeadYaw) * FMath::Min(1.f, 8.f * DeltaSeconds), -Rate, Rate);
	HeadTurn = static_cast<int8>(FMath::RoundToInt(HeadYaw / GuardHuntLocal::Quantum));
	bHeadBusy = false;
}

void AAI_GuardPatrol::TickLamp(float DeltaSeconds)
{
	ShownHead = HasAuthority() ? HeadYaw : FMath::FInterpTo(ShownHead, HeadTurn * GuardHuntLocal::Quantum, DeltaSeconds, 12.f);
	const bool bOn = bShowsEarly || GetPhase() == EDayPhase::Night;
	ChestLamp->SetVisibility(bOn);
	if (!bOn || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	ChestLamp->SetRelativeLocationAndRotation(FRotator(0.f, ShownHead, 0.f).RotateVector(FVector(48.0, 0.0, 34.0)), FRotator(-9.f, ShownHead, 0.f));
	LampTimer -= DeltaSeconds;
	const APlayerController* Local = GetWorld()->GetFirstPlayerController();
	if (LampTimer > 0.f || !Local || !Local->PlayerCameraManager)
	{
		return;
	}
	LampTimer = 0.1f;

	// The light must not come through walls. Real shadows are dear, so on each machine only the nearest lamp has them; the others end where they hit
	const FVector Eye = Local->PlayerCameraManager->GetCameraLocation();
	const auto Away = [&Eye](const AAI_GuardPatrol* Who) { return FVector::Dist(Eye, Who->GetActorLocation()) - (Who->ChestLamp->CastShadows ? 300.0 : 0.0); };
	const double Mine = Away(this);
	bool bShadows = Mine < FGuardHuntRow::Get().LampShadowReach;
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It && bShadows; ++It)
	{
		bShadows = *It == this || !It->ChestLamp->IsVisible() || Away(*It) > Mine;
	}
	if (static_cast<bool>(ChestLamp->CastShadows) != bShadows)
	{
		ChestLamp->SetCastShadows(bShadows);
	}
	float Reach = LampReach;
	if (!bShadows)
	{
		FCollisionQueryParams Params(SCENE_QUERY_STAT(GuardLamp), false, this);
		const FVector From = ChestLamp->GetComponentLocation();
		TArray<double, TInlineAllocator<5>> Free;
		for (const double Side : { -14.0, -6.0, 0.0, 6.0, 14.0 })
		{
			const FVector To = From + FRotator(0.f, GetActorRotation().Yaw + ShownHead + Side, 0.f).Vector() * LampReach;
			FHitResult Hit;
			const bool bWall = GetWorld()->LineTraceSingleByChannel(Hit, From, To, ECC_Visibility, Params) && Hit.ImpactNormal.Z < GuardHuntLocal::WalkableZ && !Cast<APawn>(Hit.GetActor());
			Free.Add(bWall ? Hit.Distance + 90.0 : static_cast<double>(LampReach));
		}
		Free.Sort();
		Reach = FMath::Clamp(static_cast<float>(Free[1]), 120.f, LampReach); // one ray alone: a post, the light goes past it
	}
	Reach = FMath::Min(Reach, ChestLamp->AttenuationRadius + 220.f); // short at once, long again little by little
	if (FMath::Abs(ChestLamp->AttenuationRadius - Reach) > 30.f)
	{
		ChestLamp->SetAttenuationRadius(Reach);
	}
}
