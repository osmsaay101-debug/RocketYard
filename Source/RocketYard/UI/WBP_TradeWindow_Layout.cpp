#include "UI/WBP_TradeWindow.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Border.h"
#include "Components/Button.h"
#include "Components/CanvasPanel.h"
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
		static const TPair<const TCHAR*, const TCHAR*> Letters[] = { { TEXT("i"), TEXT("İ") }, { TEXT("ı"), TEXT("I") }, { TEXT("ö"), TEXT("Ö") },
			{ TEXT("ü"), TEXT("Ü") }, { TEXT("ş"), TEXT("Ş") }, { TEXT("ç"), TEXT("Ç") }, { TEXT("ğ"), TEXT("Ğ") } };
		for (const TPair<const TCHAR*, const TCHAR*>& Letter : Letters)
		{
			Text.ReplaceInline(Letter.Key, Letter.Value, ESearchCase::CaseSensitive);
		}
		return Text.ToUpper();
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
	UCanvasPanel* Root = Make<UCanvasPanel>(WidgetTree, TEXT("TradeRoot"));
	WidgetTree->RootWidget = Root;
	const UCOMP_Trader* Trader = GetTrader();
	const FString Title = FRYTrade::GetBuyerName(Trader ? Trader->BuyerId : FRYTrade::BlackMarket).ToString();
	const FRYWindow Window = RYUI::AddWindow(WidgetTree, Root, TEXT("Trade"), Capitals(Title), FVector2D(1290.f, 810.f));
	USettingsPanelClick* Close = MakeClick([this]() { CloseWindow(ERYWindowCloseReason::Escape); });
	Window.CloseX->OnClicked.AddDynamic(Close, &USettingsPanelClick::HandleClicked);

	BuildTopRow(Window.Main);

	UHorizontalBox* Body = Make<UHorizontalBox>(WidgetTree, TEXT("TradeBody"));
	AddV(Window.Main, Body, 0.f, true);
	BuildCards(Body);

	UBorder* Detail = RYUI::MakeCard(WidgetTree, TEXT("TradeDetail"));
	Detail->SetPadding(FMargin(20.f, 14.f, 20.f, 14.f));
	UHorizontalBoxSlot* DetailSlot = AddH(Body, Detail, 12.f, true);
	DetailSlot->SetVerticalAlignment(VAlign_Fill);
	UVerticalBox* Pages = Make<UVerticalBox>(WidgetTree, TEXT("TradePages"));
	Detail->SetContent(Pages);
	Page_Buy = Make<UVerticalBox>(WidgetTree, TEXT("Page_Buy"));
	Page_Sell = Make<UVerticalBox>(WidgetTree, TEXT("Page_Sell"));
	AddV(Pages, Page_Buy, 0.f, true);
	AddV(Pages, Page_Sell, 0.f, true);
	BuildBuyPage(Page_Buy);
	BuildSellPage(Page_Sell);

	Txt_Answer = RYUI::MakeText(WidgetTree, TEXT("Txt_Answer"), FString(), 14, RYStyle::TextDim);
	Txt_Answer->SetJustification(ETextJustify::Center);
	AddV(Pages, Sized(WidgetTree, TEXT("Txt_Answer_Size"), Txt_Answer, 0.f, 40.f))->SetPadding(FMargin(0.f, 8.f, 0.f, 0.f));
}

void UWBP_TradeWindow::BuildTopRow(UVerticalBox* Main)
{
	UHorizontalBox* Row = Make<UHorizontalBox>(WidgetTree, TEXT("TradeTop"));
	AddV(Main, Row, 14.f);
	if (GetMarket())
	{
		Btn_TabBuy = AddButton(Row, TEXT("Btn_TabBuy"), TEXT("ALIŞ"), 16, 150.f, 44.f, RYStyle::BtnFill, [this]() { ShowTab(false); });
	}
	Btn_TabSell = AddButton(Row, TEXT("Btn_TabSell"), TEXT("SATIŞ"), 16, 150.f, 44.f, RYStyle::BtnFill, [this]() { ShowTab(true); });

	AddH(Row, Make<USpacer>(WidgetTree, TEXT("TradeTopSpace")), 0.f, true);
	auto AddCoins = [&](const TCHAR* Name, const TCHAR* Icon)
	{
		UImage* Img = Make<UImage>(WidgetTree, FName(*FString::Printf(TEXT("Img_%s"), Name)));
		if (UTexture2D* Tex = LoadObject<UTexture2D>(nullptr, Icon))
		{
			Img->SetBrushFromTexture(Tex);
		}
		Img->SetDesiredSizeOverride(FVector2D(26.f, 26.f));
		AddH(Row, Img, 18.f);
		UTextBlock* Text = Line(WidgetTree, FName(*FString::Printf(TEXT("Txt_%s"), Name)), 17, RYStyle::Warn);
		AddH(Row, Text, 8.f);
		return Text;
	};
	Txt_Pocket = AddCoins(TEXT("Pocket"), TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Coins.T_Icon_IB_Coins"));
	Txt_Vault = AddCoins(TEXT("Vault"), TEXT("/Game/UI/Theme/IronBrass/T_Icon_IB_Safe.T_Icon_IB_Safe"));
	AddH(Row, Make<USpacer>(WidgetTree, TEXT("TradeCoinsSpace")), 10.f);
	Btn_DepositHalf = AddButton(Row, TEXT("Btn_DepositHalf"), TEXT("Yarısını kasaya koy"), 13, 190.f, 38.f, RYStyle::BtnFill, [this]() { Deposit(false); });
	Btn_DepositAll = AddButton(Row, TEXT("Btn_DepositAll"), TEXT("Hepsini kasaya koy"), 13, 190.f, 38.f, RYStyle::BtnFill, [this]() { Deposit(true); });
}

void UWBP_TradeWindow::BuildCards(UHorizontalBox* Body)
{
	UVerticalBox* Left = Make<UVerticalBox>(WidgetTree, TEXT("TradeLeft"));
	AddH(Body, Sized(WidgetTree, TEXT("TradeLeft_Size"), Left, CardColumns * 192.f, 0.f))->SetVerticalAlignment(VAlign_Fill);

	UOverlay* Over = Make<UOverlay>(WidgetTree, TEXT("TradeGrid_Ov"));
	AddV(Left, Over, 0.f, true);
	UUniformGridPanel* Grid = Make<UUniformGridPanel>(WidgetTree, TEXT("TradeGrid"));
	Grid->SetSlotPadding(FMargin(0.f, 0.f, 12.f, 10.f));
	UOverlaySlot* GridSlot = Over->AddChildToOverlay(Grid);
	GridSlot->SetHorizontalAlignment(HAlign_Left);
	GridSlot->SetVerticalAlignment(VAlign_Top);
	Txt_Empty = Line(WidgetTree, TEXT("Txt_Empty"), 18, RYStyle::TextDim);
	UOverlaySlot* EmptySlot = Over->AddChildToOverlay(Txt_Empty);
	EmptySlot->SetHorizontalAlignment(HAlign_Center);
	EmptySlot->SetVerticalAlignment(VAlign_Center);

	Cards.Reset();
	for (int32 i = 0; i < ATradeGoodsStage::Places; ++i)
	{
		auto Named = [i](const TCHAR* Part) { return FName(*FString::Printf(TEXT("Goods%d_%s"), i, Part)); };
		FCard& Card = Cards.AddDefaulted_GetRef();
		UOverlay* CardOver = Make<UOverlay>(WidgetTree, Named(TEXT("Ov")));
		Card.Root = Sized(WidgetTree, Named(TEXT("Size")), CardOver, 180.f, 184.f);
		Grid->AddChildToUniformGrid(Card.Root, i / CardColumns, i % CardColumns);

		Card.Button = Make<UButton>(WidgetTree, FName(*FString::Printf(TEXT("Btn_Goods_%d"), i)));
		RYUI::StyleButton(Card.Button, RYStyle::GlassFillHi, 10.f);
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
		ColumnSlot->SetHorizontalAlignment(HAlign_Fill);
		ColumnSlot->SetPadding(FMargin(10.f, 8.f));
		Card.Picture = Make<UImage>(WidgetTree, Named(TEXT("Picture")));
		AddV(Column, Sized(WidgetTree, Named(TEXT("PictureSize")), Card.Picture, 116.f, 116.f), 2.f)->SetHorizontalAlignment(HAlign_Center);
		Card.Name = Line(WidgetTree, Named(TEXT("Name")), 14, RYStyle::TextMain);
		AddV(Column, Sized(WidgetTree, Named(TEXT("NameSize")), Shrinking(WidgetTree, Named(TEXT("NameFit")), Card.Name), 0.f, 20.f), 1.f);
		Card.Price = Line(WidgetTree, Named(TEXT("Price")), 17, RYStyle::Warn);
		AddV(Column, Card.Price)->SetHorizontalAlignment(HAlign_Center);

		Card.Count = Line(WidgetTree, Named(TEXT("Count")), 15, RYStyle::TextMain);
		Card.Count->SetVisibility(ESlateVisibility::HitTestInvisible);
		UOverlaySlot* CountSlot = CardOver->AddChildToOverlay(Card.Count);
		CountSlot->SetHorizontalAlignment(HAlign_Right);
		CountSlot->SetVerticalAlignment(VAlign_Top);
		CountSlot->SetPadding(FMargin(0.f, 8.f, 12.f, 0.f));

		UBorder* Rim = Make<UBorder>(WidgetTree, Named(TEXT("Rim")));
		Rim->SetBrush(RYUI::MakeRoundedBrush(FLinearColor::Transparent, RYStyle::Accent, 10.f, 2.f));
		Rim->SetBrushColor(FLinearColor::White);
		Card.Rim = Rim;
		UOverlaySlot* RimSlot = CardOver->AddChildToOverlay(Rim);
		RimSlot->SetHorizontalAlignment(HAlign_Fill);
		RimSlot->SetVerticalAlignment(VAlign_Fill);
	}

	UHorizontalBox* Pager = Make<UHorizontalBox>(WidgetTree, TEXT("Row_Pages"));
	Row_Pages = Pager;
	AddV(Left, Pager)->SetHorizontalAlignment(HAlign_Center);
	AddButton(Pager, TEXT("Btn_PageLess"), TEXT("<"), 16, 44.f, 32.f, RYStyle::BtnFill, [this]() { ShowPage(Page - 1); });
	Txt_Page = Line(WidgetTree, TEXT("Txt_Page"), 15, RYStyle::TextDim);
	AddH(Pager, Txt_Page, 14.f);
	AddH(Pager, Make<USpacer>(WidgetTree, TEXT("PageSpace")), 6.f);
	AddButton(Pager, TEXT("Btn_PageMore"), TEXT(">"), 16, 44.f, 32.f, RYStyle::BtnFill, [this]() { ShowPage(Page + 1); });
}

void UWBP_TradeWindow::BuildBuyPage(UVerticalBox* BuyPage)
{
	Img_Buy = Make<UImage>(WidgetTree, TEXT("Img_Buy"));
	AddV(BuyPage, Sized(WidgetTree, TEXT("Img_Buy_Size"), Img_Buy, 330.f, 330.f), 10.f)->SetHorizontalAlignment(HAlign_Center);
	Txt_BuyName = RYUI::MakeText(WidgetTree, TEXT("Txt_BuyName"), FString(), 22, RYStyle::TextMain);
	Txt_BuyName->SetJustification(ETextJustify::Center);
	AddV(BuyPage, Txt_BuyName, 4.f);
	Txt_BuyPrice = Line(WidgetTree, TEXT("Txt_BuyPrice"), 26, RYStyle::Warn);
	AddV(BuyPage, Txt_BuyPrice, 4.f)->SetHorizontalAlignment(HAlign_Center);
	Txt_BuyNote = Line(WidgetTree, TEXT("Txt_BuyNote"), 15, RYStyle::TextDim);
	AddV(BuyPage, Txt_BuyNote)->SetHorizontalAlignment(HAlign_Center);
	AddV(BuyPage, Make<USpacer>(WidgetTree, TEXT("BuySpace")), 0.f, true);

	Btn_Buy = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_Buy"), TEXT("SATIN AL"), 18, RYStyle::Accent);
	USettingsPanelClick* Click = MakeClick([this]() { SendPurchase(); });
	Btn_Buy->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
	AddV(BuyPage, Sized(WidgetTree, TEXT("Btn_Buy_Size"), Btn_Buy, 0.f, 54.f));
}

void UWBP_TradeWindow::AddStepper(UVerticalBox* InPage, const TCHAR* Name, const FString& Label, UWidget* Middle, TFunction<void()> Less, TFunction<void()> More)
{
	UHorizontalBox* Row = Make<UHorizontalBox>(WidgetTree, FName(*FString::Printf(TEXT("Row_%s"), Name)));
	AddV(InPage, Row, 8.f);
	AddH(Row, Line(WidgetTree, FName(*FString::Printf(TEXT("Lbl_%s"), Name)), 15, RYStyle::TextDim, Label), 0.f, true);
	AddButton(Row, FName(*FString::Printf(TEXT("Btn_%sLess"), Name)), TEXT("-"), 20, 44.f, 40.f, RYStyle::BtnFill, MoveTemp(Less));
	AddH(Row, Sized(WidgetTree, FName(*FString::Printf(TEXT("%s_MidSize"), Name)), Middle, 118.f, 40.f), 8.f);
	AddButton(Row, FName(*FString::Printf(TEXT("Btn_%sMore"), Name)), TEXT("+"), 20, 44.f, 40.f, RYStyle::BtnFill, MoveTemp(More));
}

void UWBP_TradeWindow::AddMeter(UVerticalBox* InPage, const TCHAR* Name, UTextBlock*& OutText, UProgressBar*& OutBar)
{
	OutText = Line(WidgetTree, FName(*FString::Printf(TEXT("Txt_%s"), Name)), 14, RYStyle::TextMain);
	AddV(InPage, OutText, 3.f);
	OutBar = RYUI::MakeProgressBar(WidgetTree, FName(*FString::Printf(TEXT("Bar_%s"), Name)), RYStyle::Good, 1.f);
	AddV(InPage, Sized(WidgetTree, FName(*FString::Printf(TEXT("Bar_%s_Size"), Name)), OutBar, 0.f, 12.f), 9.f);
}

void UWBP_TradeWindow::BuildSellPage(UVerticalBox* SellPage)
{
	UHorizontalBox* Top = Make<UHorizontalBox>(WidgetTree, TEXT("SellTop"));
	AddV(SellPage, Top, 10.f);
	Img_Sell = Make<UImage>(WidgetTree, TEXT("Img_Sell"));
	AddH(Top, Sized(WidgetTree, TEXT("Img_Sell_Size"), Img_Sell, 200.f, 200.f));
	UVerticalBox* Facts = Make<UVerticalBox>(WidgetTree, TEXT("SellFacts"));
	AddH(Top, Facts, 14.f, true);
	Txt_SellName = RYUI::MakeText(WidgetTree, TEXT("Txt_SellName"), FString(), 20, RYStyle::TextMain);
	AddV(Facts, Txt_SellName, 2.f);
	Txt_SellCount = Line(WidgetTree, TEXT("Txt_SellCount"), 14, RYStyle::TextDim);
	AddV(Facts, Txt_SellCount, 12.f);
	Box_WhoPays = Make<UVerticalBox>(WidgetTree, TEXT("Box_WhoPays"));
	AddV(Facts, Box_WhoPays);

	Txt_Count = Line(WidgetTree, TEXT("Txt_Count"), 18, RYStyle::TextMain);
	Txt_Count->SetJustification(ETextJustify::Center);
	UBorder* CountBox = Make<UBorder>(WidgetTree, TEXT("CountBox"));
	CountBox->SetBrush(RYUI::MakeRoundedBrush(RYStyle::TrackFill, RYStyle::GlassRim, 8.f, 1.f));
	CountBox->SetBrushColor(FLinearColor::White);
	CountBox->SetVerticalAlignment(VAlign_Center);
	CountBox->SetContent(Txt_Count);
	AddStepper(SellPage, TEXT("Count"), TEXT("Adet"), CountBox, [this]() { SetCount(Count - 1); }, [this]() { SetCount(Count + 1); });

	Edit_Asked = RYUI::MakeEditBox(WidgetTree, TEXT("Edit_Asked"), FString(), 18);
	Edit_Asked->SetJustification(ETextJustify::Center);
	Edit_Asked->OnTextChanged.AddDynamic(this, &UWBP_TradeWindow::HandleAskedTyped);
	Edit_Asked->OnTextCommitted.AddDynamic(this, &UWBP_TradeWindow::HandleAskedEntered);
	AddStepper(SellPage, TEXT("Price"), TEXT("Tanesi ($)"), Edit_Asked, [this]() { StepAsked(-1); }, [this]() { StepAsked(1); });

	Slider_Asked = Make<USlider>(WidgetTree, TEXT("Slider_Asked"));
	Slider_Asked->SetSliderBarColor(RYStyle::GlassRim);
	Slider_Asked->SetSliderHandleColor(RYStyle::Accent);
	Slider_Asked->OnValueChanged.AddDynamic(this, &UWBP_TradeWindow::HandleAskedDragged);
	AddV(SellPage, Slider_Asked, 8.f);

	AddMeter(SellPage, TEXT("Chance"), Txt_Chance, Bar_Chance);
	AddMeter(SellPage, TEXT("Patience"), Txt_Patience, Bar_Patience);

	UHorizontalBox* Where = Make<UHorizontalBox>(WidgetTree, TEXT("Row_Where"));
	AddV(SellPage, Where);
	AddH(Where, Line(WidgetTree, TEXT("Lbl_Where"), 15, RYStyle::TextDim, TEXT("Para nereye")), 0.f, true);
	Btn_ToPocket = AddButton(Where, TEXT("Btn_ToPocket"), TEXT("Cebe"), 15, 107.f, 38.f, RYStyle::Accent, [this]() { SetToVault(false); });
	Btn_ToVault = AddButton(Where, TEXT("Btn_ToVault"), TEXT("Kasaya"), 15, 107.f, 38.f, RYStyle::BtnFill, [this]() { SetToVault(true); });
	AddV(SellPage, Make<USpacer>(WidgetTree, TEXT("SellSpace")), 0.f, true);

	Btn_Offer = RYUI::MakeFlatButton(WidgetTree, TEXT("Btn_Offer"), TEXT("TEKLİF ET"), 18, RYStyle::Accent);
	USettingsPanelClick* Click = MakeClick([this]() { SendOffer(); });
	Btn_Offer->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
	AddV(SellPage, Sized(WidgetTree, TEXT("Btn_Offer_Size"), Btn_Offer, 0.f, 52.f));
}
