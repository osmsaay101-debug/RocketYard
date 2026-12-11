#include "AI_And_Events/UnderwaterVolume.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/BoxComponent.h"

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
		// Keep underground Volcano Mine shaft dry so inmates riding the elevator below ocean Z=65 don't drown!
		const FVector Loc = Prisoner->GetActorLocation();
		if (Loc.X >= -3600.f && Loc.X <= 0.f && Loc.Y >= 2000.f && Loc.Y <= 9000.f)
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
