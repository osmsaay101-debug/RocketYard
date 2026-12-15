#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Core/RocketYardTypes.h"
#include "Core/ServerSessions.h"
#include "PC_PrisonerController.generated.h"

class APlayerState;
class AWorkNodeBase;
class APirateBoatBase;
class ABlackMarketShipBase;
class ARocketSiteBase;
class APrisonMiniGameActor;

UCLASS()
class ROCKETYARD_API APC_PrisonerController : public APlayerController
{
	GENERATED_BODY()

public:
	/** Server-only: registers a pending contraband offer (30s timeout) and opens choice UI on owning client. */
	void OfferContrabandFind(const FInventoryItemData& FoundItem, AActor* SourceActor = nullptr);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenContrabandChoiceUI(int32 OfferId, const FInventoryItemData& FoundItem);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenPirateHaggleUI(AActor* PirateBoatActor, int32 BaseOffer);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenBlackMarketUI(AActor* MarketShipActor);

	UFUNCTION(Client, Reliable, Category = "RocketYard|Escape")
	void Client_OpenRocketAssemblyUI(ARocketSiteBase* RocketSite);

	/** Opens the mini-game screen that belongs to Source */
	UFUNCTION(Client, Reliable, Category = "RocketYard|MiniGame")
	void Client_OpenMiniGame(APrisonMiniGameActor* Source);

	/** Outcome for an open mini-game screen */
	UFUNCTION(Client, Reliable, Category = "RocketYard|MiniGame")
	void Client_MiniGameFeedback(const FString& Message, bool bGood, bool bClose);

	/** Player input of a mini-game; what Value means is up to Source */
	UFUNCTION(Server, Reliable, Category = "RocketYard|MiniGame")
	void Server_MiniGameInput(APrisonMiniGameActor* Source, int32 Value);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_ShowStatusMessage(const FText& Message);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Client_OnMatchEnded(bool bEscaped, const FText& Reason);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_SubmitContrabandChoice(int32 OfferId, bool bHandOverToGuard);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_CompleteWorkNode(AWorkNodeBase* WorkNode, int32 SessionId);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_CancelWorkNode(AWorkNodeBase* WorkNode);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Trade")
	void Server_SellToNightBoat(APirateBoatBase* BoatActor, bool bSendToSharedVault, float RequestedMarkupPercent);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|BlackMarket")
	void Server_BuyBlackMarketItem(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_CompleteRocketAssembly(ARocketSiteBase* RocketSite, FName PartId);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_InstallRocketSeat(ARocketSiteBase* RocketSite);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_SnitchOnPlayer(APlayerState* TargetPlayer);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenContrabandChoiceUI(int32 OfferId, const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenPirateHaggleUI(AActor* PirateBoatActor, int32 BaseOffer);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenBlackMarketUI(AActor* MarketShipActor);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnShowStatusMessage(const FText& Message);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Escape")
	void BP_OnMatchEnded(bool bEscaped, const FText& Reason);

protected:
	void ResolveContrabandFindInternal(const FInventoryItemData& Item, bool bHandOverToGuard, bool bTimedOut);
	void ExpirePendingContrabandFinds();

	RocketYardSessions::TSessionStore<RocketYardSessions::FPendingContrabandFind> PendingContrabandFinds;
	FTimerHandle ContrabandExpireTimerHandle;
};
