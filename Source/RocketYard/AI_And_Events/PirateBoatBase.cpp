#include "AI_And_Events/PirateBoatBase.h"
#include "AI_And_Events/DockNpc.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Props/DiscoBallActor.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/RYLookTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Engine/DataTable.h"
#include "GameFramework/PlayerState.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Net/UnrealNetwork.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	struct FBoatSpot
	{
		const TCHAR* BoatId;    // Row in DT_NightBoats
		const TCHAR* Label;
		FVector Location;       // Where the stall stands on a map without pier berths
		float Yaw;              // Crate front toward the middle of the pier
		int32 HomeBerth;        // G-28: the side of the pier the boat likes best
		bool bOnlyHomeBerth;
		float BerthGap;         // G-28: from the pier's centre line to the middle of the hull, cm
		// G-09: the trader's place, in the hull's space (the numbers come from Tools/UE5/ship_interiors_g09.json)
		const TCHAR* Ship;      // SM_Ship_<Ship>_Boarding / _NightKit; null: the boat has its own
		const TCHAR* Counter;   // SM_Ship_Counter_<Counter>; null: the boat has its own bar and barman
		const TCHAR* Fit;       // G-50: row of DT_ShipFits; it replaces the place, the box and the counter below
		FVector StallOnDeck;
		float StallYaw;
		FVector BoxCenter;      // [E] box, in the stall's space
		FVector BoxExtent;
	};

	const FBoatSpot BoatSpots[APirateBoatBase::NumBoatSpots] = {
		{ TEXT("Mafia"),    TEXT("Mafya Teknesi"),    FVector(17500.f, -14765.f, 155.f), -90.f, 0, false, 680.f,
			TEXT("Rich"), TEXT("Mafia"), TEXT("Mafia"), FVector(232.38f, 0.f, 135.f), -90.f, FVector(0.f, 40.f, 92.f), FVector(95.f, 90.f, 92.f) },
		{ TEXT("Dancer"),   TEXT("Dansoz Teknesi"),   FVector(22050.f, -14765.f, 155.f), -90.f, 1, true,  810.f, // the gangplank is on one side only
			nullptr, nullptr, TEXT("Club"), FVector(-120.f, 0.f, 335.f), 0.f, FVector(0.f, 0.f, 0.f), FVector(60.f, 135.f, 65.f) },
		{ TEXT("Stoner"),   TEXT("Esrarkes Teknesi"), FVector(19750.f, -14765.f, 155.f), -90.f, 0, false, 700.f,
			TEXT("Weed"), TEXT("Stoner"), TEXT("Stoner"), FVector(-119.44f, 0.f, 61.39f), 90.f, FVector(0.f, 40.f, 92.f), FVector(95.f, 90.f, 92.f) },
		{ TEXT("Drunkard"), TEXT("Alkolik Teknesi"),  FVector(20250.f, -15035.f, 155.f),  90.f, 1, false, 660.f,
			TEXT("Antique"), TEXT("Drunkard"), TEXT("Drunkard"), FVector(-95.f, 0.f, 80.25f), 90.f, FVector(0.f, 40.f, 92.f), FVector(95.f, 90.f, 92.f) },
	};

	// F5-01: the map's boat models of each trader (static meshes that sail as one)
	TArray<FName> GetBoatMeshes(int32 BoatIndex)
	{
		switch (BoatIndex)
		{
		case 0: return { FName(TEXT("SM_Boat_Rich")) };
		case 1: return { FName(TEXT("SM_Boat_StripClub_Hull")), FName(TEXT("SM_Boat_StripClub_Interior")), FName(TEXT("SM_Boat_StripClub_Gangplank")) };
		case 2: return { FName(TEXT("SM_Boat_Weed")) };
		case 3: return { FName(TEXT("SM_Boat_Antique")) };
		default: return {};
		}
	}

	// G-09: the lights of each boat's night look, in the hull's space
	struct FNightLight
	{
		int32 BoatIndex;
		FVector At;
		FLinearColor Color;
		float Lumens;
		float Radius;
	};
	const FNightLight NightLights[] = {
		{ 0, FVector(114.29f, 0.f, 264.29f), FLinearColor(1.f, 0.9f, 0.75f), 2500.f, 800.f },
		{ 2, FVector(-50.f, 0.f, 261.11f), FLinearColor(0.6f, 1.f, 0.5f), 2000.f, 800.f },
		{ 3, FVector(-12.5f, -5.f, 200.f), FLinearColor(1.f, 0.68f, 0.36f), 1500.f, 700.f },
		{ 3, FVector(165.f, 0.f, 235.f), FLinearColor(1.f, 0.68f, 0.36f), 1500.f, 700.f },
	};

	UStaticMesh* FindShipMesh(const TCHAR* Format, const TCHAR* Name)
	{
		if (!Name)
		{
			return nullptr;
		}
		const FString Asset = FString::Printf(TEXT("SM_Ship_%s"), *FString(Format).Replace(TEXT("{0}"), Name));
		return ConstructorHelpers::FObjectFinder<UStaticMesh>(*FString::Printf(TEXT("/Game/Art/Ships/Interior/%s.%s"), *Asset, *Asset)).Object;
	}

	// The boats list a few headline goods; what prisoners actually find counts as one of those, at a discount
	FName GetPriceAlias(FName ItemId)
	{
		static const TMap<FName, FName> Aliases = {
			{ FName(TEXT("MineRuby")),       FName(TEXT("Diamond")) },
			{ FName(TEXT("VolcanoDiamond")), FName(TEXT("Diamond")) },
			{ FName(TEXT("GoldWatch")),      FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldNecklace")),   FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldNugget")),     FName(TEXT("GoldPouch")) },
			{ FName(TEXT("GoldenTooth")),    FName(TEXT("GoldPouch")) },
			{ FName(TEXT("Weed_Green")),     FName(TEXT("ContrabandHerb")) },
			{ FName(TEXT("Weed_Purple")),    FName(TEXT("ContrabandHerb")) },
			{ FName(TEXT("Weed_Gold")),      FName(TEXT("ContrabandHerb")) },
		};
		const FName* Alias = Aliases.Find(ItemId);
		return Alias ? *Alias : NAME_None;
	}

	constexpr float AliasPriceRatio = 0.6f;

	bool CanSellToBoat(const FInventoryItemData& Item)
	{
		return Item.Category == EItemCategory::Contraband;
	}
}

APirateBoatBase::APirateBoatBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));

	TradeCrate = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TradeCrate"));
	TradeCrate->SetupAttachment(Root);
	TradeCrate->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CrateFinder(TEXT("/Game/Art/Props/Gameplay/SM_TradeCrate.SM_TradeCrate"));
	if (CrateFinder.Succeeded())
	{
		TradeCrate->SetStaticMesh(CrateFinder.Object);
	}

	CaptainMesh = FDockNpc::Create(this, Root, FVector(0.f, 100.f, 0.f));
	InteractBox = FDockNpc::CreateInteractBox(this, Root, FVector(0.f, 45.f, 85.f), FVector(50.f, 95.f, 90.f));

	SignalLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("SignalLight"));
	SignalLight->SetupAttachment(Root);
	SignalLight->SetRelativeLocation(FVector(30.f, 40.f, 190.f));
	SignalLight->SetIntensityUnits(ELightUnits::Lumens);
	SignalLight->SetIntensity(900.f);
	SignalLight->SetAttenuationRadius(520.f);
	SignalLight->SetLightColor(FLinearColor(0.35f, 1.f, 0.45f));
	SignalLight->SetCastShadows(false);

	// G-09: counter, gangplank and night look of each boat
	for (const FBoatSpot& Spot : BoatSpots)
	{
		CounterMeshes.Add(FindShipMesh(TEXT("Counter_{0}"), Spot.Counter));
		BoardingMeshes.Add(FindShipMesh(TEXT("{0}_Boarding"), Spot.Ship));
		NightKitMeshes.Add(FindShipMesh(TEXT("{0}_NightKit"), Spot.Ship));
	}

	static ConstructorHelpers::FObjectFinder<UDataTable> BoatsFinder(TEXT("/Game/Data/DT_NightBoats.DT_NightBoats"));
	if (BoatsFinder.Succeeded())
	{
		NightBoatsTable = BoatsFinder.Object;
	}
}

void APirateBoatBase::BeginPlay()
{
	Super::BeginPlay();
	Voyage->OnVoyageChanged.AddDynamic(this, &APirateBoatBase::HandleVoyageChanged);
	OnRep_BoatIndex();
	OnRep_Presence();
}

void APirateBoatBase::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(APirateBoatBase, bIsPresent);
	DOREPLIFETIME(APirateBoatBase, CurrentPatience);
	DOREPLIFETIME(APirateBoatBase, PlayerPatience);
	DOREPLIFETIME(APirateBoatBase, BoatIndex);
}

void APirateBoatBase::AssignBoat(int32 NewBoatIndex)
{
	if (HasAuthority() && NewBoatIndex >= 0 && NewBoatIndex < NumBoatSpots)
	{
		BoatIndex = NewBoatIndex;
		OnRep_BoatIndex();
	}
}

void APirateBoatBase::OnRep_BoatIndex()
{
	if (BoatIndex >= 0 && BoatIndex < NumBoatSpots)
	{
		const FBoatSpot& Spot = BoatSpots[BoatIndex];
		SetActorLocationAndRotation(Spot.Location, FRotator(0.f, Spot.Yaw, 0.f), false, nullptr, ETeleportType::TeleportPhysics);
		Voyage->HomeBerth = Spot.HomeBerth;
		Voyage->bOnlyHomeBerth = Spot.bOnlyHomeBerth;
		Voyage->BerthGap = Spot.BerthGap;
		Voyage->SetBoatActors(GetBoatMeshes(BoatIndex), NAME_None, true);
		Voyage->AddRidersOfClass({ ADiscoBallActor::StaticClass() }); // the strip-club boat's disco ball sails with it
		if (Voyage->GetNumBoatActors() > 0)
		{
			// G-09: the trader is aboard, not on the pier
			if (CounterMeshes[BoatIndex])
			{
				TradeCrate->SetStaticMesh(CounterMeshes[BoatIndex]);
				TradeCrate->SetCullDistance(9000.f);
			}
			InteractBox->SetRelativeLocation(Spot.BoxCenter);
			InteractBox->SetBoxExtent(Spot.BoxExtent);
			FTransform Place(FRotator(0.f, Spot.StallYaw, 0.f), Spot.StallOnDeck);
			if (const FRYShipFitRow* Fit = Voyage->FitOut(FName(Spot.Fit)))
			{
				// G-50: this actor stands where the trader's feet are; the counter is part of the ship
				bFittedOut = true;
				Place = FTransform(FRotator(0.f, Fit->TraderYaw, 0.f), Fit->TraderFeet);
				CaptainMesh->SetRelativeLocation(FVector::ZeroVector);
				FDockNpc::Dress(CaptainMesh, Fit->TraderMesh, Fit->TraderIdle);
				InteractBox->SetRelativeLocation(Fit->BoxCenter);
				InteractBox->SetBoxExtent(Fit->BoxExtent);
				SignalLight->SetRelativeLocation(FVector(55.f, 0.f, 175.f));
				SignalLight->SetAttenuationRadius(260.f);
			}
			Voyage->AddPassenger(this, Place);
			Voyage->SetBoarding(BoardingMeshes[BoatIndex]);
		}
		BuildNightLook();
		Voyage->SyncAttachedVisibility(); // G-02: the new parts take the boat's shown/hidden state
	}
	UpdateStall();
}

void APirateBoatBase::UpdateStall()
{
	const bool bModel = Voyage->GetNumBoatActors() > 0;
	const bool bOwnPlace = BoatIndex != INDEX_NONE && !BoatSpots[BoatIndex].Counter && !bFittedOut; // the old club had its own bar and barman
	const bool bOwnCounter = bModel && (bOwnPlace || bFittedOut);
	CaptainMesh->SetVisibility((bIsPresent || bModel) && !(bOwnPlace && bModel)); // he is on board all the way
	TradeCrate->SetVisibility(!bOwnCounter);
	TradeCrate->SetCollisionEnabled(bOwnCounter ? ECollisionEnabled::NoCollision : ECollisionEnabled::QueryAndPhysics);
	SignalLight->SetVisibility(bIsPresent && !(bOwnPlace && bModel));
	if (CaptainMesh->IsVisible())
	{
		FDockNpc::PlayIdle(CaptainMesh);
	}
	if (!bModel && BoatIndex == INDEX_NONE)
	{
		SetActorHiddenInGame(true);
		SetActorEnableCollision(false);
	}
	else if (!bModel)
	{
		SetActorHiddenInGame(false);
		SetActorEnableCollision(true);
	}
}

FVector APirateBoatBase::GetNightLookCenter() const
{
	FVector Sum = FVector::ZeroVector;
	int32 N = 0;
	for (const USceneComponent* C : NightLookParts)
	{
		if (C)
		{
			Sum += C->GetComponentLocation();
			++N;
		}
	}
	return N > 0 ? Sum / N : FVector::ZeroVector;
}

void APirateBoatBase::BuildNightLook()
{
	for (USceneComponent* Old : NightLookParts)
	{
		if (Old)
		{
			Old->DestroyComponent();
		}
	}
	NightLookParts.Reset();

	// G-11: no light at the waterline (it lit the water around the pier cyan); the glow comes from the emissive parts.
	// G-09: one mesh per boat: rich = radar mast and white bulbs, weed = green leaf flag and lanterns, antique = sail and oil
	// lanterns. The strip club has its own neon.
	const AStaticMeshActor* Lead = Cast<AStaticMeshActor>(Voyage->GetLeadBoatActor());
	UStaticMeshComponent* Hull = Lead ? Lead->GetStaticMeshComponent() : nullptr;
	if (GetNetMode() == NM_DedicatedServer || !Hull || !NightKitMeshes.IsValidIndex(BoatIndex) || !NightKitMeshes[BoatIndex])
	{
		return;
	}
	auto Attach = [this, Hull](USceneComponent* C, const FVector& At)
	{
		C->SetMobility(EComponentMobility::Movable);
		C->SetupAttachment(Hull);
		C->SetRelativeLocation(At);
		C->RegisterComponent();
		NightLookParts.Add(C);
	};
	UStaticMeshComponent* Kit = NewObject<UStaticMeshComponent>(this);
	Kit->SetStaticMesh(NightKitMeshes[BoatIndex]);
	Kit->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Attach(Kit, FVector::ZeroVector);
	for (const FNightLight& Light : NightLights)
	{
		if (Light.BoatIndex != BoatIndex || bFittedOut) // G-50: the ship's row has its own lamps
		{
			continue;
		}
		UPointLightComponent* L = NewObject<UPointLightComponent>(this, MakeUniqueObjectName(this, UPointLightComponent::StaticClass(), TEXT("NightLookLight")));
		L->SetIntensityUnits(ELightUnits::Lumens);
		L->SetIntensity(Light.Lumens);
		L->SetAttenuationRadius(Light.Radius);
		L->SetLightColor(Light.Color);
		L->SetCastShadows(false);
		Attach(L, Light.At);
	}
}

FName APirateBoatBase::GetBoatId() const
{
	return (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? FName(BoatSpots[BoatIndex].BoatId) : NAME_None;
}

void APirateBoatBase::SetPresentTonight(bool bPresent)
{
	if (!HasAuthority())
	{
		return;
	}
	bWantedTonight = bPresent;
	if (Voyage->GetNumBoatActors() == 0)
	{
		// No boat model on this map: the trader just opens and closes
		HandleVoyageChanged(bPresent ? EBoatVoyageState::Docked : EBoatVoyageState::Away);
		return;
	}
	if (bPresent)
	{
		Voyage->StartArrive(); // trade opens when it has moored (HandleVoyageChanged)
	}
	else
	{
		bIsPresent = false;
		OnRep_Presence();
		Voyage->StartLeave();
	}
}

void APirateBoatBase::HandleVoyageChanged(EBoatVoyageState NewState)
{
	UpdateStall();
	if (!HasAuthority())
	{
		return;
	}
	const bool bOpen = NewState == EBoatVoyageState::Docked && bWantedTonight;
	if (bOpen && !bIsPresent)
	{
		CurrentPatience = MaxPatience;
		PlayerPatience.Reset(); // F5-03: every prisoner starts the night with full patience
	}
	bIsPresent = bOpen;
	OnRep_Presence();
}

void APirateBoatBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// F5-01: the boat casts off before dawn, so it is gone when the day starts
	if (HasAuthority() && bIsPresent && Voyage->GetNumBoatActors() > 0)
	{
		if (Voyage->IsTimeToLeave(LeaveBeforeDawnSeconds))
		{
			SetPresentTonight(false);
		}
	}
}

void APirateBoatBase::OnRep_Presence()
{
	UpdateStall();
}

FText APirateBoatBase::GetBoatDisplayName() const
{
	const FName Id = GetBoatId();
	if (NightBoatsTable && !Id.IsNone())
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("GetBoatDisplayName"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			if (Row && Row->BoatId == Id && !Row->BoatDisplayName.IsEmpty())
			{
				return Row->BoatDisplayName;
			}
		}
	}
	return (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? FText::FromString(BoatSpots[BoatIndex].Label) : FText::GetEmpty();
}

int32 APirateBoatBase::GetBuyPriceForItem(FName BoatId, const FInventoryItemData& Item) const
{
	// F6-02: while the quota reward is cut the night boats pay less (the multiplier is replicated, the UI agrees)
	const AGS_IslandState* PayState = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	const float PayMultiplier = PayState ? FMath::Clamp(PayState->NightBoatPayMultiplier, 0.f, 1.f) : 1.f;
	const int32 Price = GetTablePriceForItem(BoatId, Item);
	return PayMultiplier < 1.f ? FMath::Max(1, FMath::RoundToInt(Price * PayMultiplier)) : Price;
}

int32 APirateBoatBase::GetTablePriceForItem(FName BoatId, const FInventoryItemData& Item) const
{
	const FName Alias = GetPriceAlias(Item.ItemId);
	if (NightBoatsTable)
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("GetBuyPriceForItem"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			if (!Row || Row->BoatId != BoatId)
			{
				continue;
			}
			if (const int32* ExactPrice = Row->ItemBuyPrices.Find(Item.ItemId))
			{
				return *ExactPrice;
			}
			if (const int32* AliasPrice = Alias.IsNone() ? nullptr : Row->ItemBuyPrices.Find(Alias))
			{
				return FMath::Max(Item.BaseValue, FMath::RoundToInt(*AliasPrice * AliasPriceRatio));
			}
		}
	}

	return Item.BaseValue;
}

int32 APirateBoatBase::CalculateTotalStashOffer(ACH_Prisoner* Prisoner) const
{
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return 0;
	}

	int32 TotalOffer = 0;
	for (const FInventoryItemData& Item : Prisoner->GetStashComponent()->SecretStash)
	{
		if (CanSellToBoat(Item))
		{
			TotalOffer += GetBuyPriceForItem(GetBoatId(), Item) * FMath::Max(1, Item.Quantity);
		}
	}
	return TotalOffer;
}

void APirateBoatBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC)
	{
		return;
	}

	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Arriving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne iskeleye yanasiyor. Demirleyince ticaret acilir.")), ENotifySeverity::Info);
		return;
	}
	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Leaving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne halati cozdu, bu gecelik ticaret bitti.")), ENotifySeverity::Warning);
		return;
	}
	if (!bIsPresent)
	{
		const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		const bool bNight = IslandState && IslandState->CurrentPhase == EDayPhase::Night;
		PC->Client_ShowStatusMessage(FText::FromString(bNight
			? FString::Printf(TEXT("Bu tekne bu gece mal almiyor. Bu gece gelen: %s"), *IslandState->ActiveNightBoatName.ToString())
			: FString(TEXT("Teknede kimse yok. Tekneler gece yanasir."))), ENotifySeverity::Warning);
		return;
	}

	if (!Voyage->IsAboard(PC->GetPawn()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Alisveris teknede: rampadan tekneye bin.")), ENotifySeverity::Info);
		return;
	}

	if (GetPatienceFor(PC->PlayerState) <= 0.f)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaptan seninle pazarliktan bikti, bu gece senden mal almiyor!")), ENotifySeverity::Warning);
		return;
	}

	PC->Client_OpenPirateHaggleUI(this, CalculateTotalStashOffer(Cast<ACH_Prisoner>(PC->GetPawn())));
}

FText APirateBoatBase::GetInteractPrompt_Implementation() const
{
	const FString Label = (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? BoatSpots[BoatIndex].Label : TEXT("Gece Teknesi");
	return FText::FromString(bIsPresent
		? FString::Printf(TEXT("[E] %s ile Pazarlik Yap"), *Label)
		: FString::Printf(TEXT("[E] %s (Kapali)"), *Label));
}

bool APirateBoatBase::CanSellItemToBoat(const FInventoryItemData& Item)
{
	return CanSellToBoat(Item);
}

float APirateBoatBase::GetPatienceFor(const APlayerState* PlayerState) const
{
	const int32 Id = PlayerState ? PlayerState->GetPlayerId() : INDEX_NONE;
	for (const FBoatPatienceEntry& Entry : PlayerPatience)
	{
		if (Entry.PlayerId == Id)
		{
			return Entry.Patience;
		}
	}
	return MaxPatience;
}

float& APirateBoatBase::PatienceRef(const APlayerState* PlayerState)
{
	const int32 Id = PlayerState ? PlayerState->GetPlayerId() : INDEX_NONE;
	for (FBoatPatienceEntry& Entry : PlayerPatience)
	{
		if (Entry.PlayerId == Id)
		{
			return Entry.Patience;
		}
	}
	FBoatPatienceEntry& Added = PlayerPatience.AddDefaulted_GetRef();
	Added.PlayerId = Id;
	Added.Patience = MaxPatience;
	return Added.Patience;
}

bool APirateBoatBase::SellItemsToBoat(APC_PrisonerController* Seller, const TArray<FBoatSaleLine>& Lines, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	ACH_Prisoner* Prisoner = Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!HasAuthority() || !bIsPresent || !Stash || !Seller->PlayerState || Lines.Num() == 0 || Lines.Num() > 64
		|| GetPatienceFor(Seller->PlayerState) <= 0.f)
	{
		return false;
	}

	// Merge the lines, then check each against what the stash really holds
	TMap<FName, int32> Wanted;
	for (const FBoatSaleLine& Line : Lines)
	{
		if (Line.ItemId.IsNone() || Line.Quantity <= 0)
		{
			return false;
		}
		Wanted.FindOrAdd(Line.ItemId) += Line.Quantity;
	}

	int32 BaseOffer = 0;
	for (const TPair<FName, int32>& Want : Wanted)
	{
		const FInventoryItemData* Sample = Stash->SecretStash.FindByPredicate([&Want](const FInventoryItemData& Item) { return Item.ItemId == Want.Key; });
		if (!Sample || !CanSellToBoat(*Sample) || Stash->CountItem(true, Want.Key) < Want.Value)
		{
			return false;
		}
		BaseOffer += GetBuyPriceForItem(GetBoatId(), *Sample) * Want.Value;
	}

	float& Patience = PatienceRef(Seller->PlayerState);
	const bool bAccepted = EvaluateHaggleOffer(Seller, BaseOffer, RequestedMarkupPercent, Patience, OutFinalPrice);
	ForceNetUpdate();
	if (!bAccepted)
	{
		return false;
	}

	for (const TPair<FName, int32>& Want : Wanted)
	{
		Stash->TakeItem(true, Want.Key, Want.Value);
	}

	if (bSendToSharedVault)
	{
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->ContributeToSharedVault(OutFinalPrice);
		}
	}
	else
	{
		Stash->AddPersonalCoins(OutFinalPrice);
	}
	return true;
}

bool APirateBoatBase::SellStashToBoat(APC_PrisonerController* Seller, bool bSendToSharedVault, float RequestedMarkupPercent, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	ACH_Prisoner* Prisoner = Seller ? Cast<ACH_Prisoner>(Seller->GetPawn()) : nullptr;
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Stash)
	{
		return false;
	}

	// Everything the boat buys, as one sale
	TArray<FBoatSaleLine> Lines;
	for (const FInventoryItemData& Item : Stash->SecretStash)
	{
		if (CanSellToBoat(Item))
		{
			FBoatSaleLine& Line = Lines.AddDefaulted_GetRef();
			Line.ItemId = Item.ItemId;
			Line.Quantity = FMath::Max(1, Item.Quantity);
		}
	}
	return SellItemsToBoat(Seller, Lines, bSendToSharedVault, RequestedMarkupPercent, OutFinalPrice);
}

bool APirateBoatBase::EvaluateHaggleOffer(APC_PrisonerController* Seller, int32 BaseOffer, float RequestedMarkupPercent, float& InOutPatience, int32& OutFinalPrice)
{
	OutFinalPrice = 0;
	if (!HasAuthority() || !Seller || BaseOffer <= 0)
	{
		return false;
	}

	// A greedy offer costs patience; the captain may walk away from the deal, more likely the more annoyed he is
	const float Markup = FMath::Clamp(RequestedMarkupPercent, 0.f, 25.f);
	const float RefusalChance = Markup <= 0.f ? 0.f : (Markup / 100.f) * (2.f - InOutPatience / FMath::Max(1.f, MaxPatience));
	const bool bRefused = FMath::FRand() < RefusalChance;
	InOutPatience = FMath::Max(0.f, InOutPatience - Markup * (bRefused ? 2.f : 1.f));
	if (bRefused)
	{
		return false;
	}

	OutFinalPrice = FMath::RoundToInt(BaseOffer * (1.f + Markup / 100.f));
	return true;
}
