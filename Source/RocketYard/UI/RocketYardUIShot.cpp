#include "UI/RocketYardUIShot.h"
#include "Core/RY_SaveGame.h"
#include "Core/RY_SaveSubsystem.h"
#include "Kismet/GameplayStatics.h"
#if WITH_EDITOR
#include "AssetCompilingManager.h"
#endif
#include "Blueprint/UserWidget.h"
#include "Blueprint/WidgetTree.h"
#include "Components/TextBlock.h"
#include "Components/WidgetSwitcher.h"
#include "Engine/Engine.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Slate/WidgetRenderer.h"
#include "Widgets/SWidget.h"

#include "EngineUtils.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/COMP_Trader.h"
#include "AI_And_Events/PirateBoatBase.h"
#include "Core/RYTrade.h"
#include "UI/ItemUpgradePreviewStage.h"
#include "ContentStreaming.h"
#include "UI/CharacterPreviewStage.h"
#include "UI/TradeGoodsStage.h"
#include "UI/WBP_AdminPanel.h"
#include "UI/WBP_CharacterEditor.h"
#include "UI/WBP_ChoicePromptBase.h"
#include "UI/WBP_ConnectionError.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_MainMenuBase.h"
#include "UI/WBP_MatchEndBase.h"
#include "UI/WBP_PrisonMiniGame.h"
#include "UI/WBP_RocketAssemblyBase.h"
#include "Escape/RocketSiteBase.h"
#include "UI/WBP_RocketLaunchConfirm.h"
#include "UI/WBP_SettingsPanel.h"
#include "UI/WBP_GuardEye.h"
#include "GameFramework/PlayerState.h"
#include "Sports/BasketballScoreboard.h"
#include "UI/WBP_SportsHUD.h"
#include "UI/WBP_SportsMatch.h"
#include "UI/WBP_TactileHud.h"
#include "UI/WBP_TradeWindow.h"
#include "UI/WBP_WorkMiniGameBase.h"

static bool CaptureWidget(UWorld* World, UUserWidget* Widget, const FString& OutDir, const FString& FileName, int32 Width, int32 Height, float Scale = 1.f)
{
#if WITH_EDITOR
	FAssetCompilingManager::Get().FinishAllCompilation();
#endif

	TSharedRef<SWidget> SlateWidget = Widget->TakeWidget();
	SlateWidget->SlatePrepass(Scale);

	UTextureRenderTarget2D* RT = UKismetRenderingLibrary::CreateRenderTarget2D(World, Width, Height, ETextureRenderTargetFormat::RTF_RGBA8_SRGB, FLinearColor(0.08f, 0.14f, 0.18f, 1.f), false);
	if (!RT)
	{
		return false;
	}
	RT->bForceLinearGamma = false;
	RT->UpdateResourceImmediate(true);

	FWidgetRenderer Renderer(false, true);
	Renderer.SetIsPrepassNeeded(true);
	Renderer.DrawWidget(RT, SlateWidget, Scale, FVector2D(static_cast<float>(Width), static_cast<float>(Height)), 0.016f, false);
	FlushRenderingCommands();
	Renderer.DrawWidget(RT, SlateWidget, Scale, FVector2D(static_cast<float>(Width), static_cast<float>(Height)), 0.016f, false);
	FlushRenderingCommands();

	UKismetRenderingLibrary::ExportRenderTarget(World, RT, OutDir, FileName);
	UE_LOG(LogTemp, Log, TEXT("UI_SHOT_SAVED=%s/%s"), *OutDir, *FileName);
	return true;
}

bool URocketYardUIShot::CaptureWidgetClassToPng(UObject* WorldContextObject, TSubclassOf<UUserWidget> WidgetClass, const FString& OutDir, const FString& FileName, int32 Width, int32 Height)
{
	if (!WidgetClass || !WorldContextObject)
	{
		return false;
	}
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	if (!World)
	{
		return false;
	}

	UUserWidget* Widget = CreateWidget<UUserWidget>(World, WidgetClass);
	return Widget && CaptureWidget(World, Widget, OutDir, FileName, Width, Height);
}

bool URocketYardUIShot::CaptureUpgradeScreen(UObject* WorldContextObject, int32 ToolIdx, const TArray<int32>& Levels, const TArray<int32>& NotOwned, int32 Money,
	const FString& OutDir, const FString& FileName, int32 Width, int32 Height)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UClass* HudClass = LoadClass<UWBP_MainHUDBase>(nullptr, TEXT("/Game/UI/WBP_MainHUD.WBP_MainHUD_C"));
	UWBP_MainHUDBase* Hud = World && HudClass ? CreateWidget<UWBP_MainHUDBase>(World, HudClass) : nullptr;
	if (!Hud)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Hud->TakeWidget(); // let go of, it would be built anew, with the screen closed
	Hud->ShowUpgradeForPicture(ToolIdx, Levels, NotOwned, Money, FIntPoint(Width, Height));
	const bool bDone = CaptureWidget(World, Hud, OutDir, FileName, Width, Height, FMath::Min(Width, Height) / 1080.f);
	for (TActorIterator<AItemUpgradePreviewStage> Stage(World); Stage; ++Stage)
	{
		Stage->Destroy();
	}
	return bDone;
}

bool URocketYardUIShot::CaptureCharacterEditor(UObject* WorldContextObject, int32 Category, FName Preset, const FString& OutDir, const FString& FileName)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UWBP_CharacterEditor* Window = World ? CreateWidget<UWBP_CharacterEditor>(World, UWBP_CharacterEditor::StaticClass()) : nullptr;
	if (!Window)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Window->TakeWidget();
	const FRYAvatar Look = FRYAvatarTables::Preset(Preset);
	if (Look.bSet)
	{
		Window->Wear(Look);
	}
	Window->ShowCategory(Category);
	ACharacterPreviewStage* Stage = Window->GetStage();
	if (Stage)
	{
#if WITH_EDITOR
		FAssetCompilingManager::Get().FinishAllCompilation();
#endif
		for (int32 i = 0; i < 3; ++i) // a tool has no frames in which the sharp textures could come
		{
			Stage->TakePicture();
			IStreamingManager::Get().UpdateResourceStreaming(0.1f, true);
			IStreamingManager::Get().StreamAllResources(5.f);
			FlushRenderingCommands();
		}
	}
	for (int32 i = 0; Stage && i < 10; ++i)
	{
		Stage->TakePicture();
		FlushRenderingCommands();
	}
	const bool bDone = CaptureWidget(World, Window, OutDir, FileName, 1920, 1080);
	if (Stage)
	{
		Stage->Destroy();
	}
	return bDone;
}

bool URocketYardUIShot::CaptureTradeWindow(UObject* WorldContextObject, FName Buyer, bool bBuying, const TMap<FName, int32>& Pocket, FName Chosen,
	int32 Asked, const FString& OutDir, const FString& FileName)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	const bool bMarket = Buyer.IsNone();
	AActor* Ship = World ? World->SpawnActor<AActor>(bMarket ? ABlackMarketShipBase::StaticClass() : APirateBoatBase::StaticClass()) : nullptr;
	UWBP_TradeWindow* Window = Ship ? CreateWidget<UWBP_TradeWindow>(World, UWBP_TradeWindow::StaticClass()) : nullptr;
	if (!Window)
	{
		return false;
	}
	Ship->FindComponentByClass<UCOMP_Trader>()->BuyerId = bMarket ? FRYTrade::BlackMarket : Buyer;
	if (ABlackMarketShipBase* Market = Cast<ABlackMarketShipBase>(Ship))
	{
		Market->OfferStage = 0;
	}
	Window->Ship = Ship;
	for (const TPair<FName, int32>& Held : Pocket)
	{
		FInventoryItemData& Item = Window->PocketForPicture.AddDefaulted_GetRef();
		Item.ItemId = Held.Key;
		Item.Category = EItemCategory::Contraband;
		Item.Quantity = Held.Value;
	}
	const TSharedRef<SWidget> Kept = Window->TakeWidget();
	Window->ShowTab(!bBuying);
	Window->Choose(Chosen);
	if (Asked > 0)
	{
		Window->SetAsked(Asked);
	}
	if (ATradeGoodsStage* Stage = Window->GetStage())
	{
		Stage->TakePicture();
	}
	const bool bDone = CaptureWidget(World, Window, OutDir, FileName, 1920, 1080);
	if (ATradeGoodsStage* Stage = Window->GetStage())
	{
		Stage->Destroy();
	}
	Ship->Destroy();
	return bDone;
}

bool URocketYardUIShot::CaptureQuotas(UObject* WorldContextObject, TArray<FResourceQuotaEntry> Quotas, const FString& OutDir, const FString& FileName)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UClass* HudClass = LoadClass<UWBP_MainHUDBase>(nullptr, TEXT("/Game/UI/WBP_MainHUD.WBP_MainHUD_C"));
	UWBP_MainHUDBase* Hud = World && HudClass ? CreateWidget<UWBP_MainHUDBase>(World, HudClass) : nullptr;
	if (!Hud)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Hud->TakeWidget();
	Hud->ProcessEvent(Hud->FindFunctionChecked(TEXT("HandleDailyQuotasUpdated")), &Quotas); // its only parameter
	return CaptureWidget(World, Hud, OutDir, FileName, 1920, 1080);
}

bool URocketYardUIShot::CaptureWidgetState(UObject* WorldContextObject, const FString& ClassPath, const TArray<FName>& Show, const TArray<FName>& Hide,
	const TMap<FName, FString>& Texts, const TArray<FString>& Notices, const FString& OutDir, const FString& FileName, int32 Width)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UClass* Class = LoadClass<UUserWidget>(nullptr, *ClassPath);
	UUserWidget* Widget = World && Class ? CreateWidget<UUserWidget>(World, Class) : nullptr;
	if (!Widget)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Widget->TakeWidget(); // builds the layout; let go of, it would be built anew
	for (const FString& Notice : Notices)
	{
		if (UWBP_MainHUDBase* Hud = Cast<UWBP_MainHUDBase>(Widget))
		{
			Hud->ShowNotification(FText::FromString(Notice.Mid(2)), static_cast<ENotifySeverity>(FCString::Atoi(*Notice.Left(1))), 60.f);
		}
	}
	auto Find = [Widget](FName Name)
	{
		UWidget* Found = Widget->WidgetTree ? Widget->WidgetTree->FindWidget(Name) : nullptr;
		UE_CLOG(!Found, LogTemp, Warning, TEXT("UI_SHOT_NO_WIDGET=%s"), *Name.ToString());
		return Found;
	};
	for (const FName& Name : Hide)
	{
		if (UWidget* W = Find(Name))
		{
			W->SetVisibility(ESlateVisibility::Collapsed);
		}
	}
	for (const FName& Name : Show)
	{
		if (UWidget* W = Find(Name))
		{
			W->SetVisibility(ESlateVisibility::Visible);
			if (UWidgetSwitcher* Pages = Cast<UWidgetSwitcher>(W->GetParent()))
			{
				Pages->SetActiveWidget(W);
			}
		}
	}
	for (const TPair<FName, FString>& Text : Texts)
	{
		if (UTextBlock* T = Cast<UTextBlock>(Find(Text.Key)))
		{
			T->SetText(FText::FromString(Text.Value));
		}
	}
	return CaptureWidget(World, Widget, OutDir, FileName, Width, 1080);
}

void URocketYardUIShot::SampleSaves(bool bWrite)
{
	for (int32 i = 0; i < 3; ++i)
	{
		const FString Slot = FString::Printf(TEXT("%s_Picture%d"), *URY_SaveSubsystem::SlotName, i);
		if (!bWrite)
		{
			UGameplayStatics::DeleteGameInSlot(Slot, 0);
			continue;
		}
		URY_SaveGame* Save = NewObject<URY_SaveGame>();
		Save->SaveVersion = URY_SaveGame::CurrentVersion;
		Save->SavedAt = FDateTime(2026, 12, 23, 19, 40) - FTimespan::FromHours(31 * i);
		Save->Day = 9 - 3 * i;
		Save->SharedVaultCoins = 4350 - 1700 * i;
		Save->RocketPartsBuilt = 7 - 3 * i;
		Save->Players.SetNum(1 + i);
		UGameplayStatics::SaveGameToSlot(Save, Slot, 0);
	}
}

bool URocketYardUIShot::CaptureSports(UObject* WorldContextObject, int32 Which, const FString& OutDir, const FString& FileName)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	ABasketballScoreboard* Board = World && !World->IsGameWorld() ? World->SpawnActor<ABasketballScoreboard>() : nullptr;
	if (!Board)
	{
		return false;
	}
	TArray<APlayerState*> People;
	for (const TCHAR* Name : { TEXT("Mahkum 1"), TEXT("Uzun İsimli Bir Mahkum Arkadaş"), TEXT("Şükrü") })
	{
		People.Add(World->SpawnActor<APlayerState>());
		People.Last()->SetPlayerName(Name);
	}
	Board->Debug_Match(Which == 0 ? ERYMatchPhase::Gathering : Which == 3 ? ERYMatchPhase::Countdown : ERYMatchPhase::Playing, People);
	bool bDone = false;
	if (Which < 2)
	{
		UWBP_SportsMatch* Window = CreateWidget<UWBP_SportsMatch>(World, UWBP_SportsMatch::StaticClass());
		Window->Board = Board;
		bDone = CaptureWidget(World, Window, OutDir, FileName, 1920, 1080);
	}
	else
	{
		UWBP_SportsHUD* Hud = CreateWidget<UWBP_SportsHUD>(World, UWBP_SportsHUD::StaticClass());
		Hud->Board = Board;
		const TSharedRef<SWidget> Kept = Hud->TakeWidget();
		Hud->Add(Which == 2 ? ERYMatchNews::Dunk : ERYMatchNews::NotCleared, 1, People[1], 2);
		bDone = CaptureWidget(World, Hud, OutDir, FileName, 1920, 1080);
	}
	for (APlayerState* P : People)
	{
		P->Destroy();
	}
	Board->Destroy();
	return bDone;
}

bool URocketYardUIShot::CaptureTactileHud(UObject* WorldContextObject, const FString& OutDir, const FString& FileName, int32 Which)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UWBP_TactileHud* Hud = World ? CreateWidget<UWBP_TactileHud>(World, UWBP_TactileHud::StaticClass()) : nullptr;
	if (!Hud)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Hud->TakeWidget();
	auto T = [](const TCHAR* Line) { return FText::FromString(Line); };
	FRYTactileHudState State;
	State.bThin = Which == 1 || Which == 2;
	switch (Which)
	{
	case 1: // a thin line: the work is seen close up
		State.Status = T(TEXT("Sağa kaçıyor, sola yatır!"));
		State.StatusTone = ERYTactileHudTone::Warn;
		State.Controls.Emplace(T(TEXT("SOL TIK")), T(TEXT("Sar")), true);
		State.Controls.Emplace(T(TEXT("FARE")), T(TEXT("Oltayı yatır")));
		State.Controls.Emplace(T(TEXT("SAĞ TIK")), T(TEXT("Bırak")));
		break;
	case 2: // ... with marks
		State.Status = T(TEXT("Sus! Kıpırdama."));
		State.StatusTone = ERYTactileHudTone::Bad;
		State.TallyDone = 7;
		State.TallyOf = 12;
		State.Controls.Emplace(T(TEXT("SOL TIK")), T(TEXT("Somunu sık")));
		State.Controls.Emplace(T(TEXT("E")), T(TEXT("Bırak")));
		break;
	case 3: // a table: marks and a longer line
		State.Title = T(TEXT("Bilek Güreşi"));
		State.Subtitle = T(TEXT("Karşındaki Mahkûm 3, ortada $50"));
		State.TallyDone = 2;
		State.TallyOf = 3;
		State.Status = T(TEXT("Yüklendi! Dayan, sonra karşılık ver"));
		State.StatusTone = ERYTactileHudTone::Neutral;
		State.Controls.Emplace(T(TEXT("SOL TIK")), T(TEXT("Bastır")));
		State.Controls.Emplace(T(TEXT("SAĞ TIK")), T(TEXT("Dayan")), true);
		State.Controls.Emplace(T(TEXT("E")), T(TEXT("Kalk")));
		break;
	default:
	{
		State.Title = T(TEXT("Kazma"));
		State.Subtitle = T(TEXT("Parlayan çatlağa vur"));
		State.Progress = 0.6f;
		State.ProgressText = T(TEXT("%60"));
		State.Status = T(TEXT("İyi vuruş"));
		State.StatusTone = ERYTactileHudTone::Good;
		FRYTactileHudMeter Meter;
		Meter.Label = T(TEXT("Güç"));
		Meter.Value = 0.55f;
		Meter.ZoneMin = 0.45f;
		Meter.ZoneMax = 0.7f;
		State.Meters.Add(Meter);
		State.Controls.Emplace(T(TEXT("SOL TIK")), T(TEXT("Vur")), true);
		State.Controls.Emplace(T(TEXT("E")), T(TEXT("Bırak")));
	}
	}
	Hud->ShowForShot(State);
	return CaptureWidget(World, Hud, OutDir, FileName, 1920, 1080);
}

bool URocketYardUIShot::CaptureGuardEye(UObject* WorldContextObject, float Suspicion, ERYWatched Watched, float Noise, const FString& OutDir, const FString& FileName)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UWBP_GuardEye* Eye = World ? CreateWidget<UWBP_GuardEye>(World, UWBP_GuardEye::StaticClass()) : nullptr;
	if (!Eye)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Eye->TakeWidget();
	Eye->ShowForShot(Suspicion, Watched, Noise);
	return CaptureWidget(World, Eye, OutDir, FileName, 320, 100);
}

bool URocketYardUIShot::CaptureMatchEnd(UObject* WorldContextObject, int32 Players, const FString& OutDir, const FString& FileName, int32 Width, int32 Height)
{
	UWorld* World = GEngine ? GEngine->GetWorldFromContextObject(WorldContextObject, EGetWorldErrorMode::ReturnNull) : nullptr;
	UClass* ScreenClass = LoadClass<UWBP_MatchEndBase>(nullptr, TEXT("/Game/UI/WBP_MatchEnd.WBP_MatchEnd_C"));
	UWBP_MatchEndBase* Screen = World && ScreenClass ? CreateWidget<UWBP_MatchEndBase>(World, ScreenClass) : nullptr;
	if (!Screen)
	{
		return false;
	}
	const TSharedRef<SWidget> Kept = Screen->TakeWidget();
	FRandomStream Dice(173);
	TArray<FRYMatchEndLine> Lines;
	for (int32 i = 0; i < Players; ++i)
	{
		FRYMatchEndLine& Line = Lines.AddDefaulted_GetRef();
		Line.Name = i == 2 ? TEXT("Uzun_Isimli_Bir_Mahkûm_Oyuncu_32") : FString::Printf(TEXT("Mahkûm %d"), i + 1);
		Line.bOwn = i == 1;
		Line.Stats.bEscaped = i % 3 != 2;
		for (int32 What = 0; What < static_cast<int32>(ERYStat::Num) && i != 7; ++What)
		{
			const ERYStat Stat = static_cast<ERYStat>(What);
			const int32 Most = Stat == ERYStat::Earned ? 4200 : Stat == ERYStat::Gambled ? 900 : Stat <= ERYStat::Stone ? 60 : 9;
			Line.Stats.Add(Stat, Stat == ERYStat::Gambled ? Dice.RandRange(-Most, Most) : FMath::Max(0, Dice.RandRange(-Most / 4, Most)));
		}
	}
	Screen->InitMatchResult(true, FText::FromString(TEXT("Rokete bindin ve adadan kaçtın!")));
	Screen->ShowLines(Lines);
	return CaptureWidget(World, Screen, OutDir, FileName, Width, Height, FMath::Min(Width, Height) / 1080.f);
}

int32 URocketYardUIShot::CaptureAllGameUIs(UObject* WorldContextObject, const FString& OutDir)
{
	struct FShotEntry { const TCHAR* FileName; const TCHAR* BlueprintPath; TSubclassOf<UUserWidget> Fallback; };
	const FShotEntry Entries[] = {
		{ TEXT("WBP_MainHUD.png"),                    TEXT("/Game/UI/WBP_MainHUD.WBP_MainHUD_C"),                               UWBP_MainHUDBase::StaticClass() },
		{ TEXT("WBP_MainMenu.png"),                   TEXT("/Game/UI/WBP_MainMenu.WBP_MainMenu_C"),                             UWBP_MainMenuBase::StaticClass() },
		{ TEXT("WBP_AdminPanel.png"),                 TEXT("/Game/UI/WBP_AdminPanel.WBP_AdminPanel_C"),                         UWBP_AdminPanel::StaticClass() },
		{ TEXT("WBP_RocketAssembly.png"),             TEXT("/Game/UI/WBP_RocketAssembly.WBP_RocketAssembly_C"),                 UWBP_RocketAssemblyBase::StaticClass() },
		{ TEXT("WBP_RocketLaunchConfirm.png"),        nullptr,                                                                  UWBP_RocketLaunchConfirm::StaticClass() },
		{ TEXT("WBP_MatchEnd.png"),                   TEXT("/Game/UI/WBP_MatchEnd.WBP_MatchEnd_C"),                             UWBP_MatchEndBase::StaticClass() },
		{ TEXT("WBP_ChoicePrompt.png"),               TEXT("/Game/UI/WBP_ChoicePrompt.WBP_ChoicePrompt_C"),                     UWBP_ChoicePromptBase::StaticClass() },
		{ TEXT("WBP_WorkMiniGame.png"),               TEXT("/Game/UI/WBP_WorkMiniGame.WBP_WorkMiniGame_C"),                     UWBP_WorkMiniGameBase::StaticClass() },
		{ TEXT("WBP_PrisonMiniGame.png"),             nullptr,                                                                  UWBP_PrisonMiniGame::StaticClass() },
		{ TEXT("WBP_ConnectionError.png"),            nullptr,                                                                  UWBP_ConnectionError::StaticClass() },
		{ TEXT("WBP_SettingsPanel.png"),              nullptr,                                                                  UWBP_SettingsPanel::StaticClass() },
	};

	int32 SavedCount = 0;
	for (const FShotEntry& E : Entries)
	{
		TSubclassOf<UUserWidget> Cls = E.Fallback;
		if (E.BlueprintPath)
		{
			if (UClass* Loaded = LoadClass<UUserWidget>(nullptr, E.BlueprintPath))
			{
				Cls = Loaded;
			}
		}
		if (CaptureWidgetClassToPng(WorldContextObject, Cls, OutDir, E.FileName, 1920, 1080))
		{
			++SavedCount;
		}
	}
	UE_LOG(LogTemp, Log, TEXT("UI_SHOT_TOTAL=%d"), SavedCount);
	return SavedCount;
}
