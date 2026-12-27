#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_Avatar.h"

#include "Player/CH_Prisoner.h"
#include "Player/ItemPickupActor.h"
#include "Player/RYFirstPersonHands.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_FishingNet.h"
#include "Player/COMP_Smoking.h"
#include "Player/COMP_SeaJunk.h"
#include "Player/COMP_PowerTool.h"
#include "Player/COMP_PrisonerTools.h"
#include "Activities/ClubStage.h"
#include "Activities/DormCanteen.h"
#include "Animation/RYCharacterAnimInstance.h"
#include "Cave/CaveAbsurdPropActor.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Environment/SeaWaterVolume.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "Props/GymWeight.h"
#include "Props/SportsBall.h"
#include "Tactile/RYTactileComponent.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaughtSeaActor.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FarmCropPlot.h"

UCOMP_PrisonerCarry::UCOMP_PrisonerCarry()
{
	SetIsReplicatedByDefault(true);
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = false; // only while something is carried
}

ACH_Prisoner* UCOMP_PrisonerCarry::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_PrisonerCarry::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UCOMP_PrisonerCarry, CarriedActor);
}

void UCOMP_PrisonerCarry::Server_AttachCarriedActor_Implementation(AActor* TargetActor)
{
	// F1-08: Server-authoritative validation: class whitelist, distance <= 250cm, and not already carried
	if (!TargetActor || TargetActor == Prisoner() || CarriedActor || !Prisoner()->CarryAttachPoint)
	{
		return;
	}

	if (TargetActor->GetAttachParentActor() != nullptr)
	{
		return;
	}

	const bool bAllowedCarryable =
		TargetActor->IsA<AItemPickupActor>()
		|| TargetActor->IsA<AHarvestBundlePickup>()
		|| TargetActor->IsA<ACaveAbsurdPropActor>()
		|| TargetActor->IsA<ACaughtSeaActor>()
		|| TargetActor->ActorHasTag(FName(TEXT("Carryable")));
	if (!bAllowedCarryable)
	{
		return;
	}

	if (FVector::DistSquared(Prisoner()->GetActorLocation(), TargetActor->GetActorLocation()) > FMath::Square(250.f))
	{
		return;
	}

	// G-176: contraband goes into the bag, where searches find it and the bars are checked (AItemPickupActor)
	const AItemPickupActor* Item = Cast<AItemPickupActor>(TargetActor);
	if (!MayDrop() || WhatIsInHands() != ERYInHands::Nothing || (Item && Item->bIsContraband))
	{
		return;
	}

	AttachCheckedActor(TargetActor);
}

void UCOMP_PrisonerCarry::AttachCheckedActor(AActor* TargetActor)
{
	if (!TargetActor || !GetOwner()->HasAuthority() || CarriedActor || TargetActor->GetAttachParentActor() || !Prisoner()->CarryAttachPoint)
	{
		return;
	}
	CarriedActor = TargetActor;
	// Movement replication stays on: for an attached root it sends the attachment, so every client sees the carry
	SetCarriedPhysics(TargetActor, true);
	TargetActor->AttachToComponent(Prisoner()->CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	RefreshCarryPoint();
}

void UCOMP_PrisonerCarry::SetCarriedPhysics(AActor* Actor, bool bCarried)
{
	static const FName SimulatedTag(TEXT("RY_SimulatesWhenDropped"));
	UPrimitiveComponent* Root = Actor ? Cast<UPrimitiveComponent>(Actor->GetRootComponent()) : nullptr;
	if (!Root)
	{
		return;
	}
	if (bCarried && Root->IsSimulatingPhysics())
	{
		Root->SetSimulatePhysics(false);
		Actor->Tags.AddUnique(SimulatedTag);
	}
	else if (!bCarried && Actor->Tags.Remove(SimulatedTag) > 0)
	{
		Root->SetSimulatePhysics(true);
		Root->WakeAllRigidBodies();
	}
}

void UCOMP_PrisonerCarry::OnRep_CarriedActor(AActor* PreviousCarried)
{
	if (PreviousCarried && PreviousCarried != CarriedActor)
	{
		if (PreviousCarried->GetAttachParentActor() == Prisoner())
		{
			PreviousCarried->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		}
		SetCarriedPhysics(PreviousCarried, false);
	}
	if (CarriedActor && Prisoner()->CarryAttachPoint)
	{
		SetCarriedPhysics(CarriedActor, true);
		CarriedActor->AttachToComponent(Prisoner()->CarryAttachPoint, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
	}
	RefreshCarryPoint();
}

void UCOMP_PrisonerCarry::Server_DropCarriedActor_Implementation()
{
	if (!CarriedActor)
	{
		return;
	}

	AActor* Dropped = CarriedActor;
	CarriedActor = nullptr;
	Dropped->DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	Dropped->SetReplicateMovement(true);
	SetCarriedPhysics(Dropped, false);
	RefreshCarryPoint();
}

// ---------------------------------------------------------------------------------------------------------------------
// G-103: the drop key

namespace DropLocal
{
	void Tell(const ACH_Prisoner* Who, const TCHAR* Text)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Warning);
		}
	}
}

bool UCOMP_PrisonerCarry::MayDrop() const
{
	const ACH_Prisoner* P = Prisoner();
	const URYTactileComponent* Tactile = P->GetTactileComponent();
	return !P->IsTased() && !P->IsGettingUp() && !P->IsHandsUp() && !P->IsSeated() && !P->IsAdminSpectating() && !(Tactile && Tactile->GetActiveStation());
}

ERYInHands UCOMP_PrisonerCarry::WhatIsInHands() const
{
	const ACH_Prisoner* P = Prisoner();
	if (P->GetHeldFloppingFish())
	{
		return ERYInHands::Fish;
	}
	const int32 Slot = P->GetEquippedToolSlot();
	if (P->GetPowerTool(Slot) && ACaveOddity::OwnsTool(P, Slot))
	{
		return ERYInHands::Tool;
	}
	if (CarriedActor)
	{
		return ERYInHands::Thing;
	}
	if (ACaveOddity::HelpedBy(P))
	{
		return ERYInHands::OtherSide;
	}
	if (const FCanteenTreat* Treat = ADormCanteen::TreatOf(P); Treat && (Treat->UsesLeft > 0 || ADormCanteen::HoldsGlass(P)))
	{
		return ERYInHands::Treat;
	}
	if (UCOMP_Smoking::Smokes(P))
	{
		return ERYInHands::Cigarette; // G-126
	}
	const FClubDrink* Drink = AClubStage::DrinkOf(P);
	return Drink && Drink->SipsLeft > 0 ? ERYInHands::Drink : ERYInHands::Nothing;
}

FString UCOMP_PrisonerCarry::GetDropHint(bool bAlone) const
{
	const ERYInHands What = MayDrop() ? WhatIsInHands() : ERYInHands::Nothing;
	if (What == ERYInHands::Nothing)
	{
		if (bAlone && MayDrop() && ACaveOddity::OnBackOf(Prisoner())) // G-198
		{
			return RYUseKeys::Tag(RYUseKeys::DropKey()) + TEXT(" Sırtındakini İndir");
		}
		return bAlone && MayDrop() && Prisoner()->GetSeaJunk() ? Prisoner()->GetSeaJunk()->GetTakeOffHint() : FString(); // G-165
	}
	const FString Key = RYUseKeys::Tag(RYUseKeys::DropKey());
	if (What == ERYInHands::Tool)
	{
		// The other lines are about what he looks at, not about the tool; and nothing covers the view while it runs
		const int32 Slot = Prisoner()->GetEquippedToolSlot();
		return bAlone && !Prisoner()->GetPowerTool(Slot)->IsOn() ? FString::Printf(TEXT("%s Yere At: %s"), *Key, *ACaveOddity::GetToolName(Slot)) : FString();
	}
	if (What == ERYInHands::Cigarette)
	{
		// A burning one is known to be thrown away by its own key; the view stays free
		return Prisoner()->GetSmokingComponent()->IsLit() ? FString() : Key + TEXT(" Paketi Yere At");
	}
	if (const ACaveOddity* Piece = What == ERYInHands::Thing ? Cast<ACaveOddity>(CarriedActor) : nullptr; Piece && Piece->CanBeThrown())
	{
		return Key + TEXT(" Yere At, basılı tut: Fırlat"); // G-156
	}
	return Key + TEXT(" Yere At");
}

void UCOMP_PrisonerCarry::HandleDropKey()
{
	const ACH_Prisoner* P = Prisoner();
	const APlayerController* PC = Cast<APlayerController>(P->GetController());
	if (!MayDrop() || !PC || PC->bShowMouseCursor)
	{
		return; // a window is open, or he types in one
	}
	if (WhatIsInHands() != ERYInHands::Nothing || ACaveOddity::OnBackOf(P))
	{
		Server_DropHeld();
	}
	else if (P->GetSeaJunk() && P->GetSeaJunk()->HandleTakeOffKey())
	{
		// G-165: with nothing in the hands it is for what he wears
	}
	else if (P->GetEquippedToolSlot() > 0)
	{
		DropLocal::Tell(P, P->GetPowerTool(P->GetEquippedToolSlot()) ? TEXT("Bu alet sana hileyle verildi, yere bırakılmaz.") : TEXT("Kazma, balta ve olta yere bırakılmaz."));
	}
}

void UCOMP_PrisonerCarry::HandleDropKeyDown()
{
	if (Prisoner()->GetSmokingComponent()->HandleFlickKey())
	{
		return; // G-174: a burning cigarette flies away, at a game table too
	}
	const APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController());
	ACaveOddity* Piece = MayDrop() && PC && !PC->bShowMouseCursor && WhatIsInHands() == ERYInHands::Thing ? Cast<ACaveOddity>(CarriedActor) : nullptr;
	Swings = Piece && Piece->CanBeThrown() ? Piece : nullptr;
	SwingSince = Swings.IsValid() ? GetWorld()->GetTimeSeconds() : -1.0;
	if (!Swings.IsValid())
	{
		HandleDropKey();
	}
}

void UCOMP_PrisonerCarry::HandleDropKeyUp()
{
	ACaveOddity* Piece = SwungNow();
	const float Held = static_cast<float>(GetWorld()->GetTimeSeconds() - SwingSince);
	SwingSince = -1.0;
	Swings.Reset();
	const APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController());
	if (!Piece || !PC || PC->bShowMouseCursor)
	{
		return; // it left his hands meanwhile, or a window has opened: the key was not meant for this any more
	}
	if (Held < ACaveOddity::ThrowHoldLeast)
	{
		HandleDropKey();
		return;
	}
	Piece->NoteThrown(Prisoner());
	if (URYFirstPersonHands* Hands = Prisoner()->GetFirstPersonHands(); Hands && Hands->IsUsable())
	{
		Hands->PlayGesture(ERYHandGesture::Throw, FVector::ZeroVector); // both hands follow it
	}
	Server_ThrowHeld(FMath::Min(Held, ACaveOddity::ThrowHoldFull));
}

ACaveOddity* UCOMP_PrisonerCarry::SwungNow() const
{
	ACaveOddity* Piece = SwingSince >= 0.0 ? Swings.Get() : nullptr;
	return Piece && Piece == CarriedActor && MayDrop() ? Piece : nullptr;
}

float UCOMP_PrisonerCarry::GetThrowCharge() const
{
	if (SwingSince < 0.0 || !SwungNow())
	{
		return 0.f;
	}
	// A short press is no swing: it only begins where that ends
	const float Held = static_cast<float>(GetWorld()->GetTimeSeconds() - SwingSince);
	return FMath::InterpEaseOut(0.f, 1.f, FMath::GetMappedRangeValueClamped(FVector2f(0.12f, ACaveOddity::ThrowHoldFull), FVector2f(0.f, 1.f), Held), 1.6f);
}

void UCOMP_PrisonerCarry::Server_ThrowHeld_Implementation(float HoldSeconds)
{
	// Who: the owner of this component, on his feet with his hands free for it (MayDrop), and only the piece in his own hands. How far:
	// from the body and along the view the server has; the hold is no longer than the piece has been in his hands (ACaveOddity::HandleThrow).
	// How often: ThrowCooldown, one clock with the short drop.
	const double Now = GetWorld()->GetTimeSeconds();
	if (!FMath::IsFinite(HoldSeconds) || Now < NextDropTime || !MayDrop() || WhatIsInHands() != ERYInHands::Thing)
	{
		return;
	}
	NextDropTime = Now + ThrowCooldown;
	if (!ACaveOddity::HandleThrow(Prisoner(), FMath::Clamp(HoldSeconds, ACaveOddity::ThrowHoldLeast, ACaveOddity::ThrowHoldFull)))
	{
		DropThing(); // no room to swing, or nothing one throws: he lets go of it
		return;
	}
	Prisoner()->GetInteractionComponent()->Multicast_PlayBallAnim(false);
}

void UCOMP_PrisonerCarry::Server_DropHeld_Implementation()
{
	// Who: the owner of this component, on his feet with his hands free for it (MayDrop), and only what is in his own hands.
	// How far: nowhere the client could name - the place is worked out from the body the server has. How often: DropCooldown,
	// and what is out of his hands is not found a second time.
	const double Now = GetWorld()->GetTimeSeconds();
	const ERYInHands What = WhatIsInHands();
	ACH_Prisoner* P = Prisoner();
	if (Now < NextDropTime || !MayDrop() || (What == ERYInHands::Nothing && !ACaveOddity::OnBackOf(P)))
	{
		return;
	}
	NextDropTime = Now + DropCooldown;
	if (What == ERYInHands::Nothing)
	{
		ACaveOddity::DropFromBack(P); // G-198
		return;
	}
	if (What == ERYInHands::Thing)
	{
		DropThing();
		return;
	}
	if (What == ERYInHands::OtherSide)
	{
		ACaveOddity::HandleDrop(P);
		return;
	}
	// The sea would take these for good: only from dry ground under his feet
	const UCharacterMovementComponent* Move = P->GetCharacterMovement();
	if (!Move || !Move->IsMovingOnGround() || USeaWaterLibrary::IsPointInWater(P, P->GetActorLocation() - FVector(0.0, 0.0, P->GetSimpleCollisionHalfHeight() - 4.0)))
	{
		DropLocal::Tell(P, TEXT("Yere bırakmak için kuru zeminde dur."));
		return;
	}
	bool bDone = false;
	if (What == ERYInHands::Fish)
	{
		bDone = P->GetHeldFloppingFish()->DropFromHolder(P, true);
	}
	else if (What == ERYInHands::Tool)
	{
		const int32 Slot = P->GetEquippedToolSlot();
		if (const UCOMP_FishingNet* Net = Cast<UCOMP_FishingNet>(P->GetPowerTool(Slot)); Net && Net->GetNet())
		{
			DropLocal::Tell(P, TEXT("Önce ağını topla."));
			return;
		}
		bDone = ACaveOddity::DropTool(P, Slot);
	}
	else if (What == ERYInHands::Treat)
	{
		bDone = ADormCanteen::Get(P)->ServerDrop(P); // WhatIsInHands found it there
	}
	else if (What == ERYInHands::Cigarette)
	{
		bDone = P->GetSmokingComponent()->ServerDrop();
	}
	else if (AClubStage* Club = AClubStage::Get(P))
	{
		bDone = Club->ServerDrop(P);
	}
	if (!bDone)
	{
		DropLocal::Tell(P, TEXT("Burada yere bırakacak yer yok."));
	}
}

void UCOMP_PrisonerCarry::DropThing()
{
	ACH_Prisoner* P = Prisoner();
	AActor* Thing = CarriedActor;
	if (ACaveOddity::HandleDrop(P) || ARocketChair::HandleDrop(P) || ARocketCargo::HandleDrop(P))
	{
		return;
	}
	if (ACaveHopper* Hopper = Cast<ACaveHopper>(Thing))
	{
		Hopper->DropFrom(P);
		return;
	}
	if (ASportsBall* Ball = Cast<ASportsBall>(Thing))
	{
		Ball->DropFrom(P);
		return;
	}
	if (AGymWeight* Weight = Cast<AGymWeight>(Thing))
	{
		Weight->DropFrom(P); // G-124
		return;
	}
	// Anything else that is tagged as carryable: out of the hands, then its underside onto the ground
	Server_DropCarriedActor_Implementation();
	FVector Ground;
	if (FindGroundBefore(*P, DropDistance, Thing, Ground))
	{
		FVector Middle, Half;
		Thing->GetActorBounds(false, Middle, Half);
		Thing->SetActorLocation(Thing->GetActorLocation() + Ground - FVector(Middle.X, Middle.Y, Middle.Z - Half.Z), false, nullptr, ETeleportType::TeleportPhysics);
	}
	Thing->ForceNetUpdate();
}

void UCOMP_PrisonerCarry::EmptyHands()
{
	ACH_Prisoner* P = Prisoner();
	if (!P->HasAuthority())
	{
		return;
	}
	if (ACaughtSeaActor* Fish = P->GetHeldFloppingFish())
	{
		Fish->DropFromHolder(P);
	}
	if (WhatIsInHands() == ERYInHands::OtherSide)
	{
		ACaveOddity::HandleDrop(P);
	}
	if (CarriedActor)
	{
		DropThing();
	}
	ACaveOddity::DropFromBack(P); // G-198
	if (AActor* Kept = CarriedActor)
	{
		Server_DropCarriedActor_Implementation(); // its own rule wanted something he cannot do now
		Kept->ForceNetUpdate();
	}
}

void UCOMP_PrisonerCarry::LoseAtSea(const FVector& Dry)
{
	ACH_Prisoner* P = Prisoner();
	if (!P->HasAuthority())
	{
		return;
	}
	if (ACaughtSeaActor* Fish = P->GetHeldFloppingFish())
	{
		Fish->DropFromHolder(P);
		if (IsValid(Fish))
		{
			Fish->Destroy(); // G-183: shark takes the held fish too
		}
	}
	if (WhatIsInHands() == ERYInHands::OtherSide)
	{
		ACaveOddity::HandleDrop(P);
	}
	if (ACaveOddity* OnBack = ACaveOddity::OnBackOf(P))
	{
		OnBack->Destroy(); // G-198: the shark takes the one on his back too
	}
	AActor* Thing = CarriedActor;
	if (!Thing)
	{
		return;
	}
	DropThing();
	if (ACaveOddity* Odd = Cast<ACaveOddity>(Thing); Odd && (Odd->IsGoodsPiece() || Odd->IsLoot()))
	{
		Odd->Destroy(); // G-183: carried fish/goods/loot are lost when eaten by the shark
		return;
	}
	const bool bFindsBack = Thing->IsA<ACaveOddity>() || Thing->IsA<ASportsBall>() || Thing->IsA<AGymWeight>() || Thing->IsA<ACaveHopper>() || Thing->IsA<ARocketChair>() || Thing->IsA<ARocketCargo>();
	if (!bFindsBack && IsValid(Thing) && !Thing->GetAttachParentActor())
	{
		FVector Middle, Half;
		Thing->GetActorBounds(false, Middle, Half);
		Thing->SetActorLocation(Thing->GetActorLocation() + Dry - FVector(Middle.X, Middle.Y, Middle.Z - Half.Z), false, nullptr, ETeleportType::TeleportPhysics);
		Thing->ForceNetUpdate();
	}
}

bool UCOMP_PrisonerCarry::FindGroundBefore(const ACH_Prisoner& From, float Far, const AActor* Ignored, FVector& OutGround)
{
	const UWorld* World = From.GetWorld();
	const FVector Middle = From.GetActorLocation();
	const FVector Ahead = From.GetActorForwardVector().GetSafeNormal2D();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(DropGround), false, &From);
	Params.AddIgnoredActor(Ignored);
	for (const double Step : { 1.0, 0.65, 0.0 })
	{
		// The middle of his own body stands in no wall; from there straight ahead, then down
		const FVector Over = Middle + Ahead * (Far * Step);
		FHitResult Down;
		if ((Step > 0.0 && World->LineTraceTestByChannel(Middle, Over + Ahead * 14.0, ECC_Pawn, Params))
			|| !World->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, From.GetSimpleCollisionHalfHeight() + 130.0), ECC_Pawn, Params)
			|| Down.ImpactNormal.Z < 0.7 || Cast<APawn>(Down.GetActor()) || USeaWaterLibrary::IsPointInWater(&From, Down.ImpactPoint - FVector(0.0, 0.0, 4.0)))
		{
			continue;
		}
		OutGround = Down.ImpactPoint;
		return true;
	}
	return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// G-61: in the hands of the body

bool UCOMP_PrisonerCarry::IsShownOnBody() const
{
	const ACH_Prisoner* P = Prisoner();
	return P && P->GetMesh() && (!P->IsLocallyControlled() || P->IsThirdPerson());
}

FTransform UCOMP_PrisonerCarry::HoldInBodyHands(const FVector& Half)
{
	const ACH_Prisoner* P = Prisoner();
	const FTransform& Body = P->GetMesh()->GetComponentTransform();
	const FQuat Yaw = FRotator(0.f, P->GetActorRotation().Yaw, 0.f).Quaternion();
	const FVector Forward = Body.InverseTransformVectorNoScale(Yaw.GetForwardVector()), Right = Body.InverseTransformVectorNoScale(Yaw.GetRightVector()), Up = Body.InverseTransformVectorNoScale(FVector::UpVector);
	FVector Palms = Forward * 47.0 + Up * 82.0; // until the body has been drawn once
	if (const URYCharacterAnimInstance* Anim = Cast<URYCharacterAnimInstance>(P->GetMesh()->GetAnimInstance()))
	{
		if (const FVector* Shown = Anim->GetCarryPalms())
		{
			Palms = *Shown;
		}
	}
	// Before the belly, between the palms; what is too wide for that lies on the hands, a little lower
	const UCOMP_Avatar* Avatar = P->GetAvatarComponent(); // G-161: BellyFront holds up to a fat man or a big belly, not for both at once
	const double Belly = BellyFront * FMath::Max(1.f, (Avatar ? Avatar->GetBellyGrowth() : 1.f) / 1.47f);
	const double Ahead = FMath::Max(Palms | Forward, Belly + Half.X);
	const double Height = (Palms | Up) + (Half.Y <= WidestClasp ? 0.39 * Half.Z : Half.Z - 8.0);
	HoldHalf = Half;
	HoldMiddle = Forward * Ahead + Right * ((Palms | Right) * 0.5) + Up * Height;
	HoldFrame = GFrameCounter + 1;
	return FTransform(Yaw, Body.TransformPosition(HoldMiddle));
}

void UCOMP_PrisonerCarry::SwingHoldingHand(int32 Side, const FVector& At, const FVector& Palm, const FVector& Fingers, float Weight)
{
	Swing = { Side, At, Palm, Fingers, Weight, GFrameCounter + 1 };
}

void UCOMP_PrisonerCarry::BounceInBodyHand(const FVector& Palm, float Weight)
{
	BouncePalm = Prisoner()->GetMesh()->GetComponentTransform().InverseTransformPosition(Palm);
	BounceWeight = Weight;
	BounceFrame = GFrameCounter + 1;
}

void UCOMP_PrisonerCarry::HoldInBodyHandsAt(const FVector& Half, const FVector& Middle)
{
	HoldHalf = Half;
	HoldMiddle = Prisoner()->GetMesh()->GetComponentTransform().InverseTransformPosition(Middle);
	HoldFrame = GFrameCounter + 1;
}

void UCOMP_PrisonerCarry::HoldMeshInBodyHands(const UStaticMeshComponent* Mesh)
{
	if (!Mesh || !Mesh->GetStaticMesh() || !IsShownOnBody())
	{
		return;
	}
	const FTransform Facing(FRotator(0.f, Prisoner()->GetActorRotation().Yaw, 0.f), Prisoner()->GetActorLocation());
	const FBox Box = Mesh->GetStaticMesh()->GetBoundingBox().TransformBy(Mesh->GetComponentTransform().GetRelativeTransform(Facing));
	HoldInBodyHandsAt(Box.GetExtent(), Facing.TransformPosition(Box.GetCenter()));
}

bool UCOMP_PrisonerCarry::FillBodyHold(FRYAnimInputs& Out) const
{
	if (HoldFrame == 0 || GFrameCounter > HoldFrame || HoldMiddle.ContainsNaN() || !IsShownOnBody())
	{
		return false;
	}
	const FTransform& Body = Prisoner()->GetMesh()->GetComponentTransform();
	const FQuat Yaw = FRotator(0.f, Prisoner()->GetActorRotation().Yaw, 0.f).Quaternion();
	const FVector Forward = Body.InverseTransformVectorNoScale(Yaw.GetForwardVector()), Right = Body.InverseTransformVectorNoScale(Yaw.GetRightVector()), Up = Body.InverseTransformVectorNoScale(FVector::UpVector);
	const double Ahead = HoldMiddle | Forward, Aside = HoldMiddle | Right, Height = HoldMiddle | Up;
	if (Ahead < 10.0)
	{
		return false; // beside or behind him (the other end of something two carry)
	}
	const bool bClasp = HoldHalf.Y <= WidestClasp;
	for (int32 H = 0; H < 2; ++H)
	{
		const double S = H == 0 ? -1.0 : 1.0; // left, right
		// As in the prisoner's own view (URYFirstPersonHands::BetweenGoal)
		const double X = FMath::Max(Ahead - HoldHalf.X + 4.0, FMath::Min(Ahead - (bClasp ? 0.1 : 0.35) * HoldHalf.X, static_cast<double>(PalmReach)));
		const double Y = Aside + S * (bClasp ? 0.92 * FMath::Max(4.0, HoldHalf.Y) : WidestClasp * 0.85);
		const double Z = Height - (bClasp ? 0.39 : 1.0) * HoldHalf.Z;
		Out.HoldAt[H] = Forward * X + Right * Y + Up * Z;
		Out.HoldPalm[H] = (bClasp ? Right * (-S * 0.92) + Up * 0.39 : Right * (-S * 0.25) + Up * 0.97).GetSafeNormal();
		Out.HoldFingers[H] = (bClasp ? Forward * 0.93 + Up * 0.36 : Forward * 0.98 - Right * (S * 0.15) + Up * 0.1).GetSafeNormal();
	}
	if (Swing.Frame != 0 && GFrameCounter <= Swing.Frame && (Swing.Side == 0 || Swing.Side == 1)) // G-181
	{
		const auto OnBody = [&](const FVector& V) { return Forward * V.X + Right * V.Y + Up * V.Z; };
		const double Weight = Swing.Weight;
		FVector& At = Out.HoldAt[Swing.Side];
		At = FMath::Lerp(At, HoldMiddle + OnBody(Swing.At), Weight);
		Out.HoldPalm[Swing.Side] = FMath::Lerp(Out.HoldPalm[Swing.Side], OnBody(Swing.Palm), Weight).GetSafeNormal();
		Out.HoldFingers[Swing.Side] = FMath::Lerp(Out.HoldFingers[Swing.Side], OnBody(Swing.Fingers), Weight).GetSafeNormal();
	}
	if (BounceFrame != 0 && GFrameCounter <= BounceFrame) // G-188
	{
		const double Weight = BounceWeight;
		const auto Turn = [Weight](FVector& From, const FVector& To) { From = FMath::Lerp(From, To, Weight).GetSafeNormal(); };
		Out.HoldAt[1] = FMath::Lerp(Out.HoldAt[1], BouncePalm, Weight);
		Turn(Out.HoldPalm[1], Forward * 0.1 - Up);
		Turn(Out.HoldFingers[1], Forward * 0.95 - Right * 0.25);
		// The left forearm before the belly, between the ball and whoever wants it
		Out.HoldAt[0] = FMath::Lerp(Out.HoldAt[0], Forward * 34.0 - Right * 24.0 + Up * 98.0, Weight);
		Turn(Out.HoldPalm[0], Right * 0.5 - Up * 0.6 + Forward * 0.4);
		Turn(Out.HoldFingers[0], Forward * 0.8 + Right * 0.4 + Up * 0.3);
	}
	Out.bHold = true;
	return true;
}

void UCOMP_PrisonerCarry::RefreshCarryPoint()
{
	const AActor* Thing = CarriedActor.Get();
	const bool bFollows = Thing && !Thing->IsA<ASportsBall>() && !Thing->IsA<ACaveOddity>() && !Thing->IsA<ARocketChair>() && !Thing->IsA<ARocketCargo>() && !Thing->IsA<ACaveHopper>() && !Thing->IsA<AGymWeight>();
	SetComponentTickEnabled(bFollows);
	if (!bFollows && bCarryPointMoved)
	{
		bCarryPointMoved = false;
		Prisoner()->CarryAttachPoint->SetRelativeLocationAndRotation(CarryPointRest, FRotator::ZeroRotator);
	}
}

void UCOMP_PrisonerCarry::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	USceneComponent* Point = Prisoner()->CarryAttachPoint;
	AActor* Thing = CarriedActor.Get();
	if (!IsValid(Thing) || !Point)
	{
		return;
	}
	if (!IsShownOnBody())
	{
		if (bCarryPointMoved)
		{
			bCarryPointMoved = false;
			Point->SetRelativeLocationAndRotation(CarryPointRest, FRotator::ZeroRotator);
		}
		return;
	}
	if (!bCarryPointMoved)
	{
		bCarryPointMoved = true;
		CarryPointRest = Point->GetRelativeLocation();
	}
	if (MeasuredActor.Get() != Thing)
	{
		MeasuredActor = Thing;
		MeasuredBox = Thing->CalculateComponentsBoundingBoxInLocalSpace(true);
		MeasuredBox = MeasuredBox.IsValid ? MeasuredBox.TransformBy(FTransform(FQuat::Identity, FVector::ZeroVector, Thing->GetActorScale3D())) : FBox(FVector(-10.0), FVector(10.0));
	}
	const FTransform Hands = HoldInBodyHands(MeasuredBox.GetExtent());
	Point->SetWorldLocationAndRotation(Hands.TransformPosition(-MeasuredBox.GetCenter()), Hands.GetRotation());
}
