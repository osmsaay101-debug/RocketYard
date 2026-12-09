#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Core/RocketYardScaling.h"
#include "Engine/DataTable.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "UObject/ConstructorHelpers.h"

AGM_PrisonIsland::AGM_PrisonIsland()
{
	PrimaryActorTick.bCanEverTick = true;
	GameStateClass = AGS_IslandState::StaticClass();
	PlayerControllerClass = APC_PrisonerController_K2::StaticClass();
	DefaultPawnClass = ACH_Prisoner::StaticClass();

	static ConstructorHelpers::FClassFinder<APlayerController> PCBPFinder(TEXT("/Game/Blueprints/Player/BP_PrisonerController_K2.BP_PrisonerController_K2_C"));
	if (PCBPFinder.Succeeded())
	{
		PlayerControllerClass = PCBPFinder.Class;
	}

	static ConstructorHelpers::FObjectFinder<UDataTable> QuotasFinder(TEXT("/Game/Data/DT_DailyQuotas.DT_DailyQuotas"));
	if (QuotasFinder.Succeeded())
	{
		DailyQuotasTable = QuotasFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UDataTable> BoatsFinder(TEXT("/Game/Data/DT_NightBoats.DT_NightBoats"));
	if (BoatsFinder.Succeeded())
	{
		NightBoatsTable = BoatsFinder.Object;
	}
}

void AGM_PrisonIsland::BeginPlay()
{
	Super::BeginPlay();
	ApplyPlayerCountScaling();
	InitializeDailyQuotas();
	ApplyPhaseState(EDayPhase::Day);
}

void AGM_PrisonIsland::PostLogin(APlayerController* NewPlayer)
{
	Super::PostLogin(NewPlayer);
	ApplyPlayerCountScaling();
}

void AGM_PrisonIsland::ApplyPlayerCountScaling()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}

	const int32 PlayerCount = URocketYardScalingLibrary::GetActivePlayerCount(this);
	const int32 TargetSeats = URocketYardScalingLibrary::GetDefaultRocketSeatCapacity(PlayerCount);

	for (TActorIterator<ARocketSiteBase> It(World); It; ++It)
	{
		ARocketSiteBase* RocketSite = *It;
		if (RocketSite && RocketSite->CurrentStage == ERocketStage::Stage0_Empty)
		{
			RocketSite->MaxSeatCapacity = TargetSeats;
		}
	}

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		if (IslandState->CurrentDay == 1 && IslandState->DailyQuotaCurrent == 0)
		{
			InitializeDailyQuotas();
		}
	}
}

void AGM_PrisonIsland::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	IslandState->PhaseTimeRemaining = FMath::Max(0.f, IslandState->PhaseTimeRemaining - DeltaSeconds);
	if (IslandState->PhaseTimeRemaining <= 0.f)
	{
		AdvancePhase();
	}
}

void AGM_PrisonIsland::AdvancePhase()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	switch (IslandState->CurrentPhase)
	{
	case EDayPhase::Day:
		ApplyPhaseState(EDayPhase::EveningBridgeCheck);
		TriggerEveningInspection();
		break;
	case EDayPhase::EveningBridgeCheck:
		SelectNightBoat();
		ApplyPhaseState(EDayPhase::Night);
		break;
	case EDayPhase::Night:
		StartNewDay();
		break;
	}
}

void AGM_PrisonIsland::StartNewDay()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	IslandState->CurrentDay += 1;
	IslandState->ActiveNightBoatId = NAME_None;
	IslandState->ActiveNightBoatName = FText::GetEmpty();
	InitializeDailyQuotas();
	ApplyPhaseState(EDayPhase::Day);
}

void AGM_PrisonIsland::InitializeDailyQuotas()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	IslandState->DailyQuotas.Empty();
	IslandState->DailyQuotaCurrent = 0;
	int32 TotalTarget = 0;
	const float QuotaScale = URocketYardScalingLibrary::GetQuotaMultiplier(URocketYardScalingLibrary::GetActivePlayerCount(this));

	if (DailyQuotasTable)
	{
		TArray<FDailyQuotaRow*> Rows;
		DailyQuotasTable->GetAllRows<FDailyQuotaRow>(TEXT("InitializeDailyQuotas"), Rows);
		for (const FDailyQuotaRow* Row : Rows)
		{
			if (!Row)
			{
				continue;
			}
			const int32 RawTarget = Row->BaseTargetAmount + (IslandState->CurrentDay - 1) * Row->PerDayIncrease;
			FResourceQuotaEntry Entry;
			Entry.ResourceId = Row->ResourceId;
			Entry.DisplayName = Row->DisplayName;
			Entry.CurrentAmount = 0;
			Entry.TargetAmount = FMath::Max(1, FMath::RoundToInt(static_cast<float>(RawTarget) * QuotaScale));
			TotalTarget += Entry.TargetAmount;
			IslandState->DailyQuotas.Add(Entry);
		}
	}
	else
	{
		const int32 DayOffset = IslandState->CurrentDay - 1;
		auto Scaled = [QuotaScale](int32 Val) { return FMath::Max(1, FMath::RoundToInt(static_cast<float>(Val) * QuotaScale)); };
		IslandState->DailyQuotas.Add({ FName(TEXT("Wood")), FText::FromString(TEXT("Odun")), 0, Scaled(50 + DayOffset * 10) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Stone")), FText::FromString(TEXT("Taş")), 0, Scaled(20 + DayOffset * 5) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Hay")), FText::FromString(TEXT("Saman")), 0, Scaled(30 + DayOffset * 5) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Fish")), FText::FromString(TEXT("Balık")), 0, Scaled(15 + DayOffset * 5) });

		for (const FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
		{
			TotalTarget += Entry.TargetAmount;
		}
	}

	IslandState->DailyQuotaTarget = TotalTarget;
	IslandState->OnDailyQuotasUpdated.Broadcast(IslandState->DailyQuotas);
	IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);
}

void AGM_PrisonIsland::AddResourceToQuota(FName ResourceId, int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	for (FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
	{
		if (Entry.ResourceId == ResourceId)
		{
			Entry.CurrentAmount += Amount;
			break;
		}
	}

	IslandState->DailyQuotaCurrent += Amount;
	IslandState->OnDailyQuotasUpdated.Broadcast(IslandState->DailyQuotas);
	IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);
}

void AGM_PrisonIsland::AddDailyQuotaProgress(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->DailyQuotaCurrent += Amount;
		IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);
	}
}

void AGM_PrisonIsland::ContributeToSharedVault(int32 Amount)
{
	if (Amount <= 0)
	{
		return;
	}

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->SharedVaultCoins += Amount;
		IslandState->OnVaultUpdated.Broadcast(IslandState->SharedVaultCoins);
	}
}

void AGM_PrisonIsland::SelectNightBoat()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	if (NightBoatsTable)
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("SelectNightBoat"), Rows);
		if (Rows.Num() > 0)
		{
			const int32 Index = (IslandState->CurrentDay - 1) % Rows.Num();
			if (const FNightBoatRow* Selected = Rows[Index])
			{
				IslandState->ActiveNightBoatId = Selected->BoatId;
				IslandState->ActiveNightBoatName = Selected->BoatDisplayName;
				IslandState->OnNightBoatChanged.Broadcast(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
				return;
			}
		}
	}

	struct FDefaultBoat { FName Id; const TCHAR* Name; };
	static const FDefaultBoat DefaultBoats[] = {
		{ FName(TEXT("MafiaBoat")), TEXT("Mafya Teknesi") },
		{ FName(TEXT("DancerBoat")), TEXT("Dansöz Teknesi") },
		{ FName(TEXT("StonerBoat")), TEXT("Esrarkeş Teknesi") },
		{ FName(TEXT("AlcoholicBoat")), TEXT("Alkolik Teknesi") }
	};

	const int32 Index = (IslandState->CurrentDay - 1) % 4;
	IslandState->ActiveNightBoatId = DefaultBoats[Index].Id;
	IslandState->ActiveNightBoatName = FText::FromString(DefaultBoats[Index].Name);
	IslandState->OnNightBoatChanged.Broadcast(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
}

void AGM_PrisonIsland::TriggerEveningInspection()
{
	BP_OnEveningInspectionTriggered();
}

float AGM_PrisonIsland::GetDurationForPhase(EDayPhase Phase) const
{
	switch (Phase)
	{
	case EDayPhase::Day:
		return DayDuration;
	case EDayPhase::EveningBridgeCheck:
		return EveningBridgeDuration;
	case EDayPhase::Night:
		return NightDuration;
	default:
		return DayDuration;
	}
}

void AGM_PrisonIsland::ApplyPhaseState(EDayPhase NewPhase)
{
	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->CurrentPhase = NewPhase;
		IslandState->PhaseTimeRemaining = GetDurationForPhase(NewPhase);
		IslandState->bPirateBoatPresent = (NewPhase == EDayPhase::Night);
		IslandState->bBlackMarketShipDocked = (NewPhase == EDayPhase::Day || NewPhase == EDayPhase::Night);
		IslandState->OnPhaseChanged.Broadcast(NewPhase);
	}

	BP_OnPhaseStarted(NewPhase);
}
