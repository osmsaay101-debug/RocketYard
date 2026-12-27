#include "Escape/RocketFitSpot.h"

#include "AI_And_Events/WatchRules.h"
#include "Components/BoxComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RY_PersistTypes.h"
#include "Engine/World.h"
#include "Escape/RocketFitRules.h"
#include "Escape/RocketFitView.h"
#include "Escape/RocketHush.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Tactile/RYTactileComponent.h"

namespace RocketFitSpot
{
	/** Angle round the rocket (0 = +X, 90 = the door), how far from its middle and how high (cm): docs/tasarim/roket_teslimat_g216.md */
	struct FPlace { float Angle, Far, Up; const TCHAR* Words; };
	const FPlace Places[ARocketSiteBase::PartCount] = {
		{ 135.f, 300.f, 120.f, TEXT("yerde, roketin sol önünde") },
		{ 90.f, 200.f, 150.f, TEXT("yerde, kapının altında") },
		{ 90.f, 214.f, 262.f, TEXT("iskelenin 1. katında, kapının önünde") },
		{ 135.f, 182.f, 590.f, TEXT("iskelenin 2. katında, sol önde") },
		{ 90.f, 118.f, 800.f, TEXT("iskelenin 3. katında, önde") },
		{ 90.f, 205.f, 345.f, TEXT("iskelenin 1. katında, kapıda") },
		{ 255.f, 215.f, 345.f, TEXT("iskelenin 1. katında, arkada") },
		{ 62.f, 222.f, 300.f, TEXT("iskelenin 1. katında, sağ önde") },
		{ 180.f, 292.f, 340.f, TEXT("iskelenin 1. katında, solda") },
		{ 90.f, 130.f, 85.f, TEXT("yerde, roketin altında") },
		{ 90.f, 40.f, 305.f, TEXT("roketin içinde, ortada") },
		{ 180.f, 285.f, 95.f, TEXT("yerde, roketin solunda") } };

	constexpr double HandScale = 1.8;    // cm on the board for one step of the look
	constexpr double GripMin = 3.2, GripMax = 7.0; // how far from the middle of a thing the hand goes that turns it
	constexpr double KeepInterval = 0.25, PulseInterval = 0.25; // s: the others see the work at most this often
	constexpr float ViewFov = 64.f;
	const FVector2D ViewArea(33.5, 21.0);
	constexpr double Nearest = 56.0, ViewFollows = 0.10;
	constexpr double PulseRadius = 2500.0;
}

ARocketFitSpot::ARocketFitSpot()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	SetNetUpdateFrequency(10.f);
	PrimaryActorTick.bCanEverTick = true;

	Touch = CreateDefaultSubobject<UBoxComponent>(TEXT("Touch"));
	RootComponent = Touch;
	Touch->SetMobility(EComponentMobility::Movable);
	Touch->SetBoxExtent(FVector(9.f, 36.f, 22.f));
	Touch->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Touch->SetCollisionObjectType(ECC_WorldDynamic);
	Touch->SetCollisionResponseToAllChannels(ECR_Ignore);
	Touch->SetCollisionResponseToChannel(ECC_Visibility, ECR_Block); // only the look finds it
	Touch->SetCanEverAffectNavigation(false);
	Touch->SetGenerateOverlapEvents(false);
}

void ARocketFitSpot::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ARocketFitSpot, Site);
	DOREPLIFETIME(ARocketFitSpot, Number);
	DOREPLIFETIME(ARocketFitSpot, Fit);
	DOREPLIFETIME(ARocketFitSpot, Worker);
	DOREPLIFETIME(ARocketFitSpot, Pulse);
}

FTransform ARocketFitSpot::PlaceOnRocket(int32 Number)
{
	const RocketFitSpot::FPlace& P = RocketFitSpot::Places[FMath::Clamp(Number - 1, 0, ARocketSiteBase::PartCount - 1)];
	const FRotator Out(0.f, P.Angle, 0.f);
	return FTransform(Out, Out.Vector() * P.Far + FVector(0.0, 0.0, P.Up));
}

const TCHAR* ARocketFitSpot::WhereWords(int32 Number)
{
	return RocketFitSpot::Places[FMath::Clamp(Number - 1, 0, ARocketSiteBase::PartCount - 1)].Words;
}

void ARocketFitSpot::ServerSetup(ARocketSiteBase* InSite, int32 InNumber)
{
	Site = InSite;
	Number = static_cast<uint8>(InNumber);
}

void ARocketFitSpot::BeginPlay()
{
	Super::BeginPlay();
	Refresh();
}

void ARocketFitSpot::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority())
	{
		if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player.Get()); Tactile && Tactile->IsWorkingAt(this))
		{
			Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // nobody is left at a place that is gone
		}
	}
	if (IsValid(View))
	{
		View->Destroy();
	}
	Super::EndPlay(EndPlayReason);
}

bool ARocketFitSpot::IsOpen() const
{
	return Site && !Site->bHasLaunched && Site->IsPartOpen(Number);
}

bool ARocketFitSpot::IsNear(const ACH_Prisoner* Who) const
{
	return Who && FVector::Dist(Who->GetActorLocation(), GetActorLocation()) <= TactileRange() && FMath::Abs(Who->GetActorLocation().Z - GetActorLocation().Z) < 170.0;
}

// ---------------------------------------------------------------------------------------------------------- server

void ARocketFitSpot::Interact_Implementation(AController* Interactor)
{
	// Who: an awake prisoner on his feet, by the pawn's own controller. How far: Server_TryInteract's own trace and IsNear. How often: the site's clock
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	const ACH_Prisoner* Who = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!HasAuthority() || !Who || Who->IsTased() || Who->IsSeated() || Who->GetCarriedActor() || !IsOpen() || !IsNear(Who) || Site->WasUsedJustNow(PC))
	{
		return;
	}
	if (!Fit.bHung)
	{
		if (!Site->HasFreeParts(PC))
		{
			const FName Part = ARocketSiteBase::GetPartAt(Number);
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Buraya %s takılacak. %s"), *ARocketSiteBase::GetPartLabel(Part),
				Site->HasPartReady(Part) ? TEXT("Mağaradaki yükten getir.") : Site->IsPartOrdered(Part) ? TEXT("Helikopterle gelecek.") : TEXT("Kara Borsa'dan sipariş et."))), ENotifySeverity::Info);
			return;
		}
		ServerHang(); // G-13: the admin with everything needs no load
	}
	ServerBeginWork(PC);
}

void ARocketFitSpot::ServerHang()
{
	if (HasAuthority() && !Fit.bHung)
	{
		Fit.bHung = true;
		Fit.Work.Reset();
		Refresh();
		ForceNetUpdate();
	}
}

void ARocketFitSpot::ServerBeginWork(APC_PrisonerController* PC)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC);
	if (!HasAuthority() || !Tactile || !Fit.bHung || !IsOpen() || Tactile->IsWorkingAt(this))
	{
		return;
	}
	if (const APC_PrisonerController* Other = Player.Get(); Other && Other != PC)
	{
		if (const URYTactileComponent* His = URYTactileComponent::FindFor(Other); His && His->IsWorkingAt(this))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Burada %s çalışıyor. Sen başka parça tak."), Other->PlayerState ? *Other->PlayerState->GetPlayerName() : TEXT("biri"))), ENotifySeverity::Info);
			return;
		}
	}
	// Taken before the session begins: it may end at once (a window is up on the player's machine)
	Player = PC;
	Worker = Cast<ACH_Prisoner>(PC->GetPawn());
	ServerGame.Reset();
	WorkStart = FPlatformTime::Seconds();
	bTakeNextGame = true; // the session makes the server's copy of the work first
	const bool bBegan = Tactile->ServerBeginSession(this);
	bTakeNextGame = false;
	if (!bBegan)
	{
		ServerGame.Reset();
		Player.Reset();
		Worker = nullptr;
	}
	ForceNetUpdate();
	Refresh();
}

void ARocketFitSpot::Params(TArray<float>& Out) const
{
	// RYFit::EParam
	Out = { static_cast<float>(Site ? Site->GetFitLook() : 0) };
	for (const uint8 V : Fit.Work)
	{
		Out.Add(V);
	}
}

void ARocketFitSpot::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	Params(Out);
}

void ARocketFitSpot::KeepWork(bool bLast)
{
	const double Now = FPlatformTime::Seconds();
	if (!ServerGame || (!bLast && Now - LastKept < RocketFitSpot::KeepInterval))
	{
		return;
	}
	LastKept = Now;
	std::vector<uint8_t> Kept;
	ServerGame->Keep(Kept);
	const TArray<uint8> New(Kept.data(), static_cast<int32>(Kept.size()));
	if (New != Fit.Work)
	{
		Fit.Work = New;
		Refresh(); // the listen-server host gets no OnRep
	}
	if (bLast)
	{
		ServerGame.Reset();
	}
}

void ARocketFitSpot::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !PC || Player.Get() != PC || !IsOpen())
	{
		return;
	}
	int32 Kind = INDEX_NONE;
	switch (Event.Id)
	{
	case RYFit::EvSlip:
		Site->ServerNoise(FWatchRulesRow::Get().RocketMiss);
		Kind = RYFit::NumKnocks;
		break;
	case RYFit::EvKnock:
		Kind = FMath::Clamp(FMath::RoundToInt32(Event.A), 0, RYFit::NumKnocks - 1);
		// clicks and wet foam are nearly nothing, a hammer is heard
		Site->ServerNoise(Kind == RYFit::KnClick || Kind == RYFit::KnWet || Kind == RYFit::KnRatchet ? FRocketCrewRow::Get().TurnNoise : FWatchRulesRow::Get().RocketWork);
		break;
	case RYFit::EvDone:
		// The part goes on now, whoever watches the rocket sees it; leaving early takes nothing back
		Site->FitPart(PC, Number);
		return;
	default:
		break;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Kind != INDEX_NONE && Now - LastPulse >= RocketFitSpot::PulseInterval)
	{
		LastPulse = Now;
		Pulse.Kind = static_cast<uint8>(Kind);
		++Pulse.Count;
		OnRep_Pulse(); // the listen-server host gets no OnRep
	}
}

void ARocketFitSpot::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	// an old worker's late end must not free the place under the next one
	if (HasAuthority() && Player.Get() == PC)
	{
		KeepWork(true);
		Player.Reset();
		Worker = nullptr;
		Refresh();
		ForceNetUpdate();
	}
}

bool ARocketFitSpot::IsLoudSince(double Since) const
{
	return ServerGame && IsValid(Worker) && ServerGame->IsLoud() && WorkStart + ServerGame->Time() >= Since;
}

void ARocketFitSpot::ServerSetback()
{
	APC_PrisonerController* PC = Player.Get();
	if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC); Tactile && Tactile->IsWorkingAt(this))
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // notes down how far he was
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Ürktün, son yaptığın söküldü.")), ENotifySeverity::Danger);
	}
	std::vector<uint8_t> Work(Fit.Work.GetData(), Fit.Work.GetData() + Fit.Work.Num());
	RYFit::Setback(Number, Work);
	Fit.Work = TArray<uint8>(Work.data(), static_cast<int32>(Work.size()));
	Refresh();
	ForceNetUpdate();
}

void ARocketFitSpot::Save(FRYSavedFit& Out) const
{
	Out.Number = Number;
	Out.Work = Fit.Work;
	if (ServerGame)
	{
		std::vector<uint8_t> Kept;
		ServerGame->Keep(Kept);
		Out.Work = TArray<uint8>(Kept.data(), static_cast<int32>(Kept.size()));
	}
}

void ARocketFitSpot::ApplyLoaded(const FRYSavedFit& In)
{
	if (HasAuthority())
	{
		Fit.bHung = true;
		Fit.Work = In.Work;
		Refresh();
		ForceNetUpdate();
	}
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketFitSpot::Refresh()
{
	const bool bOpen = IsOpen();
	Touch->SetCollisionEnabled(bOpen ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
	const bool bShows = (bOpen && Fit.bHung) || bWorksHere;
	if (!bShows)
	{
		if (IsValid(View))
		{
			View->Destroy();
			View = nullptr;
		}
		return;
	}
	if (!URYTactileFX::ShowsCosmetics(this) || !GetWorld() || Number == 0)
	{
		return;
	}
	if (!IsValid(View))
	{
		FActorSpawnParameters Spawn;
		Spawn.Owner = this;
		Spawn.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Spawn.ObjectFlags |= RF_Transient;
		View = GetWorld()->SpawnActor<ARocketFitView>(ARocketFitView::StaticClass(), GetActorTransform(), Spawn);
		if (View && Site)
		{
			View->SetNoise(Site->GetNoise(), false);
		}
	}
	if (View && !bWorksHere)
	{
		// the others: the same rules, stopped where the server says they are
		TSharedPtr<RYFit::FGame> Still(RYFit::MakeGame(Number).release());
		TArray<float> With;
		Params(With);
		Still->Start(1, std::vector<float>(With.GetData(), With.GetData() + With.Num()));
		View->ShowOthers(Still);
	}
}

void ARocketFitSpot::ShowNoise(float Loud, bool bJump)
{
	if (IsValid(View))
	{
		View->SetNoise(Loud, bJump && (bWorksHere || ShowsHere()));
	}
}

void ARocketFitSpot::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority() || !Player.IsValid(false))
	{
		if (HasAuthority() && Worker)
		{
			Worker = nullptr; // he left the game
			ServerGame.Reset();
			Refresh();
		}
		return;
	}
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player.Get());
	if (!Tactile || !Tactile->IsWorkingAt(this))
	{
		TactileServerEnded(Player.Get(), ERYTactileEndReason::Interrupted); // the session ended somewhere else
		return;
	}
	if (!IsOpen() && ServerGame && !ServerGame->IsDone())
	{
		Tactile->ServerEndSession(ERYTactileEndReason::Interrupted); // the part went on in another way meanwhile
		return;
	}
	KeepWork(false);
}

FText ARocketFitSpot::GetInteractPrompt_Implementation() const
{
	const FName Part = ARocketSiteBase::GetPartAt(Number);
	const FString Label = ARocketSiteBase::GetPartLabel(Part);
	if (!IsOpen())
	{
		return FText::GetEmpty();
	}
	if (IsValid(Worker))
	{
		return FText::FromString(FString::Printf(TEXT("%s takılıyor"), *Label));
	}
	const APC_PrisonerController* Local = GetWorld() ? Cast<APC_PrisonerController>(GetWorld()->GetFirstPlayerController()) : nullptr;
	if (Fit.bHung || Site->HasFreeParts(Local))
	{
		return FText::FromString(FString::Printf(TEXT("[E] %s: tak"), *Label));
	}
	return FText::FromString(FString::Printf(TEXT("%s buraya takılacak"), *Label));
}

bool ARocketFitSpot::ShowsHere() const
{
	// A player who just joined gets the counts with the actor itself: that is no work being done now
	const UWorld* World = GetWorld();
	const APlayerController* Local = World && URYTactileFX::ShowsCosmetics(this) && (HasAuthority() || GetGameTimeSinceCreation() > 1.f) ? World->GetFirstPlayerController() : nullptr;
	if (!Local || bWorksHere)
	{
		return false; // the worker sees and hears his own copy of the work
	}
	FVector ViewLoc;
	FRotator ViewRot;
	Local->GetPlayerViewPoint(ViewLoc, ViewRot);
	return FVector::DistSquared(ViewLoc, GetActorLocation()) < FMath::Square(RocketFitSpot::PulseRadius);
}

void ARocketFitSpot::OnRep_Pulse()
{
	if (IsValid(View) && ShowsHere())
	{
		View->GamePulse(Pulse.Kind);
	}
}

// ---------------------------------------------------------------------------------------------------------- the worker's machine

TSharedPtr<FRYTaskLogic> ARocketFitSpot::MakeHandGame() const
{
	TSharedPtr<RYFit::FGame> Game(RYFit::MakeGame(Number).release());
	if (bTakeNextGame)
	{
		bTakeNextGame = false;
		ServerGame = Game;
	}
	return Game;
}

void ARocketFitSpot::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	bWorksHere = true;
	Hand = FVector2D::ZeroVector;
	NoteSeconds = 0.f;
	Refresh();
}

void ARocketFitSpot::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	bWorksHere = false;
	Refresh();
}

bool ARocketFitSpot::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	using namespace RocketFitSpot;
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	const RYFit::FGame* Game = Tactile ? static_cast<const RYFit::FGame*>(Tactile->GetLocalTask()) : nullptr;
	if (!Game)
	{
		return true;
	}
	Hand += Move * HandScale;
	double X = 0, Y = 0;
	if (Game->Hub(X, Y))
	{
		// it turns something: never far from its middle, never on it
		const FVector2D Middle(X, Y), Arm = Hand - Middle;
		const double Length = Arm.Size();
		Hand = Length < 0.1 ? Middle + FVector2D(GripMin, 0.0) : Middle + Arm * (FMath::Clamp(Length, GripMin, GripMax) / Length);
	}
	Hand.X = FMath::Clamp(Hand.X, -RYFit::FGame::HalfWide, RYFit::FGame::HalfWide);
	Hand.Y = FMath::Clamp(Hand.Y, -RYFit::FGame::HalfHigh, RYFit::FGame::HalfHigh);
	return true;
}

void ARocketFitSpot::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	int32 Id = 0;
	switch (Action)
	{
	case ERYTactileAction::Press: Id = RYFit::InDown; break;
	case ERYTactileAction::Release: Id = RYFit::InUp; break;
	case ERYTactileAction::AltPress: Id = RYFit::InAltDown; break;
	case ERYTactileAction::AltRelease: Id = RYFit::InAltUp; break;
	default: break;
	}
	if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner); Tactile && Id != 0)
	{
		Tactile->LocalTaskInput(Id, FMath::RoundToInt32(Hand.X * 100.0), FMath::RoundToInt32(Hand.Y * 100.0));
	}
}

double ARocketFitSpot::ViewDistance(const FVector2D& Seen)
{
	return FRocketFraming::Distance(RocketFitSpot::ViewArea, Seen, RocketFitSpot::Nearest);
}

void ARocketFitSpot::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	using namespace RocketFitSpot;
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile)
	{
		return;
	}
	Tactile->LocalTaskAim(RYFit::InAim, FMath::RoundToInt32(Hand.X * 100.0), FMath::RoundToInt32(Hand.Y * 100.0));
	const RYFit::FGame* Game = static_cast<const RYFit::FGame*>(Tactile->GetLocalTask());
	NoteSeconds = FMath::Max(0.f, NoteSeconds - DeltaSeconds);
	if (Game && IsValid(View))
	{
		View->ShowWorker(*Game, DeltaSeconds);
	}
	// the view: straight before the board, leaning a little after the hand
	const FVector2D Lean = Hand * ViewFollows;
	const FTransform& Here = GetActorTransform();
	const FVector From = Here.TransformPosition(FVector(ViewDistance(FRocketFraming::OnScreenOf(Tactile, ViewFov)), -Lean.X * 0.5, Lean.Y * 0.5 + 2.0));
	const FVector To = Here.TransformPosition(FVector(0.0, -Lean.X, Lean.Y));
	Tactile->LocalHoldCloseUp(From, (To - From).Rotation(), ViewFov);
}

void ARocketFitSpot::HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (IsValid(View) && Prisoner)
	{
		FString Text;
		ERYTactileHudTone Tone = ERYTactileHudTone::Neutral;
		View->GameEvent(Prisoner, Event, static_cast<const RYFit::FGame&>(Logic), Text, Tone);
		if (!Text.IsEmpty())
		{
			Note = Text;
			NoteTone = Tone;
			NoteSeconds = 1.6f;
		}
	}
}

bool ARocketFitSpot::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Local);
	const RYFit::FGame* Game = Tactile ? static_cast<const RYFit::FGame*>(Tactile->GetLocalTask()) : nullptr;
	Out.bThin = true;
	if (!Game)
	{
		return true;
	}
	FString Status;
	ARocketFitView::GameHud(*Game, Out, Status);
	Out.Controls.Emplace(FText::FromString(TEXT("E")), FText::FromString(TEXT("Bırak")));
	if (NoteSeconds > 0.f)
	{
		Status = Note;
		Out.StatusTone = NoteTone;
	}
	if (Site && Site->IsHushed())
	{
		Status = TEXT("Sus! Kıpırdama.");
		Out.StatusTone = ERYTactileHudTone::Warn;
	}
	Out.Status = FText::FromString(Status);
	return true;
}

// ---------------------------------------------------------------------------------------------------------- pictures

FTransform ARocketFitSpot::Debug_PoseGame(UObject* WorldContext, int32 GameNumber, int32 Look, float Seconds, float ScreenAspect, const FTransform& Where)
{
	UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr;
	const std::unique_ptr<RYFit::FGame> Game = RYFit::MakeGame(GameNumber);
	if (!World || !Game)
	{
		return Where;
	}
	Game->Start(1, { static_cast<float>(Look) });
	for (int32 Steps = FMath::RoundToInt32(Seconds * 60.f); Steps > 0 && Game->Outcome == 0; --Steps)
	{
		Game->Step();
		std::vector<FRYTaskInput> Moves;
		Game->Bot(Moves);
		for (FRYTaskInput& In : Moves)
		{
			In.Step = Game->StepIndex;
			Game->Input(In);
		}
		Game->Events.clear();
	}
	ARocketFitView* View = World->SpawnActor<ARocketFitView>(ARocketFitView::StaticClass(), Where);
	for (int32 i = 0; View && i < 40; ++i)
	{
		View->ShowWorker(*Game, 1.f / 60.f);
	}
	const FVector From(ViewDistance(FRocketFraming::HalfView(RocketFitSpot::ViewFov, ScreenAspect, true)), 0.0, 2.0);
	return FTransform((-From).Rotation(), From) * Where;
}
