#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYTextCache.h"
#include "UI/RocketYardUIBuilder.h"
#include "UI/RYScrapStyle.h"
#include "UI/RYKeyMark.h"
#include "WBP_MainHUDBase.generated.h"

class UBorder;
class UButton;
class UImage;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UProgressBar;
class USlider;
class UTextBlock;
class UTexture2D;
class UUniformGridPanel;
class UWidget;
class AGS_IslandState;
class UCOMP_PrisonerStash;
class AItemUpgradePreviewStage;
class UWBP_SettingsPanel;

/** One line of the notification stack (F2-03) */
USTRUCT()
struct FHudNotice
{
	GENERATED_BODY()

	FText Text;
	ENotifySeverity Severity = ENotifySeverity::Info;
	int32 Count = 1;
	float Remaining = 0.f;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> Root;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Label;
};

USTRUCT()
struct FInventorySlotWidgets
{
	GENERATED_BODY()

	UPROPERTY(Transient)
	TObjectPtr<UWidget> RootWidget;

	UPROPERTY(Transient)
	TObjectPtr<UImage> IconImage;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> QtyText;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> NameText;
};

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MainHUDBase : public UUserWidget
{
	GENERATED_BODY()

public:
	/** Old entry point: an Info notification */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowStatusToast(const FText& Message, float Duration = 3.0f);

	/** Adds a line to the notification stack (max 3 visible; the same message again shows "x2") */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowNotification(const FText& Message, ENotifySeverity Severity = ENotifySeverity::Info, float Duration = 3.0f);

	/** Ring around the crosshair for multi-hit jobs (dig, ore, shaft) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowWorkProgress(const FText& Label, float Fraction);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ToggleInventoryOverlay();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void SetInventoryOpen(bool bOpen);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void TogglePauseOverlay();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void SetPauseOpen(bool bOpen);

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsPauseOpen() const { return bIsPauseOpen; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsInventoryOpen() const { return bIsInventoryOpen; }

	/** G-174: the tool squares are away; this shows them for a moment (a tool was chosen or taken). With the bag open they stay */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void ShowToolDock();

	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsToolDockShown() const;

	/** G-174: how much of the dock is seen (0..1) with so many seconds left */
	static float ToolDockAlpha(float SecondsLeft, bool bBag, bool bGame);

	UTexture2D* GetItemIcon(const FInventoryItemData& Item) const { return ResolveItemIcon(Item); }

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenUpgradeMenu();

	/** G-72: the same screen with the pick on the stage. G-91: the bench (AToolBench) is the only thing that opens it */
	void OpenPickBench();
	/** The upgrade screen with this tool chosen (UCOMP_PrisonerTools::Pick, Axe, Basket...) */
	void OpenUpgradeAt(int32 ToolIdx);

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void CloseUpgradeMenu();

	bool IsUpgradeMenuOpen() const { return bIsUpgradeOpen; }

	/** G-152, pictures in the editor: the page with made-up levels and money, the bench drawn for a screen of this size */
	void ShowUpgradeForPicture(int32 ToolIdx, const TArray<int32>& Levels, const TArray<int32>& NotOwned, int32 Money, const FIntPoint& Pixels);

	/** G-291: the card at the top right for who plays for the first time */
	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	class UWBP_Guide* GetGuide() const { return Guide; }

	/** Inventory, pause or upgrade bench is open (F2-04: counts as the one open window) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|UI")
	bool IsAnyPanelOpen() const { return bIsInventoryOpen || bIsPauseOpen || bIsUpgradeOpen; }

	/** Closes inventory, pause and upgrade bench (a window opens, or the player is knocked down) */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void CloseAllPanels();

	UFUNCTION(BlueprintImplementableEvent, Category = "RocketYard|UI")
	void BP_OnQuotasRefreshed(const TArray<FResourceQuotaEntry>& Quotas);

private:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;
	virtual FReply NativeOnPreviewMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonDown(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonDoubleClick(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseMove(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseButtonUp(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;
	virtual FReply NativeOnMouseWheel(const FGeometry& InGeometry, const FPointerEvent& InMouseEvent) override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_DayNumber;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PhaseName;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PhaseTimer;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_QuotaSummary;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ActiveNightBoat;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_StatusToast;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_InteractPrompt;

	/** G-166: small, below the prompt: what the fish in his hands weighs as a rule, or by the scale */
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_FishWeight;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Oxygen;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> Bar_HudStamina;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_HudCash;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_RocketProgress;

	UFUNCTION()
	void HandlePhaseChanged(EDayPhase NewPhase);

	UFUNCTION()
	void HandleDailyQuotasUpdated(const TArray<FResourceQuotaEntry>& Quotas);

	UFUNCTION()
	void HandleSharedVaultUpdated(int32 NewVaultCoins);

	UFUNCTION()
	void HandleNightBoatChanged(FName BoatId, const FText& BoatDisplayName);

	UFUNCTION()
	void HandleRocketProgressUpdated(int32 PartsBuilt, float NewPercent);

	UFUNCTION()
	void HandleCloseInventoryClicked();

	UFUNCTION()
	void HandleSplitSliderChanged(float NewValue);

	UFUNCTION()
	void HandleSplitMinusClicked();

	UFUNCTION()
	void HandleSplitPlusClicked();

	UFUNCTION()
	void HandleSplitHalfClicked();

	UFUNCTION()
	void HandleSplitPickUpClicked();

	UFUNCTION()
	void HandleSplitDropClicked();

	UFUNCTION()
	void HandleSplitCancelClicked();

	// Pause & Settings Menu Callbacks
	UFUNCTION()
	void HandlePauseResumeClicked();

	UFUNCTION()
	void HandlePauseShowDossierClicked();

	UFUNCTION()
	void HandlePauseOpenSettingsClicked();

	UFUNCTION()
	void HandlePauseSettingsPanelClosed();

	UPROPERTY(Transient)
	TObjectPtr<UWBP_SettingsPanel> ActiveSettingsPanel;

	UFUNCTION()
	void HandlePauseOpenLobbyClicked();

	UFUNCTION()
	void HandlePauseReturnMenuClicked();

	/** G-175 */
	UFUNCTION()
	void HandlePauseUnstuckClicked();
	/** Its label counts down until it works again */
	void TickUnstuckButton();

	UFUNCTION()
	void HandlePauseQuitClicked();

	UFUNCTION()
	void HandleSettingsCycleQualityClicked();

	UFUNCTION()
	void HandleSettingsCycleWindowModeClicked();

	UFUNCTION()
	void HandleSettingsCycleResolutionClicked();

	UFUNCTION()
	void HandleSettingsToggleVSyncClicked();

	UFUNCTION()
	void HandleSettingsSensitivityChanged(float NewValue);

	UFUNCTION()
	void HandleSettingsVolumeChanged(float NewValue);

	UFUNCTION()
	void HandleSettingsApplyClicked();

	UFUNCTION()
	void HandleSettingsBackClicked();

private:
	void BuildDefaultLayout();
	// F2-01: BuildDefaultLayout calls these in order; each lives in the WBP_MainHUD_*.cpp file of its part.
	void BuildLayout_HotbarAndStamina(class UCanvasPanel* Canvas);
	void BuildLayout_StatusTop(class UCanvasPanel* Canvas);
	void BuildLayout_CenterPrompts(class UCanvasPanel* Canvas);
	void BuildLayout_InventoryWindow(class UCanvasPanel* Canvas);
	/** G-77: one more slot at the end of the belt bag's grid */
	void AddBagCell();
	/** G-215: what he smuggles stands in the bag as models; the stage is there only while the bag is open */
	void ShowBagGoods(bool bShow);
	void RefreshBagPockets();
	UPROPERTY(Transient)
	TObjectPtr<class ATradeGoodsStage> BagStage;
	struct FBagPocket
	{
		UImage* Tool = nullptr;
		UBorder* Key = nullptr;
	};
	TArray<FBagPocket> BagPockets; // pickaxe, axe, rod, headlamp; the widget tree keeps the widgets
	void BuildLayout_SplitPopup(class UCanvasPanel* Canvas);
	void BuildLayout_DragGhost(class UCanvasPanel* Canvas);
	void BuildLayout_PauseAndSettings(class UCanvasPanel* Canvas);
	void BuildLayout_UpgradeWindow(class UCanvasPanel* Canvas);
	/** Content on a HUD panel ("<Prefix>_Ov", its background "<Prefix>_Bg") */
	class UOverlay* WrapInPanel(const FString& Prefix, UWidget* Content, FMargin ContentPadding);
	void LoadConceptCAssets();
	void RefreshAllFromIslandState();

	/** Binds to the island GameState. On a client it can replicate after the HUD is built; then this
	 *  retries every IslandStateRetrySeconds until it is there. Returns true once bound. */
	bool TryBindIslandState();
	FTimerHandle IslandStateRetryTimer;
	int32 IslandStateBindRetries = 0;
	static constexpr float IslandStateRetrySeconds = 0.25f;

public:
	/** Test/diagnostics: true once the HUD listens to the island GameState */
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	bool IsBoundToIslandState() const { return CachedIslandState.IsValid(); }

	/** Test/diagnostics: how many retries it took to find the GameState (0 = it was there at once) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	int32 GetIslandStateBindRetries() const { return IslandStateBindRetries; }

private:
	void RefreshInventoryGrid(UCOMP_PrisonerStash* Stash);
	UTexture2D* ResolveItemIcon(const FInventoryItemData& Item) const;
	UCOMP_PrisonerStash* GetOwningPrisonerStash() const;

	bool FindSlotUnderScreenPos(const FVector2D& ScreenPos, int32& OutSlotIndex) const;
	bool IsScreenPosInsideInventoryCard(const FVector2D& ScreenPos) const;
	void StartDraggingStack(int32 SlotIndex, int32 Quantity, const FInventoryItemData& Item, bool bHoldMode, const FVector2D& ScreenPos);
	void UpdateDragGhostPosition(const FVector2D& ScreenPos);
	void CompleteDragAtScreenPos(const FVector2D& ScreenPos);
	void CancelActiveDrag();
	void OpenSplitPopup(int32 SlotIndex, const FInventoryItemData& Item);
	void CloseSplitPopup();
	void UpdateSplitPopupLabels();
	void RefreshSettingsMenuLabels();
	void TrackInventoryChangesForLootPop(UCOMP_PrisonerStash* Stash);
	void TriggerLootPopup(const FInventoryItemData& Item, int32 AddedQty);
	// G-152: the upgrade page
	void EnsureUpgradePreviewStage();
	void SelectUpgradeTool(int32 ToolIdx);
	/** The next one on the rail (+1) or the one before (-1) */
	void StepUpgradeTool(int32 Step);
	bool PickUpgradeToolByKey(const FKey& Key);
	bool IsOverUpgradeControl(const FVector2D& ScreenPos) const;
	struct FRYUpgradeState ReadUpgradeState() const;
	void RefreshUpgradePage();
	void BuyUpgrade();
	void TickUpgrade(float DeltaTime);

	TWeakObjectPtr<AGS_IslandState> CachedIslandState;
	float RadialTimeRemaining = 0.f;

	// F2-03 notification stack
	static constexpr int32 MaxVisibleNotices = 3;

	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> NoticeStack;

	UPROPERTY(Transient)
	TArray<FHudNotice> Notices;

	int32 NoticeSerial = 0;

	void BuildLayout_Notifications(class UCanvasPanel* Canvas);
	void TickNotifications(float DeltaTime);
	void RemoveNotice(int32 Index);
	void RefreshNoticeLabel(FHudNotice& Notice);

	// F2-07 fatigue feedback (WBP_MainHUD_Feedback.cpp)
	UPROPERTY(Transient)
	TObjectPtr<UBorder> HudStaminaBorder;

	UPROPERTY(Transient)
	TObjectPtr<class USoundBase> ExhaustedBreathSound;

	TWeakObjectPtr<class APawn> FeedbackPawn;
	bool bWasExhausted = false;
	bool bStaminaBarTinted = false;
	float ExhaustShakeTime = 0.f;
	double LastBreathTime = -100.0;
	TWeakObjectPtr<class UAudioComponent> LastBreathAudio;
	int32 BreathPlayCount = 0;

	void BuildLayout_Feedback(class UCanvasPanel* Canvas);
	void TickFeedback(float DeltaTime);

public:
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	int32 GetBreathPlayCount() const { return BreathPlayCount; }

	/** The breathless sound is playing on this player's audio device right now */
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	bool IsBreathSoundPlaying() const;

	/** True while the stamina bar shakes because stamina ran out */
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	bool IsStaminaBarShaking() const { return ExhaustShakeTime > 0.f; }

private:
	float HazardTimeRemaining = 0.f;
	float LootPopTimeRemaining = 0.f;
	bool bItemTotalsInitialized = false;
	TMap<FName, int32> CachedItemTotals;
	bool bIsInventoryOpen = false;
	bool bIsUpgradeOpen = false;
	int32 SelectedUpgradeTool = 0;
	bool bIsRotatingUpgrade3D = false;
	FVector2D UpgradeDragLastPos = FVector2D::ZeroVector;
	TSharedPtr<struct FRYUpgradePage> UpgradePage;
	bool bIsPauseOpen = false;
	bool bShowingSettingsPanel = false;
	int32 PendingQualityLevel = 2;
	int32 PendingWindowModeIdx = 1; // 0=Fullscreen, 1=WindowedFullscreen, 2=Windowed
	int32 PendingResolutionIdx = 2; // 0=1280x720, 1=1600x900, 2=1920x1080, 3=2560x1440
	bool bPendingVSync = true;
	float PendingSensitivity = 1.0f;
	float PendingMasterVolume = 1.0f;
	int32 CachedEquippedSlot = -1;

	/** F7-10: per-frame HUD texts are only re-set when their value changes */
	FRYTextCache HudTexts;
	float InventoryRefreshTimer = 0.f;

	// Drag / Split-Hold State
	bool bIsDraggingItem = false;
	bool bDragIsClickHoldMode = false; // true after Split->PickUp so user clicks destination slot or outside
	bool bHasMovedBeyondClickThreshold = false;
	FVector2D DragStartScreenPos = FVector2D::ZeroVector;
	FInventoryItemData DraggedItemSnapshot;
	int32 DragSourceSlot = -1;
	int32 DragQuantity = 0;

	// Split Popup State
	bool bIsSplitPopupOpen = false;
	int32 SplitSourceSlot = -1;
	int32 SplitMaxQuantity = 1;
	int32 SplitSelectedQuantity = 1;
	FInventoryItemData SplitSourceItemData;

	// HUD widgets
	UPROPERTY(Transient)
	TObjectPtr<UBorder> CrosshairDot;

	// How far the work in front of him is (G-154: marks or a stroke of paint)
	UPROPERTY(Transient)
	TObjectPtr<UWidget> RadialProgressRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RadialProgressLabel;

	UPROPERTY(Transient)
	FRYScrapTally WorkTally;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> WorkBarRoot;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> WorkFill;

	// Warning stamp
	UPROPERTY(Transient)
	TObjectPtr<UWidget> HazardStampRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_HazardStamp;

	// The keys (WorldMark, HandsMark)
	UPROPERTY(Transient)
	TObjectPtr<UWidget> InteractCardRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> InteractMatRow;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_InteractWood;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_InteractMetal;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_InteractTallow;

	/** G-215: the keys on the thing he looks at, and those of what is in his hands or under him */
	FRYKeyMark WorldMark;
	FRYKeyMark HandsMark;
	/** RYKeyMarks::NameOf is asked again only for another thing or another line */
	TWeakObjectPtr<const AActor> NamedFor;
	FText NamedLine;
	FString NamedAs;
	/** How each tool of the dock is painted: 0 plain, 1 chosen (its brushes are set only when that changes) */
	TArray<int8> HotbarLit;

	// F2-02: top-right island status panel. Quota rows are built from GameState's DailyQuotas (DT_DailyQuotas).
	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> QuotaRowsBox;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProgressBar>> QuotaRowBars;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> QuotaRowValues;

	TArray<FName> QuotaRowIds;

	// G-121: the tool dock (middle) and the quota bar (right) share the bottom row; the bar gets narrower where the screen is
	UPROPERTY(Transient)
	TObjectPtr<class UHorizontalBox> ToolDockRow;

	/** G-139: at a game table these are away (ERYStationScreen): the clock, the bars, the tools and the quota; the money where it is not played for */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UWidget>> TableHidden;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> CashBox;

	UPROPERTY(Transient)
	TObjectPtr<class USizeBox> QuotaBarBox;

	void FitQuotaBar(float ScreenWidth);

	// G-174 (WBP_MainHUD_Dock.cpp)
	void TickToolDock(float DeltaTime);
	float ToolDockLeft = 0.f;
	bool bAtGameTable = false;
	/** The bag closes by itself when he has not touched the mouse for a while */
	float BagIdle = 0.f;
	FVector2D BagCursor = FVector2D::ZeroVector;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RocketStage;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RocketNext;

	UPROPERTY(Transient)
	TObjectPtr<class UDataTable> RocketPartsTable;

	EDayPhase LastHudPhase = EDayPhase::Day;
	FText LastNightBoatName;

	void RebuildQuotaRows(const TArray<FResourceQuotaEntry>& Quotas);
	void RefreshNightBoatLine();

	// Rising Loot Pop-up above [TAB]
	UPROPERTY(Transient)
	TObjectPtr<UWidget> LootPopRoot;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_LootPopIcon;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_LootPopQty;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_DualRingFill;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_DualRingFrame;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> DualRingMID;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RingCenterAlert;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RingHealthPct;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RingStaminaPct;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> HotbarSlotBorders;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UImage>> HotbarSlotBgs;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_TabBadgeCount;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> InventoryOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> InvCardRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_ContrabandHeaderCount;

	UPROPERTY(Transient)
	TObjectPtr<UUniformGridPanel> BagGrid;

	UPROPERTY(Transient)
	TArray<FInventorySlotWidgets> ContrabandSlots;

	// Drag Ghost Widgets
	UPROPERTY(Transient)
	TObjectPtr<UBorder> DragGhostRoot;

	UPROPERTY(Transient)
	TObjectPtr<UImage> DragGhostIcon;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DragGhostQty;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> DragGhostHint;

	// Split Popup Widgets
	UPROPERTY(Transient)
	TObjectPtr<UBorder> SplitPopupRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SplitTitle;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SplitAmount;

	UPROPERTY(Transient)
	TObjectPtr<USlider> Slider_SplitAmount;

	// Pause & Settings Overlay Widgets
	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseMainVBox;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseSettingsVBox;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_Unstuck;
	int32 ShownUnstuckWait = 0;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PausePhaseBadge;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PauseStatVault;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PauseStatStash;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsQuality;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsWindowMode;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsResolution;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsVSync;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsSensitivity;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SettingsVolume;

	UPROPERTY(Transient)
	TObjectPtr<USlider> Slider_SettingsSensitivity;

	UPROPERTY(Transient)
	TObjectPtr<USlider> Slider_SettingsVolume;

	// Loaded textures
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Mat_DualRing;

	// G-152: the upgrade page; its widgets are in UpgradePage
	UPROPERTY(Transient)
	TObjectPtr<AItemUpgradePreviewStage> UpgradePreviewStage;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> UpgradeBenchMID;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> UpgradeOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<class USoundBase> UpgradeHammerSound;

	UPROPERTY(Transient)
	TObjectPtr<class USoundBase> UpgradeCoinSound;

	/** What its buttons do */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UObject>> UpgradeKept;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconBackpack;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconTallow;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconYellowBoot;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconGoldNecklace;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconFishMeat;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconHeart;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconBolt;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconPickAxe;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconAxe;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconBasket;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconFishingRod;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconFlashlight;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconWood;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconStone;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconHay;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconFish;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconGoldWatch;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconRuby;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconDiamond;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconCoin;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconIronOre;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconMetalSupport;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconSafe;

	UPROPERTY(Transient)
	TObjectPtr<UWBP_Guide> Guide;

	bool CachedFlashlightOn = false;
	bool CachedSoilVacuum = false;
	bool CachedChainSaw = false;
	bool CachedFishingNet = false;
	uint8 CachedSmokeSlot = 0;
	/** G-150: a bit for each of the first four squares; -1 = not filled yet */
	int32 CachedOwnedSlots = -1;
};
