#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Interfaces/OnlineSessionInterface.h"
#include "SteamLobbySubsystem.generated.h"

class FOnlineSessionSearch;

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyCreateComplete, bool, bSuccess);
DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FOnLobbyJoinComplete, bool, bSuccess);

UCLASS()
class ROCKETYARD_API USteamLobbySubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Deinitialize() override;

	UPROPERTY(EditDefaultsOnly, BlueprintReadWrite, Category = "RocketYard|Lobby")
	FString LobbyMapPath = TEXT("/Game/Maps/Main/Map_Island_Main?listen");

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyCreateComplete OnLobbyCreateComplete;

	UPROPERTY(BlueprintAssignable, Category = "RocketYard|Lobby")
	FOnLobbyJoinComplete OnLobbyJoinComplete;

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void CreateLobby(int32 MaxPlayers = 10, bool bIsLAN = false);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void FindAndJoinFirstLobby(bool bIsLAN = false);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Lobby")
	void DestroyCurrentLobby();

private:
	void OnCreateSessionComplete(FName SessionName, bool bWasSuccessful);
	void OnFindSessionsComplete(bool bWasSuccessful);
	void OnJoinSessionComplete(FName SessionName, EOnJoinSessionCompleteResult::Type Result);
	void OnDestroySessionComplete(FName SessionName, bool bWasSuccessful);

	IOnlineSessionPtr GetSessionInterface() const;

	TSharedPtr<FOnlineSessionSearch> SessionSearch;

	FDelegateHandle CreateSessionHandle;
	FDelegateHandle FindSessionsHandle;
	FDelegateHandle JoinSessionHandle;
	FDelegateHandle DestroySessionHandle;
};
