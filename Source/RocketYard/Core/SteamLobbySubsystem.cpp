#include "Core/SteamLobbySubsystem.h"
#include "OnlineSubsystem.h"
#include "OnlineSessionSettings.h"
#include "Online/OnlineSessionNames.h"
#include "Interfaces/OnlineExternalUIInterface.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Core/RocketYardScaling.h"
#include "UObject/UObjectGlobals.h"

void USteamLobbySubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	if (IOnlineSessionPtr SessionInterface = GetSessionInterface())
	{
		InviteAcceptedHandle = SessionInterface->AddOnSessionUserInviteAcceptedDelegate_Handle(
			FOnSessionUserInviteAcceptedDelegate::CreateUObject(this, &USteamLobbySubsystem::OnSessionUserInviteAccepted));
	}

	PostLoadMapHandle = FCoreUObjectDelegates::PostLoadMapWithWorld.AddUObject(
		this, &USteamLobbySubsystem::OnPostLoadMapWithWorld);
}

void USteamLobbySubsystem::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadMapHandle);
	if (IOnlineSessionPtr SessionInterface = GetSessionInterface())
	{
		SessionInterface->ClearOnCreateSessionCompleteDelegate_Handle(CreateSessionHandle);
		SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
		SessionInterface->ClearOnJoinSessionCompleteDelegate_Handle(JoinSessionHandle);
		SessionInterface->ClearOnDestroySessionCompleteDelegate_Handle(DestroySessionHandle);
		SessionInterface->ClearOnSessionUserInviteAcceptedDelegate_Handle(InviteAcceptedHandle);
	}
	Super::Deinitialize();
}

IOnlineSessionPtr USteamLobbySubsystem::GetSessionInterface() const
{
	if (IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get())
	{
		return Subsystem->GetSessionInterface();
	}
	return nullptr;
}

bool USteamLobbySubsystem::IsSteamSubsystemActive() const
{
	if (IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get())
	{
		return Subsystem->GetSubsystemName() == FName(TEXT("STEAM"));
	}
	return false;
}

bool USteamLobbySubsystem::IsInActiveLobby() const
{
	if (IOnlineSessionPtr SessionInterface = GetSessionInterface())
	{
		return SessionInterface->GetNamedSession(NAME_GameSession) != nullptr;
	}
	return false;
}

FString USteamLobbySubsystem::GetOnlineStatusLabel() const
{
	const bool bHostingListen = GetWorld() && GetWorld()->GetNetMode() == NM_ListenServer;
	const bool bLobbyOpen = IsInActiveLobby() || bHostingListen;
	if (IsSteamSubsystemActive())
	{
		return bLobbyOpen
			? TEXT("STEAM AKTIF (AppID 480)  •  ODA ACIK (HOST)")
			: TEXT("STEAM AKTIF (AppID 480)");
	}
	return bLobbyOpen
		? TEXT("YEREL LAN MODU  •  ODA ACIK (HOST)")
		: TEXT("YEREL LAN MODU (Steam Kapali)");
}

void USteamLobbySubsystem::CreateLobby(int32 MaxPlayers, bool bIsLAN)
{
	if (bIsCreatingSession || bPendingHostAfterMapLoad)
	{
		return;
	}

	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		OnLobbyCreateComplete.Broadcast(false);
		return;
	}

	UWorld* World = GetWorld();
	// If we are already hosting a live Listen Server with an active session, never re-travel onto vport 7777!
	if (World && World->GetNetMode() == NM_ListenServer && SessionInterface->GetNamedSession(NAME_GameSession) != nullptr)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Oda zaten acik! Arkadaslarini davet edebilirsin.")));
		OnLobbyCreateComplete.Broadcast(true);
		return;
	}

	// If we are on Map_MainMenu (NM_Standalone), FIRST open Map_Island_Main?listen,
	// THEN create the Steam Lobby in OnPostLoadMapWithWorld AFTER CleanupWorld(Map_MainMenu) finishes!
	// This prevents CleanupWorld(bSessionEnded=true) from wiping GameSession during map transition!
	if (World && World->GetNetMode() != NM_ListenServer)
	{
		bPendingHostAfterMapLoad = true;
		PendingCreateMaxPlayers = MaxPlayers;
		bPendingCreateLAN = bIsLAN;
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Ada sunucusu aciliyor...")));

		// Strip ?listen suffix for OpenLevel's MapName parameter and pass "listen" in Options
		FString MapOnly = LobbyMapPath;
		int32 QIdx = INDEX_NONE;
		if (MapOnly.FindChar(TEXT('?'), QIdx))
		{
			MapOnly = MapOnly.Left(QIdx);
		}
		UGameplayStatics::OpenLevel(World, FName(*MapOnly), true, TEXT("listen"));
		return;
	}

	bIsCreatingSession = true;

	// Safely tear down any stale session before creating a fresh one on the active Listen Server
	if (SessionInterface->GetNamedSession(NAME_GameSession) != nullptr)
	{
		bPendingCreateAfterDestroy = true;
		PendingCreateMaxPlayers = MaxPlayers;
		bPendingCreateLAN = bIsLAN;
		DestroyCurrentLobby();
		return;
	}

	CreateSessionInternal(MaxPlayers, bIsLAN);
}

void USteamLobbySubsystem::OnPostLoadMapWithWorld(UWorld* LoadedWorld)
{
	if (!bPendingHostAfterMapLoad || !LoadedWorld)
	{
		return;
	}

	if (LoadedWorld->GetNetMode() != NM_ListenServer)
	{
		bPendingHostAfterMapLoad = false;
		return;
	}

	bPendingHostAfterMapLoad = false;
	bIsCreatingSession = true;

	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (SessionInterface.IsValid() && SessionInterface->GetNamedSession(NAME_GameSession) != nullptr)
	{
		bPendingCreateAfterDestroy = true;
		DestroyCurrentLobby();
		return;
	}

	CreateSessionInternal(PendingCreateMaxPlayers, bPendingCreateLAN);
}

void USteamLobbySubsystem::CreateSessionInternal(int32 MaxPlayers, bool bIsLAN)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		OnLobbyCreateComplete.Broadcast(false);
		return;
	}

	SessionInterface->ClearOnCreateSessionCompleteDelegate_Handle(CreateSessionHandle);
	CreateSessionHandle = SessionInterface->AddOnCreateSessionCompleteDelegate_Handle(
		FOnCreateSessionCompleteDelegate::CreateUObject(this, &USteamLobbySubsystem::OnCreateSessionComplete));

	const bool bUseLAN = bIsLAN || !IsSteamSubsystemActive();

	FOnlineSessionSettings SessionSettings;
	SessionSettings.bIsLANMatch = bUseLAN;
	SessionSettings.NumPublicConnections = FMath::Clamp(MaxPlayers, 1, URocketYardScalingLibrary::MaxPlayers);
	SessionSettings.bShouldAdvertise = true;
	SessionSettings.bUsesPresence = true;
	SessionSettings.bUseLobbiesIfAvailable = true;
	SessionSettings.bAllowJoinInProgress = true;
	SessionSettings.bAllowInvites = true;
	SessionSettings.bAllowJoinViaPresence = true;
	SessionSettings.bAllowJoinViaPresenceFriendsOnly = false;
	SessionSettings.bIsDedicated = false;
	SessionSettings.Set(FName(TEXT("ROCKETYARD_VER")), FString(TEXT("v2")), EOnlineDataAdvertisementType::ViaOnlineServiceAndPing);

	const ULocalPlayer* LocalPlayer = GetGameInstance() ? GetGameInstance()->GetFirstGamePlayer() : nullptr;
	if (!LocalPlayer || !SessionInterface->CreateSession(*LocalPlayer->GetPreferredUniqueNetId(), NAME_GameSession, SessionSettings))
	{
		bIsCreatingSession = false;
		SessionInterface->ClearOnCreateSessionCompleteDelegate_Handle(CreateSessionHandle);
		OnLobbyCreateComplete.Broadcast(false);
	}
}

void USteamLobbySubsystem::FindAndJoinFirstLobby(bool bIsLAN)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
	FindSessionsHandle = SessionInterface->AddOnFindSessionsCompleteDelegate_Handle(
		FOnFindSessionsCompleteDelegate::CreateUObject(this, &USteamLobbySubsystem::OnFindSessionsComplete));

	const bool bUseLAN = bIsLAN || !IsSteamSubsystemActive();

	SessionSearch = MakeShared<FOnlineSessionSearch>();
	SessionSearch->MaxSearchResults = 50;
	SessionSearch->bIsLanQuery = bUseLAN;
	SessionSearch->QuerySettings.Set(FName(TEXT("PRESENCE")), true, EOnlineComparisonOp::Equals);
	SessionSearch->QuerySettings.Set(SEARCH_LOBBIES, true, EOnlineComparisonOp::Equals);

	const ULocalPlayer* LocalPlayer = GetGameInstance() ? GetGameInstance()->GetFirstGamePlayer() : nullptr;
	if (!LocalPlayer || !SessionInterface->FindSessions(*LocalPlayer->GetPreferredUniqueNetId(), SessionSearch.ToSharedRef()))
	{
		SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
		OnLobbyJoinComplete.Broadcast(false);
	}
}

bool USteamLobbySubsystem::OpenSteamInviteFriendsUI()
{
	IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get();
	if (!Subsystem)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Online alt sistem bulunamadi.")));
		return false;
	}

	if (!IsInActiveLobby())
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Arkadas davet etmek icin once 'Oda Kur' ile lobi ac!")));
		return false;
	}

	IOnlineExternalUIPtr ExternalUI = Subsystem->GetExternalUIInterface();
	if (!ExternalUI.IsValid())
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Overlay kapali — Steam uzerinden oyunu baslat.")));
		return false;
	}

	const bool bOpened = ExternalUI->ShowInviteUI(0, NAME_GameSession);
	if (bOpened)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Arkadas Davet ekrani acildi!")));
	}
	else
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Overlay acilamadi (Steam calisiyor olmali).")));
	}
	return bOpened;
}

void USteamLobbySubsystem::JoinByIPAddress(const FString& IpAddress)
{
	const FString CleanIP = IpAddress.TrimStartAndEnd();
	if (CleanIP.IsEmpty())
	{
		return;
	}
	if (APlayerController* PC = GetGameInstance() ? GetGameInstance()->GetFirstLocalPlayerController() : nullptr)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(FString::Printf(TEXT("Baglaniliyor: %s ..."), *CleanIP)));
		PC->ClientTravel(CleanIP, TRAVEL_Absolute);
	}
}

void USteamLobbySubsystem::DestroyCurrentLobby()
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		return;
	}

	SessionInterface->ClearOnDestroySessionCompleteDelegate_Handle(DestroySessionHandle);
	DestroySessionHandle = SessionInterface->AddOnDestroySessionCompleteDelegate_Handle(
		FOnDestroySessionCompleteDelegate::CreateUObject(this, &USteamLobbySubsystem::OnDestroySessionComplete));

	SessionInterface->DestroySession(NAME_GameSession);
}

void USteamLobbySubsystem::OnCreateSessionComplete(FName SessionName, bool bWasSuccessful)
{
	bIsCreatingSession = false;

	if (IOnlineSessionPtr SessionInterface = GetSessionInterface())
	{
		SessionInterface->ClearOnCreateSessionCompleteDelegate_Handle(CreateSessionHandle);
		if (bWasSuccessful)
		{
			SessionInterface->StartSession(SessionName);
		}
	}

	OnLobbyCreateComplete.Broadcast(bWasSuccessful);
}

void USteamLobbySubsystem::OnFindSessionsComplete(bool bWasSuccessful)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (SessionInterface.IsValid())
	{
		SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
	}

	if (!bWasSuccessful || !SessionInterface.IsValid() || !SessionSearch.IsValid() || SessionSearch->SearchResults.Num() == 0)
	{
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	// Prefer sessions advertising ROCKETYARD_VER == "v2"
	int32 ChosenIdx = 0;
	for (int32 i = 0; i < SessionSearch->SearchResults.Num(); ++i)
	{
		FString VerStr;
		if (SessionSearch->SearchResults[i].Session.SessionSettings.Get(FName(TEXT("ROCKETYARD_VER")), VerStr) && VerStr == TEXT("v2"))
		{
			ChosenIdx = i;
			break;
		}
	}

	JoinSessionResultInternal(SessionSearch->SearchResults[ChosenIdx]);
}

void USteamLobbySubsystem::JoinSessionResultInternal(const FOnlineSessionSearchResult& SearchResult)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	SessionInterface->ClearOnJoinSessionCompleteDelegate_Handle(JoinSessionHandle);
	JoinSessionHandle = SessionInterface->AddOnJoinSessionCompleteDelegate_Handle(
		FOnJoinSessionCompleteDelegate::CreateUObject(this, &USteamLobbySubsystem::OnJoinSessionComplete));

	const ULocalPlayer* LocalPlayer = GetGameInstance() ? GetGameInstance()->GetFirstGamePlayer() : nullptr;
	if (!LocalPlayer || !SessionInterface->JoinSession(*LocalPlayer->GetPreferredUniqueNetId(), NAME_GameSession, SearchResult))
	{
		SessionInterface->ClearOnJoinSessionCompleteDelegate_Handle(JoinSessionHandle);
		OnLobbyJoinComplete.Broadcast(false);
	}
}

void USteamLobbySubsystem::OnSessionUserInviteAccepted(const bool bWasSuccessful, const int32 ControllerId, FUniqueNetIdPtr UserId, const FOnlineSessionSearchResult& InviteResult)
{
	if (!bWasSuccessful || !InviteResult.IsValid())
	{
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam daveti kabul edildi — odaya baglaniliyor...")));

	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (SessionInterface.IsValid() && SessionInterface->GetNamedSession(NAME_GameSession) != nullptr)
	{
		bPendingJoinInviteAfterDestroy = true;
		PendingInviteResult = InviteResult;
		DestroyCurrentLobby();
		return;
	}

	JoinSessionResultInternal(InviteResult);
}

void USteamLobbySubsystem::OnJoinSessionComplete(FName SessionName, EOnJoinSessionCompleteResult::Type Result)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (SessionInterface.IsValid())
	{
		SessionInterface->ClearOnJoinSessionCompleteDelegate_Handle(JoinSessionHandle);
	}

	if (Result != EOnJoinSessionCompleteResult::Success || !SessionInterface.IsValid())
	{
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	FString ConnectString;
	if (SessionInterface->GetResolvedConnectString(SessionName, ConnectString))
	{
		if (APlayerController* PC = GetGameInstance() ? GetGameInstance()->GetFirstLocalPlayerController() : nullptr)
		{
			PC->ClientTravel(ConnectString, TRAVEL_Absolute);
			OnLobbyJoinComplete.Broadcast(true);
			return;
		}
	}

	OnLobbyJoinComplete.Broadcast(false);
}

void USteamLobbySubsystem::OnDestroySessionComplete(FName SessionName, bool bWasSuccessful)
{
	if (IOnlineSessionPtr SessionInterface = GetSessionInterface())
	{
		SessionInterface->ClearOnDestroySessionCompleteDelegate_Handle(DestroySessionHandle);
	}

	if (bPendingCreateAfterDestroy)
	{
		bPendingCreateAfterDestroy = false;
		CreateSessionInternal(PendingCreateMaxPlayers, bPendingCreateLAN);
	}
	else if (bPendingJoinInviteAfterDestroy)
	{
		bPendingJoinInviteAfterDestroy = false;
		JoinSessionResultInternal(PendingInviteResult);
	}
}
