#include "AI_And_Events/MineCreature.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "WorkStations/RYRockChips.h"
#include "WorkStations/TunnelMine.h"
#include "Animation/AnimInstanceProxy.h"
#include "Animation/AnimSequence.h"
#include "AnimationRuntime.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

// =====================================================================================================================
// Animation
// =====================================================================================================================

/** Samples the current clip, mixed with the last one while the blend runs. The worker thread only sees this copy. */
struct FMineCreatureAnimProxy : public FAnimInstanceProxy
{
	explicit FMineCreatureAnimProxy(UAnimInstance* InInstance) : FAnimInstanceProxy(InInstance) {}

	virtual void PreUpdate(UAnimInstance* InInstance, float DeltaSeconds) override
	{
		FAnimInstanceProxy::PreUpdate(InInstance, DeltaSeconds);
		const UMineCreatureAnim* A = CastChecked<UMineCreatureAnim>(InInstance);
		Clip = A->Clip;
		LastClip = A->LastClip;
		Time = A->Time;
		LastTime = A->LastTime;
		bLoop = A->bLoop;
		bLastLoop = A->bLastLoop;
		Blend = FMath::SmoothStep(0.f, 1.f, A->Blend);
	}

	virtual bool Evaluate(FPoseContext& Output) override
	{
		Sample(Clip, Time, bLoop, Output);
		if (Blend < 1.f && LastClip)
		{
			FPoseContext Old(Output);
			Sample(LastClip, LastTime, bLastLoop, Old);
			for (const FCompactPoseBoneIndex Bone : Output.Pose.ForEachBoneIndex())
			{
				FTransform Mixed;
				Mixed.Blend(Old.Pose[Bone], Output.Pose[Bone], Blend);
				Output.Pose[Bone] = Mixed;
			}
		}
		return true;
	}

private:
	static void Sample(const UAnimSequence* Anim, float At, bool bLooping, FPoseContext& Out)
	{
		Out.ResetToRefPose();
		if (Anim)
		{
			FAnimationPoseData Data(Out);
			Anim->GetAnimationPose(Data, FAnimExtractContext(static_cast<double>(At), false, FDeltaTimeRecord(), bLooping));
		}
	}

	const UAnimSequence* Clip = nullptr;
	const UAnimSequence* LastClip = nullptr;
	float Time = 0.f;
	float LastTime = 0.f;
	float Blend = 1.f;
	bool bLoop = true;
	bool bLastLoop = true;
};

FAnimInstanceProxy* UMineCreatureAnim::CreateAnimInstanceProxy()
{
	return new FMineCreatureAnimProxy(this);
}

void UMineCreatureAnim::DestroyAnimInstanceProxy(FAnimInstanceProxy* InProxy)
{
	delete static_cast<FMineCreatureAnimProxy*>(InProxy);
}

void UMineCreatureAnim::Play(UAnimSequence* NewClip, bool bNewLoop, float NewBlendSeconds, bool bRestart)
{
	if (!NewClip || (NewClip == Clip && !bRestart))
	{
		return;
	}
	LastClip = Clip;
	LastTime = Time;
	bLastLoop = bLoop;
	Clip = NewClip;
	bLoop = bNewLoop;
	Time = 0.f;
	Blend = LastClip && NewBlendSeconds > 0.f ? 0.f : 1.f;
	BlendSeconds = FMath::Max(0.01f, NewBlendSeconds);
}

void UMineCreatureAnim::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);
	if (!Clip)
	{
		return;
	}
	const float Length = FMath::Max(0.01f, Clip->GetPlayLength());
	Time += DeltaSeconds * Rate;
	Time = bLoop ? FMath::Fmod(Time, Length) : FMath::Min(Time, Length);
	Blend = FMath::Min(1.f, Blend + DeltaSeconds / BlendSeconds);
}

// =====================================================================================================================
// Creature
// =====================================================================================================================

namespace
{
	const TCHAR* KindName(EMineCreatureType Type)
	{
		return Type == EMineCreatureType::Rat ? TEXT("Rat") : Type == EMineCreatureType::Bat ? TEXT("Bat") : TEXT("Crab");
	}

	FMineCreatureRow FallbackRow(EMineCreatureType Type)
	{
		FMineCreatureRow R;
		if (Type == EMineCreatureType::Bat)
		{
			R.Health = 1.f; R.Damage = 6.f; R.MoveSpeed = 430.f; R.NoticeCm = 1800.f; R.AttackRangeCm = 110.f;
			R.AttackSeconds = 0.6f; R.BiteAtSeconds = 0.3f; R.PauseSeconds = 1.8f;
		}
		else if (Type == EMineCreatureType::Crab)
		{
			R.Health = 6.f; R.Damage = 22.f; R.MoveSpeed = 150.f; R.NoticeCm = 1100.f; R.AttackRangeCm = 150.f;
			R.AttackSeconds = 1.f; R.BiteAtSeconds = 0.6f; R.PauseSeconds = 1.1f; R.ClipSpeed = 150.f;
		}
		return R;
	}

	void TellAttacker(const ACH_Prisoner* Prisoner, const TCHAR* Text, ENotifySeverity Severity)
	{
		if (APC_PrisonerController* PC = Prisoner ? Cast<APC_PrisonerController>(Prisoner->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

AMineCreature::AMineCreature()
{
	PrimaryActorTick.bCanEverTick = true;
	bReplicates = true;
	SetReplicateMovement(true);
	SetNetUpdateFrequency(20.f);
	SetNetCullDistanceSquared(FMath::Square(6000.f));
	AutoPossessAI = EAutoPossessAI::Disabled;
	bUseControllerRotationYaw = false;

	UCapsuleComponent* Capsule = GetCapsuleComponent();
	Capsule->InitCapsuleSize(28.f, 28.f);
	Capsule->SetCollisionResponseToChannel(ECC_Camera, ECR_Ignore);

	GetMesh()->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	GetMesh()->SetAnimationMode(EAnimationMode::AnimationCustomMode);
	GetMesh()->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;

	UCharacterMovementComponent* Move = GetCharacterMovement();
	Move->bRunPhysicsWithNoController = true;
	Move->MaxStepHeight = 45.f;
	Move->SetWalkableFloorAngle(58.f);
	Move->MaxAcceleration = 1800.f;
	Move->BrakingDecelerationWalking = 1400.f;
	Move->BrakingDecelerationFlying = 900.f;
	Move->bUseRVOAvoidance = true;
	Move->AvoidanceConsiderationRadius = 160.f;

	LootMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LootMesh"));
	LootMesh->SetupAttachment(RootComponent);
	LootMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	LootMesh->SetRelativeLocation(FVector(42.f, 0.f, -6.f));
	LootMesh->SetRelativeScale3D(FVector(0.1f));
	LootMesh->SetVisibility(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> OreAsset(TEXT("/Game/Art/MineElevator/SM_MineOreNode_Iron.SM_MineOreNode_Iron"));
	static ConstructorHelpers::FObjectFinder<USoundBase> HitAsset(TEXT("/Game/Audio/Environment/SC_Mole_Whack.SC_Mole_Whack"));
	static ConstructorHelpers::FObjectFinder<UDataTable> TableAsset(TEXT("/Game/Data/DT_MineCreatures.DT_MineCreatures"));
	LootMesh->SetStaticMesh(OreAsset.Object);
	HitSound = HitAsset.Object;
	CreatureTable = TableAsset.Object;
}

void AMineCreature::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME_CONDITION(AMineCreature, Type, COND_InitialOnly);
	DOREPLIFETIME(AMineCreature, ActState);
	DOREPLIFETIME(AMineCreature, bHasLoot);
}

float AMineCreature::HalfHeightOf(EMineCreatureType InType)
{
	return InType == EMineCreatureType::Crab ? 46.f : InType == EMineCreatureType::Bat ? 24.f : 28.f;
}

const FMineCreatureRow& AMineCreature::Row() const
{
	static const FMineCreatureRow Fallbacks[3] = { FallbackRow(EMineCreatureType::Rat), FallbackRow(EMineCreatureType::Bat), FallbackRow(EMineCreatureType::Crab) };
	const FMineCreatureRow* Found = CreatureTable ? CreatureTable->FindRow<FMineCreatureRow>(KindName(Type), TEXT("MineCreature"), false) : nullptr;
	return Found ? *Found : Fallbacks[static_cast<uint8>(Type)];
}

void AMineCreature::Setup(EMineCreatureType InType, ATunnelMine* InMine)
{
	Type = InType;
	Mine = InMine;
	HealthLeft = Row().Health;
	ActState.Act = Type == EMineCreatureType::Rat ? EMineCreatureAct::Idle : EMineCreatureAct::Sleep;
}

void AMineCreature::BeginPlay()
{
	Super::BeginPlay();
	Dress();
	Wobble = FMath::FRandRange(0.f, 10.f);
}

void AMineCreature::Dress()
{
	if (bDressed && DressedAs == Type)
	{
		return;
	}
	bDressed = true;
	DressedAs = Type;

	const float Half = HalfHeightOf(Type);
	GetCapsuleComponent()->SetCapsuleSize(Half, Half);
	// Walkers stand on the bottom of the capsule, the bat's origin is the middle of its body
	const FVector Offset(0.f, 0.f, Type == EMineCreatureType::Bat ? 0.f : -Half - 1.f);
	GetMesh()->SetRelativeLocation(Offset);
	BaseTranslationOffset = Offset;

	const FString Kind = KindName(Type);
	const FString Folder = TEXT("/Game/Art/MineCreatures/");
	if (USkeletalMesh* Body = LoadObject<USkeletalMesh>(nullptr, *FString::Printf(TEXT("%sSK_Mine%s.SK_Mine%s"), *Folder, *Kind, *Kind)))
	{
		GetMesh()->SetSkeletalMesh(Body);
	}
	GetMesh()->SetAnimInstanceClass(UMineCreatureAnim::StaticClass());

	Clips.Reset();
	static const TCHAR* RatClips[] = { TEXT("Idle"), TEXT("Run"), TEXT("Attack"), TEXT("Hit"), TEXT("Death") };
	static const TCHAR* BatClips[] = { TEXT("Sleep"), TEXT("Fly"), TEXT("Attack"), TEXT("Hit"), TEXT("Death") };
	static const TCHAR* CrabClips[] = { TEXT("Sleep"), TEXT("Wake"), TEXT("Walk"), TEXT("Attack"), TEXT("Hit"), TEXT("Death") };
	const TArrayView<const TCHAR* const> Names = Type == EMineCreatureType::Rat ? TArrayView<const TCHAR* const>(RatClips)
		: Type == EMineCreatureType::Bat ? TArrayView<const TCHAR* const>(BatClips) : TArrayView<const TCHAR* const>(CrabClips);
	for (const TCHAR* Name : Names)
	{
		const FString Asset = FString::Printf(TEXT("Anim_Mine%s_%s"), *Kind, Name);
		if (UAnimSequence* Clip = LoadObject<UAnimSequence>(nullptr, *(Folder + Asset + TEXT(".") + Asset)))
		{
			Clips.Add(Name, Clip);
		}
	}

	if (HasAuthority())
	{
		GetCharacterMovement()->SetMovementMode(Type == EMineCreatureType::Bat ? MOVE_Flying : MOVE_Falling);
	}
	PlayAct(0.f);
}

void AMineCreature::OnRep_Type()
{
	if (HasActorBegunPlay())
	{
		Dress();
	}
}

void AMineCreature::OnRep_Act()
{
	ActTime = 0.f;
	FlinchLeft = 0.f;
	if (bDressed)
	{
		PlayAct(0.15f);
	}
	if (IsDead())
	{
		// The body stops neither players nor the next blow (blows look for pawns)
		GetCapsuleComponent()->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
		GetCapsuleComponent()->SetCollisionObjectType(ECC_PhysicsBody);
	}
}

void AMineCreature::OnRep_Loot()
{
	LootMesh->SetVisibility(bHasLoot);
}

UMineCreatureAnim* AMineCreature::Anim() const
{
	return Cast<UMineCreatureAnim>(GetMesh()->GetAnimInstance());
}

void AMineCreature::PlayAct(float BlendSeconds)
{
	UMineCreatureAnim* A = Anim();
	if (!A)
	{
		return;
	}
	auto Clip = [this](const TCHAR* First, const TCHAR* Second)
	{
		const TObjectPtr<UAnimSequence>* Found = Clips.Find(First);
		Found = Found ? Found : Clips.Find(Second);
		return Found ? Found->Get() : nullptr;
	};
	const TCHAR* Going = Type == EMineCreatureType::Rat ? TEXT("Run") : Type == EMineCreatureType::Bat ? TEXT("Fly") : TEXT("Walk");
	switch (ActState.Act)
	{
	case EMineCreatureAct::Sleep:  A->Play(Clip(TEXT("Sleep"), TEXT("Idle")), true, FMath::Max(BlendSeconds, 0.6f), false); break;
	case EMineCreatureAct::Wake:   A->Play(Clip(TEXT("Wake"), Going), Type != EMineCreatureType::Crab, BlendSeconds, true); break;
	case EMineCreatureAct::Idle:   A->Play(Clip(TEXT("Idle"), Going), true, BlendSeconds, false); break;
	case EMineCreatureAct::Move:   A->Play(Clip(Going, TEXT("Idle")), true, BlendSeconds, false); break;
	case EMineCreatureAct::Attack: A->Play(Clip(TEXT("Attack"), Going), false, 0.08f, true); break;
	case EMineCreatureAct::Dead:   A->Play(Clip(TEXT("Death"), TEXT("Hit")), false, 0.08f, true); break;
	}
}

void AMineCreature::SetAct(EMineCreatureAct NewAct, bool bAgain)
{
	if (ActState.Act == NewAct && !bAgain)
	{
		return;
	}
	ActState.Act = NewAct;
	++ActState.Serial;
	bBitten = false;
	OnRep_Act();
	ForceNetUpdate();
}

void AMineCreature::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	ActTime += DeltaSeconds;
	if (IsDead() && Type == EMineCreatureType::Bat && BaseTranslationOffset.Z > -15.f)
	{
		// Its origin is the middle of the capsule: the dead body sinks to the floor instead of floating above it
		BaseTranslationOffset.Z = FMath::Max(-15.0, BaseTranslationOffset.Z - 45.0 * DeltaSeconds);
		GetMesh()->SetRelativeLocation(BaseTranslationOffset);
	}

	if (HasAuthority() && !IsDead())
	{
		Think(DeltaSeconds);
	}

	// Feet keep up with the ground; a crab that only turns shuffles on the spot
	if (UMineCreatureAnim* A = Anim())
	{
		if (FlinchLeft > 0.f)
		{
			A->Rate = 1.f;
			FlinchLeft -= DeltaSeconds;
			if (FlinchLeft <= 0.f && ActState.Act != EMineCreatureAct::Dead)
			{
				PlayAct(0.15f);
			}
		}
		else if (ActState.Act == EMineCreatureAct::Move && Type != EMineCreatureType::Bat)
		{
			A->Rate = FMath::Clamp(static_cast<float>(GetVelocity().Size2D()) / FMath::Max(1.f, Row().ClipSpeed), 0.35f, 1.5f);
		}
		else
		{
			// The crab has no clip for standing: it walks very slowly on the spot
			A->Rate = Type == EMineCreatureType::Crab && ActState.Act == EMineCreatureAct::Idle ? 0.2f : 1.f;
		}
	}
	if (ActState.Act == EMineCreatureAct::Move && URYTactileFX::ShowsCosmetics(this))
	{
		NextCry -= DeltaSeconds;
		if (NextCry <= 0.f)
		{
			NextCry = FMath::FRandRange(1.8f, 4.5f);
			Cry(0.7f);
		}
	}
}

// =====================================================================================================================
// Thinking (server)
// =====================================================================================================================

ACH_Prisoner* AMineCreature::FindTarget() const
{
	ACH_Prisoner* Best = nullptr;
	float BestWay = Row().NoticeCm;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		// Nobody is bitten while lying on the ground
		if (It->IsTased() || It->IsGettingUp() || !It->GetController())
		{
			continue;
		}
		const float Way = Mine.IsValid() ? Mine->GetWayLength(GetActorLocation(), It->GetActorLocation()) : FVector::Dist(GetActorLocation(), It->GetActorLocation());
		if (Way < BestWay)
		{
			BestWay = Way;
			Best = *It;
		}
	}
	return Best;
}

ACH_Prisoner* AMineCreature::FindLightOnMe(float MaxCm) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!It->GetToolsComponent() || !It->GetToolsComponent()->IsFlashlightLit())
		{
			continue;
		}
		const FVector Eye = It->GetPawnViewLocation();
		const FVector To = GetActorLocation() - Eye;
		if (To.SizeSquared() > FMath::Square(MaxCm) || FVector::DotProduct(To.GetSafeNormal(), It->GetBaseAimRotation().Vector()) < 0.955f)
		{
			continue;
		}
		FHitResult Hit;
		FCollisionQueryParams Params(SCENE_QUERY_STAT(CreatureLight), false, *It);
		Params.AddIgnoredActor(this);
		if (!GetWorld()->LineTraceSingleByChannel(Hit, Eye, GetActorLocation(), ECC_Visibility, Params))
		{
			return *It;
		}
	}
	return nullptr;
}

void AMineCreature::MoveTowards(const FVector& Goal, float SpeedFactor)
{
	const FVector Way = Mine.IsValid() ? Mine->GetWayPoint(GetActorLocation(), Goal) : Goal;
	FVector Dir = Way - GetActorLocation();
	UCharacterMovementComponent* Move = GetCharacterMovement();
	if (Type == EMineCreatureType::Bat)
	{
		// At head height, fluttering up, down and sideways
		Wobble += GetWorld()->GetDeltaSeconds();
		const float Floor = Mine.IsValid() ? static_cast<float>(Mine->GetActorLocation().Z) : static_cast<float>(Goal.Z) - 90.f;
		Dir.Z = Floor + 165.f + 28.f * FMath::Sin(Wobble * 3.1f) - GetActorLocation().Z;
		Dir = Dir.GetSafeNormal() + FVector(-Dir.Y, Dir.X, 0.f).GetSafeNormal() * 0.45f * FMath::Sin(Wobble * 2.3f);
		Move->MaxFlySpeed = Row().MoveSpeed * SpeedFactor;
	}
	else
	{
		Dir.Z = 0.f;
		Move->MaxWalkSpeed = Row().MoveSpeed * SpeedFactor;
	}
	AddMovementInput(Dir.GetSafeNormal(), 1.f);
	FaceTo(GetActorLocation() + (GetVelocity().SizeSquared2D() > 400.f ? GetVelocity() : Dir), GetWorld()->GetDeltaSeconds(), Type == EMineCreatureType::Crab ? 130.f : 520.f);
	SetAct(EMineCreatureAct::Move);
}

void AMineCreature::FaceTo(const FVector& Loc, float DeltaSeconds, float DegreesPerSecond)
{
	const FVector Dir = Loc - GetActorLocation();
	if (Dir.SizeSquared2D() > 1.f)
	{
		SetActorRotation(FMath::RInterpConstantTo(GetActorRotation(), FRotator(0.f, Dir.Rotation().Yaw, 0.f), DeltaSeconds, DegreesPerSecond));
	}
}

void AMineCreature::HearNoise(const FVector& Loc)
{
	if (Type == EMineCreatureType::Bat && ActState.Act == EMineCreatureAct::Sleep && FVector::Dist(Loc, GetActorLocation()) < 1100.f && FMath::FRand() < 0.12f)
	{
		SetAct(EMineCreatureAct::Wake);
	}
}

void AMineCreature::Think(float DeltaSeconds)
{
	const FMineCreatureRow& R = Row();
	SinceBite += DeltaSeconds;
	ThinkIn -= DeltaSeconds;
	const bool bDecide = ThinkIn <= 0.f;
	if (bDecide)
	{
		ThinkIn = FMath::FRandRange(0.15f, 0.25f);
		Target = FindTarget();
	}
	ACH_Prisoner* Prey = Target.Get();
	const float Distance = Prey ? FVector::Dist2D(Prey->GetActorLocation(), GetActorLocation()) : 1e6f;

	switch (ActState.Act)
	{
	case EMineCreatureAct::Sleep:
		if (bDecide && ((Prey && Distance < (Type == EMineCreatureType::Crab ? 230.f : 170.f)) || (Type == EMineCreatureType::Bat && FindLightOnMe(1100.f))))
		{
			SetAct(EMineCreatureAct::Wake);
		}
		return;

	case EMineCreatureAct::Wake:
		if (Prey)
		{
			FaceTo(Prey->GetActorLocation(), DeltaSeconds, 160.f);
		}
		if (ActTime > (Type == EMineCreatureType::Crab ? 0.9f : 0.35f))
		{
			SetAct(EMineCreatureAct::Idle);
		}
		return;

	case EMineCreatureAct::Attack:
		if (Prey && !bBitten)
		{
			FaceTo(Prey->GetActorLocation(), DeltaSeconds, Type == EMineCreatureType::Crab ? 90.f : 400.f);
		}
		if (!bBitten && ActTime >= R.BiteAtSeconds)
		{
			bBitten = true;
			Bite();
		}
		if (ActTime >= R.AttackSeconds && ActState.Act == EMineCreatureAct::Attack)
		{
			SinceBite = 0.f;
			SetAct(EMineCreatureAct::Idle);
		}
		return;

	default:
		break;
	}

	// A light in its face drives a flying bat off
	if (bDecide && Type == EMineCreatureType::Bat && FleeLeft <= 0.f)
	{
		if (const ACH_Prisoner* Holder = FindLightOnMe(750.f))
		{
			FleeLeft = 2.6f;
			const FVector Away = (GetActorLocation() - Holder->GetActorLocation()).GetSafeNormal2D();
			FleeGoal = GetActorLocation() + Away * 1400.f;
		}
	}

	if (FleeLeft > 0.f)
	{
		FleeLeft -= DeltaSeconds;
		MoveTowards(FleeGoal, 1.15f);
		if (bHasLoot && (FVector::Dist2D(GetActorLocation(), FleeGoal) < 130.f || FleeLeft <= 0.f))
		{
			Destroy(); // gone into its hole with the ore
		}
		return;
	}

	if (!Prey && Type == EMineCreatureType::Crab && ActState.Act == EMineCreatureAct::Idle && ActTime > 5.f)
	{
		SetAct(EMineCreatureAct::Sleep); // a rock again
		return;
	}
	if (!Prey)
	{
		SetAct(Type == EMineCreatureType::Bat ? EMineCreatureAct::Move : EMineCreatureAct::Idle);
		return;
	}

	const bool bSamePlace = !Mine.IsValid() || Mine->GetTunnelAt(GetActorLocation()) == Mine->GetTunnelAt(Prey->GetActorLocation()) || Distance < R.AttackRangeCm;
	if (bSamePlace && Distance < R.AttackRangeCm)
	{
		const float Off = FMath::Abs(FMath::FindDeltaAngleDegrees(GetActorRotation().Yaw, (Prey->GetActorLocation() - GetActorLocation()).Rotation().Yaw));
		FaceTo(Prey->GetActorLocation(), DeltaSeconds, Type == EMineCreatureType::Crab ? 130.f : 520.f);
		if (SinceBite >= R.PauseSeconds && Off < 35.f)
		{
			SetAct(EMineCreatureAct::Attack, true);
			if (Type != EMineCreatureType::Crab)
			{
				// The leap of the bite
				Shove((Prey->GetActorLocation() - GetActorLocation()).GetSafeNormal2D() * 260.f + FVector(0.f, 0.f, Type == EMineCreatureType::Rat ? 120.f : -60.f), Type == EMineCreatureType::Rat);
			}
		}
		else if (Type == EMineCreatureType::Bat)
		{
			// Circles its prey between two bites
			MoveTowards(Prey->GetActorLocation() + (GetActorLocation() - Prey->GetActorLocation()).GetSafeNormal2D().RotateAngleAxis(70.f, FVector::UpVector) * 190.f, 0.6f);
		}
		else if (Off < 25.f)
		{
			SetAct(EMineCreatureAct::Idle);
		}
		return;
	}
	MoveTowards(Prey->GetActorLocation());
}

void AMineCreature::Shove(const FVector& Velocity, bool bOverrideZ)
{
	if (Type == EMineCreatureType::Bat)
	{
		GetCharacterMovement()->Velocity = Velocity;
	}
	else
	{
		LaunchCharacter(Velocity, true, bOverrideZ);
	}
}

void AMineCreature::Bite()
{
	ACH_Prisoner* Prey = Target.Get();
	const FMineCreatureRow& R = Row();
	if (!Prey || Prey->IsTased() || FVector::Dist2D(Prey->GetActorLocation(), GetActorLocation()) > R.AttackRangeCm * 1.3f)
	{
		return; // dodged
	}
	Prey->ApplyHealthDamage(R.Damage);
	Multicast_Bite(Prey);

	if (Type == EMineCreatureType::Crab)
	{
		const FVector Push = (Prey->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		Prey->LaunchCharacter(Push * 380.f + FVector(0.f, 0.f, 170.f), true, true);
		TellAttacker(Prey, TEXT("Tas yengec ezdi! Arkasina gec, kabugu onden kirilmaz."), ENotifySeverity::Danger);
	}
	else if (Type == EMineCreatureType::Rat && !bHasLoot && FMath::FRand() < 0.5f)
	{
		UCOMP_PrisonerStash* Stash = Prey->GetStashComponent();
		if (Stash && !Stash->HasInfiniteItems() && Stash->CountItem(false, FName(TEXT("IronOre"))) > 0 && Stash->TakeItem(false, FName(TEXT("IronOre")), 1) > 0)
		{
			bHasLoot = true;
			OnRep_Loot();
			FleeLeft = 14.f;
			FleeGoal = Mine.IsValid() ? Mine->GetGalleryEnd(GetActorLocation()) : GetActorLocation() - GetActorForwardVector() * 2000.f;
			SetAct(EMineCreatureAct::Move);
			TellAttacker(Prey, TEXT("Fare cevherini kapti! Deligine girmeden YAKALA!"), ENotifySeverity::Warning);
		}
	}
	else if (Type == EMineCreatureType::Bat)
	{
		FleeLeft = 1.1f;
		FleeGoal = GetActorLocation() + GetActorRotation().Vector().RotateAngleAxis(FMath::RandBool() ? 150.f : -150.f, FVector::UpVector) * 900.f;
	}
}

void AMineCreature::TakeToolHit(ACH_Prisoner* Attacker, const FVector& HitLoc)
{
	if (!HasAuthority() || IsDead())
	{
		return;
	}
	float Power = 1.f;
	const bool bAsleep = ActState.Act == EMineCreatureAct::Sleep;
	if (Type == EMineCreatureType::Crab && !bAsleep && Attacker)
	{
		// The shell covers it from the front and the sides
		const FVector From = (Attacker->GetActorLocation() - GetActorLocation()).GetSafeNormal2D();
		if (FVector::DotProduct(From, GetActorForwardVector()) > -0.25f)
		{
			Power = 0.34f;
		}
	}
	HealthLeft -= Power;
	Multicast_Hit(HitLoc, Power < 1.f ? 1 : 0);
	if (HealthLeft <= 0.01f)
	{
		Die(Attacker);
		return;
	}
	if (Power < 1.f)
	{
		TellAttacker(Attacker, TEXT("Kazma kabuktan sekti! Arkasindan vur."), ENotifySeverity::Warning);
	}
	else if (Type != EMineCreatureType::Crab && Attacker)
	{
		const FVector Back = (GetActorLocation() - Attacker->GetActorLocation()).GetSafeNormal2D();
		Shove(Back * 330.f + FVector(0.f, 0.f, 120.f), true);
		SinceBite = FMath::Min(SinceBite, Row().PauseSeconds * 0.4f);
	}
	if (bAsleep)
	{
		SetAct(EMineCreatureAct::Wake);
	}
}

void AMineCreature::Crush()
{
	if (HasAuthority() && !IsDead())
	{
		Multicast_Hit(GetActorLocation(), 0);
		Die(nullptr);
	}
}

void AMineCreature::Die(ACH_Prisoner* Killer)
{
	SetAct(EMineCreatureAct::Dead);
	SetLifeSpan(6.f);
	GetCharacterMovement()->SetMovementMode(MOVE_Falling);

	// The ore a rat stole comes back; a crab has two grown into its shell
	const int32 Ore = bHasLoot ? 1 : (Type == EMineCreatureType::Crab && Killer ? 2 : 0);
	for (int32 i = 0; i < Ore; ++i)
	{
		FInventoryItemData Item;
		Item.ItemId = FName(TEXT("IronOre"));
		Item.DisplayName = FText::FromString(TEXT("Demir Cevheri"));
		Item.Category = EItemCategory::LegalQuota;
		Item.BaseValue = 35;
		Item.Quantity = 1;
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AdjustIfPossibleButAlwaysSpawn;
		if (AItemPickupActor* Pickup = GetWorld()->SpawnActor<AItemPickupActor>(AItemPickupActor::StaticClass(), GetActorLocation() + FVector(i * 30.f, 0.f, 30.f), FRotator::ZeroRotator, Params))
		{
			Pickup->InitDroppedItem(Item, false, FVector(FMath::FRandRange(-60.f, 60.f), FMath::FRandRange(-60.f, 60.f), 160.f));
		}
	}
	bHasLoot = false;
	OnRep_Loot();
	if (Killer)
	{
		TellAttacker(Killer, Type == EMineCreatureType::Rat ? TEXT("Tunel faresini hakladin!") : Type == EMineCreatureType::Bat ? TEXT("Yarasayi yere indirdin!")
			: TEXT("Tas yengeci devirdin! Kabugundan cevher dustu."), ENotifySeverity::Success);
	}
}

// =====================================================================================================================
// Sounds and effects (every machine)
// =====================================================================================================================

void AMineCreature::Cry(float Volume) const
{
	const ERYProcSfx Voice = Type == EMineCreatureType::Crab ? ERYProcSfx::Click : ERYProcSfx::Squeak;
	const float Pitch = Type == EMineCreatureType::Bat ? FMath::FRandRange(1.6f, 1.9f) : Type == EMineCreatureType::Rat ? FMath::FRandRange(0.8f, 1.05f) : FMath::FRandRange(0.5f, 0.65f);
	URYTactileFX::Sound(this, nullptr, Voice, GetActorLocation(), Volume, Pitch);
}

void AMineCreature::Multicast_Hit_Implementation(FVector_NetQuantize Loc, uint8 Kind)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	if (Kind == 1)
	{
		URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Sparks(14));
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, Loc, 1.f, 0.8f);
	}
	else
	{
		UGameplayStatics::PlaySoundAtLocation(this, HitSound, Loc, 1.f, FMath::FRandRange(0.85f, 1.05f));
		URYTactileFX::Burst(this, Loc, FVector::UpVector, Type == EMineCreatureType::Crab ? FRYBurstParams::Chips(FLinearColor(0.4f, 0.28f, 0.16f), 10) : FRYBurstParams::Dust(FLinearColor(0.24f, 0.19f, 0.16f), 7));
		Cry();
	}
	const TObjectPtr<UAnimSequence>* Flinch = Clips.Find(TEXT("Hit"));
	UMineCreatureAnim* A = Anim();
	if (A && Flinch && ActState.Act != EMineCreatureAct::Dead && ActState.Act != EMineCreatureAct::Attack)
	{
		A->Play(*Flinch, false, 0.05f, true);
		FlinchLeft = (*Flinch)->GetPlayLength();
	}
}

void AMineCreature::Multicast_Bite_Implementation(ACH_Prisoner* Victim)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	Cry(1.2f);
	if (!Victim)
	{
		return;
	}
	const float Weight = Type == EMineCreatureType::Crab ? 1.f : 0.5f;
	URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Victim->GetActorLocation(), 0.6f + 0.6f * Weight, Type == EMineCreatureType::Crab ? 0.8f : 1.3f);
	if (Type == EMineCreatureType::Crab)
	{
		URYTactileFX::Puff(this, GetActorLocation() + GetActorForwardVector() * 80.f - FVector(0.f, 0.f, 40.f), FVector::UpVector, FLinearColor(0.42f, 0.31f, 0.19f), 1.4f);
	}
	// These do nothing unless the victim is the player of this machine
	URYTactileFX::ScreenFlash(Victim, FLinearColor(0.7f, 0.04f, 0.02f), 0.3f + 0.25f * Weight, 0.35f);
	URYTactileFX::CameraKick(Victim, FVector(-6.f * Weight, 0.f, -3.f * Weight), FRotator(-5.f * Weight, FMath::FRandRange(-4.f, 4.f), FMath::FRandRange(-3.f, 3.f)));
}

void AMineCreature::Debug_PoseForEditorPicture(EMineCreatureType InType, FName ClipName, float AtSeconds)
{
	if (!GetWorld() || GetWorld()->IsGameWorld())
	{
		return;
	}
	Type = InType;
	Dress();
	if (const TObjectPtr<UAnimSequence>* Clip = Clips.Find(ClipName))
	{
		GetMesh()->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		GetMesh()->SetAnimation(*Clip);
		GetMesh()->SetUpdateAnimationInEditor(true);
		GetMesh()->SetPosition(AtSeconds, false);
		GetMesh()->TickAnimation(0.f, false);
		GetMesh()->RefreshBoneTransforms();
		GetMesh()->MarkRenderDynamicDataDirty();
	}
}
