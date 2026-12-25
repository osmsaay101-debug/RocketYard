#include "UI/WBP_AdminPanel.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"

namespace
{
	struct FModeRow { EAdminGameMode Mode; const TCHAR* Label; const TCHAR* Hint; };
	const FModeRow ModeRows[] = {
		{ EAdminGameMode::Normal,    TEXT("NORMAL"),   TEXT("Normal oyun kuralları.") },
		{ EAdminGameMode::Creative,  TEXT("YARATICI"), TEXT("Uçarsın, stamina / oksijen azalmaz. [SPACE] yüksel, [CTRL] alçal, [SHIFT] hızlan.") },
		{ EAdminGameMode::Spectator, TEXT("İZLEYİCİ"), TEXT("Duvarlardan geçersin, kimse seni göremez, eşya kullanamazsın. [SPACE] yüksel, [CTRL] alçal.") },
	};

	struct FCheatRow { EAdminCheat Cheat; const TCHAR* Label; };
	const FCheatRow CheatRows[] = {
		{ EAdminCheat::InfiniteItems,   TEXT("TÜM EŞYALAR SINIRSIZ") },
		{ EAdminCheat::InfiniteStamina, TEXT("STAMINA BİTMESİN") },
		{ EAdminCheat::TaserImmunity,   TEXT("ELEKTROŞOK ETKİLEMESİN") },
		{ EAdminCheat::InfiniteOxygen,  TEXT("OKSİJEN BİTMESİN") },
		{ EAdminCheat::NoSuspicion,     TEXT("ŞÜPHE ARTMASIN") },
		{ EAdminCheat::DoubleSpeed,     TEXT("2X HIZ") },
	};

	// Designer layout rows (anchor Y) of the actions block, below the cheat rows
	constexpr float ActionsTitleY1 = 0.67f, ActionsTitleY2 = 0.71f;
	constexpr float ActionRow1Y1 = 0.73f, ActionRow1Y2 = 0.80f;
	constexpr float ActionRow2Y1 = 0.81f, ActionRow2Y2 = 0.88f;
	constexpr float ActionRowX[] = { 0.13f, 0.32f, 0.51f, 0.70f }, ActionRowWidth = 0.17f; // G-131, G-150: four in a row
	// G-16: the close button sits on the title row, its old place holds "ROKETI KUR"
	constexpr float CloseX1 = 0.63f, CloseY1 = 0.07f, CloseX2 = 0.87f, CloseY2 = 0.13f;
}

void UAdminPanelClick::HandleClicked()
{
	if (Callback)
	{
		Callback();
	}
}

#if WITH_EDITOR
bool UWBP_AdminPanel::PopulateDesignerTemplate(UObject* WidgetBlueprintObj)
{
	UWidgetTree* WT = WidgetBlueprintObj ? FindObject<UWidgetTree>(WidgetBlueprintObj, TEXT("WidgetTree")) : nullptr;
	if (!WT || WT->RootWidget)
	{
		return false;
	}

	UCanvasPanel* Canvas = WT->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("AdminRootCanvas"));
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

	UBorder* Bg = WT->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("AdminPanelBg"));
	FRocketYardUIBuilder::StylePanel(Bg);
	Place(Bg, 0.10f, 0.05f, 0.90f, 0.95f, 2);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_AdminTitle"), TEXT("ADMİN PANELİ"), 20, RYStyle::TextMain), 0.13f, 0.07f, 0.45f, 0.14f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionMode"), TEXT("OYUN MODU"), 13, RYStyle::TextMain), 0.13f, 0.15f, 0.35f, 0.20f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode0"), TEXT("NORMAL")), 0.13f, 0.21f, 0.36f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode1"), TEXT("YARATICI")), 0.38f, 0.21f, 0.61f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode2"), TEXT("İZLEYİCİ")), 0.63f, 0.21f, 0.87f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_ModeHint"), TEXT("Normal oyun kuralları."), 11, RYStyle::TextDim), 0.13f, 0.29f, 0.87f, 0.34f, 10);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionCheats"), TEXT("HİLELER"), 13, RYStyle::TextMain), 0.13f, 0.35f, 0.35f, 0.40f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat0"), TEXT("TÜM EŞYALAR SINIRSIZ")), 0.13f, 0.41f, 0.49f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat1"), TEXT("STAMINA BİTMESİN")), 0.51f, 0.41f, 0.87f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat2"), TEXT("ELEKTROŞOK ETKİLEMESİN")), 0.13f, 0.49f, 0.49f, 0.56f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat3"), TEXT("OKSİJEN BİTMESİN")), 0.51f, 0.49f, 0.87f, 0.56f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat4"), TEXT("ŞÜPHE ARTMASIN")), 0.13f, 0.57f, 0.49f, 0.64f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat5"), TEXT("2X HIZ")), 0.51f, 0.57f, 0.87f, 0.64f, 12);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionActions"), TEXT("İŞLEMLER"), 13, RYStyle::TextMain), 0.13f, ActionsTitleY1, 0.35f, ActionsTitleY2, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action0"), TEXT("STAMINA DOLDUR")), ActionRowX[0], ActionRow1Y1, ActionRowX[0] + ActionRowWidth, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action1"), TEXT("ŞÜPHEYİ SIFIRLA")), ActionRowX[1], ActionRow1Y1, ActionRowX[1] + ActionRowWidth, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action2"), TEXT("+$500 VER")), ActionRowX[2], ActionRow1Y1, ActionRowX[2] + ActionRowWidth, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action7"), TEXT("TÜM ALETLER")), ActionRowX[3], ActionRow1Y1, ActionRowX[3] + ActionRowWidth, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action3"), TEXT("SONRAKİ FAZ")), ActionRowX[0], ActionRow2Y1, ActionRowX[0] + ActionRowWidth, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action4"), TEXT("ZAMANI DURDUR")), ActionRowX[1], ActionRow2Y1, ActionRowX[1] + ActionRowWidth, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action6"), TEXT("KOTAYI DOLDUR")), ActionRowX[2], ActionRow2Y1, ActionRowX[2] + ActionRowWidth, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action5"), TEXT("ROKETİ KUR")), ActionRowX[3], ActionRow2Y1, ActionRowX[3] + ActionRowWidth, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Close"), TEXT("[F10] KAPAT")), CloseX1, CloseY1, CloseX2, CloseY2, 12);

	WidgetBlueprintObj->MarkPackageDirty();
	return true;
}
#endif

void UWBP_AdminPanel::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);

	// The saved WBP_AdminPanel asset lost its font (the game font only exists at run time) and kept the
	// washed-out background colour: put both right every time the panel is built (G-13)
	FRocketYardUIBuilder::RepairMissingFonts(WidgetTree);
	if (WidgetTree)
	{
		if (UBorder* Bg = Cast<UBorder>(WidgetTree->FindWidget(TEXT("AdminPanelBg"))))
		{
			FRocketYardUIBuilder::StylePanel(Bg);
		}
		WidgetTree->ForEachWidget([this](UWidget* W)
		{
			if (UButton* Btn = Cast<UButton>(W))
			{
				FRocketYardUIBuilder::StyleButton(Btn, Btn == Btn_Close ? RYStyle::BadFill : RYStyle::BtnFill);
			}
			// Button labels stay on one line: a wrapped "+$500 VER" took two rows in a wide button
			if (UTextBlock* Txt = Cast<UTextBlock>(W); Txt && Cast<UButton>(Txt->GetParent()))
			{
				Txt->SetAutoWrapText(false);
			}
		});
		FRocketYardUIBuilder::RepairMissingFonts(WidgetTree);
	}

	// If designed in UMG Designer (ModeLabels empty), bind the BindWidgetOptional buttons here
	if (ModeLabels.Num() == 0)
	{
		AddMissingCheatButton();
		auto BindBtn = [this](UButton* Btn, TFunction<void()> OnClick) -> UTextBlock*
		{
			if (!Btn) return nullptr;
			UAdminPanelClick* Handler = NewObject<UAdminPanelClick>(this);
			Handler->Callback = MoveTemp(OnClick);
			ClickHandlers.Add(Handler);
			Btn->OnClicked.AddDynamic(Handler, &UAdminPanelClick::HandleClicked);
			return Cast<UTextBlock>(Btn->GetChildAt(0));
		};

		UButton* ModeBtns[3] = { Btn_Mode0, Btn_Mode1, Btn_Mode2 };
		for (int32 i = 0; i < 3; ++i)
		{
			const EAdminGameMode Mode = ModeRows[i].Mode;
			ModeLabels.Add(BindBtn(ModeBtns[i], [this, Mode]()
			{
				if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
				{
					PC->Server_AdminSetGameMode(Mode);
				}
			}));
		}

		UButton* CheatBtns[] = { Btn_Cheat0, Btn_Cheat1, Btn_Cheat2, Btn_Cheat3, Btn_Cheat4, Btn_Cheat5 };
		static_assert(UE_ARRAY_COUNT(CheatBtns) == UE_ARRAY_COUNT(CheatRows), "one designer button per cheat row");
		for (int32 i = 0; i < UE_ARRAY_COUNT(CheatBtns); ++i)
		{
			const EAdminCheat Cheat = CheatRows[i].Cheat;
			CheatLabels.Add(BindBtn(CheatBtns[i], [this, Cheat]()
			{
				APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
				const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
				if (Prisoner)
				{
					PC->Server_AdminSetCheat(Cheat, !Prisoner->IsAdminCheatToggled(Cheat));
				}
			}));
		}

		UButton* ActBtns[] = { Btn_Action0, Btn_Action1, Btn_Action2, Btn_Action3, Btn_Action4, Btn_Action5, Btn_Action6, Btn_Action7 };
		const EAdminAction Acts[] = { EAdminAction::RefillVitals, EAdminAction::ResetSuspicion, EAdminAction::GiveCash, EAdminAction::NextPhase,
			EAdminAction::ToggleTimeFreeze, EAdminAction::CompleteRocket, EAdminAction::CompleteQuota, EAdminAction::GiveTools };
		static_assert(UE_ARRAY_COUNT(ActBtns) == UE_ARRAY_COUNT(Acts), "one designer button per action");
		for (int32 i = 0; i < UE_ARRAY_COUNT(Acts); ++i)
		{
			const EAdminAction Act = Acts[i];
			UTextBlock* Lbl = BindBtn(ActBtns[i], [this, Act]()
			{
				if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
				{
					PC->Server_AdminAction(Act);
				}
			});
			if (i == 4 && !Txt_TimeFreeze) Txt_TimeFreeze = Lbl;
			if (i == 0 && Lbl) Lbl->SetText(FText::FromString(TEXT("STAMINA DOLDUR"))); // a saved panel still says health
		}
		BindBtn(Btn_Close, [this]() { ClosePanel(); });
		RefreshState();
	}
}

void UWBP_AdminPanel::AddMissingCheatButton()
{
	UCanvasPanel* Canvas = WidgetTree ? Cast<UCanvasPanel>(WidgetTree->RootWidget) : nullptr;
	if (!Canvas)
	{
		return;
	}
	auto Anchor = [](UWidget* W, float X1, float Y1, float X2, float Y2)
	{
		if (UCanvasPanelSlot* S = W ? Cast<UCanvasPanelSlot>(W->Slot) : nullptr)
		{
			S->SetAnchors(FAnchors(X1, Y1, X2, Y2));
			S->SetOffsets(FMargin(0.f));
		}
	};
	auto AddMissing = [this, Canvas](TObjectPtr<UButton>& Btn, const TCHAR* Name, const FString& Label) -> bool
	{
		if (Btn)
		{
			return false;
		}
		Btn = FRocketYardUIBuilder::MakeButton(WidgetTree, Name, Label);
		if (UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Btn))
		{
			S->SetZOrder(12);
		}
		if (UTextBlock* Lbl = Cast<UTextBlock>(Btn->GetChildAt(0)))
		{
			Lbl->SetAutoWrapText(false);
		}
		return true;
	};
	if (Btn_Cheat6)
	{
		Btn_Cheat6->SetVisibility(ESlateVisibility::Collapsed); // G-44: a saved panel of 7 cheats; there are 6 now
	}
	const bool bNoRocket = AddMissing(Btn_Action5, TEXT("Btn_Action5"), TEXT("ROKETİ KUR"));
	const bool bNoQuota = AddMissing(Btn_Action6, TEXT("Btn_Action6"), TEXT("KOTAYI DOLDUR"));
	const bool bNoTools = AddMissing(Btn_Action7, TEXT("Btn_Action7"), TEXT("TÜM ALETLER")); // G-150
	if (!bNoRocket && !bNoQuota && !bNoTools)
	{
		return;	// the saved panel has every button: keep its own layout
	}
	Anchor(WidgetTree->FindWidget(TEXT("Txt_SectionActions")), 0.13f, ActionsTitleY1, 0.35f, ActionsTitleY2);
	UButton* FirstRow[] = { Btn_Action0, Btn_Action1, Btn_Action2, Btn_Action7 };
	UButton* SecondRow[] = { Btn_Action3, Btn_Action4, Btn_Action6, Btn_Action5 };
	for (int32 i = 0; i < UE_ARRAY_COUNT(SecondRow); ++i)
	{
		Anchor(FirstRow[i], ActionRowX[i], ActionRow1Y1, ActionRowX[i] + ActionRowWidth, ActionRow1Y2);
		Anchor(SecondRow[i], ActionRowX[i], ActionRow2Y1, ActionRowX[i] + ActionRowWidth, ActionRow2Y2);
	}
	Anchor(Btn_Close, CloseX1, CloseY1, CloseX2, CloseY2);
}

TSharedRef<SWidget> UWBP_AdminPanel::RebuildWidget()
{
	SetIsFocusable(true);
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildDefaultLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_AdminPanel::AddSectionTitle(UVerticalBox* Box, const TCHAR* Name, const TCHAR* Title)
{
	FRocketYardUIBuilder::AddToVBox(Box, FRocketYardUIBuilder::MakeText(WidgetTree, Name, Title, 17, RYStyle::TextMain), 5.f);
}

UUniformGridPanel* UWBP_AdminPanel::AddGrid(UVerticalBox* Box, const TCHAR* Name)
{
	UUniformGridPanel* Grid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), Name);
	Grid->SetSlotPadding(FMargin(4.f));
	FRocketYardUIBuilder::AddToVBox(Box, Grid, 0.f);
	return Grid;
}

UTextBlock* UWBP_AdminPanel::AddGridButton(UUniformGridPanel* Grid, int32 Column, int32 Row, const FString& Name, const FString& Label, TFunction<void()> OnClick)
{
	UButton* Button = FRocketYardUIBuilder::MakeButton(WidgetTree, FName(*Name), Label);

	UAdminPanelClick* Handler = NewObject<UAdminPanelClick>(this);
	Handler->Callback = MoveTemp(OnClick);
	ClickHandlers.Add(Handler);
	Button->OnClicked.AddDynamic(Handler, &UAdminPanelClick::HandleClicked);

	if (UUniformGridSlot* GridSlot = Grid->AddChildToUniformGrid(Button, Row, Column))
	{
		GridSlot->SetHorizontalAlignment(HAlign_Fill);
		GridSlot->SetVerticalAlignment(VAlign_Fill);
	}

	UTextBlock* LabelWidget = Cast<UTextBlock>(Button->GetChildAt(0));
	if (LabelWidget)
	{
		LabelWidget->SetAutoWrapText(false);
	}
	return LabelWidget;
}

void UWBP_AdminPanel::BuildDefaultLayout()
{
	UCanvasPanel* RootCanvas = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass(), TEXT("AdminRootCanvas"));
	WidgetTree->RootWidget = RootCanvas;

	UBorder* Bg = FRocketYardUIBuilder::MakeDarkPanel(WidgetTree, TEXT("AdminPanelBg"));
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(Bg))
	{
		S->SetAnchors(FAnchors(0.10f, 0.05f, 0.90f, 0.95f));
		S->SetOffsets(FMargin(0.f));
	}

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("AdminPanelVBox"));
	Bg->AddChild(Box);

	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_AdminTitle"), TEXT("ADMİN PANELİ"), 22, RYStyle::TextMain);
	Title->SetJustification(ETextJustify::Left);
	// G-16: the title and the close button share the top row, so the actions keep two rows
	UUniformGridPanel* TitleGrid = AddGrid(Box, TEXT("Grid_Title"));
	if (UUniformGridSlot* TitleSlot = TitleGrid->AddChildToUniformGrid(Title, 0, 0))
	{
		TitleSlot->SetVerticalAlignment(VAlign_Center);
	}
	AddGridButton(TitleGrid, 2, 0, TEXT("Btn_Close"), TEXT("[F10] KAPAT"), [this]() { ClosePanel(); });

	AddSectionTitle(Box, TEXT("Txt_SectionMode"), TEXT("OYUN MODU"));
	UUniformGridPanel* ModeGrid = AddGrid(Box, TEXT("Grid_Mode"));
	for (int32 i = 0; i < UE_ARRAY_COUNT(ModeRows); ++i)
	{
		const EAdminGameMode Mode = ModeRows[i].Mode;
		ModeLabels.Add(AddGridButton(ModeGrid, i, 0, FString::Printf(TEXT("Btn_Mode%d"), i), ModeRows[i].Label, [this, Mode]()
		{
			if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
			{
				PC->Server_AdminSetGameMode(Mode);
			}
		}));
	}
	Txt_ModeHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ModeHint"), TEXT(""), 14, RYStyle::TextDim);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ModeHint, 4.f);

	AddSectionTitle(Box, TEXT("Txt_SectionCheats"), TEXT("HİLELER"));
	UUniformGridPanel* CheatGrid = AddGrid(Box, TEXT("Grid_Cheats"));
	for (int32 i = 0; i < UE_ARRAY_COUNT(CheatRows); ++i)
	{
		const EAdminCheat Cheat = CheatRows[i].Cheat;
		CheatLabels.Add(AddGridButton(CheatGrid, i % 2, i / 2, FString::Printf(TEXT("Btn_Cheat%d"), i), CheatRows[i].Label, [this, Cheat]()
		{
			APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>();
			const ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
			if (Prisoner)
			{
				PC->Server_AdminSetCheat(Cheat, !Prisoner->IsAdminCheatToggled(Cheat));
			}
		}));
	}

	AddSectionTitle(Box, TEXT("Txt_SectionActions"), TEXT("İŞLEMLER"));
	UUniformGridPanel* ActionGrid = AddGrid(Box, TEXT("Grid_Actions"));
	UUniformGridPanel* ActionGrid2 = AddGrid(Box, TEXT("Grid_Actions2"));
	auto AddAction = [this](UUniformGridPanel* Grid, int32 Column, int32 Index, const TCHAR* Label, EAdminAction Action)
	{
		return AddGridButton(Grid, Column, 0, FString::Printf(TEXT("Btn_Action%d"), Index), Label, [this, Action]()
		{
			if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
			{
				PC->Server_AdminAction(Action);
			}
		});
	};
	AddAction(ActionGrid, 0, 0, TEXT("STAMINA DOLDUR"), EAdminAction::RefillVitals);
	AddAction(ActionGrid, 1, 1, TEXT("ŞÜPHEYİ SIFIRLA"), EAdminAction::ResetSuspicion);
	AddAction(ActionGrid, 2, 2, TEXT("+$500 VER"), EAdminAction::GiveCash);
	AddAction(ActionGrid, 3, 7, TEXT("TÜM ALETLER"), EAdminAction::GiveTools);
	AddAction(ActionGrid2, 0, 3, TEXT("SONRAKİ FAZ"), EAdminAction::NextPhase);
	Txt_TimeFreeze = AddAction(ActionGrid2, 1, 4, TEXT("ZAMANI DURDUR"), EAdminAction::ToggleTimeFreeze);
	AddAction(ActionGrid2, 2, 6, TEXT("KOTAYI DOLDUR"), EAdminAction::CompleteQuota);
	AddAction(ActionGrid2, 3, 5, TEXT("ROKETİ KUR"), EAdminAction::CompleteRocket);

	RefreshState();
}

void UWBP_AdminPanel::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	Super::NativeTick(MyGeometry, InDeltaTime);
	RefreshState();
}

void UWBP_AdminPanel::RefreshState()
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	if (!Prisoner)
	{
		return;
	}

	for (int32 i = 0; i < ModeLabels.Num(); ++i)
	{
		const bool bActive = Prisoner->GetAdminGameMode() == ModeRows[i].Mode;
		if (ModeLabels[i])
		{
			ModeLabels[i]->SetColorAndOpacity(FSlateColor(bActive ? RYStyle::Good : RYStyle::TextMain));
		}
		if (bActive && Txt_ModeHint)
		{
			Txt_ModeHint->SetText(FText::FromString(ModeRows[i].Hint));
		}
	}

	for (int32 i = 0; i < CheatLabels.Num(); ++i)
	{
		if (!CheatLabels[i])
		{
			continue;
		}
		const EAdminCheat Cheat = CheatRows[i].Cheat;
		const bool bToggled = Prisoner->IsAdminCheatToggled(Cheat);
		const bool bActive = Prisoner->HasAdminCheat(Cheat);
		const TCHAR* State = bToggled ? TEXT("AÇIK") : (bActive ? TEXT("AÇIK (MOD)") : TEXT("KAPALI"));
		CheatLabels[i]->SetText(FText::FromString(FString::Printf(TEXT("%s: %s"), CheatRows[i].Label, State)));
		CheatLabels[i]->SetColorAndOpacity(FSlateColor(bActive ? RYStyle::Good : RYStyle::TextMain));
	}

	// G-104: from the replicated state; a guest has no game mode
	const AGS_IslandState* GS = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	if (GS && Txt_TimeFreeze)
	{
		Txt_TimeFreeze->SetText(FText::FromString(GS->bPhaseTimerFrozen ? TEXT("ZAMANI BAŞLAT") : TEXT("ZAMANI DURDUR")));
		Txt_TimeFreeze->SetColorAndOpacity(FSlateColor(GS->bPhaseTimerFrozen ? RYStyle::Good : RYStyle::TextMain));
	}
}

FReply UWBP_AdminPanel::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::F10 || InKeyEvent.GetKey() == EKeys::Escape)
	{
		ClosePanel();
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_AdminPanel::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	// Clicking next to a button must not take keyboard focus away, or F10 would stop closing the panel
	return FReply::Handled().SetUserFocus(TakeWidget(), EFocusCause::Mouse);
}

void UWBP_AdminPanel::ClosePanel()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, this);
	}
	RemoveFromParent();
}

void UWBP_AdminPanel::CloseWindow(ERYWindowCloseReason Reason)
{
	ClosePanel();
}
