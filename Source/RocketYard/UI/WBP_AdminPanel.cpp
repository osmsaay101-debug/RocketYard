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
	const FLinearColor Col_Idle(0.945f, 0.961f, 0.976f, 1.f);   // #f1f5f9
	const FLinearColor Col_Active(0.30f, 0.95f, 0.45f, 1.f);
	const FLinearColor Col_Header(0.945f, 0.961f, 0.976f, 1.f); // #f1f5f9
	const FLinearColor Col_Hint(0.68f, 0.74f, 0.80f, 1.f);
	const FLinearColor Col_PanelBg(0.118f, 0.161f, 0.231f, 0.96f); // #1e293b
	const FLinearColor Col_PanelBorder(0.278f, 0.333f, 0.412f, 1.f); // #475569
	const FLinearColor Col_BtnBg(0.200f, 0.255f, 0.333f, 1.f); // #334155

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
	};
}

void UAdminPanelClick::HandleClicked()
{
	if (Callback)
	{
		Callback();
	}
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
	FRocketYardUIBuilder::AddToVBox(Box, Title, 8.f);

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
	AddGridButton(ActionGrid, 2, 1, TEXT("Btn_Close"), TEXT("[F10] KAPAT"), [this]() { ClosePanel(); });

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
		PC->SetInputMode(FInputModeGameOnly());
		PC->SetShowMouseCursor(false);
	}
	RemoveFromParent();
}
