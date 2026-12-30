#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Activities/CasinoGame.h"
#include "Activities/DiceDealer.h"
#include "Activities/Instrument.h"
#include "Activities/ShipSeats.h"
#include "Components/StaticMeshComponent.h"
#include "Core/RYLookTypes.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"

namespace
{
	// the dice dealer's feet on the casino deck, in the hull's space
	const FTransform DealerOnDeck[ACasinoShipBase::NumDiceTables] = {
		FTransform(FRotator(0.f, 90.f, 0.f), FVector(21.88f, -81.25f, 50.94f)),
	};
}

const FVector ACasinoShipBase::PierSpot(17600.f, -15030.f, 155.f);

ACasinoShipBase::ACasinoShipBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));
}

void ACasinoShipBase::BeginPlay()
{
	Super::BeginPlay();

	// Every machine finds the same map actors
	Voyage->HomeBerth = 1;
	Voyage->bOnlyHomeBerth = true; // the gangplank is on one side only
	Voyage->BerthGap = 720.f;
	Voyage->SetBoatActors({ FName(TEXT("SM_Boat_Casino")), FName(TEXT("SM_Boat_Casino_Games")), FName(TEXT("SM_Boat_Gangplank")) }, NAME_None, true);
	Fit = Voyage->FitOut(TEXT("Casino"));
	TakeTablesAboard();
	for (TActorIterator<ACasinoGame> It(GetWorld()); It; ++It)
	{
		TakeAboard(*It); // it came here before the ship did
	}
	if (HasAuthority() && HasShip())
	{
		ACasinoGame::SpawnAll(*this);
		AShipSeats::SpawnFor(this, TEXT("Casino")); // G-332: the chairs, sofas and stools that belong to no game
		ARYInstrument::SpawnPiano(this, TEXT("Casino")); // G-333
	}
	for (const AActor* Piece : Voyage->GetBoatActors())
	{
		// G-168: matt cloth and print on the tables, after FitOut has put the models' own materials on
		const AStaticMeshActor* Tables = Cast<AStaticMeshActor>(Piece);
		UStaticMeshComponent* Mesh = Tables ? Tables->GetStaticMeshComponent() : nullptr;
		if (Mesh && Mesh->GetStaticMesh() && Mesh->GetStaticMesh()->GetName() == TEXT("SM_Boat_Casino_Games"))
		{
			ACasinoGame::UseFelt(Mesh);
		}
	}
}

bool ACasinoShipBase::HasShip() const
{
	return Voyage->GetNumBoatActors() > 0;
}

void ACasinoShipBase::TakeTablesAboard()
{
	if (!HasShip())
	{
		return;
	}
	for (TActorIterator<ADiceDealer> It(GetWorld()); It; ++It)
	{
		if (It->TableIndex >= 0 && It->TableIndex < NumDiceTables)
		{
			It->UseShipTable();
			FTransform Place = DealerOnDeck[It->TableIndex];
			if (Fit && Fit->Dealers.IsValidIndex(It->TableIndex))
			{
				const FVector4& D = Fit->Dealers[It->TableIndex];
				Place = FTransform(FRotator(0.f, D.W, 0.f), FVector(D));
				It->DressDealer(*Fit);
			}
			Voyage->AddPassenger(*It, Place);
		}
	}
}

void ACasinoShipBase::TakeAboard(ACasinoGame* Game)
{
	const FCasinoGameRow* Row = Game ? Game->GetRow() : nullptr;
	if (!Row || !HasShip())
	{
		return;
	}
	if (Fit)
	{
		Game->DressDealer(*Fit);
	}
	Voyage->AddPassenger(Game, FTransform(FRotator(0.f, Row->Yaw, 0.f), Row->Place));
}

void ACasinoShipBase::SetTonight(bool bTonight)
{
	if (!HasAuthority() || !HasShip())
	{
		return;
	}
	bWantedTonight = bTonight;
	if (bTonight)
	{
		Voyage->StartArrive();
	}
	else
	{
		Voyage->StartLeave();
	}
}

void ACasinoShipBase::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && bWantedTonight && Voyage->IsTimeToLeave(LeaveBeforeDawnSeconds))
	{
		SetTonight(false);
	}
}
