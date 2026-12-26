#include "Sports/FootballScoreboard.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Props/SportsBall.h"
#include "Sports/GoalNetComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace FootballScoreboardLocal
{
	/** Faster than any kick (cm/s): a ball that went further was put somewhere else */
	constexpr double MaxBallSpeed = 4500.0;
	/** From the goal line to the spot of a penalty (cm) */
	constexpr double PenaltySpot = 620.0;

	UStaticMesh* FindMesh(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<UStaticMesh> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}

AFootballScoreboard::AFootballScoreboard()
{
	UStaticMesh* MarkMeshes[2] = { FootballScoreboardLocal::FindMesh(TEXT("/Game/Art/DormIsland/SM_Dorm_GoalMark_Red.SM_Dorm_GoalMark_Red")),
		FootballScoreboardLocal::FindMesh(TEXT("/Game/Art/DormIsland/SM_Dorm_GoalMark_Blue.SM_Dorm_GoalMark_Blue")) };
	for (int32 Side = 0; Side < 2; ++Side)
	{
		UStaticMeshComponent* Mark = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("GoalMark_%d"), Side));
		Mark->SetupAttachment(Board);
		Mark->SetStaticMesh(MarkMeshes[Side]);
		Mark->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Mark->SetCanEverAffectNavigation(false);
		Mark->SetUsingAbsoluteLocation(true);
		Mark->SetUsingAbsoluteRotation(true);
		Mark->SetUsingAbsoluteScale(true);
		Mark->SetCastShadow(false); // it lies on the paint of the goal
		Mark->SetVisibility(false);
		Marks.Add(Mark);

		UGoalNetComponent* Net = CreateDefaultSubobject<UGoalNetComponent>(*FString::Printf(TEXT("GoalNet_%d"), Side));
		Net->SetupAttachment(Board);
		Nets.Add(Net);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Where it stands

void AFootballScoreboard::SpawnForPitch(UWorld* World)
{
	if (World && World->GetNetMode() != NM_Client)
	{
		SpawnHere(World);
	}
}

AFootballScoreboard* AFootballScoreboard::SpawnForPitchPicture(const UObject* Context, int32 Red, int32 Blue)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	AFootballScoreboard* New = World && !World->IsGameWorld() ? SpawnHere(World) : nullptr;
	if (New)
	{
		New->Debug_Show(Red, Blue);
	}
	return New;
}

AFootballScoreboard* AFootballScoreboard::SpawnHere(UWorld* World)
{
	TArray<AActor*> Found;
	UGameplayStatics::GetAllActorsWithTag(World, RYFootballGoal::Tag, Found);
	FHitResult Pitch;
	const FVector Middle = Found.Num() == 2 ? (Found[0]->GetActorLocation() + Found[1]->GetActorLocation()) * 0.5 : FVector::ZeroVector;
	if (Found.Num() != 2 || !FindGround(World, Middle, Pitch) || !Pitch.GetComponent())
	{
		UE_LOG(LogTemp, Warning, TEXT("G-151: no scoreboard, %d goals on the map"), Found.Num());
		return nullptr;
	}
	const FVector Along = Pitch.GetComponent()->GetRightVector(); // SM_Dorm_PitchGround is long in y. Not from goal to goal: one of them stands a little off the middle
	FVector Side(Along.Y, -Along.X, 0.0);
	if (Side.X < 0.0)
	{
		Side = -Side; // first the side where the sun shines on the numbers; the other one is the wall's
	}
	return Cast<AFootballScoreboard>(SpawnBeside(World, StaticClass(), Pitch.GetComponent(), Along, Side));
}

void AFootballScoreboard::FindField()
{
	TArray<AActor*> Found;
	UGameplayStatics::GetAllActorsWithTag(this, RYFootballGoal::Tag, Found);
	if (Found.Num() != 2)
	{
		return;
	}
	// Red is on the left of who stands on the pitch and reads the board, as its number is
	const FTransform Here = GetActorTransform();
	Found.Sort([&Here](const AActor& A, const AActor& B) { return Here.InverseTransformPosition(A.GetActorLocation()).X < Here.InverseTransformPosition(B.GetActorLocation()).X; });
	for (int32 Side = 0; Side < 2; ++Side)
	{
		Goals[Side] = Found[Side];
		Marks[Side]->SetWorldTransform(Found[Side]->GetActorTransform());
		Marks[Side]->SetVisibility(true);
		Nets[Side]->Hang(Found[Side]->GetActorTransform());
		if (UPrimitiveComponent* Frame = Cast<UPrimitiveComponent>(Found[Side]->GetRootComponent()))
		{
			// One sees and reaches past the posts
			Frame->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
			Frame->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		}
	}
	CentreSpot = (Found[0]->GetActorLocation() + Found[1]->GetActorLocation()) * 0.5;
	FHitResult Ground;
	if (!FindGround(GetWorld(), CentreSpot, Ground, this))
	{
		return;
	}
	CentreSpot = Ground.ImpactPoint;
	const UStaticMeshComponent* Pitch = Cast<UStaticMeshComponent>(Ground.GetComponent());
	if (!Pitch || !Pitch->GetStaticMesh())
	{
		return;
	}
	const FVector Size = Pitch->GetStaticMesh()->GetBoundingBox().GetExtent();
	const FVector Along = Pitch->GetRightVector();
	FVector ToBoard(Along.Y, -Along.X, 0.0);
	ToBoard *= (ToBoard | (GetActorLocation() - CentreSpot)) < 0.0 ? -1.0 : 1.0;
	const FVector Middle = Pitch->Bounds.Origin;
	Field.At = FTransform(FRotationMatrix::MakeFromXZ(ToBoard, FVector::UpVector).ToQuat(), FVector(Middle.X, Middle.Y, CentreSpot.Z));
	Field.Half = FVector2D(Size.X - RYFootballGoal::SideLine, Size.Y - RYFootballGoal::GoalLine);
	Field.bKnown = true;
}

FVector AFootballScoreboard::GetCheerSpot(int32 Team) const
{
	const AActor* Goal = Goals[1 - (Team & 1)].Get(); // the goal it went into
	return Goal ? Goal->GetActorLocation() : Field.At.GetLocation();
}

// ---------------------------------------------------------------------------------------------------------------------
// What counts (server)

bool AFootballScoreboard::WentIn(int32 Side, const FVector& From, const FVector& To, double Radius) const
{
	using namespace RYFootballGoal;
	const AActor* Goal = Goals[Side].Get();
	if (!Goal)
	{
		return false;
	}
	// The whole ball is behind the line, and it came from the front. The way since the last frame counts, so a hard shot is not missed
	const FVector A = Goal->GetActorTransform().InverseTransformPosition(From);
	const FVector B = Goal->GetActorTransform().InverseTransformPosition(To);
	if (A.Y <= -Radius || B.Y > -Radius)
	{
		return false;
	}
	const FVector Over = FMath::Lerp(A, B, (A.Y + Radius) / (A.Y - B.Y));
	return FMath::Abs(Over.X) < PostX - PostRadius && Over.Z < BarZ - PostRadius && Over.Z > -50.0;
}

bool AFootballScoreboard::IsInGoal(const FVector& Where, double Radius) const
{
	using namespace RYFootballGoal;
	for (const TWeakObjectPtr<AActor>& Goal : Goals)
	{
		const FVector P = Goal.IsValid() ? Goal->GetActorTransform().InverseTransformPosition(Where) : FVector(0.0, MAX_flt, 0.0);
		if (P.Y < Radius && P.Y > -Back && FMath::Abs(P.X) < PostX && P.Z < BarZ)
		{
			return true;
		}
	}
	return false;
}

void AFootballScoreboard::WatchBall(ASportsBall* Ball, float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector Here = Ball->GetActorLocation();
	const bool bFree = Ball->GetHolder() == nullptr;
	const bool bWent = bFree && bLastKnown && FVector::DistSquared(Last, Here) < FMath::Square(FootballScoreboardLocal::MaxBallSpeed * DeltaSeconds + 60.0);
	const bool bMatch = IsRunning() && Match.Phase != ERYMatchPhase::Calling;
	if (!bFree || !IsInGoal(Here, Ball->BallRadius))
	{
		bInGoal = false;
	}
	if (!bFree || bMatch)
	{
		BackAt = 0.0; // who has fetched it kicks off where he likes
	}
	const bool bCounts = !bMatch || Match.Phase == ERYMatchPhase::Playing;
	for (int32 Side = 0; Side < 2 && bWent && bCounts && !bInGoal && BackAt <= 0.0; ++Side) // the play stands still until it is back
	{
		if (!WentIn(Side, Last, Here, Ball->BallRadius))
		{
			continue;
		}
		bInGoal = true;
		if (ACH_Prisoner* Thrower = Ball->GetLetGoBy())
		{
			Tell(Thrower, TEXT("Elle atılan gol sayılmaz!"));
			continue;
		}
		if (bMatch)
		{
			const int32 For = Core.Goal(Side); // the red goal is red's own: the point is blue's
			Scored(ERYMatchNews::Goal, For, Ball->GetLastBy(), 1, Core.IsAlone() ? INDEX_NONE : 1 - For);
			break;
		}
		CountFree(1 - Side, 1);
		BackAt = Now + ReturnSeconds;
		Multicast_News(ERYMatchNews::Goal, static_cast<int8>(1 - Side), nullptr, 1);
	}
	Last = Here;
	bLastKnown = bFree;

	if (BackAt > 0.0 && Now >= BackAt)
	{
		BackAt = 0.0;
		Ball->PutOnSpot(CentreSpot);
		bLastKnown = false;
		bInGoal = false;
	}
}

bool AFootballScoreboard::IsKeeperAt(int32 Team, const FVector& Where) const
{
	const AActor* Goal = Goals[Team & 1].Get();
	return Goal && FVector::DistSquared2D(Goal->GetActorLocation(), Where) < FMath::Square(GetRow().KeeperRange);
}

void AFootballScoreboard::JudgeOut(const FVector& Where, int32 LastTeam, int32& OutTeam, FVector& OutSpot) const
{
	const FVector P = Field.At.InverseTransformPosition(Where);
	const double Sx = P.X < 0.0 ? -1.0 : 1.0, Sy = P.Y < 0.0 ? -1.0 : 1.0;
	OutTeam = LastTeam == INDEX_NONE || Core.IsAlone() ? INDEX_NONE : 1 - LastTeam;
	FVector Spot(FMath::Clamp(P.X, 50.0 - Field.Half.X, Field.Half.X - 50.0), FMath::Clamp(P.Y, 50.0 - Field.Half.Y, Field.Half.Y - 50.0), 0.0);
	if (FMath::Abs(P.Y) > Field.Half.Y)
	{
		// Behind a goal line: a corner when its own team played it there, else a goal kick
		const FVector End = Field.At.TransformPosition(FVector(0.0, Sy * Field.Half.Y, 0.0));
		const int32 OfTeam = Goals[0].IsValid() && Goals[1].IsValid() && FVector::DistSquared2D(Goals[1]->GetActorLocation(), End) < FVector::DistSquared2D(Goals[0]->GetActorLocation(), End) ? 1 : 0;
		Spot = LastTeam == OfTeam ? FVector(Sx * (Field.Half.X - 50.0), Sy * (Field.Half.Y - 50.0), 0.0) : FVector(0.0, Sy * (Field.Half.Y - 330.0), 0.0);
	}
	OutSpot = Field.At.TransformPosition(Spot);
}

bool AFootballScoreboard::JudgeFoul(const FVector& Where, int32 AgainstTeam, FVector& OutSpot) const
{
	const AActor* Goal = Goals[AgainstTeam & 1].Get();
	if (Goal && IsKeeperAt(AgainstTeam, Where))
	{
		OutSpot = Goal->GetActorTransform().TransformPosition(FVector(0.0, FootballScoreboardLocal::PenaltySpot, 0.0));
		return true;
	}
	const FVector P = Field.At.InverseTransformPosition(Where);
	OutSpot = Field.At.TransformPosition(FVector(FMath::Clamp(P.X, 60.0 - Field.Half.X, Field.Half.X - 60.0), FMath::Clamp(P.Y, 60.0 - Field.Half.Y, Field.Half.Y - 60.0), 0.0));
	return false;
}
