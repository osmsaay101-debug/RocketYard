#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/RYCameraManager.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/WorkNodeBase.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerState.h"

#include "TimerManager.h"

APC_PrisonerController::APC_PrisonerController()
{
	PlayerCameraManagerClass = ARYCameraManager::StaticClass(); // G-74
}

void APC_PrisonerController::OfferContrabandFind(const FInventoryItemData& FoundItem, AActor* SourceActor)
{
	if (!HasAuthority())
	{
		return;
	}

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	ExpirePendingContrabandFinds();

	RocketYardSessions::FPendingContrabandFind Entry;
	Entry.Item = FoundItem;
	const int32 OfferId = PendingContrabandFinds.Create(this, SourceActor, Now, 0.0, 30.0, MoveTemp(Entry));

	if (UWorld* World = GetWorld())
	{
		World->GetTimerManager().SetTimer(
			ContrabandExpireTimerHandle,
			this,
			&APC_PrisonerController::ExpirePendingContrabandFinds,
			30.5f,
			false);
	}

	Client_OpenContrabandChoiceUI(OfferId, FoundItem);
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
		Prisoner->GetStashComponent()->ReduceSuspicion(20.f);
		if (AGM_PrisonIsland* GM = GetWorld()->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AddResourceToQuota(Item.ItemId, FMath::Max(1, Item.QuotaValue));
		}
		Client_ShowStatusMessage(FText::FromString(bTimedOut
			? TEXT("Secim suresi doldu: esya otomatik gardiyana teslim edildi (-Suphe, +Kota).")
			: TEXT("Degerli esya gardiyana teslim edildi (-Suphe, +Kota).")), ENotifySeverity::Success);
	}
	else
	{
		UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		const bool bFits = Stash->HasRoomFor(Item);
		Stash->AddContrabandItem(Item); // G-77: a full belt bag lets it fall and says so
		if (bFits)
		{
			Stash->AddSuspicion(10.f);
			Client_ShowStatusMessage(FText::FromString(TEXT("Esya calindi, artik bel cantanda!")), ENotifySeverity::Success);
		}
	}
}

void APC_PrisonerController::Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem)
{
	BP_OnOpenContrabandChoiceUI(OfferId, FoundItem);
}

void APC_PrisonerController::Client_OpenPirateHaggleUI_Implementation(AActor* PirateBoatActor, int32 BaseOffer)
{
	BP_OnOpenPirateHaggleUI(PirateBoatActor, BaseOffer);
}

void APC_PrisonerController::Client_OpenBlackMarketUI_Implementation(AActor* MarketShipActor)
{
	BP_OnOpenBlackMarketUI(MarketShipActor);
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
		Client_MiniGameFeedback(TEXT("Masadan uzaklastin veya soklandin."), false, true);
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

	ExpirePendingContrabandFinds();

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	RocketYardSessions::FPendingContrabandFind* FoundPtr = nullptr;
	const RocketYardSessions::ERejectReason Reason = PendingContrabandFinds.Validate(OfferId, this, nullptr, Now, FoundPtr);
	if (Reason != RocketYardSessions::ERejectReason::None)
	{
		Client_ShowStatusMessage(FText::FromString(RocketYardSessions::RejectReasonToTurkish(Reason)), ENotifySeverity::Warning);
		return;
	}

	RocketYardSessions::FPendingContrabandFind Consumed;
	if (!PendingContrabandFinds.Consume(OfferId, Consumed))
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Bu teklif zaten kullanildi.")), ENotifySeverity::Warning);
		return;
	}

	ResolveContrabandFindInternal(Consumed.Item, bHandOverToGuard, false);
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

void APC_PrisonerController::Server_SellToNightBoat_Implementation(APirateBoatBase* BoatActor, bool bSendToSharedVault, float RequestedMarkupPercent)
{
	HandleBoatSale(BoatActor, nullptr, bSendToSharedVault, RequestedMarkupPercent);
}

void APC_PrisonerController::Server_SellItemsToNightBoat_Implementation(APirateBoatBase* BoatActor, const TArray<FBoatSaleLine>& Lines, bool bSendToSharedVault, float RequestedMarkupPercent)
{
	HandleBoatSale(BoatActor, &Lines, bSendToSharedVault, RequestedMarkupPercent);
}

void APC_PrisonerController::HandleBoatSale(APirateBoatBase* BoatActor, const TArray<FBoatSaleLine>* Lines, bool bSendToSharedVault, float RequestedMarkupPercent)
{
	// Who: this prisoner's own controller and pawn. How far: aboard the boat and within 5 m of the trader, measured by the
	// server. How often: one haggle per 0.4 s.
	APawn* MyPawn = GetPawn();
	if (!BoatActor || !MyPawn || !BoatActor->bIsPresent)
	{
		return;
	}
	if (FVector::Dist(MyPawn->GetActorLocation(), BoatActor->GetActorLocation()) > 500.f || !BoatActor->Voyage->IsAboard(MyPawn))
	{
		return;
	}
	const double Now = GetWorld()->GetTimeSeconds();
	if (Now - LastBoatSaleTime < 0.4)
	{
		return;
	}
	LastBoatSaleTime = Now;

	int32 FinalPrice = 0;
	const bool bSold = Lines
		? BoatActor->SellItemsToBoat(this, *Lines, bSendToSharedVault, RequestedMarkupPercent, FinalPrice)
		: BoatActor->SellStashToBoat(this, bSendToSharedVault, RequestedMarkupPercent, FinalPrice);
	if (bSold)
	{
		const FString TargetDest = bSendToSharedVault ? TEXT("Ortak Kasaya") : TEXT("Kişisel Cebine");
		Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Satış tamamlandı: $%d %s eklendi!"), FinalPrice, *TargetDest)), ENotifySeverity::Success);
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(BoatActor->GetPatienceFor(PlayerState) <= 0.f
			? TEXT("Kaptan seninle pazarliktan bikti, bu gece senden mal almiyor!")
			: (BoatActor->CalculateTotalStashOffer(Cast<ACH_Prisoner>(MyPawn)) > 0
				? TEXT("Kaptan teklifi reddetti! Daha dusuk zam iste ya da zulanda olani sec.")
				: TEXT("Gizli zulanda satilacak kacak mal yok."))), ENotifySeverity::Warning);
	}
}

void APC_PrisonerController::Server_BuyBlackMarketItem_Implementation(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault)
{
	APawn* MyPawn = GetPawn();
	if (!MarketShip || !MyPawn || FVector::Dist(MyPawn->GetActorLocation(), MarketShip->GetActorLocation()) > 500.f || !MarketShip->Voyage->IsAboard(MyPawn))
	{
		return;
	}

	if (MarketShip->PurchaseFromBlackMarket(this, ItemId, bUseSharedVault))
	{
		Client_ShowStatusMessage(FText::FromString(ItemId == ABlackMarketShipBase::RocketChairId ? TEXT("Sandalye alindi! Roketin yaninda duruyor, iceri tasiyip bagla.")
			: ARocketSiteBase::GetPartNumber(ItemId) > 0 ? TEXT("Roket parcasi alindi! Roketin yaninda, montaj tezgahinda tak.")
			: ItemId == ABlackMarketShipBase::SoilVacuumId ? TEXT("Toprak supurgesi alindi! [5] ile eline al, madende sol tiki basili tut.")
			: ItemId == ABlackMarketShipBase::ChainSawId ? TEXT("Elektrikli testere alindi! [6] ile eline al, agacin yaninda sol tiki basili tut.")
			: ItemId == ABlackMarketShipBase::SickleId ? TEXT("Orak alindi! [7] ile eline al, misir tarlasinda sol tiki basili tut. Sepetin varsa sirtina takilir.")
			: ItemId == ABlackMarketShipBase::FishingNetId ? TEXT("Balik agi alindi! [8] ile eline al, deniz kenarinda sol tiki basili tut ve birak. Balik girince basili tutup cek.")
			: TEXT("Kara Borsa'dan ürün satın alındı!")), ENotifySeverity::Success);
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Satin alinamadi: para yetmiyor ya da bu esya zaten sende var.")), ENotifySeverity::Warning);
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
