#include "UI/PC_PrisonerController_K2.h"
#include "Blueprint/UserWidget.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Cave/CaveEmbeddedFindActor.h"
#include "Cave/CaveMinecart.h"
#include "Cave/CaveNoiseManager.h"
#include "Cave/CaveWorkNode.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Environment/IslandAmbienceDirector.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UI/WBP_AdminPanel.h"
#include "UI/WBP_BlackMarketBase.h"
#include "UI/WBP_CaveDiamondExtractMiniGame.h"
#include "UI/WBP_CaveWeakSpotMiniGame.h"
#include "UI/WBP_ChoicePromptBase.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_MainMenuBase.h"
#include "UI/WBP_MatchEndBase.h"
#include "UI/WBP_NightBoatTradeBase.h"
#include "UI/WBP_PrisonMiniGame.h"
#include "UI/WBP_RocketAssemblyBase.h"
#include "UI/WBP_RocketLaunchConfirm.h"
#include "UI/WBP_TactileHud.h"
#include "UI/WBP_WorkMiniGameBase.h"
#include "WorkStations/WorkNodeBase.h"

void APC_PrisonerController_K2::BeginPlay()
{
	Super::BeginPlay();

	if (IsLocalController() && MainHUDClass && !ActiveHUD)
	{
		ActiveHUD = CreateWidget<UWBP_MainHUDBase>(this, MainHUDClass);
		if (ActiveHUD)
		{
			ActiveHUD->AddToViewport(0);
		}
	}

	// G-18: the mini-game HUD (shows itself while a station or a tool job is worked)
	EnsureTactileHud();

	AIslandAmbienceDirector::EnsureForLocalPlayer(this);
}

void APC_PrisonerController_K2::EnsureTactileHud()
{
	if (!IsLocalController() || GetNetMode() == NM_DedicatedServer)
	{
		return;
	}
	if (!TactileHud)
	{
		TactileHud = CreateWidget<UWBP_TactileHud>(this, UWBP_TactileHud::StaticClass());
	}
	// below the main HUD (z 0), so its inventory / pause overlays cover a panel that is still fading out
	if (TactileHud && !TactileHud->IsInViewport())
	{
		TactileHud->AddToViewport(-1);
	}
}

bool APC_PrisonerController_K2::IsTactileHudOnScreen() const
{
	return TactileHud && TactileHud->IsInViewport();
}

void APC_PrisonerController_K2::SetPawn(APawn* InPawn)
{
	Super::SetPawn(InPawn);
	if (InPawn)
	{
		EnsureTactileHud();
	}
}

void APC_PrisonerController_K2::SetupInputComponent()
{
	Super::SetupInputComponent();

	if (InputComponent)
	{
		InputComponent->BindKey(EKeys::F10, IE_Pressed, this, &APC_PrisonerController_K2::ToggleAdminPanel);
	}
}

void APC_PrisonerController_K2::ToggleAdminPanel()
{
	if (AdminPanel && AdminPanel->IsInViewport())
	{
		AdminPanel->ClosePanel();
		return;
	}

	if (!IsLocalController())
	{
		return;
	}
	if (!IsHostAdmin())
	{
		ShowHUDToast(FText::FromString(TEXT("Admin panelini sadece oyunu kuran (host) acabilir.")), ENotifySeverity::Warning);
		return;
	}
	// Only one window at a time (F2-04)
	if (IsWindowOpen() || (ActiveHUD && ActiveHUD->IsAnyPanelOpen()))
	{
		return;
	}

	if (!AdminPanel)
	{
		UClass* AdminCls = LoadClass<UWBP_AdminPanel>(nullptr, TEXT("/Game/UI/WBP_AdminPanel.WBP_AdminPanel_C"));
		AdminPanel = CreateWidget<UWBP_AdminPanel>(this, AdminCls ? AdminCls : UWBP_AdminPanel::StaticClass());
	}
	if (AdminPanel)
	{
		OpenWindow(AdminPanel, 25);
	}
}

void APC_PrisonerController_K2::Server_AdminSetGameMode_Implementation(EAdminGameMode NewMode)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (IsHostAdmin() && Prisoner)
	{
		Prisoner->AdminSetGameMode(NewMode);
	}
}

void APC_PrisonerController_K2::Server_AdminSetCheat_Implementation(EAdminCheat Cheat, bool bEnable)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (IsHostAdmin() && Prisoner)
	{
		Prisoner->AdminSetCheat(Cheat, bEnable);
	}
}

void APC_PrisonerController_K2::Server_AdminAction_Implementation(EAdminAction Action)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (!IsHostAdmin() || !Stash || !GM)
	{
		return;
	}

	switch (Action)
	{
	case EAdminAction::RefillVitals:
		Prisoner->AdminRefillVitals();
		break;
	case EAdminAction::ResetSuspicion:
		Stash->ResetSuspicion();
		break;
	case EAdminAction::GiveCash:
		Stash->AddPersonalCoins(500);
		break;
	case EAdminAction::NextPhase:
		GM->AdvancePhase();
		break;
	case EAdminAction::ToggleTimeFreeze:
		GM->bPhaseTimerFrozen = !GM->bPhaseTimerFrozen;
		if (AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr)
		{
			GS->SetPhaseTimerFrozen(GM->bPhaseTimerFrozen);
		}
		break;
	case EAdminAction::CompleteRocket:
		for (TActorIterator<ARocketSiteBase> It(GetWorld()); It; ++It)
		{
			It->AdminCompleteRocket();
		}
		break;
	}
}

void APC_PrisonerController_K2::Client_OpenWorkMiniGame_Implementation(AWorkNodeBase* WorkNode, int32 SessionId)
{
	OpenWorkMiniGameForNode(WorkNode, SessionId);
}

void APC_PrisonerController_K2::Client_OpenCaveMiniGame_Implementation(ACaveWorkNode* CaveNode, int32 SessionId)
{
	if (!IsLocalController() || !CaveNode)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakNode = TWeakObjectPtr<ACaveWorkNode>(CaveNode), SessionId]()
		{
			if (WeakNode.IsValid())
			{
				Client_OpenCaveMiniGame_Implementation(WeakNode.Get(), SessionId);
			}
		}))
	{
		return;
	}

	if (CaveNode->VeinMode == ECaveVeinMode::PrecisionDiamond && CaveDiamondExtractClass)
	{
		if (UWBP_CaveDiamondExtractMiniGame* DiamondUI = CreateWidget<UWBP_CaveDiamondExtractMiniGame>(this, CaveDiamondExtractClass))
		{
			if (OpenWindow(DiamondUI, 20))
			{
				DiamondUI->InitForCaveNode(CaveNode, SessionId);
			}
		}
	}
	else if (CaveWeakSpotClass)
	{
		if (UWBP_CaveWeakSpotMiniGame* WeakUI = CreateWidget<UWBP_CaveWeakSpotMiniGame>(this, CaveWeakSpotClass))
		{
			if (OpenWindow(WeakUI, 20))
			{
				ActiveCaveWeakUI = WeakUI;
				WeakUI->InitForCaveNode(CaveNode, SessionId);
			}
		}
	}
}

void APC_PrisonerController_K2::Server_CancelCaveMiniGame_Implementation(ACaveWorkNode* CaveNode)
{
	if (!HasAuthority() || !CaveNode)
	{
		return;
	}
	CaveNode->CancelMiningSession(this);
}

void APC_PrisonerController_K2::Server_ReportCaveMiniGameResult_Implementation(ACaveWorkNode* CaveNode, int32 SessionId, const TArray<uint8>& HitResults)
{
	if (!HasAuthority() || !CaveNode)
	{
		return;
	}

	// F5-07: the weak-spot dig is judged click by click (Server_CaveWeakSpotClick); a finished list from the client
	// is only taken for the diamond extraction. G-15: a dig on the rock is judged blow by blow, never from a list.
	if (CaveNode->VeinMode != ECaveVeinMode::PrecisionDiamond || CaveNode->IsTactileDig())
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Gecersiz kazi sonucu.")), ENotifySeverity::Warning);
		return;
	}
	if (!CaveNode->IsActiveMiner(this) || SessionId <= 0 || CaveNode->GetActiveSessionId() != SessionId)
	{
		Client_ShowStatusMessage(FText::FromString(TEXT("Gecersiz veya kapanmis magara kazi oturumu.")), ENotifySeverity::Warning);
		return;
	}

	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (Prisoner && FVector::DistSquared(Prisoner->GetActorLocation(), CaveNode->GetActorLocation()) > FMath::Square(CaveNode->MaxMineDistance + 120.f))
	{
		CaveNode->CancelMiningSession(this);
		Client_ShowStatusMessage(FText::FromString(TEXT("Damardan cok uzaklastin, kazi iptal edildi.")), ENotifySeverity::Warning);
		return;
	}

	// Compute hits, misses, success and perfection purely on the server from raw input list
	int32 Hits = 0;
	int32 Misses = 0;
	const int32 MaxEvents = FMath::Min(HitResults.Num(), 16);
	for (int32 i = 0; i < MaxEvents; ++i)
	{
		if (HitResults[i] != 0)
		{
			++Hits;
		}
		else
		{
			++Misses;
		}
	}

	ResolveCaveDig(CaveNode, Hits, Misses);
}

void APC_PrisonerController_K2::Server_CaveWeakSpotClick_Implementation(ACaveWorkNode* CaveNode, int32 SessionId, FVector2D ClickPos)
{
	if (!HasAuthority() || !CaveNode)
	{
		return;
	}
	if (!CaveNode->IsActiveMiner(this) || SessionId <= 0 || CaveNode->GetActiveSessionId() != SessionId)
	{
		return; // late clicks of a finished dig
	}
	if (CaveNode->IsTactileDig())
	{
		return; // G-15: on the rock the server takes the point from its own view of the blow, not a screen click
	}
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (Prisoner && FVector::DistSquared(Prisoner->GetActorLocation(), CaveNode->GetActorLocation()) > FMath::Square(CaveNode->MaxMineDistance + 120.f))
	{
		CaveNode->CancelMiningSession(this);
		Client_CaveMiniGameEnded(CaveNode);
		Client_ShowStatusMessage(FText::FromString(TEXT("Damardan cok uzaklastin, kazi iptal edildi.")), ENotifySeverity::Warning);
		return;
	}
	bool bEnded = false;
	CaveNode->HandleWeakSpotClick(this, SessionId, ClickPos, bEnded);
	if (bEnded)
	{
		const int32 Hits = CaveNode->GetServerWeakHits();
		const int32 Misses = CaveNode->GetServerWeakMisses();
		Client_CaveMiniGameEnded(CaveNode);
		ResolveCaveDig(CaveNode, Hits, Misses);
	}
}

void APC_PrisonerController_K2::Client_CaveMiniGameEnded_Implementation(ACaveWorkNode* CaveNode)
{
	if (UWBP_CaveWeakSpotMiniGame* WeakUI = ActiveCaveWeakUI.Get())
	{
		WeakUI->EndFromServer();
	}
}

void APC_PrisonerController_K2::ResolveCaveDig(ACaveWorkNode* CaveNode, int32 Hits, int32 Misses)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	const bool bIsDiamond = (CaveNode->VeinMode == ECaveVeinMode::PrecisionDiamond);
	const bool bSuccess = bIsDiamond ? (Hits >= 4 || Misses >= 3) : (Hits >= CaveNode->WeakSpotRequiredHits && Misses < CaveNode->WeakSpotMaxMisses);
	const bool bPerfectExtract = bIsDiamond && (Hits >= 4 && Misses < 3);

	const double Now = GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0;
	const double Elapsed = Now - CaveNode->GetMineSessionStartTime();
	if (bSuccess && Elapsed < static_cast<double>(CaveNode->MinMineDuration))
	{
		CaveNode->CancelMiningSession(this);
		Client_ShowStatusMessage(FText::FromString(TEXT("Cok hizli! Magara kazisi normal suresinde tamamlanmali.")), ENotifySeverity::Warning);
		return;
	}

	const int32 ClampedMisses = FMath::Clamp(Misses, 0, 10);
	if (CaveNode->LinkedNoiseManager && ClampedMisses > 0)
	{
		CaveNode->LinkedNoiseManager->AddNoise(static_cast<float>(ClampedMisses) * 15.f, this);
	}

	if (ACaveEmbeddedFindActor* EmbeddedFind = Cast<ACaveEmbeddedFindActor>(CaveNode))
	{
		EmbeddedFind->HandleExtractionComplete(this, bSuccess, bPerfectExtract, ClampedMisses);
		return;
	}

	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;

	if (!bSuccess)
	{
		CaveNode->FinishMiningSession(this, false);
		Client_ShowStatusMessage(FText::FromString(TEXT("Kazi basarisiz oldu! Magarada gurultu cikti.")), ENotifySeverity::Warning);
		return;
	}

	CaveNode->FinishMiningSession(this, true);

	if (bIsDiamond)
	{
		if (bPerfectExtract && CaveNode->ContrabandDrops.Num() > 0)
		{
			if (ClampedMisses == 0)
			{
				Client_ShowStatusMessage(FText::FromString(TEXT("Kusursuz sokum! Saf Kacak Elmas cikti!")), ENotifySeverity::Success);
			}
			OfferContrabandFind(CaveNode->ContrabandDrops[0], CaveNode);
		}
		else
		{
			if (Stash)
			{
				Stash->AddLegalItem(CaveNode->NormalDrop);
			}
			Client_ShowStatusMessage(FText::FromString(TEXT("Elmas kirildi! Sadece tas parcasi cikti.")), ENotifySeverity::Warning);
		}
		return;
	}

	if (Stash)
	{
		Stash->AddLegalItem(CaveNode->NormalDrop);
	}
	if (CaveNode->LinkedMinecart)
	{
		const int32 OreGain = (ClampedMisses == 0) ? 3 : 2;
		CaveNode->LinkedMinecart->AddOre(OreGain);
	}

	const float ContrabandChance = (ClampedMisses == 0) ? 0.35f : 0.25f;
	if (CaveNode->ContrabandDrops.Num() > 0 && FMath::FRand() <= ContrabandChance)
	{
		OfferContrabandFind(CaveNode->ContrabandDrops[0], CaveNode);
	}
	else
	{
		const FString BonusText = (ClampedMisses == 0)
			? TEXT("Temiz vurus! (+Tas & +3 Cevher Arabaya)")
			: TEXT("Kaya kirildi! (+Tas & +2 Cevher Arabaya)");
		Client_ShowStatusMessage(FText::FromString(BonusText), ENotifySeverity::Success);
	}
}

void APC_PrisonerController_K2::Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem)
{
	Super::Client_OpenContrabandChoiceUI_Implementation(OfferId, FoundItem);
	OpenChoicePromptAt(OfferId, FoundItem, GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
}

void APC_PrisonerController_K2::Client_OpenPirateHaggleUI_Implementation(AActor* PirateBoatActor, int32 BaseOffer)
{
	Super::Client_OpenPirateHaggleUI_Implementation(PirateBoatActor, BaseOffer);
	OpenNightBoatTrade(PirateBoatActor, BaseOffer);
}

void APC_PrisonerController_K2::Client_OpenBlackMarketUI_Implementation(AActor* MarketShipActor)
{
	Super::Client_OpenBlackMarketUI_Implementation(MarketShipActor);
	OpenBlackMarket(MarketShipActor);
}

void APC_PrisonerController_K2::Client_OpenRocketAssemblyUI_Implementation(ARocketSiteBase* RocketSite)
{
	OpenRocketAssembly(RocketSite);
}

void APC_PrisonerController_K2::Client_OpenRocketLaunchConfirm_Implementation(ARocketSiteBase* RocketSite)
{
	if (!IsLocalController() || !RocketSite || IsWindowOpen())
	{
		return;
	}
	if (UWBP_RocketLaunchConfirm* Confirm = CreateWidget<UWBP_RocketLaunchConfirm>(this, UWBP_RocketLaunchConfirm::StaticClass()))
	{
		Confirm->InitWithRocketSite(RocketSite);
		OpenWindow(Confirm, 20, false, 20.f);
	}
}

void APC_PrisonerController_K2::Client_OpenMiniGame_Implementation(APrisonMiniGameActor* Source)
{
	if (!IsLocalController() || !Source)
	{
		return;
	}
	if (MiniGame && MiniGame->IsInViewport())
	{
		MiniGame->CloseMiniGame();
	}
	if (QueueWindowIfBusy([this, WeakSource = TWeakObjectPtr<APrisonMiniGameActor>(Source)]()
		{
			if (WeakSource.IsValid())
			{
				Client_OpenMiniGame_Implementation(WeakSource.Get());
			}
		}))
	{
		return;
	}

	MiniGame = CreateWidget<UWBP_PrisonMiniGame>(this, UWBP_PrisonMiniGame::StaticClass());
	if (MiniGame)
	{
		MiniGame->StartMiniGame(Source);
		OpenWindow(MiniGame, 20);
	}
}

void APC_PrisonerController_K2::Client_MiniGameFeedback_Implementation(const FString& Message, bool bGood, bool bClose, bool bRoundPlayed)
{
	if (MiniGame && MiniGame->IsInViewport())
	{
		MiniGame->ShowFeedback(Message, bGood, bClose, bRoundPlayed);
	}
	else
	{
		ShowHUDToast(FText::FromString(Message), bGood ? ENotifySeverity::Success : ENotifySeverity::Warning);
	}
}

void APC_PrisonerController_K2::Client_CloseMiniGame_Implementation(APrisonMiniGameActor* Source)
{
	if (MiniGame && MiniGame->IsInViewport() && (!Source || MiniGame->GetSource() == Source))
	{
		MiniGame->CloseMiniGame();
	}
}

void APC_PrisonerController_K2::Client_ShowStatusMessage_Implementation(const FText& Message, ENotifySeverity Severity)
{
	Super::Client_ShowStatusMessage_Implementation(Message, Severity);
	ShowHUDToast(Message, Severity);
}

void APC_PrisonerController_K2::Client_ShowWorkProgress_Implementation(const FText& Label, float Fraction)
{
	if (ActiveHUD)
	{
		ActiveHUD->ShowWorkProgress(Label, Fraction);
	}
}

void APC_PrisonerController_K2::Client_OnMatchEnded_Implementation(bool bEscaped, const FText& Reason)
{
	Super::Client_OnMatchEnded_Implementation(bEscaped, Reason);
	OpenMatchEndScreen(bEscaped, Reason);
}

void APC_PrisonerController_K2::FocusWidgetUI(UUserWidget* Widget, bool bGameAndUI)
{
	if (!Widget)
	{
		return;
	}
	// F5-13: a window that gets the focus must be focusable (else UE logs an error and keys go nowhere)
	if (!Widget->IsFocusable())
	{
		Widget->SetIsFocusable(true);
	}

	if (bGameAndUI)
	{
		FInputModeGameAndUI Mode;
		Mode.SetWidgetToFocus(Widget->TakeWidget());
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		SetInputMode(Mode);
	}
	else
	{
		FInputModeUIOnly Mode;
		Mode.SetWidgetToFocus(Widget->TakeWidget());
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		SetInputMode(Mode);
	}
	SetShowMouseCursor(true);
}

void APC_PrisonerController_K2::OpenMainMenu()
{
	if (!IsLocalController() || !MainMenuClass)
	{
		return;
	}

	if (UWBP_MainMenuBase* Menu = CreateWidget<UWBP_MainMenuBase>(this, MainMenuClass))
	{
		OpenWindow(Menu, 10);
	}
}

void APC_PrisonerController_K2::OpenChoicePrompt(int32 OfferId, const FInventoryItemData& FoundItem)
{
	OpenChoicePromptAt(OfferId, FoundItem, GetWorld() ? GetWorld()->GetTimeSeconds() : 0.0);
}

void APC_PrisonerController_K2::OpenChoicePromptAt(int32 OfferId, const FInventoryItemData& FoundItem, double ArrivedAt)
{
	if (!IsLocalController() || !ChoicePromptClass)
	{
		return;
	}
	if (QueueWindowIfBusy([this, OfferId, FoundItem, ArrivedAt]() { OpenChoicePromptAt(OfferId, FoundItem, ArrivedAt); }))
	{
		return;
	}
	// The server gives an offer 30 s, then hands the item to the guard itself; close a little before that.
	// A prompt that waited in the queue only gets the time that is left.
	const double Waited = GetWorld() ? GetWorld()->GetTimeSeconds() - ArrivedAt : 0.0;
	const float TimeLeft = 29.5f - static_cast<float>(Waited);
	if (TimeLeft < 1.f)
	{
		return;
	}

	if (UWBP_ChoicePromptBase* Prompt = CreateWidget<UWBP_ChoicePromptBase>(this, ChoicePromptClass))
	{
		// UI only: E and F answer the prompt and no longer also reach the world behind it
		if (OpenWindow(Prompt, 20, false, TimeLeft))
		{
			Prompt->InitWithOffer(OfferId, FoundItem);
		}
	}
}

UWBP_WorkMiniGameBase* APC_PrisonerController_K2::OpenWorkMiniGame(EWorkJobType JobType)
{
	if (!IsLocalController() || !WorkMiniGameClass)
	{
		return nullptr;
	}

	if (IsWindowOpen())
	{
		return nullptr;
	}
	if (UWBP_WorkMiniGameBase* Work = CreateWidget<UWBP_WorkMiniGameBase>(this, WorkMiniGameClass))
	{
		if (OpenWindow(Work, 20))
		{
			Work->StartWorkMiniGame(JobType, 3, 1.1f);
			return Work;
		}
	}
	return nullptr;
}

void APC_PrisonerController_K2::OpenWorkMiniGameForNode(AWorkNodeBase* WorkNode, int32 SessionId)
{
	if (!IsLocalController() || !WorkMiniGameClass)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakNode = TWeakObjectPtr<AWorkNodeBase>(WorkNode), SessionId]()
		{
			if (WeakNode.IsValid())
			{
				OpenWorkMiniGameForNode(WeakNode.Get(), SessionId);
			}
		}))
	{
		return;
	}

	if (UWBP_WorkMiniGameBase* Work = CreateWidget<UWBP_WorkMiniGameBase>(this, WorkMiniGameClass))
	{
		if (OpenWindow(Work, 20))
		{
			Work->StartWorkMiniGameForNode(WorkNode, SessionId, 3, 1.1f);
		}
	}
}

void APC_PrisonerController_K2::OpenNightBoatTrade(AActor* BoatActor, int32 BaseOffer)
{
	if (!IsLocalController() || !NightBoatTradeClass)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakBoat = TWeakObjectPtr<AActor>(BoatActor), BaseOffer]()
		{
			if (WeakBoat.IsValid())
			{
				OpenNightBoatTrade(WeakBoat.Get(), BaseOffer);
			}
		}))
	{
		return;
	}

	if (UWBP_NightBoatTradeBase* BoatUI = CreateWidget<UWBP_NightBoatTradeBase>(this, NightBoatTradeClass))
	{
		if (OpenWindow(BoatUI, 15))
		{
			BoatUI->InitWithBoat(BoatActor, BaseOffer);
		}
	}
}

void APC_PrisonerController_K2::OpenBlackMarket(AActor* ShipActor)
{
	if (!IsLocalController() || !BlackMarketClass)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakShip = TWeakObjectPtr<AActor>(ShipActor)]()
		{
			if (WeakShip.IsValid())
			{
				OpenBlackMarket(WeakShip.Get());
			}
		}))
	{
		return;
	}

	if (UWBP_BlackMarketBase* MarketUI = CreateWidget<UWBP_BlackMarketBase>(this, BlackMarketClass))
	{
		if (OpenWindow(MarketUI, 15))
		{
			MarketUI->InitWithMarketShip(ShipActor);
		}
	}
}

void APC_PrisonerController_K2::OpenRocketAssembly(ARocketSiteBase* RocketSite)
{
	if (!IsLocalController() || !RocketAssemblyClass)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakSite = TWeakObjectPtr<ARocketSiteBase>(RocketSite)]()
		{
			if (WeakSite.IsValid())
			{
				OpenRocketAssembly(WeakSite.Get());
			}
		}))
	{
		return;
	}

	if (UWBP_RocketAssemblyBase* AssemblyUI = CreateWidget<UWBP_RocketAssemblyBase>(this, RocketAssemblyClass))
	{
		if (OpenWindow(AssemblyUI, 20))
		{
			AssemblyUI->InitWithRocketSite(RocketSite, 5);
		}
	}
}

void APC_PrisonerController_K2::OpenMatchEndScreen(bool bEscaped, const FText& Reason)
{
	if (!IsLocalController())
	{
		return;
	}
	if (!MatchEndClass)
	{
		MatchEndClass = LoadClass<UWBP_MatchEndBase>(nullptr, TEXT("/Game/UI/WBP_MatchEnd.WBP_MatchEnd_C"));
	}
	if (!MatchEndClass)
	{
		return;
	}
	// The end screen takes over from whatever was open
	CloseAllWindows();

	if (UWBP_MatchEndBase* MatchEndUI = CreateWidget<UWBP_MatchEndBase>(this, MatchEndClass))
	{
		if (OpenWindow(MatchEndUI, 30))
		{
			MatchEndUI->InitMatchResult(bEscaped, Reason);
		}
	}
}

void APC_PrisonerController_K2::ShowHUDToast(const FText& Message, ENotifySeverity Severity)
{
	if (ActiveHUD)
	{
		ActiveHUD->ShowNotification(Message, Severity, 3.0f);
	}
}

void APC_PrisonerController_K2::ToggleInventoryUI()
{
	if (ActiveHUD && !IsWindowOpen())
	{
		ActiveHUD->ToggleInventoryOverlay();
	}
}

void APC_PrisonerController_K2::TogglePauseMenuUI()
{
	// ESC reached the game (the window lost keyboard focus): close the window instead of pausing
	if (IsWindowOpen())
	{
		CloseTopWindow();
		return;
	}
	if (ActiveHUD)
	{
		ActiveHUD->TogglePauseOverlay();
	}
}

void APC_PrisonerController_K2::Server_DebugAdvancePhase_Implementation()
{
#if !UE_BUILD_SHIPPING
	// F1-07: Only listen-server host admin may advance phases in non-shipping builds!
	if (!IsHostAdmin())
	{
		return;
	}
	if (UWorld* World = GetWorld())
	{
		if (AGM_PrisonIsland* GM = World->GetAuthGameMode<AGM_PrisonIsland>())
		{
			GM->AdvancePhase();
		}
	}
#endif
}

void APC_PrisonerController_K2::K2_NextPhase()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin())
	{
		return;
	}
	Server_DebugAdvancePhase();
#endif
}

void APC_PrisonerController_K2::K2_TestMenu()
{
#if !UE_BUILD_SHIPPING
	OpenMainMenu();
#endif
}

void APC_PrisonerController_K2::K2_TestChoice()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin())
	{
		return;
	}
	FInventoryItemData TestItem;
	TestItem.ItemId = FName(TEXT("Diamond"));
	TestItem.DisplayName = FText::FromString(TEXT("Kacak Elmas"));
	TestItem.Category = EItemCategory::Contraband;
	TestItem.BaseValue = 500;
	TestItem.QuotaValue = 5;
	if (HasAuthority())
	{
		OfferContrabandFind(TestItem, this);
	}
	else
	{
		OpenChoicePrompt(0, TestItem);
	}
#endif
}

void APC_PrisonerController_K2::K2_TestWork()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenWorkMiniGame(EWorkJobType::Mining);
#endif
}

void APC_PrisonerController_K2::K2_TestBoat()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenNightBoatTrade(nullptr, 500);
#endif
}

void APC_PrisonerController_K2::K2_TestMarket()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenBlackMarket(nullptr);
#endif
}

void APC_PrisonerController_K2::K2_TestRocket()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenRocketAssembly(nullptr);
#endif
}

void APC_PrisonerController_K2::K2_TestMatchEnd()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenMatchEndScreen(true, FText::FromString(TEXT("Roketle adadan basariyla kactin!")));
#endif
}

void APC_PrisonerController_K2::K2_TestWeakSpot()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	if (IsLocalController() && CaveWeakSpotClass)
	{
		UWBP_CaveWeakSpotMiniGame* WeakUI = IsWindowOpen() ? nullptr : CreateWidget<UWBP_CaveWeakSpotMiniGame>(this, CaveWeakSpotClass);
		if (WeakUI && OpenWindow(WeakUI, 20))
		{
			WeakUI->InitForCaveNode(nullptr);
		}
	}
#endif
}

void APC_PrisonerController_K2::K2_TestDiamondExtract()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	if (IsLocalController() && CaveDiamondExtractClass)
	{
		UWBP_CaveDiamondExtractMiniGame* DiamondUI = IsWindowOpen() ? nullptr : CreateWidget<UWBP_CaveDiamondExtractMiniGame>(this, CaveDiamondExtractClass);
		if (DiamondUI && OpenWindow(DiamondUI, 20))
		{
			DiamondUI->InitForCaveNode(nullptr);
		}
	}
#endif
}
