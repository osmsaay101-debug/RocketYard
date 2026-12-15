#include "Cave/CaveGasZone.h"
#include "Components/BoxComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"

ACaveGasZone::ACaveGasZone()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;

	GasVolume = CreateDefaultSubobject<UBoxComponent>(TEXT("GasVolume"));
	RootComponent = GasVolume;
	GasVolume->SetBoxExtent(FVector(700.f, 700.f, 280.f));
	GasVolume->SetCollisionProfileName(TEXT("OverlapAllDynamic"));
}

void ACaveGasZone::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveGasZone, bGasActive);
}

void ACaveGasZone::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!HasAuthority())
	{
		return;
	}

	CycleTimer += DeltaSeconds;
	const float CurrentLimit = bGasActive ? GasActiveDuration : GasCooldownDuration;
	if (CycleTimer >= CurrentLimit)
	{
		CycleTimer = 0.f;
		bGasActive = !bGasActive;
		DamageTickAccum = 0.f;
	}

	if (!bGasActive || !GasVolume)
	{
		return;
	}

	DamageTickAccum += DeltaSeconds;
	if (DamageTickAccum < 1.5f)
	{
		return;
	}
	DamageTickAccum = 0.f;

	TArray<AActor*> OverlappingActors;
	GasVolume->GetOverlappingActors(OverlappingActors, ACH_Prisoner::StaticClass());
	for (AActor* Actor : OverlappingActors)
	{
		ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(Actor);
		if (!Prisoner)
		{
			continue;
		}
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			if (!Prisoner->HasAdminCheat(EAdminCheat::InfiniteOxygen))
			{
				Stash->CurrentOxygen = FMath::Max(0.f, Stash->CurrentOxygen - 8.f);
			}
			Stash->AddSuspicion(4.f);
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(TEXT("Zehirli gaz! Oksuruyorsun - hemen uzaklas!")));
		}
	}
}
