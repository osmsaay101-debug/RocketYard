#include "Tactile/RYTactileComponent.h"

#include "Camera/CameraComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInterface.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerTools.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/WBP_TaskScreen.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	/** The clock of the 2D task screens. Not the world's time: that one is cut short in a long hitch while the player's
	 *  screen runs on, and every later input would be judged too early */
	double TaskClock()
	{
		return FPlatformTime::Seconds();
	}
}

FVector IRYTactileStation::TactileAnchor() const
{
	const AActor* Self = Cast<AActor>(this);
	return Self ? Self->GetActorLocation() : FVector::ZeroVector;
}

URYTactileComponent::URYTactileComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.bStartWithTickEnabled = true;
	SetIsReplicatedByDefault(true);
}

void URYTactileComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(URYTactileComponent, ActiveStation);
	DOREPLIFETIME_CONDITION(URYTactileComponent, StationFeel, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(URYTactileComponent, StationProgress, COND_OwnerOnly);
	DOREPLIFETIME_CONDITION(URYTactileComponent, StationPrivate, COND_OwnerOnly);
}

void URYTactileComponent::ServerSetPrivate(const TArray<uint8>& Private)
{
	if (GetOwner() && GetOwner()->HasAuthority() && ActiveStation && StationPrivate != Private)
	{
		StationPrivate = Private;
		GetOwner()->ForceNetUpdate();
	}
}

void URYTactileComponent::LocalSendChoice(AActor* InStation, int32 Choice)
{
	if (InStation)
	{
		Server_StationChoice(InStation, Choice);
	}
}

void URYTactileComponent::Server_StationChoice_Implementation(AActor* InStation, int32 Choice)
{
	if (!ServerTaskAllowed(InStation))
	{
		return;
	}
	if (TaskInputBudget < 1.0)
	{
		++DroppedInputs;
		return;
	}
	TaskInputBudget -= 1.0;
	Station()->TactileServerChoice(ServerController(), Choice);
}

void URYTactileComponent::LocalSendLayout(AActor* InStation, const TArray<uint8>& Layout)
{
	if (InStation && Layout.Num() > 0 && Layout.Num() <= LayoutMax)
	{
		Server_StationLayout(InStation, Layout);
	}
}

void URYTactileComponent::Server_StationLayout_Implementation(AActor* InStation, const TArray<uint8>& Layout)
{
	if (!ServerTaskAllowed(InStation))
	{
		return;
	}
	if (TaskInputBudget < 5.0 || Layout.Num() == 0 || Layout.Num() > LayoutMax)
	{
		++DroppedInputs;
		return;
	}
	TaskInputBudget -= 5.0;
	Station()->TactileServerLayout(ServerController(), Layout);
}

void URYTactileComponent::ServerSetFeel(uint8 Feel, uint8 Progress)
{
	if (GetOwner() && GetOwner()->HasAuthority())
	{
		StationFeel = Feel;
		StationProgress = Progress;
	}
}

ACH_Prisoner* URYTactileComponent::Prisoner() const
{
	return Cast<ACH_Prisoner>(GetOwner());
}

APC_PrisonerController* URYTactileComponent::ServerController() const
{
	const ACH_Prisoner* P = Prisoner();
	APC_PrisonerController* PC = P ? Cast<APC_PrisonerController>(P->GetController()) : nullptr;
	return PC ? PC : SessionController.Get();
}

IRYTactileStation* URYTactileComponent::Station() const
{
	return IsValid(ActiveStation) ? Cast<IRYTactileStation>(ActiveStation) : nullptr;
}

URYTactileComponent* URYTactileComponent::FindFor(const AActor* PawnOrController)
{
	if (const AController* C = Cast<AController>(PawnOrController))
	{
		PawnOrController = C->GetPawn();
	}
	return PawnOrController ? PawnOrController->FindComponentByClass<URYTactileComponent>() : nullptr;
}

FRYTactileAim URYTactileComponent::GetAim() const
{
	FRYTactileAim Aim;
	const ACH_Prisoner* P = Prisoner();
	if (!P)
	{
		return Aim;
	}
	const UCameraComponent* Cam = P->FindComponentByClass<UCameraComponent>();
	for (UActorComponent* C : P->GetComponents())
	{
		if (UCameraComponent* Camera = Cast<UCameraComponent>(C))
		{
			if (Camera->GetFName() == TEXT("FirstPersonCamera"))
			{
				Cam = Camera;
				break;
			}
		}
	}
	Aim.ViewLoc = Cam ? Cam->GetComponentLocation() : P->GetPawnViewLocation();
	const AController* C = P->GetController();
	Aim.ViewRot = C ? C->GetControlRotation() : P->GetBaseAimRotation();
	Aim.ViewDir = Aim.ViewRot.Vector();
	return Aim;
}

// ---------------------------------------------------------------------------------------------------------- server

bool URYTactileComponent::ServerBeginSession(AActor* InStation)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || !IsValid(InStation) || !Cast<IRYTactileStation>(InStation))
	{
		return false;
	}
	if (const ACH_Prisoner* Who = Prisoner())
	{
		if (Who->IsTased() || !Who->GetController())
		{
			return false; // a stunned or abandoned prisoner starts nothing
		}
	}
	if (ActiveStation == InStation && ServerTask)
	{
		return false; // already at its screen
	}
	if (ActiveStation && ActiveStation != InStation)
	{
		ServerEndSession(ERYTactileEndReason::Interrupted);
	}
	ActiveStation = InStation;
	StationFeel = StationProgress = 0;
	StationPrivate.Reset();
	bServerPrimaryHeld = false;
	bServerAltHeld = false;
	ServerPrimaryPressTime = 0.0;
	LastServerInputTime = -1.0;
	LastServerAltInputTime = -1.0;
	RangeCheckTimer = 0.f;
	SessionController = ServerController();
	ServerDropTask();
	GetOwner()->ForceNetUpdate();
	OnRep_ActiveStation(); // the listen-server host gets no OnRep
	ServerBeginTask();
	return ActiveStation == InStation; // the host's own screen may have refused at once
}

void URYTactileComponent::ServerEndSession(ERYTactileEndReason Reason)
{
	if (!GetOwner() || !GetOwner()->HasAuthority() || !ActiveStation)
	{
		return;
	}
	AActor* Old = ActiveStation;
	IRYTactileStation* OldStation = Cast<IRYTactileStation>(Old);
	APC_PrisonerController* Who = ServerController();
	ActiveStation = nullptr;
	SessionController.Reset(); // (the station may begin another session from the calls below)
	ServerDropTask();
	bServerPrimaryHeld = false;
	bServerAltHeld = false;
	ServerPrimaryPressTime = 0.0;
	StationFeel = StationProgress = 0;
	StationPrivate.Reset();
	GetOwner()->ForceNetUpdate();
	OnRep_ActiveStation();
	if (OldStation && IsValid(Old))
	{
		OldStation->TactileServerEnded(Who, Reason);
	}
}

bool URYTactileComponent::ServerAcceptInput(AActor* InStation, ERYTactileAction Action)
{
	// Who: only the owner (RPC on its own pawn), only for the station it works at
	if (!InStation || InStation != ActiveStation || !Station())
	{
		return false;
	}
	const ACH_Prisoner* P = Prisoner();
	if (!P || P->IsTased())
	{
		ServerEndSession(ERYTactileEndReason::Interrupted);
		return false;
	}
	// How far: the server's own measure from the station's anchor
	if (FVector::Dist(P->GetActorLocation(), Station()->TactileAnchor()) > Station()->TactileRange() + RangeSlack)
	{
		ServerEndSession(ERYTactileEndReason::TooFar);
		return false;
	}
	// How often: presses closer than MinInputInterval are dropped; a release always counts (no stuck button)
	const double Now = GetWorld()->GetTimeSeconds();
	const bool bIsRelease = Action == ERYTactileAction::Release || Action == ERYTactileAction::AltRelease;
	if (bIsRelease)
	{
		return true;
	}
	// the two buttons have their own pace (tension then a push a moment later is normal)
	double& Last = Action == ERYTactileAction::AltPress ? LastServerAltInputTime : LastServerInputTime;
	if (Last >= 0.0 && Now - Last < MinInputInterval)
	{
		++DroppedInputs;
		return false;
	}
	Last = Now;
	return true;
}

void URYTactileComponent::Server_TactileInput_Implementation(AActor* InStation, ERYTactileAction Action)
{
	if (static_cast<uint8>(Action) > static_cast<uint8>(ERYTactileAction::Cancel))
	{
		return; // not an action a real client sends
	}
	if (Action == ERYTactileAction::Cancel)
	{
		Server_TactileEnd_Implementation(InStation);
		return;
	}
	if (!ServerAcceptInput(InStation, Action))
	{
		return;
	}
	switch (Action)
	{
	case ERYTactileAction::Press:
		if (bServerPrimaryHeld)
		{
			return; // a second press without a release
		}
		bServerPrimaryHeld = true;
		ServerPrimaryPressTime = GetWorld()->GetTimeSeconds();
		break;
	case ERYTactileAction::Release:
		if (!bServerPrimaryHeld)
		{
			return;
		}
		bServerPrimaryHeld = false;
		break;
	case ERYTactileAction::AltPress:
		if (bServerAltHeld)
		{
			return;
		}
		bServerAltHeld = true;
		break;
	case ERYTactileAction::AltRelease:
		if (!bServerAltHeld)
		{
			return;
		}
		bServerAltHeld = false;
		break;
	default:
		break;
	}
	if (IRYTactileStation* S = Station())
	{
		S->TactileServerInput(ServerController(), Action, GetAim());
	}
	if (Action == ERYTactileAction::Release)
	{
		ServerPrimaryPressTime = 0.0;
	}
}

void URYTactileComponent::Server_TactileEnd_Implementation(AActor* InStation)
{
	if (InStation && InStation == ActiveStation)
	{
		if (ServerTask)
		{
			// the server's copy waits behind for late inputs: run what the player already saw (a hit that just landed,
			// the mistake that broke the pick) before the leave counts
			ServerAdvanceTask(static_cast<int32>((TaskClock() - ServerTaskStart) / FRYTaskLogic::Dt));
			if (InStation != ActiveStation || !ServerTask)
			{
				return; // the game ended on the way
			}
		}
		ServerEndSession(ERYTactileEndReason::Cancelled);
	}
}

// ---------------------------------------------------------------------------------------------------------- tick

void URYTactileComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);

	ACH_Prisoner* P = Prisoner();
	if (!P)
	{
		return;
	}

	// Server: the station still there, the prisoner awake and near it (checked a few times a second)
	if (P->HasAuthority() && ActiveStation && IsValid(ActiveStation) && (P->IsTased() || !P->GetController()))
	{
		ServerEndSession(ERYTactileEndReason::Interrupted); // at once: no work done in the moment after a taser hit
	}
	if (P->HasAuthority() && ActiveStation)
	{
		RangeCheckTimer -= DeltaTime;
		if (RangeCheckTimer <= 0.f)
		{
			RangeCheckTimer = 0.2f;
			if (!IsValid(ActiveStation) || !Station())
			{
				ActiveStation = nullptr;
				ServerDropTask();
				bServerPrimaryHeld = bServerAltHeld = false;
				StationFeel = StationProgress = 0;
				StationPrivate.Reset();
				SessionController.Reset();
				GetOwner()->ForceNetUpdate();
				OnRep_ActiveStation();
			}
			else if (P->IsTased() || !P->GetController())
			{
				// tased, or the player left (disconnect / unpossess): the station must let go of them
				ServerEndSession(ERYTactileEndReason::Interrupted);
			}
			else if (FVector::Dist(P->GetActorLocation(), Station()->TactileAnchor()) > Station()->TactileRange() + RangeSlack)
			{
				ServerEndSession(ERYTactileEndReason::TooFar);
			}
		}
	}

	if (P->HasAuthority() && ServerTask)
	{
		ServerRunTask();
	}

	// Owning client: the station's local cosmetics and the held prop
	if (P->IsLocallyControlled())
	{
		LocalTime += DeltaTime;
		if (HitStopRemaining > 0.f)
		{
			HitStopRemaining = FMath::Max(0.f, HitStopRemaining - DeltaTime);
		}
		if (AActor* S = LocalStation.Get())
		{
			if (IRYTactileStation* TS = Cast<IRYTactileStation>(S))
			{
				TS->TactileLocalTick(P, DeltaTime, GetAim());
			}
		}
		else if (bLocalSessionOpen)
		{
			LocalBeginOrEnd(); // the station is gone (e.g. a find pulled out of the wall): close, walk again
		}
		UpdateHeldProp(DeltaTime);
	}
}

void URYTactileComponent::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (GetOwner() && GetOwner()->HasAuthority() && ActiveStation)
	{
		ServerEndSession(ERYTactileEndReason::Interrupted);
	}
	bEndingPlay = true; // close the local side for good: its cosmetics, the held prop, the movement lock
	LocalBeginOrEnd();
	Super::EndPlay(EndPlayReason);
}

// ---------------------------------------------------------------------------------------------------------- client

void URYTactileComponent::OnRep_ActiveStation()
{
	const ACH_Prisoner* P = Prisoner();
	if (P && P->IsLocallyControlled())
	{
		LocalBeginOrEnd();
	}
}

void URYTactileComponent::LocalBeginOrEnd()
{
	ACH_Prisoner* P = Prisoner();
	AActor* Want = (!bEndingPlay && P && P->IsLocallyControlled() && IsValid(ActiveStation)) ? ActiveStation.Get() : nullptr;
	// (a station destroyed mid-session leaves LocalStation null while the local session is still open)
	if (bEndingPlay && TaskScreen)
	{
		UWBP_TaskScreen* Old = TaskScreen;
		TaskScreen = nullptr;
		Old->SessionEnded();
		Old->CloseWindow(ERYWindowCloseReason::Forced);
	}
	if (LocalStation.Get() == Want && (Want || !bLocalSessionOpen))
	{
		return;
	}

	// End the old one
	if (AActor* Old = LocalStation.Get())
	{
		if (IRYTactileStation* TS = Cast<IRYTactileStation>(Old))
		{
			TS->TactileLocalEnd(P);
		}
	}
	LocalStation = nullptr;
	bLocalSessionOpen = false;
	bLocalPrimaryHeld = bLocalAltHeld = false;
	LocalHideHeldProp();
	APlayerController* PC = P ? Cast<APlayerController>(P->GetController()) : nullptr;
	// unlock the controller that was locked (the pawn may have lost it meanwhile)
	if (APlayerController* Locked = LockedMovePC.Get())
	{
		if (bLockedMovement)
		{
			Locked->SetIgnoreMoveInput(false);
		}
	}
	LockedMovePC.Reset();
	bLockedMovement = false;
	PropJiggle = PropKick = 0.f;

	// Begin the new one
	if (Want && P)
	{
		if (IRYTactileStation* TS = Cast<IRYTactileStation>(Want))
		{
			LocalStation = Want;
			bLocalSessionOpen = true;
			if (TS->TactileLocksMovement() && PC)
			{
				PC->SetIgnoreMoveInput(true);
				bLockedMovement = true;
				LockedMovePC = PC;
			}
			LastViewRot = GetAim().ViewRot;
			TS->TactileLocalBegin(P);
			// G-18: the mini-game HUD shows the hint as key caps; the toast only where there is no such HUD
			const FText Hint = TS->TaskGame() == ERYTask::None ? TS->TactileHint() : FText::GetEmpty();
			const APC_PrisonerController_K2* HudPC = Cast<APC_PrisonerController_K2>(PC);
			if (!Hint.IsEmpty() && !(HudPC && HudPC->IsTactileHudOnScreen()))
			{
				if (APC_PrisonerController* RYPC = Cast<APC_PrisonerController>(PC))
				{
					RYPC->Client_ShowStatusMessage(Hint, ENotifySeverity::Info);
				}
			}
		}
	}
}

bool URYTactileComponent::LocalHandleInput(ERYTactileAction Action)
{
	AActor* S = LocalStation.Get();
	ACH_Prisoner* P = Prisoner();
	if (!S || !P)
	{
		return false;
	}
	if (Action == ERYTactileAction::Cancel)
	{
		LocalRequestEnd();
		return true;
	}
	switch (Action)
	{
	case ERYTactileAction::Press: bLocalPrimaryHeld = true; break;
	case ERYTactileAction::Release: bLocalPrimaryHeld = false; break;
	case ERYTactileAction::AltPress: bLocalAltHeld = true; break;
	case ERYTactileAction::AltRelease: bLocalAltHeld = false; break;
	default: break;
	}
	if (IRYTactileStation* TS = Cast<IRYTactileStation>(S))
	{
		TS->TactileLocalInput(P, Action, GetAim());
	}
	Server_TactileInput(S, Action);
	return true;
}

void URYTactileComponent::LocalRequestEnd()
{
	if (AActor* S = LocalStation.Get())
	{
		Server_TactileEnd(S);
	}
}

void URYTactileComponent::LocalShowHeldProp(UStaticMesh* Mesh, UMaterialInterface* Material, const FVector& RelLoc, const FRotator& RelRot, const FVector& SizeCm)
{
	ACH_Prisoner* P = Prisoner();
	if (!P || !P->IsLocallyControlled() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	USceneComponent* Camera = nullptr;
	for (UActorComponent* C : P->GetComponents())
	{
		if (UCameraComponent* Cam = Cast<UCameraComponent>(C))
		{
			if (Cam->GetFName() == TEXT("FirstPersonCamera"))
			{
				Camera = Cam;
			}
		}
	}
	if (!Camera)
	{
		return;
	}
	if (!HeldProp)
	{
		HeldProp = NewObject<UStaticMeshComponent>(P, TEXT("TactileHeldProp"));
		HeldProp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		HeldProp->SetCastShadow(false);
		HeldProp->SetOnlyOwnerSee(true);
		HeldProp->RegisterComponent();
		HeldProp->AttachToComponent(Camera, FAttachmentTransformRules::KeepRelativeTransform);
	}
	UStaticMesh* UseMesh = Mesh;
	FVector Scale = FVector::OneVector;
	if (!UseMesh)
	{
		UseMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		Scale = SizeCm / 100.f;
	}
	HeldProp->EmptyOverrideMaterials(); // no material left over from the last station's prop
	HeldProp->SetStaticMesh(UseMesh);
	if (Material)
	{
		HeldProp->SetMaterial(0, Material);
	}
	HeldProp->SetRelativeScale3D(Scale);
	HeldPropBaseLoc = RelLoc;
	HeldPropBaseRot = RelRot;
	HeldProp->SetRelativeLocationAndRotation(RelLoc, RelRot);
	HeldProp->SetVisibility(true, true);

	// The normal tool stays in the holster while the hands work at the station
	if (UCOMP_PrisonerTools* Tools = P->GetToolsComponent())
	{
		Tools->RefreshEquippedToolVisuals();
	}
}

void URYTactileComponent::LocalHideHeldProp()
{
	if (HeldProp)
	{
		HeldProp->SetVisibility(false, true);
	}
	if (ACH_Prisoner* P = Prisoner())
	{
		if (UCOMP_PrisonerTools* Tools = P->GetToolsComponent())
		{
			Tools->RefreshEquippedToolVisuals();
		}
	}
}

bool URYTactileComponent::IsHoldingProp() const
{
	return HeldProp && HeldProp->IsVisible() && LocalStation.IsValid();
}

void URYTactileComponent::LocalHitStop(float Seconds)
{
	HitStopRemaining = FMath::Max(HitStopRemaining, FMath::Clamp(Seconds, 0.f, 0.25f));
}

void URYTactileComponent::UpdateHeldProp(float DeltaTime)
{
	if (!HeldProp || !HeldProp->IsVisible())
	{
		LastViewRot = GetAim().ViewRot;
		return;
	}
	if (HitStopRemaining > 0.f)
	{
		return; // frozen for the hit-stop
	}

	// Sway: the prop lags behind fast looks and springs back
	const FRotator ViewRot = GetAim().ViewRot;
	const FRotator Delta = (ViewRot - LastViewRot).GetNormalized();
	LastViewRot = ViewRot;
	const FVector2D Target(FMath::Clamp(-Delta.Yaw * 0.9f, -6.f, 6.f), FMath::Clamp(Delta.Pitch * 0.9f, -5.f, 5.f));
	PropSway = FMath::Vector2DInterpTo(PropSway, Target, DeltaTime, 9.f);
	PropKick = FMath::FInterpTo(PropKick, 0.f, DeltaTime, 7.f);

	const float Shake = PropJiggle * 0.55f;
	const FVector Jiggle(FMath::Sin(LocalTime * 61.f) * Shake, FMath::Sin(LocalTime * 47.f + 1.3f) * Shake, FMath::Sin(LocalTime * 53.f + 2.1f) * Shake);
	const FVector Loc = HeldPropBaseLoc + FVector(-PropKick * 6.f, PropSway.X, PropSway.Y) + Jiggle;
	const FRotator Rot = HeldPropBaseRot + FRotator(PropKick * 9.f + PropSway.Y * 1.5f, PropSway.X * 1.5f, PropSway.X * 2.f);
	HeldProp->SetRelativeLocationAndRotation(Loc, Rot);
}

// ---------------------------------------------------------------------------------------------------------- G-22: 2D task screens

void URYTactileComponent::ServerBeginTask()
{
	IRYTactileStation* S = Station();
	const ERYTask Game = S ? S->TaskGame() : ERYTask::None;
	if (Game == ERYTask::None)
	{
		return;
	}
	TArray<float> Params;
	S->TaskParams(ServerController(), Params);
	const TSharedPtr<FRYTaskLogic> Rules = MakeShareable(RYMakeTaskLogic(Game).release());
	if (!Rules || Station() != S)
	{
		return;
	}
	ServerTask = Rules;
	ServerTaskGame = Game;
	const int32 Seed = FMath::RandRange(1, MAX_int32 - 1);
	ServerTaskSeed = Seed;
	ServerTask->Start(static_cast<uint32>(Seed), std::vector<float>(Params.GetData(), Params.GetData() + Params.Num()));
	ServerTaskStart = TaskClock();
	TaskBudgetTime = ServerTaskStart;
	TaskLastInputTime = ServerTaskStart;
	TaskInputBudget = 12.0;
	Client_TaskBegin(ActiveStation, static_cast<uint8>(Game), Seed, Params);
}

void URYTactileComponent::ServerDropTask()
{
	if (ServerTask)
	{
		ServerTask.Reset();
		Client_TaskEnd(ServerTaskSeed);
	}
}

void URYTactileComponent::ServerAdvanceTask(int32 ToStep)
{
	// the station may end the session from an event: then ServerTask is no longer this one
	const TSharedPtr<FRYTaskLogic> Task = ServerTask;
	while (Task && ServerTask == Task)
	{
		if (!Task->Events.empty())
		{
			std::vector<FRYTaskEvent> Now;
			Now.swap(Task->Events);
			for (const FRYTaskEvent& E : Now)
			{
				if (IRYTactileStation* S = ServerTask == Task ? Station() : nullptr)
				{
					S->TaskServerEvent(ServerController(), E, *Task);
				}
			}
			continue;
		}
		if (Task->Outcome != 0)
		{
			const int32 Outcome = Task->Outcome;
			const int32 Grade = Task->Grade;
			const int32 Seed = ServerTaskSeed;
			FString Reward;
			LastTaskOutcome = Outcome;
			LastTaskGrade = Grade;
			if (IRYTactileStation* S = Station())
			{
				S->TaskServerFinished(ServerController(), Outcome, Grade, *Task, Reward);
			}
			Client_TaskResult(Seed, Outcome, Grade, Reward);
			if (ServerTask == Task)
			{
				ServerEndSession(ERYTactileEndReason::Finished);
			}
			return;
		}
		if (Task->StepIndex >= ToStep)
		{
			return;
		}
		Task->Step();
	}
}

void URYTactileComponent::ServerRunTask()
{
	// the player's inputs arrive a little late: the server's copy runs on alone only behind that margin
	const int32 Elapsed = static_cast<int32>((TaskClock() - ServerTaskStart) / FRYTaskLogic::Dt);
	ServerAdvanceTask(Elapsed - TaskLateSteps);
	if (ServerTask && TaskClock() - TaskLastInputTime > TaskIdleSeconds)
	{
		ServerEndSession(ERYTactileEndReason::Cancelled);
	}
}

bool URYTactileComponent::ServerTaskAllowed(AActor* InStation)
{
	if (!InStation || InStation != ActiveStation || !Station())
	{
		return false; // who: the owner of this pawn, at its own station
	}
	const ACH_Prisoner* P = Prisoner();
	if (!P || P->IsTased())
	{
		ServerEndSession(ERYTactileEndReason::Interrupted);
		return false;
	}
	if (FVector::Dist(P->GetActorLocation(), Station()->TactileAnchor()) > Station()->TactileRange() + RangeSlack)
	{
		ServerEndSession(ERYTactileEndReason::TooFar);
		return false;
	}
	// how often: a budget of 40 a second with room for a burst after a network stall
	const double Now = TaskClock();
	TaskInputBudget = FMath::Min(60.0, TaskInputBudget + (Now - TaskBudgetTime) * 40.0);
	TaskBudgetTime = Now;
	return true;
}

void URYTactileComponent::Server_TaskInputs_Implementation(AActor* InStation, const TArray<FRYTaskInputNet>& Inputs)
{
	if (!ServerTask || !ServerTaskAllowed(InStation))
	{
		return;
	}
	const TSharedPtr<FRYTaskLogic> Task = ServerTask;
	const int32 Elapsed = static_cast<int32>((TaskClock() - ServerTaskStart) / FRYTaskLogic::Dt);
	for (const FRYTaskInputNet& N : Inputs)
	{
		if (TaskInputBudget < 1.0)
		{
			++DroppedInputs;
			break;
		}
		TaskInputBudget -= 1.0;
		TaskLastInputTime = TaskClock();
		// never in the future; a step the server already passed counts as now
		const int32 Step = FMath::Clamp(N.Step, Task->StepIndex, FMath::Max(Task->StepIndex, Elapsed + 6));
		ServerAdvanceTask(Step);
		if (ServerTask != Task)
		{
			return; // the game ended on the way
		}
		FRYTaskInput In;
		In.Step = Task->StepIndex;
		In.Id = N.Id;
		In.A = N.A;
		In.B = N.B;
		Task->Input(In);
		ServerAdvanceTask(Task->StepIndex); // its events and, if it decided the game, the result
		if (ServerTask != Task)
		{
			return;
		}
	}
}

void URYTactileComponent::Server_TaskMessage_Implementation(AActor* InStation, int32 Id, int32 Value)
{
	if (!ServerTask || !ServerTaskAllowed(InStation) || TaskInputBudget < 5.0)
	{
		return;
	}
	TaskInputBudget -= 5.0;
	Station()->TaskServerMessage(ServerController(), Id, Value);
}

void URYTactileComponent::ServerSendTaskData(const TArray<int32>& Data)
{
	if (GetOwner() && GetOwner()->HasAuthority() && ActiveStation)
	{
		Client_TaskData(ActiveStation, Data);
	}
}

FString URYTactileComponent::Debug_ServerTaskState() const
{
	return ServerTask ? FString::Printf(TEXT("%d %d %d %d"), static_cast<int32>(ServerTaskGame), ServerTask->StepIndex, ServerTask->Outcome, ServerTask->Grade) : FString();
}

void URYTactileComponent::Client_TaskBegin_Implementation(AActor* InStation, uint8 Game, int32 Seed, const TArray<float>& Params)
{
	ACH_Prisoner* P = Prisoner();
	APC_PrisonerController_K2* PC = P ? Cast<APC_PrisonerController_K2>(P->GetController()) : nullptr;
	if (TaskScreen)
	{
		UWBP_TaskScreen* Old = TaskScreen;
		TaskScreen = nullptr;
		Old->SessionEnded();
		Old->CloseWindow(ERYWindowCloseReason::Forced);
	}
	UWBP_TaskScreen* Screen = InStation && PC && PC->IsLocalController() ? CreateWidget<UWBP_TaskScreen>(PC, UWBP_TaskScreen::StaticClass()) : nullptr;
	if (!Screen || !Screen->SetupTask(this, InStation, static_cast<ERYTask>(Game), Seed, Params) || !PC->OpenWindow(Screen, 20))
	{
		Server_TaskRefused(Seed); // another window is up, or the station is not known here yet
		return;
	}
	TaskScreen = Screen;
	LocalTaskSeed = Seed;
}

void URYTactileComponent::Client_TaskData_Implementation(AActor* InStation, const TArray<int32>& Data)
{
	if (TaskScreen && TaskScreen->GetStation() == InStation)
	{
		TaskScreen->TaskData(Data);
	}
}

void URYTactileComponent::Client_TaskResult_Implementation(int32 Seed, int32 Outcome, int32 Grade, const FString& Reward)
{
	if (TaskScreen && LocalTaskSeed == Seed)
	{
		TaskScreen->TaskResult(Outcome, Grade, Reward);
	}
}

void URYTactileComponent::Client_TaskEnd_Implementation(int32 Seed)
{
	if (TaskScreen && LocalTaskSeed == Seed)
	{
		TaskScreen->SessionEnded(); // closes by itself unless it has a result to show
	}
}

void URYTactileComponent::Server_TaskRefused_Implementation(int32 Seed)
{
	if (ServerTask && ServerTaskSeed == Seed)
	{
		ServerEndSession(ERYTactileEndReason::Cancelled);
	}
}

void URYTactileComponent::LocalSendTaskInputs(AActor* InStation, const std::vector<FRYTaskInput>& Inputs)
{
	if (!InStation || Inputs.empty())
	{
		return;
	}
	TArray<FRYTaskInputNet> Out;
	Out.Reserve(static_cast<int32>(Inputs.size()));
	for (const FRYTaskInput& In : Inputs)
	{
		FRYTaskInputNet& N = Out.AddDefaulted_GetRef();
		N.Step = In.Step;
		N.Id = In.Id;
		N.A = In.A;
		N.B = In.B;
	}
	Server_TaskInputs(InStation, Out);
}

void URYTactileComponent::LocalSendTaskMessage(AActor* InStation, int32 Id, int32 Value)
{
	if (InStation)
	{
		Server_TaskMessage(InStation, Id, Value);
	}
}

void URYTactileComponent::LocalTaskScreenClosed(UWBP_TaskScreen* Screen, bool bLeave)
{
	if (TaskScreen == Screen)
	{
		TaskScreen = nullptr;
	}
	if (bLeave && Screen && Screen->GetStation())
	{
		Server_TactileEnd(Screen->GetStation());
	}
}
