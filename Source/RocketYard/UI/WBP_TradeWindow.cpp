#include "UI/WBP_TradeWindow.h"
#include "AI_And_Events/BlackMarketShipBase.h"
#include "AI_And_Events/COMP_Trader.h"
#include "Blueprint/WidgetTree.h"
#include "Components/Button.h"
#include "Components/EditableTextBox.h"
#include "Components/HorizontalBox.h"
#include "Components/HorizontalBoxSlot.h"
#include "Components/Image.h"
#include "Components/ProgressBar.h"
#include "Components/SizeBox.h"
#include "Components/Slider.h"
#include "Components/TextBlock.h"
#include "Components/VerticalBox.h"
#include "Core/GS_IslandState.h"
#include "Core/RYKeys.h"
#include "Core/RYTrade.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/World.h"
#include "GameFramework/PlayerState.h"
#include "InputCoreTypes.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Player/CH_Prisoner.h"
#include "Player/COMP_PrisonerStash.h"
#include "UI/PC_PrisonerController_K2.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/RYKit.h"
#include "UI/TradeGoodsStage.h"

namespace
{
	/** What one click on "+" adds to the asked price */
	int32 StepFor(int32 Price)
	{
		return Price < 100 ? 5 : Price < 300 ? 10 : Price < 1000 ? 25 : 50;
	}

	FLinearColor MeterColor(float Share)
	{
		return Share >= 0.6f ? RYStyle::Good : Share >= 0.3f ? RYStyle::Warn : RYStyle::Bad;
	}

	void Show(UWidget* Widget, bool bShown, ESlateVisibility As = ESlateVisibility::SelfHitTestInvisible)
	{
		Widget->SetVisibility(bShown ? As : ESlateVisibility::Collapsed);
	}
}

TSharedRef<SWidget> UWBP_TradeWindow::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		BuildLayout();
	}
	return Super::RebuildWidget();
}

void UWBP_TradeWindow::NativeConstruct()
{
	Super::NativeConstruct();
	SetIsFocusable(true);
	SetVisibility(ESlateVisibility::Visible); // the mouse turns the chosen thing

	Stage = ATradeGoodsStage::SpawnFor(GetWorld());
	UMaterialInterface* Glass = LoadObject<UMaterialInterface>(nullptr, TEXT("/Game/UI/Theme/IronBrass/M_UI_TradeGoods.M_UI_TradeGoods"));
	auto ShowPart = [this, Glass](UImage* Image, int32 Place)
	{
		if (Stage && Glass)
		{
			UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Glass, this);
			Mat->SetTextureParameterValue(TEXT("PreviewRT"), Stage->GetPicture());
			Mat->SetVectorParameterValue(TEXT("Part"), ATradeGoodsStage::GetPart(Place));
			Image->SetBrushFromMaterial(Mat);
		}
	};
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		ShowPart(Cards[i].Picture, i);
	}
	ShowPart(Img_Buy, INDEX_NONE);
	ShowPart(Img_Sell, INDEX_NONE);

	ShowTab(!GetMarket());
	RefreshMoney();
}

void UWBP_TradeWindow::NativeDestruct()
{
	if (Stage)
	{
		Stage->Destroy();
		Stage = nullptr;
	}
	Super::NativeDestruct();
}

void UWBP_TradeWindow::NativeTick(const FGeometry& MyGeometry, float InDeltaTime)
{
	TRACE_CPUPROFILER_EVENT_SCOPE(RY_TradeWindowTick); // F7-10
	Super::NativeTick(MyGeometry, InDeltaTime);
	const UCOMP_Trader* Trader = GetTrader();
	if (GetOwningPlayer() && (!Trader || !Trader->IsOpen()))
	{
		CloseWindow(ERYWindowCloseReason::Forced); // he has cast off
		return;
	}
	NextGoodsCheck -= InDeltaTime;
	if (NextGoodsCheck <= 0.f)
	{
		NextGoodsCheck = 0.2f; // bought or sold by us or by a friend
		RefreshGoods();
	}
	OfferPause = FMath::Max(0.f, OfferPause - InDeltaTime);
	AnswerTime = FMath::Max(0.f, AnswerTime - InDeltaTime);
	RefreshMoney();
	RefreshOffer();
}

FReply UWBP_TradeWindow::NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent)
{
	if (InKeyEvent.GetKey() == EKeys::Escape)
	{
		CloseWindow(ERYWindowCloseReason::Escape);
		return FReply::Handled();
	}
	return Super::NativeOnKeyDown(InGeometry, InKeyEvent);
}

FReply UWBP_TradeWindow::NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	const UImage* Big = bSelling ? Img_Sell : Img_Buy;
	if (Stage && InMouseEvent.GetEffectingButton() == EKeys::LeftMouseButton && Big->GetCachedGeometry().IsUnderLocation(InMouseEvent.GetScreenSpacePosition()))
	{
		bTurning = true;
		return FReply::Handled().CaptureMouse(TakeWidget());
	}
	return Super::NativeOnMouseButtonDown(InGeometry, InMouseEvent);
}

FReply UWBP_TradeWindow::NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bTurning && Stage)
	{
		const FVector2D Moved = InMouseEvent.GetCursorDelta();
		Stage->DragChosen(-Moved.X * 0.6f, Moved.Y * 0.4f);
		return FReply::Handled();
	}
	return Super::NativeOnMouseMove(InGeometry, InMouseEvent);
}

FReply UWBP_TradeWindow::NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent)
{
	if (bTurning)
	{
		bTurning = false;
		return FReply::Handled().ReleaseMouseCapture();
	}
	return Super::NativeOnMouseButtonUp(InGeometry, InMouseEvent);
}

void UWBP_TradeWindow::CloseWindow(ERYWindowCloseReason Reason)
{
	APC_PrisonerController_K2::ReleaseWindow(GetOwningPlayer(), this);
	RemoveFromParent();
}

const ABlackMarketShipBase* UWBP_TradeWindow::GetMarket() const
{
	return Cast<ABlackMarketShipBase>(Ship.Get());
}

UCOMP_Trader* UWBP_TradeWindow::GetTrader() const
{
	return Ship.IsValid() ? Ship->FindComponentByClass<UCOMP_Trader>() : nullptr;
}

UCOMP_PrisonerStash* UWBP_TradeWindow::GetStash() const
{
	const ACH_Prisoner* Prisoner = Cast<ACH_Prisoner>(GetOwningPlayerPawn());
	return Prisoner ? Prisoner->GetStashComponent() : nullptr;
}

int32 UWBP_TradeWindow::GetVaultCoins() const
{
	const AGS_IslandState* Island = GetWorld() ? GetWorld()->GetGameState<AGS_IslandState>() : nullptr;
	return Island ? Island->SharedVaultCoins : 0;
}

TArray<UWBP_TradeWindow::FGoods> UWBP_TradeWindow::ListGoods() const
{
	TArray<FGoods> List;
	if (bSelling)
	{
		const UCOMP_Trader* Trader = GetTrader();
		for (const FInventoryItemData& Item : GetOwningPlayer() ? UCOMP_Trader::GetGoodsOf(GetStash()) : PocketForPicture)
		{
			FGoods& G = List.AddDefaulted_GetRef();
			G.Item = Item;
			G.Item.DisplayName = FRYTrade::GetName(Item);
			G.Price = Trader ? Trader->GetPrice(Item) : 0;
			G.bTaken = Trader && Trader->RefusesGood(Item.ItemId);
		}
	}
	else if (const ABlackMarketShipBase* Market = GetMarket())
	{
		for (const FBlackMarketItemRow& Row : Market->GetOffers())
		{
			// The oxygen tank has no row in DT_TradeGoods: it was taken off this list long ago
			if (FRYTrade::FindGoods(Row.ItemId))
			{
				FGoods& G = List.AddDefaulted_GetRef();
				G.Item.ItemId = Row.ItemId;
				G.Item.DisplayName = Row.DisplayName;
				G.Price = Row.CoinPrice;
				G.bFromVault = Row.bRequiresSharedVault;
				G.Info = Row.Info;
				G.bTaken = Market->IsSoldOut(Row.ItemId) || ABlackMarketShipBase::IsAlreadyOwned(GetStash(), Row.ItemId);
			}
		}
	}
	return List;
}

const UWBP_TradeWindow::FGoods* UWBP_TradeWindow::FindChosen() const
{
	return Goods.FindByPredicate([this](const FGoods& G) { return G.Item.ItemId == Chosen; });
}

int32 UWBP_TradeWindow::GetMostAsked(const FGoods& G) const
{
	const UCOMP_Trader* Trader = GetTrader();
	return Trader ? FMath::Max(G.Price, Trader->GetMostAsked(G.Item)) : G.Price;
}

void UWBP_TradeWindow::ShowTab(bool bSell)
{
	bSelling = bSell || !GetMarket();
	Page = 0;
	if (Btn_TabBuy)
	{
		FRocketYardUIBuilder::StyleButton(Btn_TabBuy, bSelling ? RYStyle::BtnFill : RYStyle::Accent);
	}
	FRocketYardUIBuilder::StyleButton(Btn_TabSell, bSelling ? RYStyle::Accent : RYStyle::BtnFill);
	RefreshGoods(true);
}

void UWBP_TradeWindow::RefreshGoods(bool bForce)
{
	TArray<FGoods> Now = ListGoods();
	if (!bForce && Now == Goods)
	{
		return;
	}
	Goods = MoveTemp(Now);
	Page = FMath::Clamp(Page, 0, FMath::Max(0, (Goods.Num() - 1) / ATradeGoodsStage::Places));
	RefreshCards();

	if (FindChosen())
	{
		SetCount(Count); // he may have fewer now, and the price may be another one
		SetAsked(Asked);
		if (bSelling)
		{
			RefreshWhoPays(*FindChosen());
		}
	}
	else
	{
		// The last one went: his answer to it stays on the screen
		const float AnswerLeft = AnswerTime;
		Choose(Goods.Num() > 0 ? Goods[Page * ATradeGoodsStage::Places].Item.ItemId : FName(NAME_None));
		AnswerTime = bForce ? 0.f : AnswerLeft;
	}
	RefreshOffer();
}

void UWBP_TradeWindow::ShowPage(int32 NewPage)
{
	Page = FMath::Clamp(NewPage, 0, FMath::Max(0, (Goods.Num() - 1) / ATradeGoodsStage::Places));
	RefreshCards();
}

void UWBP_TradeWindow::RefreshCards()
{
	TArray<FName> Ids;
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		const FCard& Card = Cards[i];
		const int32 At = Page * ATradeGoodsStage::Places + i;
		const FGoods* G = Goods.IsValidIndex(At) ? &Goods[At] : nullptr;
		Ids.Add(G ? G->Item.ItemId : FName(NAME_None));
		Card.Root->SetVisibility(G ? ESlateVisibility::SelfHitTestInvisible : ESlateVisibility::Hidden);
		if (!G)
		{
			continue;
		}
		const bool bCut = bSelling && GetTrader() && GetTrader()->GetStrikes(G->Item.ItemId) > 0; // G-172: he was asked too much for it
		Texts.Set(Card.Name, G->Item.DisplayName.ToString());
		Texts.Set(Card.Price, G->bTaken ? FString(bSelling ? TEXT("Almıyor") : TEXT("Alındı")) : FString::Printf(TEXT("$%d"), G->Price));
		Card.Price->SetColorAndOpacity(G->bTaken ? RYKit::Ink : bCut ? RYKit::InkBad : RYKit::InkGood); // on paper
		Texts.Set(Card.Count, bSelling ? FString::Printf(TEXT("x%d"), G->Item.Quantity) : FString());
		Card.Picture->SetRenderOpacity(G->bTaken ? 0.35f : 1.f);
		Show(Card.Rim, G->Item.ItemId == Chosen, ESlateVisibility::HitTestInvisible);
	}
	if (Stage)
	{
		Stage->ShowGoods(Ids);
	}
	Show(Row_Pages, Goods.Num() > ATradeGoodsStage::Places);
	Texts.Set(Txt_Page, FString::Printf(TEXT("%d / %d"), Page + 1, 1 + (Goods.Num() - 1) / ATradeGoodsStage::Places));
	Show(Txt_Empty, Goods.Num() == 0, ESlateVisibility::HitTestInvisible);
	Texts.Set(Txt_Empty, bSelling ? TEXT("Cebinde satılacak bir şey yok.") : TEXT("Bugün satacak bir şeyi yok."));
}

void UWBP_TradeWindow::Choose(FName ItemId)
{
	Chosen = ItemId;
	Count = 1;
	AnswerTime = 0.f;
	for (int32 i = 0; i < Cards.Num(); ++i)
	{
		const int32 At = Page * ATradeGoodsStage::Places + i;
		Show(Cards[i].Rim, Goods.IsValidIndex(At) && Goods[At].Item.ItemId == Chosen, ESlateVisibility::HitTestInvisible);
	}
	if (Stage)
	{
		Stage->ShowChosen(Chosen);
	}

	const FGoods* G = FindChosen();
	Show(Page_Buy, G && !bSelling);
	Show(Page_Sell, G && bSelling);
	if (!G)
	{
		return;
	}
	Texts.Set(bSelling ? Txt_SellName : Txt_BuyName, G->Item.DisplayName.ToString());
	Texts.Set(Txt_BuyInfo, RYKeys::InText(G->Info.ToString()));
	if (bSelling)
	{
		RefreshWhoPays(*G);
		SetAsked(G->Price); // a sure "yes" to start with
		SetCount(1);
	}
	RefreshOffer();
}

void UWBP_TradeWindow::RefreshWhoPays(const FGoods& G)
{
	Box_WhoPays->ClearChildren();
	const FRYTradeGoodsRow* Row = FRYTrade::FindGoods(G.Item.ItemId);
	const UCOMP_Trader* Trader = GetTrader();
	if (!Row || !Trader)
	{
		return;
	}
	TArray<FName> Buyers;
	Row->BuyerPrices.GetKeys(Buyers);
	Buyers.Sort([Row](const FName& A, const FName& B) { return Row->BuyerPrices[A] > Row->BuyerPrices[B]; });
	auto AddLine = [&](FString Who, int32 Price, bool bHere)
	{
		Who.RemoveFromEnd(TEXT(" Teknesi"));
		UHorizontalBox* Line = WidgetTree->ConstructWidget<UHorizontalBox>();
		FRocketYardUIBuilder::AddToVBox(Box_WhoPays, Line, 3.f);
		const FLinearColor& Color = bHere ? RYStyle::Good : RYStyle::TextDim;
		Line->AddChildToHorizontalBox(FRocketYardUIBuilder::MakeText(WidgetTree, NAME_None, Who, 15, Color))->SetSize(FSlateChildSize(ESlateSizeRule::Fill));
		UTextBlock* Pays = FRocketYardUIBuilder::MakeText(WidgetTree, NAME_None, FString::Printf(TEXT("$%d"), Price), 15, Color);
		Pays->SetAutoWrapText(false);
		Line->AddChildToHorizontalBox(Pays);
	};
	for (const FName& Buyer : Buyers)
	{
		const bool bHere = Buyer == Trader->BuyerId;
		AddLine(FRYTrade::GetBuyerName(Buyer).ToString(), bHere ? G.Price : FRYTrade::GetPriceToday(GetWorld(), Buyer, G.Item), bHere);
	}
	const int32 Plain = FRYTrade::GetPriceToday(GetWorld(), NAME_None, G.Item);
	const bool bOneOfThem = !Buyers.Contains(Trader->BuyerId);
	if (bOneOfThem && G.Price != Plain) // G-172: he pays less than the others tonight
	{
		AddLine(FRYTrade::GetBuyerName(Trader->BuyerId).ToString(), G.Price, true);
	}
	AddLine(TEXT("Diğerleri"), Plain, bOneOfThem && G.Price == Plain);
}

void UWBP_TradeWindow::SetCount(int32 NewCount)
{
	const FGoods* G = FindChosen();
	Count = FMath::Clamp(NewCount, 1, G ? FMath::Max(1, G->Item.Quantity) : 1);
	RefreshOffer();
}

void UWBP_TradeWindow::SetAsked(int32 NewAsked)
{
	const FGoods* G = FindChosen();
	if (!G || !bSelling)
	{
		return;
	}
	const TGuardValue<bool> Guard(bShowingAsked, true);
	const int32 Most = GetMostAsked(*G);
	Asked = FMath::Clamp(NewAsked, G->Price, Most);
	Edit_Asked->SetText(FText::FromString(FString::FromInt(Asked)));
	Slider_Asked->SetMinValue(G->Price);
	Slider_Asked->SetMaxValue(FMath::Max(Most, G->Price + 1));
	Slider_Asked->SetValue(Asked);
	RefreshOffer();
}

void UWBP_TradeWindow::StepAsked(int32 Dir)
{
	if (const FGoods* G = FindChosen())
	{
		const int32 Step = StepFor(G->Price);
		SetAsked(Dir > 0 ? (Asked / Step + 1) * Step : ((Asked - 1) / Step) * Step);
	}
}

void UWBP_TradeWindow::HandleAskedDragged(float Value)
{
	const FGoods* G = bShowingAsked ? nullptr : FindChosen();
	if (G)
	{
		// In round steps, and both ends can be reached
		const int32 Step = StepFor(G->Price), Most = GetMostAsked(*G);
		SetAsked(Value <= G->Price + Step * 0.5f ? G->Price : Value >= Most - Step * 0.5f ? Most : FMath::RoundToInt(Value / Step) * Step);
	}
}

void UWBP_TradeWindow::HandleAskedTyped(const FText& Text)
{
	const FGoods* G = bShowingAsked ? nullptr : FindChosen();
	if (G)
	{
		// The box is left alone while he types; it is put right when he is done
		const TGuardValue<bool> Guard(bShowingAsked, true);
		Asked = FMath::Clamp(FCString::Atoi(*Text.ToString()), G->Price, GetMostAsked(*G));
		Slider_Asked->SetValue(Asked);
		RefreshOffer();
	}
}

void UWBP_TradeWindow::HandleAskedEntered(const FText& Text, ETextCommit::Type CommitMethod)
{
	SetAsked(FCString::Atoi(*Text.ToString()));
}

void UWBP_TradeWindow::SetToVault(bool bVault)
{
	bToVault = bVault;
	FRocketYardUIBuilder::StyleButton(Btn_ToPocket, bToVault ? RYStyle::BtnFill : RYStyle::Warn);
	FRocketYardUIBuilder::StyleButton(Btn_ToVault, bToVault ? RYStyle::Warn : RYStyle::BtnFill);
}

void UWBP_TradeWindow::SendOffer()
{
	APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>();
	if (PC && FindChosen() && OfferPause <= 0.f)
	{
		OfferPause = 0.5f;
		PC->Server_OfferSale(Ship.Get(), Chosen, Count, Asked, bToVault);
	}
}

void UWBP_TradeWindow::SendPurchase()
{
	APC_PrisonerController* PC = GetOwningPlayer<APC_PrisonerController>();
	const FGoods* G = FindChosen();
	if (PC && G && OfferPause <= 0.f)
	{
		OfferPause = 0.5f;
		PC->Server_BuyBlackMarketItem(Cast<ABlackMarketShipBase>(Ship.Get()), Chosen, G->bFromVault);
	}
}

void UWBP_TradeWindow::Deposit(bool bAll)
{
	UCOMP_PrisonerStash* Stash = GetStash();
	const int32 Amount = Stash ? (bAll ? Stash->PersonalBlackMarketCoins : Stash->PersonalBlackMarketCoins / 2) : 0;
	if (Amount > 0)
	{
		Stash->Server_DepositToSharedVault(Amount);
	}
}

void UWBP_TradeWindow::ShowAnswer(const FText& Message, ENotifySeverity Severity)
{
	AnswerTime = 5.f;
	Texts.Set(Txt_Answer, Message.ToString());
	Txt_Answer->SetColorAndOpacity(Severity == ENotifySeverity::Success ? RYStyle::Good
		: Severity == ENotifySeverity::Warning ? RYStyle::Warn
		: Severity == ENotifySeverity::Danger ? RYStyle::Bad : RYStyle::TextMain);
}

void UWBP_TradeWindow::RefreshMoney()
{
	const UCOMP_PrisonerStash* Stash = GetStash();
	const int32 Pocket = Stash ? Stash->PersonalBlackMarketCoins : 0;
	Texts.Set(Txt_Pocket, FString::Printf(TEXT("Cep: $%d"), Pocket));
	Texts.Set(Txt_Vault, FString::Printf(TEXT("Kasa: $%d"), GetVaultCoins()));
	Btn_DepositHalf->SetIsEnabled(Pocket > 1);
	Btn_DepositAll->SetIsEnabled(Pocket > 0);
}

void UWBP_TradeWindow::RefreshOffer()
{
	const FGoods* G = FindChosen();
	FString Hint;
	bool bAbsurd = false; // G-172
	if (G && !bSelling)
	{
		const UCOMP_PrisonerStash* Stash = GetStash();
		const int32 Missing = G->Price - (G->bFromVault ? GetVaultCoins() : Stash ? Stash->PersonalBlackMarketCoins : 0);
		const bool bShort = !G->bTaken && Missing > 0 && GetOwningPlayer();
		Texts.Set(Txt_BuyPrice, FString::Printf(TEXT("$%d"), G->Price));
		Texts.Set(Txt_BuyNote, G->bTaken ? (Chosen == ABlackMarketShipBase::RocketChairId ? FString(TEXT("Rokette yer kalmadı (8/8)")) : FString(TEXT("Alındı")))
			: bShort ? FString::Printf(TEXT("%s $%d eksik"), G->bFromVault ? TEXT("Kasada") : TEXT("Cebinde"), Missing)
			: FString(G->bFromVault ? TEXT("Kasadan ödenir") : TEXT("Cebinden ödenir")));
		Txt_BuyNote->SetColorAndOpacity(bShort ? RYStyle::Bad : RYStyle::TextDim);
		const ABlackMarketShipBase* Market = GetMarket();
		const FString WhyNot = Market && !G->bTaken ? Market->GetLockReason(Stash, Chosen).ToString() : FString(); // G-239
		Texts.Set(Txt_BuyWhyNot, WhyNot);
		Txt_BuyWhyNot->SetVisibility(WhyNot.IsEmpty() ? ESlateVisibility::Collapsed : ESlateVisibility::HitTestInvisible);
		Btn_Buy->SetIsEnabled(!G->bTaken && WhyNot.IsEmpty() && OfferPause <= 0.f);
	}
	else if (G)
	{
		const UCOMP_Trader* Trader = GetTrader();
		const APlayerController* PC = GetOwningPlayer();
		const APlayerState* Me = PC ? PC->PlayerState.Get() : nullptr;
		const float Patience = Trader ? Trader->GetPatience(Me) : 0.f;
		const float Chance = Patience > 0.f ? Trader->GetChance(Me, G->Item, Asked) : 0.f;
		Texts.Set(Txt_SellCount, FString::Printf(TEXT("Cebinde %d tane"), G->Item.Quantity));
		Texts.Set(Txt_Count, FString::FromInt(Count));
		Texts.Set(Txt_Chance, FString::Printf(TEXT("Kabul %%%d"), FMath::RoundToInt(Chance * 100.f)));
		Txt_Chance->SetColorAndOpacity(FSlateColor(MeterColor(Chance)));
		Img_Needle->SetRenderTransformAngle(-120.f + 240.f * Chance); // T_Kit_Dial: red on the left, green on the right
		Texts.Set(Txt_Patience, FString::Printf(TEXT("Sabrı %%%d"), FMath::CeilToInt(Patience * 100.f)));
		Bar_Patience->SetPercent(Patience);
		Txt_Patience->SetColorAndOpacity(FSlateColor(MeterColor(Patience)));
		Texts.Set(Cast<UTextBlock>(Btn_Offer->GetContent()), FString::Printf(TEXT("TEKLİF ET  $%d"), Asked * Count));
		Btn_Offer->SetIsEnabled(Patience > 0.f && !G->bTaken && OfferPause <= 0.f);
		bAbsurd = Patience > 0.f && !G->bTaken && FRYTrade::IsAbsurd(Chance);
		const int32 Loss = FMath::RoundToInt(FRYTrade::GetPatienceLoss(Asked, G->Price, Chance) * 100.f);
		Hint = Patience <= 0.f ? FString(TEXT("Bu gece senden mal almıyor."))
			: G->bTaken ? FString(TEXT("Bu malı bu gece almıyor."))
			: bAbsurd && Trader->GetStrikes(Chosen) > 0 ? FString::Printf(TEXT("Saçma teklif! Sabrı %%%d azalır, bu malı da bırakabilir."), Loss)
			: bAbsurd ? FString::Printf(TEXT("Saçma teklif! Sabrı %%%d azalır, fiyatı da kırar."), Loss)
			: Asked > G->Price ? FString::Printf(TEXT("Kabul etmezse sabrı %%%d azalır."), Loss)
			: FString();
	}
	if (AnswerTime <= 0.f && Texts.Set(Txt_Answer, Hint))
	{
		Txt_Answer->SetColorAndOpacity(bAbsurd ? RYStyle::Bad : RYStyle::TextDim);
	}
}
