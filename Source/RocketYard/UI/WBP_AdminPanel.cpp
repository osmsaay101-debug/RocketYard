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
#include "Core/GM_PrisonIsland.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Player/CH_Prisoner.h"

namespace
{
	// Colours are written as sRGB hex and converted: FLinearColor takes linear values, so passing the hex
	// fractions straight in washed the panel out to a light grey-blue (G-13)
	const FLinearColor Col_Idle = FLinearColor(FColor(0xF1, 0xF5, 0xF9));          // #f1f5f9
	const FLinearColor Col_Active = FLinearColor(FColor(0x4A, 0xDE, 0x80));        // #4ade80
	const FLinearColor Col_Header = FLinearColor(FColor(0xF1, 0xF5, 0xF9));        // #f1f5f9
	const FLinearColor Col_Hint = FLinearColor(FColor(0xA8, 0xB6, 0xC8));          // #a8b6c8
	const FLinearColor Col_PanelBg = FLinearColor(FColor(0x1E, 0x29, 0x3B, 0xF5)); // #1e293b
	const FLinearColor Col_PanelBorder = FLinearColor(FColor(0x47, 0x55, 0x69));   // #475569
	const FLinearColor Col_BtnBg = FLinearColor(FColor(0x33, 0x41, 0x55));         // #334155

	struct FModeRow { EAdminGameMode Mode; const TCHAR* Label; const TCHAR* Hint; };
	const FModeRow ModeRows[] = {
		{ EAdminGameMode::Normal,    TEXT("NORMAL"),   TEXT("Normal oyun kurallari.") },
		{ EAdminGameMode::Creative,  TEXT("YARATICI"), TEXT("Ucarsin, can / stamina / oksijen azalmaz. [SPACE] yuksel, [CTRL] alcal, [SHIFT] hizlan.") },
		{ EAdminGameMode::Spectator, TEXT("IZLEYICI"), TEXT("Duvarlardan gecersin, kimse seni goremez, esya kullanamazsin. [SPACE] yuksel, [CTRL] alcal.") },
	};

	struct FCheatRow { EAdminCheat Cheat; const TCHAR* Label; };
	const FCheatRow CheatRows[] = {
		{ EAdminCheat::GodMode,         TEXT("CAN GITMESIN") },
		{ EAdminCheat::InfiniteStamina, TEXT("STAMINA BITMESIN") },
		{ EAdminCheat::TaserImmunity,   TEXT("ELEKTROSOK ETKILEMESIN") },
		{ EAdminCheat::InfiniteOxygen,  TEXT("OKSIJEN BITMESIN") },
		{ EAdminCheat::NoSuspicion,     TEXT("SUPHE ARTMASIN") },
		{ EAdminCheat::DoubleSpeed,     TEXT("2X HIZ") },
		{ EAdminCheat::InfiniteItems,   TEXT("TUM ESYALAR SINIRSIZ") },
	};

	// Designer layout rows (anchor Y) of the actions block, below the 4th cheat row (G-13)
	constexpr float CheatRow4Y1 = 0.65f, CheatRow4Y2 = 0.72f;
	constexpr float ActionsTitleY1 = 0.73f, ActionsTitleY2 = 0.77f;
	constexpr float ActionRow1Y1 = 0.78f, ActionRow1Y2 = 0.85f;
	constexpr float ActionRow2Y1 = 0.86f, ActionRow2Y2 = 0.93f;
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
	Bg->SetBrushColor(Col_PanelBg);
	Place(Bg, 0.10f, 0.05f, 0.90f, 0.95f, 2);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_AdminTitle"), TEXT("ADMIN PANELI"), 20, Col_Header), 0.13f, 0.07f, 0.45f, 0.14f, 10);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionMode"), TEXT("OYUN MODU"), 13, Col_Header), 0.13f, 0.15f, 0.35f, 0.20f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode0"), TEXT("NORMAL"), Col_BtnBg), 0.13f, 0.21f, 0.36f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode1"), TEXT("YARATICI"), Col_BtnBg), 0.38f, 0.21f, 0.61f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Mode2"), TEXT("IZLEYICI"), Col_BtnBg), 0.63f, 0.21f, 0.87f, 0.28f, 12);
	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_ModeHint"), TEXT("Normal oyun kurallari."), 11, Col_Hint), 0.13f, 0.29f, 0.87f, 0.34f, 10);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionCheats"), TEXT("HILELER"), 13, Col_Header), 0.13f, 0.35f, 0.35f, 0.40f, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat0"), TEXT("CAN GITMESIN"), Col_BtnBg), 0.13f, 0.41f, 0.49f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat1"), TEXT("STAMINA BITMESIN"), Col_BtnBg), 0.51f, 0.41f, 0.87f, 0.48f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat2"), TEXT("ELEKTROSOK ETKILEMESIN"), Col_BtnBg), 0.13f, 0.49f, 0.49f, 0.56f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat3"), TEXT("OKSIJEN BITMESIN"), Col_BtnBg), 0.51f, 0.49f, 0.87f, 0.56f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat4"), TEXT("SUPHE ARTMASIN"), Col_BtnBg), 0.13f, 0.57f, 0.49f, 0.64f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat5"), TEXT("2X HIZ"), Col_BtnBg), 0.51f, 0.57f, 0.87f, 0.64f, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Cheat6"), TEXT("TUM ESYALAR SINIRSIZ"), Col_BtnBg), 0.13f, CheatRow4Y1, 0.49f, CheatRow4Y2, 12);

	Place(FRocketYardUIBuilder::MakeText(WT, TEXT("Txt_SectionActions"), TEXT("ISLEMLER"), 13, Col_Header), 0.13f, ActionsTitleY1, 0.35f, ActionsTitleY2, 10);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action0"), TEXT("CANI DOLDUR"), Col_BtnBg), 0.13f, ActionRow1Y1, 0.36f, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action1"), TEXT("SUPHEYI SIFIRLA"), Col_BtnBg), 0.38f, ActionRow1Y1, 0.61f, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action2"), TEXT("+$500 VER"), Col_BtnBg), 0.63f, ActionRow1Y1, 0.87f, ActionRow1Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action3"), TEXT("SONRAKI FAZ"), Col_BtnBg), 0.13f, ActionRow2Y1, 0.36f, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action4"), TEXT("ZAMANI DURDUR"), Col_BtnBg), 0.38f, ActionRow2Y1, 0.61f, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Action5"), TEXT("ROKETI KUR"), Col_BtnBg), 0.63f, ActionRow2Y1, 0.87f, ActionRow2Y2, 12);
	Place(FRocketYardUIBuilder::MakeButton(WT, TEXT("Btn_Close"), TEXT("[F10] KAPAT"), Col_BtnBg), CloseX1, CloseY1, CloseX2, CloseY2, 12);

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
			Bg->SetBrushColor(Col_PanelBg);
		}
		WidgetTree->ForEachWidget([](UWidget* W)
		{
			if (UButton* Btn = Cast<UButton>(W))
			{
				FRocketYardUIBuilder::ApplyCustomButtonTheme(Btn);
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

		UButton* CheatBtns[] = { Btn_Cheat0, Btn_Cheat1, Btn_Cheat2, Btn_Cheat3, Btn_Cheat4, Btn_Cheat5, Btn_Cheat6 };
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

		UButton* ActBtns[6] = { Btn_Action0, Btn_Action1, Btn_Action2, Btn_Action3, Btn_Action4, Btn_Action5 };
		const EAdminAction Acts[6] = { EAdminAction::RefillVitals, EAdminAction::ResetSuspicion, EAdminAction::GiveCash, EAdminAction::NextPhase,
			EAdminAction::ToggleTimeFreeze, EAdminAction::CompleteRocket };
		for (int32 i = 0; i < 6; ++i)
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
		Btn = FRocketYardUIBuilder::MakeButton(WidgetTree, Name, Label, Col_BtnBg);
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
	const bool bAddedCheat = AddMissing(Btn_Cheat6, TEXT("Btn_Cheat6"), CheatRows[6].Label);
	const bool bAddedRocket = AddMissing(Btn_Action5, TEXT("Btn_Action5"), TEXT("ROKETI KUR"));
	if (!bAddedCheat && !bAddedRocket)
	{
		return;	// the saved panel has every button: keep its own layout
	}
	Anchor(Btn_Cheat6, 0.13f, CheatRow4Y1, 0.49f, CheatRow4Y2);
	if (UTextBlock* Label = Cast<UTextBlock>(Btn_Cheat6->GetChildAt(0)))
	{
		Label->SetAutoWrapText(false);
	}
	Anchor(WidgetTree->FindWidget(TEXT("Txt_SectionActions")), 0.13f, ActionsTitleY1, 0.35f, ActionsTitleY2);
	Anchor(Btn_Action0, 0.13f, ActionRow1Y1, 0.36f, ActionRow1Y2);
	Anchor(Btn_Action1, 0.38f, ActionRow1Y1, 0.61f, ActionRow1Y2);
	Anchor(Btn_Action2, 0.63f, ActionRow1Y1, 0.87f, ActionRow1Y2);
	Anchor(Btn_Action3, 0.13f, ActionRow2Y1, 0.36f, ActionRow2Y2);
	Anchor(Btn_Action4, 0.38f, ActionRow2Y1, 0.61f, ActionRow2Y2);
	Anchor(Btn_Action5, 0.63f, ActionRow2Y1, 0.87f, ActionRow2Y2);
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
	FRocketYardUIBuilder::AddToVBox(Box, FRocketYardUIBuilder::MakeText(WidgetTree, Name, Title, 17, Col_Header), 5.f);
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
	UButton* Button = FRocketYardUIBuilder::MakeButton(WidgetTree, FName(*Name), Label, Col_BtnBg);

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

	UBorder* Border = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("AdminPanelBorder"));
	Border->SetBrushColor(Col_PanelBorder);
	Border->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* S = RootCanvas->AddChildToCanvas(Border))
	{
		S->SetAnchors(FAnchors(0.10f, 0.05f, 0.90f, 0.95f));
		S->SetOffsets(FMargin(0.f));
	}

	UBorder* Bg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("AdminPanelBg"));
	Bg->SetBrushColor(Col_PanelBg);
	Bg->SetPadding(FMargin(28.f, 22.f));
	Border->AddChild(Bg);

	UVerticalBox* Box = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("AdminPanelVBox"));
	Bg->AddChild(Box);

	UTextBlock* Title = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_AdminTitle"), TEXT("ADMIN PANELI"), 22, Col_Header);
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
	Txt_ModeHint = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ModeHint"), TEXT(""), 14, Col_Hint);
	FRocketYardUIBuilder::AddToVBox(Box, Txt_ModeHint, 4.f);

	AddSectionTitle(Box, TEXT("Txt_SectionCheats"), TEXT("HILELER"));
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

	AddSectionTitle(Box, TEXT("Txt_SectionActions"), TEXT("ISLEMLER"));
	UUniformGridPanel* ActionGrid = AddGrid(Box, TEXT("Grid_Actions"));
	auto AddAction = [this, ActionGrid](int32 Index, const TCHAR* Label, EAdminAction Action)
	{
		return AddGridButton(ActionGrid, Index % 3, Index / 3, FString::Printf(TEXT("Btn_Action%d"), Index), Label, [this, Action]()
		{
			if (APC_PrisonerController_K2* PC = GetOwningPlayer<APC_PrisonerController_K2>())
			{
				PC->Server_AdminAction(Action);
			}
		});
	};
	AddAction(0, TEXT("CANI DOLDUR"), EAdminAction::RefillVitals);
	AddAction(1, TEXT("SUPHEYI SIFIRLA"), EAdminAction::ResetSuspicion);
	AddAction(2, TEXT("+$500 VER"), EAdminAction::GiveCash);
	AddAction(3, TEXT("SONRAKI FAZ"), EAdminAction::NextPhase);
	Txt_TimeFreeze = AddAction(4, TEXT("ZAMANI DURDUR"), EAdminAction::ToggleTimeFreeze);
	AddAction(5, TEXT("ROKETI KUR"), EAdminAction::CompleteRocket);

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
			ModeLabels[i]->SetColorAndOpacity(FSlateColor(bActive ? Col_Active : Col_Idle));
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
		const TCHAR* State = bToggled ? TEXT("ACIK") : (bActive ? TEXT("ACIK (MOD)") : TEXT("KAPALI"));
		CheatLabels[i]->SetText(FText::FromString(FString::Printf(TEXT("%s: %s"), CheatRows[i].Label, State)));
		CheatLabels[i]->SetColorAndOpacity(FSlateColor(bActive ? Col_Active : Col_Idle));
	}

	const AGM_PrisonIsland* GM = GetWorld() ? GetWorld()->GetAuthGameMode<AGM_PrisonIsland>() : nullptr;
	if (GM && Txt_TimeFreeze)
	{
		Txt_TimeFreeze->SetText(FText::FromString(GM->bPhaseTimerFrozen ? TEXT("ZAMANI BASLAT") : TEXT("ZAMANI DURDUR")));
		Txt_TimeFreeze->SetColorAndOpacity(FSlateColor(GM->bPhaseTimerFrozen ? Col_Active : Col_Idle));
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
