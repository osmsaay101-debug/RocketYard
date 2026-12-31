#include "Player/COMP_PrisonerInteraction.h"

#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Core/InteractableInterface.h"
#include "Core/PC_PrisonerController.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Core/RYUseKeys.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketSiteBase.h"
#include "Tactile/RYTactileComponent.h"
#include "Engine/World.h"
#include "Animation/AnimInstance.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/SkeletalMeshComponent.h"
#include "Player/RYImpactCameraShake.h"
#include "Props/GymWeight.h"
#include "Props/SportsBall.h"
#include "Sports/COMP_Sports.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/FarmCropPlot.h"
#include "WorkStations/SeaShark.h"
#include "WorkStations/Tuktuk.h"
#include "Activities/ClubRing.h"
#include "WorkStations/RollingLog.h"
#include "Activities/ClubStage.h"
#include "Activities/ShipSeats.h"
#include "Activities/DormCanteen.h"
#include "Activities/DormFixture.h"
#include "Activities/GymBag.h"
#include "Activities/GymStation.h"
#include "Activities/Instrument.h"
#include "Activities/SeatedGameTable.h"
#include "Activities/ArmWrestleTable.h"
#include "TimerManager.h"
#include "Misc/PackageName.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	/** A clip that may not be there yet: no warning, just null */
	UAnimSequence* FindReachClip(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_%s"), Name);
		return FPackageName::DoesPackageExist(Path) ? LoadObject<UAnimSequence>(nullptr, *FString::Printf(TEXT("%s.Anim_Prisoner_V3_%s"), *Path, Name)) : nullptr;
	}
}

UCOMP_PrisonerInteraction::UCOMP_PrisonerInteraction()
{
	SetIsReplicatedByDefault(true);
	static ConstructorHelpers::FObjectFinder<UAnimSequence> ShoveFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Shove.Anim_Prisoner_V3_Shove"));
	if (ShoveFinder.Succeeded()) { ShoveAnim = ShoveFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> KickFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Kick.Anim_Prisoner_V3_Kick"));
	if (KickFinder.Succeeded()) { KickAnim = KickFinder.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> ThrowFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_BallThrow.Anim_Prisoner_V3_BallThrow"));
	if (ThrowFinder.Succeeded()) { BallThrowAnim = ThrowFinder.Object; }
	static UAnimSequence* const ReachClips[] = { FindReachClip(TEXT("Reach")), FindReachClip(TEXT("PickUp")), FindReachClip(TEXT("Press")),
		FindReachClip(TEXT("Pull")), FindReachClip(TEXT("Give")) };
	ReachAnim = ReachClips[0];
	PickUpAnim = ReachClips[1];
	PressAnim = ReachClips[2];
	PullAnim = ReachClips[3];
	GiveAnim = ReachClips[4];
	static UAnimSequence* const GymClips[] = { FindReachClip(TEXT("Gym_PunchR")), FindReachClip(TEXT("Gym_PunchL")), FindReachClip(TEXT("Gym_Curl")) }; // G-124
	PunchRightAnim = GymClips[0];
	PunchLeftAnim = GymClips[1];
	CurlAnim = GymClips[2];
}

namespace
{
	/** A game at which one sits: the key that sat him down gets him up again */
	bool SitsAtGame(const AActor* Station)
	{
		return Station && (Station->IsA<ASeatedGameTable>() || Station->IsA<AArmWrestleTable>());
	}
}

ACH_Prisoner* UCOMP_PrisonerInteraction::Prisoner() const
{
	return static_cast<ACH_Prisoner*>(GetOwner());
}

void UCOMP_PrisonerInteraction::HandleInteract()
{
	if (Prisoner()->IsAdminSpectating() || Prisoner()->bIsTased)
	{
		return;
	}
	if (APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Prisoner()->GetController()); PC && PC->ConfirmFindChoice())
	{
		return; // G-174: the answer about a find comes before the world behind it
	}
	if (Prisoner()->GetHeldFloppingFish() != nullptr)
	{
		return; // both hands hold it; G-177: it is slapped with the left button only (UCOMP_PrisonerTools::HandlePrimaryUse)
	}
	if (ARYInstrument::InArms(Prisoner()))
	{
		if (ERYUse Use; !IsWindowOpen() && FindUse(Use) && Use == ERYUse::Use)
		{
			Server_TryInteract(false); // G-358: a door, a switch: the bağlama stays in his arms
		}
		return;
	}
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->GetActiveStation())
	{
		if (!Tactile->LocalUseKey(true) && !SitsAtGame(Tactile->GetActiveStation())) // G-205; G-293: from a stool he gets up with [F]
		{
			Tactile->LocalRequestEnd(); // G-15: [E] while working steps back from the station
		}
		return;
	}
	if (ABrakeCart::RiddenBy(Prisoner()) || ABrakeCart::BrakeInHands(Prisoner()))
	{
		Server_CartKey(true); // G-174: whoever leans on the cart has its brake in his hands too
		return;
	}
	if (ATuktuk::RiddenBy(Prisoner()))
	{
		Server_TuktukKey(); // G-79
		return;
	}
	if (ARollingLog::RiddenBy(Prisoner()))
	{
		return; // G-361: his hands keep the balance
	}
	if (ADormFixture::PaperLookedAtFromSeat(Prisoner()))
	{
		Server_UseSeatPaper(); // G-56
		return;
	}
	if (ARocketChair::ButtonFromSeat(Prisoner()))
	{
		Server_UseRocketButton(); // G-53
		return;
	}
	if (AClubStage::HandleUseKey(Prisoner()))
	{
		return; // G-100: money for the stage, a drink
	}
	if (ADormCanteen::HandleUseKey(Prisoner()))
	{
		return; // G-115: buys what he points at
	}
	ERYUse Use;
	if (Prisoner()->GetSports()->TrySteal()) // G-179
	{
		return;
	}
	if (!FindUse(Use) && Prisoner()->GetSports()->TryHandPass()) // G-188
	{
		return;
	}
	if (!FindUse(Use) && CanPlayBall() && !IsWindowOpen() && (GetHeldBall() || (!Prisoner()->GetCarriedActor() && FindBallForKey())))
	{
		Server_TakeBall(); // G-95
		return;
	}
	// G-159: a cob is taken hold of, the mouse then pulls it off
	if (ACornStalkHarvestActor* Cob = Use == ERYUse::Use ? ACornStalkHarvestActor::BeforeHim(Prisoner()) : nullptr)
	{
		if (IsWindowOpen())
		{
			return; // the mouse belongs to the window
		}
		HandleInteractRelease();
		bCobKeyDown = true;
		PulledCob = Cob;
		Cob->LocalGrip(Prisoner());
	}
	else if (!RYUseKeys::IsHoldKey(Use))
	{
		ReachLocally();
	}
	Server_TryInteract(false);
}

bool UCOMP_PrisonerInteraction::FindUse(ERYUse& OutUse) const
{
	OutUse = ERYUse::Use;
	ACH_Prisoner* P = Prisoner();
	if (Cast<ACaveHopper>(P->GetCarriedActor()))
	{
		OutUse = ERYUse::Take;
		return true;
	}
	if (ARocketChair::CarriedBy(P) || ARocketCargo::CarriedBy(P))
	{
		OutUse = ERYUse::Take;
		return true;
	}
	if (ACaveOddity::FindHandsUse(P, OutUse))
	{
		return true;
	}
	if (ABrakeCart::RiddenBy(P) || ATuktuk::RiddenBy(P) || ARollingLog::RiddenBy(P) || ARocketChair::SatOn(P) || ADormFixture::SatOn(P) || AClubStage::SatOn(P) || AGymStation::SatOn(P) || AShipSeats::SatOn(P))
	{
		OutUse = ERYUse::Ride;
		return true;
	}
	if (AShipSeats::LooksThrough(P))
	{
		return true; // G-330: [E] takes the eye off the binoculars again
	}
	FVector Start, End;
	GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(FindUse), false, P);
	if (!GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) || !Hit.GetActor() || !Hit.GetActor()->Implements<UInteractableInterface>())
	{
		return false;
	}
	OutUse = IInteractableInterface::Execute_GetUseKind(Hit.GetActor(), P, Hit);
	return true;
}

void UCOMP_PrisonerInteraction::ReachLocally()
{
	const ACH_Prisoner* P = Prisoner();
	if (!P->FirstPersonHands || !P->FirstPersonHands->IsVisible() || P->IsSeated() || P->GetCarriedActor())
	{
		return;
	}
	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	GetInteractionTrace(Start, End);
	FHitResult Hit;
	const FCollisionQueryParams Params(SCENE_QUERY_STAT(HandReach), false, P);
	if (GetWorld()->LineTraceSingleByChannel(Hit, Start, End, ECC_Visibility, Params) && Hit.GetActor() && Hit.GetActor()->Implements<UInteractableInterface>())
	{
		P->FirstPersonHands->PlayGesture(IInteractableInterface::Execute_GetHandGesture(Hit.GetActor(), Prisoner(), Hit), Hit.ImpactPoint);
	}
}

void UCOMP_PrisonerInteraction::HandleInteractRelease()
{
	if (URYTactileComponent* Tactile = Prisoner()->GetTactileComponent(); Tactile && Tactile->LocalUseKey(false))
	{
		return; // G-205
	}
	if (ABrakeCart::RiddenBy(Prisoner()))
	{
		Server_CartKey(false);
	}
	bCobKeyDown = false;
	if (ACornStalkHarvestActor* Cob = PulledCob.Get(); Cob && !Cob->LocalLetGo() && Cob->GetPuller() == Prisoner())
	{
		Server_CornLetGo(); // G-159: only the server thinks he holds it
	}
}

void UCOMP_PrisonerInteraction::CobGripped(ACornStalkHarvestActor* Cob)
{
	if (!bCobKeyDown)
	{
		Server_CornLetGo(); // he has let go in the meantime
		return;
	}
	if (ACornStalkHarvestActor* Foreseen = PulledCob.Get(); Foreseen && Foreseen != Cob)
	{
		Foreseen->LocalForget();
	}
	PulledCob = Cob;
	Cob->LocalGrip(Prisoner());
}

void UCOMP_PrisonerInteraction::Server_CornPull_Implementation(uint8 HowFar)
{
	// Who and where: only the stalk the server itself put his hand on, and it measures his distance every frame (TickPull). How often: a
	// call only raises one number; what the others see of it goes out on the stalk's own clock.
	if (ACornStalkHarvestActor* Cob = PulledCob.Get())
	{
		Cob->ServerPull(Prisoner(), HowFar);
	}
}

void UCOMP_PrisonerInteraction::Server_CornLetGo_Implementation()
{
	// Who and where: as above. How often: letting go ends it, a second call finds nothing
	if (ACornStalkHarvestActor* Cob = PulledCob.Get())
	{
		Cob->ServerLetGo(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_CartKey_Implementation(bool bDown)
{
	// Who and where: the cart asks for its own rider; G-174: or for somebody it sees leaning on it. How often: the cart's own clock.
	if (ABrakeCart* Cart = ABrakeCart::RiddenBy(Prisoner()))
	{
		Cart->SeatKey(Prisoner(), bDown);
	}
	else if (bDown)
	{
		ABrakeCart::PushKey(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_LeaveCart_Implementation()
{
	if (ABrakeCart* Cart = ABrakeCart::RiddenBy(Prisoner()))
	{
		Cart->GetOff(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_TuktukWish_Implementation(uint8 Id, float Gas, float Turn)
{
	// Who, where and how often: ATuktuk::ServerWish - only its driver, a limited number of wishes a second
	if (ATuktuk* Tuktuk = ATuktuk::RiddenBy(Prisoner()))
	{
		Tuktuk->ServerWish(Prisoner(), Id, Gas, Turn);
	}
}

void UCOMP_PrisonerInteraction::Server_SeatLook_Implementation(uint16 Pitch, uint16 Yaw)
{
	// Who: his own body, only while it sits. How far: it moves nothing, everything he uses from there is measured by the server as before.
	// How often: a call only sets two angles, the last one counts.
	Prisoner()->SetSeatLook(FRotator(FRotator::DecompressAxisFromShort(Pitch), FRotator::DecompressAxisFromShort(Yaw), 0.f));
}

void UCOMP_PrisonerInteraction::Server_TuktukKey_Implementation()
{
	// Who and where: only his own seat. How often: the tuktuk's own clock
	if (ATuktuk* Tuktuk = ATuktuk::RiddenBy(Prisoner()))
	{
		Tuktuk->SeatKey(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_TuktukGate_Implementation()
{
	// Who, how far and how often: ATuktuk::UseGate - its own trace from his eyes and its own clock
	if (ATuktuk* Tuktuk = ATuktuk::GateInFront(Prisoner()))
	{
		Tuktuk->UseGate(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_MountLog_Implementation()
{
	// Who and how far: ARollingLog::ToMount - free hands, the server's own trace from his eyes. How often: the log's own clock
	if (ARollingLog* Log = ARollingLog::ToMount(Prisoner()))
	{
		Log->Mount(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_LeaveLog_Implementation()
{
	// Who, where and how often: LeaveKey
	if (ARollingLog* Log = ARollingLog::RiddenBy(Prisoner()))
	{
		Log->LeaveKey(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_LogWish_Implementation(float Walk, float Side)
{
	// Who, where and how often: ARollingLog::ServerWish - only somebody on it, a limited number of wishes a second
	if (ARollingLog* Log = ARollingLog::RiddenBy(Prisoner()))
	{
		Log->ServerWish(Prisoner(), Walk, Side);
	}
}

void UCOMP_PrisonerInteraction::Server_LeaveTuktuk_Implementation()
{
	// Who, where and how often: LeaveKey
	if (ATuktuk* Tuktuk = ATuktuk::RiddenBy(Prisoner()))
	{
		Tuktuk->LeaveKey(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_LeaveDormSeat_Implementation()
{
	// Who and where: only his own seat. How often: standing up ends the seat, a second call finds none.
	if (ADormFixture* Fixture = ADormFixture::SatOn(Prisoner()); Fixture && !Prisoner()->bIsTased)
	{
		Fixture->StandUp(Prisoner());
	}
	else if (const ARocketChair* Chair = ARocketChair::SatOn(Prisoner()); Chair && Chair->GetSite() && !Prisoner()->bIsTased)
	{
		Chair->GetSite()->LeaveRocketSeat(Cast<APC_PrisonerController>(Prisoner()->GetController())); // G-53
	}
	else if (AClubStage* Club = AClubStage::SatOn(Prisoner()); Club && !Prisoner()->bIsTased)
	{
		Club->StandUp(Prisoner()); // G-100
	}
	else if (AGymStation* Gym = AGymStation::SatOn(Prisoner()); Gym && !Prisoner()->bIsTased)
	{
		Gym->StandUp(Prisoner()); // G-124
	}
	else if (AShipSeats* Seats = AShipSeats::SatOn(Prisoner()); Seats && !Prisoner()->bIsTased)
	{
		Seats->StandUp(Prisoner()); // G-330
	}
}

// G-100. Who, how far and how often are answered in AClubStage: it is always the owner of this component, the server measures the
// distance from the eyes it has for him, and one clock per prisoner holds back fast calls.
void UCOMP_PrisonerInteraction::Server_ClubToss_Implementation()
{
	if (AClubStage* Club = AClubStage::Get(this))
	{
		Club->ServerToss(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_ClubBuy_Implementation(uint8 Kind)
{
	if (AClubStage* Club = AClubStage::Get(this))
	{
		Club->ServerBuy(Prisoner(), Kind);
	}
}

void UCOMP_PrisonerInteraction::Server_ClubSip_Implementation(bool bPutDown)
{
	if (AClubStage* Club = AClubStage::Get(this))
	{
		bPutDown ? Club->ServerPutDown(Prisoner()) : Club->ServerSip(Prisoner());
	}
}

// G-115. Who, how far and how often: ADormCanteen::ServerBuy and ServerUse
void UCOMP_PrisonerInteraction::Server_CanteenBuy_Implementation(uint8 Product)
{
	if (ADormCanteen* Canteen = ADormCanteen::Get(this))
	{
		Canteen->ServerBuy(Prisoner(), Product);
	}
}

void UCOMP_PrisonerInteraction::Server_CanteenUse_Implementation()
{
	if (ADormCanteen* Canteen = ADormCanteen::Get(this))
	{
		Canteen->ServerUse(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_UseSeatPaper_Implementation()
{
	// Who, how far, how often: ADormFixture::UsePaperFromSeat - his own toilet, the roll beside it, the toilet's own clock
	ADormFixture::UsePaperFromSeat(Prisoner());
}

void UCOMP_PrisonerInteraction::HandleHoldKey()
{
	if (Prisoner()->IsAdminSpectating() || Prisoner()->bIsTased)
	{
		return;
	}
	if (ABrakeCart::RiddenBy(Prisoner()))
	{
		Server_LeaveCart();
		return;
	}
	if (ATuktuk::RiddenBy(Prisoner()))
	{
		Server_LeaveTuktuk();
		return;
	}
	if (ARollingLog::RiddenBy(Prisoner()))
	{
		Server_LeaveLog();
		return;
	}
	URYTactileComponent* Tactile = Prisoner()->GetTactileComponent();
	if (!(Tactile && Tactile->GetActiveStation()) && !IsWindowOpen() && ARollingLog::ToMount(Prisoner()))
	{
		Server_MountLog(); // G-361: [E] takes wood from it
		return;
	}
	if (Tactile && SitsAtGame(Tactile->GetActiveStation()))
	{
		Tactile->LocalRequestEnd(); // G-08: the key that sat him down gets him up again
		return;
	}
	if (!(Tactile && Tactile->GetActiveStation()) && ACaveOddity::CarriedBy(Prisoner()) && ATuktuk::GateInFront(Prisoner()))
	{
		Server_TuktukGate(); // G-102
		return;
	}
	if (!(Tactile && Tactile->GetActiveStation()) && !IsWindowOpen() && ACaveOddity::SeatInReach(Prisoner()))
	{
		Server_UseOddity(0.f); // G-293: the golden toilet; [E] lifts it
		return;
	}
	ERYUse Use;
	if (!(Tactile && Tactile->GetActiveStation()) && !Prisoner()->GetHeldFloppingFish() && FindUse(Use) && RYUseKeys::IsHoldKey(Use))
	{
		ReachLocally();
		Server_TryInteract(true);
		return;
	}
	if (Prisoner()->FirstPersonHands && !Prisoner()->IsSeated())
	{
		FVector Start, End;
		GetInteractionTrace(Start, End);
		Prisoner()->FirstPersonHands->PlayGesture(ERYHandGesture::Push, End); // G-55
	}
	Server_MeleeShove();
}

void UCOMP_PrisonerInteraction::Multicast_PlayShoveAnim_Implementation()
{
	Prisoner()->PlayOneShot(ShoveAnim);
}

void UCOMP_PrisonerInteraction::GetInteractionTrace(FVector& OutStart, FVector& OutEnd) const
{
	OutStart = Prisoner()->FirstPersonCamera ? Prisoner()->FirstPersonCamera->GetComponentLocation() : Prisoner()->GetPawnViewLocation();
	const FVector AimDir = Prisoner()->Controller ? Prisoner()->GetControlRotation().Vector() : Prisoner()->GetBaseAimRotation().Vector();
	OutEnd = OutStart + (AimDir * InteractRange);
}

// ---------------------------------------------------------------------------------------------------------------------
// G-31: balls

ASportsBall* UCOMP_PrisonerInteraction::GetHeldBall() const
{
	return Cast<ASportsBall>(Prisoner()->GetCarriedActor());
}

bool UCOMP_PrisonerInteraction::CanPlayBall() const
{
	const ACH_Prisoner* P = Prisoner();
	const URYTactileComponent* Tactile = P->GetTactileComponent();
	return !P->bIsTased && !P->bGettingUp && !P->IsSeated() && !P->IsAdminSpectating() && !P->GetHeldFloppingFish()
		&& !(Tactile && Tactile->GetActiveStation());
}

bool UCOMP_PrisonerInteraction::IsWindowOpen() const
{
	const APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController());
	return PC && PC->bShowMouseCursor;
}

ASportsBall* UCOMP_PrisonerInteraction::FindBallForKey() const
{
	return ASportsBall::FindInReach(Prisoner(), GetOwner()->HasAuthority() ? 0.f : 35.f);
}

bool UCOMP_PrisonerInteraction::MayKick(const ASportsBall* Ball) const
{
	const ACH_Prisoner* P = Prisoner();
	if (!Ball || Ball->BallType != ESportsBallType::Football || P->GetEquippedToolSlot() != 0 || P->GetCarriedActor())
	{
		return false;
	}
	const FVector To = (Ball->GetActorLocation() - P->GetActorLocation()).GetSafeNormal2D();
	return (FRotator(0.f, P->GetControlRotation().Yaw, 0.f).Vector() | To) > 0.5; // before him, not at his heels
}

void UCOMP_PrisonerInteraction::HandleUntieKey()
{
	if (CanPlayBall() && !IsWindowOpen() && ARocketChair::UntiableBy(Prisoner()))
	{
		Server_UntieChair();
	}
}

void UCOMP_PrisonerInteraction::HandleBallPress()
{
	BallChargeStart = KickChargeStart = -1.0;
	if (!CanPlayBall() || IsWindowOpen())
	{
		return;
	}
	if (GetHeldBall())
	{
		if (!Prisoner()->GetSports()->TryFlight()) // G-179: near the ring, on the run
		{
			BallChargeStart = GetWorld()->GetTimeSeconds();
		}
	}
	else if (const ASportsBall* Ball = FindBallForKey(); MayKick(Ball) && Prisoner()->GetSports()->MayPlay(Ball, false))
	{
		UCOMP_Stamina* Energy = Prisoner()->GetStaminaComponent();
		if (Energy && !Energy->CanKick())
		{
			return;
		}
		KickChargeStart = GetWorld()->GetTimeSeconds();
	}
}

void UCOMP_PrisonerInteraction::HandleBallRelease()
{
	// Opening a window lets go of every key: that is no throw
	if (BallChargeStart >= 0.0 && GetHeldBall() && CanPlayBall() && !IsWindowOpen())
	{
		Server_ThrowBall(GetBallCharge());
		if (Prisoner()->FirstPersonHands)
		{
			Prisoner()->FirstPersonHands->PlayGesture(ERYHandGesture::Throw, FVector::ZeroVector); // G-55: both hands follow the ball
		}
	}
	BallChargeStart = -1.0;

	// G-179: the kick comes when he lets go, the harder the longer he held; the ball may have rolled away meanwhile
	if (KickChargeStart >= 0.0 && CanPlayBall() && !IsWindowOpen() && MayKick(FindBallForKey()))
	{
		const float Charge = GetBallCharge();
		if (UCOMP_Stamina* Energy = Prisoner()->GetStaminaComponent(); Energy && !Prisoner()->HasAuthority())
		{
			Energy->TryConsumeKick(); // foreseen as with a tool swing; the server takes it when the foot meets the ball
		}
		Server_KickBall(Charge);
	}
	KickChargeStart = -1.0;
}

float UCOMP_PrisonerInteraction::GetBallCharge() const
{
	if (KickChargeStart >= 0.0 && !GetHeldBall())
	{
		return FMath::Clamp((static_cast<float>(GetWorld()->GetTimeSeconds() - KickChargeStart) - KickTapTime) / FMath::Max(0.1f, KickChargeTime), 0.f, 1.f);
	}
	if (BallChargeStart < 0.0 || !GetHeldBall())
	{
		return 0.f;
	}
	// G-193: once full it stays full
	return FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - BallChargeStart) / FMath::Max(0.1f, BallChargeTime), 0.f, 1.f);
}

FText UCOMP_PrisonerInteraction::GetBallPrompt() const
{
	if (!CanPlayBall())
	{
		return FText::GetEmpty();
	}
	if (const FText Sport = Prisoner()->GetSports()->GetPrompt(); !Sport.IsEmpty() && BallChargeStart < 0.0)
	{
		return Sport; // G-179: a lay-up, a dunk, the ball of the other one
	}
	if (const ASportsBall* Held = GetHeldBall()) // G-188
	{
		if (BallChargeStart >= 0.0)
		{
			return FText::FromString(TEXT("[SOL TIK] Bırak ve At"));
		}
		const FString Mate = Prisoner()->GetSports()->GetChosenName();
		FString Line = Held->BallType == ESportsBallType::Basketball ? TEXT("[SOL TIK] Basılı Tut: Şut   -   [SAĞ TIK] Sektir   -   ") : TEXT("[SOL TIK] Basılı Tut: At   -   ");
		Line += RYUseKeys::Tag(ERYUse::Take) + (Mate.IsEmpty() ? FString(TEXT(" Bırak")) : TEXT(" Pas: ") + Mate);
		return FText::FromString(Line);
	}
	if (const ASportsBall* Ball = Prisoner()->GetCarriedActor() ? nullptr : FindBallForKey())
	{
		if (KickChargeStart >= 0.0 && GetBallCharge() > 0.f)
		{
			return FText::FromString(TEXT("[SOL TIK] Bırak ve Vur"));
		}
		if (!MayKick(Ball))
		{
			return RYUseKeys::Line(ERYUse::Take, TEXT("Topu Al"));
		}
		const FString Mate = Prisoner()->GetSports()->GetChosenName(); // G-188
		const FString Feet = TEXT("[SOL TIK] Şut") + (Mate.IsEmpty() ? FString() : TEXT("   -   [SAĞ TIK] Pas: ") + Mate);
		return ASportsScoreboard::MayPlay(Prisoner(), Ball, true) ? RYUseKeys::Line(ERYUse::Take, *(TEXT("Topu Al   -   ") + Feet)) : FText::FromString(Feet);
	}
	return FText::GetEmpty();
}

// ---------------------------------------------------------------------------------------------------------------------
// G-124: the gym of the dorm yard

bool UCOMP_PrisonerInteraction::HandleGymPress()
{
	GymPressTime = -1.0;
	ACH_Prisoner* P = Prisoner();
	if (AGymStation::HandleClick(P))
	{
		return true;
	}
	if (AGymWeight::CarriedBy(P))
	{
		if (CanPlayBall() && !IsWindowOpen())
		{
			GymPressTime = GetWorld()->GetTimeSeconds();
		}
		return true;
	}
	return !IsWindowOpen() && AGymBag::HandleClick(P);
}

void UCOMP_PrisonerInteraction::HandleGymRelease()
{
	ACH_Prisoner* P = Prisoner();
	AGymWeight* Weight = GymPressTime >= 0.0 ? AGymWeight::CarriedBy(P) : nullptr;
	const float Held = static_cast<float>(GetWorld()->GetTimeSeconds() - GymPressTime);
	const float Charge = GetGymCharge();
	GymPressTime = -1.0;
	if (!Weight || !CanPlayBall() || IsWindowOpen())
	{
		return; // opening a window lets go of every key: that is no throw
	}
	if (Held >= WeightTapTime)
	{
		Server_ThrowWeight(Charge);
		if (P->FirstPersonHands)
		{
			P->FirstPersonHands->PlayGesture(ERYHandGesture::Throw, FVector::ZeroVector, Weight->IsDumbbell() ? FRYHandRig::Right : INDEX_NONE);
		}
		return;
	}
	UCOMP_Stamina* Energy = P->GetStaminaComponent();
	if (!Weight->IsDumbbell() || Weight->IsCurling() || (Energy && !Energy->CanSwing()))
	{
		return;
	}
	if (Energy && !P->HasAuthority())
	{
		Energy->TryExert(Weight->CurlEnergy); // foreseen as with a tool swing
	}
	Weight->ShowCurl();
	Server_CurlWeight();
}

float UCOMP_PrisonerInteraction::GetGymCharge() const
{
	if (GymPressTime < 0.0 || !AGymWeight::CarriedBy(Prisoner()))
	{
		return 0.f;
	}
	return FMath::Clamp((static_cast<float>(GetWorld()->GetTimeSeconds() - GymPressTime) - WeightTapTime) / FMath::Max(0.1f, WeightChargeTime), 0.f, 1.f);
}

FText UCOMP_PrisonerInteraction::GetGymPrompt() const
{
	const AGymWeight* Weight = AGymWeight::CarriedBy(Prisoner());
	if (!Weight)
	{
		return AGymBag::HandsPrompt(Prisoner());
	}
	if (!CanPlayBall())
	{
		return FText::GetEmpty();
	}
	return FText::FromString(GetGymCharge() > 0.f ? TEXT("[SOL TIK] Bırak ve At")
		: Weight->IsDumbbell() ? TEXT("[SOL TIK] Dambıl Kaldır   -   Basılı Tut: At") : TEXT("[SOL TIK] Basılı Tut: At"));
}

void UCOMP_PrisonerInteraction::Server_ClubRing_Implementation(ERYRingKey Key)
{
	if (AClubRing* Ring = AClubRing::Get(this))
	{
		Ring->ServerKey(Prisoner(), Key);
	}
}

void UCOMP_PrisonerInteraction::Server_GymPunch_Implementation(bool bLeft)
{
	// Who: the owner, on his feet with empty hands (AGymBag::InFrontOf) and energy left. How far: the server's own trace, now and again
	// when the fist lands. How often: PunchCooldown. The client says only which fist, that changes nothing but the picture.
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextPunchTime)
	{
		return;
	}
	NextPunchTime = Now + GetDefault<AGymBag>()->PunchCooldown * 0.9;
	AGymBag::ServerPunch(Prisoner(), bLeft);
}

void UCOMP_PrisonerInteraction::Server_GymRep_Implementation()
{
	// Who, how far and how often: AGymStation::ServerRep - only from his own station, one repetition at a time
	if (AGymStation* Gym = AGymStation::SatOn(Prisoner()))
	{
		Gym->ServerRep(Prisoner());
	}
}

void UCOMP_PrisonerInteraction::Server_CurlWeight_Implementation()
{
	// Who: only with a dumbbell in his own hand, on his feet, with energy left. How far: it is in his hand. How often: CurlSeconds
	if (AGymWeight* Weight = AGymWeight::DumbbellOf(Prisoner()); Weight && CanPlayBall() && Weight->ServerCurl(Prisoner()))
	{
		Multicast_PlayGymAnim(ERYGymMove::Curl);
	}
}

void UCOMP_PrisonerInteraction::Server_ThrowWeight_Implementation(float Charge)
{
	// Who: only what is in his own hands, on his feet. How far: it leaves from there. How often: it is gone afterwards; the charge
	// can be no longer than he has had it, and without energy it only falls before his feet
	AGymWeight* Weight = AGymWeight::CarriedBy(Prisoner());
	if (!Weight || !FMath::IsFinite(Charge) || !CanPlayBall())
	{
		return;
	}
	const float Most = (static_cast<float>(GetWorld()->GetTimeSeconds() - Weight->GetHeldSince()) - WeightTapTime) / FMath::Max(0.1f, WeightChargeTime) + 0.1f;
	Charge = FMath::Clamp(FMath::Min(Charge, Most), 0.f, 1.f);
	UCOMP_Stamina* Energy = Prisoner()->GetStaminaComponent();
	if (Energy && !Energy->TryExert(Weight->ThrowEnergy * (0.35f + 0.65f * Charge)))
	{
		Charge = 0.f;
	}
	Multicast_PlayGymAnim(ERYGymMove::Throw);
	Weight->Throw(Prisoner(), Charge);
}

void UCOMP_PrisonerInteraction::Multicast_PlayGymAnim_Implementation(ERYGymMove Move)
{
	switch (Move)
	{
	case ERYGymMove::PunchRight: Prisoner()->PlayOneShot(PunchRightAnim ? PunchRightAnim : ShoveAnim); break;
	case ERYGymMove::PunchLeft:  Prisoner()->PlayOneShot(PunchLeftAnim ? PunchLeftAnim : ShoveAnim); break;
	case ERYGymMove::Curl:       Prisoner()->PlayOneShot(CurlAnim); break;
	case ERYGymMove::Throw:      Prisoner()->PlayOneShot(BallThrowAnim ? BallThrowAnim : ShoveAnim, 1.6f); break;
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// G-52: absurd finds

bool UCOMP_PrisonerInteraction::HandleOddityPress()
{
	OddityChargeStart = -1.0;
	const ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner());
	const bool bSeat = !Held && ACaveOddity::SatOn(Prisoner());
	if (!Held && !bSeat)
	{
		return ACaveOddity::HelpedBy(Prisoner()) != nullptr; // both hands are busy
	}
	if (IsWindowOpen())
	{
		return true;
	}
	if (Held && Held->IsCharged())
	{
		OddityChargeStart = GetWorld()->GetTimeSeconds();
	}
	else
	{
		Server_UseOddity(0.f);
	}
	return true;
}

void UCOMP_PrisonerInteraction::HandleOddityRelease()
{
	if (OddityChargeStart >= 0.0 && ACaveOddity::CarriedBy(Prisoner()) && !Prisoner()->bIsTased && !IsWindowOpen())
	{
		Server_UseOddity(GetOddityCharge());
	}
	OddityChargeStart = -1.0;
}

bool UCOMP_PrisonerInteraction::HandleOddityStow()
{
	const ACaveOddity* Held = ACaveOddity::CarriedBy(Prisoner());
	const bool bOntoBack = Held && Held->FitsBack() && !ACaveOddity::OnBackOf(Prisoner()); // G-198
	if (!Held || (Held->IsGoodsPiece() && !bOntoBack) || Held->IsJunk() || Prisoner()->bIsTased)
	{
		return false;
	}
	if (!IsWindowOpen())
	{
		OddityChargeStart = -1.0;
		Server_StowOddity();
	}
	return true;
}

void UCOMP_PrisonerInteraction::Server_StowOddity_Implementation()
{
	// Who, how far, how often: ACaveOddity::HandleStow - only what is in his own hands, the find's own clock
	ACaveOddity::HandleStow(Prisoner());
}

float UCOMP_PrisonerInteraction::GetOddityCharge() const
{
	const ACaveOddity* Held = OddityChargeStart >= 0.0 ? ACaveOddity::CarriedBy(Prisoner()) : nullptr;
	return Held && Held->IsCharged() ? FMath::Clamp(static_cast<float>(GetWorld()->GetTimeSeconds() - OddityChargeStart) / Held->GetChargeTime(), 0.f, 1.f) : 0.f;
}

void UCOMP_PrisonerInteraction::Server_UseOddity_Implementation(float Charge)
{
	// Who, how far, how often: ACaveOddity::HandleUse - his own hands or seat, the server's own trace, the find's cooldown.
	// G-177: not in the moment after the slap that knocked the fish out, or a third click in a row would open it with the scalpel
	if (FMath::IsFinite(Charge) && !Prisoner()->bIsTased && !Prisoner()->GetToolsComponent()->IsSlapLocked() && ACaveOddity::HandleUse(Prisoner(), FMath::Clamp(Charge, 0.f, 1.f)))
	{
		Multicast_PlayBallAnim(false);
	}
}

void UCOMP_PrisonerInteraction::Server_UntieChair_Implementation()
{
	// Who, how far, how often: ARocketChair::HandleUntie - free hands, the server's own trace, the rocket's own clock
	ARocketChair::HandleUntie(Prisoner());
}

void UCOMP_PrisonerInteraction::Server_TakeBall_Implementation()
{
	// Who: the owner, on his feet, the ball in his hands or nothing. How far: the server looks for the ball itself. How often: every 0.4 s.
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextBallTime || !CanPlayBall())
	{
		return;
	}
	NextBallTime = Now + 0.1;
	if (GetHeldBall())
	{
		NextBallTime = Now + 0.4;
		Prisoner()->GetCarryComponent()->Server_DropCarriedActor(); // the ball puts itself down (ASportsBall::ServerTick)
		return;
	}
	ASportsBall* Ball = Prisoner()->GetCarriedActor() ? nullptr : ASportsBall::FindInReach(Prisoner(), 70.f);
	if (!Ball)
	{
		return;
	}
	NextBallTime = Now + 0.4;
	if (!Prisoner()->GetSports()->MayPlay(Ball, true)) // G-179: a match is on
	{
		return;
	}
	if (Prisoner()->GetEquippedToolSlot() != 0)
	{
		Prisoner()->GetToolsComponent()->Server_EquipToolSlot(0); // both hands are needed
	}
	Prisoner()->GetCarryComponent()->AttachCheckedActor(Ball);
	BallHeldSince = Now;
	ASportsScoreboard::NotePlayed(Prisoner(), Ball);
}

void UCOMP_PrisonerInteraction::ServerCatchBall(ASportsBall* Ball)
{
	// Who and how far: ASportsBall::TickPass, whoever the pass was meant for, with free hands
	Prisoner()->GetCarryComponent()->AttachCheckedActor(Ball);
	BallHeldSince = GetWorld()->GetTimeSeconds();
	NextBallTime = BallHeldSince + 0.25;
	ASportsScoreboard::NotePlayed(Prisoner(), Ball);
}

void UCOMP_PrisonerInteraction::Server_KickBall_Implementation(float Charge)
{
	// Who: the owner, on his feet with empty hands (no tool either, G-113) and energy left. How far: the server looks for the ball itself. How often: every 0.4 s.
	const double Now = GetWorld()->GetTimeSeconds();
	const UCOMP_Stamina* Energy = Prisoner()->GetStaminaComponent();
	if (Now < NextBallTime || !CanPlayBall() || Prisoner()->GetEquippedToolSlot() != 0 || Prisoner()->GetCarriedActor() || (Energy && !Energy->CanKick()))
	{
		return;
	}
	NextBallTime = Now + 0.1;
	ASportsBall* Ball = ASportsBall::FindInReach(Prisoner(), 70.f);
	if (!Ball || Ball->BallType != ESportsBallType::Football || !FMath::IsFinite(Charge) || !Prisoner()->GetSports()->MayPlay(Ball, false))
	{
		return;
	}
	NextBallTime = Now + 0.4;

	Multicast_PlayBallAnim(true);
	TWeakObjectPtr<ASportsBall> WeakBall(Ball);
	GetWorld()->GetTimerManager().SetTimer(KickTimer, FTimerDelegate::CreateWeakLambda(this, [this, WeakBall, Charge]()
	{
		ASportsBall* Target = WeakBall.Get();
		if (Target && CanPlayBall() && FVector::Dist2D(Target->GetActorLocation(), Prisoner()->GetActorLocation()) < Target->Reach + 120.f)
		{
			// G-95: the foot has met the ball, so it costs energy; a kick into the air costs none
			UCOMP_Stamina* Stamina = Prisoner()->GetStaminaComponent();
			if (!Stamina || Stamina->TryConsumeKick())
			{
				Target->Kick(Prisoner(), Charge);
				ASportsScoreboard::NotePlayed(Prisoner(), Target);
			}
		}
	}), FMath::Max(0.02f, KickDelay), false);
}

void UCOMP_PrisonerInteraction::Server_ThrowBall_Implementation(float Charge)
{
	ASportsBall* Ball = GetHeldBall();
	if (!Ball || !FMath::IsFinite(Charge) || !CanPlayBall())
	{
		return;
	}
	NextBallTime = GetWorld()->GetTimeSeconds() + 0.4;
	Multicast_PlayBallAnim(false);
	// The client measures the hold; the server only lets it be as long as the ball was really held
	const float MostCharge = static_cast<float>(GetWorld()->GetTimeSeconds() - BallHeldSince) / FMath::Max(0.1f, BallChargeTime) + 0.1f;
	Ball->Throw(Prisoner(), FMath::Min(Charge, MostCharge), Prisoner()->GetSports()->GetContest() * FSportsMatchRow::Get(ERYSport::Basketball).ContestSpread);
}

void UCOMP_PrisonerInteraction::Multicast_PlayBallAnim_Implementation(bool bKick)
{
	ACH_Prisoner* P = Prisoner();
	if (!bKick)
	{
		// The ball leaves at once, the clip lets go at 0.18 s: played faster the two stay together
		P->PlayOneShot(BallThrowAnim ? BallThrowAnim : ShoveAnim, 1.6f);
		return;
	}
	UAnimInstance* Anim = P->GetMesh() ? P->GetMesh()->GetAnimInstance() : nullptr;
	if (Anim && KickAnim && !P->bIsTased)
	{
		// The whole body: the kicking leg too
		Anim->PlaySlotAnimationAsDynamicMontage(KickAnim, TEXT("DefaultSlot"), 0.06f, 0.18f, KickContactTime / FMath::Max(0.05f, KickDelay));
	}
	APlayerController* PC = P->IsLocallyControlled() ? Cast<APlayerController>(P->GetController()) : nullptr;
	if (PC && PC->PlayerCameraManager)
	{
		PC->PlayerCameraManager->StartCameraShake(URYImpactCameraShake::StaticClass(), 0.3f);
	}
}

void UCOMP_PrisonerInteraction::Server_UseRocketButton_Implementation()
{
	// Who: the pawn's owner, on a rocket chair. How far and how often: UseLaunchButton
	const ARocketChair* Chair = ARocketChair::SatOn(Prisoner());
	if (Chair && Chair->GetSite())
	{
		Chair->GetSite()->UseLaunchButton(Cast<APC_PrisonerController>(Prisoner()->GetController()));
	}
}

void UCOMP_PrisonerInteraction::Server_TryInteract_Implementation(bool bHoldKey)
{
	// G-317: hands up = searched by a guard, nothing may be used; and a floor under every clock below, so a changed client
	// cannot fire the key hundreds of times a second
	const double InteractNow = GetWorld()->GetTimeSeconds();
	if (!Prisoner()->FirstPersonCamera || Prisoner()->bIsTased || Prisoner()->IsHandsUp() || InteractNow < NextInteractTime)
	{
		return;
	}
	NextInteractTime = InteractNow + 0.08;
	// G-94. Who: only the caller's own body. How far: the server's own trace, seat and hands (FindUse), nothing from the client but
	// the key. How often: every thing below keeps its own clock.
	ERYUse Use;
	const bool bFound = FindUse(Use);
	if (bFound && RYUseKeys::IsHoldKey(Use) != bHoldKey)
	{
		return; // the wrong key for it
	}
	const bool bInstrument = ARYInstrument::InArms(Prisoner());
	if (bInstrument && (!bFound || Use != ERYUse::Use))
	{
		return; // G-358: his arms are full
	}

	if (ACaveHopper* Hopper = Cast<ACaveHopper>(Prisoner()->GetCarriedActor()))
	{
		Hopper->UseWhileCarried(Prisoner()); // G-45
		return;
	}

	if (ARocketCargo::HandleInteract(Prisoner()))
	{
		return; // G-218: a part of the rocket in the hands
	}

	if (ARocketChair::HandleInteract(Prisoner()))
	{
		return; // G-53: a rocket chair in the hands or under him
	}

	if (ACornStalkHarvestActor* Cob = ACornStalkHarvestActor::BeforeHim(Prisoner()))
	{
		// G-159: the key only takes hold; the cob comes off when the server has seen him pull (ACornStalkHarvestActor::TickPull)
		if (ACornStalkHarvestActor* Old = PulledCob.Get(); Old && Old != Cob)
		{
			Old->ServerLetGo(Prisoner());
		}
		PulledCob = Cob;
		const double Now = GetWorld()->GetTimeSeconds();
		if (Cob->Grip(Prisoner()) && Now >= NextReachTime && !Prisoner()->GetCarriedActor())
		{
			NextReachTime = Now + ReachAnimInterval;
			Multicast_PlayReachAnim(ERYHandGesture::Pull, false);
		}
		return;
	}

	if (ACaveOddity::HandleInteract(Prisoner()))
	{
		return; // G-52: a find in the hands, its other side, or the golden toilet
	}

	if (ADormFixture* Seat = ADormFixture::SatOn(Prisoner()))
	{
		// G-47: on a bed or a toilet: get up. The paper roll comes through Server_UseSeatPaper (G-56)
		IInteractableInterface::Execute_Interact(Seat, Prisoner()->GetController());
		return;
	}

	if (AClubStage* Club = AClubStage::SatOn(Prisoner()))
	{
		Club->StandUp(Prisoner()); // G-100
		return;
	}

	if (AGymStation* Gym = AGymStation::SatOn(Prisoner()))
	{
		Gym->StandUp(Prisoner()); // G-124
		return;
	}

	if (AShipSeats* Seats = AShipSeats::SatOn(Prisoner()))
	{
		Seats->StandUp(Prisoner()); // G-330: a chair of a ship
		return;
	}
	if (AShipSeats* Glass = AShipSeats::LooksThrough(Prisoner()))
	{
		Glass->StopLooking(Prisoner()); // G-330: the eye comes off the binoculars, wherever he looks
		return;
	}

	FVector Start = FVector::ZeroVector;
	FVector End = FVector::ZeroVector;
	GetInteractionTrace(Start, End);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner());

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Visibility, Params))
	{
		AActor* HitActor = HitResult.GetActor();
		// G-21: a seated prisoner only reaches what his seat belongs to (the table to get up, the rocket's seat spot)
		const USceneComponent* Seat = Prisoner()->IsSeated() ? Prisoner()->SeatState.Seat.Get() : nullptr;
		const AActor* SeatOwner = Seat ? Seat->GetOwner() : nullptr;
		if (Seat && (!HitActor || (HitActor != SeatOwner && HitActor->GetOwner() != SeatOwner)))
		{
			return;
		}
		if (HitActor && HitActor->Implements<UInteractableInterface>())
		{
			// G-55: what the others see of it. Asked before the use, which may destroy the thing.
			// Who: only this accepted use key, for the caller's own body; the client sends no gesture and no point, the server
			// finds both itself. How far: the server's own trace above (InteractRange). How often: ReachAnimInterval on the
			// server's clock; unreliable, because a lost one costs nothing.
			const double Now = GetWorld()->GetTimeSeconds();
			if (Now >= NextReachTime && !Prisoner()->IsSeated() && !Prisoner()->GetCarriedActor() && !bInstrument)
			{
				const ERYHandGesture Gesture = IInteractableInterface::Execute_GetHandGesture(HitActor, Prisoner(), HitResult);
				if (Gesture != ERYHandGesture::None)
				{
					NextReachTime = Now + ReachAnimInterval;
					const double Feet = Prisoner()->GetActorLocation().Z - Prisoner()->GetSimpleCollisionHalfHeight();
					Multicast_PlayReachAnim(Gesture, HitResult.ImpactPoint.Z < Feet + KneeHeight);
				}
			}
			IInteractableInterface::Execute_Interact(HitActor, Prisoner()->GetController());
		}
	}
}

bool UCOMP_PrisonerInteraction::TakeWorkTurn(double Seconds)
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextWorkTurn)
	{
		return false;
	}
	NextWorkTurn = Now + Seconds;
	return true;
}

void UCOMP_PrisonerInteraction::Multicast_PlayReachAnim_Implementation(ERYHandGesture Gesture, bool bLow)
{
	if (GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	UAnimSequence* Clip = nullptr;
	switch (Gesture)
	{
	case ERYHandGesture::Grab: Clip = bLow ? PickUpAnim : ReachAnim; break;
	case ERYHandGesture::Press:
	case ERYHandGesture::Push: Clip = PressAnim; break;
	case ERYHandGesture::Pull: Clip = PullAnim; break;
	case ERYHandGesture::Give: Clip = GiveAnim; break;
	case ERYHandGesture::Turn: Clip = ReachAnim; break;
	default:                   return;
	}
	ACH_Prisoner* P = Prisoner();
	UAnimInstance* Anim = P->GetMesh() ? P->GetMesh()->GetAnimInstance() : nullptr;
	if (Clip && Clip == PickUpAnim && Anim && !P->bIsTased && !P->bIsCrouched && P->GetVelocity().SizeSquared2D() < FMath::Square(60.0))
	{
		// Standing still he bends his knees too; on the move only the upper body goes down and the legs keep walking
		Anim->PlaySlotAnimationAsDynamicMontage(Clip, TEXT("DefaultSlot"), 0.08f, 0.15f);
		return;
	}
	P->PlayOneShot(Clip ? Clip : ReachAnim.Get());
}

void UCOMP_PrisonerInteraction::Server_MeleeShove_Implementation()
{
	const double Now = GetWorld()->GetTimeSeconds();
	if (!Prisoner()->FirstPersonCamera || Prisoner()->bIsTased || Prisoner()->IsHandsUp() || Prisoner()->IsSeated() || Now < NextShoveTime)
	{
		return; // G-21: no shoving from a seat; G-317: nor with the hands up
	}
	if (AClubRing::IsFighter(Prisoner()))
	{
		return; // G-363: gloves box, they do not shove
	}
	NextShoveTime = Now + 0.9;
	Multicast_PlayShoveAnim();

	const FVector Start = Prisoner()->FirstPersonCamera->GetComponentLocation();
	const FVector End = Start + (Prisoner()->GetControlRotation().Vector() * ShoveRange);

	FHitResult HitResult;
	FCollisionQueryParams Params;
	Params.AddIgnoredActor(Prisoner());

	if (GetWorld()->LineTraceSingleByChannel(HitResult, Start, End, ECC_Pawn, Params))
	{
		if (AAI_GuardPatrol* Guard = Cast<AAI_GuardPatrol>(HitResult.GetActor()))
		{
			Guard->ProvokeByPrisoner(Prisoner());
		}
		else if (ASeaShark* Shark = Cast<ASeaShark>(HitResult.GetActor()))
		{
			Shark->Punch(Prisoner(), HitResult.ImpactPoint); // G-164
		}
		else if (ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(HitResult.GetActor()))
		{
			// F2-10: Never shove or steal cash from a tased / getting-up prisoner on the ground.
			if (TargetPrisoner->IsTased() || TargetPrisoner->IsGettingUp() || AClubRing::IsFighter(TargetPrisoner)) // G-363: nobody meddles with a match
			{
				return;
			}
			ASportsScoreboard::NoteShove(Prisoner(), TargetPrisoner); // G-179: a foul
			TargetPrisoner->LaunchCharacter(Prisoner()->GetActorForwardVector() * 520.f + FVector(0.f, 0.f, 190.f), true, true);
			ACaveOddity::KnockFrom(TargetPrisoner); // G-156: a dear find flies out of his arms
			if (UCOMP_PrisonerStash* TargetStash = TargetPrisoner->GetStashComponent())
			{
				const FVector DropLoc = TargetPrisoner->GetActorLocation() + TargetPrisoner->GetActorForwardVector() * 60.f;
				const int32 Dropped = TargetStash->DropPersonalCash(0.35f, DropLoc);
				if (Dropped > 0)
				{
					if (APC_PrisonerController* TargetPC = Cast<APC_PrisonerController>(TargetPrisoner->GetController()))
					{
						TargetPC->Client_ShowStatusMessage(FText::FromString(TEXT("Biri sana vurdu! Cebinden para düştü!")), ENotifySeverity::Danger);
					}
					if (APC_PrisonerController* MyPC = Cast<APC_PrisonerController>(Prisoner()->GetController()))
					{
						MyPC->Client_ShowStatusMessage(FText::FromString(TEXT("Darbe! Rakibin cebinden para düştü!")), ENotifySeverity::Success);
					}
				}
			}
		}
	}
}
