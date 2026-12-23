#include "Activities/SolitaryCell.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/World.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"
#include "UI/TaskScreen/RYTaskLockPick.h"

const FVector ASolitaryCell::DoorHinge(12000.f, -16772.f, 446.f);

namespace
{
	const FVector InsideSpot(11850.f, -16890.f, 446.f + 90.f);
	constexpr float SentenceSeconds = 60.f;
	constexpr float OpenDoorSlide = 130.f; // Slid aside, in front of the fixed bars; there it goes out of sight (G-62: only bars while nobody is locked up)
	constexpr float EscapedDistance = 600.f;
}

ASolitaryCell::ASolitaryCell()
{
	PrimaryActorTick.bCanEverTick = true;
	PlayRange = 420.f;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	DoorMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorMesh"));
	DoorMesh->SetupAttachment(RootComponent);
	DoorMesh->SetRelativeLocation(FVector(0.f, -OpenDoorSlide, 0.f));
	DoorMesh->SetCollisionProfileName(TEXT("BlockAll"));
	DoorMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DoorMesh->SetVisibility(false);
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

bool ASolitaryCell::HearsLock() const
{
	return HasActorBegunPlay() && !(LastPicker && LastPicker->IsLocallyControlled());
}

void ASolitaryCell::OnRep_PinClicks()
{
	if (HearsLock() && PlayDoorSound(LockPickSound, 0.8f))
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
	DOREPLIFETIME(ASolitaryCell, LastPicker);
	DOREPLIFETIME(ASolitaryCell, bLocked);
	DOREPLIFETIME(ASolitaryCell, SecondsLeft);
	DOREPLIFETIME(ASolitaryCell, PinClicks);
}

void ASolitaryCell::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	const float TargetSlide = bLocked ? 0.f : OpenDoorSlide;
	if (DoorSlide != TargetSlide)
	{
		// Shut at once so nobody slips out behind the slam; slide open slowly
		DoorSlide = bLocked ? 0.f : FMath::FInterpConstantTo(DoorSlide, TargetSlide, DeltaSeconds, 170.f);
		DoorMesh->SetRelativeLocation(FVector(0.f, -DoorSlide, 0.f));
		DoorMesh->SetVisibility(DoorSlide != OpenDoorSlide);
		DoorMesh->SetCollisionEnabled(bLocked ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	UpdateDoorInteraction();
	UpdateDoorSounds();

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
	// G-04: in the same frame: no more lock input once the door is open, and the screens close
	for (ACH_Prisoner* Inmate : Inmates)
	{
		URYTactileComponent* T = IsValid(Inmate) ? URYTactileComponent::FindFor(Inmate) : nullptr;
		if (T && T->GetActiveStation() == this && (!KeepScreenOf || Inmate->GetController() != KeepScreenOf))
		{
			T->ServerEndSession(ERYTactileEndReason::Interrupted);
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

	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player);
	if (Tactile && Tactile->GetActiveStation() != this) // already picking: a second [E] must not start over
	{
		Tactile->ServerBeginSession(this);
	}
}

FText ASolitaryCell::GetInteractPrompt_Implementation() const
{
	// G-04: only the prisoner inside sees the lock; for everybody else the door is just a door
	return bLocked && SecondsLeft > 0 && IsLocalPlayerInside()
		? FText::FromString(FString::Printf(TEXT("[E] Hucre Kilidini Kurcala (%d sn)"), SecondsLeft))
		: FText::GetEmpty();
}

// ---------------------------------------------------------------------------------------------------------------
// G-22: the lock pick screen (server side)
// ---------------------------------------------------------------------------------------------------------------

void ASolitaryCell::TaskParams(APC_PrisonerController* PC, TArray<float>& Out) const
{
	Out.Add(FMath::Max(0.f, TimeLeft)); // RYLockPick::ParamSecondsLeft
}

void ASolitaryCell::TaskServerEvent(APC_PrisonerController* PC, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (!HasAuthority() || !bLocked)
	{
		return;
	}
	switch (Event.Id)
	{
	case RYLockPick::EvSet:
		LastPicker = GetPrisoner(PC);
		++PinClicks; // OnRep plays the click on the clients; the host plays its own
		OnRep_PinClicks();
		break;
	case RYLockPick::EvStrike:
		++PinStrikes;
		if (Event.B < RYLockPick::MaxMiss)
		{
			Tell(PC, TEXT("Zorluyorsun... maymuncuk egiliyor."), ENotifySeverity::Warning);
		}
		break;
	case RYLockPick::EvBreak:
		LastPicker = GetPrisoner(PC);
		++PicksBroken;
		++PickBreaks;
		OnRep_PickBreaks();
		break;
	default:
		break;
	}
}

void ASolitaryCell::TaskServerFinished(APC_PrisonerController* PC, int32 Outcome, int32 Grade, const FRYTaskLogic& Logic, FString& OutReward)
{
	if (!HasAuthority() || !bLocked || !CanPlay(PC))
	{
		return;
	}
	if (Outcome != 1)
	{
		Tell(PC, TEXT("Maymuncuk kirildi! Pimler dustu, bastan."), ENotifySeverity::Warning);
		return;
	}
	// No check for a too fast unlock: the rules run on the server's clock, and five pins take a second to lift at the very least
	ACH_Prisoner* Prisoner = GetPrisoner(PC);
	if (Prisoner && Prisoner->GetStashComponent())
	{
		Prisoner->GetStashComponent()->AddSuspicion(10.f);
	}
	OutReward = FString::Printf(TEXT("Hata: %d / %d, +%%10 \u015F\u00FCphe"), static_cast<const RYLockPick::FLogic&>(Logic).Miss, RYLockPick::MaxMiss);
	Tell(PC, TEXT("Kilit acildi! Gardiyana yakalanmadan kac (+%10 suphe)"), ENotifySeverity::Success);
	OpenDoor(TEXT("Kilit acildi! Sessizce cik."), ENotifySeverity::Success, PC);
}

void ASolitaryCell::OnRep_PickBreaks()
{
	if (HearsLock() && URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, GetActorLocation(), 0.6f, 2.f);
		++PickBreakSoundsPlayed;
	}
}
