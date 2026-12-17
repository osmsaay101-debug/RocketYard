#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"

const FVector ACasinoShipBase::PierSpot(17600.f, -15030.f, 155.f);

ACasinoShipBase::ACasinoShipBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;

	USceneComponent* Root = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	RootComponent = Root;

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));
}

void ACasinoShipBase::BeginPlay()
{
	Super::BeginPlay();

	// Every machine finds the same map actors; the voyage stays Away (hidden, no collision) until G-09 sends it
	Voyage->SetBoatActors({ FName(TEXT("SM_Boat_Casino")), FName(TEXT("SM_Boat_Casino_Games")), FName(TEXT("SM_Boat_Gangplank")) }, NAME_None, true);
}
