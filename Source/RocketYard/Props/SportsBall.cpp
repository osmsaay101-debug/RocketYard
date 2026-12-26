#include "Props/SportsBall.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "Environment/SeaWaterVolume.h"
#include "Kismet/GameplayStatics.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/RYFirstPersonHands.h"
#include "Sports/FootballScoreboard.h"
#include "Sports/HoopFlight.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"

namespace
{
	// SM_Dorm_Hoop's origin is on the ground under the middle of the ring
	const FName BallHoopTag(TEXT("RY_Hoop"));
	constexpr float HoopRingZ = 305.f;
	constexpr float HoopNetLength = 42.f;
	constexpr float HoopRingRadius = 22.5f;
	constexpr float HandsMeshRadius = 12.f; // the ball SM_Prisoner_V3_FPArms_Ball was modelled around
	constexpr float WidestAtArm = 16.f; // a bigger ball is held no further from the eyes than one of this radius
}

ASportsBall::ASportsBall()
{
	PrimaryActorTick.bCanEverTick = true;
	// After the characters have moved and posed, so a held ball does not lag behind the hands
	PrimaryActorTick.TickGroup = TG_PostPhysics;
	bReplicates = true;
	SetReplicatingMovement(true);
	SetNetUpdateFrequency(60.f);
	SetMinNetUpdateFrequency(10.f);

	Body = CreateDefaultSubobject<USphereComponent>(TEXT("Body"));
	Body->InitSphereRadius(BallRadius);
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Body->SetCollisionObjectType(ECC_PhysicsBody);
	Body->SetCollisionResponseToAllChannels(ECR_Block);
	Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore); // bodies move the ball through TouchBodies: no tripping over it
	Body->SetCollisionResponseToChannel(ECC_Visibility, ECR_Ignore);
	Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->CanCharacterStepUpOn = ECB_No;
	Body->BodyInstance.bUseCCD = true; // 20 m/s against thin posts and fences
	Body->SetNotifyRigidBodyCollision(true);
	Body->SetLinearDamping(0.35f);
	Body->SetAngularDamping(0.6f);
	SetRootComponent(Body);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Body);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetCanEverAffectNavigation(false);

	Hands = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Hands"));
	Hands->SetupAttachment(Body);
	Hands->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Hands->SetCanEverAffectNavigation(false);
	Hands->SetCastShadow(false);
	Hands->SetVisibility(false);
}

void ASportsBall::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	Visual->SetStaticMesh(BallMesh);
	Hands->SetStaticMesh(HandsMesh);
	ApplySize();
}

void ASportsBall::ApplySize()
{
	if (BallType == ESportsBallType::Football)
	{
		BallRadius = FootballRadius;
	}
	Body->SetSphereRadius(BallRadius);
	if (BallMesh)
	{
		// the drawn ball is always as big as the physical one
		Visual->SetRelativeScale3D(FVector(BallRadius / FMath::Max(1.f, static_cast<float>(BallMesh->GetBoundingBox().GetExtent().GetMax()))));
	}
	Hands->SetRelativeScale3D(FVector(BallRadius / HandsMeshRadius));
}

void ASportsBall::BeginPlay()
{
	Super::BeginPlay();

	ApplySize(); // a placed ball is loaded with the size it was saved with, without its construction
	if (HasAuthority() && !GetAttachParentActor())
	{
		RiseFromGround();
	}
	Home = GetActorTransform();
	if (NetTime < 0.0) // the server's first position can arrive before this
	{
		NetLocation = Home.GetLocation();
		NetRotation = Home.GetRotation();
	}

	if (!HasAuthority())
	{
		return; // a client's copy never simulates: it follows OnRep_ReplicatedMovement
	}

	BallMaterial = NewObject<UPhysicalMaterial>(this);
	BallMaterial->Friction = 0.6f;
	BallMaterial->Restitution = Bounciness;
	BallMaterial->bOverrideRestitutionCombineMode = true;
	BallMaterial->RestitutionCombineMode = EFrictionCombineMode::Max;
	Body->SetPhysMaterialOverride(BallMaterial);
	Body->SetMassOverrideInKg(NAME_None, 0.5f);
	Body->OnComponentHit.AddDynamic(this, &ASportsBall::OnBodyHit);
	Body->SetSimulatePhysics(true);

	if (BallType == ESportsBallType::Basketball)
	{
		TArray<AActor*> Found;
		UGameplayStatics::GetAllActorsWithTag(this, BallHoopTag, Found);
		Hoops.Append(Found);
	}
}

void ASportsBall::RiseFromGround()
{
	const FVector At = GetActorLocation();
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(BallRise), false, this);
	FHitResult Ground;
	if (GetWorld()->SweepSingleByChannel(Ground, At + FVector(0.0, 0.0, BallRadius), At, FQuat::Identity, ECC_PhysicsBody, FCollisionShape::MakeSphere(BallRadius), Params)
		&& !Ground.bStartPenetrating)
	{
		SetActorLocation(Ground.Location, false, nullptr, ETeleportType::TeleportPhysics);
	}
}

ACH_Prisoner* ASportsBall::GetHolder() const
{
	return Cast<ACH_Prisoner>(GetAttachParentActor());
}

ASportsBall* ASportsBall::FindInReach(const ACH_Prisoner* Prisoner, float ExtraReach)
{
	UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	if (!World)
	{
		return nullptr;
	}
	const FVector From = Prisoner->GetActorLocation();
	const FVector Facing = FRotator(0.f, Prisoner->GetControlRotation().Yaw, 0.f).Vector();

	ASportsBall* Best = nullptr;
	float BestDist = MAX_flt;
	for (TActorIterator<ASportsBall> It(World); It; ++It)
	{
		if (It->GetAttachParentActor())
		{
			continue;
		}
		const FVector To = It->GetActorLocation() - From;
		const float Dist = To.Size2D();
		if (Dist > It->Reach + ExtraReach || Dist >= BestDist || FMath::Abs(To.Z) > 170.f)
		{
			continue;
		}
		if (Dist > 70.f + ExtraReach && (Facing | To.GetSafeNormal2D()) < 0.2f)
		{
			continue; // behind the back
		}
		FCollisionQueryParams Params(SCENE_QUERY_STAT(BallReach), false, Prisoner);
		Params.AddIgnoredActor(*It);
		if (World->LineTraceTestByChannel(From, It->GetActorLocation(), ECC_Visibility, Params))
		{
			continue; // behind a wall
		}
		Best = *It;
		BestDist = Dist;
	}
	return Best;
}

void ASportsBall::SetBallVelocity(const FVector& Velocity)
{
	Body->WakeRigidBody();
	Body->SetPhysicsLinearVelocity(Velocity);
}

void ASportsBall::Kick(const ACH_Prisoner* Kicker, float Charge)
{
	if (!HasAuthority() || !Kicker || GetAttachParentActor() || !Body->IsSimulatingPhysics())
	{
		return;
	}
	const float Strength = FMath::Clamp(Charge, 0.f, 1.f);
	const FVector Velocity = GetKick(Kicker, Charge);

	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Kicker;
	IgnoreUntil = Now + 0.4;
	LastTouchTime = Now;
	LetGoBy = nullptr;
	Dribbler = nullptr;
	bPassFlies = false;
	NoteTouch(const_cast<ACH_Prisoner*>(Kicker));
	SetBallVelocity(Velocity);
	// rolls forward about the axis across the kick
	Body->SetPhysicsAngularVelocityInDegrees(FVector::CrossProduct(FVector::UpVector, Velocity).GetSafeNormal() * FMath::Lerp(700.f, 1400.f, Strength));
	Multicast_Sound(static_cast<uint8>(EBallSound::Kick), FMath::Lerp(0.6f, 1.f, Strength));
}

FVector ASportsBall::GetKick(const ACH_Prisoner* Kicker, float Charge) const
{
	const FRotator Look = Kicker->GetControlRotation();
	// Looking down at the ball keeps it low, straight ahead lifts it a little, looking up lobs it
	const float Strength = FMath::Clamp(Charge, 0.f, 1.f);
	const float Lift = FMath::Clamp(FRotator::NormalizeAxis(Look.Pitch) + FMath::Lerp(8.f, 14.f, Strength), FMath::Lerp(1.f, 5.f, Strength), 42.f);
	return FRotator(Lift, Look.Yaw, 0.f).Vector() * FMath::Lerp(SoftShotSpeed, KickSpeed, Strength) + Kicker->GetVelocity() * FVector(0.3, 0.3, 0.0);
}

void ASportsBall::GetThrow(const ACH_Prisoner* Thrower, float Charge, FVector& OutFrom, FVector& OutVelocity) const
{
	const FVector Eye = Thrower->GetActorLocation() + FVector(0.f, 0.f, Thrower->BaseEyeHeight);
	const FVector Dir = Thrower->GetControlRotation().Vector();

	// Let go a little before the face, never inside a wall
	FVector From = Eye + Dir * 55.f + FVector(0.f, 0.f, 6.f);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BallThrow), false, Thrower);
	Params.AddIgnoredActor(this);
	FHitResult Wall;
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	if (GetWorld()->SweepSingleByObjectType(Wall, Eye, From, FQuat::Identity, Solid, FCollisionShape::MakeSphere(BallRadius), Params))
	{
		From = Wall.bStartPenetrating ? Eye : FVector(Wall.Location);
	}
	const float Speed = FMath::Lerp(MinThrowSpeed, MaxThrowSpeed, FMath::Clamp(Charge, 0.f, 1.f));
	OutFrom = From;
	OutVelocity = Dir * Speed + FVector(0.f, 0.f, Speed * ThrowLift) + Thrower->GetVelocity() * FVector(0.5f, 0.5f, 0.f);
}

void ASportsBall::LeaveHands(ACH_Prisoner* Holder, const FVector& From)
{
	Holder->GetCarryComponent()->Server_DropCarriedActor();
	SetActorLocation(From, false, nullptr, ETeleportType::TeleportPhysics);
	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Holder;
	IgnoreUntil = Now + 0.5;
	LastTouchTime = Now;
}

void ASportsBall::Throw(ACH_Prisoner* Thrower, float Charge, float Spread)
{
	if (!HasAuthority() || !Thrower || GetHolder() != Thrower)
	{
		return;
	}
	FVector From, Velocity;
	GetThrow(Thrower, Charge, From, Velocity);
	LeaveHands(Thrower, From);
	NoteShot(Thrower, ERYShot::Throw, Thrower->GetActorLocation());
	if (Spread > 0.f)
	{
		Velocity = FMath::VRandCone(Velocity.GetSafeNormal(), FMath::DegreesToRadians(Spread)) * Velocity.Size();
	}
	SetBallVelocity(Velocity);
	// back spin, as a real shot has
	Body->SetPhysicsAngularVelocityInDegrees(FVector::CrossProduct(Velocity, FVector::UpVector).GetSafeNormal() * 500.f);
}

void ASportsBall::NoteShot(ACH_Prisoner* By, ERYShot Kind, const FVector& From)
{
	LetGoBy = By;
	bPassFlies = false;
	NoteTouch(By);
	Shot.By = By;
	Shot.Kind = Kind;
	Shot.From = From;
	Shot.At = GetActorLocation();
}

void ASportsBall::PutInRing(ACH_Prisoner* Holder, ERYShot Kind, const FVector& At, const FVector& Ring, const FVector& ShotFrom)
{
	if (!HasAuthority() || !Holder || GetHolder() != Holder)
	{
		return;
	}
	Holder->GetCarryComponent()->Server_DropCarriedActor();
	const bool bDunk = Kind == ERYShot::Dunk;
	const FVector Start = bDunk ? FVector(Ring.X, Ring.Y, FMath::Max(At.Z, Ring.Z + 6.0)) : At;
	SetActorLocation(Start, false, nullptr, ETeleportType::TeleportPhysics);
	NoteShot(Holder, Kind, ShotFrom);
	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Holder;
	IgnoreUntil = Now + (bDunk ? 1.2 : 0.9);
	LastTouchTime = Now;
	if (bDunk)
	{
		SetBallVelocity(FVector(0.0, 0.0, -520.0));
		Multicast_Sound(static_cast<uint8>(EBallSound::Metal), 1.f);
		return;
	}
	Lob.From = Start;
	Lob.To = Ring + FVector(0.0, 0.0, BallRadius + 6.0);
	Lob.Rise = FMath::Max(20.f, static_cast<float>(Lob.To.Z - Start.Z) * 0.5f + 35.f); // over the edge of the ring
	Lob.Time = 0.f;
}

void ASportsBall::KnockOut(ACH_Prisoner* Holder, const FVector& Velocity, const ACH_Prisoner* By)
{
	if (!HasAuthority() || !Holder || GetHolder() != Holder)
	{
		return;
	}
	HolderSpot = Holder->GetActorLocation();
	Holder->GetCarryComponent()->Server_DropCarriedActor();
	PutDownSafely();
	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Holder;
	IgnoreUntil = Now + 0.6;
	LastTouchTime = Now;
	Shot.By = nullptr; // whatever it falls into now, nobody has thrown it
	LetGoBy = nullptr;
	LastBy = const_cast<ACH_Prisoner*>(By);
	SetBallVelocity(Velocity);
	Multicast_Sound(static_cast<uint8>(EBallSound::Bounce), 0.9f);
	ForceNetUpdate();
}

bool ASportsBall::TickLob(float DeltaSeconds)
{
	if (Lob.Time < 0.f)
	{
		return false;
	}
	Lob.Time += DeltaSeconds;
	const float Part = FMath::Min(1.f, Lob.Time / Lob.Length);
	FVector Here = FMath::Lerp(Lob.From, Lob.To, Part);
	Here.Z += Lob.Rise * 4.f * Part * (1.f - Part);
	const FVector Velocity = (Here - GetActorLocation()) / FMath::Max(DeltaSeconds, 0.004f);
	SetActorLocation(Here, false, nullptr, ETeleportType::TeleportPhysics);
	if (Part >= 1.f)
	{
		Lob.Time = -1.f;
		SetBallVelocity(FVector(0.0, 0.0, -200.0));
	}
	else
	{
		SetBallVelocity(Velocity);
	}
	return true;
}

void ASportsBall::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	else if (!GetAttachParentActor() && NetTime >= 0.0)
	{
		FollowServer(DeltaSeconds);
	}

	UpdateVisual();
}

void ASportsBall::FollowServer(float DeltaSeconds)
{
	// The server's last position, moved on with its last speed for the time since then and for the way here. Beside the
	// own body the way back counts too: that body is already further on this machine than on the server.
	float Delay = 0.f;
	const APlayerController* PC = GetWorld()->GetFirstPlayerController();
	if (PC && PC->PlayerState)
	{
		const APawn* Own = PC->GetPawn();
		const bool bBesideMe = Own && FVector::DistSquared(Own->GetActorLocation(), NetLocation) < FMath::Square(300.f);
		Delay = PC->PlayerState->GetPingInMilliseconds() * 0.001f * (bBesideMe ? 1.f : 0.5f);
	}
	const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - NetTime);
	const float Age = FMath::Min(Since, 0.15f) + FMath::Min(Delay, 0.2f);
	FVector Target = NetLocation + NetVelocity * Age;
	Target.Z = NetLocation.Z + NetVelocity.Z * FMath::Min(Age, 0.06f); // a bounce cannot be foreseen: not through the ground

	const FVector Here = GetActorLocation();
	if (FVector::DistSquared(Here, Target) > FMath::Square(400.f))
	{
		SetActorLocationAndRotation(Target, NetRotation);
		return;
	}
	// Goes along at the ball's own speed; only what is left is blended away, so a rolling ball does not trail behind
	const FVector Carried = Since < 0.15f ? FVector(Here + NetVelocity * DeltaSeconds) : Here;
	SetActorLocationAndRotation(FMath::VInterpTo(Carried, Target, DeltaSeconds, 14.f), FMath::QInterpTo(GetActorQuat(), NetRotation, DeltaSeconds, 18.f));
}

void ASportsBall::PostNetReceive()
{
	Super::PostNetReceive();
	// The engine switches the physics of a client's copy on with the first update it gets
	if (!HasAuthority() && Body->IsSimulatingPhysics())
	{
		Body->SetSimulatePhysics(false);
	}
}

void ASportsBall::OnRep_ReplicatedMovement()
{
	// Not Super: it would switch this copy's own physics on
	const FRepMovement& Rep = GetReplicatedMovement();
	NetLocation = Rep.Location;
	NetVelocity = Rep.LinearVelocity;
	NetRotation = Rep.Rotation.Quaternion();
	NetTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

bool ASportsBall::CanKeepHolding(const ACH_Prisoner* Holder) const
{
	const URYTactileComponent* Tactile = Holder->GetTactileComponent();
	return Holder->GetCarriedActor() == this && !Holder->IsTased() && !Holder->IsGettingUp() && (!Holder->IsSeated() || AHoopFlight::Of(Holder)) && !Holder->IsAdminSpectating()
		&& Holder->GetEquippedToolSlot() == 0 && !Holder->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation());
}

void ASportsBall::ServerTick(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (ACH_Prisoner* Holder = GetHolder())
	{
		LastTouchTime = Now;
		LostTime = 0.f;
		HolderSpot = Holder->GetActorLocation();
		LetGoBy = Holder;
		NoteTouch(Holder);
		Dribbler = nullptr;
		bPassFlies = false;
		Lob.Time = -1.f;
		if (!CanKeepHolding(Holder))
		{
			if (Holder->GetCarriedActor() == this)
			{
				Holder->GetCarryComponent()->Server_DropCarriedActor();
			}
			else
			{
				DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
			}
			PutDownSafely();
		}
		return;
	}
	if (!Body->IsSimulatingPhysics())
	{
		PutDownSafely(); // the holder left the game with the ball in the hands
	}

	if (!TickLob(DeltaSeconds))
	{
		TickPass(DeltaSeconds);
		if (GetAttachParentActor())
		{
			return; // caught
		}
		TouchBodies();
		KeepAtFeet(DeltaSeconds);
		PassThroughNet(DeltaSeconds);
	}

	const FVector At = GetActorLocation();
	const float FromHome = FVector::Dist(At, Home.GetLocation());
	const bool bLost = FromHome > HomeRadius || At.Z < USeaWaterLibrary::GetSeaLevelZ(this);
	LostTime = bLost ? LostTime + DeltaSeconds : 0.f;
	if (LostTime > 3.f || (Now - LastTouchTime > ReturnAfter && FromHome > 300.f))
	{
		GoHome();
	}
}

void ASportsBall::DropFrom(ACH_Prisoner* Holder)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only the ball in his own hands
	if (HasAuthority() && Holder && Holder->GetCarriedActor() == this)
	{
		HolderSpot = Holder->GetActorLocation();
		Holder->GetCarryComponent()->Server_DropCarriedActor();
		PutDownSafely();
		ForceNetUpdate();
	}
}

void ASportsBall::PutDownSafely()
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BallPutDown), false, this);
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	FHitResult Wall;
	if (GetWorld()->SweepSingleByObjectType(Wall, HolderSpot, GetActorLocation(), FQuat::Identity, Solid, FCollisionShape::MakeSphere(BallRadius), Params))
	{
		SetActorLocation(Wall.bStartPenetrating ? HolderSpot : FVector(Wall.Location), false, nullptr, ETeleportType::TeleportPhysics);
	}
	if (!Body->IsSimulatingPhysics())
	{
		Body->SetSimulatePhysics(true);
	}
	SetBallVelocity(FVector::ZeroVector);
	Shot.By = nullptr; // laid down is not thrown
}

void ASportsBall::GoHome()
{
	PutOnSpot(Home.GetLocation() - FVector(0.f, 0.f, BallRadius));
}

void ASportsBall::PutOnSpot(const FVector& Ground)
{
	if (!HasAuthority() || GetAttachParentActor())
	{
		return;
	}
	LostTime = 0.f;
	LastTouchTime = GetWorld()->GetTimeSeconds();
	LetGoBy = LastBy = nullptr;
	Shot.By = nullptr;
	Dribbler = PassFrom = PassFor = nullptr;
	bPassFlies = false;
	Lob.Time = -1.f;
	SetActorLocationAndRotation(Ground + FVector(0.f, 0.f, BallRadius + 5.f), Home.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	SetBallVelocity(FVector::ZeroVector);
	Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
}

void ASportsBall::TouchBodies()
{
	const double Now = GetWorld()->GetTimeSeconds();
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const ACharacter* Person = *It;
		const UCapsuleComponent* Capsule = Person->GetCapsuleComponent();
		if (!Capsule || !Capsule->IsQueryCollisionEnabled() || (Person == IgnoredBody.Get() && Now < IgnoreUntil))
		{
			continue;
		}
		const float PersonRadius = Capsule->GetScaledCapsuleRadius();
		const float HalfShaft = Capsule->GetScaledCapsuleHalfHeight_WithoutHemisphere();
		const FVector Center = Capsule->GetComponentLocation();
		const FVector Ball = Body->GetComponentLocation();
		const float Up = Ball.Z - Center.Z;
		if (FMath::Abs(Up) > HalfShaft + PersonRadius + BallRadius)
		{
			continue;
		}
		FVector Away = Ball - (Center + FVector(0.f, 0.f, FMath::Clamp(Up, -HalfShaft, HalfShaft)));
		if (Up < -HalfShaft)
		{
			Away.Z = 0.f; // at the feet the body counts as upright, so the ball is never pressed into the ground
		}
		const float Dist = Away.Size();
		const float Touch = PersonRadius + BallRadius + 3.f;
		if (Dist > Touch)
		{
			continue;
		}
		const FVector Normal = Dist > 1.f ? Away / Dist : Person->GetActorForwardVector();

		const FVector PersonVelocity = Person->GetVelocity();
		const FVector PersonDir = PersonVelocity.GetSafeNormal2D();
		const float PersonSpeed = PersonVelocity.Size2D();
		const FVector Velocity = Body->GetPhysicsLinearVelocity();
		const float Into = (Velocity - PersonVelocity) | Normal;
		FVector Wanted = Velocity;
		const bool bAtWall = Now - WallTime < 0.12;
		ACH_Prisoner* Prisoner = const_cast<ACH_Prisoner*>(Cast<ACH_Prisoner>(Person));
		if (BallType == ESportsBallType::Football && Prisoner && bPassFlies && PassFor == Prisoner)
		{
			// G-188: the pass was for him: it stops at his feet
			bPassFlies = false;
			Dribbler = Prisoner;
			Wanted = PersonVelocity * FVector(1.0, 1.0, 0.0) + FVector(0.0, 0.0, FMath::Min(Velocity.Z, -60.0));
			Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
			Multicast_Sound(static_cast<uint8>(EBallSound::Bounce), 0.3f);
		}
		else if (PersonSpeed > 30.f && (PersonDir | Normal) > 0.1f)
		{
			if (Prisoner && Prisoner->GetEquippedToolSlot() == 0)
			{
				Dribbler = Prisoner;
			}
			// Walking into it: the ball goes along, mostly where the body goes, a bit faster than the body
			const FVector Dir = (PersonDir * 0.65f + Normal.GetSafeNormal2D() * 0.35f).GetSafeNormal2D();
			const float Speed = PersonSpeed * DribbleLead + 40.f;
			if ((Velocity | Dir) < Speed)
			{
				Wanted = Dir * Speed + FVector(0.f, 0.f, Velocity.Z);
				if (const float IntoWall = Wanted | WallNormal; bAtWall && IntoWall < 0.f)
				{
					Wanted -= WallNormal * IntoWall; // along the wall, not into it again and again
				}
				LastPushTime = Now;
			}
		}
		else if (Into < 0.f)
		{
			// It flies or rolls into somebody: bounces off a little
			Wanted = Velocity - Normal * Into * 1.35f;
			if (Into < -250.f)
			{
				Multicast_Sound(static_cast<uint8>(EBallSound::Bounce), FMath::Clamp(-Into / 1200.f, 0.2f, 1.f));
			}
		}
		if (Dist < Touch - 3.f)
		{
			FVector Out = Normal * (Touch - 3.f - Dist);
			if (const float IntoWall = Out | WallNormal; bAtWall && IntoWall < 0.f)
			{
				Out -= WallNormal * IntoWall;
			}
			SetActorLocation(Ball + Out, true, nullptr, ETeleportType::TeleportPhysics);
		}
		if (!Wanted.Equals(Velocity, 1.f))
		{
			LastTouchTime = Now;
			LetGoBy = nullptr;
			if (Prisoner)
			{
				NoteTouch(Prisoner);
			}
			if (Dribbler != Prisoner)
			{
				Dribbler = nullptr;
			}
			SetBallVelocity(Wanted);
		}
	}
}

void ASportsBall::PassThroughNet(float DeltaSeconds)
{
	for (const AActor* Hoop : Hoops)
	{
		if (!IsValid(Hoop))
		{
			continue;
		}
		const FVector Local = Hoop->GetActorTransform().InverseTransformPosition(GetActorLocation());
		if (Local.Size2D() > HoopRingRadius || Local.Z > HoopRingZ || Local.Z < HoopRingZ - HoopNetLength)
		{
			continue;
		}
		FVector Velocity = Body->GetPhysicsLinearVelocity();
		if (Velocity.Z < 0.f)
		{
			const float Keep = FMath::Exp(-14.f * DeltaSeconds);
			Velocity.X *= Keep;
			Velocity.Y *= Keep;
			Velocity.Z = FMath::Max(Velocity.Z, -330.f);
			SetBallVelocity(Velocity);
		}
	}
}

void ASportsBall::OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	const float Change = NormalImpulse.Size() / FMath::Max(0.01f, Body->GetMass()); // speed the hit took or gave, cm/s
	const bool bHoop = OtherActor && OtherActor->ActorHasTag(BallHoopTag);
	const bool bGoal = OtherActor && OtherActor->ActorHasTag(RYFootballGoal::Tag);

	const FVector InGoal = bGoal ? OtherActor->GetActorTransform().InverseTransformPosition(GetActorLocation()) : FVector::ZeroVector;
	if (bGoal && InGoal.Y < -BallRadius)
	{
		// Behind the line it is the net: it catches the ball instead of throwing it back. On top of it (G-151) only the fall is caught, so it rolls off
		if (InGoal.Z < RYFootballGoal::BarZ)
		{
			if (Change > 30.f) // not when it only lies against it: it can be kicked out again
			{
				const FVector FromNet = (GetActorLocation() - Hit.ImpactPoint).GetSafeNormal();
				const FVector Velocity = Body->GetPhysicsLinearVelocity();
				SetBallVelocity((Velocity - FromNet * FMath::Max(0.0, Velocity | FromNet) * NetCatch) * FVector(0.3f, 0.3f, 0.8f));
			}
		}
		else if (Change > 120.f)
		{
			SetBallVelocity(Body->GetPhysicsLinearVelocity() * FVector(0.7f, 0.7f, 0.3f));
		}
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const FVector FromWall = (GetActorLocation() - Hit.ImpactPoint).GetSafeNormal();
	const bool bWall = FMath::Abs(FromWall.Z) < 0.5f;
	if (bWall)
	{
		WallNormal = FromWall.GetSafeNormal2D();
		WallTime = Now;
	}
	if (bWall && Now - LastPushTime < 0.2)
	{
		return; // squeezed between a body and the wall: no rattling
	}
	if (Change > 120.f && Now >= NextSoundTime)
	{
		NextSoundTime = Now + 0.09;
		Multicast_Sound(static_cast<uint8>(bHoop || bGoal ? EBallSound::Metal : EBallSound::Bounce), FMath::Clamp(Change / 1400.f, 0.08f, 1.f));
	}
}

void ASportsBall::Multicast_Sound_Implementation(uint8 Kind, float Strength)
{
	const EBallSound Which = static_cast<EBallSound>(Kind);
	USoundBase* Sound = MetalSound;
	if (Which != EBallSound::Metal)
	{
		const TArray<TObjectPtr<USoundBase>>& List = Which == EBallSound::Kick ? KickSounds : BounceSounds;
		Sound = List.Num() > 0 ? List[FMath::RandHelper(List.Num())].Get() : nullptr;
	}
	if (Sound && GetNetMode() != NM_DedicatedServer)
	{
		UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorLocation(), FMath::Clamp(Strength, 0.f, 1.f), FMath::FRandRange(0.95f, 1.06f), 0.f, SoundAttenuation);
	}
}

void ASportsBall::UpdateVisual()
{
	ACH_Prisoner* Holder = GetHolder();
	const bool bOwnView = Holder && Holder->IsLocallyControlled() && !Holder->IsThirdPerson();
	TickBounce(Holder);
	URYFirstPersonHands::TickBeforeHandsOf(*this, BeforeHandsOf, bOwnView ? Holder : nullptr);
	// G-55: the living hands hold it; the static pair is only the stand-in while their mesh is missing
	URYFirstPersonHands* LivingHands = bOwnView && Holder->GetFirstPersonHands() && Holder->GetFirstPersonHands()->IsUsable() ? Holder->GetFirstPersonHands() : nullptr;
	const bool bStaticHands = bOwnView && !LivingHands;
	if (Hands->IsVisible() != bStaticHands)
	{
		if (bStaticHands)
		{
			Hands->SetMaterial(0, Holder->GetArmMaterial()); // G-50: the holder's own skin and sleeves
		}
		Hands->SetVisibility(bStaticHands);
	}
	if (!Holder)
	{
		if (bWasHeld)
		{
			bWasHeld = false;
			Visual->SetRelativeLocationAndRotation(FVector::ZeroVector, FRotator::ZeroRotator);
		}
		return;
	}
	bWasHeld = true;
	NetTime = -1.0; // a position from before the pick-up must not pull the ball back after the throw

	if (bOwnView)
	{
		// Own view: in front of the camera; charging pulls it back and up
		const float Charge = Holder->GetInteractionComponent()->GetBallCharge();
		const float Arm = FMath::Min(BallRadius, WidestAtArm);
		FVector Offset(Arm * (4.1f - 0.7f * Charge), 0.f, -BallRadius - Arm * (0.75f - 0.25f * Charge));
		if (Charge >= 1.f)
		{
			Offset += FMath::VRand() * 0.25f; // full power: the hands tremble
		}
		FVector Eye, TraceEnd;
		Holder->GetInteractionTrace(Eye, TraceEnd);
		const FTransform View(Holder->GetControlRotation(), Eye);
		FVector At = View.TransformPosition(Offset);
		FCollisionQueryParams Params(SCENE_QUERY_STAT(BallHeld), false, Holder);
		Params.AddIgnoredActor(this);
		FHitResult Wall;
		if (GetWorld()->SweepSingleByObjectType(Wall, Eye, At, FQuat::Identity, FCollisionObjectQueryParams(ECC_TO_BITFIELD(ECC_WorldStatic)),
			FCollisionShape::MakeSphere(BallRadius), Params) && !Wall.bStartPenetrating)
		{
			At = FMath::Lerp(Eye, At, FMath::Max(Wall.Time, 0.6f)); // close to a wall: the ball is held nearer, not inside it
		}
		FVector Palm = At;
		if (BounceSide > 0.f)
		{
			FVector Beside;
			GetBouncePlace(Holder, true, Beside, Palm);
			At = FMath::Lerp(At, Beside, static_cast<double>(FMath::SmoothStep(0.f, 1.f, BounceSide)));
		}
		const FTransform InView(FRotator(14.f * Charge, 0.f, 0.f).Quaternion(), View.InverseTransformPosition(At));
		// G-148: on the camera as it still stands. It turns to where he looks only after all ticks and takes along what hangs on it, the hands and this
		const USceneComponent* Camera = Holder->GetFirstPersonHands() ? Holder->GetFirstPersonHands()->GetAttachParent() : nullptr;
		const FTransform Drawn = InView * FTransform(Camera ? Camera->GetComponentQuat() : View.GetRotation(), Eye);
		Visual->SetWorldLocationAndRotation(Drawn.GetLocation(), Drawn.GetRotation() * FRotator(0.f, 35.f, 0.f).Quaternion());
		if (LivingHands && BounceSide > 0.45f)
		{
			LivingHands->HoldBounce(View.InverseTransformPosition(Palm), View.InverseTransformVectorNoScale(FVector::DownVector),
				View.InverseTransformVectorNoScale(FRotator(-12.0, Holder->GetControlRotation().Yaw - 12.0, 0.0).Vector())); // G-188
		}
		else if (LivingHands)
		{
			LivingHands->HoldBetweenHands(InView, FVector(BallRadius), 1.f, true);
		}
		else
		{
			Hands->SetWorldLocationAndRotation(Drawn.GetLocation(), Drawn.GetRotation() * FRotator(0.f, -90.f, 0.f).Quaternion());
		}
	}
	else if (FTransform InFlight; AHoopFlight::GetBallPlace(Holder, BallRadius, InFlight))
	{
		Visual->SetWorldTransform(FTransform(InFlight.GetRotation(), InFlight.GetLocation(), Visual->GetComponentScale())); // G-179
	}
	else if (Holder->GetMesh())
	{
		FTransform At = Holder->GetCarryComponent()->HoldInBodyHands(FVector(BallRadius)); // G-61
		if (BounceSide > 0.f) // G-188
		{
			const float Part = FMath::SmoothStep(0.f, 1.f, BounceSide);
			FVector Beside, Palm;
			GetBouncePlace(Holder, false, Beside, Palm);
			At.SetLocation(FMath::Lerp(At.GetLocation(), Beside, static_cast<double>(Part)));
			Holder->GetCarryComponent()->BounceInBodyHand(Palm, Part);
		}
		At.SetScale3D(Visual->GetComponentScale());
		Visual->SetWorldTransform(At);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// G-188: passes

namespace BallPassLocal
{
	/** A pass that has not come to him after this long is nobody's any more (s) */
	constexpr double Longest = 4.0;
	/** Of a ball that rolls without sliding: its own damping and that of its spin (1/s) */
	constexpr double RollLoss = 0.42;

	/** The speed with which it is at To after Time, falling and slowed down by Damping all the way */
	FVector FlyTo(const FVector& From, const FVector& To, double Time, double Damping, double Gravity)
	{
		const double Left = (1.0 - FMath::Exp(-Damping * Time)) / Damping;
		FVector Speed = (To - From) / Left;
		Speed.Z = (To.Z - From.Z + Gravity * Time / Damping) / Left - Gravity / Damping;
		return Speed;
	}
}

void ASportsBall::NoteTouch(ACH_Prisoner* Who)
{
	LastBy = Who;
	if (Who != PassFor && Who != PassFrom)
	{
		PassFrom = PassFor = nullptr;
		bPassFlies = false;
	}
}

ACH_Prisoner* ASportsBall::GetAssist(const ACH_Prisoner* Scorer) const
{
	const float Within = FSportsMatchRow::Get(BallType == ESportsBallType::Football ? ERYSport::Football : ERYSport::Basketball).AssistSeconds;
	return Scorer && PassFor == Scorer && GetWorld()->GetTimeSeconds() - PassAt < Within ? PassFrom.Get() : nullptr;
}

void ASportsBall::PassTo(ACH_Prisoner* From, ACH_Prisoner* To, bool bHigh)
{
	using namespace BallPassLocal;
	const bool bHand = From && GetHolder() == From;
	if (!HasAuthority() || !From || (!bHand && (GetAttachParentActor() || !Body->IsSimulatingPhysics())) || (bHand && !To))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds(), Damping = Body->GetLinearDamping(), Gravity = -GetWorld()->GetGravityZ();
	FVector Velocity;
	if (bHand)
	{
		const FVector Eye = From->GetActorLocation() + FVector(0.0, 0.0, From->BaseEyeHeight);
		const FVector Chest = To->GetActorLocation() + FVector(0.0, 0.0, 28.0);
		FVector Start, Unused;
		GetThrow(From, 0.f, Start, Unused);
		Start = FVector(Start.X, Start.Y, FMath::Min(Start.Z, Eye.Z));
		double Time = FMath::Clamp(FVector::Dist(Start, Chest) / HandPassSpeed, 0.25, 1.6);
		const FVector Goal = Chest + To->GetVelocity() * FVector(1.0, 1.0, 0.0) * Time;
		Time = FMath::Clamp(FVector::Dist(Start, Goal) / HandPassSpeed, 0.25, 1.6);
		LeaveHands(From, Start);
		LetGoBy = From;
		Shot.By = nullptr; // a pass is no throw at the ring
		Velocity = FlyTo(Start, Goal, Time, Damping, Gravity);
	}
	else
	{
		const FVector Here = GetActorLocation();
		IgnoredBody = From;
		IgnoreUntil = Now + 0.4;
		LastTouchTime = Now;
		LetGoBy = nullptr;
		if (!To)
		{
			Velocity = FRotator(0.0, From->GetControlRotation().Yaw, 0.0).Vector() * (TouchSpeed + 0.4 * From->GetVelocity().Size2D());
		}
		else
		{
			const FVector Feet = To->GetActorLocation() - FVector(0.0, 0.0, To->GetCapsuleComponent()->GetScaledCapsuleHalfHeight() - BallRadius);
			const FVector Runs = To->GetVelocity() * FVector(1.0, 1.0, 0.0);
			FVector Goal = Feet;
			for (int32 i = 0; i < 3; ++i)
			{
				const double Way = FVector::Dist2D(Here, Goal);
				if (bHigh)
				{
					const double Time = FMath::Clamp(0.75 + Way / 2600.0, 0.8, 1.9);
					Goal = Feet + Runs * Time;
					Velocity = FlyTo(Here, Goal, Time, Damping, Gravity);
				}
				else
				{
					const double Speed = FMath::Min(PassArrival + RollLoss * Way, static_cast<double>(KickSpeed));
					Goal = Feet + Runs * (FMath::Loge(Speed / PassArrival) / RollLoss) * 0.9;
					Velocity = (Goal - Here).GetSafeNormal2D() * Speed;
				}
			}
		}
		Multicast_Sound(static_cast<uint8>(EBallSound::Kick), bHigh ? 0.7f : 0.5f);
	}
	Dribbler = nullptr;
	LastBy = PassFrom = From;
	PassFor = To;
	PassAt = Now;
	bPassFlies = To != nullptr;
	bPassByHand = bHand;
	SetBallVelocity(Velocity);
	// It rolls from the start: no speed is lost to sliding
	const FVector Axis = FVector::CrossProduct(FVector::UpVector, Velocity).GetSafeNormal();
	Body->SetPhysicsAngularVelocityInRadians(Axis * (bHand ? -6.0 : Velocity.Size2D() / FMath::Max(1.f, BallRadius) * (bHigh ? -0.3 : 1.0)));
	ForceNetUpdate();
}

bool ASportsBall::CanCatch(const ACH_Prisoner* Who) const
{
	const URYTactileComponent* Tactile = Who->GetTactileComponent();
	return !Who->GetCarriedActor() && Who->GetEquippedToolSlot() == 0 && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->IsHandsUp()
		&& !Who->IsAdminSpectating() && !Who->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation()) && ASportsScoreboard::MayPlay(Who, this, true);
}

void ASportsBall::TickPass(float DeltaSeconds)
{
	ACH_Prisoner* For = PassFor.Get();
	if (!bPassFlies)
	{
		return;
	}
	if (!For || GetWorld()->GetTimeSeconds() - PassAt > BallPassLocal::Longest)
	{
		bPassFlies = false;
		return;
	}
	const FVector To = For->GetActorLocation() - GetActorLocation();
	if (bPassByHand && To.Size() < CatchRange && CanCatch(For))
	{
		bPassFlies = false;
		For->GetInteractionComponent()->ServerCatchBall(this);
		return;
	}
	// The last metres it bends to where he is now, no more than a good pass would
	const FVector Velocity = Body->GetPhysicsLinearVelocity();
	const FVector Flat = Velocity * FVector(1.0, 1.0, 0.0), Way = To.GetSafeNormal2D();
	if (To.Size2D() < 700.0 && Flat.SizeSquared() > FMath::Square(150.0) && (Flat.GetSafeNormal() | Way) > 0.5)
	{
		const FVector New = FMath::VInterpNormalRotationTo(Flat.GetSafeNormal(), Way, DeltaSeconds, 70.f) * Flat.Size();
		SetBallVelocity(FVector(New.X, New.Y, Velocity.Z));
	}
}

void ASportsBall::KeepAtFeet(float DeltaSeconds)
{
	const ACH_Prisoner* Who = Dribbler.Get();
	if (BallType != ESportsBallType::Football || !Who)
	{
		return;
	}
	const FVector Here = GetActorLocation(), Middle = Who->GetActorLocation();
	const UCapsuleComponent* Capsule = Who->GetCapsuleComponent();
	const FVector Velocity = Body->GetPhysicsLinearVelocity();
	const double Up = Here.Z - (Middle.Z - Capsule->GetScaledCapsuleHalfHeight());
	if (LastBy != Dribbler || Who->GetEquippedToolSlot() != 0 || Who->GetCarriedActor() || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated()
		|| !Who->GetCharacterMovement()->IsMovingOnGround() || FVector::Dist2D(Here, Middle) > 190.0 || Up > 75.0 || Velocity.Size2D() > 1100.0)
	{
		Dribbler = nullptr;
		return;
	}
	const FVector Runs = Who->GetVelocity() * FVector(1.0, 1.0, 0.0);
	FVector Wanted = FVector::ZeroVector;
	if (Runs.SizeSquared() > FMath::Square(60.0))
	{
		// A step before his toes, where he goes now; round him, never through him
		const FVector Ahead = Runs.GetSafeNormal();
		FVector Spot = Middle + Ahead * (Capsule->GetScaledCapsuleRadius() + BallRadius + 26.0);
		const FVector From = Here - Middle;
		if ((From | Ahead) < 0.0)
		{
			const FVector Aside = (From - Ahead * (From | Ahead)).GetSafeNormal2D();
			Spot = Middle + (Aside.IsNearlyZero() ? FVector(-Ahead.Y, Ahead.X, 0.0) : Aside) * (Capsule->GetScaledCapsuleRadius() + BallRadius + 14.0);
		}
		Wanted = Runs + ((Spot - Here) * FVector(1.0, 1.0, 0.0) * 5.0).GetClampedToMaxSize2D(380.0);
	}
	if (const double IntoWall = Wanted | WallNormal; GetWorld()->GetTimeSeconds() - WallTime < 0.12 && IntoWall < 0.0)
	{
		Wanted -= WallNormal * IntoWall;
	}
	const FVector New = FMath::VInterpTo(Velocity * FVector(1.0, 1.0, 0.0), Wanted, DeltaSeconds, CloseControl);
	LastTouchTime = GetWorld()->GetTimeSeconds();
	SetBallVelocity(FVector(New.X, New.Y, Velocity.Z));
}

bool ASportsBall::TracePath(const FVector& From, const FVector& Velocity, const AActor* Ignored, TArray<FVector>& OutPath, FHitResult& OutEnd) const
{
	OutPath.Reset();
	OutPath.Add(From);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(BallPath), false, Ignored);
	Params.AddIgnoredActor(this);
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	const FCollisionShape Shape = FCollisionShape::MakeSphere(BallRadius * 0.96f);
	const double Damping = Body->GetLinearDamping(), Gravity = GetWorld()->GetGravityZ();
	constexpr double Step = 1.0 / 30.0;
	const double Left = FMath::Exp(-Damping * Step), Mean = (1.0 - Left) / Damping;
	FVector Here = From, Speed = Velocity;
	for (int32 i = 0; i < 120; ++i)
	{
		const FVector Next(Here.X + Speed.X * Mean, Here.Y + Speed.Y * Mean, Here.Z + (Speed.Z - Gravity / Damping) * Mean + Gravity / Damping * Step);
		if (GetWorld()->SweepSingleByObjectType(OutEnd, Here, Next, FQuat::Identity, Solid, Shape, Params) && !OutEnd.bStartPenetrating)
		{
			OutPath.Add(OutEnd.Location);
			return true;
		}
		Speed = FVector(Speed.X * Left, Speed.Y * Left, (Speed.Z - Gravity / Damping) * Left + Gravity / Damping);
		Here = Next;
		OutPath.Add(Here);
	}
	return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// G-188: the bounce. For the rules the ball stays in his hands; only the drawn one goes down and up again

void ASportsBall::ServerBounce()
{
	CarriedWay = 0.f;
	Multicast_Bounce();
}

void ASportsBall::Multicast_Bounce_Implementation()
{
	CarriedWay = 0.f;
	if (const ACH_Prisoner* Holder = GetHolder(); Holder && !Holder->IsLocallyControlled()) // his own machine has shown it already
	{
		ShowBounce();
	}
}

void ASportsBall::ShowBounce()
{
	CarriedWay = 0.f;
	if (BounceFrom >= 0.0)
	{
		bNextBounce = true;
		return;
	}
	BounceFrom = GetWorld()->GetTimeSeconds();
	bBounceHeard = false;
}

float ASportsBall::GetBounceLeft() const
{
	const float Length = FSportsMatchRow::Get(ERYSport::Basketball).BounceSeconds;
	return BounceFrom < 0.0 ? 0.f : FMath::Max(0.f, Length - static_cast<float>(GetWorld()->GetTimeSeconds() - BounceFrom)) + (bNextBounce ? Length : 0.f);
}

float ASportsBall::BounceHeight(float Part, float& OutHand)
{
	constexpr float Leaves = 0.16f, Down = 0.46f, Back = 0.86f, Low = 0.84f; // of the whole time; the hand presses it down as far as Low
	float Ball;
	if (Part < Leaves)
	{
		Ball = FMath::Lerp(1.f, Low, FMath::Square(Part / Leaves));
	}
	else if (Part < Down)
	{
		const float T = (Part - Leaves) / (Down - Leaves);
		Ball = Low * (1.f - T * (0.75f + 0.25f * T));
	}
	else if (Part < Back)
	{
		const float T = (Part - Down) / (Back - Down);
		Ball = 0.93f * (1.f - FMath::Square(1.f - T));
	}
	else
	{
		Ball = FMath::Lerp(0.93f, 1.f, FMath::SmoothStep(Back, 1.f, Part));
	}
	// The hand waits a little lower than it ends, then takes the ball up again
	OutHand = FMath::Max(Ball, Part < Down ? Low : FMath::Lerp(Low, 0.92f, FMath::SmoothStep(Down, Back, Part)));
	return Ball;
}

void ASportsBall::TickBounce(const ACH_Prisoner* Holder)
{
	const double Now = GetWorld()->GetTimeSeconds();
	const float Dt = GetWorld()->GetDeltaSeconds();
	const bool bFlight = Holder && AHoopFlight::Of(Holder) != nullptr;
	if (!Holder || bFlight || BallType != ESportsBallType::Basketball)
	{
		BounceFrom = -1.0;
		bNextBounce = false;
		BounceSide = 0.f;
		CarriedWay = 0.f;
		CarriedAt = Holder ? Holder->GetActorLocation() : FVector::ZeroVector;
		return;
	}
	const FVector Here = Holder->GetActorLocation();
	if (const double Went = FVector::Dist2D(Here, CarriedAt); !CarriedAt.IsZero() && Went < 150.0)
	{
		CarriedWay += static_cast<float>(Went);
	}
	CarriedAt = Here;

	const bool bCharges = Holder->IsLocallyControlled() && Holder->GetInteractionComponent()->GetBallCharge() > 0.f;
	if (bCharges)
	{
		BounceFrom = -1.0; // both hands take it for the throw
		bNextBounce = false;
	}
	const float Length = FMath::Max(0.2f, FSportsMatchRow::Get(ERYSport::Basketball).BounceSeconds);
	if (BounceFrom >= 0.0)
	{
		const float Part = static_cast<float>(Now - BounceFrom) / Length;
		if (Part >= 0.46f && !bBounceHeard)
		{
			bBounceHeard = true;
			if (GetNetMode() != NM_DedicatedServer && BounceSounds.Num() > 0)
			{
				FVector Ball, Palm;
				GetBouncePlace(Holder, false, Ball, Palm);
				UGameplayStatics::PlaySoundAtLocation(this, BounceSounds[FMath::RandHelper(BounceSounds.Num())], Ball, 0.5f, FMath::FRandRange(0.96f, 1.05f), 0.f, SoundAttenuation);
			}
		}
		if (Part >= 1.f)
		{
			BounceFrom = bNextBounce ? BounceFrom + Length : -1.0;
			if (Now - BounceFrom > Length)
			{
				BounceFrom = bNextBounce ? Now : -1.0; // a long hitch
			}
			bNextBounce = false;
			bBounceHeard = false;
		}
	}
	BounceSide = FMath::FInterpConstantTo(BounceSide, BounceFrom >= 0.0 ? 1.f : 0.f, Dt, BounceFrom >= 0.0 ? 9.f : 5.f);
}

void ASportsBall::GetBouncePlace(const ACH_Prisoner* Holder, bool bOwnView, FVector& OutBall, FVector& OutPalm) const
{
	const float Part = BounceFrom >= 0.0
		? FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - BounceFrom) / FMath::Max(0.2f, FSportsMatchRow::Get(ERYSport::Basketball).BounceSeconds), 0.f, 1.f) : 1.f;
	float Hand;
	const float Ball = BounceHeight(Part, Hand);
	const FQuat Yaw = FRotator(0.0, bOwnView ? Holder->GetControlRotation().Yaw : Holder->GetActorRotation().Yaw, 0.0).Quaternion();
	const FVector Feet = Holder->GetActorLocation() - FVector(0.0, 0.0, Holder->GetCapsuleComponent()->GetScaledCapsuleHalfHeight());
	FVector Eye = Holder->GetActorLocation() + FVector(0.0, 0.0, Holder->BaseEyeHeight), Unused;
	if (bOwnView)
	{
		Holder->GetInteractionTrace(Eye, Unused);
	}
	// In his own view higher and further ahead than a body does it, or he would never see his hand at the ball
	const FVector Beside = Yaw.RotateVector(bOwnView ? FVector(74.0, 27.0, 0.0) : FVector(44.0, 30.0, 0.0));
	const double Top = bOwnView ? Eye.Z - 25.0 - BallRadius : Feet.Z + 92.0 - BallRadius, Low = Feet.Z + BallRadius;
	const FVector2D At = FVector2D(bOwnView ? Eye : Feet) + FVector2D(Beside);
	OutBall = FVector(At, FMath::Lerp(Low, Top, static_cast<double>(Ball)));
	OutPalm = FVector(At, FMath::Lerp(Low, Top, static_cast<double>(Hand)) + BallRadius + 1.0);
}
