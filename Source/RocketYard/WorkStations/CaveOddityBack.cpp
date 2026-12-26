// Rocket Yard - G-198: a fish too big for a basket hangs by a rope on the back of who knocked it out. It is the same piece of goods as in the hands or on
// the ground, only attached to him with bOnBack, so nothing can be lost or doubled: whatever ends the carrying ends in PutDown or in Destroy.
#include "WorkStations/CaveOddity.h"

#include "Components/ShapeComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYUseKeys.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_Avatar.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/Tuktuk.h"

namespace BackLocal
{
	/** The bone it hangs on */
	const FName Bone(TEXT("Spine2"));
	// Where the fish hangs in the space of the body's rest pose, as SM_Fish_BackRope was made round it (build_back_rope_g199.py): the middle of its
	// box, where its head points and where its back points
	const FVector Middle(5.1, -40.2, 86.1);
	const FVector Head(0.7071, -0.1228, -0.6964);
	const FVector Back(0.7071, 0.1228, 0.6964);
	/** The rope was tied round a fish of this length (cm) */
	constexpr float Within = 118.f;

	/** The body moves, bends and lies down: from its rest pose to where it is now (world) */
	bool FromRest(const USkeletalMeshComponent& Body, FTransform& Out)
	{
		const USkeletalMesh* Mesh = Body.GetSkeletalMeshAsset();
		const int32 Index = Mesh ? Mesh->GetRefSkeleton().FindBoneIndex(Bone) : INDEX_NONE;
		if (Index == INDEX_NONE)
		{
			return false;
		}
		const FReferenceSkeleton& Bones = Mesh->GetRefSkeleton();
		FTransform Rest = Bones.GetRefBonePose()[Index];
		for (int32 Up = Bones.GetParentIndex(Index); Up != INDEX_NONE; Up = Bones.GetParentIndex(Up))
		{
			Rest *= Bones.GetRefBonePose()[Up];
		}
		Out = Rest.Inverse() * Body.GetSocketTransform(Bone);
		return true;
	}
}

ACaveOddity* ACaveOddity::OnBackOf(const ACH_Prisoner* Prisoner)
{
	if (Prisoner)
	{
		for (const TWeakObjectPtr<ACaveOddity>& Weak : OddLocal::All)
		{
			if (ACaveOddity* O = Weak.Get(); IsValid(O) && O->bOnBack && O->GetBearer() == Prisoner)
			{
				return O;
			}
		}
	}
	return nullptr;
}

bool ACaveOddity::GiveOnBack(ACH_Prisoner* To, const FInventoryItemData& Item)
{
	if (!To || !To->HasAuthority() || !IsTooBig(Item) || OnBackOf(To))
	{
		return false;
	}
	ACaveOddity* Fish = PopGoods(To->GetWorld(), Item, To->GetActorLocation(), FVector::ZeroVector);
	if (!Fish)
	{
		return false;
	}
	Fish->SafeSpot = To->GetActorLocation();
	if (!Fish->HangOnBack(To))
	{
		Fish->Destroy();
		return false;
	}
	return true;
}

bool ACaveOddity::HangOnBack(ACH_Prisoner* Who)
{
	if (!HasAuthority() || !IsValid(Who) || !FitsBack() || OnBackOf(Who) || Who->IsTased() || Who->IsGettingUp() || Who->IsSeated() || Who->IsAdminSpectating())
	{
		return false;
	}
	WakeAbove();
	LeaveBed();
	Release();
	Body->SetSimulatePhysics(false);
	Place = EPlace::Carried;
	bOnBack = true;
	bHandled = true;
	bThrown = false;
	LastHands = Who;
	HeldSince = GetWorld()->GetTimeSeconds();
	HolderSpot = Who->GetActorLocation();
	HolderYaw = static_cast<float>(Who->GetActorRotation().Yaw);
	AttachToComponent(Who->GetRootComponent(), FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	NoteHolder(Who); // nothing bumps into it and nobody takes it off him
	SetNetUpdateFrequency(10.f);
	Wake();
	ForceNetUpdate();
	OddLocal::Tell(Who, FString::Printf(TEXT("%s sırtında, ellerin boş. %s ile indir."), *Goods.DisplayName.ToString(), *RYUseKeys::Tag(RYUseKeys::DropKey())), ENotifySeverity::Success);
	return true;
}

bool ACaveOddity::DropFromBack(ACH_Prisoner* Who)
{
	ACaveOddity* O = Who && Who->HasAuthority() ? OnBackOf(Who) : nullptr;
	if (O)
	{
		O->PutDown(nullptr, true);
	}
	return O != nullptr;
}

bool ACaveOddity::TickOnBack()
{
	ACH_Prisoner* Who = GetBearer();
	if (!IsValid(Who))
	{
		bOnBack = false; // he has left the game: it falls where he was
		return false;
	}
	HolderSpot = Who->GetActorLocation();
	HolderYaw = static_cast<float>(Who->GetActorRotation().Yaw);
	if (Who->IsSeated())
	{
		// Nobody sits down with it: in the tuktuk it goes onto the bed, anywhere else beside the seat
		ATuktuk* Tuktuk = ATuktuk::RiddenBy(Who);
		if (!Tuktuk || !Tuktuk->HasRoom() || !Tuktuk->Stow(this, nullptr))
		{
			PutDown();
		}
	}
	else if (Who->IsTased() || Who->IsGettingUp() || Who->IsAdminSpectating())
	{
		PutDown();
	}
	return true;
}

void ACaveOddity::ShowOnBack(const ACH_Prisoner& Bearer)
{
	const USkeletalMeshComponent* Man = Bearer.GetMesh();
	const UStaticMesh* Mesh = Visual->GetStaticMesh();
	FTransform Now;
	if (!Man || !Mesh || !BackLocal::FromRest(*Man, Now))
	{
		return;
	}
	if (!BackRope && BackRopeMesh)
	{
		BackRope = NewObject<UStaticMeshComponent>(this, NAME_None, RF_Transient);
		BackRope->SetMobility(EComponentMobility::Movable);
		BackRope->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		BackRope->SetCanEverAffectNavigation(false);
		BackRope->SetStaticMesh(BackRopeMesh);
		BackRope->SetupAttachment(Body);
		BackRope->RegisterComponent();
	}
	bVisualMoved = true;
	GlideSince = -1.0;
	// In his own view only their shadow is there
	const bool bUnseen = Bearer.IsLocallyControlled() && !Bearer.IsThirdPerson();
	for (UStaticMeshComponent* Part : { Visual.Get(), BackRope.Get() })
	{
		if (Part && (Part->bHiddenInGame != bUnseen || !Part->bCastHiddenShadow || !Part->IsVisible()))
		{
			Part->SetVisibility(true);
			Part->SetCastHiddenShadow(true);
			Part->SetHiddenInGame(bUnseen);
		}
	}
	// A fat man's back is further out, and so is his rope
	const UCOMP_Avatar* Avatar = Bearer.GetAvatarComponent();
	const double Wide = FMath::Clamp(1.0 + 0.55 * ((Avatar ? Avatar->GetBellyGrowth() : 1.f) - 1.0), 0.95, 1.6);
	const FVector Grown(Wide, Wide, 1.0);
	const double Tall = Now.GetScale3D().GetAbsMax() > 0.0 ? Now.GetScale3D().GetAbsMax() : 1.0;
	if (BackRope)
	{
		BackRope->SetWorldTransform(FTransform(Now.GetRotation(), Now.GetLocation(), Grown * Tall));
	}
	const FBox Box = Mesh->GetBoundingBox();
	const double Fit = FMath::Min(VisualRest.GetScale3D().X, BackLocal::Within / FMath::Max(1.0, Box.GetSize().GetMax()));
	const FQuat Turn = Now.GetRotation() * FRotationMatrix::MakeFromXZ(BackLocal::Head, BackLocal::Back).ToQuat();
	Visual->SetWorldTransform(FTransform(Turn, Now.TransformPosition(BackLocal::Middle * Grown) - Turn.RotateVector(Box.GetCenter() * Fit), FVector(Fit)));
}

void ACaveOddity::EndShowOnBack()
{
	if (Visual->bCastHiddenShadow)
	{
		Visual->SetCastHiddenShadow(false);
		Visual->SetHiddenInGame(false);
	}
	if (BackRope && BackRope->IsVisible())
	{
		BackRope->SetVisibility(false);
		BackRope->SetCastHiddenShadow(false);
	}
}
