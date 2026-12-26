#include "Sports/SportsScoreboard.h"

#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Sports/BasketballScoreboard.h"
#include "Sports/COMP_Sports.h"
#include "Sports/FootballScoreboard.h"
#include "UI/WBP_SportsHUD.h"
#include "UObject/ConstructorHelpers.h"

namespace SportsScoreboardLocal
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
	constexpr int32 MaxScore = 99;
	/** The board with its struts, what has to be free for it: middle and half size, in its own space */
	const FVector RoomMiddle(0.0, -30.0, 150.0);
	const FVector RoomHalf(165.0, 52.0, 120.0);

	template <typename T>
	T* FindAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}

ASportsScoreboard::ASportsScoreboard()
{
	using namespace SportsScoreboardLocal;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // the ball has made its step
	bReplicates = true;
	bAlwaysRelevant = true; // the bands on the goals and on the players' arms are drawn by it
	SetNetUpdateFrequency(10.f);
	SetMinNetUpdateFrequency(3.f);

	Board = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Board"));
	Board->SetStaticMesh(FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_Scoreboard.SM_Dorm_Scoreboard")));
	Board->SetCollisionProfileName(TEXT("BlockAll"));
	SetRootComponent(Board);

	UStaticMesh* CardMeshes[2] = { FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_ScoreCard_Red.SM_Dorm_ScoreCard_Red")),
		FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_ScoreCard_Blue.SM_Dorm_ScoreCard_Blue")) };
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* Card = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Card_%d"), i));
		Card->SetupAttachment(Board);
		Card->SetStaticMesh(CardMeshes[i / 2]);
		Card->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Card->SetCanEverAffectNavigation(false);
		Card->SetRelativeLocation(FVector((i / 2 ? WindowX : -WindowX) + (i % 2 ? CardX : -CardX), RodY, RodZ));
		Cards.Add(Card);
	}

	BandMeshes[0] = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_TeamBand_Red.SM_Dorm_TeamBand_Red"));
	BandMeshes[1] = FindAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_TeamBand_Blue.SM_Dorm_TeamBand_Blue"));
	CheerSound = FindAsset<USoundBase>(TEXT("/Game/Audio/Club/SFX_Club_Cheer.SFX_Club_Cheer"));
	CardSound = FindAsset<USoundBase>(TEXT("/Game/Audio/Gym/SFX_Gym_Clank_02.SFX_Gym_Clank_02"));
	ShortWhistle = FindAsset<USoundBase>(TEXT("/Game/Audio/Sports/SFX_Ref_Whistle_Short.SFX_Ref_Whistle_Short"));
	LongWhistle = FindAsset<USoundBase>(TEXT("/Game/Audio/Sports/SFX_Ref_Whistle_Long.SFX_Ref_Whistle_Long"));
	LoudAttenuation = FindAsset<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_LoudEvents.ATT_LoudEvents"));
	CardAttenuation = FindAsset<USoundAttenuation>(TEXT("/Game/Audio/Environment/ATT_ToolHits.ATT_ToolHits"));
}

void ASportsScoreboard::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASportsScoreboard, Score);
	DOREPLIFETIME(ASportsScoreboard, Match);
}

void ASportsScoreboard::BeginPlay()
{
	Super::BeginPlay();
	FindField();
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		ShowDigit(i, WantedDigit(i)); // who joins later finds the score as it hangs there
	}
	if (HasAuthority())
	{
		Match.Setup = FRYMatchCore::Clean(GetSport(), Match.Setup, GetRow());
	}
	SetActorTickEnabled(HasAuthority() || Match.Phase != ERYMatchPhase::Gathering);
}

void ASportsScoreboard::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	RemoveBands();
	if (Screen)
	{
		Screen->RemoveFromParent();
		Screen = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

void ASportsScoreboard::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bMoving = SwingCards(DeltaSeconds);
	if (HasAuthority())
	{
		TickMatch(DeltaSeconds);
	}
	TickBands();
	TickScreen();
	if (!HasAuthority() && !bMoving && Match.Phase == ERYMatchPhase::Gathering && !Screen)
	{
		SetActorTickEnabled(false);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Where it stands

void ASportsScoreboard::SpawnAll(UWorld* World)
{
	if (World && World->GetNetMode() != NM_Client)
	{
		AFootballScoreboard::SpawnForPitch(World);
		ABasketballScoreboard::SpawnForCourt(World);
	}
}

ASportsScoreboard* ASportsScoreboard::Find(const UWorld* World, ERYSport Sport)
{
	if (World)
	{
		for (TActorIterator<ASportsScoreboard> It(World); It; ++It)
		{
			if (It->GetSport() == Sport)
			{
				return *It;
			}
		}
	}
	return nullptr;
}

bool ASportsScoreboard::FindGround(const UWorld* World, const FVector& At, FHitResult& Out, const AActor* Ignored)
{
	return World->LineTraceSingleByObjectType(Out, At + FVector(0.0, 0.0, 150.0), At - FVector(0.0, 0.0, 300.0),
		FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(ScoreboardGround), false, Ignored));
}

ASportsScoreboard* ASportsScoreboard::SpawnBeside(UWorld* World, TSubclassOf<ASportsScoreboard> Class, const UPrimitiveComponent* Ground, const FVector& Along, const FVector& FirstSide)
{
	using namespace SportsScoreboardLocal;
	const float Beside = Class.GetDefaultObject()->FromField;
	const FBoxSphereBounds Bounds = Ground->Bounds;
	const double Z = Ground->GetComponentLocation().Z;

	// In the middle of a long side, else as near to it as there is room
	FTransform Best;
	bool bFree = false;
	for (const double Way : { 1.0, -1.0 })
	{
		const FVector Out = FirstSide * Way;
		const double Half = FMath::Abs(Out.X) * Bounds.BoxExtent.X + FMath::Abs(Out.Y) * Bounds.BoxExtent.Y;
		const FQuat Turn = FRotationMatrix::MakeFromYZ(-Out, FVector::UpVector).ToQuat(); // its front is +Y
		for (const double Shift : { 0.0, 150.0, -150.0, 300.0, -300.0, 450.0, -450.0 })
		{
			FVector At = FVector(Bounds.Origin.X, Bounds.Origin.Y, Z) + Out * (Half + Beside) + Along * Shift;
			FHitResult Hit;
			if (!FindGround(World, At, Hit))
			{
				continue;
			}
			At.Z = Hit.ImpactPoint.Z;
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
	ASportsScoreboard* New = World->SpawnActor<ASportsScoreboard>(Class, Best, Params);
	UE_LOG(LogTemp, Log, TEXT("G-151: %s at %s, yaw %.0f, %s"), *Class->GetName(), *Best.GetLocation().ToCompactString(), Best.Rotator().Yaw, bFree ? TEXT("free") : TEXT("NO ROOM"));
	return New;
}

// ---------------------------------------------------------------------------------------------------------------------
// The numbers (every machine)

void ASportsScoreboard::OnRep_Score()
{
	SetActorTickEnabled(true); // the cards
}

uint8 ASportsScoreboard::WantedDigit(int32 Card) const
{
	const uint8 Number = Score[Card / 2];
	return Card % 2 ? Number % 10 : Number / 10;
}

void ASportsScoreboard::ShowDigit(int32 Card, uint8 Digit)
{
	CardStates[Card].Shown = Digit;
	Cards[Card]->SetCustomPrimitiveDataFloat(0, Digit);
}

bool ASportsScoreboard::SwingCards(float DeltaSeconds)
{
	using namespace SportsScoreboardLocal;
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

void ASportsScoreboard::Debug_Show(int32 Red, int32 Blue)
{
	Score[0] = static_cast<uint8>(FMath::Clamp(Red, 0, SportsScoreboardLocal::MaxScore));
	Score[1] = static_cast<uint8>(FMath::Clamp(Blue, 0, SportsScoreboardLocal::MaxScore));
	FindField();
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		ShowDigit(i, WantedDigit(i));
	}
}

void ASportsScoreboard::Debug_Match(ERYMatchPhase Phase, const TArray<APlayerState*>& People)
{
	Match.Phase = Phase;
	Match.Setup.Size[0] = Match.Setup.Size[1] = 2;
	Match.Players.Reset();
	for (int32 i = 0; i < People.Num(); ++i)
	{
		FRYMatchPlayer& P = Match.Players.AddDefaulted_GetRef();
		P.Who = People[i];
		P.Team = static_cast<uint8>(i % 2);
	}
	Score[0] = 8;
	Score[1] = 11;
	Match.Turn = 1;
	Match.Left = 154.f;
	Match.EndsAt = ServerNow() + 154.0;
	Match.StartsAt = ServerNow() + 2.4;
}

// ---------------------------------------------------------------------------------------------------------------------
// [F]

FText ASportsScoreboard::GetInteractPrompt_Implementation() const
{
	return RYUseKeys::Line(ERYUse::Hold, IsRunning() ? TEXT("Maçı Gör") : TEXT("Maç Başlat"));
}

void ASportsScoreboard::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet and awake. How far: the server's own trace found the board and
	// the body must be near it. How often: once per UseCooldown, whoever it is. It only opens his window.
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsSeated() || Prisoner->IsAdminSpectating()
		|| FVector::DistSquared2D(Prisoner->GetActorLocation(), GetActorLocation()) > FMath::Square(UseRange) || Now < NextUseTime)
	{
		return;
	}
	NextUseTime = Now + UseCooldown;
	Prisoner->GetSports()->Client_OpenMatch(this);
}
