#include "UI/WBP_MainMenuBase.h"
#include "UI/CharacterPreviewStage.h"
#include "UI/RocketYardUIBuilder.h"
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
#include "Engine/GameInstance.h"
#include "Engine/Texture2D.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"

namespace
{
	const FLinearColor LobbyCol_MustardGold(0.92f, 0.72f, 0.22f, 1.f);
	const FLinearColor LobbyCol_RocketTeal(0.18f, 0.68f, 0.72f, 1.f);
	const FLinearColor LobbyCol_ScrapOrange(0.86f, 0.42f, 0.14f, 1.f);
	const FLinearColor LobbyCol_SteelRim(0.28f, 0.32f, 0.36f, 1.f);
	const FLinearColor LobbyCol_FadedRed(0.76f, 0.20f, 0.18f, 1.f);
	const FLinearColor LobbyCol_CashGreen(0.22f, 0.76f, 0.36f, 1.f);
	const FLinearColor LobbyCol_WarmCream(0.95f, 0.92f, 0.84f, 1.f);
	const FLinearColor LobbyCol_SoftSilver(0.70f, 0.74f, 0.78f, 1.f);
}

TSharedRef<SWidget> UWBP_MainMenuBase::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_MainMenuBase::BuildDefaultLayout()
{
	UCanvasPanel* Canvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("LobbyCanvas"));
	WidgetTree->RootWidget = Canvas;

	UBorder* Backdrop = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("LobbyBackdrop"));
	Backdrop->SetBrushColor(FLinearColor(0.01f, 0.015f, 0.02f, 0.80f));
	if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Backdrop))
	{
		S->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		S->SetOffsets(FMargin(0.f));
	}

	UOverlay* CenterOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("LobbyCenterOv"));
	Backdrop->AddChild(CenterOv);

	USizeBox* ShellSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("LobbyShellSize"));
	ShellSize->SetWidthOverride(760.f);
	ShellSize->SetHeightOverride(520.f);
	if (UOverlaySlot* S = CenterOv->AddChildToOverlay(ShellSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* CardOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("LobbyCardOv"));
	ShellSize->AddChild(CardOv);

	if (UTexture2D* BgTex = LoadObject<UTexture2D>(nullptr, TEXT("/Game/UI/Theme/ConceptC/T_UI_PauseCardBg.T_UI_PauseCardBg")))
	{
		UImage* BgImg = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_LobbyCardBg"));
		FSlateBrush Brush;
		Brush.SetResourceObject(BgTex);
		Brush.ImageSize = FVector2D(760.f, 520.f);
		Brush.DrawAs = ESlateBrushDrawType::Image;
		BgImg->SetBrush(Brush);
		if (UOverlaySlot* S = CardOv->AddChildToOverlay(BgImg))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}
	}

	UVerticalBox* MasterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyMasterVBox"));
	if (UOverlaySlot* S = CardOv->AddChildToOverlay(MasterVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(22.f, 16.f, 22.f, 18.f));
	}

	// --- HEADER BAR ---
	UHorizontalBox* HeaderRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("LobbyHeaderRow"));
	if (UVerticalBoxSlot* HS = MasterVBox->AddChildToVerticalBox(HeaderRow))
	{
		HS->SetPadding(FMargin(14.f, 0.f, 14.f, 22.f));
	}

	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Title"), TEXT("CO-OP LOBI"), 22, LobbyCol_MustardGold);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(Title))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 12.f, 0.f));
	}

	UTextBlock* Sub = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Sub"), TEXT("// STEAM & YAKINLIK SESI"), 11, LobbyCol_RocketTeal);
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(Sub))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	UBorder* BadgeBox = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("OnlineBadgeBox"));
	BadgeBox->SetBrushColor(FLinearColor(0.08f, 0.12f, 0.15f, 0.95f));
	BadgeBox->SetPadding(FMargin(10.f, 5.f));
	if (UHorizontalBoxSlot* S = HeaderRow->AddChildToHorizontalBox(BadgeBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_OnlineModeBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_OnlineModeBadge"), TEXT("STEAM KONTROL..."), 11, LobbyCol_WarmCream);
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

	Btn_HostLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_HostLobby"), TEXT(">  ODA KUR (HOST)"), LobbyCol_CashGreen);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_HostLobby, 6.f);

	Btn_InviteFriends = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_InviteFriends"), TEXT("+  ARKADAS DAVET ET"), LobbyCol_RocketTeal);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_InviteFriends, 6.f);

	Btn_JoinLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_JoinLobby"), TEXT("*  ODAYA KATIL"), LobbyCol_ScrapOrange);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_JoinLobby, 6.f);

	Btn_LeaveLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_LeaveLobby"), TEXT("!  LOBIDEN AYRIL"), LobbyCol_SteelRim);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_LeaveLobby, 6.f);

	Btn_PreviewCharacter = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_PreviewCharacter"), TEXT("@  KARAKTERI GOR"), LobbyCol_MustardGold);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_PreviewCharacter, 6.f);

	USpacer* RailSpacer = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("LobbyRailSpacer"));
	if (UVerticalBoxSlot* SS = LeftCol->AddChildToVerticalBox(RailSpacer))
	{
		SS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	Btn_CloseLobby = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_CloseLobby"), TEXT("X  KAPAT [ESC]"), LobbyCol_FadedRed);
	FRocketYardUIBuilder::AddToVBox(LeftCol, Btn_CloseLobby, 2.f);

	// RIGHT INFO & VOICE PANEL
	UVerticalBox* RightCol = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("LobbyRightCol"));
	if (UHorizontalBoxSlot* S = BodyRow->AddChildToHorizontalBox(RightCol))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(6.f, 4.f, 4.f, 4.f));
	}

	Txt_PlayersHdr = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PlayersHdr"), TEXT("ODADAKI MAHKUMLAR (0 / 8)"), 13, LobbyCol_MustardGold);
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

	Txt_VoiceModeStatus = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_VoiceModeStatus"), TEXT("Mod: BAS-KONUS [V]  (Menzil: 16m)"), 12, LobbyCol_RocketTeal);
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
	FRocketYardUIBuilder::AddToVBox(RightCol, LanRow, 8.f, HAlign_Left);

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
	if (Btn_InviteFriends)   Btn_InviteFriends->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleInviteFriendsClicked);
	if (Btn_JoinLobby)       Btn_JoinLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	if (Btn_JoinByIP)        Btn_JoinByIP->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleJoinByIPClicked);
	if (Btn_LeaveLobby)      Btn_LeaveLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	if (Btn_ToggleVoiceMode) Btn_ToggleVoiceMode->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleToggleVoiceModeClicked);
	if (Btn_CloseLobby)      Btn_CloseLobby->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.AddDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		LobbySub->OnLobbyCreateComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyCreateComplete);
		LobbySub->OnLobbyJoinComplete.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyJoinComplete);
		LobbySub->OnLobbyStatusMessage.AddDynamic(this, &UWBP_MainMenuBase::HandleLobbyStatusMessage);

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
}

void UWBP_MainMenuBase::NativeDestruct()
{
	if (Btn_HostLobby)       Btn_HostLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleHostClicked);
	if (Btn_InviteFriends)   Btn_InviteFriends->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleInviteFriendsClicked);
	if (Btn_JoinLobby)       Btn_JoinLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinClicked);
	if (Btn_JoinByIP)        Btn_JoinByIP->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleJoinByIPClicked);
	if (Btn_LeaveLobby)      Btn_LeaveLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleLeaveClicked);
	if (Btn_ToggleVoiceMode) Btn_ToggleVoiceMode->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleToggleVoiceModeClicked);
	if (Btn_CloseLobby)      Btn_CloseLobby->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCloseLobbyClicked);
	if (Btn_PreviewCharacter) Btn_PreviewCharacter->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandlePreviewCharacterClicked);
	if (Btn_CyclePreviewAnim) Btn_CyclePreviewAnim->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleCyclePreviewAnimClicked);
	if (Btn_ClosePreview)     Btn_ClosePreview->OnClicked.RemoveDynamic(this, &UWBP_MainMenuBase::HandleClosePreviewClicked);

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
	if (Btn_HostLobby)     Btn_HostLobby->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_JoinLobby)     Btn_JoinLobby->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_JoinByIP)      Btn_JoinByIP->SetIsEnabled(!bIsHost && !bIsClient);
	if (Btn_InviteFriends) Btn_InviteFriends->SetIsEnabled(bIsHost && bHasSession);
	if (Btn_LeaveLobby)    Btn_LeaveLobby->SetIsEnabled(bIsHost || bIsClient || bHasSession);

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
		Txt_PlayersHdr->SetText(FText::FromString(FString::Printf(TEXT("ODADAKI MAHKUMLAR  (%d / %d)"), PlayerCount, DefaultMaxPlayers)));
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
		? TEXT("Mod: ACIK MIKROFON  (Menzil: 16m)")
		: TEXT("Mod: BAS-KONUS [V]  (Menzil: 16m)")));
	Txt_VoiceModeStatus->SetColorAndOpacity(FSlateColor(bOpenMic ? LobbyCol_CashGreen : LobbyCol_RocketTeal));
}

void UWBP_MainMenuBase::HandleHostClicked()
{
	if (USteamLobbySubsystem* LobbySub = GetLobbySubsystem())
	{
		SetStatusText(FText::FromString(TEXT("Oda kuruluyor...")));
		LobbySub->CreateLobby(DefaultMaxPlayers, IsLANChecked());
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
		SetStatusText(FText::FromString(TEXT("Acik Rocket Yard odasi araniyor...")));
		LobbySub->FindAndJoinFirstLobby(IsLANChecked());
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

void UWBP_MainMenuBase::HandleCloseLobbyClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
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
	SetStatusText(bSuccess
		? FText::FromString(TEXT("Odaya baglanildi!"))
		: FText::FromString(TEXT("Uygun acik oda bulunamadi.")));
}

void UWBP_MainMenuBase::HandleLobbyStatusMessage(const FText& Message)
{
	SetStatusText(Message);
}

USteamLobbySubsystem* UWBP_MainMenuBase::GetLobbySubsystem() const
{
	UGameInstance* GI = GetGameInstance();
	return GI ? GI->GetSubsystem<USteamLobbySubsystem>() : nullptr;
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
