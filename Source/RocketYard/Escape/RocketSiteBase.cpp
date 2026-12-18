#include "Escape/RocketSiteBase.h"
#include "Escape/RocketCabinDoor.h"
#include "AI_And_Events/DockNpc.h"
#include "Environment/RocketLaunchFXController.h"
#include "EngineUtils.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "GameFramework/PlayerState.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"
#include "Tactile/RYTactileComponent.h"

namespace
{
	// In front of the launch pad, facing the cave passage the prisoners arrive through
	const FVector ConsoleSpot(-1800.f, 9560.f, 120.f);
	constexpr float ConsoleYaw = -90.f;

	// Time to watch the launch before the result screen covers it
	constexpr float ResultDelay = 9.f;

	// G-14: the cabin room is a place of its own, high above the silo where nobody on the island sees it.
	// Local layout of SM_Rocket_CabinInterior (cm, pivot on the floor centre)
	const FVector CabinOrigin(-1800.f, 9560.f, 150000.f);
	constexpr float CabinYaw = 0.f;
	const FVector CabinArriveLocal(-290.f, 0.f, 1.6f);
	constexpr float CabinArriveYaw = 0.f; // facing the chairs and the windscreen
	const FVector CabinExitLocal(-345.f, 0.f, 118.f); // the hatch on the rear wall
	const FVector CabinExitExtent(15.f, 85.f, 90.f);
	const FVector CabinSeatExtent(55.f, 40.f, 60.f);
	// Everything closer than this to the cabin's centre is inside it
	constexpr float CabinInsideRadius = 450.f;

	/** G-14: moves the prisoner without dropping him inside someone else; if no free spot is found he goes there anyway */
	void TeleportPrisoner(ACharacter* Prisoner, AController* Controller, const FVector& Where, const FRotator& Facing)
	{
		if (UCharacterMovementComponent* Move = Prisoner->GetCharacterMovement())
		{
			Move->StopMovementImmediately();
		}
		if (!Prisoner->TeleportTo(Where, Facing, false, false))
		{
			Prisoner->TeleportTo(Where, Facing, false, true);
		}
		if (Controller)
		{
			Controller->ClientSetRotation(Facing);
		}
	}

	/** G-14: passengers still in the game (one who left leaves a null behind) */
	int32 LivePassengers(const TArray<TObjectPtr<APlayerState>>& Seated)
	{
		int32 Count = 0;
		for (const APlayerState* PS : Seated)
		{
			Count += PS ? 1 : 0;
		}
		return Count;
	}

	FTransform CabinSeatLocal(int32 Index)
	{
		// Two rows along the walls, front to back, every chair facing the windscreen (+X)
		static const float RowX[] = { 150.f, 20.f, -110.f, -240.f, -330.f };
		const int32 Row = FMath::Clamp(Index / 2, 0, 4);
		const float Y = (Index % 2 == 0) ? -105.f : 105.f;
		return FTransform(FRotator::ZeroRotator, FVector(RowX[Row], Y, 1.6f));
	}
}

ARocketSiteBase::ARocketSiteBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	static ConstructorHelpers::FObjectFinder<UDataTable> PartsFinder(TEXT("/Game/Data/DT_RocketParts.DT_RocketParts"));
	if (PartsFinder.Succeeded())
	{
		RocketPartsTable = PartsFinder.Object;
	}

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	ConsoleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ConsoleMesh"));
	ConsoleMesh->SetupAttachment(Root);
	ConsoleMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ConsoleFinder(TEXT("/Game/Art/Props/Gameplay/SM_RocketConsole.SM_RocketConsole"));
	if (ConsoleFinder.Succeeded())
	{
		ConsoleMesh->SetStaticMesh(ConsoleFinder.Object);
	}

	ConsoleLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ConsoleLight"));
	ConsoleLight->SetupAttachment(Root);
	ConsoleLight->SetRelativeLocation(FVector(70.f, 0.f, 210.f));
	ConsoleLight->SetIntensityUnits(ELightUnits::Lumens);
	ConsoleLight->SetIntensity(700.f);
	ConsoleLight->SetAttenuationRadius(700.f);
	ConsoleLight->SetLightColor(FLinearColor(0.55f, 0.85f, 1.f));
	ConsoleLight->SetCastShadows(false);

	FDockNpc::CreateInteractBox(this, Root, FVector(-5.f, 0.f, 75.f), FVector(42.f, 92.f, 75.f));

	StageMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StageMesh"));
	StageMesh->SetupAttachment(Root);
	StageMesh->SetUsingAbsoluteLocation(true);
	StageMesh->SetUsingAbsoluteRotation(true);
	StageMesh->SetUsingAbsoluteScale(true);
	StageMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	// F5-05: chairs for the passengers; placed inside the finished rocket in BeginPlay
	static ConstructorHelpers::FObjectFinder<UStaticMesh> ChairFinder(TEXT("/Game/Art/Rocket/Interior/SM_Cabin_Chair.SM_Cabin_Chair"));
	for (int32 i = 0; i < MaxSeats; ++i)
	{
		UStaticMeshComponent* Seat = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Seat_%d"), i));
		Seat->SetupAttachment(Root);
		Seat->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Seat->SetMobility(EComponentMobility::Movable);
		Seat->SetVisibility(false);
		if (ChairFinder.Succeeded())
		{
			Seat->SetStaticMesh(ChairFinder.Object);
		}
		SeatMeshes.Add(Seat);
	}

	// G-14: the cabin room; the chairs are attached to it in BeginPlay
	CabinRoot = CreateDefaultSubobject<USceneComponent>(TEXT("CabinRoot"));
	CabinRoot->SetupAttachment(Root);
	CabinRoot->SetUsingAbsoluteLocation(true);
	CabinRoot->SetUsingAbsoluteRotation(true);
	CabinRoot->SetUsingAbsoluteScale(true);
	CabinRoot->SetMobility(EComponentMobility::Movable);

	CabinMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CabinMesh"));
	CabinMesh->SetupAttachment(CabinRoot);
	CabinMesh->SetMobility(EComponentMobility::Movable);
	CabinMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CabinFinder(TEXT("/Game/Art/Rocket/Interior/SM_Rocket_CabinInterior.SM_Rocket_CabinInterior"));
	if (CabinFinder.Succeeded())
	{
		CabinMesh->SetStaticMesh(CabinFinder.Object);
	}

	CabinConsole = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CabinConsole"));
	CabinConsole->SetupAttachment(CabinRoot);
	CabinConsole->SetMobility(EComponentMobility::Movable);
	// Its screen faces the chairs; pushed forward under the windscreen shelf (its front edge is the low one)
	CabinConsole->SetRelativeLocationAndRotation(FVector(262.f, 0.f, 1.6f), FRotator(0.f, 180.f, 0.f));
	CabinConsole->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CabinConsoleFinder(TEXT("/Game/Art/Rocket/Interior/SM_Cabin_ControlConsole.SM_Cabin_ControlConsole"));
	if (CabinConsoleFinder.Succeeded())
	{
		CabinConsole->SetStaticMesh(CabinConsoleFinder.Object);
	}

	// The windscreen bays are open: nobody climbs over the console and shelf and falls out
	CabinWindowBlock = CreateDefaultSubobject<UBoxComponent>(TEXT("CabinWindowBlock"));
	CabinWindowBlock->SetupAttachment(CabinRoot);
	CabinWindowBlock->SetMobility(EComponentMobility::Movable);
	CabinWindowBlock->SetRelativeLocation(FVector(325.f, 0.f, 215.f));
	CabinWindowBlock->SetBoxExtent(FVector(45.f, 150.f, 90.f));
	CabinWindowBlock->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	CabinWindowBlock->SetCollisionResponseToAllChannels(ECR_Ignore);
	CabinWindowBlock->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	CabinWindowBlock->SetCanEverAffectNavigation(false);

	for (int32 i = 0; i < 2; ++i)
	{
		UPointLightComponent* Lamp = CreateDefaultSubobject<UPointLightComponent>(*FString::Printf(TEXT("CabinLight_%d"), i));
		Lamp->SetupAttachment(CabinRoot);
		Lamp->SetMobility(EComponentMobility::Movable);
		Lamp->SetRelativeLocation(FVector(i == 0 ? -105.f : 115.f, 0.f, 235.f));
		Lamp->SetIntensityUnits(ELightUnits::Lumens);
		Lamp->SetIntensity(1800.f);
		Lamp->SetAttenuationRadius(900.f);
		Lamp->SetLightColor(i == 0 ? FLinearColor(1.f, 0.82f, 0.6f) : FLinearColor(0.6f, 0.85f, 1.f));
		Lamp->SetCastShadows(false);
		CabinLights.Add(Lamp);
	}

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FrameFinder(TEXT("/Game/Art/Rocket/SM_Rocket_Stage1_Frame.SM_Rocket_Stage1_Frame"));
	FrameMesh = FrameFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HullFinder(TEXT("/Game/Art/Rocket/SM_Rocket_Stage2_Hull.SM_Rocket_Stage2_Hull"));
	HullMesh = HullFinder.Object;

	// G-15: the assembly rig next to the console (bolts, seam, fuel tank and gauge)
	BuildRig();
}

void ARocketSiteBase::BeginPlay()
{
	Super::BeginPlay();

	// The map instance has no placement of its own
	if (GetActorLocation().IsNearlyZero(10.f))
	{
		SetActorLocationAndRotation(ConsoleSpot, FRotator(0.f, ConsoleYaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	}

	for (TActorIterator<AStaticMeshActor> It(GetWorld()); It; ++It)
	{
		const UStaticMesh* Mesh = It->GetStaticMeshComponent() ? It->GetStaticMeshComponent()->GetStaticMesh() : nullptr;
		if (Mesh && Mesh->GetFName() == FName(TEXT("SM_Rocket_Flyer")))
		{
			FinishedRocket = *It;
			StageMesh->SetWorldTransform(It->GetActorTransform());
			RocketRestLocation = It->GetActorLocation();
			break;
		}
	}
	CabinRoot->SetWorldLocationAndRotation(CabinOrigin, FRotator(0.f, CabinYaw, 0.f));
	AttachSeatsToRocket();
	SpawnCabinSpots();
	OnRep_CurrentStage();
	ApplyRigArt();
	PaintRig();
}

void ARocketSiteBase::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	// G-15: the editor shows the rig where RigOffset / RigYaw put it, with the art meshes
	ApplyRigArt();
}

void ARocketSiteBase::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(ResultTimerHandle);
	}
	// G-15: the worker is not left movement-locked at a rig that is gone
	if (HasAuthority())
	{
		ServerEndRigSession(ERYTactileEndReason::Interrupted);
	}
	// G-14: the [E] spots this machine spawned go with the site
	for (ARocketCabinDoor* Spot : CabinSpots)
	{
		if (IsValid(Spot))
		{
			Spot->Destroy();
		}
	}
	CabinSpots.Reset();
	Super::EndPlay(EndPlayReason);
}

void ARocketSiteBase::OnRep_CurrentStage()
{
	const bool bFinished = CurrentStage == ERocketStage::Stage5_ReadyToLaunch;
	if (IsValid(FinishedRocket))
	{
		FinishedRocket->SetActorHiddenInGame(!bFinished);
		FinishedRocket->SetActorEnableCollision(bFinished);
	}

	// F5-05: the chairs show with the finished rocket, as many as the rocket has seats
	for (int32 i = 0; i < SeatMeshes.Num(); ++i)
	{
		if (SeatMeshes[i])
		{
			SeatMeshes[i]->SetVisibility(bFinished && i < MaxSeatCapacity);
		}
	}

	UpdateCabinSpots();

	const bool bHasHull = CurrentStage >= ERocketStage::Stage2_TitaniumHull;
	StageMesh->SetStaticMesh(bHasHull ? HullMesh : FrameMesh);
	StageMesh->SetVisibility(!bFinished && CurrentStage != ERocketStage::Stage0_Empty);
}

namespace
{
	/** F5-04: DT_RocketParts rows; each row's UnlocksStage is the stage its part opens */
	const UDataTable* RocketPartsData()
	{
		static TWeakObjectPtr<UDataTable> Cached;
		if (!Cached.IsValid())
		{
			Cached = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RocketParts.DT_RocketParts"));
		}
		return Cached.Get();
	}

	const FRocketPartRow* FindPartRow(TFunctionRef<bool(const FRocketPartRow&)> Pred)
	{
		if (const UDataTable* Table = RocketPartsData())
		{
			TArray<FRocketPartRow*> Rows;
			Table->GetAllRows<FRocketPartRow>(TEXT("RocketParts"), Rows);
			for (const FRocketPartRow* Row : Rows)
			{
				if (Row && Pred(*Row))
				{
					return Row;
				}
			}
		}
		return nullptr;
	}
}

void ARocketSiteBase::AttachSeatsToRocket()
{
	// G-14: the chairs stand in the cabin room; the room follows the rocket up at launch (Tick)
	if (IsValid(FinishedRocket) && FinishedRocket->GetRootComponent())
	{
		FinishedRocket->GetRootComponent()->SetMobility(EComponentMobility::Movable);
	}
	for (int32 i = 0; i < SeatMeshes.Num(); ++i)
	{
		if (UStaticMeshComponent* Seat = SeatMeshes[i])
		{
			Seat->AttachToComponent(CabinRoot, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
			Seat->SetRelativeTransform(CabinSeatLocal(i));
		}
	}
}

USceneComponent* ARocketSiteBase::GetSeatComponent(int32 SeatIndex) const
{
	return SeatMeshes.IsValidIndex(SeatIndex) ? SeatMeshes[SeatIndex].Get() : nullptr;
}

void ARocketSiteBase::RefreshPartCache() const
{
	// G-15: the rig asks for the part and its steps every frame; the DataTable is scanned only when the stage changes
	if (bPartCacheValid && CachedPartStage == CurrentStage)
	{
		return;
	}
	bPartCacheValid = true;
	CachedPartStage = CurrentStage;
	CachedPartId = NAME_None;
	CachedSteps.Reset();
	if (CurrentStage >= ERocketStage::Stage5_ReadyToLaunch)
	{
		return;
	}
	const ERocketStage Next = static_cast<ERocketStage>(static_cast<uint8>(CurrentStage) + 1);
	if (const FRocketPartRow* Row = FindPartRow([Next](const FRocketPartRow& R) { return R.UnlocksStage == Next; }))
	{
		CachedPartId = Row->PartId;
	}
	if (!CachedPartId.IsNone())
	{
		CachedSteps = GetAssemblySteps(CachedPartId);
	}
}

FName ARocketSiteBase::GetNextPartId() const
{
	RefreshPartCache();
	return CachedPartId;
}

const TArray<ERocketAssemblyStep>& ARocketSiteBase::GetCurrentSteps() const
{
	RefreshPartCache();
	return CachedSteps;
}

TArray<ERocketAssemblyStep> ARocketSiteBase::GetAssemblySteps(FName PartId)
{
	if (const FRocketPartRow* Row = FindPartRow([PartId](const FRocketPartRow& R) { return R.PartId == PartId; }))
	{
		if (Row->AssemblySteps.Num() > 0)
		{
			return Row->AssemblySteps;
		}
	}
	return { ERocketAssemblyStep::Bolt, ERocketAssemblyStep::Weld };
}

bool ARocketSiteBase::GetAssemblyProgressFor(const APlayerState* Player, FRocketAssemblyProgress& OutProgress) const
{
	const FName PartId = GetNextPartId();
	for (const FRocketAssemblyProgress& Entry : AssemblyProgress)
	{
		if (Entry.Player == Player && Entry.PartId == PartId && !PartId.IsNone())
		{
			OutProgress = Entry;
			return true;
		}
	}
	return false;
}

void ARocketSiteBase::HandleAssemblyInput(APC_PrisonerController* Player, bool bPressed)
{
	APlayerState* PS = Player ? Player->PlayerState.Get() : nullptr;
	const FName PartId = GetNextPartId();
	if (!HasAuthority() || !PS || PartId.IsNone() || bHasLaunched)
	{
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn());
	if (!Prisoner || Prisoner->IsTased() || Prisoner->IsSeated())
	{
		return; // a stunned or seated prisoner works nothing
	}
	// G-15: the panel's key and the rig never run at once. Someone else at the rig has it; a player at the rig works
	// with his hands there, not with the panel's key
	if (!CanUseRig(Player))
	{
		if (bPressed)
		{
			const APlayerState* Busy = RigPlayer;
			Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Montaj tezgahinda %s calisiyor. Bitirmesini bekle."),
				IsValid(Busy) ? *Busy->GetPlayerName() : TEXT("biri"))), ENotifySeverity::Warning);
		}
		return;
	}
	if (const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player); Tactile && Tactile->IsWorkingAt(this))
	{
		return;
	}
	const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (!HasPartReady(PartId) && !(Stash && Stash->CountItem(true, PartId) > 0))
	{
		if (bPressed)
		{
			Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Ekipte '%s' yok. Iskeledeki Kara Borsa'dan al."), *GetPartLabel(PartId))), ENotifySeverity::Warning);
		}
		return;
	}

	FRocketAssemblyProgress* Entry = AssemblyProgress.FindByPredicate([PS](const FRocketAssemblyProgress& E) { return E.Player == PS; });
	if (!Entry)
	{
		Entry = &AssemblyProgress.AddDefaulted_GetRef();
		Entry->Player = PS;
	}
	if (Entry->PartId != PartId)
	{
		*Entry = FRocketAssemblyProgress();
		Entry->Player = PS;
		Entry->PartId = PartId;
	}

	// The rig's own hold (torch or pump) is still on in this progress: the panel's key waits for it
	if (Entry->bPumping || Entry->WeldState == ERocketWeldState::Arc || Entry->WeldState == ERocketWeldState::Cut)
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - Entry->LastInputTime < 0.03)
	{
		return; // faster than any key can go up and down
	}
	Entry->LastInputTime = Now;

	const TArray<ERocketAssemblyStep>& Steps = GetCurrentSteps();
	const ERocketAssemblyStep Kind = Steps[FMath::Clamp(Entry->StepIndex, 0, Steps.Num() - 1)];
	auto Tell = [Player](const FString& Msg, ENotifySeverity Severity)
	{
		Player->Client_ShowStatusMessage(FText::FromString(Msg), Severity);
	};
	bool bStepDone = false;

	switch (Kind)
	{
	case ERocketAssemblyStep::Bolt:
		if (bPressed)
		{
			if (Entry->BoltsDone > 0 && Now - Entry->LastBoltTime < BoltMinInterval)
			{
				Entry->BoltsDone = 0;
				Tell(TEXT("Civata yalama oldu! Bastan, tek tek ve yavas sik."), ENotifySeverity::Warning);
			}
			else
			{
				++Entry->BoltsDone;
				Entry->LastBoltTime = Now;
				bStepDone = Entry->BoltsDone >= BoltsPerStep;
			}
		}
		break;

	case ERocketAssemblyStep::Weld:
	case ERocketAssemblyStep::Fuel:
		if (bPressed)
		{
			if (!Entry->bHolding)
			{
				Entry->bHolding = true;
				Entry->PressStart = Now;
			}
		}
		else if (Entry->bHolding)
		{
			Entry->bHolding = false;
			const float Held = static_cast<float>(Now - Entry->PressStart);
			if (Kind == ERocketAssemblyStep::Weld)
			{
				if (Held < WeldMinHold)
				{
					Tell(FString::Printf(TEXT("Kaynak tutmadi (%.1f sn). Biraz daha uzun tut."), Held), ENotifySeverity::Warning);
				}
				else if (Held > WeldMaxHold)
				{
					Tell(FString::Printf(TEXT("Kaynak yakti (%.1f sn)! Daha kisa tut."), Held), ENotifySeverity::Warning);
				}
				else
				{
					bStepDone = true;
				}
			}
			else
			{
				Entry->Fuel += Held * FuelPerSecond;
				if (Entry->Fuel > FuelMax)
				{
					Entry->Fuel = 0.f;
					Tell(TEXT("Depo tasti, yakit dokuldu! Bastan doldur."), ENotifySeverity::Warning);
				}
				else if (Entry->Fuel >= FuelMin)
				{
					bStepDone = true;
				}
			}
		}
		break;
	}

	if (!bStepDone)
	{
		return;
	}
	ServerFinishStep(Player, *Entry);
}

void ARocketSiteBase::ServerFinishStep(APC_PrisonerController* Player, FRocketAssemblyProgress& Entry)
{
	APlayerState* PS = Player ? Player->PlayerState.Get() : nullptr;
	const FName PartId = Entry.PartId;
	if (!HasAuthority() || !PS || PartId.IsNone())
	{
		return;
	}
	auto Tell = [Player](const FString& Msg, ENotifySeverity Severity)
	{
		Player->Client_ShowStatusMessage(FText::FromString(Msg), Severity);
	};
	auto EndRig = [this, Player](ERYTactileEndReason Reason)
	{
		// G-15: the worker steps back from the rig (the next part is a new [E])
		if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player); Tactile && Tactile->IsWorkingAt(this))
		{
			Tactile->ServerEndSession(Reason);
		}
	};
	// A progress for a part that is no longer the next one (a teammate fitted it): nothing to advance
	if (PartId != GetNextPartId())
	{
		AssemblyProgress.RemoveAll([PartId](const FRocketAssemblyProgress& E) { return E.PartId == PartId; });
		EndRig(ERYTactileEndReason::Interrupted);
		ForceNetUpdate();
		return;
	}
	const TArray<ERocketAssemblyStep> Steps = GetCurrentSteps(); // a copy: fitting the part changes the stage
	const int32 Done = Entry.StepIndex + 1;
	Entry.StepIndex = Done;
	Entry.BoltsDone = 0;
	Entry.Fuel = 0.f;
	Entry.bHolding = false;
	Entry.WeldBead = 0;
	Entry.WeldState = ERocketWeldState::Idle;
	Entry.bPumping = false;
	Entry.LastBeadTime = 0.0;
	Entry.WeldHeat = 0.f;
	// The step may have ended on a press (the last bolt): that hold must not start the torch of the next step
	Entry.bWaitForRelease = true;
	if (Done < Steps.Num())
	{
		const bool bAtRig = RigWorker.Get() == Player;
		Tell(bAtRig ? FString::Printf(TEXT("Adim tamam! %s"), *StepHint(Steps[Done]))
			: FString::Printf(TEXT("Adim tamam! Siradaki: %s"), *UEnum::GetDisplayValueAsText(Steps[Done]).ToString()), ENotifySeverity::Success);
		ForceNetUpdate();
		return;
	}

	AssemblyProgress.RemoveAll([PS](const FRocketAssemblyProgress& E) { return E.Player == PS; });
	if (CompleteAssemblyStep(Player, PartId))
	{
		Tell(GetNextPartId().IsNone()
			? FString(TEXT("ROKET HAZIR! Konsola basip binebilirsiniz."))
			: FString::Printf(TEXT("Parca takildi! Siradaki: %s"), *GetPartLabel(GetNextPartId())), ENotifySeverity::Success);
		EndRig(ERYTactileEndReason::Finished);
	}
	else
	{
		// The part went missing at the last moment: the work is lost, the worker is not left stuck at the rig
		Tell(FString::Printf(TEXT("'%s' takilamadi: parca ekipte yok."), *GetPartLabel(PartId)), ENotifySeverity::Warning);
		EndRig(ERYTactileEndReason::Interrupted);
	}
	ForceNetUpdate();
}

FString ARocketSiteBase::GetPartLabel(FName PartId)
{
	if (const FRocketPartRow* Row = FindPartRow([PartId](const FRocketPartRow& R) { return R.PartId == PartId; }))
	{
		return Row->DisplayName.ToString();
	}
	return PartId.ToString();
}

bool ARocketSiteBase::IsRocketPartId(FName PartId)
{
	return !PartId.IsNone() && FindPartRow([PartId](const FRocketPartRow& R) { return R.PartId == PartId; }) != nullptr;
}

bool ARocketSiteBase::GetStageForPart(FName PartId, ERocketStage& OutStage)
{
	if (const FRocketPartRow* Row = FindPartRow([PartId](const FRocketPartRow& R) { return R.PartId == PartId; }))
	{
		OutStage = Row->UnlocksStage;
		return true;
	}
	return false;
}

bool ARocketSiteBase::HasPartReady(FName PartId) const
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return IslandState && IslandState->RocketPartsOwned.Contains(PartId);
}

bool ARocketSiteBase::IsPartOwnedOrInstalled(FName PartId) const
{
	ERocketStage Stage;
	if (GetStageForPart(PartId, Stage) && CurrentStage >= Stage)
	{
		return true; // already built into the rocket
	}
	return HasPartReady(PartId);
}

void ARocketSiteBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// G-15: the rig's hold-to-weld / hold-to-pump work (server) and its drawing (every machine)
	if (HasAuthority())
	{
		ServerTickRig(DeltaSeconds);
	}
	TickRigVisuals(DeltaSeconds);

	// G-14: once the rocket lifts off, the cabin room (and everyone in its chairs) climbs and shakes with it
	if (bHasLaunched)
	{
		if (IsValid(FinishedRocket))
		{
			CabinRoot->SetWorldLocation(CabinOrigin + (FinishedRocket->GetActorLocation() - RocketRestLocation));
		}
		if (CabinSpots.Num() > 0 && CabinSpots[0] && CabinSpots[0]->IsUsable())
		{
			UpdateCabinSpots(); // clients learn of the launch from bHasLaunched
		}
	}

	if (!HasAuthority() || !bLaunchCountdownActive || bHasLaunched)
	{
		return;
	}

	// The last passenger left the game: the rocket does not leave empty
	if (LivePassengers(SeatedPrisoners) == 0)
	{
		bLaunchCountdownActive = false;
		return;
	}

	LaunchCountdownRemaining = FMath::Max(0.f, LaunchCountdownRemaining - DeltaSeconds);
	if (LaunchCountdownRemaining <= 0.f)
	{
		ExecuteRocketLaunch();
	}
}

void ARocketSiteBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ARocketSiteBase, CurrentStage);
	DOREPLIFETIME(ARocketSiteBase, MaxSeatCapacity);
	DOREPLIFETIME(ARocketSiteBase, SeatedPrisoners);
	DOREPLIFETIME(ARocketSiteBase, bLaunchCountdownActive);
	DOREPLIFETIME(ARocketSiteBase, LaunchCountdownRemaining);
	DOREPLIFETIME(ARocketSiteBase, bHasLaunched);
	DOREPLIFETIME(ARocketSiteBase, AssemblyProgress);
	DOREPLIFETIME(ARocketSiteBase, RigPlayer);
}

void ARocketSiteBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC || bHasLaunched)
	{
		return;
	}

	// G-15: with the part ready the assembly is done with the hands at the rig (a tactile session)
	// Who: a stunned or seated prisoner uses nothing here
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()); Prisoner && (Prisoner->IsTased() || Prisoner->IsSeated()))
	{
		return;
	}
	if (HasAuthority() && CurrentStage < ERocketStage::Stage5_ReadyToLaunch && PlayerHasPart(PC, GetNextPartId()))
	{
		URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC);
		APawn* Pawn = PC->GetPawn();
		if (Tactile && Pawn && Tactile->IsWorkingAt(this))
		{
			return; // already working here
		}
		if (Tactile && Pawn && CanUseRig(PC))
		{
			// How far: the server's own measure from the rig, the reach of the session (TactileRange)
			if (FVector::Dist(Pawn->GetActorLocation(), TactileAnchor()) > TactileRange())
			{
				return;
			}
			FRocketAssemblyProgress* Entry = ServerEntryFor(PC);
			if (!Entry)
			{
				return;
			}
			// The rig's state is set before the session starts: the host's own client begins it at once
			RigWorker = PC;
			RigWorkerPS = PC->PlayerState;
			RigPlayer = PC->PlayerState;
			LastRigActivityTime = GetWorld()->GetTimeSeconds();
			Entry->bHolding = false; // a panel key hold does not carry over to the hands
			Entry->bPumping = false;
			Entry->bWaitForRelease = false;
			const ERocketAssemblyStep Kind = GetCurrentSteps()[FMath::Clamp(Entry->StepIndex, 0, GetCurrentSteps().Num() - 1)];
			if (!Tactile->ServerBeginSession(this))
			{
				RigWorker = nullptr;
				RigWorkerPS = nullptr;
				return;
			}
			// The one hint on starting (TactileHint stays empty so the base does not cover it)
			PC->Client_ShowStatusMessage(FText::FromString(StepHint(Kind) + TEXT("   [E] Birak")), ENotifySeverity::Info);
			ForceNetUpdate();
			return;
		}
		if (Tactile && !CanUseRig(PC))
		{
			const APlayerState* Busy = RigPlayer;
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Montaj tezgahinda %s calisiyor. Bitirmesini bekle."),
				IsValid(Busy) ? *Busy->GetPlayerName() : TEXT("biri"))), ENotifySeverity::Warning);
			return;
		}
	}

	// The rocket screen: extra seats any time (also once it is finished), and what part is missing;
	// the way in is the rocket's own door (cabin spot 0)
	PC->Client_OpenRocketAssemblyUI(this);
}

void ARocketSiteBase::SpawnCabinSpots()
{
	UWorld* World = GetWorld();
	if (!World || CabinSpots.Num() > 0)
	{
		return;
	}
	auto Spawn = [&](ERocketCabinSpot Spot, int32 SeatIndex, const FTransform& Where, const FVector& Extent)
	{
		FActorSpawnParameters Params;
		Params.Owner = this;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		Params.ObjectFlags |= RF_Transient;
		ARocketCabinDoor* Door = World->SpawnActor<ARocketCabinDoor>(ARocketCabinDoor::StaticClass(), Where, Params);
		if (Door)
		{
			Door->Setup(this, Spot, SeatIndex, Extent);
			CabinSpots.Add(Door);
		}
	};

	// 0: the rocket's hatch, on the side of the finished rocket that looks at the console
	FVector DoorAt = GetActorLocation() + FVector(0.f, 0.f, 100.f);
	if (IsValid(FinishedRocket))
	{
		FVector Origin, BoxExtent;
		FinishedRocket->GetActorBounds(true, Origin, BoxExtent);
		FVector ToConsole = GetActorLocation() - Origin;
		ToConsole.Z = 0.f;
		ToConsole = ToConsole.GetSafeNormal();
		const float Radius = FMath::Min(BoxExtent.X, BoxExtent.Y);
		DoorAt = FVector(Origin.X, Origin.Y, GetActorLocation().Z) + ToConsole * (Radius * 0.8f) + FVector(0.f, 0.f, 130.f);
	}
	Spawn(ERocketCabinSpot::Enter, INDEX_NONE, FTransform(DoorAt), FVector(90.f, 90.f, 130.f));

	// 1: the cabin's own door, inside the room
	USceneComponent* Cabin = CabinRoot;
	Spawn(ERocketCabinSpot::Exit, INDEX_NONE, FTransform(Cabin->GetComponentTransform().TransformPosition(CabinExitLocal)), CabinExitExtent);

	// 2: the console's launch button
	Spawn(ERocketCabinSpot::Launch, INDEX_NONE, FTransform(CabinConsole->GetComponentLocation() + FVector(0.f, 0.f, 110.f)), FVector(60.f, 70.f, 40.f));

	// 3..: one per chair
	for (int32 i = 0; i < SeatMeshes.Num(); ++i)
	{
		if (SeatMeshes[i])
		{
			Spawn(ERocketCabinSpot::Seat, i, FTransform(SeatMeshes[i]->GetComponentTransform().TransformPosition(FVector(20.f, 0.f, 60.f))), CabinSeatExtent);
		}
	}
	// The spots ride with the cabin at launch
	for (int32 i = 1; i < CabinSpots.Num(); ++i)
	{
		CabinSpots[i]->AttachToComponent(CabinRoot, FAttachmentTransformRules::KeepWorldTransform);
	}
	UpdateCabinSpots();
}

void ARocketSiteBase::UpdateCabinSpots()
{
	const bool bOpen = CurrentStage == ERocketStage::Stage5_ReadyToLaunch && !bHasLaunched;
	for (ARocketCabinDoor* Spot : CabinSpots)
	{
		if (!Spot)
		{
			continue;
		}
		const bool bSeatShown = Spot->GetSpot() != ERocketCabinSpot::Seat || Spot->GetSeatIndex() < MaxSeatCapacity;
		// The way out stays open after launch for nobody: everyone left inside is a passenger
		Spot->SetUsable(bOpen && bSeatShown);
	}
}

ARocketCabinDoor* ARocketSiteBase::GetCabinSpot(int32 Index) const
{
	return CabinSpots.IsValidIndex(Index) ? CabinSpots[Index].Get() : nullptr;
}

FVector ARocketSiteBase::GetCabinLocation() const
{
	return CabinRoot ? CabinRoot->GetComponentLocation() : CabinOrigin;
}

bool ARocketSiteBase::IsInCabin(const AActor* Actor) const
{
	return Actor && FVector::DistSquared(Actor->GetActorLocation(), GetCabinLocation()) < FMath::Square(CabinInsideRadius);
}

FVector ARocketSiteBase::GetOutsideSpot() const
{
	// In front of the console, on the side the prisoners come from
	return GetActorLocation() + GetActorForwardVector() * 170.f + FVector(0.f, 0.f, 95.f);
}

void ARocketSiteBase::UseCabinSpot(APC_PrisonerController* Player, ARocketCabinDoor* Spot)
{
	APawn* Pawn = Player ? Player->GetPawn() : nullptr;
	if (!HasAuthority() || !Spot || !Pawn || !Player->PlayerState || bHasLaunched || CurrentStage != ERocketStage::Stage5_ReadyToLaunch)
	{
		return;
	}

	// How far: the server's own measure
	if (FVector::DistSquared(Pawn->GetActorLocation(), Spot->GetActorLocation()) > FMath::Square(CabinUseDistance))
	{
		return;
	}

	// How often
	const double Now = GetWorld()->GetTimeSeconds();
	double& Last = LastCabinUse.FindOrAdd(Player->PlayerState, -100.0);
	if (Now - Last < CabinUseInterval)
	{
		return;
	}
	Last = Now;

	const bool bSeated = SeatedPrisoners.Contains(Player->PlayerState);
	switch (Spot->GetSpot())
	{
	case ERocketCabinSpot::Enter:
		EnterCabin(Player);
		break;
	case ERocketCabinSpot::Exit:
		if (bSeated)
		{
			LeaveRocketSeat(Player);
		}
		else
		{
			ExitCabin(Player);
		}
		break;
	case ERocketCabinSpot::Launch:
		if (bLaunchCountdownActive)
		{
			Player->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Geri sayim basladi: %d saniye!"), FMath::CeilToInt(LaunchCountdownRemaining))), ENotifySeverity::Warning);
		}
		else if (LivePassengers(SeatedPrisoners) == 0)
		{
			Player->Client_ShowStatusMessage(FText::FromString(TEXT("Once biri koltuguna otursun.")), ENotifySeverity::Warning);
		}
		else
		{
			Player->Client_OpenRocketLaunchConfirm(this);
		}
		break;
	case ERocketCabinSpot::Seat:
		if (bSeated)
		{
			LeaveRocketSeat(Player);
		}
		else if (LivePassengers(SeatedPrisoners) >= MaxSeatCapacity || FindFreeSeat(Spot->GetSeatIndex()) == INDEX_NONE)
		{
			Player->Client_ShowStatusMessage(FText::FromString(TEXT("Koltuklar dolu. Disaridaki roket panelinden yeni koltuk eklenebilir.")), ENotifySeverity::Warning);
		}
		else if (BoardRocket(Player, Spot->GetSeatIndex()))
		{
			const FString Msg = bLaunchCountdownActive
				? FString::Printf(TEXT("Koltuguna oturdun! Kalkisa %d saniye."), FMath::CeilToInt(LaunchCountdownRemaining))
				: FString(TEXT("Koltuguna oturdun. Herkes hazirsa konsoldaki kalkis dugmesine basin."));
			Player->Client_ShowStatusMessage(FText::FromString(Msg), ENotifySeverity::Success);
		}
		break;
	}
}

bool ARocketSiteBase::EnterCabin(APC_PrisonerController* Player)
{
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || bHasLaunched || CurrentStage != ERocketStage::Stage5_ReadyToLaunch || IsInCabin(Prisoner))
	{
		return false;
	}
	const FRotator Facing(0.f, CabinYaw + CabinArriveYaw, 0.f);
	const FVector Arrive = CabinRoot->GetComponentTransform().TransformPosition(CabinArriveLocal) + FVector(0.f, 0.f, Prisoner->GetSimpleCollisionHalfHeight() + 5.f);
	TeleportPrisoner(Prisoner, Player, Arrive, Facing);
	Player->Client_ShowStatusMessage(FText::FromString(TEXT("Roketin icindesin. Bir koltuga otur ve kemerini bagla!")), ENotifySeverity::Success);
	return true;
}

bool ARocketSiteBase::ExitCabin(APC_PrisonerController* Player)
{
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || !IsInCabin(Prisoner))
	{
		return false;
	}
	if (Prisoner->IsSeated())
	{
		Player->Client_ShowStatusMessage(FText::FromString(TEXT("Kemerin bagli, kalkisi bekle.")), ENotifySeverity::Warning);
		return false;
	}
	const FRotator Facing(0.f, GetActorRotation().Yaw + 180.f, 0.f);
	TeleportPrisoner(Prisoner, Player, GetOutsideSpot(), Facing);
	return true;
}

bool ARocketSiteBase::ConfirmLaunch(APC_PrisonerController* Player)
{
	ACH_Prisoner* Pawn = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	ARocketCabinDoor* Button = GetCabinSpot(2);
	// Who: an awake prisoner in the cabin. How far: at the console, by the server's measure
	if (!HasAuthority() || !Pawn || !Player->PlayerState || !Button || Pawn->IsTased() || !IsInCabin(Pawn)
		|| bHasLaunched || bLaunchCountdownActive || CurrentStage != ERocketStage::Stage5_ReadyToLaunch
		|| FVector::DistSquared(Pawn->GetActorLocation(), Button->GetActorLocation()) > FMath::Square(CabinUseDistance))
	{
		return false;
	}
	// How often: shares the cabin [E] rate
	const double Now = GetWorld()->GetTimeSeconds();
	double& Last = LastCabinUse.FindOrAdd(Player->PlayerState, -100.0);
	if (Now - Last < CabinUseInterval)
	{
		return false;
	}
	Last = Now;
	if (LivePassengers(SeatedPrisoners) == 0)
	{
		Player->Client_ShowStatusMessage(FText::FromString(TEXT("Once biri koltuguna otursun.")), ENotifySeverity::Warning);
		return false;
	}
	return StartLaunchCountdown(LaunchConfirmDelay);
}

bool ARocketSiteBase::StartLaunchCountdown(float Seconds)
{
	if (!HasAuthority() || bHasLaunched || bLaunchCountdownActive || CurrentStage != ERocketStage::Stage5_ReadyToLaunch)
	{
		return false;
	}
	bLaunchCountdownActive = true;
	LaunchCountdownRemaining = FMath::Max(0.f, Seconds);
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("ROKET %d SANIYE SONRA KALKIYOR! Koltuguna otur!"), FMath::CeilToInt(LaunchCountdownRemaining))), ENotifySeverity::Warning);
		}
	}
	return true;
}

bool ARocketSiteBase::LeaveRocketSeat(APC_PrisonerController* Player)
{
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || bHasLaunched || !SeatedPrisoners.Contains(Player->PlayerState))
	{
		return false;
	}
	SeatedPrisoners.Remove(Player->PlayerState);
	Prisoner->LeaveSeat();
	Player->Client_ShowStatusMessage(FText::FromString(TEXT("Koltuktan kalktin.")), ENotifySeverity::Info);

	// Nobody left in a chair: the rocket does not leave empty
	if (bLaunchCountdownActive && LivePassengers(SeatedPrisoners) == 0)
	{
		bLaunchCountdownActive = false;
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kalkis iptal: koltukta kimse kalmadi.")), ENotifySeverity::Warning);
			}
		}
	}
	return true;
}

int32 ARocketSiteBase::FindFreeSeat(int32 PreferredSeat) const
{
	auto IsTaken = [this](int32 Index)
	{
		const USceneComponent* Seat = GetSeatComponent(Index);
		for (const APlayerState* PS : SeatedPrisoners)
		{
			const APawn* P = PS ? PS->GetPawn() : nullptr;
			if (P && P->GetRootComponent() && P->GetRootComponent()->GetAttachParent() == Seat)
			{
				return true;
			}
		}
		return false;
	};
	if (PreferredSeat >= 0 && PreferredSeat < MaxSeatCapacity && !IsTaken(PreferredSeat))
	{
		return PreferredSeat;
	}
	for (int32 i = 0; i < FMath::Min(MaxSeatCapacity, SeatMeshes.Num()); ++i)
	{
		if (!IsTaken(i))
		{
			return i;
		}
	}
	return INDEX_NONE;
}

FText ARocketSiteBase::GetInteractPrompt_Implementation() const
{
	if (CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
	{
		return FText::FromString(TEXT("[E] Roket Paneli: Koltuk Ekle"));
	}
	const FName Part = GetNextPartId();
	return HasPartReady(Part)
		? FText::FromString(TEXT("[E] Montaj Tezgahi: ") + GetPartLabel(Part))
		: FText::FromString(TEXT("[E] Roket Paneli: ") + GetPartLabel(Part) + TEXT(" lazim"));
}

bool ARocketSiteBase::CompleteAssemblyStep(APC_PrisonerController* Player, FName PartId)
{
	if (!HasAuthority() || !Player || PartId.IsNone())
	{
		return false;
	}

	if (PartId != GetNextPartId())
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	// G-13: the admin "all items, unlimited" cheat fits the part without spending the team's
	if (Stash && Stash->HasInfiniteItems())
	{
		return DeliverRocketPart(Player, PartId);
	}
	// F5-04: the part comes from the team's rocket parts; a part still in a stash (bought before F5-04) also works
	AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	if (IslandState && IslandState->RocketPartsOwned.Remove(PartId) > 0)
	{
		return DeliverRocketPart(Player, PartId);
	}
	if (!Stash || Stash->TakeItem(true, PartId, 1) == 0)
	{
		return false;
	}
	return DeliverRocketPart(Player, PartId);
}

void ARocketSiteBase::ApplyLoadedStage(ERocketStage Stage, int32 SeatCapacity)
{
	if (!HasAuthority())
	{
		return;
	}
	CurrentStage = Stage;
	if (SeatCapacity > 0)
	{
		MaxSeatCapacity = FMath::Clamp(SeatCapacity, 1, MaxSeats);
	}
	OnRep_CurrentStage();
}

bool ARocketSiteBase::AdminCompleteRocket()
{
	if (!HasAuthority() || bHasLaunched || CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
	{
		return false;
	}
	CurrentStage = ERocketStage::Stage5_ReadyToLaunch;
	AssemblyProgress.Reset();	// nobody is half way through a step any more
	ServerEndRigSession(ERYTactileEndReason::Finished);	// G-15 rig: whoever works at it lets go now, as after the last step
	ForceNetUpdate();
	OnRep_CurrentStage();
	if (AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		IslandState->RocketStage = CurrentStage;
		IslandState->RocketProgressPercent = 100.f;
		// parts bought but not built in are not needed any more (and would go into the save beside a finished rocket)
		IslandState->RocketPartsOwned.Reset();
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketStage, IslandState->RocketProgressPercent);
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("ROKET HAZIR! Konsola basip binebilirsiniz.")), ENotifySeverity::Success);
		}
	}
	return true;
}

bool ARocketSiteBase::DeliverRocketPart(APC_PrisonerController* Player, FName PartId)
{
	if (!HasAuthority() || !Player || PartId.IsNone())
	{
		return false;
	}

	const uint8 NextStageIndex = static_cast<uint8>(CurrentStage) + 1;
	if (NextStageIndex > static_cast<uint8>(ERocketStage::Stage5_ReadyToLaunch))
	{
		return false;
	}

	CurrentStage = static_cast<ERocketStage>(NextStageIndex);
	OnRep_CurrentStage();

	if (AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>())
	{
		IslandState->RocketStage = CurrentStage;
		IslandState->RocketProgressPercent = (static_cast<float>(NextStageIndex) / 5.f) * 100.f;
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketStage, IslandState->RocketProgressPercent);
	}

	return true;
}

bool ARocketSiteBase::InstallExtraSeat(APC_PrisonerController* Player, int32 SeatCost)
{
	if (!HasAuthority() || !Player || MaxSeatCapacity >= 10)
	{
		return false;
	}

	AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	if (IslandState && IslandState->SharedVaultCoins >= SeatCost)
	{
		IslandState->SharedVaultCoins -= SeatCost;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
		MaxSeatCapacity += 1;
		OnRep_CurrentStage(); // F5-05: show the new chair
		return true;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn()))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			if (Stash->SpendPersonalCoins(SeatCost))
			{
				MaxSeatCapacity += 1;
				OnRep_CurrentStage(); // F5-05: show the new chair
				return true;
			}
		}
	}

	return false;
}

void ARocketSiteBase::UpgradeSeatCapacity(int32 NewCapacity)
{
	if (HasAuthority())
	{
		MaxSeatCapacity = FMath::Clamp(NewCapacity, MaxSeatCapacity, 10);
		OnRep_CurrentStage();
	}
}

bool ARocketSiteBase::BoardRocket(APC_PrisonerController* Player, int32 PreferredSeat)
{
	if (!HasAuthority() || !Player || !Player->PlayerState || bHasLaunched)
	{
		return false;
	}

	// A passenger who left the game frees his seat
	SeatedPrisoners.RemoveAll([](const TObjectPtr<APlayerState>& PS) { return PS == nullptr; });

	if (SeatedPrisoners.Num() >= MaxSeatCapacity || SeatedPrisoners.Contains(Player->PlayerState))
	{
		return false;
	}
	const int32 SeatIndex = FindFreeSeat(PreferredSeat);
	if (SeatIndex == INDEX_NONE)
	{
		return false;
	}

	SeatedPrisoners.Add(Player->PlayerState);

	// F5-05 / G-14: the prisoner goes into the cabin room, sits in his chair and rides the rocket from now on
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn()))
	{
		Prisoner->SitInSeat(GetSeatComponent(SeatIndex), ERYSeatPose::Rocket);
	}

	// G-14: no clock any more; the rocket leaves when someone presses the cabin console's button and says yes
	return true;
}

void ARocketSiteBase::ExecuteRocketLaunch()
{
	if (!HasAuthority() || bHasLaunched || !GetWorld())
	{
		return;
	}

	bHasLaunched = true;
	bLaunchCountdownActive = false;
	UpdateCabinSpots();

	// G-14: whoever is in the cabin without a seat is put out on the pad; the cabin leaves with the passengers only
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (Prisoner && !Prisoner->IsSeated() && IsInCabin(Prisoner))
		{
			TeleportPrisoner(Prisoner, PC, GetOutsideSpot(), FRotator(0.f, GetActorRotation().Yaw + 180.f, 0.f));
		}
	}

	Multicast_TriggerLaunchFX();

	GetWorldTimerManager().SetTimer(ResultTimerHandle, this, &ARocketSiteBase::ShowMatchResults, ResultDelay, false);
}

void ARocketSiteBase::ShowMatchResults()
{
	if (!GetWorld())
	{
		return;
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			const bool bEscaped = PC->PlayerState && SeatedPrisoners.Contains(PC->PlayerState);
			const FText Reason = bEscaped
				? FText::FromString(TEXT("Rokete bindin ve adadan kaçtın!"))
				: FText::FromString(TEXT("Koltuk doldu veya yetişemedin — adada mahsur kaldın!"));
			PC->Client_OnMatchEnded(bEscaped, Reason);
		}
	}
}

void ARocketSiteBase::Multicast_TriggerLaunchFX_Implementation()
{
	if (!GetWorld())
	{
		return;
	}
	for (TActorIterator<ARocketLaunchFXController> It(GetWorld()); It; ++It)
	{
		It->TriggerRocketLaunch();
	}
}
