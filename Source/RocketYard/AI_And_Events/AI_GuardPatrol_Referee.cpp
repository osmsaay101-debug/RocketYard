// G-179: the dorm's guard as the referee of a match (ASportsScoreboard): he comes, goes along the side line with the ball, whistles and shows cards.
// Meanwhile he searches nobody; whoever hits him is chased all the same, and he comes back afterwards.

#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DormBridgeGate.h"

#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Player/CH_Prisoner.h"
#include "Sports/SportsScoreboard.h"
#include "Sports/SportsProps.h"

namespace GuardRefereeLocal
{
	/** Further away than this he has been somewhere on the big island: he comes in through the bridge gate */
	constexpr double FarAway = 5500.0;
	/** Walks when his place is this far from him, runs from here on, stands still when he is this near (cm) */
	constexpr double WalkFrom = 210.0;
	constexpr double RunFrom = 480.0;
	constexpr double StandAt = 70.0;
}

void AAI_GuardPatrol::CallToReferee(ASportsScoreboard* Board)
{
	if (!HasAuthority() || !Board)
	{
		return;
	}
	RefereeOf = Board;
	bRefereeWalks = true;
	Sign = NextSign = EGuardAct::None;
	SignTimer = NextSignTimer = 0.f;
	StopFollowing(0.f);
	TrickTimer = 0.f;
	DirectedTravelTimer = 0.f;
	if (FriskTarget.IsValid())
	{
		EndFrisk(0.f);
	}
	if (bIsAlerted)
	{
		return; // he comes when he is done with that one
	}
	FVector Stand, Ball;
	Board->GetRefereePlace(Stand, Ball);
	const ADormBridgeGate* Gate = ADormBridgeGate::Find(GetWorld());
	if (Gate && (IsShutOff(Stand) || FVector::Dist2D(GetActorLocation(), Stand) > GuardRefereeLocal::FarAway))
	{
		Reappear(Gate->GetSpot(true));
	}
}

bool AAI_GuardPatrol::IsRefereeing(const ASportsScoreboard* Board) const
{
	return Board && RefereeOf == Board && !bIsAlerted && TripPhaseTimer <= 0.f && StandUpPhaseTimer <= 0.f && !bBlind;
}

void AAI_GuardPatrol::Signal(EGuardAct NewSign, float Seconds)
{
	if (Sign == EGuardAct::Whistle && SignTimer > 0.f && NewSign != EGuardAct::Whistle)
	{
		SignTimer = FMath::Min(SignTimer, 1.3f);
		NextSign = NewSign;
		NextSignTimer = Seconds;
		return;
	}
	Sign = NewSign;
	SignTimer = Seconds;
	NextSign = EGuardAct::None;
}

bool AAI_GuardPatrol::TickReferee(float DeltaSeconds)
{
	const ASportsScoreboard* Board = RefereeOf.Get();
	if (!Board || !Board->WantsReferee())
	{
		RefereeOf.Reset();
		Sign = NextSign = EGuardAct::None;
		return false;
	}
	FVector Stand, Ball;
	Board->GetRefereePlace(Stand, Ball);
	if (SignTimer > 0.f)
	{
		SignTimer -= DeltaSeconds;
		Act = Sign;
		FaceTowards(Ball, DeltaSeconds);
		if (SignTimer <= 0.f)
		{
			Sign = NextSign;
			SignTimer = Sign == EGuardAct::None ? 0.f : NextSignTimer;
			NextSign = EGuardAct::None;
		}
		return true;
	}
	const double Way = FVector::Dist2D(GetActorLocation(), Stand);
	bRefereeWalks = Way > (bRefereeWalks ? GuardRefereeLocal::StandAt : GuardRefereeLocal::WalkFrom);
	if (bRefereeWalks)
	{
		const float Speed = Way > GuardRefereeLocal::RunFrom ? ChaseMoveSpeed : PatrolMoveSpeed;
		if (Way > 1500.0)
		{
			WalkAround(Stand, Speed, GuardRefereeLocal::StandAt, DeltaSeconds); // round the dorm building
		}
		else
		{
			WalkTo(Stand, Speed, GuardRefereeLocal::StandAt, DeltaSeconds);
		}
		return true;
	}
	FaceTowards(Ball, DeltaSeconds);
	return true;
}

void AAI_GuardPatrol::ShowSign()
{
	const EGuardAct Now = Act >= EGuardAct::Whistle && Act <= EGuardAct::RedCard ? Act : EGuardAct::None;
	if (Now == SignShown || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	SignShown = Now;
	if (!SignMesh)
	{
		SignMesh = NewObject<UStaticMeshComponent>(this);
		SignMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		SignMesh->SetCanEverAffectNavigation(false);
		SignMesh->SetupAttachment(GetMesh(), TEXT("RightHand"));
		SignMesh->RegisterComponent();
	}
	SignMesh->SetVisibility(Now != EGuardAct::None);
	if (Now != EGuardAct::None)
	{
		const bool bWhistle = Now == EGuardAct::Whistle;
		SignMesh->SetStaticMesh(bWhistle ? WhistleMesh : CardMeshes[Now == EGuardAct::RedCard ? 1 : 0]);
		SignMesh->SetRelativeTransform(bWhistle ? RYSportsProps::Whistle : RYSportsProps::Card);
	}
}
