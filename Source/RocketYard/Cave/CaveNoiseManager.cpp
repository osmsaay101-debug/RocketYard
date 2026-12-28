#include "Cave/CaveNoiseManager.h"
#include "Cave/CaveRubbleBlocker.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardScaling.h"
#include "Engine/World.h"
#include "Net/UnrealNetwork.h"

ACaveNoiseManager::ACaveNoiseManager()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true;
}

void ACaveNoiseManager::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(ACaveNoiseManager, CaveInstability);
	DOREPLIFETIME(ACaveNoiseManager, bCaveInActive);
}

void ACaveNoiseManager::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	if (!HasAuthority())
	{
		return;
	}

	if (CaveInstability > 0.f)
	{
		CaveInstability = FMath::Max(0.f, CaveInstability - NoiseDecayPerSecond * DeltaSeconds);
	}

	bool bAnyBlocking = false;
	for (ACaveRubbleBlocker* Blocker : LinkedBlockers)
	{
		if (Blocker && Blocker->IsBlocking())
		{
			bAnyBlocking = true;
			break;
		}
	}
	bCaveInActive = bAnyBlocking;
}

void ACaveNoiseManager::AddNoise(float Amount, AController* InstigatorController)
{
	if (!HasAuthority() || Amount <= 0.f)
	{
		return;
	}

	const float ScaledAmount = Amount * URocketYardScalingLibrary::GetCaveNoiseScale(URocketYardScalingLibrary::GetActivePlayerCount(this));
	CaveInstability = FMath::Clamp(CaveInstability + ScaledAmount, 0.f, 100.f);
	if (CaveInstability >= 100.f)
	{
		CaveInstability = 35.f;
		bCaveInActive = true;

		for (ACaveRubbleBlocker* Blocker : LinkedBlockers)
		{
			if (Blocker)
			{
				Blocker->SetCollapsed(true);
			}
		}

		if (UWorld* World = GetWorld())
		{
			for (FConstPlayerControllerIterator It = World->GetPlayerControllerIterator(); It; ++It)
			{
				if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
				{
					PC->Client_ShowStatusMessage(FText::FromString(TEXT("DİKKAT! Mağarada göçük oldu! Çıkış tıkanmış olabilir!")), ENotifySeverity::Danger);
				}
			}
		}
	}
}
