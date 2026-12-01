#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "Core/RocketYardTypes.h"
#include "PC_PrisonerController.generated.h"

class APlayerState;
class AWorkNodeBase;
class APirateBoatBase;

UCLASS()
class ROCKETYARD_API APC_PrisonerController : public APlayerController
{
	GENERATED_BODY()

public:
	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenContrabandChoiceUI(const FInventoryItemData& FoundItem);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenDetectorMiniGame();

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenPirateHaggleUI(AActor* PirateBoatActor, int32 BaseOffer);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_OpenBlackMarketUI(AActor* MarketShipActor);

	UFUNCTION(Client, Reliable, BlueprintCallable, Category = "RocketYard|UI")
	void Client_ShowStatusMessage(const FText& Message);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_SubmitContrabandChoice(const FInventoryItemData& Item, bool bHandOverToGuard);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Security")
	void Server_ReportDetectorResult(bool bHitGreenSpot);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_CompleteWorkNode(AWorkNodeBase* WorkNode, bool bIsCoopAssisted);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Trade")
	void Server_SellToNightBoat(APirateBoatBase* BoatActor, bool bSendToSharedVault, float RequestedMarkupPercent);

	UFUNCTION(Server, Reliable, BlueprintCallable, Category = "RocketYard|Gameplay")
	void Server_SnitchOnPlayer(APlayerState* TargetPlayer);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenContrabandChoiceUI(const FInventoryItemData& FoundItem);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenDetectorMiniGame();

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenPirateHaggleUI(AActor* PirateBoatActor, int32 BaseOffer);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnOpenBlackMarketUI(AActor* MarketShipActor);

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnShowStatusMessage(const FText& Message);
};
