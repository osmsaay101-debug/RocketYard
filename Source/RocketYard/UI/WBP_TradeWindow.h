#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYTextCache.h"
#include "UI/RYWindow.h"
#include "WBP_TradeWindow.generated.h"

class ABlackMarketShipBase;
class ATradeGoodsStage;
class UButton;
class UCanvasPanel;
class UCOMP_PrisonerStash;
class UCOMP_Trader;
class UEditableTextBox;
class UHorizontalBox;
class UImage;
class UProgressBar;
class USettingsPanelClick;
class USizeBox;
class USlider;
class UTextBlock;
class UVerticalBox;
struct FRYHaggleRow;

/**
 * G-98: the window of a trader. The black market ship sells and buys (two tabs), a night boat only buys. The goods stand on
 * cards as 3D models with their prices beneath; the chosen one is large on the right and turns with the mouse. For a sale the
 * prisoner names a price: the window shows the chance of a "yes" and the trader's patience, the server decides (UCOMP_Trader).
 */
UCLASS()
class ROCKETYARD_API UWBP_TradeWindow : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** The black market ship or a night boat; set before the window is shown */
	UPROPERTY(BlueprintReadOnly, Category = "RocketYard|Trade")
	TWeakObjectPtr<AActor> Ship;

	/** The pocket in a picture of the window, where nobody plays (URocketYardUIShot) */
	TArray<FInventoryItemData> PocketForPicture;

	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;

	/** What the server said while the window is open: the line under the offer */
	void ShowAnswer(const FText& Message, ENotifySeverity Severity);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void ShowTab(bool bSell);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void Choose(FName ItemId);

	/** The price asked for one piece; kept between what he pays anyway and the end of the haggling */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void SetAsked(int32 NewAsked);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Trade")
	void SetCount(int32 NewCount);

	ATradeGoodsStage* GetStage() const { return Stage; }

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

private:
	/** One thing on the counter or in the pocket */
	struct FGoods
	{
		FInventoryItemData Item; // with the name shown and how many there are
		FText Info;              // buying: what it is good for (G-292)
		int32 Price = 0;
		bool bFromVault = false; // buying: the vault pays, not the pocket
		bool bTaken = false;     // buying: sold out, or he has it already; selling: the trader has had enough of it (G-172)

		bool operator==(const FGoods& O) const
		{
			return Item.ItemId == O.Item.ItemId && Item.Quantity == O.Item.Quantity && Price == O.Price && bTaken == O.bTaken;
		}
	};

	/** The widgets of one place of the grid; the widget tree keeps them */
	struct FCard
	{
		USizeBox* Root = nullptr;
		UButton* Button = nullptr;
		UImage* Picture = nullptr;
		UWidget* Rim = nullptr; // round the chosen one
		UTextBlock* Name = nullptr;
		UTextBlock* Price = nullptr;
		UTextBlock* Count = nullptr;
	};

	// layout (WBP_TradeWindow_Layout.cpp)
	void BuildLayout();
	void BuildTop(UCanvasPanel* Table, const FString& Title);
	void BuildCards(UCanvasPanel* Table);
	void BuildBuyPage(UVerticalBox* Page);
	void BuildSellPage(UVerticalBox* Page);
	/** "- [middle] +" in a row with a label */
	void AddStepper(UVerticalBox* Page, const TCHAR* Name, const FString& Label, UWidget* Middle, TFunction<void()> Less, TFunction<void()> More);
	UButton* AddButton(UHorizontalBox* Row, FName Name, const FString& Label, int32 FontSize, float Width, float Height, const FLinearColor& Fill, TFunction<void()> Click);
	USettingsPanelClick* MakeClick(TFunction<void()> Fn);

	// state
	const ABlackMarketShipBase* GetMarket() const;
	UCOMP_Trader* GetTrader() const;
	UCOMP_PrisonerStash* GetStash() const;
	int32 GetVaultCoins() const;
	TArray<FGoods> ListGoods() const;
	const FGoods* FindChosen() const;
	int32 GetMostAsked(const FGoods& G) const;

	/** Reads the goods again; the cards change only when something did */
	void RefreshGoods(bool bForce = false);
	void RefreshCards();
	void ShowPage(int32 NewPage);
	/** The texts and bars that can change at any time */
	void RefreshMoney();
	void RefreshOffer();
	void RefreshWhoPays(const FGoods& Goods);
	void StepAsked(int32 Dir);
	void SetToVault(bool bVault);
	void SendOffer();
	void SendPurchase();
	void Deposit(bool bAll);

	UFUNCTION()
	void HandleAskedTyped(const FText& Text);
	UFUNCTION()
	void HandleAskedEntered(const FText& Text, ETextCommit::Type CommitMethod);
	UFUNCTION()
	void HandleAskedDragged(float Value);

	UPROPERTY(Transient)
	TObjectPtr<ATradeGoodsStage> Stage;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USettingsPanelClick>> Clicks;

	TArray<FCard> Cards;
	UTextBlock* Txt_Pocket = nullptr;
	UTextBlock* Txt_Vault = nullptr;
	UTextBlock* Txt_Empty = nullptr;
	UTextBlock* Txt_Page = nullptr;
	UTextBlock* Txt_BuyName = nullptr;
	UTextBlock* Txt_BuyPrice = nullptr;
	UTextBlock* Txt_BuyInfo = nullptr; // G-292
	UTextBlock* Txt_BuyNote = nullptr;
	UTextBlock* Txt_BuyWhyNot = nullptr; // why the chosen goods are not sold to him yet
	UTextBlock* Txt_SellName = nullptr;
	UTextBlock* Txt_SellCount = nullptr;
	UTextBlock* Txt_Count = nullptr;
	UTextBlock* Txt_Chance = nullptr;
	UTextBlock* Txt_Patience = nullptr;
	UTextBlock* Txt_Answer = nullptr;
	UVerticalBox* Box_WhoPays = nullptr;
	UVerticalBox* Page_Buy = nullptr;
	UVerticalBox* Page_Sell = nullptr;
	UWidget* Row_Pages = nullptr;
	UImage* Img_Buy = nullptr;
	UImage* Img_Sell = nullptr;
	UImage* Img_Needle = nullptr; // G-215: the chance on a dial
	UProgressBar* Bar_Patience = nullptr;
	UEditableTextBox* Edit_Asked = nullptr;
	USlider* Slider_Asked = nullptr;
	UButton* Btn_TabBuy = nullptr;
	UButton* Btn_TabSell = nullptr;
	UButton* Btn_Buy = nullptr;
	UButton* Btn_Offer = nullptr;
	UButton* Btn_ToPocket = nullptr;
	UButton* Btn_ToVault = nullptr;
	UButton* Btn_DepositHalf = nullptr;
	UButton* Btn_DepositAll = nullptr;

	FRYTextCache Texts;
	TArray<FGoods> Goods;
	FName Chosen = NAME_None;
	int32 Page = 0;
	int32 Count = 1;
	int32 Asked = 0;
	bool bSelling = false;
	bool bToVault = false;
	bool bTurning = false;     // the mouse holds the chosen thing
	bool bShowingAsked = false; // the slider and the box are being set by us, not by him
	float NextGoodsCheck = 0.f;
	float OfferPause = 0.f;    // the server takes one offer in 0.4 s
	float AnswerTime = 0.f;    // how long the trader's last words stay
};
