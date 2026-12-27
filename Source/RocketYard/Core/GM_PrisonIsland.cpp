#include "Core/GM_PrisonIsland.h"
#include "WorkStations/TunnelMine.h"
#include "WorkStations/DailyCave.h" // G-43
#include "WorkStations/ToolBench.h" // G-105
#include "WorkStations/ToolStand.h" // G-150
#include "WorkStations/DailyLabyrinthMine.h" // G-42
#include "Core/COMP_PreGame.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Core/RocketYardScaling.h"
#include "Core/RYEconomy.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/CasinoShipBase.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/XRaySearchMinigame.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Activities/ArmWrestleTable.h"
#include "Activities/DormCanteen.h"
#include "Core/DormLayout.h"
#include "Activities/DiceDealer.h"
#include "Activities/SolitaryCell.h"
#include "GameFramework/GameSession.h"
#include "Activities/WashedBarrel.h"
#include "Engine/DataTable.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Escape/RocketSiteBase.h"
#include "AI_And_Events/GuardShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "AI_And_Events/BoatRouteActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_PrisonerTools.h"
#include "Player/COMP_Stamina.h"
#include "Core/PS_Prisoner.h"
#include "Core/RYMatchStats.h"
#include "Core/RY_SaveGame.h"
#include "WorkStations/BrakeCart.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/Tuktuk.h"
#include "Core/RY_SaveSubsystem.h"
#include "Engine/GameInstance.h"
#include "TimerManager.h"
#include "Activities/ClubStage.h"
#include "Activities/DormFixture.h"
#include "Activities/GymStation.h"
#include "Sports/SportsScoreboard.h" // G-151, G-179
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Fish meat is still fish to the quota
	FName GetQuotaResource(FName ItemId)
	{
		return ItemId == FName(TEXT("FishMeat")) ? FName(TEXT("Fish")) : ItemId;
	}

	template <typename T>
	void SpawnAt(UWorld* World, const FVector& Location, float Yaw)
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		World->SpawnActor<T>(T::StaticClass(), Location, FRotator(0.f, Yaw, 0.f), Params);
	}
}

AGM_PrisonIsland::AGM_PrisonIsland()
{
	PrimaryActorTick.bCanEverTick = true;
	bUseSeamlessTravel = true;
	GameStateClass = AGS_IslandState::StaticClass();
	PlayerControllerClass = APC_PrisonerController_K2::StaticClass();
	DefaultPawnClass = ACH_Prisoner::StaticClass();
	PlayerStateClass = APS_Prisoner::StaticClass(); // F6-01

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

	static ConstructorHelpers::FObjectFinder<UDataTable> PenaltyFinder(TEXT("/Game/Data/DT_QuotaPenalty.DT_QuotaPenalty"));
	if (PenaltyFinder.Succeeded())
	{
		QuotaPenaltyTable = PenaltyFinder.Object;
	}

	static ConstructorHelpers::FObjectFinder<UDataTable> DayScalingFinder(TEXT("/Game/Data/DT_QuotaDayScaling.DT_QuotaDayScaling"));
	if (DayScalingFinder.Succeeded())
	{
		QuotaDayScalingTable = DayScalingFinder.Object;
	}
}

void AGM_PrisonIsland::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);

	const FRYEconomyRow& Economy = FRYEconomyRow::Get(); // G-172
	DayDuration = Economy.DaySeconds;
	EveningBridgeDuration = Economy.EveningSeconds;
	NightDuration = Economy.NightSeconds;

	// F6-02: read the save before anyone logs in (the host logs in before BeginPlay)
	UGameInstance* GI = GetGameInstance();
	URY_SaveSubsystem* Saves = GI ? GI->GetSubsystem<URY_SaveSubsystem>() : nullptr;
	if (Saves && Saves->ConsumeLoadOnNextHost())
	{
		PendingLoad = Saves->LoadSave();
		if (PendingLoad)
		{
			for (const FRYPrisonerRecord& Rec : PendingLoad->Players)
			{
				OfflineRecords.Add(Rec.PlayerKey, Rec).Stats.bEscaped = false; // G-173: the rocket stands on its pad again
			}
			UE_LOG(LogTemp, Log, TEXT("RY save: loading day %d with %d prisoners"), PendingLoad->Day, PendingLoad->Players.Num());
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("RY save: asked to load but there is no readable save"));
			if (Saves->HasSave())
			{
				Saves->StartNewGame(); // G-96: day 1 must not be written over a file this build cannot read
			}
		}
	}
}

FQuotaPenaltyRow AGM_PrisonIsland::GetQuotaPenalty() const
{
	if (QuotaPenaltyTable)
	{
		if (const FQuotaPenaltyRow* Row = QuotaPenaltyTable->FindRow<FQuotaPenaltyRow>(FName(TEXT("Default")), TEXT("GetQuotaPenalty"), false))
		{
			return *Row;
		}
	}
	return FQuotaPenaltyRow();
}

FQuotaDayScalingRow AGM_PrisonIsland::GetQuotaDayScaling() const
{
	const FQuotaDayScalingRow* Row = QuotaDayScalingTable ? QuotaDayScalingTable->FindRow<FQuotaDayScalingRow>(FName(TEXT("Default")), TEXT("GetQuotaDayScaling"), false) : nullptr;
	return Row ? *Row : FQuotaDayScalingRow();
}

float AGM_PrisonIsland::MeasureToolQuota() const
{
	float Sum = 0.f;
	int32 Count = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		const UCOMP_PrisonerTools* Tools = It->IsPlayerControlled() ? It->FindComponentByClass<UCOMP_PrisonerTools>() : nullptr;
		for (const int32 Level : Tools ? Tools->GetToolLevels() : TArray<int32>())
		{
			Sum += Level;
			++Count;
		}
	}
	return URocketYardScalingLibrary::GetToolQuotaMultiplier(GetQuotaDayScaling(), Count > 0 ? Sum / Count : 1.f);
}

TArray<FRYPrisonerRecord> AGM_PrisonIsland::GetOfflineRecords() const
{
	TArray<FRYPrisonerRecord> Out;
	OfflineRecords.GenerateValueArray(Out);
	return Out;
}

int32 AGM_PrisonIsland::PickFreePrisonerNumber() const
{
	TSet<int32> Taken;
	for (const TPair<FString, FRYPrisonerRecord>& Pair : OfflineRecords)
	{
		Taken.Add(Pair.Value.PrisonerNumber);
	}
	if (const AGameStateBase* GS = GetGameState<AGameStateBase>())
	{
		for (const APlayerState* PS : GS->PlayerArray)
		{
			if (const APS_Prisoner* P = Cast<APS_Prisoner>(PS))
			{
				Taken.Add(P->PrisonerNumber);
			}
		}
	}
	int32 Number = 0;
	do
	{
		Number = FMath::RandRange(1000, 9999);
	}
	while (Taken.Contains(Number));
	return Number;
}

void AGM_PrisonIsland::AttachRecord(APS_Prisoner* PS)
{
	if (!PS)
	{
		return;
	}
	const FString Key = PS->GetPlayerKey();
	FRYPrisonerRecord Found;
	bool bFound = false;
	if (FRYPrisonerRecord* Rec = OfflineRecords.Find(Key))
	{
		Found = *Rec;
		bFound = true;
		OfflineRecords.Remove(Key);
	}
	else if (TakeOverBrokenConnection(PS, Found)) // G-175
	{
		bFound = true;
	}
	else if (!PS->HasStableOnlineId())
	{
		// No Steam id (PIE, LAN): ids change between launches, so a loaded save matches by join order (host = 0)
		const int32 Slot = NextJoinSlot;
		for (auto It = OfflineRecords.CreateIterator(); It; ++It)
		{
			if (It.Value().JoinSlot == Slot && It.Value().OfflineSince <= 0.0)
			{
				Found = It.Value();
				bFound = true;
				It.RemoveCurrent();
				break;
			}
		}
	}

	if (bFound)
	{
		PS->JoinSlot = Found.JoinSlot >= 0 ? Found.JoinSlot : NextJoinSlot;
		NextJoinSlot = FMath::Max(NextJoinSlot, PS->JoinSlot + 1);
		if (Found.PrisonerNumber <= 0)
		{
			Found.PrisonerNumber = PickFreePrisonerNumber();
		}
		Found.PlayerKey = Key;
		PS->SetPendingRecord(Found);
		PS->Stats = Found.Stats; // G-173
		UE_LOG(LogTemp, Log, TEXT("RY rejoin: %s gets back $%d, %d+%d items, %.0f suspicion, #%d"), *Key, Found.Coins,
			Found.LegalBasket.Num(), Found.SecretStash.Num(), Found.Suspicion, Found.PrisonerNumber);
	}
	else
	{
		PS->JoinSlot = NextJoinSlot++;
		PS->PrisonerNumber = PickFreePrisonerNumber();
	}
}

void AGM_PrisonIsland::RestorePrisoner(ACH_Prisoner* Prisoner)
{
	if (!Prisoner || !Prisoner->HasAuthority())
	{
		return;
	}
	if (APS_Prisoner* PS = Prisoner->GetPlayerState<APS_Prisoner>())
	{
		if (PS->ApplyPendingRecord(Prisoner->GetStashComponent()))
		{
			if (const float Left = PS->TakeSolitaryLeft(); Left > 0.f && SolitaryCell)
			{
				// G-175: a moment later, when he stands where he was put
				FTimerHandle Later;
				GetWorldTimerManager().SetTimer(Later, FTimerDelegate::CreateWeakLambda(Prisoner, [this, Prisoner, Left]()
				{
					SolitaryCell->LockUpAgain(Prisoner, Left);
				}), 0.5f, false);
			}
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
			{
				// a moment later: a joining client builds its HUD after the pawn arrives
				const FText Msg = FText::FromString(FString::Printf(TEXT("Tekrar hoş geldin #%d! Paran, zulan ve şüphen yerinde."), PS->PrisonerNumber));
				FTimerHandle Handle;
				GetWorldTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(PC, [PC, Msg]()
				{
					PC->Client_ShowStatusMessage(Msg, ENotifySeverity::Info);
				}), 2.0f, false);
			}
		}
	}
	if (UCOMP_Stamina* Stamina = Prisoner->GetStaminaComponent())
	{
		const AGS_IslandState* GS = GetGameState<AGS_IslandState>();
		const FQuotaPenaltyRow Pen = GetQuotaPenalty();
		const bool bCut = GS && Pen.EnergyCutStreak > 0 && GS->QuotaFailStreak >= Pen.EnergyCutStreak;
		Stamina->SetMaxStaminaScale(bCut ? Pen.EnergyCutMultiplier : 1.f);
	}
}

float AGM_PrisonIsland::SettleBeforeLeaving(ACH_Prisoner* Prisoner)
{
	if (GetWorld()->bIsTearingDown)
	{
		return 0.f;
	}
	if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
	{
		PC->KeepOpenFinds();
	}
	if (AXRaySearch* Search = AXRaySearch::Of(Prisoner))
	{
		Search->Finish(false); // G-205: leaving in the middle of it saves nothing either
	}
	if (ADormCanteen* Canteen = ADormCanteen::Get(this))
	{
		Canteen->ServerDrop(Prisoner); // paid for: it stays where he was
	}
	if (!SolitaryCell)
	{
		return 0.f;
	}
	if (Prisoner->IsArrestPending())
	{
		// Stunned, the guard was about to take him: leaving is no way out
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		Stash->ConfiscateContraband();
		Stash->ResetSuspicion();
		RYStats::Add(Prisoner, ERYStat::Caught);
		return SolitaryCell->GetSentence();
	}
	return SolitaryCell->GetTimeLeft(Prisoner);
}

bool AGM_PrisonIsland::TakeOverBrokenConnection(APS_Prisoner* PS, FRYPrisonerRecord& Out)
{
	const AGameStateBase* GS = GetGameState<AGameStateBase>();
	const FString Key = PS->GetPlayerKey();
	if (!GS || !PS->GetUniqueId().IsValid()) // by an id only: two guests may well have the same name
	{
		return false;
	}
	for (APlayerState* Other : TArray<APlayerState*>(GS->PlayerArray))
	{
		APS_Prisoner* Old = Cast<APS_Prisoner>(Other);
		APlayerController* OldPC = Old && Old != PS && !Old->bSuperseded && Old->GetPlayerKey() == Key ? Cast<APlayerController>(Old->GetOwner()) : nullptr;
		if (!OldPC || OldPC->IsLocalController())
		{
			continue;
		}
		if (APawn* Body = OldPC->GetPawn())
		{
			Body->Destroy(); // as when he leaves: his things stay there, his stash goes into the record
		}
		Out = Old->BuildRecord(nullptr);
		Old->bSuperseded = true;
		UE_LOG(LogTemp, Log, TEXT("RY rejoin: %s is back before his old connection was given up"), *Key);
		if (GameSession)
		{
			GameSession->KickPlayer(OldPC, FText::FromString(TEXT("Başka bir bağlantıdan girdin.")));
		}
		return true;
	}
	return false;
}

void AGM_PrisonIsland::Logout(AController* Exiting)
{
	if (APS_Prisoner* PS = Exiting ? Exiting->GetPlayerState<APS_Prisoner>() : nullptr; PS && !PS->bSuperseded)
	{
		const ACH_Prisoner* Pawn = Cast<ACH_Prisoner>(Exiting->GetPawn());
		FRYPrisonerRecord Rec = PS->BuildRecord(Pawn ? Pawn->GetStashComponent() : nullptr);
		Rec.OfflineSince = FMath::Max(0.001, GetWorld()->GetTimeSeconds());
		OfflineRecords.Add(Rec.PlayerKey, Rec);
		UE_LOG(LogTemp, Log, TEXT("RY logout: kept %s ($%d, %d+%d items, %.0f suspicion, #%d)"), *Rec.PlayerKey, Rec.Coins,
			Rec.LegalBasket.Num(), Rec.SecretStash.Num(), Rec.Suspicion, Rec.PrisonerNumber);
	}
	Super::Logout(Exiting);
}

bool AGM_PrisonIsland::SaveIslandNow()
{
	const AGS_IslandState* GS = GetGameState<AGS_IslandState>();
	UGameInstance* GI = GetGameInstance();
	URY_SaveSubsystem* Saves = GI ? GI->GetSubsystem<URY_SaveSubsystem>() : nullptr;
	if (!GS || !Saves || GS->bMatchLost)
	{
		return false;
	}
	ACasinoGame::ServerRefundAll(GetWorld(), OfflineRecords); // G-153: no money may lie on a table or wait for a player who left
	URY_SaveGame* Save = NewObject<URY_SaveGame>(this);
	Save->SavedAt = FDateTime::Now();
	// G-175: from the pause menu it can be any time. Loading begins with a morning; at night the day is over and settled (EvaluateDailyQuota), so it
	// is the next one, else the quota would be paid or missed twice
	const bool bNight = GS->CurrentPhase == EDayPhase::Night;
	Save->Day = GS->CurrentDay + (bNight ? 1 : 0);
	if (!bNight && GS->DailyQuotaCurrent > 0)
	{
		Save->Delivered = GS->DailyQuotas;
	}
	Save->SharedVaultCoins = GS->SharedVaultCoins;
	Save->PeakPlayers = GS->PeakPlayers;
	Save->RocketPartsBuilt = GS->RocketPartsBuilt;
	Save->RocketPartsOwned = GS->RocketPartsOwned;
	Save->RocketPartsOrdered = GS->RocketPartsOrdered;
	Save->QuotaFailStreak = GS->QuotaFailStreak;
	Save->NightsSinceBlackMarket = GS->NightsSinceBlackMarket;
	Save->NightsSinceCasino = GS->NightsSinceCasino;
	Save->QuotaToolMultiplier = bNight ? MeasureToolQuota() : QuotaToolMultiplier;
	Save->CarriedDeficit = CarriedDeficit;
	for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
	{
		Save->RocketPartsBuilt = It->PartsBuilt;
		Save->RocketPartsMask = It->PartsMask;
		Save->RocketChairs = It->SaveChairs();
		It->SaveWork(Save->RocketFits, Save->RocketTaskLook);
		break;
	}
	for (const APlayerState* PSBase : GS->PlayerArray)
	{
		if (const APS_Prisoner* PS = Cast<APS_Prisoner>(PSBase))
		{
			const ACH_Prisoner* Pawn = Cast<ACH_Prisoner>(PS->GetPawn());
			FRYPrisonerRecord Rec = PS->BuildRecord(Pawn ? Pawn->GetStashComponent() : nullptr);
			Rec.OfflineSince = 0.0;
			Rec.Coins += AArmWrestleTable::StakeHeldFor(Pawn); // G-153
			Save->Players.Add(Rec);
		}
	}
	for (const TPair<FString, FRYPrisonerRecord>& Pair : OfflineRecords)
	{
		FRYPrisonerRecord Rec = Pair.Value;
		Rec.OfflineSince = 0.0;
		Save->Players.Add(Rec);
	}
	ACaveOddity::SaveGoods(GetWorld(), Save->Goods);
	const ADailyCave* Cave = ADailyCave::Get(GetWorld());
	if (const ACaveHopper* Hopper = Cave ? Cave->GetHopper() : nullptr)
	{
		Save->CartStone = Hopper->Stone;
		Save->CartFinds = Hopper->Finds;
		Save->CartFindWear = Hopper->FindWear;
	}
	const bool bOk = Saves->WriteSave(Save);
	UE_LOG(LogTemp, Log, TEXT("RY save: day %d, vault $%d, rocket %d, %d prisoners -> %s"), Save->Day, Save->SharedVaultCoins,
		Save->RocketPartsBuilt, Save->Players.Num(), bOk ? TEXT("written") : TEXT("FAILED"));
	return bOk;
}

void AGM_PrisonIsland::ApplyLoadedSave()
{
	AGS_IslandState* GS = GetGameState<AGS_IslandState>();
	if (!PendingLoad || !GS)
	{
		return;
	}
	GS->CurrentDay = FMath::Max(1, PendingLoad->Day);
	GS->SharedVaultCoins = PendingLoad->SharedVaultCoins;
	GS->RaisePeakPlayers(PendingLoad->PeakPlayers > 0 ? PendingLoad->PeakPlayers : PendingLoad->Players.Num()); // G-172
	GS->RocketPartsOwned = PendingLoad->RocketPartsOwned;
	GS->RocketPartsOrdered = PendingLoad->RocketPartsOrdered;
	GS->QuotaFailStreak = PendingLoad->QuotaFailStreak;
	GS->NightsSinceBlackMarket = FMath::Max(0, PendingLoad->NightsSinceBlackMarket);
	GS->NightsSinceCasino = FMath::Max(0, PendingLoad->NightsSinceCasino);
	CarriedDeficit = PendingLoad->CarriedDeficit;
	QuotaToolMultiplier = FMath::Max(1.f, PendingLoad->QuotaToolMultiplier);
	for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
	{
		It->ApplyLoadedRocket(PendingLoad->RocketPartsMask, PendingLoad->RocketChairs);
		It->ApplyLoadedWork(PendingLoad->RocketFits, PendingLoad->RocketTaskLook);
	}
	for (TActorIterator<ATuktuk> It(GetWorld()); It; ++It)
	{
		It->SetLoad(PendingLoad->TuktukLoad);
	}
	ACaveOddity::LoadGoods(GetWorld(), PendingLoad->Goods);
	if (ADailyCave* Cave = ADailyCave::Get(GetWorld()))
	{
		Cave->LoadCart(PendingLoad->CartStone, PendingLoad->CartFinds, PendingLoad->CartFindWear);
	}
	InitializeDailyQuotas();
	if (PendingLoad->Delivered.Num() > 0)
	{
		// G-175: not through RecountQuota: what has paid does not pay again
		GS->DailyQuotaCurrent = 0;
		for (FResourceQuotaEntry& Entry : GS->DailyQuotas)
		{
			if (const FResourceQuotaEntry* Old = PendingLoad->Delivered.FindByPredicate([&Entry](const FResourceQuotaEntry& E) { return E.ResourceId == Entry.ResourceId; }))
			{
				Entry.bPaid = Old->bPaid;
				Entry.CurrentAmount = Old->bPaid ? Entry.TargetAmount : FMath::Clamp(Old->CurrentAmount, 0, Entry.TargetAmount);
			}
			GS->DailyQuotaCurrent += Entry.CurrentAmount;
		}
		GS->OnDailyQuotasUpdated.Broadcast(GS->DailyQuotas);
		GS->OnQuotaUpdated.Broadcast(GS->DailyQuotaCurrent, GS->DailyQuotaTarget);
	}
	GS->OnVaultUpdated.Broadcast(GS->SharedVaultCoins);
	ApplyEnergyCut();
	bLoadedFromSave = true;
	PendingLoad = nullptr;
}

void AGM_PrisonIsland::ApplyEnergyCut()
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (It->GetController())
		{
			RestorePrisoner(*It); // nothing pending: only sets the energy limit
		}
	}
}

void AGM_PrisonIsland::EndMatchLost(const FText& Reason)
{
	AGS_IslandState* GS = GetGameState<AGS_IslandState>();
	if (!GS || GS->bMatchLost)
	{
		return;
	}
	GS->bMatchLost = true;
	bPhaseTimerFrozen = true;
	GS->SetPhaseTimerFrozen(true); // the clock stops on every screen too (F6-04)
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			PC->Client_OnMatchEnded(false, Reason);
		}
	}
	if (UGameInstance* GI = GetGameInstance())
	{
		if (URY_SaveSubsystem* Saves = GI->GetSubsystem<URY_SaveSubsystem>())
		{
			Saves->DeleteSave(); // a lost island is not loaded again
		}
	}
	UE_LOG(LogTemp, Log, TEXT("RY lose: %s"), *Reason.ToString());
}

void AGM_PrisonIsland::CheckAllInSolitary()
{
	const FQuotaPenaltyRow Pen = GetQuotaPenalty();
	if (Pen.AllInSolitaryLoseMinPlayers <= 0)
	{
		return;
	}
	int32 Active = 0;
	int32 Locked = 0;
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (!It->GetController() || It->IsAdminSpectating())
		{
			continue;
		}
		++Active;
		if (const UCOMP_PrisonerStash* Stash = It->GetStashComponent())
		{
			Locked += Stash->bIsInSolitaryCell ? 1 : 0;
		}
	}
	for (const TPair<FString, FRYPrisonerRecord>& Pair : OfflineRecords)
	{
		// G-175: somebody free has just lost his connection: the game is not lost over that, he may be back in a moment
		if (Pair.Value.OfflineSince > 0.0 && Pair.Value.SolitaryLeft <= 0.f && GetWorld()->GetTimeSeconds() - Pair.Value.OfflineSince < RejoinGrace)
		{
			return;
		}
	}
	if (Active >= Pen.AllInSolitaryLoseMinPlayers && Locked == Active)
	{
		EndMatchLost(FText::FromString(TEXT("Herkes aynı anda hücrede: kaçış planı çöktü. Müdür hepinizi ana cezaevine sevk etti.")));
	}
}

void AGM_PrisonIsland::BeginPlay()
{
	Super::BeginPlay();
	NightBoatRng.Initialize(FMath::Rand());
	ApplyPlayerCountScaling();
	InitializeDailyQuotas();
	SetupIslandActivities();
	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->PreGame->Begin(SolitaryCell != nullptr); // G-170: the first day waits for the players; only the island has the cell
	}
	ApplyPhaseState(EDayPhase::Day);
	ApplyLoadedSave(); // F6-02
}

void AGM_PrisonIsland::StartFirstDay()
{
	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		IslandState->SetPhaseTimerFrozen(bPhaseTimerFrozen); // an admin may have stopped it for himself
		ApplyPhaseState(EDayPhase::Day);
	}
}

void AGM_PrisonIsland::SetupIslandActivities()
{
	UWorld* World = GetWorld();
	int32 NumBoats = 0;
	for (TActorIterator<APirateBoatBase> It(World); It; ++It)
	{
		It->AssignBoat(NumBoats++);
		if (It->GetBoatId() == AClubStage::BoatId)
		{
			AClubStage::SpawnFor(*It); // G-100
		}
	}
	if (NumBoats == 0)
	{
		return; // Test map without the island
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SolitaryCell = World->SpawnActor<ASolitaryCell>(ASolitaryCell::StaticClass(), FTransform(ASolitaryCell::DoorHinge) * RYDormLayout::Dorm(), Params);

	ADormFixture::SpawnForCellblock(World); // G-47: beds, toilets, sinks and lamps of the cells
	AGymStation::SpawnForYard(World);       // G-124: bars, bench, punch bag and weights
	ASportsScoreboard::SpawnAll(World); // G-151, G-179
	const FTransform Canteen = RYDormLayout::Place(TEXT("Canteen"), FTransform(FRotator(0.f, ADormCanteen::SpotYaw, 0.f), ADormCanteen::Spot));
	SpawnAt<ADormCanteen>(World, Canteen.GetLocation(), Canteen.Rotator().Yaw); // G-115
	SpawnAt<ACasinoShipBase>(World, ACasinoShipBase::PierSpot, 0.f);       // G-09: one of the night's boats
	const FTransform ArmWrestle = RYDormLayout::Place(TEXT("ArmWrestleTable"), FTransform(FVector(12650.f, -15350.f, 445.f)));
	SpawnAt<AArmWrestleTable>(World, ArmWrestle.GetLocation(), ArmWrestle.Rotator().Yaw);
	for (int32 i = 0; i < ACasinoShipBase::NumDiceTables; ++i)
	{
		// G-09: it goes aboard the casino ship, which puts it in its place
		if (ADiceDealer* Table = World->SpawnActorDeferred<ADiceDealer>(ADiceDealer::StaticClass(), FTransform(ACasinoShipBase::PierSpot + FVector(i * 400.f, 0.f, 0.f)), nullptr, nullptr, ESpawnActorCollisionHandlingMethod::AlwaysSpawn))
		{
			Table->TableIndex = i;
			Table->FinishSpawning(FTransform(ACasinoShipBase::PierSpot + FVector(i * 400.f, 0.f, 0.f)));
		}
	}
	ATuktuk::SpawnParked(World); // G-79
	AToolStand::SpawnAll(World); // G-150: before a save gives them back what they had
	SpawnAt<AToolBench>(World, AToolBench::Spot, AToolBench::SpotYaw);    // G-105
	SpawnAt<AGuardShipBase>(World, FVector(5650.f, -6800.f, 600.f), 0.f); // F5-01: sails the map's GuardShip
	SpawnWashedBarrel();
}

void AGM_PrisonIsland::SpawnWashedBarrel()
{
	UWorld* World = GetWorld();
	for (TActorIterator<AWashedBarrel> It(World); It; ++It)
	{
		It->Destroy();
	}

	// Dry ground close to the shore, on both islands
	static const FVector Spots[] = {
		FVector(-9300.f, -7900.f, 175.f), FVector(13900.f, -16500.f, 424.f), FVector(14300.f, -15900.f, 350.f),
		FVector(15350.f, -16500.f, 160.f), FVector(-8500.f, -9500.f, 458.f),
	};
	SpawnAt<AWashedBarrel>(World, Spots[FMath::RandHelper(UE_ARRAY_COUNT(Spots))], FMath::FRandRange(0.f, 360.f));
}

void AGM_PrisonIsland::AssignBerths()
{
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	TArray<UCOMP_BoatVoyage*> Waiting;
	for (TActorIterator<APirateBoatBase> It(GetWorld()); It; ++It)
	{
		if (IslandState->IsBoatTonight(It->GetBoatId()))
		{
			Waiting.Add(It->Voyage);
		}
	}
	if (IslandState->IsBoatTonight(AGS_IslandState::BlackMarketBoatId()))
	{
		for (TActorIterator<ABlackMarketShipBase> It(GetWorld()); It; ++It)
		{
			Waiting.Add(It->Voyage);
		}
	}

	if (IslandState->IsBoatTonight(AGS_IslandState::CasinoBoatId()))
	{
		for (TActorIterator<ACasinoShipBase> It(GetWorld()); It; ++It)
		{
			Waiting.Add(It->Voyage);
		}
	}

	bool bTaken[ABoatRouteActor::NumBerths] = {};
	const auto Give = [&Waiting, &bTaken](TFunctionRef<int32(const UCOMP_BoatVoyage&)> WantedBerth)
	{
		for (int32 i = 0; i < Waiting.Num(); ++i)
		{
			const int32 Berth = WantedBerth(*Waiting[i]);
			if (Berth >= 0 && Berth < ABoatRouteActor::NumBerths && !bTaken[Berth])
			{
				bTaken[Berth] = true;
				Waiting[i]->SetBerth(Berth);
				Waiting.RemoveAt(i--);
			}
		}
	};
	Give([](const UCOMP_BoatVoyage& V) { return V.bOnlyHomeBerth ? V.HomeBerth : INDEX_NONE; });
	Give([](const UCOMP_BoatVoyage& V) { return V.GetVoyageState() != EBoatVoyageState::Away ? V.GetBerth() : INDEX_NONE; }); // already here
	Give([](const UCOMP_BoatVoyage& V) { return V.HomeBerth; });
	Give([&bTaken](const UCOMP_BoatVoyage&)
	{
		for (int32 b = 0; b < ABoatRouteActor::NumBerths; ++b)
		{
			if (!bTaken[b])
			{
				return b;
			}
		}
		return static_cast<int32>(INDEX_NONE);
	});
}

void AGM_PrisonIsland::RefreshTraders(EDayPhase Phase)
{
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	// G-02: the night's boats (two of them) sail in at night; by day the pier is empty
	const bool bNight = Phase == EDayPhase::Night;
	if (bNight)
	{
		AssignBerths();
	}
	for (TActorIterator<APirateBoatBase> It(GetWorld()); It; ++It)
	{
		It->SetPresentTonight(bNight && IslandState->IsBoatTonight(It->GetBoatId()));
	}
	for (TActorIterator<ABlackMarketShipBase> It(GetWorld()); It; ++It)
	{
		It->SetTonight(bNight && IslandState->IsBoatTonight(AGS_IslandState::BlackMarketBoatId()));
	}
	for (TActorIterator<ACasinoShipBase> It(GetWorld()); It; ++It)
	{
		It->SetTonight(bNight && IslandState->IsBoatTonight(AGS_IslandState::CasinoBoatId()));
	}
	// F5-01: the guard ship brings the day shift in the morning and leaves when night falls
	for (TActorIterator<AGuardShipBase> It(GetWorld()); It; ++It)
	{
		if (Phase == EDayPhase::Day && !IslandState->IsPreGame()) // G-170
		{
			It->Voyage->StartArrive();
		}
		else if (Phase == EDayPhase::Night)
		{
			It->Voyage->StartLeave();
		}
	}
}

void AGM_PrisonIsland::TellEveryone(const FString& Message, ENotifySeverity Severity) const
{
	for (FConstPlayerControllerIterator It = GetWorld()->GetPlayerControllerIterator(); It; ++It)
	{
		if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->Get()))
		{
			PC->Client_ShowStatusMessage(FText::FromString(Message), Severity);
		}
	}
}

void AGM_PrisonIsland::EvaluateDailyQuota()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	const bool bComplete = IslandState->IsQuotaComplete();

	// F6-02: the penalties of a missed quota (GDD section 2, K3); one completed day ends the streak
	const FQuotaPenaltyRow Pen = GetQuotaPenalty();
	CarriedDeficit.Empty();
	if (bComplete)
	{
		IslandState->QuotaFailStreak = 0;
		IslandState->NightBoatPayMultiplier = 1.f;
	}
	else
	{
		IslandState->QuotaFailStreak += 1;
		for (const FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
		{
			const int32 Missing = FMath::Max(0, Entry.TargetAmount - Entry.CurrentAmount);
			const int32 Carried = FMath::RoundToInt(static_cast<float>(Missing) * FMath::Max(0.f, Pen.CarryOverFraction));
			if (Carried > 0)
			{
				CarriedDeficit.Add(Entry.ResourceId, Carried);
			}
		}
		const bool bRewardCut = Pen.RewardCutStreak > 0 && IslandState->QuotaFailStreak >= Pen.RewardCutStreak;
		IslandState->NightBoatPayMultiplier = bRewardCut ? FMath::Clamp(Pen.RewardCutBoatPayMultiplier, 0.f, 1.f) : 1.f;
	}

	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		if (UCOMP_PrisonerStash* Stash = It->GetStashComponent())
		{
			if (bComplete)
			{
				Stash->AddPersonalCoins(FRYEconomyRow::Get().QuotaNightPay);
				RYStats::Add(*It, ERYStat::Earned, FRYEconomyRow::Get().QuotaNightPay); // G-173
				Stash->ReduceSuspicion(20.f);
			}
			else
			{
				Stash->AddSuspicion(15.f);
			}
		}
	}
	TellEveryone(bComplete
		? FString::Printf(TEXT("Günlük kota TAMAM! Herkese $%d ve -%%20 şüphe. Bu gece koğuşun kapısı açık, avlu serbest."), FRYEconomyRow::Get().QuotaNightPay)
		: FString::Printf(TEXT("Kota tutmadı (%d/%d). Müdür kızgın: herkese +%%15 şüphe. Eksik kalan yarına eklenecek."), IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget),
		bComplete ? ENotifySeverity::Success : ENotifySeverity::Danger);

	if (!bComplete)
	{
		const int32 Streak = IslandState->QuotaFailStreak;
		if (Pen.LoseStreak > 0 && Streak >= Pen.LoseStreak)
		{
			EndMatchLost(FText::FromString(FString::Printf(TEXT("Kota %d gün üst üste tutmadı. Müdür adayı kapattı, hepiniz ana cezaevine sevk edildiniz."), Streak)));
			return;
		}
		if (IslandState->NightBoatPayMultiplier < 1.f)
		{
			TellEveryone(FString::Printf(TEXT("Kota %d gündür tutmuyor: bu gece tekneler %%%d az ödeyecek."), Streak,
				FMath::RoundToInt((1.f - IslandState->NightBoatPayMultiplier) * 100.f)), ENotifySeverity::Warning);
		}
		if (Pen.EnergyCutStreak > 0 && Streak >= Pen.EnergyCutStreak)
		{
			TellEveryone(FString::Printf(TEXT("Yarın herkesin enerjisi %%%d düşük olacak (kota %d gündür tutmuyor)."),
				FMath::RoundToInt((1.f - Pen.EnergyCutMultiplier) * 100.f), Streak), ENotifySeverity::Warning);
		}
		if (Pen.LoseStreak > 0 && Streak == Pen.LoseStreak - 1)
		{
			TellEveryone(TEXT("SON UYARI: kota yarın da tutmazsa müdür adayı kapatacak!"), ENotifySeverity::Danger);
		}
	}
}

void AGM_PrisonIsland::RunNightRollCall()
{
	for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
	{
		UCOMP_PrisonerStash* Stash = It->GetStashComponent();
		if (Stash && !It->IsAdminSpectating() && !IsOnDormIsland(It->GetActorLocation()))
		{
			Stash->AddSuspicion(30.f);
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(It->GetController()))
			{
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("YOKLAMADA YOKTUN! (+%30 şüphe) Gardiyanlar seni arıyor.")), ENotifySeverity::Danger);
			}
		}
	}
}

bool AGM_PrisonIsland::IsInsideCellblock(const FVector& Location)
{
	return RYDormLayout::IsInsideDorm(Location); // G-138: goes along when the building is moved
}

bool AGM_PrisonIsland::IsOnDormIsland(const FVector& Location)
{
	return Location.X > 8780.f;
}

bool AGM_PrisonIsland::IsInFreeYard(const UWorld* World, const FVector& Location)
{
	const AGS_IslandState* GS = World ? World->GetGameState<AGS_IslandState>() : nullptr;
	return GS && GS->bYardFree && IsOnDormIsland(Location);
}

bool AGM_PrisonIsland::IsOnDormPier(const FVector& Location)
{
	return Location.X > 15000.f && Location.Y > -17000.f && Location.Y < -12800.f;
}

bool AGM_PrisonIsland::IsNearFishingPier(const UWorld* World, const FVector& Location)
{
	// Only enforce the pier boundary on the main island map (skip standalone mine/cave trial maps).
	if (World && (ATunnelMine::Get(World) || ADailyLabyrinthMine::Get(World)))
	{
		return true;
	}
	if (const ADailyCave* Cave = World ? ADailyCave::Get(World) : nullptr; Cave && Cave->bElevatorSkipsDay)
	{
		return true;
	}

	FVector PierCenter(-9100.f, -7000.f, 200.f);
	if (World)
	{
		for (TActorIterator<AActor> It(World); It; ++It)
		{
			if (It->GetName().Contains(TEXT("GrandPier")) || It->GetName().Contains(TEXT("Fish_GrandPier")))
			{
				PierCenter = It->GetActorLocation();
				break;
			}
		}
	}
	return FVector::Dist2D(Location, PierCenter) <= 2200.f;
}

FVector AGM_PrisonIsland::GetDormWakeLocation() const
{
	// G-41: the trial map of the tunnel mine has no dorm island
	if (const ATunnelMine* Trial = ATunnelMine::Get(GetWorld()))
	{
		return Trial->GetHallWakeLocation();
	}
	// G-43: nor has the trial map of the daily cave
	if (const ADailyCave* Cave = ADailyCave::Get(GetWorld()); Cave && Cave->bElevatorSkipsDay)
	{
		return Cave->GetHallWakeLocation();
	}
	// G-42: the daily labyrinth mine trial map has no dorm island
	if (const ADailyLabyrinthMine* Lab = ADailyLabyrinthMine::Get(GetWorld()))
	{
		return Lab->GetHallWakeLocation();
	}
	return RYDormLayout::Dorm().TransformPosition(FVector(12150.f, -17500.f + FMath::FRandRange(-250.f, 250.f), 446.f + 96.f));
}

void AGM_PrisonIsland::SendToSolitary(ACH_Prisoner* Prisoner)
{
	if (SolitaryCell)
	{
		SolitaryCell->LockUp(Prisoner);
	}
}

int32 AGM_PrisonIsland::GetPrisonerNumber(const APlayerState* PlayerState)
{
	APS_Prisoner* PS = const_cast<APS_Prisoner*>(Cast<APS_Prisoner>(PlayerState));
	if (!PS)
	{
		return 0;
	}
	if (PS->PrisonerNumber <= 0)
	{
		PS->PrisonerNumber = PickFreePrisonerNumber();
	}
	return PS->PrisonerNumber;
}

static constexpr int32 MaxPrisonerLooksWeight = 1000;

int32 AGM_PrisonIsland::GetPrisonerLook(const APlayerState* PlayerState, int32 NumLooks)
{
	APS_Prisoner* PS = const_cast<APS_Prisoner*>(Cast<APS_Prisoner>(PlayerState));
	if (!PS || NumLooks <= 0)
	{
		return INDEX_NONE;
	}
	if (!PS->bLookSettled || PS->LookIndex < 0 || PS->LookIndex >= NumLooks)
	{
		PS->bLookSettled = true;
		TArray<int32> Worn;
		Worn.SetNumZeroed(NumLooks);
		if (const AGameStateBase* GS = GetGameState<AGameStateBase>())
		{
			for (const APlayerState* Other : GS->PlayerArray)
			{
				const APS_Prisoner* P = Cast<APS_Prisoner>(Other);
				if (P && P != PS && Worn.IsValidIndex(P->LookIndex))
				{
					++Worn[P->LookIndex];
				}
			}
		}
		if (FMath::Max(Worn) == 0)
		{
			PS->LookIndex = FMath::Clamp(FirstPlayerLook, 0, NumLooks - 1); // G-67: nobody else is here yet
			return PS->LookIndex;
		}
		if (Worn.IsValidIndex(PS->LookIndex) && (Worn[PS->LookIndex] == 0 || FMath::Min(Worn) > 0))
		{
			return PS->LookIndex; // the look of an earlier visit, unless somebody here wears it while another one is free
		}
		for (int32& N : Worn)
		{
			N *= MaxPrisonerLooksWeight; // who is here counts first
		}
		for (const TPair<FString, FRYPrisonerRecord>& Pair : OfflineRecords)
		{
			if (Worn.IsValidIndex(Pair.Value.LookIndex))
			{
				++Worn[Pair.Value.LookIndex]; // then those who may come back
			}
		}
		const int32 Fewest = FMath::Min(Worn);
		TArray<int32> Free;
		for (int32 i = 0; i < NumLooks; ++i)
		{
			if (Worn[i] == Fewest)
			{
				Free.Add(i);
			}
		}
		PS->LookIndex = Free[FMath::RandRange(0, Free.Num() - 1)];
	}
	return PS->LookIndex;
}

void AGM_PrisonIsland::PostLogin(APlayerController* NewPlayer)
{
	AttachRecord(NewPlayer ? NewPlayer->GetPlayerState<APS_Prisoner>() : nullptr); // F6-01, before the pawn spawns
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

	if (AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
	{
		int32 Prisoners = 0;
		for (const APlayerState* PS : IslandState->PlayerArray)
		{
			Prisoners += PS && !PS->IsABot() && !PS->IsOnlyASpectator() ? 1 : 0;
		}
		// G-172: a bigger team than ever before. What is left of the rocket gets dearer at once, today's quota only while nothing
		// has been delivered; else the next morning brings the new one
		if (IslandState->RaisePeakPlayers(Prisoners) && IslandState->DailyQuotaCurrent == 0 && IslandState->CurrentPhase != EDayPhase::Night)
		{
			InitializeDailyQuotas();
		}
	}
}

void AGM_PrisonIsland::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState || bPhaseTimerFrozen || IslandState->bPhaseTimerFrozen)
	{
		return;
	}

	SolitaryCheckTimer += DeltaSeconds;
	if (SolitaryCheckTimer >= 1.f)
	{
		SolitaryCheckTimer = 0.f;
		ApplyPlayerCountScaling(); // G-172: also those who came along with the host from another map
		CheckAllInSolitary(); // F6-02
		if (IslandState->bMatchLost)
		{
			return;
		}
	}

	if (IslandState->GetPhaseTimeRemaining() <= 0.f)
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
	if (IslandState->IsPreGame())
	{
		IslandState->PreGame->StartGame(); // G-170: what comes after the preparation is the first day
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
	IslandState->ActiveNightBoatIds.Reset();
	IslandState->NightBoatPayMultiplier = 1.f;
	QuotaToolMultiplier = MeasureToolQuota();
	InitializeDailyQuotas();
	ApplyPhaseState(EDayPhase::Day);
	ApplyEnergyCut(); // F6-02: three missed days in a row lower everyone's energy today

	for (TActorIterator<ABridgeDetectorGate> It(GetWorld()); It; ++It)
	{
		It->ResetDailyChecks();
	}
	if (SolitaryCell)
	{
		SpawnWashedBarrel();
		TellEveryone(TEXT("Yeni gün! Gece dalgaları kıyıya bir fıçı vurmuş, bulan kapar."));
	}
	if (CarriedDeficit.Num() > 0)
	{
		FString Parts;
		for (const TPair<FName, int32>& Pair : CarriedDeficit)
		{
			const FResourceQuotaEntry* Entry = IslandState->DailyQuotas.FindByPredicate([&Pair](const FResourceQuotaEntry& E) { return E.ResourceId == Pair.Key; });
			Parts += FString::Printf(TEXT("%s+%d %s"), Parts.IsEmpty() ? TEXT("") : TEXT(", "), Pair.Value, Entry ? *Entry->DisplayName.ToString() : *Pair.Key.ToString());
		}
		TellEveryone(FString::Printf(TEXT("Dünün açığı bugünün kotasına eklendi: %s."), *Parts), ENotifySeverity::Warning);
	}
	SaveIslandNow(); // F6-02: every morning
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
	const float QuotaScale = URocketYardScalingLibrary::GetQuotaMultiplier(URocketYardScalingLibrary::GetTeamSize(this))
		* URocketYardScalingLibrary::GetDayQuotaMultiplier(GetQuotaDayScaling(), IslandState->CurrentDay) * QuotaToolMultiplier;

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
			FResourceQuotaEntry Entry;
			Entry.ResourceId = Row->ResourceId;
			Entry.DisplayName = Row->DisplayName;
			Entry.CurrentAmount = 0;
			Entry.TargetAmount = FMath::Max(1, FMath::RoundToInt(static_cast<float>(Row->BaseTargetAmount) * QuotaScale));
			if (const int32* Carried = CarriedDeficit.Find(Entry.ResourceId))
			{
				// F6-02: yesterday's missing amount, at most CarryOverCapFraction of today's own target
				Entry.TargetAmount += FMath::Min(*Carried, FMath::RoundToInt(Entry.TargetAmount * FMath::Max(0.f, GetQuotaPenalty().CarryOverCapFraction)));
			}
			TotalTarget += Entry.TargetAmount;
			IslandState->DailyQuotas.Add(Entry);
		}
	}
	else
	{
		auto Scaled = [QuotaScale](int32 Val) { return FMath::Max(1, FMath::RoundToInt(static_cast<float>(Val) * QuotaScale)); };
		IslandState->DailyQuotas.Add({ FName(TEXT("Wood")), FText::FromString(TEXT("Odun")), 0, Scaled(60) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Stone")), FText::FromString(TEXT("Taş")), 0, Scaled(30) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Hay")), FText::FromString(TEXT("Mısır")), 0, Scaled(48) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Fish")), FText::FromString(TEXT("Balık")), 0, Scaled(22) });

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

	const FName Resource = GetQuotaResource(ResourceId);
	for (FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
	{
		if (Entry.ResourceId == Resource)
		{
			Entry.CurrentAmount = FMath::Min(Entry.TargetAmount, Entry.CurrentAmount + Amount);
			RecountQuota();
			return;
		}
	}

	// Surrendered valuables and the like: credit them wherever the quota lacks most
	AddDailyQuotaProgress(Amount);
}

bool AGM_PrisonIsland::IsQuotaItem(FName ItemId) const
{
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	const FName Resource = GetQuotaResource(ItemId);
	return IslandState && IslandState->DailyQuotas.ContainsByPredicate([Resource](const FResourceQuotaEntry& Entry) { return Entry.ResourceId == Resource; });
}

int32 AGM_PrisonIsland::GetRemainingQuota(FName ItemId) const
{
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (IslandState && IslandState->CurrentPhase != EDayPhase::Night && !IslandState->IsPreGame()) // G-170: nor before the first day
	{
		const FName Resource = GetQuotaResource(ItemId);
		for (const FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
		{
			if (Entry.ResourceId == Resource)
			{
				return FMath::Max(0, Entry.TargetAmount - Entry.CurrentAmount);
			}
		}
	}
	return 0;
}

bool AGM_PrisonIsland::AdminCompleteQuota()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState || IslandState->CurrentPhase == EDayPhase::Night)
	{
		return false;
	}
	for (FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
	{
		Entry.CurrentAmount = Entry.TargetAmount;
	}
	RecountQuota();
	return true;
}

void AGM_PrisonIsland::RecountQuota()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	const bool bWasComplete = IslandState->DailyQuotaCurrent >= IslandState->DailyQuotaTarget;
	const FRYEconomyRow& Economy = FRYEconomyRow::Get();
	IslandState->DailyQuotaCurrent = 0;
	for (FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
	{
		IslandState->DailyQuotaCurrent += Entry.CurrentAmount;
		// G-172: each of the goods pays as soon as it is full, so the first better tool does not have to wait for the evening
		if (!Entry.bPaid && Entry.CurrentAmount >= Entry.TargetAmount && IslandState->CurrentPhase != EDayPhase::Night)
		{
			Entry.bPaid = true;
			for (TActorIterator<ACH_Prisoner> It(GetWorld()); It; ++It)
			{
				if (UCOMP_PrisonerStash* Stash = It->GetStashComponent())
				{
					Stash->AddPersonalCoins(Economy.QuotaGoodPay);
					RYStats::Add(*It, ERYStat::Earned, Economy.QuotaGoodPay); // G-173
				}
			}
			TellEveryone(FString::Printf(TEXT("%s kotası doldu! Herkese $%d."), *Entry.DisplayName.ToString(), Economy.QuotaGoodPay), ENotifySeverity::Success);
		}
	}
	IslandState->OnDailyQuotasUpdated.Broadcast(IslandState->DailyQuotas);
	IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);

	if (!bWasComplete && IslandState->DailyQuotaCurrent >= IslandState->DailyQuotaTarget)
	{
		TellEveryone(FString::Printf(TEXT("Günlük kota doldu! Gece yoklamasında herkese $%d daha."), Economy.QuotaNightPay), ENotifySeverity::Success);
	}
}

void AGM_PrisonIsland::AddDailyQuotaProgress(int32 Amount)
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

	for (int32 Left = Amount; Left > 0; --Left)
	{
		FResourceQuotaEntry* MostLacking = nullptr;
		for (FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
		{
			const int32 Missing = Entry.TargetAmount - Entry.CurrentAmount;
			if (Missing > 0 && (!MostLacking || Missing > MostLacking->TargetAmount - MostLacking->CurrentAmount))
			{
				MostLacking = &Entry;
			}
		}
		if (!MostLacking)
		{
			break;
		}
		MostLacking->CurrentAmount += 1;
	}
	RecountQuota();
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

void AGM_PrisonIsland::PickNightBoats(int32 NightsSinceBlackMarket, int32 NightsSinceCasino, TArray<FName>& OutIds, TArray<FText>& OutNames)
{
	OutIds.Reset();
	OutNames.Reset();

	struct FCandidate { FName Id; FText Name; float Weight; };
	TArray<FCandidate> Traders;
	if (NightBoatsTable)
	{
		TArray<FNightBoatRow*> Rows;
		NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("PickNightBoats"), Rows);
		for (const FNightBoatRow* Row : Rows)
		{
			// F5-02: a row without a BoatId (or weight 0) never comes; rows of the same boat add up
			if (!Row || Row->BoatId.IsNone() || Row->SpawnWeight <= 0.f)
			{
				continue;
			}
			if (FCandidate* Same = Traders.FindByPredicate([Row](const FCandidate& C) { return C.Id == Row->BoatId; }))
			{
				Same->Weight += Row->SpawnWeight;
			}
			else
			{
				Traders.Add({ Row->BoatId, Row->BoatDisplayName, Row->SpawnWeight });
			}
		}
	}
	if (Traders.Num() == 0)
	{
		// No table: the four traders, alike
		Traders.Add({ FName(TEXT("Mafia")), FText::FromString(TEXT("Mafya Teknesi")), 1.f });
		Traders.Add({ FName(TEXT("Dancer")), FText::FromString(TEXT("Dansöz Teknesi")), 1.f });
		Traders.Add({ FName(TEXT("Stoner")), FText::FromString(TEXT("Hippi Teknesi")), 1.f });
		Traders.Add({ FName(TEXT("Drunkard")), FText::FromString(TEXT("Alkolik Teknesi")), 1.f });
	}

	TArray<FCandidate> Pool = Traders;
	const FCandidate Market{ AGS_IslandState::BlackMarketBoatId(), FText::FromString(TEXT("Kara Borsa")), FMath::Max(0.f, BlackMarketSpawnWeight) };
	const bool bForceMarket = MaxNightsWithoutBlackMarket >= 0 && NightsSinceBlackMarket >= MaxNightsWithoutBlackMarket;
	bool bMarket = false;
	if (bForceMarket)
	{
		bMarket = true;
	}
	else if (Market.Weight > 0.f)
	{
		Pool.Add(Market);
	}
	const FCandidate Casino{ AGS_IslandState::CasinoBoatId(), FText::FromString(TEXT("Kumar Gemisi")), FMath::Max(0.f, CasinoSpawnWeight) };
	// G-107: the casino's turn; a weight of 0 still keeps it away for good
	const bool bForceCasino = !bMarket && Casino.Weight > 0.f && NightsSinceCasino >= MaxNightsWithoutCasino;
	if (!bMarket && !bForceCasino && Casino.Weight > 0.f)
	{
		Pool.Add(Casino);
	}
	// G-09: boats that can not come on the same night as the one just picked
	const auto DropRivals = [&Pool, &Market, &Casino](FName Id)
	{
		const FName Club(TEXT("Dancer"));
		Pool.RemoveAll([&](const FCandidate& C)
		{
			return (Id == Casino.Id && (C.Id == Market.Id || C.Id == Club)) || (C.Id == Casino.Id && (Id == Market.Id || Id == Club));
		});
	};

	const int32 Wanted = FMath::Clamp(BoatsPerNight, 1, FMath::Min(ABoatRouteActor::NumBerths, Traders.Num() + 1)); // G-28: the pier has two berths
	TArray<FCandidate> Picked;
	if (bForceCasino)
	{
		Picked.Add(Casino);
		DropRivals(Casino.Id);
	}
	while (Picked.Num() + (bMarket ? 1 : 0) < Wanted && Pool.Num() > 0)
	{
		float Total = 0.f;
		for (const FCandidate& C : Pool)
		{
			Total += C.Weight;
		}
		float Roll = NightBoatRng.FRandRange(0.f, Total);
		int32 Index = Pool.Num() - 1;
		for (int32 k = 0; k < Pool.Num(); ++k)
		{
			if (Roll < Pool[k].Weight)
			{
				Index = k;
				break;
			}
			Roll -= Pool[k].Weight;
		}
		const FCandidate Chosen = Pool[Index];
		if (Chosen.Id == Market.Id)
		{
			bMarket = true;
		}
		else
		{
			Picked.Add(Chosen);
		}
		Pool.RemoveAt(Index);
		DropRivals(Chosen.Id);
	}

	for (const FCandidate& C : Picked)
	{
		OutIds.Add(C.Id);
		OutNames.Add(C.Name);
	}
	if (bMarket)
	{
		OutIds.Add(Market.Id);
		OutNames.Add(Market.Name);
	}
}

TArray<FName> AGM_PrisonIsland::Debug_SimulateNightBoats(int32 Nights)
{
	TArray<FName> Out;
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	int32 Since = IslandState ? IslandState->NightsSinceBlackMarket : 1;
	int32 SinceCasino = IslandState ? IslandState->NightsSinceCasino : 0;
	for (int32 i = 0; i < FMath::Clamp(Nights, 0, 100000); ++i)
	{
		TArray<FName> Ids;
		TArray<FText> Names;
		PickNightBoats(Since, SinceCasino, Ids, Names);
		Since = Ids.Contains(AGS_IslandState::BlackMarketBoatId()) ? 0 : Since + 1;
		SinceCasino = Ids.Contains(AGS_IslandState::CasinoBoatId()) ? 0 : SinceCasino + 1;
		for (int32 k = 0; k < BoatsPerNight; ++k)
		{
			Out.Add(Ids.IsValidIndex(k) ? Ids[k] : NAME_None);
		}
	}
	return Out;
}

void AGM_PrisonIsland::SelectNightBoat()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	if (!IslandState)
	{
		return;
	}

	// G-02: two boats every night; the black market at most every other night (MaxNightsWithoutBlackMarket)
	TArray<FName> Ids;
	TArray<FText> Names;
	PickNightBoats(IslandState->NightsSinceBlackMarket, IslandState->NightsSinceCasino, Ids, Names);
	const bool bMarket = Ids.Contains(AGS_IslandState::BlackMarketBoatId());
	IslandState->NightsSinceBlackMarket = bMarket ? 0 : IslandState->NightsSinceBlackMarket + 1;
	IslandState->NightsSinceCasino = Ids.Contains(AGS_IslandState::CasinoBoatId()) ? 0 : IslandState->NightsSinceCasino + 1;
	IslandState->ActiveNightBoatIds = Ids;

	FName FirstTrader = NAME_None;
	TArray<FString> Parts;
	for (int32 k = 0; k < Ids.Num(); ++k)
	{
		if (FirstTrader.IsNone() && Ids[k] != AGS_IslandState::BlackMarketBoatId() && Ids[k] != AGS_IslandState::CasinoBoatId())
		{
			FirstTrader = Ids[k];
		}
		Parts.Add(Names[k].ToString());
	}
	IslandState->ActiveNightBoatId = FirstTrader;
	IslandState->ActiveNightBoatName = FText::FromString(FString::Join(Parts, TEXT(" + ")));
	UE_LOG(LogTemp, Log, TEXT("[G-02] night %d boats: %s"), IslandState->CurrentDay, *FString::Join(Parts, TEXT(", ")));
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
		IslandState->DayDuration = DayDuration;
		IslandState->EveningBridgeDuration = EveningBridgeDuration;
		IslandState->NightDuration = NightDuration;
		IslandState->SetPhaseTimeRemaining(GetDurationForPhase(NewPhase));
		IslandState->bPirateBoatPresent = (NewPhase == EDayPhase::Night);
		// G-02: the black market comes only on the nights it is one of the boats
		IslandState->bBlackMarketShipDocked = NewPhase == EDayPhase::Night && IslandState->IsBoatTonight(AGS_IslandState::BlackMarketBoatId());
		RefreshTraders(NewPhase);
		IslandState->bYardFree = NewPhase == EDayPhase::Night && IslandState->IsQuotaComplete(); // G-127: the doors and the guard go by it
		IslandState->OnPhaseChanged.Broadcast(NewPhase);

		if (NewPhase == EDayPhase::Night)
		{
			EvaluateDailyQuota();
			RunNightRollCall();
			for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
			{
				It->ServerSendOrders(); // G-217: the helicopter
			}
		}
	}

	BP_OnPhaseStarted(NewPhase);
}
