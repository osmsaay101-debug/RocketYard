#include "Sports/HoopFlight.h"

#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
#include "Animation/AnimSequence.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "Player/COMP_Stamina.h"
#include "Props/SportsBall.h"
#include "Sports/BasketballScoreboard.h"
#include "Sports/HoopFlightClips.h"
#include "UObject/ConstructorHelpers.h"

namespace HoopFlightLocal
{
	/** The clips' moments (s), build_sports_anims_g179.py: off the ground, highest, the ball leaves the hands, he goes down again, on the ground, over */
	struct FTimes
	{
		float Off, Top, Release, Drop, Land, End;
	};
	constexpr FTimes Dunk{ 0.30f, 0.60f, 0.74f, 1.30f, 1.60f, 3.45f };
	constexpr FTimes Layup{ 0.25f, 0.62f, 0.62f, 0.62f, 1.00f, 1.12f };
	/** A dunk: under the ring at Arrive, so much higher than he hangs afterwards (cm) that the ball gets over the edge, and in the hang at Hang */
	constexpr float Arrive = 0.667f;
	constexpr float Hang = 0.80f;
	constexpr double OverHang = 28.0;
	constexpr float PoseFrom = 2.05f;
	/** His feet are this high when a lay-up leaves the hand, and so far before the ring */
	constexpr double LayupRise = 95.0;
	constexpr double LayupBefore = 78.0;

	const FTimes& TimesOf(ERYShot Kind) { return Kind == ERYShot::Dunk ? Dunk : Layup; }

	/** How tall his look makes him (COMP_Avatar.cpp, HeightStep) */
	double SizeOf(const ACH_Prisoner* Prisoner)
	{
		return Prisoner && Prisoner->GetMesh() ? Prisoner->GetMesh()->GetRelativeScale3D().Z / GetDefault<ACH_Prisoner>(Prisoner->GetClass())->GetMesh()->GetRelativeScale3D().Z : 1.0;
	}

	UAnimSequence* FindClip(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<UAnimSequence> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}
}

AHoopFlight::AHoopFlight()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(20.f);
	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	SetRootComponent(Root);
	Seat = CreateDefaultSubobject<USceneComponent>(TEXT("Seat"));
	Seat->SetupAttachment(Root);
	LayupAnim = HoopFlightLocal::FindClip(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_BallLayup.Anim_Prisoner_V3_BallLayup"));
	DunkAnim = HoopFlightLocal::FindClip(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_BallDunk.Anim_Prisoner_V3_BallDunk"));
}

void AHoopFlight::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AHoopFlight, Way);
}

AHoopFlight* AHoopFlight::Of(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* On = Prisoner ? Prisoner->GetSeat() : nullptr;
	return On ? Cast<AHoopFlight>(On->GetOwner()) : nullptr;
}

double AHoopFlight::ServerNow() const
{
	const AGameStateBase* State = GetWorld()->GetGameState();
	return State ? State->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
}

float AHoopFlight::GetAge() const
{
	return HeldAt >= 0.f ? HeldAt : FMath::Max(0.f, static_cast<float>(ServerNow() - Way.Began));
}

// ---------------------------------------------------------------------------------------------------------------------
// The jump

bool AHoopFlight::CanStart(const ACH_Prisoner* Prisoner, ERYShot Kind)
{
	const ASportsBall* Ball = Prisoner ? Cast<ASportsBall>(Prisoner->GetCarriedActor()) : nullptr;
	const UCharacterMovementComponent* Move = Prisoner ? Prisoner->GetCharacterMovement() : nullptr;
	if (!Ball || Ball->BallType != ESportsBallType::Basketball || !Move || !Move->IsMovingOnGround() || Prisoner->IsSeated() || Prisoner->IsTased() || Prisoner->bIsCrouched)
	{
		return false;
	}
	FTransform Ring;
	if (!ABasketballScoreboard::FindRing(Prisoner->GetWorld(), Prisoner->GetActorLocation(), Ring))
	{
		return false;
	}
	const AHoopFlight* Rules = GetDefault<AHoopFlight>();
	// A guest's body on the server is a step behind the one he sees
	const bool bGuest = Prisoner->HasAuthority() && !Prisoner->IsLocallyControlled();
	const FVector From = Ring.InverseTransformPosition(Prisoner->GetActorLocation());
	const double Way = From.Size2D();
	if (Way < Rules->Range.X - (bGuest ? 60.0 : 0.0) || Way > Rules->Range.Y + (bGuest ? 90.0 : 0.0) || FMath::Abs(From.Z) > 250.0
		|| From.X < 0.2 * Way) // not from behind the board
	{
		return false;
	}
	const FVector ToRing = (Ring.GetLocation() - Prisoner->GetActorLocation()).GetSafeNormal2D();
	const double Wanted = (Kind == ERYShot::Dunk ? Rules->RunSpeed.Y : Rules->RunSpeed.X) * (bGuest ? 0.6 : 1.0);
	if ((Prisoner->GetVelocity() | ToRing) < Wanted || (FRotator(0.0, Prisoner->GetControlRotation().Yaw, 0.0).Vector() | ToRing) < 0.55)
	{
		return false;
	}
	// Nothing solid on the way
	FHitResult Wall;
	const FVector Low = Prisoner->GetActorLocation();
	return !Prisoner->GetWorld()->LineTraceSingleByObjectType(Wall, Low, FVector(Ring.GetLocation().X, Ring.GetLocation().Y, Low.Z) - ToRing * 40.0,
		FCollisionObjectQueryParams(ECC_WorldStatic), FCollisionQueryParams(SCENE_QUERY_STAT(HoopWay), false, Prisoner));
}

AHoopFlight* AHoopFlight::Start(ACH_Prisoner* Prisoner, ERYShot Kind)
{
	using namespace HoopFlightLocal;
	// Who: UCOMP_Sports::Server_Flight, his own body with the ball in his hands. How far: CanStart measures here. How often: he has to land first
	UCOMP_Stamina* Strength = Prisoner ? Prisoner->GetStaminaComponent() : nullptr;
	if (!Prisoner || !Prisoner->HasAuthority() || !CanStart(Prisoner, Kind))
	{
		return nullptr;
	}
	const AHoopFlight* Rules = GetDefault<AHoopFlight>();
	if (Strength && !Strength->TryExert(Kind == ERYShot::Dunk ? Rules->Energy.Y : Rules->Energy.X))
	{
		return nullptr;
	}
	UWorld* World = Prisoner->GetWorld();
	FTransform Ring;
	ABasketballScoreboard::FindRing(World, Prisoner->GetActorLocation(), Ring);
	const double HalfHeight = Prisoner->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Feet = Prisoner->GetActorLocation() - FVector(0.0, 0.0, HalfHeight);
	const FVector Local = Ring.InverseTransformPosition(Feet);
	// From which side he comes: never so far round that the board is in the way
	const double Side = FMath::ClampAngle(FMath::RadiansToDegrees(FMath::Atan2(Local.Y, Local.X)), -62.0, 62.0);
	const FVector Out = Ring.TransformVectorNoScale(FRotator(0.0, Side, 0.0).Vector());
	const FVector Under(Ring.GetLocation().X, Ring.GetLocation().Y, Feet.Z);

	FRYHoopFlight Way;
	Way.Who = Prisoner;
	Way.Kind = Kind;
	Way.From = Feet;
	Way.YawUp = static_cast<float>((-Out).Rotation().Yaw);
	const FVector Grip = RYHoopClips::HangGrip * SizeOf(Prisoner);
	if (Kind == ERYShot::Dunk)
	{
		const FVector Edge = Under + Out * (RYBasketHoop::RingRadius);
		Way.Top = Edge - FRotator(0.0, Way.YawUp, 0.0).RotateVector(FVector(Grip.X, Grip.Y, 0.0));
		Way.Top.Z = Ring.GetLocation().Z + RYBasketHoop::RingZ - Grip.Z;
		Way.YawLand = static_cast<float>(Ring.Rotator().Yaw); // to the court and whoever stands there
	}
	else
	{
		Way.Top = Under + Out * LayupBefore + FVector(0.0, 0.0, LayupRise);
		Way.YawLand = Way.YawUp;
	}
	// Down before the ring, where nobody stands
	const FCollisionShape Body = FCollisionShape::MakeCapsule(Prisoner->GetCapsuleComponent()->GetScaledCapsuleRadius(), HalfHeight - 4.0);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(HoopLand), false, Prisoner);
	Way.Land = Under + Out * 85.0;
	for (const double Far : { 85.0, 125.0, 60.0, 170.0, 215.0 })
	{
		const FVector Spot = Under + Out * Far;
		if (!World->OverlapBlockingTestByChannel(Spot + FVector(0.0, 0.0, HalfHeight + 4.0), FQuat::Identity, ECC_Pawn, Body, Params))
		{
			Way.Land = Spot;
			break;
		}
	}

	FActorSpawnParameters Spawn;
	Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AHoopFlight* New = World->SpawnActor<AHoopFlight>(AHoopFlight::StaticClass(), FTransform(Feet), Spawn);
	if (!New)
	{
		return nullptr;
	}
	Way.Began = New->ServerNow();
	New->Way = Way;
	New->RingMiddle = Ring.GetLocation() + FVector(0.0, 0.0, RYBasketHoop::RingZ);
	New->PlaceSeat();
	Prisoner->SitInSeat(New->Seat, ERYSeatPose::Stand);
	New->PlayBody();
	return New;
}

AHoopFlight* AHoopFlight::Debug_StartAt(ACH_Prisoner* Prisoner, bool bDunk, float HoldAt)
{
	FTransform Ring;
	if (!Prisoner || !ABasketballScoreboard::FindRing(Prisoner->GetWorld(), Prisoner->GetActorLocation(), Ring))
	{
		return nullptr;
	}
	AHoopFlight* New = Prisoner->GetWorld()->SpawnActor<AHoopFlight>();
	const FVector Out = Ring.GetUnitAxis(EAxis::X);
	const FVector Ground = Ring.GetLocation();
	New->Way.Who = Prisoner;
	New->Way.Kind = bDunk ? ERYShot::Dunk : ERYShot::Layup;
	New->Way.From = Ground + Out * 320.0;
	New->Way.YawUp = static_cast<float>((-Out).Rotation().Yaw);
	New->Way.YawLand = bDunk ? static_cast<float>(Out.Rotation().Yaw) : New->Way.YawUp;
	const FVector Grip = RYHoopClips::HangGrip * HoopFlightLocal::SizeOf(Prisoner);
	New->Way.Top = bDunk ? Ground + Out * RYBasketHoop::RingRadius - FRotator(0.0, New->Way.YawUp, 0.0).RotateVector(FVector(Grip.X, Grip.Y, 0.0)) + FVector(0.0, 0.0, RYBasketHoop::RingZ - Grip.Z)
		: Ground + Out * HoopFlightLocal::LayupBefore + FVector(0.0, 0.0, HoopFlightLocal::LayupRise);
	New->Way.Land = Ground + Out * 85.0;
	New->RingMiddle = Ground + FVector(0.0, 0.0, RYBasketHoop::RingZ);
	New->HeldAt = HoldAt;
	New->bLetGo = true;
	New->PlaceSeat();
	Prisoner->SitInSeat(New->Seat, ERYSeatPose::Stand);
	New->PlayBody();
	return New;
}

void AHoopFlight::GetPlace(float Age, FVector& OutFeet, float& OutYaw) const
{
	const HoopFlightLocal::FTimes& T = HoopFlightLocal::TimesOf(Way.Kind);
	const FVector From = Way.From, Top = Way.Top, Land = Way.Land;
	const FVector2D Run = FVector2D(Top) - FVector2D(From);
	const float YawRun = Run.SizeSquared() > 400.0 ? static_cast<float>(FMath::RadiansToDegrees(FMath::Atan2(Run.Y, Run.X))) : Way.YawUp;
	OutYaw = YawRun + FMath::FindDeltaAngleDegrees(YawRun, Way.YawUp) * FMath::SmoothStep(0.05f, T.Top * 0.8f, Age);
	const bool bDunkNow = Way.Kind == ERYShot::Dunk;
	if (Age < T.Drop)
	{
		const float U = FMath::Clamp(Age / (bDunkNow ? HoopFlightLocal::Arrive : T.Top), 0.f, 1.f);
		OutFeet = FMath::Lerp(From, Top, static_cast<double>(U * (1.35f - 0.35f * U)));
		const float Up = FMath::Clamp((Age - T.Off) / (T.Top - T.Off), 0.f, 1.f);
		const float Settle = bDunkNow ? FMath::Clamp((Age - HoopFlightLocal::Arrive) / (HoopFlightLocal::Hang - HoopFlightLocal::Arrive), 0.f, 1.f) : 1.f;
		OutFeet.Z = FMath::Lerp(From.Z, Top.Z + HoopFlightLocal::OverHang * (1.f - Settle * Settle), static_cast<double>(FMath::Sin(Up * UE_HALF_PI)));
	}
	else
	{
		const float Down = FMath::Clamp((Age - T.Drop) / (T.Land - T.Drop), 0.f, 1.f);
		OutFeet = FMath::Lerp(Top, Land, Down);
		OutFeet.Z = FMath::Lerp(Top.Z, Land.Z, static_cast<double>(Down * Down));
	}
	if (bDunkNow && Age > T.Drop)
	{
		OutYaw = Way.YawUp + FMath::FindDeltaAngleDegrees(Way.YawUp + 0.5f, Way.YawLand) * FMath::SmoothStep(T.Drop + 0.05f, HoopFlightLocal::PoseFrom, Age);
	}
}

void AHoopFlight::PlaceSeat()
{
	FVector Feet;
	float Yaw;
	GetPlace(GetAge(), Feet, Yaw);
	Seat->SetWorldLocationAndRotation(Feet, FRotator(0.f, Yaw, 0.f));
}

void AHoopFlight::OnRep_Way()
{
	PlaceSeat();
}

void AHoopFlight::PlayBody()
{
	ACH_Prisoner* Who = Way.Who;
	UAnimInstance* Anim = Who && Who->GetMesh() ? Who->GetMesh()->GetAnimInstance() : nullptr;
	UAnimSequence* Clip = Way.Kind == ERYShot::Dunk ? DunkAnim : LayupAnim;
	if (Anim && Clip)
	{
		Anim->PlaySlotAnimationAsDynamicMontage(Clip, TEXT("DefaultSlot"), HeldAt >= 0.f ? 0.f : 0.08f, 0.22f, HeldAt >= 0.f ? 0.0001f : 1.f, 1, -1.f, FMath::Min(GetAge(), Clip->GetPlayLength() - 0.05f));
		bPlayed = true;
	}
}

bool AHoopFlight::GetBallPlace(const ACH_Prisoner* Prisoner, float BallRadius, FTransform& Out)
{
	const AHoopFlight* Flight = Of(Prisoner);
	if (!Flight)
	{
		return false;
	}
	const FVector Local = RYHoopClips::BallAt(Flight->Way.Kind == ERYShot::Dunk, FMath::Min(Flight->GetAge(), HoopFlightLocal::TimesOf(Flight->Way.Kind).Release)) * HoopFlightLocal::SizeOf(Prisoner);
	Out = FTransform(Flight->Seat->GetComponentQuat(), Flight->Seat->GetComponentTransform().TransformPosition(Local));
	return true;
}

ERYAvatarMood AHoopFlight::GetMood() const
{
	const float Age = GetAge();
	if (!IsDunk())
	{
		return ERYAvatarMood::Calm;
	}
	return Age < HoopFlightLocal::Dunk.Drop ? ERYAvatarMood::Strain : Age > HoopFlightLocal::PoseFrom - 0.2f ? ERYAvatarMood::Angry : ERYAvatarMood::Laugh;
}

// ---------------------------------------------------------------------------------------------------------------------
// Its course

void AHoopFlight::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ACH_Prisoner* Who = Way.Who;
	const bool bOn = Who && Who->GetSeat() == Seat;
	if (HasAuthority() && HeldAt < 0.f && !bDone && (!bOn || Who->IsTased()))
	{
		Finish(); // knocked down, gone
		return;
	}
	if (!bOn || bDone)
	{
		GiveViewBack();
		return;
	}
	PlaceSeat();
	if (!bPlayed)
	{
		PlayBody();
	}
	TickView(DeltaSeconds);
	if (HasAuthority() && HeldAt < 0.f)
	{
		const HoopFlightLocal::FTimes& T = HoopFlightLocal::TimesOf(Way.Kind);
		if (!bLetGo && GetAge() >= T.Release)
		{
			LetGo();
		}
		if (GetAge() >= T.End)
		{
			Finish();
		}
	}
}

void AHoopFlight::LetGo()
{
	bLetGo = true;
	ACH_Prisoner* Who = Way.Who;
	ASportsBall* Ball = Cast<ASportsBall>(Who->GetCarriedActor());
	if (!Ball)
	{
		return; // stolen on the way
	}
	const bool bDunkNow = Way.Kind == ERYShot::Dunk;
	if (ASportsScoreboard* Board = ASportsScoreboard::MatchOf(Who))
	{
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			const UCharacterMovementComponent* Move = It->GetCharacterMovement();
			if (!Board->AreOpponents(Who, *It) || !Move || !Move->IsFalling() || FVector::Dist2D(It->GetActorLocation(), Who->GetActorLocation()) > BlockRange)
			{
				continue;
			}
			if (FMath::FRand() < (bDunkNow ? BlockChance.Y : BlockChance.X))
			{
				const FVector Away = FRotator(0.0, Way.YawUp + 180.0 + FMath::FRandRange(-55.0, 55.0), 0.0).Vector();
				Ball->KnockOut(Who, Away * 520.0 + FVector(0.0, 0.0, 160.0), *It);
				Board->NoteBlock(*It);
				return;
			}
		}
	}
	FTransform InHand;
	GetBallPlace(Who, Ball->BallRadius, InHand);
	Ball->PutInRing(Who, Way.Kind, InHand.GetLocation(), RingMiddle, Way.From);
}

void AHoopFlight::EndPose()
{
	if (HasAuthority() && IsDunk() && GetAge() > HoopFlightLocal::Dunk.Land + 0.35f)
	{
		Finish();
	}
}

void AHoopFlight::Finish()
{
	if (bDone)
	{
		return;
	}
	bDone = true;
	ACH_Prisoner* Who = Way.Who;
	if (Who && Who->GetSeat() == Seat)
	{
		Who->LeaveSeat();
	}
	GiveViewBack();
	SetLifeSpan(1.5f); // the news that he stands again gets there first
}

// ---------------------------------------------------------------------------------------------------------------------
// His own view

void AHoopFlight::TickView(float DeltaSeconds)
{
	ACH_Prisoner* Who = Way.Who;
	AController* Mine = Who->IsLocallyControlled() && HeldAt < 0.f ? Who->GetController() : nullptr;
	if (!Mine)
	{
		return;
	}
	const FRotator Behind(-9.0, Way.YawUp, 0.0), Before(-5.0, Way.YawLand + 180.0, 0.0);
	if (!bHasView)
	{
		bHasView = true;
		bWasThird = Who->IsThirdPerson();
		if (!bWasThird)
		{
			Who->ToggleCameraPerspective();
		}
		View = FRotator(Mine->GetControlRotation().Pitch, Mine->GetControlRotation().Yaw, 0.0);
	}
	const FRotator Wanted = IsDunk() && GetAge() > HoopFlightLocal::Dunk.Drop ? Before : Behind;
	View = FMath::RInterpTo(View, Wanted, DeltaSeconds, 5.f);
	Mine->SetControlRotation(View);
}

void AHoopFlight::GiveViewBack()
{
	if (!bHasView)
	{
		return;
	}
	bHasView = false;
	ACH_Prisoner* Who = Way.Who;
	if (!Who || !Who->IsLocallyControlled())
	{
		return;
	}
	if (!bWasThird && Who->IsThirdPerson())
	{
		Who->ToggleCameraPerspective();
	}
	if (AController* Mine = Who->GetController(); Mine && !Who->IsTased())
	{
		Mine->SetControlRotation(FRotator(0.0, bWasThird ? View.Yaw : static_cast<double>(Way.YawLand), 0.0));
	}
}

void AHoopFlight::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	GiveViewBack();
	Super::EndPlay(EndPlayReason);
}
