#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardScaling.h"
#include "Core/RY_PersistTypes.h"
#include "WBP_MainMenuBase.generated.h"

class UButton;
class UBorder;
class UCheckBox;
class UEditableTextBox;
class UImage;
class UMediaPlayer;
class UMediaTexture;
class UFileMediaSource;
class USizeBox;
class UTextBlock;
class UVerticalBox;
class USteamLobbySubsystem;
class URY_SaveSubsystem;
class ACharacterPreviewStage;
class UWBP_ConnectionError;
class UWBP_SavedGames;
class UWBP_SettingsPanel;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainMenuBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|UI")
	int32 DefaultMaxPlayers = URocketYardScalingLibrary::MaxPlayers;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void RefreshLobbyPlayerList();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenLobbyOnlyMode();

#if WITH_EDITOR
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	static bool PopulateDesignerTemplate(UObject* WidgetBlueprintObj);
#endif

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_HostLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_LoadSave;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_JoinLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_JoinPublicLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_LeaveLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UCheckBox> Chk_LANMode;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_LobbyStatus;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_SaveSummary;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PlayerList;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_InviteFriends;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_ToggleVoiceMode;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_JoinByIP;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_CloseLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_PreviewCharacter;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_CyclePreviewAnim;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_ClosePreview;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UBorder> Border_CharacterPreview;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UImage> Img_CharacterPreview;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PreviewAnimName;

	UPROPERTY(Transient)
	TObjectPtr<ACharacterPreviewStage> PreviewStage;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> CharacterPreviewMID;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_ConnectionError> ActiveConnectionErrorModal;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UEditableTextBox> Edit_DirectIP;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_OnlineModeBadge;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_VoiceModeStatus;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PlayersHdr;

	// Landing screen (Yard Run mockup: full-screen video + logo + 5 left buttons)
	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UImage> Img_MainMenuBg;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UImage> Img_MainMenuLogo;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_MenuNewGame;

	/** G-96: opens the list of the saved games; dimmed as long as there is none */
	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_MenuSavedGames;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_MenuLobby;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_MenuSettings;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_MenuQuit;

	UPROPERTY(Transient)
	TObjectPtr<UVerticalBox> CachedLandingStack;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_SettingsPanel> ActiveSettingsPanel;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_SavedGames> ActiveSavedGames;

	bool bLobbyOnlyMode = false;

	UPROPERTY(Transient)
	TObjectPtr<UMediaPlayer> MenuMediaPlayer;

	UPROPERTY(Transient)
	TObjectPtr<UMediaTexture> MenuMediaTexture;

	UPROPERTY(Transient)
	TObjectPtr<UFileMediaSource> MenuMediaSource;

	UPROPERTY(Transient)
	TObjectPtr<USizeBox> CachedLobbyWindow;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> CachedLobbyBackdrop;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_LobbyCloseX;

	UFUNCTION()
	void HandleMenuNewGameClicked();

	UFUNCTION()
	void HandleMenuLobbyClicked();

	UFUNCTION()
	void HandleMenuSettingsClicked();

	UFUNCTION()
	void HandleMenuQuitClicked();

	UFUNCTION()
	void HandleSettingsPanelClosed();

	UFUNCTION()
	void HandleMenuVideoOpened(FString OpenedUrl);

	UFUNCTION()
	void HandleHostClicked();

	UFUNCTION()
	void HandleLoadSaveClicked();

	UFUNCTION()
	void HandleInviteFriendsClicked();

	UFUNCTION()
	void HandleJoinClicked();

	UFUNCTION()
	void HandleJoinPublicClicked();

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

	UFUNCTION()
	void HandleDisconnectError(const FText& Reason);

private:
	void BuildDefaultLayout();
	void StartMenuBackgroundVideo();
	void SetLobbyModalVisible(bool bVisible);
	void RefreshLobbyStateUI(bool bOverwriteStatusText = false);
	/** Reads the files of the saved games: when the menu or their list opens, not in the tick */
	void ReadSaves();
	void RefreshSaveUI(bool bIsHost, bool bIsClient);
	void PlaySavedGame(const FString& SaveSlot);
	void Host(const FString& Status);
	bool IsLobbyOpen() const;
	void RefreshVoiceModeLabel();
	void ShowConnectionErrorModal(const FText& Reason, const FString& Detail);
	USteamLobbySubsystem* GetLobbySubsystem() const;
	URY_SaveSubsystem* GetSaveSubsystem() const;
	bool IsLANChecked() const;
	void SetStatusText(const FText& Status);

	TArray<FRYSaveSummary> Saves;
	float PlayerListRefreshTimer = 0.f;
};
