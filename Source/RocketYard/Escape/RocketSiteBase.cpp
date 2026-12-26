#include "Escape/RocketSiteBase.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketFlightView.h"
#include "Escape/RocketLaunchButton.h"
#include "Escape/RocketPrelaunchFX.h"
#include "Escape/RocketRigHelper.h"
#include "Escape/RocketTasks.h"
#include "Escape/RocketTaskView.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "Core/RY_PersistTypes.h"
#include "Core/RocketYardScaling.h"
#include "Engine/DataTable.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/RYPrisonerMovementComponent.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "TimerManager.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// In front of the launch pad, facing the cave passage the prisoners arrive through
	const FVector ConsoleSpot(-1800.f, 9560.f, 120.f);
	constexpr float ConsoleYaw = -90.f;

	// The rocket as seen from the console: behind it on the pad, its door towards it
	const FVector RocketOffset(-440.f, 0.f, 65.f);
	constexpr float RocketYaw = -90.f;

	// Rocket coordinates (cm), from Tools/Blender/build_rocket_g53.py
	constexpr float FloorZ = 208.f;
	constexpr float RoomRadius = 190.f;
	constexpr float RoomTop = 480.f;
	constexpr float ChairRadius = 118.f;
	const FVector DoorHinge(47.f, 196.f, 208.f);
	constexpr float DoorOpenYaw = -110.f;
	/** G-173: the details with pumps that stand where a body can go (Tools/UE5/import_rocket_g173.py gives them boxes); the others are small or high up */
	bool HasPumps(int32 PartNumber)
	{
		return PartNumber == 7 || PartNumber == 10;
	}

	const FVector LadderFoot(0.f, 288.f, 0.f);
	const FVector LadderTop(0.f, 216.f, 207.f);
	const FVector RedButton(4.f, 9.f, 284.f);
	// Nobody may stay this near when it lifts off (from the rocket's middle)
	constexpr float PadRadius = 345.f;

	// The door begins to shut this long (s) before lift-off
	constexpr float DoorShutTime = 1.6f;

	/** Moves the prisoner without dropping him inside someone else; if no free spot is found he goes there anyway */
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

	/** Passengers still in the game (one who left leaves a null behind) */
	int32 LivePassengers(const TArray<TObjectPtr<APlayerState>>& Seated)
	{
		int32 Count = 0;
		for (const APlayerState* PS : Seated)
		{
			Count += PS ? 1 : 0;
		}
		return Count;
	}

	void TellEveryone(const UWorld* World, const FString& Text, ENotifySeverity Severity)
	{
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(Text), Severity);
			}
		}
	}

	/** The parts, their numbers and prices */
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
		const UDataTable* Table = RocketPartsData();
		if (Table && Table->GetRowStruct() == FRocketPartRow::StaticStruct())
		{
			for (const TPair<FName, uint8*>& Pair : Table->GetRowMap())
			{
				const FRocketPartRow* Row = reinterpret_cast<const FRocketPartRow*>(Pair.Value);
				if (Row && Pred(*Row))
				{
					return Row;
				}
			}
		}
		return nullptr;
	}
}

// ---------------------------------------------------------------------------------------------------------- the parts

const FRocketPartRow* ARocketSiteBase::FindPart(FName PartId)
{
	return PartId.IsNone() ? nullptr : FindPartRow([PartId](const FRocketPartRow& R) { return R.PartId == PartId; });
}

int32 ARocketSiteBase::GetPartNumber(FName PartId)
{
	const FRocketPartRow* Row = FindPart(PartId);
	return Row ? Row->Number : 0;
}

FName ARocketSiteBase::GetPartAt(int32 Number)
{
	const FRocketPartRow* Row = Number >= 1 && Number <= PartCount ? FindPartRow([Number](const FRocketPartRow& R) { return R.Number == Number; }) : nullptr;
	return Row ? Row->PartId : NAME_None;
}

FString ARocketSiteBase::GetPartLabel(FName PartId)
{
	const FRocketPartRow* Row = FindPart(PartId);
	return Row ? Row->DisplayName.ToString() : PartId.ToString();
}

int32 ARocketSiteBase::GetPartCost(FName PartId)
{
	const FRocketPartRow* Row = FindPart(PartId);
	return Row ? Row->CoinCost : 0;
}

int32 ARocketSiteBase::GetPartPrice(const UObject* WorldContextObject, FName PartId)
{
	return URocketYardScalingLibrary::GetTeamPrice(WorldContextObject, GetPartCost(PartId));
}

int32 ARocketSiteBase::GetPartTask(int32 Number)
{
	const FRocketPartRow* Row = FindPart(GetPartAt(Number));
	for (int32 k = 0; Row && !Row->Task.IsNone() && k < RYRocket::NumTasks; ++k)
	{
		if (Row->Task == FName(RYRocket::TaskName(k)))
		{
			return k;
		}
	}
	return FMath::Max(0, Number - 1) % TasksPerStage; // a table from before: bolts, seam, gauge
}

bool ARocketSiteBase::HasPartReady(FName PartId) const
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return IslandState && !PartId.IsNone() && IslandState->RocketPartsOwned.Contains(PartId);
}

bool ARocketSiteBase::IsPartOwnedOrInstalled(FName PartId) const
{
	const int32 Number = GetPartNumber(PartId);
	return (Number > 0 && Number <= PartsBuilt) || HasPartReady(PartId);
}

int32 ARocketSiteBase::CountPartsAtHand(const APC_PrisonerController* Player) const
{
	const int32 StageEnd = FMath::Min((GetWorkStage() + 1) * TasksPerStage, PartCount);
	int32 Count = 0;
	while (PartsBuilt + Count < StageEnd && PlayerHasPart(Player, GetPartAt(PartsBuilt + Count + 1)))
	{
		++Count;
	}
	return Count;
}

// ---------------------------------------------------------------------------------------------------------- setting up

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

	BuildRocket();
	// The assembly rig next to the console (bolts, seam, fuel tank and gauge)
	BuildRig();
	BuildCans();
}

void ARocketSiteBase::BuildRocket()
{
	auto Asset = [](const TCHAR* Name) -> UStaticMesh*
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Scrap/%s.%s"), Name, Name)).Object;
	};
	auto Mesh = [this](const FString& Name, USceneComponent* Parent, UStaticMesh* Model, bool bSolid)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(Parent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetStaticMesh(Model);
		C->SetCollisionProfileName(bSolid ? TEXT("BlockAll") : TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		return C;
	};

	RocketRoot = CreateDefaultSubobject<USceneComponent>(TEXT("RocketRoot"));
	PadRoot = CreateDefaultSubobject<USceneComponent>(TEXT("PadRoot"));
	for (USceneComponent* C : { RocketRoot.Get(), PadRoot.Get() })
	{
		C->SetupAttachment(RootComponent);
		C->SetMobility(EComponentMobility::Movable);
		C->SetRelativeLocationAndRotation(RocketOffset, FRotator(0.f, RocketYaw, 0.f));
	}

	PadMesh = Mesh(TEXT("PadMesh"), PadRoot, Asset(TEXT("SM_RocketScrap_Pad")), true);
	SkeletonMeshes.Add(Mesh(TEXT("RocketFrame"), RocketRoot, Asset(TEXT("SM_RocketScrap_Frame")), true));
	SkeletonMeshes.Add(Mesh(TEXT("RocketFloor"), RocketRoot, Asset(TEXT("SM_RocketScrap_Floor")), true));
	for (int32 i = 1; i <= PartCount; ++i)
	{
		PartMeshes.Add(Mesh(FString::Printf(TEXT("RocketPart_%02d"), i), RocketRoot, Asset(*FString::Printf(TEXT("SM_RocketPart_%02d"), i)), true));
	}
	for (int32 i = 1; i <= PartCount; ++i) // G-173: a new name, the map does not know them
	{
		const FString Name = FString::Printf(TEXT("SM_RocketDetail_%02d"), i);
		UStaticMesh* Model = ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Detail/%s.%s"), *Name, *Name)).Object;
		UStaticMeshComponent* Detail = Mesh(FString::Printf(TEXT("PartDetail_%02d"), i), RocketRoot, Model, HasPumps(i));
		Detail->SetCastShadow(i == 1 || i == 10 || i == 12); // only what stands free of the hull: legs, pumps, thrusters
		Detail->SetCullDistance(6000.f);
		PartDetails.Add(Detail);
	}
	DoorLeaf = Mesh(TEXT("DoorLeaf"), RocketRoot, Asset(TEXT("SM_RocketPart_06_Door")), true);
	// Open, it stands beside the ladder: it must not catch the one who climbs
	DoorLeaf->SetCollisionResponseToChannel(ECC_Pawn, ECR_Ignore);
	DoorYaw = DoorOpenYaw;
	DoorLeaf->SetRelativeLocationAndRotation(DoorHinge, FRotator(0.f, DoorYaw, 0.f));
	HelmGlow = Mesh(TEXT("HelmGlow"), RocketRoot, Asset(TEXT("SM_RocketPart_11_Glow")), false);
	HelmGlow->SetCastShadow(false);
	Igniter = Mesh(TEXT("Igniter"), PadRoot, Asset(TEXT("SM_RocketPart_12_Igniter")), true);

	CabinLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("CabinLight"));
	CabinLight->SetupAttachment(RocketRoot);
	CabinLight->SetMobility(EComponentMobility::Movable);
	CabinLight->SetRelativeLocation(FVector(0.f, 0.f, 425.f));
	CabinLight->SetIntensityUnits(ELightUnits::Lumens);
	CabinLight->SetIntensity(160.f);
	CabinLight->SetAttenuationRadius(280.f);
	CabinLight->SetLightColor(FLinearColor(1.f, 0.8f, 0.55f));
	CabinLight->SetCastShadows(false);
	CabinLight->MaxDrawDistance = 2500.f;
	CabinLight->MaxDistanceFadeRange = 500.f;

	// The ladder: a plank as steep as its poles, its upper face through foot and top, and a flat one over the sill
	const FVector Up = LadderTop - LadderFoot;
	const FRotator Steep = FRotationMatrix::MakeFromXY(Up, FVector::ForwardVector).Rotator();
	const FVector Outward = FRotationMatrix(Steep).GetUnitAxis(EAxis::Z);
	const FVector Middle = (LadderTop + LadderFoot) * 0.5 - Outward * 5.0;
	const FVector Extents[] = { FVector(Up.Size() * 0.5, 36.f, 5.f), FVector(48.f, 20.f, 4.f) };
	const FVector Places[] = { Middle, FVector(0.f, LadderTop.Y - 20.f, LadderTop.Z - 4.f) };
	for (int32 i = 0; i < 2; ++i)
	{
		UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(*FString::Printf(TEXT("Ladder_%d"), i));
		Box->SetupAttachment(RocketRoot);
		Box->SetMobility(EComponentMobility::Movable);
		Box->SetRelativeLocationAndRotation(Places[i], i == 0 ? Steep : FRotator::ZeroRotator);
		Box->SetBoxExtent(Extents[i]);
		Box->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
		Box->SetCollisionObjectType(ECC_WorldDynamic);
		Box->SetCollisionResponseToAllChannels(ECR_Ignore);
		Box->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
		Box->SetCanEverAffectNavigation(false);
		Box->SetGenerateOverlapEvents(false);
		LadderBoxes.Add(Box);
	}
	LadderBoxes[0]->SetWalkableSlopeOverride(FWalkableSlopeOverride(WalkableSlope_Increase, 80.f));
	LadderBoxes[0]->ComponentTags.Add(URYPrisonerMovementComponent::LadderTag);

	// Three site lamps on the silo's floor; only the strong one throws shadows
	struct FLamp { float X, Y, Lumens, AimZ, Outer, Inner; };
	const FLamp Lamps[] = { { 395.f, 235.f, 200.f, 400.f, 55.f, 10.f }, { -400.f, 200.f, 380.f, 800.f, 42.f, 3.f }, { 330.f, -340.f, 330.f, 760.f, 44.f, 3.f } }; // the far nose gets the most, the tanks beside a lamp little
	UStaticMesh* LampModel = Asset(TEXT("SM_RocketScrap_WorkLamp"));
	UStaticMesh* PaneModel = Asset(TEXT("SM_RocketScrap_WorkLampPane"));
	for (int32 i = 0; i < UE_ARRAY_COUNT(Lamps); ++i)
	{
		const FLamp& L = Lamps[i];
		const FVector Foot(L.X, L.Y, -65.f);
		const FRotator Facing(0.f, FMath::RadiansToDegrees(FMath::Atan2(-L.Y, -L.X)) + 90.f, 0.f); // its front is -Y
		UStaticMeshComponent* Lamp = Mesh(FString::Printf(TEXT("WorkLamp_%d"), i), PadRoot, LampModel, true);
		Lamp->SetRelativeLocationAndRotation(Foot, Facing);
		UStaticMeshComponent* Pane = Mesh(FString::Printf(TEXT("WorkLampPane_%d"), i), Lamp, PaneModel, false);
		Pane->SetCastShadow(false);
		WorkLamps.Add(Lamp);
		WorkLamps.Add(Pane);

		USpotLightComponent* Light = CreateDefaultSubobject<USpotLightComponent>(*FString::Printf(TEXT("WorkLight_%d"), i));
		Light->SetupAttachment(PadRoot);
		Light->SetMobility(EComponentMobility::Movable);
		const FVector At = FVector(L.X, L.Y, 131.f) - FVector(L.X, L.Y, 0.f).GetSafeNormal() * 14.f;
		Light->SetRelativeLocationAndRotation(At, (FVector(0.f, 0.f, L.AimZ) - At).Rotation());
		Light->SetIntensityUnits(ELightUnits::Lumens);
		Light->SetIntensity(L.Lumens);
		Light->SetAttenuationRadius(1100.f);
		Light->SetSourceRadius(6.f);
		Light->SetOuterConeAngle(L.Outer);
		Light->SetInnerConeAngle(L.Inner);
		Light->SetLightColor(FLinearColor(1.f, 0.86f, 0.66f));
		Light->SetCastShadows(i == 0);
		Light->MaxDrawDistance = 4500.f;
		Light->MaxDistanceFadeRange = 800.f;
		WorkLights.Add(Light);
	}

	// Bought parts wait in crates on the console's other side
	UStaticMesh* CrateModel = ConstructorHelpers::FObjectFinder<UStaticMesh>(TEXT("/Game/Art/Props/Gameplay/SM_TradeCrate.SM_TradeCrate")).Object;
	const FTransform Crates[] = {
		FTransform(FRotator(0.f, 14.f, 0.f), FVector(-20.f, 165.f, 0.f)),
		FTransform(FRotator(0.f, -9.f, 0.f), FVector(-35.f, 262.f, 0.f)),
		FTransform(FRotator(0.f, 31.f, 0.f), FVector(45.f, 225.f, 0.f)) };
	for (int32 i = 0; i < UE_ARRAY_COUNT(Crates); ++i)
	{
		UStaticMeshComponent* Crate = Mesh(FString::Printf(TEXT("PartCrate_%d"), i), RootComponent, CrateModel, true);
		Crate->SetRelativeTransform(Crates[i]);
		PartCrates.Add(Crate);
	}
}

void ARocketSiteBase::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	// The editor shows the rig where RigOffset / RigYaw put it, and the rocket of the first day
	PlaceRig();
	UpdateRig();
	ShowParts();
	UpdateCrates();
}

void ARocketSiteBase::BeginPlay()
{
	Super::BeginPlay();

	// A map instance without a placement of its own
	if (GetActorLocation().IsNearlyZero(10.f))
	{
		SetActorLocationAndRotation(ConsoleSpot, FRotator(0.f, ConsoleYaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	}

	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	LaunchButton = GetWorld()->SpawnActor<ARocketLaunchButton>(ARocketLaunchButton::StaticClass(), RocketRoot->GetComponentTransform(), Params);
	if (LaunchButton)
	{
		LaunchButton->AttachToComponent(RocketRoot, FAttachmentTransformRules::SnapToTargetNotIncludingScale);
		LaunchButton->SetActorRelativeLocation(RedButton);
	}

	CrewTable = FRocketCrewRow::Table();
	FlightTable = FRocketFlightRow::Table();
	if (HasAuthority())
	{
		TaskLook = bLookLoaded ? TaskLook : static_cast<uint8>(FMath::RandRange(0, 250)); // G-173; the game mode has put a save in before this
	}
	ShowParts();
	UpdateCrates();
	PlaceRig();
	for (UStaticMeshComponent* Mark : BandMarks)
	{
		if (URYTactileFX::ShowsCosmetics(this))
		{
			URYTactileFX::Paint(Mark, FLinearColor(0.08f, 0.8f, 0.16f), 1.6f); // the green band is easy to find
		}
	}
	UpdateRig();
	SpawnRigHelper();
}

void ARocketSiteBase::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(ResultTimerHandle);
	}
	// The worker is not left at a site that is gone
	if (HasAuthority())
	{
		ServerEndRigSession(ERYTactileEndReason::Interrupted);
		if (IsValid(RigHelper))
		{
			RigHelper->Destroy();
		}
	}
	if (IsValid(LaunchButton))
	{
		LaunchButton->Destroy();
	}
	if (IsValid(HushShow))
	{
		HushShow->Destroy();
	}
	if (IsValid(TaskView))
	{
		TaskView->Destroy();
	}
	if (IsValid(PrelaunchFX))
	{
		PrelaunchFX->Destroy();
	}
	Super::EndPlay(EndPlayReason);
}

void ARocketSiteBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ARocketSiteBase, PartsBuilt);
	DOREPLIFETIME(ARocketSiteBase, SeatedPrisoners);
	DOREPLIFETIME(ARocketSiteBase, bLaunchCountdownActive);
	DOREPLIFETIME(ARocketSiteBase, LaunchCountdownRemaining);
	DOREPLIFETIME(ARocketSiteBase, bHasLaunched);
	DOREPLIFETIME(ARocketSiteBase, LaunchedAt);
	DOREPLIFETIME(ARocketSiteBase, WorkPulse);
	DOREPLIFETIME(ARocketSiteBase, RigHelper);
	DOREPLIFETIME(ARocketSiteBase, WorkerAtRig);
	DOREPLIFETIME(ARocketSiteBase, KeptWork);
	DOREPLIFETIME(ARocketSiteBase, Hush);
	DOREPLIFETIME(ARocketSiteBase, TaskLook);
}

// ---------------------------------------------------------------------------------------------------------- every machine

void ARocketSiteBase::ShowParts()
{
	auto Show = [](UStaticMeshComponent* C, bool bOn, bool bSolid)
	{
		if (C)
		{
			C->SetVisibility(bOn);
			C->SetCollisionEnabled(bOn && bSolid ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		}
	};
	for (int32 i = 0; i < PartMeshes.Num(); ++i)
	{
		Show(PartMeshes[i], i < PartsBuilt, true);
	}
	for (int32 i = 0; i < PartDetails.Num(); ++i)
	{
		Show(PartDetails[i], i < PartsBuilt, HasPumps(i + 1));
	}
	Show(DoorLeaf, PartsBuilt >= 6, true);
	Show(HelmGlow, PartsBuilt >= 11, false);
	Show(Igniter, PartsBuilt >= 12, true);
	CabinLight->SetVisibility(PartsBuilt >= 11);
	if (LaunchButton)
	{
		LaunchButton->SetUsable(PartsBuilt >= 11 && !bHasLaunched);
	}
}

void ARocketSiteBase::OnRep_PartsBuilt(int32 OldValue)
{
	ShowParts();
	UpdateRig();
	UpdateCrates();
	// One part went on just now: a heavy knock and dust at the rocket. A loaded or joined game brings many at once
	if (PartsBuilt == OldValue + 1 && ShowsWorkHere() && PartMeshes.IsValidIndex(PartsBuilt - 1))
	{
		const FBoxSphereBounds Bounds = PartMeshes[PartsBuilt - 1]->Bounds;
		URYTactileFX::Sound(this, StepDoneSound, ERYProcSfx::Thud, Bounds.Origin, 1.f, 0.8f);
		URYTactileFX::Puff(this, Bounds.Origin - FVector(0.f, 0.f, Bounds.BoxExtent.Z), FVector::UpVector, FLinearColor(0.5f, 0.45f, 0.4f), 1.6f);
	}
}

void ARocketSiteBase::UpdateCrates()
{
	// RocketPartsOwned comes with the game state; its arrival calls nobody here, so this looks twice a second
	NextCrateCheck = 0.5f;
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	const int32 Waiting = IslandState ? IslandState->RocketPartsOwned.Num() : 0;
	for (int32 i = 0; i < PartCrates.Num(); ++i)
	{
		if (PartCrates[i] && PartCrates[i]->IsVisible() != (i < Waiting))
		{
			PartCrates[i]->SetVisibility(i < Waiting);
			PartCrates[i]->SetCollisionEnabled(i < Waiting ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
		}
	}
}

void ARocketSiteBase::UpdateDoor(float DeltaSeconds)
{
	const bool bShut = bHasLaunched || (bLaunchCountdownActive && LaunchCountdownRemaining < DoorShutTime);
	const float Goal = bShut ? 0.f : DoorOpenYaw;
	if (!FMath::IsNearlyEqual(DoorYaw, Goal, 0.05f))
	{
		const float Before = DoorYaw;
		DoorYaw = FMath::FInterpConstantTo(DoorYaw, Goal, DeltaSeconds, FMath::Abs(DoorOpenYaw) / (DoorShutTime * 0.7f));
		DoorLeaf->SetRelativeRotation(FRotator(0.f, DoorYaw, 0.f));
		if (bShut && DoorYaw >= -0.05f && Before < -0.05f)
		{
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, DoorLeaf->Bounds.Origin, 1.f, 0.7f);
		}
	}
}

void ARocketSiteBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UpdateDoor(DeltaSeconds);
	NextCrateCheck -= DeltaSeconds;
	if (NextCrateCheck <= 0.f)
	{
		UpdateCrates();
	}
	if (bHasLaunched)
	{
		TickFlight(DeltaSeconds);
	}

	if (URYTactileFX::ShowsCosmetics(this))
	{
		TurnShownBolts(DeltaSeconds);
		UpdateCans(DeltaSeconds);
		UpdateHushView(DeltaSeconds);
		SwitchPrelaunch(bLaunchCountdownActive && !bHasLaunched); // G-173
	}

	if (!HasAuthority())
	{
		return;
	}
	ServerCheckWorker();
	ServerKeepWork(false);
	ServerTickHush(DeltaSeconds);
	if (!bHasLaunched && SeatedPrisoners.Num() > 0)
	{
		// Left the game, or his chair by another rule (admin camera, teleport)
		SeatedPrisoners.RemoveAll([](const TObjectPtr<APlayerState>& PS) { return !PS || !ARocketChair::SatOn(Cast<ACH_Prisoner>(PS->GetPawn())); });
	}
	if (!bLaunchCountdownActive || bHasLaunched)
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

// ---------------------------------------------------------------------------------------------------------- the console

void ARocketSiteBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC || bHasLaunched)
	{
		return;
	}

	// Who: a stunned or seated prisoner uses nothing here
	if (const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()); Prisoner && (Prisoner->IsTased() || Prisoner->IsSeated()))
	{
		return;
	}
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(PC);
	if (HasAuthority() && Tactile && CountPartsAtHand(PC) > 0)
	{
		// G-24: the next part is ready, so this is the assembly. How often: not while he is at it already
		if (Tactile->IsWorkingAt(this))
		{
			return;
		}
		if (!CanUseRig(PC))
		{
			const APlayerState* Busy = RigWorker.IsValid() ? RigWorker->PlayerState.Get() : nullptr;
			// G-160: whoever would have to wait can help
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Tezgâhta %s çalışıyor%s"), IsValid(Busy) ? *Busy->GetPlayerName() : TEXT("biri"),
				IsValid(RigHelper) && RigHelper->IsFree() ? TEXT(". Yandaki kola asıl!") : TEXT(", kol da tutuluyor."))), ENotifySeverity::Info);
			return;
		}
		// How far: the server's own measure, the reach of the session
		if (FVector::Dist(PC->GetPawn()->GetActorLocation(), TactileAnchor()) <= TactileRange())
		{
			ServerBeginWork(PC);
		}
		return;
	}

	// The rocket panel: how far it is, what is missing, how many chairs it has
	PC->Client_OpenRocketAssemblyUI(this);
}

FText ARocketSiteBase::GetInteractPrompt_Implementation() const
{
	if (IsFinished())
	{
		return FText::FromString(TEXT("[E] Roket Paneli"));
	}
	const FString Next = GetPartLabel(GetNextPartId());
	// The prompt is drawn for this machine's own player
	const APC_PrisonerController* Local = GetWorld() ? Cast<APC_PrisonerController>(GetWorld()->GetFirstPlayerController()) : nullptr;
	const bool bReady = CountPartsAtHand(Local) > 0;
	if (bReady && IsValid(WorkerAtRig) && Local && WorkerAtRig != Local->GetPawn() && IsValid(RigHelper) && RigHelper->IsFree())
	{
		return FText::FromString(TEXT("Tezgâh dolu. Yandaki kola asıl!")); // G-160
	}
	return FText::FromString(bReady
		? FString::Printf(TEXT("[E] Montaj Tezgâhı: %s (%d/%d)"), *Next, PartsBuilt + 1, PartCount)
		: FString::Printf(TEXT("[E] Roket Paneli: %s lazım"), *Next));
}

// ---------------------------------------------------------------------------------------------------------- server: parts

void ARocketSiteBase::SetPartsBuilt(int32 Count)
{
	const int32 Old = PartsBuilt;
	PartsBuilt = FMath::Clamp(Count, 0, PartCount);
	ServerForgetWork(); // G-160: what was begun belonged to the part that is on now
	OnRep_PartsBuilt(Old); // the listen-server host gets no OnRep
	ForceNetUpdate();
	if (AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		IslandState->RocketPartsBuilt = PartsBuilt;
		IslandState->RocketProgressPercent = 100.f * PartsBuilt / PartCount;
		// What is on the rocket does not wait in a crate
		IslandState->RocketPartsOwned.RemoveAll([this](FName PartId) { return GetPartNumber(PartId) <= PartsBuilt; });
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketPartsBuilt, IslandState->RocketProgressPercent);
		IslandState->ForceNetUpdate();
	}
}

bool ARocketSiteBase::BuildNextPart(APC_PrisonerController* Player)
{
	if (!HasAuthority() || bHasLaunched || IsFinished() || !PlayerHasPart(Player, GetNextPartId()))
	{
		return false;
	}
	SetPartsBuilt(PartsBuilt + 1); // takes the part from the team's, too
	RYStats::Add(Player, ERYStat::RocketParts); // G-173
	if (IsFinished())
	{
		TellEveryone(GetWorld(), TEXT("ROKET HAZIR! Sandalyene otur, kalkış düğmesi kumanda masasında."), ENotifySeverity::Success);
	}
	return true;
}

void ARocketSiteBase::ApplyLoadedRocket(int32 InPartsBuilt, const TArray<FRYSavedChair>& InChairs)
{
	if (!HasAuthority())
	{
		return;
	}
	HushLogic = FRYHushLogic(); // G-160: a loaded game begins quietly
	PublishHush();
	SetPartsBuilt(InPartsBuilt);
	for (const FRYSavedChair& Chair : InChairs)
	{
		if (CountChairs(false) < MaxSeats)
		{
			SpawnChair(Chair.Look, Chair.Slot);
		}
	}
}

TArray<FRYSavedChair> ARocketSiteBase::SaveChairs() const
{
	TArray<FRYSavedChair> Out;
	for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
	{
		FRYSavedChair Chair;
		Chair.Look = static_cast<uint8>(It->GetLook());
		Chair.Slot = It->GetSlot();
		Out.Add(Chair);
	}
	return Out;
}

bool ARocketSiteBase::AdminCompleteRocket()
{
	if (!HasAuthority() || bHasLaunched || IsFinished())
	{
		return false;
	}
	ServerEndRigSession(ERYTactileEndReason::Finished);	// whoever works at the rig lets go now, as after the last task
	SetPartsBuilt(PartCount);
	// A tied chair for everyone who plays; the loose ones stay where they are
	const int32 Wanted = URocketYardScalingLibrary::GetActivePlayerCount(this);
	for (int32 Slot = 0; Slot < MaxSeats && CountChairs(true) < Wanted && CountChairs(false) < MaxSeats; ++Slot)
	{
		SpawnChair(INDEX_NONE, FindFreeSlot(RocketRoot->GetComponentTransform().TransformPosition(GetChairSlot(Slot).GetLocation())));
	}
	TellEveryone(GetWorld(), TEXT("ROKET HAZIR! Sandalyene otur, kalkış düğmesi kumanda masasında."), ENotifySeverity::Success);
	return true;
}

// ---------------------------------------------------------------------------------------------------------- the chairs

FTransform ARocketSiteBase::GetChairSlot(int32 Slot)
{
	// A ring round the helm, open towards the door; every chair looks at the middle, none of them quite straight
	const float Angle = -HALF_PI + 0.66f + Slot * (TWO_PI - 1.32f) / (MaxSeats - 1);
	const float Yaw = -FMath::RadiansToDegrees(Angle + HALF_PI) + (Slot * 37) % 13 - 6;
	return FTransform(FRotator(0.f, Yaw, 0.f), FVector(ChairRadius * FMath::Cos(Angle), -ChairRadius * FMath::Sin(Angle), FloorZ));
}

int32 ARocketSiteBase::CountChairs(bool bOnlyTied) const
{
	int32 Count = 0;
	for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
	{
		Count += !bOnlyTied || It->GetSlot() != INDEX_NONE ? 1 : 0;
	}
	return Count;
}

int32 ARocketSiteBase::FindFreeSlot(const FVector& Near) const
{
	bool bTaken[MaxSeats] = {};
	for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
	{
		if (It->GetSlot() >= 0 && It->GetSlot() < MaxSeats)
		{
			bTaken[It->GetSlot()] = true;
		}
	}
	const FVector Local = RocketRoot->GetComponentTransform().InverseTransformPosition(Near);
	int32 Best = INDEX_NONE;
	double BestDist = TNumericLimits<double>::Max();
	for (int32 Slot = 0; Slot < MaxSeats; ++Slot)
	{
		const double Dist = FVector::DistSquared2D(Local, GetChairSlot(Slot).GetLocation());
		if (!bTaken[Slot] && Dist < BestDist)
		{
			BestDist = Dist;
			Best = Slot;
		}
	}
	return Best;
}

FTransform ARocketSiteBase::FindDeliverySpot(const AActor* Ignored) const
{
	// In front of the pad, between it and the console, outside the way to the ladder
	const FTransform Pad = PadRoot->GetComponentTransform();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketChairDelivery), false, Ignored);
	FTransform First;
	for (int32 i = 0; i < 16; ++i)
	{
		const float Side = i % 2 == 0 ? 1.f : -1.f;
		const FVector Local(Side * (95.f + 58.f * (i / 2 % 4)), i < 8 ? 385.f : 445.f, 0.f);
		const FVector Over = Pad.TransformPosition(Local + FVector(0.f, 0.f, 60.f));
		const FRotator Facing(0.f, Pad.Rotator().Yaw + 180.f + (i * 53) % 40 - 20, 0.f);
		FHitResult Down;
		if (!GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.f, 0.f, 260.f), ECC_WorldStatic, Params) || Down.ImpactNormal.Z < 0.8f)
		{
			continue;
		}
		if (i == 0 || First.GetLocation().IsZero())
		{
			First = FTransform(Facing, Down.ImpactPoint);
		}
		if (!GetWorld()->OverlapBlockingTestByChannel(Down.ImpactPoint + FVector(0.f, 0.f, 50.f), Facing.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(FVector(26.f, 26.f, 42.f)), Params))
		{
			return FTransform(Facing, Down.ImpactPoint);
		}
	}
	return First.GetLocation().IsZero() ? FTransform(Pad.TransformPosition(FVector(95.f, 385.f, -65.f))) : First;
}

ARocketChair* ARocketSiteBase::SpawnChair(int32 Look, int32 Slot)
{
	if (Look < 0)
	{
		// The first of the eight looks nobody has yet
		TArray<int32> Used;
		for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
		{
			Used.Add(It->GetLook());
		}
		for (Look = 0; Look < MaxSeats - 1 && Used.Contains(Look); ++Look)
		{
		}
	}
	FActorSpawnParameters Params;
	Params.Owner = nullptr;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	ARocketChair* Chair = GetWorld()->SpawnActor<ARocketChair>(ARocketChair::StaticClass(), GetActorTransform(), Params);
	if (Chair)
	{
		Chair->ServerSetup(this, Look, Slot);
	}
	return Chair;
}

bool ARocketSiteBase::ServerAddChair()
{
	return HasAuthority() && !bHasLaunched && CountChairs(false) < MaxSeats && SpawnChair(INDEX_NONE, INDEX_NONE) != nullptr;
}

bool ARocketSiteBase::IsInRocket(const AActor* Actor) const
{
	if (!Actor)
	{
		return false;
	}
	const FVector Local = RocketRoot->GetComponentTransform().InverseTransformPosition(Actor->GetActorLocation());
	return Local.SizeSquared2D() < FMath::Square(RoomRadius) && Local.Z > FloorZ && Local.Z < RoomTop;
}

bool ARocketSiteBase::WasUsedJustNow(const APC_PrisonerController* Player)
{
	const double Now = GetWorld()->GetTimeSeconds();
	double& Last = LastUse.FindOrAdd(Player ? Player->PlayerState.Get() : nullptr, -100.0);
	if (Now - Last < UseInterval)
	{
		return true;
	}
	Last = Now;
	return false;
}

bool ARocketSiteBase::BoardRocket(APC_PrisonerController* Player, ARocketChair* Chair)
{
	ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	if (!HasAuthority() || !Prisoner || !Player->PlayerState || !Chair || bHasLaunched || Prisoner->IsSeated()
		|| Chair->GetSlot() == INDEX_NONE || Chair->GetSitter() || SeatedPrisoners.Contains(Player->PlayerState))
	{
		return false;
	}
	// A passenger who left the game is no longer counted
	SeatedPrisoners.RemoveAll([](const TObjectPtr<APlayerState>& PS) { return PS == nullptr; });
	SeatedPrisoners.Add(Player->PlayerState);
	Prisoner->SitInSeat(Chair->GetSeatPoint(), ERYSeatPose::Rocket);

	const FString Msg = bLaunchCountdownActive ? FString::Printf(TEXT("Oturdun! Kalkışa %d saniye."), FMath::CeilToInt(LaunchCountdownRemaining))
		: IsFinished() ? FString(TEXT("Oturdun. Herkes hazırsa kumanda masasındaki kırmızı düğmeye basın."))
		: FString(TEXT("Oturdun. Roket daha bitmedi."));
	Player->Client_ShowStatusMessage(FText::FromString(Msg), ENotifySeverity::Info);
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

	// Nobody left in a chair: the rocket does not leave empty
	if (bLaunchCountdownActive && LivePassengers(SeatedPrisoners) == 0)
	{
		bLaunchCountdownActive = false;
		TellEveryone(GetWorld(), TEXT("Kalkış iptal: sandalyelerde kimse kalmadı."), ENotifySeverity::Warning);
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------- the launch

void ARocketSiteBase::UseLaunchButton(APC_PrisonerController* Player)
{
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	// Who: an awake prisoner in the rocket. How far: by the server's measure. How often: UseInterval
	if (!HasAuthority() || !Prisoner || !LaunchButton || !Player->PlayerState || bHasLaunched || PartsBuilt < 11 || Prisoner->IsTased() || !IsInRocket(Prisoner)
		|| FVector::DistSquared(Prisoner->GetActorLocation(), LaunchButton->GetActorLocation()) > FMath::Square(UseDistance) || WasUsedJustNow(Player))
	{
		return;
	}
	auto Warn = [Player](const FString& Text) { Player->Client_ShowStatusMessage(FText::FromString(Text), ENotifySeverity::Warning); };
	if (!IsFinished())
	{
		Warn(FString::Printf(TEXT("Daha olmaz: %s takılı değil."), *GetPartLabel(GetNextPartId())));
	}
	else if (bLaunchCountdownActive)
	{
		Warn(FString::Printf(TEXT("Geri sayım başladı: %d saniye!"), FMath::CeilToInt(LaunchCountdownRemaining)));
	}
	else if (LivePassengers(SeatedPrisoners) == 0)
	{
		Warn(TEXT("Önce biri sandalyesine otursun."));
	}
	else
	{
		Player->Client_OpenRocketLaunchConfirm(this);
	}
}

bool ARocketSiteBase::ConfirmLaunch(APC_PrisonerController* Player)
{
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	// Who: an awake prisoner in the rocket. How far: at the helm, by the server's measure. How often: once, then the countdown runs
	if (!HasAuthority() || !Prisoner || !Player->PlayerState || !LaunchButton || Prisoner->IsTased() || !IsInRocket(Prisoner)
		|| bHasLaunched || bLaunchCountdownActive || !IsFinished()
		|| FVector::DistSquared(Prisoner->GetActorLocation(), LaunchButton->GetActorLocation()) > FMath::Square(UseDistance))
	{
		return false;
	}
	if (LivePassengers(SeatedPrisoners) == 0)
	{
		Player->Client_ShowStatusMessage(FText::FromString(TEXT("Önce biri sandalyesine otursun.")), ENotifySeverity::Warning);
		return false;
	}
	return StartLaunchCountdown(LaunchConfirmDelay);
}

bool ARocketSiteBase::StartLaunchCountdown(float Seconds)
{
	if (!HasAuthority() || bHasLaunched || bLaunchCountdownActive || !IsFinished())
	{
		return false;
	}
	bLaunchCountdownActive = true;
	LaunchCountdownRemaining = FMath::Max(0.f, Seconds);
	TellEveryone(GetWorld(), FString::Printf(TEXT("ROKET %d SANİYE SONRA KALKIYOR! Sandalyene otur!"), FMath::CeilToInt(LaunchCountdownRemaining)), ENotifySeverity::Warning);
	return true;
}

FVector ARocketSiteBase::GetOutsideSpot() const
{
	// In front of the console, on the side the prisoners come from
	return GetActorLocation() + GetActorForwardVector() * 170.f + FVector(0.f, 0.f, 95.f);
}

void ARocketSiteBase::ExecuteRocketLaunch()
{
	if (!HasAuthority() || bHasLaunched || !GetWorld())
	{
		return;
	}

	bHasLaunched = true;
	bLaunchCountdownActive = false;

	// Whoever is on the pad, on the ladder or in the rocket without a chair is put out; it leaves with the passengers only
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (Prisoner && !Prisoner->IsSeated())
		{
			const FVector Local = RocketRoot->GetComponentTransform().InverseTransformPosition(Prisoner->GetActorLocation());
			if (Local.SizeSquared2D() < FMath::Square(PadRadius) && Local.Z > -80.f && Local.Z < 1000.f)
			{
				TeleportPrisoner(Prisoner, PC, GetOutsideSpot(), FRotator(0.f, GetActorRotation().Yaw + 180.f, 0.f));
			}
		}
	}

	// G-173: from here on every machine flies it by this time
	const AGameStateBase* State = GetWorld()->GetGameState();
	LaunchedAt = State ? State->GetServerWorldTimeSeconds() : GetWorld()->GetTimeSeconds();
	if (AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>())
	{
		IslandState->SetPhaseTimerFrozen(true); // no nightfall and no counting of the quota on the way up
	}
	for (APlayerState* PS : SeatedPrisoners)
	{
		if (APS_Prisoner* Passenger = Cast<APS_Prisoner>(PS))
		{
			Passenger->Stats.bEscaped = true; // also for one who loses the connection on the way and comes back
			Passenger->ForceNetUpdate();
		}
	}
	ForceNetUpdate();

	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	GetWorldTimerManager().SetTimer(ResultTimerHandle, this, &ARocketSiteBase::ShowMatchResults, Set.Total() + Set.ResultDelay, false);
}

void ARocketSiteBase::BeginFlight()
{
	// Nothing of it is solid any more: it moves too fast for anybody to stand in its way or to be taken along
	ShowParts();
	TArray<USceneComponent*> Flying;
	RocketRoot->GetChildrenComponents(true, Flying);
	for (USceneComponent* Part : Flying)
	{
		if (UPrimitiveComponent* Body = Cast<UPrimitiveComponent>(Part))
		{
			Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		}
	}
	// The chairs put themselves where the rocket is: after it has moved, or the passengers would hang behind it by one picture
	for (TActorIterator<ARocketChair> It(GetWorld()); It; ++It)
	{
		It->AddTickPrerequisiteActor(this);
	}
}

void ARocketSiteBase::TickFlight(float DeltaSeconds)
{
	const AGameStateBase* State = GetWorld()->GetGameState();
	if (!State || LaunchedAt < 0.0)
	{
		return;
	}
	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	const double Real = FMath::Max(0.0, State->GetServerWorldTimeSeconds() - LaunchedAt);
	const bool bBegins = FlightSeconds < 0.0;
	if (bBegins || FMath::Abs(Real - FlightSeconds) > 1.0)
	{
		FlightSeconds = Real; // now it begins, or this machine joined on the way and knows the server's clock only now
	}
	else
	{
		// The client's idea of the server's clock jumps a little now and then: the rocket must not
		const double Next = FlightSeconds + DeltaSeconds;
		FlightSeconds = FMath::Max(FlightSeconds, Next + (Real - Next) * FMath::Min(1.0, DeltaSeconds * 1.5));
	}
	if (bBegins)
	{
		BeginFlight();
		if (URYTactileFX::ShowsCosmetics(this) && FlightSeconds < Set.Total())
		{
			ARocketFlightView::Begin(this);
		}
	}

	Flight = RYFlight::At(FlightSeconds, Set);
	const FTransform Pad = PadRoot->GetComponentTransform();
	RocketRoot->SetWorldLocationAndRotation(Pad.TransformPosition(Flight.Place), Pad.GetRotation() * Flight.Tilt, false, nullptr, ETeleportType::TeleportPhysics);

	if (!bRocketGone && FlightSeconds >= Set.Total())
	{
		// Out of sight. Only who sits in it still sees it
		bRocketGone = true;
		const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
		if (!Viewer || !ARocketChair::SatOn(Cast<ACH_Prisoner>(Viewer->GetPawn())))
		{
			RocketRoot->SetVisibility(false, true);
		}
	}
}

void ARocketSiteBase::ShowMatchResults()
{
	if (!GetWorld())
	{
		return;
	}
	const bool bFirst = ToldResults.Num() == 0;
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		if (!PC || ToldResults.Contains(PC) || (!bFirst && !PC->GetPawn()))
		{
			continue;
		}
		ToldResults.Add(PC);
		APS_Prisoner* PS = PC->GetPlayerState<APS_Prisoner>();
		if (PS)
		{
			PS->ForceNetUpdate(); // the table shows the last numbers
		}
		const bool bEscaped = PS && PS->Stats.bEscaped;
		const FText Reason = bEscaped
			? FText::FromString(TEXT("Rokete bindin ve adadan kaçtın!"))
			: FText::FromString(TEXT("Sandalyen yoktu ya da yetişemedin: adada mahsur kaldın!"));
		PC->Client_OnMatchEnded(bEscaped, Reason);
	}
	// G-173: whoever joins now is told too, as soon as he has a body
	GetWorldTimerManager().SetTimer(ResultTimerHandle, this, &ARocketSiteBase::ShowMatchResults, 1.f, false);
}
