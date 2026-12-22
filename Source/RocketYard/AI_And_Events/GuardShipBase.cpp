#include "AI_And_Events/GuardShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/SkeletalMeshComponent.h"
#include "Core/RYLookTypes.h"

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

	QuartermasterMesh = FDockNpc::Create(this, RootComponent, FVector::ZeroVector);
	QuartermasterMesh->SetVisibility(false);
}

void AGuardShipBase::BeginPlay()
{
	Super::BeginPlay();
	Voyage->SetBoatActors({}, GuardShipTag, false);
	if (const FRYShipFitRow* Fit = Voyage->FitOut(GuardShipTag))
	{
		Voyage->SetBoarding(Fit->Ladder);
		FDockNpc::Dress(QuartermasterMesh, Fit->TraderMesh, Fit->TraderIdle);
		QuartermasterMesh->SetVisibility(Fit->TraderMesh != nullptr);
		FDockNpc::PlayIdle(QuartermasterMesh);
		Voyage->AddPassenger(this, FTransform(FRotator(0.f, Fit->TraderYaw, 0.f), Fit->TraderFeet));
	}
}
