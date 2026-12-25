#include "AI_And_Events/DockNpc.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/SkeletalMesh.h"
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
	if (Fit.TraderIdle && Mesh->AnimationData.AnimToPlay != Fit.TraderIdle)
	{
		Mesh->AnimationData.AnimToPlay = Fit.TraderIdle;
		Mesh->PlayAnimation(Fit.TraderIdle, true);
	}
	return bAvatar || Fit.TraderMesh != nullptr;
}

void FDockNpc::PlayIdle(USkeletalMeshComponent* Mesh)
{
	if (Mesh && Mesh->AnimationData.AnimToPlay && !Mesh->IsPlaying())
	{
		Mesh->PlayAnimation(Mesh->AnimationData.AnimToPlay, true);
	}
}
