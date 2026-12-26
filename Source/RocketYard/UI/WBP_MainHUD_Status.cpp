// HUD_Status: cash, day/phase/time, daily quota, crosshair, work progress, warning stamp, interaction card
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Engine/DataTable.h"
#include "Escape/RocketSiteBase.h"
#include "UI/RYScrapStyle.h"

namespace
{
	// G-121: the quota bar, in the HUD's own units (the screen is 1080 of them high)
	constexpr float QuotaBarWidth = 528.f;
	constexpr float QuotaBarMinWidth = 400.f; // four times an icon and "99 / 99"
	constexpr float QuotaBarMargin = 26.f;    // to the right edge
	constexpr float QuotaBarGap = 16.f;       // to the tool dock
}

void UWBP_MainHUDBase::BuildLayout_StatusTop(UCanvasPanel* Canvas)
{
	auto LoadCHUD = [](const TCHAR* Name) -> UTexture2D*
	{
		return LoadObject<UTexture2D>(nullptr, *FString::Printf(TEXT("/Game/UI/CustomHUD/%s.%s"), Name, Name));
	};
	UTexture2D* Tex_CashIcon = LoadCHUD(TEXT("T_CHUD_IconCash"));
	UTexture2D* Tex_WoodIc   = LoadCHUD(TEXT("T_CHUD_IconWood"));
	UTexture2D* Tex_StoneIc  = LoadCHUD(TEXT("T_CHUD_IconStone"));
	UTexture2D* Tex_HayIc    = LoadCHUD(TEXT("T_CHUD_IconHay"));
	UTexture2D* Tex_FishIc   = LoadCHUD(TEXT("T_CHUD_IconFish"));

	// =========================================================================
	// 2A. TOP-LEFT: GREY CASH BOX (19, 27, 247x87) WITH MONEY POUCH + TEXT
	// =========================================================================
	USizeBox* CashBoxSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudCashBoxSize"));
	CashBox = CashBoxSize;
	CashBoxSize->SetWidthOverride(340.f);
	CashBoxSize->SetHeightOverride(87.f);
	if (UCanvasPanelSlot* CS = Canvas->AddChildToCanvas(CashBoxSize))
	{
		CS->SetAnchors(FAnchors(0.f, 0.f, 0.f, 0.f));
		CS->SetPosition(FVector2D(19.f, 27.f));
		CS->SetAutoSize(true);
	}
	UOverlay* CashOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HudCashOv"));
	CashBoxSize->AddChild(CashOv);
	if (UOverlaySlot* OS = CashOv->AddChildToOverlay(MakePanelBg(WidgetTree, TEXT("HudCashBgImg"))))
	{
		OS->SetHorizontalAlignment(HAlign_Fill);
		OS->SetVerticalAlignment(VAlign_Fill);
	}
	UHorizontalBox* CashRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudCashRow"));
	if (UOverlaySlot* OS = CashOv->AddChildToOverlay(CashRow))
	{
		OS->SetHorizontalAlignment(HAlign_Center);
		OS->SetVerticalAlignment(VAlign_Center);
		OS->SetPadding(FMargin(12.f, 6.f));
	}
	if (Tex_CashIcon)
	{
		UImage* CashIc = MakeTexImage(WidgetTree, TEXT("HudCashIcon"), Tex_CashIcon, FVector2D(38.f, 46.f));
		if (UHorizontalBoxSlot* HS = CashRow->AddChildToHorizontalBox(CashIc))
		{
			HS->SetVerticalAlignment(VAlign_Center);
			HS->SetPadding(FMargin(0.f, 0.f, 10.f, 0.f));
		}
	}
	Txt_HudCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HudCash"), TEXT("CEP: $0  |  KASA: $0"), 15, RYStyle::TextMain);
	Txt_HudCash->SetJustification(ETextJustify::Center);
	Txt_HudCash->SetAutoWrapText(false);
	if (UHorizontalBoxSlot* HS = CashRow->AddChildToHorizontalBox(Txt_HudCash))
	{
		HS->SetVerticalAlignment(VAlign_Center);
	}
	Txt_SuspicionLabel = nullptr;

	// =========================================================================
	// 2B. TOP-CENTER: CLEAN TEXT-ONLY DAY & TIME (hasBg=false, borderWidth=0)
	// =========================================================================
	UHorizontalBox* UnifiedTopRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UnifiedTopRow"));
	TableHidden.Add(UnifiedTopRow);
	if (UCanvasPanelSlot* TCS = Canvas->AddChildToCanvas(UnifiedTopRow))
	{
		TCS->SetAnchors(FAnchors(0.50f, 0.03f, 0.50f, 0.03f));
		TCS->SetAlignment(FVector2D(0.5f, 0.f));
		TCS->SetAutoSize(true);
	}
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GÜN 1"), 16, RYStyle::TextMain);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_DayNumber))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep1 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe1"), TEXT("  |  "), 16, RYStyle::TextDim);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep1))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 16, RYStyle::TextMain);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_PhaseTimer))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	// F2-02: phase name between the day and the timer ("GUN 1 | GUNDUZ | 11:32")
	UnifiedTopRow->RemoveChild(Txt_PhaseTimer);
	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT("GÜNDÜZ"), 16, Col_MustardGold);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_PhaseName))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep2 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe2"), TEXT("  |  "), 16, RYStyle::TextDim);
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep2))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_PhaseTimer))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	// The row is auto-sized: wrapping made "GUN 1" break into two lines
	for (UTextBlock* T : { Txt_DayNumber.Get(), PipeSep1, Txt_PhaseName.Get(), PipeSep2, Txt_PhaseTimer.Get() })
	{
		if (T)
		{
			T->SetAutoWrapText(false);
		}
	}

	// =========================================================================
	// 2C. BOTTOM-RIGHT: 4-SLOT SEGMENTED GREY QUOTA BAR (528x57), one slot for each row of DT_DailyQuotas (G-88)
	// =========================================================================
	USizeBox* QuotaBarSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudQuotaBarSize"));
	QuotaBarBox = QuotaBarSize;
	TableHidden.Add(QuotaBarSize);
	QuotaBarSize->SetWidthOverride(QuotaBarWidth); // FitQuotaBar makes it narrower where the tools need the room
	QuotaBarSize->SetHeightOverride(57.f);
	if (UCanvasPanelSlot* QS = Canvas->AddChildToCanvas(QuotaBarSize))
	{
		QS->SetAnchors(FAnchors(1.f, 1.f, 1.f, 1.f));
		QS->SetAlignment(FVector2D(1.f, 1.f));
		QS->SetPosition(FVector2D(-QuotaBarMargin, -39.f));
		QS->SetAutoSize(true);
	}
	UOverlay* QuotaOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("HudQuotaOv"));
	QuotaBarSize->AddChild(QuotaOv);
	if (UOverlaySlot* OS = QuotaOv->AddChildToOverlay(MakePanelBg(WidgetTree, TEXT("HudQuotaBgImg"))))
	{
		OS->SetHorizontalAlignment(HAlign_Fill);
		OS->SetVerticalAlignment(VAlign_Fill);
	}
	UHorizontalBox* QuotaSlotsRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("HudQuotaSlotsRow"));
	if (UOverlaySlot* OS = QuotaOv->AddChildToOverlay(QuotaSlotsRow))
	{
		OS->SetHorizontalAlignment(HAlign_Fill);
		OS->SetVerticalAlignment(VAlign_Center);
		OS->SetPadding(FMargin(0.f, 4.f)); // the cells lie between the drawn dividers
	}

	auto AddQuotaCell = [&](UTexture2D* IcTex, const TCHAR* TxtName, const TCHAR* DefStr, FName QuotaId)
	{
		UHorizontalBox* Cell = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("%s_Cell"), TxtName));
		if (UHorizontalBoxSlot* HS = QuotaSlotsRow->AddChildToHorizontalBox(Cell))
		{
			HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			HS->SetHorizontalAlignment(HAlign_Center);
			HS->SetVerticalAlignment(VAlign_Center);
		}
		if (IcTex)
		{
			UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("%s_Ic"), TxtName), IcTex, FVector2D(30.f, 30.f));
			if (UHorizontalBoxSlot* CS = Cell->AddChildToHorizontalBox(Ic))
			{
				CS->SetVerticalAlignment(VAlign_Center);
				CS->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
			}
		}
		UTextBlock* ValTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TxtName, DefStr, 13, RYStyle::TextMain);
		ValTxt->SetAutoWrapText(false);
		if (UHorizontalBoxSlot* CS = Cell->AddChildToHorizontalBox(ValTxt))
		{
			CS->SetVerticalAlignment(VAlign_Center);
		}
		QuotaRowBars.Add(nullptr);
		QuotaRowValues.Add(ValTxt);
		QuotaRowIds.Add(QuotaId);
	};

	QuotaRowsBox = nullptr;
	QuotaRowBars.Empty();
	QuotaRowValues.Empty();
	QuotaRowIds.Empty();
	AddQuotaCell(Tex_WoodIc,  TEXT("Txt_QuotaWood"),  TEXT("0/0"), FName("Wood"));
	AddQuotaCell(Tex_StoneIc, TEXT("Txt_QuotaStone"), TEXT("0/0"), FName("Stone"));
	AddQuotaCell(Tex_HayIc,   TEXT("Txt_QuotaHay"),   TEXT("0/0"), FName("Hay"));
	AddQuotaCell(Tex_FishIc,  TEXT("Txt_QuotaFish"),  TEXT("0/0"), FName("Fish"));
	Txt_ActiveNightBoat = nullptr;
	Txt_RocketStage = nullptr;
	Bar_RocketProgress = nullptr;
	Txt_RocketNext = nullptr;

	if (!RocketPartsTable)
	{
		RocketPartsTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RocketParts.DT_RocketParts"));
	}
}

void UWBP_MainHUDBase::BuildLayout_CenterPrompts(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 3. CENTER: CROSSHAIR DOT + HOW FAR THE STONE IN FRONT IS + WARNING STAMP
	//    + THE STRIP WITH THE KEY TO PRESS, BELOW THEM OVER THE HOTBAR (G-154: RYScrapStyle)
	// =========================================================================
	CrosshairDot = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("CrosshairDot"));
	CrosshairDot->SetBrushColor(FLinearColor(1.f, 1.f, 1.f, 0.90f));
	if (UCanvasPanelSlot* DotSlot = Canvas->AddChildToCanvas(CrosshairDot))
	{
		DotSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		DotSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		DotSlot->SetPosition(FVector2D(0.f, 0.f));
		DotSlot->SetSize(FVector2D(5.f, 5.f));
	}

	// 3A. How far the work in front of him is: its name and marks on a scrap of cardboard under the crosshair
	UBorder* WorkScrap = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("RadialProgressRoot"));
	WorkScrap->SetBrush(RYScrap::CardStrip());
	WorkScrap->SetPadding(FMargin(20.f, 7.f, 20.f, 10.f));
	WorkScrap->SetRenderTransformPivot(FVector2D(0.5f, 0.f));
	WorkScrap->SetVisibility(ESlateVisibility::Collapsed);
	RadialProgressRoot = WorkScrap;
	if (UCanvasPanelSlot* RadSlot = Canvas->AddChildToCanvas(WorkScrap))
	{
		RadSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		RadSlot->SetAlignment(FVector2D(0.5f, 0.f));
		RadSlot->SetPosition(FVector2D(0.f, 46.f));
		RadSlot->SetAutoSize(true);
		RadSlot->SetZOrder(15);
	}
	UHorizontalBox* WorkRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("WorkRow"));
	WorkScrap->SetContent(WorkRow);
	Txt_RadialProgressLabel = RYScrap::Text(WidgetTree, TEXT("Txt_RadialProgressLabel"), 18);
	if (UHorizontalBoxSlot* S = WorkRow->AddChildToHorizontalBox(Txt_RadialProgressLabel))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	WorkTally.Build(WidgetTree, TEXT("WorkTally"), 27.f, RYScrap::Ink);
	if (UHorizontalBoxSlot* S = WorkRow->AddChildToHorizontalBox(WorkTally.Root))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(12.f, 0.f, 0.f, 0.f));
	}
	USizeBox* WorkBar = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("WorkBar"));
	WorkBar->SetWidthOverride(130.f);
	WorkBar->SetHeightOverride(16.f);
	WorkBarRoot = WorkBar;
	if (UHorizontalBoxSlot* S = WorkRow->AddChildToHorizontalBox(WorkBar))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(12.f, 0.f, 0.f, 0.f));
	}
	UBorder* WorkGroove = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("WorkGroove"));
	WorkGroove->SetBrush(RYScrap::Groove());
	WorkGroove->SetPadding(FMargin(0.f, 1.f));
	WorkBar->SetContent(WorkGroove);
	WorkFill = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("WorkFill"));
	WorkFill->SetBrush(RYScrap::Paint());
	WorkFill->SetBrushColor(RYScrap::Turquoise);
	WorkFill->SetRenderTransformPivot(FVector2D(0.f, 0.5f));
	WorkGroove->SetContent(WorkFill);

	// 3B. Warning stamp below the crosshair: red paint
	Txt_HazardStamp = RYScrap::Text(WidgetTree, TEXT("Txt_HazardStamp"), 21, RYScrap::Cream);
	Txt_HazardStamp->SetText(FText::FromString(TEXT("GİRİLMEZ")));
	Txt_HazardStamp->SetJustification(ETextJustify::Center);
	UOverlay* HazardStamp = WrapInPanel(TEXT("HazardStamp"), Txt_HazardStamp, FMargin(34.f, 7.f, 38.f, 10.f), RYStyle::Bad);
	if (UImage* Bg = Cast<UImage>(HazardStamp->GetChildAt(0)))
	{
		Bg->SetBrush(RYScrap::Paint());
		Bg->SetColorAndOpacity(RYScrap::Red);
	}
	HazardStamp->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	HazardStamp->SetRenderTransformAngle(-1.5f);
	HazardStamp->SetVisibility(ESlateVisibility::Collapsed);
	HazardStampRoot = HazardStamp;
	if (UCanvasPanelSlot* HazSlot = Canvas->AddChildToCanvas(HazardStamp))
	{
		HazSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		HazSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		HazSlot->SetPosition(FVector2D(0.f, 118.f));
		HazSlot->SetAutoSize(true);
		HazSlot->SetZOrder(25);
	}

	// 3C. Prompt strip over the hotbar: one line, the middle of the view stays free (G-114)
	UVerticalBox* InteractCardVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InteractCardVBox"));

	UHorizontalBox* InteractTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, InteractTitleRow, 0.f, HAlign_Center);

	// The key to press (its letter comes with the prompt)
	USizeBox* KeyEBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("KeyEBox"));
	KeyEBox->SetMinDesiredWidth(34.f);
	KeyEBox->SetHeightOverride(31.f);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(KeyEBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 9.f, 0.f));
	}
	UBorder* KeyCap = RYScrap::KeyTag(WidgetTree, TEXT("KeycapE"), TEXT("E"), 14);
	KeyEBox->AddChild(KeyCap);
	InteractKeyBox = KeyEBox;
	Txt_InteractKeyLabel = Cast<UTextBlock>(KeyCap->GetContent());

	Txt_InteractPrompt = RYScrap::Text(WidgetTree, TEXT("Txt_InteractPrompt"), 20);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(Txt_InteractPrompt))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Material Cost Row for Shoring Frames (Wood + MetalSupport + Tallow — 3D-shaded icons!)
	UHorizontalBox* MatRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractMatRow"));
	MatRow->SetVisibility(ESlateVisibility::Collapsed);
	InteractMatRow = MatRow;
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(MatRow))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(16.f, 0.f, 0.f, 0.f));
	}

	auto AddMatCostBadge = [&](const FString& Tag, UTexture2D* IconTex, TObjectPtr<UTextBlock>& OutTxt, float RightPad)
	{
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("CardMatIc_%s"), *Tag), IconTex, FVector2D(26.f, 26.f));
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(Ic))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, 5.f, 0.f));
		}
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("CardMatVal_%s"), *Tag), TEXT("0/0"), 14, RYScrap::Ink);
		OutTxt->SetFont(RYScrap::BodyFont(19));
		OutTxt->SetShadowOffset(FVector2D::ZeroVector);
		OutTxt->SetAutoWrapText(false);
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(OutTxt))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, RightPad, 0.f));
		}
	};
	AddMatCostBadge(TEXT("Wood"),   Tex_IconWood,         Txt_InteractWood,   12.f);
	AddMatCostBadge(TEXT("Metal"),  Tex_IconMetalSupport, Txt_InteractMetal,  12.f);
	AddMatCostBadge(TEXT("Tallow"), Tex_IconTallow,       Txt_InteractTallow,  0.f);

	Txt_FishWeight = RYScrap::Text(WidgetTree, TEXT("Txt_FishWeight"), 14, RYScrap::InkDim);
	Txt_FishWeight->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Txt_FishWeight, 1.f, HAlign_Center);

	Bar_InteractProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_InteractProgress"), Col_CashGreen, 0.f);
	Bar_InteractProgress->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Bar_InteractProgress, 3.f);

	UOverlay* InteractCard = WrapInPanel(TEXT("InteractCard"), InteractCardVBox, FMargin(18.f, 9.f, 22.f, 8.f));
	if (UImage* Glass = Cast<UImage>(InteractCard->GetChildAt(0)))
	{
		Glass->SetBrush(RYScrap::CardStrip());
	}
	InteractCard->SetVisibility(ESlateVisibility::Collapsed);
	InteractCardRoot = InteractCard;
	if (UCanvasPanelSlot* CardSlot = Canvas->AddChildToCanvas(InteractCard))
	{
		CardSlot->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		CardSlot->SetAlignment(FVector2D(0.5f, 1.f));
		// The hotbar reaches up to 131, the loot pop-up beside it to 164 at its highest
		CardSlot->SetPosition(FVector2D(0.f, -170.f));
		CardSlot->SetAutoSize(true);
		CardSlot->SetZOrder(20);
	}
}

void UWBP_MainHUDBase::HandlePhaseChanged(EDayPhase NewPhase)
{
	LastHudPhase = NewPhase;
	RefreshNightBoatLine();
	if (!Txt_PhaseName)
	{
		return;
	}

	FString PhaseLabel;
	FLinearColor PhaseColor = Col_MustardGold;
	switch (NewPhase)
	{
	case EDayPhase::Day:
		PhaseLabel = CachedIslandState.IsValid() && CachedIslandState->IsPreGame() ? TEXT("HAZIRLIK") : TEXT("GÜNDÜZ"); // G-170
		break;
	case EDayPhase::EveningBridgeCheck:
		PhaseLabel = TEXT("AKŞAM KONTROLÜ");
		PhaseColor = Col_ScrapOrange;
		break;
	case EDayPhase::Night:
		PhaseLabel = TEXT("GECE");
		PhaseColor = RYStyle::Air;
		break;
	default:
		PhaseLabel = TEXT("FAZ");
		break;
	}
	Txt_PhaseName->SetText(FText::FromString(PhaseLabel));
	Txt_PhaseName->SetColorAndOpacity(FSlateColor(PhaseColor));
}

void UWBP_MainHUDBase::FitQuotaBar(float ScreenWidth)
{
	if (!ToolDockRow || !QuotaBarBox || ScreenWidth <= 0.f)
	{
		return;
	}
	// what the dock leaves free between itself and the right edge; the dock grows with every tool that is bought
	const float Room = (ScreenWidth - ToolDockRow->GetDesiredSize().X) * 0.5f - QuotaBarMargin - QuotaBarGap;
	const float Width = FMath::Clamp(FMath::FloorToFloat(Room), QuotaBarMinWidth, QuotaBarWidth);
	if (Width != QuotaBarBox->GetWidthOverride())
	{
		QuotaBarBox->SetWidthOverride(Width);
	}
}

void UWBP_MainHUDBase::RebuildQuotaRows(const TArray<FResourceQuotaEntry>& Quotas)
{
	if (!QuotaRowsBox || !WidgetTree)
	{
		return;
	}

	QuotaRowsBox->ClearChildren();
	QuotaRowBars.Empty();
	QuotaRowValues.Empty();
	QuotaRowIds.Empty();

	for (int32 i = 0; i < Quotas.Num(); ++i)
	{
		const FResourceQuotaEntry& Entry = Quotas[i];
		const FString Tag = Entry.ResourceId.ToString();

		UHorizontalBox* Row = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("QuotaRow_%s"), *Tag));

		USizeBox* LabelBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("QuotaLabelBox_%s"), *Tag));
		LabelBox->SetWidthOverride(70.f);
		UTextBlock* Label = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_QuotaLabel_%s"), *Tag), Entry.DisplayName.ToString(), 11, RYStyle::TextDim);
		LabelBox->AddChild(Label);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(LabelBox))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}

		USizeBox* BarBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("QuotaBarBox_%s"), *Tag));
		BarBox->SetHeightOverride(10.f);
		UProgressBar* Bar = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("Bar_Quota_%s"), *Tag), Col_CashGreen, 0.f);
		BarBox->AddChild(Bar);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(BarBox))
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
			S->SetVerticalAlignment(VAlign_Center);
		}

		USizeBox* ValueBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("QuotaValueBox_%s"), *Tag));
		ValueBox->SetWidthOverride(64.f);
		UTextBlock* Value = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_QuotaValue_%s"), *Tag), TEXT("0 / 0"), 11, RYStyle::TextMain);
		Value->SetJustification(ETextJustify::Right);
		ValueBox->AddChild(Value);
		if (UHorizontalBoxSlot* S = Row->AddChildToHorizontalBox(ValueBox))
		{
			S->SetVerticalAlignment(VAlign_Center);
		}

		FRocketYardUIBuilder::AddToVBox(QuotaRowsBox, Row, 2.f);
		QuotaRowBars.Add(Bar);
		QuotaRowValues.Add(Value);
		QuotaRowIds.Add(Entry.ResourceId);
	}
}

void UWBP_MainHUDBase::HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas)
{
	if (QuotaRowsBox)
	{
		bool bSameRows = QuotaRowIds.Num() == Quotas.Num();
		for (int32 i = 0; bSameRows && i < Quotas.Num(); ++i)
		{
			bSameRows = QuotaRowIds[i] == Quotas[i].ResourceId;
		}
		if (!bSameRows)
		{
			RebuildQuotaRows(Quotas);
		}
	}

	for (const FResourceQuotaEntry& Entry : Quotas)
	{
		const int32 i = QuotaRowIds.IndexOfByKey(Entry.ResourceId); // by its name: the table's order is free
		if (!QuotaRowValues.IsValidIndex(i))
		{
			continue;
		}
		const bool bDone = Entry.TargetAmount > 0 && Entry.CurrentAmount >= Entry.TargetAmount;
		if (UProgressBar* Bar = QuotaRowBars[i])
		{
			Bar->SetPercent(Entry.TargetAmount > 0 ? FMath::Clamp(static_cast<float>(Entry.CurrentAmount) / Entry.TargetAmount, 0.f, 1.f) : 0.f);
			Bar->SetFillColorAndOpacity(bDone ? Col_MustardGold : Col_CashGreen);
		}
		if (UTextBlock* Value = QuotaRowValues[i])
		{
			Value->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), Entry.CurrentAmount, Entry.TargetAmount)));
			Value->SetColorAndOpacity(FSlateColor(bDone ? Col_MustardGold : RYStyle::TextMain));
		}
	}

	BP_OnQuotasRefreshed(Quotas);
}

void UWBP_MainHUDBase::HandleSharedVaultUpdated(int32 NewVaultCoins)
{
	if (Txt_SharedVault)
	{
		Txt_SharedVault->SetText(FText::FromString(FString::Printf(TEXT("Ortak Kasa: $%d"), NewVaultCoins)));
	}
}

void UWBP_MainHUDBase::HandleNightBoatChanged(FName BoatId, const FText& BoatDisplayName)
{
	LastNightBoatName = BoatId.IsNone() ? FText::GetEmpty() : BoatDisplayName;
	RefreshNightBoatLine();
}

void UWBP_MainHUDBase::RefreshNightBoatLine()
{
	if (!Txt_ActiveNightBoat)
	{
		return;
	}
	const bool bNight = LastHudPhase == EDayPhase::Night;
	// The game mode picks the boat when the night starts: before that the HUD only says it is still unknown
	FString Line;
	if (LastNightBoatName.IsEmpty())
	{
		Line = bNight ? TEXT("İSKELEDE: tekne yok") : TEXT("GECE TEKNESİ: gece belli olur");
	}
	else
	{
		Line = FString::Printf(TEXT("%s %s"), bNight ? TEXT("İSKELEDE:") : TEXT("BU GECE:"), *LastNightBoatName.ToString());
	}
	Txt_ActiveNightBoat->SetText(FText::FromString(Line));
	Txt_ActiveNightBoat->SetColorAndOpacity(FSlateColor(bNight ? RYStyle::Air : Col_SoftSilver));
}

void UWBP_MainHUDBase::HandleRocketProgressUpdated(int32 PartsBuilt, float NewPercent)
{
	const int32 Count = ARocketSiteBase::PartCount;
	if (Bar_RocketProgress)
	{
		Bar_RocketProgress->SetPercent(FMath::Clamp(NewPercent / 100.f, 0.f, 1.f));
	}
	if (Txt_RocketStage)
	{
		Txt_RocketStage->SetText(FText::FromString(PartsBuilt <= 0
			? FString::Printf(TEXT("ROKET 0/%d: iskelet"), Count)
			: FString::Printf(TEXT("ROKET %d/%d: %s"), PartsBuilt, Count, *ARocketSiteBase::GetPartLabel(ARocketSiteBase::GetPartAt(PartsBuilt)))));
	}
	if (Txt_RocketNext)
	{
		const FName Next = ARocketSiteBase::GetPartAt(PartsBuilt + 1);
		Txt_RocketNext->SetText(FText::FromString(PartsBuilt >= Count
			? FString(TEXT("ROKET HAZIR: rokete binin"))
			: FString::Printf(TEXT("SONRAKİ PARÇA: %s ($%d)"), *ARocketSiteBase::GetPartLabel(Next), ARocketSiteBase::GetPartPrice(this, Next))));
		Txt_RocketNext->SetColorAndOpacity(FSlateColor(PartsBuilt >= Count ? Col_CashGreen : Col_SoftSilver));
	}
}

void UWBP_MainHUDBase::RefreshAllFromIslandState()
{
	AGS_IslandState* IslandState = CachedIslandState.Get();
	if (!IslandState)
	{
		return;
	}

	HandlePhaseChanged(IslandState->CurrentPhase);
	HandleDailyQuotasUpdated(IslandState->DailyQuotas);
	HandleSharedVaultUpdated(IslandState->SharedVaultCoins);
	HandleNightBoatChanged(IslandState->ActiveNightBoatId, IslandState->ActiveNightBoatName);
	HandleRocketProgressUpdated(IslandState->RocketPartsBuilt, IslandState->RocketProgressPercent);
}

// ============================================================================
// 360-DEGREE INTERACTIVE 3D UPGRADE WORKBENCH IMPLEMENTATION
// ============================================================================
