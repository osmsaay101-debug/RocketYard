// Rocket Yard - G-18, G-154: the mini-game HUD. A piece of torn cardboard at the lower centre (above the hotbar) that shows
// what the local player's tactile station (rocket rig, lock, pan, arm wrestle, dice, bellows...) or tool job (fishing,
// mining, chopping) reports through FRYTactileHudState: its name on tape, the step, news on a dab of paint, progress as
// marks or a stroke, meters with a sweet zone, the controls as metal key tags (RYScrapStyle). Built entirely in C++
// (no .uasset). Reads local / replicated state only.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Tactile/RYTactileStation.h"
#include "UI/RYScrapStyle.h"
#include "WBP_TactileHud.generated.h"

class UBorder;
class UCanvasPanel;
class UHorizontalBox;
class UHorizontalBoxSlot;
class UImage;
class USizeBox;
class UTextBlock;
class UVerticalBox;
class UVerticalBoxSlot;
class UWidget;
class UWrapBox;

/** One meter row of the HUD (widgets live in the widget tree) */
USTRUCT()
struct FRYTactileHudMeterRow
{
	GENERATED_BODY()

	UPROPERTY(Transient) TObjectPtr<UVerticalBox> Root;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Label;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Value;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> ZoneBox;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> ZoneLead;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> ZoneBand;
	UPROPERTY(Transient) TObjectPtr<UBorder> ZoneBandBorder;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> ZoneTail;
	UPROPERTY(Transient) TObjectPtr<UBorder> Fill;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> FillSlot;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> FillRest;
	UPROPERTY(Transient) TObjectPtr<UBorder> Marker;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> MarkerLead;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> MarkerTail;

	float Target = 0.f;
	float Shown = -1.f;
	float Applied = -1.f;
	int32 Pct = -1;
	float ZoneMin = -2.f;
	float ZoneMax = -2.f;
	ERYTactileHudTone Tone = ERYTactileHudTone::Neutral;
	bool bToneSet = false;
	bool bInZone = false;
};

/** One control of the HUD: a key cap and what it does */
USTRUCT()
struct FRYTactileHudControlRow
{
	GENERATED_BODY()

	UPROPERTY(Transient) TObjectPtr<UHorizontalBox> Root;
	UPROPERTY(Transient) TObjectPtr<UWidget> CapBox;
	UPROPERTY(Transient) TObjectPtr<UBorder> Cap;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> CapText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> Action;

	bool bLit = false;
	bool bLitSet = false;
};

UCLASS()
class ROCKETYARD_API UWBP_TactileHud : public UUserWidget
{
	GENERATED_BODY()

public:
	/** True while the panel is meant to be up (a station or tool job is active); it fades in / out around that */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	bool IsHudVisible() const { return bWantVisible; }

	/** 0..1 how far the panel has faded in */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	float GetShownAlpha() const { return ShowAlpha; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	FString GetShownTitle() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	FString GetShownSubtitle() const;

	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	FString GetShownStatus() const;

	/** G-174: the note stuck to a thing of the station (empty: none on the screen) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	FString GetShownTag() const;

	/** G-174: only the thin line shows, not the card */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	bool IsShowingThin() const { return bThinApplied; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	int32 NumShownMeters() const { return ShownMeters; }

	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	int32 NumShownControls() const { return ShownControls; }

	/** "station", "tool" or "" (what the panel shows) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	FString GetShownSource() const { return ShownSource; }

	/** True when the station gave no HUD state and the panel shows only its name and TactileHint */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	bool IsShowingFallback() const { return bShownFallback; }

	/** How many states were polled (tests: the HUD is alive) */
	UFUNCTION(BlueprintPure, Category = "RocketYard|TactileHud")
	int32 GetPollCount() const { return PollCount; }

	/** For pictures of the panel (G-93): shows this state at once, without a player */
	void ShowForShot(const FRYTactileHudState& State);

	/** Max meters and controls the panel has room for */
	static constexpr int32 MaxMeters = 3;
	static constexpr int32 MaxControls = 6;

	/** Seconds between two reads of the station's state (bars still move every frame) */
	UPROPERTY(EditAnywhere, Category = "RocketYard|TactileHud")
	float PollInterval = 0.05f;

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeTick(const FGeometry& MyGeometry, float InDeltaTime) override;

private:
	void BuildLayout();
	void BuildMeterRow(int32 Index);
	void BuildControlRow(int32 Index);
	/** A key and what it does, Row.Root is put in place by the caller */
	void MakeKeyRow(FRYTactileHudControlRow& Row, const FString& Name, const FVector2D& Cap, int32 KeySize, int32 TextSize);
	/** G-231: the low strip at the edge of the screen */
	void BuildStrip();
	void ApplyStrip();
	void AnimateStrip(float Dt);
	void BuildInfoRow();
	void BuildTag();
	/** G-220: the signs beside the hands: mouse, arrow, ring, a word */
	void BuildSigns();
	void ApplySigns();
	void AnimateSigns(float Dt);
	void MoveSigns();

	/** Reads the local player's station or tool job into PolledState; false: nothing to show */
	bool PollState();
	void ApplyState();
	void ApplyMeter(FRYTactileHudMeterRow& Row, const FRYTactileHudMeter& M);
	void ApplyControl(FRYTactileHudControlRow& Row, const FRYTactileHudControl& C);
	void Animate(float Dt);
	/** Paints the progress line in Color (the station's tone) */
	void PaintTone(const FLinearColor& Color);
	/** G-128: the pointer of a station whose view stands still */
	void MovePointer(const AActor* Station);
	/** G-174: the note, over its place in the world */
	void MoveTag();
	/** Where a point of the world is on the screen, as a part of its width and height (false: behind the eye) */
	bool ScreenPart(const FVector& World, FVector2D& OutPart) const;
	void SetMeterShown(FRYTactileHudMeterRow& Row, float V);
	void ParseHint(const FText& Hint);
	static FText FallbackTitle(const AActor* Station);

	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> RootCanvas;
	UPROPERTY(Transient) TObjectPtr<UWidget> PanelRoot;
	UPROPERTY(Transient) TObjectPtr<UBorder> PointerDot;
	UPROPERTY(Transient) TObjectPtr<UBorder> Panel;
	UPROPERTY(Transient) TObjectPtr<UBorder> TitleTape;
	UPROPERTY(Transient) TObjectPtr<UBorder> ThinNews;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> ThinNewsText;
	UPROPERTY(Transient) FRYScrapTally Tally;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> TitleText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> ProgressText;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> SubtitleText;
	UPROPERTY(Transient) TObjectPtr<UWidget> ProgressRow;
	UPROPERTY(Transient) TObjectPtr<UBorder> ProgressFill;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> ProgressFillSlot;
	UPROPERTY(Transient) TObjectPtr<UHorizontalBoxSlot> ProgressRestSlot;
	UPROPERTY(Transient) TObjectPtr<UVerticalBox> MeterBox;
	UPROPERTY(Transient) TObjectPtr<UBorder> StatusPaint;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> StatusText;
	UPROPERTY(Transient) TObjectPtr<UWrapBox> ControlBox;
	UPROPERTY(Transient) TObjectPtr<UVerticalBoxSlot> ControlSlot;

	UPROPERTY(Transient) TArray<FRYTactileHudMeterRow> MeterRows;
	UPROPERTY(Transient) TArray<FRYTactileHudControlRow> ControlRows;
	UPROPERTY(Transient) TObjectPtr<UWidget> StripRoot;
	UPROPERTY(Transient) FRYScrapTally StripTally;
	UPROPERTY(Transient) TObjectPtr<UBorder> StripNews;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> StripNewsText;
	UPROPERTY(Transient) TArray<FRYTactileHudControlRow> StripRows;
	UPROPERTY(Transient) FRYTactileHudControlRow InfoRow;
	UPROPERTY(Transient) TObjectPtr<UBorder> TagTape;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> TagText;
	UPROPERTY(Transient) TObjectPtr<UCanvasPanel> SignRoot;
	UPROPERTY(Transient) TObjectPtr<UImage> SignMouse;
	UPROPERTY(Transient) TObjectPtr<UImage> SignArrow;
	UPROPERTY(Transient) TObjectPtr<UImage> SignRing;
	UPROPERTY(Transient) TObjectPtr<UBorder> SignTape;
	UPROPERTY(Transient) TObjectPtr<UTextBlock> SignText;

	/** The last state read (reused, so polling does not allocate new arrays) */
	FRYTactileHudState PolledState;
	FString ShownSource;
	bool bShownFallback = false;
	/** The panel placement now applied (bottom centre or aside, FRYTactileHudState::bPanelAside) */
	bool bPanelAsideApplied = false;
	float AsideHeightApplied = 0.6f;
	float BottomOffsetApplied = -1.f;
	bool bThinApplied = false;
	bool bSignsApplied = false;
	bool bStripApplied = false;
	float StripPop = 1.f;
	bool bSignBeside = false; // G-223: the ring lies round a thing
	ERYMouseSign MouseShown = ERYMouseSign::None;
	int32 SignRingFrame = -1;
	float SignPop = 1.f;
	ERYTactileHudTone TagTone = ERYTactileHudTone::Neutral;
	bool bWantVisible = false;
	float ShowAlpha = 0.f;
	float PollTimer = 0.f;
	int32 PollCount = 0;
	int32 ShownMeters = 0;
	int32 ShownControls = 0;
	TWeakObjectPtr<AActor> LastStation;

	// animation state
	float Time = 0.f;
	float StatusPop = 1.f;
	float TallyPop = 1.f;
	float ProgressTarget = -1.f;
	float ProgressShown = -1.f;
	float ProgressApplied = -1.f;
	bool bPopDone = true;
	FString LastStatus;
	FString LastTail;
	FString LastTitleRaw;
	FText CachedFallbackTitle;
	FLinearColor StripTarget = FLinearColor::White;
	FLinearColor StripShown = FLinearColor::White;
	ERYTactileHudTone StatusTone = ERYTactileHudTone::Neutral;
	bool bStatusToneSet = false;

	// fallback: the hint parsed into key caps, only when it changes
	FString LastHint;
	TArray<FRYTactileHudControl> HintControls;
	FText HintLead;
};
