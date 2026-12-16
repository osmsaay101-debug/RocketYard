#include "Activities/ArmWrestleTable.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/DockNpc.h"
#include "Animation/AnimSequence.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Core/PC_PrisonerController.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/StaticMesh.h"
#include "Net/UnrealNetwork.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	constexpr float WaitSeconds = 6.f;
	constexpr float FightSeconds = 15.f;
	constexpr float MaxPressesPerSecond = 11.f;  // Faster than this is a macro (F5-09: and the grip gives out long before)
	constexpr float PushPerPress = 0.055f;
}

AArmWrestleTable::AArmWrestleTable()
{
	PrimaryActorTick.bCanEverTick = true;

	RootComponent = CreateDefaultSubobject<USceneComponent>(TEXT("Root"));
	TableMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("TableMesh"));
	TableMesh->SetupAttachment(RootComponent);
	TableMesh->SetCollisionProfileName(TEXT("BlockAll"));
	static ConstructorHelpers::FObjectFinder<UStaticMesh> TableFinder(TEXT("/Game/Art/Props/Gameplay/SM_ArmWrestleTable.SM_ArmWrestleTable"));
	if (TableFinder.Succeeded())
	{
		TableMesh->SetStaticMesh(TableFinder.Object);
	}

	// Iri Kemal stands behind the far stool
	KemalMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("KemalMesh"));
	KemalMesh->SetupAttachment(RootComponent);
	KemalMesh->SetRelativeLocation(FVector(138.f, 0.f, 0.f));
	KemalMesh->SetRelativeRotation(FRotator(0.f, 90.f, 0.f));
	KemalMesh->SetRelativeScale3D(FVector(1.16f));
	KemalMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> MeshFinder(TEXT("/Game/Art/Characters/Rigged/SK_Prisoner_V3_Clean.SK_Prisoner_V3_Clean"));
	if (MeshFinder.Succeeded())
	{
		KemalMesh->SetSkeletalMesh(MeshFinder.Object);
	}
	static ConstructorHelpers::FObjectFinder<UMaterialInterface> MatFinder(TEXT("/Game/Art/Characters/Rigged/M_SK_Prisoner_V3.M_SK_Prisoner_V3"));
	if (MatFinder.Succeeded())
	{
		KemalMesh->SetMaterial(0, MatFinder.Object);
	}
	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleFinder(TEXT("/Game/Art/Characters/Rigged/Anim_Prisoner_V3_Idle.Anim_Prisoner_V3_Idle"));
	if (IdleFinder.Succeeded())
	{
		KemalMesh->SetAnimationMode(EAnimationMode::AnimationSingleNode);
		KemalMesh->AnimationData.AnimToPlay = IdleFinder.Object;
		KemalMesh->AnimationData.bSavedLooping = true;
		KemalMesh->AnimationData.bSavedPlaying = true;
	}

	InteractBox = FDockNpc::CreateInteractBox(this, RootComponent, FVector(10.f, 0.f, 80.f), FVector(150.f, 52.f, 85.f));
}

void AArmWrestleTable::BeginPlay()
{
	Super::BeginPlay();
	FDockNpc::PlayIdle(KemalMesh);
}

void AArmWrestleTable::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);

	DOREPLIFETIME(AArmWrestleTable, State);
	DOREPLIFETIME(AArmWrestleTable, SecondsLeft);
	DOREPLIFETIME(AArmWrestleTable, Balance);
	DOREPLIFETIME(AArmWrestleTable, Contestants);
	DOREPLIFETIME(AArmWrestleTable, Grip);
	DOREPLIFETIME(AArmWrestleTable, CrampLeft);
}

float AArmWrestleTable::GetBalanceFor(const ACH_Prisoner* Prisoner) const
{
	return Contestants.IsValidIndex(1) && Contestants[1] == Prisoner ? -Balance : Balance;
}

int32 AArmWrestleTable::IndexOf(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = Contestants.IndexOfByKey(Prisoner);
	return Idx >= 0 && Idx < 2 ? Idx : INDEX_NONE;
}

float AArmWrestleTable::GetGripFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx == INDEX_NONE ? 1.f : Grip[Idx];
}

bool AArmWrestleTable::IsCrampedFor(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && CrampLeft[Idx] > 0.f;
}

void AArmWrestleTable::Interact_Implementation(AController* Interactor)
{
	APC_PrisonerController* Player = Cast<APC_PrisonerController>(Interactor);
	ACH_Prisoner* Prisoner = GetPrisoner(Player);
	if (!HasAuthority())
	{
		return;
	}
	if (!CanPlay(Player))
	{
		if (Player)
		{
			Tell(Player, TEXT("Bilek guresi masasina yaklasmalisin veya sok halindesin."));
		}
		return;
	}
	if (Contestants.Contains(Prisoner))
	{
		Tell(Player, TEXT("Zaten bilek guresi masasindasin."));
		return;
	}
	if (State == EArmWrestleState::Fight)
	{
		Tell(Player, TEXT("Masada mac var, bitmesini bekle."));
		return;
	}
	if (!Prisoner->GetStashComponent()->SpendPersonalCoins(Stake))
	{
		Tell(Player, FString::Printf(TEXT("Bilek guresi bahsi $%d. Cebinde yok."), Stake));
		return;
	}

	Contestants.Add(Prisoner);
	Player->Client_OpenMiniGame(this);
	if (Contestants.Num() >= 2)
	{
		StartFight();
	}
	else
	{
		State = EArmWrestleState::Waiting;
		SecondsLeft = WaitSeconds;
	}
}

void AArmWrestleTable::StartFight()
{
	State = EArmWrestleState::Fight;
	SecondsLeft = FightSeconds;
	Balance = 0.f;
	PendingPresses[0] = PendingPresses[1] = 0.f;
	Grip[0] = Grip[1] = 1.f;
	CrampLeft[0] = CrampLeft[1] = 0.f;
	KemalRate = FMath::FRandRange(5.f, 6.f);
	KemalMoodTimer = 2.f;

	// The yard guard cannot resist watching
	if (AAI_GuardPatrol* Guard = AAI_GuardPatrol::FindNearest(GetWorld(), GetActorLocation(), 2500.f))
	{
		Guard->DirectToLocation(GetActorLocation() - GetActorRightVector() * 260.f, FightSeconds, GetActorLocation(), EGuardAct::Watch);
	}
}

void AArmWrestleTable::HandleInput(APC_PrisonerController* Player, int32 Value)
{
	const int32 Idx = Contestants.IndexOfByKey(GetPrisoner(Player));
	if (Idx == INDEX_NONE)
	{
		return;
	}

	if (State == EArmWrestleState::Fight)
	{
		if (Value < 0)
		{
			Finish(1 - Idx); // Got up from the table: the stake stays there
		}
		else
		{
			PendingPresses[Idx] = FMath::Min(PendingPresses[Idx] + Value, MaxPressesPerSecond);
		}
	}
	else if (Value < 0)
	{
		if (IsValid(Contestants[Idx]) && Contestants[Idx]->GetStashComponent())
		{
			Contestants[Idx]->GetStashComponent()->AddPersonalCoins(Stake);
		}
		Tell(Player, FString::Printf(TEXT("Bilek guresinden kalktin, $%d bahsin iade edildi."), Stake));
		ClearTable();
	}
}

bool AArmWrestleTable::IsStillSitting(int32 Idx) const
{
	const ACH_Prisoner* Prisoner = Contestants.IsValidIndex(Idx) ? Contestants[Idx].Get() : nullptr;
	return IsValid(Prisoner) && CanPlay(Cast<APC_PrisonerController>(Prisoner->GetController()));
}

void AArmWrestleTable::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority() || State == EArmWrestleState::Idle)
	{
		return;
	}

	SecondsLeft = FMath::Max(0.f, SecondsLeft - DeltaSeconds);

	if (State == EArmWrestleState::Waiting)
	{
		if (!IsStillSitting(0))
		{
			if (Contestants.IsValidIndex(0) && IsValid(Contestants[0]))
			{
				ACH_Prisoner* WaitingPrisoner = Contestants[0].Get();
				if (UCOMP_PrisonerStash* Stash = WaitingPrisoner->GetStashComponent())
				{
					Stash->AddPersonalCoins(Stake);
				}
				if (APC_PrisonerController* WaitingPlayer = Cast<APC_PrisonerController>(WaitingPrisoner->GetController()))
				{
					const FString RefundMsg = WaitingPrisoner->IsTased()
						? FString::Printf(TEXT("Soklandigin icin mac iptal oldu, $%d bahsin iade edildi."), Stake)
						: FString::Printf(TEXT("Masadan uzaklastigin icin mac iptal oldu, $%d bahsin iade edildi."), Stake);
					WaitingPlayer->Client_MiniGameFeedback(RefundMsg, true, true);
				}
			}
			ClearTable();
		}
		else if (SecondsLeft <= 0.f)
		{
			StartFight();
		}
		return;
	}

	const bool bVersusKemal = Contestants.Num() < 2;
	if (!IsStillSitting(0))
	{
		Finish(1);
		return;
	}
	if (!bVersusKemal && !IsStillSitting(1))
	{
		Finish(0);
		return;
	}

	// F5-09: every press spends grip and a tired arm pushes weaker. Run the grip out and the arm cramps and slips
	// back, so hammering the key (or a macro at 20/s) loses to a steady, human pace of about 6-8 presses a second.
	float Push[2] = { 0.f, 0.f };
	for (int32 i = 0; i < 2; ++i)
	{
		float Presses = FMath::Min(PendingPresses[i], MaxPressesPerSecond * DeltaSeconds);
		PendingPresses[i] -= Presses;
		if (CrampLeft[i] > 0.f)
		{
			CrampLeft[i] = FMath::Max(0.f, CrampLeft[i] - DeltaSeconds);
			Presses = 0.f;
			PendingPresses[i] = 0.f;
		}
		Grip[i] = FMath::Min(1.f, Grip[i] + GripRecoverPerSecond * DeltaSeconds);
		Push[i] = Presses * (MinGripStrength + (1.f - MinGripStrength) * Grip[i]);
		Grip[i] -= Presses * GripCostPerPress;
		if (Grip[i] <= 0.f)
		{
			Grip[i] = 0.f;
			CrampLeft[i] = CrampSeconds;
			Balance += i == 0 ? -CrampSlip : CrampSlip;
			if (Contestants.IsValidIndex(i) && IsValid(Contestants[i]))
			{
				if (APC_PrisonerController* Cramped = Cast<APC_PrisonerController>(Contestants[i]->GetController()))
				{
					Tell(Cramped, TEXT("KOLUN KRAMP GIRDI! Cok hizli bastin, kolun kaydi. Duzenli bas."));
				}
			}
		}
	}
	if (bVersusKemal)
	{
		// He pushes in waves: hold on while he is fresh, strike when he tires
		KemalMoodTimer -= DeltaSeconds;
		if (KemalMoodTimer <= 0.f)
		{
			KemalMoodTimer = FMath::FRandRange(1.2f, 2.2f);
			KemalRate = KemalRate > 5.f ? FMath::FRandRange(2.6f, 4.2f) : FMath::FRandRange(5.4f, 7.2f);
		}
		Push[1] = KemalRate * KemalStrength * DeltaSeconds;
	}

	Balance = FMath::Clamp(Balance + (Push[0] - Push[1]) * PushPerPress, -1.f, 1.f);
	if (FMath::Abs(Balance) >= 1.f || SecondsLeft <= 0.f)
	{
		Finish(Balance > 0.f ? 0 : 1);
	}
}

void AArmWrestleTable::Finish(int32 WinnerIdx)
{
	const FString WinnerName = Contestants.Num() < 2 ? TEXT("Iri Kemal") : TEXT("Rakibin");
	for (int32 i = 0; i < Contestants.Num(); ++i)
	{
		ACH_Prisoner* Prisoner = Contestants[i];
		if (!IsValid(Prisoner))
		{
			continue;
		}
		const bool bWon = i == WinnerIdx;
		if (bWon)
		{
			Prisoner->GetStashComponent()->AddPersonalCoins(Stake * 2);
		}
		if (APC_PrisonerController* Player = Cast<APC_PrisonerController>(Prisoner->GetController()))
		{
			Player->Client_MiniGameFeedback(bWon
				? FString::Printf(TEXT("BILEGI BUKTUN! +$%d"), Stake * 2)
				: FString::Printf(TEXT("%s kazandi. -$%d"), *WinnerName, Stake), bWon, true);
		}
	}
	ClearTable();
}

void AArmWrestleTable::ClearTable()
{
	State = EArmWrestleState::Idle;
	SecondsLeft = 0.f;
	Balance = 0.f;
	Contestants.Reset();
}

FText AArmWrestleTable::GetInteractPrompt_Implementation() const
{
	switch (State)
	{
	case EArmWrestleState::Waiting:
		return FText::FromString(FString::Printf(TEXT("[E] Bilek Guresine Katil ($%d)"), Stake));
	case EArmWrestleState::Fight:
		return FText::FromString(TEXT("Bilek Guresi Suruyor"));
	default:
		return FText::FromString(FString::Printf(TEXT("[E] Bilek Guresi ($%d)"), Stake));
	}
}
