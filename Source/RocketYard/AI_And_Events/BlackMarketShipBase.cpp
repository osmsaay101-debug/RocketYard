#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/DockNpc.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/RocketYardScaling.h"
#include "Core/RYEconomy.h"
#include "Core/RYLookTypes.h"
#include "Core/RYTrade.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "WorkStations/CaveOddity.h"
#include "Engine/DataTable.h"
#include "EngineUtils.h"
#include "Net/UnrealNetwork.h"

namespace
{
	// Where the stall stands on a map without the ship
	const FVector MarketSpot(22600.f, -15030.f, 155.f);
	constexpr float MarketYaw = 90.f;
	// G-09: the stall on the ship, in the hull's space (Tools/UE5/ship_interiors_g09.json)
	const FVector StallOnDeck(-45.16f, -145.16f, 55.16f);
	constexpr float StallYaw = 90.f;

	ARocketSiteBase* FindRocketSite(const UWorld* World)
	{
		for (TActorIterator<ARocketSiteBase> It(World); It; ++It)
		{
			return *It;
		}
		return nullptr;
	}
}

const FName ABlackMarketShipBase::RocketChairId(TEXT("RocketChair"));
const FName ABlackMarketShipBase::SoilVacuumId(TEXT("SoilVacuum"));
const FName ABlackMarketShipBase::ChainSawId(TEXT("ChainSaw"));
const FName ABlackMarketShipBase::FishingNetId(TEXT("FishingNet"));
const FName ABlackMarketShipBase::SmokeBombId(TEXT("SmokeBomb"));
const FName ABlackMarketShipBase::AlarmClockId(TEXT("AlarmClock"));
const FName ABlackMarketShipBase::FeltSolesId(TEXT("FeltSoles"));
const FName ABlackMarketShipBase::PassId(TEXT("PassPaper"));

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
	Trader = CreateDefaultSubobject<UCOMP_Trader>(TEXT("Trader"));
	Trader->BuyerId = FRYTrade::BlackMarket;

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
		FDockNpc::Dress(SmugglerMesh, *Fit);
		InteractBox->SetRelativeLocation(Fit->BoxCenter);
		InteractBox->SetBoxExtent(Fit->BoxExtent);
		// G-296: a soft one beside the ship's own lamps, not a white face
		StallLight->SetRelativeLocation(FVector(95.f, -35.f, 215.f));
		StallLight->SetAttenuationRadius(320.f);
		StallLight->SetIntensity(130.f);
		StallLight->SetLightColor(FLinearColor(1.f, 0.78f, 0.55f));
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
		if (bNewDocked && !bIsDocked)
		{
			// He knows what the rocket needs next and how long the team has been at it; what is bought today is not refilled before he
			// comes again
			OfferStage = INDEX_NONE;
			const ARocketSiteBase* Site = FindRocketSite(GetWorld());
			for (int32 Number = 1; Site && Number <= ARocketSiteBase::PartCount && OfferStage == INDEX_NONE; ++Number)
			{
				if (!Site->IsPartOwnedOrInstalled(ARocketSiteBase::GetPartAt(Number)))
				{
					OfferStage = (Number - 1) / ARocketSiteBase::TasksPerStage;
				}
			}
			const AGS_IslandState* Island = GetWorld()->GetGameState<AGS_IslandState>();
			OfferStages = FMath::Max(1, FRYEconomyRow::Get().GetStagesOnOffer(Island ? Island->CurrentDay : 1) - FMath::Max(0, OfferStage));
		}
		bIsDocked = bNewDocked;
		OnRep_IsDocked();
	}
}

void ABlackMarketShipBase::OnRep_IsDocked()
{
	Trader->SetOpen(bIsDocked);
	UpdateStall();
}

void ABlackMarketShipBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ABlackMarketShipBase, bIsDocked);
	DOREPLIFETIME(ABlackMarketShipBase, OfferStage);
	DOREPLIFETIME(ABlackMarketShipBase, OfferStages);
}

void ABlackMarketShipBase::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		if (bIsDocked && !Voyage->IsAboard(PC->GetPawn()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Alışveriş gemide: rampadan gemiye bin.")), ENotifySeverity::Info);
		}
		else if (bIsDocked)
		{
			PC->Client_OpenTradeUI(this);
		}
		else if (Voyage->GetVoyageState() == EBoatVoyageState::Arriving)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gemi yanaşıyor, birazdan açılır.")), ENotifySeverity::Info);
		}
		else if (Voyage->GetVoyageState() == EBoatVoyageState::Leaving)
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gemi kalktı, Kara Borsa kapandı.")), ENotifySeverity::Info);
		}
		else
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kara Borsa bu gece gelmedi. En geç iki gecede bir gelir.")));
		}
	}
}

FText ABlackMarketShipBase::GetInteractPrompt_Implementation() const
{
	return FText::FromString(bIsDocked ? TEXT("[E] Kara Borsa") : TEXT("[E] Kara Borsa (Kapalı)"));
}

TArray<FBlackMarketItemRow> ABlackMarketShipBase::GetOffers() const
{
	TArray<FBlackMarketItemRow> Offers;
	for (int32 i = 1; OfferStage != INDEX_NONE && i <= OfferStages * ARocketSiteBase::TasksPerStage; ++i)
	{
		if (const FRocketPartRow* Part = ARocketSiteBase::FindPart(ARocketSiteBase::GetPartAt(OfferStage * ARocketSiteBase::TasksPerStage + i)))
		{
			FBlackMarketItemRow& Offer = Offers.AddDefaulted_GetRef();
			Offer.ItemId = Part->PartId;
			Offer.DisplayName = Part->DisplayName;
			Offer.Category = EItemCategory::RocketPart;
			Offer.CoinPrice = URocketYardScalingLibrary::GetTeamPrice(this, Part->CoinCost); // G-172: a goal of the whole team
			Offer.bRequiresSharedVault = true;
		}
	}
	if (BlackMarketTable)
	{
		TArray<FBlackMarketItemRow*> Rows;
		BlackMarketTable->GetAllRows<FBlackMarketItemRow>(TEXT("ABlackMarketShipBase"), Rows);
		for (const FBlackMarketItemRow* Row : Rows)
		{
			if (Row)
			{
				Offers.Add(*Row);
			}
		}
	}
	return Offers;
}

bool ABlackMarketShipBase::IsSoldOut(FName ItemId) const
{
	const ARocketSiteBase* Site = FindRocketSite(GetWorld());
	if (ItemId == RocketChairId)
	{
		return !Site || Site->bHasLaunched || Site->CountChairs(false) >= ARocketSiteBase::MaxSeats;
	}
	return ARocketSiteBase::GetPartNumber(ItemId) > 0 && (!Site || Site->IsPartOwnedOrInstalled(ItemId));
}

bool ABlackMarketShipBase::IsAlreadyOwned(const UCOMP_PrisonerStash* Stash, FName ItemId)
{
	return Stash && ((ItemId == FName(TEXT("XRayProofBag")) && Stash->bHasXRayProofBag)
		|| (ItemId == FName(TEXT("OxygenTank")) && Stash->bHasOxygenTank)
		|| (ItemId == SoilVacuumId && Stash->bHasSoilVacuum)
		|| (ItemId == ChainSawId && Stash->bHasChainSaw)
		|| (ItemId == FishingNetId && Stash->bHasFishingNet)
		|| (ItemId == FeltSolesId && Stash->bHasFeltSoles)
		|| (ItemId == PassId && Stash->bHasPass));
}

FString ABlackMarketShipBase::GetUseLine(FName ItemId)
{
	return ItemId == SmokeBombId ? TEXT("\nEline al, fırlat: duman seni saklar")
		: ItemId == AlarmClockId ? TEXT("\nKur, bırak: çalınca gardiyan oraya gider")
		: ItemId == FeltSolesId ? TEXT("\nAdımların daha az duyulur")
		: ItemId == PassId ? TEXT("\nGece yakalanınca bir kez bırakırlar") : TEXT("");
}

FText ABlackMarketShipBase::GetLockReason(const UCOMP_PrisonerStash* Stash, FName ItemId) const
{
	const AGS_IslandState* Island = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (ARocketSiteBase::GetPartNumber(ItemId) > 0)
	{
		const int32 Most = FRYEconomyRow::Get().PartsPerNight;
		return Island && Island->CountPartsOrderedTonight() >= Most ? FText::FromString(FString::Printf(TEXT("Bir gecede en çok %d roket parçası."), Most)) : FText::GetEmpty();
	}
	const FBlackMarketItemRow* Row = BlackMarketTable ? BlackMarketTable->FindRow<FBlackMarketItemRow>(ItemId, TEXT("BlackMarketLock"), false) : nullptr;
	const ACH_Prisoner* Who = Stash ? Cast<ACH_Prisoner>(Stash->GetOwner()) : nullptr;
	if (Row && Who && Row->NeedsBestTool >= 0 && Who->GetToolLevel(Row->NeedsBestTool) < UCOMP_PrisonerTools::MaxToolLevel)
	{
		return FText::FromString(FString::Printf(TEXT("Önce %s son seviye olmalı."), UCOMP_PrisonerTools::GetNameOfLeveled(Row->NeedsBestTool)));
	}
	if (FInventoryItemData Item; Stash && ACaveOddity::AsBagItem(ACaveOddity::ShopRow(ItemId), 0, Item) && !Stash->HasRoomFor(Item))
	{
		return FText::FromString(TEXT("Çantanda yer yok."));
	}
	return FText::GetEmpty();
}

bool ABlackMarketShipBase::PurchaseFromBlackMarket(APC_PrisonerController* Buyer, FName ItemId, bool bUseSharedVault)
{
	if (!HasAuthority() || !bIsDocked || !Buyer)
	{
		return false;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Buyer->GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	const TArray<FBlackMarketItemRow> Offers = GetOffers();
	const FBlackMarketItemRow* Offer = Offers.FindByPredicate([ItemId](const FBlackMarketItemRow& O) { return O.ItemId == ItemId; });
	if (!Stash || !Offer || IsSoldOut(ItemId) || IsAlreadyOwned(Stash, ItemId) || !GetLockReason(Stash, ItemId).IsEmpty())
	{
		return false;
	}

	// F1-09: the table decides who pays, never the client: the team's things come from the vault, the rest from the pocket
	AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
	if (Offer->bRequiresSharedVault)
	{
		if (!IslandState || IslandState->SharedVaultCoins < Offer->CoinPrice)
		{
			return false;
		}
		IslandState->SharedVaultCoins -= Offer->CoinPrice;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
	}
	else if (!Stash->SpendPersonalCoins(Offer->CoinPrice))
	{
		return false;
	}

	if (ItemId == FName(TEXT("XRayProofBag")))
	{
		Stash->bHasXRayProofBag = true;
	}
	else if (ItemId == FName(TEXT("OxygenTank")))
	{
		Stash->EquipOxygenTank();
	}
	else if (ItemId == SoilVacuumId)
	{
		Stash->bHasSoilVacuum = true; // G-83: a tool, not contraband: no guard takes it
	}
	else if (ItemId == ChainSawId)
	{
		Stash->bHasChainSaw = true; // G-84: the same
	}
	else if (ItemId == FishingNetId)
	{
		Stash->bHasFishingNet = true; // G-87
	}
	else if (ItemId == FeltSolesId)
	{
		Stash->bHasFeltSoles = true; // G-240
	}
	else if (ItemId == PassId)
	{
		Stash->bHasPass = true;
	}
	else if (FInventoryItemData Thing; ACaveOddity::AsBagItem(ACaveOddity::ShopRow(ItemId), 0, Thing))
	{
		Stash->AddContrabandItem(Thing); // GetLockReason knows there is room
	}
	else if (ItemId == RocketChairId)
	{
		FindRocketSite(GetWorld())->ServerAddChair(); // IsSoldOut knows there is a site with room
	}
	else if (ARocketSiteBase::GetPartNumber(ItemId) > 0 && IslandState)
	{
		IslandState->OrderRocketPart(ItemId); // G-217: the helicopter brings it, it never was in the stash
	}
	else
	{
		FInventoryItemData Item;
		Item.ItemId = Offer->ItemId;
		Item.DisplayName = Offer->DisplayName;
		Item.Category = Offer->Category;
		Item.BaseValue = Offer->CoinPrice;
		Item.Quantity = 1;
		Stash->AddContrabandItem(Item);
	}
	return true;
}

bool ABlackMarketShipBase::ProcessPurchase(APC_PrisonerController* Buyer, FName ItemId)
{
	return PurchaseFromBlackMarket(Buyer, ItemId, false);
}
