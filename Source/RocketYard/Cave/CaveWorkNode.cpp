#include "Cave/CaveWorkNode.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/Pawn.h"
#include "Net/UnrealNetwork.h"
#include "TimerManager.h"
#include "UI/PC_PrisonerController_K2.h"

ACaveWorkNode::ACaveWorkNode()
{
	bReplicates = true;
	JobType = EWorkJobType::Mining;
	NormalDrop.ItemId = FName(TEXT("Stone"));
	NormalDrop.DisplayName = FText::FromString(TEXT("Tas"));
	NormalDrop.Category = EItemCategory::LegalQuota;
	NormalDrop.QuotaValue = 2;
	NormalDrop.Quantity = 1;

	FInventoryItemData Diamond;
	Diamond.ItemId = FName(TEXT("Diamond"));
	Diamond.DisplayName = FText::FromString(TEXT("Kacak Elmas"));
	Diamond.Category = EItemCategory::Contraband;
	Diamond.BaseValue = 500;
	Diamond.QuotaValue = 5;
	Diamond.Quantity = 1;
	ContrabandDrops.Add(Diamond);
}

void ACaveWorkNode::BeginPlay()
{
	Super::BeginPlay();

	if (StationMesh)
	{
		BaseMeshScale = StationMesh->GetRelativeScale3D();
	}

	if (VeinMode == ECaveVeinMode::PrecisionDiamond && RespawnCooldownSeconds < 24.f)
	{
		RespawnCooldownSeconds = 28.f;
	}

	ApplyVeinVisuals();
}

void ACaveWorkNode::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveWorkNode, bIsDepleted);
	DOREPLIFETIME(ACaveWorkNode, bIsBeingMined);
	DOREPLIFETIME(ACaveWorkNode, CooldownEndServerTime);
}

double ACaveWorkNode::GetCurrentWorldTime() const
{
	if (const UWorld* World = GetWorld())
	{
		if (const AGameStateBase* GS = World->GetGameState())
		{
			return GS->GetServerWorldTimeSeconds();
		}
		return World->GetTimeSeconds();
	}
	return 0.0;
}

void ACaveWorkNode::RefreshStaleLock()
{
	if (!bIsBeingMined)
	{
		return;
	}

	const double Now = GetCurrentWorldTime();
	if (!ActiveMiner.IsValid() || (Now - MineSessionStartTime) > 25.0)
	{
		ActiveMiner.Reset();
		bIsBeingMined = false;
	}
}

bool ACaveWorkNode::IsActiveMiner(const AController* Controller) const
{
	return bIsBeingMined && Controller && ActiveMiner.Get() == Controller;
}

void ACaveWorkNode::Interact_Implementation(AController* Interactor)
{
	if (!HasAuthority() || !Interactor)
	{
		return;
	}

	APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(Interactor);
	if (!PC)
	{
		return;
	}

	if (const APawn* Pawn = Interactor->GetPawn())
	{
		if (FVector::DistSquared(Pawn->GetActorLocation(), GetActorLocation()) > FMath::Square(MaxMineDistance))
		{
			return;
		}
	}

	RefreshStaleLock();

	const double Now = GetCurrentWorldTime();
	if (bIsDepleted && Now < CooldownEndServerTime)
	{
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(static_cast<float>(CooldownEndServerTime - Now)));
		PC->Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Bu damar tukendi! (%d sn sonra yenilenecek)"), SecLeft)), ENotifySeverity::Warning);
		return;
	}

	if (bIsDepleted && Now >= CooldownEndServerTime)
	{
		bIsDepleted = false;
		ApplyVeinVisuals();
	}

	if (bIsBeingMined && ActiveMiner.Get() != Interactor)
	{
		PC->Client_ShowStatusMessage(FText::FromString(TEXT("Baska bir mahkum su an bu damari kaziyor!")), ENotifySeverity::Warning);
		return;
	}

	ActiveMiner = Interactor;
	bIsBeingMined = true;
	MineSessionStartTime = Now;
	ActiveSessionId = RocketYardSessions::AllocateSessionId();

	PC->Client_OpenCaveMiniGame(this, ActiveSessionId);
}

void ACaveWorkNode::FinishMiningSession(AController* Interactor, bool bDepleteNode)
{
	if (!HasAuthority())
	{
		return;
	}

	if (Interactor && ActiveMiner.IsValid() && ActiveMiner.Get() != Interactor)
	{
		return;
	}

	ActiveMiner.Reset();
	ActiveSessionId = 0;
	bIsBeingMined = false;

	if (bDepleteNode)
	{
		bIsDepleted = true;
		CooldownEndServerTime = GetCurrentWorldTime() + static_cast<double>(RespawnCooldownSeconds);
		ApplyVeinVisuals();

		if (UWorld* World = GetWorld())
		{
			World->GetTimerManager().ClearTimer(RespawnTimerHandle);
			World->GetTimerManager().SetTimer(
				RespawnTimerHandle,
				this,
				&ACaveWorkNode::HandleRespawnTimer,
				FMath::Max(1.f, RespawnCooldownSeconds),
				false);
		}
	}
}

void ACaveWorkNode::CancelMiningSession(AController* Interactor)
{
	if (!HasAuthority())
	{
		return;
	}

	if (!Interactor || ActiveMiner.Get() == Interactor)
	{
		ActiveMiner.Reset();
		bIsBeingMined = false;
	}
}

void ACaveWorkNode::HandleRespawnTimer()
{
	if (!HasAuthority())
	{
		return;
	}

	bIsDepleted = false;
	CooldownEndServerTime = 0.0;
	ApplyVeinVisuals();
}

void ACaveWorkNode::OnRep_VeinState()
{
	ApplyVeinVisuals();
}

void ACaveWorkNode::ApplyVeinVisuals()
{
	if (!StationMesh)
	{
		return;
	}

	const FVector TargetScale = bIsDepleted ? (BaseMeshScale * 0.62f) : BaseMeshScale;
	StationMesh->SetRelativeScale3D(TargetScale);
}

FText ACaveWorkNode::GetInteractPrompt_Implementation() const
{
	if (bIsDepleted)
	{
		const double Now = GetCurrentWorldTime();
		const int32 SecLeft = FMath::Max(1, FMath::CeilToInt(static_cast<float>(CooldownEndServerTime - Now)));
		return FText::FromString(FString::Printf(TEXT("Damar yenileniyor... (%d sn)"), SecLeft));
	}

	if (bIsBeingMined)
	{
		return FText::FromString(TEXT("Baska bir mahkum kaziyor..."));
	}

	return VeinMode == ECaveVeinMode::PrecisionDiamond
		? FText::FromString(TEXT("[E] Hassas Elmas Damarini Sok"))
		: FText::FromString(TEXT("[E] Catlak Damari Kaz"));
}
