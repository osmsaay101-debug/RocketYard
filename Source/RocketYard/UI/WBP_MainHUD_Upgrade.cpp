// The upgrade page (G-152): the player stands at the bench. The chosen tool lies on it, the tools and the belt bag are on a rail at the left, one card at
// the right says what he has, what he gets and what it costs. The bench itself is AItemUpgradePreviewStage.

#include "UI/WBP_MainHUDInternal.h"
#include "UI/RYKit.h"
#include "Components/ScaleBox.h"
#include "EngineUtils.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/PackageName.h"
#include "Sound/SoundBase.h"
#include "UI/WBP_SettingsPanel.h"
#include "WorkStations/ChoppableTree.h"
#include "WorkStations/DailyCave.h"
#include "WorkStations/FishingBobber.h"
#include "WorkStations/ToolBench.h"

namespace RYUpgrade
{
	using FTools = UCOMP_PrisonerTools;
	using Build = FRocketYardUIBuilder;

	/** The order on the rail; keys 1..6 and the mouse wheel go by it */
	constexpr int32 ShownTools[] = { FTools::Pick, FTools::Axe, FTools::Rod, FTools::Lamp, FTools::Basket, FTools::Bag };
	constexpr int32 NumTools = UE_ARRAY_COUNT(ShownTools);
	/** What a level changes, at most so many lines for one tool (the rod has four: G-86) */
	constexpr int32 NumStatRows = 4;
	constexpr int32 MostLevel = FTools::MaxToolLevel;

	/** The page is laid out on this and shrunk as a whole where it does not fit */
	const FVector2D PageSize(1920.f, 1080.f);
	constexpr float NotchSeconds = 0.3f;
	/** A client asks the server and waits so long at most before he can press again */
	constexpr float AnswerSeconds = 1.f;

	struct FStat
	{
		FString Label;
		FString Now;
		FString Next;
		FString Gain;
		float NowShare = 0.f;
		float NextShare = 0.f;
	};

	template <class T>
	T* New(UWidgetTree* Tree, const FString& Name)
	{
		return Tree->ConstructWidget<T>(T::StaticClass(), FName(*Name));
	}

	UVerticalBoxSlot* PutV(UVerticalBox* Box, UWidget* Child, float Above = 0.f, EHorizontalAlignment Align = HAlign_Fill)
	{
		UVerticalBoxSlot* S = Box->AddChildToVerticalBox(Child);
		S->SetPadding(FMargin(0.f, Above, 0.f, 0.f));
		S->SetHorizontalAlignment(Align);
		return S;
	}

	UHorizontalBoxSlot* PutH(UHorizontalBox* Box, UWidget* Child, float Before = 0.f, bool bFill = false)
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

	USizeBox* Fixed(UWidgetTree* Tree, const FString& Name, UWidget* Child, float Width, float Height)
	{
		USizeBox* Box = New<USizeBox>(Tree, Name);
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

	UImage* Picture(UWidgetTree* Tree, const FString& Name, UTexture2D* Tex, float Size)
	{
		return MakeTexImage(Tree, FName(*Name), Tex, FVector2D(Size, Size));
	}

	void Place(UCanvasPanel* Canvas, UWidget* Child, const FVector2D& At, const FVector2D& Size, const FVector2D& Alignment = FVector2D::ZeroVector)
	{
		UCanvasPanelSlot* S = Canvas->AddChildToCanvas(Child);
		S->SetPosition(At);
		S->SetAlignment(Alignment);
		S->SetSize(Size);
		S->SetAutoSize(Size.IsZero());
	}

	/** Five in a row: a level that he has is full, the one he can buy has a bright rim */
	TArray<UImage*> AddNotches(UWidgetTree* Tree, UHorizontalBox* Row, const FString& Name, const FVector2D& Size, float Gap)
	{
		TArray<UImage*> Notches;
		for (int32 i = 0; i < MostLevel; ++i)
		{
			UImage* Notch = New<UImage>(Tree, FString::Printf(TEXT("%s_Notch%d"), *Name, i + 1));
			PutH(Row, Fixed(Tree, FString::Printf(TEXT("%s_NotchSize%d"), *Name, i + 1), Notch, Size.X, Size.Y), i > 0 ? Gap : 0.f);
			Notches.Add(Notch);
		}
		return Notches;
	}

	void PaintNotches(const TArray<UImage*>& Notches, int32 Level, bool bShowNext, float Radius)
	{
		for (int32 i = 0; i < Notches.Num(); ++i)
		{
			const bool bNext = bShowNext && i == Level;
			Notches[i]->SetBrush(Build::MakeRoundedBrush(i < Level ? RYStyle::Warn : RYStyle::TrackFill, i < Level ? FLinearColor::Transparent : bNext ? RYStyle::Good : RYStyle::GlassRim,
				Radius, i < Level ? 0.f : bNext ? 2.f : 1.f));
			Notches[i]->SetRenderScale(FVector2D(1.f, 1.f)); // TickUpgrade may have left the last new one half way
			Notches[i]->SetColorAndOpacity(FLinearColor::White);
		}
	}

	void StyleCard(UButton* Card, bool bChosen)
	{
		// G-215: dark tin, the chosen one navy with an orange rim (FToolCard::Rim)
		Build::StyleButton(Card, bChosen ? RYStyle::BtnFill : RYStyle::GlassFillHi);
		FButtonStyle Style = Card->GetStyle();
		Style.SetNormalPadding(FMargin(0.f));
		Style.SetPressedPadding(FMargin(0.f));
		Card->SetStyle(Style);
	}

	/** What he cannot press is no dim button: the reason on it must be read */
	void StyleBuy(UButton* Button, bool bCanPress)
	{
		Build::StyleButton(Button, bCanPress ? RYStyle::Accent : RYStyle::GlassFillHi);
		Button->SetVisibility(bCanPress ? ESlateVisibility::Visible : ESlateVisibility::HitTestInvisible);
	}

	/** What this level and the next one do, from the same numbers the tools work by */
	TArray<FStat> GetStats(UWorld* World, int32 Tool, int32 Level)
	{
		TArray<FStat> Stats;
		const int32 NextLevel = FMath::Min(Level + 1, MostLevel);
		auto Add = [&](const TCHAR* Label, const TCHAR* Before, const TCHAR* After, auto Of)
		{
			const int32 Now = Of(Level), Next = Of(NextLevel);
			const float Most = static_cast<float>(FMath::Max(1, Of(MostLevel)));
			Stats.Add({ Label, FString::Printf(TEXT("%s%d%s"), Before, Now, After), FString::Printf(TEXT("%s%d%s"), Before, Next, After),
				Next == Now ? FString() : FString::Printf(TEXT("%+d"), Next - Now), Now / Most, Next / Most });
		};
		switch (Tool)
		{
		case FTools::Pick:
		{
			// G-72: the one thing a pick level changes, from the same table the mine digs by
			const TActorIterator<ADailyCave> Cave(World);
			const float First = Cave ? Cave->GetFirstDigWidth() : 112.f;
			Add(TEXT("Kazı Genişliği"), TEXT(""), TEXT(" cm"), [First](int32 Lv) { return FMath::RoundToInt(First + FTools::GetDigWider(Lv)); });
			break;
		}
		case FTools::Axe:
		{
			// G-82: how many blows fell a tree; fewer are better, so the bar shows the blow's power
			const TActorIterator<AChoppableTree> Tree(World);
			const float Health = Tree ? static_cast<float>(Tree->MaxHealth) : 8.f;
			Add(TEXT("Ağacı Devirme"), TEXT(""), TEXT(" vuruş"), [Health](int32 Lv) { return FMath::CeilToInt(Health / FTools::GetChopPower(Lv) - 0.01f); });
			Stats[0].NowShare = FTools::GetChopPower(Level) / FTools::GetChopPower(MostLevel);
			Stats[0].NextShare = FTools::GetChopPower(NextLevel) / FTools::GetChopPower(MostLevel);
			break;
		}
		case FTools::Rod: // G-92: the same numbers the reel and the bite use
			Add(TEXT("Olta Esnekliği"), TEXT("+/-"), TEXT("%"), [](int32 Lv) { return FMath::RoundToInt(100.f * AFishingBobber::GetBandHalfAt(Lv)); });
			Add(TEXT("Nadir Şans"), TEXT("%"), TEXT(""), [](int32 Lv) { return FMath::RoundToInt(100.f * AFishingBobber::GetRareChanceAt(Lv)); });
			Add(TEXT("Çekme Hızı"), TEXT("%"), TEXT(""), [](int32 Lv) { return FMath::RoundToInt(100.f * FTools::GetReelPace(Lv)); });
			Add(TEXT("Kanca"), TEXT(""), TEXT(""), &FTools::GetHooks); // G-86
			break;
		case FTools::Basket: // G-118: one level for both baskets
			Add(TEXT("Aldığı Mısır"), TEXT(""), TEXT(" tane"), [](int32 Lv) { return FTools::GetBasketHolds(TEXT("Hay"), Lv); });
			Add(TEXT("Aldığı Balık"), TEXT(""), TEXT(" tane"), [](int32 Lv) { return FTools::GetBasketHolds(TEXT("Fish"), Lv); });
			break;
		case FTools::Bag: // G-238: how many of one thing fit into each of its four pockets
			Add(TEXT("Göz Başına"), TEXT(""), TEXT(" parça"), [](int32 Lv) { return FTools::GetBagDepth(Lv); });
			break;
		default: // the headlamp: what its beam does with these levels
			Add(TEXT("Işık Menzili"), TEXT(""), TEXT(" m"), [](int32 Lv) { return FMath::RoundToInt(FTools::FlashlightRadius * (1.f + (Lv - 1) * FTools::FlashlightRangePerLevel) / 100.f); });
			Add(TEXT("Parlaklik"), TEXT("%"), TEXT(""), [](int32 Lv) { return FMath::RoundToInt(100.f * (1.f + (Lv - 1) * FTools::FlashlightBrightnessPerLevel)); });
			Add(TEXT("Koni Açısı"), TEXT(""), TEXT("°"), [](int32 Lv) { return FMath::RoundToInt(FTools::FlashlightCone + (Lv - 1) * FTools::FlashlightConePerLevel); });
			break;
		}
		return Stats;
	}

	FString ToolTitle(int32 Tool)
	{
		return Tool == FTools::Basket ? FString(TEXT("SEPET")) : Tool == FTools::Bag ? FString(TEXT("ÇANTA")) : FString(FTools::GetToolName(Tool)).ToUpper();
	}
}

/** What the player has right now */
struct FRYUpgradeState
{
	int32 Levels[UCOMP_PrisonerTools::NumLevels] = { 1, 1, 1, 1, 1, 1 };
	bool bOwned[UCOMP_PrisonerTools::NumLevels] = { true, true, true, true, true, true };
	int32 Money = 0;

	bool operator==(const FRYUpgradeState& Other) const
	{
		return Money == Other.Money && CompareItems(Levels, Other.Levels, UE_ARRAY_COUNT(Levels)) && CompareItems(bOwned, Other.bOwned, UE_ARRAY_COUNT(bOwned));
	}
};

/** The page's widgets; the widget tree keeps them alive */
struct FRYUpgradePage
{
	struct FToolCard
	{
		UButton* Button = nullptr;
		UImage* Icon = nullptr;
		TArray<UImage*> Notches;
		UWidget* Rim = nullptr;
		UImage* Coin = nullptr;
		UTextBlock* State = nullptr;
	};
	struct FStatRow
	{
		UWidget* Root = nullptr;
		UTextBlock* Label = nullptr;
		UTextBlock* Now = nullptr;
		UTextBlock* Arrow = nullptr;
		UTextBlock* Next = nullptr;
		UTextBlock* Gain = nullptr;
		UProgressBar* NowBar = nullptr;
		UProgressBar* NextBar = nullptr;
	};

	UImage* Bench = nullptr;
	TArray<FToolCard> Cards; // as ShownTools
	/** What the mouse presses; everywhere else it turns the tool */
	TArray<UWidget*> Controls;

	UTextBlock* Name = nullptr;
	UTextBlock* Level = nullptr;
	TArray<UImage*> Notches;
	UWidget* Owned = nullptr;   // stats, price and button
	UWidget* Missing = nullptr; // where he gets it
	UTextBlock* Source = nullptr;
	TArray<FStatRow> Stats;
	UWidget* PriceRow = nullptr;
	UTextBlock* Price = nullptr;
	UTextBlock* Money = nullptr;
	UButton* Buy = nullptr;
	UTextBlock* BuyLabel = nullptr;

	FRYUpgradeState Shown;
	/** Pictures in the editor: shown instead of the player's own */
	TOptional<FRYUpgradeState> Sample;
	/** Seconds since a level was bought here; far above = long ago */
	float SinceRise = 1000.f;
	/** The server has been asked, at most so long ago */
	float Waiting = 0.f;
	bool bHammerDue = false;
	/** He stood at the bench when it opened: it closes when he is taken away from it */
	bool bAtBench = false;
};

void UWBP_MainHUDBase::BuildLayout_UpgradeWindow(UCanvasPanel* Canvas)
{
	using namespace RYUpgrade;
	UWidgetTree* Tree = WidgetTree;
	UpgradePage = MakeShared<FRYUpgradePage>();
	FRYUpgradePage& Page = *UpgradePage;
	UpgradeKept.Reset();
	auto OnClick = [this](UButton* Button, TFunction<void()> Do)
	{
		USettingsPanelClick* Click = NewObject<USettingsPanelClick>(this);
		Click->Callback = MoveTemp(Do);
		UpgradeKept.Add(Click);
		Button->OnClicked.AddDynamic(Click, &USettingsPanelClick::HandleClicked);
		Button->SetClickMethod(EButtonClickMethod::MouseDown); // the page follows at once
	};

	UOverlay* Root = New<UOverlay>(Tree, TEXT("UpgradeWorkbenchRoot"));
	Root->SetVisibility(ESlateVisibility::Collapsed);
	UpgradeOverlayRoot = Root;
	UCanvasPanelSlot* RootSlot = Canvas->AddChildToCanvas(Root);
	RootSlot->SetAnchors(FAnchors(0.f, 0.f, 1.f, 1.f));
	RootSlot->SetOffsets(FMargin(0.f));
	RootSlot->SetZOrder(48);

	Page.Bench = New<UImage>(Tree, TEXT("Img_UpgradeBench"));
	Page.Bench->SetColorAndOpacity(FLinearColor::Black); // until the first picture
	UOverlaySlot* BenchSlot = Root->AddChildToOverlay(Page.Bench);
	BenchSlot->SetHorizontalAlignment(HAlign_Fill);
	BenchSlot->SetVerticalAlignment(VAlign_Fill);

	UScaleBox* Fit = New<UScaleBox>(Tree, TEXT("UpgradeFit"));
	Fit->SetStretch(EStretch::ScaleToFit);
	UOverlaySlot* FitSlot = Root->AddChildToOverlay(Fit);
	FitSlot->SetHorizontalAlignment(HAlign_Fill);
	FitSlot->SetVerticalAlignment(VAlign_Fill);
	UCanvasPanel* On = New<UCanvasPanel>(Tree, TEXT("UpgradePage"));
	Fit->AddChild(Fixed(Tree, TEXT("UpgradePageSize"), On, PageSize.X, PageSize.Y));

	// The title and the X, as every window has them
	Place(On, RYKit::TapeLine(Tree, TEXT("UpgradeTitleTape"), TEXT("ALET TEZGAHI"), 23, -1.f, TEXT("Txt_UpgradeTitle")), FVector2D(44.f, 42.f), FVector2D::ZeroVector);
	UButton* CloseX = Build::MakeFlatButton(Tree, TEXT("Btn_UpgradeCloseX"), TEXT("X"), 19, RYStyle::BadFill);
	OnClick(CloseX, [this]() { CloseUpgradeMenu(); });
	Place(On, CloseX, FVector2D(1808.f, 44.f), FVector2D(68.f, 64.f));
	Page.Controls.Add(CloseX);

	// The rail
	const TCHAR* BagIcon = TEXT("/Game/UI/Theme/IronBrass/T_Icon_Bag");
	UTexture2D* ToolIcons[FTools::NumLevels] = { Tex_IconPickAxe, Tex_IconAxe, Tex_IconFishingRod, Tex_IconFlashlight, Tex_IconBasket,
		FPackageName::DoesPackageExist(BagIcon) ? LoadUITex(TEXT("/Game/UI/Theme/IronBrass/T_Icon_Bag.T_Icon_Bag")) : nullptr };
	for (int32 i = 0; i < NumTools; ++i)
	{
		const int32 Tool = ShownTools[i];
		const FString Name = FString::Printf(TEXT("UpgTool%d"), i);
		FRYUpgradePage::FToolCard& Card = Page.Cards.AddDefaulted_GetRef();
		Card.Button = New<UButton>(Tree, TEXT("Btn_") + Name);
		OnClick(Card.Button, [this, Tool]() { SelectUpgradeTool(Tool); });
		Place(On, Card.Button, FVector2D(48.f, 124.f + i * 140.f), FVector2D(312.f, 132.f));
		Page.Controls.Add(Card.Button);

		UOverlay* Over = New<UOverlay>(Tree, Name + TEXT("_Ov"));
		UButtonSlot* OverSlot = Cast<UButtonSlot>(Card.Button->AddChild(Over));
		OverSlot->SetHorizontalAlignment(HAlign_Fill);
		OverSlot->SetVerticalAlignment(VAlign_Fill);
		OverSlot->SetPadding(FMargin(0.f));
		UImage* Rim = New<UImage>(Tree, Name + TEXT("_Rim"));
		Rim->SetBrush(Build::MakeRoundedBrush(FLinearColor::Transparent, RYStyle::Accent, 14.f, 3.5f));
		Card.Rim = Rim;
		UOverlaySlot* RimSlot = Over->AddChildToOverlay(Rim);
		RimSlot->SetHorizontalAlignment(HAlign_Fill);
		RimSlot->SetVerticalAlignment(VAlign_Fill);
		RimSlot->SetPadding(FMargin(4.f)); // on the plate, not on its shadow
		UHorizontalBox* Row = New<UHorizontalBox>(Tree, Name + TEXT("_Row"));
		UOverlaySlot* RowSlot = Over->AddChildToOverlay(Row);
		RowSlot->SetHorizontalAlignment(HAlign_Fill);
		RowSlot->SetVerticalAlignment(VAlign_Center);
		RowSlot->SetPadding(FMargin(18.f, 0.f, 14.f, 0.f));
		Card.Icon = Picture(Tree, Name + TEXT("_Icon"), ToolIcons[Tool], 92.f);
		Card.Icon->SetRenderOpacity(ToolIcons[Tool] ? 1.f : 0.f); // an image without a texture is a white square
		PutH(Row, Card.Icon);
		UVerticalBox* Lines = New<UVerticalBox>(Tree, Name + TEXT("_Lines"));
		PutH(Row, Lines, 16.f, true);
		PutV(Lines, Build::MakeHeading(Tree, FName(*(Name + TEXT("_Name"))), ToolTitle(Tool), 17));
		UHorizontalBox* Notches = New<UHorizontalBox>(Tree, Name + TEXT("_Level"));
		PutV(Lines, Notches, 6.f);
		Card.Notches = AddNotches(Tree, Notches, Name, FVector2D(26.f, 11.f), 5.f);
		UHorizontalBox* Foot = New<UHorizontalBox>(Tree, Name + TEXT("_Foot"));
		PutV(Lines, Fixed(Tree, Name + TEXT("_FootSize"), Foot, 0.f, 26.f), 8.f);
		Card.Coin = Picture(Tree, Name + TEXT("_Coin"), Tex_IconCoin, 22.f);
		PutH(Foot, Card.Coin)->SetPadding(FMargin(0.f, 0.f, 7.f, 0.f));
		Card.State = Build::MakeHeading(Tree, FName(*(Name + TEXT("_State"))), FString(), 15, RYStyle::TextDim);
		PutH(Foot, Card.State);
		UOverlaySlot* KeySlot = Over->AddChildToOverlay(RYKit::Key(Tree, FName(*(Name + TEXT("_Key"))), FString::FromInt(i + 1), 13, true));
		KeySlot->SetHorizontalAlignment(HAlign_Right);
		KeySlot->SetVerticalAlignment(VAlign_Bottom);
		KeySlot->SetPadding(FMargin(0.f, 0.f, 14.f, 16.f));
	}

	// The card
	UBorder* Detail = Build::MakeDarkPanel(Tree, TEXT("UpgradeCard"));
	Detail->SetPadding(FMargin(40.f, 38.f, 40.f, 44.f));
	Page.Controls.Add(Detail);
	Place(On, Fixed(Tree, TEXT("UpgradeCardSize"), Detail, 460.f, 0.f), FVector2D(1424.f, 122.f), FVector2D::ZeroVector);
	UVerticalBox* Main = New<UVerticalBox>(Tree, TEXT("UpgradeCardMain"));
	Detail->SetContent(Main);
	UHorizontalBox* Head = New<UHorizontalBox>(Tree, TEXT("UpgradeCardHead"));
	PutV(Main, Head);
	Page.Name = Build::MakeHeading(Tree, TEXT("Txt_UpgradeName"), FString(), 26);
	PutH(Head, Page.Name, 0.f, true);
	Page.Level = Build::MakeHeading(Tree, TEXT("Txt_UpgradeLevel"), FString(), 15, RYStyle::TextDim);
	PutH(Head, Page.Level);
	UHorizontalBox* Notches = New<UHorizontalBox>(Tree, TEXT("UpgradeCardLevel"));
	PutV(Main, Notches, 10.f);
	Page.Notches = AddNotches(Tree, Notches, TEXT("UpgradeCard"), FVector2D(69.6f, 14.f), 8.f);

	UVerticalBox* Owned = New<UVerticalBox>(Tree, TEXT("UpgradeOwned"));
	Page.Owned = Owned;
	PutV(Main, Owned);
	for (int32 i = 0; i < NumStatRows; ++i)
	{
		const FString Name = FString::Printf(TEXT("UpgStat%d"), i);
		FRYUpgradePage::FStatRow& Stat = Page.Stats.AddDefaulted_GetRef();
		UVerticalBox* Box = New<UVerticalBox>(Tree, Name);
		Stat.Root = Box;
		PutV(Owned, Box, i == 0 ? 24.f : 18.f);
		Stat.Label = Build::MakeHeading(Tree, FName(*(Name + TEXT("_Label"))), FString(), 14, RYStyle::TextDim);
		PutV(Box, Stat.Label);
		UHorizontalBox* Values = New<UHorizontalBox>(Tree, Name + TEXT("_Values"));
		PutV(Box, Values, 1.f);
		Stat.Now = Build::MakeHeading(Tree, FName(*(Name + TEXT("_Now"))), FString(), 20);
		PutH(Values, Stat.Now);
		Stat.Arrow = Build::MakeHeading(Tree, FName(*(Name + TEXT("_Arrow"))), TEXT(">"), 18, RYStyle::TextDim);
		PutH(Values, Stat.Arrow, 14.f);
		Stat.Next = Build::MakeHeading(Tree, FName(*(Name + TEXT("_Next"))), FString(), 20, RYStyle::Good);
		PutH(Values, Stat.Next, 14.f, true);
		Stat.Gain = Build::MakeHeading(Tree, FName(*(Name + TEXT("_Gain"))), FString(), 15, RYStyle::Good);
		PutH(Values, Stat.Gain);

		// One bar: what he has, and behind it what comes to it
		UOverlay* Bars = New<UOverlay>(Tree, Name + TEXT("_Bars"));
		PutV(Box, Fixed(Tree, Name + TEXT("_BarsSize"), Bars, 0.f, 10.f), 5.f);
		Stat.NextBar = Build::MakeProgressBar(Tree, FName(*(Name + TEXT("_NextBar"))), RYStyle::Good);
		Stat.NowBar = Build::MakeProgressBar(Tree, FName(*(Name + TEXT("_NowBar"))), RYStyle::Warn);
		FProgressBarStyle Bare = Stat.NowBar->GetWidgetStyle();
		Bare.BackgroundImage = Build::MakeRoundedBrush(FLinearColor::Transparent, FLinearColor::Transparent, 4.f, 0.f);
		Stat.NowBar->SetWidgetStyle(Bare);
		for (UProgressBar* Bar : { Stat.NextBar, Stat.NowBar })
		{
			UOverlaySlot* S = Bars->AddChildToOverlay(Bar);
			S->SetHorizontalAlignment(HAlign_Fill);
			S->SetVerticalAlignment(VAlign_Fill);
		}
	}

	PutV(Owned, Build::MakeAccentStrip(Tree, TEXT("UpgradeCardLine"), RYStyle::WithAlpha(RYStyle::GlassRim, 0.8f), 2.f), 24.f);
	auto AddMoney = [&](const TCHAR* Name, const TCHAR* Label, int32 FontSize, float Above, UTextBlock*& OutValue)
	{
		UHorizontalBox* Row = New<UHorizontalBox>(Tree, FString(Name) + TEXT("_Row"));
		PutV(Owned, Row, Above);
		PutH(Row, Build::MakeHeading(Tree, FName(*(FString(Name) + TEXT("_Label"))), Label, 15, RYStyle::TextDim), 0.f, true);
		PutH(Row, Picture(Tree, FString(Name) + TEXT("_Coin"), Tex_IconCoin, FontSize + 8.f));
		OutValue = Build::MakeHeading(Tree, FName(Name), FString(), FontSize, RYStyle::Warn);
		PutH(Row, OutValue, 9.f);
		return Row;
	};
	Page.PriceRow = AddMoney(TEXT("Txt_UpgradePrice"), TEXT("Fiyat"), 24, 14.f, Page.Price);
	AddMoney(TEXT("Txt_UpgradeMoney"), TEXT("Paran"), 17, 8.f, Page.Money);
	Page.Buy = Build::MakeFlatButton(Tree, TEXT("Btn_UpgradeBuy"), FString(), 20, RYStyle::Accent);
	Page.BuyLabel = Cast<UTextBlock>(Page.Buy->GetContent());
	OnClick(Page.Buy, [this]() { BuyUpgrade(); });
	PutV(Owned, Fixed(Tree, TEXT("UpgradeBuySize"), Page.Buy, 0.f, 72.f), 20.f);

	UVerticalBox* Missing = New<UVerticalBox>(Tree, TEXT("UpgradeMissing"));
	Page.Missing = Missing;
	PutV(Main, Missing, 24.f);
	PutV(Missing, Build::MakeHeading(Tree, TEXT("Txt_UpgradeMissing"), TEXT("Önce al:"), 16, RYStyle::TextDim));
	Page.Source = Build::MakeText(Tree, TEXT("Txt_UpgradeSource"), FString(), 24, RYStyle::Warn);
	PutV(Missing, Page.Source, 2.f);

	// What the mouse does, and the way out
	UBorder* Hint = Build::MakePlate(Tree, TEXT("UpgradeHint"));
	Hint->SetPadding(FMargin(18.f, 8.f, 22.f, 12.f));
	UHorizontalBox* Hints = New<UHorizontalBox>(Tree, TEXT("UpgradeHintRow"));
	Hint->SetContent(Hints);
	auto AddHint = [&](const TCHAR* Name, const TCHAR* Key, const TCHAR* Text, float Before)
	{
		PutH(Hints, RYKit::Key(Tree, FName(*FString::Printf(TEXT("UpgradeHint_%s"), Name)), Key, 12, true), Before);
		PutH(Hints, Build::MakeHeading(Tree, FName(*FString::Printf(TEXT("Txt_UpgradeHint_%s"), Name)), Text, 14), 9.f);
	};
	AddHint(TEXT("Turn"), TEXT("SOL TIK"), TEXT("Basılı tut: çevir"), 0.f);
	AddHint(TEXT("Close"), TEXT("ESC"), TEXT("Kapat"), 26.f);
	Place(On, Hint, FVector2D(900.f, 1034.f), FVector2D::ZeroVector, FVector2D(0.5f, 1.f));
}

void UWBP_MainHUDBase::EnsureUpgradePreviewStage()
{
	if (!IsValid(UpgradePreviewStage))
	{
		UpgradePreviewStage = AItemUpgradePreviewStage::SpawnFor(GetWorld());
	}
	if (!UpgradePreviewStage || !UpgradePage)
	{
		return;
	}
	UpgradePreviewStage->SetStageActive(true);
	if (!UpgradeBenchMID)
	{
		if (UMaterialInterface* Look = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/IronBrass/M_UI_UpgradeBench.M_UI_UpgradeBench")))
		{
			UpgradeBenchMID = UMaterialInstanceDynamic::Create(Look, this);
		}
		UpgradeHammerSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Environment/SFX_Mine_TimberHammer.SFX_Mine_TimberHammer"));
		UpgradeCoinSound = LoadObject<USoundBase>(nullptr, TEXT("/Game/Audio/Club/SFX_Club_CoinJingle.SFX_Club_CoinJingle"));
	}
	if (UpgradeBenchMID)
	{
		UpgradeBenchMID->SetTextureParameterValue(TEXT("PreviewRT"), UpgradePreviewStage->GetRenderTarget());
		UpgradePage->Bench->SetBrushFromMaterial(UpgradeBenchMID);
		UpgradePage->Bench->SetColorAndOpacity(FLinearColor::White);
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
	bIsRotatingUpgrade3D = false;
	if (UpgradeOverlayRoot)
	{
		UpgradeOverlayRoot->SetVisibility(ESlateVisibility::Visible);
	}
	if (UpgradePage)
	{
		UpgradePage->SinceRise = 1000.f;
		UpgradePage->Waiting = 0.f;
		UpgradePage->bHammerDue = false;
		UpgradePage->bAtBench = AToolBench::IsAtBench(GetOwningPlayerPawn());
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
	OpenUpgradeAt(UCOMP_PrisonerTools::Pick);
}

void UWBP_MainHUDBase::OpenUpgradeAt(int32 ToolIdx)
{
	SelectedUpgradeTool = FMath::Clamp(ToolIdx, 0, UCOMP_PrisonerTools::NumLevels - 1);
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
	if (UpgradeBenchMID)
	{
		UpgradeBenchMID->ClearParameterValues(); // lets go of the stage's picture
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

FRYUpgradeState UWBP_MainHUDBase::ReadUpgradeState() const
{
	if (UpgradePage && UpgradePage->Sample)
	{
		return *UpgradePage->Sample;
	}
	FRYUpgradeState State;
	const ACH_Prisoner* Prisoner = GetOwningPlayer() ? Cast<ACH_Prisoner>(GetOwningPlayer()->GetPawn()) : nullptr;
	if (Prisoner)
	{
		const UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent();
		for (int32 Tool = 0; Tool < UCOMP_PrisonerTools::NumLevels; ++Tool)
		{
			State.Levels[Tool] = Tools->GetToolLevel(Tool);
			State.bOwned[Tool] = Tools->HasTool(Tool);
		}
		const UCOMP_PrisonerStash* Stash = Prisoner->GetStashComponent();
		State.Money = Stash ? Stash->PersonalBlackMarketCoins : 0;
	}
	return State;
}

void UWBP_MainHUDBase::SelectUpgradeTool(int32 ToolIdx)
{
	SelectedUpgradeTool = FMath::Clamp(ToolIdx, 0, UCOMP_PrisonerTools::NumLevels - 1);
	if (!UpgradePage)
	{
		return;
	}
	UpgradePage->Shown = ReadUpgradeState();
	UpgradePage->SinceRise = 1000.f;
	UpgradePage->bHammerDue = false; // Waiting runs on: the answer to the last purchase is still on its way
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->ShowTool(SelectedUpgradeTool, UpgradePage->Shown.Levels[SelectedUpgradeTool], UpgradePage->Shown.bOwned[SelectedUpgradeTool]);
	}
	RefreshUpgradePage();
}

void UWBP_MainHUDBase::StepUpgradeTool(int32 Step)
{
	using namespace RYUpgrade;
	const int32 At = TArrayView<const int32>(ShownTools).Find(SelectedUpgradeTool);
	const int32 To = FMath::Clamp(At + Step, 0, NumTools - 1);
	if (To != At)
	{
		SelectUpgradeTool(ShownTools[To]);
	}
}

void UWBP_MainHUDBase::RefreshUpgradePage()
{
	using namespace RYUpgrade;
	FRYUpgradePage& Page = *UpgradePage;
	const FRYUpgradeState& State = Page.Shown;
	auto Show = [](UWidget* W, bool bShow) { W->SetVisibility(bShow ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Collapsed); };
	auto Write = [](UTextBlock* T, const FString& Text, const FLinearColor& Color) { T->SetText(FText::FromString(Text)); T->SetColorAndOpacity(FSlateColor(Color)); };

	for (int32 i = 0; i < NumTools; ++i)
	{
		const int32 Tool = ShownTools[i];
		const int32 Level = State.Levels[Tool];
		const int32 Price = FTools::GetUpgradePrice(Level);
		const FRYUpgradePage::FToolCard& Card = Page.Cards[i];
		StyleCard(Card.Button, Tool == SelectedUpgradeTool);
		Show(Card.Rim, Tool == SelectedUpgradeTool);
		Card.Icon->SetColorAndOpacity(State.bOwned[Tool] ? FLinearColor::White : FLinearColor(0.04f, 0.05f, 0.06f, 0.9f));
		PaintNotches(Card.Notches, State.bOwned[Tool] ? Level : 0, false, 3.f);
		Show(Card.Coin, State.bOwned[Tool] && Level < MostLevel);
		if (!State.bOwned[Tool])
		{
			Write(Card.State, TEXT("Sende yok"), RYStyle::TextDim);
		}
		else if (Level >= MostLevel)
		{
			Write(Card.State, TEXT("SON SEVİYE"), RYStyle::Good);
		}
		else
		{
			Write(Card.State, FString::Printf(TEXT("$%d"), Price), State.Money >= Price ? RYStyle::Warn : RYStyle::Bad);
		}
	}

	const int32 Level = State.Levels[SelectedUpgradeTool];
	const int32 Price = FTools::GetUpgradePrice(Level);
	const bool bOwned = State.bOwned[SelectedUpgradeTool];
	const bool bLast = Level >= MostLevel;
	const bool bCanPay = Price > 0 && State.Money >= Price;
	Write(Page.Name, ToolTitle(SelectedUpgradeTool), RYStyle::TextMain);
	Write(Page.Level, bOwned ? FString::Printf(TEXT("SEVİYE %d / %d"), Level, MostLevel) : FString(), RYStyle::TextDim);
	PaintNotches(Page.Notches, bOwned ? Level : 0, bOwned && !bLast, 4.f);
	Show(Page.Owned, bOwned);
	Show(Page.Missing, !bOwned);
	Page.Source->SetText(FTools::GetToolSource(SelectedUpgradeTool));

	const TArray<FStat> Stats = GetStats(GetWorld(), SelectedUpgradeTool, Level);
	for (int32 i = 0; i < NumStatRows; ++i)
	{
		const FRYUpgradePage::FStatRow& Row = Page.Stats[i];
		Show(Row.Root, Stats.IsValidIndex(i)); // not every tool has four
		if (!Stats.IsValidIndex(i))
		{
			continue;
		}
		const FStat& Stat = Stats[i];
		const bool bChanges = !bLast && !Stat.Gain.IsEmpty();
		Write(Row.Label, Stat.Label, RYStyle::TextDim);
		Write(Row.Now, Stat.Now, RYStyle::TextMain);
		Write(Row.Next, Stat.Next, RYStyle::Good);
		Write(Row.Gain, Stat.Gain, RYStyle::Good);
		for (UWidget* W : TArray<UWidget*>{ Row.Arrow, Row.Next, Row.Gain })
		{
			Show(W, bChanges);
		}
		Row.NowBar->SetPercent(FMath::Clamp(Stat.NowShare, 0.05f, 1.f));
		Row.NextBar->SetPercent(bChanges ? FMath::Clamp(Stat.NextShare, 0.05f, 1.f) : 0.f);
	}

	Show(Page.PriceRow, !bLast);
	Write(Page.Price, FString::Printf(TEXT("$%d"), Price), bCanPay ? RYStyle::Warn : RYStyle::Bad);
	Write(Page.Money, FString::Printf(TEXT("$%d"), State.Money), RYStyle::Warn);
	StyleBuy(Page.Buy, bCanPay);
	Write(Page.BuyLabel, bLast ? FString(TEXT("SON SEVİYE")) : bCanPay ? FString(TEXT("YÜKSELT")) : FString::Printf(TEXT("$%d EKSİK"), Price - State.Money),
		bLast ? RYStyle::Good : bCanPay ? RYStyle::TextMain : RYStyle::Bad);
}

void UWBP_MainHUDBase::BuyUpgrade()
{
	APlayerController* PC = GetOwningPlayer();
	ACH_Prisoner* Prisoner = PC ? Cast<ACH_Prisoner>(PC->GetPawn()) : nullptr;
	if (!Prisoner || !UpgradePage || UpgradePage->Waiting > 0.f)
	{
		return;
	}
	if (!AToolBench::IsAtBench(Prisoner)) // G-91: pushed away from it; the server would refuse
	{
		CloseUpgradeMenu();
		return;
	}
	UCOMP_PrisonerTools* Tools = Prisoner->GetToolsComponent();
	if (Tools->HasTool(SelectedUpgradeTool) && Tools->CanAffordToolUpgrade(SelectedUpgradeTool))
	{
		UpgradePage->Waiting = RYUpgrade::AnswerSeconds;
		Tools->Server_UpgradeTool(SelectedUpgradeTool); // the page follows when his level has really risen: TickUpgrade
	}
}

void UWBP_MainHUDBase::TickUpgrade(float DeltaTime)
{
	using namespace RYUpgrade;
	if (!bIsUpgradeOpen || !UpgradePage)
	{
		return;
	}
	FRYUpgradePage& Page = *UpgradePage;
	if (Page.bAtBench && !AToolBench::IsAtBench(GetOwningPlayerPawn())) // shoved away, or taken to the cell
	{
		CloseUpgradeMenu();
		return;
	}
	Page.Waiting -= DeltaTime;

	// Levels, money and what he owns are the server's: the page shows whatever arrives
	const FRYUpgradeState State = ReadUpgradeState();
	if (!(State == Page.Shown))
	{
		const int32 Level = State.Levels[SelectedUpgradeTool];
		const bool bRisen = Level > Page.Shown.Levels[SelectedUpgradeTool] && State.bOwned[SelectedUpgradeTool];
		Page.Shown = State;
		if (bRisen)
		{
			Page.Waiting = 0.f;
			Page.SinceRise = 0.f;
			Page.bHammerDue = true;
			UGameplayStatics::PlaySound2D(this, UpgradeCoinSound, 0.55f);
			if (UpgradePreviewStage)
			{
				UpgradePreviewStage->StrikeTo(Level);
			}
		}
		else if (UpgradePreviewStage && Page.SinceRise > NotchSeconds + AItemUpgradePreviewStage::HitAfter)
		{
			UpgradePreviewStage->ShowTool(SelectedUpgradeTool, Level, State.bOwned[SelectedUpgradeTool]);
		}
		RefreshUpgradePage();
	}

	// The new notch fills when the hammer lands
	if (Page.SinceRise < NotchSeconds + AItemUpgradePreviewStage::HitAfter)
	{
		Page.SinceRise += DeltaTime;
		const float Filled = FMath::Clamp((Page.SinceRise - AItemUpgradePreviewStage::HitAfter) / NotchSeconds, 0.f, 1.f);
		if (UImage* Notch = Page.Notches[FMath::Clamp(Page.Shown.Levels[SelectedUpgradeTool], 1, MostLevel) - 1])
		{
			Notch->SetRenderScale(FVector2D(1.f, Filled > 0.f ? 1.f + 0.9f * FMath::Square(1.f - Filled) : 1.f));
			Notch->SetColorAndOpacity(Filled > 0.f ? FMath::Lerp(FLinearColor(1.f, 1.6f, 2.6f), FLinearColor::White, Filled) : FLinearColor(0.12f, 0.12f, 0.12f));
		}
		if (Page.bHammerDue && Page.SinceRise >= AItemUpgradePreviewStage::HitAfter)
		{
			Page.bHammerDue = false;
			UGameplayStatics::PlaySound2D(this, UpgradeHammerSound, 0.8f, 1.08f);
		}
	}

	if (UpgradePreviewStage)
	{
		const FVector2D Pixels = Page.Bench->GetCachedGeometry().GetAbsoluteSize();
		UpgradePreviewStage->SetPictureSize(FIntPoint(FMath::RoundToInt(Pixels.X), FMath::RoundToInt(Pixels.Y)));
	}
}

bool UWBP_MainHUDBase::IsOverUpgradeControl(const FVector2D& ScreenPos) const
{
	return !UpgradePage || UpgradePage->Controls.ContainsByPredicate([&](const UWidget* W) { return W->GetCachedGeometry().IsUnderLocation(ScreenPos); });
}

bool UWBP_MainHUDBase::PickUpgradeToolByKey(const FKey& Key)
{
	static const FKey Rows[2][RYUpgrade::NumTools] = { { EKeys::One, EKeys::Two, EKeys::Three, EKeys::Four, EKeys::Five, EKeys::Six },
		{ EKeys::NumPadOne, EKeys::NumPadTwo, EKeys::NumPadThree, EKeys::NumPadFour, EKeys::NumPadFive, EKeys::NumPadSix } };
	for (int32 i = 0; i < RYUpgrade::NumTools; ++i)
	{
		if (Key == Rows[0][i] || Key == Rows[1][i])
		{
			if (RYUpgrade::ShownTools[i] != SelectedUpgradeTool)
			{
				SelectUpgradeTool(RYUpgrade::ShownTools[i]);
			}
			return true;
		}
	}
	return false;
}

void UWBP_MainHUDBase::ShowUpgradeForPicture(int32 ToolIdx, const TArray<int32>& Levels, const TArray<int32>& NotOwned, int32 Money, const FIntPoint& Pixels)
{
	FRYUpgradeState& State = UpgradePage->Sample.Emplace();
	for (int32 Tool = 0; Tool < UCOMP_PrisonerTools::NumLevels; ++Tool)
	{
		State.Levels[Tool] = Levels.IsValidIndex(Tool) ? Levels[Tool] : 1;
		State.bOwned[Tool] = !NotOwned.Contains(Tool);
	}
	State.Money = Money;
	OpenUpgradeAt(ToolIdx);
	if (UpgradePreviewStage)
	{
		UpgradePreviewStage->SetPictureSize(Pixels);
		UpgradePreviewStage->TakePicture();
	}
}
