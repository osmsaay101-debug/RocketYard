#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "Core/RY_PersistTypes.h"
#include "WBP_SavedGames.generated.h"

class USettingsPanelClick;

/** G-96: the list of the saved games, the newest first, each with its own play button; the same window as the settings */
UCLASS()
class ROCKETYARD_API UWBP_SavedGames : public UUserWidget
{
	GENERATED_BODY()

public:
	/** The chosen one (FRYSaveSummary::Slot); the window is closed already */
	TFunction<void(const FString&)> OnPlay;
	TFunction<void()> OnClosed;

	static UWBP_SavedGames* OpenFor(APlayerController* Owner, const TArray<FRYSaveSummary>& InSaves, int32 ZOrder = 80);

	void Close();

	/** "Kasa: $1250   •   Roket: 3/12", also for the line in the lobby */
	static FString Describe(const FRYSaveSummary& Save);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual void NativeConstruct() override;
	virtual FReply NativeOnKeyDown(const FGeometry& InGeometry, const FKeyEvent& InKeyEvent) override;

private:
	void BuildLayout();
	void Bind(class UButton* Btn, TFunction<void()> Fn);

	TArray<FRYSaveSummary> Saves;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USettingsPanelClick>> ClickHandlers;
};
