#include "Activities/SolitaryCell.h"
#include "Activities/LockPickRules.h"
#include "Activities/SolitaryLockView.h"
#include "AI_And_Events/DockNpc.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Core/PS_Prisoner.h"
#include "Intro/CellLetter.h"
#include "Core/RYMatchStats.h"
#include "Core/DormLayout.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Engine/StaticMesh.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

namespace
{
	// The cells lie along the corridor, 1 to 4 on one side and 5 to 8 on the other, each 4 m long. Measured where the building stood at first (RYDormLayout)
	const FVector HingeOfLast(12000.f, -16772.f, 446.f);
	constexpr float CellLength = 400.f;
	constexpr float AcrossCorridor = 300.f;
	constexpr float DoorWidth = 136.f;
	const FVector OutsideFromHinge(135.f, -68.f, 92.f);  // G-153: in front of the doorway
	constexpr float SentenceSeconds = 150.f; // G-343
	constexpr float WelcomeSeconds = 180.f; // G-309: a new one reads the letter first
	// G-329: the leaf hangs in front of the bars and slides along them. The numbers are those of build_solitary_door_g329.py
	constexpr float OpenDoorSlide = 130.f;
	constexpr float MirroredLeaf = -32.f, MirroredRail = 100.f; // cells 1 to 4: the doorway lies elsewhere from their jamb, and the rail runs on to the other side
	const FVector LeafMiddle(7.f, -52.f, 103.f), LeafHalf(8.f, 69.f, 103.f);
	const FVector WheelSpots[] = { FVector(7.f, -6.5f, 217.f), FVector(7.f, -97.5f, 217.f) };
	constexpr float WheelRadius = 4.5f;

	FString SayTime(int32 Seconds)
	{
		return Seconds < 60 ? FString::Printf(TEXT("%d sn"), Seconds) : FString::Printf(TEXT("%d dk %02d sn"), Seconds / 60, Seconds % 60);
	}
	constexpr float EscapedDistance = 600.f;
	const FVector LockSpot(-4.8f, -93.f, 110.5f); // the keyway's face on the inside of the door; it still passes the post of the fixed bars
	constexpr float LockViewOut = 9.2f;            // whoever picks it has it that much farther out, clear of the door
}

FTransform ASolitaryCell::GetDoorPlace(int32 InNumber)
{
	const bool bOther = InNumber <= 4;
	FVector Hinge = HingeOfLast;
	Hinge.Y -= CellLength * ((bOther ? 4 : 8) - InNumber);
	if (bOther)
	{
		Hinge += FVector(AcrossCorridor, -DoorWidth, 0.f); // turned round it closes the same opening from its other side
	}
	return FTransform(FRotator(0.f, bOther ? 180.f : 0.f, 0.f), Hinge) * RYDormLayout::Dorm();
}

void ASolitaryCell::SpawnAll(UWorld* World, TArray<TObjectPtr<ASolitaryCell>>& Out)
{
	Out.Reset();
	for (int32 i = 1; i <= NumCells; ++i)
	{
		const FTransform At = GetDoorPlace(i);
		if (ASolitaryCell* Cell = World->SpawnActorDeferred<ASolitaryCell>(StaticClass(), At, nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Cell->Number = static_cast<uint8>(i);
			Cell->FinishSpawning(At);
			Out.Add(Cell);
		}
	}
}

FVector ASolitaryCell::GetInsideSpot() const
{
	return FVector(-150.f, IsMirrored() ? -18.f : -118.f, 90.f); // G-129: the cell moves with the building
}

void ASolitaryCell::SendVisitorsOut()
{
	const float Middle = IsMirrored() ? 32.f : -168.f;
	int32 Out = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const FVector In = GetActorTransform().InverseTransformPosition(It->GetActorLocation());
		if (In.X > -5.f || In.X < -360.f || FMath::Abs(In.Y - Middle) > 190.f || FMath::Abs(In.Z - 90.f) > 150.f
			|| FindInmate(*It) != INDEX_NONE || It->IsAdminSpectating() || It->IsSeated())
		{
			continue; // who sits on the bed goes when he gets up
		}
		It->TeleportTo(GetActorTransform().TransformPosition(OutsideFromHinge + FVector(20.f, (Out++ % 2 ? -70.f : 0.f), 0.f)), GetActorRotation(), false, true);
		Tell(Cast<APC_PrisonerController>(It->GetController()), TEXT("Hücre kapandı, seni dışarı çıkardılar."), ENotifySeverity::Info);
	}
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
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DoorFinder(TEXT("/Game/Art/Props/Gameplay/SM_SolitaryDoor.SM_SolitaryDoor"));
	if (DoorFinder.Succeeded())
	{
		DoorMesh->SetStaticMesh(DoorFinder.Object);
	}
	LockCase = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("LockCase"));
	LockCase->SetupAttachment(DoorMesh);
	LockCase->SetRelativeLocation(LockSpot);
	LockCase->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	static ConstructorHelpers::FObjectFinder<UStaticMesh> CaseFinder(TEXT("/Game/Art/Tactile/SM_Lock_Case.SM_Lock_Case"));
	LockCase->SetStaticMesh(CaseFinder.Object);
	// The look trace would pass between the bars
	DoorInteractBox = FDockNpc::CreateInteractBox(this, DoorMesh, LeafMiddle, LeafHalf);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> RailFinder(TEXT("/Game/Art/Props/Gameplay/SM_SolitaryDoorRail.SM_SolitaryDoorRail"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> WheelFinder(TEXT("/Game/Art/Props/Gameplay/SM_SolitaryDoorWheel.SM_SolitaryDoorWheel"));
	RailMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("RailMesh"));
	RailMesh->SetupAttachment(RootComponent);
	RailMesh->SetStaticMesh(RailFinder.Object);
	RailMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	for (int32 i = 0; i < UE_ARRAY_COUNT(WheelSpots); ++i)
	{
		UStaticMeshComponent* Wheel = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel_%d"), i));
		Wheel->SetupAttachment(DoorMesh);
		Wheel->SetRelativeLocation(WheelSpots[i]);
		Wheel->SetStaticMesh(WheelFinder.Object);
		Wheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Wheels.Add(Wheel);
	}
	// The leaf needs a moment to roll shut; nobody slips out meanwhile
	ShutBox = CreateDefaultSubobject<UBoxComponent>(TEXT("ShutBox"));
	ShutBox->SetupAttachment(RootComponent);
	ShutBox->SetBoxExtent(LeafHalf);
	ShutBox->SetCollisionResponseToAllChannels(ECR_Ignore);
	ShutBox->SetCollisionResponseToChannel(ECC_Pawn, ECR_Block);
	ShutBox->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ShutBox->SetGenerateOverlapEvents(false);
	ShutBox->SetCanEverAffectNavigation(false);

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
	if (bDoorSoundLocked != bLocked && (bLocked || !LockView)) // whoever picked it hears it slide once the lock has turned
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
	ShutBox->SetCollisionEnabled(bLocked ? ECollisionEnabled::QueryOnly : ECollisionEnabled::NoCollision);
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
	DOREPLIFETIME_CONDITION(ASolitaryCell, Number, COND_InitialOnly);
	DOREPLIFETIME(ASolitaryCell, bLocked);
	DOREPLIFETIME(ASolitaryCell, bWelcome);
	DOREPLIFETIME(ASolitaryCell, SecondsLeft);
	DOREPLIFETIME(ASolitaryCell, Sitting);
	DOREPLIFETIME(ASolitaryCell, PinClicks);
}

void ASolitaryCell::MoveDoor(float DeltaSeconds)
{
	if (!bDoorPlaced) // as it is when this machine sees it for the first time
	{
		bDoorPlaced = true;
		DoorSlide = bLocked ? 0.f : OpenDoorSlide;
		RailMesh->SetRelativeLocation(FVector(0.f, IsMirrored() ? MirroredRail : 0.f, 0.f));
		ShutBox->SetRelativeLocation(LeafMiddle + FVector(0.f, IsMirrored() ? MirroredLeaf : 0.f, 0.f));
	}
	else
	{
		const float Left = (bLocked ? 0.f : OpenDoorSlide) - DoorSlide;
		if (Left == 0.f)
		{
			DoorSpeed = 0.f;
			return;
		}
		if (!bLocked && LockView)
		{
			return; // whoever picked it sees the lock turn first
		}
		// It is slammed shut and rolls open: it takes a moment to get going, and slows down before the stop
		const float Push = bLocked ? 2200.f : 240.f, Most = bLocked ? 620.f : 165.f;
		DoorSpeed = FMath::Min3(DoorSpeed + Push * DeltaSeconds, Most, FMath::Sqrt(2.f * Push * FMath::Abs(Left)) + 6.f);
		DoorSlide = FMath::FInterpConstantTo(DoorSlide, DoorSlide + Left, DeltaSeconds, DoorSpeed);
	}
	const float Side = IsMirrored() ? 1.f : -1.f;
	DoorMesh->SetRelativeLocation(FVector(0.f, (IsMirrored() ? MirroredLeaf : 0.f) + Side * DoorSlide, 0.f));
	for (UStaticMeshComponent* Wheel : Wheels)
	{
		Wheel->SetRelativeRotation(FRotator(0.f, 0.f, Side * FMath::RadiansToDegrees(DoorSlide / WheelRadius)));
	}
}

void ASolitaryCell::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	MoveDoor(DeltaSeconds);
	UpdateDoorInteraction();
	UpdateDoorSounds();

	if (!HasAuthority() || !bLocked)
	{
		return;
	}

	VisitorTimer -= DeltaSeconds;
	if (VisitorTimer <= 0.f)
	{
		VisitorTimer = 0.5f;
		SendVisitorsOut();
	}

	// Somebody who left by other means (disconnect, admin, fainting) no longer counts
	int32 NumSitting = 0; // still have to sit
	SecondsLeft = 0;
	for (int32 i = Sitting.Num() - 1; i >= 0; --i)
	{
		FRYInmate& Inmate = Sitting[i];
		ACH_Prisoner* Who = Inmate.Who;
		const bool bGone = !IsValid(Who) || FVector::Dist(Who->GetActorLocation(), GetActorTransform().TransformPosition(GetInsideSpot())) > EscapedDistance;
		if (bGone)
		{
			if (IsValid(Who) && Who->GetStashComponent())
			{
				Who->GetStashComponent()->bIsInSolitaryCell = false;
			}
			Sitting.RemoveAt(i);
			continue;
		}
		Inmate.Left -= DeltaSeconds;
		Inmate.Seconds = FMath::Max(0, FMath::CeilToInt(Inmate.Left));
		SecondsLeft = FMath::Max(SecondsLeft, Inmate.Seconds);
		NumSitting += Inmate.Left > 0.f ? 1 : 0;
	}
	if (NumSitting == 0)
	{
		OpenDoor(bWelcome ? TEXT("Gardiyan kapıyı açtı. Haydi işe!") : TEXT("Cezan bitti, kapı açıldı."));
		return;
	}
	// G-153: everybody has his own time: whoever is due goes, the door stays shut for the others
	for (int32 i = Sitting.Num() - 1; i >= 0; --i)
	{
		if (Sitting[i].Left <= 0.f)
		{
			LetOut(i);
		}
	}
}

int32 ASolitaryCell::FindInmate(const ACH_Prisoner* Prisoner) const
{
	return Prisoner ? Sitting.IndexOfByPredicate([Prisoner](const FRYInmate& Inmate) { return Inmate.Who == Prisoner; }) : INDEX_NONE;
}

void ASolitaryCell::EndLockSession(const ACH_Prisoner* Prisoner)
{
	URYTactileComponent* T = IsValid(Prisoner) ? Prisoner->GetTactileComponent() : nullptr;
	if (T && T->GetActiveStation() == this)
	{
		T->ServerEndSession(ERYTactileEndReason::Interrupted);
	}
}

void ASolitaryCell::LetOut(int32 Index)
{
	ACH_Prisoner* Prisoner = Sitting[Index].Who;
	Sitting.RemoveAt(Index);
	EndLockSession(Prisoner);
	if (!IsValid(Prisoner))
	{
		return;
	}
	if (UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent())
	{
		Stash->bIsInSolitaryCell = false;
	}
	const FVector Spot = GetActorTransform().TransformPosition(OutsideFromHinge);
	if (!Prisoner->TeleportTo(Spot, GetActorRotation()))
	{
		Prisoner->TeleportTo(Spot, GetActorRotation(), false, true); // somebody stands there: better close together than shut in
	}
	Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), TEXT("Cezan bitti, dışarıdasın."), ENotifySeverity::Success);
}

void ASolitaryCell::LockUp(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !IsValid(Prisoner) || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	const int32 Confiscated = Stash->ConfiscateContraband();
	RYStats::Add(Prisoner, ERYStat::Caught); // G-173
	bWelcome = false;
	PutInside(Prisoner, SentenceSeconds);

	const FString Time = SayTime(FMath::CeilToInt(SentenceSeconds));
	Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), Confiscated > 0
		? FString::Printf(TEXT("Kendi hücrene kapatıldın (%d numara), %d kaçak eşyana el konuldu. Kilidi kurcala ya da %s bekle."), Number, Confiscated, *Time)
		: FString::Printf(TEXT("Kendi hücrene kapatıldın (%d numara). Kilidi kurcala ya da %s bekle."), Number, *Time), ENotifySeverity::Danger);
}

void ASolitaryCell::WelcomeIn(ACH_Prisoner* Prisoner)
{
	if (!HasAuthority() || !IsValid(Prisoner) || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return;
	}
	bWelcome = true;
	PutInside(Prisoner, WelcomeSeconds);
	Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), TEXT("Burası senin hücren. Yatağın üstünde bir mektup var."), ENotifySeverity::Info);
}

bool ASolitaryCell::KnowsLocks(const ACH_Prisoner* Prisoner)
{
	const APS_Prisoner* PS = Prisoner ? Prisoner->GetPlayerState<APS_Prisoner>() : nullptr;
	return !PS || PS->bKnowsLocks || !ACellLetter::LockWantsSkill();
}

float ASolitaryCell::GetSentence()
{
	return SentenceSeconds;
}

void ASolitaryCell::LockUpAgain(ACH_Prisoner* Prisoner, float Seconds)
{
	if (!HasAuthority() || Seconds <= 0.f || !IsValid(Prisoner) || !Prisoner->GetStashComponent() || Prisoner->GetStashComponent()->bIsInSolitaryCell)
	{
		return;
	}
	PutInside(Prisoner, Seconds);
	Tell(Cast<APC_PrisonerController>(Prisoner->GetController()), FString::Printf(TEXT("Cezan kaldığı yerden sürüyor: %s."), *SayTime(FMath::CeilToInt(Seconds))), ENotifySeverity::Danger);
}

float ASolitaryCell::GetTimeLeft(const ACH_Prisoner* Prisoner) const
{
	const int32 Index = FindInmate(Prisoner);
	return bLocked && Index != INDEX_NONE ? FMath::Max(0.f, Sitting[Index].Left) : 0.f;
}

void ASolitaryCell::PutInside(ACH_Prisoner* Prisoner, float Seconds)
{
	Prisoner->GetStashComponent()->bIsInSolitaryCell = true;
	const FVector Spot = GetActorTransform().TransformPosition(GetInsideSpot());
	Prisoner->TeleportTo(Spot, GetActorRotation(), false, true);
	const int32 Old = FindInmate(Prisoner);
	FRYInmate& Inmate = Old == INDEX_NONE ? Sitting.AddDefaulted_GetRef() : Sitting[Old];
	Inmate.Who = Prisoner;
	Inmate.Left = Seconds;
	Inmate.Seconds = FMath::CeilToInt(Seconds);
	SecondsLeft = FMath::Max(SecondsLeft, Inmate.Seconds);
	bLocked = true;
	VisitorTimer = 0.f;
}

void ASolitaryCell::OpenDoor(const FString& MessageToInmates, ENotifySeverity Severity, const APC_PrisonerController* Opener)
{
	bLocked = false;
	bWelcome = false;
	SecondsLeft = 0;
	UpdateDoorInteraction();
	// G-04: in the same frame: no more lock input once the door is open
	const TArray<FRYInmate> Free = MoveTemp(Sitting);
	Sitting.Reset();
	for (const FRYInmate& Inmate : Free)
	{
		if (IsValid(Inmate.Who) && (!Opener || Inmate.Who->GetController() != Opener))
		{
			EndLockSession(Inmate.Who);
		}
	}
	for (const FRYInmate& Inmate : Free)
	{
		if (!IsValid(Inmate.Who))
		{
			continue;
		}
		if (UCOMP_PrisonerStash* Stash = Inmate.Who->GetStashComponent())
		{
			Stash->bIsInSolitaryCell = false;
		}
		if (!Opener || Inmate.Who->GetController() != Opener) // he knows more than that already
		{
			Tell(Cast<APC_PrisonerController>(Inmate.Who->GetController()), MessageToInmates, Severity);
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
	const int32 Index = FindInmate(Prisoner);
	return Index != INDEX_NONE && Sitting[Index].Seconds > 0 && Super::CanPlay(Player);
}

void ASolitaryCell::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	// G-04: an open door, or somebody outside the cell: nothing happens, no message
	if (!HasAuthority() || !bLocked || !Prisoner || FindInmate(Prisoner) == INDEX_NONE)
	{
		return;
	}
	if (!CanPlay(Player))
	{
		Tell(Player, TEXT("Şu an kilide uzanamıyorsun."), ENotifySeverity::Warning);
		return;
	}

	if (!KnowsLocks(Prisoner))
	{
		Tell(Player, TEXT("Kilit nasıl açılır bilmiyorsun. Önce yatağın üstündeki mektubu oku."), ENotifySeverity::Warning);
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
	const APlayerController* Local = GetWorld() ? GetWorld()->GetFirstPlayerController() : nullptr;
	const int32 Index = FindInmate(Local ? Cast<ACH_Prisoner>(Local->GetPawn()) : nullptr);
	if (bLocked && Index != INDEX_NONE && ACellLetter::LockWantsSkill() && !KnowsLocks(Sitting[Index].Who))
	{
		return INVTEXT("[E] Kilit");
	}
	return bLocked && Index != INDEX_NONE && Sitting[Index].Seconds > 0 && IsLocalPlayerInside()
		? FText::FromString(FString::Printf(TEXT("[E] Hücre Kilidini Kurcala (%s)"), *SayTime(Sitting[Index].Seconds)))
		: FText::GetEmpty();
}

void ASolitaryCell::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (IsValid(LockView))
	{
		LockView->Destroy();
	}
	LockView = nullptr;
	Super::EndPlay(EndPlayReason);
}

// ---------------------------------------------------------------------------------------------------------------
// G-22 / G-120: picking the lock. The player's side: the lock cut open, the hand, the thin line of controls
// ---------------------------------------------------------------------------------------------------------------

TSharedPtr<FRYTaskLogic> ASolitaryCell::MakeHandGame() const
{
	return MakeShared<RYLockPick::FLogic>();
}

float ASolitaryCell::HandGameEnding(int32 Outcome) const
{
	return Outcome == 1 ? ASolitaryLockView::OpenSeconds : ASolitaryLockView::BrokenSeconds;
}

void ASolitaryCell::TactileLocalBegin(ACH_Prisoner* Prisoner)
{
	if (IsValid(LockView) || !GetWorld())
	{
		return;
	}
	FActorSpawnParameters Params;
	Params.Owner = this;
	Params.ObjectFlags |= RF_Transient;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	LockView = GetWorld()->SpawnActor<ASolitaryLockView>(ASolitaryLockView::StaticClass(), FTransform(FVector(-LockViewOut, 0.f, 0.f)) * LockCase->GetComponentTransform(), Params);
	LockCase->SetVisibility(!LockView);
}

void ASolitaryCell::TactileLocalEnd(ACH_Prisoner* Prisoner)
{
	if (IsValid(LockView))
	{
		LockView->Destroy();
	}
	LockView = nullptr;
	LockCase->SetVisibility(true);
}

void ASolitaryCell::HandGameEvent(ACH_Prisoner* Prisoner, const FRYTaskEvent& Event, const FRYTaskLogic& Logic)
{
	if (LockView)
	{
		LockView->React(Prisoner, Event, static_cast<const RYLockPick::FLogic&>(Logic));
	}
}

bool ASolitaryCell::TactileLocalLook(ACH_Prisoner* Prisoner, const FVector2D& Move)
{
	if (LockView)
	{
		LockView->MoveHand(static_cast<float>(Move.X));
	}
	return LockView != nullptr;
}

void ASolitaryCell::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	const RYLockPick::FLogic* Lock = Tactile ? static_cast<const RYLockPick::FLogic*>(Tactile->GetLocalTask()) : nullptr;
	if (!Lock || !LockView)
	{
		return;
	}
	int32 Pin = -1, Offset = 0;
	switch (Action)
	{
	case ERYTactileAction::Press:
		LockView->FindPin(*Lock, Pin, Offset);
		Tactile->LocalTaskInput(RYLockPick::InPress, Pin, Offset);
		break;
	case ERYTactileAction::Release:
		Tactile->LocalTaskInput(RYLockPick::InRelease);
		break;
	case ERYTactileAction::AltPress:
		Tactile->LocalTaskInput(RYLockPick::InTension, 1);
		break;
	case ERYTactileAction::AltRelease:
		Tactile->LocalTaskInput(RYLockPick::InTension, 0);
		break;
	default:
		break;
	}
}

void ASolitaryCell::TactileLocalTick(ACH_Prisoner* Prisoner, float DeltaSeconds, const FRYTactileAim& Aim)
{
	URYTactileComponent* Tactile = URYTactileComponent::FindFor(Prisoner);
	if (!Tactile || !LockView)
	{
		return;
	}
	if (const FRYTaskLogic* Lock = Tactile->GetLocalTask())
	{
		LockView->Show(*static_cast<const RYLockPick::FLogic*>(Lock), Tactile->GetLocalTaskEndSeconds(), DeltaSeconds);
	}
	FVector ViewLocation;
	FRotator ViewRotation;
	float ViewFov;
	LockView->GetView(ViewLocation, ViewRotation, ViewFov);
	Tactile->LocalHoldCloseUp(ViewLocation, ViewRotation, ViewFov);
}

bool ASolitaryCell::TactileHudState(const ACH_Prisoner* Local, FRYTactileHudState& Out) const
{
	const URYTactileComponent* Tactile = URYTactileComponent::FindFor(Local);
	const RYLockPick::FLogic* Lock = Tactile ? static_cast<const RYLockPick::FLogic*>(Tactile->GetLocalTask()) : nullptr;
	Out.bThin = true;
	// (the mouse moves the pick: that is seen at once)
	Out.Controls.Emplace(RYMouse::Right(), INVTEXT("Gerilim (basılı tut)"), Lock && !Lock->bTension);
	Out.Controls.Emplace(RYMouse::Left(), INVTEXT("Pimi kaldır (basılı tut)"), Lock && Lock->bTension && !Lock->bHold);
	Out.Controls.Emplace(INVTEXT("E"), INVTEXT("Bırak"));
	if (!Lock)
	{
		return true;
	}
	const bool bNear = Lock->Active >= 0 && Lock->IsNear(Lock->Active);
	Out.StatusTone = bNear ? ERYTactileHudTone::Good : (Lock->bLock || Lock->Outcome == 2 ? ERYTactileHudTone::Bad : ERYTactileHudTone::Neutral);
	Out.TallyDone = Lock->NumSet();
	Out.TallyOf = RYLockPick::NumPins;
	const int32 Index = FindInmate(Local);
	Out.Status = FText::FromString(Lock->Outcome == 2 ? FString(TEXT("Maymuncuk kırıldı!"))
		: bNear ? FString(TEXT("Titriyor, şimdi bırak!"))
		: Lock->bLock ? FString::Printf(TEXT("Zorladın! %d/%d"), Lock->Miss, RYLockPick::MaxMiss)
		: FString::Printf(TEXT("%s: %s"), bWelcome ? TEXT("Kapı açılır") : TEXT("Cezan"), *SayTime(Index != INDEX_NONE ? Sitting[Index].Seconds : 0)));
	return true;
}

// ---------------------------------------------------------------------------------------------------------------
// The server's side
// ---------------------------------------------------------------------------------------------------------------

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
			Tell(PC, TEXT("Zorladın! Maymuncuk eğildi, son oturan pim düşüyor."), ENotifySeverity::Warning);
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
		Tell(PC, TEXT("Maymuncuk kırıldı, pimler düştü. Baştan dene."), ENotifySeverity::Warning);
		return;
	}
	// No check for a too fast unlock: the rules run on the server's clock, and five pins take a second to lift at the very least
	Tell(PC, TEXT("Kilit açıldı! Gardiyana görünmeden çık."), ENotifySeverity::Success);
	OpenDoor(TEXT("Kilit açıldı, sessizce çık."), ENotifySeverity::Success, PC);
}

void ASolitaryCell::OnRep_PickBreaks()
{
	if (HearsLock() && URYTactileFX::ShowsCosmetics(this))
	{
		URYTactileFX::Sound(this, nullptr, ERYProcSfx::Crack, GetActorLocation(), 0.6f, 2.f);
		++PickBreakSoundsPlayed;
	}
}
