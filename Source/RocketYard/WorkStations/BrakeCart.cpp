#include "WorkStations/BrakeCart.h"

#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "Components/BoxComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Animation/AnimInstance.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_PrisonerWatch.h"
#include "Player/ItemPickupActor.h"
#include "Tactile/RYTactileFX.h"
#include "UObject/ConstructorHelpers.h"
#include "WorkStations/BrakeCartRules.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/OddityLocal.h"
#include "WorkStations/Tuktuk.h"
#include "WorkStations/TuktukShape.h"

namespace
{
	/** Middle of an axle over the chassis' origin, and the wheels' distance from the middle */
	constexpr float AxleZ = 23.f;
	constexpr float WheelRadius = 14.f;
	constexpr float AxleX = 52.f;
	/** Half the width of chassis and tub */
	constexpr double CartHalfWidth = 46.0;
	const FVector BrakePivot(-78.0, 47.0, 44.0);
	/** G-230: whoever pushes may be so much faster than the cart (cm/s), and goes his own way when he steps aside more than this (sine) */
	constexpr double PressSpeed = 90.0;
	constexpr double SteerAway = 0.5;

	void TellRider(const APawn* Who, const FString& Text, ENotifySeverity Severity = ENotifySeverity::Info)
	{
		if (APC_PrisonerController* PC = Who ? Cast<APC_PrisonerController>(Who->GetController()) : nullptr)
		{
			PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
		}
	}

	const ACH_Prisoner* LocalPrisoner(const UObject* Context)
	{
		const UWorld* World = Context ? Context->GetWorld() : nullptr;
		const APlayerController* PC = World ? World->GetFirstPlayerController() : nullptr;
		return PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	}

	/** Free to do something with both hands */
	bool HandsAreFree(const ACH_Prisoner* Who)
	{
		return Who && !Who->IsTased() && !Who->IsGettingUp() && !Who->IsSeated() && !Who->GetCarriedActor() && !Who->GetHeldFloppingFish();
	}
}

// =====================================================================================================================
// Cart
// =====================================================================================================================

ABrakeCart::ABrakeCart()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	SetNetUpdateFrequency(30.f);
	PrimaryActorTick.bCanEverTick = true;

	RootScene = CreateDefaultSubobject<USceneComponent>(TEXT("RootScene"));
	RootComponent = RootScene;
	auto Mesh = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/DailyCave/%s.%s"), Name, Name)).Object;
	};
	auto Part = [this](const TCHAR* Name, UStaticMesh* Asset, USceneComponent* Parent, const FVector& At)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(Name);
		C->SetupAttachment(Parent);
		C->SetStaticMesh(Asset);
		C->SetRelativeLocation(At);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		return C;
	};
	Chassis = Part(TEXT("Chassis"), Mesh(TEXT("SM_MineCart_Chassis")), RootScene, FVector::ZeroVector);
	Chassis->SetCollisionProfileName(TEXT("BlockAll"));
	// G-174: where the rough floor rises the frame is lower than a step: whoever pushed there walked up onto the cart, and it stood still under him
	Chassis->CanCharacterStepUpOn = ECB_No;
	// The cart is set down without a sweep. When it came some centimetres into whoever leaned on it, the shortest way out of the low frame was up:
	// that is how he got onto it. An upright plate at each end, for bodies only, sends him back instead.
	for (int32 i = 0; i < 2; ++i)
	{
		UBoxComponent* Plate = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("EndPlate_%d"), i));
		Plate->SetupAttachment(Chassis);
		Plate->SetRelativeLocation(FVector((i ? -1.0 : 1.0) * (HalfLength - 12.0), 0.0, 60.0));
		Plate->SetBoxExtent(FVector(12.0, CartHalfWidth, 60.0));
		Plate->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		Plate->SetCollisionResponseToAllChannels(ECR_Ignore);
		Plate->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		Plate->SetGenerateOverlapEvents(false);
		Plate->SetCanEverAffectNavigation(false);
		Plate->CanCharacterStepUpOn = ECB_No;
		EndPlates.Add(Plate);
	}
	UStaticMesh* WheelAsset = Mesh(TEXT("SM_MineCart_Wheels"));
	Wheels.Add(Part(TEXT("WheelsFront"), WheelAsset, Chassis, FVector(AxleX, 0.f, AxleZ)));
	Wheels.Add(Part(TEXT("WheelsBack"), WheelAsset, Chassis, FVector(-AxleX, 0.f, AxleZ)));
	Brake = Part(TEXT("Brake"), Mesh(TEXT("SM_MineCart_Brake")), Chassis, BrakePivot);

	auto Aim = [this](const TCHAR* Name, const FVector& At, const FVector& Half)
	{
		UBoxComponent* C = CreateDefaultSubobject<UBoxComponent>(Name);
		C->SetupAttachment(Chassis);
		C->SetRelativeLocation(At);
		C->SetBoxExtent(Half);
		C->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
		C->SetCollisionResponseToAllChannels(ECR_Ignore);
		C->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block);
		return C;
	};
	BrakeAim = Aim(TEXT("BrakeAim"), BrakePivot + FVector(0.0, 8.0, 48.0), FVector(26.0, 11.0, 44.0));
	StepAim = Aim(TEXT("StepAim"), FVector(-106.0, -8.0, 40.0), FVector(12.0, 46.0, 34.0));

	auto Heard = [](const TCHAR* Path) { return ConstructorHelpers::FObjectFinder<USoundBase>(Path).Object; };
	LoadCreaks = { Heard(TEXT("/Game/Audio/Gym/SFX_Gym_Creak_01.SFX_Gym_Creak_01")), Heard(TEXT("/Game/Audio/Gym/SFX_Gym_Creak_02.SFX_Gym_Creak_02")) };
	WheelSqueak = Heard(TEXT("/Game/Audio/Dorm/SFX_Dorm_TapSqueak.SFX_Dorm_TapSqueak"));
	StrainVoices = { Heard(TEXT("/Game/Audio/Canteen/SFX_Keeper_Mm_01.SFX_Keeper_Mm_01")), Heard(TEXT("/Game/Audio/Canteen/SFX_Keeper_Mm_02.SFX_Keeper_Mm_02")) };

	static const FVector SeatAt[NumSeats] = { FVector(-103.0, 0.0, 43.0), FVector(28.0, 0.0, 36.0), FVector(-34.0, 0.0, 36.0) };
	for (int32 i = 0; i < NumSeats; ++i)
	{
		USceneComponent* C = CreateDefaultSubobject<USceneComponent>(*FString::Printf(TEXT("Seat_%d"), i));
		C->SetupAttachment(Chassis);
		C->SetRelativeLocation(SeatAt[i]);
		Seats.Add(C);
	}
}

void ABrakeCart::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABrakeCart, Cave);
	DOREPLIFETIME(ABrakeCart, Hopper);
	DOREPLIFETIME(ABrakeCart, Motion);
	DOREPLIFETIME(ABrakeCart, Pushing);
}

float ABrakeCart::Now() const
{
	const AGameStateBase* GS = GetWorld() ? GetWorld()->GetGameState() : nullptr;
	return GS ? static_cast<float>(GS->GetServerWorldTimeSeconds()) : 0.f;
}

void ABrakeCart::StartIn(ADailyCave* InCave)
{
	Cave = InCave;
	Hopper = GetWorld()->SpawnActorDeferred<ACaveHopper>(ACaveHopper::StaticClass(), GetActorTransform(), this);
	if (Hopper)
	{
		Hopper->Cart = this;
		Hopper->FinishSpawning(GetActorTransform());
	}
	ResetForDay();
}

void ABrakeCart::ResetForDay()
{
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i))
		{
			GetOff(Rider);
		}
	}
	Motion = FCaveCartMotion();
	bShownOnce = false;
	HandsAt = -100.0;
	Catch(true); // G-174: a push is enough to get it out in the morning
	// Whoever stands where the cart comes to stand steps aside
	if (Cave)
	{
		const FTransform Cage = Cave->GetCage()->GetComponentTransform();
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			const FVector P = Cage.InverseTransformPosition(It->GetActorLocation());
			if (!It->IsSeated() && FMath::Abs(P.X) < 150.0 && FMath::Abs(P.Y) < 95.0 && P.Z > 0.0 && P.Z < 260.0)
			{
				It->SetActorLocation(Cage.TransformPosition(FVector(P.X, P.Y < 0.0 ? -98.0 : 98.0, P.Z + 4.0)), false, nullptr, ETeleportType::TeleportPhysics);
			}
		}
	}
	if (Hopper)
	{
		Hopper->PutOnCart(); // G-80: with its load
	}
	Send(true);
}

void ABrakeCart::Send(bool bNow)
{
	Motion.Time = Now();
	if (bNow)
	{
		ForceNetUpdate();
	}
}

void ABrakeCart::Jolt()
{
	if (IsInCage() || IsTipped())
	{
		return;
	}
	LetGo();
	bLetRun = true; // G-174: until somebody stops it
	Motion.Speed += 150.f;
	Send(true);
}

void ABrakeCart::Catch(bool bByItself)
{
	Motion.bLocked = true;
	Motion.bLoose = bByItself;
	Motion.bBraking = false;
	bKeyDown = bLetRun = bSprung = false;
	HandsFor = 0.f;
	CaughtAt = GetWorld()->GetTimeSeconds();
	Send(true);
}

void ABrakeCart::LetGo()
{
	Motion.bLocked = Motion.bLoose = false;
	bLetRun = bSprung = false;
	StoodFor = 0.f;
	Send(true);
}

bool ABrakeCart::HasBrake(const ACH_Prisoner* Rider) const
{
	return Rider && RiddenBy(Rider) == this && (Rider->GetSeat() == Seats[0] || !InSeat(0));
}

bool ABrakeCart::IsRidden() const
{
	return InSeat(0) || InSeat(1) || InSeat(2);
}

bool ABrakeCart::StandsOnIt(const ACH_Prisoner* Who) const
{
	const UActorComponent* Floor = Cast<UActorComponent>(Who->GetMovementBaseObject());
	return Floor && Floor->GetOwner() && (Floor->GetOwner() == this || Floor->GetOwner() == Hopper);
}

ACH_Prisoner* ABrakeCart::InSeat(int32 Seat) const
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->IsSeated() && It->GetSeat() == Seats[Seat])
		{
			return *It;
		}
	}
	return nullptr;
}

bool ABrakeCart::HasFreeSeat() const
{
	return !GetToilet() && (!InSeat(1) || !InSeat(2));
}

ACaveOddity* ABrakeCart::GetToilet() const
{
	TArray<AActor*> On;
	GetAttachedActors(On, true, true);
	for (AActor* Thing : On)
	{
		if (ACaveOddity* O = Cast<ACaveOddity>(Thing); O && O->GetKind() == ECaveOddity::GoldToilet)
		{
			return O;
		}
	}
	return nullptr;
}

bool ABrakeCart::HasRoomForToilet() const
{
	return Hopper && Hopper->Where() == EHopperPlace::OnCart && !IsTipped() && IsStill() && !InSeat(1) && !InSeat(2) && !GetToilet();
}

FTransform ABrakeCart::PlaceForToilet(double HalfHeight) const
{
	return FTransform(FRotator(0.f, 180.f, 0.f), FVector(0.0, 0.0, HopperZ + 8.0 + 34.0 * LoadOnWheels() + HalfHeight));
}

ABrakeCart* ABrakeCart::RiddenBy(const ACH_Prisoner* Prisoner)
{
	return Prisoner && Prisoner->IsSeated() ? Cast<ABrakeCart>(Prisoner->GetSeat()->GetOwner()) : nullptr;
}

bool ABrakeCart::Ride(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !HandsAreFree(Prisoner) || IsTipped() || !Hopper || Hopper->Where() != EHopperPlace::OnCart || FMath::Abs(Motion.Speed) > 260.f || GetToilet())
	{
		return false;
	}
	for (int32 i = 1; i < NumSeats; ++i)
	{
		if (!InSeat(i))
		{
			Prisoner->SitInSeat(Seats[i], ERYSeatPose::Boat);
			return true;
		}
	}
	return false;
}

float ABrakeCart::BendAt(float Along) const
{
	const FDailyCaveLayout* Plan = Cave ? Cave->GetPlan() : nullptr;
	if (!Plan || Along < 150.f)
	{
		return 0.f;
	}
	constexpr float Reach = 110.f;
	const FVector2D A = FVector2D(Plan->OnTrack(Along) - Plan->OnTrack(Along - Reach)).GetSafeNormal();
	const FVector2D B = FVector2D(Plan->OnTrack(Along + Reach) - Plan->OnTrack(Along)).GetSafeNormal();
	return static_cast<float>(FMath::Atan2(FVector2D::CrossProduct(A, B), FVector2D::DotProduct(A, B))) / Reach;
}

float ABrakeCart::SafeSpeedAhead() const
{
	const float Grip = Cave ? Cave->GetSettings().CartGrip : 480.f;
	const float Way = FMath::Sign(Motion.Speed);
	float Safe = 10000.f;
	for (float Ahead = 0.f; Ahead < 120.f + FMath::Abs(Motion.Speed) * 1.5f; Ahead += 55.f)
	{
		Safe = FMath::Min(Safe, FMath::Sqrt(Grip / FMath::Max(1.e-5f, FMath::Abs(BendAt(Motion.Along + Way * Ahead)))));
	}
	return Safe;
}

// ---------------------------------------------------------------------------------------------------------------------
// Server: how it rolls

int32 ABrakeCart::PushSide(const ACH_Prisoner* Who, bool bAlready) const
{
	const UCharacterMovementComponent* Move = Who ? Who->GetCharacterMovement() : nullptr;
	if (!Move || Who->IsSeated() || Who->IsTased() || Who->GetCarriedActor() || !Move->IsMovingOnGround())
	{
		return 0;
	}
	const FTransform At = Chassis->GetComponentTransform();
	const FVector Off = At.InverseTransformPosition(Who->GetActorLocation());
	const FVector Wish = At.InverseTransformVectorNoScale(Move->GetCurrentAcceleration().GetSafeNormal());
	const float Gap = static_cast<float>(FMath::Abs(Off.X)) - HalfLength - Who->GetCapsuleComponent()->GetScaledCapsuleRadius();
	const bool bPushes = Gap > -25.f && Gap < BrakeCartRules::ReachOfHands(bAlready, Motion.Speed) && FMath::Abs(Off.Y) < 78.0 && Off.Z > 20.0 && Off.Z < 170.0
		&& Wish.X * -FMath::Sign(Off.X) > (bAlready ? 0.45 : 0.55);
	return !bPushes ? 0 : (Off.X > 0.0 ? 1 : -1);
}

bool ABrakeCart::PushesBehind(const ACH_Prisoner* Who, const ACH_Prisoner* First, int32 Side) const
{
	const UCharacterMovementComponent* Move = Who ? Who->GetCharacterMovement() : nullptr;
	if (!Move || !First || Who == First || Who->IsSeated() || Who->IsTased() || Who->GetCarriedActor() || !Move->IsMovingOnGround())
	{
		return false;
	}
	const FTransform At = Chassis->GetComponentTransform();
	const FVector Off = At.InverseTransformVectorNoScale(Who->GetActorLocation() - First->GetActorLocation());
	const float Bodies = Who->GetCapsuleComponent()->GetScaledCapsuleRadius() + First->GetCapsuleComponent()->GetScaledCapsuleRadius();
	return Off.X * Side > 0.0 && Off.X * Side < Bodies + BrakeCartRules::PushReach && FMath::Abs(Off.Y) < 50.0 && FMath::Abs(Off.Z) < 80.0
		&& At.InverseTransformVectorNoScale(Move->GetCurrentAcceleration().GetSafeNormal()).X * -Side > 0.55;
}

int32 ABrakeCart::NumPlayers() const
{
	int32 Num = 0;
	if (const AGameStateBase* GS = GetWorld()->GetGameState())
	{
		for (const APlayerState* PS : GS->PlayerArray)
		{
			Num += PS && !PS->IsInactive() && Cast<ACH_Prisoner>(PS->GetPawn()) ? 1 : 0;
		}
	}
	return FMath::Max(1, Num);
}

float ABrakeCart::LoadOnWheels() const
{
	return Hopper && Hopper->Where() == EHopperPlace::OnCart ? Hopper->FillPart() : 0.f;
}

void ABrakeCart::TickPushers()
{
	const double Time = GetWorld()->GetTimeSeconds();
	constexpr double Lasts = 0.2; // a stumble on a sleeper is not the end of a push
	const bool bCanPush = !IsTipped() && !(IsInCage() && !Cave->IsLiftDown());
	const ACH_Prisoner* Me = LocalPrisoner(this);
	if (bCanPush && Me && PushSide(Me, Time < OwnPushUntil) != 0)
	{
		OwnPushUntil = Time + Lasts;
	}
	else if (!bCanPush)
	{
		OwnPushUntil = 0.0;
	}
	if (!HasAuthority())
	{
		return;
	}
	for (const TWeakObjectPtr<ACH_Prisoner>& Who : Pushers)
	{
		PushedAt.Add(Who, Time);
	}
	for (auto It = PushedAt.CreateIterator(); It; ++It)
	{
		if (!It.Key().IsValid() || !bCanPush || Time - It.Value() > Lasts)
		{
			It.RemoveCurrent();
		}
	}
	bool bSame = Pushing.Num() == PushedAt.Num();
	for (const TObjectPtr<ACH_Prisoner>& Who : Pushing)
	{
		bSame = bSame && Who && PushedAt.Contains(Who.Get());
	}
	if (!bSame)
	{
		Pushing.Reset();
		for (const TPair<TWeakObjectPtr<ACH_Prisoner>, double>& Who : PushedAt)
		{
			Pushing.Add(Who.Key.Get());
		}
		ForceNetUpdate();
	}
}

ABrakeCart* ABrakeCart::PushedBy(const ACH_Prisoner* Who)
{
	const UWorld* World = Who ? Who->GetWorld() : nullptr;
	if (!World || Who->IsSeated() || Who->IsTased() || Who->GetCarriedActor())
	{
		return nullptr;
	}
	for (TActorIterator<ABrakeCart> It(World); It; ++It)
	{
		// His own machine does not wait for the server
		if (Who->IsLocallyControlled() ? World->GetTimeSeconds() <= It->OwnPushUntil : It->Pushing.Contains(Who))
		{
			return *It;
		}
	}
	return nullptr;
}

void ABrakeCart::Steady(const ACH_Prisoner* Who, const FVector& Wish, FVector& InOutVelocity)
{
	ABrakeCart* Cart = Who && Who->GetLocalRole() != ROLE_SimulatedProxy ? PushedBy(Who) : nullptr;
	const int32 Side = Cart ? Cart->PushSide(Who, true) : 0;
	if (Side == 0)
	{
		return;
	}
	const FTransform At = Cart->Chassis->GetComponentTransform();
	const double Y = At.InverseTransformPosition(Who->GetActorLocation()).Y;
	const double Time = Cart->GetWorld()->GetTimeSeconds();
	FLean& Lean = Cart->Leans.FindOrAdd(Who);
	if (Time - Lean.Time > 0.3 || FMath::Abs(At.InverseTransformVectorNoScale(Wish.GetSafeNormal()).Y) > SteerAway)
	{
		Lean.Y = FMath::Clamp(Y, -CartHalfWidth, CartHalfWidth);
		Lean.Time = Time;
		return;
	}
	Lean.Time = Time;
	FVector V = At.InverseTransformVectorNoScale(InOutVelocity);
	const double Into = FMath::Min(V.X * -Side, FMath::Max(0.0, static_cast<double>(Cart->Motion.Speed * -Side)) + PressSpeed);
	V.X = Into * -Side;
	V.Y = FMath::Clamp((Lean.Y - Y) * 6.0, -120.0, 120.0);
	const double Z = InOutVelocity.Z;
	InOutVelocity = At.TransformVectorNoScale(V);
	InOutVelocity.Z = Z;
}

bool ABrakeCart::GetPushHold(const ACH_Prisoner* Who, FRYPushHold& Out)
{
	const ABrakeCart* Cart = PushedBy(Who);
	if (!Cart)
	{
		return false;
	}
	const FTransform At = Cart->Chassis->GetComponentTransform();
	const FVector Off = At.InverseTransformPosition(Who->GetActorLocation());
	const double End = Off.X < 0.0 ? -1.0 : 1.0;
	Out.bTub = Cart->Hopper && Cart->Hopper->Where() == EHopperPlace::OnCart;
	// The iron round the tub's upper edge; without it the timber of the end beam. The brake lever stands behind the one corner.
	const FVector Rim = Out.bTub ? FVector(77.0, 0.0, HopperZ + 58.0) : FVector(93.0, 0.0, 41.0);
	const bool bBrakeman = End < 0.0 && Cart->InSeat(0);
	const double Apart = bBrakeman ? 38.0 : 21.0;
	const double Middle = FMath::Clamp(Off.Y, -39.0 + Apart, 39.0 - Apart);
	for (int32 Hand = 0; Hand < 2; ++Hand)
	{
		// Behind the cart he looks along +X and his left is -Y; at the other end it is the other way round
		const double Left = End < 0.0 ? -1.0 : 1.0;
		Out.Rim[Hand] = At.TransformPosition(FVector(Rim.X * End, Middle + (Hand == 0 ? Left : -Left) * Apart, Rim.Z));
	}
	Out.Into = At.TransformVectorNoScale(FVector(-End, 0.0, 0.0));
	Out.Speed = Cart->Motion.Speed * static_cast<float>(-End);
	const float Load = Out.bTub ? Cart->Hopper->FillPart() : 0.f;
	const float Stuck = 1.f - FMath::Clamp(Out.Speed / 60.f, 0.f, 1.f);
	Out.Effort = FMath::Clamp(0.3f + 0.35f * Load + 2.5f * static_cast<float>(Out.Into.Z) + 0.45f * Stuck, 0.f, 1.f);
	return true;
}

ABrakeCart* ABrakeCart::BrakeInHands(const ACH_Prisoner* Who)
{
	ABrakeCart* Cart = PushedBy(Who);
	if (!Cart || !HandsAreFree(Who) || Cart->IsTipped() || Cart->InSeat(0))
	{
		return nullptr;
	}
	// What he looks at goes first, if [E] does something to it. The lever itself is the brake too
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MineCartHands), false, Who);
	AActor* Aimed = Who->GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) ? Hit.GetActor() : nullptr;
	if (!Aimed || Aimed == Cart || !Aimed->Implements<UInteractableInterface>())
	{
		return Cart;
	}
	if (Aimed == Cart->Hopper)
	{
		return Cart->Hopper->WantsUseKey(Who, Hit.ImpactPoint) ? nullptr : Cart;
	}
	return RYUseKeys::IsHoldKey(IInteractableInterface::Execute_GetUseKind(Aimed, const_cast<ACH_Prisoner*>(Who), Hit)) ? Cart : nullptr;
}

void ABrakeCart::PushKey(ACH_Prisoner* Who)
{
	// Who and how far: only somebody the server itself sees leaning on this cart, from his place and the cart's here. How often: WasUsedNow.
	for (TActorIterator<ABrakeCart> It(Who->GetWorld()); It; ++It)
	{
		if (!It->HasAuthority() || !It->Cave || It->IsTipped() || (!It->Pushing.Contains(Who) && It->PushSide(Who, true) == 0))
		{
			continue;
		}
		if (HandsAreFree(Who) && !It->InSeat(0) && !(It->IsInCage() && !It->Cave->IsLiftDown()) && !It->WasUsedNow(Who->GetController()))
		{
			if (It->IsBrakeSetByHand())
			{
				// He has it in his hands: it does not run off, it goes with him
				It->Motion.bLoose = true;
				It->HandsFor = 10.f;
				It->Send(true);
			}
			else
			{
				It->Catch(false);
			}
		}
		return;
	}
}

bool ABrakeCart::ServerPush(float& OutSpeed)
{
	OutSpeed = 0.f;
	const FDailyCaveRow& Set = Cave->GetSettings();
	TSet<TWeakObjectPtr<ACH_Prisoner>> NowPushing;
	int32 Down = 0;
	int32 Up = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (const int32 Side = PushSide(*It, Pushers.Contains(*It)))
		{
			(Side > 0 ? Up : Down) += 1;
			NowPushing.Add(*It);
		}
	}
	// G-230: in a narrow place the second one leans on the back of the first
	const int32 AtIron = Down + Up;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It && AtIron > 0; ++It)
	{
		for (const TWeakObjectPtr<ACH_Prisoner>& First : NowPushing)
		{
			const int32 Side = NowPushing.Contains(*It) ? 0 : PushSide(First.Get(), true);
			if (Side != 0 && PushesBehind(*It, First.Get(), Side))
			{
				(Side > 0 ? Up : Down) += 1;
				break;
			}
		}
	}
	// His own machine shows the cart a little behind: while he leans on it, his place counts, or he would be thrown back and forth
	for (const TWeakObjectPtr<ACH_Prisoner>& Who : Pushers.Union(NowPushing))
	{
		if (Who.IsValid() && Who->GetCharacterMovement())
		{
			Who->GetCharacterMovement()->bServerAcceptClientAuthoritativePosition = NowPushing.Contains(Who);
		}
	}
	Pushers = MoveTemp(NowPushing);
	int32 People = FMath::Abs(Down - Up);
	if (People == 0)
	{
		HeavyWay = Down > 0 ? 0 : HeavyWay;
		return Down > 0; // as many at one end as at the other: they hold it where it is
	}
	const int8 Way = Down > Up ? 1 : -1;
	const double Clock = GetWorld()->GetTimeSeconds();
	if (People > 1)
	{
		TogetherAt = Clock;
		TogetherWay = Way;
	}
	else if (TogetherWay == Way && Clock - TogetherAt < BrakeCartRules::TogetherFor)
	{
		People = 2; // G-230: a full one does not stop and start with every step of the second man
	}
	const int32 Players = NumPlayers();
	const float Pace = BrakeCartRules::LoadPace(LoadOnWheels(), People, Players);
	const float Speed = Set.CartPushSpeed * (1.f + Set.CartPushMore * (People - 1)) * (Players <= 2 ? Set.FewPlayersPushFactor : 1.f) * Pace;
	HeavyWay = Pace > 0.f ? 0 : Way;
	OutSpeed = Speed * Way;
	return true;
}

float ABrakeCart::GetPullAt(float Along) const
{
	const FDailyCaveLayout* Plan = Cave ? Cave->GetPlan() : nullptr;
	return Plan ? static_cast<float>(-(Plan->OnTrack(Along + 60.f) - Plan->OnTrack(FMath::Max(0.f, Along - 60.f))).GetSafeNormal().Z) * 980.f : 0.f;
}

void ABrakeCart::ServerMove(float DeltaSeconds)
{
	const FDailyCaveLayout* Plan = Cave->GetPlan();
	const FDailyCaveRow& Set = Cave->GetSettings();
	const float Before = Motion.Speed;
	const float Time = Now();
	const double Clock = GetWorld()->GetTimeSeconds();
	const float Top = Cave->IsLiftDown() ? 0.f : GateAlong;
	const float End = Plan->TrackLength - 260.f;
	if (IsTipped() || (IsInCage() && !Cave->IsLiftDown()))
	{
		if (Pushers.Num() > 0)
		{
			float Nothing = 0.f;
			ServerPush(Nothing); // lets go of them
		}
		HandsAt = -100.0;
		HandsFor = 0.f;
		Motion.Speed = 0.f;
		const bool bStrained = Motion.Stuck != 0;
		Motion.Stuck = 0;
		if (Before != 0.f || bStrained)
		{
			Send(true);
		}
		return;
	}

	// The key counts as long as his place has the brake
	if (bKeyDown && !HasBrake(KeyOf.Get()))
	{
		bKeyDown = false;
	}
	const bool bBraking = bKeyDown && !Motion.bLocked;
	if (bBraking != Motion.bBraking)
	{
		Motion.bBraking = bBraking;
		Send(true);
	}

	// G-174: whose cart is it? A stumble on a sleeper is not the end of a push
	const bool bBrakeman = InSeat(0) != nullptr;
	const bool bRidden = IsRidden();
	float Wanted = 0.f;
	if (ServerPush(Wanted))
	{
		HandsAt = Clock;
		HandsSpeed = Wanted;
		HandsFor += DeltaSeconds;
	}
	const bool bHands = Clock - HandsAt < 0.2;
	HandsFor = bHands ? HandsFor : 0.f;
	// G-230: too heavy for him alone: it groans and shakes and stays where it is. Against a brake set by hand or a buffer that is no wonder
	const bool bBlocked = IsBrakeSetByHand() || (HeavyWay < 0 ? Motion.Along <= Top + 0.5f : Motion.Along >= End - 0.5f);
	const int8 Stuck = bHands && HandsSpeed == 0.f && !bBlocked ? HeavyWay : 0;
	if (Stuck != Motion.Stuck)
	{
		Motion.Stuck = Stuck;
		Send(true);
	}
	if (Motion.bLocked && Motion.bLoose && bHands && !bBrakeman && HandsSpeed != 0.f)
	{
		// The brake that caught by itself gives way to whoever leans on the cart, but not to a shoulder in passing; and not against a buffer
		const bool bInto = HandsSpeed < 0.f ? Motion.Along <= Top + 0.5f : Motion.Along >= End - 0.5f;
		if (!bInto && HandsFor > (IsInCage() ? 0.5f : 0.2f))
		{
			LetGo();
		}
	}
	else if (!Motion.bLocked)
	{
		StoodFor = Motion.Speed == 0.f ? StoodFor + DeltaSeconds : 0.f;
		bLetRun = bLetRun && !bHands && !bBrakeman && StoodFor < 1.f; // now somebody has it, or it has run out on the level
		if (bSprung && Motion.Along > GateAlong + 40.f)
		{
			bLetRun = bSprung = false; // out of the elevator: not down the whole mine without anybody on it
		}
		if (BrakeCartRules::CatchesByItself(bRidden, bHands, bLetRun) || (bHadBrakeman && !bBrakeman && !bHands))
		{
			Catch(true);
		}
	}
	bHadBrakeman = bBrakeman;

	// The hill, then the brake, the hands, or only friction
	BrakeCartRules::FStep Step;
	Step.Pull = Motion.bLocked && Motion.Speed == 0.f ? 0.f : GetPullAt(Motion.Along);
	Step.Rolling = Set.CartRolling;
	Step.Brake = Motion.bLocked ? BrakeCartRules::SetGrip : Motion.bBraking ? Set.CartBrake : 0.f;
	Step.bHands = bHands;
	Step.Hands = HandsSpeed;
	Step.bHoldBack = BrakeCartRules::HoldsBack(bBrakeman, bHands ? HeavyWay : 0, Step.Pull);
	float Speed = FMath::Clamp(BrakeCartRules::NextSpeed(Motion.Speed, Step, DeltaSeconds), -Set.CartMaxSpeed, Set.CartMaxSpeed);
	float Along = Motion.Along + Speed * DeltaSeconds;

	// Ends of the way: the buffer in the elevator, its shut gate, the end of the track
	if (Along <= Top || Along >= End)
	{
		const bool bTop = Along <= Top;
		Along = FMath::Clamp(Along, Top, FMath::Max(Top, End));
		if (FMath::Abs(Speed) > 90.f)
		{
			Multicast_Crash(GetActorLocation() + GetActorForwardVector() * (bTop ? -HalfLength : HalfLength) + FVector(0.0, 0.0, 40.0), FMath::Abs(Speed) / 500.f);
		}
		if (bTop && Top == 0.f && Before < 0.f)
		{
			Catch(true); // the catch on the buffer
			Cave->TellCave(TEXT("Vagon asansörde! Kolu çek, yukarı çıkın."), ENotifySeverity::Success);
		}
		bLetRun = false;
		Speed = 0.f;
	}
	Motion.Along = Along;
	Motion.Speed = Speed;
	if (Speed != 0.f || Before != 0.f)
	{
		Motion.Time = Time; // the place belongs to this moment; G-174: a cart that stands has nothing to send
	}

	// Held until it stands: the brake catches. G-174: at once, whoever takes his finger off then does not see it roll again
	if (Motion.bBraking && FMath::Abs(Speed) < 3.f)
	{
		Motion.Speed = Speed = 0.f;
		Catch(true);
	}

	const float Bend = BendAt(Along);
	if (Speed * Speed * FMath::Abs(Bend) > Set.CartGrip * 1.12f && FMath::Abs(Speed) > 200.f)
	{
		Tip(Bend > 0.f ? -1 : 1); // to the outside
		return;
	}

	ServerHits();
	if (Time >= NextSend && (Speed != 0.f || Before != 0.f))
	{
		NextSend = Time + 0.08f;
		Send(true);
	}
	else if ((Speed == 0.f) != (Before == 0.f))
	{
		Send(true);
	}
}

FVector ABrakeCart::OutOfWay(const ACH_Prisoner* Who, double Side, const FVector& Way, const FVector& Across, float Fast) const
{
	const UCapsuleComponent* Body = Who->GetCapsuleComponent();
	const double Clear = CartHalfWidth + Body->GetScaledCapsuleRadius() + 12.0;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(MineCartShove), false, Who);
	Params.AddIgnoredActor(this);
	Params.AddIgnoredActor(Hopper);
	const FCollisionShape Shape = FCollisionShape::MakeCapsule(Body->GetScaledCapsuleRadius() - 3.f, FMath::Max(Body->GetScaledCapsuleRadius(), Body->GetScaledCapsuleHalfHeight() - 14.f));
	const double Near = Side < 0.0 ? -1.0 : 1.0;
	for (const double To : { Near, -Near })
	{
		const double By = To * Clear - Side;
		if (!GetWorld()->OverlapBlockingTestByChannel(Who->GetActorLocation() + Across * By + FVector(0.0, 0.0, 14.0), FQuat::Identity, ECC_Pawn, Shape, Params))
		{
			return Across * (FMath::Sign(By) * BrakeCartRules::ShoveFor(By)) + Way * Fast;
		}
	}
	return Way * (Fast + 140.f); // rock on both sides: along before it
}

void ABrakeCart::ServerHits()
{
	const float Fast = FMath::Abs(Motion.Speed);
	if (Fast < 12.f)
	{
		return;
	}
	const double Clock = GetWorld()->GetTimeSeconds();
	const FVector Cart = GetActorLocation();
	const FVector Way = GetActorForwardVector() * FMath::Sign(Motion.Speed);
	const FVector Across = FVector::CrossProduct(FVector::UpVector, Way);
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector Off = It->GetActorLocation() - Cart;
		const double Ahead = FVector::DotProduct(Off, Way);
		const double Side = FVector::DotProduct(Off, Across);
		// Whoever sits or stands in the cart rides along. G-174: whoever only walks beside it is not in its way
		if (It->IsSeated() || Off.Z < -30.0 || Off.Z > 128.0 || Ahead < 20.0 || Ahead > 175.0 || FMath::Abs(Side) > CartHalfWidth + It->GetCapsuleComponent()->GetScaledCapsuleRadius() || StandsOnIt(*It))
		{
			continue;
		}
		double& Last = HitAt.FindOrAdd(*It, -100.0);
		if (Fast < 170.f)
		{
			// Slow: it shoulders him aside, unless he leans against it to hold it. G-174: as far as he needs to be clear of it, not into the rock
			if (Ahead > 60.0 && Ahead < 150.0 && Clock - Last > 0.5 && FVector::DotProduct(It->GetCharacterMovement()->GetCurrentAcceleration().GetSafeNormal(), Way) > -0.5)
			{
				Last = Clock;
				It->LaunchCharacter(OutOfWay(*It, Side, Way, Across, Fast) + FVector(0.0, 0.0, 90.0), true, true);
			}
			continue;
		}
		if (Clock - Last < 1.2)
		{
			continue;
		}
		Last = Clock;
		const float Hard = FMath::Clamp(Fast / 500.f, 0.5f, 1.5f);
		// G-174: ahead a little faster than the cart itself, so it does not run through him before he is off the rails
		It->LaunchCharacter(OutOfWay(*It, Side, Way, Across, Fast + 60.f) + FVector(0.0, 0.0, 220.0), true, true);
		Multicast_Crash(It->GetActorLocation(), 0.5f * Hard);
		TellRider(*It, TEXT("Vagon çarptı! Raylardan çekil."), ENotifySeverity::Danger);
	}
}

void ABrakeCart::ThrowOff(ACH_Prisoner* Rider, const FVector& Speed)
{
	GetOff(Rider);
	Rider->LaunchCharacter(Speed, true, true);
}

void ABrakeCart::Tip(int32 Side)
{
	const FVector Way = GetActorForwardVector() * Motion.Speed;
	const FVector Out = GetActorRightVector() * Side;
	Multicast_Crash(GetActorLocation() + Out * 60.0, FMath::Abs(Motion.Speed) / 380.f);
	Motion.Tipped = static_cast<int8>(Side);
	Motion.Heaves = 0;
	Motion.Speed = 0.f;
	Catch(true);
	for (int32 i = 0; i < NumSeats; ++i)
	{
		if (ACH_Prisoner* Rider = InSeat(i))
		{
			ThrowOff(Rider, Way * 0.75 + Out * FMath::FRandRange(-60.0, 200.0) + FVector(0.0, 0.0, FMath::FRandRange(260.f, 380.f)));
			TellRider(Rider, TEXT("VAGON DEVRİLDİ! Virajdan önce fren yap."), ENotifySeverity::Danger);
		}
	}
	if (Hopper && Hopper->Where() == EHopperPlace::OnCart)
	{
		Hopper->Spill(Cave->GetSettings().TipSpill, GetActorLocation() + Out * 110.0);
	}
	Send(true);
}

// ---------------------------------------------------------------------------------------------------------------------
// Keys

bool ABrakeCart::WasUsedNow(AController* Who)
{
	const double Time = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Who, -100.0);
	if (Time - Last < 0.35)
	{
		return true;
	}
	Last = Time;
	return false;
}

bool ABrakeCart::FindAim(const AController* Who, FHitResult& OutHit) const
{
	const ACH_Prisoner* Prisoner = Who ? Cast<ACH_Prisoner>(Who->GetPawn()) : nullptr;
	if (!Prisoner)
	{
		return false;
	}
	FVector Start, End;
	Prisoner->GetInteractionTrace(Start, End);
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MineCartAim), false, Prisoner);
	return GetWorld()->LineTraceSingleByChannel(OutHit, Start, End, ECC_Visibility, Params)
		&& (OutHit.GetActor() == this || (IsTipped() && OutHit.GetActor() && OutHit.GetActor() == Hopper));
}

void ABrakeCart::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller. How far: the server's own trace. How often: WasUsedNow.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	FHitResult Hit;
	if (!HasAuthority() || !Cave || !HandsAreFree(Who) || !FindAim(Interactor, Hit) || WasUsedNow(Interactor))
	{
		return;
	}
	if (IsTipped())
	{
		const int32 Players = GetWorld()->GetGameState() ? GetWorld()->GetGameState()->PlayerArray.Num() : 1;
		const int32 Needed = Players <= 2 ? 4 : 6;
		Motion.Heaves += 1;
		Multicast_Crash(Hit.ImpactPoint, 0.2f);
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
		{
			PC->Client_ShowWorkProgress(FText::FromString(TEXT("VAGONU KALDIR")), static_cast<float>(Motion.Heaves) / Needed);
		}
		if (Motion.Heaves >= Needed)
		{
			Motion.Tipped = 0;
			Motion.Heaves = 0;
			Catch(true);
			TellRider(Who, TEXT("Vagon yine rayda. Dökülenleri toplayıp hazneye at."), ENotifySeverity::Success);
		}
		Send(true);
		return;
	}
	if (Hit.GetComponent() == BrakeAim)
	{
		// Anybody can do this, also in secret. G-174: the lever holds a running cart too, however fast it is
		if (!Motion.bLocked)
		{
			Catch(false);
		}
		else if (IsInCage() && !Cave->IsLiftDown())
		{
			TellRider(Who, TEXT("Önce asansör aşağı insin."), ENotifySeverity::Warning);
		}
		else
		{
			LetGo();
			bLetRun = true;
			if (IsInCage())
			{
				Motion.Speed = Cave->GetSettings().CartSpring;
				bSprung = true;
			}
		}
		return;
	}
	if (!InSeat(0) && FMath::Abs(Motion.Speed) < 260.f)
	{
		Who->SitInSeat(Seats[0], ERYSeatPose::Stand);
		TellRider(Who, FString::Printf(TEXT("Fren sende: %s freni bırakır, basılı tutunca yavaşlatır. %s iner."), *RYUseKeys::Tag(ERYUse::Use), *RYUseKeys::Tag(ERYUse::Ride)), ENotifySeverity::Info);
	}
}

void ABrakeCart::SeatKey(ACH_Prisoner* Rider, bool bDown)
{
	if (!HasAuthority() || !Cave || RiddenBy(Rider) != this)
	{
		return;
	}
	if (!bDown || Rider->IsTased())
	{
		bKeyDown = bKeyDown && KeyOf != Rider;
		return;
	}
	if (!HasBrake(Rider))
	{
		return; // somebody stands at the brake: it is his
	}
	if (Motion.bLocked)
	{
		// G-174: he pressed it to stop, and it stands now: that press does not let it go again
		if (GetWorld()->GetTimeSeconds() - CaughtAt < 0.6 || WasUsedNow(Rider->GetController()))
		{
			return;
		}
		if (IsInCage() && !Cave->IsLiftDown())
		{
			TellRider(Rider, TEXT("Önce asansör aşağı insin."), ENotifySeverity::Warning);
			return;
		}
		// The first press lets go; the sprung buffer pushes the cart out of the elevator
		LetGo();
		if (IsInCage())
		{
			Motion.Speed = Cave->GetSettings().CartSpring;
		}
		return;
	}
	bKeyDown = true;
	KeyOf = Rider;
}

void ABrakeCart::GetOff(ACH_Prisoner* Rider)
{
	if (!HasAuthority() || RiddenBy(Rider) != this)
	{
		return;
	}
	bKeyDown = bKeyDown && KeyOf != Rider;
	// Beside the cart, on the side with room
	const FTransform At = Chassis->GetComponentTransform();
	const FVector From = Rider->GetActorLocation();
	const double X = At.InverseTransformPosition(From).X;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(MineCartOff), false, Rider);
	FVector Best = From + FVector(0.0, 0.0, 40.0);
	for (const double Side : { 1.0, -1.0 })
	{
		const FVector Spot = GetActorLocation() + GetActorForwardVector() * X + GetActorRightVector() * Side * 95.0 + FVector(0.0, 0.0, 100.0);
		if (!GetWorld()->OverlapBlockingTestByChannel(Spot, FQuat::Identity, ECC_Pawn, FCollisionShape::MakeCapsule(38.f, 80.f), Params))
		{
			Best = Spot;
			break;
		}
	}
	Rider->LeaveSeat();
	Rider->SetActorLocation(Best, false, nullptr, ETeleportType::TeleportPhysics);
	Rider->GetCharacterMovement()->StopMovementImmediately();
}

ERYHandGesture ABrakeCart::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return IsTipped() || Hit.GetComponent() == BrakeAim ? ERYHandGesture::Pull : ERYHandGesture::None; // heave it up, the brake; else he gets on
}

ERYUse ABrakeCart::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	return IsTipped() ? ERYUse::Hold : Hit.GetComponent() == BrakeAim ? ERYUse::Use : ERYUse::Ride;
}

FText ABrakeCart::GetInteractPrompt_Implementation() const
{
	const ACH_Prisoner* Me = LocalPrisoner(this);
	FHitResult Hit;
	if (!HandsAreFree(Me) || !FindAim(Me->GetController(), Hit))
	{
		return FText::GetEmpty();
	}
	if (IsTipped())
	{
		return RYUseKeys::Line(ERYUse::Hold, TEXT("VAGONU KALDIR"));
	}
	if (Hit.GetComponent() == BrakeAim)
	{
		return RYUseKeys::Line(ERYUse::Use, Motion.bLocked ? TEXT("FRENİ BIRAK") : TEXT("FRENİ ÇEK"));
	}
	return InSeat(0) ? FText::GetEmpty() : RYUseKeys::Line(ERYUse::Ride, TEXT("FRENİN BAŞINA GEÇ"));
}

FText ABrakeCart::HandsPrompt(const ACH_Prisoner* Prisoner)
{
	if (const ABrakeCart* Cart = RiddenBy(Prisoner))
	{
		if (!Cart->HasBrake(Prisoner))
		{
			return RYUseKeys::Line(ERYUse::Ride, TEXT("VAGONDAN İN"));
		}
		const FString Off = TEXT("   -   ") + RYUseKeys::Tag(ERYUse::Ride) + TEXT(" İN");
		if (Cart->Motion.bLocked)
		{
			return RYUseKeys::Line(ERYUse::Use, TEXT("FRENİ BIRAK") + Off);
		}
		const bool bTooFast = FMath::Abs(Cart->Motion.Speed) > Cart->SafeSpeedAhead() * 0.92f;
		return RYUseKeys::Line(ERYUse::Use, bTooFast ? FString(TEXT("VİRAJ! BASILI TUT: FREN")) : TEXT("BASILI TUT: FREN") + Off);
	}
	if (const ABrakeCart* Cart = BrakeInHands(Prisoner))
	{
		// G-174: he leans on it. [F] keeps what it does to the thing he looks at
		FString Line = Cart->IsBrakeSetByHand() ? TEXT("FRENİ BIRAK") : TEXT("FRENİ ÇEK");
		for (const AActor* Aimed : { static_cast<const AActor*>(Cart->Hopper.Get()), static_cast<const AActor*>(Cart) })
		{
			const FString Other = Aimed ? IInteractableInterface::Execute_GetInteractPrompt(Aimed).ToString() : FString();
			if (Other.StartsWith(RYUseKeys::Tag(ERYUse::Ride)))
			{
				Line += TEXT("   -   ") + Other;
				break;
			}
		}
		return RYUseKeys::Line(ERYUse::Use, Line);
	}
	const ACaveHopper* Carried = Prisoner ? Cast<ACaveHopper>(Prisoner->GetCarriedActor()) : nullptr;
	return Carried ? Carried->CarryPrompt() : FText::GetEmpty();
}

// ---------------------------------------------------------------------------------------------------------------------
// Every machine: where it is seen

void ABrakeCart::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!Cave || !Cave->GetPlan())
	{
		return;
	}
	if (HasAuthority() && GetWorld()->IsGameWorld())
	{
		ServerMove(DeltaSeconds);
	}
	Place(DeltaSeconds);
	if (GetWorld()->IsGameWorld())
	{
		TickPushers();
		HearBrake();
		HearLoad();
	}
	Effects(DeltaSeconds);
}

void ABrakeCart::HearBrake()
{
	const int8 Is = Motion.bLocked ? 1 : 0;
	if (HeardBrake >= 0 && HeardBrake != Is && URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Chassis->GetComponentTransform().TransformPosition(BrakePivot), 0.8f, Is ? 0.7f : 1.05f);
	}
	HeardBrake = Is;
}

void ABrakeCart::HearLoad()
{
	const float Load = LoadOnWheels();
	if (Load < BrakeCartRules::LightLoad || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const float Time = Now();
	const float Fast = FMath::Abs(Motion.Speed);
	const FVector Under = GetActorLocation() + FVector(0.0, 0.0, 14.0);
	const float Much = FMath::Clamp((Load - BrakeCartRules::LightLoad) / (BrakeCartRules::HeavyLoad - BrakeCartRules::LightLoad), 0.f, 1.f);
	auto Creak = [this]() { return LoadCreaks.Num() > 0 ? LoadCreaks[FMath::RandHelper(LoadCreaks.Num())].Get() : nullptr; };
	if (Fast > 12.f && (Time >= NextSqueak || NextSqueak > Time + 3.f))
	{
		// Once a turn of the wheels, as far as one can still tell them apart
		NextSqueak = Time + FMath::Clamp(88.f / Fast, 0.45f, 1.6f) * FMath::FRandRange(0.92f, 1.08f);
		URYTactileFX::Sound(this, WheelSqueak, ERYProcSfx::Squeak, Under, 0.25f + 0.35f * Much, FMath::FRandRange(0.62f, 0.7f) - 0.12f * Much);
		URYTactileFX::Sound(this, Creak(), ERYProcSfx::Strain, Under, 0.3f + 0.5f * Much, FMath::FRandRange(0.72f, 0.82f) - 0.16f * Much);
	}
	if (Load < BrakeCartRules::HeavyLoad)
	{
		return;
	}
	const bool bStuck = Motion.Stuck != 0;
	const bool bStrains = bStuck || (Pushing.Num() == 1 && Fast > 12.f);
	if (bStrains && (Time >= NextGroan || NextGroan > Time + 4.f))
	{
		// With the heave that is seen on the cart; the only player there is gets it moving, and is heard now and then
		NextGroan = Time - FMath::Fmod(Time, BrakeCartRules::HeaveSeconds) + BrakeCartRules::HeaveSeconds * (bStuck ? 1.f : 2.f);
		if (bStuck)
		{
			URYTactileFX::Sound(this, Creak(), ERYProcSfx::Strain, Under, 0.9f, FMath::FRandRange(0.46f, 0.54f));
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, Under, 0.4f, FMath::FRandRange(0.6f, 0.7f));
		}
		for (const TObjectPtr<ACH_Prisoner>& Who : Pushing)
		{
			if (Who && StrainVoices.Num() > 0)
			{
				const int32 Voice = (Who->GetUniqueID() + static_cast<int32>(Time / BrakeCartRules::HeaveSeconds)) % StrainVoices.Num();
				URYTactileFX::Sound(this, StrainVoices[Voice], ERYProcSfx::None, Who->GetPawnViewLocation(), bStuck ? 0.75f : 0.45f, FMath::FRandRange(0.94f, 1.04f));
			}
		}
	}
	const ACH_Prisoner* Me = LocalPrisoner(this);
	if (bStuck && Me && PushedBy(Me) == this)
	{
		URYTactileFX::CameraTremor(const_cast<ACH_Prisoner*>(Me), 0.12f * BrakeCartRules::HeaveAt(Time));
	}
}

void ABrakeCart::Place(float DeltaSeconds)
{
	const FDailyCaveLayout* Plan = Cave->GetPlan();
	float Wanted = Motion.Along;
	if (!HasAuthority())
	{
		Wanted = FMath::Clamp(Motion.Along + Motion.Speed * FMath::Clamp(Now() - Motion.Time, 0.f, 0.35f), 0.f, Plan->TrackLength);
	}
	const float Last = Shown;
	if (!HasAuthority())
	{
		// G-174: it goes on by itself between two messages and is only drawn into place. Following alone it was always behind the server's,
		// and a guest who pushes it had to be that much farther away there
		Shown += Motion.Speed * DeltaSeconds;
	}
	Shown = HasAuthority() || !bShownOnce || FMath::Abs(Wanted - Shown) > 500.f ? Wanted : FMath::FInterpTo(Shown, Wanted, DeltaSeconds, 12.f);
	bShownOnce = true;

	const FVector P = Plan->OnTrack(Shown);
	const FVector Ahead = Plan->OnTrack(Shown + 60.f);
	const FVector Behind = Shown < 60.f ? P - FVector(60.0, 0.0, 0.0) : Plan->OnTrack(Shown - 60.f);
	const FVector Lift(0.0, 0.0, Shown < 200.f ? Cave->GetLiftZ() : 0.f);
	const FTransform At(FRotationMatrix::MakeFromXZ((Ahead - Behind).GetSafeNormal(), FVector::UpVector).ToQuat(), (P + Ahead + Behind) / 3.0 + Lift + FVector(0.0, 0.0, 14.0));
	SetActorTransform(At * Cave->GetActorTransform());

	// On its side it lies beside the rails
	ShownTip = FMath::FInterpTo(ShownTip, static_cast<float>(Motion.Tipped), DeltaSeconds, 7.f);
	if (FMath::Abs(ShownTip) < 0.003f)
	{
		ShownTip = 0.f;
	}
	const float Lying = FMath::Abs(ShownTip);
	// G-230: under a heave it gives a finger's breadth, trembles, and sinks back
	ShownStrain = FMath::FInterpConstantTo(ShownStrain, Motion.Stuck, DeltaSeconds, 5.f);
	const float Clock = Now();
	const float Heave = BrakeCartRules::HeaveAt(Clock) * ShownStrain;
	const FVector Shake = URYTactileFX::Tremor(Clock, 0.3f * FMath::Abs(Heave));
	Chassis->SetRelativeLocationAndRotation(FVector(1.3 * Heave + Shake.X, ShownTip * 62.0, Lying * 34.0),
		FRotator(-0.35f * Heave + Shake.Y, ShownTip * 9.f, ShownTip * 84.f + Shake.Z));

	const float Turn = FMath::RadiansToDegrees((Shown - Last) / WheelRadius);
	for (UStaticMeshComponent* Wheel : Wheels)
	{
		if (Turn != 0.f && FMath::Abs(Turn) < 200.f)
		{
			Wheel->AddLocalRotation(FRotator(-Turn, 0.f, 0.f));
		}
	}
	BrakeLean = FMath::FInterpTo(BrakeLean, Motion.bLocked ? -26.f : (Motion.bBraking ? -20.f : 16.f), DeltaSeconds, 11.f);
	Brake->SetRelativeRotation(FRotator(-BrakeLean, 0.f, 0.f));
}

void ABrakeCart::Effects(float DeltaSeconds)
{
	const float Fast = FMath::Abs(Motion.Speed);
	if (Fast < 25.f || !URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const float Time = Now();
	const FVector Under = GetActorLocation() + FVector(0.0, 0.0, 8.0);
	if (Time >= NextRattle || NextRattle > Time + 2.f)
	{
		// The rail joints: quicker when it runs
		NextRattle = Time + FMath::Clamp(75.f / Fast, 0.09f, 0.55f);
		const float Loud = FMath::Clamp(Fast / 500.f, 0.25f, 1.f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Ratchet, Under, 0.75f * Loud, 0.45f + 0.28f * Loud);
		if (Fast > 320.f && FMath::RandBool())
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Under, 0.45f * Loud, FMath::FRandRange(0.9f, 1.1f));
		}
	}
	if ((Motion.bBraking || Motion.bLocked) && (Time >= NextSpark || NextSpark > Time + 2.f))
	{
		NextSpark = Time + 0.07f;
		for (const double Side : { 1.0, -1.0 })
		{
			URYTactileFX::Burst(this, Under - GetActorForwardVector() * AxleX + GetActorRightVector() * Side * 34.0,
				(FVector::UpVector - GetActorForwardVector() * 1.6 * FMath::Sign(Motion.Speed)).GetSafeNormal(), FRYBurstParams::Sparks(4));
		}
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, Under, 0.55f, FMath::FRandRange(1.5f, 1.75f));
	}
	const ACH_Prisoner* Me = LocalPrisoner(this);
	if (Me && RiddenBy(Me) == this)
	{
		URYTactileFX::CameraTremor(const_cast<ACH_Prisoner*>(Me), FMath::Clamp(Fast / 1500.f, 0.f, 0.5f));
	}
}

void ABrakeCart::Multicast_Crash_Implementation(FVector_NetQuantize Loc, float Strength)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		const float S = FMath::Clamp(Strength, 0.1f, 2.f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, FMath::Min(1.f, 0.4f + 0.5f * S), FMath::FRandRange(0.6f, 0.75f));
		URYTactileFX::Puff(this, Loc, FVector::UpVector, FLinearColor(0.36f, 0.31f, 0.26f), 0.8f + S);
		if (S > 0.4f)
		{
			URYTactileFX::Burst(this, Loc, FVector::UpVector, FRYBurstParams::Sparks(FMath::RoundToInt(12.f * S)));
			URYTactileFX::ShakeNearby(this, Loc, 900.f, 0.5f * S);
		}
	}
}

void ABrakeCart::Debug_Put(ADailyCave* InCave, float Along, int32 Tipped)
{
	Cave = InCave;
	Motion = FCaveCartMotion();
	Motion.Along = Along;
	Motion.Tipped = static_cast<int8>(Tipped);
	bShownOnce = false;
	ShownTip = static_cast<float>(Tipped);
	Place(0.f);
	BrakeLean = -26.f;
	Brake->SetRelativeRotation(FRotator(26.f, 0.f, 0.f));
}

void ABrakeCart::Debug_PlaceCart(float Along, bool bByHand)
{
	if (HasAuthority() && Cave)
	{
		Motion = FCaveCartMotion();
		Motion.Along = Along;
		HandsAt = -100.0;
		Catch(!bByHand);
		Place(0.f);
	}
}

FVector ABrakeCart::GetPushPlace(bool bUphill, float Gap) const
{
	const ACH_Prisoner* Like = GetDefault<ACH_Prisoner>();
	const double End = bUphill ? 1.0 : -1.0;
	return Chassis->GetComponentTransform().TransformPosition(FVector(End * (HalfLength + Like->GetCapsuleComponent()->GetUnscaledCapsuleRadius() + Gap), 0.0, 0.0))
		+ FVector(0.0, 0.0, Like->GetCapsuleComponent()->GetUnscaledCapsuleHalfHeight() - 10.0);
}

void ABrakeCart::Debug_Push(ACH_Prisoner* Who, float Speed)
{
	if (GetWorld() && !GetWorld()->IsGameWorld())
	{
		Pushing.Reset();
		if (Who)
		{
			Pushing.Add(Who);
		}
		Motion.Speed = Speed;
	}
}

FString ABrakeCart::Debug_PushPose(ACH_Prisoner* Who, bool bUphill, float Speed, float Gap, float Across, float Yaw, float Seconds)
{
	USkeletalMeshComponent* Body = Who ? Who->GetMesh() : nullptr;
	if (!Body || !GetWorld() || GetWorld()->IsGameWorld())
	{
		return FString();
	}
	const double End = bUphill ? 1.0 : -1.0;
	Debug_Push(Who, Speed * static_cast<float>(-End));
	const FTransform At = Chassis->GetComponentTransform();
	const float Half = Who->GetCapsuleComponent()->GetScaledCapsuleHalfHeight();
	const FVector Into = At.TransformVectorNoScale(FVector(-End, 0.0, 0.0));
	Who->SetActorLocationAndRotation(At.TransformPosition(FVector(End * (HalfLength + Who->GetCapsuleComponent()->GetScaledCapsuleRadius() + Gap), Across, 0.0)) + FVector(0.0, 0.0, Half - 14.0),
		FRotator(0.f, static_cast<float>(Into.Rotation().Yaw) + Yaw, 0.f));
	Who->GetCharacterMovement()->Velocity = Into * Speed;
	Body->InitAnim(true);
	constexpr float Step = 1.f / 60.f;
	const FName Feet[2] = { TEXT("LeftToeBase"), TEXT("RightToeBase") };
	FVector Before[2];
	double Slide = 0.0;
	double Worst = 0.0;
	int32 Planted = 0;
	for (float T = 0.f; T < Seconds; T += Step)
	{
		Body->TickAnimation(Step, false);
		Body->RefreshBoneTransforms();
		Body->FinalizeBoneTransform();
		FVector Now2[2];
		for (int32 F = 0; F < 2; ++F)
		{
			Now2[F] = Body->GetSocketLocation(Feet[F]);
		}
		if (T > 0.6f)
		{
			// The foot that stands is the one that goes along with the floor (the floor is uneven, its height does not tell)
			const double Off[2] = { FMath::Abs(((Now2[0] - Before[0]) | Into) / Step + Speed), FMath::Abs(((Now2[1] - Before[1]) | Into) / Step + Speed) };
			const double Least = FMath::Min(Off[0], Off[1]);
			Slide += Least;
			Worst = FMath::Max(Worst, Least);
			++Planted;
		}
		Before[0] = Now2[0];
		Before[1] = Now2[1];
	}
	FRYPushHold Hold;
	if (!GetPushHold(Who, Hold))
	{
		return TEXT("no hold");
	}
	FString Out = Body->GetAnimInstance() ? Body->GetAnimInstance()->GetClass()->GetName() : FString(TEXT("no anim"));
	const TCHAR* Names[2] = { TEXT("LeftHand"), TEXT("RightHand") };
	for (int32 H = 0; H < 2; ++H)
	{
		// The middle of the palm: between the wrist and the first joint of the middle finger
		const FVector Wrist = Body->GetSocketLocation(Names[H]);
		const FVector Knuckle = Body->GetSocketLocation(*(FString(Names[H]) + TEXT("Middle1")));
		const FVector Off = (Wrist + Knuckle) * 0.5 - Hold.Rim[H];
		Out += FString::Printf(TEXT(" | %s palm from edge: into %.1f across %.1f up %.1f"), Names[H], Off | Hold.Into, Off | (FVector::UpVector ^ Hold.Into), Off.Z);
	}
	return Out + FString::Printf(TEXT(" | effort %.2f, planted foot slides %.0f, at most %.0f cm/s of %.0f"), Hold.Effort, Slide / FMath::Max(1, Planted), Worst, Speed);
}

// =====================================================================================================================
// Hopper
// =====================================================================================================================

ACaveHopper::ACaveHopper()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetReplicatingMovement(false);
	PrimaryActorTick.bCanEverTick = true;

	auto Mesh = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/DailyCave/%s.%s"), Name, Name)).Object;
	};
	Tub = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Tub"));
	RootComponent = Tub;
	Tub->SetStaticMesh(Mesh(TEXT("SM_MineCart_Hopper")));
	Tub->SetCollisionProfileName(TEXT("BlockAll"));
	Tub->CanCharacterStepUpOn = ECB_No; // G-174: as the frame of the cart: one gets in with [E], not by walking against it
	Heap = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Heap"));
	Heap->SetupAttachment(Tub);
	Heap->SetStaticMesh(Mesh(TEXT("SM_MineCart_Load")));
	Heap->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Heap->SetVisibility(false);
	UStaticMesh* NuggetAsset = Mesh(TEXT("SM_MineCart_Nugget"));
	for (int32 i = 0; i < MaxNuggets; ++i)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Nugget_%d"), i));
		C->SetupAttachment(Tub);
		C->SetStaticMesh(NuggetAsset);
		C->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		C->SetCastShadow(false);
		C->SetVisibility(false);
		Nuggets.Add(C);
	}
}

void ACaveHopper::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveHopper, Cart);
	DOREPLIFETIME(ACaveHopper, Stone);
	DOREPLIFETIME(ACaveHopper, Finds);
	DOREPLIFETIME(ACaveHopper, FindWear);
	DOREPLIFETIME(ACaveHopper, Spot);
}

ADailyCave* ACaveHopper::GetCave() const { return Cart ? Cart->GetCave() : nullptr; }

int32 ACaveHopper::Room() const
{
	const ADailyCave* Cave = GetCave();
	return Cave ? FMath::Max(0, Cave->GetSettings().CartCapacity - LoadNow()) : 0;
}

float ACaveHopper::FillPart() const
{
	const ADailyCave* Cave = GetCave();
	return Cave ? FMath::Clamp(static_cast<float>(LoadNow()) / FMath::Max(1, Cave->GetSettings().CartCapacity), 0.f, 1.f) : 0.f;
}

float ACaveHopper::CarryPace() const { return FMath::Lerp(0.8f, 0.45f, FillPart()); }

void ACaveHopper::AddFind(uint8 Find, int32 Wear)
{
	FindWear.SetNumZeroed(Finds.Num()); // whoever filled Finds by hand said nothing about cracks
	Finds.Add(Find);
	FindWear.Add(static_cast<uint8>(FMath::Clamp(Wear, 0, ACaveOddity::MaxWear)));
}

void ACaveHopper::RemoveFind(int32 Index)
{
	FindWear.SetNumZeroed(Finds.Num());
	Finds.RemoveAt(Index);
	FindWear.RemoveAt(Index);
}

int32 ACaveHopper::FindsWorth() const
{
	const ADailyCave* Cave = GetCave();
	int32 Worth = 0;
	for (int32 i = 0; i < Finds.Num(); ++i)
	{
		FInventoryItemData Item;
		Worth += Cave && Cave->MakeFind(Finds[i], Item) ? ACaveOddity::WornValue(Item.BaseValue, GetFindWear(i)) : 0;
	}
	return Worth;
}

bool ACaveHopper::IsOpen() const
{
	const ADailyCave* Cave = GetCave();
	return Cave && Spot.Kind != EHopperPlace::Carried && !(Spot.Kind == EHopperPlace::OnCart && Cart->IsTipped()) && !(Spot.Kind == EHopperPlace::OnTuktuk && Spot.Tuktuk && !Spot.Tuktuk->IsOnWheels());
}

bool ACaveHopper::IsHitBy(const FVector& From, const FVector& To, double Slack) const
{
	// From the middle of the tub up to a little over its rim: what flies against the outside further down bounces off
	const FBox Opening(FVector(-72.0 - Slack, -46.0 - Slack, 45.0), FVector(72.0 + Slack, 46.0 + Slack, 105.0 + Slack));
	const FVector A = GetActorTransform().InverseTransformPosition(From), B = GetActorTransform().InverseTransformPosition(To);
	return Opening.IsInside(B) || FMath::LineBoxIntersection(Opening, A, B, B - A);
}

bool ACaveHopper::Fill(int32& InOutStone, uint8 Find, int32 Wear)
{
	if (Room() <= 0)
	{
		return false;
	}
	if (Find != 255)
	{
		AddFind(Find, Wear);
	}
	const int32 Taken = FMath::Min(InOutStone, Room());
	Stone += Taken;
	InOutStone -= Taken;
	ForceNetUpdate();
	return true;
}

void ACaveHopper::TakeCounted(int32 CountedStone)
{
	Stone = FMath::Max(0, Stone - CountedStone);
	Finds.Reset();
	FindWear.Reset();
	ForceNetUpdate();
}

void ACaveHopper::PutBack(int32 InStone, const TArray<uint8>& InFinds, const TArray<uint8>& InWear)
{
	const ADailyCave* Cave = GetCave();
	const int32 Kinds = Cave ? Cave->NumFinds() : 0;
	Stone = FMath::Max(0, InStone);
	Finds.Reset();
	FindWear.Reset();
	for (int32 i = 0; i < InFinds.Num(); ++i)
	{
		if (InFinds[i] < Kinds)
		{
			AddFind(InFinds[i], InWear.IsValidIndex(i) ? InWear[i] : 0);
		}
	}
	ForceNetUpdate();
}

bool ACaveHopper::TakePiece(ACH_Prisoner* Who, int32& InOutStone, uint8 Find, int32 Wear)
{
	if (!HasAuthority() || !Fill(InOutStone, Find, Wear))
	{
		return false;
	}
	Multicast_Rattle(GetActorLocation() + FVector(0.0, 0.0, 60.0), 0.8f);
	TellRider(Who, TEXT("Hazneye koydun."), ENotifySeverity::Success); // G-230: how full it is one sees on the heap
	return true;
}

void ACaveHopper::Spill(float Part, const FVector& Around)
{
	ADailyCave* Cave = GetCave();
	if (!Cave)
	{
		return;
	}
	auto Beside = [&Around]() { return Around + FVector(FMath::FRandRange(-50.f, 50.f), FMath::FRandRange(-50.f, 50.f), FMath::FRandRange(50.f, 80.f)); };
	const FVector Home = Around + FVector(0.0, 0.0, 40.0);
	const int32 Lost = FMath::CeilToInt(Stone * Part);
	Stone -= Lost;
	Cave->DropPieces(Beside(), FVector(0.0, 0.0, 170.0), Home, Lost, 255);
	for (int32 i = Finds.Num() - 1; i >= 0; --i)
	{
		if (FMath::FRand() < Part)
		{
			// G-156: it keeps its cracks and can get one more down there
			const FVector Toss(FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(-70.f, 70.f), FMath::FRandRange(140.f, 200.f));
			if (ACaveOddity* Piece = ACaveOddity::PopLoot(GetWorld(), 0, Finds[i], Beside(), Toss, Home))
			{
				Piece->SetWear(GetFindWear(i));
				Piece->NoteHandled();
			}
			RemoveFind(i);
		}
	}
	ForceNetUpdate();
}

// ---------------------------------------------------------------------------------------------------------------------

ACaveHopper::EUse ACaveHopper::UseFor(const ACH_Prisoner* Who, const FVector& HitWorld) const
{
	const ADailyCave* Cave = GetCave();
	const UCOMP_PrisonerStash* Stash = Who ? Who->GetStashComponent() : nullptr;
	if (!Cave || !Stash || !HandsAreFree(Who) || Spot.Kind == EHopperPlace::Carried || (Spot.Kind == EHopperPlace::OnTuktuk && Spot.Tuktuk && (!Spot.Tuktuk->IsOnWheels() || FMath::Abs(Spot.Tuktuk->GetSpeed()) > 60.f)))
	{
		return EUse::Nothing;
	}
	const bool bOnCart = Spot.Kind == EHopperPlace::OnCart;
	if (bOnCart && Cart->IsTipped())
	{
		return EUse::Nothing; // the cart has to stand first
	}
	const bool bGrip = FMath::Abs(GetActorTransform().InverseTransformPosition(HitWorld).X) > 68.0;
	if (bGrip && (!bOnCart || Cart->IsStill()))
	{
		return EUse::Lift;
	}
	if (Who->bIsCrouched && Finds.Num() > 0)
	{
		return EUse::Steal;
	}
	if (Room() > 0 && !Stash->HasInfiniteItems() && Cave->HasCaveLoot(Stash))
	{
		return EUse::FillIn;
	}
	if (!bOnCart)
	{
		return EUse::Lift;
	}
	return Cart->HasFreeSeat() ? EUse::Ride : EUse::Nothing;
}

bool ACaveHopper::WantsUseKey(const ACH_Prisoner* Who, const FVector& HitWorld) const
{
	const EUse Use = UseFor(Who, HitWorld);
	// G-293: whoever leans on the cart needs [E] for the brake first; with the brake set he can lift the box off
	return Use == EUse::FillIn || Use == EUse::Steal || (Use == EUse::Lift && (Spot.Kind != EHopperPlace::OnCart || Cart->IsBrakeSetByHand()));
}

ERYHandGesture ACaveHopper::GetHandGesture_Implementation(APawn* Who, const FHitResult& Hit) const
{
	if (Cart && Cart->IsTipped() && Spot.Kind == EHopperPlace::OnCart)
	{
		return ERYHandGesture::Pull;
	}
	switch (UseFor(Cast<ACH_Prisoner>(Who), Hit.ImpactPoint))
	{
	case EUse::Lift:   return ERYHandGesture::Pull;
	case EUse::FillIn: return ERYHandGesture::Give;
	case EUse::Steal:  return ERYHandGesture::Grab;
	default:           return ERYHandGesture::None;
	}
}

ERYUse ACaveHopper::GetUseKind_Implementation(APawn* Who, const FHitResult& Hit) const
{
	if (Cart && Cart->IsTipped() && Spot.Kind == EHopperPlace::OnCart)
	{
		return ERYUse::Hold; // the whole cart
	}
	switch (UseFor(Cast<ACH_Prisoner>(Who), Hit.ImpactPoint))
	{
	case EUse::Lift: return ERYUse::Take;
	case EUse::Ride: return ERYUse::Ride;
	default:         return ERYUse::Use;
	}
}

FText ACaveHopper::GetInteractPrompt_Implementation() const
{
	const ACH_Prisoner* Me = LocalPrisoner(this);
	if (!Me)
	{
		return FText::GetEmpty();
	}
	FVector Start, End;
	Me->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(HopperAim), false, Me);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) || Hit.GetActor() != this)
	{
		return FText::GetEmpty();
	}
	if (Cart && Cart->IsTipped() && Spot.Kind == EHopperPlace::OnCart)
	{
		return IInteractableInterface::Execute_GetInteractPrompt(Cart);
	}
	switch (UseFor(Me, Hit.ImpactPoint))
	{
	case EUse::Lift:   return RYUseKeys::Line(ERYUse::Take, Spot.Kind == EHopperPlace::OnCart ? TEXT("HAZNEYİ SÖK") : TEXT("HAZNEYİ KALDIR"));
	case EUse::FillIn: return RYUseKeys::Line(ERYUse::Use, TEXT("GANİMETİ HAZNEYE AT"));
	case EUse::Steal:  return RYUseKeys::Line(ERYUse::Use, TEXT("HAZNEDEN ÇAL"));
	case EUse::Ride:   return RYUseKeys::Line(ERYUse::Ride, TEXT("VAGONA BİN"));
	default:           return FText::GetEmpty();
	}
}

void ACaveHopper::Interact_Implementation(AController* Interactor)
{
	// Who: the pawn's own controller. How far: the server's own trace. How often: the cart's WasUsedNow.
	ACH_Prisoner* Who = Interactor ? Cast<ACH_Prisoner>(Interactor->GetPawn()) : nullptr;
	if (!HasAuthority() || !Who || !Cart)
	{
		return;
	}
	if (Cart->IsTipped() && Spot.Kind == EHopperPlace::OnCart)
	{
		IInteractableInterface::Execute_Interact(Cart, Interactor); // the whole cart has to be heaved up
		return;
	}
	FVector Start, End;
	Who->GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(HopperAim), false, Who);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) || Hit.GetActor() != this || Cart->WasUsedNow(Interactor))
	{
		return;
	}
	switch (UseFor(Who, Hit.ImpactPoint))
	{
	case EUse::FillIn:
		PourIn(Who);
		break;
	case EUse::Steal:
		StealFrom(Who);
		break;
	case EUse::Ride:
		Cart->Ride(Who);
		break;
	case EUse::Lift:
		if (Spot.Kind == EHopperPlace::OnCart && Cart->GetToilet())
		{
			TellRider(Who, TEXT("Haznede altın klozet duruyor, önce onu indir."), ENotifySeverity::Warning);
			return;
		}
		for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
		{
			if (Spot.Kind == EHopperPlace::OnCart && ABrakeCart::RiddenBy(*It) == Cart && It->GetSeatPose() != ERYSeatPose::Stand)
			{
				TellRider(Who, TEXT("Haznede biri oturuyor."), ENotifySeverity::Warning);
				return;
			}
		}
		if (Who->GetEquippedToolSlot() != 0)
		{
			Who->GetToolsComponent()->Server_EquipToolSlot(0); // both hands are needed
		}
		DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		Who->GetCarryComponent()->AttachCheckedActor(this);
		if (Who->GetCarriedActor() == this)
		{
			Spot = FCaveHopperPlace();
			Spot.Kind = EHopperPlace::Carried;
			Spot.Carrier = Who;
			Multicast_Rattle(GetActorLocation(), 0.5f);
		}
		ApplyPlace();
		ForceNetUpdate();
		break;
	default:
		break;
	}
}

void ACaveHopper::PourIn(ACH_Prisoner* Who)
{
	ADailyCave* Cave = GetCave();
	UCOMP_PrisonerStash* Stash = Who->GetStashComponent();
	const int32 Before = LoadNow();
	// What is worth most goes first
	for (int32 Row = Cave->NumFinds() - 1; Row >= 0; --Row)
	{
		FInventoryItemData Item;
		while (Room() > 0 && Cave->MakeFind(static_cast<uint8>(Row), Item) && Item.Category != EItemCategory::LegalQuota)
		{
			// G-156: asked before it is taken out: the cracks come along
			const int32 LastAt = Stash->SecretStash.FindLastByPredicate([&Item](const FInventoryItemData& It) { return It.ItemId == Item.ItemId; }); // TakeItem takes from the last one
			const FInventoryItemData* Have = LastAt != INDEX_NONE ? &Stash->SecretStash[LastAt] : nullptr;
			const int32 Wear = Have ? OddLocal::WearOf(*Have) : 0;
			if (Stash->TakeItem(true, Item.ItemId, 1) <= 0)
			{
				break;
			}
			AddFind(static_cast<uint8>(Row), Wear);
		}
	}
	Multicast_Rattle(GetActorLocation() + FVector(0.0, 0.0, 60.0), 0.8f);
	if (LoadNow() > Before)
	{
		TellRider(Who, TEXT("Hazneye atıldı."), ENotifySeverity::Success);
	}
	ForceNetUpdate();
}

void ACaveHopper::StealFrom(ACH_Prisoner* Who)
{
	const ADailyCave* Cave = GetCave();
	UCOMP_PrisonerStash* Stash = Who->GetStashComponent();
	FInventoryItemData Item;
	if (!Cave || !Stash || Finds.Num() == 0 || !Cave->MakeFind(Finds.Last(), Item))
	{
		return;
	}
	if (Item.Category == EItemCategory::LegalQuota)
	{
		RemoveFind(Finds.Num() - 1);
		Stash->AddLegalItem(Item);
	}
	else if (!Stash->HasRoomFor(Item))
	{
		TellRider(Who, TEXT("Cebinde yer yok."), ENotifySeverity::Warning); // G-156: else it would fall out of a full bag beside the cart
		return;
	}
	else
	{
		OddLocal::GiveWear(Item, GetFindWear(Finds.Num() - 1));
		RemoveFind(Finds.Num() - 1);
		Stash->AddContrabandItem(Item);
		URYGuardDirectorSubsystem::EvaluateContrabandPocket(GetWorld(), Who, Item); // G-156: tells him how it went, and a guard who saw it reacts
	}
	if (FMath::FRand() < 0.35f)
	{
		// Clumsy fingers: it can be heard
		Multicast_Rattle(GetActorLocation() + FVector(0.0, 0.0, 60.0), 0.6f);
	}
	ForceNetUpdate();
}

ATuktuk* ACaveHopper::TuktukAtHand() const
{
	const ACH_Prisoner* Who = Spot.Carrier;
	if (!Who)
	{
		return nullptr;
	}
	const FVector Front = Who->GetActorLocation() + Who->GetActorForwardVector() * 90.0;
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		// The point before him lies over the bed, or a step from it
		const FVector On = It->GetActorTransform().InverseTransformPosition(Front);
		const FVector2D Off(FMath::Max(FMath::Abs(On.X - (TuktukShape::BedFront + TuktukShape::BedBack) * 0.5) - (TuktukShape::BedFront - TuktukShape::BedBack) * 0.5, 0.0), FMath::Max(FMath::Abs(On.Y) - TuktukShape::HalfWide, 0.0));
		if (It->IsOnWheels() && FMath::Abs(It->GetSpeed()) < 20.f && Off.Size() < 55.0 && On.Z > -20.0 && On.Z < 260.0)
		{
			return *It;
		}
	}
	return nullptr;
}

ACaveHopper* ACaveHopper::OnBedOf(const ATuktuk* Tuktuk)
{
	const ADailyCave* Cave = Tuktuk ? ADailyCave::Get(Tuktuk->GetWorld()) : nullptr;
	ACaveHopper* Hopper = Cave ? Cave->GetHopper() : nullptr;
	return Hopper && Hopper->Spot.Kind == EHopperPlace::OnTuktuk && Hopper->Spot.Tuktuk == Tuktuk ? Hopper : nullptr;
}

bool ACaveHopper::PutOnTuktuk(ATuktuk* Tuktuk)
{
	if (!HasAuthority() || !Tuktuk || !Tuktuk->IsOnWheels() || Tuktuk->CountLoad() > 0 || OnBedOf(Tuktuk))
	{
		return false;
	}
	Release();
	Spot = FCaveHopperPlace();
	Spot.Kind = EHopperPlace::OnTuktuk;
	Spot.Tuktuk = Tuktuk;
	Spot.At = FVector((TuktukShape::BedFront + TuktukShape::BedBack) * 0.5, 0.0, TuktukShape::BedFloor + 1.0);
	ApplyPlace();
	Multicast_Rattle(GetActorLocation(), 0.8f);
	ForceNetUpdate();
	return true;
}

EHopperPlace ACaveHopper::NextPlace(ATuktuk** OutTuktuk) const
{
	const ADailyCave* Cave = GetCave();
	const ACH_Prisoner* Who = Spot.Carrier;
	if (!Cave || !Cart || !Who)
	{
		return EHopperPlace::OnFloor;
	}
	if (ATuktuk* Tuktuk = TuktukAtHand(); Tuktuk && Tuktuk->CountLoad() == 0) // G-265
	{
		if (OutTuktuk)
		{
			*OutTuktuk = Tuktuk;
		}
		return EHopperPlace::OnTuktuk;
	}
	const FVector Front = Who->GetActorLocation() + Who->GetActorForwardVector() * 90.0;
	if (!Cart->IsTipped() && Cart->IsStill() && FVector::Dist2D(Front, Cart->GetActorLocation()) < 150.0 && FMath::Abs(Front.Z - Cart->GetActorLocation().Z) < 170.0)
	{
		return EHopperPlace::OnCart;
	}
	return EHopperPlace::OnFloor;
}

FText ACaveHopper::CarryPrompt() const
{
	if (LoadNow() > 0 && ADailyCave::IsAtQuotaStand(Spot.Carrier))
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("HAZNEYİ KOTAYA BOŞALT"));
	}
	switch (NextPlace())
	{
	case EHopperPlace::OnTuktuk: return RYUseKeys::Line(ERYUse::Take, TEXT("HAZNEYİ TUKTUKA YÜKLE"));
	case EHopperPlace::OnCart:   return RYUseKeys::Line(ERYUse::Take, TEXT("HAZNEYİ VAGONA TAK"));
	default:                     return RYUseKeys::Line(ERYUse::Take, TuktukAtHand() ? TEXT("HAZNEYİ YERE BIRAK   (TUKTUKTA YÜK VAR)") : TEXT("HAZNEYİ YERE BIRAK"));
	}
}

void ACaveHopper::Release()
{
	ACH_Prisoner* Who = Spot.Carrier;
	Spot.Carrier = nullptr;
	if (Who && Who->GetCarriedActor() == this)
	{
		Who->GetCarryComponent()->Server_DropCarriedActor();
	}
	DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
	SetReplicateMovement(false);
}

void ACaveHopper::PutOnCart()
{
	Release();
	Spot = FCaveHopperPlace();
	ApplyPlace();
	ForceNetUpdate();
}

void ACaveHopper::UseWhileCarried(ACH_Prisoner* Carrier)
{
	if (!HasAuthority() || Spot.Kind != EHopperPlace::Carried || Spot.Carrier != Carrier || !Cart || Cart->WasUsedNow(Carrier->GetController()))
	{
		return;
	}
	if (LoadNow() > 0 && ADailyCave::IsAtQuotaStand(Carrier))
	{
		GetCave()->TipOut(this, Carrier, Carrier->GetActorLocation()); // G-265: it stays in his hands
		return;
	}
	ATuktuk* Tuktuk = nullptr;
	const EHopperPlace Next = NextPlace(&Tuktuk);
	if (Next == EHopperPlace::OnTuktuk)
	{
		if (PutOnTuktuk(Tuktuk))
		{
			TellRider(Carrier, TEXT("Hazne tuktukta. Kota yerine götür, orada boşalt."), ENotifySeverity::Success);
		}
		return;
	}
	if (Next == EHopperPlace::OnFloor)
	{
		if (!PutOnFloor(false))
		{
			TellRider(Carrier, TEXT("Hazne buraya sığmıyor, biraz açıl."), ENotifySeverity::Warning);
		}
		return;
	}
	Release();
	Spot = FCaveHopperPlace();
	Spot.Kind = Next;
	ApplyPlace();
	Multicast_Rattle(GetActorLocation(), 0.8f);
	ForceNetUpdate();
}

void ACaveHopper::DropFrom(ACH_Prisoner* Carrier)
{
	// Who, how far, how often: UCOMP_PrisonerCarry::Server_DropHeld; only the box in his own hands
	if (HasAuthority() && Spot.Kind == EHopperPlace::Carried && Spot.Carrier == Carrier && !PutOnFloor(false))
	{
		TellRider(Carrier, TEXT("Hazne buraya sığmıyor, biraz açıl."), ENotifySeverity::Warning);
	}
}

bool ACaveHopper::PutOnFloor(bool bMust)
{
	ADailyCave* Cave = GetCave();
	const ACH_Prisoner* Who = Spot.Carrier;
	const FVector From = Who ? Who->GetActorLocation() : GetActorLocation() + FVector(0.0, 0.0, 60.0);
	const float Look = static_cast<float>(Who ? Who->GetActorRotation().Yaw : GetActorRotation().Yaw);
	FCollisionQueryParams Params(SCENE_QUERY_STAT(HopperDown), false, this);
	if (Who)
	{
		Params.AddIgnoredActor(Who);
	}

	// Before him, or around him when he has to let go: on a floor, in no wall and on nobody
	FVector At = From;
	float Yaw = Look;
	const UPrimitiveComponent* Ground = nullptr;
	for (const float Turn : { 0.f, 40.f, -40.f, 90.f, -90.f, 180.f })
	{
		for (const double Far : { 135.0, 118.0 })
		{
			const FRotator Rot(0.f, Look + Turn, 0.f);
			const FVector Over = From + Rot.Vector() * Far;
			FHitResult Down;
			if (!Ground && !GetWorld()->LineTraceTestByChannel(From, Over, ECC_WorldStatic, Params)
				&& GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, 260.0), ECC_WorldStatic, Params) && Down.ImpactNormal.Z > 0.7
				&& !GetWorld()->OverlapBlockingTestByChannel(Down.ImpactPoint + FVector(0.0, 0.0, 48.0), Rot.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(FVector(76.0, 50.0, 26.0)), Params))
			{
				At = Down.ImpactPoint;
				Yaw = static_cast<float>(Rot.Yaw);
				Ground = Down.GetComponent();
			}
		}
	}
	if (!Ground && !bMust)
	{
		return false;
	}
	FHitResult Deep;
	if (!Ground && GetWorld()->LineTraceSingleByChannel(Deep, From, From - FVector(0.0, 0.0, 2500.0), ECC_WorldStatic, Params))
	{
		At = Deep.ImpactPoint;
		Ground = Deep.GetComponent();
	}
	if (!Ground)
	{
		PutOnCart();
		return true;
	}
	Release();
	Spot = FCaveHopperPlace();
	const bool bCage = Cave && Ground == Cave->GetCage();
	Spot.Kind = bCage ? EHopperPlace::OnCageFloor : EHopperPlace::OnFloor;
	const FTransform Frame = bCage ? Cave->GetCage()->GetComponentTransform() : (Cave ? Cave->GetActorTransform() : FTransform::Identity);
	Spot.At = Frame.InverseTransformPosition(At);
	Spot.Yaw = Yaw - static_cast<float>(Frame.Rotator().Yaw);
	ApplyPlace();
	Multicast_Rattle(At, 0.7f);
	ForceNetUpdate();
	return true;
}

void ACaveHopper::ApplyPlace()
{
	const ADailyCave* Cave = GetCave();
	if (!Cave || !Cart)
	{
		return;
	}
	USceneComponent* Parent = nullptr;
	FTransform At;
	switch (Spot.Kind)
	{
	case EHopperPlace::OnCart:
		Parent = Cart->GetChassis();
		At = FTransform(FVector(0.0, 0.0, ABrakeCart::HopperZ));
		break;
	case EHopperPlace::Carried:
		// Before the belly, whatever way he looks up or down
		Parent = Spot.Carrier ? Spot.Carrier->GetRootComponent() : nullptr;
		At = FTransform(FVector(136.0, 0.0, -52.0));
		if (!Parent)
		{
			return;
		}
		break;
	case EHopperPlace::OnCageFloor:
		Parent = Cave->GetCage();
		At = FTransform(FRotator(0.f, Spot.Yaw, 0.f), Spot.At);
		break;
	case EHopperPlace::OnTuktuk:
		Parent = Spot.Tuktuk ? Spot.Tuktuk->GetBed() : nullptr;
		if (!Parent)
		{
			return;
		}
		At = FTransform(FRotator(0.f, Spot.Yaw, 0.f), Spot.At);
		break;
	default:
		At = FTransform(FRotator(0.f, Spot.Yaw, 0.f), Spot.At) * Cave->GetActorTransform();
		break;
	}
	const ECollisionEnabled::Type Solid = Spot.Kind == EHopperPlace::Carried ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics;
	if (Tub->GetCollisionEnabled() != Solid)
	{
		Tub->SetCollisionEnabled(Solid);
	}
	if (Tub->GetAttachParent() != Parent)
	{
		if (Tub->GetAttachParent())
		{
			DetachFromActor(FDetachmentTransformRules::KeepWorldTransform);
		}
		if (Parent)
		{
			AttachToComponent(Parent, FAttachmentTransformRules::KeepWorldTransform);
		}
	}
	if (!Tub->GetRelativeTransform().Equals(At, 0.05))
	{
		Tub->SetRelativeTransform(At);
	}
}

void ACaveHopper::Debug_Put(EHopperPlace Kind, const FVector& At, int32 InStone, int32 InFinds, int32 NumKinds)
{
	Spot = FCaveHopperPlace();
	Spot.Kind = Kind;
	Spot.At = At;
	Spot.Yaw = 35.f;
	Stone = InStone;
	Finds.Reset();
	FindWear.Reset();
	for (int32 i = 0; i < InFinds; ++i)
	{
		Finds.Add(static_cast<uint8>(i % FMath::Max(1, NumKinds)));
	}
	ApplyPlace();
	ShowLoad(0.f);
}

void ACaveHopper::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (HasAuthority() && Spot.Kind == EHopperPlace::Carried)
	{
		// Out of his hands: fainted, tased, gone, or let go by another rule
		const ACH_Prisoner* Who = Spot.Carrier;
		if (!IsValid(Who) || Who->GetCarriedActor() != this || Who->IsTased() || Who->IsSeated())
		{
			PutOnFloor(true);
		}
	}
	if (HasAuthority() && Spot.Kind == EHopperPlace::OnTuktuk && !IsValid(Spot.Tuktuk))
	{
		PutOnCart(); // the tuktuk is gone
	}
	ApplyPlace();
	if (Spot.Kind == EHopperPlace::Carried && IsValid(Spot.Carrier))
	{
		Spot.Carrier->GetCarryComponent()->HoldMeshInBodyHands(Tub); // G-61
	}
	ShowLoad(DeltaSeconds);
}

void ACaveHopper::ShowLoad(float DeltaSeconds)
{
	const ADailyCave* Cave = GetCave();
	const float Wanted = FillPart();
	const bool bSame = FMath::IsNearlyEqual(ShownFill, Wanted, 0.004f) && ShownFinds == Finds.Num();
	if (!Cave || (bSame && ShownFill == Wanted))
	{
		return;
	}
	ShownFill = bSame ? Wanted : (DeltaSeconds > 0.f ? FMath::FInterpTo(ShownFill, Wanted, DeltaSeconds, 5.f) : Wanted);
	ShownFinds = Finds.Num();
	const bool bAny = ShownFill > 0.01f;
	const float Low = -34.f * (1.f - ShownFill);
	const float Wide = FMath::Lerp(0.86f, 1.f, ShownFill);
	Heap->SetVisibility(bAny);
	Heap->SetRelativeLocation(FVector(0.f, 0.f, Low));
	Heap->SetRelativeScale3D(FVector(Wide, Wide, 1.f));
	NuggetLooks.SetNum(MaxNuggets);
	for (int32 i = 0; i < MaxNuggets; ++i)
	{
		const bool bThere = bAny && i < Finds.Num();
		Nuggets[i]->SetVisibility(bThere);
		if (!bThere)
		{
			continue;
		}
		// Spread over the heap like the seeds of a sunflower; the latest ones are seen when there are more
		const int32 Find = Finds[Finds.Num() - 1 - i];
		const float Turn = 2.39996f * i + 0.7f;
		const float Out = FMath::Sqrt((i + 0.6f) / MaxNuggets);
		const FVector2D At(FMath::Cos(Turn) * Out * 56.f, FMath::Sin(Turn) * Out * 34.f);
		Nuggets[i]->SetRelativeLocationAndRotation(FVector(At * Wide, Low + 79.f - 19.f * Out * Out), FRotator((37 * i) % 40 - 20, 71.f * i, (23 * i) % 40 - 20));
		Nuggets[i]->SetRelativeScale3D(FVector(1.25f)); // seen from beside the cart
		// G-76: every ore has its own model
		UStaticMesh* Ore = Cave->GetFindMesh(static_cast<uint8>(Find));
		if (!NuggetLooks[i] || (Ore && Nuggets[i]->GetStaticMesh() != Ore))
		{
			Nuggets[i]->EmptyOverrideMaterials();
			Nuggets[i]->SetStaticMesh(Ore ? Ore : Nuggets[i]->GetStaticMesh().Get());
			NuggetLooks[i] = Nuggets[i]->CreateDynamicMaterialInstance(0);
		}
		if (NuggetLooks[i])
		{
			const float Left = 1.f - 0.15f * GetFindWear(Finds.Num() - 1 - i); // G-156: a cracked one shines less
			FLinearColor Color = Cave->GetFindColor(static_cast<uint8>(Find));
			Color = FLinearColor(Color.R * Left, Color.G * Left, Color.B * Left, Color.A);
			NuggetLooks[i]->SetVectorParameterValue(TEXT("Color"), Color);
		}
	}
}

void ACaveHopper::Multicast_Rattle_Implementation(FVector_NetQuantize Loc, float Strength)
{
	if (URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Loc, 0.5f * Strength, 1.25f);
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Rustle, Loc, 0.8f * Strength, 0.7f);
		URYTactileFX::Puff(this, Loc, FVector::UpVector, FLinearColor(0.36f, 0.31f, 0.26f), 0.7f * Strength);
	}
}
