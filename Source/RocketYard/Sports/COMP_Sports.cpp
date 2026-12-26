#include "Sports/COMP_Sports.h"

#include "Animation/AnimSequence.h"
#include "Camera/CameraComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RYUseKeys.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "TimerManager.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerCarry.h"
#include "Player/COMP_PrisonerInteraction.h"
#include "Player/COMP_Stamina.h"
#include "Player/RYFirstPersonHands.h"
#include "Props/SportsBall.h"
#include "Sports/BasketballScoreboard.h"
#include "Sports/HoopFlight.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_SportsMarks.h"
#include "UI/WBP_SportsMatch.h"
#include "UObject/ConstructorHelpers.h"

UCOMP_Sports::UCOMP_Sports()
{
	PrimaryComponentTick.bCanEverTick = true; // G-188: only on his own machine
	PrimaryComponentTick.TickGroup = TG_PostPhysics;
	SetIsReplicatedByDefault(true);
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> Path(TEXT("/Game/Art/DormIsland/Materials/M_Sports_ShotPath.M_Sports_ShotPath"));
	PathMaterial = Path.Succeeded() ? Path.Object : nullptr;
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
	const bool bLoose = Ball->GetBounceLeft() > 0.f; // G-188: it is on its way to the ground or back
	if (FMath::FRand() < Row.StealChance + (bRuns ? Row.StealRunning : 0.f) + (bLoose ? Row.StealBounce : 0.f))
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
	const ASportsBall* Held = Cast<ASportsBall>(Prisoner()->GetCarriedActor());
	const ASportsScoreboard* Board = Held && Held->BallType == ESportsBallType::Basketball ? ASportsScoreboard::MatchOf(Prisoner()) : nullptr;
	if (Board && Board->GetSport() == ERYSport::Basketball && Board->GetMatch().Phase == ERYMatchPhase::Playing && Board->GetRow().TravelRange > 0.f
		&& Held->GetCarriedWay() > 0.55f * Board->GetRow().TravelRange && WhichFlight() == 0)
	{
		return FText::FromString(TEXT("[Sağ Tık] Topu Sektir! Yoksa hatalı yürüme")); // G-188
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

// ---------------------------------------------------------------------------------------------------------------------
// G-188: the right mouse button, passes, the bounce

ASportsBall* UCOMP_Sports::FindMyBall(bool& bOutHand) const
{
	const UCOMP_PrisonerInteraction* Hands = Prisoner()->GetInteractionComponent();
	bOutHand = false;
	if (!CanAct() || !Hands->CanPlayBall())
	{
		return nullptr;
	}
	if (ASportsBall* Held = Hands->GetHeldBall())
	{
		bOutHand = true;
		return AHoopFlight::Of(Prisoner()) ? nullptr : Held;
	}
	ASportsBall* Ball = Prisoner()->GetEquippedToolSlot() == 0 && !Prisoner()->GetCarriedActor() ? Hands->FindBallForKey() : nullptr;
	return Hands->MayKick(Ball) ? Ball : nullptr;
}

bool UCOMP_Sports::IsMate(const ACH_Prisoner* Other, const ASportsBall* Ball, float More) const
{
	const ACH_Prisoner* P = Prisoner();
	if (!IsValid(Other) || Other == P || !Other->GetPlayerState() || Other->IsTased() || Other->IsSeated() || Other->IsAdminSpectating())
	{
		return false;
	}
	const FVector To = Other->GetActorLocation() - P->GetActorLocation();
	const ERYSport Sport = Ball->BallType == ESportsBallType::Football ? ERYSport::Football : ERYSport::Basketball;
	if (To.Size2D() > FSportsMatchRow::Get(Sport).PassRange + More || To.Size2D() < 140.0 - More * 0.3 || FMath::Abs(To.Z) > 260.0)
	{
		return false;
	}
	const ASportsScoreboard* Board = ASportsScoreboard::Find(GetWorld(), Sport);
	if (!Board || !Board->IsRunning() || Board->GetBall() != Ball)
	{
		return true;
	}
	const FRYMatchPlayer* Me = Board->FindPlayer(P->GetPlayerState());
	const FRYMatchPlayer* Him = Board->FindPlayer(Other->GetPlayerState());
	return Me && Him && Me->Team == Him->Team && Him->BackAt <= Board->ServerNow();
}

bool UCOMP_Sports::IsOpen(const ACH_Prisoner* Mate, const ASportsBall* Ball) const
{
	const FVector From = Prisoner()->GetActorLocation(), To = Mate->GetActorLocation();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(PassWay), false, Prisoner());
	Params.AddIgnoredActor(Mate);
	Params.AddIgnoredActor(Ball);
	if (GetWorld()->LineTraceTestByObjectType(From, To, FCollisionObjectQueryParams(ECC_WorldStatic), Params))
	{
		return false;
	}
	const ASportsScoreboard* Board = ASportsScoreboard::MatchOf(Prisoner());
	if (!Board)
	{
		return true;
	}
	for (const FRYMatchPlayer& Q : Board->GetMatch().Players)
	{
		const ACH_Prisoner* Other = Q.Who ? Cast<ACH_Prisoner>(Q.Who->GetPawn()) : nullptr;
		if (Other && Board->AreOpponents(Prisoner(), Other)
			&& FMath::PointDistToSegment(FVector(FVector2D(Other->GetActorLocation()), 0.0), FVector(FVector2D(From + (To - From).GetSafeNormal() * 60.0), 0.0), FVector(FVector2D(To), 0.0)) < Board->GetRow().PassCover)
		{
			return false;
		}
	}
	return true;
}

void UCOMP_Sports::FindMates(const ASportsBall* Ball)
{
	Mates.Reset();
	if (!Ball)
	{
		return;
	}
	const FVector Look = FRotator(0.0, Prisoner()->GetControlRotation().Yaw, 0.0).Vector();
	double Best = 65.0; // degrees to the side, from here on nobody is meant
	int32 Chosen = INDEX_NONE;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!IsMate(*It, Ball, 0.f))
		{
			continue;
		}
		FRYMate& New = Mates.AddDefaulted_GetRef();
		New.Who = *It;
		New.bOpen = IsOpen(*It, Ball);
		const double Aside = FMath::RadiansToDegrees(FMath::Acos(FMath::Clamp(Look | (It->GetActorLocation() - Prisoner()->GetActorLocation()).GetSafeNormal2D(), -1.0, 1.0)));
		if (const double Price = Aside + (New.bOpen ? 0.0 : 25.0); Aside < 60.0 && Price < Best) // whoever is free comes first
		{
			Best = Price;
			Chosen = Mates.Num() - 1;
		}
	}
	if (Mates.IsValidIndex(Chosen))
	{
		Mates[Chosen].bChosen = true;
	}
}

ACH_Prisoner* UCOMP_Sports::GetChosen() const
{
	const FRYMate* Mate = Mates.FindByPredicate([](const FRYMate& M) { return M.bChosen; });
	return Mate ? Mate->Who.Get() : nullptr;
}

FString UCOMP_Sports::GetChosenName() const
{
	const ACH_Prisoner* Who = GetChosen();
	return Who && Who->GetPlayerState() ? Who->GetPlayerState()->GetPlayerName().Left(16) : FString();
}

bool UCOMP_Sports::IsCalling() const
{
	return GetWorld()->GetTimeSeconds() - CalledAt < 2.2;
}

bool UCOMP_Sports::HandleAltPress()
{
	PassPressAt = -1.0;
	bBounces = false;
	const UCOMP_PrisonerInteraction* Hands = Prisoner()->GetInteractionComponent();
	if (Hands->IsWindowOpen())
	{
		return false;
	}
	bool bHand = false;
	if (ASportsBall* Ball = FindMyBall(bHand))
	{
		if (bHand && Ball->BallType == ESportsBallType::Basketball)
		{
			if (Hands->GetBallCharge() <= 0.f)
			{
				bBounces = true;
				TryBounce(Ball);
			}
		}
		else if (MayPlay(Ball, bHand))
		{
			PassPressAt = GetWorld()->GetTimeSeconds();
		}
		return true;
	}
	const ASportsScoreboard* Board = CanAct() && !Prisoner()->GetCarriedActor() ? ASportsScoreboard::MatchOf(Prisoner()) : nullptr;
	if (!Board || Board->GetMatch().Phase != ERYMatchPhase::Playing || Board->CountTeam(Board->FindPlayer(Prisoner()->GetPlayerState())->Team) < 2)
	{
		return false;
	}
	if (const double Now = GetWorld()->GetTimeSeconds(); Now - CalledAt > Board->GetRow().CallRest)
	{
		Server_CallForBall();
	}
	return true;
}

void UCOMP_Sports::HandleAltRelease()
{
	bBounces = false;
	const double Since = PassPressAt;
	PassPressAt = -1.0;
	bool bHand = false;
	ASportsBall* Ball = Since >= 0.0 && !Prisoner()->GetInteractionComponent()->IsWindowOpen() ? FindMyBall(bHand) : nullptr;
	if (!Ball)
	{
		return;
	}
	FindMates(Ball);
	ACH_Prisoner* To = GetChosen();
	if (!bHand || To)
	{
		Server_Pass(To, GetWorld()->GetTimeSeconds() - Since > HighPassAfter);
	}
}

bool UCOMP_Sports::TryHandPass()
{
	bool bHand = false;
	ASportsBall* Ball = Prisoner()->GetInteractionComponent()->IsWindowOpen() ? nullptr : FindMyBall(bHand);
	if (!Ball || !bHand)
	{
		return false;
	}
	FindMates(Ball);
	ACH_Prisoner* To = GetChosen();
	if (!To)
	{
		return false;
	}
	if (URYFirstPersonHands* Hands = Prisoner()->GetFirstPersonHands())
	{
		Hands->PlayGesture(ERYHandGesture::Throw, FVector::ZeroVector);
	}
	Server_Pass(To, false);
	return true;
}

void UCOMP_Sports::Server_Pass_Implementation(ACH_Prisoner* To, bool bHigh)
{
	// Who: the owner, on his feet, the ball in his own hands or free hands and the football before him. How far: the server looks for the ball itself and
	// measures the way to the team-mate; somebody who is none gets nothing. How often: every 0.4 s, and the ball is gone afterwards
	const double Now = GetWorld()->GetTimeSeconds();
	UCOMP_PrisonerInteraction* Hands = Prisoner()->GetInteractionComponent();
	if (Now < NextPass || Now < Hands->NextBallTime || !CanAct() || !Hands->CanPlayBall() || AHoopFlight::Of(Prisoner()))
	{
		return;
	}
	ASportsBall* Held = Hands->GetHeldBall();
	ASportsBall* Ball = Held ? Held : Prisoner()->GetEquippedToolSlot() == 0 && !Prisoner()->GetCarriedActor() ? ASportsBall::FindInReach(Prisoner(), 70.f) : nullptr;
	if (!Ball || (!Held && Ball->BallType != ESportsBallType::Football) || !MayPlay(Ball, Held != nullptr))
	{
		return;
	}
	if (To && !IsMate(To, Ball, 300.f))
	{
		To = nullptr;
	}
	UCOMP_Stamina* Energy = Prisoner()->GetStaminaComponent();
	if ((Held && !To) || (!Held && Energy && !Energy->CanKick()))
	{
		return;
	}
	NextPass = Now + 0.4;
	Hands->NextBallTime = Now + 0.4;
	Hands->Multicast_PlayBallAnim(!Held);
	if (Held)
	{
		Ball->PassTo(Prisoner(), To, false);
		return;
	}
	TWeakObjectPtr<ASportsBall> WeakBall(Ball);
	TWeakObjectPtr<ACH_Prisoner> WeakTo(To);
	GetWorld()->GetTimerManager().SetTimer(PassTimer, FTimerDelegate::CreateWeakLambda(this, [this, WeakBall, WeakTo, bHigh]()
	{
		ASportsBall* Target = WeakBall.Get();
		UCOMP_Stamina* Strength = Prisoner()->GetStaminaComponent();
		if (Target && !Target->GetAttachParentActor() && Prisoner()->GetInteractionComponent()->CanPlayBall()
			&& FVector::Dist2D(Target->GetActorLocation(), Prisoner()->GetActorLocation()) < Target->Reach + 120.f && (!Strength || Strength->TryExert(PassEnergy)))
		{
			Target->PassTo(Prisoner(), WeakTo.Get(), bHigh);
			ASportsScoreboard::NotePlayed(Prisoner(), Target);
		}
	}), FMath::Max(0.02f, Hands->KickDelay), false);
}

void UCOMP_Sports::TryBounce(ASportsBall* Ball)
{
	const float Left = Ball->GetBounceLeft();
	if (Left < 0.7f * FSportsMatchRow::Get(ERYSport::Basketball).BounceSeconds) // one is kept while the last one comes back
	{
		Ball->ShowBounce(); // on his own machine at once; it changes nothing but the picture
		Server_Bounce();
	}
}

void UCOMP_Sports::Server_Bounce_Implementation()
{
	// Who: the owner, on his feet, the basketball in his own hands. How far: it is there. How often: hardly faster than a bounce takes
	const double Now = GetWorld()->GetTimeSeconds();
	const UCOMP_PrisonerInteraction* Hands = Prisoner()->GetInteractionComponent();
	ASportsBall* Ball = Hands->GetHeldBall();
	if (Now < NextBounce || !CanAct() || !Hands->CanPlayBall() || !Ball || Ball->BallType != ESportsBallType::Basketball || AHoopFlight::Of(Prisoner()))
	{
		return;
	}
	NextBounce = Now + 0.3 * FSportsMatchRow::Get(ERYSport::Basketball).BounceSeconds;
	Ball->ServerBounce();
}

void UCOMP_Sports::Server_CallForBall_Implementation()
{
	// Who: a player of a match that is being played, for himself. How far: his team sees it wherever it is. How often: once per CallRest
	const double Now = GetWorld()->GetTimeSeconds();
	const ASportsScoreboard* Board = CanAct() ? ASportsScoreboard::MatchOf(Prisoner()) : nullptr;
	if (Board && Now >= NextCall && Board->GetMatch().Phase == ERYMatchPhase::Playing)
	{
		NextCall = Now + Board->GetRow().CallRest * 0.9;
		Multicast_Call();
	}
}

void UCOMP_Sports::Multicast_Call_Implementation()
{
	CalledAt = GetWorld()->GetTimeSeconds();
	if (StealAnim)
	{
		Prisoner()->PlayOneShot(StealAnim, 1.f); // an arm out: here
	}
}

float UCOMP_Sports::GetContest() const
{
	const ACH_Prisoner* P = Prisoner();
	const ASportsScoreboard* Board = ASportsScoreboard::MatchOf(P);
	if (!Board || Board->GetSport() != ERYSport::Basketball || Board->GetRow().ContestRange <= 0.f)
	{
		return 0.f;
	}
	const FVector Look = FRotator(0.0, P->GetControlRotation().Yaw, 0.0).Vector();
	float Most = 0.f;
	for (const FRYMatchPlayer& Q : Board->GetMatch().Players)
	{
		const ACH_Prisoner* Other = Q.Who ? Cast<ACH_Prisoner>(Q.Who->GetPawn()) : nullptr;
		if (!Other || Other->IsTased() || !Board->AreOpponents(P, Other))
		{
			continue;
		}
		const FVector To = Other->GetActorLocation() - P->GetActorLocation();
		if ((Look | To.GetSafeNormal2D()) > 0.35 && FMath::Abs(To.Z) < 200.0)
		{
			Most = FMath::Max(Most, FMath::GetMappedRangeValueClamped(FVector2f(80.f, Board->GetRow().ContestRange), FVector2f(1.f, 0.f), static_cast<float>(To.Size2D())));
		}
	}
	return Most;
}

// ---------------------------------------------------------------------------------------------------------------------
// G-188: what only his own machine shows: the marks over the others, the way of the shot

void UCOMP_Sports::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	if (!Prisoner()->IsLocallyControlled() || !Prisoner()->IsPlayerControlled())
	{
		if (Marks || PathMesh)
		{
			Mates.Reset();
			TickMarks();
			DrawPath({}, nullptr, FLinearColor::White, 0.f);
		}
		return;
	}
	bool bHand = false;
	ASportsBall* Ball = FindMyBall(bHand);
	bHandPass = bHand;
	if (bBounces && Ball && bHand && !Prisoner()->GetInteractionComponent()->IsWindowOpen() && Ball->BallType == ESportsBallType::Basketball
		&& Prisoner()->GetInteractionComponent()->GetBallCharge() <= 0.f && Ball->GetBounceLeft() < 0.1f)
	{
		TryBounce(Ball);
	}
	if (const double Now = GetWorld()->GetTimeSeconds(); Now >= NextMates)
	{
		NextMates = Now + 0.07;
		FindMates(Ball);
	}
	TickMarks();
	TickPath(Ball, bHand);
}

void UCOMP_Sports::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (Marks)
	{
		Marks->RemoveFromParent();
		Marks = nullptr;
	}
	Super::EndPlay(EndPlayReason);
}

void UCOMP_Sports::TickMarks()
{
	APlayerController* PC = Cast<APlayerController>(Prisoner()->GetController());
	const ASportsScoreboard* Board = PC && PC->IsLocalController() ? ASportsScoreboard::MatchOf(Prisoner()) : nullptr;
	const bool bShow = PC && PC->GetLocalPlayer() && (Mates.Num() > 0 || Board);
	if (bShow && !Marks)
	{
		Marks = CreateWidget<UWBP_SportsMarks>(PC, UWBP_SportsMarks::StaticClass());
		if (Marks)
		{
			Marks->Sports = this;
			Marks->AddToViewport(1);
		}
	}
	else if (!bShow && Marks)
	{
		Marks->RemoveFromParent();
		Marks = nullptr;
	}
}

void UCOMP_Sports::TickPath(const ASportsBall* Ball, bool bHand)
{
	const float Charge = Ball ? Prisoner()->GetInteractionComponent()->GetBallCharge() : 0.f;
	TArray<FVector> Path;
	if (Charge <= 0.f)
	{
		DrawPath(Path, nullptr, FLinearColor::White, 0.f);
		return;
	}
	FVector From = Ball->GetActorLocation(), Velocity;
	if (bHand)
	{
		Ball->GetThrow(Prisoner(), Charge, From, Velocity);
	}
	else
	{
		Velocity = Ball->GetKick(Prisoner(), Charge);
	}
	FHitResult End;
	const bool bEnds = Ball->TracePath(From, Velocity, Prisoner(), Path, End);
	DrawPath(Path, bEnds ? &End : nullptr, bHand ? FLinearColor(1.f, 0.30f, 0.01f) : FLinearColor(1.f, 0.62f, 0.04f), bHand ? 0.f : Ball->BallRadius);
}

void UCOMP_Sports::DrawPath(const TArray<FVector>& Path, const FHitResult* End, const FLinearColor& Color, float Radius)
{
	ShownEnd = Path.Num() > 1 ? Path.Last() : FVector::ZeroVector;
	if (Path.Num() < 2 || !PathMaterial)
	{
		if (PathMesh && PathMesh->IsVisible())
		{
			PathMesh->SetVisibility(false);
		}
		return;
	}
	if (!PathMesh)
	{
		PathMesh = NewObject<UProceduralMeshComponent>(GetOwner(), NAME_None, RF_Transient);
		PathMesh->SetUsingAbsoluteLocation(true);
		PathMesh->SetUsingAbsoluteRotation(true);
		PathMesh->SetUsingAbsoluteScale(true);
		PathMesh->SetupAttachment(GetOwner()->GetRootComponent());
		PathMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		PathMesh->SetCanEverAffectNavigation(false);
		PathMesh->SetCastShadow(false);
		PathMesh->SetOnlyOwnerSee(true);
		PathMesh->RegisterComponent();
		PathLook = UMaterialInstanceDynamic::Create(PathMaterial, this);
	}
	// The same number of points every time, evenly along the way
	constexpr int32 Rings = 36, Sides = 8, Edge = 28, Pole = 10;
	double Length = 0.0, ToTop = 0.0;
	double Top = Path[0].Z;
	for (int32 i = 1; i < Path.Num(); ++i)
	{
		Length += FVector::Dist(Path[i - 1], Path[i]);
		if (Path[i].Z > Top)
		{
			Top = Path[i].Z;
			ToTop = Length;
		}
	}
	const FVector Origin = Path[0];
	const bool bMarks = Radius > 0.f;
	double Skip = FMath::Min(45.0, Length * 0.2); // not in his own face
	if (!bMarks)
	{
		// G-193: only the way down. To his eyes the way up lies on the same line, and he could not tell where the ball ends
		Skip = FMath::Max(Skip, FMath::Min(ToTop, Length * 0.65));
	}
	TArray<FVector> Points, Verts, Normals;
	Points.Reserve(Rings);
	int32 At = 1;
	double Before = 0.0;
	for (int32 r = 0; r < Rings; ++r)
	{
		const double Want = FMath::Lerp(Skip, Length, static_cast<double>(r) / (Rings - 1));
		while (At < Path.Num() - 1 && Before + FVector::Dist(Path[At - 1], Path[At]) < Want)
		{
			Before += FVector::Dist(Path[At - 1], Path[At]);
			++At;
		}
		const double Piece = FMath::Max(0.01, FVector::Dist(Path[At - 1], Path[At]));
		Points.Add(FMath::Lerp(Path[At - 1], Path[At], FMath::Clamp((Want - Before) / Piece, 0.0, 1.0)) - Origin);
	}
	TArray<FVector2D> UVs;
	TArray<FLinearColor> Colors;
	TArray<int32> Triangles;
	const FVector Across = FVector::CrossProduct(FVector::UpVector, Points.Last() - Points[0]).GetSafeNormal();
	const FVector Side = Across.IsNearlyZero() ? FVector::RightVector : Across;
	FVector Eye;
	FRotator Unused;
	Prisoner()->GetActorEyesViewPoint(Eye, Unused);
	for (int32 r = 0; r < Rings; ++r)
	{
		const FVector Way = (Points[FMath::Min(r + 1, Rings - 1)] - Points[FMath::Max(r - 1, 0)]).GetSafeNormal();
		const FVector Up = FVector::CrossProduct(Way, Side).GetSafeNormal();
		const float Part = static_cast<float>(r) / (Rings - 1);
		// The plain line looks equally thin to him all the way
		const double Thick = bMarks ? FMath::Lerp(1.6, 7.0, static_cast<double>(FMath::Sqrt(Part))) : FMath::Clamp(FVector::Dist(Eye, Origin + Points[r]) * 0.0024, 0.45, 6.0);
		for (int32 s = 0; s < Sides; ++s)
		{
			const double Angle = UE_DOUBLE_TWO_PI * s / Sides;
			const FVector Out = Side * FMath::Cos(Angle) + Up * FMath::Sin(Angle);
			Verts.Add(Points[r] + Out * Thick);
			Normals.Add(Out);
			UVs.Add(FVector2D(bMarks ? Part * Length / 100.0 : 0.0, static_cast<double>(s) / Sides)); // at 0 no light runs along it
			Colors.Add(FLinearColor(1.f, 1.f, 1.f, FMath::Min(1.f, 0.15f + Part * 5.f)));
			if (r + 1 < Rings)
			{
				const int32 A = r * Sides + s, B = r * Sides + (s + 1) % Sides;
				Triangles.Append({ A, B, A + Sides, B, B + Sides, A + Sides });
			}
		}
	}
	// Where it comes down: a ring round the place, as wide as the ball and a little more
	const int32 First = Verts.Num();
	const FVector Up = End ? End->ImpactNormal.GetSafeNormal() : FVector::UpVector;
	const FVector Middle = (End ? FVector(End->ImpactPoint) + Up * 2.0 : Path.Last()) - Origin;
	FVector X, Y;
	Up.FindBestAxisVectors(X, Y);
	for (int32 e = 0; e < Edge; ++e)
	{
		const double Angle = UE_DOUBLE_TWO_PI * e / Edge;
		const FVector Out = X * FMath::Cos(Angle) + Y * FMath::Sin(Angle);
		for (const double R : { 0.0, Radius * 1.25, Radius * 1.25, Radius * 1.6 })
		{
			Verts.Add(Middle + Out * R);
			Normals.Add(Up);
			UVs.Add(FVector2D::ZeroVector);
			Colors.Add(FLinearColor(1.f, 1.f, 1.f, !End || !bMarks ? 0.f : R > 0.0 ? 1.f : 0.25f));
		}
		const int32 A = First + e * 4, B = First + ((e + 1) % Edge) * 4;
		Colors[A + 1].A = End && bMarks ? 0.4f : 0.f;
		Triangles.Append({ A, A + 1, B + 1, A + 2, A + 3, B + 3, A + 2, B + 3, B + 2 });
	}
	// ... and a clear pole on it, seen from the other end of the field too; not on a wall
	const bool bPole = bMarks && End && Up.Z > 0.6;
	const int32 Foot = Verts.Num();
	for (int32 e = 0; e < Pole; ++e)
	{
		const double Angle = UE_DOUBLE_TWO_PI * e / Pole;
		const FVector Out(FMath::Cos(Angle), FMath::Sin(Angle), 0.0);
		for (const double Height : { 0.0, 190.0 })
		{
			Verts.Add(Middle + (bPole ? Out * 7.0 + FVector(0.0, 0.0, Height) : FVector::ZeroVector));
			Normals.Add(Out);
			UVs.Add(FVector2D::ZeroVector);
			Colors.Add(FLinearColor(1.f, 1.f, 1.f, bPole && Height <= 0.0 ? 1.f : 0.f));
		}
		const int32 A = Foot + e * 2, B = Foot + ((e + 1) % Pole) * 2;
		Triangles.Append({ A, B, A + 1, B, B + 1, A + 1 });
	}
	PathMesh->SetWorldLocation(Origin);
	const TArray<FVector2D> None;
	const TArray<FProcMeshTangent> NoTangents;
	if (PathMesh->GetNumSections() == 0)
	{
		PathMesh->CreateMeshSection_LinearColor(0, Verts, Triangles, Normals, UVs, None, None, None, Colors, NoTangents, false);
		PathMesh->SetMaterial(0, PathLook);
	}
	else
	{
		PathMesh->UpdateMeshSection_LinearColor(0, Verts, Normals, UVs, None, None, None, Colors, NoTangents);
	}
	PathLook->SetVectorParameterValue(TEXT("Color"), Color);
	PathLook->SetScalarParameterValue(TEXT("Opacity"), bMarks ? 0.6f : 1.f);
	if (!PathMesh->IsVisible())
	{
		PathMesh->SetVisibility(true);
	}
}
