// HUD_Status: cash, suspicion, day/phase/time, daily quota, crosshair, interaction card, fishing dial
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"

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
	Txt_PhaseName = nullptr;

	// =========================================================================
	// 2C. TOP-RIGHT: DAILY QUOTA PANEL (x:76%, y:3%, w:22%, h:14%)
	// =========================================================================
	UBorder* QuotaBorder = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBorder"));
	QuotaBorder->SetBrushColor(FLinearColor(0.278f, 0.333f, 0.412f, 0.95f));
	QuotaBorder->SetPadding(FMargin(1.5f));
	if (UCanvasPanelSlot* QS = Canvas->AddChildToCanvas(QuotaBorder))
	{
		QS->SetAnchors(FAnchors(0.76f, 0.03f, 0.98f, 0.17f));
		QS->SetOffsets(FMargin(0.f));
	}
	UBorder* QuotaBg = WidgetTree->ConstructWidget<UBorder>(UBorder::StaticClass(), TEXT("HudQuotaBg"));
	QuotaBg->SetBrushColor(FLinearColor(0.118f, 0.161f, 0.231f, 0.92f));
	QuotaBg->SetPadding(FMargin(10.f, 8.f));
	QuotaBorder->AddChild(QuotaBg);

	UVerticalBox* QuotaVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("HudQuotaVBox"));
	QuotaBg->AddChild(QuotaVBox);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaHdr"), TEXT("GUNLUK KOTA"), 11, FLinearColor(0.945f, 0.961f, 0.976f, 1.f)), 3.f);
	Txt_QuotaWood  = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaWood"),  TEXT("Odun: 0 / 50"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaStone = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaStone"), TEXT("Tas: 0 / 20"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaHay   = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaHay"),   TEXT("Saman: 0 / 30"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	Txt_QuotaFish  = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_QuotaFish"),  TEXT("Balik: 0 / 10"), 11, FLinearColor(0.85f, 0.90f, 0.95f, 1.f));
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaWood, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaStone, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaHay, 1.f);
	FRocketYardUIBuilder::AddToVBox(QuotaVBox, Txt_QuotaFish, 0.f);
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
	if (!Txt_PhaseName)
	{
		return;
	}

	FString PhaseLabel;
	switch (NewPhase)
	{
	case EDayPhase::Day:
		PhaseLabel = TEXT("Gunduz");
		break;
	case EDayPhase::EveningBridgeCheck:
		PhaseLabel = TEXT("Aksam Kontrol");
		break;
	case EDayPhase::Night:
		PhaseLabel = TEXT("Gece");
		break;
	default:
		PhaseLabel = TEXT("Faz");
		break;
	}
	Txt_PhaseName->SetText(FText::FromString(PhaseLabel));
}

void UWBP_MainHUDBase::HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas)
{
	for (const FResourceQuotaEntry& Entry : Quotas)
	{
		const FString IdLower = Entry.ResourceId.ToString().ToLower();
		const FString NameLower = Entry.DisplayName.ToString().ToLower();
		const FText ValTxt = FText::FromString(FString::Printf(TEXT("%d/%d"), Entry.CurrentAmount, Entry.TargetAmount));

		if ((IdLower.Contains(TEXT("wood")) || IdLower.Contains(TEXT("log")) || NameLower.Contains(TEXT("odun"))) && Txt_QuotaWood)
		{
			Txt_QuotaWood->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("stone")) || IdLower.Contains(TEXT("rock")) || NameLower.Contains(TEXT("tas"))) && Txt_QuotaStone)
		{
			Txt_QuotaStone->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("hay")) || IdLower.Contains(TEXT("corn")) || IdLower.Contains(TEXT("wheat")) || IdLower.Contains(TEXT("crop")) || NameLower.Contains(TEXT("saman")) || NameLower.Contains(TEXT("misir"))) && Txt_QuotaHay)
		{
			Txt_QuotaHay->SetText(ValTxt);
		}
		else if ((IdLower.Contains(TEXT("fish")) || NameLower.Contains(TEXT("balik"))) && Txt_QuotaFish)
		{
			Txt_QuotaFish->SetText(ValTxt);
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
	if (Txt_ActiveNightBoat)
	{
		const FText Display = BoatId.IsNone()
			? FText::FromString(TEXT("Gece Teknesi: Yok"))
			: FText::FromString(FString::Printf(TEXT("Gece Teknesi: %s"), *BoatDisplayName.ToString()));
		Txt_ActiveNightBoat->SetText(Display);
	}
}

void UWBP_MainHUDBase::HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent)
{
	if (Bar_RocketProgress)
	{
		Bar_RocketProgress->SetPercent(FMath::Clamp(NewPercent / 100.f, 0.f, 1.f));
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
