#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Core/PC_PrisonerController.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

ABridgeDetectorGate::ABridgeDetectorGate()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	DetectorTrigger = CreateDefaultSubobject<UBoxComponent>(TEXT("DetectorTrigger"));
	DetectorTrigger->SetBoxExtent(FVector(120.f, 200.f, 150.f));
	DetectorTrigger->SetGenerateOverlapEvents(true);
	DetectorTrigger->SetCollisionProfileName(TEXT("Trigger"));
	RootComponent = DetectorTrigger;

	GateMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GateMesh"));
	GateMesh->SetupAttachment(RootComponent);
	GateMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	BeaconLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("BeaconLight"));
	BeaconLight->SetupAttachment(RootComponent);
	BeaconLight->SetRelativeLocation(FVector(0.f, 0.f, 135.f));
	BeaconLight->SetIntensityUnits(ELightUnits::Lumens);
	BeaconLight->SetIntensity(3200.f);
	BeaconLight->SetAttenuationRadius(520.f);
	BeaconLight->SetLightColor(FLinearColor(0.16f, 0.78f, 0.88f));
	BeaconLight->SetCastShadows(false);

	static ConstructorHelpers::FObjectFinder<USoundBase> AlarmSfx(TEXT("/Game/Audio/Environment/SFX_Guard_EveningSiren.SFX_Guard_EveningSiren"));
	if (AlarmSfx.Succeeded())
	{
		AlarmSound = AlarmSfx.Object;
	}

	static ConstructorHelpers::FObjectFinder<USoundBase> PassSfx(TEXT("/Game/Audio/Environment/SFX_Fish_Catch.SFX_Fish_Catch"));
	if (PassSfx.Succeeded())
	{
		PassSound = PassSfx.Object;
	}
}

void ABridgeDetectorGate::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ABridgeDetectorGate, bIsPowerDisabled);
}

void ABridgeDetectorGate::BeginPlay()
{
	Super::BeginPlay();

	if (HasAuthority() && DetectorTrigger)
	{
		DetectorTrigger->OnComponentBeginOverlap.AddDynamic(this, &ABridgeDetectorGate::OnDetectorBeginOverlap);
	}
}

void ABridgeDetectorGate::DisablePowerForSeconds(float Duration)
{
	if (!HasAuthority())
	{
		return;
	}
	bIsPowerDisabled = true;
	PowerRestoreTimer = FMath::Max(PowerRestoreTimer, Duration);
}

void ABridgeDetectorGate::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority() && bIsPowerDisabled && PowerRestoreTimer > 0.f)
	{
		PowerRestoreTimer -= DeltaSeconds;
		if (PowerRestoreTimer <= 0.f)
		{
			bIsPowerDisabled = false;
			PowerRestoreTimer = 0.f;
		}
	}

	if (!BeaconLight)
	{
		return;
	}

	if (bIsPowerDisabled)
	{
		BeaconLight->SetLightColor(FLinearColor(0.85f, 0.42f, 0.10f));
		const float DimFlicker = (FMath::Sin((GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f) * 32.f) > 0.75f) ? 600.f : 0.f;
		BeaconLight->SetIntensity(DimFlicker);
		return;
	}

	if (BeaconFeedbackTimer > 0.f)
	{
		BeaconFeedbackTimer = FMath::Max(0.f, BeaconFeedbackTimer - DeltaSeconds);
		if (bBeaconAlarmActive)
		{
			const float Pulse = 0.5f + 0.5f * FMath::Sin(BeaconFeedbackTimer * 18.f);
			BeaconLight->SetLightColor(FLinearColor(1.0f, 0.12f, 0.10f));
			BeaconLight->SetIntensity(3500.f + Pulse * 8500.f);
		}
		else
		{
			BeaconLight->SetLightColor(FLinearColor(0.18f, 0.96f, 0.36f));
			BeaconLight->SetIntensity(6800.f);
		}

		if (BeaconFeedbackTimer <= 0.f)
		{
			bBeaconAlarmActive = false;
			BeaconLight->SetLightColor(FLinearColor(0.16f, 0.78f, 0.88f));
			BeaconLight->SetIntensity(3200.f);
		}
	}
	else
	{
		BeaconLight->SetLightColor(FLinearColor(0.16f, 0.78f, 0.88f));
		BeaconLight->SetIntensity(3200.f);
	}
}

void ABridgeDetectorGate::ResetDailyChecks()
{
	if (HasAuthority())
	{
		CheckedPlayersToday.Empty();
		PlayerCooldownEndTime.Empty();
	}
}

void ABridgeDetectorGate::NotifyScanResult(ACH_Prisoner* Prisoner, bool bHitGreenSpot)
{
	if (!HasAuthority())
	{
		return;
	}

	if (Prisoner)
	{
		if (APlayerState* PS = Prisoner->GetPlayerState())
		{
			const float Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f;
			PlayerCooldownEndTime.FindOrAdd(PS) = Now + 12.f;
		}
	}

	Multicast_PlayGateFeedback(!bHitGreenSpot);
}

void ABridgeDetectorGate::Multicast_PlayGateFeedback_Implementation(bool bAlarmTriggered)
{
	bBeaconAlarmActive = bAlarmTriggered;
	BeaconFeedbackTimer = bAlarmTriggered ? 5.0f : 2.5f;

	if (GetWorld())
	{
		if (bAlarmTriggered && AlarmSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, AlarmSound, GetActorLocation(), 1.15f, 1.35f);
		}
		else if (!bAlarmTriggered && PassSound)
		{
			UGameplayStatics::PlaySoundAtLocation(this, PassSound, GetActorLocation(), 0.65f, 1.35f);
		}
	}
}

void ABridgeDetectorGate::OnDetectorBeginOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor, UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(OtherActor);
	if (!Prisoner)
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController());
	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	APlayerState* PS = Prisoner->GetPlayerState();

	if (!PC || !Stash || !PS)
	{
		return;
	}

	const float Now = GetWorld()->GetTimeSeconds();
	if (const float* CooldownUntil = PlayerCooldownEndTime.Find(PS))
	{
		if (Now < *CooldownUntil)
		{
			return;
		}
	}

	// 1) Sabotaged Fuse Box -> X-Ray is dead, walk straight through undetected!
	if (bIsPowerDisabled)
	{
		PlayerCooldownEndTime.FindOrAdd(PS) = Now + 8.f;
		PC->Client_ShowStatusMessage(FText::FromString(
			Stash->HasContraband()
				? TEXT("X-Ray kapali! Kacak mallarla fark edilmeden gectin!")
				: TEXT("X-Ray kapali — hizlica gec!")));
		return;
	}

	// 2) Powered X-Ray + Exposed Contraband -> Instant Physical Alarm (no boring minigame!)
	if (Stash->HasContraband() && !Stash->bHasXRayProofBag)
	{
		PlayerCooldownEndTime.FindOrAdd(PS) = Now + 10.f;
		const int32 Confiscated = Stash->ConfiscateContraband();
		Stash->AddSuspicion(25.f);
		Multicast_PlayGateFeedback(true);

		bool bGuardAlerted = false;
		AAI_GuardPatrol* NearestGuard = nullptr;
		float BestGuardDistSq = FMath::Square(3200.f);
		for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
		{
			const float DSq = FVector::DistSquared(Prisoner->GetActorLocation(), It->GetActorLocation());
			if (DSq < BestGuardDistSq)
			{
				BestGuardDistSq = DSq;
				NearestGuard = *It;
			}
		}
		if (NearestGuard)
		{
			NearestGuard->ProvokeByPrisoner(Prisoner);
			bGuardAlerted = true;
		}

		PC->Client_ShowStatusMessage(FText::FromString(bGuardAlerted
			? FString::Printf(TEXT("X-RAY ALARMI! %d acik kacak esyaya el konuldu! (Baliga gizle, korkuluktan at veya sigortayi indir!)"), Confiscated)
			: FString::Printf(TEXT("X-RAY ALARMI! %d kacak esyaya el konuldu (+25%% Suphe)!"), Confiscated)));
		return;
	}

	// 3) Clean pass (or contraband safely hidden inside a StuffedFish in LegalBasket!)
	PlayerCooldownEndTime.FindOrAdd(PS) = Now + 8.f;
	Multicast_PlayGateFeedback(false);
	PC->Client_ShowStatusMessage(FText::FromString(
		Stash->bHasXRayProofBag
			? TEXT("X-Ray korumali canta devrede — dedektorden temiz gectin.")
			: TEXT("X-Ray temiz! Kogus adasina gecebilirsin.")));
}
