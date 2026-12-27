#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/CheckpointWall.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/ItemPickupActor.h"
#include "WorkStations/Tuktuk.h"
#include "Core/PC_PrisonerController.h"
#include "Components/BoxComponent.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "TimerManager.h"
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
	RYCheckpointWall::Build(this); // G-174: on every machine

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
	AAI_GuardPatrol::CallToGate(GetWorld(), GetActorLocation(), PowerRestoreTimer);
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
	TickSlippedThrough(DeltaSeconds);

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
		SlippedThrough.Empty();
	}
}

void ABridgeDetectorGate::TickSlippedThrough(float DeltaSeconds)
{
	if (SlippedThrough.Num() == 0 || !HasAuthority())
	{
		return;
	}
	SlipCheckTimer += DeltaSeconds;
	if (SlipCheckTimer < 0.25f)
	{
		return;
	}
	SlipCheckTimer = 0.f;
	const float Now = GetWorld()->GetTimeSeconds();
	const float Near = FGuardRulesRow::Get().HandSearchRange;
	for (auto It = SlippedThrough.CreateIterator(); It; ++It)
	{
		ACH_Prisoner* Prisoner = It.Key().Get();
		const UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
		if (!Stash || !Stash->HasContraband() || Now > It.Value() || FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > Near
			|| AAI_GuardPatrol::SearchAtGate(GetWorld(), GetActorLocation(), Prisoner))
		{
			It.RemoveCurrent();
		}
	}
}

void ABridgeDetectorGate::ScanPiece(AItemPickupActor* Piece)
{
	// It can lie there, or fly on through, while the power is off
	if (!Piece || !HasAuthority() || !Piece->bIsContraband || bIsPowerDisabled || Piece->IsActorBeingDestroyed())
	{
		return;
	}
	const FString Label = Piece->ItemData.DisplayName.IsEmpty() ? Piece->ItemData.ItemId.ToString() : Piece->ItemData.DisplayName.ToString();
	Multicast_PlayGateFeedback(true);
	const bool bComes = AAI_GuardPatrol::CallToPiece(GetWorld(), GetActorLocation(), Piece); // G-224
	if (!bComes)
	{
		AAI_GuardPatrol::CallToGate(GetWorld(), GetActorLocation(), 4.f);
	}
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get());
		if (PC && PC->GetPawn() && FVector::Dist(PC->GetPawn()->GetActorLocation(), GetActorLocation()) < 2000.0)
		{
			PC->Client_ShowStatusMessage(FText::FromString(bComes ? FString::Printf(TEXT("X-RAY ALARMI! Gardiyan %s için geliyor, önce sen kap!"), *Label) : FString::Printf(TEXT("X-RAY ALARMI! %s yerde, gardiyan yok."), *Label)), bComes ? ENotifySeverity::Danger : ENotifySeverity::Warning);
		}
	}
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
	if (const ATuktuk* Tuktuk = Cast<ATuktuk>(OtherActor))
	{
		// G-79: whoever sits in it has no collision of his own, and is looked through all the same
		for (int32 Seat = 0; Seat < ATuktuk::NumSeats; ++Seat)
		{
			ScanPrisoner(Tuktuk->InSeat(Seat));
		}
		return;
	}
	if (AItemPickupActor* Piece = Cast<AItemPickupActor>(OtherActor))
	{
		// Next frame: a piece let go inside the arch does not know yet what it is
		GetWorldTimerManager().SetTimerForNextTick(FTimerDelegate::CreateWeakLambda(this, [this, Kept = TWeakObjectPtr<AItemPickupActor>(Piece)]
		{
			ScanPiece(Kept.Get());
		}));
		return;
	}
	ScanPrisoner(Cast<ACH_Prisoner>(OtherActor));
}

void ABridgeDetectorGate::SearchOver(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority())
	{
		return;
	}
	Search.Reset();
	if (APlayerState* PS = IsValid(Prisoner) ? Prisoner->GetPlayerState() : nullptr)
	{
		PlayerCooldownEndTime.FindOrAdd(PS) = GetWorld()->GetTimeSeconds() + 10.f; // time to walk through
		Multicast_PlayGateFeedback(false);
	}
	// Whoever stood in the arch meanwhile has not been looked at yet
	TArray<AActor*> Inside;
	DetectorTrigger->GetOverlappingActors(Inside, ACH_Prisoner::StaticClass());
	for (AActor* A : Inside)
	{
		if (A != Prisoner)
		{
			ScanPrisoner(Cast<ACH_Prisoner>(A));
		}
	}
}

void ABridgeDetectorGate::ScanPrisoner(ACH_Prisoner* Prisoner)
{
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

	if (AXRaySearch* Running = Search.Get(); Running && !Running->IsOver())
	{
		return; // G-205: the way is shut; whoever waits in the arch is looked at when it opens (SearchOver)
	}

	const float Now = GetWorld()->GetTimeSeconds();
	if (const float* CooldownUntil = PlayerCooldownEndTime.Find(PS))
	{
		if (Now < *CooldownUntil)
		{
			return;
		}
	}

	// 1) Sabotaged fuse box: the X-ray is dead, but a guard at the gate searches by hand (G-143). He has two hands: while he is
	// at one prisoner the next one slips by
	if (bIsPowerDisabled)
	{
		PlayerCooldownEndTime.FindOrAdd(PS) = Now + 8.f;
		if (AAI_GuardPatrol::SearchAtGate(GetWorld(), GetActorLocation(), Prisoner))
		{
			return; // he says so himself
		}
		if (Stash->HasContraband() && !Stash->bHasXRayProofBag)
		{
			SlippedThrough.Add(Prisoner, Now + FGuardRulesRow::Get().GateMemory); // G-174
			PC->Client_ShowStatusMessage(INVTEXT("X-Ray kapalı, arayan olmadı: kaçakla geçtin!"), ENotifySeverity::Success);
			return;
		}
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("X-Ray kapalı, arayan yok.")), ENotifySeverity::Success);
		return;
	}

	// 2) Powered X-ray and open contraband: a guard at the gate searches him by hand (G-205). Without one it only sounds (G-224)
	if (Stash->HasContraband() && !Stash->bHasXRayProofBag)
	{
		if (AXRaySearch* Begun = AXRaySearch::Begin(this, Prisoner))
		{
			Search = Begun;
			Multicast_PlayGateFeedback(true);
			PC->Client_ShowStatusMessage(INVTEXT("X-RAY ALARMI! Geçiş kilitlendi, gardiyan üstünü arayacak."), ENotifySeverity::Danger);
			return;
		}
		Multicast_PlayGateFeedback(true);
		PlayerCooldownEndTime.FindOrAdd(PS) = Now + 8.f;
		SlippedThrough.Add(Prisoner, Now + FGuardRulesRow::Get().GateMemory); // a guard who gets there in time still stops him
		AAI_GuardPatrol::CallToGate(GetWorld(), GetActorLocation(), 4.f);
		PC->Client_ShowStatusMessage(INVTEXT("X-RAY ALARMI! Gardiyan yok, kaçağın sende. Çabuk uzaklaş!"), ENotifySeverity::Warning);
		return;
	}

	// 3) Clean pass
	PlayerCooldownEndTime.FindOrAdd(PS) = Now + 8.f;
	Multicast_PlayGateFeedback(false);
	PC->Client_ShowStatusMessage(FText::FromString(
		Stash->bHasXRayProofBag
			? TEXT("X-Ray korumalı çanta devrede — dedektorden temiz geçtin.")
			: TEXT("X-Ray temiz! Koğuş adasına geçebilirsin.")), ENotifySeverity::Success);
}
