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
#include "Materials/MaterialInstanceDynamic.h"
#include "Tactile/RYTactileComponent.h"
#include "Tactile/RYTactileFX.h"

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
	DOREPLIFETIME(AArmWrestleTable, BraceMask);
	DOREPLIFETIME(AArmWrestleTable, bSurge);
	DOREPLIFETIME(AArmWrestleTable, Counters);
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
	// G-15: the hands meet on the table in first person; the old screen only without a tactile component
	if (URYTactileComponent* Tactile = URYTactileComponent::FindFor(Player))
	{
		Tactile->ServerBeginSession(this);
	}
	else
	{
		Player->Client_OpenMiniGame(this);
	}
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
	BraceMask = 0;
	bSurge = false;
	SurgeEndTime = -10.0;
	bBracedThroughSurge[0] = bBracedThroughSurge[1] = false;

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
	UpdateArmVisuals(DeltaSeconds);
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
	// G-15: who braces (RMB held on their own tactile session)
	uint8 NewBrace = 0;
	for (int32 i = 0; i < 2; ++i)
	{
		const ACH_Prisoner* C = Contestants.IsValidIndex(i) ? Contestants[i].Get() : nullptr;
		const URYTactileComponent* T = C ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this && T->IsAltHeld())
		{
			NewBrace |= 1 << i;
		}
	}
	BraceMask = NewBrace;

	float Push[2] = { 0.f, 0.f };
	for (int32 i = 0; i < 2; ++i)
	{
		float Presses = FMath::Min(PendingPresses[i], MaxPressesPerSecond * DeltaSeconds);
		PendingPresses[i] -= Presses;
		if (BraceMask & (1 << i))
		{
			// both hands set: no push, and holding on costs grip
			Presses = 0.f;
			Grip[i] -= BraceGripPerSecond * DeltaSeconds;
		}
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
		// G-15: a fresh wave is a surge; whoever braced through it may counter right after
		const bool bNowSurge = KemalRate > 5.f;
		if (bNowSurge && (BraceMask & 1))
		{
			bBracedThroughSurge[0] = true;
		}
		if (bSurge && !bNowSurge)
		{
			SurgeEndTime = GetWorld()->GetTimeSeconds();
		}
		else if (bNowSurge && !bSurge)
		{
			bBracedThroughSurge[0] = false;
		}
		bSurge = bNowSurge;
	}

	const float Against0 = (BraceMask & 1) ? BraceFactor : 1.f;
	const float Against1 = (BraceMask & 2) ? BraceFactor : 1.f;
	Balance = FMath::Clamp(Balance + (Push[0] * Against1 - Push[1] * Against0) * PushPerPress, -1.f, 1.f);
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
	EndTactileSessions();
	State = EArmWrestleState::Idle;
	SecondsLeft = 0.f;
	Balance = 0.f;
	BraceMask = 0;
	bSurge = false;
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

// ---------------------------------------------------------------------------------------------------------------
// G-15: the arms on the table
// ---------------------------------------------------------------------------------------------------------------

bool AArmWrestleTable::IsBracing(const ACH_Prisoner* Prisoner) const
{
	const int32 Idx = IndexOf(Prisoner);
	return Idx != INDEX_NONE && (BraceMask & (1 << Idx)) != 0;
}

FText AArmWrestleTable::TactileHint() const
{
	return FText::FromString(TEXT("[Sol Tik] duzenli bas: it  |  [Sag Tik] basili: diren (Kemal yuklenince)  |  [E] Kalk"));
}

void AArmWrestleTable::TactileServerInput(APC_PrisonerController* PC, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (!HasAuthority() || Action != ERYTactileAction::Press)
	{
		return;
	}
	const int32 Idx = IndexOf(GetPrisoner(PC));
	if (Idx == INDEX_NONE || State != EArmWrestleState::Fight)
	{
		return; // waiting for the other hand: presses do nothing yet
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Idx == 0 && bBracedThroughSurge[0] && Now - SurgeEndTime <= CounterWindowSeconds && !(BraceMask & 1))
	{
		// held on through his wave and struck as it ended
		bBracedThroughSurge[0] = false;
		PendingPresses[0] = FMath::Min(PendingPresses[0] + CounterPresses, MaxPressesPerSecond);
		++Counters;
		OnRep_Counters();
		Tell(PC, TEXT("KARSI HAMLE! Kemal'in yuklenmesini karsilayip bastirdin."), ENotifySeverity::Success);
		return;
	}
	HandleInput(PC, 1);
}

void AArmWrestleTable::TactileServerEnded(APC_PrisonerController* PC, ERYTactileEndReason Reason)
{
	if (Reason == ERYTactileEndReason::Finished)
	{
		return;
	}
	// got up ([E] / Esc), walked off or was tased: the same as the old screen's "get up"
	if (IndexOf(GetPrisoner(PC)) != INDEX_NONE)
	{
		HandleInput(PC, -1);
	}
}

void AArmWrestleTable::EndTactileSessions()
{
	for (ACH_Prisoner* C : Contestants)
	{
		URYTactileComponent* T = IsValid(C) ? C->GetTactileComponent() : nullptr;
		if (T && T->GetActiveStation() == this)
		{
			T->ServerEndSession(ERYTactileEndReason::Finished);
		}
	}
}

void AArmWrestleTable::TactileLocalInput(ACH_Prisoner* Prisoner, ERYTactileAction Action, const FRYTactileAim& Aim)
{
	if (Action == ERYTactileAction::Press && Prisoner)
	{
		URYTactileFX::Kick(Prisoner, 0.05f);
	}
}

void AArmWrestleTable::OnRep_Counters()
{
	if (Counters != SeenCounters)
	{
		++LocalCountersSeen;
		if (URYTactileFX::ShowsCosmetics(this))
		{
			const FVector At = GetActorTransform().TransformPosition(TableTopLocal() + FVector(0.f, 0.f, ForearmLength));
			URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Dust(FLinearColor(0.7f, 0.6f, 0.45f), 10));
			URYTactileFX::Sound(this, SlamSound, ERYProcSfx::Thud, At, 0.8f, 1.2f);
		}
	}
	SeenCounters = Counters;
}

FVector AArmWrestleTable::TableTopLocal() const
{
	float Top = 78.f;
	if (TableMesh && TableMesh->GetStaticMesh())
	{
		const FBox B = TableMesh->GetStaticMesh()->GetBoundingBox();
		Top = (B.Max.Z * TableMesh->GetRelativeScale3D().Z) + TableMesh->GetRelativeLocation().Z;
	}
	return FVector(0.f, 0.f, Top);
}

void AArmWrestleTable::UpdateArmVisuals(float DeltaSeconds)
{
	if (!URYTactileFX::ShowsCosmetics(this))
	{
		return;
	}
	const bool bShow = State == EArmWrestleState::Fight || State == EArmWrestleState::Waiting;
	if (ArmParts.Num() == 0)
	{
		if (!bShow)
		{
			return;
		}
		UStaticMesh* Cube = ForearmMesh ? ForearmMesh.Get() : LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		UStaticMesh* Ball = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Sphere.Sphere"));
		// 0, 1 forearms (contestant 0 from -X, 1 from +X); 2 the clasped fists; 3, 4 sleeves at the elbows
		const FLinearColor Skin(0.86f, 0.62f, 0.46f);
		const FLinearColor Sleeve(0.95f, 0.45f, 0.10f);
		for (int32 i = 0; i < 5; ++i)
		{
			UStaticMeshComponent* M = NewObject<UStaticMeshComponent>(this, *FString::Printf(TEXT("ArmPart%d"), i));
			M->SetStaticMesh(i == 2 ? Ball : Cube);
			M->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			M->SetupAttachment(RootComponent);
			M->RegisterComponent();
			ArmMids.Add(URYTactileFX::Paint(M, i >= 3 ? Sleeve : Skin, 0.35f)); // readable in the night yard too
			ArmParts.Add(M);
		}
	}
	for (UStaticMeshComponent* M : ArmParts)
	{
		M->SetVisibility(bShow);
	}

	// slam when a fight ends with a pinned hand
	if (PrevVisState == EArmWrestleState::Fight && State != EArmWrestleState::Fight && FMath::Abs(PrevVisBalance) > 0.6f)
	{
		const FVector At = GetActorTransform().TransformPosition(TableTopLocal());
		URYTactileFX::Sound(this, SlamSound, ERYProcSfx::Thud, At, 0.9f, 0.9f);
		URYTactileFX::Burst(this, At, FVector::UpVector, FRYBurstParams::Dust(FLinearColor(0.6f, 0.5f, 0.4f), 8));
	}
	PrevVisState = State;
	if (!bShow)
	{
		LocalArmTilt = 0.f;
		PrevVisBalance = 0.f;
		return;
	}

	// the clasped hands lean over with the balance (smoothed: Balance replicates in steps)
	const float TargetTilt = Balance * 78.f;
	LocalArmTilt = FMath::FInterpTo(LocalArmTilt, TargetTilt, DeltaSeconds, 12.f);
	const float Strain = State == EArmWrestleState::Fight ? FMath::Clamp(FMath::Abs(Balance - PrevVisBalance) / FMath::Max(DeltaSeconds, 0.001f), 0.f, 2.f) : 0.f;
	PrevVisBalance = Balance;
	const float Now = GetWorld()->GetTimeSeconds();
	const float Shake = (State == EArmWrestleState::Fight ? 0.25f : 0.f) + (bSurge ? 0.55f : 0.f) + Strain * 0.3f;
	const FVector Jit(0.f, FMath::Sin(Now * 41.f) * Shake, FMath::Sin(Now * 33.f + 0.7f) * Shake * 0.5f);

	const FVector Top = TableTopLocal() + FVector(0.f, 0.f, 4.f);
	const float Rad = FMath::DegreesToRadians(LocalArmTilt);
	const FVector Hand = Top + FVector(0.f, FMath::Sin(Rad) * ForearmLength, FMath::Cos(Rad) * ForearmLength) + Jit;
	const float ElbowX = ForearmLength * 0.55f;
	const FVector Elbow[2] = { Top + FVector(-ElbowX, 0.f, 0.f), Top + FVector(ElbowX, 0.f, 0.f) };
	for (int32 i = 0; i < 2; ++i)
	{
		const FVector Dir = Hand - Elbow[i];
		const float Len = Dir.Size();
		UStaticMeshComponent* Arm = ArmParts[i];
		Arm->SetRelativeLocation((Hand + Elbow[i]) * 0.5f);
		Arm->SetRelativeRotation(FRotationMatrix::MakeFromXZ(Dir / FMath::Max(Len, 1.f), FVector::RightVector ^ Dir).Rotator());
		Arm->SetRelativeScale3D(FVector(Len, 8.f, 8.5f) / 100.f);
		ArmParts[3 + i]->SetRelativeLocation(Elbow[i] - Dir.GetSafeNormal() * 6.f);
		ArmParts[3 + i]->SetRelativeRotation(Arm->GetRelativeRotation());
		ArmParts[3 + i]->SetRelativeScale3D(FVector(14.f, 11.f, 11.f) / 100.f);
		// bracing arm tenses (redder), a cramped arm goes pale
		if (ArmMids.IsValidIndex(i) && ArmMids[i])
		{
			const bool bBrace = (BraceMask & (1 << i)) != 0;
			const bool bCramp = CrampLeft[i] > 0.f;
			const bool bKemalSurge = i == 1 && bSurge && Contestants.Num() < 2;
			const FLinearColor Col = bCramp ? FLinearColor(0.80f, 0.74f, 0.70f)
				: (bBrace || bKemalSurge) ? FLinearColor(0.92f, 0.42f, 0.32f) : FLinearColor(0.86f, 0.62f, 0.46f);
			ArmMids[i]->SetVectorParameterValue(TEXT("Color"), Col);
		}
	}
	ArmParts[2]->SetRelativeLocation(Hand);
	ArmParts[2]->SetRelativeScale3D(FVector(13.f, 11.f, 12.f) / 100.f);

	StrainTimer -= DeltaSeconds;
	if (State == EArmWrestleState::Fight && StrainTimer <= 0.f)
	{
		StrainTimer = FMath::FRandRange(0.55f, 0.85f);
		URYTactileFX::Sound(this, StrainSound, ERYProcSfx::Strain, GetActorTransform().TransformPosition(Hand), 0.25f + 0.3f * FMath::Abs(Balance), FMath::FRandRange(0.85f, 1.05f));
	}
}
