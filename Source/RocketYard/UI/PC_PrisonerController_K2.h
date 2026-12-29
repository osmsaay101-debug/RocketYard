#pragma once

#include "CoreMinimal.h"
#include "Core/AdminTypes.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYWindow.h"
#include "Intro/CellLetter.h"
#include "PC_PrisonerController_K2.generated.h"

class ACaveWorkNode;
class ARocketSiteBase;
class AWorkNodeBase;
class UWBP_AdminPanel;
class UWBP_ChoicePromptBase;
class UWBP_FindChoice;
class UWBP_MainHUDBase;
class UWBP_MainMenuBase;
class UWBP_MatchEndBase;
class UWBP_NameTags;
class UWBP_PreGame;
class UWBP_PreGameHint;
class UWBP_PrisonMiniGame;
class UWBP_RocketAssemblyBase;
class UWBP_TactileHud;
class UWBP_TradeWindow;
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
	TSubclassOf<UWBP_RocketAssemblyBase> RocketAssemblyClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MatchEndBase> MatchEndClass;

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenWorkMiniGame(AWorkNodeBase* WorkNode, int32 SessionId);

	virtual void Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem) override;
	virtual void Client_CloseContrabandChoice_Implementation(int32 OfferId) override;
	virtual void Client_OpenTradeUI_Implementation(AActor* Ship) override;
	virtual void Client_OpenRocketAssemblyUI_Implementation(ARocketSiteBase* RocketSite) override;
	virtual void Client_OpenRocketLaunchConfirm_Implementation(ARocketSiteBase* RocketSite) override;
	virtual void Client_OpenPickBench_Implementation() override;
	virtual void Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source) override;
	virtual void Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed) override;
	virtual void Client_CloseMiniGame_Implementation(APrisonMiniGameActor* Source) override;
	virtual void Client_ShowStatusMessage_Implementation(const FText& Message, ENotifySeverity Severity) override;
	virtual void Client_ShowWorkProgress_Implementation(const FText& Label, float Fraction) override;
	virtual void Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason) override;

	/** G-174, own machine: the wheel and the key belong to the strip about the find while it is there; true = it took them */
	bool ScrollFindChoice(int32 Step);
	bool ConfirmFindChoice();
	bool IsFindChoiceOpen() const;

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

	/** G-98: the black market ship or a night boat */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenTrade(AActor* Ship);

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

	/** G-170: the names over the other players' heads (null on a remote controller) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	UWBP_NameTags* GetNameTags() const { return NameTags; }

	// ---- G-170, the preparation before the first day (PC_PrisonerController_K2_PreGame.cpp) ----

	/** [Enter] while the game has not begun: opens the preparation window, or closes it */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|PreGame")
	void TogglePreGame();

	/** The player says for himself that he is ready, or not any more */
	UFUNCTION(Server, Reliable, Category = "RocketYard|PreGame")
	void Server_SetReady(bool bReady);

	/** G-310: the letter he has just picked up, before his eyes. bLearnt: it has taught him to pick locks */
	UFUNCTION(Client, Reliable)
	void Client_OpenLetter(ERYLetter Letter, bool bLearnt);

	/** G-309: he has seen enough of the arrival; it ends when everybody says so */
	UFUNCTION(Server, Reliable, Category = "RocketYard|PreGame")
	void Server_SkipIntro();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ToggleInventoryUI();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void TogglePauseMenuUI();

	/** Opens or closes the admin panel (F10, or "ToggleAdminPanel" in the console). Every player has it (G-104). */
	UFUNCTION(Exec, BlueprintCallable, Category = "RocketYard|Admin")
	void ToggleAdminPanel();

	/** The listen-server host or a solo player; joined clients never are. The K2_* console commands are for them only (F1-07) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|Admin")
	bool IsHostAdmin() const { return HasAuthority() && IsLocalController(); }

	// The panel's requests: from any player, always for his own prisoner; the server does the work and TakeAdminRequest sets the pace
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

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_MainHUDBase> ActiveHUD;

	/** G-18: the mini-game HUD (station / tool job), local player only */
	UPROPERTY(Transient)
	TObjectPtr<UWBP_TactileHud> TactileHud;

	/** G-170: local player only; the last two only while the game has not begun */
	UPROPERTY(Transient)
	TObjectPtr<UWBP_NameTags> NameTags;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_PreGame> PreGameWindow;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_PreGameHint> PreGameHint;

	/** G-174: made when the first find is offered to him */
	UPROPERTY(Transient)
	TObjectPtr<UWBP_FindChoice> FindChoice;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_AdminPanel> AdminPanel;

	/** Server: true when this player may send a panel request now (one every 0.1 s) */
	bool TakeAdminRequest();
	double NextAdminRequestTime = 0.0;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_PrisonMiniGame> MiniGame;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_TradeWindow> TradeWindow;

private:
	void FocusWidgetUI(UUserWidget* Widget, bool bGameAndUI);

	/** G-18: creates the mini-game HUD for the local player, or adds it back to the viewport (seamless travel drops it) */
	void EnsureTactileHud();

	/** G-170, every frame: shows the preparation window once and its reminder line, and takes both away when the game begins */
	void UpdatePreGame();
	bool bPreGameShown = false;
	/** Server: when he may say it again */
	double NextReadyTime = 0.0;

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
	/** Server: pays out (or punishes) a finished cave dig */
};
