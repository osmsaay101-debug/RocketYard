#include "Escape/RocketChair.h"
#include "Escape/RocketLaunchButton.h"
#include "Escape/RocketSiteBase.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerTools.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// The eight looks: a model and one of its two paints (as in Tools/UE5/view_rocket_g53.py)
	enum { Wood, Fold, Plastic, School };
	struct FLook { int32 Model; bool bOther; };
	const FLook ChairLooks[ARocketSiteBase::MaxSeats] = { { Wood, false }, { School, true }, { Plastic, false }, { Fold, false }, { School, false }, { Wood, true }, { Plastic, false }, { Fold, true } };

	// Before the belly of the one who carries it (from the middle of his capsule), its back to him
	const FVector HeldAt(62.f, 0.f, -55.f);
	constexpr float HeldYaw = 90.f;
	constexpr float HeldPace = 0.82f;

	// Half the room a chair needs to stand
	const FVector ChairHalf(25.f, 25.f, 40.f);

	void Tell(const ACH_Prisoner* Who, const TCHAR* Text, ENotifySeverity Severity = ENotifySeverity::Warning)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}
}

ARocketChair::ARocketChair()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;

	auto Model = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Scrap/SM_RocketChair_%s.SM_RocketChair_%s"), Name, Name)).Object;
	};
	auto Paint = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UMaterialInterface>(*FString::Printf(TEXT("/Game/Art/Rocket/Scrap/MI_RocketChair_%s_B.MI_RocketChair_%s_B"), Name, Name)).Object;
	};
	Models = { Model(TEXT("Wood")), Model(TEXT("Fold")), Model(TEXT("Plastic")), Model(TEXT("School")) };
	OtherPaint = { Paint(TEXT("Wood")), Paint(TEXT("Fold")), nullptr, Paint(TEXT("School")) };
	GhostMaterial = ConstructorHelpers::FObjectFinder<UMaterialInterface>(TEXT("/Game/Art/MineElevator/M_Shaft_GhostPreview.M_Shaft_GhostPreview")).Object;
	UStaticMesh* Cylinder = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Engine/BasicShapes/Cylinder.Cylinder")).Object;

	Body = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Body"));
	RootComponent = Body;
	Body->SetMobility(EComponentMobility::Movable);
	Body->SetStaticMesh(Models[Wood]);
	Body->SetCollisionProfileName(TEXT("BlockAll"));
	Body->SetCanEverAffectNavigation(false);
	Body->SetGenerateOverlapEvents(false);

	SeatPoint = CreateDefaultSubobject<USceneComponent>(TEXT("SeatPoint"));
	SeatPoint->SetupAttachment(Body);
	SeatPoint->SetRelativeRotation(FRotator(0.f, -90.f, 0.f));

	const FVector Hook(0.f, 37.f, 3.f);
	for (int32 i = 0; i < 2; ++i)
	{
		const FVector Leg(i == 0 ? -17.f : 17.f, 20.f, 40.f);
		UStaticMeshComponent* Strap = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Strap_%d"), i));
		Strap->SetupAttachment(Body);
		Strap->SetStaticMesh(Cylinder);
		Strap->SetRelativeLocationAndRotation((Hook + Leg) * 0.5, FRotationMatrix::MakeFromZ(Leg - Hook).Rotator());
		Strap->SetRelativeScale3D(FVector(0.014, 0.014, FVector::Dist(Hook, Leg) / 100.0));
		Strap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Strap->SetCanEverAffectNavigation(false);
		Strap->SetCastShadow(false);
		Strap->SetVisibility(false);
		Straps.Add(Strap);
	}

	Ghost = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Ghost"));
	Ghost->SetupAttachment(Body);
	Ghost->SetUsingAbsoluteLocation(true);
	Ghost->SetUsingAbsoluteRotation(true);
	Ghost->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Ghost->SetCanEverAffectNavigation(false);
	Ghost->SetCastShadow(false);
	Ghost->SetVisibility(false);
}

void ARocketChair::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARocketChair, Site);
	DOREPLIFETIME(ARocketChair, Look);
	DOREPLIFETIME(ARocketChair, Spot);
}

void ARocketChair::OnRep_Look()
{
	const FLook& Mine = ChairLooks[FMath::Min<int32>(Look, UE_ARRAY_COUNT(ChairLooks) - 1)];
	Body->SetStaticMesh(Models[Mine.Model]);
	Body->SetMaterial(0, Mine.bOther ? OtherPaint[Mine.Model].Get() : nullptr); // null = the model's own
	if (URYTactileFX::ShowsCosmetics(this))
	{
		for (UStaticMeshComponent* Strap : Straps)
		{
			URYTactileFX::Paint(Strap, FLinearColor(0.09f, 0.05f, 0.025f));
		}
	}
}

void ARocketChair::ServerSetup(ARocketSiteBase* InSite, int32 InLook, int32 Slot)
{
	Site = InSite;
	Look = static_cast<uint8>(FMath::Clamp(InLook, 0, ARocketSiteBase::MaxSeats - 1));
	OnRep_Look();
	bool bFree = Slot >= 0 && Slot < ARocketSiteBase::MaxSeats;
	for (TActorIterator<ARocketChair> It(GetWorld()); It && bFree; ++It)
	{
		bFree = *It == this || It->GetSlot() != Slot;
	}
	if (bFree)
	{
		Spot.Kind = ERocketChairPlace::Tied;
		Spot.Slot = Slot;
		ApplyPlace();
		ForceNetUpdate();
	}
	else
	{
		PutBeside();
	}
}

// ---------------------------------------------------------------------------------------------------------- who has it

ACH_Prisoner* ARocketChair::GetSitter() const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->GetSeat() == SeatPoint)
		{
			return *It;
		}
	}
	return nullptr;
}

ARocketChair* ARocketChair::CarriedBy(const ACH_Prisoner* Prisoner)
{
	return Prisoner ? Cast<ARocketChair>(Prisoner->GetCarriedActor()) : nullptr;
}

ARocketChair* ARocketChair::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<ARocketChair>(Seat->GetOwner()) : nullptr;
}

float ARocketChair::PaceOf(const ACH_Prisoner* Prisoner)
{
	return CarriedBy(Prisoner) ? HeldPace : 1.f;
}

bool ARocketChair::HandsAreFree(const ACH_Prisoner* Prisoner)
{
	const URYTactileComponent* Tactile = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
	return Prisoner && !Prisoner->IsTased() && !Prisoner->IsGettingUp() && !Prisoner->IsSeated() && !Prisoner->IsAdminSpectating()
		&& !Prisoner->GetCarriedActor() && !Prisoner->GetHeldFloppingFish() && !(Tactile && Tactile->GetActiveStation());
}

AActor* ARocketChair::LookedAt(const ACH_Prisoner* Prisoner, const AActor* Ignored)
{
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketChairAim), false, Prisoner);
	Params.AddIgnoredActor(Ignored);
	FHitResult Hit;
	return Prisoner->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) ? Hit.GetActor() : nullptr;
}

ARocketChair* ARocketChair::UntiableBy(const ACH_Prisoner* Prisoner)
{
	ARocketChair* Chair = HandsAreFree(Prisoner) ? Cast<ARocketChair>(LookedAt(Prisoner, nullptr)) : nullptr;
	return Chair && Chair->GetSlot() != INDEX_NONE && Chair->Site && !Chair->Site->bLaunchCountdownActive && !Chair->Site->bHasLaunched && !Chair->GetSitter()
		? Chair : nullptr;
}

// ---------------------------------------------------------------------------------------------------------- the words

ERYUse ARocketChair::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return Spot.Kind == ERocketChairPlace::Tied ? ERYUse::Ride : ERYUse::Take;
}

FText ARocketChair::GetInteractPrompt_Implementation() const
{
	switch (Spot.Kind)
	{
	case ERocketChairPlace::OnGround:
		return FText::FromString(TEXT("[E] Sandalyeyi Al"));
	case ERocketChairPlace::Tied:
		if (GetSitter())
		{
			return FText::FromString(TEXT("Dolu"));
		}
		return RYUseKeys::Line(ERYUse::Ride, Site && Site->bLaunchCountdownActive ? FString(TEXT("Otur")) : TEXT("Otur   -   ") + RYUseKeys::Tag(RYUseKeys::UntieKey()) + TEXT(" Sök"));
	default:
		return FText::GetEmpty();
	}
}

FText ARocketChair::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	if (const ARocketChair* Held = CarriedBy(Prisoner))
	{
		return FText::FromString(Held->Site && Held->Site->IsInRocket(Prisoner) ? TEXT("[E] Sandalyeyi Bağla") : TEXT("[E] Sandalyeyi Bırak"));
	}
	const ARocketChair* Own = SatOn(Prisoner);
	if (!Own || (Own->Site && Own->Site->bHasLaunched))
	{
		return FText::GetEmpty();
	}
	const ARocketLaunchButton* Button = ButtonFromSeat(Prisoner);
	return Button ? IInteractableInterface::Execute_GetInteractPrompt(Button) : RYUseKeys::Line(ERYUse::Ride, TEXT("Kalk"));
}

const ARocketLaunchButton* ARocketChair::ButtonFromSeat(const ACH_Prisoner* Prisoner)
{
	const ARocketChair* Own = SatOn(Prisoner);
	return Own ? Cast<ARocketLaunchButton>(LookedAt(Prisoner, Own)) : nullptr;
}

// ---------------------------------------------------------------------------------------------------------- server

void ARocketChair::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller. How far: Server_TryInteract's own trace. How often: the site's WasUsedJustNow
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!HasAuthority() || !Site || !Who || Site->bHasLaunched || Spot.Kind == ERocketChairPlace::Carried || Site->WasUsedJustNow(PC))
	{
		return;
	}
	if (!HandsAreFree(Who))
	{
		if (Who->GetCarriedActor())
		{
			Tell(Who, TEXT("Önce elindekini bırak."));
		}
	}
	else if (Spot.Kind == ERocketChairPlace::OnGround)
	{
		TakeUp(Who);
	}
	else if (GetSitter())
	{
		Tell(Who, TEXT("Bu sandalye dolu."));
	}
	else
	{
		if (Who->GetEquippedToolSlot() != 0)
		{
			Who->GetToolsComponent()->Server_EquipToolSlot(0);
		}
		Site->BoardRocket(PC, this);
	}
}

bool ARocketChair::HandleInteract(ACH_Prisoner* Prisoner)
{
	if (ARocketChair* Held = CarriedBy(Prisoner))
	{
		Held->UseWhileCarried();
		return true;
	}
	if (ARocketChair* Own = SatOn(Prisoner))
	{
		Own->UseFromSeat(Prisoner);
		return true;
	}
	return false;
}

void ARocketChair::HandleUntie(ACH_Prisoner* Prisoner)
{
	// Who: the pawn's owner, on his feet with free hands. How far: the server's own trace. How often: the site's WasUsedJustNow
	ARocketChair* Chair = UntiableBy(Prisoner);
	if (Chair && Chair->HasAuthority() && !Chair->Site->WasUsedJustNow(Cast<APC_PrisonerController>(Prisoner->GetController())))
	{
		Chair->TakeUp(Prisoner);
	}
}

void ARocketChair::UseFromSeat(ACH_Prisoner* Sitter)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Sitter->GetController());
	if (!Site || !PC)
	{
		return;
	}
	if (!Site->WasUsedJustNow(PC))
	{
		Site->LeaveRocketSeat(PC);
	}
}

void ARocketChair::TakeUp(ACH_Prisoner* Who)
{
	if (Who->GetEquippedToolSlot() != 0)
	{
		Who->GetToolsComponent()->Server_EquipToolSlot(0); // both hands are needed
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Who->GetCarryComponent()->AttachCheckedActor(this);
	if (Who->GetCarriedActor() == this)
	{
		Spot = FRocketChairSpot();
		Spot.Kind = ERocketChairPlace::Carried;
		Spot.Carrier = Who;
		Multicast_Sound(false);
	}
	ApplyPlace();
	ForceNetUpdate();
}

void ARocketChair::Release()
{
	ACH_Prisoner* Who = Spot.Carrier;
	Spot = FRocketChairSpot();
	if (IsValid(Who) && Who->GetCarriedActor() == this)
	{
		Who->GetCarryComponent()->Server_DropCarriedActor();
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetReplicateMovement(false);
}

void ARocketChair::Tie(int32 Slot)
{
	Release();
	Spot.Kind = ERocketChairPlace::Tied;
	Spot.Slot = Slot;
	ApplyPlace();
	Multicast_Sound(true);
	ForceNetUpdate();
}

void ARocketChair::UseWhileCarried()
{
	ACH_Prisoner* Who = Spot.Carrier;
	APC_PrisonerController* PC = IsValid(Who) ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr;
	if (!HasAuthority() || !Site || !PC || Site->WasUsedJustNow(PC))
	{
		return;
	}
	if (Site->IsInRocket(Who))
	{
		const int32 Slot = Site->FindFreeSlot(GetActorLocation());
		if (Slot != INDEX_NONE)
		{
			Tie(Slot);
		}
	}
	else if (!PutDown(false))
	{
		Tell(Who, TEXT("Sandalye buraya sığmıyor, biraz açıl."));
	}
}

bool ARocketChair::HandleDrop(ACH_Prisoner* Prisoner)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only the chair in his own hands
	ARocketChair* Held = CarriedBy(Prisoner);
	if (!Held || !Held->HasAuthority())
	{
		return false;
	}
	if (!Held->PutDown(false))
	{
		Tell(Prisoner, TEXT("Sandalye buraya sığmıyor, biraz açıl."));
	}
	return true;
}

bool ARocketChair::PutDown(bool bMust)
{
	const ACH_Prisoner* Who = IsValid(Spot.Carrier) ? Spot.Carrier.Get() : nullptr;
	const FVector From = Who ? Who->GetActorLocation() : GetActorLocation() + FVector(0.0, 0.0, 60.0);
	const float LookYaw = static_cast<float>(Who ? Who->GetActorRotation().Yaw : GetActorRotation().Yaw - HeldYaw);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketChairDown), false, this);
	if (Who)
	{
		Params.AddIgnoredActor(Who);
	}
	// Before him, or around him when he has to let go: on level ground, in no wall and on nobody
	for (const float Turn : { 0.f, 35.f, -35.f, 90.f, -90.f, 180.f })
	{
		for (const double Far : { 78.0, 66.0 })
		{
			const FRotator Rot(0.f, LookYaw + Turn, 0.f);
			const FVector Over = From + Rot.Vector() * Far;
			FHitResult Down;
			if (GetWorld()->LineTraceTestByChannel(From, Over, ECC_WorldStatic, Params)
				|| !GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, 260.0), ECC_WorldStatic, Params) || Down.ImpactNormal.Z < 0.8
				|| (Down.GetComponent() && Site && Down.GetComponent()->IsAttachedTo(Site->GetRocketRoot())) // loose on the rocket it would stay in the air
				|| GetWorld()->OverlapBlockingTestByChannel(Down.ImpactPoint + FVector(0.0, 0.0, ChairHalf.Z + 8.0), Rot.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(ChairHalf), Params))
			{
				continue;
			}
			Release();
			Spot.At = Down.ImpactPoint;
			Spot.Yaw = static_cast<float>(Rot.Yaw) + HeldYaw;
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

void ARocketChair::PutBeside()
{
	Release();
	const FTransform Free = Site->FindDeliverySpot(this);
	Spot.At = Free.GetLocation();
	Spot.Yaw = static_cast<float>(Free.Rotator().Yaw);
	ApplyPlace();
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketChair::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && Site && Spot.Kind == ERocketChairPlace::Carried)
	{
		const ACH_Prisoner* Who = Spot.Carrier;
		if (!IsValid(Who) || Who->GetCarriedActor() != this || Who->IsTased() || Who->IsSeated())
		{
			PutDown(true); // out of his hands: fainted, tased, gone, or let go by another rule
		}
		else if (FVector::DistSquared2D(GetActorLocation(), Site->GetRocketRoot()->GetComponentLocation()) > FMath::Square(Site->ChairLeash))
		{
			Tell(Who, TEXT("Sandalye roketin yanına geri kondu."), ENotifySeverity::Info);
			PutBeside();
		}
	}
	ApplyPlace();
	if (Spot.Kind == ERocketChairPlace::Carried && IsValid(Spot.Carrier))
	{
		Spot.Carrier->GetCarryComponent()->HoldMeshInBodyHands(Body); // G-61
	}
	UpdateGhost();
}

void ARocketChair::ApplyPlace()
{
	if (!Site)
	{
		return;
	}
	USceneComponent* Parent = nullptr;
	FTransform At(FRotator(0.f, Spot.Yaw, 0.f), Spot.At);
	if (Spot.Kind == ERocketChairPlace::Carried)
	{
		Parent = Spot.Carrier ? Spot.Carrier->GetRootComponent() : nullptr;
		At = FTransform(FRotator(0.f, HeldYaw, 0.f), HeldAt);
		if (!Parent)
		{
			return;
		}
	}
	else if (Spot.Kind == ERocketChairPlace::Tied)
	{
		Parent = Site->GetRocketRoot();
		At = ARocketSiteBase::GetChairSlot(Spot.Slot);
	}
	const bool bTied = Spot.Kind == ERocketChairPlace::Tied;
	const ECollisionEnabled::Type Solid = Spot.Kind == ERocketChairPlace::Carried ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
	if (Body->GetCollisionEnabled() != Solid)
	{
		Body->SetCollisionEnabled(Solid);
	}
	// The room is small: tied chairs stop the eye but not the feet
	const ECollisionResponse ToPawn = bTied ? ECR_Ignore : ECR_Block;
	if (Body->GetCollisionResponseToChannel(ECC_Pawn) != ToPawn)
	{
		Body->SetCollisionResponseToChannel(ECC_Pawn, ToPawn);
	}
	for (UStaticMeshComponent* Strap : Straps)
	{
		if (Strap->GetVisibleFlag() != bTied)
		{
			Strap->SetVisibility(bTied);
		}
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

void ARocketChair::UpdateGhost()
{
	const ACH_Prisoner* Who = Spot.Kind == ERocketChairPlace::Carried ? Spot.Carrier.Get() : nullptr;
	const int32 Slot = Site && Who && Who->IsLocallyControlled() && Site->IsInRocket(Who) ? Site->FindFreeSlot(GetActorLocation()) : INDEX_NONE;
	if (Slot != INDEX_NONE)
	{
		if (Ghost->GetStaticMesh() != Body->GetStaticMesh())
		{
			Ghost->SetStaticMesh(Body->GetStaticMesh());
		}
		Ghost->SetMaterial(0, GhostMaterial);
		Ghost->SetWorldTransform(ARocketSiteBase::GetChairSlot(Slot) * Site->GetRocketRoot()->GetComponentTransform());
	}
	if (Ghost->GetVisibleFlag() != (Slot != INDEX_NONE))
	{
		Ghost->SetVisibility(Slot != INDEX_NONE);
	}
}

void ARocketChair::Multicast_Sound_Implementation(bool bTied)
{
	URYTactileFX::Sound(this, nullptr, bTied ? ERYProcSfx::Ratchet : ERYProcSfx::Thud, GetActorLocation(), 0.6f, bTied ? 0.9f : 1.35f);
}
