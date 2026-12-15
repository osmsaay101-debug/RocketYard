#pragma once

#include "CoreMinimal.h"
#include "Core/AdminTypes.h"
#include "Core/PC_PrisonerController.h"
#include "Core/RocketYardTypes.h"
#include "PC_PrisonerController_K2.generated.h"

class ACaveWorkNode;
class ARocketSiteBase;
class AWorkNodeBase;
class UWBP_AdminPanel;
class UWBP_BlackMarketBase;
class UWBP_CaveDiamondExtractMiniGame;
class UWBP_CaveWeakSpotMiniGame;
class UWBP_ChoicePromptBase;
class UWBP_DetectorMiniGameBase;
class UWBP_MainHUDBase;
class UWBP_MainMenuBase;
class UWBP_MatchEndBase;
class UWBP_NightBoatTradeBase;
class UWBP_PrisonMiniGame;
class UWBP_RocketAssemblyBase;
class UWBP_WorkMiniGameBase;

UCLASS(Blueprintable)
class ROCKETYARD_API APC_PrisonerController_K2 : public APC_PrisonerController
{
	GENERATED_BODY()

public:
	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MainMenuBase> MainMenuClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_MainHUDBase> MainHUDClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_ChoicePromptBase> ChoicePromptClass;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|UI")
	TSubclassOf<UWBP_DetectorMiniGameBase> DetectorMiniGameClass;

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

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Cave")
	TSubclassOf<UWBP_CaveDiamondExtractMiniGame> CaveDiamondExtractClass;

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Client_OpenCaveMiniGame(ACaveWorkNode* CaveNode);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Server_ReportCaveMiniGameResult(ACaveWorkNode* CaveNode, bool bSuccess, bool bPerfectExtract, int32 MissCount);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Cave")
	void Server_CancelCaveMiniGame(ACaveWorkNode* CaveNode);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenWorkMiniGame(AWorkNodeBase* WorkNode);

	virtual void Client_OpenContrabandChoiceUI_Implementation(const FInventoryItemData& FoundItem) override;
	virtual void Client_OpenDetectorMiniGame_Implementation() override;
	virtual void Client_OpenPirateHaggleUI_Implementation(AActor* PirateBoatActor, int32 BaseOffer) override;
	virtual void Client_OpenBlackMarketUI_Implementation(AActor* MarketShipActor) override;
	virtual void Client_OpenRocketAssemblyUI_Implementation(ARocketSiteBase* RocketSite) override;
	virtual void Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source) override;
	virtual void Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose) override;
	virtual void Client_ShowStatusMessage_Implementation(const FText& Message) override;
	virtual void Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason) override;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenMainMenu();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenChoicePrompt(const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenDetectorMiniGame();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	UWBP_WorkMiniGameBase* OpenWorkMiniGame(EWorkJobType JobType);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenWorkMiniGameForNode(AWorkNodeBase* WorkNode);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenNightBoatTrade(AActor* BoatActor, int32 BaseOffer);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenBlackMarket(AActor* ShipActor);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenRocketAssembly(ARocketSiteBase* RocketSite);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenMatchEndScreen(bool bEscaped, const FText& Reason);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowHUDToast(const FText& Message);

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	UWBP_MainHUDBase* GetActiveHUD() const { return ActiveHUD; }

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
	void K2_TestDetector();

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

	UFUNCTION(Exec)
	void K2_TestDiamondExtract();

protected:
	virtual void BeginPlay() override;
	virtual void SetupInputComponent() override;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_MainHUDBase> ActiveHUD;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_AdminPanel> AdminPanel;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_PrisonMiniGame> MiniGame;

private:
	void FocusWidgetUI(UUserWidget* Widget, bool bGameAndUI);
};
