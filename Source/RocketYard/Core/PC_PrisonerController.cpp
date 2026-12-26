#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/PS_Prisoner.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYCameraManager.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/WorkNodeBase.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/RYGuardDirectorSubsystem.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/GuardRules.h"
#include "AI_And_Events/COMP_Trader.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerState.h"

#include "TimerManager.h"

APC_PrisonerController::APC_PrisonerController()
{
	PlayerCameraManagerClass = ARYCameraManager::StaticClass(); // G-74
}

void APC_PrisonerController::OfferContrabandFind(const FInventoryItemData& FoundItem, AActor* /*SourceActor*/)
{
	if (!HasAuthority())
	{
		return;
	}

	// G-106: no 2D choice popup. The item goes straight into the hidden stash (or drops if full),
	// and nearby/seeing guards react in 3 tiers (clean / suspicious+frisk / caught red-handed).
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	if (!Prisoner || !Stash)
	{
		return;
	}

	const bool bFits = Stash->HasRoomFor(FoundItem);
	Stash->AddContrabandItem(FoundItem);
	if (bFits)
	{
		URYGuardDirectorSubsystem::EvaluateContrabandPocket(GetWorld(), Prisoner, FoundItem);
	}
}

void APC_PrisonerController::OfferContrabandChoice(const FInventoryItemData& FoundItem, AActor* SourceActor)
{
	UWorld* World = GetWorld();
	if (!HasAuthority() || !World || !GetPawn())
	{
		return;
	}
	RocketYardSessions::FPendingContrabandFind Find;
	Find.Item = FoundItem;
	Find.Place = SourceActor ? SourceActor->GetActorLocation() : GetPawn()->GetActorLocation();
	const int32 OfferId = PendingContrabandFinds.Create(this, SourceActor, World->GetTimeSeconds(), 0.0, FindOfferSeconds, MoveTemp(Find));
	World->GetTimerManager().SetTimer(ContrabandExpireTimerHandle, this, &APC_PrisonerController::ExpirePendingContrabandFinds, 0.5f, true);
	Client_OpenContrabandChoiceUI(OfferId, FoundItem);
}

void APC_PrisonerController::KeepOpenFinds()
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (!HasAuthority() || !Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}
	for (const RocketYardSessions::FPendingContrabandFind& Find : PendingContrabandFinds.PruneExpired(TNumericLimits<double>::Max()))
	{
		Prisoner->GetStashComponent()->AddContrabandItem(Find.Item);
	}
}

void APC_PrisonerController::ExpirePendingContrabandFinds()
{
	if (!HasAuthority() || !GetWorld())
	{
		return;
	}

	const double Now = GetWorld()->GetTimeSeconds();
	const TArray<RocketYardSessions::FPendingContrabandFind> Expired = PendingContrabandFinds.PruneExpired(Now);
	for (const RocketYardSessions::FPendingContrabandFind& Find : Expired)
	{
		ResolveContrabandFindInternal(Find.Item, true, true);
		Client_CloseContrabandChoice(Find.Meta.SessionId);
	}
	if (PendingContrabandFinds.Num() == 0)
	{
		GetWorldTimerManager().ClearTimer(ContrabandExpireTimerHandle);
	}
}

void APC_PrisonerController::ResolveContrabandFindInternal(const FInventoryItemData& Item, bool bHandOverToGuard, bool bTimedOut)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}

	if (bHandOverToGuard)
	{
		Prisoner->GetStashComponent()->ReduceSuspicion(FGuardRulesRow::Get().FindRelief);
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddResourceToQuota(Item.ItemId, FMath::Max(1, Item.QuotaValue));
		}
		Client_ShowStatusMessage(FText::FromString(bTimedOut
			? TEXT("Seçim süresi doldu: eşya otomatik gardiyana teslim edildi (-Şüphe, +Kota).")
			: TEXT("Değerli eşya gardiyana teslim edildi (-Şüphe, +Kota).")), ENotifySeverity::Success);
	}
	else
	{
		OfferContrabandFind(Item); // G-174: into the bag as every other find (G-106: what a guard makes of it depends on what he sees)
	}
}

void APC_PrisonerController::Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem)
{
	BP_OnOpenContrabandChoiceUI(OfferId, FoundItem);
}

void APC_PrisonerController::Client_OpenTradeUI_Implementation(AActor* Ship)
{
	// The window lives in the K2 controller
}

void APC_PrisonerController::Client_OpenRocketAssemblyUI_Implementation(ARocketSiteBase* RocketSite)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Client_OpenRocketLaunchConfirm_Implementation(ARocketSiteBase* RocketSite)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Client_OpenPickBench_Implementation()
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Server_ConfirmRocketLaunch_Implementation(ARocketSiteBase* RocketSite)
{
	if (RocketSite)
	{
		RocketSite->ConfirmLaunch(this);
	}
}

void APC_PrisonerController::Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Client_CloseMiniGame_Implementation(APrisonMiniGameActor* Source)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Server_MiniGameInput_Implementation(APrisonMiniGameActor* Source, int32 Value)
{
	if (!Source)
	{
		return;
	}
	if (Source->CanPlay(this))
	{
		Source->HandleInput(this, Value);
	}
	else if (Value >= 0)
	{
		Client_MiniGameFeedback(TEXT("Masadan uzaklaştın veya şoklandın."), false, true);
	}
}

void APC_PrisonerController::Client_ShowStatusMessage_Implementation(const FText& Message, ENotifySeverity Severity)
{
	BP_OnShowStatusMessage(Message);
}

void APC_PrisonerController::Client_ShowWorkProgress_Implementation(const FText& Label, float Fraction)
{
	// The HUD lives in the K2 controller
}

void APC_PrisonerController::Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason)
{
	BP_OnMatchEnded(bEscaped, Reason);
}

void APC_PrisonerController::Server_SubmitContrabandChoice_Implementation(int32 OfferId, bool bHandOverToGuard)
{
	if (!HasAuthority())
	{
		return;
	}

	// Who: the controller's own player, for an offer made to him that still stands. How far and how often: below (G-174)
	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	const ACH_Prisoner* Me = Cast<ACH_Prisoner>(GetPawn());
	if (!Me || Me->IsTased() || Now - LastFindAnswer < 0.25)
	{
		return;
	}
	LastFindAnswer = Now;
	ExpirePendingContrabandFinds();

	RocketYardSessions::FPendingContrabandFind* FoundPtr = nullptr;
	const RocketYardSessions::ERejectReason Reason = PendingContrabandFinds.Validate(OfferId, this, nullptr, Now, FoundPtr);
	if (Reason != RocketYardSessions::ERejectReason::None)
	{
		Client_ShowStatusMessage(FText::FromString(RocketYardSessions::RejectReasonToTurkish(Reason)), ENotifySeverity::Warning);
		Client_CloseContrabandChoice(OfferId);
		return;
	}
	if (FVector::Dist2D(Me->GetActorLocation(), FoundPtr->Place) > FindOfferReach)
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Çok uzaklaştın, eşyanın yanına dön.")), ENotifySeverity::Warning);
		return; // the offer stands
	}

	RocketYardSessions::FPendingContrabandFind Consumed;
	if (!PendingContrabandFinds.Consume(OfferId, Consumed))
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Bu teklif zaten kullanıldı.")), ENotifySeverity::Warning);
		return;
	}

	ResolveContrabandFindInternal(Consumed.Item, bHandOverToGuard, false);
	Client_CloseContrabandChoice(OfferId);
}

void APC_PrisonerController::Client_CloseContrabandChoice_Implementation(int32 OfferId)
{
	// The strip lives in the K2 controller
}

void APC_PrisonerController::Server_CompleteWorkNode_Implementation(AWorkNodeBase* WorkNode, int32 SessionId)
{
	APawn* MyPawn = GetPawn();
	if (!WorkNode || !MyPawn)
	{
		return;
	}

	if (FVector::Dist(MyPawn->GetActorLocation(), WorkNode->GetActorLocation()) > 450.f)
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Is noktasindan cok uzaklastin.")), ENotifySeverity::Warning);
		return;
	}

	WorkNode->CompleteWorkMiniGame(this, SessionId);
}

void APC_PrisonerController::Server_CancelWorkNode_Implementation(AWorkNodeBase* WorkNode)
{
	if (WorkNode)
	{
		WorkNode->CancelWorkSession(this);
	}
}

bool APC_PrisonerController::IsAtTrader(const AActor* Ship) const
{
	const APawn* MyPawn = GetPawn();
	const UCOMP_BoatVoyage* Voyage = Ship ? Ship->FindComponentByClass<UCOMP_BoatVoyage>() : nullptr;
	return MyPawn && Voyage && FVector::Dist(MyPawn->GetActorLocation(), Ship->GetActorLocation()) <= 500.f && Voyage->IsAboard(MyPawn);
}

void APC_PrisonerController::Server_OfferSale_Implementation(AActor* Ship, FName ItemId, int32 Quantity, int32 Asked, bool bToVault)
{
	// Who: this prisoner's own controller, from his own bag. How far: IsAtTrader. How often: one offer per 0.4 s, and every "no"
	// costs patience, an absurd one the price too (UCOMP_Trader)
	UCOMP_Trader* Trader = IsAtTrader(Ship) ? Ship->FindComponentByClass<UCOMP_Trader>() : nullptr;
	const double Now = GetWorld()->GetTimeSeconds();
	if (!Trader || Now - LastSaleTime < 0.4)
	{
		return;
	}
	LastSaleTime = Now;

	int32 Paid = 0;
	const ERYSaleAnswer Answer = Trader->Offer(this, ItemId, Quantity, Asked, bToVault, Paid);
	Trader->Multicast_React(Answer); // G-167
	switch (Answer)
	{
	case ERYSaleAnswer::Sold:
		Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Anlaştık! $%d %s girdi."), Paid, bToVault ? TEXT("kasaya") : TEXT("cebine"))), ENotifySeverity::Success);
		break;
	case ERYSaleAnswer::TooDear:
		Client_ShowStatusMessage(FText::FromString(TEXT("Çok pahalı, bu fiyata almam.")), ENotifySeverity::Warning);
		break;
	case ERYSaleAnswer::Offended:
		Client_ShowStatusMessage(FText::FromString(Trader->GetStrikes(ItemId) > 1 ? TEXT("Hâlâ mı? Fiyatı daha da kırdım!") : TEXT("Dalga mı geçiyorsun? Şimdi fiyatı kırdım!")), ENotifySeverity::Warning);
		break;
	case ERYSaleAnswer::NotThis:
		Client_ShowStatusMessage(FText::FromString(TEXT("Yeter! Bu malı bu gece almıyorum.")), ENotifySeverity::Warning);
		break;
	case ERYSaleAnswer::FedUp:
		Client_ShowStatusMessage(FText::FromString(TEXT("Seninle pazarlıktan bıktım. Bu gece senden mal almıyorum!")), ENotifySeverity::Warning);
		break;
	default:
		Client_ShowStatusMessage(FText::FromString(TEXT("Satış olmadı.")), ENotifySeverity::Warning);
		break;
	}
}

void APC_PrisonerController::Server_BuyBlackMarketItem_Implementation(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault)
{
	if (!IsAtTrader(MarketShip))
	{
		return;
	}

	if (MarketShip->PurchaseFromBlackMarket(this, ItemId, bUseSharedVault))
	{
		Client_ShowStatusMessage(FText::FromString(ItemId == ABlackMarketShipBase::RocketChairId ? TEXT("Sandalye alındı! Roketin yanında duruyor, içeri taşıyıp bağla.")
			: ARocketSiteBase::GetPartNumber(ItemId) > 0 ? TEXT("Roket parçası alındı! Roketin yanında, montaj tezgahında tak.")
			: ItemId == ABlackMarketShipBase::SoilVacuumId ? TEXT("Toprak süpürgesi alındı! [5] ile eline al, madende sol tıkı basılı tut.")
			: ItemId == ABlackMarketShipBase::ChainSawId ? TEXT("Elektrikli testere alındı! [6] ile eline al, ağacın yanında sol tıkı basılı tut.")
			: ItemId == ABlackMarketShipBase::FishingNetId ? TEXT("Balık ağı alındı! [8] ile eline al, deniz kenarında sol tıkı basılı tut ve bırak. Balık girince basılı tutup çek.")
			: TEXT("Kara Borsa'dan ürün satın alındı!")), ENotifySeverity::Success);
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Satın alınamadı: para yetmiyor ya da bu eşya zaten sende var.")), ENotifySeverity::Warning);
	}
}

void APC_PrisonerController::BeginPlay()
{
	Super::BeginPlay();
	if (IsLocalController())
	{
		if (const FRYAvatar Own = FRYAvatarTables::LoadOwn(); Own.bSet)
		{
			Server_SetAvatar(Own); // G-161
		}
	}
}

void APC_PrisonerController::Server_SetAvatar_Implementation(const FRYAvatar& Look)
{
	const double Now = GetWorld()->GetTimeSeconds();
	APS_Prisoner* PS = GetPlayerState<APS_Prisoner>();
	if (!PS || Now - LastAvatarAt < 1.0)
	{
		return;
	}
	LastAvatarAt = Now;
	const FRYAvatar Clean = FRYAvatarTables::Clean(Look);
	if (!Clean.bSet)
	{
		return;
	}
	PS->Avatar = Clean;
	if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn()))
	{
		Prisoner->SetAvatar(Clean);
	}
}

void APC_PrisonerController::Server_SnitchOnPlayer_Implementation(APlayerState* TargetPlayer)
{
	if (!TargetPlayer || TargetPlayer == PlayerState)
	{
		return;
	}

	ACH_Prisoner* MyPrisoner = Cast<ACH_Prisoner>(GetPawn());
	ACH_Prisoner* TargetPrisoner = Cast<ACH_Prisoner>(TargetPlayer->GetPawn());
	if (!MyPrisoner || !TargetPrisoner || !MyPrisoner->GetStashComponent() || !TargetPrisoner->GetStashComponent())
	{
		return;
	}

	if (TargetPrisoner->GetStashComponent()->HasContraband())
	{
		MyPrisoner->GetStashComponent()->ResetSuspicion();
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddDailyQuotaProgress(5);
		}
		TargetPrisoner->GetStashComponent()->AddSuspicion(40.f);
		Client_ShowStatusMessage(FText::FromString(TEXT("İhbar başarılı: Şüphen sıfırlandı, +5 Kota!")), ENotifySeverity::Success);
	}
}
