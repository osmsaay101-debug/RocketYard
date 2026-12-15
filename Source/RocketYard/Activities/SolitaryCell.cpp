#include "Activities/SolitaryCell.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/StaticMesh.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"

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
	FDockNpc::CreateInteractBox(this, DoorMesh, FVector(0.f, -68.f, 110.f), FVector(8.f, 68.f, 110.f));
}

void ASolitaryCell::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(ASolitaryCell, bLocked);
	DOREPLIFETIME(ASolitaryCell, SecondsLeft);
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

void ASolitaryCell::OpenDoor(const FString& MessageToInmates, ENotifySeverity Severity)
{
	bLocked = false;
	SecondsLeft = 0;
	for (ACH_Prisoner* Inmate : Inmates)
	{
		if (IsValid(Inmate))
		{
			Inmate->GetStashComponent()->bIsInSolitaryCell = false;
			Tell(Cast<APC_PrisonerController>(Inmate->GetController()), MessageToInmates, Severity);
		}
	}
	Inmates.Reset();
	ActiveAttempts.Reset();
}

bool ASolitaryCell::CanPlay(const APC_PrisonerController* Player) const
{
	return bLocked && Super::CanPlay(Player);
}

void ASolitaryCell::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	if (!HasAuthority())
	{
		return;
	}
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, bLocked ? TEXT("Hucre kapisina yaklasmalisin veya sok halindesin.") : TEXT("Hucre kapisi zaten acik."), ENotifySeverity::Warning);
		}
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	FLockPickAttempt& Attempt = ActiveAttempts.FindOrAdd(Player);
	Attempt.StartTime = Now;
	Attempt.LastStepTime = Now;
	Attempt.PinsCleared = 0;

	Player->Client_OpenMiniGame(this);
}

void ASolitaryCell::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	if (!HasAuthority() || !Player || !GetWorld())
	{
		return;
	}

	if (Value < 0)
	{
		ActiveAttempts.Remove(Player);
		return;
	}

	FLockPickAttempt* Attempt = ActiveAttempts.Find(Player);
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

	if ((Now - Attempt->LastStepTime) < static_cast<double>(MinPinIntervalSeconds))
	{
		Player->Client_MiniGameFeedback(TEXT("Cok hizli! Pimleri sirayla oturt."), false, false);
		return;
	}

	Attempt->PinsCleared++;
	Attempt->LastStepTime = Now;

	if (Attempt->PinsCleared < RequiredLockPins)
	{
		return;
	}

	if ((Now - Attempt->StartTime) < static_cast<double>(MinUnlockSeconds))
	{
		Attempt->PinsCleared = FMath::Max(0, RequiredLockPins - 1);
		Player->Client_MiniGameFeedback(TEXT("Cok hizli! Kilidi normal suresinde ac."), false, false);
		return;
	}

	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	const bool bFromInside = Inmates.Contains(Prisoner);
	if (Prisoner && Prisoner->GetStashComponent())
	{
		Prisoner->GetStashComponent()->AddSuspicion(10.f);
	}
	ActiveAttempts.Reset();
	Player->Client_MiniGameFeedback(bFromInside
		? TEXT("Kilit acildi! Gardiyana yakalanmadan kac (+%10 suphe)")
		: TEXT("Arkadasini kurtardin! (+%10 suphe)"), true, true);
	OpenDoor(TEXT("Kilit acildi! Sessizce cik."));
}

FText ASolitaryCell::GetInteractPrompt_Implementation() const
{
	return bLocked ? FText::FromString(FString::Printf(TEXT("[E] Hucre Kilidini Kurcala (%d sn)"), SecondsLeft)) : FText::GetEmpty();
}
