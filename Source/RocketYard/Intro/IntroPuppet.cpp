#include "Intro/IntroPuppet.h"

#include "Audio/COMP_Footsteps.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Player/COMP_Avatar.h"

namespace RYCuffs
{
	// SM_Handcuff (Tools/Blender/build_handcuffs_g315.py): the arm goes along X, the eye of its lock is so far out on Y; cm
	constexpr double EyeAt = 9.0, LinkPitch = 2.35;
	constexpr int32 NumLinks = 4;
	/** The arms are a little thicker than the cuff is made for; it sits so far behind the wrist */
	constexpr double Size = 1.12, BehindWrist = 2.8;
	const FName Hands[2] = { TEXT("LeftHand"), TEXT("RightHand") }, Elbows[2] = { TEXT("LeftForeArm"), TEXT("RightForeArm") };
}

void UIntroPrisonerAnim::GatherInputs(FRYAnimInputs& Out) const
{
	if (const AIntroPuppet* Puppet = Cast<AIntroPuppet>(GetOwningActor()))
	{
		Puppet->Fill(Out);
	}
}

void UIntroGuardAnim::GatherInputs(FRYAnimInputs& Out) const
{
	if (const AIntroPuppet* Puppet = Cast<AIntroPuppet>(GetOwningActor()))
	{
		Puppet->Fill(Out);
	}
}

AIntroPuppet::AIntroPuppet()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostPhysics; // after the body has its pose: the cuffs follow the wrists
	bReplicates = false;
	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Soles"));
	Body = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(RootComponent);
	Body->SetRelativeRotation(FRotator(0.f, -90.f, 0.f)); // the bodies look along +Y
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetGenerateOverlapEvents(false);
	Body->SetAnimationMode(EAnimationMode::AnimationBlueprint);
	Body->VisibilityBasedAnimTickOption = EVisibilityBasedAnimTickOption::AlwaysTickPose;
	Avatar = CreateDefaultSubobject<UCOMP_Avatar>(TEXT("Avatar"));
	Footsteps = CreateDefaultSubobject<UCOMP_Footsteps>(TEXT("Footsteps"));
}

void AIntroPuppet::DressAsPrisoner(const FRYAvatar& Look)
{
	Body->SetAnimInstanceClass(UIntroPrisonerAnim::StaticClass());
	Avatar->SetLeader(Body, true);
	if (!Avatar->Wear(Look))
	{
		Avatar->Wear(FRYAvatarTables::Preset(TEXT("Prisoner_1")));
	}
	Avatar->Sharpen(40.f);
}

void AIntroPuppet::PutInCuffs()
{
	const auto Add = [this](const TCHAR* Path)
	{
		UStaticMeshComponent* C = NewObject<UStaticMeshComponent>(this);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(LoadObject<UStaticMesh>(nullptr, Path));
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCanEverAffectNavigation(false);
		C->SetUsingAbsoluteScale(true);
		C->SetupAttachment(RootComponent);
		C->RegisterComponent();
		return C;
	};
	while (Cuffs.Num() < 2)
	{
		Cuffs.Add(Add(TEXT("/Game/Art/Props/Handcuffs/SM_Handcuff.SM_Handcuff")));
	}
	while (Links.Num() < RYCuffs::NumLinks)
	{
		Links.Add(Add(TEXT("/Game/Art/Props/Handcuffs/SM_Handcuff_Link.SM_Handcuff_Link")));
		Links.Last()->SetCastShadow(false);
	}
}

void AIntroPuppet::MoveCuffs()
{
	FVector Wrist[2], Along[2], Eye[2];
	for (int32 H = 0; H < 2; ++H)
	{
		Wrist[H] = Body->GetSocketLocation(RYCuffs::Hands[H]);
		Along[H] = (Wrist[H] - Body->GetSocketLocation(RYCuffs::Elbows[H])).GetSafeNormal();
	}
	if (Along[0].IsNearlyZero() || Along[1].IsNearlyZero())
	{
		return;
	}
	const FVector Across = (Wrist[1] - Wrist[0]).GetSafeNormal(), Ahead = GetActorForwardVector();
	for (int32 H = 0; H < 2; ++H)
	{
		// The locks look at each other and a little down and out, so the chain hangs where one sees it
		const FVector To = Across * (H == 0 ? 1.0 : -1.0) + Ahead * 0.65 - FVector::UpVector * 0.55;
		const FQuat Turn = FRotationMatrix::MakeFromXY(Along[H], To).ToQuat();
		const FVector At = Wrist[H] - Along[H] * RYCuffs::BehindWrist;
		Cuffs[H]->SetWorldTransform(FTransform(Turn, At, FVector(RYCuffs::Size)));
		Eye[H] = At + Turn.GetAxisY() * (RYCuffs::EyeAt * RYCuffs::Size);
	}
	const double Gap = FVector::Dist(Eye[0], Eye[1]), Long = RYCuffs::LinkPitch * (RYCuffs::NumLinks + 1);
	const double Sag = FMath::Sqrt(0.375 * Gap * FMath::Max(0.0, Long - Gap));
	// On a big belly it lies in front of it
	const FVector3f Shape = Avatar->GetBodyShape();
	const FVector Hangs = (Ahead * (0.35 + 1.3 * (Shape.X + Shape.Y)) - FVector::UpVector).GetSafeNormal();
	const auto OnChain = [&Eye, &Hangs, Sag](double T) { return FMath::Lerp(Eye[0], Eye[1], T) + Hangs * (4.0 * Sag * T * (1.0 - T)); };
	for (int32 i = 0; i < Links.Num(); ++i)
	{
		const double T = (i + 1.0) / (RYCuffs::NumLinks + 1.0), Half = 0.5 / (RYCuffs::NumLinks + 1.0);
		const FVector Way = (OnChain(T + Half) - OnChain(T - Half)).GetSafeNormal(KINDA_SMALL_NUMBER, Across);
		const FQuat Turn = FRotationMatrix::MakeFromXZ(Way, i % 2 ? Ahead : FVector::UpVector).ToQuat(); // every other link lies the other way
		Links[i]->SetWorldTransform(FTransform(Turn, OnChain(T), FVector::OneVector));
	}
}

void AIntroPuppet::DressAsGuard(int32 Which)
{
	Body->SetAnimInstanceClass(UIntroGuardAnim::StaticClass());
	Avatar->SetLeader(Body, true);
	const TArray<FName> Looks = FRYAvatarTables::PresetsOf(TEXT("Guard"));
	if (Looks.Num() > 0)
	{
		Avatar->Wear(FRYAvatarTables::Preset(Looks[Which % Looks.Num()]));
	}
	Avatar->Sharpen(40.f);
}

void AIntroPuppet::Put(const FVector& Feet, float Yaw, const FVector& Walks)
{
	Velocity = Walks;
	SetActorLocationAndRotation(Feet, FRotator(0.f, Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
}

void AIntroPuppet::Fill(FRYAnimInputs& Out) const
{
	Out.LocalVelocity = GetActorRotation().UnrotateVector(FVector(Velocity.X, Velocity.Y, 0.0));
	Out.ActIndex = Velocity.IsNearlyZero(5.0) ? Act : INDEX_NONE;
	Out.Mood = Mood;
	if (Cuffs.Num() == 2)
	{
		// Low before the belly, the wrists turned to each other. In the space of the body: it looks along +Y, its left is +X
		const FVector3f Shape = Avatar->GetBodyShape();
		const double Ahead = 30.5 + 13.0 * Shape.X + 9.0 * Shape.Y;
		const double Step = Velocity.IsNearlyZero(5.0) ? 0.0 : FMath::Sin(GetWorld()->GetTimeSeconds() * 6.0 + GetUniqueID() % 7);
		for (int32 H = 0; H < 2; ++H)
		{
			const double S = H == 0 ? 1.0 : -1.0;
			Out.HoldAt[H] = FVector(S * 7.0 + Step * 0.9, Ahead, 70.0 + 4.0 * FMath::Min(1.f, Shape.X + Shape.Y) + FMath::Abs(Step) * 0.8);
			Out.HoldPalm[H] = FVector(-S * 0.95, -0.12, 0.25).GetSafeNormal();
			Out.HoldFingers[H] = FVector(-S * 0.10, 0.50, -0.86).GetSafeNormal();
		}
		Out.bHold = true;
	}
}

void AIntroPuppet::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	URYCharacterAnimInstance* Anim = Cast<URYCharacterAnimInstance>(Body->GetAnimInstance());
	if (Anim && Bound.Get() != Anim) // a new body starts a new graph
	{
		Bound = Anim;
		Anim->OnFootPlant.AddUObject(this, &AIntroPuppet::OnStep);
	}
	if (Cuffs.Num() == 2)
	{
		MoveCuffs();
	}
}

void AIntroPuppet::OnStep(bool bLeft)
{
	Footsteps->PlayStep(GetActorLocation(), static_cast<float>(Velocity.Size2D()));
}
