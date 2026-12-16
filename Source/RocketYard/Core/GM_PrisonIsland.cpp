#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Core/PC_PrisonerController.h"
#include "UI/PC_PrisonerController_K2.h"
#include "Core/RocketYardScaling.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Activities/ArmWrestleTable.h"
#include "Activities/CookingSpot.h"
#include "Activities/DiceDealer.h"
#include "Activities/SolitaryCell.h"
#include "Activities/WashedBarrel.h"
#include "Engine/DataTable.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerState.h"
#include "Escape/RocketSiteBase.h"
#include "AI_And_Events/GuardShipBase.h"
#include "AI_And_Events/COMP_BoatVoyage.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "Player/COMP_Stamina.h"
#include "Core/PS_Prisoner.h"
#include "Core/RY_SaveGame.h"
#include "Core/RY_SaveSubsystem.h"
#include "Engine/GameInstance.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	// Fish meat is still fish to the kitchen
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
}

void AGM_PrisonIsland::InitGame(const FString& MapName, const FString& Options, FString& ErrorMessage)
{
	Super::InitGame(MapName, Options, ErrorMessage);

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
				OfflineRecords.Add(Rec.PlayerKey, Rec);
			}
			UE_LOG(LogTemp, Log, TEXT("RY save: loading day %d with %d prisoners"), PendingLoad->Day, PendingLoad->Players.Num());
		}
		else
		{
			UE_LOG(LogTemp, Warning, TEXT("RY save: asked to load but there is no readable save"));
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
			if (APC_PrisonerController* PC = Cast<APC_PrisonerController>(Prisoner->GetController()))
			{
				// a moment later: a joining client builds its HUD after the pawn arrives
				const FText Msg = FText::FromString(FString::Printf(TEXT("Tekrar hos geldin #%d! Paran, zulan ve suphen yerinde."), PS->PrisonerNumber));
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

void AGM_PrisonIsland::Logout(AController* Exiting)
{
	if (APS_Prisoner* PS = Exiting ? Exiting->GetPlayerState<APS_Prisoner>() : nullptr)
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
	URY_SaveGame* Save = NewObject<URY_SaveGame>(this);
	Save->SavedAt = FDateTime::Now();
	Save->Day = GS->CurrentDay;
	Save->SharedVaultCoins = GS->SharedVaultCoins;
	Save->RocketStage = GS->RocketStage;
	Save->RocketProgressPercent = GS->RocketProgressPercent;
	Save->RocketPartsOwned = GS->RocketPartsOwned;
	Save->QuotaFailStreak = GS->QuotaFailStreak;
	Save->CarriedDeficit = CarriedDeficit;
	for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
	{
		Save->RocketSeatCapacity = It->MaxSeatCapacity;
		break;
	}
	for (const APlayerState* PSBase : GS->PlayerArray)
	{
		if (const APS_Prisoner* PS = Cast<APS_Prisoner>(PSBase))
		{
			const ACH_Prisoner* Pawn = Cast<ACH_Prisoner>(PS->GetPawn());
			FRYPrisonerRecord Rec = PS->BuildRecord(Pawn ? Pawn->GetStashComponent() : nullptr);
			Rec.OfflineSince = 0.0;
			Save->Players.Add(Rec);
		}
	}
	for (const TPair<FString, FRYPrisonerRecord>& Pair : OfflineRecords)
	{
		FRYPrisonerRecord Rec = Pair.Value;
		Rec.OfflineSince = 0.0;
		Save->Players.Add(Rec);
	}
	const bool bOk = Saves->WriteSave(Save);
	UE_LOG(LogTemp, Log, TEXT("RY save: day %d, vault $%d, rocket %d, %d prisoners -> %s"), Save->Day, Save->SharedVaultCoins,
		static_cast<int32>(Save->RocketStage), Save->Players.Num(), bOk ? TEXT("written") : TEXT("FAILED"));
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
	GS->RocketStage = PendingLoad->RocketStage;
	GS->RocketProgressPercent = PendingLoad->RocketProgressPercent;
	GS->RocketPartsOwned = PendingLoad->RocketPartsOwned;
	GS->QuotaFailStreak = PendingLoad->QuotaFailStreak;
	CarriedDeficit = PendingLoad->CarriedDeficit;
	for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
	{
		It->ApplyLoadedStage(PendingLoad->RocketStage, PendingLoad->RocketSeatCapacity);
	}
	InitializeDailyQuotas();
	GS->OnVaultUpdated.Broadcast(GS->SharedVaultCoins);
	GS->OnRocketProgressUpdated.Broadcast(GS->RocketStage, GS->RocketProgressPercent);
	ApplyEnergyCut();
	bLoadedFromSave = true;
	LoadedDay = GS->CurrentDay;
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
	if (Active >= Pen.AllInSolitaryLoseMinPlayers && Locked == Active)
	{
		EndMatchLost(FText::FromString(TEXT("Herkes ayni anda hucrede: kacis plani coktu. Mudur hepinizi ana cezaevine sevk etti.")));
	}
}

void AGM_PrisonIsland::BeginPlay()
{
	Super::BeginPlay();
	NightBoatRng.Initialize(FMath::Rand());
	ApplyPlayerCountScaling();
	InitializeDailyQuotas();
	SetupIslandActivities();
	ApplyPhaseState(EDayPhase::Day);
	ApplyLoadedSave(); // F6-02
}

void AGM_PrisonIsland::SetupIslandActivities()
{
	UWorld* World = GetWorld();
	int32 NumBoats = 0;
	for (TActorIterator<APirateBoatBase> It(World); It; ++It)
	{
		It->AssignBoat(NumBoats++);
	}
	if (NumBoats == 0)
	{
		return; // Test map without the island
	}

	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	SolitaryCell = World->SpawnActor<ASolitaryCell>(ASolitaryCell::StaticClass(), ASolitaryCell::DoorHinge, FRotator::ZeroRotator, Params);

	SpawnAt<ACookingSpot>(World, FVector(12150.f, -15750.f, 445.f), 0.f);  // Burn barrel in the dorm yard
	SpawnAt<ACookingSpot>(World, FVector(15580.f, -14760.f, 155.f), 0.f);  // Burn barrel at the head of the pier
	SpawnAt<AArmWrestleTable>(World, FVector(12650.f, -15350.f, 445.f), 0.f);
	SpawnAt<ADiceDealer>(World, FVector(17960.f, -15055.f, 155.f), 90.f);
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
		FVector(9000.f, -13400.f, 315.f), FVector(-8500.f, -9500.f, 458.f),
	};
	SpawnAt<AWashedBarrel>(World, Spots[FMath::RandHelper(UE_ARRAY_COUNT(Spots))], FMath::FRandRange(0.f, 360.f));
}

void AGM_PrisonIsland::RefreshTraders(EDayPhase Phase)
{
	const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	for (TActorIterator<APirateBoatBase> It(GetWorld()); It; ++It)
	{
		It->SetPresentTonight(Phase == EDayPhase::Night && It->GetBoatId() == IslandState->ActiveNightBoatId);
	}
	for (TActorIterator<ABlackMarketShipBase> It(GetWorld()); It; ++It)
	{
		It->SetDocked(IslandState->bBlackMarketShipDocked);
	}
	// F5-01: the guard ship brings the day shift in the morning and leaves when night falls
	for (TActorIterator<AGuardShipBase> It(GetWorld()); It; ++It)
	{
		if (Phase == EDayPhase::Day)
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
	const bool bComplete = IslandState->DailyQuotaCurrent >= IslandState->DailyQuotaTarget;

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
				Stash->AddPersonalCoins(QuotaRewardCash);
				Stash->ReduceSuspicion(20.f);
			}
			else
			{
				Stash->AddSuspicion(15.f);
			}
		}
	}
	TellEveryone(bComplete
		? FString::Printf(TEXT("Gunluk kota TAMAM! Herkese $%d ve -%%20 suphe."), QuotaRewardCash)
		: FString::Printf(TEXT("Kota tutmadi (%d/%d). Mudur kizgin: herkese +%%15 suphe. Eksik kalan yarina eklenecek."), IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget),
		bComplete ? ENotifySeverity::Success : ENotifySeverity::Danger);

	if (!bComplete)
	{
		const int32 Streak = IslandState->QuotaFailStreak;
		if (Pen.LoseStreak > 0 && Streak >= Pen.LoseStreak)
		{
			EndMatchLost(FText::FromString(FString::Printf(TEXT("Kota %d gun ust uste tutmadi. Mudur adayi kapatti, hepiniz ana cezaevine sevk edildiniz."), Streak)));
			return;
		}
		if (IslandState->NightBoatPayMultiplier < 1.f)
		{
			TellEveryone(FString::Printf(TEXT("Kota %d gundur tutmuyor: bu gece tekneler %%%d az odeyecek."), Streak,
				FMath::RoundToInt((1.f - IslandState->NightBoatPayMultiplier) * 100.f)), ENotifySeverity::Warning);
		}
		if (Pen.EnergyCutStreak > 0 && Streak >= Pen.EnergyCutStreak)
		{
			TellEveryone(FString::Printf(TEXT("Yarin herkesin enerjisi %%%d dusuk olacak (kota %d gundur tutmuyor)."),
				FMath::RoundToInt((1.f - Pen.EnergyCutMultiplier) * 100.f), Streak), ENotifySeverity::Warning);
		}
		if (Pen.LoseStreak > 0 && Streak == Pen.LoseStreak - 1)
		{
			TellEveryone(TEXT("SON UYARI: kota yarin da tutmazsa mudur adayi kapatacak!"), ENotifySeverity::Danger);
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
				PC->Client_ShowStatusMessage(FText::FromString(TEXT("YOKLAMADA YOKTUN! (+%30 suphe) Gardiyanlar seni ariyor.")), ENotifySeverity::Danger);
			}
		}
	}
}

bool AGM_PrisonIsland::IsInsideCellblock(const FVector& Location)
{
	return FMath::Abs(Location.X - 12150.f) < 620.f && FMath::Abs(Location.Y + 17140.f) < 1010.f;
}

bool AGM_PrisonIsland::IsOnDormIsland(const FVector& Location)
{
	return Location.X > 8780.f;
}

FVector AGM_PrisonIsland::GetDormWakeLocation() const
{
	return FVector(12150.f, -17200.f + FMath::FRandRange(-250.f, 250.f), 446.f + 96.f);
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
		// the targets follow the player count until the first delivery of day 1, or of the day a save opened on (F6-02)
		if ((IslandState->CurrentDay == 1 || IslandState->CurrentDay == LoadedDay) && IslandState->DailyQuotaCurrent == 0)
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
	IslandState->NightBoatPayMultiplier = 1.f;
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
		TellEveryone(TEXT("Yeni gun! Gece dalgalari kiyiya bir fici vurmus, bulan kapar."));
	}
	if (CarriedDeficit.Num() > 0)
	{
		FString Parts;
		for (const TPair<FName, int32>& Pair : CarriedDeficit)
		{
			Parts += FString::Printf(TEXT("%s+%d %s"), Parts.IsEmpty() ? TEXT("") : TEXT(", "), Pair.Value, *Pair.Key.ToString());
		}
		TellEveryone(FString::Printf(TEXT("Dunun acigi bugunun kotasina eklendi: %s."), *Parts), ENotifySeverity::Warning);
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
		const int32 DayOffset = IslandState->CurrentDay - 1;
		auto Scaled = [QuotaScale](int32 Val) { return FMath::Max(1, FMath::RoundToInt(static_cast<float>(Val) * QuotaScale)); };
		IslandState->DailyQuotas.Add({ FName(TEXT("Wood")), FText::FromString(TEXT("Odun")), 0, Scaled(50 + DayOffset * 10) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Stone")), FText::FromString(TEXT("Taş")), 0, Scaled(20 + DayOffset * 5) });
		IslandState->DailyQuotas.Add({ FName(TEXT("Hay")), FText::FromString(TEXT("Mısır")), 0, Scaled(30 + DayOffset * 5) });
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

int32 AGM_PrisonIsland::GetRemainingQuota(FName ItemId) const
{
	if (const AGS_IslandState* IslandState = GetGameState<AGS_IslandState>())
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

void AGM_PrisonIsland::RecountQuota()
{
	AGS_IslandState* IslandState = GetGameState<AGS_IslandState>();
	const bool bWasComplete = IslandState->DailyQuotaCurrent >= IslandState->DailyQuotaTarget;
	IslandState->DailyQuotaCurrent = 0;
	for (const FResourceQuotaEntry& Entry : IslandState->DailyQuotas)
	{
		IslandState->DailyQuotaCurrent += Entry.CurrentAmount;
	}
	IslandState->OnDailyQuotasUpdated.Broadcast(IslandState->DailyQuotas);
	IslandState->OnQuotaUpdated.Broadcast(IslandState->DailyQuotaCurrent, IslandState->DailyQuotaTarget);

	if (!bWasComplete && IslandState->DailyQuotaCurrent >= IslandState->DailyQuotaTarget)
	{
		TellEveryone(TEXT("Gunluk kota doldu! Odul gece yoklamasinda dagitilacak."), ENotifySeverity::Success);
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

bool AGM_PrisonIsland::PickNightBoat(FName& OutBoatId, FText& OutBoatName)
{
	if (!NightBoatsTable)
	{
		return false;
	}
	TArray<FNightBoatRow*> Rows;
	NightBoatsTable->GetAllRows<FNightBoatRow>(TEXT("PickNightBoat"), Rows);
	float Total = 0.f;
	for (const FNightBoatRow* Row : Rows)
	{
		Total += Row ? FMath::Max(0.f, Row->SpawnWeight) : 0.f;
	}
	if (Total <= 0.f)
	{
		return false;
	}
	float Roll = NightBoatRng.FRandRange(0.f, Total);
	const FNightBoatRow* Picked = nullptr;
	for (const FNightBoatRow* Row : Rows)
	{
		const float W = Row ? FMath::Max(0.f, Row->SpawnWeight) : 0.f;
		if (W <= 0.f)
		{
			continue;
		}
		Picked = Row;
		if (Roll < W)
		{
			break;
		}
		Roll -= W;
	}
	if (!Picked)
	{
		return false;
	}
	OutBoatId = Picked->BoatId;
	OutBoatName = Picked->BoatDisplayName;
	return true;
}

TArray<FName> AGM_PrisonIsland::Debug_SimulateNightBoats(int32 Nights)
{
	TArray<FName> Out;
	for (int32 i = 0; i < FMath::Clamp(Nights, 0, 100000); ++i)
	{
		FName Id;
		FText Name;
		Out.Add(PickNightBoat(Id, Name) ? Id : NAME_None);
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

	// F5-02: the night's boat is a weighted random pick (DT_NightBoats.SpawnWeight); a row without a BoatId means no boat
	FName BoatId;
	FText BoatName;
	if (PickNightBoat(BoatId, BoatName))
	{
		IslandState->ActiveNightBoatId = BoatId;
		IslandState->ActiveNightBoatName = BoatId.IsNone() ? FText::GetEmpty() : BoatName;
		UE_LOG(LogTemp, Log, TEXT("[F5-02] night %d boat: %s"), IslandState->CurrentDay, *BoatId.ToString());
		IslandState->OnNightBoatChanged.Broadcast(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
		return;
	}

	struct FDefaultBoat { FName Id; const TCHAR* Name; };
	static const FDefaultBoat DefaultBoats[] = {
		{ FName(TEXT("MafiaBoat")), TEXT("Mafya Teknesi") },
		{ FName(TEXT("DancerBoat")), TEXT("Dansöz Teknesi") },
		{ FName(TEXT("StonerBoat")), TEXT("Esrarkeş Teknesi") },
		{ FName(TEXT("AlcoholicBoat")), TEXT("Alkolik Teknesi") }
	};

	const int32 Index = NightBoatRng.RandRange(0, 3);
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
		IslandState->DayDuration = DayDuration;
		IslandState->EveningBridgeDuration = EveningBridgeDuration;
		IslandState->NightDuration = NightDuration;
		IslandState->SetPhaseTimeRemaining(GetDurationForPhase(NewPhase));
		IslandState->bPirateBoatPresent = (NewPhase == EDayPhase::Night);
		IslandState->bBlackMarketShipDocked = (NewPhase == EDayPhase::Day || NewPhase == EDayPhase::Night);
		RefreshTraders(NewPhase);
		IslandState->OnPhaseChanged.Broadcast(NewPhase);

		if (NewPhase == EDayPhase::Night)
		{
			EvaluateDailyQuota();
			RunNightRollCall();
		}
	}

	BP_OnPhaseStarted(NewPhase);
}
