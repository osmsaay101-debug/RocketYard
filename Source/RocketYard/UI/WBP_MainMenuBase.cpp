#include "UI/WBP_MainMenuBase.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/CharacterPreviewStage.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_ConnectionError.h"
#include "UI/WBP_SavedGames.h"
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
	Card->SetBrushColor(RYStyle::PanelFill);
	Place(Card, 0.20f, 0.05f, 0.80f, 0.95f, 2);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_Title"), TEXT("CO-OP LOBI  //  YARD RUN"), 20, RYStyle::TextMain), 0.22f, 0.08f, 0.50f, 0.14f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_OnlineModeBadge"), TEXT("STEAM KONTROL / YAKINLIK SESI"), 11, RYStyle::TextMain), 0.52f, 0.08f, 0.78f, 0.13f, 10);

	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_HostLobby"), TEXT("ODA KUR (HOST)"), RYStyle::BtnFill), 0.22f, 0.20f, 0.46f, 0.27f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_LoadSave"), TEXT("KAYDI YÜKLE"), RYStyle::BtnFill), 0.22f, 0.28f, 0.46f, 0.34f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_InviteFriends"), TEXT("+  ARKADAŞ DAVET ET"), RYStyle::BtnFill), 0.22f, 0.35f, 0.46f, 0.41f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinLobby"), TEXT("*  ARKADAŞ LOBİSİNE KATIL"), RYStyle::BtnFill), 0.22f, 0.42f, 0.46f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinPublicLobby"), TEXT("AÇIK LOBİYE KATIL"), RYStyle::BtnFill), 0.22f, 0.49f, 0.46f, 0.55f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_LeaveLobby"), TEXT("LOBİDEN AYRIL"), RYStyle::BtnFill), 0.22f, 0.56f, 0.46f, 0.62f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_PreviewCharacter"), TEXT("KARAKTERİ GÖR"), RYStyle::BtnFill), 0.22f, 0.63f, 0.46f, 0.69f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_CloseLobby"), TEXT("X  KAPAT [ESC]"), RYStyle::BadFill), 0.22f, 0.81f, 0.46f, 0.89f, 12);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PlayersHdr"), FString::Printf(TEXT("ODADAKI MAHKUMLAR (0 / %d)"), URocketYardScalingLibrary::MaxPlayers), 13, RYStyle::TextMain), 0.49f, 0.20f, 0.78f, 0.25f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PlayerList"), TEXT("Oyuncular: -"), 12, RYStyle::TextMain), 0.49f, 0.26f, 0.78f, 0.39f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_VoiceModeStatus"), TEXT("Mod: BAS-KONUS [V] (16m)"), 11, RYStyle::Warn), 0.49f, 0.43f, 0.68f, 0.51f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_ToggleVoiceMode"), TEXT("DEGISTIR"), RYStyle::BtnFill), 0.69f, 0.43f, 0.78f, 0.51f, 12);

	UEditableTextBox* IpBox = WT->ConstructWidget<UEditableTextBox>(UEditableTextBox::StaticClass(), TEXT("Edit_DirectIP"));
	IpBox->SetHintText(FText::FromString(TEXT("127.0.0.1")));
	Place(IpBox, 0.49f, 0.55f, 0.68f, 0.62f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_JoinByIP"), TEXT("IP BAGLAN"), RYStyle::BtnFill), 0.69f, 0.55f, 0.78f, 0.62f, 12);

	Place(FRocketYardUIBuilder::MakeCheckBox(WT, TEXT("Chk_LANMode"), false), 0.49f, 0.64f, 0.52f, 0.69f, 12);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_LANLabel"), TEXT("LAN Modu (Yerel Test)"), 11, RYStyle::TextDim), 0.52f, 0.64f, 0.78f, 0.69f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SaveSummary"), TEXT("Kayıtlı oyun yok."), 11, RYStyle::TextDim), 0.49f, 0.70f, 0.78f, 0.75f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_LobbyStatus"), TEXT("Hazir."), 11, RYStyle::TextMain), 0.49f, 0.76f, 0.78f, 0.89f, 10);

	UBorder* PrevBorder = WT->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_CharacterPreview"));
	PrevBorder->SetBrushColor(FLinearColor(0.05f, 0.07f, 0.10f, 0.95f));
	PrevBorder->SetVisibility(ESlateVisibility::Collapsed);
	Place(PrevBorder, 0.30f, 0.10f, 0.70f, 0.90f, 50);

	UVerticalBox* PrevVBox = WT->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PreviewVBox"));
	PrevBorder->AddChild(PrevVBox);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_PreviewAnimName"), TEXT("MAHKUM ONIZLEME [IDLE]"), 15, RYStyle::TextMain), 6.f);
	UImage* PrevImg = WT->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_CharacterPreview"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevImg, 8.f, HAlign_Center);
	UHorizontalBox* PrevRow = WT->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PreviewBtnRow"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevRow, 4.f, HAlign_Center);
	PrevRow->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_CyclePreviewAnim"), TEXT("ANIMASYON DEGISTIR"), RYStyle::BtnFill));
	PrevRow->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_ClosePreview"), TEXT("KAPAT"), RYStyle::BadFill));

	WidgetBlueprintObj->MarkPackageDirty();
	return true;
}
#endif

TSharedRef<SWidget> UWBP_MainMenuBase::RebuildWidget()
{
	if (WidgetTree && (!WidgetTree->RootWidget || !WidgetTree->FindWidget(TEXT("Btn_JoinPublicLobby")) || !WidgetTree->FindWidget(TEXT("Btn_LoadSave")) || !WidgetTree->FindWidget(TEXT("Btn_MenuNewGame")) || !WidgetTree->FindWidget(TEXT("LobbyPanelSize"))))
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
		UButton* B = FRocketYardUIBuilder::MakeButton(WidgetTree, BtnName, Label);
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
			St.SetDisabled(MakeB(FLinearColor(0.20f, 0.21f, 0.20f, 0.60f)));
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

	Btn_MenuNewGame    = MakeLandingBtn(TEXT("Btn_MenuNewGame"),    TEXT("Yeni Oyun"));
	Btn_MenuSavedGames = MakeLandingBtn(TEXT("Btn_MenuSavedGames"), TEXT("Kay\u0131tl\u0131 Oyunlar"));
	Btn_MenuLobby      = MakeLandingBtn(TEXT("Btn_MenuLobby"),      TEXT("Lobi"));
	Btn_MenuSettings   = MakeLandingBtn(TEXT("Btn_MenuSettings"),   TEXT("Ayarlar"));
	Btn_MenuQuit       = MakeLandingBtn(TEXT("Btn_MenuQuit"),       TEXT("\u00C7\u0131k\u0131\u015F Yap"));

	// =========================================================================
	// 4. CO-OP LOBBY MODAL (starts collapsed; opened via "Lobi" button)
	// =========================================================================
	const FRYWindow Lobby = FRocketYardUIBuilder::AddWindow(WidgetTree, Canvas, TEXT("Lobby"), TEXT("CO-OP LOBI"), FVector2D(860.f, 640.f), 25);
	CachedLobbyBackdrop = Lobby.Dim;
	CachedLobbyWindow = Lobby.Frame;
	Btn_LobbyCloseX = Lobby.CloseX;

	UHorizontalBox* Body = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("LobbyBody"));
	if (UVerticalBoxSlot* S = Lobby.Main->AddChildToVerticalBox(Body))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// --- left: the buttons ---
	USizeBox* RailSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("LobbyRailSize"));
	RailSize->SetWidthOverride(280.f);
	if (UHorizontalBoxSlot* S = Body->AddChildToHorizontalBox(RailSize))
	{
		S->SetPadding(FMargin(0.f, 0.f, 20.f, 0.f));
	}
	UVerticalBox* LeftCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyLeftCol"));
	RailSize->AddChild(LeftCol);
	auto AddRailBtn = [&](FName Name, const FString& Label, const FLinearColor& Fill)
	{
		USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), *Name.ToString()));
		Size->SetHeightOverride(48.f);
		UButton* Btn = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, Name, Label, 14, Fill);
		Size->AddChild(Btn);
		if (UVerticalBoxSlot* S = LeftCol->AddChildToVerticalBox(Size))
		{
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
		}
		return Btn;
	};
	Btn_HostLobby = AddRailBtn(TEXT("Btn_HostLobby"), TEXT("ODA KUR (HOST)"), RYStyle::Accent);
	Btn_LoadSave = AddRailBtn(TEXT("Btn_LoadSave"), TEXT("KAYITLI OYUNLAR"), RYStyle::BtnFill);
	Btn_InviteFriends = AddRailBtn(TEXT("Btn_InviteFriends"), TEXT("ARKADAŞ DAVET ET"), RYStyle::BtnFill);
	Btn_JoinLobby = AddRailBtn(TEXT("Btn_JoinLobby"), TEXT("ARKADAŞ LOBİSİNE KATIL"), RYStyle::BtnFill);
	Btn_JoinPublicLobby = AddRailBtn(TEXT("Btn_JoinPublicLobby"), TEXT("AÇIK LOBİYE KATIL"), RYStyle::BtnFill);

	UBorder* SaveBox = FRocketYardUIBuilder::MakeCard(WidgetTree, TEXT("LobbySaveCard"));
	LeftCol->AddChildToVerticalBox(SaveBox);
	Txt_SaveSummary = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SaveSummary"), TEXT("Kayıtlı oyun yok."), 12, RYStyle::TextDim);
	SaveBox->SetContent(Txt_SaveSummary);

	// not offered on this screen
	Btn_LeaveLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_LeaveLobby"), TEXT("LOBİDEN AYRIL"));
	Btn_LeaveLobby->SetVisibility(ESlateVisibility::Collapsed);
	LeftCol->AddChildToVerticalBox(Btn_LeaveLobby);
	Btn_PreviewCharacter = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PreviewCharacter"), TEXT("KARAKTERİ GÖR"));
	Btn_PreviewCharacter->SetVisibility(ESlateVisibility::Collapsed);
	LeftCol->AddChildToVerticalBox(Btn_PreviewCharacter);

	// --- right: who is in the room, voice, connection ---
	UVerticalBox* RightCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyRightCol"));
	if (UHorizontalBoxSlot* S = Body->AddChildToHorizontalBox(RightCol))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}
	Txt_PlayersHdr = FRocketYardUIBuilder::AddSectionTitle(WidgetTree, RightCol, TEXT("Txt_PlayersHdr"), FString::Printf(TEXT("ODADAKI MAHKUMLAR (0 / %d)"), URocketYardScalingLibrary::MaxPlayers));
	if (UVerticalBoxSlot* S = Cast<UVerticalBoxSlot>(Txt_PlayersHdr->Slot))
	{
		S->SetPadding(FMargin(4.f, 0.f, 0.f, 6.f));
	}
	UBorder* PlayersCard = FRocketYardUIBuilder::MakeCard(WidgetTree, TEXT("LobbyPlayersCard"));
	PlayersCard->SetPadding(FMargin(18.f, 12.f, 12.f, 12.f));
	if (UVerticalBoxSlot* S = RightCol->AddChildToVerticalBox(PlayersCard))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); // room for eight names
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
	}
	Txt_PlayerList = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PlayerList"), TEXT("Oyuncular: -"), 14, RYStyle::TextMain);
	PlayersCard->SetContent(Txt_PlayerList);

	auto Fill = [](UHorizontalBox* Row, UWidget* W, float Right)
	{
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(W))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, Right, 0.f));
		}
	};
	auto AddRowBtn = [&](UHorizontalBox* Row, FName Name, const FString& Label)
	{
		USizeBox* Size = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("%s_Size"), *Name.ToString()));
		Size->SetWidthOverride(120.f);
		UButton* Btn = FRocketYardUIBuilder::MakeFlatButton(WidgetTree, Name, Label, 13, RYStyle::BtnFill);
		Size->AddChild(Btn);
		Row->AddChildToHorizontalBox(Size);
		return Btn;
	};
	UHorizontalBox* VoiceRow = FRocketYardUIBuilder::AddRow(WidgetTree, RightCol, TEXT("LobbyRow_Voice"), TEXT("Sesli Sohbet"), 310.f);
	Txt_VoiceModeStatus = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_VoiceModeStatus"), TEXT("BAS-KONUS"), 15, RYStyle::Warn);
	Txt_VoiceModeStatus->SetJustification(ETextJustify::Center);
	Fill(VoiceRow, Txt_VoiceModeStatus, 8.f);
	Btn_ToggleVoiceMode = AddRowBtn(VoiceRow, TEXT("Btn_ToggleVoiceMode"), TEXT("DEGISTIR"));

	UHorizontalBox* IpRow = FRocketYardUIBuilder::AddRow(WidgetTree, RightCol, TEXT("LobbyRow_IP"), TEXT("Direkt IP"), 350.f);
	Edit_DirectIP = FRocketYardUIBuilder::MakeEditBox(WidgetTree, TEXT("Edit_DirectIP"), TEXT("127.0.0.1 veya Host IP"), 12);
	Fill(IpRow, Edit_DirectIP, 8.f);
	Btn_JoinByIP = AddRowBtn(IpRow, TEXT("Btn_JoinByIP"), TEXT("IP BAGLAN"));

	UHorizontalBox* LanRow = FRocketYardUIBuilder::AddRow(WidgetTree, RightCol, TEXT("LobbyRow_LAN"), TEXT("LAN Modu (Steam olmadan yerel test)"), 40.f);
	Chk_LANMode = FRocketYardUIBuilder::MakeCheckBox(WidgetTree, TEXT("Chk_LANMode"), false);
	if (UHorizontalBoxSlot* S = LanRow->AddChildToHorizontalBox(Chk_LANMode))
	{
		S->SetHorizontalAlignment(HAlign_Right);
		S->SetVerticalAlignment(VAlign_Center);
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	// --- bottom: what the lobby is doing ---
	UHorizontalBox* Footer = FRocketYardUIBuilder::AddFooter(WidgetTree, Lobby.Main, TEXT("LobbyFooter"));
	Txt_LobbyStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_LobbyStatus"), TEXT("Hazir. Steam uzerinden Oda Kur veya Arkadas Davet Et."), 13, RYStyle::TextMain);
	Fill(Footer, Txt_LobbyStatus, 20.f);
	Btn_CloseLobby = FRocketYardUIBuilder::AddFooterButton(WidgetTree, Footer, TEXT("Btn_CloseLobby"), TEXT("GERI"), RYStyle::BadFill);
	SetLobbyModalVisible(false);

	// --- CHARACTER PREVIEW OVERLAY (Hidden by default) ---
	Border_CharacterPreview = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("Border_CharacterPreview"));
	FRocketYardUIBuilder::StylePanel(Border_CharacterPreview);
	Border_CharacterPreview->SetPadding(FMargin(20.f, 14.f));
	Border_CharacterPreview->SetVisibility(ESlateVisibility::Collapsed);
	if (UCanvasPanelSlot* PS = Canvas->AddChildToCanvas(Border_CharacterPreview))
	{
		PS->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		PS->SetAlignment(FVector2D(0.5f, 0.5f));
		PS->SetSize(FVector2D(480.f, 590.f));
		PS->SetZOrder(40);
	}

	UVerticalBox* PrevVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("PreviewVBox"));
	Border_CharacterPreview->AddChild(PrevVBox);

	Txt_PreviewAnimName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PreviewAnimName"), TEXT("MAHKUM ONIZLEME [IDLE]"), 15, RYStyle::TextMain);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, Txt_PreviewAnimName, 6.f, HAlign_Center);

	USizeBox* ImgSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("PreviewImgSize"));
	ImgSize->SetWidthOverride(410.f);
	ImgSize->SetHeightOverride(450.f);
	FRocketYardUIBuilder::AddToVBox(PrevVBox, ImgSize, 8.f, HAlign_Center);

	Img_CharacterPreview = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_CharacterPreview"));
	ImgSize->AddChild(Img_CharacterPreview);

	UHorizontalBox* PrevBtnRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("PreviewBtnRow"));
	FRocketYardUIBuilder::AddToVBox(PrevVBox, PrevBtnRow, 4.f, HAlign_Center);

	Btn_CyclePreviewAnim = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_CyclePreviewAnim"), TEXT("ANIMASYON DEGISTIR"), RYStyle::Warn);
	if (UHorizontalBoxSlot* S = PrevBtnRow->AddChildToHorizontalBox(Btn_CyclePreviewAnim))
	{
		S->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
	}

	Btn_ClosePreview = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_ClosePreview"), TEXT("KAPAT"), RYStyle::BadFill);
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
	if (Btn_LobbyCloseX)     Btn_LobbyCloseX->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

	if (Btn_MenuNewGame)    Btn_MenuNewGame->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuNewGameClicked);
	if (Btn_MenuSavedGames) Btn_MenuSavedGames->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleLoadSaveClicked);
	if (Btn_MenuLobby)    Btn_MenuLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuLobbyClicked);
	if (Btn_MenuSettings) Btn_MenuSettings->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuSettingsClicked);
	if (Btn_MenuQuit)     Btn_MenuQuit->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleMenuQuitClicked);

	if (WidgetTree)
	{
		if (!CachedLandingStack)        CachedLandingStack        = Cast<UVerticalBox>(WidgetTree->FindWidget(TEXT("MenuLandingStack")));
	}
	if (!bLobbyOnlyMode)
	{
		StartMenuBackgroundVideo();
	}
	ReadSaves();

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
	if (Btn_LobbyCloseX)     Btn_LobbyCloseX->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

	if (Btn_MenuNewGame)    Btn_MenuNewGame->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleMenuNewGameClicked);
	if (Btn_MenuSavedGames) Btn_MenuSavedGames->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLoadSaveClicked);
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

	if (ActiveSavedGames)
	{
		ActiveSavedGames->RemoveFromParent();
		ActiveSavedGames = nullptr;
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
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(RYStyle::Good));
		}
		else if (bIsClient)
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(FString::Printf(TEXT("● ODAYA BAGLI (OYUNCU)  •  %s"), *NetTag)));
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(RYStyle::Warn));
		}
		else
		{
			Txt_OnlineModeBadge->SetText(FText::FromString(FString::Printf(TEXT("○ ODA KAPALI  •  %s"), *NetTag)));
			Txt_OnlineModeBadge->SetColorAndOpacity(FSlateColor(RYStyle::TextMain));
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
				Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(RYStyle::Good));
			}
			else
			{
				Txt_LobbyStatus->SetText(FText::FromString(TEXT("ODA KURULUYOR...  Steam lobisi hazirlaniyor (1-2 saniye).")));
				Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(RYStyle::TextMain));
			}
		}
		else if (bIsClient)
		{
			Txt_LobbyStatus->SetText(FText::FromString(TEXT("ODAYA BAGLANDIN!  Sunucudasin, [ESC] ile oyuna donebilirsin.")));
			Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(RYStyle::Warn));
		}
		else
		{
			Txt_LobbyStatus->SetText(FText::FromString(TEXT("Oda su an KAPALI. 'Oda Kur' ile yeni oda ac veya 'Odaya Katil' ile baglan.")));
			Txt_LobbyStatus->SetColorAndOpacity(FSlateColor(RYStyle::TextMain));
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
	Txt_VoiceModeStatus->SetText(FText::FromString(bOpenMic ? TEXT("ACIK MIKROFON") : TEXT("BAS-KONUS")));
}

void UWBP_MainMenuBase::ReadSaves()
{
	const URY_SaveSubsystem* SaveSub = GetSaveSubsystem();
	Saves = SaveSub ? SaveSub->GetSaves() : URY_SaveSubsystem::ListSaves();
}

void UWBP_MainMenuBase::RefreshSaveUI(bool bIsHost, bool bIsClient)
{
	const bool bCanLoad = Saves.Num() > 0 && !bIsHost && !bIsClient;
	if (Btn_LoadSave)
	{
		Btn_LoadSave->SetIsEnabled(bCanLoad);
	}
	if (Btn_MenuSavedGames)
	{
		Btn_MenuSavedGames->SetIsEnabled(bCanLoad);
		if (UWidget* Label = Btn_MenuSavedGames->GetContent())
		{
			Label->SetRenderOpacity(bCanLoad ? 1.f : 0.4f);
		}
	}
	if (Txt_SaveSummary)
	{
		Txt_SaveSummary->SetText(FText::FromString(Saves.Num() > 0
			? FString::Printf(TEXT("Kayıt: Gün %d\n%s\n%s"), Saves[0].Day, *UWBP_SavedGames::Describe(Saves[0]), *Saves[0].SavedAtText)
			: FString(TEXT("Kayıtlı oyun yok."))));
		Txt_SaveSummary->SetColorAndOpacity(FSlateColor(Saves.Num() > 0 ? RYStyle::Good : RYStyle::TextDim));
	}
}

void UWBP_MainMenuBase::Host(const FString& Status)
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(Status));
		LobbySub->CreateLobby(FMath::Clamp(DefaultMaxPlayers, 1, URocketYardScalingLibrary::MaxPlayers), IsLANChecked());
	}
}

void UWBP_MainMenuBase::HandleHostClicked()
{
	if (URY_SaveSubsystem* SaveSub = GetSaveSubsystem())
	{
		SaveSub->StartNewGame(); // in a file of its own, the saved games stay
	}
	Host(TEXT("Oda kuruluyor..."));
}

void UWBP_MainMenuBase::HandleLoadSaveClicked()
{
	ReadSaves();
	RefreshLobbyStateUI(false);
	const UWorld* World = GetWorld();
	const ENetMode NetMode = World ? World->GetNetMode() : NM_Standalone;
	const USteamLobbySubsystem* LobbySub = GetLobbySubsystem();
	if (Saves.Num() == 0 || ActiveSavedGames || NetMode == NM_ListenServer || NetMode == NM_Client || (LobbySub && LobbySub->IsInActiveLobby()))
	{
		return;
	}
	ActiveSavedGames = UWBP_SavedGames::OpenFor(GetOwningPlayer(), Saves, 80);
	if (ActiveSavedGames)
	{
		ActiveSavedGames->OnPlay = [this](const FString& SaveSlot) { PlaySavedGame(SaveSlot); };
		ActiveSavedGames->OnClosed = [this]()
		{
			ActiveSavedGames = nullptr;
			SetKeyboardFocus();
		};
	}
}

void UWBP_MainMenuBase::PlaySavedGame(const FString& SaveSlot)
{
	if (URY_SaveSubsystem* SaveSub = GetSaveSubsystem())
	{
		SaveSub->StartSavedGame(SaveSlot);
		Host(TEXT("Kayıtlı oyun yükleniyor..."));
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
	if (CachedLobbyWindow)   CachedLobbyWindow->SetVisibility(Vis);
}

bool UWBP_MainMenuBase::IsLobbyOpen() const
{
	return CachedLobbyWindow && CachedLobbyWindow->GetVisibility() == ESlateVisibility::Visible;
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

void UWBP_MainMenuBase::HandleMenuNewGameClicked()
{
	HandleHostClicked();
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
	if (!bLobbyOnlyMode && IsLobbyOpen())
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
		SetLobbyModalVisible(true); // G-96: a game started from the main menu says why it did not start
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
