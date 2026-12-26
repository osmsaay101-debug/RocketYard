#include "Props/SportsBall.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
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
	const FRotator Look = Kicker->GetControlRotation();
	// Looking down at the ball keeps it low, straight ahead lifts it a little, looking up lobs it
	const float Strength = FMath::Clamp(Charge, 0.f, 1.f);
	const float Lift = FMath::Clamp(FRotator::NormalizeAxis(Look.Pitch) + FMath::Lerp(8.f, 14.f, Strength), FMath::Lerp(1.f, 5.f, Strength), 42.f);
	const FVector Dir = FRotator(Lift, Look.Yaw, 0.f).Vector();
	const FVector Run = Kicker->GetVelocity() * FVector(0.3f, 0.3f, 0.f);

	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Kicker;
	IgnoreUntil = Now + 0.4;
	LastTouchTime = Now;
	LetGoBy = nullptr;
	LastBy = const_cast<ACH_Prisoner*>(Kicker);
	SetBallVelocity(Dir * FMath::Lerp(PassSpeed, KickSpeed, Strength) + Run);
	// rolls forward about the axis across the kick
	Body->SetPhysicsAngularVelocityInDegrees(FVector::CrossProduct(FVector::UpVector, Dir).GetSafeNormal() * FMath::Lerp(700.f, 1400.f, Strength));
	Multicast_Sound(static_cast<uint8>(EBallSound::Kick), FMath::Lerp(0.5f, 1.f, Strength));
}

void ASportsBall::Throw(ACH_Prisoner* Thrower, float Charge)
{
	if (!HasAuthority() || !Thrower || GetHolder() != Thrower)
	{
		return;
	}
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

	Thrower->GetCarryComponent()->Server_DropCarriedActor();
	SetActorLocation(From, false, nullptr, ETeleportType::TeleportPhysics);
	NoteShot(Thrower, ERYShot::Throw, Thrower->GetActorLocation());

	const float Speed = FMath::Lerp(MinThrowSpeed, MaxThrowSpeed, FMath::Clamp(Charge, 0.f, 1.f));
	const double Now = GetWorld()->GetTimeSeconds();
	IgnoredBody = Thrower;
	IgnoreUntil = Now + 0.5;
	LastTouchTime = Now;
	SetBallVelocity(Dir * Speed + FVector(0.f, 0.f, Speed * ThrowLift) + Thrower->GetVelocity() * FVector(0.5f, 0.5f, 0.f));
	// back spin, as a real shot has
	Body->SetPhysicsAngularVelocityInDegrees(FVector::CrossProduct(Dir, FVector::UpVector).GetSafeNormal() * 500.f);
}

void ASportsBall::NoteShot(ACH_Prisoner* By, ERYShot Kind, const FVector& From)
{
	LastBy = LetGoBy = By;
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
		LetGoBy = LastBy = Holder;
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
		TouchBodies();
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
		if (PersonSpeed > 30.f && (PersonDir | Normal) > 0.1f)
		{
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
			if (const ACH_Prisoner* Who = Cast<ACH_Prisoner>(Person))
			{
				LastBy = const_cast<ACH_Prisoner*>(Who);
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
		const FTransform InView(FRotator(14.f * Charge, 0.f, 0.f).Quaternion(), View.InverseTransformPosition(At));
		// G-148: on the camera as it still stands. It turns to where he looks only after all ticks and takes along what hangs on it, the hands and this
		const USceneComponent* Camera = Holder->GetFirstPersonHands() ? Holder->GetFirstPersonHands()->GetAttachParent() : nullptr;
		const FTransform Drawn = InView * FTransform(Camera ? Camera->GetComponentQuat() : View.GetRotation(), Eye);
		Visual->SetWorldLocationAndRotation(Drawn.GetLocation(), Drawn.GetRotation() * FRotator(0.f, 35.f, 0.f).Quaternion());
		if (LivingHands)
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
		Visual->SetWorldTransform(Holder->GetCarryComponent()->HoldInBodyHands(FVector(BallRadius))); // G-61
	}
}
