#include "Core/PC_PrisonerController.h"
#include "Core/GM_PrisonIsland.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "WorkStations/WorkNodeBase.h"
#include "AI_And_Events/AI_GuardPatrol.h"
#include "AI_And_Events/BridgeDetectorGate.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "GameFramework/PlayerState.h"

void APC_PrisonerController::Client_OpenContrabandChoiceUI_Implementation(const FInventoryItemData& FoundItem)
{
	BP_OnOpenContrabandChoiceUI(FoundItem);
}

void APC_PrisonerController::Client_OpenDetectorMiniGame_Implementation()
{
	BP_OnOpenDetectorMiniGame();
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

void APC_PrisonerController::Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source)
{
	// The screen lives in the K2 controller
}

void APC_PrisonerController::Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose)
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

void APC_PrisonerController::Client_ShowStatusMessage_Implementation(const FText& Message)
{
	BP_OnShowStatusMessage(Message);
}

void APC_PrisonerController::Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason)
{
	BP_OnMatchEnded(bEscaped, Reason);
}

void APC_PrisonerController::Server_SubmitContrabandChoice_Implementation(const FInventoryItemData& Item, bool bHandOverToGuard)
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
		Client_ShowStatusMessage(FText::FromString(TEXT("Değerli eşya gardiyana teslim edildi (-Şüphe, +Kota).")));
	}
	else
	{
		Prisoner->GetStashComponent()->AddContrabandItem(Item);
		Prisoner->GetStashComponent()->AddSuspicion(10.f);
		Client_ShowStatusMessage(FText::FromString(TEXT("Eşya çalındı ve gizli zulaya eklendi!")));
	}
}

void APC_PrisonerController::Server_ReportDetectorResult_Implementation(bool bHitGreenSpot)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (!Prisoner || !Prisoner->GetStashComponent())
	{
		return;
	}

	// Trigger visual beacon + audio feedback on the nearest BridgeDetectorGate
	if (UWorld* World = GetWorld())
	{
		ABridgeDetectorGate* NearestGate = nullptr;
		float BestGateDistSq = TNumericLimits<float>::Max();
		for (TActorIterator<ABridgeDetectorGate> It(World); It; ++It)
		{
			const float DSq = FVector::DistSquared(Prisoner->GetActorLocation(), It->GetActorLocation());
			if (DSq < BestGateDistSq)
			{
				BestGateDistSq = DSq;
				NearestGate = *It;
			}
		}
		if (NearestGate)
		{
			NearestGate->NotifyScanResult(Prisoner, bHitGreenSpot);
		}
	}

	UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
	if (bHitGreenSpot)
	{
		if (Stash->SuspicionLevel >= 50.f)
		{
			Client_ShowStatusMessage(FText::FromString(FString::Printf(
				TEXT("Dedektorden gectin! Dikkat: Suphen yuksek (%%%d), gardiyanlar seni izliyor."),
				FMath::RoundToInt(Stash->SuspicionLevel))));
		}
		else
		{
			Client_ShowStatusMessage(FText::FromString(TEXT("Dedektorden fark edilmeden gectin!")));
		}
	}
	else
	{
		const int32 Confiscated = Stash->ConfiscateContraband();
		Stash->AddSuspicion(25.f);

		// Alert the nearest patrolling guard within 32m to rush the prisoner with taser!
		bool bGuardAlerted = false;
		if (UWorld* World = GetWorld())
		{
			AAI_GuardPatrol* NearestGuard = nullptr;
			float BestGuardDistSq = FMath::Square(3200.f);
			for (TActorIterator<AAI_GuardPatrol> It(World); It; ++It)
			{
				const float DSq = FVector::DistSquared(Prisoner->GetActorLocation(), It->GetActorLocation());
				if (DSq < BestGuardDistSq)
				{
					BestGuardDistSq = DSq;
					NearestGuard = *It;
				}
			}
			if (NearestGuard)
			{
				NearestGuard->ProvokeByPrisoner(Prisoner);
				bGuardAlerted = true;
			}
		}

		if (Confiscated > 0)
		{
			Client_ShowStatusMessage(FText::FromString(bGuardAlerted
				? TEXT("DEDEKTOR ALARMI! Kacak mallara el konuldu (+25% Suphe) - Gardiyan geliyor!")
				: TEXT("DEDEKTOR ALARMI! Kacak mallarina el konuldu (+25% Suphe)!")));
		}
		else
		{
			Client_ShowStatusMessage(FText::FromString(TEXT("Dedektor uyarisi! Suphen artti (+25%).")));
		}
	}
}

void APC_PrisonerController::Server_CompleteWorkNode_Implementation(AWorkNodeBase* WorkNode, bool bIsCoopAssisted)
{
	APawn* MyPawn = GetPawn();
	if (!WorkNode || !MyPawn)
	{
		return;
	}

	if (FVector::Dist(MyPawn->GetActorLocation(), WorkNode->GetActorLocation()) <= 400.f)
	{
		WorkNode->CompleteWorkMiniGame(this, bIsCoopAssisted);
	}
}

void APC_PrisonerController::Server_SellToNightBoat_Implementation(APirateBoatBase* BoatActor, bool bSendToSharedVault, float RequestedMarkupPercent)
{
	APawn* MyPawn = GetPawn();
	if (!BoatActor || !MyPawn || !BoatActor->bIsPresent)
	{
		return;
	}

	if (FVector::Dist(MyPawn->GetActorLocation(), BoatActor->GetActorLocation()) > 500.f)
	{
		return;
	}

	int32 FinalPrice = 0;
	if (BoatActor->SellStashToBoat(this, bSendToSharedVault, RequestedMarkupPercent, FinalPrice))
	{
		const FString TargetDest = bSendToSharedVault ? TEXT("Ortak Kasaya") : TEXT("Kişisel Cebine");
		Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Satış tamamlandı: $%d %s eklendi!"), FinalPrice, *TargetDest)));
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(BoatActor->CurrentPatience <= 0.f
			? TEXT("Kaptan pazarliktan bikti, bu gece senden mal almiyor!")
			: (BoatActor->CalculateTotalStashOffer(Cast<ACH_Prisoner>(MyPawn)) > 0
				? TEXT("Kaptan teklifi reddetti! Daha dusuk zam iste.")
				: TEXT("Gizli zulanda satilacak kacak mal yok."))));
	}
}

void APC_PrisonerController::Server_BuyBlackMarketItem_Implementation(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault)
{
	APawn* MyPawn = GetPawn();
	if (!MarketShip || !MyPawn || FVector::Dist(MyPawn->GetActorLocation(), MarketShip->GetActorLocation()) > 500.f)
	{
		return;
	}

	if (MarketShip->PurchaseFromBlackMarket(this, ItemId, bUseSharedVault))
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Kara Borsa'dan ürün satın alındı!")));
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Satin alinamadi: para yetmiyor ya da bu esya zaten sende var.")));
	}
}

void APC_PrisonerController::Server_CompleteRocketAssembly_Implementation(ARocketSiteBase* RocketSite, FName PartId)
{
	APawn* MyPawn = GetPawn();
	if (!RocketSite || !MyPawn || FVector::Dist(MyPawn->GetActorLocation(), RocketSite->GetActorLocation()) > 500.f)
	{
		return;
	}

	if (RocketSite->CompleteAssemblyStep(this, PartId))
	{
		Client_ShowStatusMessage(FText::FromString(RocketSite->GetNextPartId().IsNone()
			? FString(TEXT("ROKET HAZIR! Konsola basip binebilirsiniz."))
			: FString::Printf(TEXT("Parca takildi! Siradaki: %s"), *ARocketSiteBase::GetPartLabel(RocketSite->GetNextPartId()))));
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(FString::Printf(TEXT("Uzerinde '%s' yok. Iskeledeki Kara Borsa'dan al."), *ARocketSiteBase::GetPartLabel(RocketSite->GetNextPartId()))));
	}
}

void APC_PrisonerController::Server_InstallRocketSeat_Implementation(ARocketSiteBase* RocketSite)
{
	APawn* MyPawn = GetPawn();
	if (!RocketSite || !MyPawn || FVector::Dist(MyPawn->GetActorLocation(), RocketSite->GetActorLocation()) > 500.f)
	{
		return;
	}

	if (RocketSite->InstallExtraSeat(this))
	{
		Client_ShowStatusMessage(FText::Format(FText::FromString(TEXT("Roket koltuk kapasitesi artırıldı: {0} koltuk.")), FText::AsNumber(RocketSite->MaxSeatCapacity)));
	}
	else
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Koltuk eklenemedi (maksimum 10 veya yetersiz bakiye).")));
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
		Client_ShowStatusMessage(FText::FromString(TEXT("İhbar başarılı: Şüphen sıfırlandı, +5 Kota!")));
	}
}
