#include "Sports/BasketballScoreboard.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Props/SportsBall.h"
#include "Sports/HoopFlight.h"

bool ABasketballScoreboard::FindRing(const UWorld* World, const FVector& Near, FTransform& Out)
{
	const AActor* Best = nullptr;
	TArray<AActor*> Found;
	UGameplayStatics::GetAllActorsWithTag(World, RYBasketHoop::Tag, Found);
	for (const AActor* Hoop : Found)
	{
		if (!Best || FVector::DistSquared(Hoop->GetActorLocation(), Near) < FVector::DistSquared(Best->GetActorLocation(), Near))
		{
			Best = Hoop;
		}
	}
	if (!Best)
	{
		return false;
	}
	Out = FTransform(FRotator(0.0, Best->GetActorRotation().Yaw, 0.0), Best->GetActorLocation());
	return true;
}

void ABasketballScoreboard::SpawnForCourt(UWorld* World)
{
	if (World && World->GetNetMode() != NM_Client)
	{
		SpawnHere(World);
	}
}

ABasketballScoreboard* ABasketballScoreboard::SpawnForCourtPicture(const UObject* Context, int32 Red, int32 Blue)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	ABasketballScoreboard* New = World && !World->IsGameWorld() ? SpawnHere(World) : nullptr;
	if (New)
	{
		New->Debug_Show(Red, Blue);
	}
	return New;
}

ABasketballScoreboard* ABasketballScoreboard::SpawnHere(UWorld* World)
{
	FTransform Hoop;
	FHitResult Court;
	if (!FindRing(World, FVector::ZeroVector, Hoop) || !FindGround(World, Hoop.TransformPosition(FVector(300.0, 0.0, 0.0)), Court) || !Court.GetComponent())
	{
		UE_LOG(LogTemp, Warning, TEXT("G-179: no scoreboard, no basketball court on the map"));
		return nullptr;
	}
	const FVector Out = Hoop.GetUnitAxis(EAxis::X);
	FVector Side = Hoop.GetUnitAxis(EAxis::Y);
	if (Side.X > 0.0)
	{
		Side = -Side; // first the side of the yard; on the other one is the wall
	}
	return Cast<ABasketballScoreboard>(SpawnBeside(World, StaticClass(), Court.GetComponent(), Out, Side));
}

void ABasketballScoreboard::FindField()
{
	FHitResult Ground;
	if (!FindRing(GetWorld(), GetActorLocation(), Ring) || !FindGround(GetWorld(), Ring.TransformPosition(FVector(300.0, 0.0, 0.0)), Ground, this))
	{
		return;
	}
	const UStaticMeshComponent* Court = Cast<UStaticMeshComponent>(Ground.GetComponent());
	if (!Court || !Court->GetStaticMesh())
	{
		return;
	}
	const FVector Out = Ring.GetUnitAxis(EAxis::X);
	FVector ToBoard = Ring.GetUnitAxis(EAxis::Y);
	ToBoard *= (ToBoard | (GetActorLocation() - Ring.GetLocation())) < 0.0 ? -1.0 : 1.0;
	const FVector Half = Court->Bounds.BoxExtent, Middle = Court->Bounds.Origin;
	Field.At = FTransform(FRotationMatrix::MakeFromXZ(ToBoard, FVector::UpVector).ToQuat(), FVector(Middle.X, Middle.Y, Ground.ImpactPoint.Z));
	Field.Half = FVector2D(FMath::Abs(ToBoard.X) * Half.X + FMath::Abs(ToBoard.Y) * Half.Y, FMath::Abs(Out.X) * Half.X + FMath::Abs(Out.Y) * Half.Y) - RYBasketHoop::Line;
	Field.bKnown = true;
}

bool ABasketballScoreboard::IsBehindArc(const FVector& Where) const
{
	// The line goes straight back to the end of the court from beside the ring
	const FVector P = Ring.InverseTransformPosition(Where);
	const double From = P.X >= 0.0 ? P.Size2D() : FMath::Abs(P.Y);
	return From > GetRow().Arc;
}

FVector ABasketballScoreboard::GetStartSpot() const
{
	return Ring.TransformPosition(FVector(GetRow().Arc + StartBehindArc, 0.0, 0.0));
}

void ABasketballScoreboard::JudgeOut(const FVector& Where, int32 LastTeam, int32& OutTeam, FVector& OutSpot) const
{
	OutTeam = LastTeam == INDEX_NONE || Core.IsAlone() ? INDEX_NONE : 1 - LastTeam;
	OutSpot = GetStartSpot();
}

bool ABasketballScoreboard::JudgeFoul(const FVector& Where, int32 AgainstTeam, FVector& OutSpot) const
{
	OutSpot = GetStartSpot();
	return false;
}

int32 ABasketballScoreboard::FreeTeamOf(ACH_Prisoner* Who)
{
	for (int32 Team = 0; Team < 2; ++Team)
	{
		if (FreeScorer[Team] == Who)
		{
			return Team;
		}
	}
	for (int32 Team = 0; Team < 2; ++Team)
	{
		if (!FreeScorer[Team].IsValid())
		{
			FreeScorer[Team] = Who;
			return Team;
		}
	}
	return 0;
}

void ABasketballScoreboard::WatchBall(ASportsBall* Ball, float DeltaSeconds)
{
	using namespace RYBasketHoop;
	const FVector Here = Ball->GetActorLocation();
	ACH_Prisoner* Holder = Ball->GetHolder();
	const bool bMatch = IsRunning() && Match.Phase != ERYMatchPhase::Calling;
	const bool bPlays = Match.Phase == ERYMatchPhase::Playing;
	if (Holder)
	{
		bLastKnown = false;
		if (const int32 Team = TeamOf(Holder); bPlays && Team != INDEX_NONE)
		{
			Core.Holds(Team, IsBehindArc(Holder->GetActorLocation()));
			if (Match.bTakeOut == Core.bCleared)
			{
				Match.bTakeOut = !Core.bCleared;
				Changed();
			}
			if (GetRow().TravelRange > 0.f && Ball->GetCarriedWay() > GetRow().TravelRange && !AHoopFlight::Of(Holder)) // G-188
			{
				Whistle(false);
				Multicast_News(ERYMatchNews::Travel, static_cast<int8>(Team), Holder->GetPlayerState(), 0);
				StopPlay(GetRow().FoulStop * 0.6f, Core.IsAlone() ? INDEX_NONE : 1 - Team, GetStartSpot());
			}
		}
		return;
	}

	if (!bLastKnown && Ball->GetShot().By.IsValid())
	{
		Last = Ball->GetShot().At; // let go since the last frame, maybe right over the ring
		bLastKnown = true;
	}
	const FVector A = Ring.InverseTransformPosition(Last), B = Ring.InverseTransformPosition(Here);
	const bool bWasKnown = bLastKnown;
	Last = Here;
	bLastKnown = true;
	const double Now = GetWorld()->GetTimeSeconds();
	// Down through the ring since the last frame
	if (!bWasKnown || Now < NextBasket || A.Z <= RingZ || B.Z > RingZ || A.Z - B.Z > 2500.0 * DeltaSeconds + 60.0
		|| FMath::Lerp(A, B, (A.Z - RingZ) / (A.Z - B.Z)).Size2D() > RingRadius - 3.0)
	{
		return;
	}
	const ASportsBall::FShot& Shot = Ball->GetShot();
	ACH_Prisoner* Who = Shot.By.Get();
	if (!Who || (bMatch && !bPlays))
	{
		return;
	}
	NextBasket = Now + 0.6;
	const bool bBehind = IsBehindArc(Shot.From);
	const ERYMatchNews News = Shot.Kind == ERYShot::Dunk ? ERYMatchNews::Dunk : ERYMatchNews::Basket;
	if (!bMatch)
	{
		const int32 Team = FreeTeamOf(Who);
		const int32 Points = Shot.Kind == ERYShot::Throw && bBehind ? 3 : 2;
		CountFree(Team, Points);
		Multicast_News(News, static_cast<int8>(Team), Who->GetPlayerState(), static_cast<uint8>(Points));
		return;
	}
	const int32 Team = TeamOf(Who);
	if (Team == INDEX_NONE)
	{
		return;
	}
	int32 Points = 0;
	switch (Core.Basket(Team, Shot.Kind, bBehind, Points))
	{
	case FRYMatchCore::EBasket::Counts:
		Scored(News, Team, Who, Points, Core.IsAlone() ? INDEX_NONE : 1 - Team);
		break;
	case FRYMatchCore::EBasket::NotCleared:
		Whistle(false);
		Multicast_News(ERYMatchNews::NotCleared, static_cast<int8>(Team), Who->GetPlayerState(), 0);
		break;
	case FRYMatchCore::EBasket::NotAtRing:
		Multicast_News(ERYMatchNews::NotAtRing, static_cast<int8>(Team), Who->GetPlayerState(), 0);
		break;
	}
}
