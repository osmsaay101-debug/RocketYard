#include "Activities/GymStation.h"

#include "Activities/GymBag.h"
#include "Animation/RYRagdoll.h"
#include "Animation/SeatGrips.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Props/GymWeight.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace GymStationLocal
{
	/** Height of the bar over the seat point, and how far each hand is from the middle, as the clips have it */
	constexpr double PullUpBar = 235.0;
	constexpr double PullUpHand = 24.0;
	constexpr double DipsBar = 123.0;
	constexpr double DipsHand = 32.0; // the clip has 27.5; the arms follow the bars
	constexpr double BenchHand = 42.0;

	/** The barbell in the bench's seat space: in its hooks, over straight arms, on the chest */
	const FVector BarHooks(-48.0, 0.0, 98.0);
	const FVector BarUp(1.0, 0.0, 122.0);
	const FVector BarDown(4.0, 0.0, 94.0);
	constexpr float LiftFrom = 0.45f;
	constexpr float LiftSeconds = 0.75f;
	constexpr float BackSeconds = 0.45f;

	/** Where the body is during a repetition (seat space, cm): the eyes, the right shoulder joint, the right elbow; the left ones mirror
	 *  them. Measured on the clips (build_gym_anims_g124.py), between Koca and Zargana */
	constexpr int32 Marks = 7;
	struct FPath
	{
		FVector Eye[Marks];
		FVector Shoulder[Marks];
		FVector Elbow[Marks];
	};
	#include "GymPaths.inl"

	/** G-148, his own view: the arms begin this much further back and down than his shoulder joints are, right arm. There no view that LimitView allows
	 *  finds the end of a sleeve, and the arms can stay where they are while he looks around */
	const FVector SleeveEnd[3] = { FVector(-22.0, -6.0, -4.0), FVector(-14.0, -4.0, -2.0), FVector(-6.0, 0.0, -10.0) };

	/** G-148: one repetition there and back is one movement: 0 at both ends, 1 at Turn, no corner and no stop on the way */
	float RepCurve(float T, float Turn)
	{
		const float Warp = (0.5f - Turn) / (Turn * (1.f - Turn));
		return FMath::Square(FMath::Sin(UE_PI * (T + Warp * T * (1.f - T))));
	}

	FVector Along(const FVector (&Path)[Marks], float Part)
	{
		const float At = FMath::Clamp(Part, 0.f, 1.f) * (Marks - 1);
		const int32 I = FMath::Min(FMath::FloorToInt(At), Marks - 2);
		return FMath::Lerp(Path[I], Path[I + 1], static_cast<double>(At - I));
	}

	template <typename T>
	T* FindGymAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}

AGymStation::AGymStation()
{
	using namespace GymStationLocal;
	bReplicates = true;
	SetNetUpdateFrequency(10.f);
	SetMinNetUpdateFrequency(2.f);
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false; // only while somebody is on it

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);

	InteractBox = CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	InteractBox->SetupAttachment(Root);
	InteractBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	InteractBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	InteractBox->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	InteractBox->SetCanEverAffectNavigation(false);

	for (const TCHAR* Name : { TEXT("SeatFront"), TEXT("SeatBack") })
	{
		USceneComponent* Seat = CreateDefaultSubobject<USceneComponent>(Name);
		Seat->SetupAttachment(Root);
		SeatPoints.Add(Seat);
	}

	Barbell = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Barbell"));
	Barbell->SetupAttachment(Root);
	Barbell->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Barbell->SetCanEverAffectNavigation(false);
	Barbell->SetStaticMesh(FindGymAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_Gym_Barbell.SM_Dorm_Gym_Barbell")));
	Barbell->SetVisibility(false);

	NearSound = CreateDefaultSubobject<USoundAttenuation>(TEXT("NearSound"));
	NearSound->Attenuation.bAttenuate = true;
	NearSound->Attenuation.bSpatialize = true;
	NearSound->Attenuation.AttenuationShapeExtents = FVector(150.f);
	NearSound->Attenuation.FalloffDistance = 1500.f;
	auto AddSound = [](TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
	{
		if (USoundBase* S = FindGymAsset<USoundBase>(Path))
		{
			To.Add(S);
		}
	};
	AddSound(CreakSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Creak_01.SFX_Gym_Creak_01"));
	AddSound(CreakSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Creak_02.SFX_Gym_Creak_02"));
	AddSound(ClankSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Clank_01.SFX_Gym_Clank_01"));
	AddSound(ClankSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Clank_02.SFX_Gym_Clank_02"));
	RackSound = FindGymAsset<USoundBase>(TEXT("/Game/Audio/Gym/SFX_Gym_Rack.SFX_Gym_Rack"));
}

void AGymStation::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AGymStation, Type, COND_InitialOnly);
	DOREPLIFETIME_CONDITION(AGymStation, BarMiddle, COND_InitialOnly);
	DOREPLIFETIME(AGymStation, Occupant);
	DOREPLIFETIME(AGymStation, Reps);
}

void AGymStation::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	Setup();
}

void AGymStation::BeginPlay()
{
	Super::BeginPlay();
	Setup();
}

void AGymStation::OnRep_Setup()
{
	Setup();
}

void AGymStation::Setup()
{
	using namespace GymStationLocal;
	const FVector Middle = BarMiddle;
	FVector Seat = FVector(Middle.X, Middle.Y, 0.0);
	float Yaw = 90.f;
	switch (Type)
	{
	case EGymStationType::PullUp:
		Seat.Z = Middle.Z - PullUpBar; // hangs under this bar, whatever its height
		InteractBox->SetBoxExtent(FVector(60.0, 16.0, 26.0));
		InteractBox->SetRelativeLocation(Middle - FVector(0.0, 0.0, 14.0));
		break;
	case EGymStationType::Dips:
		Seat.Z = Middle.Z - DipsBar;
		InteractBox->SetBoxExtent(FVector(38.0, 112.0, 13.0));
		InteractBox->SetRelativeLocation(Middle - FVector(0.0, 0.0, 6.0));
		break;
	case EGymStationType::Bench:
		Seat = FVector::ZeroVector;
		InteractBox->SetBoxExtent(FVector(28.0, 62.0, 30.0));
		InteractBox->SetRelativeLocation(FVector(0.0, 3.0, 30.0));
		break;
	}
	SeatPoints[0]->SetRelativeLocationAndRotation(Seat, FRotator(0.f, Yaw, 0.f));
	SeatPoints[1]->SetRelativeLocationAndRotation(Seat, FRotator(0.f, Yaw + (Type == EGymStationType::Bench ? 0.f : 180.f), 0.f));
	Barbell->SetVisibility(Type == EGymStationType::Bench);
	if (Type == EGymStationType::Bench && BarBack < 0.f && !IsOccupied())
	{
		BarNow = BarHooks;
		Barbell->SetRelativeLocationAndRotation(SeatPoints[0]->GetRelativeTransform().TransformPosition(BarNow), FRotator::ZeroRotator);
	}
}

AGymStation* AGymStation::SpawnOver(const UObject* Context, EGymStationType What, const FTransform& Where, FVector BarMiddle)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	AGymStation* Station = World && World->GetNetMode() != NM_Client
		? World->SpawnActorDeferred<AGymStation>(StaticClass(), Where, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn) : nullptr;
	if (Station)
	{
		Station->Type = What;
		Station->BarMiddle = BarMiddle;
		Station->FinishSpawning(Where);
		Station->Setup();
	}
	return Station;
}

void AGymStation::SpawnForYard(UWorld* World)
{
	if (!World || World->GetNetMode() == NM_Client)
	{
		return;
	}
	// Collected first: spawning while iterating the actors would walk over the new ones
	struct FPiece { FName Mesh; FTransform At; };
	TArray<FPiece> Pieces;
	for (TActorIterator<AStaticMeshActor> It(World); It; ++It)
	{
		const UStaticMeshComponent* C = It->GetStaticMeshComponent();
		const UStaticMesh* M = C ? C->GetStaticMesh() : nullptr;
		if (M && M->GetName().StartsWith(TEXT("SM_Dorm_Gym_")))
		{
			Pieces.Add({ M->GetFName(), FTransform(It->GetActorRotation(), It->GetActorLocation()) });
		}
	}
	for (const FPiece& P : Pieces)
	{
		if (P.Mesh == FName(TEXT("SM_Dorm_Gym_PullUpBars")))
		{
			// The high bar on the left, the low one on the right, each between its own worn places
			SpawnOver(World, EGymStationType::PullUp, P.At, FVector(-70.0, 0.0, 234.5));
			SpawnOver(World, EGymStationType::PullUp, P.At, FVector(72.0, 0.0, 204.5));
		}
		else if (P.Mesh == FName(TEXT("SM_Dorm_Gym_ParallelBars")))
		{
			SpawnOver(World, EGymStationType::Dips, P.At, FVector(0.0, 0.0, 122.9));
		}
		else if (P.Mesh == FName(TEXT("SM_Dorm_Gym_Bench")))
		{
			SpawnOver(World, EGymStationType::Bench, P.At, FVector(0.0, -48.0, 98.0));
		}
		else if (P.Mesh == FName(TEXT("SM_Dorm_Gym_Sandbag")))
		{
			World->SpawnActor<AGymBag>(AGymBag::StaticClass(), FTransform(P.At.GetRotation(), P.At.TransformPosition(AGymBag::HookInFrame)));
		}
		else if (P.Mesh == FName(TEXT("SM_Dorm_Gym_Dumbbells")) || P.Mesh == FName(TEXT("SM_Dorm_Gym_PlateStack")))
		{
			AGymWeight::SpawnOn(World, P.Mesh, P.At);
		}
	}
}

void AGymStation::SpawnForYardPicture(const UObject* Context)
{
	if (UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr; World && !World->IsGameWorld())
	{
		SpawnForYard(World);
	}
}

double AGymStation::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* State = World ? World->GetGameState() : nullptr;
	return State ? State->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

AGymStation* AGymStation::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<AGymStation>(Seat->GetOwner()) : nullptr;
}

bool AGymStation::IsOccupied() const
{
	return IsValid(Occupant) && Occupant->GetSeat() && Occupant->GetSeat()->GetOwner() == this;
}

// ---------------------------------------------------------------------------------------------------------------------
// The movement (every machine)

void AGymStation::Refresh() const
{
	using namespace GymStationLocal;
	if (FreshFrame == GFrameCounter && HeldAt < 0.f)
	{
		return;
	}
	const UWorld* World = GetWorld();
	const float Dt = FreshFrame == MAX_uint64 || !World ? 1.f : World->GetDeltaSeconds();
	FreshFrame = GFrameCounter;

	const double Now = ServerNow();
	float Wanted = 0.f;
	const float Length = FMath::Max(0.3f, static_cast<float>(RepSeconds[Kind()] - Late));
	const float T = static_cast<float>(Now - Reps.Since - Late) / Length;
	if (Reps.Since > 0.0 && T > 0.f && T < 1.f)
	{
		// He goes up to the bar a little faster than he comes down
		Wanted = RepCurve(T, Type == EGymStationType::PullUp ? 0.46f : 0.5f) * Reps.Reach / 255.f;
	}
	// Never faster than an arm: somebody may come to see him in the middle of one
	Part = HeldAt >= 0.f ? HeldAt : FMath::FInterpConstantTo(Part, Wanted, Dt, 3.6f);

	if (Type != EGymStationType::Bench)
	{
		return;
	}
	if (IsOccupied() || HeldAt >= 0.f)
	{
		const float Up = HeldAt >= 0.f ? 1.f : FMath::Clamp((static_cast<float>(Now - Reps.GotOn) - LiftFrom) / LiftSeconds, 0.f, 1.f);
		BarNow = Up >= 1.f ? BarAt(Part) : FMath::Lerp(BarHooks, BarUp, static_cast<double>(FMath::SmoothStep(0.15f, 1.f, Up))) + FVector(0.0, 0.0, 7.0 * FMath::Square(FMath::Sin(UE_PI * Up)));
	}
	else if (BarBack >= 0.f)
	{
		const float Home = FMath::Clamp(BarBack / BackSeconds, 0.f, 1.f);
		BarNow = FMath::Lerp(BarLeft, BarHooks, static_cast<double>(FMath::SmoothStep(0.f, 0.85f, Home))) + FVector(0.0, 0.0, (BarLeft.Z < 110.0 ? 14.0 : 6.0) * FMath::Sin(UE_PI * Home));
	}
	else
	{
		BarNow = BarHooks;
	}
	Barbell->SetRelativeLocation(SeatPoints[0]->GetRelativeTransform().TransformPosition(BarNow));
}

float AGymStation::Phase() const
{
	Refresh();
	return Part;
}

FVector AGymStation::BarAt(float At) const
{
	using namespace GymStationLocal;
	return FMath::Lerp(BarUp, BarDown, static_cast<double>(At));
}

FVector AGymStation::GetSeatEye() const
{
	return GymStationLocal::Along(GymStationLocal::Paths[Kind()].Eye, Phase());
}

FRotator AGymStation::LimitView(const FRotator& View) const
{
	const USceneComponent* Seat = IsValid(Occupant) && Occupant->GetSeat() ? Occupant->GetSeat() : SeatPoints[0].Get();
	const double Ahead = Seat->GetComponentRotation().Yaw;
	const double Most = Type == EGymStationType::Bench ? 85.0 : 60.0;
	const double Yaw = FMath::Clamp(FRotator::NormalizeAxis(View.Yaw - Ahead), -Most, Most);
	const double Beside = FMath::Abs(Yaw) / Most;
	const double Lowest = Type == EGymStationType::Bench ? 14.0 : Type == EGymStationType::PullUp ? FMath::Lerp(-50.0, -32.0, Beside) : FMath::Lerp(-80.0, -50.0, FMath::Min(1.0, 1.4 * Beside));
	return FRotator(FMath::Max(FRotator::NormalizeAxis(View.Pitch), Lowest), Ahead + Yaw, View.Roll);
}

float AGymStation::GetSeatViewPitch() const
{
	return Type == EGymStationType::PullUp ? -4.f : Type == EGymStationType::Dips ? -32.f : 38.f;
}

bool AGymStation::FillGrips(const ACH_Prisoner* Prisoner, FRYSeatGrips& Out) const
{
	using namespace GymStationLocal;
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	if (!Seat)
	{
		return false;
	}
	const float At = Phase();
	Out = FRYSeatGrips();
	Out.Seat = Seat->GetComponentTransform();
	Out.bBody = true;
	Out.Radius = Type == EGymStationType::PullUp ? 1.7f : Type == EGymStationType::Dips ? 2.1f : 1.4f; // build_gym_anims: PULL_R, DIPS_R, BENCH_R
	const FVector Eye = Along(Paths[Kind()].Eye, At);
	const FVector Shoulder = Along(Paths[Kind()].Shoulder, At);
	const FVector Elbow = Along(Paths[Kind()].Elbow, At);
	const FVector ElbowHalfway = Along(Paths[Kind()].Elbow, 0.5f);
	for (int32 H = 0; H < 2; ++H)
	{
		const double S = H == 0 ? -1.0 : 1.0;
		auto Mirrored = [S](const FVector& Right) { return FVector(Right.X, S * Right.Y, Right.Z); };
		FVector Hold = FVector::ZeroVector, Thumb = FVector(0.0, -S, 0.0); // towards each other
		switch (Type)
		{
		case EGymStationType::PullUp: Hold = FVector(0.0, S * PullUpHand, PullUpBar); break;
		case EGymStationType::Dips:   Hold = FVector(0.0, S * DipsHand, DipsBar); Thumb = FVector::ForwardVector; break;
		case EGymStationType::Bench:  Hold = BarNow + FVector(0.0, S * BenchHand, 0.0); break;
		}
		Out.bOn[H] = true;
		Out.At[H] = Out.Seat.TransformPosition(Hold);
		Out.Thumb[H] = Out.Seat.TransformVectorNoScale(Thumb);
		Out.Shoulder[H] = Mirrored(Shoulder + SleeveEnd[Kind()]) - Eye;
		const FVector Bend = Mirrored(Elbow) - (Mirrored(Shoulder) + Hold) * 0.5;
		Out.Pole[H] = Bend.GetSafeNormal(UE_KINDA_SMALL_NUMBER, FVector(0.0, S, 0.0));
		Out.Forearm[H] = Hold - (Type == EGymStationType::Bench ? BarNow - BarAt(0.5f) : FVector::ZeroVector) - Mirrored(ElbowHalfway);
	}
	return true;
}

void AGymStation::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const bool bOn = IsOccupied();
	if (HasAuthority() && Occupant)
	{
		if (!bOn)
		{
			// Gone without getting off: sent to the cell, left the game
			Occupant = nullptr;
			ForceNetUpdate();
		}
		else if (Occupant->IsTased())
		{
			StandUp(Occupant); // the shock takes his hands off
		}
		else if (bAgain && ServerNow() >= FMath::Max(Reps.Since + RepSeconds[Kind()] + 0.03, Reps.GotOn + ReadyAfter[Kind()]))
		{
			StartRep();
		}
	}
	if (bWasOn != bOn)
	{
		bWasOn = bOn;
		if (Type == EGymStationType::Bench)
		{
			if (!bOn)
			{
				BarLeft = BarNow;
				BarBack = 0.f;
			}
			else
			{
				BarBack = -1.f;
			}
		}
		else if (CreakSounds.Num() > 0)
		{
			PlayHere(CreakSounds[0], 0.8f);
		}
	}
	else if (BarBack >= 0.f && !bOn)
	{
		BarBack += DeltaSeconds;
		if (BarBack >= GymStationLocal::BackSeconds)
		{
			BarBack = -1.f;
			PlayHere(RackSound, 0.9f);
		}
	}
	Refresh();
	if (!bOn && !Occupant && BarBack < 0.f && Part <= 0.f)
	{
		SetActorTickEnabled(false);
	}
}

void AGymStation::OnRep_Occupant()
{
	SetActorTickEnabled(true);
}

void AGymStation::OnRep_Reps(const FRYGymReps& Old)
{
	SetActorTickEnabled(true);
	const double Behind = ServerNow() - Reps.Since;
	if (Reps.Since != Old.Since)
	{
		Late = Behind > 0.0 && Behind < 0.4 ? Behind : 0.0;
	}
	if (Reps.Since > Old.Since && Behind < 0.6)
	{
		USoundBase* Sound = Type == EGymStationType::Bench ? (ClankSounds.Num() > 0 ? ClankSounds[Reps.Count % ClankSounds.Num()].Get() : nullptr)
			: CreakSounds.Num() > 0 ? CreakSounds[Reps.Count % CreakSounds.Num()].Get() : nullptr;
		PlayHere(Sound, Type == EGymStationType::Bench ? 0.25f : 0.6f);
	}
}

void AGymStation::PlayHere(USoundBase* Sound, float Volume, float PitchFrom, float PitchTo) const
{
	if (Sound && GetNetMode() != NM_DedicatedServer && GetWorld() && GetWorld()->IsGameWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, InteractBox->GetComponentLocation(), Volume, FMath::FRandRange(PitchFrom, PitchTo), 0.f, NearSound);
	}
}

void AGymStation::Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text) const
{
	if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
	{
		PC->Client_ShowStatusMessage(FText::FromString(Text));
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The mouse button

bool AGymStation::HandleClick(ACH_Prisoner* Prisoner)
{
	if (!SatOn(Prisoner))
	{
		return false;
	}
	const APlayerController* PC = Cast<APlayerController>(Prisoner->GetController());
	if (PC && !PC->bShowMouseCursor)
	{
		Prisoner->GetInteractionComponent()->Server_GymRep();
	}
	return true;
}

FText AGymStation::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	const AGymStation* Station = SatOn(Prisoner);
	if (!Station)
	{
		return FText::GetEmpty();
	}
	const TCHAR* What = Station->Type == EGymStationType::PullUp ? TEXT("Barfiks Çek") : Station->Type == EGymStationType::Dips ? TEXT("Alçal ve Kalk") : TEXT("Halteri Kaldır");
	const FString Count = Station->Reps.Count > 0 ? FString::Printf(TEXT(" (%d)"), Station->Reps.Count) : FString();
	return FText::FromString(FString::Printf(TEXT("[Sol Tık] %s%s   -   %s %s"), What, *Count, *RYUseKeys::Tag(ERYUse::Ride), Station->Type == EGymStationType::Bench ? TEXT("Kalk") : TEXT("In")));
}

void AGymStation::ServerRep(ACH_Prisoner* Prisoner)
{
	// Who: only who is on it, by his own replicated seat. How far: he is on it. How often: one repetition at a time; a click in the second
	// half of one is remembered, any other is lost.
	if (!HasAuthority() || !Prisoner || Prisoner != Occupant || !IsOccupied() || Prisoner->IsTased())
	{
		return;
	}
	const double Now = ServerNow();
	const double Ready = Reps.GotOn + ReadyAfter[Kind()];
	if (Now < Ready || (Reps.Since > 0.0 && Now < Reps.Since + RepSeconds[Kind()]))
	{
		bAgain = bAgain || Now < Ready || Now > Reps.Since + 0.5 * RepSeconds[Kind()];
		return;
	}
	StartRep();
}

void AGymStation::StartRep()
{
	bAgain = false;
	UCOMP_Stamina* Energy = Occupant->GetStaminaComponent();
	const bool bStrong = !Energy || Energy->TryExert(static_cast<float>(RepEnergy[Kind()]));
	const FRYGymReps Old = Reps;
	Reps.Since = ServerNow();
	Reps.Reach = bStrong ? 255 : 85;
	if (bStrong)
	{
		Reps.Count = static_cast<uint16>(FMath::Min(999, Reps.Count + 1));
	}
	else
	{
		Tell(Occupant, TEXT("Gücün kalmadı. Biraz dinlen."));
	}
	OnRep_Reps(Old);
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------
// On and off (server)

void AGymStation::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet or on this station. How far: the server's own trace found
	// the station and the body must be near it. How often: one use per UseCooldown.
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsAdminSpectating()
		|| FVector::DistSquared(Prisoner->GetActorLocation(), InteractBox->GetComponentLocation()) > FMath::Square(UseRange))
	{
		return;
	}
	if (SatOn(Prisoner) == this)
	{
		StandUp(Prisoner);
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextUseTime)
	{
		return;
	}
	NextUseTime = Now + UseCooldown;
	GetOn(Prisoner);
}

void AGymStation::GetOn(ACH_Prisoner* Prisoner)
{
	if (IsOccupied() && Occupant != Prisoner)
	{
		Tell(Prisoner, TEXT("Dolu! Sıranı bekle."));
		return;
	}
	if (Prisoner->IsSeated())
	{
		Tell(Prisoner, TEXT("Önce oturduğun yerden kalk."));
		return;
	}
	if (const ERYInHands InHands = Prisoner->GetCarryComponent()->WhatIsInHands(); InHands != ERYInHands::Nothing && InHands != ERYInHands::Tool)
	{
		Tell(Prisoner, TEXT("Önce elindekini bırak."));
		return;
	}
	if (const URYTactileComponent* Tactile = Prisoner->GetTactileComponent(); Tactile && Tactile->GetActiveStation())
	{
		return;
	}
	if (Prisoner->GetToolsComponent() && Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	// He keeps facing where he faces now, as far as the bars allow
	const FVector Look = FRotator(0.f, Prisoner->GetControlRotation().Yaw, 0.f).Vector();
	USceneComponent* Seat = SeatPoints[(SeatPoints[0]->GetForwardVector() | Look) >= 0.0 ? 0 : 1];
	const ERYSeatPose Pose = Type == EGymStationType::PullUp ? ERYSeatPose::GymPullUp : Type == EGymStationType::Dips ? ERYSeatPose::GymDips : ERYSeatPose::GymBench;
	Prisoner->SitInSeat(Seat, Pose);
	if (Prisoner->GetSeat() != Seat)
	{
		return;
	}
	Occupant = Prisoner;
	bAgain = false;
	Reps = FRYGymReps();
	Reps.GotOn = ServerNow();
	OnRep_Occupant();
	ForceNetUpdate();
}

void AGymStation::StandUp(ACH_Prisoner* Prisoner)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || SatOn(Prisoner) != this)
	{
		return;
	}
	const FTransform Seat = Prisoner->GetSeat()->GetComponentTransform();
	Occupant = nullptr;
	bAgain = false;
	OnRep_Occupant();
	ForceNetUpdate();
	Prisoner->LeaveSeat();
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}

	// Under the bar, at the ends of the parallel bars, beside the bench
	static const FVector2D BarSpots[] = { { -30.f, 0.f }, { 0.f, 0.f }, { 40.f, 0.f }, { -60.f, 0.f }, { 65.f, 0.f }, { -60.f, 50.f }, { -60.f, -50.f } };
	static const FVector2D DipsSpots[] = { { 158.f, 0.f }, { -158.f, 0.f }, { 0.f, 97.f }, { 0.f, -97.f }, { 60.f, 97.f }, { 60.f, -97.f }, { 190.f, 0.f } };
	static const FVector2D BenchSpots[] = { { 30.f, 74.f }, { 30.f, -74.f }, { 118.f, 0.f }, { 60.f, 80.f }, { 60.f, -80.f }, { 140.f, 40.f }, { 140.f, -40.f } };
	const TConstArrayView<FVector2D> Spots = Type == EGymStationType::PullUp ? TConstArrayView<FVector2D>(BarSpots)
		: Type == EGymStationType::Dips ? TConstArrayView<FVector2D>(DipsSpots) : TConstArrayView<FVector2D>(BenchSpots);

	const double Floor = Root->GetComponentLocation().Z;
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f, HalfHeight);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(GymStandUp), false, Prisoner);
	const FRotator Face(0.f, static_cast<float>(Seat.Rotator().Yaw), 0.f);
	auto PutAt = [&](const FVector& Loc)
	{
		if (!Prisoner->TeleportTo(Loc, Face, false, true))
		{
			return false;
		}
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (APlayerController* PC = Cast<APlayerController>(Prisoner->GetController()))
		{
			const FRotator View(Type == EGymStationType::Bench ? 0.f : FRotator::NormalizeAxis(PC->GetControlRotation().Pitch), Type == EGymStationType::Bench ? Face.Yaw : PC->GetControlRotation().Yaw, 0.f);
			PC->SetControlRotation(View);
			PC->ClientSetRotation(View, true);
		}
		Prisoner->ForceNetUpdate();
		return true;
	};
	for (const FVector2D& Spot : Spots)
	{
		FVector At = Seat.TransformPosition(FVector(Spot.X, Spot.Y, 0.0));
		At.Z = Floor + HalfHeight;
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, At, At - FVector(0.0, 0.0, HalfHeight + 40.0), ECC_Pawn, Params) || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.7f)
		{
			continue;
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.0, 0.0, HalfHeight + 3.0);
		FHitResult Wall;
		const FVector From(Seat.GetLocation().X, Seat.GetLocation().Y, Floor + 105.0);
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
			|| World->LineTraceSingleByObjectType(Wall, From, FVector(Loc.X, Loc.Y, From.Z), FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		if (PutAt(Loc))
		{
			return;
		}
	}
	// Somebody stands in every spot: over the steel, from where he slides down
	PutAt(Seat.GetLocation() + FVector(0.0, 0.0, Root->GetComponentLocation().Z - Seat.GetLocation().Z + HalfHeight + (Type == EGymStationType::PullUp ? 3.0 : Type == EGymStationType::Dips ? 135.0 : 110.0)));
}

FText AGymStation::GetInteractPrompt_Implementation() const
{
	if (IsOccupied())
	{
		return Occupant->IsLocallyControlled() ? HandsPrompt(Occupant) : FText::FromString(Type == EGymStationType::Bench ? TEXT("Sehpa Dolu") : TEXT("Bar Dolu"));
	}
	return RYUseKeys::Line(ERYUse::Ride, Type == EGymStationType::PullUp ? TEXT("Bara Asıl") : Type == EGymStationType::Dips ? TEXT("Paralel Bara Çık") : TEXT("Sehpaya Uzan"));
}

// ---------------------------------------------------------------------------------------------------------------------
// Pictures

void AGymStation::Debug_HoldAt(float At)
{
	HeldAt = At;
	Refresh();
}

void AGymStation::Debug_PutOn(ACH_Prisoner* Prisoner, bool bOtherSide)
{
	if (Prisoner && GetWorld() && !GetWorld()->IsGameWorld())
	{
		Prisoner->SitInSeat(SeatPoints[bOtherSide ? 1 : 0], Type == EGymStationType::PullUp ? ERYSeatPose::GymPullUp : Type == EGymStationType::Dips ? ERYSeatPose::GymDips : ERYSeatPose::GymBench);
		Occupant = Prisoner;
	}
}
