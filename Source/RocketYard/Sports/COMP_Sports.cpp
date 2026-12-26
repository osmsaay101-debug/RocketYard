#include "Sports/COMP_Sports.h"

#include "Animation/AnimSequence.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/World.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Props/SportsBall.h"
#include "Sports/HoopFlight.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_SportsMatch.h"
#include "UObject/ConstructorHelpers.h"

UCOMP_Sports::UCOMP_Sports()
{
	PrimaryComponentTick.bCanEverTick = false;
	SetIsReplicatedByDefault(true);
	static ConstructorHelpers::FObjectFinder<UAnimSequence> Reach(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Reach.Anim_Prisoner_V3_Reach"));
	StealAnim = Reach.Succeeded() ? Reach.Object : nullptr;
}

ACH_Prisoner* UCOMP_Sports::Prisoner() const
{
	return CastChecked<ACH_Prisoner>(GetOwner());
}

bool UCOMP_Sports::CanAct() const
{
	const ACH_Prisoner* P = Prisoner();
	return !P->IsTased() && !P->IsGettingUp() && !P->IsSeated() && !P->IsAdminSpectating();
}

bool UCOMP_Sports::MayPlay(const ASportsBall* Ball, bool bHands)
{
	FString Why;
	if (ASportsScoreboard::MayPlay(Prisoner(), Ball, bHands, &Why))
	{
		return true;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner()->GetController()); PC && Now >= NextTold)
	{
		NextTold = Now + 1.5;
		PC->Client_ShowStatusMessage(FText::FromString(Why), ENotifySeverity::Warning);
	}
	return false;
}

// ---------------------------------------------------------------------------------------------------------------------
// To the ring

int32 UCOMP_Sports::WhichFlight() const
{
	const ACH_Prisoner* P = Prisoner();
	const UCOMP_Stamina* Energy = P->GetStaminaComponent();
	if (!CanAct() || (Energy && !Energy->CanSwing()))
	{
		return 0;
	}
	return AHoopFlight::CanStart(P, ERYShot::Dunk) ? 2 : AHoopFlight::CanStart(P, ERYShot::Layup) ? 1 : 0;
}

bool UCOMP_Sports::TryFlight()
{
	const int32 Which = WhichFlight();
	if (Which == 0)
	{
		return false;
	}
	Server_Flight(Which == 2);
	return true;
}

void UCOMP_Sports::Server_Flight_Implementation(bool bDunk)
{
	// Who: the owner, on his feet with the basketball in his hands. How far: the server measures his way to the ring and his speed
	// (AHoopFlight::CanStart). How often: twice a second at most, and he has to come down first.
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now < NextFlight || !CanAct())
	{
		return;
	}
	NextFlight = Now + 0.5;
	if (!AHoopFlight::Start(Prisoner(), bDunk ? ERYShot::Dunk : ERYShot::Layup) && bDunk)
	{
		AHoopFlight::Start(Prisoner(), ERYShot::Layup); // not fast or not strong enough for it
	}
}

void UCOMP_Sports::Server_EndPose_Implementation()
{
	// Who: only his own flight. How often: it ends once
	if (AHoopFlight* Flight = AHoopFlight::Of(Prisoner()))
	{
		Flight->EndPose();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The other one's ball

ACH_Prisoner* UCOMP_Sports::FindVictim(float ExtraReach) const
{
	const ACH_Prisoner* P = Prisoner();
	const ASportsScoreboard* Board = CanAct() && !P->GetCarriedActor() ? ASportsScoreboard::MatchOf(P) : nullptr;
	if (!Board || Board->GetSport() != ERYSport::Basketball || Board->GetMatch().Phase != ERYMatchPhase::Playing)
	{
		return nullptr;
	}
	const ASportsBall* Ball = Board->GetBall();
	ACH_Prisoner* Holder = Ball ? Ball->GetHolder() : nullptr;
	if (!Holder || !Board->AreOpponents(P, Holder) || AHoopFlight::Of(Holder))
	{
		return nullptr;
	}
	const FVector To = Holder->GetActorLocation() - P->GetActorLocation();
	const bool bNear = To.Size2D() < Board->GetRow().StealRange + ExtraReach && FMath::Abs(To.Z) < 120.0;
	return bNear && (FRotator(0.0, P->GetControlRotation().Yaw, 0.0).Vector() | To.GetSafeNormal2D()) > 0.4 ? Holder : nullptr;
}

bool UCOMP_Sports::TrySteal()
{
	if (!FindVictim(0.f))
	{
		return false;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now >= NextSteal || Prisoner()->HasAuthority())
	{
		if (!Prisoner()->HasAuthority())
		{
			NextSteal = Now + 0.5;
		}
		if (URYFirstPersonHands* Hands = Prisoner()->GetFirstPersonHands())
		{
			Hands->PlayGesture(ERYHandGesture::Grab, FVector::ZeroVector);
		}
		Server_Steal();
	}
	return true;
}

void UCOMP_Sports::Server_Steal_Implementation()
{
	// Who: a player of the match with empty hands. How far: the server finds the holder itself. How often: once per StealRest
	const double Now = GetWorld()->GetTimeSeconds();
	ACH_Prisoner* Holder = Now >= NextSteal ? FindVictim(70.f) : nullptr;
	ASportsScoreboard* Board = Holder ? ASportsScoreboard::MatchOf(Prisoner()) : nullptr;
	ASportsBall* Ball = Board ? Board->GetBall() : nullptr;
	FString Why;
	if (!Ball || !ASportsScoreboard::MayPlay(Prisoner(), Ball, true, &Why))
	{
		return;
	}
	const FSportsMatchRow& Row = Board->GetRow();
	NextSteal = Now + Row.StealRest;
	Multicast_Reach();
	const bool bRuns = Holder->GetVelocity().Size2D() > 400.0;
	if (FMath::FRand() < Row.StealChance + (bRuns ? Row.StealRunning : 0.f))
	{
		Ball->DropFrom(Holder);
		if (Prisoner()->GetEquippedToolSlot() == 0)
		{
			Prisoner()->GetCarryComponent()->AttachCheckedActor(Ball);
		}
		Board->NoteSteal(Prisoner());
	}
}

void UCOMP_Sports::Multicast_Reach_Implementation()
{
	if (StealAnim)
	{
		Prisoner()->PlayOneShot(StealAnim, 1.5f);
	}
}

FText UCOMP_Sports::GetPrompt() const
{
	if (FindVictim(0.f))
	{
		return RYUseKeys::Line(ERYUse::Take, TEXT("Topu Kap"));
	}
	switch (WhichFlight())
	{
	case 2:  return FText::FromString(TEXT("[Sol Tık] Smaç Bas"));
	case 1:  return FText::FromString(TEXT("[Sol Tık] Turnike   -   Depar At: Smaç"));
	default: return FText::GetEmpty();
	}
}

// ---------------------------------------------------------------------------------------------------------------------
// The window

void UCOMP_Sports::Client_OpenMatch_Implementation(ASportsScoreboard* Board)
{
	APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Prisoner()->GetController());
	if (!PC || !Board || PC->IsWindowOpen())
	{
		return;
	}
	if (UWBP_SportsMatch* Window = CreateWidget<UWBP_SportsMatch>(PC, UWBP_SportsMatch::StaticClass()))
	{
		Window->Board = Board;
		PC->OpenWindow(Window, 20);
	}
}

void UCOMP_Sports::Ask(ASportsScoreboard* Board, ERYMatchAsk What, uint8 Value)
{
	if (Board)
	{
		Server_AskMatch(Board, What, Value);
	}
}

void UCOMP_Sports::Server_AskMatch_Implementation(ASportsScoreboard* Board, ERYMatchAsk What, uint8 Value)
{
	// Who: the owner for himself; ending a match only one of its players (ServerAsk). How far: near the board, but leaving and ending
	// from everywhere. How often: 15 times a second at most (clicks on - and +)
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bGoes = What == ERYMatchAsk::Leave || What == ERYMatchAsk::Stop;
	if (!Board || Now < NextAsk || Prisoner()->IsAdminSpectating()
		|| (!bGoes && FVector::DistSquared2D(Board->GetActorLocation(), Prisoner()->GetActorLocation()) > FMath::Square(AskRange)))
	{
		return;
	}
	NextAsk = Now + 0.065;
	Board->ServerAsk(Prisoner(), What, Value);
}
