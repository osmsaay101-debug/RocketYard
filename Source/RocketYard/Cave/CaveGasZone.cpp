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
		bool bFullyPoisoned = false;
		if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
		{
			Stash->SetInsideCave(true);
			if (!Prisoner->HasAdminCheat(EAdminCheat::InfiniteOxygen))
			{
				Stash->CurrentOxygen = FMath::Max(0.f, Stash->CurrentOxygen - 10.f);
			}
			Stash->AddSuspicion(4.f);
			bFullyPoisoned = (Stash->CurrentOxygen <= 10.f);
			// Helium squeaky voice: 6 min on partial exposure, 10 min (600s) when fully poisoned!
			Stash->ApplyVoicePitchEffect(7.0f, bFullyPoisoned ? 600.f : 360.f);
		}
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			const FText Msg = bFullyPoisoned
				? FText::FromString(TEXT("TAM ZEHIRLENME! Sesin 10 dk helyum gibi kalacak (disarda 2x hizli gecer)!"))
				: FText::FromString(TEXT("Zehirli gaz! Oksijen dusuyor & sesin inceliyor!"));
			PC->Client_ShowStatusMessage(Msg, ENotifySeverity::Danger);
		}
	}
}
