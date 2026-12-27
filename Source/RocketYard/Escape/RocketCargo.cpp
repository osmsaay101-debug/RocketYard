#include "Escape/RocketCargo.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Escape/RocketFitSpot.h"
#include "Escape/RocketSiteBase.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace RocketCargo
{
	// Before the one who carries it (from the middle of his capsule), its front away from him. Its top is at the same height for every part:
	// he sees it at the lower edge of his view and looks over it
	const FVector HeldAt(58.f, 0.f, -62.f);
	constexpr double HeldTop = 32.0;
	constexpr float HeldPace = 0.72f;
	/** Half the room it needs to lie down */
	const FVector Half(26.f, 36.f, 34.f);
	/** Carried farther than this (cm) from the rocket it goes back to the pallet */
	constexpr double Leash = 2200.0;

	void Tell(const ACH_Prisoner* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Warning)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
	FString LabelOf(int32 Number) { return ARocketSiteBase::GetPartLabel(ARocketSiteBase::GetPartAt(Number)); }
}

ARocketCargo::ARocketCargo()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;

	for (int32 i = 1; i <= ARocketSiteBase::PartCount; ++i)
	{
		const FString Name = FString::Printf(TEXT("SM_RocketCargo_%02d"), i);
		Models.Add(ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Delivery/%s.%s"), *Name, *Name)).Object);
	}
	GhostMaterial = ConstructorHelpers::FObjectFinder<UMaterialInterface>(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview")).Object;

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	RootComponent = Body;
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Body->SetCanEverAffectNavigation(false);
	Body->SetGenerateOverlapEvents(false);

	SolidBox = CreateDefaultSubobject<UBoxComponent>(TEXT("SolidBox"));
	SolidBox->SetupAttachment(Body);
	SolidBox->SetMobility(EComponentMobility::Movable);
	SolidBox->SetCollisionProfileName(TEXT("BlockAll"));
	SolidBox->SetCanEverAffectNavigation(false);
	SolidBox->SetGenerateOverlapEvents(false);

	Ghost = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Ghost"));
	Ghost->SetupAttachment(Body);
	Ghost->SetUsingAbsoluteLocation(true);
	Ghost->SetUsingAbsoluteRotation(true);
	Ghost->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ghost->SetCanEverAffectNavigation(false);
	Ghost->SetCastShadow(false);
	Ghost->SetVisibility(false);
}

void ARocketCargo::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARocketCargo, Site);
	DOREPLIFETIME(ARocketCargo, Number);
	DOREPLIFETIME(ARocketCargo, Place);
}

UStaticMesh* ARocketCargo::ModelOf(int32 Number)
{
	const ARocketCargo* Default = GetDefault<ARocketCargo>();
	return Default->Models.IsValidIndex(Number - 1) ? Default->Models[Number - 1].Get() : nullptr;
}

void ARocketCargo::OnRep_Number()
{
	Body->SetStaticMesh(ModelOf(Number));
	if (const UStaticMesh* Mesh = Body->GetStaticMesh())
	{
		const FBox Bounds = Mesh->GetBoundingBox();
		SolidBox->SetRelativeLocation(Bounds.GetCenter());
		SolidBox->SetBoxExtent(Bounds.GetExtent() * 0.94);
	}
}

ARocketCargo* ARocketCargo::CarriedBy(const ACH_Prisoner* Prisoner)
{
	return Prisoner ? Cast<ARocketCargo>(Prisoner->GetCarriedActor()) : nullptr;
}

float ARocketCargo::PaceOf(const ACH_Prisoner* Prisoner)
{
	return CarriedBy(Prisoner) ? RocketCargo::HeldPace : 1.f;
}

// ---------------------------------------------------------------------------------------------------------- the words

FText ARocketCargo::GetInteractPrompt_Implementation() const
{
	return Place.Carrier ? FText::GetEmpty() : FText::FromString(FString::Printf(TEXT("[E] %s: al"), *RocketCargo::LabelOf(Number)));
}

FText ARocketCargo::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	const ARocketCargo* Held = CarriedBy(Prisoner);
	if (!Held || !Held->Site)
	{
		return FText::GetEmpty();
	}
	const ARocketFitSpot* Spot = Held->Site->GetFitSpot(Held->Number);
	const FString Label = RocketCargo::LabelOf(Held->Number);
	if (!Held->Site->IsPartOpen(Held->Number))
	{
		return FText::FromString(FString::Printf(TEXT("%s daha takılamaz, önce öncekiler   -   [E] Bırak"), *Label));
	}
	return FText::FromString(Spot && Spot->IsNear(Prisoner) ? FString::Printf(TEXT("[E] %s: tak"), *Label)
		: FString::Printf(TEXT("%s: %s   -   [E] Bırak"), *Label, ARocketFitSpot::WhereWords(Held->Number)));
}

// ---------------------------------------------------------------------------------------------------------- server

void ARocketCargo::ServerSetup(ARocketSiteBase* InSite, int32 InNumber)
{
	Site = InSite;
	Number = static_cast<uint8>(FMath::Clamp(InNumber, 1, ARocketSiteBase::PartCount));
	OnRep_Number();
	PutBeside();
}

void ARocketCargo::ServerRemove()
{
	Release();
	Destroy();
}

void ARocketCargo::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller, awake, on his feet, with free hands. How far: Server_TryInteract's own trace. How often: the site's WasUsedJustNow
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!HasAuthority() || !Site || !Who || Place.Carrier || Site->WasUsedJustNow(PC))
	{
		return;
	}
	const URYTactileComponent* Tactile = Who->GetTactileComponent();
	if (Who->GetCarriedActor() || Who->GetHeldFloppingFish())
	{
		RocketCargo::Tell(Who, TEXT("Önce elindekini bırak."));
	}
	else if (!Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->IsAdminSpectating() && !(Tactile && Tactile->GetActiveStation()))
	{
		TakeUp(Who);
	}
}

void ARocketCargo::TakeUp(ACH_Prisoner* Who)
{
	if (Who->GetEquippedToolSlot() != 0)
	{
		Who->GetToolsComponent()->Server_EquipToolSlot(0); // both hands are needed
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Who->GetCarryComponent()->AttachCheckedActor(this);
	if (Who->GetCarriedActor() == this)
	{
		Place.Carrier = Who;
		Multicast_Sound(true);
	}
	ApplyPlace();
	ForceNetUpdate();
}

void ARocketCargo::Release()
{
	ACH_Prisoner* Who = Place.Carrier;
	Place.Carrier = nullptr;
	if (IsValid(Who) && Who->GetCarriedActor() == this)
	{
		Who->GetCarryComponent()->Server_DropCarriedActor();
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetReplicateMovement(false);
}

bool ARocketCargo::HandleInteract(ACH_Prisoner* Prisoner)
{
	ARocketCargo* Held = CarriedBy(Prisoner);
	if (Held)
	{
		Held->UseWhileCarried();
	}
	return Held != nullptr;
}

void ARocketCargo::UseWhileCarried()
{
	// Who: the one who has it in his hands. How far: the server's own measure (IsNear). How often: the site's WasUsedJustNow
	ACH_Prisoner* Who = Place.Carrier;
	APC_PrisonerController* PC = IsValid(Who) ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr;
	if (!HasAuthority() || !Site || !PC || Site->WasUsedJustNow(PC))
	{
		return;
	}
	ARocketFitSpot* Spot = Site->IsPartOpen(Number) && !Site->bHasLaunched ? Site->GetFitSpot(Number) : nullptr;
	if (Spot && Spot->IsNear(Who) && !Spot->IsHung())
	{
		Multicast_Sound(false);
		ServerRemove();
		Spot->ServerHang();
		Spot->ServerBeginWork(PC);
	}
	else if (!PutDown(false))
	{
		RocketCargo::Tell(Who, TEXT("Buraya sığmıyor, biraz açıl."));
	}
}

bool ARocketCargo::HandleDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only the load in his own hands
	ARocketCargo* Held = CarriedBy(Prisoner);
	if (!Held || !Held->HasAuthority())
	{
		return false;
	}
	if (!Held->PutDown(false))
	{
		RocketCargo::Tell(Prisoner, TEXT("Buraya sığmıyor, biraz açıl."));
	}
	return true;
}

bool ARocketCargo::PutDown(bool bMust)
{
	const ACH_Prisoner* Who = IsValid(Place.Carrier) ? Place.Carrier.Get() : nullptr;
	const FVector From = Who ? Who->GetActorLocation() : GetActorLocation() + FVector(0.0, 0.0, 60.0);
	const double LookYaw = Who ? Who->GetActorRotation().Yaw : GetActorRotation().Yaw;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketCargoDown), false, this);
	if (Who)
	{
		Params.AddIgnoredActor(Who);
	}
	// Before him, or around him when he has to let go: on level ground, in no wall and on nobody
	for (const double Turn : { 0.0, 35.0, -35.0, 90.0, -90.0, 180.0 })
	{
		for (const double Far : { 82.0, 68.0 })
		{
			const FRotator Rot(0.0, LookYaw + Turn, 0.0);
			const FVector Over = From + Rot.Vector() * Far;
			FHitResult Down;
			if (GetWorld()->LineTraceTestByChannel(From, Over, ECC_WorldStatic, Params)
				|| !GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, 260.0), ECC_WorldStatic, Params) || Down.ImpactNormal.Z < 0.8
				|| (Down.GetComponent() && Site && Down.GetComponent()->IsAttachedTo(Site->GetRocketRoot())) // loose on the rocket it would stay in the air
				|| GetWorld()->OverlapBlockingTestByChannel(Down.ImpactPoint + FVector(0.0, 0.0, RocketCargo::Half.Z + 8.0), Rot.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(RocketCargo::Half), Params))
			{
				continue;
			}
			Release();
			Place.At = Down.ImpactPoint;
			Place.Yaw = static_cast<float>(Rot.Yaw);
			ApplyPlace();
			Multicast_Sound(false);
			ForceNetUpdate();
			return true;
		}
	}
	if (bMust)
	{
		PutBeside();
	}
	return bMust;
}

void ARocketCargo::PutBeside()
{
	Release();
	const FTransform Free = Site->FindCargoSpot(this);
	Place.At = Free.GetLocation();
	Place.Yaw = static_cast<float>(Free.Rotator().Yaw);
	ApplyPlace();
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketCargo::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && Site && Place.Carrier)
	{
		const ACH_Prisoner* Who = Place.Carrier;
		if (!IsValid(Who) || Who->GetCarriedActor() != this || Who->IsTased() || Who->IsSeated())
		{
			PutDown(true); // out of his hands: fainted, tased, gone, or let go by another rule
		}
		else if (FVector::DistSquared2D(GetActorLocation(), Site->GetPadRoot()->GetComponentLocation()) > FMath::Square(RocketCargo::Leash))
		{
			RocketCargo::Tell(Who, TEXT("Parça mağarada kalmalı, yükün yanına geri kondu."), ENotifySeverity::Info);
			PutBeside();
		}
	}
	ApplyPlace();
	if (IsValid(Place.Carrier))
	{
		Place.Carrier->GetCarryComponent()->HoldMeshInBodyHands(Body); // G-61
	}
	UpdateGhost();
}

void ARocketCargo::ApplyPlace()
{
	USceneComponent* Parent = Place.Carrier ? Place.Carrier->GetRootComponent() : nullptr;
	FVector Held = RocketCargo::HeldAt;
	if (const UStaticMesh* Model = Body->GetStaticMesh())
	{
		Held.Z = FMath::Max(Held.Z, RocketCargo::HeldTop - Model->GetBoundingBox().Max.Z);
	}
	const FTransform At = Parent ? FTransform(FRotator::ZeroRotator, Held) : FTransform(FRotator(0.f, Place.Yaw, 0.f), Place.At);
	const ECollisionEnabled::Type Solid = Parent ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
	if (SolidBox->GetCollisionEnabled() != Solid)
	{
		SolidBox->SetCollisionEnabled(Solid);
	}
	if (Body->GetAttachParent() != Parent)
	{
		if (Body->GetAttachParent())
		{
			DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		}
		if (Parent)
		{
			AttachToComponent(Parent, FAttachmentTransformRules::KeepWorldTransform);
		}
	}
	if (!Body->GetRelativeTransform().Equals(At, 0.05))
	{
		Body->SetRelativeTransform(At);
	}
}

void ARocketCargo::UpdateGhost()
{
	// The place on the rocket shines through for the one who carries it, wherever he is in the cave
	const ACH_Prisoner* Who = Place.Carrier;
	const bool bOn = Site && IsValid(Who) && Who->IsLocallyControlled() && Site->IsPartOpen(Number);
	if (bOn && Ghost->GetStaticMesh() != Body->GetStaticMesh())
	{
		Ghost->SetStaticMesh(Body->GetStaticMesh());
		for (int32 i = 0; i < Ghost->GetNumMaterials(); ++i)
		{
			Ghost->SetMaterial(i, GhostMaterial);
		}
		Ghost->SetWorldTransform(FTransform(FVector(0.0, 0.0, -34.0)) * ARocketFitSpot::PlaceOnRocket(Number) * Site->GetPadRoot()->GetComponentTransform());
	}
	if (Ghost->GetVisibleFlag() != bOn)
	{
		Ghost->SetVisibility(bOn);
	}
}

void ARocketCargo::Multicast_Sound_Implementation(bool bUp)
{
	URYTactileFX::Sound(this, nullptr, bUp ? ERYProcSfx::Rustle : ERYProcSfx::Thud, GetActorLocation(), 0.7f, bUp ? 0.8f : 1.f);
}
