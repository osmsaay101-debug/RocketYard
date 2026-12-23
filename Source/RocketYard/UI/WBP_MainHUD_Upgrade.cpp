// Window_Upgrade: 3D upgrade workbench
// Part of UWBP_MainHUDBase, split out of WBP_MainHUDBase.cpp in F2-01 (pure move, no behaviour change).

#include "UI/WBP_MainHUDInternal.h"
#include "EngineUtils.h"
#include "WorkStations/CaveOddity.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/DailyCave.h"

namespace
{
	using FTools = UCOMP_PrisonerTools;
	/** The order on the screen, two in a row (G-82) */
	constexpr int32 ShownTools[] = { FTools::Pick, FTools::Axe, FTools::Hoe, FTools::Basket, FTools::Rod, FTools::Lamp };
}

void UWBP_MainHUDBase::BuildLayout_UpgradeWindow(UCanvasPanel* Canvas)
{
	UTexture2D* ToolIcons[FTools::NumLevels] = { Tex_IconPickAxe, Tex_IconHoe, Tex_IconFishingRod, Tex_IconFlashlight, Tex_IconAxe, Tex_IconBasket };

	// =========================================================================
	// 9. FULL-SCREEN 1:1 360-DEGREE INTERACTIVE 3D UPGRADE WORKBENCH
	// =========================================================================
	UOverlay* UpgRootOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgradeWorkbenchRoot"));
	UpgRootOv->SetVisibility(ESlateVisibility::Collapsed);
	UpgradeOverlayRoot = UpgRootOv;
	if (UCanvasPanelSlot* USlot = Canvas->AddChildToCanvas(UpgRootOv))
	{
		USlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
		USlot->SetOffsets(FMargin(0.f));
		USlot->SetZOrder(48);
	}

	// Layer 0: Full-bleed Painted Forge Workshop + Glowing Circular Turntable Pedestal
	UImage* UpgBackdropImg = MakeTexImage(WidgetTree, TEXT("Img_UpgradeBackdrop"), Tex_IB_UpgradeBackdrop, FVector2D(1920.f, 1080.f));
	if (UOverlaySlot* S = UpgRootOv->AddChildToOverlay(UpgBackdropImg))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	// Master Vertical Layout: Top Tab Bar + Main 3-Column Body
	UVerticalBox* UpgMasterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgMasterVBox"));
	if (UOverlaySlot* S = UpgRootOv->AddChildToOverlay(UpgMasterVBox))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
		S->SetPadding(FMargin(28.f, 18.f, 28.f, 24.f));
	}

	// --- TOP BAR: BRAND (LEFT) | [ESYA YUKSELTMELERI] [KARAKTER YUKSELTMELERI] (CENTER) | [X GERI] (RIGHT) ---
	UHorizontalBox* UpgTopBar = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgTopBar"));
	FRocketYardUIBuilder::AddToVBox(UpgMasterVBox, UpgTopBar, 14.f);

	UTextBlock* UpgBrand = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgBrand"), TEXT("ROCKET YARD  •  YUKSELTME TEZGAHI"), 13, Col_SoftSilver);
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgBrand))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	UHorizontalBox* UpgTabsCenter = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgTabsCenter"));
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgTabsCenter))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UButton* BtnTabItems = MakeBrassActionBtn(TEXT("Btn_UpgTabItems"), TEXT("ESYA YUKSELTMELERI"), 15, 44.f);
	BtnTabItems->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeTabItemsClicked);
	if (UHorizontalBoxSlot* S = UpgTabsCenter->AddChildToHorizontalBox(BtnTabItems))
	{
		S->SetPadding(FMargin(0.f, 0.f, 6.f, 0.f));
	}

	UButton* BtnTabChar = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_UpgTabChar"), TEXT("KARAKTER YUKSELTMELERI"), Col_SteelRim);
	BtnTabChar->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeTabCharClicked);
	UpgTabsCenter->AddChildToHorizontalBox(BtnTabChar);

	USpacer* UpgTopRightSp = WidgetTree->ConstructWidget<USpacer>(USpacer::StaticClass(), TEXT("UpgTopRightSp"));
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(UpgTopRightSp))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UButton* BtnUpgBack = FRocketYardUIBuilder::MakeButton(WidgetTree, TEXT("Btn_UpgClose"), TEXT("X   GERI"), Col_SteelRim);
	BtnUpgBack->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeCloseClicked);
	if (UHorizontalBoxSlot* S = UpgTopBar->AddChildToHorizontalBox(BtnUpgBack))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	// --- BODY OVERLAY: ITEM UPGRADES (3-COLUMN) vs CHARACTER UPGRADES (PLACEHOLDER) ---
	UOverlay* UpgBodyOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgBodyOv"));
	if (UVerticalBoxSlot* S = UpgMasterVBox->AddChildToVerticalBox(UpgBodyOv))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
	}

	UHorizontalBox* Upg3Col = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("Upg3Col"));
	UpgradeItemColumnsRoot = Upg3Col;
	if (UOverlaySlot* S = UpgBodyOv->AddChildToOverlay(Upg3Col))
	{
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	}

	// === LEFT COLUMN: 6 TOOL SELECTORS + CURRENT (OLD) LEVEL STATS ===
	UVerticalBox* UpgLeftVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgLeftVBox"));
	UOverlay* UpgLeftCard = WrapInRivetedPanel(TEXT("UpgLeftCard"), UpgLeftVBox, FMargin(22.f, 20.f), Tex_IB_PanelFrame);
	USizeBox* UpgLeftSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgLeftSize"));
	UpgLeftSize->SetWidthOverride(356.f);
	UpgLeftSize->AddChild(UpgLeftCard);
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgLeftSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UUniformGridPanel* UpgToolGrid = WidgetTree->ConstructWidget<UUniformGridPanel>(UUniformGridPanel::StaticClass(), TEXT("UpgToolGrid"));
	UpgToolGrid->SetSlotPadding(FMargin(5.f));
	FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, UpgToolGrid, 12.f, HAlign_Center);

	UpgToolSlotBgs.Empty();
	UpgToolLvTexts.Empty();
	const TCHAR* UpgToolNames[FTools::NumLevels] = { TEXT("KAZMA"), TEXT("CAPA"), TEXT("OLTA"), TEXT("KAFA ISIGI"), TEXT("BALTA"), TEXT("MISIR SEPETI") };
	for (int32 Place = 0; Place < UE_ARRAY_COUNT(ShownTools); ++Place)
	{
		const int32 t = ShownTools[Place];
		UButton* ToolBtn = WidgetTree->ConstructWidget<UButton>(UButton::StaticClass(), *FString::Printf(TEXT("Btn_UpgTool_%d"), t));
		FButtonStyle TransStyle;
		FSlateBrush EmptyB; EmptyB.DrawAs = ESlateBrushDrawType::NoDrawType;
		TransStyle.SetNormal(EmptyB); TransStyle.SetHovered(EmptyB); TransStyle.SetPressed(EmptyB);
		ToolBtn->SetStyle(TransStyle);
		if (t == 0) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool0);
		if (t == 1) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool1);
		if (t == 2) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool2);
		if (t == 3) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool3);
		if (t == 4) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool4);
		if (t == 5) ToolBtn->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeSelectTool5);

		USizeBox* TSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("UpgToolSize_%d"), t));
		TSize->SetWidthOverride(138.f);
		TSize->SetHeightOverride(124.f);
		TSize->AddChild(ToolBtn);
		UpgToolGrid->AddChildToUniformGrid(TSize, Place / 2, Place % 2);

		UOverlay* TOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("UpgToolOv_%d"), t));
		if (UButtonSlot* BS = Cast<UButtonSlot>(ToolBtn->AddChild(TOv)))
		{
			BS->SetHorizontalAlignment(HAlign_Fill);
			BS->SetVerticalAlignment(VAlign_Fill);
			BS->SetPadding(FMargin(0.f));
		}

		UImage* TBg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgToolBg_%d"), t), (t == 0) ? Tex_SlotActive : Tex_SlotIdle, FVector2D(138.f, 124.f));
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TBg))
		{
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}
		UpgToolSlotBgs.Add(TBg);

		UImage* TIc = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgToolIc_%d"), t), ToolIcons[t], FVector2D(64.f, 64.f));
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TIc))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 14.f, 0.f, 0.f));
		}

		UTextBlock* TLv = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("UpgToolLv_%d"), t), TEXT("LV. 1"), 11, Col_MustardGold);
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TLv))
		{
			S->SetHorizontalAlignment(HAlign_Right);
			S->SetVerticalAlignment(VAlign_Top);
			S->SetPadding(FMargin(0.f, 10.f, 12.f, 0.f));
		}
		UpgToolLvTexts.Add(TLv);

		UTextBlock* TName = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("UpgToolName_%d"), t), UpgToolNames[t], 12, Col_WarmCream);
		TName->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = TOv->AddChildToOverlay(TName))
		{
			S->SetHorizontalAlignment(HAlign_Center);
			S->SetVerticalAlignment(VAlign_Bottom);
			S->SetPadding(FMargin(0.f, 0.f, 0.f, 10.f));
		}
	}

	// Left Header Strip: MEVCUT SEVIYE • LV. 1
	UOverlay* CurHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgCurHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, CurHdrOv, 10.f);
	UImage* CurHdrBg = MakeTexImage(WidgetTree, TEXT("UpgCurHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 36.f));
	if (UOverlaySlot* S = CurHdrOv->AddChildToOverlay(CurHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	Txt_UpgCurHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCurHeader"), TEXT("MEVCUT SEVIYE  •  LV. 1"), 14, Col_WarmCream);
	Txt_UpgCurHeader->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = CurHdrOv->AddChildToOverlay(Txt_UpgCurHeader)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	Txt_UpgCurLabels.Empty(); Txt_UpgCurVals.Empty(); Bar_UpgCurStats.Empty();
	for (int32 s = 0; s < 3; ++s)
	{
		UHorizontalBox* R = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("UpgCurStatRow_%d"), s));
		FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, R, 3.f);
		UTextBlock* L = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCurLbl_%d"), s), TEXT("Ozellik"), 13, Col_SoftSilver);
		if (UHorizontalBoxSlot* HS = R->AddChildToHorizontalBox(L)) { HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); }
		UTextBlock* V = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCurVal_%d"), s), TEXT("%100"), 13, Col_WarmCream);
		R->AddChildToHorizontalBox(V);
		UProgressBar* PB = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("Bar_UpgCur_%d"), s), SRGB(118, 162, 184, 255), 0.4f);
		FRocketYardUIBuilder::AddToVBox(UpgLeftVBox, PB, 9.f);
		Txt_UpgCurLabels.Add(L); Txt_UpgCurVals.Add(V); Bar_UpgCurStats.Add(PB);
	}

	// === CENTER COLUMN: LIVE 360-DEGREE 3D TOOL STAGE OVER GLOWING FORGE PEDESTAL ===
	UVerticalBox* UpgCenterVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgCenterVBox"));
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgCenterVBox))
	{
		S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		S->SetVerticalAlignment(VAlign_Center);
	}

	USizeBox* Preview3DSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgPreview3DSize"));
	Preview3DSize->SetWidthOverride(520.f);
	Preview3DSize->SetHeightOverride(520.f);
	FRocketYardUIBuilder::AddToVBox(UpgCenterVBox, Preview3DSize, 0.f, HAlign_Center);

	Img_UpgradePreview3D = WidgetTree->ConstructWidget<UImage>(UImage::StaticClass(), TEXT("Img_UpgradePreview3D"));
	Preview3DSize->AddChild(Img_UpgradePreview3D);

	UTextBlock* Rotate360Txt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_Rotate360Hint"), TEXT("<   360° SURUKLE   >"), 14, Col_MustardGold);
	Rotate360Txt->SetJustification(ETextJustify::Center);
	if (UVerticalBoxSlot* RS = UpgCenterVBox->AddChildToVerticalBox(Rotate360Txt))
	{
		RS->SetHorizontalAlignment(HAlign_Center);
		RS->SetPadding(FMargin(0.f, -24.f, 0.f, 0.f));
	}

	// === RIGHT COLUMN: NEW LEVEL (+DELTAS) + PRICE + ANTIQUE-BRASS [YUKSELT] BUTTON ===
	UVerticalBox* UpgRightVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgRightVBox"));
	UOverlay* UpgRightCard = WrapInRivetedPanel(TEXT("UpgRightCard"), UpgRightVBox, FMargin(22.f, 20.f), Tex_IB_PanelFrame);
	USizeBox* UpgRightSize = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), TEXT("UpgRightSize"));
	UpgRightSize->SetWidthOverride(356.f);
	UpgRightSize->AddChild(UpgRightCard);
	if (UHorizontalBoxSlot* S = Upg3Col->AddChildToHorizontalBox(UpgRightSize))
	{
		S->SetVerticalAlignment(VAlign_Center);
	}

	UOverlay* NewHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgNewHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, NewHdrOv, 10.f);
	UImage* NewHdrBg = MakeTexImage(WidgetTree, TEXT("UpgNewHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 36.f));
	if (UOverlaySlot* S = NewHdrOv->AddChildToOverlay(NewHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	Txt_UpgNewHeader = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgNewHeader"), TEXT("YENI SEVIYE  •  LV. 2"), 15, Col_MustardGold);
	Txt_UpgNewHeader->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = NewHdrOv->AddChildToOverlay(Txt_UpgNewHeader)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	Txt_UpgNewLabels.Empty(); Txt_UpgNewVals.Empty(); Bar_UpgNewStats.Empty();
	for (int32 s = 0; s < 3; ++s)
	{
		UHorizontalBox* R = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), *FString::Printf(TEXT("UpgNewStatRow_%d"), s));
		FRocketYardUIBuilder::AddToVBox(UpgRightVBox, R, 3.f);
		UTextBlock* L = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgNewLbl_%d"), s), TEXT("Ozellik"), 13, Col_SoftSilver);
		if (UHorizontalBoxSlot* HS = R->AddChildToHorizontalBox(L)) { HS->SetSize(FSlateChildSize(ESlateSizeRule::Fill)); }
		UTextBlock* V = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgNewVal_%d"), s), TEXT("%130 (+30%)"), 13, Col_CashGreen);
		R->AddChildToHorizontalBox(V);
		UProgressBar* PB = FRocketYardUIBuilder::MakeProgressBar(WidgetTree, *FString::Printf(TEXT("Bar_UpgNew_%d"), s), Col_CashGreen, 0.55f);
		FRocketYardUIBuilder::AddToVBox(UpgRightVBox, PB, 9.f);
		Txt_UpgNewLabels.Add(L); Txt_UpgNewVals.Add(V); Bar_UpgNewStats.Add(PB);
	}

	// Price header
	UOverlay* CostHdrOv = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), TEXT("UpgCostHdrOv"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, CostHdrOv, 10.f);
	UImage* CostHdrBg = MakeTexImage(WidgetTree, TEXT("UpgCostHdrBg"), Tex_IB_HeaderSteel, FVector2D(300.f, 34.f));
	if (UOverlaySlot* S = CostHdrOv->AddChildToOverlay(CostHdrBg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
	UTextBlock* CostHdrTxt = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCostHdr"), TEXT("FIYAT"), 13, Col_WarmCream);
	CostHdrTxt->SetJustification(ETextJustify::Center);
	if (UOverlaySlot* S = CostHdrOv->AddChildToOverlay(CostHdrTxt)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Center); }

	// G-77: paid with money only
	UHorizontalBox* CostRow = WidgetTree->ConstructWidget<UHorizontalBox>(UHorizontalBox::StaticClass(), TEXT("UpgCostRow"));
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, CostRow, 14.f, HAlign_Center);

	auto AddCostTile = [&](const TCHAR* Tag, UTexture2D* IcTex, TObjectPtr<UTextBlock>& OutTxt, float RPad)
	{
		USizeBox* SB = WidgetTree->ConstructWidget<USizeBox>(USizeBox::StaticClass(), *FString::Printf(TEXT("UpgCostBox_%s"), Tag));
		SB->SetWidthOverride(92.f);
		SB->SetHeightOverride(96.f);
		if (UHorizontalBoxSlot* S = CostRow->AddChildToHorizontalBox(SB))
		{
			S->SetPadding(FMargin(0.f, 0.f, RPad, 0.f));
		}
		UOverlay* Ov = WidgetTree->ConstructWidget<UOverlay>(UOverlay::StaticClass(), *FString::Printf(TEXT("UpgCostOv_%s"), Tag));
		SB->AddChild(Ov);
		UImage* Bg = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgCostBg_%s"), Tag), Tex_SlotIdle, FVector2D(92.f, 96.f));
		if (UOverlaySlot* S = Ov->AddChildToOverlay(Bg)) { S->SetHorizontalAlignment(HAlign_Fill); S->SetVerticalAlignment(VAlign_Fill); }
		UImage* Ic = MakeTexImage(WidgetTree, *FString::Printf(TEXT("UpgCostIc_%s"), Tag), IcTex, FVector2D(46.f, 46.f));
		if (UOverlaySlot* S = Ov->AddChildToOverlay(Ic)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Top); S->SetPadding(FMargin(0.f, 12.f, 0.f, 0.f)); }
		OutTxt = FRocketYardUIBuilder::MakeText(WidgetTree, *FString::Printf(TEXT("Txt_UpgCost_%s"), Tag), TEXT("0/0"), 13, Col_CashGreen);
		OutTxt->SetJustification(ETextJustify::Center);
		if (UOverlaySlot* S = Ov->AddChildToOverlay(OutTxt)) { S->SetHorizontalAlignment(HAlign_Center); S->SetVerticalAlignment(VAlign_Bottom); S->SetPadding(FMargin(0.f, 0.f, 0.f, 9.f)); }
	};
	AddCostTile(TEXT("Cash"), Tex_IconCoin, Txt_UpgCostCash, 0.f);

	// Antique-Brass Riveted [YUKSELT] Button
	Btn_UpgAction = MakeBrassActionBtn(TEXT("Btn_UpgAction"), TEXT("YUKSELT"), 18, 52.f, &Txt_UpgActionLabel);
	Btn_UpgAction->OnClicked.AddDynamic(this, &UWBP_MainHUDBase::HandleUpgradeActionClicked);
	FRocketYardUIBuilder::AddToVBox(UpgRightVBox, Btn_UpgAction, 2.f);

	// === CHARACTER UPGRADES PLACEHOLDER VIEW ===
	UVerticalBox* CharPhVBox = WidgetTree->ConstructWidget<UVerticalBox>(UVerticalBox::StaticClass(), TEXT("UpgCharPhVBox"));
	UTextBlock* CharPhTitle = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCharPhTitle"), TEXT("KARAKTER YUKSELTMELERI"), 22, Col_MustardGold);
	CharPhTitle->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(CharPhVBox, CharPhTitle, 10.f, HAlign_Center);
	UTextBlock* CharPhSub = FRocketYardUIBuilder::MakeText(WidgetTree, TEXT("Txt_UpgCharPhSub"), TEXT("YAKINDA EKLENECEK"), 15, Col_SoftSilver);
	CharPhSub->SetJustification(ETextJustify::Center);
	FRocketYardUIBuilder::AddToVBox(CharPhVBox, CharPhSub, 4.f, HAlign_Center);
	UOverlay* CharPhCard = WrapInRivetedPanel(TEXT("UpgCharPhCard"), CharPhVBox, FMargin(48.f, 36.f), Tex_IB_PanelFrame);
	CharPhCard->SetVisibility(ESlateVisibility::Collapsed);
	UpgradeCharPlaceholderRoot = CharPhCard;
	if (UOverlaySlot* S = UpgBodyOv->AddChildToOverlay(CharPhCard))
	{
		S->SetHorizontalAlignment(HAlign_Center);
		S->SetVerticalAlignment(VAlign_Center);
	}
}

void UWBP_MainHUDBase::EnsureUpgradePreviewStage()
{
	UWorld* World = GetWorld();
	if (!World)
	{
		return;
	}
	if (!UpgradePreviewStage || !UpgradePreviewStage->IsValidLowLevel())
	{
		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		UpgradePreviewStage = World->SpawnActor<AItemUpgradePreviewStage>(
			AItemUpgradePreviewStage::StaticClass(),
			FVector(0.f, 0.f, -2500.f),
			FRotator::ZeroRotator,
			Params);
	}
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->SetStageActive(true);
		if (Mat_ItemPreview3D && Img_UpgradePreview3D)
		{
			if (!UpgradePreviewMID)
			{
				UpgradePreviewMID = UMaterialInstanceDynamic::Create(Mat_ItemPreview3D, this);
			}
			if (UpgradePreviewMID && UpgradePreviewStage->GetRenderTarget())
			{
				UpgradePreviewMID->SetTextureParameterValue(TEXT("PreviewRT"), UpgradePreviewStage->GetRenderTarget());
				FSlateBrush B;
				B.SetResourceObject(UpgradePreviewMID);
				B.ImageSize = FVector2D(520.f, 520.f);
				B.DrawAs = ESlateBrushDrawType::Image;
				Img_UpgradePreview3D->SetBrush(B);
			}
		}
	}
}

void UWBP_MainHUDBase::OpenUpgradeMenu()
{
	// Only one window at a time (F2-04)
	if (const APC_PrisonerController_K2* Manager = GetOwningPlayer<APC_PrisonerController_K2>())
	{
		if (Manager->IsWindowOpen())
		{
			return;
		}
	}
	if (bIsInventoryOpen)
	{
		SetInventoryOpen(false);
	}
	if (bIsPauseOpen)
	{
		SetPauseOpen(false);
	}

	bIsUpgradeOpen = true;
	bUpgradeShowingCharTab = false;
	bIsRotatingUpgrade3D = false;

	if (UpgradeOverlayRoot)
	{
		UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Visible);
	}
	if (UpgradeItemColumnsRoot)
	{
		UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Visible);
	}
	if (UpgradeCharPlaceholderRoot)
	{
		UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Collapsed);
	}

	EnsureUpgradePreviewStage();
	SelectUpgradeTool(SelectedUpgradeTool);

	if (APlayerController* PC = GetOwningPlayer())
	{
		FInputModeGameAndUI Mode;
		Mode.SetWidgetToFocus(TakeWidget());
		Mode.SetLockMouseToViewportBehavior(EMouseLockMode::DoNotLock);
		PC->SetInputMode(Mode);
		PC->SetShowMouseCursor(true);
	}
}

void UWBP_MainHUDBase::OpenPickBench()
{
	OpenUpgradeAt(FTools::Pick);
}

void UWBP_MainHUDBase::OpenUpgradeAt(int32 ToolIdx)
{
	SelectedUpgradeTool = FMath::Clamp(ToolIdx, 0, FTools::NumLevels - 1);
	OpenUpgradeMenu();
}

void UWBP_MainHUDBase::CloseUpgradeMenu()
{
	bIsUpgradeOpen = false;
	bIsRotatingUpgrade3D = false;

	if (UpgradeOverlayRoot)
	{
		UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Collapsed);
	}
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->SetStageActive(false);
	}
	if (APlayerController* PC = GetOwningPlayer())
	{
		APC_PrisonerController_K2::ReleaseWindow(PC, nullptr);
	}
}

void UWBP_MainHUDBase::SelectUpgradeTool(int32 ToolIdx)
{
	SelectedUpgradeTool = FMath::Clamp(ToolIdx, 0, FTools::NumLevels - 1);

	if (UpgradePreviewStage)
	{
		const ACH_Prisoner* Prisoner = GetOwningPlayer() ? Cast<ACH_Prisoner>(GetOwningPlayer()->GetPawn()) : nullptr;
		const FTools* Tools = Prisoner ? Prisoner->GetToolsComponent() : GetDefault<FTools>();
		UStaticMesh* OptionalReel = nullptr;
		UStaticMesh* MainMesh = Tools->GetToolPreviewMesh(SelectedUpgradeTool, OptionalReel);
		UpgradePreviewStage->ShowToolMesh(SelectedUpgradeTool, Tools->GetToolLevel(SelectedUpgradeTool), MainMesh, OptionalReel);
	}

	RefreshUpgradeWorkbenchUI();
}

void UWBP_MainHUDBase::RefreshUpgradeWorkbenchUI()
{
	APlayerController* PC = GetOwningPlayer();
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;

	// 1. Update the Tool Selector Slot Frames (Active Gold vs Normal Iron) & LV badges
	for (int32 t = 0; t < UpgToolSlotBgs.Num(); ++t)
	{
		const bool bSel = (ShownTools[t] == SelectedUpgradeTool);
		if (UpgToolSlotBgs[t])
		{
			if (UTexture2D* Tex = bSel ? Tex_SlotActive.Get() : Tex_SlotIdle.Get())
			{
				FSlateBrush B;
				B.SetResourceObject(Tex);
				B.ImageSize = FVector2D(138.f, 124.f);
				B.DrawAs = ESlateBrushDrawType::Image;
				UpgToolSlotBgs[t]->SetBrush(B);
			}
		}
		if (UpgToolLvTexts.IsValidIndex(t) && UpgToolLvTexts[t])
		{
			const int32 Lv = Prisoner ? Prisoner->GetToolLevel(ShownTools[t]) : 1;
			UpgToolLvTexts[t]->SetText(FText::FromString(FString::Printf(TEXT("LV. %d"), Lv)));
		}
	}

	const int32 CurLv = Prisoner ? Prisoner->GetToolLevel(SelectedUpgradeTool) : 1;
	const bool bIsMax = (CurLv >= ACH_Prisoner::MaxToolLevel);
	const int32 NextLv = FMath::Min(CurLv + 1, ACH_Prisoner::MaxToolLevel);

	if (Txt_UpgCurHeader)
	{
		Txt_UpgCurHeader->SetText(FText::FromString(FString::Printf(TEXT("MEVCUT SEVIYE  •  LV. %d"), CurLv)));
	}
	if (Txt_UpgNewHeader)
	{
		Txt_UpgNewHeader->SetText(FText::FromString(bIsMax
			? TEXT("MAKSIMUM SEVIYE  •  LV. 5")
			: FString::Printf(TEXT("YENI SEVIYE  •  LV. %d"), NextLv)));
	}

	// 2. Populate 3 Stat Comparison Rows per Tool
	struct FStatRowData
	{
		FString Label;
		FString CurText;
		float CurPct = 0.f;
		FString NewText;
		float NewPct = 0.f;
	};
	FStatRowData Rows[3];

	if (SelectedUpgradeTool == FTools::Pick)
	{
		// G-72: the one thing a pick level changes, from the same table the mine digs by
		float First = 112.f;
		if (const TActorIterator<ADailyCave> Cave(GetWorld()); Cave)
		{
			First = Cave->GetFirstDigWidth();
		}
		const int32 Cur = FMath::RoundToInt(First + UCOMP_PrisonerTools::GetDigWider(CurLv));
		const int32 New = FMath::RoundToInt(First + UCOMP_PrisonerTools::GetDigWider(NextLv));
		const float Most = FMath::Max(1.f, First + UCOMP_PrisonerTools::GetDigWider(ACH_Prisoner::MaxToolLevel));
		Rows[0] = { TEXT("Kazi Genisligi"), FString::Printf(TEXT("%d cm"), Cur), Cur / Most, bIsMax ? FString::Printf(TEXT("%d cm"), Cur) : FString::Printf(TEXT("%d cm (+%d)"), New, New - Cur), New / Most };
	}
	else if (SelectedUpgradeTool == FTools::Axe)
	{
		// G-82: how many blows fell a tree
		const TActorIterator<AChoppableTree> Tree(GetWorld());
		const float Health = Tree ? static_cast<float>(Tree->MaxHealth) : 8.f;
		auto Blows = [Health](int32 Level) { return FMath::CeilToInt(Health / FTools::GetChopPower(Level) - 0.01f); };
		const float Most = FTools::GetChopPower(ACH_Prisoner::MaxToolLevel);
		const FString Cur = FString::Printf(TEXT("%d vurus"), Blows(CurLv));
		Rows[0] = { TEXT("Agaci Devirme"), Cur, FTools::GetChopPower(CurLv) / Most, bIsMax ? Cur : FString::Printf(TEXT("%d vurus (-%d)"), Blows(NextLv), Blows(CurLv) - Blows(NextLv)), FTools::GetChopPower(NextLv) / Most };
	}
	else if (SelectedUpgradeTool == FTools::Basket)
	{
		const int32 Cur = ACaveOddity::GetBasketMostAt(CurLv);
		const int32 New = ACaveOddity::GetBasketMostAt(NextLv);
		const float Most = FMath::Max(1.f, static_cast<float>(ACaveOddity::GetBasketMostAt(ACH_Prisoner::MaxToolLevel)));
		Rows[0] = { TEXT("Aldigi Misir"), FString::Printf(TEXT("%d tane"), Cur), Cur / Most, bIsMax ? FString::Printf(TEXT("%d tane"), Cur) : FString::Printf(TEXT("%d tane (+%d)"), New, New - Cur), New / Most };
	}
	else if (SelectedUpgradeTool == 1) // Capa
	{
		const int32 CurBonus = (CurLv - 1) * 15;
		const int32 NewBonus = (NextLv - 1) * 15;
		const int32 CurSpd = 100 + (CurLv - 1) * 20;
		const int32 NewSpd = 100 + (NextLv - 1) * 20;
		const int32 CurStam = 100 - (CurLv - 1) * 10;
		const int32 NewStam = 100 - (NextLv - 1) * 10;
		Rows[0] = { TEXT("Ek Urun Sansi"), FString::Printf(TEXT("%%%d"), CurBonus), CurBonus / 60.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurBonus) : FString::Printf(TEXT("%%%d (+15%%)"), NewBonus), NewBonus / 60.f };
		Rows[1] = { TEXT("Hasat Hizi"),    FString::Printf(TEXT("%%%d"), CurSpd),   CurSpd / 180.f,  bIsMax ? FString::Printf(TEXT("%%%d"), CurSpd)   : FString::Printf(TEXT("%%%d (+20%%)"), NewSpd),   NewSpd / 180.f };
		Rows[2] = { TEXT("Stamina"),       FString::Printf(TEXT("%%%d"), CurStam),  CurStam / 100.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurStam)  : FString::Printf(TEXT("%%%d (-10%%)"), NewStam),  NewStam / 100.f };
	}
	else if (SelectedUpgradeTool == 2) // Olta
	{
		const int32 CurBand = 18 + (CurLv - 1) * 4;
		const int32 NewBand = 18 + (NextLv - 1) * 4;
		const int32 CurRare = 10 + (CurLv - 1) * 9;
		const int32 NewRare = 10 + (NextLv - 1) * 9;
		const int32 CurReel = 100 + (CurLv - 1) * 18;
		const int32 NewReel = 100 + (NextLv - 1) * 18;
		Rows[0] = { TEXT("Yesil Bant"),   FString::Printf(TEXT("+/-%d%%"), CurBand), CurBand / 34.f, bIsMax ? FString::Printf(TEXT("+/-%d%%"), CurBand) : FString::Printf(TEXT("+/-%d%% (+4%%)"), NewBand), NewBand / 34.f };
		Rows[1] = { TEXT("Nadir Sans"),   FString::Printf(TEXT("%%%d"), CurRare),    CurRare / 46.f, bIsMax ? FString::Printf(TEXT("%%%d"), CurRare)    : FString::Printf(TEXT("%%%d (+9%%)"), NewRare),    NewRare / 46.f };
		Rows[2] = { TEXT("Cekme Hizi"),   FString::Printf(TEXT("%%%d"), CurReel),    CurReel / 172.f,bIsMax ? FString::Printf(TEXT("%%%d"), CurReel)    : FString::Printf(TEXT("%%%d (+18%%)"), NewReel),   NewReel / 172.f };
	}
	else // El Feneri
	{
		const int32 CurRange = 12 + (CurLv - 1) * 4;
		const int32 NewRange = 12 + (NextLv - 1) * 4;
		const int32 CurBri = 100 + (CurLv - 1) * 35;
		const int32 NewBri = 100 + (NextLv - 1) * 35;
		const int32 CurCone = 36 + (CurLv - 1) * 5;
		const int32 NewCone = 36 + (NextLv - 1) * 5;
		Rows[0] = { TEXT("Isik Menzili"), FString::Printf(TEXT("%dm"), CurRange),  CurRange / 28.f, bIsMax ? FString::Printf(TEXT("%dm"), CurRange)  : FString::Printf(TEXT("%dm (+4m)"), NewRange),    NewRange / 28.f };
		Rows[1] = { TEXT("Parlaklik"),    FString::Printf(TEXT("%%%d"), CurBri),   CurBri / 240.f,  bIsMax ? FString::Printf(TEXT("%%%d"), CurBri)   : FString::Printf(TEXT("%%%d (+35%%)"), NewBri),   NewBri / 240.f };
		Rows[2] = { TEXT("Koni Acisi"),   FString::Printf(TEXT("%d°"), CurCone),   CurCone / 58.f,  bIsMax ? FString::Printf(TEXT("%d°"), CurCone)   : FString::Printf(TEXT("%d° (+5°)"), NewCone),     NewCone / 58.f };
	}

	for (int32 s = 0; s < 3; ++s)
	{
		// a row without a label is not used by this tool
		const ESlateVisibility Shown = Rows[s].Label.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::SelfHitTestInvisible;
		for (UWidget* W : TArray<UWidget*>{ Txt_UpgCurLabels.IsValidIndex(s) ? Txt_UpgCurLabels[s] : nullptr, Txt_UpgCurVals.IsValidIndex(s) ? Txt_UpgCurVals[s] : nullptr, Bar_UpgCurStats.IsValidIndex(s) ? Bar_UpgCurStats[s] : nullptr,
			Txt_UpgNewLabels.IsValidIndex(s) ? Txt_UpgNewLabels[s] : nullptr, Txt_UpgNewVals.IsValidIndex(s) ? Txt_UpgNewVals[s] : nullptr, Bar_UpgNewStats.IsValidIndex(s) ? Bar_UpgNewStats[s] : nullptr })
		{
			if (W)
			{
				W->SetVisibility(Shown);
			}
		}
		if (Txt_UpgCurLabels.IsValidIndex(s) && Txt_UpgCurLabels[s]) Txt_UpgCurLabels[s]->SetText(FText::FromString(Rows[s].Label));
		if (Txt_UpgCurVals.IsValidIndex(s)   && Txt_UpgCurVals[s])   Txt_UpgCurVals[s]->SetText(FText::FromString(Rows[s].CurText));
		if (Bar_UpgCurStats.IsValidIndex(s)  && Bar_UpgCurStats[s])  Bar_UpgCurStats[s]->SetPercent(FMath::Clamp(Rows[s].CurPct, 0.05f, 1.f));

		if (Txt_UpgNewLabels.IsValidIndex(s) && Txt_UpgNewLabels[s]) Txt_UpgNewLabels[s]->SetText(FText::FromString(Rows[s].Label));
		if (Txt_UpgNewVals.IsValidIndex(s)   && Txt_UpgNewVals[s])   Txt_UpgNewVals[s]->SetText(FText::FromString(Rows[s].NewText));
		if (Bar_UpgNewStats.IsValidIndex(s)  && Bar_UpgNewStats[s])  Bar_UpgNewStats[s]->SetPercent(FMath::Clamp(Rows[s].NewPct, 0.05f, 1.f));
	}

	// 3. Update the price & [YUKSELT] Button State
	const bool bCanAfford = Prisoner && Prisoner->CanAffordToolUpgrade(SelectedUpgradeTool);

	if (Txt_UpgCostCash)
	{
		Txt_UpgCostCash->SetText(bIsMax ? FText::FromString(TEXT("MAX")) : FText::FromString(FString::Printf(TEXT("$%d"), ACH_Prisoner::GetUpgradePrice(CurLv))));
		Txt_UpgCostCash->SetColorAndOpacity(FSlateColor((bIsMax || bCanAfford) ? Col_MustardGold : Col_FadedRed));
	}

	if (Btn_UpgAction)
	{
		Btn_UpgAction->SetIsEnabled(!bIsMax && bCanAfford);
	}
	if (Txt_UpgActionLabel)
	{
		Txt_UpgActionLabel->SetText(FText::FromString(bIsMax ? TEXT("MAKSIMUM SEVIYE") : (bCanAfford ? TEXT("YUKSELT") : TEXT("PARAN YETMIYOR"))));
	}
}

void UWBP_MainHUDBase::HandleOpenUpgradesFromInvClicked()
{
	OpenUpgradeMenu();
}

void UWBP_MainHUDBase::HandleUpgradeCloseClicked()
{
	CloseUpgradeMenu();
}

void UWBP_MainHUDBase::HandleUpgradeTabItemsClicked()
{
	bUpgradeShowingCharTab = false;
	if (UpgradeItemColumnsRoot)     UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Visible);
	if (UpgradeCharPlaceholderRoot) UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UpgradePreviewStage)        UpgradePreviewStage->SetStageActive(true);
	RefreshUpgradeWorkbenchUI();
}

void UWBP_MainHUDBase::HandleUpgradeTabCharClicked()
{
	bUpgradeShowingCharTab = true;
	if (UpgradeItemColumnsRoot)     UpgradeItemColumnsRoot->SetVisibility(ESlateVisibility::Collapsed);
	if (UpgradeCharPlaceholderRoot) UpgradeCharPlaceholderRoot->SetVisibility(ESlateVisibility::Visible);
	if (UpgradePreviewStage)        UpgradePreviewStage->SetStageActive(false);
}

void UWBP_MainHUDBase::HandleUpgradeSelectTool0() { SelectUpgradeTool(0); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool1() { SelectUpgradeTool(1); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool2() { SelectUpgradeTool(2); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool3() { SelectUpgradeTool(3); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool4() { SelectUpgradeTool(4); }
void UWBP_MainHUDBase::HandleUpgradeSelectTool5() { SelectUpgradeTool(5); }

void UWBP_MainHUDBase::HandleUpgradeActionClicked()
{
	if (APlayerController* PC = GetOwningPlayer())
	{
		if (ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(PC->GetPawn()))
		{
			if (Prisoner->CanAffordToolUpgrade(SelectedUpgradeTool))
			{
				Prisoner->GetToolsComponent()->Server_UpgradeTool(SelectedUpgradeTool);
				if (UpgradePreviewStage)
				{
					// Immediately snap on the new tier's 3D attachment + trigger golden flash!
					const int32 PreviewNextLv = FMath::Min(Prisoner->GetToolLevel(SelectedUpgradeTool) + (Prisoner->HasAuthority() ? 0 : 1), ACH_Prisoner::MaxToolLevel);
					UpgradePreviewStage->UpdateToolUpgradeAttachments(SelectedUpgradeTool, PreviewNextLv);
					UpgradePreviewStage->TriggerUpgradeFlash();
				}
				RefreshUpgradeWorkbenchUI();
			}
		}
	}
}
