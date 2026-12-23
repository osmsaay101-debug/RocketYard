#include "AI_And_Events/UnderwaterVolume.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/BoxComponent.h"
#include "Environment/SeaWaterVolume.h"

AUnderwaterVolume::AUnderwaterVolume()
{
	bReplicates = true;

	WaterTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("WaterTrigger"));
	WaterTrigger->SetBoxExtent(FVector(500.f, 500.f, 250.f));
	WaterTrigger->SetGenerateOverlapEvents(true);
	WaterTrigger->SetCollisionProfileName(TEXT("Trigger"));
	RootComponent = WaterTrigger;
}

void AUnderwaterVolume::BeginPlay()
{
	Super::BeginPlay();

	// G-68: the sea box covers the whole island. Things that look for the ground by object type (cash, bars, logs) must
	// not take it for the ground, so it is no "world" object; overlaps work as before.
	if (WaterTrigger)
	{
		WaterTrigger->SetCollisionObjectType(ECC_Destructible);
	}

	if (HasAuthority() && WaterTrigger)
	{
		WaterTrigger->OnComponentBeginOverlap.AddDynamic(this, &AUnderwaterVolume::OnWaterBeginOverlap);
		WaterTrigger->OnComponentEndOverlap.AddDynamic(this, &AUnderwaterVolume::OnWaterEndOverlap);
	}
}

void AUnderwaterVolume::OnWaterBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (!HasAuthority())
	{
		return;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor))
	{
		// F4-06: the sea water volumes decide; the volcano mine below sea level is not covered by them
		float SurfaceZ = 0.f;
		if (!USeaWaterLibrary::GetWaterSurfaceAt(this, Prisoner->GetActorLocation(), SurfaceZ))
		{
			return;
		}
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SetUnderwater(true);
		}
	}
}

void AUnderwaterVolume::OnWaterEndOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex)
{
	if (!HasAuthority())
	{
		return;
	}

	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor))
	{
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SetUnderwater(false);
		}
	}
}
