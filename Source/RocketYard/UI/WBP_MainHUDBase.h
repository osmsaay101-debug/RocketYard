#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RocketYardTypes.h"
#include "UI/RYTextCache.h"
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

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void OpenUpgradeMenu();

	UFUNCTION(BlueprintCallable, Category = "RocketYard|UI")
	void CloseUpgradeMenu();

	bool IsUpgradeMenuOpen() const { return bIsUpgradeOpen; }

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
	TObjectPtr<UTextBlock> Txt_SharedVault;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_PersonalCash;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ActiveNightBoat;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_StatusToast;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_InteractPrompt;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UProgressBar> Bar_Suspicion;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_SuspicionLabel;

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
	void HandleRocketProgressUpdated(ERocketStage NewStage, float NewPercent);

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

	UFUNCTION()
	void HandleFishGutClicked();

	UFUNCTION()
	void HandleFishHideContrabandClicked();

	UFUNCTION()
	void HandleFishExtractContrabandClicked();

	UFUNCTION()
	void HandleFishCancelClicked();

	// Pause & Settings Menu Callbacks
	UFUNCTION()
	void HandlePauseResumeClicked();

	UFUNCTION()
	void HandlePauseShowDossierClicked();

	UFUNCTION()
	void HandlePauseOpenSettingsClicked();

	UFUNCTION()
	void HandlePauseOpenLobbyClicked();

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

	// 360-Degree Upgrade Workbench Callbacks
	UFUNCTION()
	void HandleOpenUpgradesFromInvClicked();

	UFUNCTION()
	void HandleUpgradeCloseClicked();

	UFUNCTION()
	void HandleUpgradeTabItemsClicked();

	UFUNCTION()
	void HandleUpgradeTabCharClicked();

	UFUNCTION()
	void HandleUpgradeSelectTool0();

	UFUNCTION()
	void HandleUpgradeSelectTool1();

	UFUNCTION()
	void HandleUpgradeSelectTool2();

	UFUNCTION()
	void HandleUpgradeSelectTool3();

	UFUNCTION()
	void HandleUpgradeActionClicked();

private:
	void BuildDefaultLayout();
	// F2-01: BuildDefaultLayout calls these in order; each lives in the WBP_MainHUD_*.cpp file of its part.
	void BuildLayout_HotbarAndStamina(class UCanvasPanel* Canvas);
	void BuildLayout_StatusTop(class UCanvasPanel* Canvas);
	void BuildLayout_CenterPrompts(class UCanvasPanel* Canvas);
	void BuildLayout_InventoryWindow(class UCanvasPanel* Canvas);
	void BuildLayout_SplitPopup(class UCanvasPanel* Canvas);
	void BuildLayout_FishPopup(class UCanvasPanel* Canvas);
	void BuildLayout_DragGhost(class UCanvasPanel* Canvas);
	void BuildLayout_PauseAndSettings(class UCanvasPanel* Canvas);
	void BuildLayout_UpgradeWindow(class UCanvasPanel* Canvas);
	class UOverlay* WrapInRivetedPanel(const FString& Prefix, UWidget* Content, FMargin ContentPadding, UTexture2D* PanelTex);
	UButton* MakeBrassActionBtn(const FName BtnName, const TCHAR* LabelStr, int32 FontSz, float MinH, TObjectPtr<UTextBlock>* OutLblPtr = nullptr);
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

	bool FindSlotUnderScreenPos(const FVector2D& ScreenPos, bool& OutIsContraband, int32& OutSlotIndex) const;
	bool IsScreenPosInsideInventoryCard(const FVector2D& ScreenPos) const;
	void StartDraggingStack(bool bIsContraband, int32 SlotIndex, int32 Quantity, const FInventoryItemData& Item, bool bHoldMode, const FVector2D& ScreenPos);
	void UpdateDragGhostPosition(const FVector2D& ScreenPos);
	void CompleteDragAtScreenPos(const FVector2D& ScreenPos);
	void CancelActiveDrag();
	void OpenSplitPopup(bool bIsContraband, int32 SlotIndex, const FInventoryItemData& Item);
	void CloseSplitPopup();
	void UpdateSplitPopupLabels();
	void OpenFishActionPopup(int32 SlotIndex, const FInventoryItemData& Item);
	void CloseFishActionPopup();
	void RefreshSettingsMenuLabels();
	void TrackInventoryChangesForLootPop(UCOMP_PrisonerStash* Stash);
	void TriggerLootPopup(const FInventoryItemData& Item, int32 AddedQty);
	void EnsureUpgradePreviewStage();
	void SelectUpgradeTool(int32 ToolIdx);
	void RefreshUpgradeWorkbenchUI();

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

	// F2-07 damage and fatigue feedback (WBP_MainHUD_Feedback.cpp)
	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_DamageEdge;

	UPROPERTY(Transient)
	TObjectPtr<UBorder> HudStaminaBorder;

	UPROPERTY(Transient)
	TObjectPtr<class USoundBase> ExhaustedBreathSound;

	TWeakObjectPtr<class APawn> FeedbackPawn;
	float LastHealthPct = -1.f;
	float PendingHealthDrop = 0.f;
	float DamageFlash = 0.f;
	bool bWasExhausted = false;
	bool bStaminaBarTinted = false;
	float ExhaustShakeTime = 0.f;
	double LastBreathTime = -100.0;
	TWeakObjectPtr<class UAudioComponent> LastBreathAudio;
	int32 DamageFlashCount = 0;
	int32 DamageShakeCount = 0;
	int32 BreathPlayCount = 0;

	void BuildLayout_Feedback(class UCanvasPanel* Canvas);
	void TickFeedback(float DeltaTime);

public:
	/** Test/diagnostics (F2-07): current strength of the red screen edge, 0 = hidden */
	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	float GetDamageFlashAlpha() const { return DamageFlash; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	int32 GetDamageFlashCount() const { return DamageFlashCount; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|HUD")
	int32 GetDamageShakeCount() const { return DamageShakeCount; }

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
	bool bUpgradeShowingCharTab = false;
	int32 SelectedUpgradeTool = 0;
	bool bIsRotatingUpgrade3D = false;
	FVector2D UpgradeDragLastPos = FVector2D::ZeroVector;
	bool bIsPauseOpen = false;
	bool bShowingSettingsPanel = false;
	int32 PendingQualityLevel = 2;
	int32 PendingWindowModeIdx = 1; // 0=Fullscreen, 1=WindowedFullscreen, 2=Windowed
	int32 PendingResolutionIdx = 2; // 0=1280x720, 1=1600x900, 2=1920x1080, 3=2560x1440
	bool bPendingVSync = true;
	float PendingSensitivity = 1.0f;
	float PendingMasterVolume = 1.0f;
	int32 CachedEquippedSlot = -1;
	bool CachedAxeMode = true;

	/** F7-10: per-frame HUD texts are only re-set when their value changes */
	FRYTextCache HudTexts;
	float InventoryRefreshTimer = 0.f;

	// Drag / Split-Hold State
	bool bIsDraggingItem = false;
	bool bDragIsClickHoldMode = false; // true after Split->PickUp so user clicks destination slot or outside
	bool bHasMovedBeyondClickThreshold = false;
	FVector2D DragStartScreenPos = FVector2D::ZeroVector;
	FInventoryItemData DraggedItemSnapshot;
	bool bDragSourceContraband = false;
	int32 DragSourceSlot = -1;
	int32 DragQuantity = 0;

	// Fish Gut Action Popup State
	bool bIsFishPopupOpen = false;
	int32 FishActionSlot = -1;
	FInventoryItemData FishActionItemData;

	// Split Popup State
	bool bIsSplitPopupOpen = false;
	bool bSplitSourceContraband = false;
	int32 SplitSourceSlot = -1;
	int32 SplitMaxQuantity = 1;
	int32 SplitSelectedQuantity = 1;
	FInventoryItemData SplitSourceItemData;

	// Concept C UI Widgets
	UPROPERTY(Transient)
	TObjectPtr<UBorder> CrosshairDot;

	// Concept C Center Radial Progress Ring
	UPROPERTY(Transient)
	TObjectPtr<UWidget> RadialProgressRoot;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_RadialProgress;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> RadialProgressMID;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_RadialProgressLabel;

	// Concept C Red Hazard-Striped Warning Stamp
	UPROPERTY(Transient)
	TObjectPtr<UWidget> HazardStampRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_HazardStamp;

	// Concept A Riveted [E] Interaction Card beside Crosshair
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

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> Bar_InteractProgress;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_InteractKeyLabel;

	// F2-02: top-right island status panel. Quota rows are built from GameState's DailyQuotas (DT_DailyQuotas).
	UPROPERTY(Transient)
	TObjectPtr<class UVerticalBox> QuotaRowsBox;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProgressBar>> QuotaRowBars;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> QuotaRowValues;

	TArray<FName> QuotaRowIds;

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

	// Concept C Rising Loot Pop-up above [TAB]
	UPROPERTY(Transient)
	TObjectPtr<UWidget> LootPopRoot;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_LootPopIcon;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_LootPopQty;

	// Concept C Fishing Medium-Speed Tension Dial
	UPROPERTY(Transient)
	TObjectPtr<UWidget> FishingGaugeRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_FishingGaugeHeader;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_FishZoneBadge;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_FishDialArc;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_FishDialFrame;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_FishDialNeedle;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_FishCatchBadge;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> FishDialMID;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> Bar_FishingProgress;

	UPROPERTY(Transient)
	TObjectPtr<UProgressBar> Bar_FishingDanger;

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
	TObjectPtr<UTextBlock> Txt_Slot1ModeBadge;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_TabBadgeCount;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> InventoryOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> InvCardRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_LegalHeaderCount;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_ContrabandHeaderCount;

	UPROPERTY(Transient)
	TArray<FInventorySlotWidgets> LegalSlots;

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

	// Fish Gutting & Smuggling Action Popup Widgets
	UPROPERTY(Transient)
	TObjectPtr<UBorder> FishPopupRoot;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_FishPopupTitle;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_FishPopupHint;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_FishGut;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_FishHideContraband;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_FishExtractContraband;

	// Pause & Settings Overlay Widgets
	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseMainVBox;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> PauseSettingsVBox;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PausePhaseBadge;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PauseStatVault;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PauseStatSuspicion;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_PauseStatStash;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_UI_PauseCardBg;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_UI_PauseDivider;

	// Concept 2 Industrial Steel & Glass Textures
	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_C2_SteelPanel;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_C2_SubFrame;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_C2_TealHeader;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_C2_CrimsonHeader;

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

	// Loaded Concept C Assets
	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Mat_DualRing;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Mat_RadialProgress;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Mat_FishTensionDial;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInterface> Mat_ItemPreview3D;

	UPROPERTY(Transient)
	TObjectPtr<UMaterialInstanceDynamic> UpgradePreviewMID;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IB_UpgradeBackdrop;

	UPROPERTY(Transient)
	TObjectPtr<AItemUpgradePreviewStage> UpgradePreviewStage;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> UpgradeOverlayRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> UpgradeItemColumnsRoot;

	UPROPERTY(Transient)
	TObjectPtr<UWidget> UpgradeCharPlaceholderRoot;

	UPROPERTY(Transient)
	TObjectPtr<UImage> Img_UpgradePreview3D;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UImage>> UpgToolSlotBgs;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> UpgToolLvTexts;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgCurHeader;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgNewHeader;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> Txt_UpgCurLabels;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> Txt_UpgCurVals;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProgressBar>> Bar_UpgCurStats;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> Txt_UpgNewLabels;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> Txt_UpgNewVals;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UProgressBar>> Bar_UpgNewStats;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgCostWood;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgCostMetal;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgCostCash;

	UPROPERTY(Transient)
	TObjectPtr<UButton> Btn_UpgAction;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> Txt_UpgActionLabel;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_RingFrame;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_RivetedPanel;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_HazardStamp;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_KeycapE;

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
	TObjectPtr<UTexture2D> Tex_UI_FishDialFrame;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_UI_FishDialNeedle;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconHeart;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconBolt;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_SlotIdle;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_SlotActive;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_SlotLegal;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_PocketContraband;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconPickAxe;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconHoe;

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
	TObjectPtr<UTexture2D> Tex_IB_PanelFrame;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IB_HeaderSteel;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IB_HeaderCrimson;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IB_TabPlate;

	UPROPERTY(Transient)
	TObjectPtr<UTexture2D> Tex_IconSafe;

	bool CachedFlashlightOn = false;
};
