#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Interfaces/OnlineSessionInterface.h"
#include "Interfaces/OnlineFriendsInterface.h"
#include "OnlineSessionSettings.h"
#include "Engine/EngineBaseTypes.h"
#include "SteamLobbySubsystem.generated.h"

class FOnlineSessionSearch;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyCreateComplete, bool, bSuccess);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyJoinComplete, bool, bSuccess);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyStatusMessage, const FText&, Message);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyDisconnectError, const FText&, Reason);

UCLASS()
class ROCKETYARD_API USteamLobbySubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;
	virtual void Deinitialize() override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Lobby")
	FString LobbyMapPath = TEXT("/Game/Maps/Main/Map_Island_Main?listen");

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Lobby")
	FString MainMenuMapPath = TEXT("/Game/Maps/TestMaps/Map_MainMenu");

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyCreateComplete OnLobbyCreateComplete;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyJoinComplete OnLobbyJoinComplete;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyStatusMessage OnLobbyStatusMessage;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyDisconnectError OnDisconnectError;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void CreateLobby(int32 MaxPlayers = 8, bool bIsLAN = false);

	/** Joins a Steam friend's Rocket Yard lobby (or LAN lobby when bIsLAN is true). Never joins strangers. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void FindAndJoinFirstLobby(bool bIsLAN = false);

	/** Separate button action: joins any public Rocket Yard (ROCKETYARD_VER=v2) lobby. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void FindAndJoinPublicLobby(bool bIsLAN = false);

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

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	bool HasPendingDisconnectError() const { return bHasPendingDisconnectError; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	FText GetPendingDisconnectReason() const { return LastDisconnectReason; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	FString GetPendingDisconnectDetail() const { return LastDisconnectDetail; }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void ClearPendingDisconnectError();

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	static FText FormatNetworkFailureReason(uint8 FailureTypeByte, const FString& ErrorString);

	UFUNCTION(BlueprintPure, Category = "RocketYard|Lobby")
	static FText FormatTravelFailureReason(uint8 FailureTypeByte, const FString& ErrorString);

	/** Test helper: closes all client NetConnections from the listen server to trigger real client disconnect handling. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby|Test")
	void Debug_SimulateHostShutdown();

private:
	void CreateSessionInternal(int32 MaxPlayers, bool bIsLAN);
	void StartSessionSearch(bool bIsLAN, bool bFriendsOnly);
	void JoinSessionResultInternal(const FOnlineSessionSearchResult& SearchResult);
	void SetPendingDisconnectError(const FText& Reason, const FString& Detail, bool bReturnToMenu);

	void OnCreateSessionComplete(FName SessionName, bool bWasSuccessful);
	void OnReadFriendsListComplete(int32 LocalUserNum, bool bWasSuccessful, const FString& ListName, const FString& ErrorStr);
	void OnFindSessionsComplete(bool bWasSuccessful);
	void OnJoinSessionComplete(FName SessionName, EOnJoinSessionCompleteResult::Type Result);
	void OnDestroySessionComplete(FName SessionName, bool bWasSuccessful);
	void OnSessionUserInviteAccepted(const bool bWasSuccessful, const int32 ControllerId, FUniqueNetIdPtr UserId, const FOnlineSessionSearchResult& InviteResult);
	void OnPostLoadMapWithWorld(UWorld* LoadedWorld);

	void HandleNetworkFailure(UWorld* World, UNetDriver* NetDriver, ENetworkFailure::Type FailureType, const FString& ErrorString);
	void HandleTravelFailure(UWorld* World, ETravelFailure::Type FailureType, const FString& ErrorString);

	IOnlineSessionPtr GetSessionInterface() const;

	TSharedPtr<FOnlineSessionSearch> SessionSearch;

	// Pending chained actions when an old session must be destroyed first or after traveling to Listen Server
	bool bIsCreatingSession = false;
	bool bPendingHostAfterMapLoad = false;
	bool bPendingCreateAfterDestroy = false;
	int32 PendingCreateMaxPlayers = 8;
	bool bPendingCreateLAN = false;

	bool bCurrentSearchFriendsOnly = false;
	bool bCurrentSearchIsLAN = false;
	TSet<FString> CachedFriendIdStrings;

	bool bHasPendingDisconnectError = false;
	bool bPendingReturnToMenuAfterFailure = false;
	FText LastDisconnectReason;
	FString LastDisconnectDetail;

	bool bPendingJoinInviteAfterDestroy = false;
	FOnlineSessionSearchResult PendingInviteResult;

	FDelegateHandle CreateSessionHandle;
	FDelegateHandle FindSessionsHandle;
	FDelegateHandle JoinSessionHandle;
	FDelegateHandle DestroySessionHandle;
	FDelegateHandle InviteAcceptedHandle;
	FDelegateHandle PostLoadMapHandle;
	FDelegateHandle NetworkFailureHandle;
	FDelegateHandle TravelFailureHandle;
};
