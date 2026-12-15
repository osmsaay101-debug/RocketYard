#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_MainMenuBase.generated.h"

class UButton;
class UBorder;
class UCheckBox;
class UEditableTextBox;
class UImage;
class UTextBlock;
class USteamLobbySubsystem;
class ACharacterPreviewStage;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainMenuBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|UI")
	int32 DefaultMaxPlayers = 8;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void RefreshLobbyPlayerList();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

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

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_InviteFriends;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_ToggleVoiceMode;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_JoinByIP;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_CloseLobby;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_PreviewCharacter;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_CyclePreviewAnim;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_ClosePreview;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> Border_CharacterPreview;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_CharacterPreview;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PreviewAnimName;

	UPROPERTY(Transient)
	TObjectPtr<ACharacterPreviewStage> PreviewStage;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> CharacterPreviewMID;

	UPROPERTY(Transient)
	TObjectPtr<UEditableTextBox> Edit_DirectIP;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_OnlineModeBadge;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_VoiceModeStatus;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PlayersHdr;

	UFUNCTION()
	void HandleHostClicked();

	UFUNCTION()
	void HandleInviteFriendsClicked();

	UFUNCTION()
	void HandleJoinClicked();

	UFUNCTION()
	void HandleJoinByIPClicked();

	UFUNCTION()
	void HandleLeaveClicked();

	UFUNCTION()
	void HandleToggleVoiceModeClicked();

	UFUNCTION()
	void HandleCloseLobbyClicked();

	UFUNCTION()
	void HandlePreviewCharacterClicked();

	UFUNCTION()
	void HandleCyclePreviewAnimClicked();

	UFUNCTION()
	void HandleClosePreviewClicked();

	UFUNCTION()
	void HandleLobbyCreateComplete(bool bSuccess);

	UFUNCTION()
	void HandleLobbyJoinComplete(bool bSuccess);

	UFUNCTION()
	void HandleLobbyStatusMessage(const FText& Message);

private:
	void BuildDefaultLayout();
	void RefreshLobbyStateUI(bool bOverwriteStatusText = false);
	void RefreshVoiceModeLabel();
	USteamLobbySubsystem* GetLobbySubsystem() const;
	bool IsLANChecked() const;
	void SetStatusText(const FText& Status);

	float PlayerListRefreshTimer = 0.f;
};
