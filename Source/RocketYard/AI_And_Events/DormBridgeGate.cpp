#include "AI_And_Events/DormBridgeGate.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "EngineUtils.h"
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

	static ConstructorHelpers::FObjectFinder<USoundBase> ClangFinder(TEXT("/Game/Audio/Environment/SFX_Mine_PickHit.SFX_Mine_PickHit"));
	if (ClangFinder.Succeeded()) { GateClangSound = ClangFinder.Object; }
}

void ADormBridgeGate::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ADormBridgeGate, bIsLocked);
}

void ADormBridgeGate::BeginPlay()
{
	Super::BeginPlay();

	if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
	{
		if (HasAuthority())
		{
			GS->OnPhaseChanged.AddDynamic(this, &ADormBridgeGate::HandlePhaseChanged);
			bIsLocked = (GS->CurrentPhase == EDayPhase::Night);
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

	if (NewPhase == EDayPhase::Day)
	{
		bDispatchedEveningGuard = false;
		SetGateLocked(false);
	}
	else if (NewPhase == EDayPhase::EveningBridgeCheck)
	{
		bDispatchedEveningGuard = false;
	}
	else if (NewPhase == EDayPhase::Night)
	{
		SetGateLocked(true);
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
			? FText::FromString(TEXT("Gardiyanlar kogus demir kapisini kilitleyip zincirledi!"))
			: FText::FromString(TEXT("Sabah oldu! Kogus demir kapisinin zincirleri acildi."));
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
	const ECollisionEnabled::Type DoorCol = bIsLocked ? ECollisionEnabled::QueryAndPhysics : ECollisionEnabled::NoCollision;
	if (GateBlocker)
	{
		GateBlocker->SetCollisionEnabled(DoorCol);
	}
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
					AAI_GuardPatrol* NearestGuard = nullptr;
					float BestDistSq = TNumericLimits<float>::Max();
					const FVector GateApproach = GetActorLocation() - GetActorForwardVector() * 140.f;
					for (TActorIterator<AAI_GuardPatrol> It(GetWorld()); It; ++It)
					{
						const float DSq = FVector::DistSquared(It->GetActorLocation(), GateApproach);
						if (DSq < BestDistSq)
						{
							BestDistSq = DSq;
							NearestGuard = *It;
						}
					}
					if (NearestGuard)
					{
						NearestGuard->DirectToLocation(GateApproach, 10.f, GetActorLocation());
					}
				}
				if (GS->GetPhaseTimeRemaining() <= 2.5f)
				{
					SetGateLocked(true);
				}
			}
		}
	}

	const float TargetAlpha = bIsLocked ? 0.f : 1.f;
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
		if (ChainsMesh)
		{
			ChainsMesh->SetVisibility(bIsLocked && DoorOpenAlpha < 0.12f);
		}
	}
}

void ADormBridgeGate::Interact_Implementation(AController* Interactor)
{
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Interactor))
	{
		PC->Client_ShowStatusMessage(FText::FromString(
			bIsLocked
				? TEXT("Demir kapi gardiyanlar tarafindan zincirlenmis! Sabah acilacak.")
				: TEXT("Kogus demir kapisi acik — gece olmadan iceri gec!")));
	}
}

FText ADormBridgeGate::GetInteractPrompt_Implementation() const
{
	return bIsLocked
		? FText::FromString(TEXT("Zincirli Demir Kapi (Kilitli)"))
		: FText::FromString(TEXT("Kogus Demir Kapisi (Acik)"));
}
