#include "Audio/COMP_Footsteps.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Audio/RYFootstepSet.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

UCOMP_Footsteps::UCOMP_Footsteps()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickInterval = 0.5f; // only re-binds when the anim instance was replaced
	SetIsReplicatedByDefault(false);

	static ConstructorHelpers::FObjectFinder<URYFootstepSet> SetFinder(TEXT("/Game/Audio/Player/Footsteps/DA_Footsteps.DA_Footsteps"));
	if (SetFinder.Succeeded())
	{
		FootstepSet = SetFinder.Object;
	}
}

void UCOMP_Footsteps::BeginPlay()
{
	Super::BeginPlay();
	BindToAnimInstance();
}

void UCOMP_Footsteps::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	BindToAnimInstance();
}

void UCOMP_Footsteps::BindToAnimInstance()
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	URYCharacterAnimInstance* Instance = Character && Character->GetMesh() ? Cast<URYCharacterAnimInstance>(Character->GetMesh()->GetAnimInstance()) : nullptr;
	if (Instance == BoundInstance.Get())
	{
		return;
	}
	if (URYCharacterAnimInstance* Old = BoundInstance.Get())
	{
		Old->OnFootPlant.Remove(PlantHandle);
	}
	BoundInstance = Instance;
	PlantHandle = Instance ? Instance->OnFootPlant.AddUObject(this, &UCOMP_Footsteps::HandleFootPlant) : FDelegateHandle();
}

bool UCOMP_Footsteps::TraceGround(const FVector& From, FHitResult& OutHit) const
{
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RYFootstep), true, GetOwner());
	Params.bReturnPhysicalMaterial = true;
	Params.bReturnFaceIndex = true; // the face says which material of a multi-material mesh (beach / grass) was stepped on
	return GetWorld() && GetWorld()->LineTraceSingleByChannel(OutHit, From + FVector(0.f, 0.f, 30.f), From - FVector(0.f, 0.f, 60.f), ECC_Visibility, Params);
}

FName UCOMP_Footsteps::GetSurfaceAt(const FVector& WorldLocation) const
{
	FHitResult Hit;
	if (!TraceGround(WorldLocation, Hit))
	{
		return NAME_None;
	}
	return ResolveSurface(Hit, nullptr);
}

FName UCOMP_Footsteps::ResolveSurface(const FHitResult& Hit, FString* OutDescription) const
{
	if (!FootstepSet)
	{
		return NAME_None;
	}
	const UPhysicalMaterial* PhysMat = Hit.PhysMaterial.Get();
	if (PhysMat && PhysMat->SurfaceType != SurfaceType_Default)
	{
		for (const FRYFootstepSurface& Surface : FootstepSet->Surfaces)
		{
			if (Surface.PhysicalSurfaces.Contains(PhysMat->SurfaceType))
			{
				if (OutDescription)
				{
					*OutDescription = FString::Printf(TEXT("physmat %s"), *PhysMat->GetName());
				}
				return Surface.Name;
			}
		}
	}

	// No surface type on the ground: go by names, most specific first (the material of the face that was hit)
	TArray<FString> Names;
	if (UPrimitiveComponent* Comp = Hit.GetComponent())
	{
		int32 Section = 0;
		if (UMaterialInterface* FaceMat = Hit.FaceIndex >= 0 ? Comp->GetMaterialFromCollisionFaceIndex(Hit.FaceIndex, Section) : nullptr)
		{
			Names.Add(FaceMat->GetName());
		}
		else if (UMaterialInterface* First = Comp->GetMaterial(0))
		{
			Names.Add(First->GetName());
		}
		if (const UStaticMeshComponent* MeshComp = Cast<UStaticMeshComponent>(Comp))
		{
			if (MeshComp->GetStaticMesh())
			{
				Names.Add(MeshComp->GetStaticMesh()->GetName());
			}
		}
	}
	if (PhysMat)
	{
		Names.Add(PhysMat->GetName());
	}
	if (const AActor* Actor = Hit.GetActor())
	{
		Names.Add(Actor->GetName());
	}
	if (OutDescription)
	{
		*OutDescription = FString::Join(Names, TEXT(" | "));
	}
	for (const FString& Raw : Names)
	{
		const FString Name = Raw.ToLower();
		for (const FRYFootstepSurface& Surface : FootstepSet->Surfaces)
		{
			for (const FString& Word : Surface.Keywords)
			{
				if (!Word.IsEmpty() && Name.Contains(Word))
				{
					return Surface.Name;
				}
			}
		}
	}
	return FootstepSet->DefaultSurface;
}

void UCOMP_Footsteps::HandleFootPlant(bool bLeftFoot)
{
	const ACharacter* Character = Cast<ACharacter>(GetOwner());
	if (!Character || !FootstepSet || !GetWorld() || GetWorld()->GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	const UCharacterMovementComponent* Move = Character->GetCharacterMovement();
	if (Move && !Move->IsMovingOnGround())
	{
		return;
	}
	USkeletalMeshComponent* Mesh = Character->GetMesh();
	const FName Socket = bLeftFoot ? LeftFootSocket : RightFootSocket;
	const FVector FootLoc = Mesh && Mesh->DoesSocketExist(Socket) ? Mesh->GetSocketLocation(Socket) : Character->GetActorLocation();

	FHitResult Hit;
	FString Description;
	const FName SurfaceName = TraceGround(FootLoc, Hit) ? ResolveSurface(Hit, &Description) : FootstepSet->DefaultSurface;
	const FRYFootstepSurface* Surface = FootstepSet->FindSurface(SurfaceName);
	if (!Surface)
	{
		Surface = FootstepSet->FindSurface(FootstepSet->DefaultSurface);
	}

	const float Speed = Character->GetVelocity().Size2D();
	float Volume = Character->bIsCrouched ? FootstepSet->CrouchVolume
		: FMath::GetMappedRangeValueClamped(FVector2D(150.f, FootstepSet->RunSpeed), FVector2D(FootstepSet->WalkVolume, FootstepSet->RunVolume), Speed);
	Volume *= Surface ? Surface->Volume : 1.f;

	++StepCount;
	LastStepTime = GetWorld()->GetTimeSeconds();
	bLastStepLeft = bLeftFoot;
	LastSurface = Surface ? Surface->Name : NAME_None;
	LastHitDescription = Description;
	LastVolume = Volume;

	if (Surface && Surface->Sounds.Num() > 0)
	{
		if (USoundBase* Sound = Surface->Sounds[FMath::RandRange(0, Surface->Sounds.Num() - 1)])
		{
			const FVector At = Hit.bBlockingHit ? FVector(Hit.ImpactPoint) : FootLoc;
			UGameplayStatics::PlaySoundAtLocation(this, Sound, At, Volume, FMath::FRandRange(0.92f, 1.08f), 0.f, FootstepSet->Attenuation);
		}
	}
}
