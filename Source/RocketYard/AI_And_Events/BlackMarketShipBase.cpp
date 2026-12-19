#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/DockNpc.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

namespace
{
	// On the dorm pier next to the moored black market ship
	const FVector MarketSpot(22600.f, -15030.f, 155.f);
	constexpr float MarketYaw = 90.f;
}

ABlackMarketShipBase::ABlackMarketShipBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	static ConstructorHelpers::FObjectFinder<UDataTable> BMTableFinder(TEXT("/Game/Data/DT_BlackMarket.DT_BlackMarket"));
	if (BMTableFinder.Succeeded())
	{
		BlackMarketTable = BMTableFinder.Object;
	}

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));

	StallMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("StallMesh"));
	StallMesh->SetupAttachment(Root);
	StallMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrateFinder(TEXT("/Game/Art/Cave/SM_Cave_CrateStack.SM_Cave_CrateStack"));
	if (CrateFinder.Succeeded())
	{
		StallMesh->SetStaticMesh(CrateFinder.Object);
		StallMesh->SetRelativeScale3D(FVector(0.62f));
	}

	SmugglerMesh = FDockNpc::Create(this, Root, FVector(0.f, 105.f, 0.f));
	InteractBox = FDockNpc::CreateInteractBox(this, Root, FVector(0.f, 45.f, 85.f), FVector(62.f, 105.f, 90.f));

	StallLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("StallLight"));
	StallLight->SetupAttachment(Root);
	StallLight->SetRelativeLocation(FVector(35.f, 45.f, 190.f));
	StallLight->SetIntensityUnits(ELightUnits::Lumens);
	StallLight->SetIntensity(800.f);
	StallLight->SetAttenuationRadius(480.f);
	StallLight->SetLightColor(FLinearColor(0.72f, 0.35f, 1.f));
	StallLight->SetCastShadows(false);
}

void ABlackMarketShipBase::BeginPlay()
{
	Super::BeginPlay();

	// The map instance has no placement of its own
	if (GetActorLocation().IsNearlyZero(10.f))
	{
		SetActorLocationAndRotation(MarketSpot, FRotator(0.f, MarketYaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
	}
	// G-02: the ship moored next to the stall sails in and out (every machine finds the same map actors)
	Voyage->HomeBerth = 1;
	Voyage->BerthGap = 860.f;
	Voyage->SetBoatActors({ FName(TEXT("SM_Boat_BlackMarket")) }, NAME_None, true);
	Voyage->OnVoyageChanged.AddDynamic(this, &ABlackMarketShipBase::HandleVoyageChanged);
	Voyage->OnBerthChanged.AddUObject(this, &ABlackMarketShipBase::UpdateStall);
	OnRep_IsDocked();
}

void ABlackMarketShipBase::SetTonight(bool bTonight)
{
	if (!HasAuthority())
	{
		return;
	}
	bWantedTonight = bTonight;
	if (Voyage->GetNumBoatActors() == 0)
	{
		SetDocked(bTonight); // no ship model on this map: the market just opens and closes
		return;
	}
	if (bTonight)
	{
		Voyage->StartArrive(); // the market opens when the ship has moored (HandleVoyageChanged)
	}
	else
	{
		SetDocked(false);
		if (Voyage->GetVoyageState() != EBoatVoyageState::Away)
		{
			Voyage->StartLeave();
		}
	}
}

void ABlackMarketShipBase::UpdateStall()
{
	FVector At = FVector::ZeroVector;
	FRotator Rot = FRotator::ZeroRotator;
	const bool bBerth = Voyage->GetStall(At, Rot);
	if (bBerth)
	{
		SetActorLocationAndRotation(At, Rot, false, nullptr, ETeleportType::TeleportPhysics);
	}
	// the stalls are shared with the other boats; without berths or the ship model (test maps) the closed stall stays
	const bool bHere = bIsDocked || Voyage->GetVoyageState() != EBoatVoyageState::Away || !bBerth || Voyage->GetNumBoatActors() == 0;
	SetActorHiddenInGame(!bHere);
	SetActorEnableCollision(bHere);
}

void ABlackMarketShipBase::HandleVoyageChanged(EBoatVoyageState NewState)
{
	UpdateStall();
	if (HasAuthority())
	{
		SetDocked(NewState == EBoatVoyageState::Docked && bWantedTonight);
	}
}

void ABlackMarketShipBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// G-02: the ship casts off before dawn, so the pier is empty when the day starts
	if (HasAuthority() && bWantedTonight && Voyage->GetNumBoatActors() > 0)
	{
		const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		if (IslandState && IslandState->CurrentPhase == EDayPhase::Night
			&& IslandState->GetPhaseTimeRemaining() <= Voyage->LeaveSeconds + LeaveBeforeDawnSeconds)
		{
			SetTonight(false);
		}
	}
}

void ABlackMarketShipBase::SetDocked(bool bNewDocked)
{
	if (HasAuthority())
	{
		bIsDocked = bNewDocked;
		OnRep_IsDocked();
	}
}

void ABlackMarketShipBase::OnRep_IsDocked()
{
	UpdateStall();
	SmugglerMesh->SetVisibility(bIsDocked);
	StallLight->SetVisibility(bIsDocked);
	if (bIsDocked)
	{
		FDockNpc::PlayIdle(SmugglerMesh);
	}
}

void ABlackMarketShipBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ABlackMarketShipBase, bIsDocked);
	DOREPLIFETIME(ABlackMarketShipBase, MarketCatalog);
}

void ABlackMarketShipBase::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		if (bIsDocked)
		{
			PC->Client_OpenBlackMarketUI(this);
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kara Borsa bu gece iskelede degil. En gec iki gecede bir gelir.")));
		}
	}
}

FText ABlackMarketShipBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(bIsDocked ? TEXT("[E] Kara Borsa") : TEXT("[E] Kara Borsa (Kapali)"));
}

bool ABlackMarketShipBase::PurchaseFromBlackMarket(APC_PrisonerController* Buyer, FName ItemId, bool bUseSharedVault)
{
	if (!HasAuthority() || !bIsDocked || !Buyer)
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Buyer->GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return false;
	}

	FInventoryItemData FoundItem;
	bool bFound = false;
	// F1-09: Server decides whether SharedVaultCoins may be spent (never trust client's bUseSharedVault for personal items!)
	bool bSharedVaultAllowed = false;

	if (BlackMarketTable)
	{
		TArray<FBlackMarketItemRow*> Rows;
		BlackMarketTable->GetAllRows<FBlackMarketItemRow>(TEXT("PurchaseFromBlackMarket"), Rows);
		for (const FBlackMarketItemRow* Row : Rows)
		{
			if (Row && Row->ItemId == ItemId)
			{
				FoundItem.ItemId = Row->ItemId;
				FoundItem.DisplayName = Row->DisplayName;
				FoundItem.Category = Row->Category;
				FoundItem.BaseValue = Row->CoinPrice;
				FoundItem.Quantity = 1;
				bSharedVaultAllowed = Row->bRequiresSharedVault || (Row->Category == EItemCategory::RocketPart);
				bFound = true;
				break;
			}
		}
	}

	if (!bFound)
	{
		for (const FInventoryItemData& Item : MarketCatalog)
		{
			if (Item.ItemId == ItemId)
			{
				FoundItem = Item;
				bSharedVaultAllowed = (Item.Category == EItemCategory::RocketPart);
				bFound = true;
				break;
			}
		}
	}

	if (!bFound)
	{
		return false;
	}

	const bool bMustUseSharedVault = bSharedVaultAllowed && (bUseSharedVault || FoundItem.Category == EItemCategory::RocketPart);

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const bool bIsBag = FoundItem.ItemId == FName(TEXT("XRayProofBag"));
	const bool bIsTank = FoundItem.ItemId == FName(TEXT("OxygenTank"));
	if ((bIsBag && Stash->bHasXRayProofBag) || (bIsTank && Stash->bHasOxygenTank))
	{
		return false; // Already owned
	}

	// F5-04: a rocket part the team already has (waiting or built in) is not sold again
	const bool bIsRocketPart = FoundItem.Category == EItemCategory::RocketPart || ARocketSiteBase::IsRocketPartId(FoundItem.ItemId);
	AGS_IslandState* PartsState = GetWorld()->GetGameState<AGS_IslandState>();
	if (bIsRocketPart)
	{
		ERocketStage PartStage;
		const bool bInstalled = PartsState && ARocketSiteBase::GetStageForPart(FoundItem.ItemId, PartStage) && PartsState->RocketStage >= PartStage;
		if (!PartsState || bInstalled || PartsState->RocketPartsOwned.Contains(FoundItem.ItemId))
		{
			return false;
		}
	}

	if (bMustUseSharedVault)
	{
		AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		if (!IslandState || IslandState->SharedVaultCoins < FoundItem.BaseValue)
		{
			return false;
		}
		IslandState->SharedVaultCoins -= FoundItem.BaseValue;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
	}
	else if (!Stash->SpendPersonalCoins(FoundItem.BaseValue))
	{
		return false;
	}

	if (bIsBag)
	{
		Stash->bHasXRayProofBag = true;
	}
	else if (bIsTank)
	{
		Stash->EquipOxygenTank();
	}
	else if (bIsRocketPart)
	{
		PartsState->RocketPartsOwned.Add(FoundItem.ItemId); // F5-04: to the rocket, not to the stash
		PartsState->ForceNetUpdate();
	}
	else
	{
		Stash->AddContrabandItem(FoundItem);
	}

	return true;
}

bool ABlackMarketShipBase::ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId)
{
	return PurchaseFromBlackMarket(Buyer, ItemId, false);
}
