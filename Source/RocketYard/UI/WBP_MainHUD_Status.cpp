// HUD_Status: cash, suspicion, day/phase/time, daily quota, crosshair, interaction card, fishing dial
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Engine/DataTable.h"
#include "Escape/RocketSiteBase.h"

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
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 16, RYStyle::TextMain);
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
	Txt_PhaseName = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseName"), TEXT("GUNDUZ"), 16, Col_MustardGold);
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
	// 3. CENTER: CROSSHAIR DOT + CONCEPT C RADIAL PROGRESS + CONCEPT C HAZARD STAMP
	//    + THE STRIP WITH THE KEY TO PRESS, BELOW THEM OVER THE HOTBAR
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

	// 3A. Crosshair Radial Progress Ring (Shaft % / Ore hits)
	UVerticalBox* RadialRootBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("RadialProgressRoot"));
	RadialRootBox->SetVisibility(ESlateVisibility::Collapsed);
	RadialProgressRoot = RadialRootBox;
	if (UCanvasPanelSlot* RadSlot = Canvas->AddChildToCanvas(RadialRootBox))
	{
		RadSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		RadSlot->SetAlignment(FVector2D(0.5f, 0.5f));
		RadSlot->SetPosition(FVector2D(0.f, 14.f));
		RadSlot->SetAutoSize(true);
		RadSlot->SetZOrder(15);
	}

	USizeBox* RadRingSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("RadRingSize"));
	RadRingSize->SetWidthOverride(112.f);
	RadRingSize->SetHeightOverride(112.f);
	if (UVerticalBoxSlot* S = RadialRootBox->AddChildToVerticalBox(RadRingSize))
	{
		S->SetHorizontalAlignment(HAlign_Center);
	}

	Img_RadialProgress = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_RadialProgress"));
	if (Mat_RadialProgress)
	{
		RadialProgressMID = UMaterialInstanceDynamic::Create(Mat_RadialProgress, this);
		if (RadialProgressMID)
		{
			RadialProgressMID->SetScalarParameterValue(TEXT("ProgressPct"), 0.f);
			FSlateBrush RadBrush;
			RadBrush.SetResourceObject(RadialProgressMID);
			RadBrush.ImageSize = FVector2D(112.f, 112.f);
			RadBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_RadialProgress->SetBrush(RadBrush);
		}
	}
	RadRingSize->AddChild(Img_RadialProgress);

	Txt_RadialProgressLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RadialProgressLabel"), TEXT("SAFT %0 / %95"), 12, Col_WarmCream);
	Txt_RadialProgressLabel->SetJustification(ETextJustify::Center);
	UOverlay* RadLabelPill = WrapInPanel(TEXT("RadLabelPill"), Txt_RadialProgressLabel, FMargin(12.f, 4.f));
	if (UVerticalBoxSlot* S = RadialRootBox->AddChildToVerticalBox(RadLabelPill))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetPadding(FMargin(0.f, -10.f, 0.f, 0.f));
	}

	// 3B. Warning stamp below the crosshair
	Txt_HazardStamp = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HazardStamp"), TEXT("GIRILMEZ"), 14, Col_WarmCream);
	Txt_HazardStamp->SetJustification(ETextJustify::Center);
	UOverlay* HazardStamp = WrapInPanel(TEXT("HazardStamp"), Txt_HazardStamp, FMargin(24.f, 14.f), RYStyle::Bad);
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

	// 3C. Prompt strip over the hotbar: one line, see-through, the middle of the view stays free (G-114)
	UVerticalBox* InteractCardVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InteractCardVBox"));

	UHorizontalBox* InteractTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, InteractTitleRow, 0.f, HAlign_Center);

	// The key to press (its letter comes with the prompt)
	USizeBox* KeyEBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("KeyEBox"));
	KeyEBox->SetMinDesiredWidth(28.f);
	KeyEBox->SetHeightOverride(28.f);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(KeyEBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 9.f, 0.f));
	}
	UBorder* KeyCap = FRocketYardUIBuilder::MakeKeyCap(WidgetTree, TEXT("KeycapE"), TEXT("E"));
	KeyEBox->AddChild(KeyCap);
	InteractKeyBox = KeyEBox;
	Txt_InteractKeyLabel = Cast<UTextBlock>(KeyCap->GetContent());
	Txt_InteractKeyLabel->SetFont(FRocketYardUIBuilder::GameFont(14));

	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 15, Col_WarmCream);
	Txt_InteractPrompt->SetAutoWrapText(false);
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
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("CardMatVal_%s"), *Tag), TEXT("0/0"), 14, Col_WarmCream);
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

	Bar_InteractProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_InteractProgress"), Col_CashGreen, 0.f);
	Bar_InteractProgress->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Bar_InteractProgress, 3.f);

	UOverlay* InteractCard = WrapInPanel(TEXT("InteractCard"), InteractCardVBox, FMargin(10.f, 5.f, 14.f, 5.f));
	if (UImage* Glass = Cast<UImage>(InteractCard->GetChildAt(0)))
	{
		Glass->SetBrush(FRocketYardUIBuilder::MakeRoundedBrush(RYStyle::WithAlpha(RYStyle::GlassFill, 0.55f), RYStyle::WithAlpha(RYStyle::GlassRim, 0.6f), 10.f, 1.f));
	}
	InteractCard->SetVisibility(ESlateVisibility::Collapsed);
	InteractCardRoot = InteractCard;
	if (UCanvasPanelSlot* CardSlot = Canvas->AddChildToCanvas(InteractCard))
	{
		CardSlot->SetAnchors(FAnchors(0.5f, 1.f, 0.5f, 1.f));
		CardSlot->SetAlignment(FVector2D(0.5f, 1.f));
		// The hotbar reaches up to 131, the loot pop-up beside it to 164 at its highest; the fishing dial ends at about 230
		CardSlot->SetPosition(FVector2D(0.f, -170.f));
		CardSlot->SetAutoSize(true);
		CardSlot->SetZOrder(20);
	}

	// 3D. Fishing Tension Dial (below Crosshair during Reeling)
	UVerticalBox* FishVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("FishingGaugeVBox"));
	Txt_FishingGaugeHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishingGaugeHeader"), TEXT("ORTA HIZDA TUT  •  [SOL TIK]"), 13, Col_WarmCream);
	Txt_FishingGaugeHeader->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Txt_FishingGaugeHeader, 4.f);

	USizeBox* DialBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("FishDialBox"));
	DialBox->SetWidthOverride(300.f);
	DialBox->SetHeightOverride(169.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, DialBox, 4.f);

	UOverlay* DialOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("FishDialOv"));
	DialBox->AddChild(DialOv);

	Img_FishDialArc = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_FishDialArc"));
	if (Mat_FishTensionDial)
	{
		FishDialMID = UMaterialInstanceDynamic::Create(Mat_FishTensionDial, this);
		if (FishDialMID)
		{
			FishDialMID->SetScalarParameterValue(TEXT("NeedleVal"), 0.5f);
			FishDialMID->SetScalarParameterValue(TEXT("DangerPct"), 0.f);
			FSlateBrush DialBrush;
			DialBrush.SetResourceObject(FishDialMID);
			DialBrush.ImageSize = FVector2D(300.f, 169.f);
			DialBrush.DrawAs = ESlateBrushDrawType::Image;
			Img_FishDialArc->SetBrush(DialBrush);
		}
	}
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialArc))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	Img_FishDialFrame = MakeTexImage(WidgetTree, TEXT("Img_FishDialFrame"), Tex_UI_FishDialFrame, FVector2D(300.f, 169.f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialFrame))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	Img_FishCatchBadge = MakeTexImage(WidgetTree, TEXT("Img_FishCatchBadge"), Tex_IconFish, FVector2D(34.f, 34.f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishCatchBadge))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 52.f));
	}

	Img_FishDialNeedle = MakeTexImage(WidgetTree, TEXT("Img_FishDialNeedle"), Tex_UI_FishDialNeedle, FVector2D(36.f, 144.f));
	Img_FishDialNeedle->SetRenderTransformPivot(FVector2D(0.5f, 0.8515f));
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Img_FishDialNeedle))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 4.5f));
	}

	Txt_FishZoneBadge = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_FishZoneBadge"), TEXT("DENGE"), 11, Col_MustardGold);
	Txt_FishZoneBadge->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = DialOv->AddChildToOverlay(Txt_FishZoneBadge))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Bottom);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, 2.f));
	}

	Bar_FishingProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingProgress"), RYStyle::Accent, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingProgress, 3.f);

	Bar_FishingDanger = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingDanger"), Col_FadedRed, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingDanger, 0.f);

	UOverlay* FishGaugePanel = WrapInPanel(TEXT("FishingGauge"), FishVBox, FMargin(14.f, 10.f));
	FishGaugePanel->SetVisibility(ESlateVisibility::Collapsed);
	FishingGaugeRoot = FishGaugePanel;
	if (UCanvasPanelSlot* FishSlot = Canvas->AddChildToCanvas(FishGaugePanel))
	{
		FishSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		FishSlot->SetAlignment(FVector2D(0.5f, 0.f));
		FishSlot->SetPosition(FVector2D(0.f, 54.f));
		FishSlot->SetAutoSize(true);
		FishSlot->SetZOrder(22);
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
		PhaseLabel = TEXT("GUNDUZ");
		break;
	case EDayPhase::EveningBridgeCheck:
		PhaseLabel = TEXT("AKSAM KONTROLU");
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
		Line = bNight ? TEXT("ISKELEDE: tekne yok") : TEXT("GECE TEKNESI: gece belli olur");
	}
	else
	{
		Line = FString::Printf(TEXT("%s %s"), bNight ? TEXT("ISKELEDE:") : TEXT("BU GECE:"), *LastNightBoatName.ToString());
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
			: FString::Printf(TEXT("SONRAKI PARCA: %s ($%d)"), *ARocketSiteBase::GetPartLabel(Next), ARocketSiteBase::GetPartCost(Next))));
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
