#include "Activities/SolitaryCell.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"
#include "Camera/CameraComponent.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

const FVector ASolitaryCell::DoorHinge(12000.f, -16472.f, 446.f);

namespace
{
	const FVector InsideSpot(11850.f, -16590.f, 446.f + 90.f);
	constexpr float SentenceSeconds = 60.f;
	constexpr float OpenDoorYaw = -90.f;   // Folded back along the side wall of the cell
	constexpr float EscapedDistance = 600.f;
}

ASolitaryCell::ASolitaryCell()
{
	PrimaryActorTick.bCanEverTick = true;
	PlayRange = 420.f;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	DoorMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorMesh"));
	DoorMesh->SetupAttachment(RootComponent);
	DoorMesh->SetRelativeRotation(FRotator(0.f, OpenDoorYaw, 0.f));
	DoorMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DoorFinder(TEXT("/Game/Art/Props/Gameplay/SM_SolitaryDoor.SM_SolitaryDoor"));
	if (DoorFinder.Succeeded())
	{
		DoorMesh->SetStaticMesh(DoorFinder.Object);
	}
	// The look trace would pass between the bars
	DoorInteractBox = FDockNpc::CreateInteractBox(this, DoorMesh, FVector(0.f, -68.f, 110.f), FVector(8.f, 68.f, 110.f));

	static ConstructorHelpers::FObjectFinder<USoundBase> LockUpFinder(TEXT("/Game/Audio/Environment/SC_Cell_LockUp.SC_Cell_LockUp"));
	static ConstructorHelpers::FObjectFinder<USoundBase> DoorOpenFinder(TEXT("/Game/Audio/Environment/SC_Cell_DoorOpen.SC_Cell_DoorOpen"));
	static ConstructorHelpers::FObjectFinder<USoundBase> LockPickFinder(TEXT("/Game/Audio/Environment/SC_Cell_LockPick.SC_Cell_LockPick"));
	LockUpSound = LockUpFinder.Object;
	DoorOpenSound = DoorOpenFinder.Object;
	LockPickSound = LockPickFinder.Object;
}

bool ASolitaryCell::PlayDoorSound(USoundBase* Sound, float Volume) const
{
	if (!Sound || !GetWorld() || GetWorld()->GetNetMode() == NM_DedicatedServer)
	{
		return false;
	}
	const FVector At = DoorInteractBox ? DoorInteractBox->GetComponentLocation() : GetActorLocation() + FVector(0.f, 0.f, 110.f);
	UGameplayStatics::PlaySoundAtLocation(this, Sound, At, Volume);
	return true;
}

void ASolitaryCell::UpdateDoorSounds()
{
	// The first look is the state the door was in when this machine saw it (a late joiner hears nothing)
	if (!bDoorSoundStateKnown)
	{
		bDoorSoundStateKnown = true;
		bDoorSoundLocked = bLocked;
		return;
	}
	if (bDoorSoundLocked != bLocked)
	{
		bDoorSoundLocked = bLocked;
		if (PlayDoorSound(bLocked ? LockUpSound.Get() : DoorOpenSound.Get()))
		{
			++(bLocked ? LockUpSoundsPlayed : DoorOpenSoundsPlayed);
		}
	}
}

void ASolitaryCell::OnRep_PinClicks()
{
	if (PlayDoorSound(LockPickSound, 0.8f))
	{
		++PinClickSoundsPlayed;
	}
}

void ASolitaryCell::UpdateDoorInteraction()
{
	// G-04: an open door is not something to look at or use; it must not catch the look trace of whoever passes by
	if (bInteractionOn == bLocked || !DoorInteractBox)
	{
		return;
	}
	bInteractionOn = bLocked;
	DoorInteractBox->SetCollisionEnabled(bLocked ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
}

bool ASolitaryCell::IsLocalPlayerInside() const
{
	const APlayerController* Local = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	ACH_Prisoner* Prisoner = Local ? Cast<ACH_Prisoner>(Local->GetPawn()) : nullptr;
	return Prisoner && Prisoner->GetStashComponent() && Prisoner->GetStashComponent()->bIsInSolitaryCell;
}

void ASolitaryCell::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ASolitaryCell, PickBreaks);

	DOREPLIFETIME(ASolitaryCell, bLocked);
	DOREPLIFETIME(ASolitaryCell, SecondsLeft);
	DOREPLIFETIME(ASolitaryCell, PinClicks);
}

void ASolitaryCell::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float TargetYaw = bLocked ? 0.f : OpenDoorYaw;
	if (DoorYaw != TargetYaw)
	{
		// Shut at once so nobody slips out behind the slam; swing open slowly
		DoorYaw = bLocked ? 0.f : FMath::FInterpConstantTo(DoorYaw, TargetYaw, DeltaSeconds, 120.f);
		DoorMesh->SetRelativeRotation(FRotator(0.f, DoorYaw, 0.f));
	}
	UpdateDoorInteraction();
	UpdateDoorSounds();

	// G-15: tell each lock picker how the pick feels (owner only, a few times a second)
	FeelTimer -= DeltaSeconds;
	if (HasAuthority() && FeelTimer <= 0.f && ActiveAttempts.Num() > 0)
	{
		FeelTimer = 0.15f;
		for (auto It = ActiveAttempts.CreateIterator(); It; ++It)
		{
			if (!It.Key().IsValid())
			{
				It.RemoveCurrent(); // the player left
			}
		}
		for (const TPair<TWeakObjectPtr<const APC_PrisonerController>, FLockPickAttempt>& A : ActiveAttempts)
		{
			const APC_PrisonerController* PC = A.Key.Get();
			URYTactileComponent* T = URYTactileComponent::FindFor(PC);
			if (!T || !A.Value.bTactile || T->GetActiveStation() != this)
			{
				continue;
			}
			const int32 Pin = FMath::Clamp(A.Value.PinsCleared, 0, 3);
			const float D = FMath::Abs(ViewYawOffset(PC, A.Value) - A.Value.PinYaw[Pin]);
			// the pin is only felt under tension: no free search for the angles
			const uint8 Feel = !T->IsAltHeld() ? 0 : (D <= PinToleranceDeg * 0.6f ? 3 : (D <= PinToleranceDeg * 1.6f ? 2 : (D <= 22.f ? 1 : 0)));
			T->ServerSetFeel(Feel, static_cast<uint8>(A.Value.PinsCleared));
		}
	}

	if (!HasAuthority() || !bLocked)
	{
		return;
	}

	// Somebody who left by other means (disconnect, admin, fainting) no longer counts
	for (int32 i = Inmates.Num() - 1; i >= 0; --i)
	{
		ACH_Prisoner* Inmate = Inmates[i];
		const bool bGone = !IsValid(Inmate) || FVector::Dist(Inmate->GetActorLocation(), InsideSpot) > EscapedDistance;
		if (bGone)
		{
			if (IsValid(Inmate))
			{
				Inmate->GetStashComponent()->bIsInSolitaryCell = false;
			}
			Inmates.RemoveAt(i);
		}
	}

	TimeLeft -= DeltaSeconds;
	SecondsLeft = FMath::Max(0, FMath::CeilToInt(TimeLeft));
	if (TimeLeft <= 0.f || Inmates.Num() == 0)
	{
		OpenDoor(TEXT("Cezan bitti. Kapi acildi, uslu dur!"));
	}
}

void ASolitaryCell::LockUp(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !IsValid(Prisoner) || Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const int32 Confiscated = Stash->ConfiscateContraband();
	Stash->ResetSuspicion();
	Stash->bIsInSolitaryCell = true;

	const FVector Spot = InsideSpot + FVector(Inmates.Num() % 2 ? -110.f : 0.f, 0.f, 0.f);
	Prisoner->TeleportTo(Spot, FRotator::ZeroRotator, false, true);
	Inmates.AddUnique(Prisoner);
	TimeLeft = SentenceSeconds;
	SecondsLeft = FMath::CeilToInt(TimeLeft);
	bLocked = true;

	Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), Confiscated > 0
		? FString::Printf(TEXT("HUCREYE ATILDIN! %d kacak esyana el konuldu. Kilidi kurcala ya da %d sn bekle."), Confiscated, SecondsLeft)
		: FString::Printf(TEXT("HUCREYE ATILDIN! Kilidi kurcala ya da %d sn bekle."), SecondsLeft), ENotifySeverity::Danger);
}

void ASolitaryCell::OpenDoor(const FString& MessageToInmates, ENotifySeverity Severity, const APC_PrisonerController* KeepScreenOf)
{
	bLocked = false;
	SecondsLeft = 0;
	UpdateDoorInteraction();
	// G-04: in the same frame, not after the closing pause of the screen: no more lock input once the door is open
	for (const TPair<TWeakObjectPtr<const APC_PrisonerController>, FLockPickAttempt>& Attempt : ActiveAttempts)
	{
		if (Attempt.Key.IsValid() && Attempt.Key.Get() != KeepScreenOf)
		{
			const_cast<APC_PrisonerController*>(Attempt.Key.Get())->Client_CloseMiniGame(this);
		}
	}
	for (ACH_Prisoner* Inmate : Inmates)
	{
		if (IsValid(Inmate))
		{
			Inmate->GetStashComponent()->bIsInSolitaryCell = false;
			Tell(Cast<APC_PrisonerController>(Inmate->GetController()), MessageToInmates, Severity);
		}
	}
	Inmates.Reset();
	// G-15: whoever still holds the lock puts it down
	TArray<TWeakObjectPtr<const APC_PrisonerController>> Pickers;
	ActiveAttempts.GetKeys(Pickers);
	ActiveAttempts.Reset();
	for (const TWeakObjectPtr<const APC_PrisonerController>& Who : Pickers)
	{
		if (URYTactileComponent* T = URYTactileComponent::FindFor(Who.Get()))
		{
			if (T->GetActiveStation() == this)
			{
				T->ServerEndSession(ERYTactileEndReason::Finished);
			}
		}
	}
}

bool ASolitaryCell::CanPlay(const APC_PrisonerController* Player) const
{
	// G-04: only a prisoner the guards locked in, and only while the sentence runs
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!bLocked || !Prisoner || !Prisoner->GetStashComponent() || !Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return false;
	}
	const bool bSentenceRuns = HasAuthority() ? (TimeLeft > 0.f && Inmates.Contains(Prisoner)) : SecondsLeft > 0;
	return bSentenceRuns && Super::CanPlay(Player);
}

void ASolitaryCell::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	// G-04: an open door, or somebody outside the cell: nothing happens, no message
	if (!HasAuthority() || !bLocked || !Prisoner || !Inmates.Contains(Prisoner))
	{
		return;
	}
	if (!CanPlay(Player))
	{
		Tell(Player, TEXT("Sok halindesin, kilidi kurcalayamazsin."), ENotifySeverity::Warning);
		return;
	}

	if (const URYTactileComponent* Busy = URYTactileComponent::FindFor(Player))
	{
		if (Busy->GetActiveStation() == this)
		{
			return; // already holding the lock: a second [E] must not reroll the pins
		}
	}
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	FLockPickAttempt& Attempt = ActiveAttempts.FindOrAdd(Player);
	Attempt.StartTime = Now;
	Attempt.LastStepTime = Now;
	Attempt.PinsCleared = 0;
	Attempt.Strikes = 0;

	// G-15: the lock comes up in the prisoner's hands; the pins' angles are the server's secret
	if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player))
	{
		Attempt.bTactile = true;
		Attempt.BaseYaw = Player->GetControlRotation().Yaw;
		float Last = 0.f;
		for (int32 i = 0; i < UE_ARRAY_COUNT(Attempt.PinYaw); ++i)
		{
			// each pin well away from the last one, so they are three different turns of the pick
			float Yaw = FMath::FRandRange(-PinYawRange, PinYawRange);
			for (int32 Try = 0; Try < 8 && FMath::Abs(Yaw - Last) < 15.f; ++Try)
			{
				Yaw = FMath::FRandRange(-PinYawRange, PinYawRange);
			}
			Attempt.PinYaw[i] = Last = Yaw;
		}
		if (Tactile->ServerBeginSession(this))
		{
			return;
		}
		Attempt.bTactile = false; // could not take the lock in hand: the old screen
	}
	Player->Client_OpenMiniGame(this);
}

void ASolitaryCell::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!HasAuthority() || !Player || !GetWorld())
	{
		return;
	}

	FLockPickAttempt* Found = ActiveAttempts.Find(Player);
	if (Found && Found->bTactile)
	{
		return; // G-15: the lock in hand takes no input from the old screen (getting up is the session's own [E])
	}
	if (Value < 0)
	{
		ActiveAttempts.Remove(Player);
		return;
	}

	FLockPickAttempt* Attempt = Found;
	if (!Attempt)
	{
		Player->Client_MiniGameFeedback(TEXT("Kilit acma oturumu bulunamadi."), false, true);
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	if (Value == 0)
	{
		Attempt->PinsCleared = 0;
		Attempt->LastStepTime = Now;
		return;
	}

	if (Attempt->bTactile)
	{
		return; // G-15: the pins are set on the lock itself (the server judges the pick's angle), not by a screen
	}
	AcceptPin(Player, *Attempt, Now);
}

void ASolitaryCell::AcceptPin(APC_PrisonerController* Player, FLockPickAttempt& AttemptRef, double Now)
{
	FLockPickAttempt* Attempt = &AttemptRef;
	if ((Now - Attempt->LastStepTime) < static_cast<double>(MinPinIntervalSeconds))
	{
		Player->Client_MiniGameFeedback(TEXT("Cok hizli! Pimleri sirayla oturt."), false, false);
		if (Attempt->bTactile) { Tell(Player, TEXT("Cok hizli! Pimleri sirayla oturt."), ENotifySeverity::Warning); }
		return;
	}

	Attempt->PinsCleared++;
	Attempt->LastStepTime = Now;
	++PinClicks;  // OnRep plays the click on the clients; the host plays its own
	OnRep_PinClicks();

	if (Attempt->PinsCleared < RequiredLockPins)
	{
		return;
	}

	if ((Now - Attempt->StartTime) < static_cast<double>(MinUnlockSeconds))
	{
		Attempt->PinsCleared = FMath::Max(0, RequiredLockPins - 1);
		Player->Client_MiniGameFeedback(TEXT("Cok hizli! Kilidi normal suresinde ac."), false, false);
		if (Attempt->bTactile) { Tell(Player, TEXT("Cok hizli! Kilidi normal suresinde ac."), ENotifySeverity::Warning); }
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (Prisoner && Prisoner->GetStashComponent())
	{
		Prisoner->GetStashComponent()->AddSuspicion(10.f);
	}
	Player->Client_MiniGameFeedback(TEXT("Kilit acildi! Gardiyana yakalanmadan kac (+%10 suphe)"), true, true);
		if (Attempt->bTactile) { Tell(Player, TEXT("Kilit acildi! Gardiyana yakalanmadan kac (+%10 suphe)"), ENotifySeverity::Success); }
	OpenDoor(TEXT("Kilit acildi! Sessizce cik."), ENotifySeverity::Success, Player);
}

FText ASolitaryCell::GetInteractPrompt_Implementation() const
{
	// G-04: only the prisoner inside sees the lock; for everybody else the door is just a door
	return bLocked && SecondsLeft > 0 && IsLocalPlayerInside()
		? FText::FromString(FString::Printf(TEXT("[E] Hucre Kilidini Kurcala (%d sn)"), SecondsLeft))
		: FText::GetEmpty();
}

// ---------------------------------------------------------------------------------------------------------------
// G-15: the lock in the prisoner's hands
// ---------------------------------------------------------------------------------------------------------------

void ASolitaryCell::OnRep_PickBreaks()
{
	if (bPickBreaksKnown && PickBreaks != SeenPickBreaks)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, GetActorLocation(), 0.6f, 2.f);
	}
	bPickBreaksKnown = true;
	SeenPickBreaks = PickBreaks;
}

float ASolitaryCell::ViewYawOffset(const APC_PrisonerController* Player, const FLockPickAttempt& Attempt) const
{
	return Player ? FRotator::NormalizeAxis(Player->GetControlRotation().Yaw - Attempt.BaseYaw) : 0.f;
}

float ASolitaryCell::Debug_GetPinTargetYaw(AController* Controller) const
{
	const FLockPickAttempt* A = ActiveAttempts.Find(Cast<APC_PrisonerController>(Controller));
	if (!A)
	{
		return 0.f;
	}
	return FRotator::NormalizeAxis(A->BaseYaw + A->PinYaw[FMath::Clamp(A->PinsCleared, 0, 3)]);
}

FText ASolitaryCell::TactileHint() const
{
	return FText::FromString(TEXT("[Sag Tik] basili tut: gerdir  |  bakarak maymuncugu cevir, titreyince [Sol Tik]   [E] Birak"));
}

void ASolitaryCell::ResetHudMemory(const ACH_Prisoner* Picker) const
{
	const URYTactileComponent* T = Picker ? Picker->GetTactileComponent() : nullptr;
	HudPicker = Picker;
	HudProgress = T ? T->GetStationProgress() : 0;
	HudStrikes = 0;
	HudPinTime = HudBreakTime = HudStrikeTime = -100.0;
	HudPushes.Reset();
}

bool ASolitaryCell::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const URYTactileComponent* T = Local ? Local->GetTactileComponent() : nullptr;
	const UWorld* World = GetWorld();
	if (!T || !World)
	{
		return false;
	}
	const double Now = World->GetTimeSeconds();
	const int32 Pins = FMath::Max(1, RequiredLockPins);
	// StationProgress / StationFeel replicate to their owner only: they are this picker's own attempt
	const uint8 Progress = T->GetStationProgress();
	const uint8 Feel = T->GetStationFeel();
	const bool bTension = T->IsAltHeld();
	const int32 MaxStrikes = FMath::Max(1, StrikesToBreakPick);

	// ---- the picker's own attempt: what changed since the last frame
	if (HudPicker.Get() != Local)
	{
		ResetHudMemory(Local);
	}
	if (Progress > HudProgress)
	{
		// a pin set: the oldest push waiting for an answer was it; the server forgets the strikes
		HudPinTime = Now;
		HudStrikes = 0;
		if (HudPushes.Num() > 0)
		{
			HudPushes.RemoveAt(0, 1, EAllowShrinking::No);
		}
	}
	else if (Progress < HudProgress)
	{
		// the own pins fell: the pick broke
		HudBreakTime = Now;
		HudStrikes = 0;
		HudPushes.Reset();
	}
	HudProgress = Progress;
	// pushes with no pin in time, oldest first
	while (HudPushes.Num() > 0 && Now - HudPushes[0].Time > HudPushWait)
	{
		const bool bOnAngle = HudPushes[0].bOnAngle;
		HudPushes.RemoveAt(0, 1, EAllowShrinking::No);
		if (bOnAngle)
		{
			HudStrikes = 0; // on the pin, only held back for pace: the server clears the strikes then
			continue;
		}
		HudStrikeTime = Now;
		if (++HudStrikes >= MaxStrikes)
		{
			HudBreakTime = Now; // the server breaks the pick at this strike (the pins drop with it)
			HudStrikes = 0;
		}
	}

	auto AddMeter = [&Out](const FText& Label, float Value, ERYTactileHudTone Tone, float ZoneMin, float ZoneMax, const FText& ValueText)
	{
		FRYTactileHudMeter& M = Out.Meters.AddDefaulted_GetRef();
		M.Label = Label;
		M.Value = FMath::Clamp(Value, 0.f, 1.f);
		M.ZoneMin = ZoneMin;
		M.ZoneMax = ZoneMax;
		M.Tone = Tone;
		M.ValueText = ValueText;
	};
	auto SetStatus = [&Out](const FText& S, ERYTactileHudTone Tone)
	{
		Out.Status = S;
		Out.StatusTone = Tone;
	};

	const int32 Set = FMath::Clamp(static_cast<int32>(Progress), 0, Pins);
	Out.Meters.Reserve(2);
	Out.Controls.Reserve(4);
	Out.Title = INVTEXT("KILIT");
	Out.Subtitle = (bLocked && SecondsLeft > 0)
		? FText::FromString(FString::Printf(TEXT("Hucre kapisi - %d sn kaldi"), SecondsLeft))
		: INVTEXT("Hucre kapisi");
	Out.Progress = static_cast<float>(Set) / Pins;
	Out.ProgressText = FText::FromString(FString::Printf(TEXT("%d/%d pim"), Set, Pins));
	// The feel comes from the server (0 nothing .. 3 right on the pin), and only counts under tension
	const uint8 FeltNow = bTension ? Feel : 0;
	AddMeter(INVTEXT("HIS"), FeltNow / 3.f, FeltNow >= 3 ? ERYTactileHudTone::Good : (FeltNow == 2 ? ERYTactileHudTone::Warn : ERYTactileHudTone::Neutral),
		0.67f, 1.f, !bTension ? INVTEXT("GERDIR") : (FeltNow >= 3 ? INVTEXT("TITRIYOR") : (FeltNow == 2 ? INVTEXT("YAKIN") : (FeltNow == 1 ? INVTEXT("UZAK") : INVTEXT("-")))));
	const int32 StrengthLeft = MaxStrikes - HudStrikes;
	AddMeter(INVTEXT("MAYMUNCUK"), static_cast<float>(StrengthLeft) / MaxStrikes,
		StrengthLeft <= 1 ? ERYTactileHudTone::Bad : (HudStrikes > 0 ? ERYTactileHudTone::Warn : ERYTactileHudTone::Good), -1.f, -1.f,
		FText::FromString(FString::Printf(TEXT("%d zorlama"), StrengthLeft)));

	if (Now - HudBreakTime < 2.0)
	{
		SetStatus(INVTEXT("Maymuncuk kirildi! Bastan"), ERYTactileHudTone::Bad);
	}
	else if (Now - HudPinTime < 1.0)
	{
		SetStatus(Set >= Pins ? INVTEXT("Kilit acildi!") : INVTEXT("Pim oturdu!"), ERYTactileHudTone::Good);
	}
	else if (Now - HudStrikeTime < 1.2)
	{
		SetStatus(INVTEXT("Zorluyorsun... maymuncuk egiliyor"), ERYTactileHudTone::Warn);
	}
	else if (!bTension)
	{
		SetStatus(INVTEXT("Once gerdir: Sag Tik basili"), ERYTactileHudTone::Warn);
	}
	else if (Feel >= 3)
	{
		SetStatus(INVTEXT("Titriyor - simdi it!"), ERYTactileHudTone::Good);
	}
	else if (Feel == 2)
	{
		SetStatus(INVTEXT("Yaklastin..."), ERYTactileHudTone::Warn);
	}
	else if (Feel == 1)
	{
		SetStatus(INVTEXT("Bir sey hissediyorsun"), ERYTactileHudTone::Neutral);
	}
	else
	{
		SetStatus(INVTEXT("Bakarak maymuncugu cevir"), ERYTactileHudTone::Neutral);
	}
	Out.Controls.Emplace(INVTEXT("RMB"), INVTEXT("Basili tut: gerdir"), !bTension);
	Out.Controls.Emplace(INVTEXT("Mouse"), INVTEXT("Maymuncugu cevir"), bTension && Feel < 3);
	Out.Controls.Emplace(INVTEXT("LMB"), INVTEXT("Pimi it"), bTension && Feel >= 3);
	Out.Controls.Emplace(INVTEXT("E"), INVTEXT("Birak"), false);
	return true;
}

void ASolitaryCell::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!HasAuthority() || !PC || !bLocked || !CanPlay(PC) || Action != ERYTactileAction::Press)
	{
		return;
	}
	FLockPickAttempt* Attempt = ActiveAttempts.Find(PC);
	URYTactileComponent* T = URYTactileComponent::FindFor(PC);
	if (!Attempt || !Attempt->bTactile || !T)
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (!T->IsAltHeld())
	{
		if (Now - Attempt->LastHintTime > 1.5)
		{
			Attempt->LastHintTime = Now;
			Tell(PC, TEXT("Gerdirme yok: once [Sag Tik] basili tut."));
		}
		return;
	}
	const int32 Pin = FMath::Clamp(Attempt->PinsCleared, 0, 3);
	const float D = FMath::Abs(ViewYawOffset(PC, *Attempt) - Attempt->PinYaw[Pin]);
	if (D <= PinToleranceDeg)
	{
		Attempt->Strikes = 0;
		AcceptPin(PC, *Attempt, Now); // may open the door (and end this session)
		if (FLockPickAttempt* Still = ActiveAttempts.Find(PC))
		{
			T->ServerSetFeel(T->GetStationFeel(), static_cast<uint8>(Still->PinsCleared));
		}
		return;
	}
	// forcing a pin at the wrong angle
	++PinStrikes;
	++Attempt->Strikes;
	if (Attempt->Strikes >= StrikesToBreakPick)
	{
		++PicksBroken;
		++PickBreaks;
		OnRep_PickBreaks();
		Attempt->Strikes = 0;
		Attempt->PinsCleared = 0;
		Attempt->LastStepTime = Now;
		T->ServerSetFeel(0, 0);
		Tell(PC, TEXT("Maymuncuk kirildi! Pimler dustu, bastan."), ENotifySeverity::Warning);
	}
	else
	{
		Tell(PC, TEXT("Zorluyorsun... maymuncuk egiliyor."), ENotifySeverity::Warning);
	}
}

void ASolitaryCell::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason != ERYTactileEndReason::Finished)
	{
		ActiveAttempts.Remove(PC);
	}
}

void ASolitaryCell::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	TactileLocalEnd(Prisoner);
	ResetHudMemory(Prisoner); // G-18: the HUD follows this picker's own attempt from here
	if (!Prisoner)
	{
		return;
	}
	UCameraComponent* Cam = nullptr;
	for (UCameraComponent* C : TInlineComponentArray<UCameraComponent*>(Prisoner))
	{
		if (C->GetFName() == TEXT("FirstPersonCamera") || !Cam)
		{
			Cam = C;
		}
	}
	if (!Cam)
	{
		return;
	}
	if (const AController* Ctrl = Prisoner->GetController())
	{
		LocalBaseYaw = Ctrl->GetControlRotation().Yaw;
	}
	LocalLastProgress = 0;
	LocalLastFeel = 0;
	UStaticMesh* Cyl = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	auto Make = [&](const TCHAR* Name, UStaticMesh* Mesh, const FVector& Loc, const FRotator& Rot, const FVector& SizeCm, const FLinearColor& Col)
	{
		// unique names: a lock put down and picked up again before GC must not reuse the old components' names
		UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), Name));
		M->SetStaticMesh(Mesh);
		M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		M->SetCastShadow(false);
		M->RegisterComponent(); // made only on the picker's own machine: nobody else has it
		M->AttachToComponent(Cam, FAttachmentTransformRules::KeepRelativeTransform);
		M->SetRelativeLocationAndRotation(Loc, Rot);
		M->SetRelativeScale3D(SizeCm / 100.f);
		URYTactileFX::Paint(M, Col);
		HandLock.Add(M);
		return M;
	};
	const FLinearColor Brass(0.72f, 0.55f, 0.22f);
	const FLinearColor Steel(0.62f, 0.64f, 0.68f);
	// 0 lock body (a padlock-like cylinder facing the camera), 1 the keyway, 2 pick, 3 tension wrench, 4..6 pins
	Make(TEXT("HandLockBody"), LockBodyMesh ? LockBodyMesh.Get() : Cyl, FVector(30.f, 0.f, -7.f), FRotator(90.f, 0.f, 0.f), FVector(7.f, 7.f, 5.f), Brass);
	Make(TEXT("HandLockKeyway"), Cube, FVector(27.4f, 0.f, -7.f), FRotator::ZeroRotator, FVector(0.4f, 0.8f, 3.f), FLinearColor(0.02f, 0.02f, 0.02f));
	Make(TEXT("HandLockPick"), PickMesh ? PickMesh.Get() : Cube, FVector(24.f, 0.f, -6.f), FRotator::ZeroRotator, FVector(11.f, 0.35f, 0.5f), Steel);
	Make(TEXT("HandLockWrench"), Cube, FVector(24.5f, 0.6f, -9.2f), FRotator(0.f, 0.f, 0.f), FVector(8.f, 0.5f, 0.4f), Steel);
	// the other hand holds the lock: the normal tool goes into the holster meanwhile
	if (URYTactileComponent* T = Prisoner->GetTactileComponent())
	{
		T->LocalShowHeldProp(nullptr, URYTactileFX::PaintMaterial(), FVector(26.f, 7.f, -13.f), FRotator(10.f, -20.f, 0.f), FVector(5.f, 3.f, 6.f));
	}
	for (int32 i = 0; i < 3; ++i)
	{
		Make(*FString::Printf(TEXT("HandLockPin%d"), i), Cyl, FVector(30.f, -1.6f + 1.6f * i, -3.6f), FRotator::ZeroRotator, FVector(0.9f, 0.9f, 1.6f), Brass * 1.2f);
	}
}

void ASolitaryCell::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press)
	{
		LocalTremble = 1.f; // a push on the pin
		// G-18: every push under tension waits for its answer (a pin, or a strike); one without tension is no strike.
		// The feel at the push tells an on-angle push (only held back for pace) from a wrong-angle one.
		const URYTactileComponent* T = Prisoner ? Prisoner->GetTactileComponent() : nullptr;
		if (T && T->IsAltHeld() && GetWorld())
		{
			if (HudPicker.Get() != Prisoner)
			{
				ResetHudMemory(Prisoner);
			}
			if (HudPushes.Num() >= 8)
			{
				HudPushes.RemoveAt(0, 1, EAllowShrinking::No);
			}
			FHudPush& Push = HudPushes.AddDefaulted_GetRef();
			Push.Time = GetWorld()->GetTimeSeconds();
			Push.bOnAngle = T->GetStationFeel() >= 3;
		}
	}
	else if (Action == ERYTactileAction::AltPress && Prisoner)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Strain, Prisoner->GetActorLocation(), 0.18f, 1.8f);
	}
}

void ASolitaryCell::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	if (HandLock.Num() < 7 || !Prisoner)
	{
		return;
	}
	for (const UStaticMeshComponent* M : HandLock)
	{
		if (!M)
		{
			return;
		}
	}
	const URYTactileComponent* T = Prisoner->GetTactileComponent();
	const AController* Ctrl = Prisoner->GetController();
	const float Yaw = Ctrl ? FRotator::NormalizeAxis(Ctrl->GetControlRotation().Yaw - LocalBaseYaw) : 0.f;
	const uint8 Feel = T ? T->GetStationFeel() : 0;
	const uint8 Progress = T ? T->GetStationProgress() : 0;
	const bool bTension = T && T->IsAltHeld();
	LocalTremble = FMath::Max(0.f, LocalTremble - DeltaSeconds * 3.f);

	// near the pin the pick trembles in the fingers (the server's hint), a push shakes it too
	const float Now = GetWorld()->GetTimeSeconds();
	const float Shake = (Feel >= 3 ? 0.6f : (Feel == 2 ? 0.3f : 0.f)) + LocalTremble * 0.8f;
	const float Jx = FMath::Sin(Now * 63.f) * Shake;
	const float Jz = FMath::Sin(Now * 51.f + 1.3f) * Shake;
	// the pick swings with the view: its tip turns in the keyway
	HandLock[2]->SetRelativeLocationAndRotation(FVector(24.f, 0.f, -6.f + Jz * 0.15f),
		FRotator(Jx, FMath::Clamp(-Yaw * 0.6f, -30.f, 30.f), FMath::Clamp(Yaw, -60.f, 60.f) + Jx * 3.f));
	// the wrench turns the plug a little under tension
	HandLock[3]->SetRelativeRotation(FRotator(0.f, 0.f, bTension ? 14.f : 0.f));
	HandLock[0]->SetRelativeLocation(FVector(30.f, Jx * 0.05f, -7.f + Jz * 0.05f));
	for (int32 i = 0; i < 3; ++i)
	{
		const bool bSet = i < Progress;
		HandLock[4 + i]->SetRelativeLocation(FVector(30.f, -1.6f + 1.6f * i, bSet ? -2.4f : -3.6f));
	}
	if (Feel >= 2 && LocalLastFeel < 2)
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Click, Prisoner->GetActorLocation(), 0.12f, 2.4f);
	}
	if (Progress > LocalLastProgress)
	{
		URYTactileFX::Kick(Prisoner, 0.15f);
	}
	LocalLastFeel = Feel;
	LocalLastProgress = Progress;
}

void ASolitaryCell::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	for (UStaticMeshComponent* M : HandLock)
	{
		if (M)
		{
			M->DestroyComponent();
		}
	}
	HandLock.Reset();
}
