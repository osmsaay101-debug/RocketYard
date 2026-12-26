#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Core/RocketYardTypes.h"
#include "Core/RYAvatarTypes.h"
#include "Core/ServerSessions.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "PC_PrisonerController.generated.h"

class ACH_Prisoner;
class APlayerState;
class AWorkNodeBase;
class ABlackMarketShipBase;
class ARocketSiteBase;
class APrisonMiniGameActor;

UCLASS()
class ROCKETYARD_API APC_PrisonerController : public APlayerController
{
	GENERATED_BODY()

public:
	APC_PrisonerController();

	/** G-175, server: he is leaving with the choice still open (OfferContrabandChoice): it goes into his bag */
	void KeepOpenFinds();

	/** Server-only: registers a pending contraband offer (30s timeout) and opens choice UI on owning client. */
	void OfferContrabandFind(const FInventoryItemData& FoundItem, AActor* SourceActor = nullptr);

	/** G-174, server: he chooses himself (mouse wheel, one key) between his bag and the guard; without an answer it goes to the guard */
	void OfferContrabandChoice(const FInventoryItemData& FoundItem, AActor* SourceActor);

	/** G-174: the offer is over (answered or run out) */
	UFUNCTION(Client, Reliable, Category = "RocketYard|UI")
	void Client_CloseContrabandChoice(int32 OfferId);

	/** How long an offer stands (s), and how far from the place he may be to answer (cm) */
	static constexpr float FindOfferSeconds = 30.f;
	static constexpr float FindOfferReach = 1500.f;

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenContrabandChoiceUI(int32 OfferId, const FInventoryItemData& FoundItem);

	/** G-98: the window of the black market or of a night boat */
	UFUNCTION(Client, Reliable, Category = "RocketYard|UI")
	void Client_OpenTradeUI(AActor* Ship);

	UFUNCTION(Client, Reliable, Category = "RocketYard|Escape")
	void Client_OpenRocketAssemblyUI(ARocketSiteBase* RocketSite);

	/** G-14: [E] on the cabin console: "are you sure?" before the launch */
	UFUNCTION(Client, Reliable, Category = "RocketYard|Escape")
	void Client_OpenRocketLaunchConfirm(ARocketSiteBase* RocketSite);

	/** G-72: [E] on the tool bench opens the upgrade screen at the pick */
	UFUNCTION(Client, Reliable, Category = "RocketYard|UI")
	void Client_OpenPickBench();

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

	/** G-161: the look made in the main menu. Looks only. Who: the owner of this controller, for himself. How far: no matter, nothing in the world is touched.
	 *  How often: once a second; the client sends it once, when it comes in. The server takes only parts and colours a player may have (FRYAvatarTables::Clean) */
	UFUNCTION(Server, Reliable, Category = "RocketYard|Avatar")
	void Server_SetAvatar(const FRYAvatar& Look);

	/** G-175: "Sıkıştım" in the pause menu. Who: the owner of this controller, for himself, while he is free (GetUnstuckRefusal). How far: the server
	 *  picks the place itself; it is no short cut, on the main island he stays there and what he carries stays behind. How often: DT_IslandSafety,
	 *  UnstuckEvery */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_Unstuck();
	/** The menu shows how long he has to wait for the next time */
	UFUNCTION(Client, Reliable, Category = "RocketYard|UI")
	void Client_UnstuckWait(float Seconds);
	/** Owning client: seconds until the button works again, 0 = now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Gameplay")
	float GetUnstuckWait() const;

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

	/** G-98: Quantity pieces for Asked each. Only what he wants: the server knows the price and rolls the dice (UCOMP_Trader) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Trade")
	void Server_OfferSale(AActor* Ship, FName ItemId, int32 Quantity, int32 Asked, bool bToVault);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|BlackMarket")
	void Server_BuyBlackMarketItem(ABlackMarketShipBase* MarketShip, FName ItemId, bool bUseSharedVault);

	/** G-14: "yes" to the launch question. Only the intent: the site checks who, how far and how often (ConfirmLaunch) */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Escape")
	void Server_ConfirmRocketLaunch(ARocketSiteBase* RocketSite);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_SnitchOnPlayer(APlayerState* TargetPlayer);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenContrabandChoiceUI(int32 OfferId, const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnShowStatusMessage(const FText& Message);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|Escape")
	void BP_OnMatchEnded(bool bEscaped, const FText& Reason);

protected:
	virtual void BeginPlay() override;

	/** G-175, server: why he may not be moved now; empty: he may */
	FText GetUnstuckRefusal() const;
	/** Server: he has stood still long enough */
	void FinishUnstuck();
	/** Server: a safe place on the island he is on */
	FVector FindUnstuckPlace(const ACH_Prisoner& Who) const;
	/** Server: the next time he may; on his own machine what Client_UnstuckWait said */
	double NextUnstuckAt = 0.0;
	FVector StuckAt = FVector::ZeroVector;
	FTimerHandle UnstuckTimer;

	/** Server: when Server_SetAvatar came last */
	double LastAvatarAt = -10.0;

	/** F5-03: last sale request time on the server, so a modified client cannot spam haggles */
	double LastSaleTime = -1000.0;

	/** This prisoner is aboard the trader's ship and within 5 m of him (measured by the server) */
	bool IsAtTrader(const AActor* Ship) const;

	void ResolveContrabandFindInternal(const FInventoryItemData& Item, bool bHandOverToGuard, bool bTimedOut);
	void ExpirePendingContrabandFinds();
	double LastFindAnswer = -10.0;

	RocketYardSessions::TSessionStore<RocketYardSessions::FPendingContrabandFind> PendingContrabandFinds;
	FTimerHandle ContrabandExpireTimerHandle;
};
