#include "Animation/RYRagdoll.h"

#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Character.h"
#include "PhysicsEngine/PhysicsAsset.h"

namespace
{
	const FName RagdollTag(TEXT("RY_Ragdoll"));
}

void RYRagdoll::Start(ACharacter* Character)
{
	USkeletalMeshComponent* Mesh = Character ? Character->GetMesh() : nullptr;
	if (!Mesh || !Mesh->GetPhysicsAsset() || Mesh->ComponentTags.Contains(RagdollTag))
	{
		return;
	}
	Mesh->ComponentTags.Add(RagdollTag);
	if (UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
	{
		Capsule->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Ignore);
	}
	Mesh->SetCollisionProfileName(TEXT("Ragdoll"));
	Mesh->SetAllBodiesSimulatePhysics(true);
	Mesh->SetSimulatePhysics(true);
	Mesh->WakeAllRigidBodies();
	Mesh->bBlendPhysics = true;
}

void RYRagdoll::Stop(ACharacter* Character)
{
	USkeletalMeshComponent* Mesh = Character ? Character->GetMesh() : nullptr;
	if (!Mesh || !Mesh->ComponentTags.Contains(RagdollTag))
	{
		return;
	}
	Mesh->ComponentTags.Remove(RagdollTag);
	Mesh->SetSimulatePhysics(false);
	Mesh->SetAllBodiesSimulatePhysics(false);
	Mesh->bBlendPhysics = false;
	// Back on the capsule where the class defaults put it, with the default collision
	const ACharacter* Defaults = Character->GetClass()->GetDefaultObject<ACharacter>();
	Mesh->SetCollisionProfileName(Defaults && Defaults->GetMesh() ? Defaults->GetMesh()->GetCollisionProfileName() : FName(TEXT("CharacterMesh")));
	const FTransform Relative = Defaults && Defaults->GetMesh() ? Defaults->GetMesh()->GetRelativeTransform() : FTransform(FVector(0.f, 0.f, -88.f));
	if (UCapsuleComponent* Capsule = Character->GetCapsuleComponent())
	{
		Mesh->AttachToComponent(Capsule, FAttachmentTransformRules::KeepRelativeTransform);
		Capsule->SetCollisionResponseToChannel(ECC_PhysicsBody, ECR_Block);
	}
	Mesh->SetRelativeTransform(Relative);
}

bool RYRagdoll::IsActive(const ACharacter* Character)
{
	const USkeletalMeshComponent* Mesh = Character ? Character->GetMesh() : nullptr;
	return Mesh && Mesh->ComponentTags.Contains(RagdollTag);
}
