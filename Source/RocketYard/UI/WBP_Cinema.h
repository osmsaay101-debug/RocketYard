// Rocket Yard - G-309: what lies over a film scene: two black bars, the line that is spoken, a fade to black, and how it is skipped. Built in code.
#pragma once

#include "CoreMinimal.h"
#include "Blueprint/UserWidget.h"
#include "WBP_Cinema.generated.h"

class APlayerController;
class UImage;
class UTextBlock;

UCLASS()
class ROCKETYARD_API UWBP_Cinema : public UUserWidget
{
	GENERATED_BODY()

public:
	/** On this player's screen, over everything else */
	static UWBP_Cinema* Show(APlayerController* PC);

	/** Empty: no line */
	void SetLine(const FString& Speaker, const FString& Line);
	void SetHint(const FString& Hint);
	/** 0 clear .. 1 black */
	void SetBlack(float Share);

	/** For a film scene the game's own signs go out of the picture, and come back */
	static void ShowGameScreen(APlayerController* PC, bool bShown);

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;

	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> SpeakerText;
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> LineText;
	UPROPERTY(Transient)
	TObjectPtr<UTextBlock> HintText;
	UPROPERTY(Transient)
	TObjectPtr<UImage> Black;

private:
	FString Line, Hint;
};
