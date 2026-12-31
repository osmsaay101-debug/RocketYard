// Rocket Yard — G-171: the guards' turns: come, look around, leave, take a break; and what keeps them busy meanwhile. Server only, but for
// the torch and the boots of the mine's guard at the end.

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/GuardPosts.h"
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

	const TCHAR* NameOf(FGuardTurn::EStep Step)
	{
		static const TCHAR* const Names[] = { TEXT("duty"), TEXT("going"), TEXT("looking"), TEXT("leaving"), TEXT("resting") };
		return Names[static_cast<int32>(Step)];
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
	return Post == EGuardPost::Mine || (GetPhase() == EDayPhase::Day && Post == EGuardPost::Road);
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

void AAI_GuardPatrol::SkipWorkPlaces()
{
	for (int32 n = 0; n < PatrolWaypoints.Num() && RYGuardWays::AreaAt(PatrolWaypoints[CurrentWaypointIndex]) != INDEX_NONE; ++n)
	{
		CurrentWaypointIndex = (CurrentWaypointIndex + 1) % PatrolWaypoints.Num();
	}
}

void AAI_GuardPatrol::LookRound()
{
	WaypointPauseTimer = FMath::FRandRange(4.f, 7.f);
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
	// The loudest one there
	const URYGuardDirectorSubsystem* Director = GetWorld()->GetSubsystem<URYGuardDirectorSubsystem>();
	ACH_Prisoner* Worst = nullptr;
	float Most = -1.f;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!IsFairGame(*It) || !IsInTurnPlace(It->GetActorLocation()))
		{
			continue;
		}
		const float Score = (Director ? 40.f * Director->GetNoiseAt(It->GetActorLocation()) : 0.f) + (*It == TurnFor.Get() ? 5.f : 0.f);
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
	const TArray<FVector> All = Stands;
	if (bStrolls)
	{
		// G-348: not back to where he has just stood, else he goes to and fro between two places
		Stood.Add(TurnStand);
		if (Stood.Num() > 3)
		{
			Stood.RemoveAt(0);
		}
		Stands.RemoveAll([this](const FVector& P) { return Stood.ContainsByPredicate([&P](const FVector& Was) { return FVector::Dist(P, Was) < 420.0; }); }); // he stops up to 120 cm short of each
	}
	else
	{
		Stood.Reset();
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
	const double Wanted = For ? Rules.PassDistance : 0.0;
	const FVector Here = GetActorLocation(), Aim = For ? For->GetActorLocation() : TurnPlace;
	int32 Next = RYGuardTurn::PickStand(Stands, Here, Aim, Others, Wanted, INDEX_NONE);
	if (bStrolls && For)
	{
		// ... nor past the one he watches: then he rather stays where he is
		const auto PassesHim = [&](const FVector& To) { return FMath::PointDistToSegment(FVector(Aim.X, Aim.Y, 0.0), FVector(Here.X, Here.Y, 0.0), FVector(To.X, To.Y, 0.0)) < 0.65 * Wanted; };
		if (FVector::Dist2D(Here, Aim) < 0.65 * Wanted)
		{
			Stands = All; // he has come up to him: away, wherever that is
			Next = RYGuardTurn::PickStand(Stands, Here, Aim, Others, Wanted, INDEX_NONE);
		}
		else if (Next != INDEX_NONE && PassesHim(Stands[Next]))
		{
			Next = INDEX_NONE;
		}
	}
	if (Next != INDEX_NONE)
	{
		TurnStand = Stands[Next];
	}
}

void AAI_GuardPatrol::PassTurn(float DeltaSeconds)
{
	using EStep = FGuardTurn::EStep;
	TrickPause = FMath::Max(0.f, TrickPause - DeltaSeconds);
	if (!HasTurns() || (Post != EGuardPost::Mine && GetActorLocation().Z < -100.f))
	{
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
	}

	if (Turn.Step == EStep::Going && !bDirectedByNoise && FVector::Dist2D(GetActorLocation(), TurnStand) < 220.0)
	{
		// Somebody may have come there since he chose the place: from the innocent he keeps his distance, so he walks on
		TurnFor = PickWorst();
		PickNextStand(false);
	}
	const FGuardRulesRow& Rules = FGuardRulesRow::Get();
	if (Turn.Step == EStep::Looking && !Beat.IsNone() && Turn.Left <= DeltaSeconds && IsAnotherOnBreak(this))
	{
		Turn.Begin(EStep::Duty, 0.f); // G-337: one break at a time; he goes on with his round
		return;
	}
	bool bThere = false;
	if (Turn.Step == EStep::Going)
	{
		bThere = FVector::Dist2D(GetActorLocation(), TurnStand) < (bDirectedByNoise && DirectedTravelTimer > 0.f ? 420.0 : 220.0);
	}
	else if (Turn.Step == EStep::Leaving)
	{
		bThere = FVector::Dist2D(GetActorLocation(), BreakSpot) < 130.0;
	}
	if (Turn.Advance(DeltaSeconds, bThere, Rules, FMath::FRand()))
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
		LookRound();
		if (const FGuardBeatRow* Row = RYGuardPosts::Find(Beat))
		{
			Turn.Left = static_cast<float>(FMath::FRandRange(Row->VisitSeconds.X, Row->VisitSeconds.Y));
		}
	}
	else if (Turn.Step == EStep::Leaving)
	{
		if (bDirectedByNoise)
		{
			DirectedTravelTimer = 0.f;
		}
		if (const FGuardBeatRow* Row = RYGuardPosts::Find(Beat))
		{
			BreakSpot = Row->Break; // G-337: he stays near what he looks after
			BreakLook = BreakSpot + (BreakSpot - TurnPlace).GetSafeNormal2D() * 1000.0;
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
	else if (Turn.Step == EStep::Resting)
	{
		if (const FGuardBeatRow* Row = RYGuardPosts::Find(Beat))
		{
			Turn.Left = static_cast<float>(FMath::FRandRange(Row->BreakSeconds.X, Row->BreakSeconds.Y));
		}
		if (FVector::Dist2D(GetActorLocation(), BreakSpot) > (Post == EGuardPost::Mine ? 250.0 : 600.0) && !IsWatched(BreakSpot))
		{
			Reappear(BreakSpot + FVector(0.0, 0.0, 95.0)); // something was in his way; he still has to be gone
		}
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
			ACH_Prisoner* Worst = PickWorst();
			if (Worst != TurnFor || !Worst || FVector::Dist2D(Worst->GetActorLocation(), TurnForAt) > 700.0) // else he would turn back and forth between two ways
			{
				TurnFor = Worst;
				PickNextStand(false);
				TurnForAt = Worst ? Worst->GetActorLocation() : FVector::ZeroVector;
			}
		}
		WalkFar(TurnStand, PatrolMoveSpeed * 1.15f, 120.f, DeltaSeconds);
		return true;

	case EStep::Looking:
		if (WalkFar(TurnStand, PatrolMoveSpeed, 120.f, DeltaSeconds) || NoProgressTimer > 5.f)
		{
			TurnFor = PickWorst();
			PickNextStand(true);
			NoProgressTimer = 0.f;
			LookRound();
		}
		return true;

	case EStep::Leaving:
		WalkFar(BreakSpot, PatrolMoveSpeed * 1.15f, 110.f, DeltaSeconds);
		return true;

	case EStep::Resting:
		if (NoProgressTimer < 5.f && FVector::Dist2D(GetActorLocation(), BreakSpot) > (Post == EGuardPost::Mine ? 150.0 : 250.0))
		{
			WalkFar(BreakSpot, PatrolMoveSpeed, 110.f, DeltaSeconds); // something had drawn him away
			return true;
		}
		if (Post == EGuardPost::Mine)
		{
			// G-359: he looks about in the hall, never into the tunnel; standing stock-still he seemed to be stuck
			const float Side = 40.f * FMath::Sin(Turn.Spent * 0.7f);
			FaceTowards(GetActorLocation() + (BreakLook - BreakSpot).RotateAngleAxis(Side, FVector::UpVector), DeltaSeconds);
			return true;
		}
		FaceTowards(BreakLook, DeltaSeconds); // his back to the work
		return true;

	default:
		return false; // his own round
	}
}

int32 AAI_GuardPatrol::NearestWithWay(TConstArrayView<FVector> Line, const FVector& Here) const
{
	TArray<int32> Near;
	for (int32 i = 0; i < Line.Num(); ++i)
	{
		if (FVector::DistSquared2D(Line[i], Here) < FMath::Square(900.0))
		{
			Near.Add(i);
		}
	}
	Near.Sort([&Line, &Here](int32 A, int32 B) { return FVector::DistSquared2D(Line[A], Here) < FVector::DistSquared2D(Line[B], Here); });
	for (const int32 i : Near)
	{
		if (CanWalkStraight(Here, Line[i]))
		{
			return i;
		}
	}
	return GuardTurnsLocal::NearestOf(Line, Here);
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
			// The tunnel winds: along his tour, there or back; in the hall round the elevator (G-359)
			TArray<FVector> Line = HallWay;
			Line.Append(PatrolWaypoints);
			if (Line.Num() > 0 && (FVector::Dist2D(Here, Goal) > 300.0 || !CanWalkStraight(Here, Goal)))
			{
				const int32 From = NearestWithWay(Line, Here);
				const int32 To = NearestWithWay(Line, Goal);
				for (int32 i = From; i != To; i += To > From ? 1 : -1)
				{
					Route.Add(Line[i]);
				}
				Route.Add(Line[To]);
			}
		}
		else if (Post == EGuardPost::Road && (FVector::Dist2D(Here, Goal) > GuardTurnsLocal::StraightWay || !CanWalkStraight(Here, Goal)))
		{
			// G-337: from the nearest place he can really get to: not the one behind the fence
			TArray<FVector> Near;
			for (const FVector& P : RYGuardWays::Places())
			{
				if (FVector::DistSquared2D(P, Here) < FMath::Square(1800.0) && FMath::Abs(P.Z + 90.0 - Here.Z) < 500.0)
				{
					Near.Add(P);
				}
			}
			Near.Sort([&Here, &Goal](const FVector& A, const FVector& B) { return FVector::Dist2D(A, Here) + 0.5 * FVector::Dist2D(A, Goal) < FVector::Dist2D(B, Here) + 0.5 * FVector::Dist2D(B, Goal); });
			FVector Start = Here;
			for (int32 i = 0; i < FMath::Min(8, Near.Num()); ++i)
			{
				if (CanWalkStraight(Here, Near[i] + FVector(0.0, 0.0, 92.0)))
				{
					Start = Near[i];
					break;
				}
			}
			RYGuardWays::FindWay(Start, Goal, Route);
		}
	}
	const auto IsNarrow = [this](const FVector& At) { return HallWay.Contains(At); }; // round the cage he cuts no corner
	while (RouteAt < Route.Num() && FVector::Dist2D(Here, Route[RouteAt]) < (IsNarrow(Route[RouteAt]) ? 60.0 : 140.0))
	{
		++RouteAt;
		Missed = 0;
	}
	if (RouteAt >= Route.Num())
	{
		return WalkTo(Goal, Speed, AcceptRadius, DeltaSeconds);
	}
	WalkTo(Route[RouteAt], Speed, IsNarrow(Route[RouteAt]) ? 40.f : 100.f, DeltaSeconds);
	if (NoProgressTimer > 6.f)
	{
		// Something stands there now: another way from where he is; if that does not help, on to the next place
		if (++Missed % 2 == 1)
		{
			RouteGoal = FVector::ZeroVector;
		}
		else
		{
			++RouteAt;
		}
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
	if (!HasAuthority() || bIsAlerted || bBlind || bInGate || FriskTarget.IsValid() || XRaySearch.IsValid() || PieceTarget.IsValid() || GetDownPhase() != 0 || TrickTimer > 0.f || TrickPause > 0.f)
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
	// He turns to it, and after a moment he walks there
	const bool bStays = TrickKind == EGuardTrick::Talk || TrickAge < 0.8f || NoProgressTimer > 2.f;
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
	LampReach = Rules.TorchReach;
	ChestLamp->SetAttenuationRadius(LampReach);
	ChestLamp->SetIntensity(7500.f);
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
		const FVector Ahead = FRotator(-9.f, GetActorRotation().Yaw + ShownHead, 0.f).Vector();
		TorchMesh->SetWorldLocationAndRotation(GetMesh()->GetSocketLocation(TEXT("LeftHand")) - Ahead * 9.0, FRotationMatrix::MakeFromZX(Ahead, FVector::UpVector).ToQuat());
	}
}
