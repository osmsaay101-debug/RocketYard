#include "UI/WBP_TradeWindow.h"
#include "UI/RYKit.h"
#include "UI/RYScrapStyle.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/Overlay.h"
#include "Components/OverlaySlot.h"
#include "Components/ProgressBar.h"
#include "Components/ScaleBox.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/Spacer.h"
#include "Components/TextBlock.h"
#include "Components/UniformGridPanel.h"
#include "Components/UniformGridSlot.h"
#include "Components/VerticalBox.h"
#include "Components/VerticalBoxSlot.h"
#include "Core/RYTrade.h"
#include "Engine/Texture2D.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/TradeGoodsStage.h"
#include "UI/WBP_SettingsPanel.h"

using RYUI = FRocketYardUIBuilder;

namespace
{
	constexpr int32 CardColumns = 4;
	const FVector2D PageSize(1920.0, 1080.0);
	const FVector2D CardStep(274.0, 282.0);

	UImage* Kit(UWidgetTree* Tree, FName Name, const TCHAR* Piece, const FVector2D& Size)
	{
		UImage* Img = Tree->ConstructWidget<UImage>(UImage::StaticClass(), Name);
		Img->SetBrush(RYKit::Picture(Piece, Size));
		Img->SetVisibility(ESlateVisibility::HitTestInvisible);
		return Img;
	}

	/** In the middle of a place of the page */
	void Put(UCanvasPanel* Page, UWidget* Child, const FVector2D& Middle, const FVector2D& Size = FVector2D::ZeroVector)
	{
		UCanvasPanelSlot* S = Page->AddChildToCanvas(Child);
		S->SetAlignment(FVector2D(0.5f, 0.5f));
		S->SetPosition(Middle);
		S->SetSize(Size);
		S->SetAutoSize(Size.IsZero());
	}

	template <class T>
	T* Make(UWidgetTree* Tree, FName Name)
	{
		return Tree->ConstructWidget<T>(T::StaticClass(), Name);
	}

	UVerticalBoxSlot* AddV(UVerticalBox* Box, UWidget* Child, float Below = 0.f, bool bFill = false)
	{
		UVerticalBoxSlot* S = Box->AddChildToVerticalBox(Child);
		S->SetPadding(FMargin(0.f, 0.f, 0.f, Below));
		if (bFill)
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
		return S;
	}

	UHorizontalBoxSlot* AddH(UHorizontalBox* Box, UWidget* Child, float Before = 0.f, bool bFill = false)
	{
		UHorizontalBoxSlot* S = Box->AddChildToHorizontalBox(Child);
		S->SetPadding(FMargin(Before, 0.f, 0.f, 0.f));
		S->SetVerticalAlignment(VAlign_Center);
		if (bFill)
		{
			S->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		}
		return S;
	}

	UTextBlock* Line(UWidgetTree* Tree, FName Name, int32 Size, const FLinearColor& Color, const FString& Text = FString())
	{
		UTextBlock* T = RYUI::MakeText(Tree, Name, Text, Size, Color);
		T->SetAutoWrapText(false);
		return T;
	}

	USizeBox* Sized(UWidgetTree* Tree, FName Name, UWidget* Child, float Width, float Height)
	{
		USizeBox* Box = Make<USizeBox>(Tree, Name);
		if (Width > 0.f)
		{
			Box->SetWidthOverride(Width);
		}
		if (Height > 0.f)
		{
			Box->SetHeightOverride(Height);
		}
		Box->AddChild(Child);
		return Box;
	}

	/** FString::ToUpper knows only A..Z */
	FString Capitals(FString Text)
	{
		return RYScrap::Upper(Text);
	}

	/** Long names get smaller instead of running out of the card */
	UScaleBox* Shrinking(UWidgetTree* Tree, FName Name, UWidget* Child)
	{
		UScaleBox* Box = Make<UScaleBox>(Tree, Name);
		Box->SetStretch(EStretch::ScaleToFit);
		Box->SetStretchDirection(EStretchDirection::DownOnly);
		Box->AddChild(Child);
		return Box;
	}
}

USettingsPanelClick* UWBP_TradeWindow::MakeClick(TFunction<void()> Fn)
{
	USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
	Click->Callback = MoveTemp(Fn);
	Clicks.Add(Click);
	return Click;
}

UButton* UWBP_TradeWindow::AddButton(UHorizontalBox* Row, FName Name, const FString& Label, int32 FontSize, float Width, float Height, const FLinearColor& Fill, TFunction<void()> Click)
{
	UButton* Btn = RYUI::MakeFlatButton(WidgetTree, Name, Label, FontSize, Fill);
	if (Label.Len() == 1)
	{
		Btn->GetContent()->SetRenderTranslation(FVector2D(0.f, -3.f)); // these signs sit low in the font
	}
	USettingsPanelClick* Handler = MakeClick(MoveTemp(Click));
	Btn->OnClicked.AddDynamic(Handler, &USettingsPanelClick::HandleClicked);
	AddH(Row, Sized(WidgetTree, FName(*(Name.ToString() + TEXT("_Size"))), Btn, Width, Height), Row->GetChildrenCount() > 0 ? 8.f : 0.f);
	return Btn;
}

void UWBP_TradeWindow::BuildLayout()
{
	// G-215: the trader's table: the goods on a cloth, the chosen one on a tin plate beside it, over the whole screen
	UOverlay* Root = Make<UOverlay>(WidgetTree, TEXT("TradeRoot"));
	WidgetTree->RootWidget = Root;
	auto Whole = [Root](UWidget* Child)
	{
		UOverlaySlot* S = Root->AddChildToOverlay(Child);
		S->SetHorizontalAlignment(HAlign_Fill);
		S->SetVerticalAlignment(VAlign_Fill);
	};
	UImage* Wood = Make<UImage>(WidgetTree, TEXT("TradeWood"));
	Wood->SetBrush(RYKit::Picture(TEXT("Wood"), FVector2D(1920.0, 1200.0)));
	Whole(Wood);
	UScaleBox* Fit = Make<UScaleBox>(WidgetTree, TEXT("TradeFit"));
	Fit->SetStretch(EStretch::ScaleToFit);
	Whole(Fit);
	UCanvasPanel* Table = Make<UCanvasPanel>(WidgetTree, TEXT("TradePanel"));
	Fit->AddChild(Sized(WidgetTree, TEXT("TradePanelSize"), Table, PageSize.X, PageSize.Y));

	const UCOMP_Trader* Trader = GetTrader();
	BuildTop(Table, Capitals(FRYTrade::GetBuyerName(Trader ? Trader->BuyerId : FRYTrade::BlackMarket).ToString()));
	BuildCards(Table);

	UBorder* Plate = Make<UBorder>(WidgetTree, TEXT("TradeDetail"));
	Plate->SetBrush(RYKit::Panel(0.85f));
	Plate->SetPadding(FMargin(46.f, 34.f, 46.f, 34.f));
	Put(Table, Plate, FVector2D(1541.0, 601.0), FVector2D(662.0, 902.0));
	UVerticalBox* Pages = Make<UVerticalBox>(WidgetTree, TEXT("TradePages"));
	Plate->SetContent(Pages);
	Page_Buy = Make<UVerticalBox>(WidgetTree, TEXT("Page_Buy"));
	Page_Sell = Make<UVerticalBox>(WidgetTree, TEXT("Page_Sell"));
	AddV(Pages, Page_Buy, 0.f, true);
	AddV(Pages, Page_Sell, 0.f, true);
	BuildBuyPage(Page_Buy);
	BuildSellPage(Page_Sell);

	Txt_Answer = RYUI::MakeText(WidgetTree, TEXT("Txt_Answer"), FString(), 15, RYStyle::TextDim);
	Txt_Answer->SetJustification(ETextJustify::Center);
	AddV(Pages, Sized(WidgetTree, TEXT("Txt_Answer_Size"), Txt_Answer, 0.f, 44.f))->SetPadding(FMargin(0.f, 6.f, 0.f, 0.f));
}

void UWBP_TradeWindow::BuildTop(UCanvasPanel* Table, const FString& Title)
{
	// The money as the game screen has it
	UBorder* Money = RYUI::MakePlate(WidgetTree, TEXT("TradeMoney"));
	Money->SetPadding(FMargin(16.f, 0.f, 18.f, 4.f));
	Money->SetHorizontalAlignment(HAlign_Center);
	Money->SetVerticalAlignment(VAlign_Center);
	Put(Table, Money, FVector2D(204.0, 74.0), FVector2D(368.0, 72.0));
	UHorizontalBox* Coins = Make<UHorizontalBox>(WidgetTree, TEXT("TradeMoneyRow"));
	Money->SetContent(Coins);
	auto AddCoins = [&](const TCHAR* Name, const TCHAR* Icon)
	{
		UImage* Img = Make<UImage>(WidgetTree, FName(*FString::Printf(TEXT("Img_%s"), Name)));
		if (UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, Icon))
		{
			Img->SetBrushFromTexture(Tex);
		}
		Img->SetDesiredSizeOverride(FVector2D(28.f, 28.f));
		AddH(Coins, Img, Coins->GetChildrenCount() > 0 ? 20.f : 0.f);
		UTextBlock* Text = Line(WidgetTree, FName(*FString::Printf(TEXT("Txt_%s"), Name)), 16, RYStyle::TextMain);
		AddH(Coins, Text, 8.f);
		return Text;
	};
	Txt_Pocket = AddCoins(TEXT("Pocket"), TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Coins.T_Icon_IB_Coins"));
	Txt_Vault = AddCoins(TEXT("Vault"), TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Safe.T_Icon_IB_Safe"));

	Put(Table, RYKit::TapeLine(WidgetTree, TEXT("TradeTitleTape"), Title, 24, -1.f, TEXT("Txt_TradeTitle")), FVector2D(622.0, 74.0), FVector2D(416.0, 78.0));

	auto AddRow = [&](FName Name, const FVector2D& Middle)
	{
		UHorizontalBox* Row = Make<UHorizontalBox>(WidgetTree, Name);
		Put(Table, Row, Middle);
		return Row;
	};
	UHorizontalBox* Deposits = AddRow(TEXT("TradeDeposits"), FVector2D(1056.0, 74.0));
	Btn_DepositHalf = AddButton(Deposits, TEXT("Btn_DepositHalf"), TEXT("Yarısını kasaya koy"), 12, 196.f, 54.f, RYStyle::BtnFill, [this]() { Deposit(false); });
	Btn_DepositAll = AddButton(Deposits, TEXT("Btn_DepositAll"), TEXT("Hepsini kasaya koy"), 12, 196.f, 54.f, RYStyle::BtnFill, [this]() { Deposit(true); });

	UHorizontalBox* Tabs = AddRow(TEXT("TradeTabs"), FVector2D(1486.0, 74.0));
	if (GetMarket())
	{
		Btn_TabBuy = AddButton(Tabs, TEXT("Btn_TabBuy"), TEXT("ALIŞ"), 17, 180.f, 64.f, RYStyle::BtnFill, [this]() { ShowTab(false); });
	}
	Btn_TabSell = AddButton(Tabs, TEXT("Btn_TabSell"), TEXT("SATIŞ"), 17, 180.f, 64.f, RYStyle::BtnFill, [this]() { ShowTab(true); });

	UButton* CloseX = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_TradeCloseX"), TEXT("X"), 19, RYStyle::BadFill);
	USettingsPanelClick* Close = MakeClick([this]() { CloseWindow(ERYWindowCloseReason::Escape); });
	CloseX->OnClicked.AddDynamic(Close, &USettingsPanelClick::HandleClicked);
	Put(Table, CloseX, FVector2D(1836.0, 74.0), FVector2D(68.0, 64.0));
}

void UWBP_TradeWindow::BuildCards(UCanvasPanel* Table)
{
	const FVector2D ClothMiddle(621.0, 590.0);
	Put(Table, Kit(WidgetTree, TEXT("TradeCloth"), TEXT("Table"), FVector2D(1156.0, 894.0)), ClothMiddle, FVector2D(1156.0, 894.0));
	Txt_Empty = Line(WidgetTree, TEXT("Txt_Empty"), 20, RYStyle::TextMain);
	Put(Table, Txt_Empty, ClothMiddle);

	Cards.Reset();
	const int32 CardRows = ATradeGoodsStage::Places / CardColumns;
	for (int32 i = 0; i < ATradeGoodsStage::Places; ++i)
	{
		auto Named = [i](const TCHAR* Part) { return FName(*FString::Printf(TEXT("Goods%d_%s"), i, Part)); };
		FCard& Card = Cards.AddDefaulted_GetRef();
		UOverlay* CardOver = Make<UOverlay>(WidgetTree, Named(TEXT("Ov")));
		Card.Root = Sized(WidgetTree, Named(TEXT("Size")), CardOver, CardStep.X - 14.0, CardStep.Y - 10.0);
		Put(Table, Card.Root, ClothMiddle + FVector2D((i % CardColumns - (CardColumns - 1) * 0.5) * CardStep.X, (i / CardColumns - (CardRows - 1) * 0.5) * CardStep.Y));

		// The cloth itself is the button; it gets lighter under the mouse
		Card.Button = Make<UButton>(WidgetTree, FName(*FString::Printf(TEXT("Btn_Goods_%d"), i)));
		FButtonStyle Bare;
		Bare.SetNormal(RYUI::MakeRoundedBrush(FLinearColor::Transparent, FLinearColor::Transparent, 16.f, 0.f));
		Bare.SetHovered(RYUI::MakeRoundedBrush(FLinearColor(1.f, 1.f, 1.f, 0.07f), FLinearColor::Transparent, 16.f, 0.f));
		Bare.SetPressed(RYUI::MakeRoundedBrush(FLinearColor(0.f, 0.f, 0.f, 0.16f), FLinearColor::Transparent, 16.f, 0.f));
		Card.Button->SetStyle(Bare);
		USettingsPanelClick* Click = MakeClick([this, i]()
		{
			const int32 At = Page * ATradeGoodsStage::Places + i;
			Choose(Goods.IsValidIndex(At) ? Goods[At].Item.ItemId : NAME_None);
		});
		Card.Button->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
		USettingsPanelClick* Over1 = MakeClick([this, i]() { if (Stage) { Stage->SetTurning(i); } });
		Card.Button->OnHovered.AddDynamic(Over1, &USettingsPanelClick::HandleClicked);
		USettingsPanelClick* Off = MakeClick([this]() { if (Stage) { Stage->SetTurning(INDEX_NONE); } });
		Card.Button->OnUnhovered.AddDynamic(Off, &USettingsPanelClick::HandleClicked);
		UOverlaySlot* BtnSlot = CardOver->AddChildToOverlay(Card.Button);
		BtnSlot->SetHorizontalAlignment(HAlign_Fill);
		BtnSlot->SetVerticalAlignment(VAlign_Fill);

		// Everything on the card lets the mouse through to its button
		UVerticalBox* Column = Make<UVerticalBox>(WidgetTree, Named(TEXT("Column")));
		Column->SetVisibility(ESlateVisibility::HitTestInvisible);
		UOverlaySlot* ColumnSlot = CardOver->AddChildToOverlay(Column);
		ColumnSlot->SetHorizontalAlignment(HAlign_Center);
		ColumnSlot->SetPadding(FMargin(0.f, 6.f));
		Card.Picture = Make<UImage>(WidgetTree, Named(TEXT("Picture")));
		AddV(Column, Sized(WidgetTree, Named(TEXT("PictureSize")), Card.Picture, 184.f, 184.f))->SetHorizontalAlignment(HAlign_Center);

		UBorder* Tag = Make<UBorder>(WidgetTree, Named(TEXT("Tag")));
		Tag->SetBrush(RYKit::Picture(TEXT("Tag"), FVector2D(234.0, 84.0)));
		Tag->SetPadding(FMargin(46.f, 12.f, 20.f, 12.f)); // its hole is on the left
		Tag->SetVerticalAlignment(VAlign_Center);
		Tag->SetRenderTransformAngle(i % 3 == 0 ? -1.5f : i % 3 == 1 ? 1.f : -0.5f);
		AddV(Column, Sized(WidgetTree, Named(TEXT("TagSize")), Tag, 234.f, 84.f))->SetPadding(FMargin(0.f, -8.f, 0.f, 0.f));
		UVerticalBox* Lines = Make<UVerticalBox>(WidgetTree, Named(TEXT("Lines")));
		Tag->SetContent(Lines);
		Card.Name = Line(WidgetTree, Named(TEXT("Name")), 15, RYKit::Ink);
		AddV(Lines, Sized(WidgetTree, Named(TEXT("NameSize")), Shrinking(WidgetTree, Named(TEXT("NameFit")), Card.Name), 0.f, 23.f));
		Card.Price = Line(WidgetTree, Named(TEXT("Price")), 18, RYKit::InkGood);
		AddV(Lines, Card.Price)->SetHorizontalAlignment(HAlign_Center);
		for (UTextBlock* OnPaper : { Card.Name, Card.Price })
		{
			OnPaper->SetShadowOffset(FVector2D::ZeroVector);
		}

		Card.Count = Line(WidgetTree, Named(TEXT("Count")), 20, RYStyle::TextMain);
		Card.Count->SetVisibility(ESlateVisibility::HitTestInvisible);
		UOverlaySlot* CountSlot = CardOver->AddChildToOverlay(Card.Count);
		CountSlot->SetHorizontalAlignment(HAlign_Right);
		CountSlot->SetVerticalAlignment(VAlign_Top);
		CountSlot->SetPadding(FMargin(0.f, 12.f, 20.f, 0.f));

		UBorder* Rim = Make<UBorder>(WidgetTree, Named(TEXT("Rim")));
		Rim->SetBrush(RYUI::MakeRoundedBrush(FLinearColor::Transparent, RYStyle::Accent, 16.f, 4.f));
		Rim->SetBrushColor(FLinearColor::White);
		Card.Rim = Rim;
		UOverlaySlot* RimSlot = CardOver->AddChildToOverlay(Rim);
		RimSlot->SetHorizontalAlignment(HAlign_Fill);
		RimSlot->SetVerticalAlignment(VAlign_Fill);
	}

	UHorizontalBox* Pager = Make<UHorizontalBox>(WidgetTree, TEXT("Row_Pages"));
	Row_Pages = Pager;
	Put(Table, Pager, FVector2D(ClothMiddle.X, 1050.0));
	AddButton(Pager, TEXT("Btn_PageLess"), TEXT("<"), 16, 56.f, 46.f, RYStyle::BtnFill, [this]() { ShowPage(Page - 1); });
	Txt_Page = Line(WidgetTree, TEXT("Txt_Page"), 16, RYStyle::TextMain);
	AddH(Pager, Txt_Page, 14.f);
	AddH(Pager, Make<USpacer>(WidgetTree, TEXT("PageSpace")), 6.f);
	AddButton(Pager, TEXT("Btn_PageMore"), TEXT(">"), 16, 56.f, 46.f, RYStyle::BtnFill, [this]() { ShowPage(Page + 1); });
}

void UWBP_TradeWindow::BuildBuyPage(UVerticalBox* BuyPage)
{
	UBorder* NameTape = RYKit::TapeLine(WidgetTree, TEXT("BuyNameTape"), FString(), 21, -1.f, TEXT("Txt_BuyName"));
	Txt_BuyName = Cast<UTextBlock>(NameTape->GetContent());
	AddV(BuyPage, NameTape, 10.f)->SetHorizontalAlignment(HAlign_Center);
	Img_Buy = Make<UImage>(WidgetTree, TEXT("Img_Buy"));
	AddV(BuyPage, Sized(WidgetTree, TEXT("Img_Buy_Size"), Img_Buy, 376.f, 376.f), 6.f)->SetHorizontalAlignment(HAlign_Center);
	Txt_BuyInfo = Line(WidgetTree, TEXT("Txt_BuyInfo"), 17, RYStyle::TextMain); // G-292
	Txt_BuyInfo->SetAutoWrapText(true);
	Txt_BuyInfo->SetJustification(ETextJustify::Center);
	AddV(BuyPage, Txt_BuyInfo, 12.f);
	UBorder* PriceTag = RYKit::PaperTag(WidgetTree, TEXT("BuyPriceTag"), FString(), 27, false, -1.f);
	Txt_BuyPrice = Cast<UTextBlock>(PriceTag->GetContent());
	Txt_BuyPrice->SetColorAndOpacity(FSlateColor(RYKit::InkGood));
	AddV(BuyPage, PriceTag, 6.f)->SetHorizontalAlignment(HAlign_Center);
	Txt_BuyNote = Line(WidgetTree, TEXT("Txt_BuyNote"), 16, RYStyle::TextDim);
	Txt_BuyNote->SetJustification(ETextJustify::Center);
	AddV(BuyPage, Txt_BuyNote)->SetHorizontalAlignment(HAlign_Center);
	AddV(BuyPage, Make<USpacer>(WidgetTree, TEXT("BuySpace")), 0.f, true);

	Txt_BuyWhyNot = Line(WidgetTree, TEXT("Txt_BuyWhyNot"), 17, RYStyle::Warn); // G-240: collapsed while there is no reason
	Txt_BuyWhyNot->SetAutoWrapText(true);
	Txt_BuyWhyNot->SetJustification(ETextJustify::Center);
	Txt_BuyWhyNot->SetVisibility(ESlateVisibility::Collapsed);
	AddV(BuyPage, Txt_BuyWhyNot)->SetPadding(FMargin(0.f, 0.f, 0.f, 8.f));
	Btn_Buy = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_Buy"), TEXT("SATIN AL"), 23, RYStyle::Accent);
	USettingsPanelClick* Click = MakeClick([this]() { SendPurchase(); });
	Btn_Buy->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
	AddV(BuyPage, Sized(WidgetTree, TEXT("Btn_Buy_Size"), Btn_Buy, 0.f, 82.f));
}

void UWBP_TradeWindow::AddStepper(UVerticalBox* InPage, const TCHAR* Name, const FString& Label, UWidget* Middle, TFunction<void()> Less, TFunction<void()> More)
{
	UHorizontalBox* Row = Make<UHorizontalBox>(WidgetTree, FName(*FString::Printf(TEXT("Row_%s"), Name)));
	AddV(InPage, Row, 4.f);
	AddH(Row, Line(WidgetTree, FName(*FString::Printf(TEXT("Lbl_%s"), Name)), 18, RYStyle::TextMain, Label), 0.f, true);
	AddButton(Row, FName(*FString::Printf(TEXT("Btn_%sLess"), Name)), TEXT("-"), 22, 62.f, 56.f, RYStyle::BtnFill, MoveTemp(Less));
	AddH(Row, Sized(WidgetTree, FName(*FString::Printf(TEXT("%s_MidSize"), Name)), Middle, 134.f, 46.f), 8.f);
	AddButton(Row, FName(*FString::Printf(TEXT("Btn_%sMore"), Name)), TEXT("+"), 22, 62.f, 56.f, RYStyle::BtnFill, MoveTemp(More));
}

void UWBP_TradeWindow::BuildSellPage(UVerticalBox* SellPage)
{
	UBorder* NameTape = RYKit::TapeLine(WidgetTree, TEXT("SellNameTape"), FString(), 21, -1.f, TEXT("Txt_SellName"));
	Txt_SellName = Cast<UTextBlock>(NameTape->GetContent());
	AddV(SellPage, NameTape, 6.f)->SetHorizontalAlignment(HAlign_Center);

	UHorizontalBox* Top = Make<UHorizontalBox>(WidgetTree, TEXT("SellTop"));
	AddV(SellPage, Top, 6.f);
	Img_Sell = Make<UImage>(WidgetTree, TEXT("Img_Sell"));
	AddH(Top, Sized(WidgetTree, TEXT("Img_Sell_Size"), Img_Sell, 236.f, 236.f));
	UVerticalBox* Facts = Make<UVerticalBox>(WidgetTree, TEXT("SellFacts"));
	AddH(Top, Facts, 18.f, true);
	Box_WhoPays = Make<UVerticalBox>(WidgetTree, TEXT("Box_WhoPays"));
	AddV(Facts, Box_WhoPays, 10.f);
	Txt_SellCount = Line(WidgetTree, TEXT("Txt_SellCount"), 15, RYStyle::TextMain);
	AddV(Facts, Txt_SellCount);

	Txt_Count = Line(WidgetTree, TEXT("Txt_Count"), 20, RYStyle::TextMain);
	Txt_Count->SetJustification(ETextJustify::Center);
	UBorder* CountBox = Make<UBorder>(WidgetTree, TEXT("CountBox"));
	CountBox->SetBrush(RYUI::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 8.f, 1.f));
	CountBox->SetBrushColor(FLinearColor::White);
	CountBox->SetVerticalAlignment(VAlign_Center);
	CountBox->SetContent(Txt_Count);
	AddStepper(SellPage, TEXT("Count"), TEXT("Adet"), CountBox, [this]() { SetCount(Count - 1); }, [this]() { SetCount(Count + 1); });

	Edit_Asked = RYUI::MakeEditBox(WidgetTree, TEXT("Edit_Asked"), FString(), 20);
	Edit_Asked->SetJustification(ETextJustify::Center);
	Edit_Asked->OnTextChanged.AddDynamic(this, &UWBP_TradeWindow::HandleAskedTyped);
	Edit_Asked->OnTextCommitted.AddDynamic(this, &UWBP_TradeWindow::HandleAskedEntered);
	AddStepper(SellPage, TEXT("Price"), TEXT("Tanesi ($)"), Edit_Asked, [this]() { StepAsked(-1); }, [this]() { StepAsked(1); });

	Slider_Asked = Make<USlider>(WidgetTree, TEXT("Slider_Asked"));
	Slider_Asked->SetSliderBarColor(RYStyle::GlassRim);
	Slider_Asked->SetSliderHandleColor(RYStyle::Accent);
	Slider_Asked->OnValueChanged.AddDynamic(this, &UWBP_TradeWindow::HandleAskedDragged);
	AddV(SellPage, Slider_Asked, 4.f);

	// The chance on a dial, his patience as a match, and where the money goes
	UHorizontalBox* Meters = Make<UHorizontalBox>(WidgetTree, TEXT("SellMeters"));
	AddV(SellPage, Meters, 0.f, true);
	const FVector2D DialSize(212.0, 212.0);
	UOverlay* Dial = Make<UOverlay>(WidgetTree, TEXT("ChanceDial"));
	AddH(Meters, Sized(WidgetTree, TEXT("ChanceDial_Size"), Dial, DialSize.X, DialSize.Y + 24.0));
	Dial->AddChildToOverlay(Kit(WidgetTree, TEXT("Img_Dial"), TEXT("Dial"), DialSize));
	Img_Needle = Kit(WidgetTree, TEXT("Img_Needle"), TEXT("Needle"), DialSize);
	Img_Needle->SetRenderTransformPivot(FVector2D(0.5f, 0.5f));
	Dial->AddChildToOverlay(Img_Needle);
	Txt_Chance = Line(WidgetTree, TEXT("Txt_Chance"), 17, RYStyle::TextMain);
	UOverlaySlot* ChanceSlot = Dial->AddChildToOverlay(Txt_Chance);
	ChanceSlot->SetHorizontalAlignment(HAlign_Center);
	ChanceSlot->SetVerticalAlignment(VAlign_Bottom);

	UVerticalBox* Side = Make<UVerticalBox>(WidgetTree, TEXT("SellSide"));
	AddH(Meters, Side, 26.f, true);
	Txt_Patience = Line(WidgetTree, TEXT("Txt_Patience"), 17, RYStyle::TextMain);
	AddV(Side, Txt_Patience, 4.f);
	Bar_Patience = Make<UProgressBar>(WidgetTree, TEXT("Bar_Patience"));
	const FVector2D MatchSize(268.0, 34.0);
	FProgressBarStyle Match;
	Match.BackgroundImage = RYKit::Picture(TEXT("Groove"), MatchSize);
	Match.FillImage = RYKit::Picture(TEXT("Stick"), MatchSize);
	Bar_Patience->SetWidgetStyle(Match);
	Bar_Patience->SetFillColorAndOpacity(FLinearColor::White);
	AddV(Side, Sized(WidgetTree, TEXT("Bar_Patience_Size"), Bar_Patience, MatchSize.X, MatchSize.Y), 18.f)->SetHorizontalAlignment(HAlign_Left);
	UHorizontalBox* Where = Make<UHorizontalBox>(WidgetTree, TEXT("Row_Where"));
	AddV(Side, Where);
	Btn_ToPocket = AddButton(Where, TEXT("Btn_ToPocket"), TEXT("Cebe"), 16, 134.f, 58.f, RYStyle::Warn, [this]() { SetToVault(false); });
	Btn_ToVault = AddButton(Where, TEXT("Btn_ToVault"), TEXT("Kasaya"), 16, 134.f, 58.f, RYStyle::BtnFill, [this]() { SetToVault(true); });

	Btn_Offer = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_Offer"), TEXT("TEKLİF ET"), 23, RYStyle::Accent);
	USettingsPanelClick* Click = MakeClick([this]() { SendOffer(); });
	Btn_Offer->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
	AddV(SellPage, Sized(WidgetTree, TEXT("Btn_Offer_Size"), Btn_Offer, 0.f, 82.f));
}
