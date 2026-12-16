#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardScaling.h"
#include "WBP_MainMenuBase.generated.h"

class UButton;
class UBorder;
class UCheckBox;
class UEditableTextBox;
class UImage;
class UTextBlock;
class USteamLobbySubsystem;
class URY_SaveSubsystem;
class ACharacterPreviewStage;
class UWBP_ConnectionError;

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainMenuBase : public UUserWidget
{
	GENERATED_BODY()

public:
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "RocketYard|UI")
	int32 DefaultMaxPlayers = URocketYardScalingLibrary::MaxPlayers;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void RefreshLobbyPlayerList();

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
	void RefreshLobbyStateUI(bool bOverwriteStatusText = false);
	void RefreshSaveUI(bool bIsHost, bool bIsClient);
	void RefreshVoiceModeLabel();
	void ShowConnectionErrorModal(const FText& Reason, const FString& Detail);
	USteamLobbySubsystem* GetLobbySubsystem() const;
	URY_SaveSubsystem* GetSaveSubsystem() const;
	bool IsLANChecked() const;
	void SetStatusText(const FText& Status);

	float PlayerListRefreshTimer = 0.f;
};
