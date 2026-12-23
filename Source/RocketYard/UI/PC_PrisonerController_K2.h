#pragma once

#include "CoreMinimal.h"
#include "Core/AdminTypes.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYWindow.h"
#include "PC_PrisonerController_K2.generated.h"

class ACaveWorkNode;
class ARocketSiteBase;
class AWorkNodeBase;
class UWBP_AdminPanel;
class UWBP_BlackMarketBase;
class UWBP_CaveDiamondExtractMiniGame;
class UWBP_CaveWeakSpotMiniGame;
class UWBP_ChoicePromptBase;
class UWBP_MainHUDBase;
class UWBP_MainMenuBase;
class UWBP_MatchEndBase;
class UWBP_NightBoatTradeBase;
class UWBP_PrisonMiniGame;
class UWBP_RocketAssemblyBase;
class UWBP_TactileHud;
class UWBP_WorkMiniGameBase;

UCLASS(Blueprintable)
class ROCKETYARD_API APC_PrisonerController_K2 : public APC_PrisonerController
{
	GENERATED_BODY()

public:
	/** Server: pays out (or fails) a finished cave dig the server judged; G-15 calls it from the vein itself */
	void ResolveCaveDig(ACaveWorkNode* CaveNode, int32 Hits, int32 Misses);

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MainMenuBase> MainMenuClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MainHUDBase> MainHUDClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_ChoicePromptBase> ChoicePromptClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_WorkMiniGameBase> WorkMiniGameClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_NightBoatTradeBase> NightBoatTradeClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_BlackMarketBase> BlackMarketClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_RocketAssemblyBase> RocketAssemblyClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MatchEndBase> MatchEndClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TSubclassOf<UWBP_CaveWeakSpotMiniGame> CaveWeakSpotClass;

	/** G-25: never opened any more (a diamond takes plain pickaxe blows); kept because BP_PrisonerController_K2 names it */
	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TSubclassOf<UWBP_CaveDiamondExtractMiniGame> CaveDiamondExtractClass;

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Client_OpenCaveMiniGame(ACaveWorkNode* CaveNode, int32 SessionId);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Server_CancelCaveMiniGame(ACaveWorkNode* CaveNode);

	/** F5-07: one click in the weak-spot dig (where, in the rock area), or ACaveWorkNode::ClickReady / ClickTimedOut.
	 *  The server judges it and pays out when the dig ends. */
	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Server_CaveWeakSpotClick(ACaveWorkNode* CaveNode, int32 SessionId, FVector2D ClickPos);

	/** F5-07: the server ended the dig (closes the screen if it is still up) */
	UFUNCTION(Client, Reliable, Category = "RocketYard|Cave")
	void Client_CaveMiniGameEnded(ACaveWorkNode* CaveNode);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenWorkMiniGame(AWorkNodeBase* WorkNode, int32 SessionId);

	virtual void Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem) override;
	virtual void Client_OpenPirateHaggleUI_Implementation(AActor* PirateBoatActor, int32 BaseOffer) override;
	virtual void Client_OpenBlackMarketUI_Implementation(AActor* MarketShipActor) override;
	virtual void Client_OpenRocketAssemblyUI_Implementation(ARocketSiteBase* RocketSite) override;
	virtual void Client_OpenRocketLaunchConfirm_Implementation(ARocketSiteBase* RocketSite) override;
	virtual void Client_OpenPickBench_Implementation() override;
	virtual void Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source) override;
	virtual void Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed) override;
	virtual void Client_CloseMiniGame_Implementation(APrisonMiniGameActor* Source) override;
	virtual void Client_ShowStatusMessage_Implementation(const FText& Message, ENotifySeverity Severity) override;
	virtual void Client_ShowWorkProgress_Implementation(const FText& Label, float Fraction) override;
	virtual void Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason) override;

	// ---- F2-04 window manager (PC_PrisonerController_K2_Windows.cpp) ----

	/** Shows Window if no other window is open. Only the manager sets input mode and cursor.
	 *  TimeoutSeconds > 0 closes it by itself (ERYWindowCloseReason::Timeout). */
	bool OpenWindow(UUserWidget* Window, int32 ZOrder, bool bGameAndUI = false, float TimeoutSeconds = 0.f);

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsWindowOpen() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	int32 GetOpenWindowCount() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	int32 GetPendingWindowCount() const { return PendingWindows.Num(); }

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	UUserWidget* GetTopWindow() const;

	/** What ESC does while a window is open */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void CloseTopWindow();

	/** Shock, knockdown or match end: closes every window (each tells the server it was cancelled) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void CloseAllWindows();

	/** Called by a window when it closes; sets input mode and cursor for what is left */
	void NotifyWindowClosed(UUserWidget* Window);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void RefreshWindowInput();

	/** For window code: tells the manager (or, without one, goes back to game input) */
	static void ReleaseWindow(APlayerController* PC, UUserWidget* Window);

	virtual void PlayerTick(float DeltaTime) override;

	/** G-18: a new pawn (also after seamless travel) puts the mini-game HUD back in the viewport */
	virtual void SetPawn(APawn* InPawn) override;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenMainMenu();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenLobbyOnly();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenChoicePrompt(int32 OfferId, const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	UWBP_WorkMiniGameBase* OpenWorkMiniGame(EWorkJobType JobType);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenWorkMiniGameForNode(AWorkNodeBase* WorkNode, int32 SessionId = 0);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenNightBoatTrade(AActor* BoatActor, int32 BaseOffer);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenBlackMarket(AActor* ShipActor);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenRocketAssembly(ARocketSiteBase* RocketSite);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenMatchEndScreen(bool bEscaped, const FText& Reason);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowHUDToast(const FText& Message, ENotifySeverity Severity = ENotifySeverity::Info);

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	UWBP_MainHUDBase* GetActiveHUD() const { return ActiveHUD; }

	/** G-18: the mini-game HUD of the local player (null on a remote controller) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	UWBP_TactileHud* GetTactileHud() const { return TactileHud; }

	/** G-18: the mini-game HUD exists and is in the viewport (else the station hint goes out as a toast) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsTactileHudOnScreen() const;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ToggleInventoryUI();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void TogglePauseMenuUI();

	/** Opens or closes the admin panel (F10, or "ToggleAdminPanel" in the console). Host only. */
	UFUNCTION(Exec, BlueprintCallable, Category = "RocketYard|Admin")
	void ToggleAdminPanel();

	/** The listen-server host or a solo player; joined clients never are */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Admin")
	bool IsHostAdmin() const { return HasAuthority() && IsLocalController(); }

	UFUNCTION(Server, Reliable, Category = "RocketYard|Admin")
	void Server_AdminSetGameMode(EAdminGameMode NewMode);

	UFUNCTION(Server, Reliable, Category = "RocketYard|Admin")
	void Server_AdminSetCheat(EAdminCheat Cheat, bool bEnable);

	UFUNCTION(Server, Reliable, Category = "RocketYard|Admin")
	void Server_AdminAction(EAdminAction Action);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Debug")
	void Server_DebugAdvancePhase();

	UFUNCTION(Exec)
	void K2_NextPhase();

	UFUNCTION(Exec)
	void K2_TestMenu();

	UFUNCTION(Exec)
	void K2_TestChoice();

	UFUNCTION(Exec)
	void K2_TestWork();

	UFUNCTION(Exec)
	void K2_TestBoat();

	UFUNCTION(Exec)
	void K2_TestMarket();

	UFUNCTION(Exec)
	void K2_TestRocket();

	UFUNCTION(Exec)
	void K2_TestMatchEnd();

	UFUNCTION(Exec)
	void K2_TestWeakSpot();

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_MainHUDBase> ActiveHUD;

	/** G-18: the mini-game HUD (station / tool job), local player only */
	UPROPERTY(Transient)
	TObjectPtr<UWBP_TactileHud> TactileHud;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_AdminPanel> AdminPanel;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_PrisonMiniGame> MiniGame;

private:
	void FocusWidgetUI(UUserWidget* Widget, bool bGameAndUI);

	/** G-18: creates the mini-game HUD for the local player, or adds it back to the viewport (seamless travel drops it) */
	void EnsureTactileHud();

	struct FOpenWindow
	{
		TWeakObjectPtr<UUserWidget> Widget;
		bool bGameAndUI = false;
		double Deadline = 0.0;
	};
	TArray<FOpenWindow> OpenWindows;
	TArray<TFunction<void()>> PendingWindows;
	bool bWasStunned = false;

	/** True (and Open kept for later) when another window is open */
	bool QueueWindowIfBusy(TFunction<void()>&& Open);
	void CloseWindowEntry(UUserWidget* Window, ERYWindowCloseReason Reason);
	void PruneWindows();
	void OpenChoicePromptAt(int32 OfferId, const FInventoryItemData& FoundItem, double ArrivedAt);

private:
	/** F5-07: the weak-spot screen that is up, if any */
	TWeakObjectPtr<UWBP_CaveWeakSpotMiniGame> ActiveCaveWeakUI;

	/** Server: pays out (or punishes) a finished cave dig */
};
