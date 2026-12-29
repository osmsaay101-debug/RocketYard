#include "Intro/IntroPuppet.h"

#include "Audio/COMP_Footsteps.h"
#include "Components/SkeletalMeshComponent.h"
#include "Player/COMP_Avatar.h"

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
}

void AIntroPuppet::OnStep(bool bLeft)
{
	Footsteps->PlayStep(GetActorLocation(), static_cast<float>(Velocity.Size2D()));
}
