#include "UI/WBP_PreGame.h"
#include "Core/RYKeys.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/PanelWidget.h"
#include "Components/SizeBox.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/COMP_PreGame.h"
#include "Core/RocketYardScaling.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_ProximityVoice.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/WBP_MainHUDBase.h"
#include "UI/WBP_SettingsPanel.h"

namespace
{
	void ShowButton(const UButton* Btn, bool bShow)
	{
		// the box that gives it its size goes with it
		if (UWidget* Box = Btn ? Btn->GetParent() : nullptr)
		{
			Box->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
		}
	}
}

TSharedRef<SWidget> UWBP_PreGame::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_PreGame::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	Refresh();
}

void UWBP_PreGame::Bind(UButton* Btn, TFunction<void()> Fn)
{
	USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
	Click->Callback = MoveTemp(Fn);
	ClickHandlers.Add(Click);
	Btn->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
}

void UWBP_PreGame::BuildLayout()
{
	using B = FRocketYardUIBuilder;
	UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("PreGameRoot"));
	WidgetTree->RootWidget = Root;
	const FRYWindow Window = B::AddWindow(WidgetTree, Root, TEXT("PreGame"), TEXT("HAZIRLIK"), FVector2D(700.f, 300.f));
	Window.Frame->ClearHeightOverride(); // as high as the list is long
	Window.Frame->SetMinDesiredHeight(300.f);
	Bind(Window.CloseX, [this]() { CloseWindow(ERYWindowCloseReason::Escape); });

	Txt_Status = B::MakeHeading(WidgetTree, TEXT("Txt_PreGameStatus"), FString(), 15, RYStyle::TextDim);
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Txt_Status))
	{
		S->SetPadding(FMargin(2.f, 0.f, 0.f, 14.f));
	}

	for (int32 i = 0; i < URocketYardScalingLibrary::MaxPlayers; ++i)
	{
		auto Named = [i](const TCHAR* Part) { return FName(*FString::Printf(TEXT("PreGame%d_%s"), i, Part)); };
		FRYPreGameRow& Row = Rows.AddDefaulted_GetRef();
		Row.Card = B::MakeCard(WidgetTree, Named(TEXT("Card")));
		Row.Card->SetPadding(FMargin(16.f, 9.f, 16.f, 9.f));
		Row.Card->SetVisibility(ESlateVisibility::Collapsed);
		if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(Row.Card))
		{
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 6.f));
		}
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), Named(TEXT("Line")));
		Row.Card->SetContent(Line);
		auto Add = [Line](UWidget* Part, float Right, bool bFill = false)
		{
			if (UHorizontalBoxSlot* S = Line->AddChildToHorizontalBox(Part))
			{
				S->SetPadding(FMargin(0.f, 0.f, Right, 0.f));
				S->SetVerticalAlignment(VAlign_Center);
				if (bFill)
				{
					S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
				}
			}
		};

		Row.Dot = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), Named(TEXT("Dot")));
		FSlateBrush Round = B::MakeRoundedBrush(FLinearColor::White, FLinearColor::Transparent, 5.f, 0.f);
		Round.ImageSize = FVector2D(10.f, 10.f);
		Row.Dot->SetBrush(Round);
		Add(Row.Dot, 14.f);
		Row.Name = B::MakeHeading(WidgetTree, Named(TEXT("Name")), FString(), 17);
		Row.Name->SetTextOverflowPolicy(ETextOverflowPolicy::Ellipsis);
		Add(Row.Name, 12.f, true);
		Row.Role = B::MakeHeading(WidgetTree, Named(TEXT("Role")), TEXT("HOST"), 12, RYStyle::TextDim);
		Add(Row.Role, 18.f);
		USizeBox* StateSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), Named(TEXT("StateSize")));
		StateSize->SetWidthOverride(96.f);
		Row.State = B::MakeHeading(WidgetTree, Named(TEXT("State")), FString(), 14);
		Row.State->SetJustification(ETextJustify::Right);
		StateSize->AddChild(Row.State);
		Add(StateSize, 0.f);
	}
	if (UVerticalBoxSlot* S = Window.Main->AddChildToVerticalBox(WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("PreGameSpace"))))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UHorizontalBox* Footer = B::AddFooter(WidgetTree, Window.Main, TEXT("PreGameFooter"));
	Bind(B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_PreGameWalk"), TEXT("ETRAFI GEZ"), RYStyle::BtnFill, true), [this]() { CloseWindow(ERYWindowCloseReason::Escape); });
	Btn_Ready = B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_PreGameReady"), TEXT("HAZIRIM [Enter]"), RYStyle::GoodFill);
	Bind(Btn_Ready, [this]() { PressMain(); });
	Btn_Start = B::AddFooterButton(WidgetTree, Footer, TEXT("Btn_PreGameStart"), TEXT("OYUNU BAŞLAT"), RYStyle::Accent);
	Bind(Btn_Start, [this]() { PressStart(); });
}

void UWBP_PreGame::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	RefreshIn -= InDeltaTime;
	if (RefreshIn <= 0.f)
	{
		RefreshIn = 0.1f;
		Refresh();
	}
}

void UWBP_PreGame::Refresh()
{
	const UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	if (!PreGame || !PC || !Txt_Status)
	{
		return;
	}

	const TArray<APlayerState*> Here = PreGame->GetPlayers();
	int32 Ready = 0;
	for (int32 i = 0; i < Rows.Num(); ++i)
	{
		FRYPreGameRow& Row = Rows[i];
		const APlayerState* Who = Here.IsValidIndex(i) ? Here[i] : nullptr;
		Row.Card->SetVisibility(Who ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed);
		if (!Who)
		{
			continue;
		}
		const bool bReady = PreGame->IsReady(Who);
		Ready += bReady ? 1 : 0;
		Texts.Set(Row.Name, Who->GetPlayerName());
		Row.Role->SetVisibility(PreGame->IsHost(Who) ? ESlateVisibility::HitTestInvisible : ESlateVisibility::Collapsed);
		if (Row.Shown != (bReady ? 1 : 0))
		{
			Row.Shown = bReady ? 1 : 0;
			Row.State->SetText(FText::FromString(bReady ? TEXT("HAZIR") : TEXT("BEKLİYOR")));
			Row.State->SetColorAndOpacity(FSlateColor(bReady ? RYStyle::Good : RYStyle::TextDim));
			Row.Dot->SetColorAndOpacity(bReady ? RYStyle::Good : RYStyle::GlassRim);
		}
	}

	const bool bHost = PC->IsHostAdmin();
	const bool bHostAlone = bHost && Here.Num() <= 1;
	const float Countdown = PreGame->GetCountdown();
	Texts.Set(Txt_Status, Countdown >= 0.f ? FString::Printf(TEXT("Herkes hazır. Gün %d saniye sonra başlıyor."), FMath::Max(1, FMath::CeilToInt(Countdown)))
		: bHostAlone ? FString(TEXT("Saat duruyor. Oyunu başlatınca gün başlar."))
		: FString::Printf(TEXT("Saat duruyor. %d / %d hazır, herkes hazır olunca gün başlar."), Ready, Here.Num()));
	Txt_Status->SetColorAndOpacity(FSlateColor(Countdown >= 0.f ? RYStyle::Good : RYStyle::TextDim));

	const bool bMeReady = PreGame->IsReady(PC->PlayerState);
	ShowButton(Btn_Ready, !bHostAlone);
	ShowButton(Btn_Start, bHost);
	if (ReadyShown != (bMeReady ? 1 : 0))
	{
		ReadyShown = bMeReady ? 1 : 0;
		FRocketYardUIBuilder::StyleButton(Btn_Ready, bMeReady ? RYStyle::BtnFill : RYStyle::GoodFill);
	}
	Texts.Set(Cast<UTextBlock>(Btn_Ready->GetContent()), bMeReady ? TEXT("HAZIR DEĞİLİM [Enter]") : TEXT("HAZIRIM [Enter]"));
	Texts.Set(Cast<UTextBlock>(Btn_Start->GetContent()), bHostAlone ? TEXT("OYUNU BAŞLAT [Enter]") : TEXT("OYUNU BAŞLAT"));
}

void UWBP_PreGame::PressMain()
{
	const UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	if (!PreGame || !PC)
	{
		return;
	}
	if (PC->IsHostAdmin() && PreGame->GetPlayers().Num() <= 1)
	{
		PressStart();
		return;
	}
	PC->Server_SetReady(!PreGame->IsReady(PC->PlayerState));
	RefreshIn = 0.f;
}

void UWBP_PreGame::PressStart()
{
	UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	if (PreGame && PC && PC->IsHostAdmin())
	{
		PreGame->StartGame(); // the host's machine is the server; the controller takes the window away
	}
}

void UWBP_PreGame::Talk(bool bOn)
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	UCOMP_ProximityVoice* Voice = Prisoner ? Prisoner->GetVoiceComponent() : nullptr;
	if (bTalking != bOn && Voice)
	{
		bOn ? Voice->HandleVoicePTTStart() : Voice->HandleVoicePTTStop();
		bTalking = bOn;
	}
}

bool UWBP_PreGame::TakeKey(const FKeyEvent& Key)
{
	if (Key.GetKey() == EKeys::Escape)
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return true;
	}
	if (Key.GetKey() == EKeys::Enter)
	{
		if (!Key.IsRepeat()) // the press that opened the window may still be held
		{
			PressMain();
		}
		return true;
	}
	if (RYKeys::Meant(Key.GetKey()) == EKeys::V)
	{
		Talk(true);
		return true;
	}
	return false;
}

FReply UWBP_PreGame::NativeOnPreviewKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	// before the button that was clicked last gets it
	return TakeKey(InKeyEvent) ? FReply::Handled() : Super::NativeOnPreviewKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_PreGame::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	return TakeKey(InKeyEvent) ? FReply::Handled() : Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_PreGame::NativeOnKeyUp(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (RYKeys::Meant(InKeyEvent.GetKey()) == EKeys::V)
	{
		Talk(false);
		return FReply::Handled();
	}
	return Super::NativeOnKeyUp(InGeometry, InKeyEvent);
}

FReply UWBP_PreGame::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	// a click beside the buttons must not take the keyboard away
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

void UWBP_PreGame::CloseWindow(ERYWindowCloseReason Reason)
{
	Talk(false);
	APlayerController* PC = GetOwningPlayer();
	RemoveFromParent();
	APC_PrisonerController_K2::ReleaseWindow(PC, this);
}

TSharedRef<SWidget> UWBP_PreGameHint::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		SetVisibility(ESlateVisibility::HitTestInvisible);
		UCanvasPanel* Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("PreGameHintRoot"));
		WidgetTree->RootWidget = Root;
		Txt_Hint = FRocketYardUIBuilder::MakeHeading(WidgetTree, TEXT("Txt_PreGameHint"), FString(), 14, RYStyle::TextMain);
		if (UCanvasPanelSlot* S = Root->AddChildToCanvas(Txt_Hint))
		{
			S->SetAnchors(FAnchors(0.5f, 0.03f, 0.5f, 0.03f)); // under the HUD's clock
			S->SetAlignment(FVector2D(0.5f, 0.f));
			S->SetPosition(FVector2D(0.f, 26.f));
			S->SetAutoSize(true);
		}
	}
	return Super::RebuildWidget();
}

void UWBP_PreGameHint::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	const UCOMP_PreGame* PreGame = UCOMP_PreGame::Get(GetWorld());
	const APC_PrisonerController_K2* PC = Cast<APC_PrisonerController_K2>(GetOwningPlayer());
	if (!Txt_Hint || !PreGame || !PC)
	{
		return;
	}
	const UWBP_MainHUDBase* HUD = PC->GetActiveHUD();
	Txt_Hint->SetRenderOpacity(PC->IsWindowOpen() || (HUD && HUD->IsAnyPanelOpen()) ? 0.f : 1.f);

	const TArray<APlayerState*> Here = PreGame->GetPlayers();
	const float Countdown = PreGame->GetCountdown();
	int32 Ready = 0;
	for (const APlayerState* Who : Here)
	{
		Ready += PreGame->IsReady(Who) ? 1 : 0;
	}
	Texts.Set(Txt_Hint, Countdown >= 0.f ? FString::Printf(TEXT("Herkes hazır  •  %d"), FMath::Max(1, FMath::CeilToInt(Countdown)))
		: Here.Num() <= 1 ? FString(TEXT("[Enter] Hazırlık"))
		: FString::Printf(TEXT("[Enter] Hazırlık  •  %d/%d hazır"), Ready, Here.Num()));
}
