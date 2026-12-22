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
#include "Core/RYLookTypes.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "Net/UnrealNetwork.h"

namespace
{
	// Where the stall stands on a map without the ship
	const FVector MarketSpot(22600.f, -15030.f, 155.f);
	constexpr float MarketYaw = 90.f;
	// G-09: the stall on the ship, in the hull's space (Tools/UE5/ship_interiors_g09.json)
	const FVector StallOnDeck(-45.16f, -145.16f, 55.16f);
	constexpr float StallYaw = 90.f;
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
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CounterFinder(TEXT("/Game/Art/Ships/Interior/SM_Ship_Counter_BlackMarket.SM_Ship_Counter_BlackMarket"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BoardingFinder(TEXT("/Game/Art/Ships/Interior/SM_Ship_BlackMarket_Boarding.SM_Ship_BlackMarket_Boarding"));
	StallMesh->SetStaticMesh(CounterFinder.Object);
	StallMesh->SetCullDistance(9000.f);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> BoardingLeftFinder(TEXT("/Game/Art/Ships/Interior/SM_Ship_BlackMarket_BoardingLeft.SM_Ship_BlackMarket_BoardingLeft"));
	BoardingMesh = BoardingFinder.Object;
	BoardingLeftMesh = BoardingLeftFinder.Object;

	SmugglerMesh = FDockNpc::Create(this, Root, FVector(0.f, 100.f, 0.f));
	InteractBox = FDockNpc::CreateInteractBox(this, Root, FVector(0.f, 40.f, 92.f), FVector(95.f, 90.f, 92.f));

	StallLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("StallLight"));
	StallLight->SetupAttachment(Root);
	StallLight->SetRelativeLocation(FVector(0.f, -80.f, 244.f));
	StallLight->SetIntensityUnits(ELightUnits::Lumens);
	StallLight->SetIntensity(1500.f);
	StallLight->SetAttenuationRadius(600.f);
	StallLight->SetLightColor(FLinearColor(1.f, 0.6f, 0.3f));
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
	// G-02: the ship sails in and out (every machine finds the same map actors); G-09: with the stall on its deck
	Voyage->HomeBerth = 1;
	Voyage->BerthGap = 860.f;
	Voyage->SetBoatActors({ FName(TEXT("SM_Boat_BlackMarket")) }, NAME_None, true);
	Voyage->OnVoyageChanged.AddDynamic(this, &ABlackMarketShipBase::HandleVoyageChanged);
	FTransform Place(FRotator(0.f, StallYaw, 0.f), StallOnDeck);
	if (const FRYShipFitRow* Fit = Voyage->FitOut(TEXT("BlackMarket")))
	{
		// G-50: this actor stands where the smuggler's feet are; the counter is part of the ship
		Place = FTransform(FRotator(0.f, Fit->TraderYaw, 0.f), Fit->TraderFeet);
		SmugglerMesh->SetRelativeLocation(FVector::ZeroVector);
		FDockNpc::Dress(SmugglerMesh, Fit->TraderMesh, Fit->TraderIdle);
		InteractBox->SetRelativeLocation(Fit->BoxCenter);
		InteractBox->SetBoxExtent(Fit->BoxExtent);
		StallLight->SetRelativeLocation(FVector(55.f, 0.f, 185.f));
		StallLight->SetAttenuationRadius(320.f);
		StallMesh->SetVisibility(false);
		StallMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	}
	Voyage->AddPassenger(this, Place);
	Voyage->SetBoarding(BoardingMesh, BoardingLeftMesh);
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
	SmugglerMesh->SetVisibility(bIsDocked || Voyage->GetNumBoatActors() > 0); // he is on board all the way
	StallLight->SetVisibility(bIsDocked);
	if (SmugglerMesh->IsVisible())
	{
		FDockNpc::PlayIdle(SmugglerMesh);
	}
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
		if (Voyage->IsTimeToLeave(LeaveBeforeDawnSeconds))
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
		if (bIsDocked && !Voyage->IsAboard(PC->GetPawn()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Alisveris gemide: rampadan gemiye bin.")), ENotifySeverity::Info);
		}
		else if (bIsDocked)
		{
			PC->Client_OpenBlackMarketUI(this);
		}
		else if (Voyage->GetVoyageState() == EBoatVoyageState::Arriving)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gemi yanasiyor, birazdan acilir.")), ENotifySeverity::Info);
		}
		else if (Voyage->GetVoyageState() == EBoatVoyageState::Leaving)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gemi kalkti, Kara Borsa kapandi.")), ENotifySeverity::Info);
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kara Borsa bu gece gelmedi. En gec iki gecede bir gelir.")));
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
