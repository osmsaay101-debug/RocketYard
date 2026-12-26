#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RYMatchStats.h"
#include "UI/RYWindow.h"
#include "WBP_MatchEndBase.generated.h"

class UBorder;
class UButton;
class UTextBlock;
class UVerticalBox;

/** G-173: one prisoner in the table of the end screen */
struct FRYMatchEndLine
{
	FString Name;
	FRYMatchStats Stats;
	/** The player before this screen */
	bool bOwn = false;
};

UCLASS(Abstract, Blueprintable)
class ROCKETYARD_API UWBP_MatchEndBase : public UUserWidget, public IRYWindow
{
	GENERATED_BODY()

public:
	/** IRYWindow (F2-04) */
	virtual void CloseWindow(ERYWindowCloseReason Reason) override;
	virtual bool CanEscapeClose() const override { return false; }

public:
	/** Level opened when a player chooses "Ana Menu" from the match-end screen. */
	UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "RocketYard|Escape")
	FString MainMenuMapPath = TEXT("/Game/Maps/TestMaps/Map_MainMenu");

	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void InitMatchResult(bool bEscaped, const FText& Reason);

	/** Host-only: restarts the current island map for all connected players. */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void PlayAgain();

	/** Returns ONLY the clicking player to the main menu (leaves session cleanly). */
	UFUNCTION(BlueprintCallable, Category = "RocketYard|Escape")
	void ReturnToMenu();

	/** G-173: fills the table: who escaped first, then by the money he made. The first eight are shown */
	void ShowLines(TArray<FRYMatchEndLine> Lines);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual void NativeDestruct() override;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ResultTitle;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UTextBlock> Txt_ResultReason;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_PlayAgain;

	UPROPERTY(meta = (BindWidgetOptional))
	TObjectPtr<UButton> Btn_ReturnToMenu;

	UFUNCTION()
	void HandlePlayAgainClicked();

	UFUNCTION()
	void HandleReturnClicked();

private:
	void BuildDefaultLayout();
	bool IsHostOrSolo() const;

	// ---- G-173: the table
	void AddTable(UVerticalBox* Main);
	/** Everybody who is in the game now, with the numbers the server has sent so far */
	void RefreshTable();

	UPROPERTY(Transient)
	TArray<TObjectPtr<UBorder>> RowCards;
	/** Of every row: the name, the title, then one text for each other column */
	UPROPERTY(Transient)
	TArray<TObjectPtr<UTextBlock>> RowTexts;
	FTimerHandle RefreshTimer;
};
