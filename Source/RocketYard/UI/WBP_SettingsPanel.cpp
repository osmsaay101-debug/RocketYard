#include "UI/WBP_SettingsPanel.h"
#include "Core/RYKeys.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/RYKit.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/ButtonSlot.h"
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
	RefreshKeys();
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
	if (!bApplied)
	{
		RYVolumes::HearSaved(GetWorld()); // what he only tried does not stay
	}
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

FReply UWBP_SettingsPanel::NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (WaitingAction != INDEX_NONE)
	{
		// before a button takes it: also Tab and Space are keys like any other here
		if (!InKeyEvent.IsRepeat())
		{
			TakeNewKey(InKeyEvent.GetKey());
		}
		return FReply::Handled();
	}
	return Super::NativeOnPreviewKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_SettingsPanel::NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	const FKey Button = InMouseEvent.GetEffectingButton();
	if (WaitingAction != INDEX_NONE && Button != EKeys::LeftMouseButton && Button != EKeys::RightMouseButton)
	{
		TakeNewKey(Button);
		return FReply::Handled();
	}
	return Super::NativeOnPreviewMouseButtonDown(InGeometry, InMouseEvent);
}

void UWBP_SettingsPanel::ShowPage(int32 TabIdx, int32 Action)
{
	SetActiveTab(TabIdx);
	WaitForKey(Action);
}

void UWBP_SettingsPanel::WaitForKey(int32 Action)
{
	WaitingAction = KeyCaps.IsValidIndex(Action) ? Action : INDEX_NONE;
	RefreshKeys();
	if (WaitingAction != INDEX_NONE)
	{
		SetKeyboardFocus();
	}
}

void UWBP_SettingsPanel::TakeNewKey(const FKey& Key)
{
	const int32 Action = WaitingAction;
	if (Action == INDEX_NONE)
	{
		return;
	}
	if (Key == EKeys::Escape)
	{
		WaitForKey(INDEX_NONE);
		return;
	}
	const int32 Other = Keys.Find(Key);
	if (!RYKeys::Give(Keys, Action, Key))
	{
		Txt_KeyHint->SetText(FText::FromString(FString::Printf(TEXT("%s kullanılamaz, başka bir tuşa bas."), *RYKeys::Label(Key))));
		Txt_KeyHint->SetColorAndOpacity(FSlateColor(RYStyle::Bad));
		return;
	}
	WaitForKey(INDEX_NONE);
	if (Other != INDEX_NONE && Other != Action)
	{
		Txt_KeyHint->SetText(FText::FromString(FString::Printf(TEXT("Yer değiştirdi: %s artık %s"), RYKeys::Actions()[Other].Words, *RYKeys::Label(Keys[Other]))));
		Txt_KeyHint->SetColorAndOpacity(FSlateColor(RYStyle::Warn));
	}
}

void UWBP_SettingsPanel::RefreshKeys()
{
	for (int32 i = 0; i < KeyCaps.Num() && i < Keys.Num(); ++i)
	{
		const bool bWaits = i == WaitingAction;
		if (UTextBlock* Txt = Cast<UTextBlock>(KeyCaps[i]->GetContent()))
		{
			Txt->SetText(FText::FromString(bWaits ? FString(TEXT("...")) : RYKeys::Label(Keys[i])));
		}
		RYKit::SetKey(KeyCaps[i], bWaits ? ERYKitKey::Lit : ERYKitKey::Plain);
	}
	if (Txt_KeyHint)
	{
		Txt_KeyHint->SetText(FText::FromString(WaitingAction != INDEX_NONE ? FString::Printf(TEXT("%s: yeni tuşa bas. Vazgeçmek için ESC"), RYKeys::Actions()[WaitingAction].Words)
			: FString(TEXT("Değiştirmek için tuşa tıkla"))));
		Txt_KeyHint->SetColorAndOpacity(FSlateColor(WaitingAction != INDEX_NONE ? RYStyle::Warn : RYStyle::TextDim));
	}
}

void UWBP_SettingsPanel::BuildLayout()
{
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SettingsRoot"));
	WidgetTree->RootWidget = Root;

	const FRYWindow Window = FRocketYardUIBuilder::AddWindow(WidgetTree, Root, TEXT("Settings"), TEXT("AYARLAR"), FVector2D(1240.f, 900.f));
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
		TabSize->SetHeightOverride(52.f);
		UButton* TabBtn = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, *FString::Printf(TEXT("Btn_SettingsTab_%d"), i), TabLabels[i], 18, RYStyle::BtnFill);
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
	AddCycleRow(PageVideo, TEXT("Row_Resolution"), TEXT("Çözünürlük"), Val_Resolution, [this](int32 D) { ResolutionIdx = (ResolutionIdx + D + 5) % 5; });
	AddCycleRow(PageVideo, TEXT("Row_VSync"), TEXT("Dikey Senkronizasyon (VSync)"), Val_VSync, [this](int32) { bVSync = !bVSync; });
	AddCycleRow(PageVideo, TEXT("Row_FrameLimit"), TEXT("FPS Sınırı"), Val_FrameLimit, [this](int32 D) { FrameLimitIdx = (FrameLimitIdx + D + 5) % 5; });
	AddSliderRow(PageVideo, TEXT("Row_ResScale"), TEXT("Render Ölçeği"), Slider_ResScale, Val_ResScale, 0.5f, 1.f, 0.05f);
	Slider_ResScale->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleResScaleChanged);

	// --- SES ---
	UVerticalBox* PageAudio = MakePage(TEXT("Page_Audio"));
	AddVolumeRow(PageAudio, ERYVolume::Master, TEXT("Row_Volume"), TEXT("Ana ses"));
	AddVolumeRow(PageAudio, ERYVolume::Ambience, TEXT("Row_Ambience"), TEXT("Etraf sesi (deniz, rüzgâr, gece)"));
	AddVolumeRow(PageAudio, ERYVolume::Effects, TEXT("Row_Effects"), TEXT("Efektler (aletler, kapılar, oyunlar)"));
	AddVolumeRow(PageAudio, ERYVolume::Steps, TEXT("Row_Steps"), TEXT("Ayak sesleri"));
	AddVolumeRow(PageAudio, ERYVolume::Music, TEXT("Row_Music"), TEXT("Müzik (radyo, kulüp)"));
	AddVolumeRow(PageAudio, ERYVolume::Voices, TEXT("Row_Voices"), TEXT("Diğer oyuncuların konuşması"));
	AddVolumeRow(PageAudio, ERYVolume::Mic, TEXT("Row_Mic"), TEXT("Senin mikrofonun"));
	AddCycleRow(PageAudio, TEXT("Row_MicMode"), TEXT("Konuşma şekli"), Val_MicMode, [this](int32) { bOpenMic = !bOpenMic; });

	// --- KONTROL ---
	UVerticalBox* PageControls = MakePage(TEXT("Page_Controls"));
	AddSliderRow(PageControls, TEXT("Row_Sensitivity"), TEXT("Fare Hassasiyeti"), Slider_Sensitivity, Val_Sensitivity, 0.2f, 2.5f, 0.05f);
	Slider_Sensitivity->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleSensitivityChanged);
	AddCycleRow(PageControls, TEXT("Row_InvertY"), TEXT("Fare Y Eksenini Ters Çevir"), Val_InvertY, [this](int32) { bInvertY = !bInvertY; });
	Txt_KeyHint = FRocketYardUIBuilder::AddSectionTitle(WidgetTree, PageControls, TEXT("Txt_KeyHint"), TEXT(" "));
	UHorizontalBox* KeyBox = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("KeyColumns"));
	PageControls->AddChildToVerticalBox(KeyBox);
	UVerticalBox* Columns[3];
	for (int32 i = 0; i < 3; ++i)
	{
		Columns[i] = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("KeyColumn_%d"), i));
		if (UHorizontalBoxSlot* S = KeyBox->AddChildToHorizontalBox(Columns[i]))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetPadding(FMargin(i == 0 ? 0.f : 7.f, 0.f, i == 2 ? 0.f : 7.f, 0.f));
		}
	}
	const TArray<RYKeys::FAction>& Actions = RYKeys::Actions();
	KeyCaps.SetNum(Actions.Num());
	KeyButtons.SetNum(Actions.Num());
	for (int32 i = 0; i < Actions.Num(); ++i)
	{
		// nine in each: the moves and the menu, the hands, the tools
		const bool bFirst = Actions[i].Group == RYKeys::EGroup::Move || Actions[i].Key == EKeys::P;
		AddKeyRow(Columns[Actions[i].Group == RYKeys::EGroup::Tools ? 2 : bFirst ? 0 : 1], i);
	}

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
	UHorizontalBox* Ctrl = FRocketYardUIBuilder::AddRow(WidgetTree, Page, RowName, Label, 430.f);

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
	UHorizontalBox* Ctrl = FRocketYardUIBuilder::AddRow(WidgetTree, Page, RowName, Label, 430.f);

	OutSlider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), *FString::Printf(TEXT("%s_Slider"), *RowName.ToString()));
	OutSlider->SetMinValue(Min);
	OutSlider->SetMaxValue(Max);
	OutSlider->SetStepSize(Step);
	FSliderStyle Look = OutSlider->GetWidgetStyle();
	Look.SetBarThickness(8.f);
	for (FSlateBrush* Thumb : { &Look.NormalThumbImage, &Look.HoveredThumbImage, &Look.DisabledThumbImage })
	{
		Thumb->ImageSize = FVector2D(16.f, 28.f);
	}
	OutSlider->SetWidgetStyle(Look);
	OutSlider->SetSliderBarColor(RYStyle::TrackFill);
	OutSlider->SetSliderHandleColor(RYStyle::Accent);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(OutSlider))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* ValSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_ValSize"), *RowName.ToString()));
	ValSize->SetWidthOverride(92.f);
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

void UWBP_SettingsPanel::AddVolumeRow(UVerticalBox* Page, ERYVolume What, FName RowName, const FString& Label)
{
	const int32 At = static_cast<int32>(What);
	TObjectPtr<USlider> Slider;
	TObjectPtr<UTextBlock> Value;
	AddSliderRow(Page, RowName, Label, Slider, Value, 0.f, RYVolumes::Loudest(What), 0.05f);
	VolumeSliders.SetNum(FMath::Max(VolumeSliders.Num(), At + 1));
	VolumeTexts.SetNum(FMath::Max(VolumeTexts.Num(), At + 1));
	VolumeSliders[At] = Slider;
	VolumeTexts[At] = Value;
	USettingsPanelClick* H = NewObject<USettingsPanelClick>(this);
	H->Slid = [this, What, At](float Volume)
	{
		if (!bSyncingSliders)
		{
			Volumes[At] = Volume;
			RYVolumes::Hear(GetWorld(), What, Volume);
			SetVolumeText(At);
		}
	};
	ClickHandlers.Add(H);
	Slider->OnValueChanged.AddDynamic(H, &USettingsPanelClick::HandleSlid);
}

void UWBP_SettingsPanel::SetVolumeText(int32 What)
{
	const int32 Share = FMath::RoundToInt(Volumes[What] * 100.f);
	VolumeTexts[What]->SetText(FText::FromString(Share == 0 ? FString(TEXT("KAPALI")) : FString::Printf(TEXT("%%%d"), Share)));
}

void UWBP_SettingsPanel::AddKeyRow(UVerticalBox* Column, int32 Action)
{
	const FString Name = FString::Printf(TEXT("Key_%s"), RYKeys::Actions()[Action].Id);
	USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *(Name + TEXT("_Size")));
	Size->SetHeightOverride(44.f);
	if (UVerticalBoxSlot* S = Column->AddChildToVerticalBox(Size))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 4.f));
	}
	UButton* Row = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), *(Name + TEXT("_Btn")));
	FRocketYardUIBuilder::StyleButton(Row, RYStyle::GlassFillHi);
	Size->AddChild(Row);
	KeyButtons[Action] = Row;
	Bind(Row, [this, Action]() { WaitForKey(WaitingAction == Action ? INDEX_NONE : Action); });

	UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *(Name + TEXT("_Line")));
	if (UButtonSlot* S = Cast<UButtonSlot>(Row->AddChild(Line)))
	{
		S->SetPadding(FMargin(6.f, 0.f, 0.f, 0.f));
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* S = Line->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeHeading(WidgetTree, *(Name + TEXT("_Words")), RYKeys::Actions()[Action].Words, 15)))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	KeyCaps[Action] = RYKit::Key(WidgetTree, *(Name + TEXT("_Cap")), RYKeys::Actions()[Action].Written, 13, true);
	if (UHorizontalBoxSlot* S = Line->AddChildToHorizontalBox(KeyCaps[Action]))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
}

void UWBP_SettingsPanel::SetActiveTab(int32 TabIdx)
{
	ActiveTab = FMath::Clamp(TabIdx, 0, 2);
	WaitForKey(INDEX_NONE);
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

	for (int32 i = 0; i < VolumeSliders.Num(); ++i)
	{
		Volumes[i] = RYVolumes::Saved(static_cast<ERYVolume>(i));
	}
	Keys = RYKeys::Current();
	SyncSliders();
}

void UWBP_SettingsPanel::SyncSliders()
{
	bSyncingSliders = true;
	for (int32 i = 0; i < VolumeSliders.Num(); ++i)
	{
		VolumeSliders[i]->SetValue(Volumes[i]);
	}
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
	bOpenMic = false;
	Sensitivity = 1.f;
	bInvertY = false;
	for (int32 i = 0; i < VolumeSliders.Num(); ++i)
	{
		Volumes[i] = 1.f;
		RYVolumes::Hear(GetWorld(), static_cast<ERYVolume>(i), 1.f);
	}
	Keys = RYKeys::Defaults();
	SyncSliders();
	RefreshLabels();
	WaitForKey(INDEX_NONE);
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
	for (int32 i = 0; i < VolumeTexts.Num(); ++i)
	{
		SetVolumeText(i);
	}
	if (Val_MicMode)     Val_MicMode->SetText(FText::FromString(bOpenMic ? TEXT("AÇIK MİKROFON") : TEXT("BAS-KONUŞ")));
	if (Val_Sensitivity) Val_Sensitivity->SetText(FText::FromString(FString::Printf(TEXT("%.2fx"), Sensitivity)));
	if (Val_InvertY)     Val_InvertY->SetText(FText::FromString(bInvertY ? TEXT("AÇIK") : TEXT("KAPALI")));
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

	for (int32 i = 0; i < VolumeSliders.Num(); ++i)
	{
		RYVolumes::Save(static_cast<ERYVolume>(i), Volumes[i]);
	}
	RYVolumes::HearSaved(GetWorld());
	bApplied = true;
	RYKeys::Save(Keys);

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
		GConfig->SetFloat(SettingsSection, TEXT("MouseSensitivity"), Sensitivity, GGameUserSettingsIni);
		GConfig->SetBool(SettingsSection, TEXT("InvertMouseY"), bInvertY, GGameUserSettingsIni);
		GConfig->SetBool(SettingsSection, TEXT("OpenMic"), bOpenMic, GGameUserSettingsIni);
		GConfig->Flush(false, GGameUserSettingsIni);
	}
	ClosePanel();
}
