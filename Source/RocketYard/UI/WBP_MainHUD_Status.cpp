// HUD_Status: cash, suspicion, day/phase/time, daily quota, crosshair, interaction card, fishing dial
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "Engine/DataTable.h"

void UWBP_MainHUDBase::BuildLayout_StatusTop(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 2A. TOP-LEFT: CASH PILL (x:1%, y:3%) + SUSPICION BAR (x:2%, y:10%)
	// =========================================================================
	UBorder* TopLeftCashBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudCashBorder"));
	TopLeftCashBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	TopLeftCashBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* CS = Canvas->AddChildToCanvas(TopLeftCashBorder))
	{
		CS->SetAnchors(FAnchors(0.01f, 0.03f, 0.24f, 0.085f));
		CS->SetOffsets(FMargin(0.f));
	}
	UBorder* TopLeftCashBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudCashBg"));
	TopLeftCashBg->SetBrushColor(FLinearColor(0.149f, 0.188f, 0.239f, 0.95f));
	TopLeftCashBg->SetPadding(FMargin(12.f, 4.f));
	TopLeftCashBorder->AddChild(TopLeftCashBg);
	Txt_HudCash = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HudCash"), TEXT("CEP: $0   |   KASA: $0"), 12, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	Txt_HudCash->SetJustification(ETextJustify::Center);
	TopLeftCashBg->AddChild(Txt_HudCash);

	UVerticalBox* TopLeftSuspBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("TopLeftSuspBox"));
	if (UCanvasPanelSlot* SS = Canvas->AddChildToCanvas(TopLeftSuspBox))
	{
		SS->SetAnchors(FAnchors(0.02f, 0.10f, 0.22f, 0.15f));
		SS->SetOffsets(FMargin(0.f));
	}
	Txt_SuspicionLabel = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_SuspicionLabel"), TEXT("SUPHE: %0"), 11, FLinearColor(0.976f, 0.451f, 0.086f, 1.f));
	Txt_SuspicionLabel->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Txt_SuspicionLabel, 2.f);

	Bar_Suspicion = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Suspicion"), FLinearColor(0.976f, 0.451f, 0.086f, 1.f), 0.f);
	Bar_Suspicion->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Bar_Suspicion, 3.f);

	Bar_Oxygen = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_Oxygen"), Col_RocketTeal, 1.f);
	Bar_Oxygen->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(TopLeftSuspBox, Bar_Oxygen, 2.f);

	// =========================================================================
	// 2B. TOP-CENTER: CLEAN TEXT-ONLY DAY & TIME (hasBg=false, borderWidth=0)
	// =========================================================================
	UHorizontalBox* UnifiedTopRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UnifiedTopRow"));
	if (UCanvasPanelSlot* TCS = Canvas->AddChildToCanvas(UnifiedTopRow))
	{
		TCS->SetAnchors(FAnchors(0.50f, 0.03f, 0.50f, 0.03f));
		TCS->SetAlignment(FVector2D(0.5f, 0.f));
		TCS->SetAutoSize(true);
	}
	Txt_DayNumber = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_DayNumber"), TEXT("GUN 1"), 16, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(Txt_DayNumber))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	UTextBlock* PipeSep1 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe1"), TEXT("  |  "), 16, FLinearColor(0.75f, 0.80f, 0.86f, 1.f));
	if (UHorizontalBoxSlot* S = UnifiedTopRow->AddChildToHorizontalBox(PipeSep1))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}
	Txt_PhaseTimer = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_PhaseTimer"), TEXT("12:00"), 16, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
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
	UTextBlock* PipeSep2 = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Pipe2"), TEXT("  |  "), 16, FLinearColor(0.75f, 0.80f, 0.86f, 1.f));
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
	// 2C. TOP-RIGHT: ISLAND STATUS PANEL (F2-02): daily quota bars, night boat, rocket stage
	// =========================================================================
	UBorder* QuotaBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBorder"));
	QuotaBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	QuotaBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* QS = Canvas->AddChildToCanvas(QuotaBorder))
	{
		QS->SetAnchors(FAnchors(0.98f, 0.03f, 0.98f, 0.03f));
		QS->SetAlignment(FVector2D(1.f, 0.f));
		QS->SetAutoSize(true);
	}
	UBorder* QuotaBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBg"));
	QuotaBg->SetBrushColor(FLinearColor(0.118f, 0.161f, 0.231f, 0.92f));
	QuotaBg->SetPadding(FMargin(12.f, 9.f));
	QuotaBorder->AddChild(QuotaBg);

	USizeBox* QuotaWidth = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("HudQuotaWidth"));
	QuotaWidth->SetWidthOverride(300.f);
	QuotaBg->AddChild(QuotaWidth);

	UVerticalBox* QuotaVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HudQuotaVBox"));
	QuotaWidth->AddChild(QuotaVBox);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaHdr"), TEXT("GUNLUK KOTA"), 11, FLinearColor(0.945f, 0.961f, 0.976f, 1.f)), 3.f);

	QuotaRowsBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HudQuotaRows"));
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, QuotaRowsBox, 2.f);
	QuotaRowBars.Empty();
	QuotaRowValues.Empty();
	QuotaRowIds.Empty();

	UBorder* StatusDivider = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudStatusDivider"));
	StatusDivider->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.8f));
	StatusDivider->SetPadding(FMargin(0.f, 0.5f));
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, StatusDivider, 5.f);

	Txt_ActiveNightBoat = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_ActiveNightBoat"), TEXT("GECE TEKNESI: gece belli olur"), 11, Col_SoftSilver);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_ActiveNightBoat, 2.f);

	Txt_RocketStage = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RocketStage"), TEXT("ROKET 0/5"), 11, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_RocketStage, 2.f);
	Bar_RocketProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_RocketProgress"), Col_ScrapOrange, 0.f);
	USizeBox* RocketBarBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("RocketBarBox"));
	RocketBarBox->SetHeightOverride(8.f);
	RocketBarBox->AddChild(Bar_RocketProgress);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, RocketBarBox, 2.f);
	Txt_RocketNext = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_RocketNext"), TEXT("SONRAKI PARCA: -"), 10, Col_SoftSilver);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_RocketNext, 0.f);

	if (!RocketPartsTable)
	{
		RocketPartsTable = LoadObject<UDataTable>(nullptr, TEXT("/Game/Data/DT_RocketParts.DT_RocketParts"));
	}
}

void UWBP_MainHUDBase::BuildLayout_CenterPrompts(UCanvasPanel* Canvas)
{
	// =========================================================================
	// 3. CENTER: CROSSHAIR DOT + CONCEPT C RADIAL PROGRESS + CONCEPT C HAZARD STAMP
	//    + CONCEPT A RIVETED [E] INTERACTION CARD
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

	// 3A. Concept C Center Crosshair Radial Progress Ring (Shaft % / Ore hits)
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
	UOverlay* RadLabelPill = WrapInRivetedPanel(TEXT("RadLabelPill"), Txt_RadialProgressLabel, FMargin(12.f, 4.f), Tex_RivetedPanel);
	if (UVerticalBoxSlot* S = RadialRootBox->AddChildToVerticalBox(RadLabelPill))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetPadding(FMargin(0.f, -10.f, 0.f, 0.f));
	}

	// 3B. Concept C Hazard-Striped Warning Stamp below Crosshair
	Txt_HazardStamp = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_HazardStamp"), TEXT("GIRILMEZ"), 14, Col_WarmCream);
	Txt_HazardStamp->SetJustification(ETextJustify::Center);
	UOverlay* HazardStamp = WrapInRivetedPanel(TEXT("HazardStamp"), Txt_HazardStamp, FMargin(24.f, 14.f), Tex_HazardStamp);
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

	// 3C. Concept A Riveted [E] Interaction Card beside Crosshair
	UVerticalBox* InteractCardVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("InteractCardVBox"));

	UHorizontalBox* InteractTitleRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractTitleRow"));
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, InteractTitleRow, 2.f);

	// Mustard-Gold [E] Keycap Icon + Dark 'E' (real painted antique-brass bevel PNG!)
	USizeBox* KeyEBox = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("KeyEBox"));
	KeyEBox->SetWidthOverride(34.f);
	KeyEBox->SetHeightOverride(34.f);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(KeyEBox))
	{
		S->SetVerticalAlignment(VAlign_Center);
		S->SetPadding(FMargin(0.f, 0.f, 11.f, 0.f));
	}
	UOverlay* KeyEOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("KeyEOv"));
	KeyEBox->AddChild(KeyEOv);
	UImage* KeyEBg = MakeTexImage(WidgetTree, TEXT("Img_KeycapE"), Tex_KeycapE, FVector2D(34.f, 34.f));
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyEBg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}
	UTextBlock* KeyELetter = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_KeycapELetter"), TEXT("E"), 17, FLinearColor(0.05f, 0.04f, 0.03f, 1.f));
	KeyELetter->SetJustification(ETextJustify::Center);
	Txt_InteractKeyLabel = KeyELetter;
	if (UOverlaySlot* S = KeyEOv->AddChildToOverlay(KeyELetter))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}

	Txt_InteractPrompt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_InteractPrompt"), TEXT(""), 18, Col_WarmCream);
	if (UHorizontalBoxSlot* S = InteractTitleRow->AddChildToHorizontalBox(Txt_InteractPrompt))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// Material Cost Row for Shoring Frames (Wood + MetalSupport + Tallow — 3D-shaded icons!)
	UHorizontalBox* MatRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("InteractMatRow"));
	MatRow->SetVisibility(ESlateVisibility::Collapsed);
	InteractMatRow = MatRow;
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, MatRow, 6.f, HAlign_Center);

	auto AddMatCostBadge = [&](const FString& Tag, UTexture2D* IconTex, TObjectPtr<UTextBlock>& OutTxt, float RightPad)
	{
		UVerticalBox* CellV = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), *FString::Printf(TEXT("CardMatV_%s"), *Tag));
		if (UHorizontalBoxSlot* S = MatRow->AddChildToHorizontalBox(CellV))
		{
			S->SetVerticalAlignment(VAlign_Center);
			S->SetPadding(FMargin(0.f, 0.f, RightPad, 0.f));
		}
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("CardMatIc_%s"), *Tag), IconTex, FVector2D(34.f, 34.f));
		FRocketYardUIBuilder::AddToVBox(CellV, Ic, 2.f, HAlign_Center);
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("CardMatVal_%s"), *Tag), TEXT("0/0"), 14, Col_WarmCream);
		OutTxt->SetJustification(ETextJustify::Center);
		FRocketYardUIBuilder::AddToVBox(CellV, OutTxt, 0.f, HAlign_Center);
	};
	AddMatCostBadge(TEXT("Wood"),   Tex_IconWood,         Txt_InteractWood,   18.f);
	AddMatCostBadge(TEXT("Metal"),  Tex_IconMetalSupport, Txt_InteractMetal,  18.f);
	AddMatCostBadge(TEXT("Tallow"), Tex_IconTallow,       Txt_InteractTallow,  0.f);

	Bar_InteractProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_InteractProgress"), Col_CashGreen, 0.f);
	Bar_InteractProgress->SetVisibility(ESlateVisibility::Collapsed);
	FRocketYardUIBuilder::AddToVBox(InteractCardVBox, Bar_InteractProgress, 4.f);

	UOverlay* InteractCard = WrapInRivetedPanel(TEXT("InteractCard"), InteractCardVBox, FMargin(24.f, 18.f), Tex_IB_PanelFrame);
	InteractCard->SetVisibility(ESlateVisibility::Collapsed);
	InteractCardRoot = InteractCard;
	if (UCanvasPanelSlot* CardSlot = Canvas->AddChildToCanvas(InteractCard))
	{
		CardSlot->SetAnchors(FAnchors(0.5f, 0.5f, 0.5f, 0.5f));
		CardSlot->SetAlignment(FVector2D(0.f, 0.5f));
		CardSlot->SetPosition(FVector2D(28.f, 0.f));
		CardSlot->SetAutoSize(true);
		CardSlot->SetZOrder(20);
	}

	// 3D. Concept C Modern Speedometer Fishing Tension Dial (below Crosshair during Reeling)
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

	Bar_FishingProgress = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingProgress"), Col_RocketTeal, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingProgress, 3.f);

	Bar_FishingDanger = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, TEXT("Bar_FishingDanger"), Col_FadedRed, 0.f);
	FRocketYardUIBuilder::AddToVBox(FishVBox, Bar_FishingDanger, 0.f);

	UOverlay* FishGaugePanel = WrapInRivetedPanel(TEXT("FishingGauge"), FishVBox, FMargin(14.f, 10.f), Tex_RivetedPanel);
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
		PhaseColor = Col_RocketTeal;
		break;
	default:
		PhaseLabel = TEXT("FAZ");
		break;
	}
	Txt_PhaseName->SetText(FText::FromString(PhaseLabel));
	Txt_PhaseName->SetColorAndOpacity(FSlateColor(PhaseColor));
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
		UTextBlock* Label = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_QuotaLabel_%s"), *Tag), Entry.DisplayName.ToString(), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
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
		UTextBlock* Value = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_QuotaValue_%s"), *Tag), TEXT("0 / 0"), 11, FLinearColor(0.945f, 0.961f, 0.976f, 1.f));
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
	// Rows follow the GameState list (filled from DT_DailyQuotas); rebuild only when the set of resources changes
	bool bSameRows = QuotaRowIds.Num() == Quotas.Num();
	for (int32 i = 0; bSameRows && i < Quotas.Num(); ++i)
	{
		bSameRows = QuotaRowIds[i] == Quotas[i].ResourceId;
	}
	if (!bSameRows)
	{
		RebuildQuotaRows(Quotas);
	}

	for (int32 i = 0; i < Quotas.Num() && i < QuotaRowBars.Num(); ++i)
	{
		const FResourceQuotaEntry& Entry = Quotas[i];
		const bool bDone = Entry.TargetAmount > 0 && Entry.CurrentAmount >= Entry.TargetAmount;
		if (UProgressBar* Bar = QuotaRowBars[i])
		{
			Bar->SetPercent(Entry.TargetAmount > 0 ? FMath::Clamp(static_cast<float>(Entry.CurrentAmount) / Entry.TargetAmount, 0.f, 1.f) : 0.f);
			Bar->SetFillColorAndOpacity(bDone ? Col_MustardGold : Col_CashGreen);
		}
		if (UTextBlock* Value = QuotaRowValues[i])
		{
			Value->SetText(FText::FromString(FString::Printf(TEXT("%d / %d"), Entry.CurrentAmount, Entry.TargetAmount)));
			Value->SetColorAndOpacity(FSlateColor(bDone ? Col_MustardGold : FLinearColor(0.945f, 0.961f, 0.976f, 1.f)));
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
	Txt_ActiveNightBoat->SetColorAndOpacity(FSlateColor(bNight ? Col_RocketTeal : Col_SoftSilver));
}

void UWBP_MainHUDBase::HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent)
{
	const int32 StageIdx = static_cast<int32>(NewStage);
	const int32 StageCount = static_cast<int32>(ERocketStage::Stage5_ReadyToLaunch);
	if (Bar_RocketProgress)
	{
		Bar_RocketProgress->SetPercent(FMath::Clamp(NewPercent / 100.f, 0.f, 1.f));
	}

	// Stage name and the next part come from DT_RocketParts (UnlocksStage = the stage the part opens)
	FString CurrentName, NextName;
	int32 NextCost = 0;
	if (RocketPartsTable)
	{
		TArray<FRocketPartRow*> Rows;
		RocketPartsTable->GetAllRows<FRocketPartRow>(TEXT("HUD_Rocket"), Rows);
		for (const FRocketPartRow* Row : Rows)
		{
			if (!Row)
			{
				continue;
			}
			const int32 Unlocks = static_cast<int32>(Row->UnlocksStage);
			if (Unlocks == StageIdx)
			{
				CurrentName = Row->DisplayName.ToString();
			}
			else if (Unlocks == StageIdx + 1)
			{
				NextName = Row->DisplayName.ToString();
				NextCost = Row->CoinCost;
			}
		}
	}

	if (Txt_RocketStage)
	{
		Txt_RocketStage->SetText(FText::FromString(StageIdx == 0
			? FString::Printf(TEXT("ROKET 0/%d: baslanmadi"), StageCount)
			: FString::Printf(TEXT("ROKET %d/%d: %s"), StageIdx, StageCount, *CurrentName)));
	}
	if (Txt_RocketNext)
	{
		Txt_RocketNext->SetText(FText::FromString(StageIdx >= StageCount
			? FString(TEXT("ROKET HAZIR: rokete binin"))
			: FString::Printf(TEXT("SONRAKI PARCA: %s ($%d)"), NextName.IsEmpty() ? TEXT("-") : *NextName, NextCost)));
		Txt_RocketNext->SetColorAndOpacity(FSlateColor(StageIdx >= StageCount ? Col_CashGreen : Col_SoftSilver));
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
	HandleRocketProgressUpdated(IslandState->RocketStage, IslandState->RocketProgressPercent);
}

// ============================================================================
// 360-DEGREE INTERACTIVE 3D UPGRADE WORKBENCH IMPLEMENTATION
// ============================================================================
