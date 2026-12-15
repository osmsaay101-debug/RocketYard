#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "UI/RYWindow.h"
#include "WBP_MatchEndBase.generated.h"

class UButton;
class UTextBlock;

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
};
