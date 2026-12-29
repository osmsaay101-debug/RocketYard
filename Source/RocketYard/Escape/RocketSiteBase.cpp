#include "Escape/RocketSiteBase.h"
#include "Escape/RocketCargo.h"
#include "Escape/RocketChair.h"
#include "Escape/RocketDelivery.h"
#include "Escape/RocketFitSpot.h"
#include "Escape/RocketEndingScene.h"
#include "Escape/RocketFlightView.h"
#include "Escape/RocketLaunchButton.h"
#include "Escape/RocketPrelaunchFX.h"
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
#include "Materials/MaterialInterface.h"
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
	/** G-217: where the pallet lands (rocket space): beside the scaffold, under the open sky of the crater */
	const FVector DropPlace(-690.f, 0.f, -65.f);

	/** G-216: the panel itself, from the actor on: the ring of the scaffold is where it stood */
	const FVector ConsoleSide(80.f, 330.f, 0.f);

	// The rocket as seen from the actor: behind it on the pad, its door towards it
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

	const FVector RedButton(4.f, 9.f, 284.f);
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

bool ARocketSiteBase::HasPartReady(FName PartId) const
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return IslandState && !PartId.IsNone() && IslandState->RocketPartsOwned.Contains(PartId);
}

bool ARocketSiteBase::IsPartOrdered(FName PartId) const
{
	const AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return IslandState && IslandState->RocketPartsOrdered.ContainsByPredicate([PartId](const FRocketOrder& Order) { return Order.PartId == PartId; });
}

bool ARocketSiteBase::IsPartOwnedOrInstalled(FName PartId) const
{
	return HasPart(GetPartNumber(PartId)) || HasPartReady(PartId) || IsPartOrdered(PartId);
}

int32 ARocketSiteBase::GetWorkStage() const
{
	constexpr int32 Stages = PartCount / TasksPerStage, Whole = (1 << TasksPerStage) - 1;
	for (int32 Stage = 0; Stage < Stages; ++Stage)
	{
		if (((PartsMask >> (Stage * TasksPerStage)) & Whole) != Whole)
		{
			return Stage;
		}
	}
	return Stages - 1;
}

int32 ARocketSiteBase::GetStageTasksDone() const
{
	return FMath::CountBits(static_cast<uint64>((PartsMask >> (GetWorkStage() * TasksPerStage)) & ((1 << TasksPerStage) - 1)));
}

FName ARocketSiteBase::GetNextPartId() const
{
	for (int32 Number = 1; Number <= PartCount; ++Number)
	{
		if (!HasPart(Number))
		{
			return GetPartAt(Number);
		}
	}
	return NAME_None;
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

	BuildPanel();
	BuildRocket();
	BuildScaffold();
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
	SkeletonMeshes.Add(Mesh(TEXT("RocketFloor"), RocketRoot, Asset(TEXT("SM_RocketScrap_Floor2")), true));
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
	// Open, it stands beside the plank: it must not catch the one who walks in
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

	// The step over the sill of the door, from the plank of deck 1 in
	SillStep = CreateDefaultSubobject<UBoxComponent>(TEXT("SillStep"));
	SillStep->SetupAttachment(RocketRoot);
	SillStep->SetMobility(EComponentMobility::Movable);
	SillStep->SetRelativeLocation(FVector(0.f, 196.f, 204.f));
	SillStep->SetBoxExtent(FVector(48.f, 22.f, 4.f));
	SillStep->SetCollisionEnabled(ECollisionEnabled::QueryAndPhysics);
	SillStep->SetCollisionObjectType(ECC_WorldDynamic);
	SillStep->SetCollisionResponseToAllChannels(ECR_Ignore);
	SillStep->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	SillStep->SetCanEverAffectNavigation(false);
	SillStep->SetGenerateOverlapEvents(false);

	// Three site lamps on the cave's floor, clear of where parts are fitted: the strong one at the open left front (G-282), it alone throws shadows
	struct FLamp { float X, Y, Lumens, AimZ, Outer, Inner; };
	const FLamp Lamps[] = { { -400.f, 185.f, 400.f, 580.f, 55.f, 10.f }, { -250.f, -175.f, 380.f, 760.f, 46.f, 3.f }, { 150.f, -262.f, 330.f, 760.f, 46.f, 3.f } };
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

}

void ARocketSiteBase::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);
	ShowParts(); // the editor shows the rocket of the first day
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

	FlightTable = FRocketFlightRow::Table();
	if (HasAuthority())
	{
		TaskLook = bLookLoaded ? TaskLook : static_cast<uint8>(FMath::RandRange(0, 250)); // G-173; the game mode has put a save in before this
	}
	ShowParts();
	SpawnFitSpots();
}

void ARocketSiteBase::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().ClearTimer(ResultTimerHandle);
	}
	if (HasAuthority())
	{
		for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
		{
			It->Destroy(); // nobody is left at work at a site that is gone
		}
		if (IsValid(Delivery))
		{
			Delivery->Destroy();
		}
	}
	if (IsValid(LaunchButton))
	{
		LaunchButton->Destroy();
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

	DOREPLIFETIME(ARocketSiteBase, PartsMask);
	DOREPLIFETIME(ARocketSiteBase, SeatedPrisoners);
	DOREPLIFETIME(ARocketSiteBase, bLaunchCountdownActive);
	DOREPLIFETIME(ARocketSiteBase, LaunchCountdownRemaining);
	DOREPLIFETIME(ARocketSiteBase, bHasLaunched);
	DOREPLIFETIME(ARocketSiteBase, Ending);
	DOREPLIFETIME(ARocketSiteBase, LaunchedAt);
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
		Show(PartMeshes[i], HasPart(i + 1), true);
	}
	for (int32 i = 0; i < PartDetails.Num(); ++i)
	{
		Show(PartDetails[i], HasPart(i + 1), HasPumps(i + 1));
	}
	for (int32 i = 0; i < PanelPartLamps.Num(); ++i)
	{
		Show(PanelPartLamps[i], HasPart(i + 1), false); // G-269
	}
	Show(DoorLeaf, HasPart(6), true);
	Show(HelmGlow, HasPart(11), false);
	Show(Igniter, HasPart(12), true);
	CabinLight->SetVisibility(HasPart(11));
	if (LaunchButton)
	{
		LaunchButton->SetUsable(HasPart(11) && !bHasLaunched);
	}
}

void ARocketSiteBase::OnRep_PartsMask(int32 OldValue)
{
	PartsBuilt = FMath::CountBits(static_cast<uint64>(PartsMask));
	ShowParts();
	RefreshFitSpots();
	// One part went on just now: a heavy knock and dust at the rocket. A loaded or joined game brings many at once
	const int32 New = PartsMask & ~OldValue;
	if (New != 0 && (New & (New - 1)) == 0 && ShowsWorkHere())
	{
		const int32 Index = FMath::CountTrailingZeros(static_cast<uint32>(New));
		if (PartMeshes.IsValidIndex(Index))
		{
			const FBoxSphereBounds Bounds = PartMeshes[Index]->Bounds;
			URYTactileFX::Sound(this, nullptr, ERYProcSfx::Thud, Bounds.Origin, 1.f, 0.8f);
			URYTactileFX::Puff(this, Bounds.Origin - FVector(0.f, 0.f, Bounds.BoxExtent.Z), FVector::UpVector, FLinearColor(0.5f, 0.45f, 0.4f), 1.2f);
		}
	}
}

void ARocketSiteBase::RefreshFitSpots()
{
	if (GetWorld())
	{
		for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
		{
			It->Refresh();
		}
	}
}

bool ARocketSiteBase::ShowsWorkHere() const
{
	// A player who just joined gets the parts with the site itself: that is no work being done now
	const UWorld* World = GetWorld();
	if (!World || !World->GetGameInstance() || !URYTactileFX::ShowsCosmetics(this) || (!HasAuthority() && GetGameTimeSinceCreation() < 1.f))
	{
		return false;
	}
	const APlayerController* Local = World->GetGameInstance()->GetFirstLocalPlayerController(World);
	if (!Local)
	{
		return false;
	}
	FVector ViewLoc;
	FRotator ViewRot;
	Local->GetPlayerViewPoint(ViewLoc, ViewRot);
	return FVector::DistSquared(ViewLoc, PadRoot->GetComponentLocation()) < FMath::Square(4000.0);
}

void ARocketSiteBase::Debug_ShowParts(int32 Count)
{
	PartsMask = (1 << FMath::Clamp(Count, 0, PartCount)) - 1;
	PartsBuilt = FMath::Clamp(Count, 0, PartCount);
	ShowParts();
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
	UpdateFlaps(DeltaSeconds);
	if (bHasLaunched)
	{
		TickFlight(DeltaSeconds);
	}

	if (URYTactileFX::ShowsCosmetics(this))
	{
		SwitchPrelaunch(bLaunchCountdownActive && !bHasLaunched); // G-173
		PanelChairsIn -= DeltaSeconds;
		if (PanelChairsIn <= 0.f)
		{
			PanelChairsIn = 0.5f;
			ShowPanelChairs(); // G-269
		}
	}

	if (!HasAuthority())
	{
		return;
	}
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

// ---------------------------------------------------------------------------------------------------------- the panel

void ARocketSiteBase::BuildPanel()
{
	auto Model = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Rocket/Panel/%s.%s"), Name, Name)).Object;
	};
	auto Glow = [](const TCHAR* Name)
	{
		return ConstructorHelpers::FObjectFinder<UMaterialInterface>(*FString::Printf(TEXT("/Game/Art/Rocket/Panel/Materials/%s.%s"), Name, Name)).Object;
	};

	ConsoleMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ConsoleMesh"));
	ConsoleMesh->SetupAttachment(RootComponent);
	ConsoleMesh->SetRelativeLocation(ConsoleSide); // G-216: beside the door, outside the scaffold
	ConsoleMesh->SetCollisionProfileName(TEXT("BlockAll"));
	ConsoleMesh->SetStaticMesh(Model(TEXT("SM_RocketPanel")));

	// It stands where its own lamp hangs on a bent pipe
	ConsoleLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("ConsoleLight"));
	ConsoleLight->SetupAttachment(RootComponent);
	ConsoleLight->SetRelativeLocation(ConsoleSide + FVector(40.f, -16.f, 188.f));
	ConsoleLight->SetIntensityUnits(ELightUnits::Lumens);
	ConsoleLight->SetIntensity(90.f);
	ConsoleLight->SetAttenuationRadius(500.f);
	ConsoleLight->SetSourceRadius(8.f);
	ConsoleLight->SetLightColor(FLinearColor(1.f, 0.88f, 0.72f));
	ConsoleLight->SetCastShadows(false);
	ConsoleLight->MaxDrawDistance = 3500.f;
	ConsoleLight->MaxDistanceFadeRange = 600.f;

	// Where the lamps sit and which way they look: printed by Tools/Blender/build_rocket_panel_g269.py
	static const FVector Parts[PartCount] = {
		FVector(-17.21, 15.00, 124.37),
		FVector(-18.45, 0.00, 135.50),
		FVector(-19.56, 0.00, 144.63),
		FVector(-20.61, 4.80, 153.37),
		FVector(-23.84, 0.00, 180.18),
		FVector(-20.61, -4.80, 153.37),
		FVector(-22.58, -4.80, 169.75),
		FVector(-22.58, 4.80, 169.75),
		FVector(-20.11, 15.20, 148.39),
		FVector(-17.21, 0.00, 124.37),
		FVector(-21.59, 0.00, 161.51),
		FVector(-20.11, -15.20, 148.39),
	};
	static const FVector Chairs[MaxSeats] = {
		FVector(-16.45, 15.00, 109.25),
		FVector(-16.45, 10.00, 109.25),
		FVector(-16.45, 5.00, 109.25),
		FVector(-16.45, 0.00, 109.25),
		FVector(-16.45, -5.00, 109.25),
		FVector(-16.45, -10.00, 109.25),
		FVector(-16.45, -15.00, 109.25),
		FVector(-16.45, -20.00, 109.25),
	};
	const FRotator Facing = FRotationMatrix::MakeFromZ(FVector(0.9928, 0.0, 0.1197)).Rotator();
	UStaticMesh* Lens = Model(TEXT("SM_RocketPanel_Lens"));
	auto Lamp = [&](const FString& Name, const FVector& At, const FVector& Size, UMaterialInterface* Light)
	{
		UStaticMeshComponent* C = CreateDefaultSubobject<UStaticMeshComponent>(*Name);
		C->SetupAttachment(ConsoleMesh);
		C->SetRelativeLocationAndRotation(At, Facing);
		C->SetRelativeScale3D(Size);
		C->SetStaticMesh(Lens);
		C->SetMaterial(0, Light);
		C->SetCollisionProfileName(TEXT("NoCollision"));
		C->SetCanEverAffectNavigation(false);
		C->SetGenerateOverlapEvents(false);
		C->SetCastShadow(false);
		C->SetCullDistance(3000.f);
		C->SetVisibility(false);
		return C;
	};
	UMaterialInterface* Green = Glow(TEXT("MI_RocketPanel_Green"));
	UMaterialInterface* Amber = Glow(TEXT("MI_RocketPanel_Amber"));
	for (int32 i = 0; i < PartCount; ++i)
	{
		PanelPartLamps.Add(Lamp(FString::Printf(TEXT("PanelPart_%02d"), i + 1), Parts[i], FVector::OneVector, Green));
	}
	for (int32 i = 0; i < MaxSeats; ++i)
	{
		PanelChairLamps.Add(Lamp(FString::Printf(TEXT("PanelChair_%d"), i + 1), Chairs[i], FVector(0.88, 0.88, 1.05), Amber));
	}
}

void ARocketSiteBase::ShowPanelChairs()
{
	const int32 Tied = CountChairs(true);
	for (int32 i = 0; i < PanelChairLamps.Num(); ++i)
	{
		if (PanelChairLamps[i])
		{
			PanelChairLamps[i]->SetVisibility(i < Tied);
		}
	}
}

// ---------------------------------------------------------------------------------------------------------- server: parts

void ARocketSiteBase::SetPartsMask(int32 Mask)
{
	const int32 Old = PartsMask;
	PartsMask = Mask & ((1 << PartCount) - 1);
	OnRep_PartsMask(Old); // the listen-server host gets no OnRep
	ForceNetUpdate();
	if (AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		IslandState->RocketPartsBuilt = PartsBuilt;
		IslandState->RocketProgressPercent = 100.f * PartsBuilt / PartCount;
		// What is on the rocket neither lies in the cave nor is on its way
		IslandState->RocketPartsOwned.RemoveAll([this](FName PartId) { return HasPart(GetPartNumber(PartId)); });
		IslandState->RocketPartsOrdered.RemoveAll([this](const FRocketOrder& Order) { return HasPart(GetPartNumber(Order.PartId)); });
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketPartsBuilt, IslandState->RocketProgressPercent);
		IslandState->ForceNetUpdate();
	}
	for (int32 Number = 1; Number <= PartCount; ++Number)
	{
		if (HasPart(Number))
		{
			RemoveCargo(Number);
		}
	}
}

bool ARocketSiteBase::HasFreeParts(const APC_PrisonerController* Player) const
{
	const ACH_Prisoner* Prisoner = Player ? Cast<ACH_Prisoner>(Player->GetPawn()) : nullptr;
	const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	return Stash && Stash->HasInfiniteItems();
}

bool ARocketSiteBase::FitPart(APC_PrisonerController* Player, int32 Number)
{
	if (!HasAuthority() || bHasLaunched || !IsPartOpen(Number))
	{
		return false;
	}
	const int32 Stage = GetWorkStage();
	SetPartsMask(PartsMask | (1 << (Number - 1))); // takes the part from the team's, too
	RYStats::Add(Player, ERYStat::RocketParts); // G-173
	const FString Label = GetPartLabel(GetPartAt(Number));
	if (IsFinished())
	{
		TellEveryone(GetWorld(), TEXT("ROKET HAZIR! Sandalyene otur, kalkış düğmesi kumanda masasında."), ENotifySeverity::Success);
	}
	else
	{
		TellEveryone(GetWorld(), FString::Printf(TEXT("%s takıldı! Roket %d/%d.%s"), *Label, PartsBuilt, PartCount,
			GetWorkStage() != Stage ? TEXT(" Sıradaki üç parça takılabilir.") : TEXT("")), ENotifySeverity::Success);
	}
	return true;
}

// ---------------------------------------------------------------------------------------------------------- server: orders and loads

ARocketFitSpot* ARocketSiteBase::GetFitSpot(int32 Number) const
{
	for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
	{
		if (It->GetNumber() == Number)
		{
			return *It;
		}
	}
	return nullptr;
}

void ARocketSiteBase::SpawnFitSpots()
{
	if (!HasAuthority() || !GetWorld() || GetFitSpot(1))
	{
		return;
	}
	for (int32 Number = 1; Number <= PartCount; ++Number)
	{
		const FTransform Where = ARocketFitSpot::PlaceOnRocket(Number) * PadRoot->GetComponentTransform();
		if (ARocketFitSpot* Spot = GetWorld()->SpawnActorDeferred<ARocketFitSpot>(ARocketFitSpot::StaticClass(), Where, this, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Spot->SetFlags(RF_Transient);
			Spot->ServerSetup(this, Number);
			Spot->FinishSpawning(Where);
		}
	}
}

FTransform ARocketSiteBase::GetDropPlace() const
{
	return FTransform(FRotator(0.f, 7.f, 0.f), DropPlace) * PadRoot->GetComponentTransform();
}

FTransform ARocketSiteBase::FindCargoSpot(const AActor* Ignored) const
{
	// Two rings round the pallet, on the cave's floor, never on it: the next one lands there
	const FTransform Drop = GetDropPlace();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketCargoSpot), false, Ignored);
	Params.AddIgnoredActor(Delivery);
	FTransform First;
	bool bFirst = true;
	for (int32 i = 0; i < 24; ++i)
	{
		const bool bInner = i < 10;
		const float Angle = bInner ? i * 36.f + 18.f : (i - 10) * 25.7f;
		const FVector Way = FRotator(0.f, Angle, 0.f).Vector();
		const FVector Over = Drop.TransformPosition(Way * (bInner ? 168.0 : 265.0) + FVector(0.0, 0.0, 110.0));
		const FRotator Facing(0.f, Drop.Rotator().Yaw + Angle + (i * 47) % 30 - 15, 0.f);
		FHitResult Down;
		if (!GetWorld()->LineTraceSingleByChannel(Down, Over, Over - FVector(0.0, 0.0, 260.0), ECC_WorldStatic, Params) || Down.ImpactNormal.Z < 0.8)
		{
			continue;
		}
		if (bFirst)
		{
			bFirst = false;
			First = FTransform(Facing, Down.ImpactPoint);
		}
		if (!GetWorld()->OverlapBlockingTestByChannel(Down.ImpactPoint + FVector(0.0, 0.0, 48.0), Facing.Quaternion(), ECC_Pawn, FCollisionShape::MakeBox(FVector(26.0, 38.0, 38.0)), Params))
		{
			return FTransform(Facing, Down.ImpactPoint);
		}
	}
	return bFirst ? FTransform(Drop.Rotator(), Drop.TransformPosition(FVector(168.0, 0.0, 0.0))) : First;
}

void ARocketSiteBase::RemoveCargo(int32 Number)
{
	if (HasAuthority() && GetWorld())
	{
		for (TActorIterator<ARocketCargo> It(GetWorld()); It; ++It)
		{
			if (It->GetNumber() == Number)
			{
				It->ServerRemove();
			}
		}
	}
}

void ARocketSiteBase::SpawnCargo(int32 Number)
{
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	Params.ObjectFlags |= RF_Transient;
	if (ARocketCargo* Cargo = GetWorld()->SpawnActor<ARocketCargo>(ARocketCargo::StaticClass(), GetDropPlace(), Params))
	{
		Cargo->ServerSetup(this, Number);
	}
}

void ARocketSiteBase::ServerUnpack(const TArray<uint8>& Numbers)
{
	for (const uint8 Number : Numbers)
	{
		const ARocketFitSpot* Spot = GetFitSpot(Number);
		if (HasAuthority() && !HasPart(Number) && !(Spot && Spot->IsHung()))
		{
			RemoveCargo(Number); // never two of one part
			SpawnCargo(Number);
		}
	}
}

void ARocketSiteBase::SpawnDelivery(const TArray<uint8>& Numbers, bool bLiesThere)
{
	if (IsValid(Delivery))
	{
		Delivery->ServerOpen(); // nobody opened the last one: its loads must not go with it
		Delivery->Destroy();
	}
	const FTransform Where = GetDropPlace();
	Delivery = GetWorld()->SpawnActorDeferred<ARocketDelivery>(ARocketDelivery::StaticClass(), Where, this, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn);
	if (Delivery)
	{
		Delivery->SetFlags(RF_Transient);
		Delivery->ServerSetup(this, Numbers, bLiesThere);
		Delivery->FinishSpawning(Where);
		if (bLiesThere)
		{
			Delivery->ServerOpen();
		}
	}
}

void ARocketSiteBase::ServerSendOrders()
{
	AGS_IslandState* IslandState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (!HasAuthority() || bHasLaunched || !IslandState)
	{
		return;
	}
	TArray<uint8> Numbers;
	for (int32 i = IslandState->RocketPartsOrdered.Num() - 1; i >= 0; --i)
	{
		const FRocketOrder Order = IslandState->RocketPartsOrdered[i];
		const int32 Number = GetPartNumber(Order.PartId);
		if (Order.DueDay <= IslandState->CurrentDay && Number > 0)
		{
			IslandState->RocketPartsOrdered.RemoveAt(i);
			if (!HasPart(Number))
			{
				IslandState->RocketPartsOwned.AddUnique(Order.PartId);
				Numbers.AddUnique(static_cast<uint8>(Number));
			}
		}
	}
	if (Numbers.Num() > 0)
	{
		Numbers.Sort();
		IslandState->OnRocketProgressUpdated.Broadcast(IslandState->RocketPartsBuilt, IslandState->RocketProgressPercent);
		IslandState->ForceNetUpdate();
		SpawnDelivery(Numbers, false);
		TellEveryone(GetWorld(), TEXT("Siparişin yolda! Helikopter yanardağın deliğinden bırakacak."), ENotifySeverity::Info);
	}
}

// ---------------------------------------------------------------------------------------------------------- server: saves

void ARocketSiteBase::ApplyLoadedRocket(int32 InPartsMask, const TArray<FRYSavedChair>& InChairs)
{
	if (!HasAuthority())
	{
		return;
	}
	SetPartsMask(InPartsMask);
	for (const FRYSavedChair& Chair : InChairs)
	{
		if (CountChairs(false) < MaxSeats)
		{
			SpawnChair(Chair.Look, Chair.Slot);
		}
	}
}

void ARocketSiteBase::SaveWork(TArray<FRYSavedFit>& OutFits, int32& OutLook) const
{
	OutLook = TaskLook;
	OutFits.Reset();
	for (TActorIterator<ARocketFitSpot> It(GetWorld()); It; ++It)
	{
		if (It->IsHung() && !HasPart(It->GetNumber()))
		{
			It->Save(OutFits.AddDefaulted_GetRef());
		}
	}
}

void ARocketSiteBase::ApplyLoadedWork(const TArray<FRYSavedFit>& InFits, int32 InLook)
{
	if (!HasAuthority())
	{
		return;
	}
	if (InLook >= 0)
	{
		TaskLook = static_cast<uint8>(FMath::Clamp(InLook, 0, 250)); // the kept work belongs to it
		bLookLoaded = true;
	}
	SpawnFitSpots();
	for (const FRYSavedFit& Fit : InFits)
	{
		if (ARocketFitSpot* Spot = GetFitSpot(Fit.Number); Spot && !HasPart(Fit.Number))
		{
			Spot->ApplyLoaded(Fit);
		}
	}
	// What was delivered lies at the open pallet again
	const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	TArray<uint8> Waiting;
	for (const FName PartId : IslandState ? IslandState->RocketPartsOwned : TArray<FName>())
	{
		const int32 Number = GetPartNumber(PartId);
		const ARocketFitSpot* Spot = GetFitSpot(Number);
		if (Number > 0 && !HasPart(Number) && !(Spot && Spot->IsHung()))
		{
			Waiting.AddUnique(static_cast<uint8>(Number));
		}
	}
	if (Waiting.Num() > 0)
	{
		SpawnDelivery(Waiting, true);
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
	SetPartsMask((1 << PartCount) - 1); // whoever works at a part lets go now (ARocketFitSpot::Refresh)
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
	// In front of the scaffold, outside the way to its stairs
	const FTransform Pad = PadRoot->GetComponentTransform();
	FCollisionQueryParams Params(SCENE_QUERY_STAT(RocketChairDelivery), false, Ignored);
	FTransform First;
	for (int32 i = 0; i < 16; ++i)
	{
		const float Side = i % 2 == 0 ? 1.f : -1.f;
		const FVector Local(Side * (95.f + 58.f * (i / 2 % 4)), i < 8 ? 525.f : 585.f, 0.f);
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
	return First.GetLocation().IsZero() ? FTransform(Pad.TransformPosition(FVector(95.f, 525.f, -65.f))) : First;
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
	if (!HasAuthority() || !Prisoner || !LaunchButton || !Player->PlayerState || bHasLaunched || !HasPart(11) || Prisoner->IsTased() || !IsInRocket(Prisoner)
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
	// In front of the scaffold, on the side the prisoners come from
	return GetActorLocation() + GetActorForwardVector() * 170.f + FVector(0.f, 0.f, 95.f);
}

static TAutoConsoleVariable<int32> CVarEnding(
	TEXT("ry.Ending"),
	-1,
	TEXT("How the rocket's flight ends. -1 = everybody is in it: on the moon, else it blows up; 0 = it is lost in the sky; 1 = moon; 2 = blows up. Read by the server at the ignition."),
	ECVF_Default);

ERYRocketEnding ARocketSiteBase::FindEnding() const
{
	if (const int32 Mode = CVarEnding.GetValueOnGameThread(); Mode >= 0)
	{
		return static_cast<ERYRocketEnding>(FMath::Min(Mode, 2));
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		const APlayerController* PC = It->Get();
		if (PC && Cast<ACH_Prisoner>(PC->GetPawn()) && !SeatedPrisoners.Contains(PC->PlayerState))
		{
			return ERYRocketEnding::Explosion; // somebody was left behind
		}
	}
	return ERYRocketEnding::Moon;
}

TArray<TArray<UStaticMeshComponent*>> ARocketSiteBase::GetPieces() const
{
	TArray<TArray<UStaticMeshComponent*>> Out;
	for (int32 i = 0; i < PartMeshes.Num(); ++i)
	{
		TArray<UStaticMeshComponent*>& Piece = Out.AddDefaulted_GetRef();
		Piece.Add(PartMeshes[i]);
		if (PartDetails.IsValidIndex(i))
		{
			Piece.Add(PartDetails[i]);
		}
	}
	for (UStaticMeshComponent* Bones : SkeletonMeshes)
	{
		Out.Add({ Bones });
	}
	Out.Add({ DoorLeaf });
	return Out;
}

void ARocketSiteBase::ExecuteRocketLaunch()
{
	if (!HasAuthority() || bHasLaunched || !GetWorld())
	{
		return;
	}

	bHasLaunched = true;
	bLaunchCountdownActive = false;

	// Whoever is on the pad, on the scaffold or in the rocket without a chair is put out; it leaves with the passengers only
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
		if (Prisoner && !Prisoner->IsSeated())
		{
			const FVector Local = RocketRoot->GetComponentTransform().InverseTransformPosition(Prisoner->GetActorLocation());
			if (IsOnScaffold(Local))
			{
				TeleportPrisoner(Prisoner, PC, GetOutsideSpot(), FRotator(0.f, GetActorRotation().Yaw + 180.f, 0.f));
			}
		}
	}

	// G-173: from here on every machine flies it by this time
	Ending = FindEnding();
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
			Passenger->Stats.bEscaped = Ending != ERYRocketEnding::Explosion; // also for one who loses the connection on the way and comes back
			Passenger->ForceNetUpdate();
		}
	}
	ForceNetUpdate();

	const FRocketFlightRow& Set = FRocketFlightRow::Get();
	GetWorldTimerManager().SetTimer(ResultTimerHandle, this, &ARocketSiteBase::ShowMatchResults, RYEnding::Total(Ending, Set) + Set.ResultDelay, false);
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
		if (URYTactileFX::ShowsCosmetics(this) && FlightSeconds < FMath::Min<double>(Set.Total(), RYEnding::SceneFrom(Ending, Set)))
		{
			ARocketFlightView::Begin(this);
		}
	}
	if (!bEndingShown && FlightSeconds >= RYEnding::SceneFrom(Ending, Set))
	{
		bEndingShown = true;
		if (URYTactileFX::ShowsCosmetics(this) && !IsFlightOver())
		{
			ARocketEndingScene::Begin(this);
		}
	}

	Flight = RYEnding::At(Ending, FlightSeconds, Set);
	const FTransform Pad = PadRoot->GetComponentTransform();
	RocketRoot->SetWorldLocationAndRotation(Pad.TransformPosition(Flight.Place), Pad.GetRotation() * Flight.Tilt, false, nullptr, ETeleportType::TeleportPhysics);

	if (!bRocketGone && Ending != ERYRocketEnding::Moon && IsFlightOver())
	{
		// Out of sight, or in pieces. Only who sits in it still sees it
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
		const bool bSat = PS && SeatedPrisoners.Contains(PS);
		const FText Reason = Ending == ERYRocketEnding::Moon && bEscaped ? INVTEXT("Hep birlikte adadan kaçtınız! Ama aya çakıldınız.")
			: Ending == ERYRocketEnding::Explosion && bSat ? INVTEXT("Birini geride bıraktınız, roket infilak etti!")
			: Ending == ERYRocketEnding::Explosion ? INVTEXT("Seni bırakıp gittiler, roket infilak etti!")
			: bEscaped ? INVTEXT("Rokete bindin ve adadan kaçtın!")
			: INVTEXT("Sandalyen yoktu ya da yetişemedin: adada mahsur kaldın!");
		PC->Client_OnMatchEnded(bEscaped, Reason);
	}
	// G-173: whoever joins now is told too, as soon as he has a body
	GetWorldTimerManager().SetTimer(ResultTimerHandle, this, &ARocketSiteBase::ShowMatchResults, 1.f, false);
}
