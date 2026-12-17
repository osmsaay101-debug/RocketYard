#include "Escape/RocketSiteBase.h"
#include "AI_And_Events/DockNpc.h"
#include "Environment/RocketLaunchFXController.h"
#include "EngineUtils.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "GameFramework/PlayerState.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

namespace
{
	// In front of the launch pad, facing the cave passage the prisoners arrive through
	const FVector ConsoleSpot(-1800.f, 9560.f, 120.f);
	constexpr float ConsoleYaw = -90.f;

	// Time to watch the launch before the result screen covers it
	constexpr float ResultDelay = 9.f;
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

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FrameFinder(TEXT("/Game/Art/Rocket/SM_Rocket_Stage1_Frame.SM_Rocket_Stage1_Frame"));
	FrameMesh = FrameFinder.Object;
	static ConstructorHelpers::FObjectFinder<UStaticMesh> HullFinder(TEXT("/Game/Art/Rocket/SM_Rocket_Stage2_Hull.SM_Rocket_Stage2_Hull"));
	HullMesh = HullFinder.Object;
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
			break;
		}
	}
	AttachSeatsToRocket();
	OnRep_CurrentStage();
}

void ARocketSiteBase::OnRep_CurrentStage()
{
	const bool bFinished = CurrentStage == ERocketStage::Stage5_ReadyToLaunch;
	if (FinishedRocket)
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
	USceneComponent* RocketRoot = FinishedRocket ? FinishedRocket->GetRootComponent() : nullptr;
	if (!RocketRoot)
	{
		return;
	}
	RocketRoot->SetMobility(EComponentMobility::Movable);
	// Two rings of five inside the hull, each chair facing out to the hull wall
	for (int32 i = 0; i < SeatMeshes.Num(); ++i)
	{
		UStaticMeshComponent* Seat = SeatMeshes[i];
		if (!Seat)
		{
			continue;
		}
		const int32 Ring = i / 5;
		const float Yaw = (i % 5) * 72.f + Ring * 36.f;
		const FVector Out = FRotator(0.f, Yaw, 0.f).Vector();
		Seat->AttachToComponent(RocketRoot, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		Seat->SetRelativeLocationAndRotation(Out * 95.f + FVector(0.f, 0.f, 380.f + Ring * 230.f), FRotator(0.f, Yaw, 0.f));
	}
}

USceneComponent* ARocketSiteBase::GetSeatComponent(int32 SeatIndex) const
{
	return SeatMeshes.IsValidIndex(SeatIndex) ? SeatMeshes[SeatIndex].Get() : nullptr;
}

FName ARocketSiteBase::GetNextPartId() const
{
	if (CurrentStage >= ERocketStage::Stage5_ReadyToLaunch)
	{
		return NAME_None;
	}
	const ERocketStage Next = static_cast<ERocketStage>(static_cast<uint8>(CurrentStage) + 1);
	if (const FRocketPartRow* Row = FindPartRow([Next](const FRocketPartRow& R) { return R.UnlocksStage == Next; }))
	{
		return Row->PartId;
	}
	return NAME_None;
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
	if (!HasAuthority() || !PS || PartId.IsNone())
	{
		return;
	}
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn());
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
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

	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - Entry->LastInputTime < 0.03)
	{
		return; // faster than any key can go up and down
	}
	Entry->LastInputTime = Now;

	const TArray<ERocketAssemblyStep> Steps = GetAssemblySteps(PartId);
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
	const int32 Done = Entry->StepIndex + 1;
	Entry->StepIndex = Done;
	Entry->BoltsDone = 0;
	Entry->Fuel = 0.f;
	Entry->bHolding = false;
	if (Done < Steps.Num())
	{
		Tell(FString::Printf(TEXT("Adim tamam! Siradaki: %s"), *UEnum::GetDisplayValueAsText(Steps[Done]).ToString()), ENotifySeverity::Success);
		return;
	}

	AssemblyProgress.RemoveAll([PS](const FRocketAssemblyProgress& E) { return E.Player == PS; });
	if (CompleteAssemblyStep(Player, PartId))
	{
		Tell(GetNextPartId().IsNone()
			? FString(TEXT("ROKET HAZIR! Konsola basip binebilirsiniz."))
			: FString::Printf(TEXT("Parca takildi! Siradaki: %s"), *GetPartLabel(GetNextPartId())), ENotifySeverity::Success);
	}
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

	if (!HasAuthority() || !bLaunchCountdownActive || bHasLaunched)
	{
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
}

void ARocketSiteBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC || bHasLaunched)
	{
		return;
	}

	if (CurrentStage != ERocketStage::Stage5_ReadyToLaunch)
	{
		PC->Client_OpenRocketAssemblyUI(this);
	}
	else if (SeatedPrisoners.Contains(PC->PlayerState))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Koltugun hazir. Kalkisa %d saniye, roketin yaninda kal!"), FMath::CeilToInt(LaunchCountdownRemaining))), ENotifySeverity::Success);
	}
	else if (SeatedPrisoners.Num() >= MaxSeatCapacity)
	{
		PC->Client_OpenRocketAssemblyUI(this); // Full: the same screen sells an extra seat
	}
	else if (BoardRocket(PC))
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Rokete bindin! Kalkisa %d saniye."), FMath::CeilToInt(LaunchCountdownRemaining))), ENotifySeverity::Success);
	}
}

FText ARocketSiteBase::GetInteractPrompt_Implementation() const
{
	return (CurrentStage == ERocketStage::Stage5_ReadyToLaunch)
		? FText::FromString(TEXT("[E] Rokete Bin"))
		: FText::FromString(TEXT("[E] Roket Montaji: ") + GetPartLabel(GetNextPartId()));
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

bool ARocketSiteBase::BoardRocket(APC_PrisonerController* Player)
{
	if (!HasAuthority() || !Player || !Player->PlayerState || bHasLaunched)
	{
		return false;
	}

	if (SeatedPrisoners.Num() >= MaxSeatCapacity || SeatedPrisoners.Contains(Player->PlayerState))
	{
		return false;
	}

	SeatedPrisoners.Add(Player->PlayerState);

	// F5-05: the prisoner sits in his chair inside the rocket and rides it from now on
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Player->GetPawn()))
	{
		Prisoner->SitInSeat(GetSeatComponent(SeatedPrisoners.Num() - 1), ERYSeatPose::Rocket);
	}

	// The clock starts with the first passenger, so the rocket never leaves empty
	if (!bLaunchCountdownActive)
	{
		bLaunchCountdownActive = true;
		for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("ROKET %d SANIYE SONRA KALKIYOR! Silodaki konsola kos ve bin!"), FMath::CeilToInt(LaunchCountdownRemaining))), ENotifySeverity::Warning);
			}
		}
	}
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

	Multicast_TriggerLaunchFX();

	FTimerHandle ResultTimer;
	GetWorldTimerManager().SetTimer(ResultTimer, this, &ARocketSiteBase::ShowMatchResults, ResultDelay, false);
}

void ARocketSiteBase::ShowMatchResults()
{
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
