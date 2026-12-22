#include "UI/WBP_MainMenuBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/CharacterPreviewStage.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_ConnectionError.h"
#include "UI/WBP_SettingsPanel.h"
#include "Blueprint/WidgetTree.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/CheckBox.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/SteamLobbySubsystem.h"
#include "Core/RY_SaveSubsystem.h"
#include "Core/RocketYardScaling.h"
#include "Escape/RocketSiteBase.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "FileMediaSource.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/GameUserSettings.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Kismet/KismetSystemLibrary.h"
#include "MediaPlayer.h"
#include "MediaTexture.h"
#include "Misc/Paths.h"
#include "Player/CH_Prisoner.h"

namespace
{
	// Yard Run — Schedule 1 Modern Mat Slate Palette (from yard_run_ui_all.json)
	const FLinearColor LobbyCol_PanelBg(0.118f, 0.161f, 0.231f, 0.94f);   // #1e293b
	const FLinearColor LobbyCol_CardBg(0.149f, 0.188f, 0.239f, 0.96f);    // #26303d
	const FLinearColor LobbyCol_BtnBg(0.200f, 0.255f, 0.333f, 1.00f);     // #334155
	const FLinearColor LobbyCol_Border(0.278f, 0.333f, 0.412f, 1.00f);    // #475569
	const FLinearColor LobbyCol_Text(0.945f, 0.961f, 0.976f, 1.00f);      // #f1f5f9
	const FLinearColor LobbyCol_MustardGold(0.945f, 0.961f, 0.976f, 1.00f);
	const FLinearColor LobbyCol_RocketTeal(0.380f, 0.720f, 0.880f, 1.00f);
	const FLinearColor LobbyCol_ScrapOrange(0.200f, 0.255f, 0.333f, 1.00f);
	const FLinearColor LobbyCol_SteelRim(0.200f, 0.255f, 0.333f, 1.00f);
	const FLinearColor LobbyCol_FadedRed(0.450f, 0.180f, 0.180f, 1.00f);
	const FLinearColor LobbyCol_CashGreen(0.200f, 0.255f, 0.333f, 1.00f);
	const FLinearColor LobbyCol_WarmCream(0.945f, 0.961f, 0.976f, 1.00f);
	const FLinearColor LobbyCol_SoftSilver(0.750f, 0.800f, 0.860f, 1.00f);
}

#if WITH_EDITOR
bool UWBP_MainMenuBase::PopulateDesignerTemplate(UObject* WidgetBlueprintObj)
{
	UWidgetTree* WT = WidgetBlueprintObj ? FindObject<UWidgetTree>(WidgetBlueprintObj, TEXT("WidgetTree")) : nullptr;
	if (!WT || WT->RootWidget)
	{
		return false;
	}

	UCanvasPanel* Canvas = WT->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("LobbyCanvas"));
	WT->RootWidget = Canvas;

	auto Place = [&](UWidget* W, float X1, float Y1, float X2, float Y2, int32 Z = 10)
	{
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(W))
		{
			S->SetAnchors(FAnchors(X1, Y1, X2, Y2));
			S->SetOffsets(FMargin(0.f));
			S->SetZOrder(Z);
		}
	};

	UBorder* Backdrop = WT->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyBackdrop"));
	Backdrop->SetBrushColor(FLinearColor(0.01f, 0.015f, 0.02f, 0.78f));
	Place(Backdrop, 0.f, 0.f, 1.f, 1.f, 0);

	UBorder* Card = WT->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyCardBg"));
	Card->SetBrushColor(LobbyCol_PanelBg);
	Place(Card, 0.20f, 0.05f, 0.80f, 0.95f, 2);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_Title"), TEXT("CO-OP LOBI  //  YARD RUN"), 20, LobbyCol_Text), 0.22f, 0.08f, 0.50f, 0.14f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_OnlineModeBadge"), TEXT("STEAM KONTROL / YAKINLIK SESI"), 11, LobbyCol_Text), 0.52f, 0.08f, 0.78f, 0.13f, 10);

	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_HostLobby"), TEXT("ODA KUR (HOST)"), LobbyCol_BtnBg), 0.22f, 0.20f, 0.46f, 0.27f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_LoadSave"), TEXT("KAYDI YÜKLE"), LobbyCol_BtnBg), 0.22f, 0.28f, 0.46f, 0.34f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_InviteFriends"), TEXT("+  ARKADAŞ DAVET ET"), LobbyCol_BtnBg), 0.22f, 0.35f, 0.46f, 0.41f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinLobby"), TEXT("*  ARKADAŞ LOBİSİNE KATIL"), LobbyCol_BtnBg), 0.22f, 0.42f, 0.46f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinPublicLobby"), TEXT("AÇIK LOBİYE KATIL"), LobbyCol_BtnBg), 0.22f, 0.49f, 0.46f, 0.55f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_LeaveLobby"), TEXT("LOBİDEN AYRIL"), LobbyCol_BtnBg), 0.22f, 0.56f, 0.46f, 0.62f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_PreviewCharacter"), TEXT("KARAKTERİ GÖR"), LobbyCol_BtnBg), 0.22f, 0.63f, 0.46f, 0.69f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_CloseLobby"), TEXT("X  KAPAT [ESC]"), LobbyCol_FadedRed), 0.22f, 0.81f, 0.46f, 0.89f, 12);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PlayersHdr"), FString::Printf(TEXT("ODADAKI MAHKUMLAR (0 / %d)"), URocketYardScalingLibrary::MaxPlayers), 13, LobbyCol_Text), 0.49f, 0.20f, 0.78f, 0.25f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PlayerList"), TEXT("Oyuncular: -"), 12, LobbyCol_Text), 0.49f, 0.26f, 0.78f, 0.39f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_VoiceModeStatus"), TEXT("Mod: BAS-KONUS [V] (16m)"), 11, LobbyCol_RocketTeal), 0.49f, 0.43f, 0.68f, 0.51f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_ToggleVoiceMode"), TEXT("DEGISTIR"), LobbyCol_BtnBg), 0.69f, 0.43f, 0.78f, 0.51f, 12);

	UEditableTextBox* IpBox = WT->ConstructWidget<UEditableTextBox>(UEditableTextBox::StaticClass(), TEXT("Edit_DirectIP"));
	IpBox->SetHintText(FText::FromString(TEXT("127.0.0.1")));
	Place(IpBox, 0.49f, 0.55f, 0.68f, 0.62f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinByIP"), TEXT("IP BAGLAN"), LobbyCol_BtnBg), 0.69f, 0.55f, 0.78f, 0.62f, 12);

	Place(FRocketYardUIBuilder::MakeCheckBox(WT, TEXT("Chk_LANMode"), false), 0.49f, 0.64f, 0.52f, 0.69f, 12);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_LANLabel"), TEXT("LAN Modu (Yerel Test)"), 11, LobbyCol_SoftSilver), 0.52f, 0.64f, 0.78f, 0.69f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SaveSummary"), TEXT("Kayıtlı oyun yok."), 11, LobbyCol_SoftSilver), 0.49f, 0.70f, 0.78f, 0.75f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_LobbyStatus"), TEXT("Hazir."), 11, LobbyCol_Text), 0.49f, 0.76f, 0.78f, 0.89f, 10);

	UBorder* PrevBorder = WT->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_CharacterPreview"));
	PrevBorder->SetBrushColor(FLinearColor(0.05f, 0.07f, 0.10f, 0.95f));
	PrevBorder->SetVisibility(ESlateVisibility::Collapsed);
	Place(PrevBorder, 0.30f, 0.10f, 0.70f, 0.90f, 50);

	UVerticalBox* PrevVBox = WT->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PreviewVBox"));
	PrevBorder->AddChild(PrevVBox);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PreviewAnimName"), TEXT("MAHKUM ONIZLEME [IDLE]"), 15, LobbyCol_Text), 6.f);
	UImage* PrevImg = WT->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_CharacterPreview"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevImg, 8.f, HAlign_Center);
	UHorizontalBox* PrevRow = WT->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PreviewBtnRow"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevRow, 4.f, HAlign_Center);
	PrevRow->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_CyclePreviewAnim"), TEXT("ANIMASYON DEGISTIR"), LobbyCol_BtnBg));
	PrevRow->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_ClosePreview"), TEXT("KAPAT"), LobbyCol_FadedRed));

	WidgetBlueprintObj->MarkPackageDirty();
	return true;
}
#endif

TSharedRef<SWidget> UWBP_MainMenuBase::RebuildWidget()
{
	if (WidgetTree && (!WidgetTree->RootWidget || !WidgetTree->FindWidget(TEXT("Btn_JoinPublicLobby")) || !WidgetTree->FindWidget(TEXT("Btn_LoadSave")) || !WidgetTree->FindWidget(TEXT("Btn_MenuLobby")) || WidgetTree->FindWidget(TEXT("Btn_MenuHome"))))
	{
		WidgetTree->RootWidget = nullptr;
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MainMenuBase::BuildDefaultLayout()
{
	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("LobbyCanvas"));
	WidgetTree->RootWidget = Canvas;

	// =========================================================================
	// 1. FULL-SCREEN LOOPING VIDEO BACKGROUND (fallback frame shown immediately)
	// =========================================================================
	Img_MainMenuBg = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_MainMenuBg"));
	if (UTexture2D* FallbackBg = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/MainMenu/T_MainMenu_BgFallback.T_MainMenu_BgFallback")))
	{
		FSlateBrush BgBrush;
		BgBrush.SetResourceObject(FallbackBg);
		BgBrush.ImageSize = FVector2D(1920.f, 1080.f);
		BgBrush.DrawAs = ESlateBrushDrawType::Image;
		Img_MainMenuBg->SetBrush(BgBrush);
	}
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img_MainMenuBg))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
		S->SetZOrder(0);
	}

	// =========================================================================
	// 2. TOP-LEFT: YARD RUN LOGO (exact mockup placement: 62, 46, 580x171)
	// =========================================================================
	Img_MainMenuLogo = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_MainMenuLogo"));
	if (UTexture2D* LogoTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/MainMenu/T_YardRun_Logo.T_YardRun_Logo")))
	{
		FSlateBrush LogoBrush;
		LogoBrush.SetResourceObject(LogoTex);
		LogoBrush.ImageSize = FVector2D(580.f, 171.f);
		LogoBrush.DrawAs = ESlateBrushDrawType::Image;
		Img_MainMenuLogo->SetBrush(LogoBrush);
	}
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Img_MainMenuLogo))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 0.f, 0.f));
		S->SetPosition(FVector2D(62.f, 46.f));
		S->SetSize(FVector2D(580.f, 171.f));
		S->SetZOrder(10);
	}

	// =========================================================================
	// 3. LEFT VERTICAL STACK: 5 TRANSLUCENT ROUNDED BUTTONS (over open water)
	// =========================================================================
	UVerticalBox* LandingStack = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("MenuLandingStack"));
	CachedLandingStack = LandingStack;
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(LandingStack))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 0.f, 0.f));
		S->SetPosition(FVector2D(106.f, 466.f));
		S->SetSize(FVector2D(268.f, 480.f));
		S->SetZOrder(12);
	}

	auto MakeLandingBtn = [&](FName BtnName, const FString& Label) -> UButton*
	{
		UButton* B = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, Label, LobbyCol_BtnBg);
		if (UTexture2D* MedTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/CustomButtons/T_Btn_Medium.T_Btn_Medium")))
		{
			FButtonStyle St = B->GetStyle();
			auto MakeB = [&](const FLinearColor& Tint)
			{
				FSlateBrush Br;
				Br.SetResourceObject(MedTex);
				Br.DrawAs = ESlateBrushDrawType::Box;
				Br.Margin = FMargin(0.14f, 0.25f);
				Br.ImageSize = FVector2D(264.f, 82.f);
				Br.TintColor = FSlateColor(Tint);
				return Br;
			};
			St.SetNormal(MakeB(FLinearColor(0.32f, 0.34f, 0.31f, 0.86f)));
			St.SetHovered(MakeB(FLinearColor(0.45f, 0.48f, 0.44f, 0.94f)));
			St.SetPressed(MakeB(FLinearColor(0.22f, 0.24f, 0.22f, 0.92f)));
			B->SetStyle(St);
		}
		if (UTextBlock* Lbl = Cast<UTextBlock>(B->GetChildAt(0)))
		{
			FSlateFontInfo FI = Lbl->GetFont();
			FI.Size = 22;
			Lbl->SetFont(FI);
			Lbl->SetColorAndOpacity(FSlateColor(FLinearColor::White));
			Lbl->SetAutoWrapText(false);
		}
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), *BtnName.ToString()));
		SB->SetWidthOverride(268.f);
		SB->SetHeightOverride(82.f);
		SB->AddChild(B);
		if (UVerticalBoxSlot* VS = LandingStack->AddChildToVerticalBox(SB))
		{
			VS->SetPadding(FMargin(0.f, 0.f, 0.f, 12.f));
		}
		return B;
	};

	Btn_MenuContinue = MakeLandingBtn(TEXT("Btn_MenuContinue"), TEXT("Devam Et"));
	Btn_MenuLobby    = MakeLandingBtn(TEXT("Btn_MenuLobby"),    TEXT("Lobi"));
	Btn_MenuSettings = MakeLandingBtn(TEXT("Btn_MenuSettings"), TEXT("Ayarlar"));
	Btn_MenuQuit     = MakeLandingBtn(TEXT("Btn_MenuQuit"),     TEXT("\u00C7\u0131k\u0131\u015F Yap"));

	// =========================================================================
	// 4. CO-OP LOBBY MODAL (starts collapsed; opened via "Lobi" button)
	// =========================================================================
	UBorder* Backdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyBackdrop"));
	Backdrop->SetBrushColor(FLinearColor(0.01f, 0.015f, 0.02f, 0.72f));
	Backdrop->SetVisibility(ESlateVisibility::Collapsed);
	CachedLobbyBackdrop = Backdrop;
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Backdrop))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
		S->SetZOrder(25);
	}

	UOverlay* CardOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("LobbyCardOv"));
	CardOv->SetVisibility(ESlateVisibility::Collapsed);
	CachedLobbyOverlay = CardOv;
	if (UCanvasPanelSlot* CardSlot = Canvas->AddChildToCanvas(CardOv))
	{
		CardSlot->SetAnchors(FAnchors(0.20f, 0.05f, 0.80f, 0.95f));
		CardSlot->SetOffsets(FMargin(0.f));
		CardSlot->SetZOrder(30);
	}

	UBorder* CardBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyCardBorder"));
	CardBorder->SetBrushColor(FLinearColor::Transparent);
	CardBorder->SetVisibility(ESlateVisibility::Collapsed);
	CardBorder->SetPadding(FMargin(1.5f));
	if (UOverlaySlot* S = CardOv->AddChildToOverlay(CardBorder))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	UBorder* CardBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyCardBg"));
	CardBg->SetBrushColor(FLinearColor::Transparent);
	CardBg->SetVisibility(ESlateVisibility::Collapsed);
	CardBorder->AddChild(CardBg);

	UVerticalBox* MasterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyMasterVBox"));
	if (UOverlaySlot* S = CardOv->AddChildToOverlay(MasterVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(24.f, 20.f, 24.f, 22.f));
	}

	// --- HEADER BAR ---
	UHorizontalBox* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("LobbyHeaderRow"));
	if (UVerticalBoxSlot* HS = MasterVBox->AddChildToVerticalBox(HeaderRow))
	{
		HS->SetPadding(FMargin(4.f, 0.f, 4.f, 20.f));
	}

	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("CO-OP LOBI  //  YARD RUN"), 20, LobbyCol_Text);
	Title->SetJustification(ETextJustify::Center);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(Title))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	UBorder* BadgeBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("OnlineBadgeBox"));
	BadgeBox->SetBrushColor(LobbyCol_CardBg);
	BadgeBox->SetPadding(FMargin(12.f, 6.f));
	BadgeBox->SetVisibility(ESlateVisibility::Collapsed);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(BadgeBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_OnlineModeBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_OnlineModeBadge"), TEXT("STEAM KONTROL / YAKINLIK SESI"), 11, LobbyCol_Text);
	Txt_OnlineModeBadge->SetVisibility(ESlateVisibility::Collapsed);
	BadgeBox->AddChild(Txt_OnlineModeBadge);

	// --- 2-COLUMN BODY ---
	UHorizontalBox* BodyRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("LobbyBodyRow"));
	if (UVerticalBoxSlot* BS = MasterVBox->AddChildToVerticalBox(BodyRow))
	{
		BS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// LEFT ACTIONS RAIL (212px)
	USizeBox* RailSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("LobbyRailSize"));
	RailSize->SetWidthOverride(212.f);
	if (UHorizontalBoxSlot* S = BodyRow->AddChildToHorizontalBox(RailSize))
	{
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(0.f, 4.f, 22.f, 4.f));
	}

	UVerticalBox* LeftCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyLeftCol"));
	RailSize->AddChild(LeftCol);

	Btn_HostLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_HostLobby"), TEXT("ODA KUR (HOST)"), LobbyCol_BtnBg);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_HostLobby, 5.f);

	Btn_LoadSave = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_LoadSave"), TEXT("KAYDI YÜKLE"), LobbyCol_BtnBg);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_LoadSave, 5.f);

	Btn_InviteFriends = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_InviteFriends"), TEXT("+  ARKADAŞ DAVET ET"), LobbyCol_BtnBg);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_InviteFriends, 5.f);

	Btn_JoinLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_JoinLobby"), TEXT("*  ARKADAŞ LOBİSİNE KATIL"), LobbyCol_BtnBg);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_JoinLobby, 5.f);

	Btn_JoinPublicLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_JoinPublicLobby"), TEXT("AÇIK LOBİYE KATIL"), LobbyCol_BtnBg);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_JoinPublicLobby, 5.f);

	Btn_LeaveLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_LeaveLobby"), TEXT("LOBİDEN AYRIL"), LobbyCol_BtnBg);
	Btn_LeaveLobby->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_LeaveLobby, 5.f);

	Btn_PreviewCharacter = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PreviewCharacter"), TEXT("KARAKTERİ GÖR"), LobbyCol_BtnBg);
	Btn_PreviewCharacter->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_PreviewCharacter, 5.f);

	USpacer* RailSpacer = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("LobbyRailSpacer"));
	if (UVerticalBoxSlot* SS = LeftCol->AddChildToVerticalBox(RailSpacer))
	{
		SS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// Move close button to bottom-right corner per UI editor layout
	Btn_CloseLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_CloseLobby"), TEXT("X  KAPAT [ESC]"), LobbyCol_FadedRed);
	if (UCanvasPanelSlot* CloseSlot = Canvas->AddChildToCanvas(Btn_CloseLobby))
	{
		CloseSlot->SetAnchors(FAnchors(0.f, 0.f, 0.f, 0.f));
		CloseSlot->SetPosition(FVector2D(1309.f, 914.f));
		CloseSlot->SetSize(FVector2D(212.f, 82.f));
		CloseSlot->SetZOrder(35);
	}
	Btn_CloseLobby->SetVisibility(ESlateVisibility::Collapsed);

	// RIGHT INFO & VOICE PANEL
	UVerticalBox* RightCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyRightCol"));
	if (UHorizontalBoxSlot* S = BodyRow->AddChildToHorizontalBox(RightCol))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(6.f, 4.f, 4.f, 4.f));
	}

	Txt_PlayersHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PlayersHdr"), FString::Printf(TEXT("ODADAKI MAHKUMLAR (0 / %d)"), URocketYardScalingLibrary::MaxPlayers), 13, LobbyCol_MustardGold);
	FRocketYardUIBuilder::AddToVBox(RightCol, Txt_PlayersHdr, 4.f);

	UBorder* PlayersCard = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("PlayersCard"));
	PlayersCard->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.90f));
	PlayersCard->SetPadding(FMargin(12.f, 8.f));
	FRocketYardUIBuilder::AddToVBox(RightCol, PlayersCard, 8.f);

	Txt_PlayerList = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PlayerList"), TEXT("Oyuncular: -"), 13, LobbyCol_WarmCream);
	PlayersCard->AddChild(Txt_PlayerList);

	// Proximity Voice Controls
	UTextBlock* VoiceHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_VoiceHdr"), TEXT("3D YAKINLIK SESLI SOHBETI (PROXIMITY VOICE)"), 13, LobbyCol_MustardGold);
	FRocketYardUIBuilder::AddToVBox(RightCol, VoiceHdr, 4.f);

	UBorder* VoiceCard = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("VoiceCard"));
	VoiceCard->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.90f));
	VoiceCard->SetPadding(FMargin(10.f, 8.f));
	FRocketYardUIBuilder::AddToVBox(RightCol, VoiceCard, 8.f);

	UHorizontalBox* VoiceRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("VoiceRow"));
	VoiceCard->AddChild(VoiceRow);

	Txt_VoiceModeStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_VoiceModeStatus"), TEXT("Mod: BAS-KONUS"), 12, LobbyCol_RocketTeal);
	if (UHorizontalBoxSlot* S = VoiceRow->AddChildToHorizontalBox(Txt_VoiceModeStatus))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	Btn_ToggleVoiceMode = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ToggleVoiceMode"), TEXT("DEGISTIR"), LobbyCol_SteelRim);
	if (UHorizontalBoxSlot* S = VoiceRow->AddChildToHorizontalBox(Btn_ToggleVoiceMode))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Direct IP & LAN Mode Row
	UTextBlock* ConnHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ConnHdr"), TEXT("YEREL AG / DIREKT IP BAGLANTISI"), 13, LobbyCol_MustardGold);
	FRocketYardUIBuilder::AddToVBox(RightCol, ConnHdr, 4.f);

	UHorizontalBox* IpRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("IpRow"));
	FRocketYardUIBuilder::AddToVBox(RightCol, IpRow, 6.f);

	Edit_DirectIP = WidgetTree->ConstructWidget<UEditableTextBox>(UEditableTextBox::StaticClass(), TEXT("Edit_DirectIP"));
	Edit_DirectIP->SetHintText(FText::FromString(TEXT("127.0.0.1 veya Host IP")));
	if (UHorizontalBoxSlot* S = IpRow->AddChildToHorizontalBox(Edit_DirectIP))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
		S->SetVerticalAlignment(VAlign_Center);
	}

	Btn_JoinByIP = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_JoinByIP"), TEXT("IP BAGLAN"), LobbyCol_SteelRim);
	IpRow->AddChildToHorizontalBox(Btn_JoinByIP);

	UHorizontalBox* LanRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Row_LAN"));
	Chk_LANMode = FRocketYardUIBuilder::MakeCheckBox(WidgetTree, TEXT("Chk_LANMode"), false);
	UTextBlock* LanLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LANLabel"), TEXT("LAN Modu (Steam olmadan yerel test)"), 12, LobbyCol_SoftSilver);
	if (UHorizontalBoxSlot* S1 = LanRow->AddChildToHorizontalBox(Chk_LANMode))
	{
		S1->SetPadding(FMargin(0.f, 0.f, 8.f, 0.f));
		S1->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* S2 = LanRow->AddChildToHorizontalBox(LanLabel))
	{
		S2->SetVerticalAlignment(VAlign_Center);
	}
	FRocketYardUIBuilder::AddToVBox(RightCol, LanRow, 6.f, HAlign_Left);

	// Save Slot Summary Card
	UBorder* SaveBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("SaveSummaryBox"));
	SaveBox->SetBrushColor(FLinearColor(0.08f, 0.10f, 0.13f, 0.90f));
	SaveBox->SetPadding(FMargin(10.f, 6.f));
	FRocketYardUIBuilder::AddToVBox(RightCol, SaveBox, 4.f);

	Txt_SaveSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SaveSummary"), TEXT("Kayıtlı oyun yok."), 12, LobbyCol_SoftSilver);
	SaveBox->AddChild(Txt_SaveSummary);

	// Status Footer
	UBorder* StatusBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyStatusBox"));
	StatusBox->SetBrushColor(FLinearColor(0.06f, 0.08f, 0.10f, 0.95f));
	StatusBox->SetPadding(FMargin(10.f, 6.f));
	FRocketYardUIBuilder::AddToVBox(RightCol, StatusBox, 2.f);

	Txt_LobbyStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LobbyStatus"), TEXT("Hazir. Steam uzerinden Oda Kur veya Arkadas Davet Et."), 12, LobbyCol_WarmCream);
	StatusBox->AddChild(Txt_LobbyStatus);

	// --- CHARACTER PREVIEW OVERLAY (Hidden by default) ---
	Border_CharacterPreview = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_CharacterPreview"));
	Border_CharacterPreview->SetBrushColor(FLinearColor(0.02f, 0.03f, 0.04f, 0.94f));
	Border_CharacterPreview->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PS = Canvas->AddChildToCanvas(Border_CharacterPreview))
	{
		PS->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		PS->SetAlignment(FVector2D(0.5f, 0.5f));
		PS->SetSize(FVector2D(460.f, 560.f));
	}

	UVerticalBox* PrevVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PreviewVBox"));
	Border_CharacterPreview->AddChild(PrevVBox);

	Txt_PreviewAnimName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PreviewAnimName"), TEXT("MAHKUM ONIZLEME [IDLE]"), 15, LobbyCol_MustardGold);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, Txt_PreviewAnimName, 6.f, HAlign_Center);

	USizeBox* ImgSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PreviewImgSize"));
	ImgSize->SetWidthOverride(410.f);
	ImgSize->SetHeightOverride(450.f);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, ImgSize, 8.f, HAlign_Center);

	Img_CharacterPreview = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_CharacterPreview"));
	ImgSize->AddChild(Img_CharacterPreview);

	UHorizontalBox* PrevBtnRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PreviewBtnRow"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevBtnRow, 4.f, HAlign_Center);

	Btn_CyclePreviewAnim = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_CyclePreviewAnim"), TEXT("ANIMASYON DEGISTIR"), LobbyCol_RocketTeal);
	if (UHorizontalBoxSlot* S = PrevBtnRow->AddChildToHorizontalBox(Btn_CyclePreviewAnim))
	{
		S->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
	}

	Btn_ClosePreview = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ClosePreview"), TEXT("KAPAT"), LobbyCol_FadedRed);
	PrevBtnRow->AddChildToHorizontalBox(Btn_ClosePreview);
}

void UWBP_MainMenuBase::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);

	if (Btn_HostLobby)       Btn_HostLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleHostClicked);
	if (Btn_LoadSave)        Btn_LoadSave->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleLoadSaveClicked);
	if (Btn_InviteFriends)   Btn_InviteFriends->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleInviteFriendsClicked);
	if (Btn_JoinLobby)       Btn_JoinLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	if (Btn_JoinPublicLobby) Btn_JoinPublicLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinPublicClicked);
	if (Btn_JoinByIP)        Btn_JoinByIP->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinByIPClicked);
	if (Btn_LeaveLobby)      Btn_LeaveLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	if (Btn_ToggleVoiceMode) Btn_ToggleVoiceMode->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleToggleVoiceModeClicked);
	if (Btn_CloseLobby)      Btn_CloseLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

	if (Btn_MenuContinue) Btn_MenuContinue->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuContinueClicked);
	if (Btn_MenuLobby)    Btn_MenuLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuLobbyClicked);
	if (Btn_MenuSettings) Btn_MenuSettings->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuSettingsClicked);
	if (Btn_MenuQuit)     Btn_MenuQuit->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuQuitClicked);

	if (WidgetTree)
	{
		if (!CachedLobbyOverlay)        CachedLobbyOverlay        = Cast<UOverlay>(WidgetTree->FindWidget(TEXT("LobbyCardOv")));
		if (!CachedLobbyBackdrop)       CachedLobbyBackdrop       = Cast<UBorder>(WidgetTree->FindWidget(TEXT("LobbyBackdrop")));
		if (!CachedLandingStack)        CachedLandingStack        = Cast<UVerticalBox>(WidgetTree->FindWidget(TEXT("MenuLandingStack")));
	}
	if (!bLobbyOnlyMode)
	{
		StartMenuBackgroundVideo();
	}

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OnLobbyCreateComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyCreateComplete);
		LobbySub->OnLobbyJoinComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyJoinComplete);
		LobbySub->OnLobbyStatusMessage.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyStatusMessage);
		LobbySub->OnDisconnectError.AddDynamic(this, &UWBP_MainMenuBase::HandleDisconnectError);

		if (Chk_LANMode)
		{
			Chk_LANMode->SetIsChecked(!LobbySub->IsSteamSubsystemActive());
		}
		if (Txt_OnlineModeBadge)
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(LobbySub->GetOnlineStatusLabel()));
		}
	}

	RefreshLobbyStateUI(true);
	RefreshLobbyPlayerList();
	RefreshVoiceModeLabel();

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		if (LobbySub->HasPendingDisconnectError())
		{
			const FText Reason = LobbySub->GetPendingDisconnectReason();
			SetStatusText(Reason);
			ShowConnectionErrorModal(Reason, LobbySub->GetPendingDisconnectDetail());
		}
	}
}

void UWBP_MainMenuBase::NativeDestruct()
{
	if (Btn_HostLobby)       Btn_HostLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleHostClicked);
	if (Btn_LoadSave)        Btn_LoadSave->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLoadSaveClicked);
	if (Btn_InviteFriends)   Btn_InviteFriends->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleInviteFriendsClicked);
	if (Btn_JoinLobby)       Btn_JoinLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	if (Btn_JoinPublicLobby) Btn_JoinPublicLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinPublicClicked);
	if (Btn_JoinByIP)        Btn_JoinByIP->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinByIPClicked);
	if (Btn_LeaveLobby)      Btn_LeaveLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	if (Btn_ToggleVoiceMode) Btn_ToggleVoiceMode->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleToggleVoiceModeClicked);
	if (Btn_CloseLobby)      Btn_CloseLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

	if (Btn_MenuContinue) Btn_MenuContinue->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuContinueClicked);
	if (Btn_MenuLobby)    Btn_MenuLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuLobbyClicked);
	if (Btn_MenuSettings) Btn_MenuSettings->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuSettingsClicked);
	if (Btn_MenuQuit)     Btn_MenuQuit->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuQuitClicked);

	if (MenuMediaPlayer)
	{
		MenuMediaPlayer->OnMediaOpened.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuVideoOpened);
		MenuMediaPlayer->Close();
		MenuMediaPlayer = nullptr;
	}

	if (ActiveConnectionErrorModal)
	{
		ActiveConnectionErrorModal->RemoveFromParent();
		ActiveConnectionErrorModal = nullptr;
	}

	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.RemoveDynamic(this, &UWBP_MainMenuBase::HandleSettingsPanelClosed);
		ActiveSettingsPanel->RemoveFromParent();
		ActiveSettingsPanel = nullptr;
	}

	if (PreviewStage)
	{
		PreviewStage->Destroy();
		PreviewStage = nullptr;
	}

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OnLobbyCreateComplete.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLobbyCreateComplete);
		LobbySub->OnLobbyJoinComplete.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLobbyJoinComplete);
		LobbySub->OnLobbyStatusMessage.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLobbyStatusMessage);
		LobbySub->OnDisconnectError.RemoveDynamic(this, &UWBP_MainMenuBase::HandleDisconnectError);
	}

	Super::NativeDestruct();
}

void UWBP_MainMenuBase::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);

	PlayerListRefreshTimer += InDeltaTime;
	if (PlayerListRefreshTimer >= 0.75f)
	{
		PlayerListRefreshTimer = 0.f;
		RefreshLobbyStateUI(false);
		RefreshLobbyPlayerList();
	}
}

FReply UWBP_MainMenuBase::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		HandleCloseLobbyClicked();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

void UWBP_MainMenuBase::RefreshLobbyStateUI(bool bOverwriteStatusText)
{
	UWorld* World = GetWorld();
	const ENetMode NetMode = World ? World->GetNetMode() : NM_Standalone;
	USteamLobbySubsystem* LobbySub = GetLobbySubsystem();

	const bool bSteamActive = LobbySub && LobbySub->IsSteamSubsystemActive();
	const bool bHasSession = LobbySub && LobbySub->IsInActiveLobby();
	const bool bIsHost = (NetMode == NM_ListenServer) || (bHasSession && NetMode != NM_Client);
	const bool bIsClient = (NetMode == NM_Client);

	const FString NetTag = bSteamActive ? TEXT("STEAM (AppID 480)") : TEXT("YEREL LAN");

	if (Txt_OnlineModeBadge)
	{
		if (bIsHost)
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(FString::Printf(TEXT("● ODA ACIK (HOST)  •  %s"), *NetTag)));
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(LobbyCol_CashGreen));
		}
		else if (bIsClient)
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(FString::Printf(TEXT("● ODAYA BAGLI (OYUNCU)  •  %s"), *NetTag)));
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(LobbyCol_RocketTeal));
		}
		else
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(FString::Printf(TEXT("○ ODA KAPALI  •  %s"), *NetTag)));
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(LobbyCol_MustardGold));
		}
	}

	// Enable/disable buttons dynamically so player always sees exact allowed actions
	if (Btn_HostLobby)       Btn_HostLobby->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_JoinLobby)       Btn_JoinLobby->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_JoinPublicLobby) Btn_JoinPublicLobby->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_JoinByIP)        Btn_JoinByIP->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_InviteFriends) Btn_InviteFriends->SetIsEnabled(bIsHost && bHasSession);
	if (Btn_LeaveLobby)    Btn_LeaveLobby->SetIsEnabled(bIsHost || bIsClient || bHasSession);
	RefreshSaveUI(bIsHost, bIsClient);

	if (bOverwriteStatusText && Txt_LobbyStatus)
	{
		if (bIsHost)
		{
			if (bHasSession)
			{
				Txt_LobbyStatus->SetText(FText::FromString(TEXT("ODA KURULDU VE ACIK!  'Arkadas Davet Et' ile Steam'den arkadaslarini cagirabilirsin.")));
				Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(LobbyCol_CashGreen));
			}
			else
			{
				Txt_LobbyStatus->SetText(FText::FromString(TEXT("ODA KURULUYOR...  Steam lobisi hazirlaniyor (1-2 saniye).")));
				Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(LobbyCol_MustardGold));
			}
		}
		else if (bIsClient)
		{
			Txt_LobbyStatus->SetText(FText::FromString(TEXT("ODAYA BAGLANDIN!  Sunucudasin, [ESC] ile oyuna donebilirsin.")));
			Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(LobbyCol_RocketTeal));
		}
		else
		{
			Txt_LobbyStatus->SetText(FText::FromString(TEXT("Oda su an KAPALI. 'Oda Kur' ile yeni oda ac veya 'Odaya Katil' ile baglan.")));
			Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(LobbyCol_WarmCream));
		}
	}
}

void UWBP_MainMenuBase::RefreshLobbyPlayerList()
{
	if (!Txt_PlayerList)
	{
		return;
	}

	UWorld* World = GetWorld();
	const ENetMode NetMode = World ? World->GetNetMode() : NM_Standalone;
	AGameStateBase* GameState = World ? World->GetGameState() : nullptr;

	if (!GameState || (NetMode == NM_Standalone && !(GetLobbySubsystem() && GetLobbySubsystem()->IsInActiveLobby())))
	{
		if (Txt_PlayersHdr)
		{
			Txt_PlayersHdr->SetText(FText::FromString(FString::Printf(TEXT("ODADAKI MAHKUMLAR  (ODA KAPALI)"))));
		}
		Txt_PlayerList->SetText(FText::FromString(TEXT("• Oda acik degil — 'Oda Kur' veya 'Odaya Katil' secin.")));
		return;
	}

	TArray<FString> Names;
	const int32 PlayerCount = GameState->PlayerArray.Num();
	for (int32 i = 0; i < PlayerCount; ++i)
	{
		if (APlayerState* PS = GameState->PlayerArray[i])
		{
			const bool bRowIsHost = (i == 0);
			const TCHAR* RoleTag = bRowIsHost ? TEXT("[HOST]") : TEXT("[OYUNCU]");
			Names.Add(FString::Printf(TEXT("• %s   %s"), *PS->GetPlayerName(), RoleTag));
		}
	}

	if (Txt_PlayersHdr)
	{
		Txt_PlayersHdr->SetText(FText::FromString(FString::Printf(TEXT("ODADAKI MAHKUMLAR  (%d / %d)"), PlayerCount, FMath::Clamp(DefaultMaxPlayers, 1, URocketYardScalingLibrary::MaxPlayers))));
	}

	const FString Combined = Names.Num() > 0 ? FString::Join(Names, TEXT("\n")) : TEXT("Henuz oyuncu yok");
	Txt_PlayerList->SetText(FText::FromString(Combined));
}

void UWBP_MainMenuBase::RefreshVoiceModeLabel()
{
	if (!Txt_VoiceModeStatus)
	{
		return;
	}
	bool bOpenMic = false;
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			bOpenMic = Prisoner->IsOpenMicEnabled();
		}
	}
	Txt_VoiceModeStatus->SetText(FText::FromString(bOpenMic
		? TEXT("Mod: ACIK MIKROFON")
		: TEXT("Mod: BAS-KONUS")));
	Txt_VoiceModeStatus->SetColorAndOpacity(FSlateColor(bOpenMic ? LobbyCol_CashGreen : LobbyCol_RocketTeal));
}

void UWBP_MainMenuBase::RefreshSaveUI(bool bIsHost, bool bIsClient)
{
	URY_SaveSubsystem* SaveSub = GetSaveSubsystem();
	const bool bHasSave = SaveSub && SaveSub->HasSave();
	if (Btn_LoadSave)
	{
		Btn_LoadSave->SetIsEnabled(bHasSave && !bIsHost && !bIsClient);
	}
	if (Txt_SaveSummary)
	{
		const FRYSaveSummary Summary = SaveSub ? SaveSub->GetSaveSummary() : FRYSaveSummary();
		if (Summary.bValid)
		{
			FString Text = FString::Printf(TEXT("Kayıt: Gün %d  •  Kasa: $%d  •  Roket: %d/%d"),
				Summary.Day, Summary.SharedVaultCoins, Summary.RocketPartsBuilt, ARocketSiteBase::PartCount);
			if (!Summary.SavedAtText.IsEmpty())
			{
				Text += FString::Printf(TEXT("  •  %s"), *Summary.SavedAtText);
			}
			Txt_SaveSummary->SetText(FText::FromString(Text));
			Txt_SaveSummary->SetColorAndOpacity(FSlateColor(LobbyCol_CashGreen));
		}
		else
		{
			Txt_SaveSummary->SetText(FText::FromString(TEXT("Kayıtlı oyun yok.")));
			Txt_SaveSummary->SetColorAndOpacity(FSlateColor(LobbyCol_SoftSilver));
		}
	}
}

void UWBP_MainMenuBase::HandleHostClicked()
{
	if (URY_SaveSubsystem* SaveSub = GetSaveSubsystem())
	{
		SaveSub->SetLoadOnNextHost(false);
	}
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Oda kuruluyor...")));
		LobbySub->CreateLobby(FMath::Clamp(DefaultMaxPlayers, 1, URocketYardScalingLibrary::MaxPlayers), IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleLoadSaveClicked()
{
	URY_SaveSubsystem* SaveSub = GetSaveSubsystem();
	USteamLobbySubsystem* LobbySub = GetLobbySubsystem();
	UWorld* World = GetWorld();
	const ENetMode NetMode = World ? World->GetNetMode() : NM_Standalone;
	const bool bIsHostOrClient = (NetMode == NM_ListenServer) || (NetMode == NM_Client) || (LobbySub && LobbySub->IsInActiveLobby());

	if (!SaveSub || !SaveSub->HasSave() || bIsHostOrClient)
	{
		RefreshLobbyStateUI(false);
		return;
	}

	SaveSub->SetLoadOnNextHost(true);
	if (LobbySub)
	{
		SetStatusText(FText::FromString(TEXT("Kayıtlı oyun yükleniyor...")));
		LobbySub->CreateLobby(FMath::Clamp(DefaultMaxPlayers, 1, URocketYardScalingLibrary::MaxPlayers), IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleInviteFriendsClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OpenSteamInviteFriendsUI();
	}
}

void UWBP_MainMenuBase::HandleJoinClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Arkadaş lobisi aranıyor...")));
		LobbySub->FindAndJoinFirstLobby(IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleJoinPublicClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Açık Rocket Yard lobisi aranıyor...")));
		LobbySub->FindAndJoinPublicLobby(IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleJoinByIPClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		const FString IP = Edit_DirectIP ? Edit_DirectIP->GetText().ToString() : TEXT("127.0.0.1");
		LobbySub->JoinByIPAddress(IP.IsEmpty() ? TEXT("127.0.0.1") : IP);
	}
}

void UWBP_MainMenuBase::HandleLeaveClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->DestroyCurrentLobby();
		SetStatusText(FText::FromString(TEXT("Oda kapatildi / lobiden ayrildin.")));
	}
	RefreshLobbyStateUI(false);
	RefreshLobbyPlayerList();
}

void UWBP_MainMenuBase::HandleToggleVoiceModeClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			Prisoner->SetOpenMicEnabled(!Prisoner->IsOpenMicEnabled());
			RefreshVoiceModeLabel();
		}
	}
}

void UWBP_MainMenuBase::SetLobbyModalVisible(bool bVisible)
{
	const ESlateVisibility Vis = bVisible ? ESlateVisibility::Visible : ESlateVisibility::Collapsed;
	if (CachedLobbyBackdrop) CachedLobbyBackdrop->SetVisibility(Vis);
	if (CachedLobbyOverlay)  CachedLobbyOverlay->SetVisibility(Vis);
	if (Btn_CloseLobby)      Btn_CloseLobby->SetVisibility(Vis);
}

void UWBP_MainMenuBase::StartMenuBackgroundVideo()
{
	const FString VideoPath = FPaths::ConvertRelativePathToFull(FPaths::ProjectContentDir() / TEXT("Movies/MainMenuLoop.mp4"));
	if (!FPaths::FileExists(VideoPath) || !Img_MainMenuBg)
	{
		return;
	}
	MenuMediaPlayer = NewObject<UMediaPlayer>(this);
	MenuMediaSource = NewObject<UFileMediaSource>(this);
	MenuMediaTexture = NewObject<UMediaTexture>(this);
	if (!MenuMediaPlayer || !MenuMediaSource || !MenuMediaTexture)
	{
		return;
	}
	MenuMediaSource->SetFilePath(VideoPath);
	MenuMediaTexture->SetMediaPlayer(MenuMediaPlayer);
	MenuMediaTexture->UpdateResource();
	MenuMediaPlayer->SetLooping(true);
	MenuMediaPlayer->PlayOnOpen = true;
	MenuMediaPlayer->OnMediaOpened.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuVideoOpened);
	MenuMediaPlayer->OpenSource(MenuMediaSource);
}

void UWBP_MainMenuBase::HandleMenuVideoOpened(FString OpenedUrl)
{
	if (MenuMediaPlayer)
	{
		MenuMediaPlayer->SelectTrack(EMediaPlayerTrack::Audio, INDEX_NONE);
	}
	if (Img_MainMenuBg && MenuMediaTexture)
	{
		FSlateBrush VidBrush;
		VidBrush.SetResourceObject(MenuMediaTexture);
		VidBrush.ImageSize = FVector2D(1920.f, 1080.f);
		VidBrush.DrawAs = ESlateBrushDrawType::Image;
		Img_MainMenuBg->SetBrush(VidBrush);
	}
}

void UWBP_MainMenuBase::OpenLobbyOnlyMode()
{
	bLobbyOnlyMode = true;
	if (MenuMediaPlayer)
	{
		MenuMediaPlayer->OnMediaOpened.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuVideoOpened);
		MenuMediaPlayer->Close();
		MenuMediaPlayer = nullptr;
	}
	if (Img_MainMenuBg)     Img_MainMenuBg->SetVisibility(ESlateVisibility::Collapsed);
	if (Img_MainMenuLogo)   Img_MainMenuLogo->SetVisibility(ESlateVisibility::Collapsed);
	if (CachedLandingStack) CachedLandingStack->SetVisibility(ESlateVisibility::Collapsed);
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->ClosePanel();
	}
	SetLobbyModalVisible(true);
}

void UWBP_MainMenuBase::HandleMenuContinueClicked()
{
	if (URY_SaveSubsystem* SaveSub = GetSaveSubsystem())
	{
		if (SaveSub->HasSave())
		{
			HandleLoadSaveClicked();
			return;
		}
	}
	SetLobbyModalVisible(true);
}

void UWBP_MainMenuBase::HandleMenuLobbyClicked()
{
	SetLobbyModalVisible(true);
}

void UWBP_MainMenuBase::HandleMenuSettingsClicked()
{
	if (ActiveSettingsPanel)
	{
		return;
	}
	ActiveSettingsPanel = UWBP_SettingsPanel::OpenFor(this, GetOwningPlayer(), 80);
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.AddDynamic(this, &UWBP_MainMenuBase::HandleSettingsPanelClosed);
	}
}

void UWBP_MainMenuBase::HandleSettingsPanelClosed()
{
	if (ActiveSettingsPanel)
	{
		ActiveSettingsPanel->OnClosed.RemoveDynamic(this, &UWBP_MainMenuBase::HandleSettingsPanelClosed);
		ActiveSettingsPanel = nullptr;
	}
	RefreshVoiceModeLabel();
	SetKeyboardFocus();
}

void UWBP_MainMenuBase::HandleMenuQuitClicked()
{
	UKismetSystemLibrary::QuitGame(this, GetOwningPlayer(), EQuitPreference::Quit, false);
}

void UWBP_MainMenuBase::HandleCloseLobbyClicked()
{
	if (!bLobbyOnlyMode && CachedLobbyOverlay && CachedLobbyOverlay->GetVisibility() == ESlateVisibility::Visible)
	{
		SetLobbyModalVisible(false);
		return;
	}
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();
}

void UWBP_MainMenuBase::HandlePreviewCharacterClicked()
{
	if (!PreviewStage && GetWorld())
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		PreviewStage = GetWorld()->SpawnActor<ACharacterPreviewStage>(FVector(0.f, 0.f, -5000.f), FRotator::ZeroRotator, Params);
	}

	if (PreviewStage)
	{
		PreviewStage->SetStageActive(true);
		if (Img_CharacterPreview && PreviewStage->GetRenderTarget())
		{
			FSlateBrush Brush;
			if (!CharacterPreviewMID)
			{
				if (UMaterialInterface* BaseUIMat = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/M_UI_CharacterPreview.M_UI_CharacterPreview")))
				{
					CharacterPreviewMID = UMaterialInstanceDynamic::Create(BaseUIMat, this);
				}
			}
			if (CharacterPreviewMID)
			{
				CharacterPreviewMID->SetTextureParameterValue(TEXT("PreviewRT"), PreviewStage->GetRenderTarget());
				Brush.SetResourceObject(CharacterPreviewMID);
			}
			else
			{
				Brush.SetResourceObject(PreviewStage->GetRenderTarget());
			}
			Brush.DrawAs = ESlateBrushDrawType::Image;
			Brush.ImageSize = FVector2D(410.f, 450.f);
			Img_CharacterPreview->SetBrush(Brush);
		}
	}

	if (Border_CharacterPreview)
	{
		Border_CharacterPreview->SetVisibility(ESlateVisibility::Visible);
	}
}

void UWBP_MainMenuBase::HandleCyclePreviewAnimClicked()
{
	if (PreviewStage && Txt_PreviewAnimName)
	{
		const FString Label = PreviewStage->CycleAnimation();
		Txt_PreviewAnimName->SetText(FText::FromString(FString::Printf(TEXT("MAHKUM ONIZLEME [%s]"), *Label)));
	}
}

void UWBP_MainMenuBase::HandleClosePreviewClicked()
{
	if (PreviewStage)
	{
		PreviewStage->SetStageActive(false);
	}
	if (Border_CharacterPreview)
	{
		Border_CharacterPreview->SetVisibility(ESlateVisibility::Collapsed);
	}
}

void UWBP_MainMenuBase::HandleLobbyCreateComplete(bool bSuccess)
{
	RefreshLobbyStateUI(true);
	RefreshLobbyPlayerList();
	if (!bSuccess)
	{
		SetStatusText(FText::FromString(TEXT("Oda kurulamadi (Steam acik degilse LAN Modunu isaretle).")));
	}
}

void UWBP_MainMenuBase::HandleLobbyJoinComplete(bool bSuccess)
{
	RefreshLobbyStateUI(false);
	RefreshLobbyPlayerList();
	if (bSuccess)
	{
		SetStatusText(FText::FromString(TEXT("Odaya bağlanıldı!")));
		return;
	}

	USteamLobbySubsystem* LobbySub = GetLobbySubsystem();
	if (LobbySub && LobbySub->HasPendingDisconnectError())
	{
		const FText Reason = LobbySub->GetPendingDisconnectReason();
		SetStatusText(Reason);
		ShowConnectionErrorModal(Reason, LobbySub->GetPendingDisconnectDetail());
	}
	else
	{
		SetStatusText(FText::FromString(TEXT("Lobi bulunamadı")));
	}
}

void UWBP_MainMenuBase::HandleLobbyStatusMessage(const FText& Message)
{
	SetStatusText(Message);
}

void UWBP_MainMenuBase::HandleDisconnectError(const FText& Reason)
{
	SetStatusText(Reason);
	USteamLobbySubsystem* LobbySub = GetLobbySubsystem();
	ShowConnectionErrorModal(Reason, LobbySub ? LobbySub->GetPendingDisconnectDetail() : FString());
}

void UWBP_MainMenuBase::ShowConnectionErrorModal(const FText& Reason, const FString& Detail)
{
	if (ActiveConnectionErrorModal && ActiveConnectionErrorModal->IsInViewport())
	{
		ActiveConnectionErrorModal->InitError(Reason, Detail);
		return;
	}

	APlayerController* PC = GetOwningPlayer();
	if (!PC && GetWorld())
	{
		PC = GetWorld()->GetFirstPlayerController();
	}
	if (!PC)
	{
		return;
	}

	ActiveConnectionErrorModal = CreateWidget<UWBP_ConnectionError>(PC, UWBP_ConnectionError::StaticClass());
	if (ActiveConnectionErrorModal)
	{
		ActiveConnectionErrorModal->InitError(Reason, Detail);
		ActiveConnectionErrorModal->AddToViewport(100);
	}
}

USteamLobbySubsystem* UWBP_MainMenuBase::GetLobbySubsystem() const
{
	UGameInstance* GI = GetGameInstance();
	return GI ? GI->GetSubsystem<USteamLobbySubsystem>() : nullptr;
}

URY_SaveSubsystem* UWBP_MainMenuBase::GetSaveSubsystem() const
{
	UGameInstance* GI = GetGameInstance();
	return GI ? GI->GetSubsystem<URY_SaveSubsystem>() : nullptr;
}

bool UWBP_MainMenuBase::IsLANChecked() const
{
	return Chk_LANMode ? Chk_LANMode->IsChecked() : false;
}

void UWBP_MainMenuBase::SetStatusText(const FText& Status)
{
	if (Txt_LobbyStatus)
	{
		Txt_LobbyStatus->SetText(Status);
	}
}
