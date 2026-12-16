#include "AI_And_Events/GuardShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"

const FName AGuardShipBase::GuardShipTag(TEXT("GuardShip"));

AGuardShipBase::AGuardShipBase()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = false;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));

	Voyage = CreateDefaultSubobject<UCOMP_BoatVoyage>(TEXT("Voyage"));
	// A big ship: a longer, straight run in from the open sea behind its stern
	Voyage->ArriveSeconds = 32.f;
	Voyage->LeaveSeconds = 30.f;
	Voyage->TravelLength = 9000.f;
	Voyage->OutwardOffset = 0.f;
	Voyage->BobHeight = 6.f;
	Voyage->BobRollDegrees = 0.7f;
}

void AGuardShipBase::BeginPlay()
{
	Super::BeginPlay();
	Voyage->SetBoatActors({}, GuardShipTag, false);
}
