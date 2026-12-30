#include "Activities/ShipSeats.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Animation/RYRagdoll.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYLookTypes.h"
#include "Core/RYUseKeys.h"
#include "Engine/DataTable.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"

namespace ShipSeatsLocal
{
	/** The eyes from the seat point, as the sitting clips have the head (the same as on the club ship) */
	const FVector SofaEye(10.0, 0.0, 135.0);
	const FVector StoolEye(37.0, 0.0, 168.0);
	/** Half the size of the box a seat is looked at by; its middle is on the floor */
	const FVector SofaBox(36.0, 30.0, 80.0);
	const FVector StoolBox(24.0, 24.0, 90.0);
	const FVector ScopeBox(22.0, 22.0, 26.0);
	/** Where the eyes are while he looks through it, from the eyepiece: at the far end of the tube, which would fill the view otherwise */
	const FVector ScopeEye(85.0, 0.0, 24.0);
	/** Somebody a floor above or below does not reach a seat (cm) */
	constexpr double SameFloor = 90.0;
	constexpr double StepHeight = 36.0;

	/** The camera of his own view: a prisoner has a second one behind him */
	UCameraComponent* EyesOf(const ACH_Prisoner* Prisoner)
	{
		TInlineComponentArray<UCameraComponent*> Cameras(Prisoner);
		UCameraComponent* const* Found = Cameras.FindByPredicate([](const UCameraComponent* C) { return C->GetFName() == TEXT("FirstPersonCamera"); });
		return Found ? *Found : nullptr;
	}

	void Tell(const APawn* Who, const TCHAR* Text)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Info);
		}
	}

	ACH_Prisoner* LocalPrisoner(const UWorld* World)
	{
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC && PC->IsLocalController() ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}
}

AShipSeats::AShipSeats()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(5.f);
	PrimaryActorTick.bCanEverTick = true;

	Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	auto MakeBox = [this](const FName Name)
	{
		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(Name);
		Box->SetupAttachment(Root);
		Box->SetCollisionEnabled(ECollisionEnabled::NoCollision); // until the ship has a place for it
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		Box->SetGenerateOverlapEvents(false);
		Box->SetCanEverAffectNavigation(false);
		return Box;
	};
	for (int32 i = 0; i < MaxSeats; ++i)
	{
		SeatBoxes.Add(MakeBox(*FString::Printf(TEXT("Seat_%02d"), i)));
	}
	for (int32 i = 0; i < MaxScopes; ++i)
	{
		ScopeBoxes.Add(MakeBox(*FString::Printf(TEXT("Scope_%d"), i)));
	}
	Lookers.SetNum(MaxScopes);
}

void AShipSeats::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AShipSeats, Ship);
	DOREPLIFETIME(AShipSeats, FitName);
	DOREPLIFETIME(AShipSeats, Lookers);
}

AShipSeats* AShipSeats::SpawnFor(AActor* InShip, FName InFit)
{
	UWorld* World = InShip ? InShip->GetWorld() : nullptr;
	if (!World || !InShip->HasAuthority())
	{
		return nullptr;
	}
	for (TActorIterator<AShipSeats> It(World); It; ++It)
	{
		if (It->Ship == InShip)
		{
			return *It;
		}
	}
	AShipSeats* Seats = World->SpawnActorDeferred<AShipSeats>(StaticClass(), FTransform::Identity, InShip, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Seats)
	{
		Seats->Ship = InShip;
		Seats->FitName = InFit;
		Seats->FinishSpawning(FTransform::Identity);
	}
	return Seats;
}

AShipSeats* AShipSeats::SatOn(const ACH_Prisoner* Prisoner)
{
	const USceneComponent* Seat = Prisoner ? Prisoner->GetSeat() : nullptr;
	return Seat ? Cast<AShipSeats>(Seat->GetOwner()) : nullptr;
}

AShipSeats* AShipSeats::LooksThrough(const ACH_Prisoner* Prisoner)
{
	if (Prisoner && Prisoner->GetWorld())
	{
		for (TActorIterator<AShipSeats> It(Prisoner->GetWorld()); It; ++It)
		{
			if (It->Lookers.Contains(Prisoner))
			{
				return *It;
			}
		}
	}
	return nullptr;
}

FVector AShipSeats::GetSeatEye(const ACH_Prisoner* Prisoner)
{
	return Prisoner->GetSeatPose() == ERYSeatPose::BarStool ? ShipSeatsLocal::StoolEye : ShipSeatsLocal::SofaEye;
}

FText AShipSeats::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	if (SatOn(Prisoner))
	{
		return RYUseKeys::Line(ERYUse::Ride, TEXT("Kalk"));
	}
	if (LooksThrough(Prisoner))
	{
		return RYUseKeys::Line(ERYUse::Use, TEXT("Dürbünü Bırak"));
	}
	return FText::GetEmpty();
}

bool AShipSeats::GoAboard()
{
	if (Fit)
	{
		return true;
	}
	Voyage = IsValid(Ship) ? Ship->FindComponentByClass<UCOMP_BoatVoyage>() : nullptr;
	if (!Voyage || Voyage->GetNumBoatActors() == 0 || !Voyage->ShipFitsTable || FitName.IsNone())
	{
		return false; // a client: the ship has not said yet which one it is
	}
	const FRYShipFitRow* Row = Voyage->ShipFitsTable->FindRow<FRYShipFitRow>(FitName, TEXT("ShipSeats"), false);
	if (!Row)
	{
		return false;
	}
	Fit = Row;
	const FVector Hull = Voyage->GetLeadBoatActor()->GetActorScale3D(); // the table is in the ship's own size, this actor is not scaled with it
	ensureMsgf(Fit->Seats.Num() <= MaxSeats, TEXT("The ship %s has %d seats, only %d can be used"), *FitName.ToString(), Fit->Seats.Num(), MaxSeats);
	for (int32 i = 0; i < GetNumSeats(); ++i)
	{
		const FRYShipSeat& Seat = Fit->Seats[i];
		SeatBoxes[i]->SetRelativeLocationAndRotation(Seat.At * Hull, FRotator(0.f, Seat.Yaw, 0.f));
		SeatBoxes[i]->SetBoxExtent(Seat.bBarStool ? ShipSeatsLocal::StoolBox : ShipSeatsLocal::SofaBox);
		SeatBoxes[i]->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	}
	for (int32 i = 0; i < GetNumScopes(); ++i)
	{
		const FVector4& At = Fit->Scopes[i];
		ScopeBoxes[i]->SetRelativeLocationAndRotation(FVector(At) * Hull, FRotator(0.f, At.W, 0.f));
		ScopeBoxes[i]->SetBoxExtent(ShipSeatsLocal::ScopeBox);
		ScopeBoxes[i]->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
	}
	// Its origin is the hull's: all the places above are in the hull's space
	Voyage->AddPassenger(this, FTransform::Identity);
	return true;
}

int32 AShipSeats::GetNumSeats() const
{
	return Fit ? FMath::Min(Fit->Seats.Num(), MaxSeats) : 0;
}

int32 AShipSeats::GetNumScopes() const
{
	return Fit ? FMath::Min(Fit->Scopes.Num(), MaxScopes) : 0;
}

int32 AShipSeats::SeatIndexOf(const UActorComponent* Component) const
{
	const int32 Index = Component ? SeatBoxes.IndexOfByPredicate([Component](const UBoxComponent* B) { return B == Component; }) : INDEX_NONE;
	return Index < GetNumSeats() ? Index : INDEX_NONE;
}

int32 AShipSeats::ScopeIndexOf(const UActorComponent* Component) const
{
	const int32 Index = Component ? ScopeBoxes.IndexOfByPredicate([Component](const UBoxComponent* B) { return B == Component; }) : INDEX_NONE;
	return Index < GetNumScopes() ? Index : INDEX_NONE;
}

ACH_Prisoner* AShipSeats::SeatedIn(int32 Seat) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->GetSeat() == SeatBoxes[Seat])
		{
			return *It;
		}
	}
	return nullptr;
}

bool AShipSeats::LookOf(const ACH_Prisoner* Prisoner, FHitResult& OutHit) const
{
	if (!Prisoner || !Fit)
	{
		return false;
	}
	FVector Eye, End;
	Prisoner->GetInteractionTrace(Eye, End);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ShipSeatsUse), false, Prisoner);
	return GetWorld()->LineTraceSingleByChannel(OutHit, Eye, End, ECC_Visibility, Params) && OutHit.GetActor() == this;
}

// =====================================================================================================================
// Server
// =====================================================================================================================

void AShipSeats::SitDown(ACH_Prisoner* Prisoner, int32 Seat)
{
	// Who: the body of the one who pressed the key, on his feet and not stunned. How far: the server's own look hit this seat's box
	// (Interact) and it is on his floor. How often: a seat holds one, and sitting ends the question.
	if (!HasAuthority() || !Fit || !Voyage || !Voyage->IsDocked() || Seat < 0 || Seat >= GetNumSeats() || !Prisoner || Prisoner->IsTased() || Prisoner->IsHandsUp()
		|| Prisoner->IsSeated() || Prisoner->GetCarriedActor() || Prisoner->GetHeldFloppingFish())
	{
		return;
	}
	const double Floor = SeatBoxes[Seat]->GetComponentLocation().Z;
	if (FMath::Abs(Prisoner->GetActorLocation().Z - Prisoner->GetSimpleCollisionHalfHeight() - Floor) > ShipSeatsLocal::SameFloor)
	{
		return; // a seat of the deck above
	}
	if (const ACH_Prisoner* Other = SeatedIn(Seat); Other && Other != Prisoner)
	{
		ShipSeatsLocal::Tell(Prisoner, TEXT("Burası dolu."));
		return;
	}
	StopLooking(Prisoner);
	if (Prisoner->GetEquippedToolSlot() != 0)
	{
		Prisoner->GetToolsComponent()->Server_EquipToolSlot(0);
	}
	Prisoner->SitInSeat(SeatBoxes[Seat], Fit->Seats[Seat].bBarStool ? ERYSeatPose::BarStool : ERYSeatPose::Sofa);
}

void AShipSeats::StandUp(ACH_Prisoner* Prisoner)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || SatOn(Prisoner) != this)
	{
		return;
	}
	const FTransform Seat = Prisoner->GetSeat()->GetComponentTransform();
	const bool bStool = Prisoner->GetSeatPose() == ERYSeatPose::BarStool;
	Prisoner->LeaveSeat();
	if (RYRagdoll::IsActive(Prisoner))
	{
		return; // its own recovery puts the body back on its feet
	}

	// In front of the seat first, then beside and behind it: a chair at a table has its front against the table
	static const FVector2D Spots[] = { { 72.f, 0.f }, { 66.f, 38.f }, { 66.f, -38.f }, { 0.f, 78.f }, { 0.f, -78.f }, { 45.f, 85.f }, { 45.f, -85.f }, { -70.f, 0.f }, { -62.f, 50.f }, { -62.f, -50.f },
		{ 100.f, 0.f }, { 92.f, 60.f }, { 92.f, -60.f }, { 0.f, 115.f }, { 0.f, -115.f }, { -100.f, 0.f }, { 140.f, 0.f } };
	const UCapsuleComponent* Capsule = Prisoner->GetCapsuleComponent();
	const float HalfHeight = Prisoner->GetDefaultHalfHeight();
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Capsule ? Capsule->GetScaledCapsuleRadius() : 34.f, HalfHeight);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(ShipSeatsStandUp), false, Prisoner);
	const FRotator Face(0.f, Prisoner->GetController() ? Prisoner->GetControlRotation().Yaw : Seat.Rotator().Yaw, 0.f);
	auto PutAt = [&](const FVector& Loc)
	{
		if (!Prisoner->TeleportTo(Loc, Face, false, true))
		{
			return false;
		}
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		Prisoner->ForceNetUpdate();
		return true;
	};
	for (const FVector2D& Spot : Spots)
	{
		const FVector At = Seat.TransformPositionNoScale(FVector(Spot.X, Spot.Y, HalfHeight));
		FHitResult Ground;
		if (!World->LineTraceSingleByChannel(Ground, At, At - FVector(0.f, 0.f, HalfHeight + 40.f), ECC_Pawn, Params) || Ground.bStartPenetrating || Ground.ImpactNormal.Z < 0.7f
			|| FMath::Abs(Ground.ImpactPoint.Z - Seat.GetLocation().Z) > ShipSeatsLocal::StepHeight)
		{
			continue; // not up onto a table, not over the rail
		}
		const FVector Loc = Ground.ImpactPoint + FVector(0.f, 0.f, HalfHeight + 3.f);
		FHitResult Wall;
		if (World->OverlapBlockingTestByChannel(Loc, FQuat::Identity, ECC_Pawn, Shape, Params)
			// never through a wall: the way there is open above the backrests
			|| World->LineTraceSingleByObjectType(Wall, Seat.TransformPositionNoScale(FVector(0.f, 0.f, 125.f)), FVector(Loc.X, Loc.Y, Seat.GetLocation().Z + 125.f), FCollisionObjectQueryParams(ECC_WorldStatic), Params))
		{
			continue;
		}
		if (PutAt(Loc))
		{
			return;
		}
	}
	PutAt(Seat.TransformPositionNoScale(FVector(0.f, 0.f, HalfHeight + (bStool ? 78.f : 48.f)))); // nothing is free: up onto the seat
}

void AShipSeats::StopLooking(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !Prisoner)
	{
		return;
	}
	for (TObjectPtr<ACH_Prisoner>& Looker : Lookers)
	{
		if (Looker == Prisoner)
		{
			Looker = nullptr;
			ForceNetUpdate();
		}
	}
}

void AShipSeats::Interact_Implementation(AController* Interactor)
{
	// The use key of UCOMP_PrisonerInteraction: who and how often are checked there (Server_TryInteract) and in the functions below.
	// How far: the server looks along his view again, because it has to know which seat or glass it is.
	ACH_Prisoner* Prisoner = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner)
	{
		return;
	}
	if (SatOn(Prisoner) == this)
	{
		StandUp(Prisoner);
		return;
	}
	if (LooksThrough(Prisoner) == this)
	{
		StopLooking(Prisoner);
		return;
	}
	FHitResult Hit;
	if (!LookOf(Prisoner, Hit))
	{
		return;
	}
	if (const int32 Seat = SeatIndexOf(Hit.GetComponent()); Seat != INDEX_NONE)
	{
		SitDown(Prisoner, Seat);
	}
	else if (const int32 Scope = ScopeIndexOf(Hit.GetComponent()); Scope != INDEX_NONE)
	{
		if (Prisoner->IsTased() || Prisoner->IsHandsUp() || Prisoner->IsSeated() || Prisoner->GetCarriedActor() || !Voyage || !Voyage->IsDocked())
		{
			return;
		}
		if (IsValid(Lookers[Scope]) && Lookers[Scope] != Prisoner)
		{
			ShipSeatsLocal::Tell(Prisoner, TEXT("Dürbüne başkası bakıyor."));
			return;
		}
		Lookers[Scope] = Prisoner;
		ForceNetUpdate();
	}
}

ERYUse AShipSeats::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return SeatIndexOf(Hit.GetComponent()) != INDEX_NONE ? ERYUse::Ride : ERYUse::Use;
}

bool AShipSeats::GetKeyPlace(const FHitResult& Hit, FVector& OutPlace) const
{
	if (const int32 Seat = SeatIndexOf(Hit.GetComponent()); Seat != INDEX_NONE)
	{
		OutPlace = SeatBoxes[Seat]->GetComponentTransform().TransformPositionNoScale(FVector(8.0, 0.0, Fit->Seats[Seat].bBarStool ? 96.0 : 72.0));
		return true;
	}
	if (const int32 Scope = ScopeIndexOf(Hit.GetComponent()); Scope != INDEX_NONE)
	{
		OutPlace = ScopeBoxes[Scope]->GetComponentLocation() + FVector(0.0, 0.0, 14.0);
		return true;
	}
	return false;
}

FText AShipSeats::GetInteractPrompt_Implementation() const
{
	// Asked on the machine of the one who looks: which part it is, his own look says
	const ACH_Prisoner* Prisoner = ShipSeatsLocal::LocalPrisoner(GetWorld());
	FHitResult Hit;
	if (!LookOf(Prisoner, Hit) || !Voyage || !Voyage->IsDocked())
	{
		return FText::GetEmpty();
	}
	if (const int32 Seat = SeatIndexOf(Hit.GetComponent()); Seat != INDEX_NONE)
	{
		return SeatedIn(Seat) ? FText::FromString(TEXT("Burası Dolu")) : RYUseKeys::Line(ERYUse::Ride, TEXT("Otur"));
	}
	if (const int32 Scope = ScopeIndexOf(Hit.GetComponent()); Scope != INDEX_NONE)
	{
		return IsValid(Lookers[Scope]) && Lookers[Scope] != Prisoner ? FText::FromString(TEXT("Dürbüne Başkası Bakıyor")) : RYUseKeys::Line(ERYUse::Use, TEXT("Dürbünden Bak"));
	}
	return FText::GetEmpty();
}

// =====================================================================================================================
// Every machine
// =====================================================================================================================

void AShipSeats::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!GoAboard())
	{
		return;
	}
	if (HasAuthority() && GetWorld()->GetTimeSeconds() >= NextWatch)
	{
		NextWatch = GetWorld()->GetTimeSeconds() + 0.25;
		const bool bOpen = Voyage && Voyage->IsDocked();
		for (int32 i = 0; i < GetNumScopes(); ++i)
		{
			ACH_Prisoner* Looker = Lookers[i];
			if (Looker && (!IsValid(Looker) || !bOpen || Looker->IsTased() || Looker->IsHandsUp() || Looker->IsSeated()
				|| FVector::DistSquared(Looker->GetActorLocation(), ScopeBoxes[i]->GetComponentLocation()) > FMath::Square(ScopeReach)))
			{
				Lookers[i] = nullptr;
				ForceNetUpdate();
			}
		}
		if (!bOpen)
		{
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				if (SatOn(*It) == this)
				{
					StandUp(*It); // nobody sails away on a sofa
				}
			}
		}
	}
	TickLocalLook(DeltaSeconds);
}

void AShipSeats::TickLocalLook(float DeltaSeconds)
{
	ACH_Prisoner* Prisoner = ShipSeatsLocal::LocalPrisoner(GetWorld());
	UCameraComponent* Camera = Prisoner ? ShipSeatsLocal::EyesOf(Prisoner) : nullptr;
	const bool bLooks = Camera && Lookers.Contains(Prisoner);
	if (bLooks && !bLocalLooks)
	{
		bLocalLooks = true;
		FovBefore = Camera->FieldOfView;
	}
	if (!bLocalLooks || !Camera)
	{
		bLocalLooks = bLocalLooks && Camera != nullptr;
		return;
	}
	const float Target = bLooks ? ScopeFov : FovBefore;
	const float Now = FMath::FInterpTo(Camera->FieldOfView, Target, DeltaSeconds, 9.f);
	Camera->SetFieldOfView(Now);
	if (const int32 Scope = bLooks ? Lookers.IndexOfByKey(Prisoner) : INDEX_NONE; Scope != INDEX_NONE)
	{
		Camera->SetWorldLocation(ScopeBoxes[Scope]->GetComponentTransform().TransformPositionNoScale(ShipSeatsLocal::ScopeEye));
		bEyeAway = true;
	}
	else if (bEyeAway)
	{
		bEyeAway = false;
		Camera->SetRelativeLocation(FVector(0.0, 0.0, 64.0)); // back into his head (ACH_Prisoner)
	}
	if (!bLooks && FMath::IsNearlyEqual(Now, FovBefore, 0.2f))
	{
		Camera->SetFieldOfView(FovBefore);
		bLocalLooks = false;
	}
}

void AShipSeats::EndPlay(const EEndPlayReason::Type Reason)
{
	if (bLocalLooks)
	{
		if (const ACH_Prisoner* Prisoner = ShipSeatsLocal::LocalPrisoner(GetWorld()))
		{
			if (UCameraComponent* Camera = ShipSeatsLocal::EyesOf(Prisoner))
			{
				Camera->SetFieldOfView(FovBefore);
				if (bEyeAway)
				{
					Camera->SetRelativeLocation(FVector(0.0, 0.0, 64.0));
				}
			}
		}
	}
	Super::EndPlay(Reason);
}
