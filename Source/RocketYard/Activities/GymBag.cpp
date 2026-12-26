#include "Activities/GymBag.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/CapsuleComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYImpactCameraShake.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

const FVector AGymBag::HookInFrame(0.0, 0.0, 227.0);

namespace GymBagLocal
{
	// SM_Dorm_Gym_Bag, from the hook down (cm)
	constexpr float Middle = 101.f;
	constexpr float HalfHeight = 54.f;
	constexpr float Radius = 18.f;
	constexpr float CoreRadius = 12.f;
	/** Swings per second in radians: a bag of this length on this chain, about two seconds there and back */
	constexpr float Pace = 2.98f;
	constexpr float TwistPace = 1.7f;
	constexpr float TwistDamping = 0.16f;
	constexpr float MostTwist = 1.1f;

	template <typename T>
	T* FindGymAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}

	/** A damped swing about zero after T seconds */
	template <typename V>
	void Swing(V& X, V& Speed, float T, float Pace, float Damping)
	{
		const float Loss = Damping * Pace;
		const float Turn = Pace * FMath::Sqrt(FMath::Max(0.01f, 1.f - Damping * Damping));
		const float Left = FMath::Exp(-Loss * T);
		float S, C;
		FMath::SinCos(&S, &C, Turn * T);
		const V B = (Speed + X * Loss) * (1.f / Turn);
		const V Now = (X * C + B * S) * Left;
		Speed = (B * C - X * S) * (Turn * Left) - Now * Loss;
		X = Now;
	}

	FVector2f Flat(const FVector& V)
	{
		return FVector2f(static_cast<float>(V.X), static_cast<float>(V.Y));
	}
}

AGymBag::AGymBag()
{
	using namespace GymBagLocal;
	bReplicates = true;
	SetNetUpdateFrequency(30.f);
	SetMinNetUpdateFrequency(2.f);
	PrimaryActorTick.bCanEverTick = true;

	Hook = CreateDefaultSubobject<USceneComponent>(TEXT("Hook"));
	SetRootComponent(Hook);

	Bag = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Bag"));
	Bag->SetupAttachment(Hook);
	Bag->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Bag->SetCanEverAffectNavigation(false);
	Bag->SetStaticMesh(FindGymAsset<UStaticMesh>(TEXT("/Game/Art/DormIsland/SM_Dorm_Gym_Bag.SM_Dorm_Gym_Bag")));

	Skin = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Skin"));
	Skin->SetupAttachment(Bag);
	Skin->InitCapsuleSize(Radius, HalfHeight + 2.f);
	Skin->SetRelativeLocation(FVector(0.0, 0.0, -Middle));
	Skin->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Skin->SetCollisionObjectType(ECC_WorldDynamic);
	Skin->SetCollisionResponseToAllChannels(ECR_Ignore);
	Skin->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Block);
	Skin->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	Skin->SetNotifyRigidBodyCollision(true);
	Skin->SetCanEverAffectNavigation(false);

	Core = CreateDefaultSubobject<UCapsuleComponent>(TEXT("Core"));
	Core->SetupAttachment(Hook);
	Core->InitCapsuleSize(CoreRadius, HalfHeight);
	Core->SetRelativeLocation(FVector(0.0, 0.0, -Middle));
	Core->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Core->SetCollisionObjectType(ECC_WorldDynamic);
	Core->SetCollisionResponseToAllChannels(ECR_Ignore);
	Core->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	Core->CanCharacterStepUpOn = ECB_No;
	Core->SetCanEverAffectNavigation(false);

	NearSound = CreateDefaultSubobject<USoundAttenuation>(TEXT("NearSound"));
	NearSound->Attenuation.bAttenuate = true;
	NearSound->Attenuation.bSpatialize = true;
	NearSound->Attenuation.AttenuationShapeExtents = FVector(180.f);
	NearSound->Attenuation.FalloffDistance = 2200.f;
	auto AddSound = [](TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
	{
		if (USoundBase* S = FindGymAsset<USoundBase>(Path))
		{
			To.Add(S);
		}
	};
	AddSound(PunchSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Punch_01.SFX_Gym_Punch_01"));
	AddSound(PunchSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Punch_02.SFX_Gym_Punch_02"));
	AddSound(PunchSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Punch_03.SFX_Gym_Punch_03"));
	AddSound(ChainSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Chain_01.SFX_Gym_Chain_01"));
	AddSound(ChainSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Chain_02.SFX_Gym_Chain_02"));
}

void AGymBag::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AGymBag, Swing);
}

void AGymBag::BeginPlay()
{
	Super::BeginPlay();
	if (HasAuthority())
	{
		Skin->OnComponentHit.AddDynamic(this, &AGymBag::OnSkinHit);
	}
}

double AGymBag::ServerNow() const
{
	const UWorld* World = GetWorld();
	const AGameStateBase* State = World ? World->GetGameState() : nullptr;
	return State ? State->GetServerWorldTimeSeconds() : World ? World->GetTimeSeconds() : 0.0;
}

// ---------------------------------------------------------------------------------------------------------------------
// The swing

AGymBag::FNow AGymBag::At(double Time) const
{
	const float T = static_cast<float>(FMath::Clamp(Time - Swing.Since, 0.0, 120.0));
	FNow Out{ Swing.Tilt - Swing.Rest, Swing.Speed, Swing.Twist, Swing.TwistSpeed };
	GymBagLocal::Swing(Out.Tilt, Out.Speed, T, GymBagLocal::Pace, Damping);
	GymBagLocal::Swing(Out.Twist, Out.TwistSpeed, T, GymBagLocal::TwistPace, GymBagLocal::TwistDamping);
	Out.Tilt += Swing.Rest;
	return Out;
}

void AGymBag::Go(FNow From, const FVector2f& Rest)
{
	using namespace GymBagLocal;
	const float Most = FMath::DegreesToRadians(MostTilt);
	// As high as it will get from here; only the speed is taken off, so that the bag never jumps
	const float Out = From.Tilt.Size();
	if (Out > Most)
	{
		From.Tilt *= Most / Out;
	}
	const float Room = Pace * FMath::Sqrt(FMath::Max(0.f, Most * Most - From.Tilt.SizeSquared()));
	const float Fast = From.Speed.Size();
	if (Fast > Room)
	{
		From.Speed *= Room / FMath::Max(Fast, UE_KINDA_SMALL_NUMBER);
	}
	Swing.Tilt = From.Tilt;
	Swing.Speed = From.Speed;
	Swing.Rest = Rest;
	Swing.Twist = FMath::Clamp(From.Twist, -MostTwist, MostTwist);
	const float TwistRoom = TwistPace * FMath::Sqrt(FMath::Max(0.f, MostTwist * MostTwist - Swing.Twist * Swing.Twist));
	Swing.TwistSpeed = FMath::Clamp(From.TwistSpeed, -TwistRoom, TwistRoom);
	Swing.Since = ServerNow();
	SetActorTickInterval(0.f);
	ForceNetUpdate();
}

void AGymBag::OnRep_Swing()
{
	const FNow Now = At(ServerNow());
	JumpTilt = ShownTilt - Now.Tilt;
	JumpTwist = ShownTwist - Now.Twist;
	SetActorTickEnabled(true);
}

FVector2f AGymBag::BesidePost(const FVector2f& Tilt) const
{
	const FVector2f ToPost = GymBagLocal::Flat(-Hook->GetRightVector()).GetSafeNormal(); // the post of SM_Dorm_Gym_Sandbag stands on its -Y side
	const float Lean = Tilt | ToPost;
	const float Most = FMath::DegreesToRadians(MostTiltToPost);
	return Lean > 0.f ? Tilt + ToPost * (Most * FMath::Tanh(Lean / Most) - Lean) : Tilt;
}

void AGymBag::Show(const FVector2f& InTilt, float Twist)
{
	ShownTilt = InTilt;
	ShownTwist = Twist;
	const FVector2f Tilt = BesidePost(InTilt);
	const float Angle = Tilt.Size();
	const FQuat Hang = Hook->GetComponentQuat() * FQuat(FVector::UpVector, Twist);
	if (Angle < 0.0002f)
	{
		Bag->SetWorldRotation(Hang);
		return;
	}
	const FVector Out(Tilt.X / Angle, Tilt.Y / Angle, 0.0);
	Bag->SetWorldRotation(FQuat(FVector::DownVector ^ Out, Angle) * Hang);
}

void AGymBag::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		TouchBodies();
	}
	const FNow Now = At(ServerNow());
	const float Fades = FMath::Exp(-11.f * DeltaSeconds);
	JumpTilt *= Fades;
	JumpTwist *= Fades;

	const bool bStill = (Now.Tilt - Swing.Rest).SizeSquared() < FMath::Square(0.0015f) && Now.Speed.SizeSquared() < FMath::Square(0.004f) && FMath::Abs(Now.Twist) < 0.003f
		&& FMath::Abs(Now.TwistSpeed) < 0.006f && JumpTilt.SizeSquared() < FMath::Square(0.0015f) && FMath::Abs(JumpTwist) < 0.003f;
	Show(Now.Tilt + JumpTilt, Now.Twist + JumpTwist);
	if (!bStill)
	{
		return;
	}
	if (HasAuthority())
	{
		SetActorTickInterval(Near.Num() > 0 ? 0.f : 0.05f); // only looks who comes
	}
	else
	{
		SetActorTickEnabled(false); // until the next news
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Bodies, balls and weights (server)

void AGymBag::TouchBodies()
{
	using namespace GymBagLocal;
	const FVector Top = Hook->GetComponentLocation();
	const FVector2f Under = Flat(Top);
	const double Time = GetWorld()->GetTimeSeconds();
	FNow Now = At(ServerNow());
	FVector2f Rest = FVector2f::ZeroVector;
	bool bChanged = false;
	float Thump = 0.f;

	TArray<FNear> Still;
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const UCapsuleComponent* Body = It->GetCapsuleComponent();
		if (!Body || !Body->IsQueryCollisionEnabled())
		{
			continue; // on a seat, a spectator
		}
		const FVector Where = Body->GetComponentLocation();
		const FVector2f Off = Under - Flat(Where);
		if (Off.SizeSquared() > FMath::Square(170.f) || FMath::Abs(Where.Z - (Top.Z - Middle)) > Body->GetScaledCapsuleHalfHeight() + HalfHeight)
		{
			continue;
		}
		FNear Now1;
		Now1.Who = *It;
		const FNear* Before = Near.FindByPredicate([&It](const FNear& N) { return N.Who.Get() == *It; });
		const FVector2f Speed = Flat(It->GetVelocity());
		Now1.Speed = Speed;
		Now1.NextShove = Before ? Before->NextShove : 0.0;

		const float Touch = Body->GetScaledCapsuleRadius() + Radius;
		// Hanging at rest it would lie against him
		const float AtRest = Off.Size();
		if (AtRest < Touch && AtRest > 1.f)
		{
			Rest += Off * ((Touch - AtRest) / AtRest / Middle);
		}
		// Where it is now
		const FVector2f Way = Off + BesidePost(Now.Tilt) * Middle;
		const float Dist = Way.Size();
		if (Dist < Touch && Dist > 1.f)
		{
			const FVector2f N = Way / Dist; // from him to the bag
			const FVector2f BagSpeed = Now.Speed * Middle;
			const float His = FMath::Max(Speed | N, Before ? Before->Speed | N : 0.f); // the core may have stopped him already
			const float Closing = His - (BagSpeed | N);
			if (Closing > 25.f)
			{
				const float Coming = -(BagSpeed | N);
				Now.Speed += N * (Closing * (Coming > His ? 1.45f : 1.05f) / Middle);
				Now.Tilt += N * ((Touch - Dist) / Middle);
				const FVector2f Side(-N.Y, N.X);
				Now.TwistSpeed += 0.004f * (Speed | Side);
				bChanged = true;
				Thump = FMath::Max(Thump, Closing / 420.f);
				if (Coming > 40.f && Time >= Now1.NextShove)
				{
					// It comes back: he gets a push, nothing else
					Now1.NextShove = Time + 0.7;
					const float Push = FMath::Min(static_cast<float>(ShoveSpeed.Y), Coming * static_cast<float>(ShoveSpeed.X));
					It->LaunchCharacter(FVector(-N.X * Push, -N.Y * Push, 45.0), false, false);
				}
			}
			else if (Closing > 0.f && Dist < Touch - 0.5f)
			{
				Now.Speed += N * (Closing / Middle); // it leans on him
				bChanged = true;
			}
		}
		Still.Add(Now1);
	}
	Near = MoveTemp(Still);
	Rest = Rest.GetClampedToMaxSize(FMath::DegreesToRadians(10.f));
	if (bChanged || (Rest - Swing.Rest).SizeSquared() > FMath::Square(0.006f) || (Rest.IsZero() && !Swing.Rest.IsZero()))
	{
		Go(Now, Rest);
	}
	if (Thump > 0.15f && Time >= NextHitTime)
	{
		NextHitTime = Time + 0.25;
		Multicast_Hit(nullptr, FMath::Min(Thump, 0.6f));
	}
}

void AGymBag::OnSkinHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	const double Time = GetWorld()->GetTimeSeconds();
	if (!OtherActor || Time < NextHitTime)
	{
		return;
	}
	const FVector2f Way = GymBagLocal::Flat(Skin->GetComponentLocation() - OtherActor->GetActorLocation());
	const float Speed = static_cast<float>(NormalImpulse.Size()) / FMath::Max(1.f, BagMass);
	if (Speed < 4.f || Way.IsNearlyZero())
	{
		return;
	}
	NextHitTime = Time + 0.1;
	FNow Now = At(ServerNow());
	Now.Speed += Way.GetSafeNormal() * (Speed / GymBagLocal::Middle);
	Go(Now, Swing.Rest);
	Multicast_Hit(nullptr, FMath::Clamp(Speed / 60.f, 0.15f, 0.8f));
}

// ---------------------------------------------------------------------------------------------------------------------
// Punching

AGymBag* AGymBag::InFrontOf(const ACH_Prisoner* Prisoner, FHitResult& OutHit)
{
	const UWorld* World = Prisoner ? Prisoner->GetWorld() : nullptr;
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!World || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsHandsUp() || Prisoner->IsSeated() || Prisoner->IsAdminSpectating() || Prisoner->GetEquippedToolSlot() != 0
		|| Prisoner->GetCarryComponent()->WhatIsInHands() != ERYInHands::Nothing || (Tactile && Tactile->GetActiveStation()))
	{
		return nullptr;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	const float Range = GetDefault<AGymBag>()->PunchRange + (Prisoner->IsLocallyControlled() ? 0.f : 35.f); // a guest is seen a little late
	End = Start + (End - Start).GetSafeNormal() * Range;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(GymPunch), false, Prisoner);
	const bool bHit = World->SweepSingleByChannel(OutHit, Start, End, FQuat::Identity, ECC_Visibility, FCollisionShape::MakeSphere(Prisoner->IsLocallyControlled() ? 6.f : 14.f), Params);
	return bHit ? Cast<AGymBag>(OutHit.GetActor()) : nullptr;
}

FText AGymBag::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	FHitResult Hit;
	return InFrontOf(Prisoner, Hit) ? FText::FromString(TEXT("[Sol Tık] Yumruk At")) : FText::GetEmpty();
}

bool AGymBag::HandleClick(ACH_Prisoner* Prisoner)
{
	FHitResult Hit;
	AGymBag* Bag = InFrontOf(Prisoner, Hit);
	if (!Bag)
	{
		return false;
	}
	const double Now = Bag->GetWorld()->GetTimeSeconds();
	UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent();
	if (Now < Bag->NextPunch || (Energy && !Energy->CanSwing()))
	{
		return true;
	}
	Bag->NextPunch = Now + Bag->PunchCooldown + 0.02;
	const bool bLeft = Bag->bLeftNext;
	Bag->bLeftNext = !bLeft;
	if (Prisoner->GetFirstPersonHands())
	{
		Prisoner->GetFirstPersonHands()->PlayGesture(ERYHandGesture::Punch, Hit.ImpactPoint, bLeft ? FRYHandRig::Left : FRYHandRig::Right);
	}
	if (!Prisoner->HasAuthority())
	{
		if (Energy)
		{
			Energy->TryExert(Bag->PunchEnergy); // foreseen as with a tool swing
		}
		FTimerHandle Lands;
		Bag->GetWorldTimerManager().SetTimer(Lands, FTimerDelegate::CreateWeakLambda(Bag, [Bag]() { Bag->PlayHit(1.f); }), Bag->PunchDelay * 0.8f, false);
	}
	Prisoner->GetInteractionComponent()->Server_GymPunch(bLeft);
	return true;
}

void AGymBag::ServerPunch(ACH_Prisoner* Prisoner, bool bLeft)
{
	FHitResult Hit;
	AGymBag* Bag = InFrontOf(Prisoner, Hit);
	UCOMP_Stamina* Energy = Prisoner ? Prisoner->GetStaminaComponent() : nullptr;
	if (!Bag || !Bag->HasAuthority() || (Energy && !Energy->TryExert(Bag->PunchEnergy)))
	{
		return;
	}
	Prisoner->GetInteractionComponent()->Multicast_PlayGymAnim(bLeft ? ERYGymMove::PunchLeft : ERYGymMove::PunchRight);
	FTimerHandle Lands;
	Bag->GetWorldTimerManager().SetTimer(Lands, FTimerDelegate::CreateWeakLambda(Bag, [Bag, Who = TWeakObjectPtr<ACH_Prisoner>(Prisoner)]()
	{
		Bag->Land(Who.Get());
	}), FMath::Max(0.02f, Bag->PunchDelay), false);
}

void AGymBag::Land(ACH_Prisoner* Prisoner)
{
	using namespace GymBagLocal;
	FHitResult Hit;
	if (InFrontOf(Prisoner, Hit) != this)
	{
		return; // the bag has swung away, or he has turned: into the air
	}
	const FVector2f Look = Flat(Prisoner->GetControlRotation().Vector()).GetSafeNormal();
	const FVector Axis = Skin->GetComponentLocation();
	// Low on the bag moves it more, beside its middle turns it
	const float Lever = FMath::Clamp(static_cast<float>(Hook->GetComponentLocation().Z - Hit.ImpactPoint.Z) / Middle, 0.55f, 1.35f);
	const FVector2f Right(-Look.Y, Look.X);
	const float Beside = FMath::Clamp((Flat(Hit.ImpactPoint - Axis) | Right) / Radius, -1.f, 1.f);
	FNow Now = At(ServerNow());
	Now.Speed += Look * (PunchSpeed * Lever * (1.f - 0.35f * FMath::Abs(Beside)));
	Now.TwistSpeed -= Beside * 1.5f;
	Go(Now, Swing.Rest);
	NextHitTime = FMath::Max(NextHitTime, GetWorld()->GetTimeSeconds() + 0.1);
	Multicast_Hit(Prisoner, 1.f);
}

void AGymBag::Multicast_Hit_Implementation(ACH_Prisoner* By, float Strength)
{
	if (!By || HasAuthority() || !By->IsLocallyControlled())
	{
		PlayHit(Strength);
	}
	const APlayerController* PC = By && By->IsLocallyControlled() ? Cast<APlayerController>(By->GetController()) : nullptr;
	if (PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), 0.15f);
	}
}

void AGymBag::PlayHit(float Strength)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const FVector Where = Skin->GetComponentLocation();
	const float Loud = FMath::Clamp(Strength, 0.f, 1.f);
	if (PunchSounds.Num() > 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, PunchSounds[FMath::RandHelper(PunchSounds.Num())], Where, 0.35f + 0.65f * Loud, FMath::FRandRange(0.94f, 1.07f), 0.f, NearSound);
	}
	if (ChainSounds.Num() > 0)
	{
		UGameplayStatics::PlaySoundAtLocation(this, ChainSounds[FMath::RandHelper(ChainSounds.Num())], Hook->GetComponentLocation(), 0.2f + 0.45f * Loud, FMath::FRandRange(0.93f, 1.08f), 0.f, NearSound);
	}
}
