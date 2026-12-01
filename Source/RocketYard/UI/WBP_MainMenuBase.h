#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_MainMenuBase.generated.h"

class UButton;
class UCheckBox;
class UTextBlock;
class USteamLobbySubsystem;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainMenuBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|UI")
	int32 DefaultMaxPlayers = 10;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void RefreshLobbyPlayerList();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_HostLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_JoinLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_LeaveLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UCheckBox> Chk_LANMode;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_LobbyStatus;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PlayerList;

	UFUNCTION()
	void HandleHostClicked();

	UFUNCTION()
	void HandleJoinClicked();

	UFUNCTION()
	void HandleLeaveClicked();

	UFUNCTION()
	void HandleLobbyCreateComplete(bool bSuccess);

	UFUNCTION()
	void HandleLobbyJoinComplete(bool bSuccess);

private:
	void BuildDefaultLayout();
	USteamLobbySubsystem* GetLobbySubsystem() const;
	bool IsLANChecked() const;
	void SetStatusText(const FText& Status);
};
