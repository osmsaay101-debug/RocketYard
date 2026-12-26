#include "UI/WBP_SettingsPanel.h"
#include "Core/RYUseKeys.h"
#include "UI/RocketYardUIBuilder.h"
#include "AudioDevice.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Components/WidgetSwitcher.h"
#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/ConfigCacheIni.h"
#include "Player/CH_Prisoner.h"

namespace
{
	const TCHAR* SettingsSection = TEXT("/Script/RocketYard.Settings");

	const TCHAR* QualityNames[4] = { TEXT("DÜŞÜK"), TEXT("ORTA"), TEXT("YÜKSEK"), TEXT("EPİK") };
	const TCHAR* WindowNames[3]  = { TEXT("TAM EKRAN"), TEXT("ÇERÇEVESİZ"), TEXT("PENCERELİ") };
	const FIntPoint Resolutions[5] = { FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080), FIntPoint(2560, 1440), FIntPoint(3840, 2160) };
	const float FrameLimits[5] = { 30.f, 60.f, 120.f, 144.f, 0.f };
	const EWindowMode::Type WindowModes[3] = { EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed };
}

UWBP_SettingsPanel* UWBP_SettingsPanel::OpenFor(UObject* WorldContext, APlayerController* Owner, int32 ZOrder)
{
	UWBP_SettingsPanel* Panel = nullptr;
	if (Owner)
	{
		Panel = CreateWidget<UWBP_SettingsPanel>(Owner, UWBP_SettingsPanel::StaticClass());
	}
	else if (UWorld* World = WorldContext ? WorldContext->GetWorld() : nullptr)
	{
		Panel = CreateWidget<UWBP_SettingsPanel>(World, UWBP_SettingsPanel::StaticClass());
	}
	if (Panel)
	{
		Panel->AddToViewport(ZOrder);
		Panel->SetKeyboardFocus();
	}
	return Panel;
}

TSharedRef<SWidget> UWBP_SettingsPanel::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_SettingsPanel::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	LoadCurrentValues();
	RefreshLabels();
	SetActiveTab(0);
}

FReply UWBP_SettingsPanel::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		ClosePanel();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_SettingsPanel::ClosePanel()
{
	OnClosed.Broadcast();
	RemoveFromParent();
}

void UWBP_SettingsPanel::Bind(UButton* Btn, TFunction<void()> Fn)
{
	if (!Btn)
	{
		return;
	}
	USettingsPanelClick* H = NewObject<USettingsPanelClick>(this);
	H->Callback = MoveTemp(Fn);
	ClickHandlers.Add(H);
	Btn->OnClicked.AddDynamic(H, &USettingsPanelClick::HandleClicked);
}

void UWBP_SettingsPanel::BuildLayout()
{
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SettingsRoot"));
	WidgetTree->RootWidget = Root;

	const FRYWindow Window = FRocketYardUIBuilder::AddWindow(WidgetTree, Root, TEXT("Settings"), TEXT("AYARLAR"), FVector2D(860.f, 640.f));
	UVerticalBox* Main = Window.Main;
	Bind(Window.CloseX, [this]() { ClosePanel(); });

	// Tabs
	UHorizontalBox* Tabs = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsTabs"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Tabs))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 16.f));
	}
	const TCHAR* TabLabels[3] = { TEXT("GÖRÜNTÜ"), TEXT("SES"), TEXT("KONTROL") };
	for (int32 i = 0; i < 3; ++i)
	{
		USizeBox* TabSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SettingsTabSize_%d"), i));
		TabSize->SetHeightOverride(48.f);
		UButton* TabBtn = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, *FString::Printf(TEXT("Btn_SettingsTab_%d"), i), TabLabels[i], 16, RYStyle::BtnFill);
		TabSize->AddChild(TabBtn);
		if (UHorizontalBoxSlot* S = Tabs->AddChildToHorizontalBox(TabSize))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetPadding(FMargin(i == 0 ? 0.f : 6.f, 0.f, i == 2 ? 0.f : 6.f, 0.f));
		}
		TabButtons.Add(TabBtn);
		Bind(TabBtn, [this, i]() { SetActiveTab(i); });
	}

	// Pages
	PageSwitcher = WidgetTree->ConstructWidget<UWidgetSwitcher>(UWidgetSwitcher::StaticClass(), TEXT("SettingsPages"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(PageSwitcher))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// --- GORUNTU ---
	UVerticalBox* PageVideo = MakePage(TEXT("Page_Video"));
	AddCycleRow(PageVideo, TEXT("Row_Quality"), TEXT("Grafik Kalitesi"), Val_Quality, [this](int32 D) { QualityLvl = (QualityLvl + D + 4) % 4; });
	AddCycleRow(PageVideo, TEXT("Row_WindowMode"), TEXT("Ekran Modu"), Val_WindowMode, [this](int32 D) { WindowModeIdx = (WindowModeIdx + D + 3) % 3; });
	AddCycleRow(PageVideo, TEXT("Row_Resolution"), TEXT("Cozunurluk"), Val_Resolution, [this](int32 D) { ResolutionIdx = (ResolutionIdx + D + 5) % 5; });
	AddCycleRow(PageVideo, TEXT("Row_VSync"), TEXT("Dikey Senkronizasyon (VSync)"), Val_VSync, [this](int32) { bVSync = !bVSync; });
	AddCycleRow(PageVideo, TEXT("Row_FrameLimit"), TEXT("FPS Sınırı"), Val_FrameLimit, [this](int32 D) { FrameLimitIdx = (FrameLimitIdx + D + 5) % 5; });
	AddSliderRow(PageVideo, TEXT("Row_ResScale"), TEXT("Render Ölçeği"), Slider_ResScale, Val_ResScale, 0.5f, 1.f, 0.05f);
	Slider_ResScale->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleResScaleChanged);

	// --- SES ---
	UVerticalBox* PageAudio = MakePage(TEXT("Page_Audio"));
	AddSliderRow(PageAudio, TEXT("Row_Volume"), TEXT("Ana Ses"), Slider_Volume, Val_Volume, 0.f, 1.f, 0.05f);
	Slider_Volume->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleVolumeChanged);
	AddCycleRow(PageAudio, TEXT("Row_MicMode"), TEXT("Sesli Sohbet"), Val_MicMode, [this](int32) { bOpenMic = !bOpenMic; });
	UTextBlock* AudioHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_AudioHint"), TEXT("Bas-Konuş modunda konuşmak için [V] tuşunu basılı tut. Yakınlık sesi 16m menzillidir."), 12, RYStyle::TextDim);
	FRocketYardUIBuilder::AddToVBox(PageAudio, AudioHint, 10.f);

	// --- KONTROL ---
	UVerticalBox* PageControls = MakePage(TEXT("Page_Controls"));
	AddSliderRow(PageControls, TEXT("Row_Sensitivity"), TEXT("Fare Hassasiyeti"), Slider_Sensitivity, Val_Sensitivity, 0.2f, 2.5f, 0.05f);
	Slider_Sensitivity->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleSensitivityChanged);
	AddCycleRow(PageControls, TEXT("Row_InvertY"), TEXT("Fare Y Eksenini Ters Çevir"), Val_InvertY, [this](int32) { bInvertY = !bInvertY; });
	FRocketYardUIBuilder::AddSectionTitle(WidgetTree, PageControls, TEXT("Txt_KeysTitle"), TEXT("TUŞLAR"));
	AddKeyRow(PageControls, TEXT("Key_Move"), TEXT("Hareket"), TEXT("W A S D"));
	// G-94: from the one place that decides the keys
	AddKeyRow(PageControls, TEXT("Key_Interact"), TEXT("Al / Bırak / Kullan"), RYUseKeys::KeyOf(ERYUse::Take).ToString());
	AddKeyRow(PageControls, TEXT("Key_Ride"), TEXT("Bin / In / Tut / It"), RYUseKeys::KeyOf(ERYUse::Ride).ToString());
	AddKeyRow(PageControls, TEXT("Key_Drop"), TEXT("Elindekini Yere At"), RYUseKeys::DropKey().ToString());
	AddKeyRow(PageControls, TEXT("Key_Tools"), TEXT("Aletler"), TEXT("1 - 3, 5, 6, 8"));
	AddKeyRow(PageControls, TEXT("Key_Lamp"), TEXT("Kafa Lambası"), TEXT("T"));
	AddKeyRow(PageControls, TEXT("Key_Inventory"), TEXT("Çanta ve Aletleri Göster / Kapat"), TEXT("TAB"));
	AddKeyRow(PageControls, TEXT("Key_Smoke"), TEXT("Sigara Çıkar / Fırlat / Küllük"), FString::Printf(TEXT("7 / %s / R"), *RYUseKeys::DropKey().ToString()));
	AddKeyRow(PageControls, TEXT("Key_Voice"), TEXT("Bas-Konuş"), TEXT("V"));
	AddKeyRow(PageControls, TEXT("Key_Pause"), TEXT("Duraklat"), TEXT("ESC"));

	UHorizontalBox* Footer = FRocketYardUIBuilder::AddFooter(WidgetTree, Main, TEXT("SettingsFooter"));
	auto AddFooterBtn = [&](FName Name, const FString& Label, const FLinearColor& Fill, bool bFillSpace)
	{
		return FRocketYardUIBuilder::AddFooterButton(WidgetTree, Footer, Name, Label, Fill, bFillSpace);
	};
	Bind(AddFooterBtn(TEXT("Btn_SettingsDefaults"), TEXT("VARSAYILAN"), RYStyle::BtnFill, true), [this]() { ResetDefaults(); });
	Bind(AddFooterBtn(TEXT("Btn_SettingsBack"), TEXT("GERİ"), RYStyle::BadFill, false), [this]() { ClosePanel(); });
	Bind(AddFooterBtn(TEXT("Btn_SettingsApply"), TEXT("UYGULA"), RYStyle::GoodFill, false), [this]() { ApplyAndSave(); });
}

UVerticalBox* UWBP_SettingsPanel::MakePage(FName Name)
{
	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Name);
	PageSwitcher->AddChild(Page);
	return Page;
}

void UWBP_SettingsPanel::AddCycleRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<UTextBlock>& OutValue, TFunction<void(int32)> OnStep)
{
	UHorizontalBox* Ctrl = FRocketYardUIBuilder::AddRow(WidgetTree, Page, RowName, Label, 330.f);

	auto MakeArrow = [&](const TCHAR* Suffix, const TCHAR* Glyph) -> UButton*
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_%sSize"), *RowName.ToString(), Suffix));
		SB->SetWidthOverride(44.f);
		UButton* B = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, *FString::Printf(TEXT("%s_%s"), *RowName.ToString(), Suffix), Glyph, 16, RYStyle::BtnFill);
		SB->AddChild(B);
		if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(SB))
		{
			S->SetVerticalAlignment(VAlign_Fill);
		}
		return B;
	};

	UButton* Prev = MakeArrow(TEXT("Prev"), TEXT("<"));
	OutValue = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), *RowName.ToString()), TEXT("-"), 16, RYStyle::Warn);
	OutValue->SetJustification(ETextJustify::Center);
	OutValue->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(OutValue))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}
	UButton* Next = MakeArrow(TEXT("Next"), TEXT(">"));

	TSharedRef<TFunction<void(int32)>> Step = MakeShared<TFunction<void(int32)>>(MoveTemp(OnStep));
	Bind(Prev, [this, Step]() { (*Step)(-1); RefreshLabels(); });
	Bind(Next, [this, Step]() { (*Step)(1); RefreshLabels(); });
}

void UWBP_SettingsPanel::AddSliderRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<USlider>& OutSlider, TObjectPtr<UTextBlock>& OutValue, float Min, float Max, float Step)
{
	UHorizontalBox* Ctrl = FRocketYardUIBuilder::AddRow(WidgetTree, Page, RowName, Label, 330.f);

	OutSlider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), *FString::Printf(TEXT("%s_Slider"), *RowName.ToString()));
	OutSlider->SetMinValue(Min);
	OutSlider->SetMaxValue(Max);
	OutSlider->SetStepSize(Step);
	OutSlider->SetSliderBarColor(RYStyle::GlassRim);
	OutSlider->SetSliderHandleColor(RYStyle::Accent);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(OutSlider))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* ValSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_ValSize"), *RowName.ToString()));
	ValSize->SetWidthOverride(72.f);
	OutValue = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), *RowName.ToString()), TEXT("-"), 16, RYStyle::Warn);
	OutValue->SetJustification(ETextJustify::Right);
	OutValue->SetAutoWrapText(false);
	ValSize->AddChild(OutValue);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(ValSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(10.f, 0.f, 0.f, 0.f));
	}
}

void UWBP_SettingsPanel::AddKeyRow(UVerticalBox* Page, FName RowName, const FString& Action, const FString& Key)
{
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(Row))
	{
		S->SetPadding(FMargin(18.f, 1.f, 12.f, 1.f)); // eight rows fit over the footer
	}
	UTextBlock* A = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Action"), *RowName.ToString()), Action, 14, RYStyle::TextMain);
	A->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(A))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	UBorder* Cap = FRocketYardUIBuilder::MakeKeyCap(WidgetTree, *FString::Printf(TEXT("%s_Cap"), *RowName.ToString()), Key);
	Cap->SetPadding(FMargin(12.f, 3.f));
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Cap))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
}

void UWBP_SettingsPanel::SetActiveTab(int32 TabIdx)
{
	ActiveTab = FMath::Clamp(TabIdx, 0, 2);
	if (PageSwitcher)
	{
		PageSwitcher->SetActiveWidgetIndex(ActiveTab);
	}
	for (int32 i = 0; i < TabButtons.Num(); ++i)
	{
		if (UButton* B = TabButtons[i])
		{
			FRocketYardUIBuilder::StyleButton(B, i == ActiveTab ? RYStyle::Accent : RYStyle::BtnFill);
		}
	}
}

void UWBP_SettingsPanel::LoadCurrentValues()
{
	if (UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		QualityLvl = FMath::Clamp(GUS->GetOverallScalabilityLevel(), 0, 3);
		const EWindowMode::Type WM = GUS->GetFullscreenMode();
		WindowModeIdx = (WM == EWindowMode::Fullscreen) ? 0 : (WM == EWindowMode::Windowed ? 2 : 1);
		const FIntPoint Res = GUS->GetScreenResolution();
		ResolutionIdx = 2;
		for (int32 i = 0; i < 5; ++i)
		{
			if (Res.X <= Resolutions[i].X) { ResolutionIdx = i; break; }
			ResolutionIdx = i;
		}
		bVSync = GUS->IsVSyncEnabled();
		const float Limit = GUS->GetFrameRateLimit();
		FrameLimitIdx = 4;
		for (int32 i = 0; i < 4; ++i)
		{
			if (FMath::IsNearlyEqual(Limit, FrameLimits[i], 1.f)) { FrameLimitIdx = i; break; }
		}
		float CurNorm = 1.f, CurVal = 100.f, MinVal = 50.f, MaxVal = 100.f;
		GUS->GetResolutionScaleInformationEx(CurNorm, CurVal, MinVal, MaxVal);
		ResScale = FMath::Clamp(CurVal / 100.f, 0.5f, 1.f);
	}
	if (GConfig)
	{
		float V = 1.f;
		if (GConfig->GetFloat(SettingsSection, TEXT("MasterVolume"), V, GGameUserSettingsIni)) { MasterVolume = FMath::Clamp(V, 0.f, 1.f); }
		float S = 1.f;
		if (GConfig->GetFloat(SettingsSection, TEXT("MouseSensitivity"), S, GGameUserSettingsIni)) { Sensitivity = FMath::Clamp(S, 0.2f, 2.5f); }
		GConfig->GetBool(SettingsSection, TEXT("InvertMouseY"), bInvertY, GGameUserSettingsIni);
		GConfig->GetBool(SettingsSection, TEXT("OpenMic"), bOpenMic, GGameUserSettingsIni);
	}
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* P = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			Sensitivity = P->GetMouseSensitivity();
			bInvertY = P->GetInvertMouseY();
			bOpenMic = P->IsOpenMicEnabled();
		}
	}

	bSyncingSliders = true;
	if (Slider_Volume)      Slider_Volume->SetValue(MasterVolume);
	if (Slider_Sensitivity) Slider_Sensitivity->SetValue(Sensitivity);
	if (Slider_ResScale)    Slider_ResScale->SetValue(ResScale);
	bSyncingSliders = false;
}

void UWBP_SettingsPanel::ResetDefaults()
{
	QualityLvl = 2;
	WindowModeIdx = 1;
	ResolutionIdx = 2;
	bVSync = true;
	FrameLimitIdx = 1;
	ResScale = 1.f;
	MasterVolume = 1.f;
	bOpenMic = false;
	Sensitivity = 1.f;
	bInvertY = false;
	bSyncingSliders = true;
	if (Slider_Volume)      Slider_Volume->SetValue(MasterVolume);
	if (Slider_Sensitivity) Slider_Sensitivity->SetValue(Sensitivity);
	if (Slider_ResScale)    Slider_ResScale->SetValue(ResScale);
	bSyncingSliders = false;
	HandleVolumeChanged(MasterVolume);
	RefreshLabels();
}

void UWBP_SettingsPanel::RefreshLabels()
{
	if (Val_Quality)    Val_Quality->SetText(FText::FromString(QualityNames[FMath::Clamp(QualityLvl, 0, 3)]));
	if (Val_WindowMode) Val_WindowMode->SetText(FText::FromString(WindowNames[FMath::Clamp(WindowModeIdx, 0, 2)]));
	if (Val_Resolution)
	{
		const FIntPoint R = Resolutions[FMath::Clamp(ResolutionIdx, 0, 4)];
		Val_Resolution->SetText(FText::FromString(FString::Printf(TEXT("%d x %d"), R.X, R.Y)));
	}
	if (Val_VSync)      Val_VSync->SetText(FText::FromString(bVSync ? TEXT("AÇIK") : TEXT("KAPALI")));
	if (Val_FrameLimit)
	{
		const float L = FrameLimits[FMath::Clamp(FrameLimitIdx, 0, 4)];
		Val_FrameLimit->SetText(FText::FromString(L <= 0.f ? FString(TEXT("SINIRSIZ")) : FString::Printf(TEXT("%d FPS"), FMath::RoundToInt(L))));
	}
	if (Val_ResScale)    Val_ResScale->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(ResScale * 100.f))));
	if (Val_Volume)      Val_Volume->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(MasterVolume * 100.f))));
	if (Val_MicMode)     Val_MicMode->SetText(FText::FromString(bOpenMic ? TEXT("AÇIK MİKROFON") : TEXT("BAS-KONUŞ [V]")));
	if (Val_Sensitivity) Val_Sensitivity->SetText(FText::FromString(FString::Printf(TEXT("%.2fx"), Sensitivity)));
	if (Val_InvertY)     Val_InvertY->SetText(FText::FromString(bInvertY ? TEXT("AÇIK") : TEXT("KAPALI")));
}

void UWBP_SettingsPanel::HandleVolumeChanged(float Value)
{
	if (bSyncingSliders)
	{
		return;
	}
	MasterVolume = FMath::Clamp(Value, 0.f, 1.f);
	if (UWorld* World = GetWorld())
	{
		if (FAudioDeviceHandle Dev = World->GetAudioDevice())
		{
			Dev->SetTransientPrimaryVolume(MasterVolume); // live preview
		}
	}
	RefreshLabels();
}

void UWBP_SettingsPanel::HandleSensitivityChanged(float Value)
{
	if (bSyncingSliders)
	{
		return;
	}
	Sensitivity = FMath::Clamp(Value, 0.2f, 2.5f);
	RefreshLabels();
}

void UWBP_SettingsPanel::HandleResScaleChanged(float Value)
{
	if (bSyncingSliders)
	{
		return;
	}
	ResScale = FMath::Clamp(Value, 0.5f, 1.f);
	RefreshLabels();
}

void UWBP_SettingsPanel::ApplyAndSave()
{
	if (UGameUserSettings* GUS = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		GUS->SetOverallScalabilityLevel(FMath::Clamp(QualityLvl, 0, 3));
		GUS->SetFullscreenMode(WindowModes[FMath::Clamp(WindowModeIdx, 0, 2)]);
		GUS->SetScreenResolution(Resolutions[FMath::Clamp(ResolutionIdx, 0, 4)]);
		GUS->SetVSyncEnabled(bVSync);
		GUS->SetFrameRateLimit(FrameLimits[FMath::Clamp(FrameLimitIdx, 0, 4)]);
		GUS->SetResolutionScaleValueEx(FMath::Clamp(ResScale * 100.f, 50.f, 100.f));
		GUS->ApplySettings(false);
		GUS->SaveSettings();
	}

	if (UWorld* World = GetWorld())
	{
		if (FAudioDeviceHandle Dev = World->GetAudioDevice())
		{
			Dev->SetTransientPrimaryVolume(MasterVolume);
		}
	}

	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* P = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			P->SetMouseSensitivity(Sensitivity);
			P->SetInvertMouseY(bInvertY);
			if (P->IsOpenMicEnabled() != bOpenMic)
			{
				P->SetOpenMicEnabled(bOpenMic);
			}
		}
	}

	if (GConfig)
	{
		GConfig->SetFloat(SettingsSection, TEXT("MasterVolume"), MasterVolume, GGameUserSettingsIni);
		GConfig->SetFloat(SettingsSection, TEXT("MouseSensitivity"), Sensitivity, GGameUserSettingsIni);
		GConfig->SetBool(SettingsSection, TEXT("InvertMouseY"), bInvertY, GGameUserSettingsIni);
		GConfig->SetBool(SettingsSection, TEXT("OpenMic"), bOpenMic, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	ClosePanel();
}
