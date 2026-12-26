#include "AI_And_Events/XRayFuseBox.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/GuardRules.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Components/PointLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "GameFramework/GameStateBase.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

AXRayFuseBox::AXRayFuseBox()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	BoxMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BoxMesh"));
	BoxMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = BoxMesh;

	LeverMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LeverMesh"));
	LeverMesh->SetupAttachment(BoxMesh);
	LeverMesh->SetRelativeLocation(FVector(14.f, 0.f, -2.f));
	LeverMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	StatusLight = CreateDefaultSubobject<UPointLightComponent>(TEXT("StatusLight"));
	StatusLight->SetupAttachment(BoxMesh);
	StatusLight->SetRelativeLocation(FVector(24.f, 0.f, 24.f));
	StatusLight->SetIntensityUnits(ELightUnits::Lumens);
	StatusLight->SetIntensity(1800.f);
	StatusLight->SetAttenuationRadius(260.f);
	StatusLight->SetLightColor(FLinearColor(0.18f, 0.95f, 0.34f));
	StatusLight->SetCastShadows(false);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> BoxFinder(TEXT("/Game/Art/Security/SM_XRay_FuseBox.SM_XRay_FuseBox"));
	if (BoxFinder.Succeeded()) { BoxMesh->SetStaticMesh(BoxFinder.Object); }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> LeverFinder(TEXT("/Game/Art/Security/SM_XRay_FuseLever.SM_XRay_FuseLever"));
	if (LeverFinder.Succeeded()) { LeverMesh->SetStaticMesh(LeverFinder.Object); }

	static ConstructorHelpers::FObjectFinder<USoundBase> SparkFinder(TEXT("/Game/Audio/Environment/SC_Guard_Taser.SC_Guard_Taser"));
	if (SparkFinder.Succeeded()) { SparkSound = SparkFinder.Object; }
}

void AXRayFuseBox::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AXRayFuseBox, bIsSabotaged);
	DOREPLIFETIME(AXRayFuseBox, CooldownEndServerTime);
	DOREPLIFETIME(AXRayFuseBox, PullDay);
	DOREPLIFETIME(AXRayFuseBox, PullsMade);
}

void AXRayFuseBox::BeginPlay()
{
	Super::BeginPlay();
	const FGuardRulesRow& Rules = FGuardRulesRow::Get(); // G-174: on every machine, the prompt goes by PullsPerDay
	PowerDisableDuration = Rules.FuseSeconds;
	SabotageCooldownDuration = Rules.FuseRest;
	PullsPerDay = Rules.FusePulls;
	SabotageSuspicion = Rules.FuseSuspicion;
	NearGuardExtraSuspicion = Rules.FuseNearGuard;
	SeenByGuardExtraSuspicion = Rules.FuseSeen;
}

void AXRayFuseBox::LookForSaboteur(float DeltaSeconds)
{
	SeenCheckTimer += DeltaSeconds;
	if (SeenCheckTimer < 0.25f)
	{
		return;
	}
	SeenCheckTimer = 0.f;
	ACH_Prisoner* Who = PulledBy.Get();
	UCOMP_PrisonerStash* Stash = Who ? Who->GetStashComponent() : nullptr;
	if (!Stash || !bIsSabotaged || FVector::Dist(Who->GetActorLocation(), GetActorLocation()) > 300.0)
	{
		PulledBy.Reset(); // he got away from it unseen
		return;
	}
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
	{
		if (It->CanSeePrisoner(Who))
		{
			PulledBy.Reset();
			Stash->AddSuspicion(SeenByGuardExtraSuspicion);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Who->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Gardiyan seni şalterin başında gördü! (+%%%.0f şüphe)"), SeenByGuardExtraSuspicion)), ENotifySeverity::Danger);
			}
			return;
		}
	}
}

void AXRayFuseBox::OnRep_FuseState()
{
	RefreshVisuals();
}

void AXRayFuseBox::OnRep_CooldownEnd()
{
	++CooldownRepCount;
}

float AXRayFuseBox::GetCooldownRemaining() const
{
	if (CooldownEndServerTime <= 0.0)
	{
		return 0.f;
	}
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	return FMath::Max(0.f, static_cast<float>(CooldownEndServerTime - ServerNow));
}

void AXRayFuseBox::SetCooldownRemaining(float Seconds)
{
	if (!HasAuthority())
	{
		return;
	}
	const float Clamped = FMath::Max(0.f, Seconds);
	if (Clamped <= 0.f)
	{
		CooldownEndServerTime = 0.0;
		return;
	}
	const UWorld* World = GetWorld();
	const AGameStateBase* GS = World ? World->GetGameState() : nullptr;
	const double ServerNow = GS ? GS->GetServerWorldTimeSeconds() : (World ? World->GetTimeSeconds() : 0.0);
	CooldownEndServerTime = ServerNow + static_cast<double>(Clamped);
}

int32 AXRayFuseBox::GetDay() const
{
	const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return GS ? GS->CurrentDay : 0;
}

bool AXRayFuseBox::IsShutForToday() const
{
	return PullsPerDay > 0 && PullDay == GetDay() && PullsMade >= PullsPerDay;
}

void AXRayFuseBox::RefreshVisuals()
{
	if (LeverMesh)
	{
		LeverMesh->SetRelativeRotation(FRotator(bIsSabotaged ? -115.f : -15.f, 0.f, 0.f));
	}
	if (StatusLight)
	{
		StatusLight->SetLightColor(bIsSabotaged
			? FLinearColor(1.0f, 0.20f, 0.12f)
			: FLinearColor(0.18f, 0.95f, 0.34f));
	}
}

void AXRayFuseBox::Multicast_PlayBreakerFX_Implementation(bool bTrippedOff)
{
	RefreshVisuals();
	if (SparkSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, SparkSound, GetActorLocation(), bTrippedOff ? 0.85f : 0.45f, bTrippedOff ? 0.78f : 1.25f);
	}
}

void AXRayFuseBox::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (HasAuthority())
	{
		if (PulledBy.IsValid())
		{
			LookForSaboteur(DeltaSeconds);
		}
		if (bIsSabotaged && PowerRestoreTimer > 0.f)
		{
			PowerRestoreTimer -= DeltaSeconds;
			if (PowerRestoreTimer <= 0.f)
			{
				bIsSabotaged = false;
				RefreshVisuals();
				Multicast_PlayBreakerFX(false);
			}
		}
	}

	if (bIsSabotaged && StatusLight)
	{
		const float Flicker = 0.5f + 0.5f * FMath::Sin((GetWorld() ? GetWorld()->GetTimeSeconds() : 0.f) * 24.f);
		StatusLight->SetIntensity(800.f + Flicker * 2400.f);
	}
}

void AXRayFuseBox::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Prisoner)
	{
		return;
	}
	if (Prisoner->IsTased())
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Şok halindeyken sigortayı indiremezsin.")), ENotifySeverity::Warning);
		return;
	}
	if (FVector::Dist(Prisoner->GetActorLocation(), GetActorLocation()) > 350.f)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Sigorta kutusuna çok uzaksın.")), ENotifySeverity::Warning);
		return;
	}

	if (bIsSabotaged)
	{
		if (PC) { PC->Client_ShowStatusMessage(FText::FromString(TEXT("X-Ray zaten kapalı. Kapıya bakan gardiyana dikkat!"))); }
		return;
	}
	if (IsShutForToday())
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Gardiyanlar sigorta kutusunu kilitlemiş. Yarına kadar açılmaz.")), ENotifySeverity::Warning);
		return;
	}

	const float RemainingCooldown = GetCooldownRemaining();
	if (RemainingCooldown > 0.f)
	{
		if (PC)
		{
			PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Sigorta henuz resetleniyor (%d sn bekle)."), FMath::CeilToInt(RemainingCooldown))), ENotifySeverity::Warning);
		}
		return;
	}

	bIsSabotaged = true;
	PullsMade = PullDay == GetDay() ? PullsMade + 1 : 1;
	PullDay = GetDay();
	const float Outage = FGuardRulesRow::Get().GetFuseSeconds(PullsMade - 1); // G-174: the guards know it by the second time
	PowerRestoreTimer = Outage;
	SetCooldownRemaining(SabotageCooldownDuration);
	RefreshVisuals();
	Multicast_PlayBreakerFX(true);

	if (UWorld* World = GetWorld())
	{
		URYGuardDirectorSubsystem::NotifyFuseBoxSabotaged(World);
		for (TActorIterator<ABridgeDetectorGate> It(World); It; ++It)
		{
			It->DisablePowerForSeconds(Outage); // G-143: which also calls a guard to the gate
		}
	}

	// F5-10: pulling the fuse costs suspicion, more so with a guard nearby (and more again if one sees it)
	bool bGuardNear = false;
	bool bSeen = false;
	const float Suspicion = ComputeSabotageSuspicion(Prisoner, bGuardNear, bSeen);
	if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
	{
		Stash->AddSuspicion(Suspicion);
	}
	PulledBy = bSeen ? nullptr : Prisoner; // G-174: not seen yet
	SeenCheckTimer = 0.f;

	if (PC)
	{
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(
			TEXT("SİGORTA İNDİRİLDİ! X-Ray %.0f sn kapalı. Gardiyan kapıya koşuyor, geceni elle arayacak!"), Outage)), ENotifySeverity::Success);
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Şüpheyi çektin: +%.0f%s"), Suspicion,
			bSeen ? TEXT(" (gardiyan seni gördü!)") : (bGuardNear ? TEXT(" (yakında gardiyan vardı)") : TEXT("")))),
			bGuardNear ? ENotifySeverity::Danger : ENotifySeverity::Warning);
	}
}

float AXRayFuseBox::ComputeSabotageSuspicion(const ACH_Prisoner* Saboteur, bool& bOutGuardNear, bool& bOutSeen) const
{
	bOutGuardNear = false;
	bOutSeen = false;
	if (!Saboteur || !GetWorld())
	{
		return 0.f;
	}
	for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
	{
		if (FVector::Dist(It->GetActorLocation(), Saboteur->GetActorLocation()) <= NearGuardRadius)
		{
			bOutGuardNear = true;
			bOutSeen = bOutSeen || It->CanSeePrisoner(Saboteur);
		}
	}
	return SabotageSuspicion + (bOutGuardNear ? NearGuardExtraSuspicion : 0.f) + (bOutSeen ? SeenByGuardExtraSuspicion : 0.f);
}

FText AXRayFuseBox::GetInteractPrompt_Implementation() const
{
	if (bIsSabotaged)
	{
		return FText::FromString(TEXT("X-Ray Kapalı"));
	}
	if (IsShutForToday())
	{
		return FText::FromString(TEXT("Sigorta Kutusu Kilitli (yarına kadar)"));
	}
	const float RemainingCooldown = GetCooldownRemaining();
	if (RemainingCooldown > 0.f)
	{
		return FText::FromString(FString::Printf(TEXT("Sigorta Hazırlanıyor (%dsn)"), FMath::CeilToInt(RemainingCooldown)));
	}
	return FText::FromString(TEXT("[E] Sigortayı İndir (X-Ray Kapat)"));
}
