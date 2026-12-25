#include "Props/FootballScoreboard.h"

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Props/SportsBall.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

namespace FootballScoreboardLocal
{
	/** As build_scoreboard_g151.py has them (cm): the rods the cards hang on, from the middle of the board's foot, and a card beside the middle of its window */
	constexpr double RodY = 6.6;
	constexpr double RodZ = 237.0;
	constexpr double WindowX = 62.0;
	constexpr double CardX = 21.2;
	/** How far a card goes up (degrees), and how fast it comes to rest (1/s) */
	constexpr float CardUp = 100.f;
	constexpr float CardCalm = 4.f;
	constexpr float CardRest = 1.4f;

	constexpr uint8 MaxScore = 99;
	/** Faster than any kick (cm/s): a ball that went further was put somewhere else */
	constexpr double MaxBallSpeed = 4000.0;
	/** The board with its struts, what has to be free for it: middle and half size, in its own space */
	const FVector RoomMiddle(0.0, -30.0, 150.0);
	const FVector RoomHalf(165.0, 52.0, 120.0);

	template <typename T>
	T* FindAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}

	bool FindGround(const UWorld* World, const FVector& At, FHitResult& Out, const AActor* Ignored = nullptr)
	{
		return World->LineTraceSingleByObjectType(Out, At + FVector(0.0, 0.0, 150.0), At - FVector(0.0, 0.0, 300.0),
			FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(ScoreboardGround), false, Ignored));
	}
}

AFootballScoreboard::AFootballScoreboard()
{
	using namespace FootballScoreboardLocal;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // the ball has made its step
	bReplicates = true;
	bAlwaysRelevant = true; // the bands on the goals are drawn by it
	SetNetUpdateFrequency(5.f);

	Board = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Board"));
	Board->SetStaticMesh(FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_Scoreboard.SM_Dorm_Scoreboard")));
	Board->SetCollisionProfileName(TEXT("BlockAll"));
	SetRootComponent(Board);

	UStaticMesh* CardMeshes[2] = { FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_ScoreCard_Red.SM_Dorm_ScoreCard_Red")),
		FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_ScoreCard_Blue.SM_Dorm_ScoreCard_Blue")) };
	UStaticMesh* MarkMeshes[2] = { FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_GoalMark_Red.SM_Dorm_GoalMark_Red")),
		FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_GoalMark_Blue.SM_Dorm_GoalMark_Blue")) };
	auto Add = [this](const FString& Name, UStaticMesh* Mesh)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(Board);
		C->SetStaticMesh(Mesh);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		return C;
	};
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* Card = Add(FString::Printf(TEXT("Card_%d"), i), CardMeshes[i / 2]);
		Card->SetRelativeLocation(FVector((i / 2 ? WindowX : -WindowX) + (i % 2 ? CardX : -CardX), RodY, RodZ));
		Cards.Add(Card);
	}
	for (int32 Side = 0; Side < 2; ++Side)
	{
		UStaticMeshComponent* Mark = Add(FString::Printf(TEXT("GoalMark_%d"), Side), MarkMeshes[Side]);
		Mark->SetUsingAbsoluteLocation(true);
		Mark->SetUsingAbsoluteRotation(true);
		Mark->SetUsingAbsoluteScale(true);
		Mark->SetCastShadow(false); // it lies on the paint of the goal
		Mark->SetVisibility(false);
		Marks.Add(Mark);
	}

	GoalSound = FindAsset<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Cheer.SFX_Club_Cheer"));
	CardSound = FindAsset<USoundBase>(TEXT("/Game/Audio/Gym/SFX_Gym_Clank_02.SFX_Gym_Clank_02"));
	GoalAttenuation = FindAsset<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_LoudEvents.ATT_LoudEvents"));
	CardAttenuation = FindAsset<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
}

void AFootballScoreboard::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AFootballScoreboard, Score);
}

void AFootballScoreboard::BeginPlay()
{
	Super::BeginPlay();
	FindGoals();
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		ShowDigit(i, WantedDigit(i)); // who joins later finds the score as it hangs there
	}
	SetActorTickEnabled(HasAuthority());
}

// ---------------------------------------------------------------------------------------------------------------------
// Where it stands

void AFootballScoreboard::SpawnForPitch(UWorld* World)
{
	if (World && World->GetNetMode() != NM_Client)
	{
		SpawnBeside(World);
	}
}

AFootballScoreboard* AFootballScoreboard::SpawnForPitchPicture(const UObject* Context, int32 Red, int32 Blue)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	AFootballScoreboard* Board = World && !World->IsGameWorld() ? SpawnBeside(World) : nullptr;
	if (Board)
	{
		Board->Score[0] = static_cast<uint8>(FMath::Clamp(Red, 0, FootballScoreboardLocal::MaxScore));
		Board->Score[1] = static_cast<uint8>(FMath::Clamp(Blue, 0, FootballScoreboardLocal::MaxScore));
		Board->FindGoals();
		for (int32 i = 0; i < Board->Cards.Num(); ++i)
		{
			Board->ShowDigit(i, Board->WantedDigit(i));
		}
	}
	return Board;
}

AFootballScoreboard* AFootballScoreboard::SpawnBeside(UWorld* World)
{
	using namespace FootballScoreboardLocal;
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
	const float FromPitch = GetDefault<AFootballScoreboard>()->FromPitch;
	const FBoxSphereBounds Bounds = Pitch.GetComponent()->Bounds;

	// In the middle of a long side, else as near to it as there is room
	FTransform Best;
	bool bFree = false;
	for (const double Way : { 1.0, -1.0 })
	{
		const FVector Out = Side * Way;
		const double Half = FMath::Abs(Out.X) * Bounds.BoxExtent.X + FMath::Abs(Out.Y) * Bounds.BoxExtent.Y;
		const FQuat Turn = FRotationMatrix::MakeFromYZ(-Out, FVector::UpVector).ToQuat(); // its front is +Y
		for (const double Shift : { 0.0, 150.0, -150.0, 300.0, -300.0, 450.0, -450.0 })
		{
			FVector At = FVector(Bounds.Origin.X, Bounds.Origin.Y, Middle.Z) + Out * (Half + FromPitch) + Along * Shift;
			FHitResult Ground;
			if (!FindGround(World, At, Ground))
			{
				continue;
			}
			At.Z = Ground.ImpactPoint.Z;
			const FTransform Here(Turn, At);
			const bool bRoom = !World->OverlapBlockingTestByChannel(Here.TransformPosition(RoomMiddle), Turn, ECC_Pawn, FCollisionShape::MakeBox(RoomHalf));
			if (bRoom || Best.GetLocation().IsZero())
			{
				Best = Here;
				bFree = bRoom;
			}
			if (bFree)
			{
				break;
			}
		}
		if (bFree)
		{
			break;
		}
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AFootballScoreboard* Board = World->SpawnActor<AFootballScoreboard>(StaticClass(), Best, Params);
	UE_LOG(LogTemp, Log, TEXT("G-151: scoreboard at %s, yaw %.0f, %s"), *Best.GetLocation().ToCompactString(), Best.Rotator().Yaw, bFree ? TEXT("free") : TEXT("NO ROOM"));
	return Board;
}

void AFootballScoreboard::FindGoals()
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
		if (UPrimitiveComponent* Net = Cast<UPrimitiveComponent>(Found[Side]->GetRootComponent()))
		{
			// The net is a closed wall for balls and bodies, but one sees and reaches through it
			Net->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
			Net->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
		}
	}
	CentreSpot = (Found[0]->GetActorLocation() + Found[1]->GetActorLocation()) * 0.5;
	if (FHitResult Ground; FootballScoreboardLocal::FindGround(GetWorld(), CentreSpot, Ground, this))
	{
		CentreSpot = Ground.ImpactPoint;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The numbers (every machine)

void AFootballScoreboard::OnRep_Score()
{
	SetActorTickEnabled(true); // the cards
}

uint8 AFootballScoreboard::WantedDigit(int32 Card) const
{
	const uint8 Number = Score[Card / 2];
	return Card % 2 ? Number % 10 : Number / 10;
}

void AFootballScoreboard::ShowDigit(int32 Card, uint8 Digit)
{
	CardStates[Card].Shown = Digit;
	Cards[Card]->SetCustomPrimitiveDataFloat(0, Digit);
}

bool AFootballScoreboard::SwingCards(float DeltaSeconds)
{
	using namespace FootballScoreboardLocal;
	bool bMoving = false;
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		FCard& Card = CardStates[i];
		if (Card.Time < 0.f)
		{
			if (Card.Shown == WantedDigit(i))
			{
				continue;
			}
			Card.Time = 0.f;
		}
		bMoving = true;
		const float Before = Card.Time;
		Card.Time += DeltaSeconds;
		if (Before < CardUpSeconds && Card.Time >= CardUpSeconds)
		{
			ShowDigit(i, WantedDigit(i)); // up there only its back is seen; M_Dorm_ScoreCard reads the number
		}
		const float Landing = CardUpSeconds + CardFallSeconds;
		if (Before < Landing && Card.Time >= Landing)
		{
			UGameplayStatics::PlaySoundAtLocation(this, CardSound, Cards[i]->GetComponentLocation(), 0.45f, FMath::FRandRange(1.35f, 1.5f), 0.f, CardAttenuation);
		}
		float Angle = 0.f;
		if (Card.Time < CardUpSeconds)
		{
			Angle = CardUp * FMath::SmoothStep(0.f, 1.f, Card.Time / CardUpSeconds);
		}
		else if (const float Falling = Card.Time - CardUpSeconds; Falling < CardRest)
		{
			// It falls against the plate behind it and knocks there once or twice more
			Angle = CardUp * FMath::Exp(-CardCalm * Falling) * FMath::Abs(FMath::Cos(UE_HALF_PI * Falling / CardFallSeconds));
		}
		else
		{
			Card.Time = -1.f;
		}
		Cards[i]->SetRelativeRotation(FQuat(FVector::XAxisVector, FMath::DegreesToRadians(Angle)));
	}
	return bMoving;
}

void AFootballScoreboard::Multicast_Goal_Implementation(uint8 Side)
{
	if (const AActor* Goal = Side < 2 ? Goals[Side].Get() : nullptr)
	{
		UGameplayStatics::PlaySoundAtLocation(this, GoalSound, Goal->GetActorLocation() + FVector(0.0, 0.0, 150.0), 1.f, 1.f, 0.f, GoalAttenuation);
	}
}

void AFootballScoreboard::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bMoving = SwingCards(DeltaSeconds);
	if (HasAuthority())
	{
		WatchBalls(DeltaSeconds);
	}
	else if (!bMoving)
	{
		SetActorTickEnabled(false);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The referee (server)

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

void AFootballScoreboard::WatchBalls(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	for (TActorIterator<ASportsBall> It(GetWorld()); It; ++It)
	{
		ASportsBall* Ball = *It;
		if (Ball->BallType != ESportsBallType::Football)
		{
			continue;
		}
		FWatch* Watch = Watched.FindByPredicate([Ball](const FWatch& W) { return W.Ball == Ball; });
		if (!Watch)
		{
			Watch = &Watched.AddDefaulted_GetRef();
			Watch->Ball = Ball;
		}

		const FVector Here = Ball->GetActorLocation();
		const bool bFree = Ball->GetHolder() == nullptr;
		const bool bWent = bFree && Watch->bKnown && FVector::DistSquared(Watch->Last, Here) < FMath::Square(FootballScoreboardLocal::MaxBallSpeed * DeltaSeconds + 60.0);
		if (!bFree || !IsInGoal(Here, Ball->BallRadius))
		{
			Watch->bInGoal = false;
		}
		if (!bFree)
		{
			Watch->BackAt = 0.0; // who has fetched it kicks off where he likes
		}
		for (int32 Side = 0; Side < 2 && bWent && !Watch->bInGoal && Watch->BackAt <= 0.0; ++Side) // the play stands still until it is back
		{
			if (!WentIn(Side, Watch->Last, Here, Ball->BallRadius))
			{
				continue;
			}
			Watch->bInGoal = true;
			if (const ACH_Prisoner* Thrower = Ball->GetLetGoBy())
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Thrower->GetController()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("Elle atilan gol sayilmaz!")), ENotifySeverity::Warning);
				}
				continue;
			}
			uint8& Number = Score[1 - Side]; // the red goal is red's own: the point is blue's
			Number = FMath::Min<uint8>(Number + 1, FootballScoreboardLocal::MaxScore);
			Watch->BackAt = Now + ReturnSeconds;
			Multicast_Goal(static_cast<uint8>(Side));
			ForceNetUpdate();
		}
		Watch->Last = Here;
		Watch->bKnown = bFree;

		if (Watch->BackAt > 0.0 && Now >= Watch->BackAt)
		{
			Watch->BackAt = 0.0;
			Ball->PutOnSpot(CentreSpot);
			Watch->bKnown = false;
			Watch->bInGoal = false;
		}
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// [F]

FText AFootballScoreboard::GetInteractPrompt_Implementation() const
{
	return RYUseKeys::Line(ERYUse::Hold, TEXT("Skoru Sifirla"));
}

void AFootballScoreboard::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet and awake. How far: the server's own trace found the board and
	// the body must be near it. How often: once per UseCooldown, whoever it is.
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsSeated() || Prisoner->IsAdminSpectating()
		|| FVector::DistSquared2D(Prisoner->GetActorLocation(), GetActorLocation()) > FMath::Square(UseRange) || Now < NextUseTime)
	{
		return;
	}
	NextUseTime = Now + UseCooldown;
	Score[0] = Score[1] = 0;
	ForceNetUpdate();
}
