#include "UI/PC_PrisonerController_K2.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Blueprint/UserWidget.h"
#include "Activities/PrisonMiniGameActor.h"
#include "Core/COMP_PreGame.h"
#include "Core/GM_PrisonIsland.h"
#include "Core/GS_IslandState.h"
#include "Environment/IslandAmbienceDirector.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "Escape/RocketSiteBase.h"
#include "Intro/IntroScene.h"
#include "Tactile/RYTactileFX.h"
#include "UI/WBP_Journal.h"
#include "UI/WBP_Letter.h"
#include "Kismet/GameplayStatics.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UI/WBP_AdminPanel.h"
#include "UI/WBP_FindChoice.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_MainMenuBase.h"
#include "UI/WBP_MatchEndBase.h"
#include "UI/WBP_NameTags.h"
#include "UI/WBP_PreGame.h"
#include "UI/WBP_RocketLaunchConfirm.h"
#include "UI/WBP_TactileHud.h"
#include "UI/WBP_TradeWindow.h"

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
	// G-170: the names over the others' heads, under everything else on the screen
	if (!NameTags)
	{
		NameTags = CreateWidget<UWBP_NameTags>(this, UWBP_NameTags::StaticClass());
	}
	if (NameTags && !NameTags->IsInViewport())
	{
		NameTags->AddToViewport(-2);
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
		InputComponent->BindKey(EKeys::Enter, IE_Pressed, this, &APC_PrisonerController_K2::TogglePreGame); // G-170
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

bool APC_PrisonerController_K2::TakeAdminRequest()
{
	const double Now = FPlatformTime::Seconds();
	if (!HasAuthority() || Now < NextAdminRequestTime)
	{
		return false;
	}
	NextAdminRequestTime = Now + 0.1;
	return true;
}

void APC_PrisonerController_K2::Server_AdminSetGameMode_Implementation(EAdminGameMode NewMode)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (Prisoner && TakeAdminRequest())
	{
		Prisoner->AdminSetGameMode(NewMode);
	}
}

void APC_PrisonerController_K2::Server_AdminSetCheat_Implementation(EAdminCheat Cheat, bool bEnable)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	if (Prisoner && TakeAdminRequest())
	{
		Prisoner->AdminSetCheat(Cheat, bEnable);
	}
}

void APC_PrisonerController_K2::Server_AdminAction_Implementation(EAdminAction Action)
{
	ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetPawn());
	UCOMP_PrisonerStash* Stash = Prisoner ? Prisoner->GetStashComponent() : nullptr;
	AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (!Stash || !GM || !TakeAdminRequest())
	{
		return;
	}

	switch (Action)
	{
	case EAdminAction::RefillVitals:
		Prisoner->AdminRefillVitals();
		break;
	case EAdminAction::GiveCash:
		Stash->AddPersonalCoins(500);
		break;
	case EAdminAction::GiveTools:
		Prisoner->GetToolsComponent()->GiveTools(UCOMP_PrisonerTools::AllTools);
		break;
	case EAdminAction::NextPhase:
		GM->AdvancePhase();
		break;
	case EAdminAction::ToggleTimeFreeze:
		if (UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld()); PreGame && PreGame->IsWaiting())
		{
			PreGame->StartGame(); // G-170: the button says "ZAMANI BAŞLAT", and that is what begins the first day
			break;
		}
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
	case EAdminAction::CompleteQuota:
		if (!GM->AdminCompleteQuota())
		{
			Client_ShowStatusMessage(FText::FromString(TEXT("Kota bu gece sayıldı. Sabah tekrar bas.")), ENotifySeverity::Warning);
		}
		break;
	}
}

void APC_PrisonerController_K2::Client_OpenContrabandChoiceUI_Implementation(int32 OfferId, const FInventoryItemData& FoundItem)
{
	Super::Client_OpenContrabandChoiceUI_Implementation(OfferId, FoundItem);
	if (!IsLocalController())
	{
		return;
	}
	// G-174: a strip below the crosshair; the game goes on around it
	if (!FindChoice)
	{
		FindChoice = CreateWidget<UWBP_FindChoice>(this, UWBP_FindChoice::StaticClass());
	}
	if (FindChoice)
	{
		if (!FindChoice->IsInViewport())
		{
			FindChoice->AddToViewport(4);
		}
		FindChoice->AddOffer(OfferId, FoundItem);
	}
}

void APC_PrisonerController_K2::Client_CloseContrabandChoice_Implementation(int32 OfferId)
{
	if (FindChoice)
	{
		FindChoice->RemoveOffer(OfferId);
	}
}

bool APC_PrisonerController_K2::IsFindChoiceOpen() const
{
	return FindChoice && FindChoice->IsOpen();
}

bool APC_PrisonerController_K2::ScrollFindChoice(int32 Step)
{
	return FindChoice && FindChoice->Scroll(Step);
}

bool APC_PrisonerController_K2::ConfirmFindChoice()
{
	return FindChoice && FindChoice->Confirm();
}

void APC_PrisonerController_K2::Client_OpenTradeUI_Implementation(AActor* Ship)
{
	Super::Client_OpenTradeUI_Implementation(Ship);
	OpenTrade(Ship);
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

void APC_PrisonerController_K2::Client_OpenLetter_Implementation(ERYLetter Letter, bool bLearnt)
{
	if (!IsLocalController() || IsWindowOpen())
	{
		return;
	}
	UUserWidget* Page = nullptr;
	if (Letter == ERYLetter::Journal)
	{
		Page = CreateWidget<UWBP_Journal>(this, UWBP_Journal::StaticClass());
	}
	else if (UWBP_Letter* Sheet = CreateWidget<UWBP_Letter>(this, UWBP_Letter::StaticClass()))
	{
		Sheet->Init(Letter, bLearnt);
		Page = Sheet;
	}
	if (Page)
	{
		URYTactileFX::Sound(this, URYTactileFX::FindSound(TEXT("/Game/Audio/Dorm/SFX_Dorm_PaperRoll.SFX_Dorm_PaperRoll")), ERYProcSfx::Click, GetPawn() ? GetPawn()->GetActorLocation() : FVector::ZeroVector, 0.5f, 1.3f);
		OpenWindow(Page, 20, false, 0.f);
	}
}

void APC_PrisonerController_K2::Client_OpenPickBench_Implementation()
{
	if (IsLocalController() && ActiveHUD && !IsWindowOpen())
	{
		ActiveHUD->OpenPickBench();
	}
}

void APC_PrisonerController_K2::Client_ShowStatusMessage_Implementation(const FText& Message, ENotifySeverity Severity)
{
	Super::Client_ShowStatusMessage_Implementation(Message, Severity);
	if (TradeWindow && TradeWindow->IsInViewport() && Severity != ENotifySeverity::Danger)
	{
		TradeWindow->ShowAnswer(Message, Severity); // the trader answers in his window, not behind it
		return;
	}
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

void APC_PrisonerController_K2::OpenLobbyOnly()
{
	if (!IsLocalController() || !MainMenuClass)
	{
		return;
	}

	if (UWBP_MainMenuBase* Menu = CreateWidget<UWBP_MainMenuBase>(this, MainMenuClass))
	{
		OpenWindow(Menu, 10);
		Menu->OpenLobbyOnlyMode();
	}
}

void APC_PrisonerController_K2::OpenTrade(AActor* Ship)
{
	if (!IsLocalController() || !Ship)
	{
		return;
	}
	if (QueueWindowIfBusy([this, WeakShip = TWeakObjectPtr<AActor>(Ship)]() { OpenTrade(WeakShip.Get()); }))
	{
		return;
	}
	TradeWindow = CreateWidget<UWBP_TradeWindow>(this, UWBP_TradeWindow::StaticClass());
	if (TradeWindow)
	{
		TradeWindow->Ship = Ship;
		OpenWindow(TradeWindow, 15);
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
	if (AIntroScene::Runs(GetWorld()))
	{
		return; // G-309: the pause menu would open behind the film
	}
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
	TestItem.DisplayName = FText::FromString(TEXT("Kaçak Elmas"));
	TestItem.Category = EItemCategory::Contraband;
	TestItem.BaseValue = 500;
	TestItem.QuotaValue = 5;
	if (HasAuthority())
	{
		OfferContrabandChoice(TestItem, nullptr); // G-174: the strip of the felled tree
	}
#endif
}

void APC_PrisonerController_K2::K2_TestBoat()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenTrade(UGameplayStatics::GetActorOfClass(this, APirateBoatBase::StaticClass()));
#endif
}

void APC_PrisonerController_K2::K2_TestMarket()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenTrade(UGameplayStatics::GetActorOfClass(this, ABlackMarketShipBase::StaticClass()));
#endif
}

void APC_PrisonerController_K2::K2_TestMatchEnd()
{
#if !UE_BUILD_SHIPPING
	if (!IsHostAdmin()) { return; }
	OpenMatchEndScreen(true, FText::FromString(TEXT("Roketle adadan başarıyla kaçtın!")));
#endif
}
