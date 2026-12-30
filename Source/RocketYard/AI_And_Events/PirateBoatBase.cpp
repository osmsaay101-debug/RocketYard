#include "AI_And_Events/PirateBoatBase.h"
#include "Activities/ShipSeats.h"
#include "AI_And_Events/DockNpc.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Props/DiscoBallActor.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/GS_IslandState.h"
#include "Core/RYLookTypes.h"
#include "Engine/DataTable.h"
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
		{ TEXT("Dancer"),   TEXT("Dansöz Teknesi"),   FVector(22050.f, -14765.f, 155.f), -90.f, 1, true,  810.f, // the gangplank is on one side only
			nullptr, nullptr, TEXT("Club"), FVector(-120.f, 0.f, 335.f), 0.f, FVector(0.f, 0.f, 0.f), FVector(60.f, 135.f, 65.f) },
		{ TEXT("Stoner"),   TEXT("Hippi Teknesi"),    FVector(19750.f, -14765.f, 155.f), -90.f, 0, false, 700.f,
			TEXT("Weed"), TEXT("Stoner"), TEXT("Stoner"), FVector(-119.44f, 0.f, 61.39f), 90.f, FVector(0.f, 40.f, 92.f), FVector(95.f, 90.f, 92.f) },
	};

	// F5-01: the map's boat models of each trader (static meshes that sail as one)
	TArray<FName> GetBoatMeshes(int32 BoatIndex)
	{
		switch (BoatIndex)
		{
		case 0: return { FName(TEXT("SM_Boat_Rich")) };
		case 1: return { FName(TEXT("SM_Boat_StripClub_Hull")), FName(TEXT("SM_Boat_StripClub_Interior")), FName(TEXT("SM_Boat_StripClub_Gangplank")) };
		case 2: return { FName(TEXT("SM_Boat_Weed")) };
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
}

APirateBoatBase::APirateBoatBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));
	Trader = CreateDefaultSubobject<UCOMP_Trader>(TEXT("Trader"));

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
	Trader->BuyerId = GetBoatId();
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
				if (Fit->StagePath.Num() == 0 && (Fit->Seats.Num() > 0 || Fit->Scopes.Num() > 0))
				{
					AShipSeats::SpawnFor(this, FName(Spot.Fit)); // G-331: its chairs (the club ship has its own: AClubStage)
				}
				Place = FTransform(FRotator(0.f, Fit->TraderYaw, 0.f), Fit->TraderFeet);
				CaptainMesh->SetRelativeLocation(FVector::ZeroVector);
				FDockNpc::Dress(CaptainMesh, *Fit);
				InteractBox->SetRelativeLocation(Fit->BoxCenter);
				InteractBox->SetBoxExtent(Fit->BoxExtent);
				// G-296: the ship's own lamps light the counter; this one only takes the shade out of his face (900 lumens half a metre before it made it white)
				SignalLight->SetRelativeLocation(FVector(95.f, -35.f, 205.f));
				SignalLight->SetAttenuationRadius(300.f);
				SignalLight->SetIntensity(50.f);
				SignalLight->SetLightColor(FLinearColor(1.f, 0.82f, 0.62f));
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
	Trader->SetOpen(bIsPresent);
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

void APirateBoatBase::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	if (!PC)
	{
		return;
	}

	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Arriving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne iskeleye yanaşıyor. Demirleyince ticaret açılır.")), ENotifySeverity::Info);
		return;
	}
	if (!bIsPresent && Voyage->GetVoyageState() == EBoatVoyageState::Leaving)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Tekne halatı çözdü, bu gecelik ticaret bitti.")), ENotifySeverity::Warning);
		return;
	}
	if (!bIsPresent)
	{
		const AGS_IslandState* IslandState = GetWorld()->GetGameState<AGS_IslandState>();
		const bool bNight = IslandState && IslandState->CurrentPhase == EDayPhase::Night;
		PC->Client_ShowStatusMessage(FText::FromString(bNight
			? FString::Printf(TEXT("Bu tekne bu gece mal almıyor. Bu gece gelen: %s"), *IslandState->ActiveNightBoatName.ToString())
			: FString(TEXT("Teknede kimse yok. Tekneler gece yanaşır."))), ENotifySeverity::Warning);
		return;
	}

	if (!Voyage->IsAboard(PC->GetPawn()))
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Alışveriş teknede: rampadan tekneye bin.")), ENotifySeverity::Info);
		return;
	}

	if (Trader->GetPatience(PC->PlayerState) <= 0.f)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Kaptan seninle pazarlıktan bıktı, bu gece senden mal almıyor!")), ENotifySeverity::Warning);
		return;
	}

	PC->Client_OpenTradeUI(this);
}

FText APirateBoatBase::GetInteractPrompt_Implementation() const
{
	const FString Label = (BoatIndex >= 0 && BoatIndex < NumBoatSpots) ? BoatSpots[BoatIndex].Label : TEXT("Gece Teknesi");
	return FText::FromString(bIsPresent
		? FString::Printf(TEXT("[E] Pazarlık Yap: %s"), *Label)
		: FString::Printf(TEXT("[E] Pazarlık Yap: %s (Kapalı)"), *Label));
}

