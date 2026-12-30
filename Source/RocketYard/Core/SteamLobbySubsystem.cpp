#include "Core/SteamLobbySubsystem.h"
#include "OnlineSubsystem.h"
#include "OnlineSessionSettings.h"
#include "Online/OnlineSessionNames.h"
#include "Interfaces/OnlineExternalUIInterface.h"
#include "Interfaces/OnlineFriendsInterface.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/NetConnection.h"
#include "Engine/NetDriver.h"
#include "Engine/World.h"
#include "GameFramework/OnlineReplStructs.h"
#include "GameFramework/PlayerController.h"
#include "Kismet/GameplayStatics.h"
#include "Core/RocketYardScaling.h"
#include "UObject/UObjectGlobals.h"

namespace
{
	const FName LobbyVersionKey(TEXT("ROCKETYARD_VER"));
	const FString LobbyVersionValue(TEXT("v2"));
}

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

	if (GEngine)
	{
		NetworkFailureHandle = GEngine->OnNetworkFailure().AddUObject(
			this, &USteamLobbySubsystem::HandleNetworkFailure);
		TravelFailureHandle = GEngine->OnTravelFailure().AddUObject(
			this, &USteamLobbySubsystem::HandleTravelFailure);
	}
}

void USteamLobbySubsystem::Deinitialize()
{
	FCoreUObjectDelegates::PostLoadMapWithWorld.Remove(PostLoadMapHandle);
	if (GEngine)
	{
		GEngine->OnNetworkFailure().Remove(NetworkFailureHandle);
		GEngine->OnTravelFailure().Remove(TravelFailureHandle);
	}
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
			? TEXT("STEAM AKTİF (AppID 480)  •  ODA AÇIK (HOST)")
			: TEXT("STEAM AKTİF (AppID 480)");
	}
	return bLobbyOpen
		? TEXT("YEREL LAN MODU  •  ODA AÇIK (HOST)")
		: TEXT("YEREL LAN MODU (Steam Kapalı)");
}

void USteamLobbySubsystem::ClearPendingDisconnectError()
{
	bHasPendingDisconnectError = false;
	LastDisconnectReason = FText::GetEmpty();
	LastDisconnectDetail.Empty();
}

FText USteamLobbySubsystem::FormatNetworkFailureReason(uint8 FailureTypeByte, const FString& ErrorString)
{
	const FString LowerErr = ErrorString.ToLower();
	if (LowerErr.Contains(TEXT("full")) || LowerErr.Contains(TEXT("max")) || LowerErr.Contains(TEXT("dolu")))
	{
		return FText::FromString(TEXT("Sunucu dolu"));
	}

	const ENetworkFailure::Type FailureType = static_cast<ENetworkFailure::Type>(FailureTypeByte);
	switch (FailureType)
	{
	case ENetworkFailure::ConnectionTimeout:
		return FText::FromString(TEXT("Bağlantı zaman aşımı"));
	case ENetworkFailure::ConnectionLost:
		return FText::FromString(TEXT("Host ayrıldı"));
	case ENetworkFailure::FailureReceived:
		if (LowerErr.Contains(TEXT("timeout")) || LowerErr.Contains(TEXT("timed out")))
		{
			return FText::FromString(TEXT("Bağlantı zaman aşımı"));
		}
		return FText::FromString(TEXT("Host ayrıldı"));
	case ENetworkFailure::PendingConnectionFailure:
		if (LowerErr.Contains(TEXT("timeout")) || LowerErr.Contains(TEXT("timed out")))
		{
			return FText::FromString(TEXT("Bağlantı zaman aşımı"));
		}
		return FText::FromString(TEXT("Sunucuya bağlanılamadı"));
	case ENetworkFailure::OutdatedClient:
	case ENetworkFailure::OutdatedServer:
		return FText::FromString(TEXT("Oyun sürümü uyumsuz"));
	case ENetworkFailure::NetDriverCreateFailure:
	case ENetworkFailure::NetDriverListenFailure:
	case ENetworkFailure::NetGuidMismatch:
	case ENetworkFailure::NetChecksumMismatch:
	default:
		return FText::FromString(TEXT("Bağlantı kesildi"));
	}
}

FText USteamLobbySubsystem::FormatTravelFailureReason(uint8 FailureTypeByte, const FString& ErrorString)
{
	const FString LowerErr = ErrorString.ToLower();
	if (LowerErr.Contains(TEXT("full")) || LowerErr.Contains(TEXT("max")))
	{
		return FText::FromString(TEXT("Sunucu dolu"));
	}
	if (LowerErr.Contains(TEXT("timeout")) || LowerErr.Contains(TEXT("timed out")))
	{
		return FText::FromString(TEXT("Bağlantı zaman aşımı"));
	}

	const ETravelFailure::Type FailureType = static_cast<ETravelFailure::Type>(FailureTypeByte);
	switch (FailureType)
	{
	case ETravelFailure::ClientTravelFailure:
	case ETravelFailure::PendingNetGameCreateFailure:
		return FText::FromString(TEXT("Sunucuya bağlanılamadı"));
	case ETravelFailure::LoadMapFailure:
	case ETravelFailure::PackageMissing:
	case ETravelFailure::PackageVersion:
	case ETravelFailure::TravelFailure:
		return FText::FromString(TEXT("Harita yüklenemedi"));
	case ETravelFailure::InvalidURL:
	case ETravelFailure::NoLevel:
	case ETravelFailure::CheatCommands:
	case ETravelFailure::ServerTravelFailure:
	default:
		return FText::FromString(TEXT("Harita geçişi başarısız oldu"));
	}
}

void USteamLobbySubsystem::SetPendingDisconnectError(const FText& Reason, const FString& Detail, bool bReturnToMenu)
{
	LastDisconnectReason = Reason;
	LastDisconnectDetail = Detail;
	bHasPendingDisconnectError = true;
	bPendingReturnToMenuAfterFailure = bReturnToMenu;

	OnDisconnectError.Broadcast(Reason);
	OnLobbyStatusMessage.Broadcast(Reason);
}

void USteamLobbySubsystem::HandleNetworkFailure(UWorld* World, UNetDriver* NetDriver, ENetworkFailure::Type FailureType, const FString& ErrorString)
{
	UGameInstance* GI = GetGameInstance();
	if (!GI || (World && World->GetGameInstance() != GI))
	{
		return;
	}

	if (World && World->GetNetMode() != NM_Client)
	{
		return; // G-316: a guest timing out reaches the host too; the host stays on his island
	}

	const FText Reason = FormatNetworkFailureReason(static_cast<uint8>(FailureType), ErrorString);
	UE_LOG(LogTemp, Warning, TEXT("[SteamLobby] NetworkFailure type=%d err='%s' -> '%s'"),
		static_cast<int32>(FailureType), *ErrorString, *Reason.ToString());

	bPendingHostAfterMapLoad = false;
	bIsCreatingSession = false;

	DestroyCurrentLobby();
	SetPendingDisconnectError(Reason, ErrorString, /*bReturnToMenu=*/true);

	UWorld* TargetWorld = World ? World : GetWorld();
	if (TargetWorld)
	{
		const FString CurrentMap = UWorld::RemovePIEPrefix(TargetWorld->GetOutermost()->GetName());
		if (!CurrentMap.Contains(TEXT("Map_MainMenu")))
		{
			UGameplayStatics::OpenLevel(TargetWorld, FName(*MainMenuMapPath), true);
		}
	}
}

void USteamLobbySubsystem::HandleTravelFailure(UWorld* World, ETravelFailure::Type FailureType, const FString& ErrorString)
{
	UGameInstance* GI = GetGameInstance();
	if (!GI || (World && World->GetGameInstance() != GI))
	{
		return;
	}

	if (World && World->GetNetMode() == NM_ListenServer)
	{
		return; // G-316
	}

	const FText Reason = FormatTravelFailureReason(static_cast<uint8>(FailureType), ErrorString);
	UE_LOG(LogTemp, Warning, TEXT("[SteamLobby] TravelFailure type=%d err='%s' -> '%s'"),
		static_cast<int32>(FailureType), *ErrorString, *Reason.ToString());

	bPendingHostAfterMapLoad = false;
	bIsCreatingSession = false;

	DestroyCurrentLobby();
	SetPendingDisconnectError(Reason, ErrorString, /*bReturnToMenu=*/true);

	UWorld* TargetWorld = World ? World : GetWorld();
	if (TargetWorld)
	{
		const FString CurrentMap = UWorld::RemovePIEPrefix(TargetWorld->GetOutermost()->GetName());
		if (!CurrentMap.Contains(TEXT("Map_MainMenu")))
		{
			UGameplayStatics::OpenLevel(TargetWorld, FName(*MainMenuMapPath), true);
		}
	}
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
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Oda zaten açık! Arkadaşlarını davet edebilirsin.")));
		OnLobbyCreateComplete.Broadcast(true);
		return;
	}

	// If we are on Map_MainMenu (NM_Standalone), FIRST open Map_Island_Main?listen,
	// THEN create the Steam Lobby in OnPostLoadMapWithWorld AFTER CleanupWorld(Map_MainMenu) finishes!
	if (World && World->GetNetMode() != NM_ListenServer)
	{
		bPendingHostAfterMapLoad = true;
		PendingCreateMaxPlayers = MaxPlayers;
		bPendingCreateLAN = bIsLAN;
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Ada sunucusu açılıyor...")));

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
	if (!LoadedWorld || LoadedWorld->GetGameInstance() != GetGameInstance())
	{
		return;
	}

	if (bPendingReturnToMenuAfterFailure)
	{
		const FString LoadedMap = UWorld::RemovePIEPrefix(LoadedWorld->GetOutermost()->GetName());
		if (LoadedMap.Contains(TEXT("Map_MainMenu")))
		{
			bPendingReturnToMenuAfterFailure = false;
			return;
		}
		// UE's BrowseToDefaultMap may have redirected to GameDefaultMap (Map_Island_Main); steer back to Map_MainMenu.
		UGameplayStatics::OpenLevel(LoadedWorld, FName(*MainMenuMapPath), true);
		return;
	}

	if (!bPendingHostAfterMapLoad)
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
	SessionSettings.Set(LobbyVersionKey, LobbyVersionValue, EOnlineDataAdvertisementType::ViaOnlineServiceAndPing);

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
	const bool bUseLAN = bIsLAN || !IsSteamSubsystemActive();
	if (bUseLAN)
	{
		// In LAN/offline testing mode, search only LAN Rocket Yard lobbies.
		StartSessionSearch(true, /*bFriendsOnly=*/false);
		return;
	}

	IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get();
	IOnlineFriendsPtr FriendsInterface = Subsystem ? Subsystem->GetFriendsInterface() : nullptr;
	if (!FriendsInterface.IsValid())
	{
		UE_LOG(LogTemp, Warning, TEXT("[SteamLobby] Friends interface unavailable; refusing to join non-friend lobbies."));
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	CachedFriendIdStrings.Reset();
	bCurrentSearchFriendsOnly = true;
	bCurrentSearchIsLAN = false;

	const FString FriendsListName = EFriendsLists::ToString(EFriendsLists::Default);
	const bool bStarted = FriendsInterface->ReadFriendsList(
		0,
		FriendsListName,
		FOnReadFriendsListComplete::CreateUObject(this, &USteamLobbySubsystem::OnReadFriendsListComplete));

	if (!bStarted)
	{
		UE_LOG(LogTemp, Warning, TEXT("[SteamLobby] ReadFriendsList failed to start."));
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
	}
}

void USteamLobbySubsystem::FindAndJoinPublicLobby(bool bIsLAN)
{
	StartSessionSearch(bIsLAN, /*bFriendsOnly=*/false);
}

void USteamLobbySubsystem::OnReadFriendsListComplete(int32 LocalUserNum, bool bWasSuccessful, const FString& ListName, const FString& ErrorStr)
{
	IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get();
	IOnlineFriendsPtr FriendsInterface = Subsystem ? Subsystem->GetFriendsInterface() : nullptr;

	CachedFriendIdStrings.Reset();
	if (bWasSuccessful && FriendsInterface.IsValid())
	{
		TArray<TSharedRef<FOnlineFriend>> Friends;
		if (FriendsInterface->GetFriendsList(LocalUserNum, ListName, Friends))
		{
			for (const TSharedRef<FOnlineFriend>& Friend : Friends)
			{
				const FUniqueNetIdRef FriendId = Friend->GetUserId();
				if (FriendId->IsValid())
				{
					CachedFriendIdStrings.Add(FriendId->ToString());
				}
			}
		}
	}

	UE_LOG(LogTemp, Log, TEXT("[SteamLobby] ReadFriendsList success=%d friends=%d err='%s'"),
		bWasSuccessful ? 1 : 0, CachedFriendIdStrings.Num(), *ErrorStr);

	if (CachedFriendIdStrings.Num() == 0)
	{
		// F6-03: No Steam friends -> never fall back to stranger lobbies
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	StartSessionSearch(/*bIsLAN=*/false, /*bFriendsOnly=*/true);
}

void USteamLobbySubsystem::StartSessionSearch(bool bIsLAN, bool bFriendsOnly)
{
	IOnlineSessionPtr SessionInterface = GetSessionInterface();
	if (!SessionInterface.IsValid())
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	bCurrentSearchFriendsOnly = bFriendsOnly;
	bCurrentSearchIsLAN = bIsLAN || !IsSteamSubsystemActive();

	SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
	FindSessionsHandle = SessionInterface->AddOnFindSessionsCompleteDelegate_Handle(
		FOnFindSessionsCompleteDelegate::CreateUObject(this, &USteamLobbySubsystem::OnFindSessionsComplete));

	SessionSearch = MakeShared<FOnlineSessionSearch>();
	SessionSearch->MaxSearchResults = 50;
	SessionSearch->bIsLanQuery = bCurrentSearchIsLAN;
	SessionSearch->QuerySettings.Set(FName(TEXT("PRESENCE")), true, EOnlineComparisonOp::Equals);
	SessionSearch->QuerySettings.Set(SEARCH_LOBBIES, true, EOnlineComparisonOp::Equals);
	SessionSearch->QuerySettings.Set(LobbyVersionKey, LobbyVersionValue, EOnlineComparisonOp::Equals);

	const ULocalPlayer* LocalPlayer = GetGameInstance() ? GetGameInstance()->GetFirstGamePlayer() : nullptr;
	if (!LocalPlayer || !SessionInterface->FindSessions(*LocalPlayer->GetPreferredUniqueNetId(), SessionSearch.ToSharedRef()))
	{
		SessionInterface->ClearOnFindSessionsCompleteDelegate_Handle(FindSessionsHandle);
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
	}
}

bool USteamLobbySubsystem::OpenSteamInviteFriendsUI()
{
	IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get();
	if (!Subsystem)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Online alt sistem bulunamadı.")));
		return false;
	}

	if (!IsInActiveLobby())
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Arkadaş davet etmek için önce 'Oda Kur' ile lobi aç!")));
		return false;
	}

	IOnlineExternalUIPtr ExternalUI = Subsystem->GetExternalUIInterface();
	if (!ExternalUI.IsValid())
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Overlay kapalı — Steam üzerinden oyunu başlat.")));
		return false;
	}

	const bool bOpened = ExternalUI->ShowInviteUI(0, NAME_GameSession);
	if (bOpened)
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Arkadaş Davet ekranı açıldı!")));
	}
	else
	{
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam Overlay açılamadı (Steam çalışıyor olmalı).")));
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
		OnLobbyStatusMessage.Broadcast(FText::FromString(FString::Printf(TEXT("Bağlanılıyor: %s ..."), *CleanIP)));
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
	if (SessionInterface->GetNamedSession(NAME_GameSession) == nullptr)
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
		UE_LOG(LogTemp, Log, TEXT("[SteamLobby] FindSessions empty/failed (ok=%d friendsOnly=%d)"),
			bWasSuccessful ? 1 : 0, bCurrentSearchFriendsOnly ? 1 : 0);
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
		return;
	}

	IOnlineSubsystem* Subsystem = IOnlineSubsystem::Get();
	IOnlineFriendsPtr FriendsInterface = Subsystem ? Subsystem->GetFriendsInterface() : nullptr;
	const FString FriendsListName = EFriendsLists::ToString(EFriendsLists::Default);

	// F6-03: Never fall back to index 0; require ROCKETYARD_VER == "v2" and (when friends-only) a Steam friend owner.
	int32 ChosenIdx = INDEX_NONE;
	for (int32 i = 0; i < SessionSearch->SearchResults.Num(); ++i)
	{
		const FOnlineSessionSearchResult& Candidate = SessionSearch->SearchResults[i];
		FString VerStr;
		if (!Candidate.Session.SessionSettings.Get(LobbyVersionKey, VerStr) || VerStr != LobbyVersionValue)
		{
			continue;
		}

		if (bCurrentSearchFriendsOnly && IsSteamSubsystemActive())
		{
			const FUniqueNetIdPtr OwnerId = Candidate.Session.OwningUserId;
			const bool bIsFriendOwner = OwnerId.IsValid() &&
				(CachedFriendIdStrings.Contains(OwnerId->ToString()) ||
				 (FriendsInterface.IsValid() && FriendsInterface->IsFriend(0, *OwnerId, FriendsListName)));
			if (!bIsFriendOwner)
			{
				continue;
			}
		}

		ChosenIdx = i;
		break;
	}

	if (ChosenIdx == INDEX_NONE)
	{
		UE_LOG(LogTemp, Log, TEXT("[SteamLobby] No matching lobby among %d results (friendsOnly=%d)"),
			SessionSearch->SearchResults.Num(), bCurrentSearchFriendsOnly ? 1 : 0);
		OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		OnLobbyJoinComplete.Broadcast(false);
		return;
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

	OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Steam daveti kabul edildi — odaya bağlanılıyor...")));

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
		if (Result == EOnJoinSessionCompleteResult::SessionIsFull)
		{
			SetPendingDisconnectError(FText::FromString(TEXT("Sunucu dolu")), TEXT("SessionIsFull"), /*bReturnToMenu=*/false);
		}
		else if (Result == EOnJoinSessionCompleteResult::SessionDoesNotExist)
		{
			OnLobbyStatusMessage.Broadcast(FText::FromString(TEXT("Lobi bulunamadı")));
		}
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

void USteamLobbySubsystem::Debug_SimulateHostShutdown()
{
#if !UE_BUILD_SHIPPING
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (UNetDriver* NetDriver = World->GetNetDriver())
	{
		TArray<UNetConnection*> Conns = NetDriver->ClientConnections;
		for (UNetConnection* Conn : Conns)
		{
			if (Conn)
			{
				Conn->Close();
			}
		}
	}
#endif
}
