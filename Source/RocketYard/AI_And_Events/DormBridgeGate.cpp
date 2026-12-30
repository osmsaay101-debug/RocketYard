#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/Curfew.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
#include "Player/CH_Prisoner.h"
#include "Kismet/GameplayStatics.h"
#include "Net/UnrealNetwork.h"
#include "Sound/SoundBase.h"
#include "UObject/ConstructorHelpers.h"

ADormBridgeGate::ADormBridgeGate()
{
	bReplicates = true;
	bAlwaysRelevant = true;
	PrimaryActorTick.bCanEverTick = true;

	GateFrameMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("GateFrameMesh"));
	GateFrameMesh->SetCollisionProfileName(TEXT("BlockAll"));
	RootComponent = GateFrameMesh;

	DoorLeftMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorLeftMesh"));
	DoorLeftMesh->SetupAttachment(GateFrameMesh);
	DoorLeftMesh->SetRelativeLocation(FVector(0.f, -262.f, 0.f));
	DoorLeftMesh->SetCollisionProfileName(TEXT("BlockAll"));

	DoorRightMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DoorRightMesh"));
	DoorRightMesh->SetupAttachment(GateFrameMesh);
	DoorRightMesh->SetRelativeLocation(FVector(0.f, 262.f, 0.f));
	DoorRightMesh->SetCollisionProfileName(TEXT("BlockAll"));

	ChainsMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ChainsMesh"));
	ChainsMesh->SetupAttachment(GateFrameMesh);
	ChainsMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	ChainsMesh->SetVisibility(false);

	GateBlocker = CreateDefaultSubobject<UBoxComponent>(TEXT("GateBlocker"));
	GateBlocker->SetupAttachment(GateFrameMesh);
	GateBlocker->SetRelativeLocation(FVector(0.f, 0.f, 165.f));
	GateBlocker->SetBoxExtent(FVector(36.f, 275.f, 165.f));
	GateBlocker->SetCollisionProfileName(TEXT("BlockAll"));
	GateBlocker->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> FrameFinder(TEXT("/Game/Art/Security/SM_DormBridgeGate_Frame.SM_DormBridgeGate_Frame"));
	if (FrameFinder.Succeeded()) { GateFrameMesh->SetStaticMesh(FrameFinder.Object); }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> DoorLFinder(TEXT("/Game/Art/Security/SM_DormBridgeGate_DoorL.SM_DormBridgeGate_DoorL"));
	if (DoorLFinder.Succeeded()) { DoorLeftMesh->SetStaticMesh(DoorLFinder.Object); }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> DoorRFinder(TEXT("/Game/Art/Security/SM_DormBridgeGate_DoorR.SM_DormBridgeGate_DoorR"));
	if (DoorRFinder.Succeeded()) { DoorRightMesh->SetStaticMesh(DoorRFinder.Object); }

	static ConstructorHelpers::FObjectFinder<UStaticMesh> ChainsFinder(TEXT("/Game/Art/Security/SM_DormBridgeGate_Chains.SM_DormBridgeGate_Chains"));
	if (ChainsFinder.Succeeded()) { ChainsMesh->SetStaticMesh(ChainsFinder.Object); }

	static ConstructorHelpers::FObjectFinder<USoundBase> ClangFinder(TEXT("/Game/Audio/Environment/SC_Mine_PickHit.SC_Mine_PickHit"));
	if (ClangFinder.Succeeded()) { GateClangSound = ClangFinder.Object; }
}

void ADormBridgeGate::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormBridgeGate, bIsLocked);
	DOREPLIFETIME(ADormBridgeGate, Passing);
}

ADormBridgeGate* ADormBridgeGate::Find(const UWorld* World)
{
	TActorIterator<ADormBridgeGate> It(World);
	return It ? *It : nullptr;
}

FVector ADormBridgeGate::GetInward() const
{
	const FVector Forward = GetActorForwardVector();
	return Forward.X < 0.0 ? -Forward : Forward; // the dorm island is the eastern one, +X
}

bool ADormBridgeGate::IsInside(const FVector& Location) const
{
	return FVector::DotProduct(Location - GetActorLocation(), GetInward()) > 0.0;
}

FVector ADormBridgeGate::GetSpot(bool bInside) const
{
	return GetActorLocation() + GetInward() * (bInside ? 190.0 : -190.0) + FVector(0.0, 0.0, 94.0);
}

bool ADormBridgeGate::LetThrough(AAI_GuardPatrol* Who)
{
	if (!HasAuthority() || !Who || !bIsLocked)
	{
		return Who != nullptr;
	}
	if (Passing != Who)
	{
		SetPassing(Who);
		Multicast_PlayGateSound(false);
	}
	return DoorOpenAlpha > 0.8f;
}

void ADormBridgeGate::ShutBehind(const AAI_GuardPatrol* Who)
{
	if (HasAuthority() && Passing && Passing == Who)
	{
		SetPassing(nullptr);
		if (bIsLocked)
		{
			Multicast_PlayGateSound(true);
		}
	}
}

void ADormBridgeGate::SetPassing(AAI_GuardPatrol* Who)
{
	AAI_GuardPatrol* Before = Passing;
	Passing = Who;
	ForceNetUpdate();
	OnRep_Passing(Before);
}

void ADormBridgeGate::OnRep_Passing(AAI_GuardPatrol* Before)
{
	// His capsule does not feel the gate meanwhile, on every machine: it walks there too
	if (Before && Before != Passing)
	{
		Before->MoveIgnoreActorRemove(this);
	}
	if (Passing)
	{
		Passing->MoveIgnoreActorAdd(this);
	}
	ApplyLockCollisionAndChains();
}

void ADormBridgeGate::BeginPlay()
{
	Super::BeginPlay();

	if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		if (HasAuthority())
		{
			GS->OnPhaseChanged.AddDynamic(this, &ADormBridgeGate::HandlePhaseChanged);
			bIsLocked = GS->CurrentPhase == EDayPhase::Night || GS->IsPreGame(); // G-170: nobody works before the clock runs
		}
	}

	DoorOpenAlpha = bIsLocked ? 0.f : 1.f;
	if (DoorLeftMesh)
	{
		DoorLeftMesh->SetRelativeRotation(FRotator(0.f, -DoorOpenAlpha * 92.f, 0.f));
	}
	if (DoorRightMesh)
	{
		DoorRightMesh->SetRelativeRotation(FRotator(0.f, DoorOpenAlpha * 92.f, 0.f));
	}
	ApplyLockCollisionAndChains();
}

void ADormBridgeGate::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	if (HasAuthority())
	{
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->OnPhaseChanged.RemoveDynamic(this, &ADormBridgeGate::HandlePhaseChanged);
		}
	}
	Super::EndPlay(EndPlayReason);
}

void ADormBridgeGate::HandlePhaseChanged(EDayPhase NewPhase)
{
	if (!HasAuthority())
	{
		return;
	}

	const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
	if (GS && GS->IsPreGame())
	{
		// G-170: the map has just started and the players are still getting ready: it was never open, so nobody shuts it
		bIsLocked = true;
		ApplyLockCollisionAndChains();
	}
	else if (NewPhase == EDayPhase::Day)
	{
		bDispatchedEveningGuard = false;
		SetGateLocked(false);
	}
	else if (NewPhase == EDayPhase::EveningBridgeCheck)
	{
		bDispatchedEveningGuard = false;
		ShutBehind(Passing);
	}
	else if (NewPhase == EDayPhase::Night && !URYCurfewSubsystem::IsAnyoneOut(GetWorld()))
	{
		SetGateLocked(true); // G-345: else it stays open until their time is up
	}
}

void ADormBridgeGate::SetGateLocked(bool bNewLocked)
{
	if (!HasAuthority() || bIsLocked == bNewLocked)
	{
		return;
	}

	bIsLocked = bNewLocked;
	ApplyLockCollisionAndChains();
	Multicast_PlayGateSound(bIsLocked);

	if (UWorld* World = GetWorld())
	{
		const FText Msg = bIsLocked
			? FText::FromString(TEXT("Gardiyanlar köprü kapısını kilitleyip zincirledi!"))
			: FText::FromString(TEXT("Sabah oldu! Köprü kapısının zincirleri açıldı."));
		for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
		{
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
			{
				PC->Client_ShowStatusMessage(Msg);
			}
		}
	}
}

void ADormBridgeGate::OnRep_LockState()
{
	ApplyLockCollisionAndChains();
}

void ADormBridgeGate::ApplyLockCollisionAndChains()
{
	if (GateBlocker)
	{
		GateBlocker->SetCollisionEnabled(bIsLocked ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision);
	}
	// The way is shut at once; the leaves themselves only stop people once they hang still (G-127)
	const ECollisionEnabled::Type DoorCol = bIsLocked && !Passing && DoorOpenAlpha < 0.02f ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
	if (DoorLeftMesh)
	{
		DoorLeftMesh->SetCollisionEnabled(DoorCol);
	}
	if (DoorRightMesh)
	{
		DoorRightMesh->SetCollisionEnabled(DoorCol);
	}
	if (ChainsMesh)
	{
		ChainsMesh->SetVisibility(bIsLocked && DoorOpenAlpha < 0.12f);
	}
}

void ADormBridgeGate::Multicast_PlayGateSound_Implementation(bool bLocking)
{
	if (GateClangSound && GetWorld())
	{
		UGameplayStatics::PlaySoundAtLocation(this, GateClangSound, GetActorLocation() + FVector(0.f, 0.f, 140.f), 1.35f, bLocking ? 0.62f : 0.92f);
	}
}

void ADormBridgeGate::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// During the final seconds of EveningBridgeCheck, dispatch nearest guard to lock & chain the gate!
	if (HasAuthority() && !bIsLocked)
	{
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			if (GS->CurrentPhase == EDayPhase::EveningBridgeCheck)
			{
				if (!bDispatchedEveningGuard && GS->GetPhaseTimeRemaining() <= 16.f)
				{
					bDispatchedEveningGuard = true;
					// G-127: from the side where he spends the night: out on the bridge when the quota is complete, else in the yard
					if (AAI_GuardPatrol* YardGuard = AAI_GuardPatrol::FindDormGuard(GetWorld()))
					{
						YardGuard->DirectToLocation(GetSpot(!GS->IsQuotaComplete()), 14.f, GetActorLocation());
					}
				}
				if (GS->GetPhaseTimeRemaining() <= 2.5f && !URYCurfewSubsystem::IsAnyoneOut(GetWorld()))
				{
					SetGateLocked(true);
				}
			}
		}
	}

	// He was called away or fell down on the way through
	if (HasAuthority() && Passing && FVector::Dist2D(Passing->GetActorLocation(), GetActorLocation()) > 450.0)
	{
		ShutBehind(Passing);
	}

	const float TargetAlpha = bIsLocked && !Passing ? 0.f : 1.f;
	if (!FMath::IsNearlyEqual(DoorOpenAlpha, TargetAlpha, 0.002f))
	{
		DoorOpenAlpha = FMath::FInterpTo(DoorOpenAlpha, TargetAlpha, DeltaSeconds, 3.2f);
		const float SwingAngle = DoorOpenAlpha * 92.f;
		if (DoorLeftMesh)
		{
			DoorLeftMesh->SetRelativeRotation(FRotator(0.f, -SwingAngle, 0.f));
		}
		if (DoorRightMesh)
		{
			DoorRightMesh->SetRelativeRotation(FRotator(0.f, SwingAngle, 0.f));
		}
		ApplyLockCollisionAndChains();
	}
}

void ADormBridgeGate::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		const AGS_IslandState* GS = GetWorld()->GetGameState<AGS_IslandState>();
		PC->Client_ShowStatusMessage(FText::FromString(
			GS && GS->IsPreGame()
				? TEXT("Kapı, oyun başlayınca açılır.") // G-170
				: bIsLocked
				? TEXT("Demir kapı gardiyanlar tarafından zincirlenmiş! Sabah açılacak.")
				: TEXT("Köprü kapısı açık, gece olmadan içeri geç!")));
	}
}

FText ADormBridgeGate::GetInteractPrompt_Implementation() const
{
	return bIsLocked
		? FText::FromString(TEXT("Köprü Kapısı (Kilitli)"))
		: FText::FromString(TEXT("Köprü Kapısı (Açık)"));
}
