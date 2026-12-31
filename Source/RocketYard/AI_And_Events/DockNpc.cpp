#include "AI_And_Events/DockNpc.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "Player/COMP_Avatar.h"
#include "UObject/ConstructorHelpers.h"

USkeletalMeshComponent* FDockNpc::Create(AActor* Owner, USceneComponent* Parent, const FVector& FeetOffset)
{
	USkeletalMeshComponent* Mesh = Owner->CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("NpcMesh"));
	Mesh->SetupAttachment(Parent);
	Mesh->SetRelativeLocation(FeetOffset);
	Mesh->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	static ConstructorHelpers::FObjectFinder<USkeletalMesh> MeshFinder(TEXT("/Game/Art/Characters/ClubBartender/SK_ClubBartender.SK_ClubBartender"));
	if (MeshFinder.Succeeded())
	{
		Mesh->SetSkeletalMesh(MeshFinder.Object);
	}
	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/ClubBartender/Anim_ClubBartender_Idle.Anim_ClubBartender_Idle"));
	if (IdleFinder.Succeeded())
	{
		Mesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		Mesh->AnimationData.AnimToPlay = IdleFinder.Object;
		Mesh->AnimationData.bSavedLooping = true;
		Mesh->AnimationData.bSavedPlaying = true;
	}
	return Mesh;
}

UBoxComponent* FDockNpc::CreateInteractBox(AActor* Owner, USceneComponent* Parent, const FVector& Center, const FVector& Extent)
{
	UBoxComponent* Box = Owner->CreateDefaultSubobject<UBoxComponent>(TEXT("InteractBox"));
	Box->SetupAttachment(Parent);
	Box->SetRelativeLocation(Center);
	Box->SetBoxExtent(Extent);
	Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	Box->SetCollisionResponseToAllChannels(ECR_Ignore);
	Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
	return Box;
}

bool FDockNpc::Dress(USkeletalMeshComponent* Mesh, const FRYShipFitRow& Fit)
{
	if (!Mesh)
	{
		return false;
	}
	const bool bAvatar = UCOMP_Avatar::Dress(Mesh, Fit.TraderLook, true) != nullptr; // G-161
	if (!bAvatar && Fit.TraderMesh && Mesh->GetSkeletalMeshAsset() != Fit.TraderMesh)
	{
		Mesh->EmptyOverrideMaterials();
		Mesh->SetSkeletalMesh(Fit.TraderMesh);
	}
	if (Fit.TraderIdle && Mesh->GetSkeletalMeshAsset())
	{
		// G-185: only play an idle animation whose skeleton matches the dressed mesh (prevents twisted/crippled croupier pose)
		const USkeleton* MeshSkel = Mesh->GetSkeletalMeshAsset()->GetSkeleton();
		UAnimSequence* AnimToUse = (Fit.TraderIdle->GetSkeleton() == MeshSkel) ? Fit.TraderIdle.Get() : nullptr;
		if (!AnimToUse && bAvatar)
		{
			AnimToUse = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle.Anim_Prisoner_V3_Idle"));
		}
		if (AnimToUse && Mesh->AnimationData.AnimToPlay != AnimToUse)
		{
			Mesh->AnimationData.AnimToPlay = AnimToUse;
			Mesh->PlayAnimation(AnimToUse, true);
		}
	}
	else if (bAvatar && Mesh->GetSkeletalMeshAsset())
	{
		UAnimSequence* AvatarIdle = LoadObject<UAnimSequence>(nullptr, TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle.Anim_Prisoner_V3_Idle"));
		if (AvatarIdle && Mesh->AnimationData.AnimToPlay != AvatarIdle)
		{
			Mesh->AnimationData.AnimToPlay = AvatarIdle;
			Mesh->PlayAnimation(AvatarIdle, true);
		}
	}
	return bAvatar || Fit.TraderMesh != nullptr;
}

void FDockNpc::DressCroupier(USkeletalMeshComponent* Mesh, const FRYShipFitRow& Fit, int32 Number, float EdgeHeight)
{
	constexpr float HandsHeight = 71.f; // CASINO_TOP of Tools/Blender/fix_clips_g167.py: where the palms of Trader_Casino_Idle rest, over his feet
	constexpr float StepHeight = 26.f;  // STEP of Tools/Blender/build_dealer_step_g355.py
	if (!Mesh || !Mesh->GetOwner())
	{
		return;
	}
	FRYShipFitRow Own = Fit;
	if (Number > 0 && !Fit.TraderLook.IsNone())
	{
		Own.TraderLook = FName(*FString::Printf(TEXT("%s_%d"), *Fit.TraderLook.ToString(), Number + 1));
	}
	Dress(Mesh, Own);

	const float Rise = FMath::Max(EdgeHeight - HandsHeight, 0.f);
	FVector Feet = Mesh->GetRelativeLocation();
	Feet.Z = Rise;
	Mesh->SetRelativeLocation(Feet);
	static const FName StepName(TEXT("CroupierStep"));
	AActor* Owner = Mesh->GetOwner();
	UStaticMeshComponent* Step = FindObjectFast<UStaticMeshComponent>(Owner, StepName);
	UStaticMesh* StepMesh = Step ? nullptr : LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Art/Ships/Casino/SM_Casino_DealerStep.SM_Casino_DealerStep"));
	if (!Step && StepMesh)
	{
		Step = NewObject<UStaticMeshComponent>(Owner, StepName);
		Step->SetStaticMesh(StepMesh);
		Step->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Step->SetCanEverAffectNavigation(false);
		Step->SetCullDistance(2500.f);
		Step->SetupAttachment(Mesh->GetAttachParent());
		Step->RegisterComponent();
		Owner->AddInstanceComponent(Step);
	}
	if (Step)
	{
		Step->SetRelativeLocationAndRotation(Feet, FRotator::ZeroRotator);
		Step->SetRelativeScale3D(FVector(1.f, 1.f, FMath::Max(Rise / StepHeight, 0.01f)));
	}
}

void FDockNpc::PlayIdle(USkeletalMeshComponent* Mesh)
{
	if (Mesh && Mesh->AnimationData.AnimToPlay && !Mesh->IsPlaying())
	{
		Mesh->PlayAnimation(Mesh->AnimationData.AnimToPlay, true);
	}
}
