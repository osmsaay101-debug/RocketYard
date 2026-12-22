#include "UI/WBP_SettingsPanel.h"
#include "UI/RocketYardUIBuilder.h"
#include "AudioDevice.h"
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
#include "Components/Spacer.h"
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

	const FLinearColor Col_PanelFill  = FLinearColor::FromSRGBColor(FColor(22, 27, 34, 248));
	const FLinearColor Col_PanelRim   = FLinearColor::FromSRGBColor(FColor(70, 82, 98, 255));
	const FLinearColor Col_RowFill    = FLinearColor::FromSRGBColor(FColor(34, 41, 51, 235));
	const FLinearColor Col_BtnFill    = FLinearColor::FromSRGBColor(FColor(48, 58, 72, 255));
	const FLinearColor Col_Accent     = FLinearColor::FromSRGBColor(FColor(255, 106, 26, 255));
	const FLinearColor Col_Text       = FLinearColor::FromSRGBColor(FColor(241, 245, 249, 255));
	const FLinearColor Col_TextDim    = FLinearColor::FromSRGBColor(FColor(160, 172, 188, 255));
	const FLinearColor Col_Value      = FLinearColor::FromSRGBColor(FColor(255, 196, 92, 255));
	const FLinearColor Col_Danger     = FLinearColor::FromSRGBColor(FColor(150, 52, 52, 255));
	const FLinearColor Col_Good       = FLinearColor::FromSRGBColor(FColor(52, 140, 86, 255));

	const TCHAR* QualityNames[4] = { TEXT("DUSUK"), TEXT("ORTA"), TEXT("YUKSEK"), TEXT("EPIK") };
	const TCHAR* WindowNames[3]  = { TEXT("TAM EKRAN"), TEXT("CERCEVESIZ"), TEXT("PENCERELI") };
	const FIntPoint Resolutions[5] = { FIntPoint(1280, 720), FIntPoint(1600, 900), FIntPoint(1920, 1080), FIntPoint(2560, 1440), FIntPoint(3840, 2160) };
	const float FrameLimits[5] = { 30.f, 60.f, 120.f, 144.f, 0.f };
	const EWindowMode::Type WindowModes[3] = { EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed };

	FButtonStyle MakeFlatStyle(const FLinearColor& Fill, float Radius = 8.f)
	{
		FButtonStyle St;
		const FLinearColor Hover(FMath::Min(Fill.R * 1.25f, 1.f), FMath::Min(Fill.G * 1.25f, 1.f), FMath::Min(Fill.B * 1.25f, 1.f), Fill.A);
		const FLinearColor Press(Fill.R * 0.8f, Fill.G * 0.8f, Fill.B * 0.8f, Fill.A);
		St.SetNormal(FRocketYardUIBuilder::MakeRoundedBrush(Fill, FLinearColor::Transparent, Radius, 0.f));
		St.SetHovered(FRocketYardUIBuilder::MakeRoundedBrush(Hover, FLinearColor(1.f, 1.f, 1.f, 0.18f), Radius, 1.f));
		St.SetPressed(FRocketYardUIBuilder::MakeRoundedBrush(Press, FLinearColor::Transparent, Radius, 0.f));
		St.SetNormalPadding(FMargin(12.f, 6.f));
		St.SetPressedPadding(FMargin(12.f, 7.f, 12.f, 5.f));
		return St;
	}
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

UButton* UWBP_SettingsPanel::MakeFlatButton(FName Name, const FString& Label, int32 FontSize, const FLinearColor& Fill)
{
	UButton* Btn = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), Name);
	Btn->SetStyle(MakeFlatStyle(Fill));
	Btn->SetBackgroundColor(FLinearColor::White);
	UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), *Name.ToString()), Label, FontSize, Col_Text);
	Lbl->SetJustification(ETextJustify::Center);
	Lbl->SetAutoWrapText(false);
	Lbl->SetShadowOffset(FVector2D::ZeroVector);
	if (UButtonSlot* S = Cast<UButtonSlot>(Btn->AddChild(Lbl)))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}
	return Btn;
}

void UWBP_SettingsPanel::BuildLayout()
{
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("SettingsRoot"));
	WidgetTree->RootWidget = Root;

	// Dim backdrop
	UBorder* Dim = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SettingsDim"));
	Dim->SetBrushColor(FLinearColor(0.f, 0.f, 0.f, 0.62f));
	if (UCanvasPanelSlot* S = Root->AddChildToCanvas(Dim))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
	}

	// Centered panel
	USizeBox* PanelSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("SettingsPanelSize"));
	PanelSize->SetWidthOverride(860.f);
	PanelSize->SetHeightOverride(640.f);
	if (UCanvasPanelSlot* S = Root->AddChildToCanvas(PanelSize))
	{
		S->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetAutoSize(true);
		S->SetZOrder(5);
	}

	UBorder* Panel = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SettingsPanel"));
	Panel->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(Col_PanelFill, Col_PanelRim, 16.f, 1.5f));
	Panel->SetBrushColor(FLinearColor::White);
	Panel->SetPadding(FMargin(32.f, 26.f, 32.f, 24.f));
	PanelSize->AddChild(Panel);

	UVerticalBox* Main = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("SettingsMain"));
	Panel->SetContent(Main);

	// Header: title + close
	UHorizontalBox* Header = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsHeader"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Header))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 18.f));
	}
	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SettingsTitle"), TEXT("AYARLAR"), 28, Col_Text);
	Title->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(Title))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	USizeBox* CloseSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("SettingsCloseSize"));
	CloseSize->SetWidthOverride(44.f);
	CloseSize->SetHeightOverride(44.f);
	UButton* CloseX = MakeFlatButton(TEXT("Btn_SettingsCloseX"), TEXT("X"), 18, Col_BtnFill);
	CloseSize->AddChild(CloseX);
	if (UHorizontalBoxSlot* S = Header->AddChildToHorizontalBox(CloseSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Bind(CloseX, [this]() { ClosePanel(); });

	// Tabs
	UHorizontalBox* Tabs = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsTabs"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Tabs))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 16.f));
	}
	const TCHAR* TabLabels[3] = { TEXT("GORUNTU"), TEXT("SES"), TEXT("KONTROL") };
	for (int32 i = 0; i < 3; ++i)
	{
		USizeBox* TabSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("SettingsTabSize_%d"), i));
		TabSize->SetHeightOverride(48.f);
		UButton* TabBtn = MakeFlatButton(*FString::Printf(TEXT("Btn_SettingsTab_%d"), i), TabLabels[i], 16, Col_BtnFill);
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
	AddCycleRow(PageVideo, TEXT("Row_FrameLimit"), TEXT("FPS Siniri"), Val_FrameLimit, [this](int32 D) { FrameLimitIdx = (FrameLimitIdx + D + 5) % 5; });
	AddSliderRow(PageVideo, TEXT("Row_ResScale"), TEXT("Render Olcegi"), Slider_ResScale, Val_ResScale, 0.5f, 1.f, 0.05f);
	Slider_ResScale->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleResScaleChanged);

	// --- SES ---
	UVerticalBox* PageAudio = MakePage(TEXT("Page_Audio"));
	AddSliderRow(PageAudio, TEXT("Row_Volume"), TEXT("Ana Ses"), Slider_Volume, Val_Volume, 0.f, 1.f, 0.05f);
	Slider_Volume->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleVolumeChanged);
	AddCycleRow(PageAudio, TEXT("Row_MicMode"), TEXT("Sesli Sohbet"), Val_MicMode, [this](int32) { bOpenMic = !bOpenMic; });
	UTextBlock* AudioHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_AudioHint"), TEXT("Bas-Konus modunda konusmak icin [V] tusunu basili tut. Yakinlik sesi 16m menzillidir."), 12, Col_TextDim);
	FRocketYardUIBuilder::AddToVBox(PageAudio, AudioHint, 10.f);

	// --- KONTROL ---
	UVerticalBox* PageControls = MakePage(TEXT("Page_Controls"));
	AddSliderRow(PageControls, TEXT("Row_Sensitivity"), TEXT("Fare Hassasiyeti"), Slider_Sensitivity, Val_Sensitivity, 0.2f, 2.5f, 0.05f);
	Slider_Sensitivity->OnValueChanged.AddDynamic(this, &UWBP_SettingsPanel::HandleSensitivityChanged);
	AddCycleRow(PageControls, TEXT("Row_InvertY"), TEXT("Fare Y Eksenini Ters Cevir"), Val_InvertY, [this](int32) { bInvertY = !bInvertY; });
	AddSectionTitle(PageControls, TEXT("Txt_KeysTitle"), TEXT("TUSLAR"));
	AddKeyRow(PageControls, TEXT("Key_Move"), TEXT("Hareket"), TEXT("W A S D"));
	AddKeyRow(PageControls, TEXT("Key_Interact"), TEXT("Etkilesim"), TEXT("E"));
	AddKeyRow(PageControls, TEXT("Key_Tools"), TEXT("Aletler"), TEXT("1 - 4"));
	AddKeyRow(PageControls, TEXT("Key_Inventory"), TEXT("Canta / Envanter"), TEXT("TAB"));
	AddKeyRow(PageControls, TEXT("Key_Voice"), TEXT("Bas-Konus"), TEXT("V"));
	AddKeyRow(PageControls, TEXT("Key_Pause"), TEXT("Duraklat"), TEXT("ESC"));

	// Footer
	UHorizontalBox* Footer = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("SettingsFooter"));
	if (UVerticalBoxSlot* S = Main->AddChildToVerticalBox(Footer))
	{
		S->SetPadding(FMargin(0.f, 16.f, 0.f, 0.f));
	}
	auto AddFooterBtn = [&](FName Name, const FString& Label, const FLinearColor& Fill, bool bFillSpace) -> UButton*
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), *Name.ToString()));
		SB->SetHeightOverride(50.f);
		SB->SetMinDesiredWidth(170.f);
		UButton* B = MakeFlatButton(Name, Label, 16, Fill);
		SB->AddChild(B);
		if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(SB))
		{
			S->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
			S->SetVerticalAlignment(VAlign_Center);
		}
		if (bFillSpace)
		{
			USpacer* Sp = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), *FString::Printf(TEXT("%s_Spacer"), *Name.ToString()));
			if (UHorizontalBoxSlot* S = Footer->AddChildToHorizontalBox(Sp))
			{
				S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			}
		}
		return B;
	};
	Bind(AddFooterBtn(TEXT("Btn_SettingsDefaults"), TEXT("VARSAYILAN"), Col_BtnFill, true), [this]() { ResetDefaults(); });
	Bind(AddFooterBtn(TEXT("Btn_SettingsBack"), TEXT("GERI"), Col_Danger, false), [this]() { ClosePanel(); });
	Bind(AddFooterBtn(TEXT("Btn_SettingsApply"), TEXT("UYGULA"), Col_Good, false), [this]() { ApplyAndSave(); });
}

UVerticalBox* UWBP_SettingsPanel::MakePage(FName Name)
{
	UVerticalBox* Page = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), Name);
	PageSwitcher->AddChild(Page);
	return Page;
}

UVerticalBox* UWBP_SettingsPanel::AddRowShell(UVerticalBox* Page, FName RowName, const FString& Label, UHorizontalBox*& OutControlRow)
{
	UBorder* RowBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("%s_Bg"), *RowName.ToString()));
	RowBg->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(Col_RowFill, FLinearColor::Transparent, 10.f, 0.f));
	RowBg->SetBrushColor(FLinearColor::White);
	RowBg->SetPadding(FMargin(18.f, 8.f, 12.f, 8.f));
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(RowBg))
	{
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
	}
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
	RowBg->SetContent(Row);

	UTextBlock* Lbl = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Lbl"), *RowName.ToString()), Label, 16, Col_Text);
	Lbl->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(Lbl))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* CtrlSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_CtrlSize"), *RowName.ToString()));
	CtrlSize->SetWidthOverride(330.f);
	CtrlSize->SetHeightOverride(40.f);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(CtrlSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	OutControlRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("%s_Ctrl"), *RowName.ToString()));
	CtrlSize->AddChild(OutControlRow);
	return Page;
}

void UWBP_SettingsPanel::AddCycleRow(UVerticalBox* Page, FName RowName, const FString& Label, TObjectPtr<UTextBlock>& OutValue, TFunction<void(int32)> OnStep)
{
	UHorizontalBox* Ctrl = nullptr;
	AddRowShell(Page, RowName, Label, Ctrl);

	auto MakeArrow = [&](const TCHAR* Suffix, const TCHAR* Glyph) -> UButton*
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_%sSize"), *RowName.ToString(), Suffix));
		SB->SetWidthOverride(44.f);
		UButton* B = MakeFlatButton(*FString::Printf(TEXT("%s_%s"), *RowName.ToString(), Suffix), Glyph, 16, Col_BtnFill);
		SB->AddChild(B);
		if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(SB))
		{
			S->SetVerticalAlignment(VAlign_Fill);
		}
		return B;
	};

	UButton* Prev = MakeArrow(TEXT("Prev"), TEXT("<"));
	OutValue = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), *RowName.ToString()), TEXT("-"), 16, Col_Value);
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
	UHorizontalBox* Ctrl = nullptr;
	AddRowShell(Page, RowName, Label, Ctrl);

	OutSlider = WidgetTree->ConstructWidget<USlider>(USlider::StaticClass(), *FString::Printf(TEXT("%s_Slider"), *RowName.ToString()));
	OutSlider->SetMinValue(Min);
	OutSlider->SetMaxValue(Max);
	OutSlider->SetStepSize(Step);
	OutSlider->SetSliderBarColor(FLinearColor::FromSRGBColor(FColor(70, 82, 98, 255)));
	OutSlider->SetSliderHandleColor(Col_Accent);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(OutSlider))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* ValSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_ValSize"), *RowName.ToString()));
	ValSize->SetWidthOverride(72.f);
	OutValue = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Val"), *RowName.ToString()), TEXT("-"), 16, Col_Value);
	OutValue->SetJustification(ETextJustify::Right);
	OutValue->SetAutoWrapText(false);
	ValSize->AddChild(OutValue);
	if (UHorizontalBoxSlot* S = Ctrl->AddChildToHorizontalBox(ValSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(10.f, 0.f, 0.f, 0.f));
	}
}

void UWBP_SettingsPanel::AddSectionTitle(UVerticalBox* Page, FName Name, const FString& Title)
{
	UTextBlock* T = FRocketYardUIBuilder::MakeText(WidgetTree, Name, Title, 14, Col_TextDim);
	T->SetAutoWrapText(false);
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(T))
	{
		S->SetPadding(FMargin(4.f, 10.f, 0.f, 6.f));
	}
}

void UWBP_SettingsPanel::AddKeyRow(UVerticalBox* Page, FName RowName, const FString& Action, const FString& Key)
{
	UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), RowName);
	if (UVerticalBoxSlot* S = Page->AddChildToVerticalBox(Row))
	{
		S->SetPadding(FMargin(18.f, 2.f, 12.f, 2.f));
	}
	UTextBlock* A = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Action"), *RowName.ToString()), Action, 14, Col_Text);
	A->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(A))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}
	UBorder* Cap = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), *FString::Printf(TEXT("%s_Cap"), *RowName.ToString()));
	Cap->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(Col_BtnFill, FLinearColor(1.f, 1.f, 1.f, 0.15f), 6.f, 1.f));
	Cap->SetBrushColor(FLinearColor::White);
	Cap->SetPadding(FMargin(12.f, 3.f));
	UTextBlock* K = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("%s_Key"), *RowName.ToString()), Key, 13, Col_Value);
	K->SetAutoWrapText(false);
	K->SetShadowOffset(FVector2D::ZeroVector);
	Cap->SetContent(K);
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
			B->SetStyle(MakeFlatStyle(i == ActiveTab ? Col_Accent : Col_BtnFill));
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
	if (Val_VSync)      Val_VSync->SetText(FText::FromString(bVSync ? TEXT("ACIK") : TEXT("KAPALI")));
	if (Val_FrameLimit)
	{
		const float L = FrameLimits[FMath::Clamp(FrameLimitIdx, 0, 4)];
		Val_FrameLimit->SetText(FText::FromString(L <= 0.f ? FString(TEXT("SINIRSIZ")) : FString::Printf(TEXT("%d FPS"), FMath::RoundToInt(L))));
	}
	if (Val_ResScale)    Val_ResScale->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(ResScale * 100.f))));
	if (Val_Volume)      Val_Volume->SetText(FText::FromString(FString::Printf(TEXT("%%%d"), FMath::RoundToInt(MasterVolume * 100.f))));
	if (Val_MicMode)     Val_MicMode->SetText(FText::FromString(bOpenMic ? TEXT("ACIK MIKROFON") : TEXT("BAS-KONUS [V]")));
	if (Val_Sensitivity) Val_Sensitivity->SetText(FText::FromString(FString::Printf(TEXT("%.2fx"), Sensitivity)));
	if (Val_InvertY)     Val_InvertY->SetText(FText::FromString(bInvertY ? TEXT("ACIK") : TEXT("KAPALI")));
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
