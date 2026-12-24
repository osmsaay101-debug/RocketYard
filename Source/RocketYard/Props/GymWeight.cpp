#include "Props/GymWeight.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/Engine.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Environment/SeaWaterVolume.h"
#include "GameFramework/Character.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/RYHandRig.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundBase.h"
#include "Tactile/RYTactileComponent.h"
#include "UObject/ConstructorHelpers.h"

namespace GymWeightLocal
{
	struct FKind
	{
		const TCHAR* Mesh;
		bool bDumbbell;
		/** Where it rests on its stand (the stand's space; pitch, yaw, roll) */
		FVector At;
		FRotator Turn;
		float Mass;      // kg
		float Radius;    // cm
		float Thickness; // a dumbbell: its length
	};
	/** Measured by build_dorm_gym_g124.py: the places are where G-27 had modelled them, only Plate_04 leans on Plate_03 now instead of standing inside it */
	const FKind Kinds[] = {
		{ TEXT("Dumbbell_01"), true,  { 0.0,  42.0, 33.95 }, FRotator::ZeroRotator, 10.f, 5.8f, 29.6f },
		{ TEXT("Dumbbell_02"), true,  { 0.0,  20.5, 33.95 }, FRotator::ZeroRotator, 12.f, 7.6f, 33.4f },
		{ TEXT("Dumbbell_03"), true,  { 0.0,  -0.5, 33.95 }, FRotator::ZeroRotator, 7.f,  5.2f, 38.2f },
		{ TEXT("Dumbbell_04"), true,  { 0.0, -22.0, 33.95 }, FRotator::ZeroRotator, 8.f,  7.6f, 40.2f },
		{ TEXT("Dumbbell_05"), true,  { 0.0, -42.0, 33.95 }, FRotator::ZeroRotator, 6.f,  5.2f, 36.5f },
		{ TEXT("Plate_01"),    false, { 0.0, 12.273, 20.05 },     FRotator(11.267, -4.158, 69.59),    20.f, 20.5f, 4.6f },
		{ TEXT("Plate_02"),    false, { 5.5, 18.538, 14.677 },    FRotator(-26.178, 10.307, 67.597),  10.f, 15.f,  3.4f },
		{ TEXT("Plate_03"),    false, { 1.958, -13.93, 19.532 },  FRotator(-9.128, -167.898, 65.672), 20.f, 20.f,  6.2f },
		{ TEXT("Plate_04"),    false, { -2.786, -23.291, 11.135 }, FRotator(27.179, 174.785, 62.792), 5.f,  11.5f, 2.6f },
		{ TEXT("Plate_05"),    false, { -42.0, 10.0, 2.15 },      FRotator(0.0, -35.0, 0.0),          15.f, 18.f,  4.3f },
		{ TEXT("Plate_06"),    false, { -40.5, 8.5, 5.22 },       FRotator(0.0, 60.0, 0.0),           2.5f, 8.f,   1.8f },
	};
	constexpr int32 NumKinds = UE_ARRAY_COUNT(Kinds);
	const FName HandBone(TEXT("RightHand"));

	const FKind& Of(uint8 Kind)
	{
		return Kinds[FMath::Min<int32>(Kind, NumKinds - 1)];
	}

	template <typename T>
	T* FindGymAsset(const TCHAR* Path)
	{
		ConstructorHelpers::FObjectFinder<T> Finder(Path);
		return Finder.Succeeded() ? Finder.Object : nullptr;
	}

	void Tell(const ACH_Prisoner* Prisoner, const TCHAR* Text)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text));
		}
	}
}

AGymWeight::AGymWeight()
{
	using namespace GymWeightLocal;
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after the bodies have posed: a held one does not trail behind the hand
	bReplicates = true;
	SetReplicatingMovement(true);
	SetNetUpdateFrequency(40.f);
	SetMinNetUpdateFrequency(2.f);

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	Body->SetCollisionObjectType(ECC_PhysicsBody);
	Body->SetGenerateOverlapEvents(false);
	Body->SetCanEverAffectNavigation(false);
	Body->CanCharacterStepUpOn = ECB_No;
	Body->BodyInstance.bUseCCD = true;
	Body->SetNotifyRigidBodyCollision(true);
	Body->SetLinearDamping(0.05f);
	Body->SetAngularDamping(0.35f);
	Body->BodyInstance.SetMaxDepenetrationVelocity(60.f); // a plate that leaned on the post slides off it, it does not jump
	Body->SetVisibility(false);
	SetRootComponent(Body);

	Visual = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
	Visual->SetupAttachment(Body);
	Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Visual->SetCanEverAffectNavigation(false);

	for (const FKind& K : Kinds)
	{
		Meshes.Add(FindGymAsset<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/DormIsland/SM_Dorm_Gym_%s.SM_Dorm_Gym_%s"), K.Mesh, K.Mesh)));
	}
	NearSound = CreateDefaultSubobject<USoundAttenuation>(TEXT("NearSound"));
	NearSound->Attenuation.bAttenuate = true;
	NearSound->Attenuation.bSpatialize = true;
	NearSound->Attenuation.AttenuationShapeExtents = FVector(180.f);
	NearSound->Attenuation.FalloffDistance = 2400.f;
	auto AddSound = [](TArray<TObjectPtr<USoundBase>>& To, const TCHAR* Path)
	{
		if (USoundBase* S = FindGymAsset<USoundBase>(Path))
		{
			To.Add(S);
		}
	};
	AddSound(ThudSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Thud_01.SFX_Gym_Thud_01"));
	AddSound(ThudSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Thud_02.SFX_Gym_Thud_02"));
	AddSound(ClankSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Clank_01.SFX_Gym_Clank_01"));
	AddSound(ClankSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Clank_02.SFX_Gym_Clank_02"));
	AddSound(ClankSounds, TEXT("/Game/Audio/Gym/SFX_Gym_Clank_03.SFX_Gym_Clank_03"));
	WhooshSound = FindGymAsset<USoundBase>(TEXT("/Game/Audio/Gym/SFX_Gym_Whoosh.SFX_Gym_Whoosh"));
}

void AGymWeight::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AGymWeight, Kind, COND_InitialOnly);
}

void AGymWeight::PostInitializeComponents()
{
	Super::PostInitializeComponents();
	ApplyKind();
	bInHands = true;
	SetInHands(false);
}

void AGymWeight::OnRep_Kind()
{
	ApplyKind();
}

void AGymWeight::ApplyKind()
{
	UStaticMesh* Mesh = Meshes.IsValidIndex(Kind) ? Meshes[Kind].Get() : nullptr;
	Body->SetStaticMesh(Mesh);
	Visual->SetStaticMesh(Mesh);
	Body->SetMassOverrideInKg(NAME_None, GymWeightLocal::Of(Kind).Mass);
}

void AGymWeight::BeginPlay()
{
	Super::BeginPlay();
	Home = GetActorTransform();
	if (NetTime < 0.0) // the server's first position can arrive before this
	{
		NetLocation = Home.GetLocation();
		NetRotation = Home.GetRotation();
	}
	if (!HasAuthority())
	{
		return;
	}
	Iron = NewObject<UPhysicalMaterial>(this);
	Iron->Friction = 0.7f;
	Iron->Restitution = 0.12f;
	Body->SetPhysMaterialOverride(Iron);
	Body->OnComponentHit.AddDynamic(this, &AGymWeight::OnBodyHit);
}

AGymWeight* AGymWeight::SpawnOne(const UObject* Context, int32 Which, const FTransform& Where)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(Context, EGetWorldErrorMode::ReturnNull) : nullptr;
	AGymWeight* Weight = World && World->GetNetMode() != NM_Client
		? World->SpawnActorDeferred<AGymWeight>(StaticClass(), Where, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn) : nullptr;
	if (Weight)
	{
		Weight->Kind = static_cast<uint8>(FMath::Clamp(Which, 0, GymWeightLocal::NumKinds - 1));
		Weight->FinishSpawning(Where);
		Weight->ApplyKind();
	}
	return Weight;
}

void AGymWeight::SpawnOn(UWorld* World, FName Stand, const FTransform& Where)
{
	const bool bRack = Stand == FName(TEXT("SM_Dorm_Gym_Dumbbells"));
	for (int32 i = 0; i < GymWeightLocal::NumKinds; ++i)
	{
		const GymWeightLocal::FKind& K = GymWeightLocal::Kinds[i];
		if (K.bDumbbell == bRack)
		{
			SpawnOne(World, i, FTransform(K.Turn, K.At) * Where);
		}
	}
}

bool AGymWeight::IsDumbbell() const
{
	return GymWeightLocal::Of(Kind).bDumbbell;
}

ACH_Prisoner* AGymWeight::GetHolder() const
{
	return Cast<ACH_Prisoner>(GetAttachParentActor());
}

AGymWeight* AGymWeight::CarriedBy(const ACH_Prisoner* Prisoner)
{
	return Prisoner ? Cast<AGymWeight>(Prisoner->GetCarriedActor()) : nullptr;
}

AGymWeight* AGymWeight::DumbbellOf(const ACH_Prisoner* Prisoner)
{
	AGymWeight* Weight = CarriedBy(Prisoner);
	return Weight && Weight->IsDumbbell() ? Weight : nullptr;
}

void AGymWeight::SetInHands(bool bHeld)
{
	if (bInHands == bHeld)
	{
		return;
	}
	bInHands = bHeld;
	Body->SetCollisionResponseToAllChannels(bHeld ? ECR_Ignore : ECR_Block);
	if (!bHeld)
	{
		Body->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore); // nobody trips over it; bodies push it through TouchBodies
		Body->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Taking, putting down, throwing (server)

void AGymWeight::Interact_Implementation(AController* Interactor)
{
	// Who: the server only, for the controller's own prisoner, on his feet with free hands. How far: the server's own trace found it and
	// it is within TakeRange. How often: what is in somebody's hands is not taken a second time.
	const APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	if (!HasAuthority() || !Prisoner || GetAttachParentActor() || Prisoner->IsTased() || Prisoner->IsGettingUp() || Prisoner->IsSeated() || Prisoner->IsAdminSpectating()
		|| (Tactile && Tactile->GetActiveStation()) || FVector::DistSquared(Prisoner->GetActorLocation(), GetActorLocation()) > FMath::Square(TakeRange))
	{
		return;
	}
	if (Prisoner->GetCarryComponent()->WhatIsInHands() != ERYInHands::Nothing && Prisoner->GetCarryComponent()->WhatIsInHands() != ERYInHands::Tool)
	{
		GymWeightLocal::Tell(Prisoner, TEXT("Once elindekini birak."));
		return;
	}
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Wake(true);
	Prisoner->GetCarryComponent()->AttachCheckedActor(this);
	if (GetHolder() == Prisoner)
	{
		SetInHands(true);
		HolderSpot = Prisoner->GetActorLocation();
		HeldSince = GetWorld()->GetTimeSeconds();
		Multicast_Sound(static_cast<uint8>(ESound::Clank), 0.35f);
	}
}

void AGymWeight::Wake(bool bNeighbours)
{
	LastTouchTime = GetWorld()->GetTimeSeconds();
	if (!bAtHome)
	{
		return;
	}
	bAtHome = false;
	Body->SetSimulatePhysics(true);
	Body->WakeRigidBody();
	if (!bNeighbours || IsDumbbell())
	{
		return;
	}
	for (TActorIterator<AGymWeight> It(GetWorld()); It; ++It)
	{
		if (*It != this && It->bAtHome && !It->IsDumbbell() && FVector::DistSquared(It->GetActorLocation(), Home.GetLocation()) < FMath::Square(34.0))
		{
			It->Wake(false); // it leaned on this one or lay on it
		}
	}
}

bool AGymWeight::CanKeepHolding(const ACH_Prisoner* Holder) const
{
	const URYTactileComponent* Tactile = Holder->GetTactileComponent();
	return Holder->GetCarriedActor() == this && !Holder->IsTased() && !Holder->IsGettingUp() && !Holder->IsSeated() && !Holder->IsAdminSpectating()
		&& Holder->GetEquippedToolSlot() == 0 && !Holder->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation());
}

void AGymWeight::DropFrom(ACH_Prisoner* Holder)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only what is in his own hands
	if (!HasAuthority() || !Holder || Holder->GetCarriedActor() != this)
	{
		return;
	}
	HolderSpot = Holder->GetActorLocation();
	SetInHands(false);
	Holder->GetCarryComponent()->Server_DropCarriedActor();
	// Out of the hand it hung in, not out of the middle of the body
	const FVector Hand = HolderSpot + Holder->GetActorForwardVector() * 42.0 + (IsDumbbell() ? Holder->GetActorRightVector() * 24.0 : FVector::ZeroVector) - FVector(0.0, 0.0, 12.0);
	PutDownSafely(Hand);
	Body->SetPhysicsLinearVelocity(Holder->GetVelocity() * 0.6);
	ForceNetUpdate();
}

void AGymWeight::PutDownSafely(const FVector& Before)
{
	const GymWeightLocal::FKind& K = GymWeightLocal::Of(Kind);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GymPutDown), false, this);
	const FCollisionObjectQueryParams Solid(ECC_TO_BITFIELD(ECC_WorldStatic) | ECC_TO_BITFIELD(ECC_WorldDynamic));
	FVector To = Before;
	FHitResult Wall;
	const float Size = K.bDumbbell ? 12.f : K.Radius;
	if (GetWorld()->SweepSingleByObjectType(Wall, HolderSpot, Before, FQuat::Identity, Solid, FCollisionShape::MakeSphere(Size), Params))
	{
		To = Wall.bStartPenetrating ? HolderSpot : FVector(Wall.Location);
	}
	SetInHands(false);
	SetActorLocation(To, false, nullptr, ETeleportType::TeleportPhysics);
	bAtHome = false;
	if (!Body->IsSimulatingPhysics())
	{
		Body->SetSimulatePhysics(true);
	}
	Body->WakeRigidBody();
	Body->SetPhysicsLinearVelocity(FVector::ZeroVector);
	Body->SetPhysicsAngularVelocityInDegrees(FVector::ZeroVector);
	const double Now = GetWorld()->GetTimeSeconds();
	LastTouchTime = Now;
	IgnoredBody = nullptr;
}

void AGymWeight::Throw(ACH_Prisoner* Thrower, float Charge)
{
	if (!HasAuthority() || !Thrower || GetHolder() != Thrower)
	{
		return;
	}
	const GymWeightLocal::FKind& K = GymWeightLocal::Of(Kind);
	const FVector Eye = Thrower->GetActorLocation() + FVector(0.0, 0.0, Thrower->BaseEyeHeight);
	const FRotator Look = Thrower->GetControlRotation();
	const FVector Dir = Look.Vector();
	const FVector Right = FRotationMatrix(Look).GetUnitAxis(EAxis::Y);
	HolderSpot = Thrower->GetActorLocation();
	Thrower->GetCarryComponent()->Server_DropCarriedActor();
	PutDownSafely(Eye + Dir * 52.0 + (K.bDumbbell ? Right * 18.0 : FVector::ZeroVector) - FVector(0.0, 0.0, 8.0));
	// The dumbbell flies as it lay in the fist, a plate standing across the throw
	SetActorRotation(K.bDumbbell ? FRotator(0.f, Look.Yaw, 0.f).Quaternion() : FRotationMatrix::MakeFromZX(Dir, FVector::UpVector).ToQuat(), ETeleportType::TeleportPhysics);

	const double Heavy = FMath::Clamp(FMath::Sqrt(8.0 / FMath::Max(1.f, K.Mass)), 0.5, 1.25);
	const double Speed = FMath::Lerp(ThrowSpeed.X, ThrowSpeed.Y, static_cast<double>(FMath::Clamp(Charge, 0.f, 1.f))) * Heavy;
	Body->SetPhysicsLinearVelocity(Dir * Speed + FVector(0.0, 0.0, 0.28 * Speed) + Thrower->GetVelocity() * FVector(0.5, 0.5, 0.0));
	Body->SetPhysicsAngularVelocityInDegrees(Right * (K.bDumbbell ? 160.0 : 60.0));
	IgnoredBody = Thrower;
	IgnoreUntil = GetWorld()->GetTimeSeconds() + 0.6;
	Multicast_Sound(static_cast<uint8>(ESound::Whoosh), 0.4f + 0.5f * Charge);
	ForceNetUpdate();
}

bool AGymWeight::ServerCurl(ACH_Prisoner* Prisoner)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!HasAuthority() || !IsDumbbell() || GetHolder() != Prisoner || Now < NextCurlTime || !CanKeepHolding(Prisoner))
	{
		return false;
	}
	NextCurlTime = Now + CurlSeconds * 0.92;
	UCOMP_Stamina* Energy = Prisoner->GetStaminaComponent();
	return !Energy || Energy->TryExert(CurlEnergy);
}

void AGymWeight::GoHome()
{
	LostTime = 0.f;
	LastTouchTime = GetWorld()->GetTimeSeconds();
	Body->SetSimulatePhysics(false);
	SetInHands(false);
	SetActorLocationAndRotation(Home.GetLocation(), Home.GetRotation(), false, nullptr, ETeleportType::TeleportPhysics);
	bAtHome = true;
	ForceNetUpdate();
}

void AGymWeight::ServerTick(float DeltaSeconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (ACH_Prisoner* Holder = GetHolder())
	{
		LastTouchTime = Now;
		LostTime = 0.f;
		HolderSpot = Holder->GetActorLocation();
		if (!CanKeepHolding(Holder))
		{
			SetInHands(false);
			if (Holder->GetCarriedActor() == this)
			{
				Holder->GetCarryComponent()->Server_DropCarriedActor();
			}
			else
			{
				DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
			}
			PutDownSafely(HolderSpot + Holder->GetActorForwardVector() * 40.0);
		}
		return;
	}
	if (bInHands)
	{
		PutDownSafely(GetActorLocation()); // the holder left the game with it
	}
	if (bAtHome || (!Body->IsAnyRigidBodyAwake() && (GFrameCounter + Kind) % 5 != 0))
	{
		return; // nothing moves it; one that lies about looks now and then who walks into it
	}
	TouchBodies();
	const FVector At = GetActorLocation();
	const double FromHome = FVector::Dist(At, Home.GetLocation());
	LostTime = FromHome > HomeRadius || At.Z < USeaWaterLibrary::GetSeaLevelZ(this) ? LostTime + DeltaSeconds : 0.f;
	if (LostTime > 3.f || Now - LastTouchTime > ReturnAfter)
	{
		GoHome();
	}
}

void AGymWeight::TouchBodies()
{
	const GymWeightLocal::FKind& K = GymWeightLocal::Of(Kind);
	const double Now = GetWorld()->GetTimeSeconds();
	const FVector At = Body->GetComponentLocation();
	const float Size = K.bDumbbell ? 9.f : FMath::Min(K.Radius, 13.f);
	for (TActorIterator<ACharacter> It(GetWorld()); It; ++It)
	{
		const UCapsuleComponent* Capsule = It->GetCapsuleComponent();
		const FVector Off = At - It->GetActorLocation();
		if (!Capsule || Off.SizeSquared2D() > FMath::Square(80.0) || !Capsule->IsQueryCollisionEnabled() || (*It == IgnoredBody.Get() && Now < IgnoreUntil))
		{
			continue;
		}
		const float Radius = Capsule->GetScaledCapsuleRadius();
		if (Off.Size2D() > Radius + Size || FMath::Abs(Off.Z) > Capsule->GetScaledCapsuleHalfHeight() + Size)
		{
			continue;
		}
		const FVector N = Off.GetSafeNormal2D(UE_KINDA_SMALL_NUMBER, It->GetActorForwardVector()); // from him to it
		const FVector Velocity = Body->GetPhysicsLinearVelocity();
		const FVector His = It->GetVelocity() * FVector(1.0, 1.0, 0.0);
		const double Into = -((Velocity - His) | N);
		if (Into <= 20.0 || Now < NextShoveTime)
		{
			continue;
		}
		NextShoveTime = Now + 0.15;
		if (Velocity.SizeSquared() > FMath::Square(260.0) && -(Velocity | N) > 180.0)
		{
			// It flew into him: he gets a push, it falls down before him
			const double Push = FMath::Min(static_cast<double>(MostShove), -(Velocity | N) * 0.045 * K.Mass);
			It->LaunchCharacter(-N * Push + FVector(0.0, 0.0, 60.0), false, false);
			Body->SetPhysicsLinearVelocity((Velocity - N * (Velocity | N) * 1.2) * 0.4);
			Multicast_Sound(static_cast<uint8>(ESound::Thud), 0.35f);
			LastTouchTime = Now;
			continue;
		}
		if (Off.Z > 0.0 || His.SizeSquared() < FMath::Square(60.0))
		{
			continue; // one that lies on the ground is pushed along by his feet
		}
		const FVector Way = (His.GetSafeNormal() * 0.7 + N * 0.3).GetSafeNormal2D();
		Body->WakeRigidBody();
		Body->AddImpulse(Way * His.Size() * FMath::Min(1.0, 7.0 / K.Mass) * 0.8, NAME_None, true);
		LastTouchTime = Now;
	}
}

void AGymWeight::OnBodyHit(UPrimitiveComponent* HitComponent, AActor* OtherActor, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit)
{
	const double Change = NormalImpulse.Size() / FMath::Max(0.5f, GymWeightLocal::Of(Kind).Mass); // the speed the hit took or gave, cm/s
	const UStaticMeshComponent* Piece = Cast<UStaticMeshComponent>(OtherComp);
	const bool bIron = Piece && Piece->GetStaticMesh() && Piece->GetStaticMesh()->GetName().StartsWith(TEXT("SM_Dorm_Gym_")) && !Piece->GetStaticMesh()->GetName().Contains(TEXT("Mat")); // another weight, the rack, the bench
	if (bAtHome)
	{
		if (Change > 25.0)
		{
			Wake(true); // something heavy knocked it out of its place
		}
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Change < 55.0 || Now < NextSoundTime)
	{
		return;
	}
	NextSoundTime = Now + 0.11;
	Multicast_Sound(static_cast<uint8>(bIron ? ESound::Clank : ESound::Thud), FMath::Clamp(static_cast<float>(Change) / 520.f, 0.12f, 1.f));
}

void AGymWeight::Multicast_Sound_Implementation(uint8 What, float Strength)
{
	const ESound Which = static_cast<ESound>(What);
	const TArray<TObjectPtr<USoundBase>>& List = Which == ESound::Clank ? ClankSounds : ThudSounds;
	USoundBase* Sound = Which == ESound::Whoosh ? WhooshSound.Get() : List.Num() > 0 ? List[FMath::RandHelper(List.Num())].Get() : nullptr;
	if (Sound && GetNetMode() != NM_DedicatedServer)
	{
		// The small ones ring higher than the big ones
		const float Pitch = FMath::GetMappedRangeValueClamped(FVector2f(3.f, 20.f), FVector2f(1.18f, 0.9f), GymWeightLocal::Of(Kind).Mass);
		UGameplayStatics::PlaySoundAtLocation(this, Sound, GetActorLocation(), FMath::Clamp(Strength, 0.f, 1.f), Pitch * FMath::FRandRange(0.95f, 1.05f), 0.f, NearSound);
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// Every other machine; see ASportsBall

void AGymWeight::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority())
	{
		ServerTick(DeltaSeconds);
	}
	else
	{
		SetInHands(GetAttachParentActor() != nullptr);
		if (!GetAttachParentActor() && NetTime >= 0.0)
		{
			FollowServer(DeltaSeconds);
		}
	}
	UpdateVisual();
}

void AGymWeight::FollowServer(float DeltaSeconds)
{
	const float Since = static_cast<float>(GetWorld()->GetTimeSeconds() - NetTime);
	const FVector Here = GetActorLocation();
	if (NetVelocity.IsNearlyZero(1.0) && FVector::DistSquared(Here, NetLocation) < 0.04 && GetActorQuat().AngularDistance(NetRotation) < 0.01f)
	{
		return; // lies still
	}
	FVector Target = NetLocation + NetVelocity * FMath::Min(Since, 0.12f);
	Target.Z = NetLocation.Z + NetVelocity.Z * FMath::Min(Since, 0.05f); // a bounce cannot be foreseen: not through the ground
	if (FVector::DistSquared(Here, Target) > FMath::Square(400.0))
	{
		SetActorLocationAndRotation(NetLocation, NetRotation);
		return;
	}
	const FVector Carried = Since < 0.12f ? FVector(Here + NetVelocity * DeltaSeconds) : Here;
	SetActorLocationAndRotation(FMath::VInterpTo(Carried, Target, DeltaSeconds, 16.f), FMath::QInterpTo(GetActorQuat(), NetRotation, DeltaSeconds, 18.f));
}

void AGymWeight::PostNetReceive()
{
	Super::PostNetReceive();
	if (!HasAuthority() && Body->IsSimulatingPhysics())
	{
		Body->SetSimulatePhysics(false); // the engine switches it on with the first update
	}
}

void AGymWeight::OnRep_ReplicatedMovement()
{
	// Not Super: it would switch this copy's own physics on
	const FRepMovement& Rep = GetReplicatedMovement();
	NetLocation = Rep.Location;
	NetVelocity = Rep.LinearVelocity;
	NetRotation = Rep.Rotation.Quaternion();
	NetTime = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
}

// ---------------------------------------------------------------------------------------------------------------------
// In the hands

void AGymWeight::ShowCurl()
{
	CurlStart = GetWorld()->GetTimeSeconds();
}

bool AGymWeight::IsCurling() const
{
	return CurlStart >= 0.0 && GetWorld()->GetTimeSeconds() - CurlStart < CurlSeconds;
}

void AGymWeight::ShowInOwnView(const ACH_Prisoner& Holder, float Charge, float Curl)
{
	const GymWeightLocal::FKind& K = GymWeightLocal::Of(Kind);
	URYFirstPersonHands* Hands = Holder.GetFirstPersonHands();
	const USceneComponent* Camera = Hands ? Hands->GetAttachParent() : nullptr;
	if (!Camera)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	FVector Eye, TraceEnd;
	Holder.GetInteractionTrace(Eye, TraceEnd);
	const FTransform View(Holder.GetControlRotation(), Eye);
	const float Sway = FMath::Clamp(static_cast<float>(Holder.GetVelocity().Size2D()) / 300.f, 0.f, 1.f) * FMath::Sin(static_cast<float>(Now) * 9.f) * 0.7f;

	FTransform InView, InFist;
	if (K.bDumbbell)
	{
		// G-148: one movement there and back without a stop, over when the body's clip is, which is highest around the middle too
		const float Up = FMath::Square(FMath::Sin(UE_PI * Curl));
		FVector At = FMath::Lerp(FVector(44.0, 19.0, -23.0 + Sway), FVector(33.0, 14.0, -12.0), static_cast<double>(Up));
		At += FVector(-6.0, 2.0, 6.0) * Charge;
		if (Charge >= 1.f)
		{
			At += FMath::VRand() * 0.25;
		}
		// The handle across the view, a little turned in; the palm comes towards him on the way up
		InView = FTransform(FRotator(6.f + 14.f * Charge, 78.f - 6.f * Up, 0.f).Quaternion(), At);
		// The thumb's side of the right fist: outwards while it hangs with the palm up. HoldInFist wants z towards the thumb
		InFist = FTransform(FRotationMatrix::MakeFromZX(InView.GetRotation().GetForwardVector(), FVector::UpVector).ToQuat(), At);
	}
	else
	{
		const double Away = 34.0 + 0.55 * K.Radius;
		FVector At(Away - 8.0 * Charge, 0.0, -10.0 - 0.7 * K.Radius + Sway + 4.0 * Charge);
		if (Charge >= 1.f)
		{
			At += FMath::VRand() * 0.25;
		}
		InView = FTransform(FRotator(18.f + 16.f * Charge, 0.f, 0.f).Quaternion(), At); // lies in both hands, tipped towards him
	}

	// Close to a wall it is held nearer, not inside it. G-148: the hands too, and all of it as much smaller: in the picture nothing moves while he turns past the wall
	float Size = 1.f;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GymHeld), false, &Holder);
	Params.AddIgnoredActor(this);
	FHitResult Wall;
	if (GetWorld()->SweepSingleByObjectType(Wall, Eye, View.TransformPosition(InView.GetLocation()), FQuat::Identity, FCollisionObjectQueryParams(ECC_TO_BITFIELD(ECC_WorldStatic)),
		FCollisionShape::MakeSphere(K.bDumbbell ? 8.f : 0.6f * K.Radius), Params) && !Wall.bStartPenetrating)
	{
		Size = FMath::Max(Wall.Time, 0.5f);
	}
	if (K.bDumbbell)
	{
		Hands->HoldInFist(InFist, Size, true);
	}
	else
	{
		Hands->HoldBetweenHands(InView, FVector(K.Radius, K.Radius, 0.5 * K.Thickness), Size);
	}
	// On the camera as it still stands: it turns to where he looks only after all ticks, and takes along what hangs on it - the hands, and this through the carry point.
	// Put to where it will look already now, the thing would turn twice and run ahead of the hands
	Visual->SetWorldTransform(FTransform(InView.GetRotation(), InView.GetLocation() * Size, FVector(Size)) * FTransform(Camera->GetComponentQuat(), Eye));
}

void AGymWeight::TickBeforeHandsOf(ACH_Prisoner* Prisoner)
{
	ACH_Prisoner* Old = BeforeHandsOf.Get();
	const ETickingGroup Group = Prisoner ? TG_DuringPhysics : TG_PostPhysics; // UCOMP_PrisonerTools poses the hands in the first
	if (Old == Prisoner && PrimaryActorTick.TickGroup == Group)
	{
		return;
	}
	if (Old)
	{
		Old->GetToolsComponent()->RemoveTickPrerequisiteActor(this);
		RemoveTickPrerequisiteActor(Old);
	}
	if (Prisoner)
	{
		AddTickPrerequisiteActor(Prisoner);
		Prisoner->GetToolsComponent()->AddTickPrerequisiteActor(this);
	}
	SetTickGroup(Group);
	BeforeHandsOf = Prisoner;
}

float AGymWeight::Debug_TurnView(ACH_Prisoner* Holder, FRotator PerFrame, int32 Frames, int32 CurlFrames)
{
	URYFirstPersonHands* Hands = Holder ? Holder->GetFirstPersonHands() : nullptr;
	if (!Hands || !Holder->Controller || !GetWorld() || GetWorld()->IsGameWorld())
	{
		return -1.f;
	}
	FVector InHand[2];
	double Most = 0.0;
	for (int32 i = 0; i < Frames; ++i)
	{
		const FRotator Look = Holder->Controller->GetControlRotation() + (i > 0 ? PerFrame : FRotator::ZeroRotator);
		Holder->Controller->SetControlRotation(Look);
		Holder->SetActorRotation(FRotator(0.0, Look.Yaw, 0.0));
		ShowInOwnView(*Holder, 0.f, CurlFrames > 0 ? FMath::Min(1.f, static_cast<float>(i) / CurlFrames) : 0.f);
		Hands->UpdateHands(1.f / 60.f, true, nullptr);
		Hands->GetAttachParent()->SetWorldRotation(Look);
		for (int32 H = IsDumbbell() ? 1 : 0; H < 2; ++H)
		{
			FTransform Fist;
			FRYHandRig::BodyGrip(Cast<USkeletalMesh>(Hands->GetSkinnedAsset()), Fist, H);
			Fist = Fist * Hands->GetSocketTransform(H == 0 ? TEXT("LeftHand") : TEXT("RightHand"));
			const FVector There = Fist.InverseTransformPosition(Visual->GetComponentLocation());
			InHand[H] = i == 0 ? There : InHand[H];
			Most = FMath::Max(Most, FVector::Dist(There, InHand[H]));
		}
	}
	return static_cast<float>(Most);
}

void AGymWeight::UpdateVisual()
{
	ACH_Prisoner* Holder = GetHolder();
	const bool bOwnView = Holder && Holder->IsLocallyControlled() && !Holder->IsThirdPerson();
	TickBeforeHandsOf(bOwnView ? Holder : nullptr);
	if (!Holder)
	{
		if (bWasHeld)
		{
			bWasHeld = false;
			CurlStart = -1.0;
			Visual->SetRelativeTransform(FTransform::Identity);
		}
		return;
	}
	bWasHeld = true;
	NetTime = -1.0; // a position from before he took it must not pull it back after the throw

	if (bOwnView)
	{
		ShowInOwnView(*Holder, Holder->GetInteractionComponent()->GetGymCharge(), IsCurling() ? static_cast<float>(GetWorld()->GetTimeSeconds() - CurlStart) / CurlSeconds : 0.f);
		return;
	}
	const USkeletalMeshComponent* Mesh = Holder->GetMesh();
	if (!Mesh)
	{
		return;
	}
	const GymWeightLocal::FKind& K = GymWeightLocal::Of(Kind);
	FTransform Grip;
	if (!K.bDumbbell)
	{
		// Lies on both hands before the belly
		Visual->SetWorldTransform(Holder->GetCarryComponent()->HoldInBodyHands(FVector(K.Radius, K.Radius, 0.5 * K.Thickness)));
	}
	else if (FRYHandRig::BodyGrip(Mesh->GetSkeletalMeshAsset(), Grip))
	{
		const FTransform Fist = Grip * Mesh->GetSocketTransform(GymWeightLocal::HandBone);
		Visual->SetWorldTransform(FTransform(FRotationMatrix::MakeFromXZ(Fist.GetUnitAxis(EAxis::Z), Fist.GetUnitAxis(EAxis::X)).ToQuat(), Fist.GetLocation()));
	}
}

FText AGymWeight::GetInteractPrompt_Implementation() const
{
	return GetAttachParentActor() ? FText::GetEmpty() : RYUseKeys::Line(ERYUse::Take, IsDumbbell() ? TEXT("Dambili Al") : TEXT("Agirligi Al"));
}
