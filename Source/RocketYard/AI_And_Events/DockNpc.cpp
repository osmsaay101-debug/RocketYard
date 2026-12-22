#include "AI_And_Events/DockNpc.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "GameFramework/Actor.h"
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

void FDockNpc::Dress(USkeletalMeshComponent* Mesh, USkeletalMesh* Body, UAnimSequence* Idle)
{
	if (!Mesh)
	{
		return;
	}
	if (Body && Mesh->GetSkeletalMeshAsset() != Body)
	{
		Mesh->EmptyOverrideMaterials();
		Mesh->SetSkeletalMesh(Body);
	}
	if (Idle && Mesh->AnimationData.AnimToPlay != Idle)
	{
		Mesh->AnimationData.AnimToPlay = Idle;
		Mesh->PlayAnimation(Idle, true);
	}
}

void FDockNpc::PlayIdle(USkeletalMeshComponent* Mesh)
{
	if (Mesh && Mesh->AnimationData.AnimToPlay && !Mesh->IsPlaying())
	{
		Mesh->PlayAnimation(Mesh->AnimationData.AnimToPlay, true);
	}
}
