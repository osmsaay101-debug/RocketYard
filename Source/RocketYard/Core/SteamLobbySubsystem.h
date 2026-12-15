#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Interfaces/OnlineSessionInterface.h"
#include "OnlineSessionSettings.h"
#include "SteamLobbySubsystem.generated.h"

class FOnlineSessionSearch;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyCreateComplete, bool, bSuccess);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyJoinComplete, bool, bSuccess);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyStatusMessage, const FText&, Message);

UCLASS()
class ROCKETYARD_API USteamLobbySubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Lobby")
	FString LobbyMapPath = TEXT("/Game/Maps/Main/Map_Island_Main?listen");

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyCreateComplete OnLobbyCreateComplete;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyJoinComplete OnLobbyJoinComplete;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyStatusMessage OnLobbyStatusMessage;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void CreateLobby(int32 MaxPlayers = 10, bool bIsLAN = false);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void FindAndJoinFirstLobby(bool bIsLAN = false);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void DestroyCurrentLobby();

	/** Opens the native Steam Overlay Friends Invite dialog for the active lobby */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	bool OpenSteamInviteFriendsUI();

	/** Direct IP fallback for LAN / Radmin / local testing without Steam */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void JoinByIPAddress(const FString& IpAddress);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	bool IsSteamSubsystemActive() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	bool IsInActiveLobby() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	FString GetOnlineStatusLabel() const;

private:
	void CreateSessionInternal(int32 MaxPlayers, bool bIsLAN);
	void JoinSessionResultInternal(const FOnlineSessionSearchResult& SearchResult);

	void OnCreateSessionComplete(FName SessionName, bool bWasSuccessful);
	void OnFindSessionsComplete(bool bWasSuccessful);
	void OnJoinSessionComplete(FName SessionName, EOnJoinSessionCompleteResult::Type Result);
	void OnDestroySessionComplete(FName SessionName, bool bWasSuccessful);
	void OnSessionUserInviteAccepted(const bool bWasSuccessful, const int32 ControllerId, FUniqueNetIdPtr UserId, const FOnlineSessionSearchResult& InviteResult);
	void OnPostLoadMapWithWorld(UWorld* LoadedWorld);

	IOnlineSessionPtr GetSessionInterface() const;

	TSharedPtr<FOnlineSessionSearch> SessionSearch;

	// Pending chained actions when an old session must be destroyed first or after traveling to Listen Server
	bool bIsCreatingSession = false;
	bool bPendingHostAfterMapLoad = false;
	bool bPendingCreateAfterDestroy = false;
	int32 PendingCreateMaxPlayers = 10;
	bool bPendingCreateLAN = false;

	bool bPendingJoinInviteAfterDestroy = false;
	FOnlineSessionSearchResult PendingInviteResult;

	FDelegateHandle CreateSessionHandle;
	FDelegateHandle FindSessionsHandle;
	FDelegateHandle JoinSessionHandle;
	FDelegateHandle DestroySessionHandle;
	FDelegateHandle InviteAcceptedHandle;
	FDelegateHandle PostLoadMapHandle;
};
