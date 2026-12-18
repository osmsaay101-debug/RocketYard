#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Core/RocketYardTypes.h"
#include "Core/ServerSessions.h"
#include "AI_And_Events/PirateBoatBase.h"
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

	/** G-14: [E] on the cabin console: "are you sure?" before the launch */
	UFUNCTION(Client, Reliable, Category = "RocketYard|Escape")
	void Client_OpenRocketLaunchConfirm(ARocketSiteBase* RocketSite);

	/** Opens the mini-game screen that belongs to Source */
	UFUNCTION(Client, Reliable, Category = "RocketYard|MiniGame")
	void Client_OpenMiniGame(APrisonMiniGameActor* Source);

	/** Outcome for an open mini-game screen. bRoundPlayed: a round was really played (dice rolled),
	 *  false for a rejection (no money, cooldown, closed) */
	UFUNCTION(Client, Reliable, Category = "RocketYard|MiniGame")
	void Client_MiniGameFeedback(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed = false);

	/** G-04: closes the screen of Source at once (no closing pause, no more input), e.g. the cell door opened by itself */
	UFUNCTION(Client, Reliable, Category = "RocketYard|MiniGame")
	void Client_CloseMiniGame(APrisonMiniGameActor* Source);

	/** Player input of a mini-game; what Value means is up to Source */
	UFUNCTION(Server, Reliable, Category = "RocketYard|MiniGame")
	void Server_MiniGameInput(APrisonMiniGameActor* Source, int32 Value);

	/** On-screen notification; Severity sets its colour. The text itself is never inspected (F2-03). */
	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_ShowStatusMessage(const FText& Message, ENotifySeverity Severity = ENotifySeverity::Info);

	/** Progress of a multi-hit job (dig, ore, shaft) shown as the ring around the crosshair. Fraction 0..1 */
	UFUNCTION(Client, Unreliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_ShowWorkProgress(const FText& Label, float Fraction);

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

	/** F5-03: sells only the chosen stash items (the server checks them against the stash) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Trade")
	void Server_SellItemsToNightBoat(APirateBoatBase* BoatActor, const TArray<FBoatSaleLine>& Lines, bool bSendToSharedVault, float RequestedMarkupPercent);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|BlackMarket")
	void Server_BuyBlackMarketItem(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault);

	/** F5-08: a part is no longer fitted on the client's word; this only says so. Use Server_RocketAssemblyInput. */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_CompleteRocketAssembly(ARocketSiteBase* RocketSite, FName PartId);

	/** F5-08: the assembly key went down (true) or up (false) at this rocket site; the server runs the steps */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_RocketAssemblyInput(ARocketSiteBase* RocketSite, bool bPressed);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_InstallRocketSeat(ARocketSiteBase* RocketSite);

	/** G-14: "yes" to the launch question. Only the intent: the site checks who, how far and how often (ConfirmLaunch) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_ConfirmRocketLaunch(ARocketSiteBase* RocketSite);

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
	/** F5-03: last sale request time on the server, so a modified client cannot spam haggles */
	double LastBoatSaleTime = -1000.0;

	/** Shared checks and the result message of both sale RPCs */
	void HandleBoatSale(APirateBoatBase* BoatActor, const TArray<FBoatSaleLine>* Lines, bool bSendToSharedVault, float RequestedMarkupPercent);

	void ResolveContrabandFindInternal(const FInventoryItemData& Item, bool bHandOverToGuard, bool bTimedOut);
	void ExpirePendingContrabandFinds();

	RocketYardSessions::TSessionStore<RocketYardSessions::FPendingContrabandFind> PendingContrabandFinds;
	FTimerHandle ContrabandExpireTimerHandle;
};
