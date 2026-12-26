// Rocket Yard — G-171: the guards' turns: come, look around, leave, take a break; and what keeps them busy meanwhile. Server only, but for
// the torch and the boots of the mine's guard at the end.

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/GuardWays.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Audio/COMP_Footsteps.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Sound/SoundAttenuation.h"

namespace GuardTurnsLocal
{
	constexpr double StraightWay = 700.0; // straight there, without looking for a way
	constexpr double MineReach = 2500.0; // a miner this near to the tour is his business

	const FVector BridgeCheck(3730.f, -14345.f, 490.f);
	// On the bridge, his back to the X-ray: its alarm (2400 cm) and a blown fuse still reach him there
	const FVector BridgeBreak(5500.f, -14400.f, 490.f);

	const TCHAR* NameOf(FGuardTurn::EStep Step)
	{
		static const TCHAR* const Names[] = { TEXT("duty"), TEXT("going"), TEXT("looking"), TEXT("leaving"), TEXT("resting") };
		return Names[static_cast<int32>(Step)];
	}

	float SuspicionOf(const ACH_Prisoner* Prisoner)
	{
		return Prisoner && Prisoner->GetStashComponent() ? Prisoner->GetStashComponent()->SuspicionLevel : 0.f;
	}

	int32 NearestOf(TConstArrayView<FVector> Places, const FVector& At)
	{
		int32 Best = INDEX_NONE;
		for (int32 i = 0; i < Places.Num(); ++i)
		{
			Best = Best == INDEX_NONE || FVector::DistSquared2D(Places[i], At) < FVector::DistSquared2D(Places[Best], At) ? i : Best;
		}
		return Best;
	}
}

// =====================================================================================================================
// Visits and breaks
// =====================================================================================================================

bool AAI_GuardPatrol::HasTurns() const
{
	// In the evening the check stays manned, and at night the director pulls them off whoever they harry (G-106)
	return Post == EGuardPost::Mine || (GetPhase() == EDayPhase::Day && (Post == EGuardPost::Road || Post == EGuardPost::Bridge));
}

void AAI_GuardPatrol::GiveMineTour(const TArray<FVector>& Way, const FVector& Spot, const FVector& LookAt)
{
	ConfigureAsMineGuard(Way);
	if (!HasAuthority())
	{
		return;
	}
	BreakSpot = Spot;
	BreakLook = LookAt;
	Turn.Begin(FGuardTurn::EStep::Duty, 0.f); // a new day begins with a tour
	TurnFor.Reset();
	Route.Reset();
	RouteGoal = FVector::ZeroVector;
	StopFollowing(0.f);
	bShowsEarly = true;
	OnRep_ShowsEarly();
}

float AAI_GuardPatrol::PatienceTo(const FVector& Where) const
{
	return 20.f + 1.8f * static_cast<float>(FVector::Dist2D(GetActorLocation(), Where)) / FMath::Max(1.f, PatrolMoveSpeed); // no way is quite straight
}

void AAI_GuardPatrol::StartVisit(const FVector& Where, double Radius)
{
	TurnPlace = Where;
	TurnRadius = Radius;
	TurnFor = PickWorst();
	TurnStand = Where;
	PickNextStand(false);
	NextStandAt = 3.f;
	NoProgressTimer = 0.f;
	Turn.Begin(FGuardTurn::EStep::Going, PatienceTo(TurnStand));
}

void AAI_GuardPatrol::VisitNoise(const FVector& Where)
{
	if (!HasTurns() || (Turn.Step == FGuardTurn::EStep::Looking && IsInTurnPlace(Where)))
	{
		return; // he is here already: a noise does not make him stay longer
	}
	TurnPlace = Where;
	TurnRadius = 2000.0;
	TurnFor = PickWorst();
	TurnStand = Where;
	NextStandAt = 1000.f;
	Turn.Begin(FGuardTurn::EStep::Going, PatienceTo(Where));
}

void AAI_GuardPatrol::StartShadow()
{
	ACH_Prisoner* For = TurnFor.Get();
	if (For && !FollowTarget.IsValid() && FGuardRulesRow::Get().GetBand(GuardTurnsLocal::SuspicionOf(For)) == EGuardBand::High && CanFollow(For))
	{
		FollowTarget = For;
		FollowTimer = 0.f;
		FollowStuckTimer = 0.f;
		NoProgressTimer = 0.f;
		bShadowing = true;
		WatchTarget.Reset();
		Tell(For, TEXT("Gardiyan seni yakından izliyor. Biraz sabret, gidecek."), ENotifySeverity::Warning);
	}
}

void AAI_GuardPatrol::SkipWorkPlaces()
{
	for (int32 n = 0; n < PatrolWaypoints.Num() && RYGuardWays::AreaAt(PatrolWaypoints[CurrentWaypointIndex]) != INDEX_NONE; ++n)
	{
		CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
	}
}

void AAI_GuardPatrol::LookRound()
{
	WaypointPauseTimer = FMath::FRandRange(2.f, 4.f);
	PauseLookBaseYaw = ((TurnFor.IsValid() ? TurnFor->GetActorLocation() : TurnPlace) - GetActorLocation()).Rotation().Yaw;
	PauseLookElapsed = 0.f;
}

bool AAI_GuardPatrol::IsInTurnPlace(const FVector& Where) const
{
	if (Post == EGuardPost::Mine)
	{
		const int32 i = GuardTurnsLocal::NearestOf(PatrolWaypoints, Where);
		return i != INDEX_NONE && FMath::Abs(PatrolWaypoints[i].Z - Where.Z) < 500.0 && FVector::Dist2D(PatrolWaypoints[i], Where) < GuardTurnsLocal::MineReach;
	}
	return FMath::Abs(TurnPlace.Z - Where.Z) < 500.0 && FVector::Dist2D(TurnPlace, Where) < TurnRadius; // the mine is 8 m below its entrance
}

ACH_Prisoner* AAI_GuardPatrol::PickWorst() const
{
	// The most suspicious one there; among the innocent whoever is the loudest
	const URYGuardDirectorSubsystem* Director = GetWorld()->GetSubsystem<URYGuardDirectorSubsystem>();
	ACH_Prisoner* Worst = nullptr;
	float Most = -1.f;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!IsFairGame(*It) || !IsInTurnPlace(It->GetActorLocation()))
		{
			continue;
		}
		const float Score = GuardTurnsLocal::SuspicionOf(*It) + (Director ? 40.f * Director->GetNoiseAt(It->GetActorLocation()) : 0.f) + (*It == TurnFor.Get() ? 5.f : 0.f);
		if (Score > Most)
		{
			Most = Score;
			Worst = *It;
		}
	}
	return Worst;
}

void AAI_GuardPatrol::PickNextStand(bool bStrolls)
{
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	TArray<FVector> Stands;
	if (Post == EGuardPost::Road)
	{
		for (const FVector& P : RYGuardWays::Places())
		{
			if (FVector::Dist2D(P, TurnPlace) < TurnRadius)
			{
				Stands.Add(P);
			}
		}
	}
	else
	{
		for (const FVector& P : PatrolWaypoints)
		{
			if (Post == EGuardPost::Mine || FVector::Dist2D(P, TurnPlace) < TurnRadius)
			{
				Stands.Add(P);
			}
		}
	}
	const ACH_Prisoner* For = TurnFor.Get();
	TArray<FVector> Others;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (*It != For && IsFairGame(*It) && IsInTurnPlace(It->GetActorLocation()))
		{
			Others.Add(It->GetActorLocation());
		}
	}
	const EGuardBand Band = Rules.GetBand(GuardTurnsLocal::SuspicionOf(For));
	const double Wanted = !For || Post == EGuardPost::Bridge ? 0.0 : (Band >= EGuardBand::High ? 400.0 : Rules.GetVisitDistance(Band));
	const int32 Now = bStrolls ? GuardTurnsLocal::NearestOf(Stands, TurnStand) : INDEX_NONE;
	const int32 Next = RYGuardTurn::PickStand(Stands, GetActorLocation(), For && Post != EGuardPost::Bridge ? For->GetActorLocation() : TurnPlace, Others, Wanted, Now);
	if (Next != INDEX_NONE)
	{
		TurnStand = Stands[Next];
	}
}

void AAI_GuardPatrol::LeaveNow()
{
	if (HasTurns())
	{
		TurnPlace = GetActorLocation();
		TurnRadius = FMath::Max(TurnRadius, 2000.0);
		Turn.Begin(FGuardTurn::EStep::Leaving, 60.f);
		OnTurnStep();
	}
}

void AAI_GuardPatrol::PassTurn(float DeltaSeconds)
{
	using EStep = FGuardTurn::EStep;
	TrickPause = FMath::Max(0.f, TrickPause - DeltaSeconds);
	const bool bFollows = FollowTarget.IsValid() && !bShadowing; // G-143: at 100 he does not leave
	if (!HasTurns() || bFollows || (Post != EGuardPost::Mine && GetActorLocation().Z < -100.f))
	{
		if (bShadowing)
		{
			StopFollowing(0.f);
		}
		Turn.Begin(EStep::Duty, 0.f);
		return;
	}
	if (bIsAlerted || FriskTarget.IsValid() || TrickTimer > 0.f || (DirectedTravelTimer > 0.f && !bDirectedByNoise))
	{
		if (Turn.Step == EStep::Looking) // the visit goes on meanwhile; he leaves once he is done with this
		{
			Turn.Spent += DeltaSeconds;
			Turn.Left -= DeltaSeconds;
		}
		return;
	}
	if (Turn.Step == EStep::Duty && DirectedTravelTimer <= 0.f)
	{
		if (Post == EGuardPost::Mine && PatrolWaypoints.Num() > 0)
		{
			StartVisit(PatrolWaypoints[FMath::RandRange(PatrolWaypoints.Num() / 3, PatrolWaypoints.Num() - 1)], GuardTurnsLocal::MineReach);
		}
		else if (Post == EGuardPost::Bridge)
		{
			StartVisit(GuardTurnsLocal::BridgeCheck, 1300.0);
		}
	}

	if (Turn.Step == EStep::Going && !bDirectedByNoise && FVector::Dist2D(GetActorLocation(), TurnStand) < 220.0)
	{
		// Somebody may have come there since he chose the place: from the innocent he keeps his distance, so he walks on
		TurnFor = PickWorst();
		PickNextStand(false);
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	const ACH_Prisoner* For = TurnFor.Get();
	const EGuardBand Band = Rules.GetBand(GuardTurnsLocal::SuspicionOf(For));
	bool bThere = false;
	if (Turn.Step == EStep::Going)
	{
		bThere = FVector::Dist2D(GetActorLocation(), TurnStand) < (bDirectedByNoise && DirectedTravelTimer > 0.f ? 420.0 : 220.0)
			|| (For && Band >= EGuardBand::High && FVector::Dist2D(GetActorLocation(), For->GetActorLocation()) < 1000.0 && CanFollow(For));
	}
	else if (Turn.Step == EStep::Leaving)
	{
		bThere = FVector::Dist2D(GetActorLocation(), BreakSpot) < 130.0;
	}
	if (Turn.Advance(DeltaSeconds, bThere, Band, Rules, FMath::FRand()))
	{
		OnTurnStep();
	}
}

void AAI_GuardPatrol::OnTurnStep()
{
	using EStep = FGuardTurn::EStep;
	UE_LOG(LogTemp, Log, TEXT("[G-171] %s: %s, at %s; what he did before took %.1f s"), *GetName(), GuardTurnsLocal::NameOf(Turn.Step), *GetActorLocation().ToCompactString(), Turn.LastSpent);
	WaypointPauseTimer = 0.f;
	NoProgressTimer = 0.f;
	Route.Reset();
	RouteGoal = FVector::ZeroVector;
	if (Turn.Step == EStep::Looking)
	{
		if (bDirectedByNoise)
		{
			PickNextStand(false); // once he has had a look at where it came from he keeps his distance, like on any visit
		}
		StartShadow();
		LookRound();
	}
	else if (Turn.Step == EStep::Leaving)
	{
		if (bShadowing)
		{
			StopFollowing(0.f);
		}
		WatchTarget.Reset();
		if (bDirectedByNoise)
		{
			DirectedTravelTimer = 0.f;
		}
		if (Post == EGuardPost::Bridge)
		{
			BreakSpot = GuardTurnsLocal::BridgeBreak;
			BreakLook = GuardTurnsLocal::BridgeBreak + FVector(1000.f, 0.f, 0.f);
		}
		else if (Post == EGuardPost::Road)
		{
			TArray<FVector> Spots, People;
			for (const int32 i : RYGuardWays::Breaks())
			{
				Spots.Add(RYGuardWays::Places()[i]);
			}
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				if (!It->IsAdminSpectating() && FMath::Abs(It->GetActorLocation().Z - GetActorLocation().Z) < 500.0)
				{
					People.Add(It->GetActorLocation());
				}
			}
			const int32 Best = RYGuardTurn::PickRest(Spots, TurnPlace, People, FGuardRulesRow::Get().BreakAway);
			BreakSpot = Best != INDEX_NONE ? Spots[Best] : HomeLocation;
			BreakLook = BreakSpot + (BreakSpot - TurnPlace).GetSafeNormal2D() * 1000.0;
		}
		Turn.Left = PatienceTo(BreakSpot);
	}
	else if (Turn.Step == EStep::Resting && FVector::Dist2D(GetActorLocation(), BreakSpot) > 600.0 && !IsWatched(BreakSpot))
	{
		Reappear(BreakSpot + FVector(0.0, 0.0, 95.0)); // something was in his way; he still has to be gone
	}
}

bool AAI_GuardPatrol::TickTurn(float DeltaSeconds)
{
	using EStep = FGuardTurn::EStep;
	switch (Turn.Step)
	{
	case EStep::Going:
		if (Turn.Spent > NextStandAt)
		{
			NextStandAt = Turn.Spent + 3.f; // whoever he came for walks about too
			TurnFor = PickWorst();
			PickNextStand(false);
		}
		WalkFar(TurnStand, PatrolMoveSpeed * 1.15f, 120.f, DeltaSeconds);
		return true;

	case EStep::Looking:
		if (WalkFar(TurnStand, PatrolMoveSpeed, 120.f, DeltaSeconds) || NoProgressTimer > 5.f)
		{
			TurnFor = PickWorst();
			StartShadow();
			PickNextStand(true);
			NoProgressTimer = 0.f;
			LookRound();
		}
		return true;

	case EStep::Leaving:
		WalkFar(BreakSpot, PatrolMoveSpeed * 1.15f, 110.f, DeltaSeconds);
		return true;

	case EStep::Resting:
		if (NoProgressTimer < 5.f && FVector::Dist2D(GetActorLocation(), BreakSpot) > 250.0)
		{
			WalkFar(BreakSpot, PatrolMoveSpeed, 110.f, DeltaSeconds); // something had drawn him away
			return true;
		}
		FaceTowards(BreakLook, DeltaSeconds); // his back to the work
		return true;

	default:
		return false; // his own round
	}
}

bool AAI_GuardPatrol::WalkFar(const FVector& Goal, float Speed, float AcceptRadius, float DeltaSeconds)
{
	if (Post == EGuardPost::Dorm)
	{
		return WalkAround(Goal, Speed, AcceptRadius, DeltaSeconds);
	}
	const FVector Here = GetActorLocation();
	if (FVector::DistSquared2D(Goal, RouteGoal) > FMath::Square(150.0))
	{
		RouteGoal = Goal;
		RouteAt = 0;
		Route.Reset();
		if (Post == EGuardPost::Mine)
		{
			// The tunnel winds: along his tour, there or back
			const int32 From = GuardTurnsLocal::NearestOf(PatrolWaypoints, Here);
			const int32 To = GuardTurnsLocal::NearestOf(PatrolWaypoints, Goal);
			if (From != INDEX_NONE && FVector::Dist2D(Here, Goal) > 300.0)
			{
				for (int32 i = From; i != To; i += To > From ? 1 : -1)
				{
					Route.Add(PatrolWaypoints[i]);
				}
				Route.Add(PatrolWaypoints[To]);
			}
		}
		else if (Post == EGuardPost::Road && FVector::Dist2D(Here, Goal) > GuardTurnsLocal::StraightWay) // the bridge is straight
		{
			RYGuardWays::FindWay(Here, Goal, Route);
		}
	}
	while (RouteAt < Route.Num() && FVector::Dist2D(Here, Route[RouteAt]) < 140.0)
	{
		++RouteAt;
	}
	if (RouteAt >= Route.Num())
	{
		return WalkTo(Goal, Speed, AcceptRadius, DeltaSeconds);
	}
	WalkTo(Route[RouteAt], Speed, 100.f, DeltaSeconds);
	if (NoProgressTimer > 6.f)
	{
		++RouteAt; // something stands there now: on to the next one
		NoProgressTimer = 0.f;
	}
	return FVector::Dist2D(Here, Goal) <= AcceptRadius;
}

bool AAI_GuardPatrol::IsWindowOpen(const UWorld* World, const FVector& Where)
{
	for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
	{
		if (It->Turn.IsAway() && It->IsInTurnPlace(Where))
		{
			return true;
		}
	}
	return false;
}

float AAI_GuardPatrol::GetHearing() const
{
	if (TrickTimer > 0.f)
	{
		return 0.f;
	}
	return Turn.Step == FGuardTurn::EStep::Resting ? FGuardRulesRow::Get().BreakHearing : URYGuardDirectorSubsystem::ContrabandHearRadius;
}

// =====================================================================================================================
// Tricks: a friend keeps him busy
// =====================================================================================================================

bool AAI_GuardPatrol::FallForTrick(EGuardTrick Kind, ACH_Prisoner* Who, const FVector& Where)
{
	if (!HasAuthority() || bIsAlerted || bBlind || bInGate || FriskTarget.IsValid() || GetDownPhase() != 0 || TrickTimer > 0.f || TrickPause > 0.f)
	{
		return false;
	}
	if (Kind != EGuardTrick::Talk && GetPhase() == EDayPhase::EveningBridgeCheck && (Post == EGuardPost::Bridge || Post == EGuardPost::Dorm))
	{
		return false; // the evening check stays manned
	}
	const float Seconds = Tricks.Take(Kind, GetWorld()->GetTimeSeconds(), FGuardRulesRow::Get(), FMath::FRand());
	if (Seconds <= 0.f)
	{
		if (Kind == EGuardTrick::Throw)
		{
			Tell(Who, TEXT("Gardiyan bu numarayı artık yutmuyor."), ENotifySeverity::Warning);
		}
		return false;
	}
	TrickKind = Kind;
	TrickTimer = Seconds;
	TrickAge = 0.f;
	TrickSpot = Where;
	TrickWho = Who;
	WatchTarget.Reset();
	NoProgressTimer = 0.f;
	if (bDirectedByNoise)
	{
		DirectedTravelTimer = 0.f;
	}
	if (Post == EGuardPost::Mine && PatrolWaypoints.Num() > 0)
	{
		TrickStand = PatrolWaypoints[GuardTurnsLocal::NearestOf(PatrolWaypoints, Where)]; // not into the side tunnels, he would not find back
	}
	else
	{
		TrickStand = Where;
	}
	if (Kind == EGuardTrick::Throw)
	{
		Tell(Who, TEXT("Gardiyan sese döndü!"), ENotifySeverity::Success);
	}
	UE_LOG(LogTemp, Log, TEXT("[G-171] %s: kept busy for %.1f s (%s)"), *GetName(), Seconds, Kind == EGuardTrick::Talk ? TEXT("talk") : (Kind == EGuardTrick::Throw ? TEXT("throw") : TEXT("run")));
	return true;
}

int32 AAI_GuardPatrol::CallToTrick(UWorld* World, EGuardTrick Kind, ACH_Prisoner* Who, const FVector& Where)
{
	int32 Num = 0;
	if (World && World->GetNetMode() != NM_Client)
	{
		const float Range = FGuardRulesRow::Get().TrickRange;
		for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
		{
			const FVector Off = It->GetActorLocation() - Where;
			Num += Off.Size() < Range && FMath::Abs(Off.Z) < 500.0 && !It->IsShutOff(Where) && It->FallForTrick(Kind, Who, Where) ? 1 : 0;
		}
	}
	return Num;
}

bool AAI_GuardPatrol::TickTrick(float DeltaSeconds)
{
	if (TrickTimer <= 0.f)
	{
		return false;
	}
	TrickTimer -= DeltaSeconds;
	TrickAge += DeltaSeconds;
	FVector LookTo = TrickSpot;
	if (TrickKind == EGuardTrick::Talk)
	{
		const ACH_Prisoner* Talker = TrickWho.Get();
		if (!Talker || Talker->IsTased() || FVector::Dist(Talker->GetActorLocation(), GetActorLocation()) > FGuardRulesRow::Get().TalkRange)
		{
			TrickTimer = 0.f; // left standing
		}
		LookTo = Talker ? Talker->GetActorLocation() : GetActorLocation() + GetActorForwardVector() * 100.0;
	}
	if (TrickTimer <= 0.f)
	{
		TrickTimer = 0.f;
		TrickPause = 4.f; // he has a look round before anything else catches his ear
		NoProgressTimer = 0.f;
		RouteGoal = FVector::ZeroVector; // he stands somewhere else now
		return false;
	}
	// He turns to it, and after a moment he walks there. From the side of somebody at 100 he only turns his head (G-143)
	const bool bStays = TrickKind == EGuardTrick::Talk || (FollowTarget.IsValid() && !bShadowing) || TrickAge < 0.8f || NoProgressTimer > 2.f;
	if (bStays || FVector::Dist2D(GetActorLocation(), TrickStand) < 230.0)
	{
		Act = TrickKind == EGuardTrick::Talk ? EGuardAct::None : EGuardAct::Watch;
		FaceTowards(LookTo, DeltaSeconds);
	}
	else
	{
		WalkTo(TrickStand, PatrolMoveSpeed, 220.f, DeltaSeconds);
	}
	return true;
}

// =====================================================================================================================
// The mine's guard is noticed early (every machine)
// =====================================================================================================================

void AAI_GuardPatrol::OnRep_ShowsEarly()
{
	if (!bShowsEarly || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	ChestLamp->SetAttenuationRadius(Rules.TorchReach);
	ChestLamp->SetIntensity(16000.f);
	ChestLamp->SetVisibility(true);
	if (FootstepsComponent && !FootstepsComponent->StepAttenuation)
	{
		USoundAttenuation* Reach = NewObject<USoundAttenuation>(FootstepsComponent);
		Reach->Attenuation.bAttenuate = true;
		Reach->Attenuation.bSpatialize = true;
		Reach->Attenuation.AttenuationShapeExtents = FVector(500.f);
		Reach->Attenuation.FalloffDistance = FMath::Max(500.f, Rules.StepReach - 500.f);
		FootstepsComponent->StepAttenuation = Reach;
		FootstepsComponent->StepVolume = Rules.StepVolume;
		FootstepsComponent->StepPitch = 0.86f; // heavy boots
	}
	if (TorchMesh)
	{
		return;
	}
	const auto Part = [this](const TCHAR* Path, USceneComponent* To)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetCastShadow(false);
		C->SetupAttachment(To);
		C->RegisterComponent();
		return C;
	};
	TorchMesh = Part(TEXT("/Game/Art/Tools/SM_Tool_Flashlight.SM_Tool_Flashlight"), GetCapsuleComponent());
	// What is seen of it from the far end of a dark tunnel
	UStaticMeshComponent* Lens = Part(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"), TorchMesh);
	Lens->SetRelativeLocationAndRotation(FVector(0.f, 0.f, 34.6f), FRotator::ZeroRotator);
	Lens->SetRelativeScale3D(FVector(0.085f, 0.085f, 0.006f));
	Lens->SetMaterial(0, LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/Art/Lighting/M_NightGuide_Glow.M_NightGuide_Glow")));
}

void AAI_GuardPatrol::HoldTorch()
{
	if (!TorchMesh)
	{
		return;
	}
	// His steps come from the animation. It has to go on where nobody looks, or he comes round the corner without a sound; but only while
	// somebody on this machine is near enough to hear them
	const APlayerController* Local = GetWorld()->GetFirstPlayerController();
	const AActor* Ear = Local ? Local->GetViewTarget() : nullptr;
	const bool bHeard = Ear && FVector::DistSquared(Ear->GetActorLocation(), GetActorLocation()) < FMath::Square(FGuardRulesRow::Get().StepReach + 300.f);
	GetMesh()->VisibilityBasedAnimTickOption = bHeard ? EVisibilityBasedAnimTickOption::AlwaysTickPose : EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
	if (GetMesh()->WasRecentlyRendered(0.3f))
	{
		// In his left fist, and wherever that swings it points ahead
		const FVector Ahead = FRotator(-9.f, GetActorRotation().Yaw, 0.f).Vector();
		TorchMesh->SetWorldLocationAndRotation(GetMesh()->GetSocketLocation(TEXT("LeftHand")) - Ahead * 9.0, FRotationMatrix::MakeFromZX(Ahead, FVector::UpVector).ToQuat());
	}
}
